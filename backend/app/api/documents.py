"""Clinical documents (sick leave, attendance certificate, medical report) with clinic logo + doctor signature."""
from datetime import date, datetime
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.localization import format_date, translate
from app.core.permissions import clinic_scoped, ensure_same_clinic, require_perm
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.documents import ClinicalDocument, DocumentTemplate
from app.models.user import Patient, User
from app.services.audit import log_access
from app.services.pdfs import clinic_header, render_pdf

router = APIRouter()
_read = require_perm("clinical.read")
_write = require_perm("clinical.write")

TYPES = {"sick_leave": "Parte de baja", "attendance": "Certificado de asistencia", "report": "Informe médico", "other": "Documento"}

DEFAULT_TEMPLATES = {
    "sick_leave": ("Parte de baja", "Don/Doña {medico} (nº colegiado {colegiado}) certifica que {paciente}, con NIF {nif}, presenta un cuadro clínico que le incapacita temporalmente para su actividad laboral desde el {desde}, siendo la fecha estimada de revisión el {hasta}.\n\nDiagnóstico: \n"),
    "attendance": ("Certificado de asistencia", "Don/Doña {medico} (nº colegiado {colegiado}) certifica que {paciente}, con NIF {nif}, ha acudido a consulta en {clinica} el día {desde}.\n\nY para que conste a los efectos oportunos, se expide el presente certificado."),
    "report": ("Informe médico", "Paciente: {paciente} (NIF {nif})\nFecha: {fecha}\n\nMotivo de consulta:\n\nExploración y pruebas:\n\nJuicio clínico:\n\nTratamiento y recomendaciones:\n"),
}


class TemplateIn(BaseModel):
    doc_type: str = Field(pattern="^(sick_leave|attendance|report|other)$")
    name: str = Field(min_length=1, max_length=150)
    body: str = Field(min_length=1)


class DocIn(BaseModel):
    patient_id: int
    doc_type: str = Field(pattern="^(sick_leave|attendance|report|other)$")
    title: str | None = None
    template_id: int | None = None
    body: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    consultation_id: int | None = None
    patient_signature: str | None = Field(None, max_length=400_000)  # PNG data URL from the signature pad


def _tpl_out(t: DocumentTemplate) -> dict:
    return {"id": t.id, "doc_type": t.doc_type, "name": t.name, "body": t.body}


def _doc_out(d: ClinicalDocument, doctor: str | None = None) -> dict:
    return {
        "id": d.id, "number": d.number, "doc_type": d.doc_type, "type_label": TYPES.get(d.doc_type, d.doc_type),
        "title": d.title, "body": d.body, "status": d.status, "patient_id": d.patient_id, "doctor_id": d.doctor_id,
        "doctor_name": doctor, "valid_from": d.valid_from.isoformat() if d.valid_from else None,
        "valid_to": d.valid_to.isoformat() if d.valid_to else None, "created_at": d.created_at.isoformat(),
    }


@router.get("/templates")
def list_templates(user: User = Depends(_read), db: Session = Depends(get_db)):
    q = clinic_scoped(db.query(DocumentTemplate), DocumentTemplate, user)
    if not q.count() and user.clinic_id:  # first use: give every clinic the standard templates
        for t, (name, body) in DEFAULT_TEMPLATES.items():
            db.add(DocumentTemplate(clinic_id=user.clinic_id, doc_type=t, name=name, body=body))
        db.commit()
    return [_tpl_out(t) for t in q.order_by(DocumentTemplate.doc_type, DocumentTemplate.name).all()]


@router.post("/templates", status_code=201)
def create_template(p: TemplateIn, user: User = Depends(_write), db: Session = Depends(get_db)):
    t = DocumentTemplate(**p.model_dump(), clinic_id=user.clinic_id)
    db.add(t)
    db.commit()
    return _tpl_out(t)


@router.put("/templates/{tid}")
def update_template(tid: int, p: TemplateIn, user: User = Depends(_write), db: Session = Depends(get_db)):
    t = ensure_same_clinic(db.query(DocumentTemplate).filter(DocumentTemplate.id == tid).first(), user)
    for k, v in p.model_dump().items():
        setattr(t, k, v)
    db.commit()
    return _tpl_out(t)


@router.delete("/templates/{tid}")
def delete_template(tid: int, user: User = Depends(_write), db: Session = Depends(get_db)):
    t = ensure_same_clinic(db.query(DocumentTemplate).filter(DocumentTemplate.id == tid).first(), user)
    db.delete(t)
    db.commit()
    return {"detail": "deleted"}


def _fill(body: str, patient: Patient, doctor: User, clinic: Clinic | None, d_from, d_to) -> str:
    fmt = lambda d: d.strftime("%d/%m/%Y") if d else "__/__/____"  # noqa: E731
    values = {
        "paciente": patient.full_name or "", "nif": patient.tax_id or "________", "medico": doctor.full_name or "",
        "colegiado": doctor.license_number or "________", "clinica": (clinic.name if clinic else ""),
        "fecha": date.today().strftime("%d/%m/%Y"), "desde": fmt(d_from or date.today()), "hasta": fmt(d_to),
    }

    class Safe(dict):
        def __missing__(self, k):
            return "{" + k + "}"

    return body.format_map(Safe(values))


@router.post("/", status_code=201, include_in_schema=False)  # nginx adds the trailing slash
@router.post("", status_code=201)
def create_document(p: DocIn, request: Request, user: User = Depends(_write), db: Session = Depends(get_db)):
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == p.patient_id).first(), user)
    body, title = p.body, p.title
    if p.template_id:
        t = ensure_same_clinic(db.query(DocumentTemplate).filter(DocumentTemplate.id == p.template_id).first(), user)
        body = body or t.body
        title = title or t.name
    if not body:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="body or template_id required")
    clinic = db.query(Clinic).filter(Clinic.id == user.clinic_id).first()
    year = datetime.utcnow().year
    n = db.query(func.count(ClinicalDocument.id)).filter(
        ClinicalDocument.clinic_id == user.clinic_id, ClinicalDocument.number.like(f"DOC-{year}-%")).scalar() or 0
    doc = ClinicalDocument(
        clinic_id=user.clinic_id, patient_id=patient.id, doctor_id=user.id, consultation_id=p.consultation_id,
        number=f"DOC-{year}-{n + 1:04d}", doc_type=p.doc_type, title=title or TYPES[p.doc_type],
        body=_fill(body, patient, user, clinic, p.valid_from, p.valid_to), valid_from=p.valid_from, valid_to=p.valid_to,
        patient_signature=p.patient_signature if (p.patient_signature or "").startswith("data:image/png;base64,") else None,
    )
    db.add(doc)
    db.commit()
    log_access(db, "CREATE_DOCUMENT", "ClinicalDocument", doc.id, user_id=user.id, patient_id=patient.id, clinic_id=user.clinic_id, request=request)
    return _doc_out(doc, user.full_name)


@router.get("/", include_in_schema=False)  # nginx adds the trailing slash
@router.get("")
def list_all_documents(limit: int = 200, user: User = Depends(_read), db: Session = Depends(get_db)):
    """Latest documents of the clinic (doctors: their own)."""
    q = clinic_scoped(db.query(ClinicalDocument), ClinicalDocument, user)
    if user.role == "specialist":
        q = q.filter(ClinicalDocument.doctor_id == user.id)
    rows = q.order_by(ClinicalDocument.id.desc()).limit(min(limit, 500)).all()
    pats = {p.id: p.full_name for p in db.query(Patient).filter(Patient.id.in_({r.patient_id for r in rows})).all()} if rows else {}
    docs = {u.id: u.full_name for u in db.query(User).filter(User.id.in_({r.doctor_id for r in rows})).all()} if rows else {}
    return [{**_doc_out(r, docs.get(r.doctor_id)), "patient_name": pats.get(r.patient_id)} for r in rows]


@router.get("/patient/{patient_id}")
def list_documents(patient_id: int, user: User = Depends(_read), db: Session = Depends(get_db)):
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(ClinicalDocument).filter(ClinicalDocument.patient_id == patient_id).order_by(ClinicalDocument.id.desc()).all()
    names = {u.id: u.full_name for u in db.query(User).filter(User.id.in_({r.doctor_id for r in rows}) if rows else False).all()}
    return [_doc_out(r, names.get(r.doctor_id)) for r in rows]


def render_document_pdf(db: Session, d: ClinicalDocument, language: str | None = None) -> bytes:
    clinic = db.query(Clinic).filter(Clinic.id == d.clinic_id).first()
    doctor = db.query(User).filter(User.id == d.doctor_id).first()
    patient = db.query(Patient).filter(Patient.id == d.patient_id).first()
    language = language or (patient.preferred_language if patient else "es")
    body = escape(d.body).replace("\n", "<br/>")
    color = "#1e40af"
    if clinic and clinic.primary_color:
        c = clinic.primary_color
        color = c if c.startswith("#") else f"#{c}"
    title = translate(d.title, language) if d.title in TYPES.values() else d.title
    inner = f"""{clinic_header(clinic, subtitle=title, language=language)}
    <div class="muted" style="margin-bottom:12px">Nº {d.number} · {format_date(d.created_at, language)}</div>
    <div class="box"><b>{translate('Paciente:', language)}</b> {escape(patient.full_name or '')}{(' · ' + translate('NIF', language) + ' ' + escape(patient.tax_id)) if patient.tax_id else ''}</div>
    <p style="margin-top:22px;line-height:1.6">{body}</p>
    <table style="margin-top:60px;border:0"><tr>
    <td style="border:0;width:50%;vertical-align:bottom"><div style="border-top:1px solid {color};width:260px;padding-top:4px">
    Dr/a. {escape(doctor.full_name or '')}<br/><span class="muted">{translate('Nº colegiado:', language)} {escape(doctor.license_number or '-')}</span></div></td>
    <td style="border:0;vertical-align:bottom">{('<img src="' + d.patient_signature + '" style="max-height:70px"/><div style="border-top:1px solid {color};width:220px;padding-top:4px">' + translate('Firma del paciente', language) + '</div>') if d.patient_signature else ''}</td></tr></table>
    {'<p style="color:#dc2626"><b>' + translate('DOCUMENTO ANULADO', language) + '</b></p>' if d.status == 'cancelled' else ''}
    <div class="footer-note">{translate('Documento generado por', language)} {get_settings().APP_BRAND_NAME} — {format_date(d.created_at, language)}</div>"""
    return render_pdf(inner, language=language)


@router.get("/{doc_id}/pdf")
def document_pdf(doc_id: int, user: User = Depends(_read), db: Session = Depends(get_db)):
    d = ensure_same_clinic(db.query(ClinicalDocument).filter(ClinicalDocument.id == doc_id).first(), user)
    return Response(render_document_pdf(db, d), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={d.number}.pdf"})


@router.post("/{doc_id}/cancel")
def cancel_document(doc_id: int, user: User = Depends(_write), db: Session = Depends(get_db)):
    d = ensure_same_clinic(db.query(ClinicalDocument).filter(ClinicalDocument.id == doc_id).first(), user)
    d.status = "cancelled"
    db.commit()
    return _doc_out(d)
