import os
from decimal import Decimal
from datetime import datetime
from uuid import uuid4
from typing import Optional
from urllib.parse import urlsplit

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.core.config import get_settings
from app.db.session import get_db
from app.models.consultation import (
    Consultation,
    ConsultationStatus,
    Payment,
    PaymentStatus,
)
from app.models.clinic_ops import PatientInvoice
from app.schemas.payment import PaymentMethod
from app.models.user import User
from app.features.identity.memberships import clinical_membership_filter
from app.schemas.consultation import (
    CheckoutSessionCreate,
    CheckoutSessionResponse,
    PaymentLinkCreate,
    PaymentLinkResponse,
)
from app.schemas.consultation import Consultation as ConsultationSchema
from app.schemas.consultation import (
    ConsultationCreate,
    ConsultationType,
    ConsultationUpdate,
    ConsultationWithPayment,
)
from app.schemas.payment import PaymentWithPatient
from app.services.email import get_email_service
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.services.gateway import get_gateway

router = APIRouter()

# Initialize Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")


def _require_stripe_payments_enabled() -> None:
    if os.getenv("PAYMENTS_ENABLED", "1") != "1":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Los pagos con Stripe están desactivados en esta beta.",
        )


def _is_frontend_return_url(url: str) -> bool:
    def origin(value: str) -> tuple[str, str, int] | None:
        try:
            parsed = urlsplit(value)
            scheme = parsed.scheme.lower()
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            return None
        if (
            scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            return None
        effective_port = (
            port if port is not None else (443 if scheme == "https" else 80)
        )
        return scheme, hostname.lower(), effective_port

    expected_origin = origin(get_settings().PUBLIC_APP_URL)
    return expected_origin is not None and origin(str(url)) == expected_origin


@router.post("/checkout-session", response_model=CheckoutSessionResponse)
def create_checkout_session(
    checkout_data: CheckoutSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create Stripe Checkout Session for consultation payment (staff of the consultation's clinic)"""
    _require_stripe_payments_enabled()

    consultation = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == checkout_data.consultation_id).first(),
        current_user,
    )
    if consultation.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    # Return URLs must point at our own frontend (no open redirect via Stripe)
    for url in (checkout_data.success_url, checkout_data.cancel_url):
        if not _is_frontend_return_url(str(url)):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid return URL")

    # Create or get payment record
    payment = (
        db.query(Payment).filter(Payment.consultation_id == consultation.id).first()
    )
    if not payment:
        payment = Payment(
            consultation_id=consultation.id,
            amount=consultation.price if consultation.price is not None else Decimal("50.00"),
            clinic_id=consultation.clinic_id,
            method="card",
            currency="EUR",
            status=PaymentStatus.PENDING,
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

    try:
        # Create Stripe Checkout Session
        session = stripe.checkout.Session.create(
            allowed_payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": "eur",
                        "product_data": {
                            "name": f"Consulta médica - {consultation.specialty}",
                            "description": (
                                f"Consulta con {consultation.doctor.full_name}"
                            ),
                        },
                        "unit_amount": int(round(Decimal(str(payment.amount)) * 100)),
                    },
                    "quantity": 1,
                }
            ],
            mode="payment",
            success_url=checkout_data.success_url,
            cancel_url=checkout_data.cancel_url,
            customer_email=consultation.patient.email if consultation.patient else None,
            metadata={
                "consultation_id": str(consultation.id),
                "payment_id": str(payment.id),
            },
        )

        # Update payment with Stripe session ID
        payment.stripe_session_id = session.id
        db.commit()

        return CheckoutSessionResponse(session_id=session.id, checkout_url=session.url)

    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Stripe error: {str(e)}"
        )


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Stripe webhooks for payment events"""
    _require_stripe_payments_enabled()

    body = await request.body()
    signature = request.headers.get("stripe-signature")

    if not signature:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No signature provided"
        )

    try:
        event = stripe.Webhook.construct_event(body, signature, STRIPE_WEBHOOK_SECRET)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload"
        )
    except stripe.error.SignatureVerificationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid signature"
        )

    # Handle the event
    if event["type"] == "checkout.session.completed":
        await handle_checkout_session_completed(event["data"]["object"], db)
    elif event["type"] == "payment_intent.succeeded":
        await handle_payment_intent_succeeded(event["data"]["object"], db)
    elif event["type"] == "payment_intent.payment_failed":
        await handle_payment_intent_failed(event["data"]["object"], db)

    return {"status": "success"}


async def handle_checkout_session_completed(session: dict, db: Session):
    """Handle successful checkout session"""

    consultation_id = int(session["metadata"]["consultation_id"])
    payment_id = int(session["metadata"]["payment_id"])

    # Update payment record
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if payment:
        payment.status = PaymentStatus.COMPLETED
        payment.stripe_payment_intent_id = session.get("payment_intent")
        payment.stripe_customer_id = session.get("customer")
        payment.completed_at = datetime.utcnow()

    consultation = (
        db.query(Consultation).filter(Consultation.id == consultation_id).first()
    )
    if consultation:
        already_confirmed = consultation.status == ConsultationStatus.CONFIRMED
        consultation.status = ConsultationStatus.CONFIRMED
        if not already_confirmed:
            clinic = consultation.clinic
            clinic_name = getattr(clinic, "name", None) or get_settings().APP_BRAND_NAME
            clinic_timezone = getattr(clinic, "timezone", None) or "Europe/Madrid"
            request_id = str(session.get("id") or uuid4())[:128]
            if consultation.patient and consultation.patient.email:
                enqueue_event(
                    db,
                    create_event(
                        event_type="AppointmentConfirmed",
                        tenant_id=str(consultation.clinic_id),
                        request_id=request_id,
                        producer="clinical_management",
                        payload={
                            "appointment_id": str(consultation.id),
                            "recipient": {
                                "email": consultation.patient.email,
                                "display_name": consultation.patient.full_name,
                                "preferred_language": consultation.patient.preferred_language,
                            },
                            "clinic_name": clinic_name,
                            "appointment_start_at": event_timestamp(consultation.scheduled_at),
                            "timezone": clinic_timezone,
                            "locale": consultation.patient.preferred_language,
                        },
                    ),
                )
            if consultation.doctor and consultation.doctor.email and consultation.patient:
                enqueue_event(
                    db,
                    create_event(
                        event_type="AppointmentStaffNotificationRequested",
                        tenant_id=str(consultation.clinic_id),
                        request_id=request_id,
                        producer="clinical_management",
                        payload={
                            "appointment_id": str(consultation.id),
                            "recipient": {
                                "email": consultation.doctor.email,
                                "display_name": consultation.doctor.full_name,
                                "preferred_language": consultation.doctor.preferred_language,
                            },
                            "patient_display_name": consultation.patient.full_name,
                            "specialty": consultation.specialty or "Medicina general",
                            "clinic_name": clinic_name,
                            "appointment_start_at": event_timestamp(consultation.scheduled_at),
                            "timezone": clinic_timezone,
                            "locale": consultation.doctor.preferred_language,
                        },
                    ),
                )
    db.commit()


async def handle_payment_intent_succeeded(payment_intent: dict, db: Session):
    """Handle successful payment intent"""
    # This is a backup handler if checkout.session.completed doesn't fire
    pass


async def handle_payment_intent_failed(payment_intent: dict, db: Session):
    """Handle failed payment"""
    # Find payment by stripe_payment_intent_id
    payment = (
        db.query(Payment)
        .filter(Payment.stripe_payment_intent_id == payment_intent["id"])
        .first()
    )

    if payment:
        # A failed attempt must not cancel the consultation: Stripe fires this for every
        # declined card and the patient can retry in the same Checkout.
        payment.status = PaymentStatus.FAILED
        db.commit()


@router.post(
    "/patient/{consultation_id}/create-link",
    response_model=PaymentLinkResponse,
)
def create_patient_payment_link(
    consultation_id: int,
    payload: PaymentLinkCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a Stripe Payment Link for a consultation so the patient can pay without an account.

    The link is returned in the response and optionally sent to the patient by email.
    When the patient pays, the existing webhook marks the payment as COMPLETED.
    """
    # Authorize: staff of the same clinic
    consultation = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user
    )
    if consultation.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consulta no encontrada")

    # Find or create payment record
    payment = db.query(Payment).filter(Payment.consultation_id == consultation_id).first()
    if not payment:
        amount = Decimal(str(consultation.price)) if consultation.price else Decimal("50.00")
        payment = Payment(
            consultation_id=consultation_id,
            amount=amount,
            clinic_id=consultation.clinic_id,
            method="card",
            currency="EUR",
            status=PaymentStatus.PENDING,
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

    # Build description
    doctor_name = consultation.doctor.full_name if consultation.doctor else "Médico"
    description = f"Consulta {consultation.specialty} - {doctor_name}"

    # Create payment link via gateway
    gateway = get_gateway()
    metadata = {
        "consultation_id": str(consultation_id),
        "payment_id": str(payment.id),
        "clinic_id": str(consultation.clinic_id),
    }
    try:
        payment_link = gateway.create_payment_link(
            amount=float(payment.amount),
            currency=payment.currency or "EUR",
            description=description,
            customer_email=consultation.patient.email if consultation.patient else None,
            metadata=metadata,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo crear el enlace de pago: {e}",
        )

    email_sent = False
    if payload.send_email and consultation.patient and consultation.patient.email:
        try:
            email_service = get_email_service()
            html = (
                f"<p>Hola {consultation.patient.full_name or ''},</p>"
                f"<p>Para pagar tu consulta de <b>{consultation.specialty}</b> "
                f"con {doctor_name} ({float(payment.amount):.2f} €), "
                f"haz clic en el siguiente enlace:</p>"
                f"<p><a href='{payment_link}' style='display:inline-block;padding:10px 20px;"
                f"background:#0d6efd;color:#fff;text-decoration:none;border-radius:4px;'> "
                f"Pagar consulta</a></p>"
                f"<p>El enlace es seguro y no requiere crear una cuenta.</p>"
            )
            email_service._send(
                consultation.patient.email,
                f"Pago de consulta - {consultation.specialty}",
                html,
            )
            email_sent = True
        except Exception:
            # Email failure is non-fatal; the link is still returned
            pass

    return PaymentLinkResponse(
        payment_link=payment_link,
        consultation_id=consultation_id,
        amount=float(payment.amount),
        email_sent=email_sent,
    )


@router.get("/doctor/payments", response_model=list[PaymentWithPatient])
def get_doctor_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
):
    """Get payments for current doctor"""

    # Only professionals can access their own payments
    if not has_perm(current_user, "earnings.own"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view payments"
        )

    # Get payments for consultations assigned to this doctor with patient info
    payments = (
        clinic_scoped(
            db.query(Payment).join(Consultation, Payment.consultation_id == Consultation.id),
            Consultation,
            current_user,
        )
        .filter(
            Consultation.doctor_id == current_user.id,
            or_(Payment.method != "insurance", Payment.method.is_(None)),
        )
        .order_by(Payment.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return payments


@router.get("/consultations", response_model=list[ConsultationWithPayment])
def get_consultations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
):
    """Get consultations for current user"""

    if has_perm(current_user, "earnings.own") and not has_perm(current_user, "consultations.manage"):
        # Doctors see their own consultations
        consultations = (
            clinic_scoped(db.query(Consultation), Consultation, current_user)
            .filter(Consultation.doctor_id == current_user.id)
            .offset(skip)
            .limit(limit)
            .all()
        )
    else:
        # Back-office sees the whole clinic (never other clinics)
        consultations = (
            clinic_scoped(db.query(Consultation), Consultation, current_user)
            .offset(skip)
            .limit(limit)
            .all()
        )

    return consultations


@router.post("/consultations", response_model=ConsultationSchema)
def create_consultation(
    consultation_data: ConsultationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new consultation"""
    if consultation_data.consultation_type == ConsultationType.VIDEO:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    # Verify doctor exists, is a medical professional and belongs to the caller's clinic
    from app.models.membership import ClinicMembership

    doctor = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == current_user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.id == consultation_data.doctor_id,
            User.is_active.is_(True),
        )
        .first()
    )

    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found"
        )

    # Create consultation
    consultation = Consultation(**consultation_data.dict(), clinic_id=doctor.clinic_id)
    db.add(consultation)
    db.commit()
    db.refresh(consultation)

    return consultation


class RegisterPaymentRequest(BaseModel):
    method: PaymentMethod
    invoice_id: int
    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    reference: Optional[str] = Field(default=None, max_length=100)


@router.post("/consultations/{consultation_id}/register-payment", response_model=PaymentWithPatient)
def register_payment(
    consultation_id: int,
    payload: RegisterPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register a full receipt against one issued patient invoice."""

    consultation = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user
    )
    if consultation.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")

    # Check permissions: doctor can only register payment for their own consultations
    if (
        current_user.is_medical_professional
        and consultation.doctor_id != current_user.id
        and not has_perm(current_user, "consultations.manage")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to register payment for this consultation",
        )

    if payload.method == PaymentMethod.INSURANCE:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="La aseguradora no es un pago recibido. Registra el ingreso desde Ingresos de aseguradoras.",
        )

    patient_invoice = db.query(PatientInvoice).filter(
        PatientInvoice.id == payload.invoice_id,
        PatientInvoice.clinic_id == current_user.clinic_id,
        PatientInvoice.consultation_id == consultation_id,
        PatientInvoice.payer_type == "patient",
    ).with_for_update().first()
    if not patient_invoice or patient_invoice.status != "issued":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Selecciona una factura de paciente pendiente de esta consulta")

    # Manual receipts are always recorded against one invoice and must close its
    # remaining balance; partial receipts use the invoice collection workflow.
    payment = db.query(Payment).filter(Payment.consultation_id == consultation_id).first()
    registered_amount = payload.amount if payload.amount is not None else (
        payment.amount if payment else consultation.price
    )
    if Decimal(str(registered_amount or 0)) != Decimal(str(patient_invoice.total)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El importe debe coincidir con el saldo pendiente de la factura")
    payment_status = PaymentStatus.COMPLETED
    if payment:
        payment.method = payload.method
        payment.status = payment_status
        payment.payment_reference = payload.reference
        if payload.amount is not None:
            payment.amount = payload.amount
        payment.completed_at = datetime.utcnow()
    else:
        amount = payload.amount
        if amount is None:
            if consultation.price is None or Decimal(str(consultation.price)) <= 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Se necesita un importe positivo para registrar el pago.",
                )
            amount = Decimal(str(consultation.price))
        payment = Payment(
            consultation_id=consultation_id,
            amount=amount,
            clinic_id=consultation.clinic_id,
            method=payload.method,
            payment_reference=payload.reference,
            currency="EUR",
            status=payment_status,
            completed_at=datetime.utcnow(),
        )
        db.add(payment)

    patient_invoice.status = "paid"
    patient_invoice.paid_at = payment.completed_at or datetime.utcnow()
    patient_invoice.payment_method = payload.method.value
    patient_invoice.payment_reference = payload.reference

    # Mark consultation as confirmed if pending
    if consultation.status == ConsultationStatus.PENDING:
        consultation.status = ConsultationStatus.CONFIRMED

    db.commit()
    db.refresh(payment)

    return payment


@router.put("/consultations/{consultation_id}", response_model=ConsultationSchema)
def update_consultation(
    consultation_id: int,
    consultation_update: ConsultationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update consultation status"""

    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    # Check permissions
    if (
        current_user.is_medical_professional
        and consultation.doctor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this consultation",
        )

    # Update consultation
    update_data = consultation_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(consultation, field, value)

    consultation.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(consultation)

    return consultation
