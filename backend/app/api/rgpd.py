"""RGPD compliance API: audit logs, consent management, data export, right to be forgotten."""
import io
import json
import secrets
import zipfile
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.localization import format_date, normalize_language, translate
from app.features.identity.dependencies import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.consent import PatientConsent
from app.models.user import Patient, User
from app.models.consultation import Consultation
from app.models.history import ClinicalRecord
from app.services.audit import log_access, get_patient_audit_logs, get_clinic_audit_logs, purge_old_logs

router = APIRouter()

# Deletion confirmation tokens stored in RedisStore (shared across replicas) with fallback to memory.
DELETE_TOKEN_EXPIRY_MINUTES = 15
_DELETE_TOKEN_KEY_PREFIX = "rgpd_delete:"


class DeleteRequestResponse(BaseModel):
    token: str
    expires_at: str
    patient_id: int
    message: str


class DeleteConfirmBody(BaseModel):
    token: str


# --- Audit Log Endpoints ---


def _parse_audit_date(value: str, *, end: bool = False) -> tuple[datetime, bool]:
    try:
        if len(value) == 10:
            parsed_date = date.fromisoformat(value)
            if end:
                parsed_date += timedelta(days=1)
            return datetime.combine(parsed_date, datetime.min.time()), end
        parsed_datetime = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed_datetime.tzinfo is not None:
            parsed_datetime = parsed_datetime.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed_datetime, False
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fechas de auditoría inválidas; usa formato ISO-8601.",
        ) from exc


@router.get("/audit/logs")
def get_audit_logs(
    patient_id: Optional[int] = Query(None, ge=1, description="Filter by patient"),
    clinic_id: Optional[int] = Query(None, ge=1, description="Filter by clinic"),
    action: Optional[str] = Query(None, max_length=50, description="Filter by action"),
    resource_type: Optional[str] = Query(None, max_length=50, description="Filter by resource type"),
    from_date: Optional[str] = Query(None, description="Filter from date (ISO)"),
    to_date: Optional[str] = Query(None, description="Filter through date (ISO, inclusive)"),
    search: Optional[str] = Query(None, alias="q", max_length=200, description="Search audit log content"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    include_total: bool = Query(False, description="Return a paginated envelope with total count"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get audit logs. Requires admin role."""
    if not has_perm(current_user, "audit.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if not current_user.is_superuser:
        if current_user.clinic_id is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Clinic access required")
        clinic_id = current_user.clinic_id  # tenants can only read their own clinic's logs
        if patient_id is not None:
            ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    query = db.query(AuditLog)
    if clinic_id is not None:
        query = query.filter(AuditLog.clinic_id == clinic_id)
    elif not current_user.is_superuser and patient_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Must specify patient_id or clinic_id")
    if patient_id is not None:
        query = query.filter(AuditLog.patient_id == patient_id)

    if action:
        query = query.filter(AuditLog.action == action)
    if resource_type:
        query = query.filter(AuditLog.resource_type == resource_type)
    start = _parse_audit_date(from_date)[0] if from_date else None
    end, exclusive = _parse_audit_date(to_date, end=True) if to_date else (None, False)
    if start is not None and end is not None and end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La fecha final debe ser igual o posterior a la fecha inicial.",
        )
    if start is not None:
        query = query.filter(AuditLog.created_at >= start)
    if end is not None:
        query = query.filter(AuditLog.created_at < end if exclusive else AuditLog.created_at <= end)
    if search and search.strip():
        search_term = f"%{search.strip()}%"
        query = query.filter(or_(
            AuditLog.user_email.ilike(search_term),
            AuditLog.action.ilike(search_term),
            AuditLog.resource_type.ilike(search_term),
            cast(AuditLog.resource_id, String).ilike(search_term),
            cast(AuditLog.patient_id, String).ilike(search_term),
            cast(AuditLog.clinic_id, String).ilike(search_term),
            cast(AuditLog.support_access_session_id, String).ilike(search_term),
            AuditLog.details.ilike(search_term),
        ))

    total = query.count() if include_total else None
    logs = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset).all()

    items = [
        {
            "id": log.id,
            "user_id": log.user_id,
            "user_email": log.user_email,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "patient_id": log.patient_id,
            "clinic_id": log.clinic_id,
            "support_access_session_id": log.support_access_session_id,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "details": log.details,
        }
        for log in logs
    ]
    if include_total:
        return {"items": items, "total": total, "limit": limit, "offset": offset}
    return items


@router.get("/audit/patient/{patient_id}")
def get_patient_audit_logs_endpoint(
    patient_id: int,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get audit logs for a specific patient. Available to authorized users."""
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    logs = get_patient_audit_logs(db, patient_id, limit, offset)
    return [
        {
            "id": log.id,
            "user_email": log.user_email,
            "action": log.action,
            "resource_type": log.resource_type,
            "support_access_session_id": log.support_access_session_id,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "ip_address": log.ip_address,
            "details": log.details,
        }
        for log in logs
    ]


@router.post("/audit/purge")
def purge_old_audit_logs(
    retention_days: int = Query(365, ge=30, le=2555),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Purge audit logs older than retention period. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    count = purge_old_logs(db, retention_days)
    return {"purged": count, "retention_days": retention_days}


# --- Consent Endpoints ---

class ConsentBody(BaseModel):
    signature: str | None = Field(None, max_length=400_000)  # PNG data URL drawn by the patient


@router.post("/consent/{patient_id}")
def record_consent(
    patient_id: int,
    request: Request,
    body: ConsentBody | None = None,
    consent_type: str = Query("data_processing"),
    version: str = Query("1.0"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record patient consent. Patient or authorized staff can create consent."""
    if not (has_perm(current_user, "patients.write") or has_perm(current_user, "clinical.write")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    language = normalize_language(patient.preferred_language)
    if consent_type == "video_consultation":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    consent = PatientConsent(
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        consent_type=consent_type,
        version=version,
        is_active=True,
        consented_at=datetime.utcnow(),
        ip_address=request.client.host if request.client else None,
        signature=body.signature if body and (body.signature or "").startswith("data:image/png;base64,") else None,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    # Log the consent
    log_access(
        db, "CREATE_CONSENT", "PatientConsent", consent.id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        details=f"Consent type: {consent_type}, version: {version}",
        request=request
    )

    return {"id": consent.id, "consented_at": consent.consented_at.isoformat(), "version": consent.version}


@router.post("/consent/{patient_id}/revoke")
def revoke_consent(
    patient_id: int,
    request: Request,
    consent_type: str = Query("data_processing"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke patient consent."""
    if not (has_perm(current_user, "patients.write") or has_perm(current_user, "clinical.write")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.patient_id == patient_id,
            PatientConsent.consent_type == consent_type,
            PatientConsent.is_active.is_(True),
        )
        .order_by(PatientConsent.consented_at.desc())
        .first()
    )
    if not consent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active consent not found")

    consent.is_active = False
    consent.revoked_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "REVOKE_CONSENT", "PatientConsent", consent.id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details=f"Consent type: {consent_type} revoked",
        request=request
    )

    return {"revoked": True, "revoked_at": consent.revoked_at.isoformat()}


@router.get("/consent/{patient_id}")
def get_patient_consents(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all consents for a patient."""
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    consents = db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id,
    ).order_by(PatientConsent.consented_at.desc()).all()

    return [
        {
            "id": c.id,
            "consent_type": c.consent_type,
            "version": c.version,
            "is_active": c.is_active,
            "consented_at": c.consented_at.isoformat() if c.consented_at else None,
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            "signed": bool(c.signature),
        }
        for c in consents
    ]


@router.get("/consent/{patient_id}/check")
def check_consent(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Check if a patient has active data_processing consent. Returns consent status and details."""
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.patient_id == patient_id,
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        )
        .order_by(PatientConsent.consented_at.desc())
        .first()
    )

    return {
        "patient_id": patient_id,
        "has_consent": consent is not None,
        "consent": {
            "id": consent.id,
            "version": consent.version,
            "consented_at": consent.consented_at.isoformat() if consent and consent.consented_at else None,
            "signed": bool(consent.signature) if consent else False,
        } if consent else None,
    }


# --- Data Export (Portability) ---

@router.get("/export/{patient_id}")
def export_patient_data(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export all patient data in JSON format (data portability right)."""
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Authorize: authorized staff
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    consultations = db.query(Consultation).filter(
        Consultation.patient_id == patient_id
    ).all()

    records = db.query(ClinicalRecord).filter(
        ClinicalRecord.patient_id == patient_id
    ).all()

    consents = db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id
    ).all()

    export_data = {
        "export_date": datetime.utcnow().isoformat(),
        "patient": {
            "id": patient.id,
            "full_name": patient.full_name,
            "email": patient.email,
            "phone": patient.phone,
            "phone_secondary": patient.phone_secondary,
            "email_delivery_status": patient.email_delivery_status,
            "email_bounced_at": _safe_iso(patient.email_bounced_at),
            "email_complained_at": _safe_iso(patient.email_complained_at),
            "email_suppressed_at": _safe_iso(patient.email_suppressed_at),
            "email_suppression_reason": patient.email_suppression_reason,
            "email_is_suppressed": patient.email_is_suppressed,
            "created_at": patient.created_at.isoformat() if patient.created_at else None,
        },
        "consultations": [
            {
                "id": c.id,
                "specialty": c.specialty,
                "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
                "status": c.status,
                "reason": c.reason_for_visit,
                "notes": c.notes,
            }
            for c in consultations
        ],
        "clinical_records": [
            {
                "id": r.id,
                "chief_complaint": r.chief_complaint,
                "assessment": r.assessment,
                "plan": r.plan,
                "medications": r.medications,
                "allergies": r.allergies,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "consents": [
            {
                "type": c.consent_type,
                "version": c.version,
                "is_active": c.is_active,
                "consented_at": c.consented_at.isoformat() if c.consented_at else None,
            }
            for c in consents
        ],
    }

    log_access(
        db, "EXPORT_DATA", "Patient", patient_id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details="Full data export requested",
        request=request
    )

    return export_data


def _safe_iso(dt):
    """Safely format a datetime as ISO string."""
    return dt.isoformat() if dt else None


def _build_patient_json(patient, consultations, records, consents, prescriptions, invoices, insurances, payments):
    """Build a comprehensive JSON structure for patient data export."""
    return {
        "export_metadata": {
            "format_version": "1.0",
            "export_date": datetime.utcnow().isoformat(),
            "legal_basis": "RGPD Art. 20 — Derecho de portabilidad de datos",
        },
        "paciente": {
            "id": patient.id,
            "nombre_completo": patient.full_name,
            "email": patient.email,
            "telefono": patient.phone,
            "telefono_secundario": patient.phone_secondary,
            "estado_entrega_email": patient.email_delivery_status,
            "email_rebotado_en": _safe_iso(patient.email_bounced_at),
            "email_queja_en": _safe_iso(patient.email_complained_at),
            "email_suprimido_en": _safe_iso(patient.email_suppressed_at),
            "email_motivo_supresion": patient.email_suppression_reason,
            "email_suprimido": patient.email_is_suppressed,
            "fecha_nacimiento": patient.date_of_birth.isoformat() if hasattr(patient, "date_of_birth") and patient.date_of_birth else None,
            "direccion": patient.address,
            "nif_nie": patient.tax_id,
            "fecha_registro": _safe_iso(patient.created_at),
        },
        "consultas": [
            {
                "id": c.id,
                "especialidad": c.specialty,
                "tipo": c.consultation_type,
                "programada_para": _safe_iso(c.scheduled_at),
                "estado": c.status,
                "motivo": c.reason_for_visit,
                "notas": c.notes,
                "precio": str(c.price) if c.price else None,
                "inicio": _safe_iso(c.started_at),
                "fin": _safe_iso(c.ended_at),
                "medico_id": c.doctor_id,
            }
            for c in consultations
        ],
        "historia_clinica": [
            {
                "id": r.id,
                "motivo_consulta": r.chief_complaint,
                "antecedentes": r.background,
                "diagnostico": r.assessment,
                "plan": r.plan,
                "alergias": r.allergies,
                "medicamentos_actuales": r.medications,
                "campos_personalizados": r.custom_fields,
                "autor_id": r.author_id,
                "fecha_creacion": _safe_iso(r.created_at),
            }
            for r in records
        ],
        "recetas": [
            {
                "id": p.id,
                "consulta_id": p.consultation_id,
                "diagnostico": p.diagnosis,
                "notas": p.notes,
                "fecha": p.prescription_date.isoformat() if p.prescription_date else None,
                "estado": p.status,
                "medico_id": p.doctor_id,
                "items": [
                    {
                        "medicamento": item.medication_name,
                        "dosis": item.dosage,
                        "frecuencia": item.frequency,
                        "duracion": item.duration,
                        "via": item.route,
                        "indicaciones": item.instructions,
                    }
                    for item in p.items
                ],
            }
            for p in prescriptions
        ],
        "facturas": [
            {
                "id": inv.id,
                "numero": inv.number,
                "fecha_emision": inv.issue_date.isoformat() if inv.issue_date else None,
                "fecha_vencimiento": inv.due_date.isoformat() if inv.due_date else None,
                "tipo_pagador": inv.payer_type,
                "subtotal": str(inv.subtotal),
                "impuestos": str(inv.tax_total),
                "total": str(inv.total),
                "moneda": inv.currency,
                "estado": inv.status,
                "pagada_en": _safe_iso(inv.paid_at),
                "metodo_pago": inv.payment_method,
                "notas": inv.notes,
                "lineas": [
                    {
                        "descripcion": line.description,
                        "cantidad": str(line.quantity),
                        "precio_unitario": str(line.unit_price),
                        "iva_pct": str(line.tax_pct),
                    }
                    for line in inv.lines
                ],
            }
            for inv in invoices
        ],
        "consentimientos": [
            {
                "id": c.id,
                "tipo": c.consent_type,
                "version": c.version,
                "activo": c.is_active,
                "consentido_en": _safe_iso(c.consented_at),
                "revocado_en": _safe_iso(c.revoked_at),
                "ip": c.ip_address,
                "firmado": bool(c.signature),
            }
            for c in consents
        ],
        "seguros": [
            {
                "id": ins.id,
                "aseguradora": ins.provider_name,
                "numero_póliza": ins.policy_number,
                "numero_grupo": ins.group_number,
                "cobertura_pct": str(ins.coverage_percentage),
                "copago": str(ins.copay_amount) if ins.copay_amount else None,
                "activo": ins.is_active,
                "vigencia_desde": ins.start_date.isoformat() if ins.start_date else None,
                "vigencia_hasta": ins.end_date.isoformat() if ins.end_date else None,
                "notas": ins.notes,
            }
            for ins in insurances
        ],
        "pagos": [
            {
                "id": pay.id,
                "consulta_id": pay.consultation_id,
                "monto": str(pay.amount),
                "moneda": pay.currency,
                "estado": pay.status,
                "metodo": pay.method,
                "completado_en": _safe_iso(pay.completed_at),
                "fecha_creacion": _safe_iso(pay.created_at),
            }
            for pay in payments
        ],
    }


@router.get("/patient/{patient_id}/export-zip")
def export_patient_data_zip(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export all patient data as a ZIP archive (RGPD data portability right).

    The ZIP contains:
    - datos_paciente.json: structured JSON with all patient data
    - pdfs/historia_clinica.pdf: complete clinical history
    - pdfs/consulta_*.pdf: individual consultation reports
    - pdfs/receta_*.pdf: individual prescriptions
    """
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Authorize: patient themselves or authorized staff
    if current_user.id != patient_id and not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado para exportar estos datos")

    # Query all related data
    consultations = db.query(Consultation).filter(Consultation.patient_id == patient_id).all()
    records = db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id).all()
    consents = db.query(PatientConsent).filter(PatientConsent.patient_id == patient_id).all()

    # Prescriptions
    from app.models.prescription import Prescription
    prescriptions = db.query(Prescription).filter(Prescription.patient_id == patient_id).all()

    # Invoices
    from app.models.clinic_ops import PatientInvoice
    invoices = db.query(PatientInvoice).filter(PatientInvoice.patient_id == patient_id).all()

    # Insurances
    from app.models.insurance import Insurance
    insurances = db.query(Insurance).filter(Insurance.patient_id == patient_id).all()

    # Payments
    from app.models.consultation import Payment
    payment_consultation_ids = [c.id for c in consultations]
    payments = []
    if payment_consultation_ids:
        payments = db.query(Payment).filter(Payment.consultation_id.in_(payment_consultation_ids)).all()

    # Build JSON data
    json_data = _build_patient_json(
        patient, consultations, records, consents, prescriptions, invoices, insurances, payments
    )
    json_bytes = json.dumps(json_data, ensure_ascii=False, indent=2).encode("utf-8")

    # Build ZIP archive
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Always include the JSON data file
        zf.writestr("datos_paciente.json", json_bytes)

        # Generate PDFs
        pdf_files = []

        # 1. Clinical history PDF
        try:
            from app.api.pdf_clinica import _generate_patient_history_pdf
            clinic = current_user.clinic
            history_pdf = _generate_patient_history_pdf(patient, records, clinic)
            pdf_files.append(("pdfs/historia_clinica.pdf", history_pdf))
        except Exception:
            # If PDF generation fails (e.g. weasyprint not available), continue without it
            pass

        # 2. Individual consultation PDFs
        for c in consultations:
            try:
                from app.api.pdf_clinica import _generate_consultation_pdf
                clinic = current_user.clinic
                consult_pdf = _generate_consultation_pdf(c, patient, clinic)
                safe_name = f"pdfs/consulta_{c.id}.pdf"
                pdf_files.append((safe_name, consult_pdf))
            except Exception:
                pass

        # 3. Individual prescription PDFs
        for p in prescriptions:
            try:
                from html import escape
                from weasyprint import HTML
                from app.services.pdfs import SHARED_CSS, clinic_header

                clinic = p.clinic or current_user.clinic
                rows = "".join(
                    f"<tr><td>{escape(i.medication_name)}</td><td>{escape(i.dosage)}</td>"
                    f"<td>{escape(i.frequency)}</td><td>{escape(i.duration or '')}</td>"
                    f"<td>{escape(i.instructions or '')}</td></tr>"
                    for i in p.items
                )
                color = "#1e40af"
                if clinic and clinic.primary_color:
                    c_color = clinic.primary_color
                    color = c_color if c_color.startswith("#") else f"#{c_color}"

                html = f"""<html lang="{language}"><head>{SHARED_CSS.replace('Página', translate('Página', language)).replace('" de "', '" of "' if language == 'en' else '" de "')}</head>
                <body>
                {clinic_header(clinic, subtitle=translate("Receta médica", language), language=language)}
                <div class="muted" style="margin-bottom:12px">Nº {p.id} · {format_date(p.prescription_date, language)} · {translate('Diagnóstico:', language)} {escape(p.diagnosis or '-')}</div>
                <div class="box"><b>{translate('Paciente:', language)}</b> {escape(p.patient.full_name or '') if p.patient else ''}</div>
                <table style="margin-top:18px"><tr><th>{translate('Medicamento', language)}</th><th>{translate('Dosis', language)}</th><th>{translate('Pauta', language)}</th><th>{translate('Duración', language)}</th><th>{translate('Indicaciones', language)}</th></tr>
                {rows}</table>
                {'<p style="margin-top:12px">' + escape(p.notes or '') + '</p>' if p.notes else ''}
                <div style="margin-top:80px;border-top:1px solid {color};width:260px;padding-top:4px">
                Dr/a. {escape(p.doctor.full_name or '') if p.doctor else ''}<br/>
                <span class="muted">{translate('Nº colegiado:', language)} {escape((p.doctor.license_number or '-') if p.doctor else '-')}</span></div>
                {'<p style="color:#dc2626"><b>' + translate('RECETA ANULADA', language) + '</b></p>' if p.status == 'cancelled' else ''}
                <div class="footer-note">{translate('Documento generado por', language)} {get_settings().APP_BRAND_NAME} — {format_date(p.prescription_date, language)}</div>
                </body></html>"""
                rx_pdf = HTML(string=html).write_pdf()
                pdf_files.append((f"pdfs/receta_{p.id}.pdf", rx_pdf))
            except Exception:
                pass

        # Add all PDFs to the ZIP
        for filename, pdf_bytes in pdf_files:
            zf.writestr(filename, pdf_bytes)

    zip_buffer.seek(0)

    # Log the export
    log_access(
        db, "EXPORT_DATA_ZIP", "Patient", patient_id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details=f"ZIP export with {len(pdf_files)} PDFs and JSON data",
        request=request
    )

    safe_name = (patient.full_name or patient.email or f"paciente_{patient_id}").replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"datos_{safe_name}_{timestamp}.zip"

    return Response(
        content=zip_buffer.read(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
        },
    )


# --- Right to be Forgotten ---


def _can_erase_patients(user) -> bool:
    # Erasure is a clinical-data decision: owner / medical_admin (+ legacy "admin" alias) / superuser (not it_admin)
    return bool(user.is_superuser or getattr(user, "role", None) in ("owner", "medical_admin", "admin"))


def _anonymize_patient(
    patient_id: int,
    current_user: User,
    db: Session,
    request: Request,
) -> dict:
    """Anonymize all patient data (right to be forgotten). Returns a result dict."""
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Anonymize patient data instead of hard delete (legal requirement)
    patient.full_name = f"ANON-{patient.id}"
    patient.email = f"anon-{patient.id}@deleted.local"
    patient.phone = None
    patient.tax_id = None
    patient.address = None
    from app.services.records import rehash_patient

    # Anonymize related data
    db.query(Consultation).filter(Consultation.patient_id == patient_id).update(
        {"reason_for_visit": None, "notes": None}
    )
    db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id).update(
        {
            "chief_complaint": "ANONYMIZED",
            "background": "ANONYMIZED",
            "assessment": "ANONYMIZED",
            "plan": "ANONYMIZED",
            "allergies": "ANONYMIZED",
            "medications": "ANONYMIZED",
        }
    )
    from app.models.prescription import Prescription

    for prescription in db.query(Prescription).filter(Prescription.patient_id == patient_id).all():
        if prescription.diagnosis is not None:
            prescription.diagnosis = "ANONYMIZED"
        if prescription.notes is not None:
            prescription.notes = "ANONYMIZED"
        for item in prescription.items:
            for field in ("medication_name", "dosage", "frequency", "duration", "route", "instructions"):
                if getattr(item, field) is not None:
                    setattr(item, field, "ANONYMIZED")
    db.flush()
    rehash_patient(db, patient_id)  # anonymisation is a logged legal action: re-seal the chain so verification stays valid

    # Revoke all consents
    db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id,
        PatientConsent.is_active.is_(True)
    ).update({"is_active": False, "revoked_at": datetime.utcnow()})

    db.commit()

    log_access(
        db, "RIGHT_TO_FORGET", "Patient", patient_id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details="Patient data anonymized per RGPD right to be forgotten",
        request=request
    )

    return {"anonymized": True, "patient_id": patient_id}


@router.post("/patient/{patient_id}/delete/request", response_model=DeleteRequestResponse)
def request_patient_deletion(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Step 1 of two-step deletion: request a confirmation token.

    Only owner, medical_admin, or superuser can request deletion.
    The returned token expires after 15 minutes.
    """
    if not _can_erase_patients(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado para solicitar borrado de paciente")

    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Generate a secure confirmation token
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(minutes=DELETE_TOKEN_EXPIRY_MINUTES)

    from app.services.redis_store import store

    store.set_token(
        f"{_DELETE_TOKEN_KEY_PREFIX}{token}",
        {
            "patient_id": patient_id,
            "user_id": current_user.id,
            "expires_at": expires_at.isoformat(),
        },
        ttl=DELETE_TOKEN_EXPIRY_MINUTES * 60,
    )

    log_access(
        db, "REQUEST_DELETE", "Patient", patient_id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details=f"Deletion requested, token expires at {expires_at.isoformat()}",
        request=request
    )

    return DeleteRequestResponse(
        token=token,
        expires_at=expires_at.isoformat(),
        patient_id=patient_id,
        message=f"Token de confirmación generado. Use este token en DELETE /patient/{patient_id}/delete/confirm para completar el borrado. El token expira en {DELETE_TOKEN_EXPIRY_MINUTES} minutos.",
    )


@router.delete("/patient/{patient_id}/delete/confirm", status_code=200)
def confirm_patient_deletion(
    patient_id: int,
    body: DeleteConfirmBody,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Step 2 of two-step deletion: confirm with the token to anonymize patient data.

    Consumes the token — it can only be used once.
    """
    # Validate token (consume-once)
    from app.services.redis_store import store

    token_data = store.delete_token(f"{_DELETE_TOKEN_KEY_PREFIX}{body.token}")
    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token inválido o ya consumido. Solicite un nuevo token con POST /patient/{id}/delete/request",
        )

    # Check expiry
    expires_at = datetime.fromisoformat(token_data["expires_at"])
    if datetime.utcnow() > expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Token expirado (expiró a las {expires_at.isoformat()}). Solicite un nuevo token.",
        )

    # Check patient_id matches
    if token_data["patient_id"] != patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El token no corresponde a este paciente.",
        )

    # Check authorization again (token was created by authorized user, but verify current user)
    if not _can_erase_patients(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado para confirmar borrado de paciente")

    # Perform the anonymization
    result = _anonymize_patient(patient_id, current_user, db, request)

    log_access(
        db, "CONFIRM_DELETE", "Patient", patient_id,
        user_id=current_user.id if current_user else None,
        patient_id=patient_id,
        details="Deletion confirmed with token",
        request=request
    )

    return result


@router.delete("/forget/{patient_id}", status_code=200)
def right_to_be_forgotten(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Anonymize all patient data (right to be forgotten). Superadmin or admin only.

    WARNING: This endpoint performs immediate anonymization without confirmation.
    Prefer using the two-step flow: POST /patient/{id}/delete/request + DELETE /patient/{id}/delete/confirm
    """
    if not _can_erase_patients(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    return _anonymize_patient(patient_id, current_user, db, request)


# ─── FHIR export (add-on fhir_export) ────────────────────────────────────────
# Moved to: app/api/fhir_export.py (router-level gating at /fhir-export)


# ─── DPO Processing Register (Art. 30 RGPD) ─────────────────────────────────

from app.models.extras import DataProcessingRegister


class DPOEntryCreate(BaseModel):
    processing_name: str = Field(..., max_length=200)
    purpose: str
    data_categories: str
    recipients: Optional[str] = None
    transfers_outside_eu: bool = False
    transfer_mechanism: Optional[str] = None
    retention_period: Optional[str] = None
    security_measures: Optional[str] = None
    dpo_name: Optional[str] = None
    dpo_email: Optional[str] = None
    dpo_address: Optional[str] = None


class DPOEntryUpdate(BaseModel):
    processing_name: Optional[str] = None
    purpose: Optional[str] = None
    data_categories: Optional[str] = None
    recipients: Optional[str] = None
    transfers_outside_eu: Optional[bool] = None
    transfer_mechanism: Optional[str] = None
    retention_period: Optional[str] = None
    security_measures: Optional[str] = None
    dpo_name: Optional[str] = None
    dpo_email: Optional[str] = None
    dpo_address: Optional[str] = None
    last_reviewed_at: Optional[str] = None
    next_review_at: Optional[str] = None
    is_active: Optional[bool] = None


def _dpo_to_dict(entry: DataProcessingRegister) -> dict:
    return {
        "id": entry.id,
        "processing_name": entry.processing_name,
        "purpose": entry.purpose,
        "data_categories": entry.data_categories,
        "recipients": entry.recipients,
        "transfers_outside_eu": entry.transfers_outside_eu,
        "transfer_mechanism": entry.transfer_mechanism,
        "retention_period": entry.retention_period,
        "security_measures": entry.security_measures,
        "dpo_name": entry.dpo_name,
        "dpo_email": entry.dpo_email,
        "dpo_address": entry.dpo_address,
        "last_reviewed_at": entry.last_reviewed_at.isoformat() if entry.last_reviewed_at else None,
        "next_review_at": entry.next_review_at.isoformat() if entry.next_review_at else None,
        "is_active": entry.is_active,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
    }


@router.get("/dpo/register")
def get_dpo_register(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all DPO processing register entries. Only superadmin/it_admin."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    entries = db.query(DataProcessingRegister).order_by(
        DataProcessingRegister.processing_name
    ).all()
    return [_dpo_to_dict(e) for e in entries]


@router.post("/dpo/register", status_code=201)
def create_dpo_entry(
    data: DPOEntryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new DPO processing register entry. Only superadmin/it_admin."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    entry = DataProcessingRegister(
        processing_name=data.processing_name,
        purpose=data.purpose,
        data_categories=data.data_categories,
        recipients=data.recipients,
        transfers_outside_eu=data.transfers_outside_eu,
        transfer_mechanism=data.transfer_mechanism,
        retention_period=data.retention_period,
        security_measures=data.security_measures,
        dpo_name=data.dpo_name,
        dpo_email=data.dpo_email,
        dpo_address=data.dpo_address,
        created_by_id=current_user.id,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _dpo_to_dict(entry)


@router.put("/dpo/register/{entry_id}")
def update_dpo_entry(
    entry_id: int,
    data: DPOEntryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a DPO processing register entry. Only superadmin/it_admin."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    entry = db.query(DataProcessingRegister).filter(DataProcessingRegister.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entrada no encontrada")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key in ("last_reviewed_at", "next_review_at") and value is not None:
            setattr(entry, key, datetime.fromisoformat(value))
        else:
            setattr(entry, key, value)

    db.commit()
    db.refresh(entry)
    return _dpo_to_dict(entry)


@router.delete("/dpo/register/{entry_id}", status_code=204)
def delete_dpo_entry(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a DPO processing register entry. Only superadmin/it_admin."""
    if current_user.role not in ("it_admin", "superuser"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    entry = db.query(DataProcessingRegister).filter(DataProcessingRegister.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entrada no encontrada")

    db.delete(entry)
    db.commit()
