from datetime import datetime

from sqlalchemy.orm import Session

from app.models.consent import PatientConsent
from app.models.diagnostics import DiagnosticOrder, DiagnosticResult
from app.models.user import Patient, User


def seed_diagnostic_example(
    db: Session,
    clinic_id: int,
    patient: Patient,
    doctor: User,
    requested_at: datetime,
    performed_at: datetime,
    index: int = 0,
) -> DiagnosticOrder:
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.clinic_id == clinic_id,
            PatientConsent.patient_id == patient.id,
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        )
        .first()
    )
    if consent is None:
        db.add(PatientConsent(
            clinic_id=clinic_id,
            patient_id=patient.id,
            consent_type="data_processing",
            version="1.0",
            is_active=True,
            consented_at=datetime.utcnow(),
            notes="Consentimiento de demostración para paciente ficticio",
        ))

    order = DiagnosticOrder(
        clinic_id=clinic_id,
        patient_id=patient.id,
        test_code=f"DEMO-{index + 1:03d}",
        test_name="Prueba ambulatoria de demostración",
        indication="Solicitud sintética; no corresponde a una indicación clínica real.",
        status="completed",
        requested_at=requested_at,
        created_by_id=doctor.id,
    )
    db.add(order)
    db.flush()
    db.add(DiagnosticResult(
        clinic_id=clinic_id,
        patient_id=patient.id,
        order_id=order.id,
        performed_at=performed_at,
        result_summary="Resultado sintético de demostración; requiere valoración profesional.",
        structured_values=[{
            "label": "Resultado de ejemplo",
            "value": "Valor cualitativo sintético",
            "unit": None,
        }],
        source="manual",
        provenance="Dato ficticio de demostración, registrado manualmente.",
        created_by_id=doctor.id,
    ))
    return order