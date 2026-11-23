from base64 import b64encode
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from weasyprint import HTML

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.api.doctor import _require_medical_user
from app.db.session import get_db
from app.models.user import Patient, User
from app.models.history import ClinicalRecord
from app.models.consultation import Consultation
from app.models.clinic import Clinic

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_EM_DASH = {_EM_DASH}
_SI = "Sí"


_CLINIC_LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40">'
    '<rect width="40" height="40" rx="8" fill="#1e40af"/>'
    '<text x="20" y="28" font-family="Arial,sans-serif" font-size="24" font-weight="bold" '
    'fill="white" text-anchor="middle">T</text></svg>'
)


def _clinic_logo_src(clinic: Clinic | None) -> str:
    """Return an inline SVG data URI for the clinic logo, or a generic 'T' logo."""
    if clinic and clinic.logo_data:
        mime = clinic.logo_mime or "image/svg+xml"
        b64 = b64encode(clinic.logo_data).decode("ascii")
        return f"data:{mime};base64,{b64}"
    return _CLINIC_LOGO_SVG


def _clinic_name(clinic: Clinic | None) -> str:
    return (clinic.name or clinic.legal_name or "Clínica") if clinic else "Clínica"


def _clinic_contact(clinic: Clinic | None) -> str:
    if not clinic:
        return ""
    parts = []
    if clinic.address:
        parts.append(clinic.address)
    if clinic.phone:
        parts.append(f"Tlf: {clinic.phone}")
    if clinic.email:
        parts.append(clinic.email)
    return " | ".join(parts)


# ---------------------------------------------------------------------------
# Shared CSS
# ---------------------------------------------------------------------------

_SHARED_CSS = """
@page {
    size: A4;
    margin: 2cm 2.2cm 2.5cm 2.2cm;
    @bottom-center {
        content: "\\2014 Página " counter(page) " de " counter(pages) " \\2014";
        font-size: 8pt;
        color: #9ca3af;
        font-family: 'Inter', Arial, sans-serif;
    }
}
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
    font-size: 9.5pt;
    line-height: 1.5;
    color: #1f2937;
}
.header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 16px;
    margin-bottom: 20px;
    border-bottom: 2px solid #1e40af;
}
.header-brand { display: flex; align-items: center; gap: 12px; }
.header-logo { width: 40px; height: 40px; }
.header-title {
    font-size: 16pt;
    font-weight: 700;
    color: #1e40af;
    letter-spacing: -0.3px;
}
.header-subtitle { font-size: 9pt; color: #6b7280; margin-top: 2px; }
.header-meta { text-align: right; font-size: 8pt; color: #9ca3af; }
.contact {
    font-size: 8pt;
    color: #6b7280;
    margin-bottom: 18px;
    padding-bottom: 10px;
    border-bottom: 1px solid #e5e7eb;
}
.patient-info {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px 24px;
    margin-bottom: 22px;
    padding: 14px 16px;
    background: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 4px;
}
.patient-info .info-item { display: flex; gap: 6px; font-size: 9pt; }
.patient-info .info-label { font-weight: 600; color: #4b5563; min-width: 100px; }
.patient-info .info-value { color: #1f2937; }
.section-title {
    font-size: 12pt;
    font-weight: 700;
    color: #1e40af;
    margin-bottom: 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid #1e40af;
}
.record {
    margin-bottom: 18px;
    padding-bottom: 14px;
    border-bottom: 1px solid #e5e7eb;
    page-break-inside: avoid;
}
.record:last-child { border-bottom: none; }
.record-header {
    font-size: 10pt;
    font-weight: 600;
    color: #374151;
    margin-bottom: 10px;
    padding-left: 10px;
    border-left: 3px solid #1e40af;
}
.field { margin-bottom: 8px; }
.field-label {
    display: block;
    font-size: 7.5pt;
    font-weight: 600;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    margin-bottom: 2px;
}
.field-value {
    font-size: 9.5pt;
    color: #1f2937;
    line-height: 1.45;
    word-wrap: break-word;
}
.fields-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0 20px;
}
.field.full-width { grid-column: 1 / -1; }
.footer-note {
    margin-top: 24px;
    text-align: center;
    font-size: 7.5pt;
    color: #9ca3af;
    padding-top: 10px;
    border-top: 1px solid #e5e7eb;
}
"""


# ---------------------------------------------------------------------------
# Patient history PDF  (used by both history and complaint endpoints)
# ---------------------------------------------------------------------------

def _build_records_html(records: list[ClinicalRecord]) -> str:
    html = ""
    for i, r in enumerate(records, 1):
        dt = r.created_at.strftime("%d/%m/%Y %H:%M")
        html += f"""
        <div class="record">
            <div class="record-header">Nota Clínica {i} {_EM_DASH} {dt}</div>
            <div class="field full-width">
                <span class="field-label">Motivo de consulta</span>
                <div class="field-value">{r.chief_complaint or {_EM_DASH}}</div>
            </div>
            <div class="fields-row">
                <div class="field">
                    <span class="field-label">Antecedentes</span>
                    <div class="field-value">{r.background or {_EM_DASH}}</div>
                </div>
                <div class="field">
                    <span class="field-label">Valoración</span>
                    <div class="field-value">{r.assessment or {_EM_DASH}}</div>
                </div>
            </div>
            <div class="field full-width">
                <span class="field-label">Plan de tratamiento</span>
                <div class="field-value">{r.plan or {_EM_DASH}}</div>
            </div>
            <div class="fields-row">
                <div class="field">
                    <span class="field-label">Alergias</span>
                    <div class="field-value">{r.allergies or {_EM_DASH}}</div>
                </div>
                <div class="field">
                    <span class="field-label">Medicación</span>
                    <div class="field-value">{r.medications or {_EM_DASH}}</div>
                </div>
            </div>
        </div>
        """
    return html


def _generate_patient_history_pdf(
    patient: Patient,
    records: list[ClinicalRecord],
    clinic: Clinic | None = None,
    subtitle: str = "Historia Clínica Completa",
) -> bytes:
    cn = _clinic_name(clinic)
    cl = _clinic_contact(clinic)
    logo = _clinic_logo_src(clinic)
    gen = datetime.now().strftime("%d/%m/%Y %H:%M")
    records_html = _build_records_html(records) if records else (
        '<p style="color:#6b7280;font-style:italic;">No se registraron notas clínicas para este paciente.</p>'
    )
    contact_html = f'<div class="contact">{cl}</div>' if cl else ""

    html = f"""<!DOCTYPE html>
    <html><head><meta charset="UTF-8"><style>{_SHARED_CSS}</style></head>
    <body>
        <div class="header">
            <div class="header-brand">
                <img src="{logo}" class="header-logo" alt="Logo">
                <div>
                    <div class="header-title">{cn}</div>
                    <div class="header-subtitle">{subtitle}</div>
                </div>
            </div>
            <div class="header-meta">Generado el {gen}</div>
        </div>
        {contact_html}
        <div class="patient-info">
            <div class="info-item"><span class="info-label">Nombre:</span><span class="info-value">{patient.full_name or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">Email:</span><span class="info-value">{patient.email}</span></div>
            <div class="info-item"><span class="info-label">Teléfono:</span><span class="info-value">{patient.phone or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">Registro:</span><span class="info-value">{patient.created_at.strftime('%d/%m/%Y')}</span></div>
        </div>
        <div class="section-title">Notas Clínicas ({len(records)} notas)</div>
        {records_html}
        <div class="footer-note">Documento generado por Telemed {_EM_DASH} {gen}</div>
    </body></html>"""
    return HTML(string=html).write_pdf()


def _generate_complaint_pdf(
    patient: Patient,
    complaint: str,
    records: list[ClinicalRecord],
    clinic: Clinic | None = None,
) -> bytes:
    return _generate_patient_history_pdf(
        patient, records, clinic, subtitle=f'Historia por Motivo: {complaint}'
    )


# ---------------------------------------------------------------------------
# Consultation PDF
# ---------------------------------------------------------------------------

def _generate_consultation_pdf(
    consultation: Consultation,
    patient: Patient,
    clinic: Clinic | None = None,
) -> bytes:
    cn = _clinic_name(clinic)
    cl = _clinic_contact(clinic)
    logo = _clinic_logo_src(clinic)
    gen = datetime.now().strftime("%d/%m/%Y %H:%M")
    dt = consultation.start_time.strftime("%d/%m/%Y %H:%M")
    topic = consultation.type or "Consulta médica"
    notes = consultation.clinical_notes or '<p style="color:#6b7280;font-style:italic;">Sin notas clínicas.</p>'
    doctor_name = consultation.staff.full_name or {_EM_DASH} if consultation.staff else {_EM_DASH}
    specialty = consultation.staff.specialty or {_EM_DASH} if consultation.staff else {_EM_DASH}
    dob = patient.date_of_birth.strftime("%d/%m/%Y") if patient.date_of_birth else {_EM_DASH}
    contact_html = f'<div class="contact">{cl}</div>' if cl else ""

    diagnosis_section = ""
    if consultation.diagnosis or consultation.treatment:
        diagnosis_section = f"""
        <div class="section-title">Diagnóstico y Tratamiento</div>
        <div class="field full-width" style="margin-bottom:10px;">
            <span class="field-label">Diagnóstico</span>
            <div class="field-value">{consultation.diagnosis or {_EM_DASH}}</div>
        </div>
        <div class="field full-width">
            <span class="field-label">Tratamiento</span>
            <div class="field-value">{consultation.treatment or {_EM_DASH}}</div>
        </div>"""

    followup_section = ""
    if consultation.follow_up_required:
        fu_notes = consultation.follow_up_notes or "Sin notas"
        followup_section = f"""
        <div class="section-title">Seguimiento</div>
        <div class="field full-width">
            <span class="field-label">Requiere seguimiento</span>
            <div class="field-value">{_SI}</div>
        </div>
        <div class="field full-width">
            <span class="field-label">Notas de seguimiento</span>
            <div class="field-value">{fu_notes}</div>
        </div>"""

    html = f"""<!DOCTYPE html>
    <html><head><meta charset="UTF-8"><style>{_SHARED_CSS}</style></head>
    <body>
        <div class="header">
            <div class="header-brand">
                <img src="{logo}" class="header-logo" alt="Logo">
                <div>
                    <div class="header-title">{cn}</div>
                    <div class="header-subtitle">Informe de Consulta Médica</div>
                </div>
            </div>
            <div class="header-meta">Generado el {gen}</div>
        </div>
        {contact_html}
        <div class="patient-info">
            <div class="info-item"><span class="info-label">Nombre:</span><span class="info-value">{patient.full_name or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">Email:</span><span class="info-value">{patient.email}</span></div>
            <div class="info-item"><span class="info-label">Teléfono:</span><span class="info-value">{patient.phone or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">Nacimiento:</span><span class="info-value">{dob}</span></div>
        </div>
        <div class="section-title">Detalles de la Consulta</div>
        <div class="fields-row">
            <div class="field">
                <span class="field-label">Fecha y hora</span>
                <div class="field-value">{dt}</div>
            </div>
            <div class="field">
                <span class="field-label">Estado</span>
                <div class="field-value">{consultation.status}</div>
            </div>
        </div>
        <div class="fields-row">
            <div class="field">
                <span class="field-label">Médico</span>
                <div class="field-value">{doctor_name}</div>
            </div>
            <div class="field">
                <span class="field-label">Especialidad</span>
                <div class="field-value">{specialty}</div>
            </div>
        </div>
        <div class="field full-width" style="margin-top:6px;">
            <span class="field-label">Motivo de consulta</span>
            <div class="field-value">{topic}</div>
        </div>
        <div class="section-title">Notas Clínicas</div>
        <div class="field-value" style="white-space:pre-wrap;">{notes}</div>
        {diagnosis_section}
        {followup_section}
        <div class="footer-note">Documento generado por Telemed {_EM_DASH} {gen}</div>
    </body></html>"""
    return HTML(string=html).write_pdf()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/patients/{patient_id}/complaint/{complaint}/pdf")
def export_patient_complaint_pdf(
    patient_id: int,
    complaint: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    records = (
        db.query(ClinicalRecord)
        .filter(ClinicalRecord.patient_id == patient_id)
        .filter(ClinicalRecord.chief_complaint.ilike(f"%{complaint}%"))
        .order_by(ClinicalRecord.created_at.desc())
        .all()
    )
    if not records:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No records found for this complaint")
    clinic = current_user.clinic
    pdf_bytes = _generate_complaint_pdf(patient, complaint, records, clinic)
    safe_complaint = complaint.replace(" ", "_").replace("/", "_")[:20]
    filename = f"{safe_complaint}_{patient.full_name or patient.email}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/patients/{patient_id}/history/pdf")
def export_patient_history_pdf(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    records = (
        db.query(ClinicalRecord)
        .filter(ClinicalRecord.patient_id == patient_id)
        .order_by(ClinicalRecord.created_at.desc())
        .all()
    )
    clinic = current_user.clinic
    pdf_bytes = _generate_patient_history_pdf(patient, records, clinic)
    filename = f"historia_{patient.full_name or patient.email}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/consultations/{consultation_id}/pdf")
def export_consultation_pdf(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    consultation = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user
    )
    patient = consultation.patient
    clinic = current_user.clinic
    pdf_bytes = _generate_consultation_pdf(consultation, patient, clinic)
    filename = f"consulta_{consultation.id}_{patient.full_name or patient.email}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})
