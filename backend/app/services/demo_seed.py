"""Full demo of a multi-specialty clinic, so a prospect can see EVERYTHING the product does.

Idempotent: if the first demo doctor already exists for the clinic nothing is created.
Logins: <key>.demo@telemed.es (primary demo clinic) or <key>.demo<clinic_id>@telemed.es, password Demo123!.
"""
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.models.addon import Addon, ClinicAddon
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService, InsuranceProvider, PatientPackage
from app.models.consultation import Consultation, ConsultationStatus, Payment
from app.models.documents import ClinicalDocument
from app.models.extras import AgendaBlock, LabResult
from app.models.insurance import Insurance
from app.models.prescription import Prescription, PrescriptionItem
from app.models.user import Patient, User
from app.services.records import add_record

PASSWORD = "Demo123!"

# key, name, specialty, how many (name list)
STAFF = [
    ("familia1", "Dra. Beatriz Jiménez Canet", "Medicina de familia"),   # usually exists already (live demo)
    ("carlos", "Dr. Carlos López", "Medicina de familia"),
    ("pediatria1", "Dra. Elena Marín Soto", "Pediatría"),
    ("pediatria2", "Dr. Pablo Ortega Ruiz", "Pediatría"),
    ("gine1", "Dra. Carmen Salas Vidal", "Ginecología"),
    ("logo1", "Laura Benítez Mora", "Logopedia"),
    ("logo2", "Marta Cuesta Rey", "Logopedia"),
    ("logo3", "Sergio Pardo Lara", "Logopedia"),
    ("cardio1", "Dr. Javier Montero Gil", "Cardiología"),
    ("uro1", "Dr. Andrés Lozano Peña", "Urología"),
    ("derma1", "Dra. Irene Vázquez Ferrer", "Dermatología"),
    ("trauma1", "Dr. Hugo Navarro Blanco", "Traumatología"),
    ("psico1", "Dra. Lucía Prieto Díaz", "Psicología"),
]

# specialty -> [(service name, price, minutes, first-visit discount %)]
SERVICES = {
    "Medicina de familia": [("Consulta de medicina de familia", 40, 20, 0), ("Primera consulta completa", 60, 30, 0)],
    "Pediatría": [("Consulta pediátrica", 45, 30, 0), ("Primera visita pediátrica", 55, 30, 50)],
    "Ginecología": [("Consulta ginecológica", 70, 30, 0), ("Ecografía ginecológica", 90, 30, 0)],
    "Logopedia": [("Sesión de logopedia", 35, 45, 0), ("Valoración logopédica inicial", 60, 60, 100)],
    "Cardiología": [("Consulta de cardiología", 90, 30, 0), ("Electrocardiograma", 50, 15, 0)],
    "Urología": [("Consulta de urología", 80, 30, 0)],
    "Dermatología": [("Consulta de dermatología", 70, 20, 0), ("Dermatoscopia", 60, 20, 0)],
    "Traumatología": [("Consulta de traumatología", 75, 30, 0)],
    "Psicología": [("Sesión de psicología", 60, 50, 0)],
}

NOTES = {
    "Medicina de familia": [
        ("Dolor lumbar de 5 días", "Lumbalgia mecánica sin signos de alarma", "Antiinflamatorio, calor local y reposo relativo. Revisión en 7 días.", "Ibuprofeno 600 mg"),
        ("Control de hipertensión", "HTA controlada con tratamiento actual", "Mantener enalapril. Dieta baja en sal. Control en 3 meses.", "Enalapril 10 mg"),
        ("Tos y fiebre 3 días", "Infección respiratoria aguda de vías altas", "Paracetamol y reposo. Reevaluar si fiebre >5 días.", "Paracetamol 1 g"),
        ("Revisión analítica", "Dislipemia leve", "Medidas dietéticas, ejercicio 30 min/día y repetir analítica en 3 meses.", None),
    ],
    "Pediatría": [
        ("Fiebre y mocos desde ayer", "Catarro de vías altas", "Hidratación, lavados nasales y antitérmico si fiebre >38,5 °C.", "Paracetamol pediátrico"),
        ("Control del niño sano", "Desarrollo ponderoestatural adecuado", "Calendario vacunal al día. Próxima revisión en 6 meses.", None),
        ("Dolor de oído", "Otitis media aguda", "Amoxicilina 7 días y control si no mejora en 48 h.", "Amoxicilina 250 mg/5 ml"),
    ],
    "Ginecología": [
        ("Revisión anual", "Exploración y citología normales", "Repetir citología en 3 años. Autoexploración mamaria.", None),
        ("Dolor pélvico", "Dismenorrea primaria", "AINE durante la menstruación. Control si persiste.", "Ibuprofeno 400 mg"),
        ("Control de embarazo 20 semanas", "Gestación normoevolutiva", "Ecografía morfológica normal. Siguiente control a las 28 semanas.", None),
    ],
    "Logopedia": [
        ("Dislalia en fonemas /r/ y /s/", "Retraso fonológico leve", "Ejercicios de praxias y articulación 10 min/día. Siguiente sesión en 1 semana.", None),
        ("Tartamudez en edad escolar", "Disfemia evolutiva", "Técnicas de respiración y habla pausada. Pautas a la familia.", None),
        ("Rehabilitación de la voz", "Disfonía funcional", "Higiene vocal y ejercicios de resonancia.", None),
    ],
    "Cardiología": [
        ("Palpitaciones ocasionales", "ECG sinusal sin alteraciones", "Holter 24 h. Evitar estimulantes.", None),
        ("Seguimiento tras infarto", "Evolución favorable", "Mantener doble antiagregación y estatina. Rehabilitación cardiaca.", "Atorvastatina 40 mg"),
    ],
    "Urología": [
        ("Síntomas urinarios bajos", "Hiperplasia benigna de próstata leve", "Tamsulosina 0,4 mg. PSA y control en 6 meses.", "Tamsulosina 0,4 mg"),
        ("Cólico renal", "Litiasis ureteral 4 mm", "Analgesia e hidratación. Ecografía de control.", "Diclofenaco 50 mg"),
    ],
    "Dermatología": [
        ("Lunar que ha cambiado", "Nevus melanocítico benigno en dermatoscopia", "Control anual con fotografía.", None),
        ("Acné moderado", "Acné inflamatorio", "Tratamiento tópico con adapaleno y revisión en 8 semanas.", "Adapaleno 0,1 %"),
    ],
    "Traumatología": [
        ("Esguince de tobillo", "Esguince grado II", "Inmovilización 10 días, hielo y fisioterapia.", "Ibuprofeno 600 mg"),
        ("Dolor de hombro", "Tendinopatía del manguito rotador", "Rehabilitación y AINE 7 días.", "Naproxeno 500 mg"),
    ],
    "Psicología": [
        ("Ansiedad y problemas de sueño", "Trastorno de ansiedad leve", "Terapia cognitivo-conductual semanal. Técnicas de relajación.", None),
        ("Duelo", "Reacción adaptativa", "Sesiones de apoyo y seguimiento mensual.", None),
    ],
}

KIDS = ["Lucas Romero", "Sofía Delgado", "Mateo Gil", "Valeria Cano", "Hugo Santos", "Martina Ríos", "Leo Fuentes", "Julia Crespo",
        "Daniel Ibáñez", "Noa Vera", "Álvaro Peña", "Emma Soler"]
SPEECH = ["Pablo Marín", "Alba Torres", "Iker Duran", "Claudia Mena", "Biel Pons", "Irene Carrasco", "Adrián Lorenzo", "Candela Vidal"]


GRID = [(h, m) for h in (9, 10, 11, 12, 13, 16, 17, 18, 19) for m in (0, 30)]


# accounts that already exist in the live demo and must be REUSED (not duplicated) as the family doctors
ALIASES = {"familia1": ["beatrizjc87@gmail.com"], "carlos": ["carlos.demo@telemed.es"]}


def merge_user(db: Session, dup: User, keep: User) -> dict:
    """Maintenance: move everything a duplicate doctor owns to another one, re-seal the affected note chains, delete the duplicate."""
    from app.models.documents import SelfInvoice
    from app.models.history import ClinicalRecord
    from app.services.records import rehash_patient

    patients = {r.patient_id for r in db.query(ClinicalRecord).filter(ClinicalRecord.author_id == dup.id).all()}
    moved = {}
    for model, col in ((Consultation, "doctor_id"), (Prescription, "doctor_id"), (ClinicalDocument, "doctor_id"),
                       (AgendaBlock, "doctor_id"), (SelfInvoice, "doctor_id"), (ClinicalRecord, "author_id")):
        moved[model.__tablename__] = db.query(model).filter(getattr(model, col) == dup.id).update({col: keep.id}, synchronize_session=False)
    db.flush()
    for pid in patients:  # authorship is part of each note's hash: re-seal (logged maintenance action)
        rehash_patient(db, pid)
    db.delete(dup)
    db.commit()
    return moved


def seed_full_demo(db: Session, clinic: Clinic, owner: User | None = None) -> dict:
    from app.api.clinic import _build_invoice, _record_hash, _sync_consultation_payment

    rng = random.Random(42)
    primary = db.query(Clinic).order_by(Clinic.id).first().id == clinic.id
    email = lambda key: f"{key}.demo@telemed.es" if primary else f"{key}.demo{clinic.id}@telemed.es"  # noqa: E731
    if db.query(User).filter(User.email == email("pediatria1")).first():
        return {"skipped": True}
    owner = owner or db.query(User).filter(User.clinic_id == clinic.id, User.role == "owner").first() or \
        db.query(User).filter(User.clinic_id == clinic.id).first()
    pw = get_password_hash(PASSWORD)

    # ── team ────────────────────────────────────────────────────────────────
    doctors: list[User] = []
    for i, (key, name, spec) in enumerate(STAFF):
        u = (db.query(User).filter(User.clinic_id == clinic.id, User.full_name == name).first()
             or db.query(User).filter(User.email == email(key)).first()
             or (db.query(User).filter(User.email.in_(ALIASES.get(key, []))).first() if primary else None))
        if not u:
            u = User(email=email(key), full_name=name, hashed_password=pw, role="specialist", is_active=True, is_first_login=False,
                     license_number=f"DEMO-{clinic.id}-{1000 + i}", clinic_id=clinic.id)
            db.add(u)
        u.is_medical_professional, u.specialty = True, spec
        u.commission_pct = u.commission_pct or Decimal(str(rng.choice([55, 60, 65])))
        u.tax_id = u.tax_id or f"{12345600 + i}A"
        u.address = u.address or f"Calle Mayor {10 + i}, Madrid"
        u.irpf_pct = u.irpf_pct if u.irpf_pct is not None else Decimal("15")
        doctors.append(u)
    db.flush()
    if not db.query(User).filter(User.clinic_id == clinic.id, User.role == "reception").first():
        db.add(User(email=email("recepcion"), full_name="Recepción Demo", hashed_password=pw, role="reception", is_active=True,
                    is_first_login=False, clinic_id=clinic.id))

    # ── services / tariffs ─────────────────────────────────────────────────────
    svc: dict[str, list[ClinicService]] = {}
    for spec, items in SERVICES.items():
        for name, price, mins, first in items:
            s = db.query(ClinicService).filter(ClinicService.clinic_id == clinic.id, ClinicService.name == name).first()
            if not s:
                s = ClinicService(clinic_id=clinic.id, name=name, specialty=spec, price=Decimal(price), tax_pct=0, duration_minutes=mins,
                                  first_visit_discount_pct=Decimal(first))
                db.add(s)
            svc.setdefault(spec, []).append(s)
    db.flush()

    # ── patients (adults already exist; add children + speech-therapy patients) ───────────
    def mk_patients(names, tag):
        out = []
        for i, n in enumerate(names):
            p = Patient(full_name=n, email=f"{tag}{i}.{clinic.id}@demo.telemed.es", phone=f"6{rng.randint(10000000, 99999999)}",
                        tax_id=f"{rng.randint(10000000, 99999999)}{rng.choice('TRWAGMYFPDXBNJZSQVHLCKE')}", address=f"Calle Real {rng.randint(1, 90)}, Madrid",
                        clinic_id=clinic.id)
            db.add(p)
            out.append(p)
        db.flush()
        return out

    kids, speech = mk_patients(KIDS, "nino"), mk_patients(SPEECH, "logo")
    adults = db.query(Patient).filter(Patient.clinic_id == clinic.id, ~Patient.email.like("%@demo.telemed.es")).limit(60).all()
    if len(adults) < 25:
        adults += mk_patients([f"{a} {b}" for a, b in zip(["María", "José", "Ana", "Luis", "Carmen", "Pedro", "Lucía", "Jorge", "Rosa", "Miguel", "Pilar", "Raúl", "Nuria", "Iván", "Eva", "Óscar", "Elena", "Sergio", "Marta", "Diego"],
                                                         ["García", "Pérez", "López", "Ruiz", "Martín", "Sanz", "Gómez", "Díaz", "Moreno", "Vega", "Ortiz", "Rubio", "Marín", "Soto", "Nieto", "Cruz", "Gil", "Prieto", "Calvo", "Rey"])], "adulto")
    pool = {"Pediatría": kids, "Logopedia": speech}

    # ── insurance policies on ~30% of adults ──────────────────────────────────────
    insurers = db.query(InsuranceProvider).filter(InsuranceProvider.clinic_id == clinic.id).all()
    if not insurers:
        insurers = [InsuranceProvider(clinic_id=clinic.id, name=n, payment_days=30, default_coverage_pct=Decimal("80")) for n in ("Adeslas", "Sanitas", "DKV", "Asisa")]
        db.add_all(insurers)
        db.flush()
    insured: dict[int, Insurance] = {}
    for p in adults[: max(8, len(adults) // 3)]:
        prov = rng.choice(insurers)
        insured[p.id] = Insurance(patient_id=p.id, clinic_id=clinic.id, provider_id=prov.id, provider_name=prov.name,
                                  policy_number=f"POL-{rng.randint(100000, 999999)}", coverage_percentage=Decimal("80"), is_active=True)
        db.add(insured[p.id])
    db.flush()

    # ── agenda: -7 .. +10 days, every doctor ───────────────────────────────────────
    now = datetime.utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    made = {"consultations": 0, "records": 0, "invoices": 0, "prescriptions": 0}
    completed: list[tuple[Consultation, User, ClinicService]] = []
    for d in doctors:
        spec = d.specialty
        services = svc[spec]
        notes = NOTES[spec]
        patients = pool.get(spec, adults)
        for off in range(-7, 11):
            day = today + timedelta(days=off)
            if day.weekday() >= 5:
                continue
            busy: list[tuple[datetime, datetime]] = []
            for _ in range(rng.randint(2, 5)):
                h, m = rng.choice(GRID)
                s = services[0] if rng.random() < 0.8 else services[-1]
                start = day.replace(hour=h, minute=m)
                end = start + timedelta(minutes=s.duration_minutes)
                if any(start < b1 and end > b0 for b0, b1 in busy):  # never double-book a doctor
                    continue
                busy.append((start, end))
                p = rng.choice(patients)
                past = start < now - timedelta(minutes=s.duration_minutes)
                if past:
                    st = rng.choices([ConsultationStatus.COMPLETED, ConsultationStatus.NO_SHOW, ConsultationStatus.CANCELLED], [82, 9, 9])[0]
                elif start < now + timedelta(minutes=s.duration_minutes):
                    st = rng.choice([ConsultationStatus.IN_PROGRESS, ConsultationStatus.WAITING])
                else:
                    st = ConsultationStatus.CONFIRMED if rng.random() < 0.9 else ConsultationStatus.PENDING
                note = rng.choice(notes)
                c = Consultation(patient_id=p.id, doctor_id=d.id, clinic_id=clinic.id, consultation_type=rng.choice(["in_person", "in_person", "in_person", "phone"]),
                                 specialty=spec, reason_for_visit=note[0], scheduled_at=start, duration_minutes=s.duration_minutes,
                                 status=st.value, service_id=s.id, price=s.price, remind_whatsapp=(not past and rng.random() < 0.6),
                                 started_at=start if st in (ConsultationStatus.COMPLETED, ConsultationStatus.IN_PROGRESS) else None,
                                 ended_at=start + timedelta(minutes=s.duration_minutes) if st == ConsultationStatus.COMPLETED else None,
                                 created_at=start - timedelta(days=rng.randint(1, 10)))
                db.add(c)
                db.flush()
                made["consultations"] += 1
                if st == ConsultationStatus.COMPLETED:
                    completed.append((c, d, s, note))
    db.flush()

    # ── clinical notes (signed by their doctor), prescriptions ─────────────────────
    for c, d, s, note in completed:
        patient = db.query(Patient).filter(Patient.id == c.patient_id).first()
        add_record(db, patient, d.id, {"chief_complaint": note[0], "assessment": note[1], "plan": note[2], "medications": note[3],
                                       "allergies": rng.choice(["Sin alergias conocidas", "Sin alergias conocidas", "Alergia a penicilina", "Alergia a AINEs"]),
                                       "background": rng.choice(["Sin antecedentes de interés", "HTA", "Diabetes tipo 2", "Asma", "Dislipemia"])},
                   created_at=c.ended_at)
        made["records"] += 1
        if note[3] and rng.random() < 0.7:
            rx = Prescription(consultation_id=c.id, patient_id=patient.id, doctor_id=d.id, clinic_id=clinic.id, diagnosis=note[1],
                              prescription_date=c.scheduled_at.date(), status="active")
            rx.items.append(PrescriptionItem(medication_name=note[3], dosage="según pauta", frequency="cada 8 h" if "Ibuprofeno" in note[3] or "Paracetamol" in note[3] else "cada 24 h", duration="7 días", route="oral"))
            db.add(rx)
            made["prescriptions"] += 1

    # ── invoices: most paid (cash/card), some pending; insured patients split insurer/copay ───────────────
    for c, d, s, note in completed:
        if rng.random() < 0.08:
            continue  # not invoiced yet -> shows the "Facturar" action
        pol = insured.get(c.patient_id)
        invs = []
        fee = Decimal(c.price)
        if pol and fee > 0:
            insurer_share = (fee * Decimal("0.8")).quantize(Decimal("0.01"))
            invs.append(_build_invoice(db, clinic, owner, patient_id=c.patient_id, payer_type="insurer", insurer_id=pol.provider_id, consultation_id=c.id,
                                       lines=[{"description": f"{s.name} (cobertura {pol.provider_name})", "quantity": 1, "unit_price": insurer_share, "tax_pct": 0}],
                                       due_date=None, notes=f"Póliza {pol.policy_number}"))
            fee = fee - insurer_share
        invs.append(_build_invoice(db, clinic, owner, patient_id=c.patient_id, payer_type="patient", insurer_id=None, consultation_id=c.id,
                                   lines=[{"description": f"{s.name} — {c.scheduled_at:%d/%m/%Y}", "quantity": 1, "unit_price": fee, "tax_pct": 0}],
                                   due_date=None, notes=None))
        for inv in invs:
            inv.issue_date = c.scheduled_at.date()
            made["invoices"] += 1
            if inv.payer_type == "patient" and rng.random() < 0.8:
                inv.status, inv.paid_at, inv.payment_method = "paid", c.ended_at, rng.choice(["cash", "card", "card"])
                db.flush()
                _sync_consultation_payment(db, inv, inv.payment_method)
            elif inv.payer_type == "insurer" and rng.random() < 0.4:
                inv.status, inv.paid_at, inv.payment_method = "paid", c.ended_at + timedelta(days=20), "transfer"
    db.flush()

    # ── packages (bonos) for speech-therapy patients ─────────────────────────────────────
    logo_service = svc["Logopedia"][0]
    for i, p in enumerate(speech[:4]):
        inv = _build_invoice(db, clinic, owner, patient_id=p.id, payer_type="patient", insurer_id=None, consultation_id=None,
                             lines=[{"description": "Bono: 10 sesiones de logopedia", "quantity": 1, "unit_price": Decimal("300"), "tax_pct": 0}], due_date=None, notes=None)
        inv.status, inv.paid_at, inv.payment_method = "paid", now - timedelta(days=14), "card"
        db.flush()
        db.add(PatientPackage(clinic_id=clinic.id, patient_id=p.id, service_id=logo_service.id, name="Bono 10 sesiones de logopedia", total_sessions=10,
                              used_sessions=rng.randint(2, 7), price=Decimal("300"), valid_until=date.today() + timedelta(days=330), invoice_id=inv.id))

    # ── documents: attendance certificates and a medical report ────────────────────────
    year = now.year
    for i, (c, d, s, note) in enumerate(rng.sample(completed, min(6, len(completed)))):
        p = db.query(Patient).filter(Patient.id == c.patient_id).first()
        db.add(ClinicalDocument(clinic_id=clinic.id, patient_id=p.id, doctor_id=d.id, consultation_id=c.id, number=f"DOC-{year}-{9000 + clinic.id * 100 + i}",
                                doc_type="attendance", title="Certificado de asistencia",
                                body=f"Certifico que {p.full_name} ha acudido a consulta de {d.specialty} en {clinic.name} el día {c.scheduled_at:%d/%m/%Y}.",
                                valid_from=c.scheduled_at.date(), created_at=c.ended_at))

    # ── lab results (add-on) for some adults: 3 measurements each ────────────────────────
    for p in adults[:8]:
        for k, wk in enumerate((90, 45, 3)):
            when = now - timedelta(days=wk)
            gl = rng.randint(85, 135)
            db.add(LabResult(clinic_id=clinic.id, patient_id=p.id, parameter="Glucosa", value=gl, unit="mg/dL", ref_min=70, ref_max=110, taken_at=when, source="lab", lab_name="Laboratorio Demo"))
            db.add(LabResult(clinic_id=clinic.id, patient_id=p.id, parameter="Colesterol total", value=rng.randint(160, 245), unit="mg/dL", ref_max=200, taken_at=when, source="lab", lab_name="Laboratorio Demo"))

    # ── agenda blocks ────────────────────────────────────────────────────────────────────
    for off in range(0, 14):
        day = today + timedelta(days=off)
        if day.weekday() == 3:
            db.add(AgendaBlock(clinic_id=clinic.id, doctor_id=None, start=day.replace(hour=14), end=day.replace(hour=15), reason="Sesión clínica del equipo"))
    cardio = next(d for d in doctors if d.specialty == "Cardiología")
    db.add(AgendaBlock(clinic_id=clinic.id, doctor_id=cardio.id, start=(today + timedelta(days=2)).replace(hour=9), end=(today + timedelta(days=2)).replace(hour=14), reason="Guardia hospitalaria"))

    # invoices were back-dated above (issue_date is part of the hash): re-seal this clinic's invoice chain
    from app.models.clinic_ops import PatientInvoice

    prev = ""
    for inv in db.query(PatientInvoice).filter(PatientInvoice.clinic_id == clinic.id).order_by(PatientInvoice.id):
        inv.prev_hash = prev
        inv.record_hash = _record_hash(inv)
        prev = inv.record_hash

    # ── every released add-on switched on so nothing is hidden in the demo ─────────────────
    for a in db.query(Addon).filter(Addon.released.isnot(False), Addon.is_active.is_(True)).all():
        row = db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic.id, ClinicAddon.addon_code == a.code).first()
        if not row:
            db.add(ClinicAddon(clinic_id=clinic.id, addon_code=a.code, enabled=True, notes="Demo"))
        else:
            row.enabled = True
    db.commit()
    return {"skipped": False, "doctors": len(doctors), **made}
