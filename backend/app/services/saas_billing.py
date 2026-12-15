"""Platform -> clinic invoicing (Plytix-style): register -> notify -> charge card -> retry -> overdue.

Lifecycle of an Invoice row (status values reuse the existing enum):
  draft   = generated, not registered (no number yet)
  sent    = registered (numbered, party snapshots frozen) and awaiting payment   (Plytix PENDING / KO while retrying)
  paid    = Stripe confirmed the charge                                          (Plytix OK)
  overdue = invoice due date passed while scheduled charge attempts continue
  lost    = four failed attempts; clinic is suspended until the balance is paid
Credit notes are separate rows (kind='credit_note', negative amounts, refund_of_id).
"""
import json
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.clinic import Clinic
from app.models.plan import Invoice
from app.models.saas import ClinicBilling, InvoiceIssuer, InvoicePaymentAttempt
from app.services.billing import calculate_monthly_bill, generate_invoice
from app.services.gateway import get_gateway

logger = logging.getLogger(__name__)

LEGACY_DEFAULT_ISSUER_NAME = "Telemed S.L."
MAX_AUTO_ATTEMPTS = 4
RETRY_EVERY = timedelta(days=1)
TRIAL_GRACE_DAYS = 7
MANUAL_SUSPENSION_PREFIX = "Bloqueo manual de Superadmin:"
D = lambda v: Decimal(str(v or 0))  # noqa: E731
CENT = Decimal("0.01")


def get_issuer(db: Session) -> InvoiceIssuer:
    settings = get_settings()
    issuer = db.query(InvoiceIssuer).first()
    if not issuer:
        issuer = InvoiceIssuer(
            company_name=settings.APP_LEGAL_NAME,
            vat_name=settings.APP_LEGAL_TAX_ID,
            address=settings.APP_LEGAL_ADDRESS,
            city=settings.APP_LEGAL_CITY,
            zip_code=settings.APP_LEGAL_POSTAL_CODE,
            country="ES",
            email=settings.APP_LEGAL_EMAIL,
        )
        db.add(issuer)
        db.commit()
        db.refresh(issuer)
    elif issuer.company_name == LEGACY_DEFAULT_ISSUER_NAME:
        issuer.company_name = settings.APP_LEGAL_NAME
        issuer.vat_name = settings.APP_LEGAL_TAX_ID
        issuer.address = settings.APP_LEGAL_ADDRESS
        issuer.city = settings.APP_LEGAL_CITY
        issuer.zip_code = settings.APP_LEGAL_POSTAL_CODE
        issuer.country = "ES"
        issuer.email = settings.APP_LEGAL_EMAIL
        db.commit()
        db.refresh(issuer)
    return issuer


def resolve_billing_contact(
    db: Session, clinic_id: int, billing: ClinicBilling | None = None
) -> tuple[str | None, str]:
    """Resolve where SaaS invoices and payment notices should be sent.

    An explicitly configured corporate billing address wins; otherwise, use the
    active owner membership's address.
    """
    billing = billing or db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic_id).first()
    if billing and billing.email and billing.email.strip():
        return billing.email.strip(), "corporate"

    from app.models.membership import ClinicMembership
    from app.models.user import User

    owner_email = (
        db.query(User.email)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
            User.is_active.is_(True),
        )
        .order_by(ClinicMembership.id.asc())
        .first()
    )
    if owner_email and owner_email[0] and owner_email[0].strip():
        return owner_email[0].strip(), "owner"
    return None, "missing"


def resolve_billing_language(db: Session, clinic_id: int, billing: ClinicBilling | None = None) -> str:
    """Use the billing contact's account preference, falling back to an active owner."""
    from app.models.membership import ClinicMembership
    from app.models.user import User

    billing = billing or db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic_id).first()
    billing_email = getattr(billing, "email", None)
    if billing_email:
        account = db.query(User).filter(User.email == billing_email.strip()).first()
        if account:
            return account.preferred_language

    owner = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
            User.is_active.is_(True),
        )
        .order_by(ClinicMembership.id.asc())
        .first()
    )
    return owner.preferred_language if owner else "es"


def get_billing(db: Session, clinic_id: int) -> ClinicBilling:
    b = db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic_id).first()
    if not b:
        clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
        b = ClinicBilling(
            clinic_id=clinic_id, company_name=clinic.legal_name or clinic.name if clinic else None,
            vat_name=clinic.tax_id if clinic else None, address=clinic.address if clinic else None,
        )
        db.add(b)
        db.commit()
        db.refresh(b)
    return b


def _party(obj, fields) -> str:
    return json.dumps({f: getattr(obj, f, None) for f in fields})


def register_invoice(db: Session, inv: Invoice) -> Invoice:
    """Give the invoice its sequential number (per issuer series + year), freeze VAT and parties."""
    if inv.number:
        return inv
    issuer = get_issuer(db)
    year = (inv.created_at or datetime.utcnow()).year
    last = (
        db.query(func.max(Invoice.number))
        .filter(Invoice.name.like(f"{issuer.series_prefix}-{year}-%"))
        .scalar()
        or 0
    )
    inv.number = last + 1
    inv.name = f"{issuer.series_prefix}-{year}-{inv.number:06d}"
    billing = get_billing(db, inv.clinic_id)
    rate = Decimal(0) if billing.vat_excluded else D(issuer.vat_rate)
    net = D(inv.total_amount)  # until now total_amount held the net amount
    vat = (net * rate / 100).quantize(CENT)
    inv.net_total, inv.vat_rate, inv.vat_total = net, rate, vat
    inv.total_amount = net + vat
    inv.seller_info = _party(issuer, ["company_name", "vat_name", "address", "city", "zip_code", "country", "email", "phone", "bank_details"])
    buyer_info = {
        field: getattr(billing, field, None)
        for field in ["company_name", "vat_name", "address", "city", "zip_code", "country", "email"]
    }
    buyer_info["email"], _ = resolve_billing_contact(db, inv.clinic_id, billing)
    inv.buyer_info = json.dumps(buyer_info)
    inv.billing_date = datetime.utcnow()
    inv.status = "sent"
    inv.due_date = datetime.utcnow() + timedelta(days=issuer.grace_days)
    if inv.total_amount <= 0:  # e.g. a free month granted as a 100% discount: nothing to collect
        inv.status, inv.paid_at, inv.gateway_status = "paid", datetime.utcnow(), "Importe 0 €"
    db.commit()
    _notify(db, inv)
    return inv


def _notify(db: Session, inv: Invoice) -> None:
    from app.services.email import get_email_service
    from app.services.saas_pdf import saas_invoice_pdf

    billing = get_billing(db, inv.clinic_id)
    to_email, _ = resolve_billing_contact(db, inv.clinic_id, billing)
    language = resolve_billing_language(db, inv.clinic_id, billing)
    if not to_email:
        return
    try:
        pdf = saas_invoice_pdf(inv, language)
    except Exception:
        logger.warning(
            "Could not render SaaS invoice PDF; sending a link-only notification",
            extra={"invoice_id": inv.id},
            exc_info=True,
        )
        pdf = None
    try:
        get_email_service().send_invoice_email(
            to_email, billing.company_name or "", {
                "invoice_number": inv.name, "amount": float(inv.total_amount),
                "date": inv.billing_date.strftime("%d/%m/%Y") if inv.billing_date else "",
                "pdf": pdf, "preferred_language": language,
            })
    except Exception as exc:  # noqa: BLE001 - never block billing on email
        print(f"Invoice email failed for {inv.name}: {exc}")


def _dunning(db: Session, inv: Invoice, stage: str) -> None:
    """E-mail the clinic about retrying or suspension."""
    from app.services.email import get_email_service

    billing = get_billing(db, inv.clinic_id)
    to_email, _ = resolve_billing_contact(db, inv.clinic_id, billing)
    language = resolve_billing_language(db, inv.clinic_id, billing)
    if not to_email:
        return
    svc = get_email_service()
    try:
        if hasattr(svc, "send_dunning_email"):
            svc.send_dunning_email(to_email, billing.company_name or "", {
                "invoice_number": inv.name, "amount": float(inv.total_amount), "stage": stage,
                "attempts": inv.payment_attempts or 0, "reason": inv.gateway_status or "",
                "preferred_language": language,
            })
    except Exception as exc:  # noqa: BLE001
        print(f"Dunning email failed for {inv.name}: {exc}")


def billing_access_mode(clinic: Clinic, now: datetime | None = None) -> str:
    """Return the effective access mode without changing the clinic's persisted status."""
    now = now or datetime.utcnow()
    if not clinic.is_active:
        return "archived"
    if clinic.status == "suspended":
        return "suspended"
    if clinic.read_only_until:
        return "read_only" if clinic.read_only_until > now else "suspended"
    return clinic.status


def expire_read_only_clinics(db: Session, now: datetime | None = None) -> list[int]:
    """Finish legacy read-only periods that were created before the four-attempt policy."""
    now = now or datetime.utcnow()
    clinics = db.query(Clinic).filter(
        Clinic.is_active.is_(True),
        Clinic.status != "suspended",
        Clinic.read_only_until.isnot(None),
        Clinic.read_only_until <= now,
    ).all()
    for clinic in clinics:
        clinic.status = "suspended"
        clinic.suspended_at = now
        clinic.suspension_reason = (
            "Bloqueo automático por una factura impagada bajo la política de cobros anterior. "
            "Regulariza el saldo para solicitar la reactivación."
        )
    if clinics:
        db.commit()
    return [clinic.id for clinic in clinics]


def mark_lost(db: Session, inv: Invoice, now: datetime | None = None) -> None:
    """Exhaust retries, mark the invoice lost, and suspend its clinic."""
    now = now or datetime.utcnow()
    inv.status = "lost"
    clinic = db.query(Clinic).filter(Clinic.id == inv.clinic_id).first()
    suspended_now = False
    if clinic and clinic.is_active and clinic.status != "suspended":
        clinic.status = "suspended"
        clinic.suspended_at = now
        clinic.read_only_until = None
        clinic.suspension_reason = (
            f"Bloqueo automático tras {inv.payment_attempts} intentos fallidos en la factura "
            f"{inv.name or inv.id}. Regulariza el pago para solicitar la reactivación."
        )
        clinic.payment_failures = (clinic.payment_failures or 0) + 1
        suspended_now = True
    db.commit()
    if suspended_now:
        from app.services.plan_history import log_change

        log_change(
            db,
            clinic.id,
            None,
            "clinic_suspended_payment_failures",
            clinic.suspension_reason,
        )
    _dunning(db, inv, "locked")


def reactivate_if_clear(db: Session, clinic_id: int) -> bool:
    """Restore full access when a clinic has no unpaid SaaS invoice remaining."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if (
        not clinic
        or not clinic.is_active
        or (
            clinic.suspension_reason
            and clinic.suspension_reason.startswith(MANUAL_SUSPENSION_PREFIX)
        )
        or (clinic.status != "suspended" and not clinic.read_only_until)
    ):
        return False
    if db.query(Invoice).filter(
        Invoice.clinic_id == clinic_id,
        Invoice.status.in_(["sent", "overdue", "lost"]),
        or_(Invoice.kind != "credit_note", Invoice.kind.is_(None)),
    ).count():
        return False
    clinic.status, clinic.suspended_at, clinic.suspension_reason, clinic.payment_failures = "active", None, None, 0
    clinic.read_only_until = None
    db.commit()
    return True


def amount_due(inv: Invoice) -> Decimal:
    """What is still to be collected: invoice total minus credit notes issued against it (unpaid invoices)."""
    return D(inv.total_amount) - D(inv.refunded)


def charge_invoice(db: Session, inv: Invoice, *, manual: bool = False) -> InvoicePaymentAttempt:
    """One charge attempt against the clinic's saved card. Stripe's answer decides paid or not."""
    if inv.status == "paid":
        raise ValueError("Invoice already paid")
    if not inv.number:
        register_invoice(db, inv)
    billing = get_billing(db, inv.clinic_id)
    due = amount_due(inv)
    attempt = InvoicePaymentAttempt(invoice_id=inv.id, manual=manual, amount=due, card_last4=billing.card_last4)
    db.add(attempt)
    if due <= 0:  # fully covered by credit notes
        attempt.success, attempt.gateway_status = True, "Cubierta por abono"
    elif not billing.payment_method_id or not billing.stripe_customer_id:
        attempt.gateway_status = "No hay tarjeta guardada"
        attempt.success = False
    else:
        res = get_gateway().charge(
            customer_id=billing.stripe_customer_id, payment_method_id=billing.payment_method_id,
            amount=float(due), currency=inv.currency or "EUR", description=f"{get_settings().APP_BRAND_NAME} {inv.name}",
            idempotency_key=f"inv{inv.id}-att{(inv.payment_attempts or 0) + 1}",
            metadata={"invoice_id": str(inv.id), "clinic_id": str(inv.clinic_id)},
        )
        attempt.success, attempt.gateway_id, attempt.gateway_status = res.success, res.gateway_id, res.status
    inv.payment_attempts = (inv.payment_attempts or 0) + 1
    inv.gateway_id = attempt.gateway_id or inv.gateway_id
    inv.gateway_status = attempt.gateway_status
    if attempt.success:
        inv.status, inv.paid_at = "paid", datetime.utcnow()
        clinic = db.query(Clinic).filter(Clinic.id == inv.clinic_id).first()
        if clinic:
            clinic.payment_failures = max(0, (clinic.payment_failures or 0) - 1)
    db.commit()
    return attempt


def credit_note(db: Session, inv: Invoice, amount: float | None = None, reason: str = "") -> Invoice:
    """Credit (full or partial) an issued invoice with a registered credit note.

    * PAID invoice  -> the amount is refunded to the clinic's card.
    * UNPAID invoice (sent/overdue/lost) -> no money moves: the amount due drops (goodwill, incident, special deal).
      Fully credited invoices are settled and, if the clinic was locked for them, unlocked.
    """
    if inv.kind == "credit_note" or inv.status not in ("paid", "sent", "overdue", "lost"):
        raise ValueError("Only registered invoices can be credited")
    was_paid = inv.status == "paid"
    total = D(inv.total_amount)
    amt = D(amount) if amount else total - D(inv.refunded)
    if amt <= 0 or amt > total - D(inv.refunded):
        raise ValueError("Invalid credit amount")
    if was_paid and inv.gateway_id and not get_gateway().refund(inv.gateway_id, float(amt)):
        raise ValueError("The gateway could not refund this payment")
    rate = D(inv.vat_rate)
    net = (amt / (1 + rate / 100)).quantize(CENT)
    note = Invoice(
        clinic_id=inv.clinic_id, month=inv.month, kind="credit_note", refund_of_id=inv.id,
        plan_base_price=0, excess_charges=0, addons_charges=0, total_amount=-amt, net_total=-net,
        vat_rate=rate, vat_total=-(amt - net), currency=inv.currency, status="paid", paid_at=datetime.utcnow(),
        due_date=datetime.utcnow(), lines=json.dumps([{"concept": f"Abono de {inv.name}. {reason}".strip(), "qty": 1, "unit": float(-net), "amount": float(-net)}]),
        seller_info=inv.seller_info, buyer_info=inv.buyer_info, billing_date=datetime.utcnow(),
    )
    db.add(note)
    db.flush()
    issuer = get_issuer(db)
    year = datetime.utcnow().year
    last = db.query(func.max(Invoice.number)).filter(Invoice.name.like(f"{issuer.series_prefix}-{year}-%")).scalar() or 0
    note.number, note.name = last + 1, f"{issuer.series_prefix}-{year}-{last + 1:06d}"
    inv.refunded = D(inv.refunded) + amt
    if not was_paid and amount_due(inv) <= 0:
        inv.status, inv.paid_at, inv.gateway_status = "paid", datetime.utcnow(), "Cubierta por abono"
    db.commit()
    if not was_paid and inv.status == "paid":
        reactivate_if_clear(db, inv.clinic_id)
    db.refresh(note)
    return note


def run_billing(db: Session, month: str, now: datetime | None = None) -> dict:
    """Idempotent daily job. 1) invoice the month for every billable clinic that has none, 2) register,
    3) charge sent invoices whose retry window opened, 4) flag invoices past their due date."""
    now = now or datetime.utcnow()
    out = {"generated": 0, "paid": 0, "failed": 0, "overdue": 0}
    expire_read_only_clinics(db, now)
    # Trials: when they end the clinic goes active if it has a card; without one it gets 7 days of grace, then is locked.
    for clinic in db.query(Clinic).filter(
        Clinic.is_active.is_(True),
        Clinic.status == "trial",
        Clinic.trial_ends_at.isnot(None),
        Clinic.trial_ends_at < now,
    ).all():
        if get_billing(db, clinic.id).payment_method_id:
            clinic.status = "active"
        elif now - clinic.trial_ends_at > timedelta(days=TRIAL_GRACE_DAYS):
            clinic.status, clinic.suspended_at = "suspended", now
            clinic.suspension_reason = "Prueba gratuita terminada sin tarjeta de pago. Añade una tarjeta para reactivar la cuenta."
        db.commit()
    for clinic in db.query(Clinic).filter(Clinic.is_active.is_(True), Clinic.status == "active").all():
        if not clinic.plan:
            continue
        had = db.query(Invoice).filter(Invoice.clinic_id == clinic.id, Invoice.month == month, Invoice.kind != "credit_note").first()
        bill = calculate_monthly_bill(clinic.id, month, db)
        if not had and (bill["total_amount"] > 0 or bill["discount_ids"]):
            inv = generate_invoice(clinic.id, month, db)
            if inv:
                register_invoice(db, inv)
                out["generated"] += 1
    pending = (
        db.query(Invoice)
        .join(Clinic, Clinic.id == Invoice.clinic_id)
        .filter(
            Clinic.is_active.is_(True),
            Invoice.status.in_(["sent", "overdue"]),
            Invoice.kind != "credit_note",
        )
        .all()
    )
    for inv in pending:
        last = (
            db.query(func.max(InvoicePaymentAttempt.created_at)).filter(InvoicePaymentAttempt.invoice_id == inv.id).scalar()
        )
        if (inv.payment_attempts or 0) < MAX_AUTO_ATTEMPTS and (not last or now - last >= RETRY_EVERY):
            att = charge_invoice(db, inv)
            out["paid" if att.success else "failed"] += 1
            if att.success:
                reactivate_if_clear(db, inv.clinic_id)
            elif (inv.payment_attempts or 0) >= MAX_AUTO_ATTEMPTS:
                mark_lost(db, inv, now)
                out["lost"] = out.get("lost", 0) + 1
                continue
            else:
                _dunning(db, inv, "retry")
        if inv.status == "sent" and inv.due_date and inv.due_date < now:
            inv.status = "overdue"
            clinic = db.query(Clinic).filter(Clinic.id == inv.clinic_id).first()
            if clinic:
                clinic.payment_failures = (clinic.payment_failures or 0) + 1
            out["overdue"] += 1
    db.commit()
    return out
