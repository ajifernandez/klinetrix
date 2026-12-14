from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.api.webhooks import _handle_invoice_payment_failed
from app.api.billing import archive_clinic, reactivate_clinic, restore_clinic, suspend_clinic
from app.api.platform import overview
from app.models.clinic import Clinic
from app.models.plan import Invoice
from app.models.saas import ClinicBilling
from app.services import saas_billing
from app.services.billing import check_overdue_invoices
from app.services.gateway import ChargeResult, set_gateway


class DecliningGateway:
    def __init__(self):
        self.idempotency_keys = []

    def charge(self, **kwargs):
        self.idempotency_keys.append(kwargs["idempotency_key"])
        return ChargeResult(False, f"pi_failed_{len(self.idempotency_keys)}", "card declined")


@pytest.mark.parametrize("has_card", [True, False])
def test_four_failed_attempts_suspend_the_clinic(db_session, monkeypatch, has_card):
    now = datetime.utcnow() + timedelta(minutes=1)
    clinic = Clinic(name="Grace Test", status="active")
    db_session.add(clinic)
    db_session.flush()
    db_session.add(ClinicBilling(
        clinic_id=clinic.id,
        stripe_customer_id="cus_test" if has_card else None,
        payment_method_id="pm_test" if has_card else None,
        card_last4="4242" if has_card else None,
    ))
    invoice = Invoice(
        clinic_id=clinic.id,
        month=now.strftime("%Y-%m"),
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="sent",
        due_date=now + timedelta(days=10),
    )
    db_session.add(invoice)
    db_session.commit()

    gateway = DecliningGateway()
    set_gateway(gateway)
    monkeypatch.setattr(saas_billing, "_dunning", lambda *_args: None)
    daily_results = []
    try:
        for day in range(4):
            daily_results.append(saas_billing.run_billing(db_session, invoice.month, now=now + timedelta(days=day)))
    finally:
        set_gateway(None)

    db_session.refresh(clinic)
    db_session.refresh(invoice)
    assert invoice.payment_attempts == 4, daily_results
    assert invoice.status == "lost"
    assert clinic.status == "suspended"
    assert clinic.read_only_until is None
    assert clinic.suspension_reason.startswith("Bloqueo automático tras 4 intentos fallidos")
    assert clinic.payment_failures == 1
    assert gateway.idempotency_keys == (
        [f"inv{invoice.id}-att1", f"inv{invoice.id}-att2", f"inv{invoice.id}-att3", f"inv{invoice.id}-att4"]
        if has_card else []
    )


def test_stripe_invoice_failure_does_not_suspend_immediately(db_session):
    clinic = Clinic(name="Webhook Grace Test", status="active")
    db_session.add(clinic)
    db_session.flush()
    invoice = Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="sent",
        due_date=datetime.utcnow() + timedelta(days=10),
    )
    db_session.add(invoice)
    db_session.commit()

    _handle_invoice_payment_failed(db_session, {
        "metadata": {"clinic_id": str(clinic.id), "invoice_id": str(invoice.id)},
        "attempt_count": 1,
    })

    db_session.refresh(clinic)
    db_session.refresh(invoice)
    assert clinic.status == "active"
    assert clinic.read_only_until is None
    assert invoice.status == "sent"


def test_read_only_middleware_blocks_mutations_and_expires_to_suspension(client, db_session):
    clinic = Clinic(
        name="Read Only Test",
        status="active",
        read_only_until=datetime.utcnow() + timedelta(hours=12),
    )
    db_session.add(clinic)
    db_session.commit()
    clinic_id = clinic.id
    headers = {"X-Clinic-Id": str(clinic_id)}

    blocked = client.post("/api/v1/not-a-real-clinical-write", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["access_mode"] == "read_only"

    readable = client.get("/api/v1/not-a-real-read", headers=headers)
    assert readable.status_code == 404

    billing = client.post("/api/v1/clinic/billing/card/demo-setup", headers=headers)
    assert not (billing.status_code == 403 and billing.json().get("access_mode") == "read_only")

    clinic.read_only_until = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()
    expired = client.get("/api/v1/not-a-real-read", headers=headers)
    assert expired.status_code == 403
    db_session.refresh(clinic)
    assert clinic.status == "suspended"


def test_read_only_middleware_ignores_path_in_host_header(client, db_session):
    clinic = Clinic(
        name="Host Header Test",
        status="active",
        read_only_until=datetime.utcnow() + timedelta(hours=12),
    )
    db_session.add(clinic)
    db_session.commit()

    response = client.post(
        "/api/v1/not-a-real-clinical-write",
        headers={
            "X-Clinic-Id": str(clinic.id),
            "Host": "example.test/api/v1/clinic/subscription",
        },
    )

    assert response.status_code == 403
    assert response.json()["access_mode"] == "read_only"


def test_read_only_grace_can_be_cleared_after_all_invoices_are_paid(db_session):
    clinic = Clinic(
        name="Recovered Clinic",
        status="active",
        read_only_until=datetime.utcnow() + timedelta(hours=12),
    )
    db_session.add(clinic)
    db_session.flush()
    invoice = Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="lost",
        due_date=datetime.utcnow(),
    )
    db_session.add(invoice)
    db_session.commit()

    assert saas_billing.reactivate_if_clear(db_session, clinic.id) is False
    invoice.status = "paid"
    db_session.commit()
    assert saas_billing.reactivate_if_clear(db_session, clinic.id) is True
    db_session.refresh(clinic)
    assert clinic.status == "active"
    assert clinic.read_only_until is None


def test_auto_suspension_clears_after_all_unpaid_invoices_are_paid(db_session):
    clinic = Clinic(
        name="Auto-suspended Clinic",
        status="suspended",
        suspension_reason="Bloqueo automático tras 4 intentos fallidos",
    )
    db_session.add(clinic)
    db_session.flush()
    invoice = Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="lost",
        due_date=datetime.utcnow(),
    )
    db_session.add(invoice)
    db_session.commit()

    assert saas_billing.reactivate_if_clear(db_session, clinic.id) is False
    invoice.status = "paid"
    db_session.commit()
    assert saas_billing.reactivate_if_clear(db_session, clinic.id) is True
    db_session.refresh(clinic)
    assert clinic.status == "active"
    assert clinic.suspension_reason is None


def test_manual_block_is_not_cleared_by_payment_automation(db_session):
    clinic = Clinic(name="Manual Block Clinic", status="active")
    db_session.add(clinic)
    db_session.commit()

    suspend_clinic(clinic.id, "Revisión administrativa", db_session, None)

    db_session.refresh(clinic)
    assert clinic.status == "suspended"
    assert clinic.suspension_reason.startswith(saas_billing.MANUAL_SUSPENSION_PREFIX)
    assert saas_billing.reactivate_if_clear(db_session, clinic.id) is False

    reactivate_clinic(clinic.id, db_session, None)
    db_session.refresh(clinic)
    assert clinic.status == "active"
    assert clinic.suspension_reason is None


def test_archive_is_reversible_and_blocks_tenant_requests(client, db_session):
    clinic = Clinic(name="Archived Clinic", status="active")
    db_session.add(clinic)
    db_session.flush()
    invoice = Invoice(
        clinic_id=clinic.id,
        month=datetime.utcnow().strftime("%Y-%m"),
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="sent",
        due_date=datetime.utcnow() + timedelta(days=10),
    )
    db_session.add(invoice)
    db_session.commit()

    archived = archive_clinic(clinic.id, "Baja solicitada", db_session, None)
    assert archived["is_active"] is False
    db_session.refresh(clinic)
    assert clinic.is_active is False
    assert saas_billing.billing_access_mode(clinic) == "archived"
    result = saas_billing.run_billing(db_session, invoice.month)
    db_session.refresh(invoice)
    assert invoice.payment_attempts == 0
    assert result["failed"] == 0

    blocked = client.get("/api/v1/not-a-real-read", headers={"X-Clinic-Id": str(clinic.id)})
    assert blocked.status_code == 403
    assert blocked.json()["access_mode"] == "archived"

    restored = restore_clinic(clinic.id, db_session, None)
    assert restored["is_active"] is True
    db_session.refresh(clinic)
    assert clinic.is_active is True
    assert clinic.status == "active"


def test_superadmin_cannot_manually_reactivate_with_unpaid_invoices(db_session):
    clinic = Clinic(name="Unpaid Clinic", status="suspended")
    db_session.add(clinic)
    db_session.flush()
    db_session.add(Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="lost",
        due_date=datetime.utcnow(),
    ))
    db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        reactivate_clinic(clinic.id, db_session, None)

    assert exc_info.value.status_code == 409


def test_legacy_overdue_check_does_not_suspend_before_retry_policy(db_session):
    clinic = Clinic(name="Overdue Clinic", status="active", payment_failures=3)
    db_session.add(clinic)
    db_session.flush()
    invoice = Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="sent",
        due_date=datetime.utcnow() - timedelta(days=1),
    )
    db_session.add(invoice)
    db_session.commit()

    assert check_overdue_invoices(db_session, max_failures=1) == []
    db_session.refresh(clinic)
    db_session.refresh(invoice)
    assert clinic.status == "active"
    assert invoice.status == "overdue"


def test_superadmin_overview_counts_lost_invoices_as_unpaid(db_session):
    clinic = Clinic(name="Lost Invoice Clinic", status="active")
    db_session.add(clinic)
    db_session.flush()
    db_session.add(Invoice(
        clinic_id=clinic.id,
        month="2026-11",
        plan_base_price=Decimal("29.00"),
        total_amount=Decimal("29.00"),
        status="lost",
        due_date=datetime.utcnow(),
    ))
    db_session.commit()

    assert overview(db_session, object())["unpaid"] == 29.0
