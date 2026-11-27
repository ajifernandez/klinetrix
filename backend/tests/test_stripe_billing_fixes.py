import asyncio

from app.api.payments import handle_payment_intent_failed
from app.api.webhooks import _handle_checkout_session_completed
from app.models.consultation import ConsultationStatus, PaymentStatus
from app.models.saas import ClinicBilling
from app.services.gateway import FakeGateway, set_gateway


def test_setup_checkout_stores_payment_method_not_setup_intent(db_session, test_clinic):
    db_session.add(ClinicBilling(clinic_id=test_clinic.id, stripe_customer_id="cus_1"))
    db_session.commit()
    set_gateway(FakeGateway())
    try:
        _handle_checkout_session_completed(
            db_session, {"id": "cs_1", "mode": "setup", "customer": "cus_1", "setup_intent": "seti_1"}
        )
    finally:
        set_gateway(None)
    b = db_session.query(ClinicBilling).filter_by(clinic_id=test_clinic.id).one()
    assert b.payment_method_id == "pm_fake_4242"
    assert b.card_last4 == "4242"


def test_failed_payment_intent_does_not_cancel_consultation(db_session, test_consultation, test_payment):
    test_payment.stripe_payment_intent_id = "pi_x"
    db_session.commit()
    asyncio.run(handle_payment_intent_failed({"id": "pi_x"}, db_session))
    db_session.refresh(test_payment)
    db_session.refresh(test_consultation)
    assert test_payment.status == PaymentStatus.FAILED
    assert test_consultation.status != ConsultationStatus.CANCELLED


def test_register_payment_rejects_non_positive_amount(client, auth_headers, test_consultation):
    r = client.post(
        f"/api/v1/payments/consultations/{test_consultation.id}/register-payment",
        json={"method": "cash", "amount": -5}, headers=auth_headers,
    )
    assert r.status_code == 422
