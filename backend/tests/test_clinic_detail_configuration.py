from decimal import Decimal

from app.models.addon import Addon, ClinicAddon, PlanChangeLog
from app.models.saas import ClinicBilling, ClinicDiscount, ClinicPlanOverride
from app.models.plan import Plan


def _plans(db_session, clinic):
    current = Plan(name="Configuration Starter", monthly_price=29, is_free=False)
    paid = Plan(name="Configuration Professional", monthly_price=59, is_free=False)
    db_session.add_all([current, paid])
    db_session.flush()
    clinic.plan_id = current.id
    clinic.legal_name = "Clínica Original S.L."
    clinic.tax_id = "B12345678"
    clinic.address = "Calle Original 1"
    db_session.add(ClinicBilling(clinic_id=clinic.id, email="billing@example.test"))
    db_session.commit()
    return current, paid


def test_clinic_configuration_saves_commercial_and_fiscal_draft_atomically(
    client, superadmin_auth_headers, db_session, test_clinic
):
    _, paid = _plans(db_session, test_clinic)
    addon = Addon(code="patient_portal", name="Portal de pacientes", monthly_price=19)
    db_session.add(addon)
    db_session.add(ClinicAddon(
        clinic_id=test_clinic.id,
        addon_code=addon.code,
        enabled=False,
        custom_price=None,
        quantity=1,
    ))
    db_session.add(ClinicPlanOverride(clinic_id=test_clinic.id, monthly_price=Decimal("29.00")))
    db_session.commit()

    response = client.put(
        f"/api/v1/platform/clinics/{test_clinic.id}/configuration",
        headers=superadmin_auth_headers,
        json={
            "plan_id": paid.id,
            "billable_workstations": 4,
            "fiscal_data": {
                "legal_name": "Clínica Renovada S.L.",
                "tax_id": "B87654321",
                "address": "Calle Nueva 2, Madrid",
                "email": "facturacion@example.test",
                "invoice_prefix": "CN",
            },
            "addons": [{
                "code": addon.code,
                "enabled": True,
                "custom_price": 15,
                "quantity": 1,
                "expires_at": None,
                "notes": None,
            }],
            "override": {
                "monthly_price": 55,
                "doctors_limit": 6,
                "included_workstations": 4,
                "included_users": 2,
                "excess_doctor_price": 19,
                "excess_workstation_price": 10,
                "excess_user_price": 5,
                "notes": "Acuerdo comercial aprobado",
            },
            "discounts_to_add": [{
                "line_type": "discount",
                "kind": "percent",
                "value": 10,
                "applies_to": "all",
                "reason": "Descuento de bienvenida",
                "invoices": 2,
            }],
        },
    )

    assert response.status_code == 200, response.text
    db_session.refresh(test_clinic)
    assert test_clinic.plan_id == paid.id
    assert test_clinic.billable_workstations == 4
    assert test_clinic.legal_name == "Clínica Renovada S.L."
    assert test_clinic.tax_id == "B87654321"
    assert test_clinic.email == "facturacion@example.test"
    saved_billing = db_session.query(ClinicBilling).filter_by(clinic_id=test_clinic.id).one()
    assert saved_billing.company_name == "Clínica Renovada S.L."
    assert saved_billing.vat_name == "B87654321"
    assert saved_billing.address == "Calle Nueva 2, Madrid"
    assert saved_billing.email == "facturacion@example.test"

    saved_addon = db_session.query(ClinicAddon).filter_by(
        clinic_id=test_clinic.id, addon_code=addon.code,
    ).one()
    assert saved_addon.enabled is True
    assert saved_addon.custom_price == Decimal("15")
    override = db_session.query(ClinicPlanOverride).filter_by(clinic_id=test_clinic.id).one()
    assert override.monthly_price == Decimal("55")
    assert override.notes == "Acuerdo comercial aprobado"
    discount = db_session.query(ClinicDiscount).filter_by(clinic_id=test_clinic.id).one()
    assert discount.value == Decimal("10")
    assert discount.remaining_uses == 2
    assert db_session.query(PlanChangeLog).filter_by(clinic_id=test_clinic.id).count() >= 4


def test_clinic_configuration_rejects_paid_plan_without_fiscal_data_without_partial_changes(
    client, superadmin_auth_headers, db_session, test_clinic
):
    current, paid = _plans(db_session, test_clinic)
    test_clinic.legal_name = None
    db_session.commit()

    response = client.put(
        f"/api/v1/platform/clinics/{test_clinic.id}/configuration",
        headers=superadmin_auth_headers,
        json={
            "plan_id": paid.id,
            "billable_workstations": 8,
            "fiscal_data": {"tax_id": "B87654321", "address": "Calle Nueva 2"},
        },
    )

    assert response.status_code == 422
    db_session.refresh(test_clinic)
    assert test_clinic.plan_id == current.id
    assert test_clinic.billable_workstations == 2