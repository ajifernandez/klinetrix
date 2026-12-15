from base64 import b64encode
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from weasyprint import HTML

from app.core.config import get_settings
from app.core.localization import format_date, format_datetime, normalize_language, translate
from app.features.identity.dependencies import get_current_user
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

_EM_DASH = "\u2014"
_SI = "Sí"

# All SOAP-style fields available in a ClinicalRecord
_ALL_RECORD_FIELDS = [
    "chief_complaint",
    "background",
    "assessment",
    "plan",
    "allergies",
    "medications",
]

# Human-readable labels for each field
_FIELD_LABELS: dict[str, str] = {
    "chief_complaint": "Motivo de consulta",
    "background": "Antecedentes",
    "assessment": "Valoración",
    "plan": "Plan de tratamiento",
    "allergies": "Alergias",
    "medications": "Medicación",
}


def _default_logo_svg(color: str) -> str:
    """Return a clean medical-cross SVG data-URI using the clinic's primary colour."""
    safe = color.lstrip("#") if color.startswith("#") else "1e40af"
    hex_color = color if color.startswith("#") else f"#{safe}"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
        f'<circle cx="24" cy="24" r="24" fill="{hex_color}"/>'
        '<rect x="21" y="12" width="6" height="24" rx="1.5" fill="white"/>'
        '<rect x="12" y="21" width="24" height="6" rx="1.5" fill="white"/>'
        '</svg>'
    )
    b64 = b64encode(svg.encode()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _clinic_logo_src(clinic: Clinic | None) -> str:
    """Return the clinic logo as a data-URI, or a generic medical-cross SVG."""
    if clinic and clinic.logo_data:
        mime = clinic.logo_mime or "image/svg+xml"
        b64 = b64encode(clinic.logo_data).decode("ascii")
        return f"data:{mime};base64,{b64}"
    color = clinic.primary_color if clinic else None
    return _default_logo_svg(color or "#1e40af")


def _clinic_primary_color(clinic: Clinic | None) -> str:
    """Return the clinic's primary colour hex, defaulting to a professional blue."""
    if clinic and clinic.primary_color:
        c = clinic.primary_color
        if not c.startswith("#"):
            c = f"#{c}"
        return c
    return "#1e40af"


def _clinic_name(clinic: Clinic | None, language: str = "es") -> str:
    return (clinic.name or clinic.legal_name or translate("Clínica", language)) if clinic else translate("Clínica", language)


def _clinic_contact_parts(clinic: Clinic | None, language: str = "es") -> list[str]:
    if not clinic:
        return []
    parts = []
    if clinic.address:
        parts.append(clinic.address)
    if clinic.phone:
        parts.append(f"{translate('Teléfono', language)}: {clinic.phone}")
    if clinic.email:
        parts.append(clinic.email)
    return parts


# ---------------------------------------------------------------------------
# Shared CSS
# ---------------------------------------------------------------------------

_SHARED_CSS = """
@page {
    size: A4;
    margin: 1.8cm 2cm 2.2cm 2cm;
    @bottom-center {
        content: "\\2014 Página " counter(page) " de " counter(pages) " \\2014";
        font-size: 7.5pt;
        color: #b0b8c4;
        font-family: 'Inter', Arial, sans-serif;
    }
}
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
    font-size: 9pt;
    line-height: 1.55;
    color: #1f2937;
}

/* --- Header bar --- */
.header-bar {
    height: 6px;
    margin-bottom: 18px;
    border-radius: 3px;
}
.header {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 10px;
}
.header-logo {
    width: 48px;
    height: 48px;
    flex-shrink: 0;
    border-radius: 50%;
}
.header-text { flex: 1; }
.header-title {
    font-size: 15pt;
    font-weight: 700;
    letter-spacing: -0.2px;
}
.header-subtitle {
    font-size: 8.5pt;
    color: #6b7280;
    margin-top: 1px;
    font-weight: 400;
}
.header-date {
    text-align: right;
    font-size: 7.5pt;
    color: #9ca3af;
    line-height: 1.4;
}

/* --- Contact line --- */
.contact-line {
    font-size: 7.5pt;
    color: #6b7280;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid #e5e7eb;
    letter-spacing: 0.2px;
}

/* --- Patient info card --- */
.patient-card {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px 20px;
    margin-bottom: 20px;
    padding: 12px 14px;
    background: #f9fafb;
    border-left: 3px solid;
    border-radius: 0 4px 4px 0;
}
.patient-card .info-item {
    display: flex;
    gap: 4px;
    font-size: 8.5pt;
}
.patient-card .info-label {
    font-weight: 600;
    color: #6b7280;
    min-width: 85px;
}
.patient-card .info-value {
    color: #111827;
}

/* --- Section titles --- */
.section-title {
    font-size: 11pt;
    font-weight: 700;
    margin: 16px 0 10px;
    padding-bottom: 5px;
    letter-spacing: -0.1px;
}
.section-title::after {
    content: "";
    display: block;
    height: 2px;
    margin-top: 4px;
    border-radius: 1px;
}

/* --- Clinical record --- */
.record {
    margin-bottom: 14px;
    padding-bottom: 12px;
    border-bottom: 1px solid #f0f0f0;
    page-break-inside: avoid;
}
.record:last-child { border-bottom: none; }
.record-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 9pt;
    font-weight: 600;
    color: #374151;
    margin-bottom: 8px;
}
.record-header-badge {
    display: inline-block;
    padding: 1px 8px;
    border-radius: 3px;
    font-size: 7pt;
    font-weight: 600;
    color: white;
}
.record-header-date {
    color: #6b7280;
    font-weight: 400;
    font-size: 8pt;
}

/* --- Fields --- */
.field { margin-bottom: 7px; }
.field-label {
    display: block;
    font-size: 7pt;
    font-weight: 600;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 1px;
}
.field-value {
    font-size: 9pt;
    color: #1f2937;
    line-height: 1.5;
    word-wrap: break-word;
}
.fields-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0 18px;
}
.field.full-width { grid-column: 1 / -1; }

/* --- Footer --- */
.footer-note {
    margin-top: 20px;
    text-align: center;
    font-size: 7pt;
    color: #b0b8c4;
    padding-top: 8px;
    border-top: 1px solid #f0f0f0;
}
"""


# ---------------------------------------------------------------------------
# Patient history PDF  (used by both history and complaint endpoints)
# ---------------------------------------------------------------------------

# Fields that render as full-width vs two-column
_FULL_WIDTH_FIELDS = {"chief_complaint", "plan"}
_TWO_COLUMN_FIELDS = {"background", "assessment", "allergies", "medications"}


def _build_records_html(
    records: list[ClinicalRecord],
    fields: list[str] | None = None,
    color: str = "#1e40af",
    language: str = "es",
) -> str:
    """Build HTML for clinical records, optionally filtering to *fields*."""
    if fields is None:
        fields = _ALL_RECORD_FIELDS
    # Keep only valid fields in the requested order
    valid = [f for f in fields if f in _FIELD_LABELS]
    if not valid:
        valid = [_ALL_RECORD_FIELDS[0]]

    html = ""
    for i, r in enumerate(records, 1):
        dt = format_datetime(r.created_at, language)
        author = r.author_name or ""
        author_badge = ""
        if author:
            author_badge = f'<span class="record-header-badge" style="background:{color}">{author}</span>'

        html += f'<div class="record">\n'
        html += f'  <div class="record-header">'
        html += f'<span style="font-weight:600;">{translate("Nota {number}", language).format(number=i)}</span>'
        html += f'{author_badge}'
        html += f'<span class="record-header-date">{dt}</span>'
        html += f'</div>\n'

        # Group fields into rows: full-width first, then pairs for two-column
        full_fields = [f for f in valid if f in _FULL_WIDTH_FIELDS]
        row_fields = [f for f in valid if f in _TWO_COLUMN_FIELDS]

        # Render full-width fields
        for fld in full_fields:
            val = getattr(r, fld, None)
            label = translate(_FIELD_LABELS[fld], language)
            html += f'  <div class="field full-width">'
            html += f'    <span class="field-label">{label}</span>'
            html += f'    <div class="field-value">{val or {_EM_DASH}}</div>'
            html += f'  </div>\n'

        # Render two-column fields in pairs
        for idx in range(0, len(row_fields), 2):
            pair = row_fields[idx:idx + 2]
            if len(pair) == 2:
                html += f'  <div class="fields-row">\n'
                for fld in pair:
                    val = getattr(r, fld, None)
                    label = translate(_FIELD_LABELS[fld], language)
                    html += f'    <div class="field">'
                    html += f'      <span class="field-label">{label}</span>'
                    html += f'      <div class="field-value">{val or {_EM_DASH}}</div>'
                    html += f'    </div>\n'
                html += f'  </div>\n'
            else:
                fld = pair[0]
                val = getattr(r, fld, None)
                label = translate(_FIELD_LABELS[fld], language)
                html += f'  <div class="field full-width">'
                html += f'    <span class="field-label">{label}</span>'
                html += f'    <div class="field-value">{val or {_EM_DASH}}</div>'
                html += f'  </div>\n'

        html += f'</div>\n'
    return html


def _generate_patient_history_pdf(
    patient: Patient,
    records: list[ClinicalRecord],
    clinic: Clinic | None = None,
    subtitle: str = "Historia Clínica Completa",
    fields: list[str] | None = None,
) -> bytes:
    language = normalize_language(getattr(patient, "preferred_language", "es"))
    if subtitle == "Historia Clínica Completa":
        subtitle = translate(subtitle, language)
    elif subtitle.startswith("Historia por Motivo: "):
        subtitle = f"{translate('Historia por Motivo', language)}: {subtitle.split(': ', 1)[1]}"
    cn = _clinic_name(clinic, language)
    color = _clinic_primary_color(clinic)
    logo = _clinic_logo_src(clinic)
    gen = format_datetime(datetime.now(), language)
    contact_parts = _clinic_contact_parts(clinic, language)

    if fields is None:
        fields = _ALL_RECORD_FIELDS

    records_html = _build_records_html(records, fields, color, language) if records else (
        f'<p style="color:#6b7280;font-style:italic;">{translate("No se registraron notas clínicas para este paciente.", language)}</p>'
    )

    contact_html = ""
    if contact_parts:
        contact_html = f'<div class="contact-line">{"  ·  ".join(contact_parts)}</div>'

    dob = ""
    if hasattr(patient, "date_of_birth") and patient.date_of_birth:
        dob = f'            <div class="info-item"><span class="info-label">{translate("Nacimiento:", language)}</span><span class="info-value">{format_date(patient.date_of_birth, language)}</span></div>\n'

    html = f"""<!DOCTYPE html>
    <html lang="{language}"><head><meta charset="UTF-8"><style>{_SHARED_CSS.replace('Página', translate('Página', language)).replace('" de "', '" of "' if language == 'en' else '" de "')}</style></head>
    <body>
        <div class="header-bar" style="background:{color}"></div>
        <div class="header">
            <img src="{logo}" class="header-logo" alt="Logo">
            <div class="header-text">
                <div class="header-title" style="color:{color}">{cn}</div>
                <div class="header-subtitle">{subtitle}</div>
            </div>
            <div class="header-date">{translate('Generado el', language)} {gen}</div>
        </div>
        {contact_html}
        <div class="patient-card" style="border-left-color:{color}">
            <div class="info-item"><span class="info-label">{translate('Paciente:', language)}</span><span class="info-value">{patient.full_name or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Email:', language)}</span><span class="info-value">{patient.email}</span></div>
            <div class="info-item"><span class="info-label">{translate('Teléfono:', language)}</span><span class="info-value">{patient.phone or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Teléfono secundario:', language)}</span><span class="info-value">{patient.phone_secondary or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Registro:', language)}</span><span class="info-value">{format_date(patient.created_at, language)}</span></div>
{dob}        </div>
        <div class="section-title" style="color:{color}">{translate('Notas Clínicas', language)} ({len(records)} {translate('notas', language)})</div>
        <style>.section-title::after{{background:{color}}}.record-header-badge{{background:{color}}}</style>
        {records_html}
        <div class="footer-note">{translate('Documento generado por', language)} {get_settings().APP_BRAND_NAME} {_EM_DASH} {gen}</div>
    </body></html>"""
    return HTML(string=html).write_pdf()


def _generate_complaint_pdf(
    patient: Patient,
    complaint: str,
    records: list[ClinicalRecord],
    clinic: Clinic | None = None,
    fields: list[str] | None = None,
) -> bytes:
    return _generate_patient_history_pdf(
        patient, records, clinic, subtitle=f"Historia por Motivo: {complaint}", fields=fields
    )


# ---------------------------------------------------------------------------
# Consultation PDF
# ---------------------------------------------------------------------------

def _generate_consultation_pdf(
    consultation: Consultation,
    patient: Patient,
    clinic: Clinic | None = None,
) -> bytes:
    language = normalize_language(getattr(patient, "preferred_language", "es"))
    cn = _clinic_name(clinic, language)
    color = _clinic_primary_color(clinic)
    logo = _clinic_logo_src(clinic)
    gen = format_datetime(datetime.now(), language)
    dt = format_datetime(consultation.start_time, language)
    topic = translate(consultation.type or "Consulta médica", language)
    notes = consultation.clinical_notes or f'<span style="color:#6b7280;font-style:italic;">{translate("Sin notas clínicas.", language)}</span>'
    doctor_name = consultation.staff.full_name or {_EM_DASH} if consultation.staff else {_EM_DASH}
    specialty = consultation.staff.specialty or {_EM_DASH} if consultation.staff else {_EM_DASH}
    dob = format_date(patient.date_of_birth, language) if patient.date_of_birth else {_EM_DASH}
    contact_parts = _clinic_contact_parts(clinic, language)

    contact_html = ""
    if contact_parts:
        contact_html = f'<div class="contact-line">{"  ·  ".join(contact_parts)}</div>'

    diagnosis_section = ""
    if consultation.diagnosis or consultation.treatment:
        diagnosis_section = f"""
        <div class="section-title" style="color:{color}">{translate('Diagnóstico y Tratamiento', language)}</div>
        <div class="field full-width" style="margin-bottom:10px;">
            <span class="field-label">{translate('Diagnóstico', language)}</span>
            <div class="field-value">{consultation.diagnosis or {_EM_DASH}}</div>
        </div>
        <div class="field full-width">
            <span class="field-label">{translate('Tratamiento', language)}</span>
            <div class="field-value">{consultation.treatment or {_EM_DASH}}</div>
        </div>"""

    followup_section = ""
    if consultation.follow_up_required:
        fu_notes = consultation.follow_up_notes or "Sin notas"
        followup_section = f"""
        <div class="section-title" style="color:{color}">{translate('Seguimiento', language)}</div>
        <div class="field full-width">
            <span class="field-label">{translate('Requiere seguimiento', language)}</span>
            <div class="field-value">{translate(_SI, language)}</div>
        </div>
        <div class="field full-width">
            <span class="field-label">{translate('Notas de seguimiento', language)}</span>
            <div class="field-value">{fu_notes}</div>
        </div>"""

    html = f"""<!DOCTYPE html>
    <html lang="{language}"><head><meta charset="UTF-8"><style>{_SHARED_CSS.replace('Página', translate('Página', language)).replace('" de "', '" of "' if language == 'en' else '" de "')}</style></head>
    <body>
        <div class="header-bar" style="background:{color}"></div>
        <div class="header">
            <img src="{logo}" class="header-logo" alt="Logo">
            <div class="header-text">
                <div class="header-title" style="color:{color}">{cn}</div>
                <div class="header-subtitle">{translate('Informe de Consulta Médica', language)}</div>
            </div>
            <div class="header-date">{translate('Generado el', language)} {gen}</div>
        </div>
        {contact_html}
        <div class="patient-card" style="border-left-color:{color}">
            <div class="info-item"><span class="info-label">{translate('Paciente:', language)}</span><span class="info-value">{patient.full_name or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Email:', language)}</span><span class="info-value">{patient.email}</span></div>
            <div class="info-item"><span class="info-label">{translate('Teléfono:', language)}</span><span class="info-value">{patient.phone or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Teléfono secundario:', language)}</span><span class="info-value">{patient.phone_secondary or {_EM_DASH}}</span></div>
            <div class="info-item"><span class="info-label">{translate('Nacimiento:', language)}</span><span class="info-value">{dob}</span></div>
        </div>
        <style>.section-title::after{{background:{color}}}</style>
        <div class="section-title" style="color:{color}">{translate('Detalles de la Consulta', language)}</div>
        <div class="fields-row">
            <div class="field">
                <span class="field-label">{translate('Fecha y hora', language)}</span>
                <div class="field-value">{dt}</div>
            </div>
            <div class="field">
                <span class="field-label">{translate('Estado', language)}</span>
                <div class="field-value">{translate(consultation.status, language)}</div>
            </div>
        </div>
        <div class="fields-row">
            <div class="field">
                <span class="field-label">{translate('Médico', language)}</span>
                <div class="field-value">{doctor_name}</div>
            </div>
            <div class="field">
                <span class="field-label">{translate('Especialidad', language)}</span>
                <div class="field-value">{specialty}</div>
            </div>
        </div>
        <div class="field full-width" style="margin-top:6px;">
            <span class="field-label">{translate('Motivo de consulta', language)}</span>
            <div class="field-value">{topic}</div>
        </div>
        <div class="section-title" style="color:{color}">{translate('Notas Clínicas', language)}</div>
        <div class="field-value" style="white-space:pre-wrap;">{notes}</div>
        {diagnosis_section}
        {followup_section}
        <div class="footer-note">{translate('Documento generado por', language)} {get_settings().APP_BRAND_NAME} {_EM_DASH} {gen}</div>
    </body></html>"""
    return HTML(string=html).write_pdf()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/patients/{patient_id}/complaint/{complaint}/pdf")
def export_patient_complaint_pdf(
    patient_id: int,
    complaint: str,
    fields: Optional[str] = Query(
        None,
        description="Comma-separated list of fields to include (e.g. chief_complaint,assessment,plan). "
                    f"Available: {', '.join(_ALL_RECORD_FIELDS)}. Defaults to all fields.",
    ),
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
    # chief_complaint is encrypted at rest, so it cannot be matched in SQL
    needle = complaint.lower()
    records = [r for r in records if needle in (r.chief_complaint or "").lower()]
    if not records:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No records found for this complaint")
    clinic = current_user.clinic
    field_list = [f.strip() for f in fields.split(",") if f.strip()] if fields else None
    pdf_bytes = _generate_complaint_pdf(patient, complaint, records, clinic, fields=field_list)
    safe_complaint = complaint.replace(" ", "_").replace("/", "_")[:20]
    filename = f"{safe_complaint}_{patient.full_name or patient.email}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/patients/{patient_id}/history/pdf")
def export_patient_history_pdf(
    patient_id: int,
    fields: Optional[str] = Query(
        None,
        description="Comma-separated list of fields to include (e.g. chief_complaint,assessment,plan). "
                    f"Available: {', '.join(_ALL_RECORD_FIELDS)}. Defaults to all fields.",
    ),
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
    field_list = [f.strip() for f in fields.split(",") if f.strip()] if fields else None
    pdf_bytes = _generate_patient_history_pdf(patient, records, clinic, fields=field_list)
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
