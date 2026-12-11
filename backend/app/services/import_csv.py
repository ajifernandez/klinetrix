"""CSV import service for patients and consultations.

Allows clinics to migrate data from other systems by uploading CSV files.
"""
import csv
import io
import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.models.consultation import Consultation
from app.models.user import Patient, User
from app.services import patients as patient_svc

logger = logging.getLogger(__name__)

PATIENT_CSV_HEADERS = ["nombre", "email", "telefono", "dni", "direccion"]
CONSULTATION_CSV_HEADERS = ["email_paciente", "doctor", "fecha", "tipo", "motivo", "observaciones"]


def import_patients(db: Session, clinic: Clinic, csv_content: bytes) -> dict:
    """Import patients from CSV. Returns stats dict.

    Expected CSV columns: nombre, email, telefono, dni, direccion
    (first row is header; columns are case-insensitive)
    """
    text = csv_content.decode("utf-8-sig")  # handle BOM
    reader = csv.DictReader(io.StringIO(text))

    created = 0
    skipped = 0
    errors: list[str] = []

    for i, row in enumerate(reader, start=2):  # row 2+ (1 is header)
        try:
            name = (row.get("nombre") or "").strip()
            email = (row.get("email") or "").strip().lower()
            if not name:
                errors.append(f"Fila {i}: nombre vacío, omitida")
                skipped += 1
                continue

            # Same identity rule as online booking: one patient per email within a clinic
            if email and patient_svc.find_by_email(db, clinic.id, email):
                errors.append(f"Fila {i}: ya existe un paciente con el email {email}, omitida")
                skipped += 1
                continue

            with db.begin_nested():  # a bad row rolls back only itself
                patient = Patient(
                    full_name=name,
                    email=email or None,
                    phone=(row.get("telefono") or "").strip() or None,
                    tax_id=(row.get("dni") or "").strip() or None,
                    address=(row.get("direccion") or "").strip() or None,
                    clinic_id=clinic.id,
                )
                db.add(patient)
                db.flush()
            created += 1
        except Exception as exc:
            errors.append(f"Fila {i}: {exc}")
            skipped += 1
            if len(errors) > 50:
                errors.append("... límite de errores alcanzado")
                break

    db.commit()
    logger.info("Imported %d patients for clinic %d (%d skipped)", created, clinic.id, skipped)
    return {"created": created, "skipped": skipped, "errors": errors}


def import_consultations(db: Session, clinic: Clinic, csv_content: bytes) -> dict:
    """Import consultations from CSV. Returns stats dict.

    Expected CSV columns: email_paciente, doctor, fecha, tipo, motivo, observaciones
    - email_paciente: matches patient by email
    - doctor: matches doctor by email or name
    - fecha: ISO format (YYYY-MM-DD or YYYY-MM-DD HH:MM)
    - tipo: presencial, telefonica
    - motivo: free text
    - observaciones: free text
    """
    text = csv_content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    created = 0
    skipped = 0
    errors: list[str] = []

    for i, row in enumerate(reader, start=2):
        try:
            patient_email = (row.get("email_paciente") or "").strip().lower()
            doctor_ident = (row.get("doctor") or "").strip()
            fecha = (row.get("fecha") or "").strip()
            tipo = (row.get("tipo") or "presencial").strip().lower()
            motivo = (row.get("motivo") or "").strip()
            obs = (row.get("observaciones") or "").strip()

            if not patient_email:
                errors.append(f"Fila {i}: email_paciente vacío, omitida")
                skipped += 1
                continue

            if tipo == "video":
                errors.append(f"Fila {i}: las videoconsultas no están disponibles para clínicas, omitida")
                skipped += 1
                continue

            # Find patient
            patient = db.query(Patient).filter(
                Patient.clinic_id == clinic.id,
                Patient.email.isnot(None)
            ).all()
            patient = next((p for p in patient if p.email == patient_email), None)
            if not patient:
                errors.append(f"Fila {i}: paciente {patient_email} no encontrado, omitida")
                skipped += 1
                continue

            # Find doctor
            doctor = (
                db.query(User)
                .join(ClinicMembership, ClinicMembership.user_id == User.id)
                .filter(
                    ClinicMembership.clinic_id == clinic.id,
                    ClinicMembership.status == "active",
                    ClinicMembership.role.in_(["specialist", "medical_admin"]) | ClinicMembership.is_medical_professional.is_(True),
                    User.is_active.is_(True),
                )
                .all()
            )
            doctor = next((d for d in doctor if d.email == doctor_ident or (d.full_name and d.full_name.lower() == doctor_ident.lower())), None)
            if not doctor:
                errors.append(f"Fila {i}: doctor {doctor_ident} no encontrado, omitida")
                skipped += 1
                continue

            # Parse date
            try:
                scheduled_at = datetime.fromisoformat(fecha)
            except ValueError:
                errors.append(f"Fila {i}: fecha inválida '{fecha}', omitida")
                skipped += 1
                continue

            consultation_type = "phone" if tipo in {"telefonica", "telefónica", "phone"} else "in_person"

            consultation = Consultation(
                patient_id=patient.id,
                doctor_id=doctor.id,
                clinic_id=clinic.id,
                scheduled_at=scheduled_at,
                consultation_type=consultation_type,
                status="completed",
                notes=obs or motivo or None,
                created_at=datetime.utcnow(),
            )
            db.add(consultation)
            db.flush()
            created += 1
        except Exception as exc:
            db.rollback()
            errors.append(f"Fila {i}: {exc}")
            skipped += 1
            if len(errors) > 50:
                errors.append("... límite de errores alcanzado")
                break

    db.commit()
    logger.info("Imported %d consultations for clinic %d (%d skipped)", created, clinic.id, skipped)
    return {"created": created, "skipped": skipped, "errors": errors}


def get_patient_csv_template() -> str:
    """Return a CSV template string for patient import."""
    return (
        "nombre,email,telefono,dni,direccion\n"
        "Juan Pérez,juan@ejemplo.com,600111222,12345678A,Calle Mayor 1\n"
        "María López,maria@ejemplo.com,600333444,87654321B,Plaza España 5\n"
    )


def get_consultation_csv_template() -> str:
    """Return a CSV template string for consultation import."""
    return (
        "email_paciente,doctor,fecha,tipo,motivo,observaciones\n"
        "juan@ejemplo.com,dr.garcia@clinica.com,2025-01-15 10:00,presencial,Revisión HTA,Tensión controlada\n"
        "maria@ejemplo.com,dr.garcia@clinica.com,2025-01-16 11:30,presencial,Seguimiento post-operatorio,Recuperación buena\n"
    )
