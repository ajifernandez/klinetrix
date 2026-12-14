"""Commercial demo seed: 5 star patients with complete, coherent histories.

Idempotent: skips everything if the first star patient already exists.
Uses a clinic's existing active medical professional; it does not create demo users.
"""
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService, InsuranceProvider, PatientInvoice, PatientInvoiceLine
from app.models.consultation import Consultation, ConsultationStatus, Payment, PaymentStatus
from app.models.consent import PatientConsent
from app.models.dental import (
    ClinicLocation,
    DentalChair,
    DentalChartRevision,
    DentalTreatmentCatalog,
    DentalTreatmentItem,
    DentalTreatmentPhase,
    DentalTreatmentPlan,
)
from app.models.nutrition import NutritionAssessment
from app.models.tanita import TanitaMeasurement
from app.features.clinical_management.application.therapy_seed import seed_therapy_example
from app.features.clinical_management.application.audiology_seed import seed_audiology_example
from app.features.clinical_management.application.diagnostic_seed import seed_diagnostic_example
from app.models.history import ClinicalRecord
from app.models.insurance import Insurance
from app.models.user import Patient, User
from app.services.records import add_record, record_hash, _last_hash


# ── Sentinel for idempotency ──────────────────────────────────────────────
_SENTINEL_EMAIL = "roberto.garcia.mendez@example.test"


def _seed_dental_demo(db: Session, clinic: Clinic, doctor: User, now: datetime, today: datetime) -> dict:
    """Populate the dental vertical without creating medical histories or insurance data."""
    from app.core.clinic_config import default_modules_for

    modules = clinic.enabled_modules
    if modules is None:
        modules = default_modules_for(clinic.clinic_type)
    location = None
    chairs = []
    if "agenda_by_chair" in modules or "multi_site" in modules:
        location = db.query(ClinicLocation).filter(
            ClinicLocation.clinic_id == clinic.id,
        ).order_by(ClinicLocation.id).first()
        if not location:
            location = ClinicLocation(
                clinic_id=clinic.id,
                name="Sede dental demo",
                address="Dirección de muestra",
            )
            db.add(location)
            db.flush()
    if "agenda_by_chair" in modules and location:
        chairs = db.query(DentalChair).filter(
            DentalChair.clinic_id == clinic.id,
            DentalChair.location_id == location.id,
            DentalChair.is_active.is_(True),
        ).order_by(DentalChair.id).all()
        for chair_name in ("Sillón 1", "Sillón 2"):
            if not any(chair.name == chair_name for chair in chairs):
                chair = DentalChair(
                    clinic_id=clinic.id,
                    location_id=location.id,
                    name=chair_name,
                )
                db.add(chair)
                chairs.append(chair)
        db.flush()

    catalog_by_code = {
        item.code: item
        for item in db.query(DentalTreatmentCatalog).filter(
            DentalTreatmentCatalog.clinic_id == clinic.id
        ).all()
    }
    sample_catalog = (
        ("OD-001", "Primera visita odontológica", Decimal("55"), 45),
        ("OD-002", "Limpieza dental", Decimal("70"), 45),
        ("OD-003", "Revisión dental", Decimal("35"), 30),
        ("OD-004", "Obturación", Decimal("95"), 45),
        ("OD-005", "Endodoncia", Decimal("260"), 90),
        ("OD-006", "Extracción dental", Decimal("120"), 60),
        ("OD-007", "Implante dental", Decimal("850"), 90),
        ("OD-008", "Corona dental", Decimal("420"), 90),
        ("OD-009", "Puente dental", Decimal("900"), 120),
    )
    for code, name, price, duration in sample_catalog:
        if code in catalog_by_code:
            continue
        item = DentalTreatmentCatalog(
            clinic_id=clinic.id,
            code=code,
            name=name,
            specialty="Odontología General",
            price=price,
            tax_pct=0,
            duration_minutes=duration,
        )
        db.add(item)
        catalog_by_code[code] = item

    existing_service_names = {
        service.name for service in db.query(ClinicService).filter(
            ClinicService.clinic_id == clinic.id
        ).all()
    }
    for name, price, duration in (
        ("Primera visita odontológica", Decimal("55"), 45),
        ("Limpieza dental", Decimal("70"), 45),
        ("Revisión dental", Decimal("35"), 30),
    ):
        if name not in existing_service_names:
            db.add(ClinicService(
                clinic_id=clinic.id,
                name=name,
                price=price,
                tax_pct=0,
                duration_minutes=duration,
            ))
            existing_service_names.add(name)

    patient_specs = (
        ("Ana Martín (demo)", _SENTINEL_EMAIL, "612345001"),
        ("Luis Gómez (demo)", "luis.gomez@example.test", "612345002"),
        ("Marta Ruiz (demo)", "marta.ruiz@example.test", "612345003"),
        ("Pablo Serra (demo)", "pablo.serra@example.test", "612345004"),
        ("Lucía Torres (demo)", "lucia.torres@example.test", "612345005"),
    )
    patients = []
    for name, email, phone in patient_specs:
        local, domain = email.rsplit("@", 1)
        patient = Patient(
            full_name=name,
            email=f"{local}.clinic{clinic.id}@{domain}",
            phone=phone,
            address="Dirección de muestra",
            clinic_id=clinic.id,
        )
        db.add(patient)
        db.flush()
        patients.append(patient)
        if "digital_consents" in modules:
            db.add(PatientConsent(
                patient_id=patient.id,
                clinic_id=clinic.id,
                consent_type="data_processing",
                version="1.0",
                is_active=True,
                consented_at=now,
                ip_address="192.168.1.100",
                notes="Consentimiento de demostración",
            ))

    appointment_dates = (
        today - timedelta(days=14) + timedelta(hours=9),
        today - timedelta(days=3) + timedelta(hours=10, minutes=30),
        today + timedelta(days=1, hours=9),
        today + timedelta(days=2, hours=11),
        today + timedelta(days=4, hours=15),
    )
    reasons = (
        "Primera visita odontológica",
        "Limpieza dental",
        "Revisión bucodental",
        "Valoración de caries",
        "Seguimiento de tratamiento",
    )
    for index, (patient, scheduled_at, reason) in enumerate(zip(patients, appointment_dates, reasons)):
        status = (
            ConsultationStatus.COMPLETED
            if scheduled_at < today
            else ConsultationStatus.CONFIRMED
        )
        chair = chairs[index % len(chairs)] if chairs else None
        db.add(Consultation(
            patient_id=patient.id,
            doctor_id=doctor.id,
            clinic_id=clinic.id,
            consultation_type="in_person",
            specialty="Odontología General",
            reason_for_visit=reason,
            scheduled_at=scheduled_at,
            duration_minutes=chair and catalog_by_code.get("OD-001").duration_minutes or 30,
            status=status.value,
            price=Decimal("55"),
            location_id=location.id if chair and location else None,
            chair_id=chair.id if chair else None,
        ))

    if patients and "odontogram" in modules:
        chart = {
            "16": {"oclusal_incisal": {"finding": "caries", "planned": True, "note": "Hallazgo de ejemplo"}},
            "21": {"vestibular": {"finding": "corona", "planned": True}},
        }
        db.add(DentalChartRevision(
            clinic_id=clinic.id,
            patient_id=patients[0].id,
            odontogram=chart,
            periodontogram={
                "16": {"buccal": {"pocket_depth_mm": 3, "bleeding": False}},
            } if "periodontogram" in modules else {},
            note="Revisión de demostración; valoración del profesional.",
            recorded_by_id=doctor.id,
        ))

        if "dental_treatment_plans" in modules:
            plan = DentalTreatmentPlan(
                clinic_id=clinic.id,
                patient_id=patients[0].id,
                title="Plan dental de demostración",
                status="draft",
                notes="Presupuesto de ejemplo pendiente de revisión profesional.",
                created_by_id=doctor.id,
            )
            phase = DentalTreatmentPhase(
                clinic_id=clinic.id,
                name="Fase 1 · Saneamiento",
                position=1,
            )
            obturation = catalog_by_code.get("OD-004")
            if obturation:
                phase.items.append(DentalTreatmentItem(
                    clinic_id=clinic.id,
                    catalog_item_id=obturation.id,
                    tooth_number="16",
                    surface="oclusal_incisal",
                    name=obturation.name,
                    notes="Tratamiento de ejemplo seleccionado por el profesional.",
                    quantity=1,
                    unit_price=obturation.price,
                    tax_pct=obturation.tax_pct,
                ))
            plan.phases.append(phase)
            db.add(plan)

    db.commit()
    return {
        "skipped": False,
        "patients": len(patients),
        "consultations": len(appointment_dates),
        "invoices": 0,
        "consents": len(patients) if "digital_consents" in modules else 0,
        "insurances": 0,
        "vertical": "dental",
        "budgets": 1 if "dental_treatment_plans" in modules else 0,
    }


def _seed_profile_demo(
    db: Session,
    clinic: Clinic,
    doctor: User,
    now: datetime,
    today: datetime,
    selected_specialties: list[str] | None = None,
    include_sentinel: bool = True,
) -> dict:
    """Seed services and visits for each selected non-dental profile."""
    from app.core.clinic_config import CLINIC_PROFILES, default_modules_for_specialties

    profile_data = {
        "general_medicine": (
            "Medicina de familia",
            (("Primera consulta", Decimal("60"), 45), ("Consulta de revisión", Decimal("40"), 30)),
            ("Revisión anual", "Dolor lumbar", "Control de tensión", "Primera visita"),
        ),
        "physiotherapy": (
            "Fisioterapia",
            (("Sesión de fisioterapia", Decimal("50"), 45), ("Valoración funcional", Decimal("65"), 60)),
            ("Valoración inicial", "Rehabilitación de hombro", "Dolor lumbar", "Readaptación funcional"),
        ),
        "aesthetic": (
            "Medicina estética",
            (("Valoración estética", Decimal("50"), 30), ("Tratamiento facial", Decimal("120"), 60)),
            ("Valoración facial", "Seguimiento de tratamiento", "Consulta dermatológica", "Tratamiento estético"),
        ),
        "psychology": (
            "Psicología",
            (("Primera sesión", Decimal("65"), 60), ("Sesión de seguimiento", Decimal("55"), 50)),
            ("Primera sesión", "Seguimiento terapéutico", "Sesión de psicología", "Valoración inicial"),
        ),
        "podiatry": (
            "Podología",
            (("Quiropodia", Decimal("38"), 30), ("Estudio biomecánico", Decimal("75"), 60)),
            ("Quiropodia", "Estudio biomecánico", "Valoración de pisada", "Primera visita"),
        ),
        "ophthalmology": (
            "Oftalmología",
            (("Consulta oftalmológica", Decimal("70"), 40), ("Revisión visual", Decimal("45"), 30)),
            ("Revisión visual", "Valoración oftalmológica", "Control de visión", "Primera visita"),
        ),
        "nutrition": (
            "Nutrición y dietética",
            (("Valoración nutricional", Decimal("65"), 60), ("Seguimiento nutricional", Decimal("45"), 30)),
            ("Valoración nutricional inicial", "Seguimiento de hábitos", "Revisión nutricional", "Seguimiento de objetivos"),
        ),
        "speech_therapy": (
            "Logopedia",
            (("Valoración logopédica", Decimal("60"), 45), ("Sesión de logopedia", Decimal("45"), 45)),
            ("Valoración de comunicación", "Sesión de seguimiento", "Revisión de objetivos", "Primera sesión"),
        ),
        "occupational_therapy": (
            "Terapia ocupacional",
            (("Valoración funcional", Decimal("65"), 60), ("Sesión de terapia ocupacional", Decimal("50"), 45)),
            ("Valoración funcional", "Sesión de seguimiento", "Revisión de objetivos", "Primera sesión"),
        ),
        "chiropractic": (
            "Quiropráctica",
            (("Valoración quiropráctica", Decimal("65"), 45), ("Sesión de seguimiento", Decimal("50"), 30)),
            ("Valoración inicial", "Seguimiento de sesión", "Revisión de objetivos", "Primera sesión"),
        ),
        "audiology": (
            "Audiología",
            (("Valoración auditiva", Decimal("65"), 45), ("Revisión auditiva", Decimal("45"), 30)),
            ("Valoración auditiva", "Revisión de resultados", "Seguimiento auditivo", "Primera evaluación"),
        ),
        "ambulatory_diagnostics": (
            "Diagnóstico ambulatorio",
            (("Prueba ambulatoria", Decimal("75"), 45), ("Revisión de resultados", Decimal("40"), 30)),
            ("Prueba ambulatoria", "Revisión de resultados", "Valoración de prueba", "Primera prueba"),
        ),
        "polyclinic": (
            "Atención multidisciplinar",
            (("Primera consulta", Decimal("60"), 45), ("Consulta de revisión", Decimal("40"), 30)),
            ("Consulta de medicina general", "Revisión odontológica", "Sesión de fisioterapia", "Consulta de seguimiento"),
        ),
    }
    specialties = selected_specialties or [clinic.clinic_type or "general_medicine"]
    specialties = [code for code in specialties if code in profile_data] or ["general_medicine"]
    modules = clinic.enabled_modules
    if modules is None:
        modules = default_modules_for_specialties(specialties, clinic.clinic_type)

    profile_services = {code: profile_data[code][1] for code in specialties}
    existing_services = {
        service.name for service in db.query(ClinicService).filter(
            ClinicService.clinic_id == clinic.id
        ).all()
    }
    for services in profile_services.values():
        for name, price, duration in services:
            if name not in existing_services:
                db.add(ClinicService(
                    clinic_id=clinic.id,
                    name=name,
                    price=price,
                    tax_pct=0,
                    duration_minutes=duration,
                ))
                existing_services.add(name)

    location = None
    chairs = []
    if "agenda_by_chair" in modules or "multi_site" in modules:
        location = db.query(ClinicLocation).filter(
            ClinicLocation.clinic_id == clinic.id
        ).order_by(ClinicLocation.id).first()
        if not location:
            location = ClinicLocation(
                clinic_id=clinic.id, name="Sede de demo", address="Dirección de muestra"
            )
            db.add(location)
            db.flush()
    if "agenda_by_chair" in modules and location:
        chairs = db.query(DentalChair).filter(
            DentalChair.clinic_id == clinic.id,
            DentalChair.location_id == location.id,
            DentalChair.is_active.is_(True),
        ).order_by(DentalChair.id).all()
        for chair_name in ("Gabinete 1", "Gabinete 2"):
            if len(chairs) >= 2:
                break
            chair = DentalChair(
                clinic_id=clinic.id, location_id=location.id, name=chair_name
            )
            db.add(chair)
            chairs.append(chair)
        db.flush()

    base_patients = (
        ("Ana Martín (demo)", _SENTINEL_EMAIL, "612345001"),
        ("Luis Gómez (demo)", "luis.gomez@example.test", "612345002"),
        ("Marta Ruiz (demo)", "marta.ruiz@example.test", "612345003"),
        ("Pablo Serra (demo)", "pablo.serra@example.test", "612345004"),
    )
    visit_dates = (
        today - timedelta(days=10) + timedelta(hours=9),
        today - timedelta(days=2) + timedelta(hours=10),
        today + timedelta(days=1, hours=9),
        today + timedelta(days=3, hours=11),
    )
    patients_count = 0
    consultations_count = 0
    for profile_index, code in enumerate(specialties):
        specialty, services, reasons = profile_data[code]
        for index, (name, email, phone) in enumerate(base_patients):
            local, domain = email.rsplit("@", 1)
            if not include_sentinel or patients_count:
                email = f"{local}.{code}.{clinic.id}.{patients_count}@{domain}"
            else:
                email = f"{local}.clinic{clinic.id}@{domain}"
            patient = Patient(
                full_name=name,
                email=email,
                phone=phone,
                address="Dirección de muestra",
                clinic_id=clinic.id,
            )
            db.add(patient)
            db.flush()
            if "digital_consents" in modules:
                db.add(PatientConsent(
                    patient_id=patient.id,
                    clinic_id=clinic.id,
                    consent_type="data_processing",
                    version="1.0",
                    is_active=True,
                    consented_at=now,
                    ip_address="192.168.1.100",
                    notes="Consentimiento de demostración",
                ))

            scheduled_at = visit_dates[index] + timedelta(days=profile_index * 7)
            profile_modules = set(CLINIC_PROFILES[code]["default_modules"])
            chair = (
                chairs[consultations_count % len(chairs)]
                if chairs and "agenda_by_chair" in profile_modules
                else None
            )
            service = services[index % len(services)]
            db.add(Consultation(
                patient_id=patient.id,
                doctor_id=doctor.id,
                clinic_id=clinic.id,
                consultation_type="in_person",
                specialty=specialty,
                reason_for_visit=reasons[index],
                scheduled_at=scheduled_at,
                duration_minutes=service[2],
                status=(
                    ConsultationStatus.COMPLETED.value
                    if scheduled_at < today
                    else ConsultationStatus.CONFIRMED.value
                ),
                price=service[1],
                location_id=location.id if location else None,
                chair_id=chair.id if chair else None,
            ))
            if code == "nutrition" and {
                "nutrition_followup", "tanita_measurements"
            }.issubset(modules):
                for assessment_type, days_ago, weight, body_fat in (
                    ("initial", 90, 82.0 + index * 1.2, 27.5 + index * 0.6),
                    ("follow_up", 14, 80.5 + index * 1.1, 26.4 + index * 0.5),
                ):
                    measured_at = scheduled_at - timedelta(days=days_ago)
                    measurement = TanitaMeasurement(
                        clinic_id=clinic.id,
                        patient_id=patient.id,
                        measured_at=measured_at,
                        source="manual",
                        metrics={
                            "weight": round(weight, 1),
                            "body_fat_pct": round(body_fat, 1),
                            "muscle_mass": round(31.0 + index * 0.2, 1),
                            "bmi": round(28.0 + index * 0.4, 1),
                        },
                        segmental_metrics={},
                        created_by_id=doctor.id,
                    )
                    db.add(measurement)
                    db.flush()
                    db.add(NutritionAssessment(
                        clinic_id=clinic.id,
                        patient_id=patient.id,
                        tanita_measurement_id=measurement.id,
                        assessment_type=assessment_type,
                        recorded_at=measured_at,
                        dietary_pattern="Ejemplo ficticio de patrón y horarios de alimentación.",
                        goals=["Registrar hábitos entre consultas", "Revisar evolución en el seguimiento"],
                        professional_notes="Dato de demostración; requiere valoración profesional.",
                        created_by_id=doctor.id,
                    ))
            if code in {"speech_therapy", "occupational_therapy", "chiropractic"} and "therapy_management" in modules:
                seed_therapy_example(
                    db,
                    clinic.id,
                    patient,
                    doctor,
                    code,
                    scheduled_at - timedelta(days=60),
                    scheduled_at - timedelta(days=14),
                    reasons[index],
                )
            if code == "audiology" and "audiology_assessments" in modules:
                for days_ago, offset in ((90, 2.0), (14, 0.0)):
                    seed_audiology_example(
                        db,
                        clinic.id,
                        patient,
                        doctor,
                        scheduled_at - timedelta(days=days_ago),
                        offset_db=offset,
                    )
            if code == "ambulatory_diagnostics" and "diagnostic_workflow" in modules:
                seed_diagnostic_example(
                    db,
                    clinic.id,
                    patient,
                    doctor,
                    scheduled_at - timedelta(days=30),
                    scheduled_at - timedelta(days=14),
                    index=patients_count,
                )
            patients_count += 1
            consultations_count += 1

    db.commit()
    return {
        "skipped": False,
        "patients": patients_count,
        "consultations": consultations_count,
        "invoices": 0,
        "consents": patients_count if "digital_consents" in modules else 0,
        "insurances": 0,
        "vertical": clinic.clinic_type,
        "clinic_specialties": specialties,
    }


def seed_commercial_demo(db: Session, clinic: Clinic) -> dict:
    """Create 5 realistic star patients with full clinical histories for sales demos.

    Patients:
      1. Roberto García Méndez — crónico (HTA + diabetes tipo 2), 5 visitas
      2. Laura Fernández Ruiz — aguda (infección respiratoria), 2 visitas
      3. Antonio López Serrano — post-operatorio (cadera), 3 visitas, evolución
      4. Carmen Martín Vega — primera consulta (ansiedad), 1 visita
      5. Miguel Sánchez Torres — con aseguradora (Sanitas), copagos y coberturas

    Consultations spread across statuses: COMPLETED, CONFIRMED, IN_PROGRESS, CANCELLED, NO_SHOW.
    """
    # Encrypted emails are non-deterministic; use their deterministic blind index.
    from app.core.security import blind_index

    clinic_sentinel = _SENTINEL_EMAIL.replace("@", f".clinic{clinic.id}@")
    sentinel_hashes = [blind_index(clinic_sentinel), blind_index(_SENTINEL_EMAIL)]
    if db.query(Patient).filter(
        Patient.clinic_id == clinic.id, Patient.email_hash.in_(sentinel_hashes)
    ).first():
        return {"skipped": True}

    # Find a family doctor for the star patients
    from app.models.membership import ClinicMembership

    doctor_membership = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == clinic.id,
            ClinicMembership.status == "active",
            ClinicMembership.role.in_(["specialist", "medical_admin"]) | ClinicMembership.is_medical_professional.is_(True),
            User.is_active.is_(True),
        )
        .first()
    )
    doctor = doctor_membership.user if doctor_membership else None
    if not doctor:
        return {"skipped": True, "reason": "no doctor found"}

    now = datetime.utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    selected_specialties = list(clinic.clinic_specialties or [])
    if not selected_specialties:
        selected_specialties = [clinic.clinic_type or "general_medicine"]
    if "dental" in selected_specialties:
        result = _seed_dental_demo(db, clinic, doctor, now, today)
        other_specialties = [code for code in selected_specialties if code != "dental"]
        if other_specialties:
            additional = _seed_profile_demo(
                db, clinic, doctor, now, today, other_specialties, include_sentinel=False
            )
            for key in ("patients", "consultations", "consents"):
                result[key] = result.get(key, 0) + additional.get(key, 0)
        result["clinic_specialties"] = selected_specialties
        return result
    if selected_specialties != ["general_medicine"]:
        return _seed_profile_demo(
            db, clinic, doctor, now, today, selected_specialties
        )

    # ── Insurance providers (reuse or create) ──────────────────────────────
    sanitas = db.query(InsuranceProvider).filter(
        InsuranceProvider.clinic_id == clinic.id, InsuranceProvider.name == "Sanitas"
    ).first()
    if not sanitas:
        sanitas = InsuranceProvider(clinic_id=clinic.id, name="Sanitas", payment_days=30,
                                    default_coverage_pct=Decimal("80"))
        db.add(sanitas)
        db.flush()

    adeslas = db.query(InsuranceProvider).filter(
        InsuranceProvider.clinic_id == clinic.id, InsuranceProvider.name == "Adeslas"
    ).first()
    if not adeslas:
        adeslas = InsuranceProvider(clinic_id=clinic.id, name="Adeslas", payment_days=30,
                                    default_coverage_pct=Decimal("70"))
        db.add(adeslas)
        db.flush()

    # ── Helper: create a patient ───────────────────────────────────────────
    def mk_patient(name, email, phone, tax_id, address):
        local, domain = email.rsplit("@", 1)
        email = f"{local}.clinic{clinic.id}@{domain}"
        p = Patient(
            full_name=name, email=email, phone=phone,
            tax_id=tax_id, address=address, clinic_id=clinic.id,
        )
        db.add(p)
        db.flush()
        return p

    # ── Helper: create a consent ───────────────────────────────────────────
    def mk_consent(patient, consent_type="data_processing", when=None):
        c = PatientConsent(
            patient_id=patient.id, clinic_id=clinic.id,
            consent_type=consent_type, version="1.0",
            is_active=True, consented_at=when or now,
            ip_address="192.168.1.100",
            notes="Consentimiento dado en consulta",
        )
        db.add(c)

    # ── Helper: create a clinical record via add_record ────────────────────
    def mk_record(patient, data, when=None):
        add_record(db, patient, doctor.id, data, created_at=when or now)

    # ── Helper: create a consultation ──────────────────────────────────────
    def mk_consultation(patient, scheduled, status, reason, consultation_type="in_person",
                        duration=30, price=Decimal("40"), specialty="Medicina de familia",
                        jitsi_room=None):
        c = Consultation(
            patient_id=patient.id, doctor_id=doctor.id, clinic_id=clinic.id,
            consultation_type=consultation_type, specialty=specialty,
            reason_for_visit=reason, scheduled_at=scheduled,
            duration_minutes=duration, status=status.value, price=price,
            jitsi_room_name=jitsi_room,
            started_at=scheduled if status in (ConsultationStatus.COMPLETED, ConsultationStatus.IN_PROGRESS) else None,
            ended_at=scheduled + timedelta(minutes=duration) if status == ConsultationStatus.COMPLETED else None,
            created_at=scheduled - timedelta(hours=2),
        )
        db.add(c)
        db.flush()
        return c

    # ── Helper: create a payment ───────────────────────────────────────────
    def mk_payment(consultation, amount, status=PaymentStatus.COMPLETED, method="card"):
        p = Payment(
            consultation_id=consultation.id, clinic_id=clinic.id,
            amount=amount, currency="EUR", status=status.value, method=method,
            completed_at=consultation.ended_at if status == PaymentStatus.COMPLETED else None,
            created_at=consultation.created_at,
        )
        db.add(p)

    # ── Helper: create an insurance policy ─────────────────────────────────
    def mk_insurance(patient, provider, policy_number, coverage_pct=Decimal("80")):
        ins = Insurance(
            patient_id=patient.id, clinic_id=clinic.id,
            provider_id=provider.id, provider_name=provider.name,
            policy_number=policy_number, coverage_percentage=coverage_pct,
            is_active=True,
        )
        db.add(ins)
        return ins

    # ── Helper: build an invoice (simplified, no hash chain for seed) ──────
    def mk_invoice(patient, description, amount, status="paid", method="card", when=None):
        today_date = (when or now).date()
        inv = PatientInvoice(
            clinic_id=clinic.id,
            number=f"DEMO-{today_date.strftime('%Y%m%d')}-{patient.id}",
            issue_date=today_date,
            due_date=today_date + timedelta(days=15),
            patient_id=patient.id, consultation_id=None,
            payer_type="patient", insurer_id=None,
            status=status, created_by_id=doctor.id,
        )
        inv.lines.append(PatientInvoiceLine(
            description=description, quantity=1, unit_price=amount, tax_pct=0
        ))
        inv.subtotal = amount
        inv.tax_total = Decimal("0")
        inv.total = amount
        if status == "paid":
            inv.paid_at = when or now
            inv.payment_method = method
        db.add(inv)
        db.flush()
        return inv

    # ═══════════════════════════════════════════════════════════════════════
    # PATIENT 1: Roberto García Méndez — Crónico (HTA + Diabetes tipo 2)
    # ═══════════════════════════════════════════════════════════════════════
    roberto = mk_patient(
        "Roberto García Méndez", _SENTINEL_EMAIL, "612345001",
        "12345678A", "Calle Gran Vía 45, 3ºB, Madrid"
    )
    mk_consent(roberto, "data_processing", now - timedelta(days=180))

    # Visit 1: Diagnóstico inicial (6 meses atrás)
    v1 = mk_consultation(roberto, today - timedelta(days=180), ConsultationStatus.COMPLETED,
                         "Hipertensión y diabetes — diagnóstico inicial", price=Decimal("60"), duration=45)
    mk_record(roberto, {
        "chief_complaint": "Revisión anual: TA elevada, glucosa en ayunas alta",
        "background": "Sedentarismo, dieta alta en sal y azúcares. Antecedentes familiares de HTA y DM2.",
        "assessment": "HTA grado 1. Diabetes tipo 2 no insulinodependiente. Riesgo cardiovascular moderado.",
        "plan": "Iniciar Enalapril 10 mg y Metformina 850 mg BID. Dieta DASH. Ejercicio 30 min/día. Control en 1 mes.",
        "allergies": "Sin alergias conocidas",
        "medications": "Enalapril 10 mg, Metformina 850 mg BID",
    }, v1.ended_at)
    mk_payment(v1, Decimal("60"))

    # Visit 2: Control 1 mes (150 días atrás)
    v2 = mk_consultation(roberto, today - timedelta(days=150), ConsultationStatus.COMPLETED,
                         "Control HTA y diabetes — 1 mes")
    mk_record(roberto, {
        "chief_complaint": "Control de TA y glucemia tras inicio tratamiento",
        "background": "HTA + DM2 diagnosticados hace 1 mes. Adhiere a medicación.",
        "assessment": "TA 138/88 (mejora). Glucemia ayunas 165 (mejora desde 210).",
        "plan": "Mantener tratamiento. Reforzar dieta. Control en 2 meses.",
        "allergies": "Sin alergias conocidas",
        "medications": "Enalapril 10 mg, Metformina 850 mg BID",
    }, v2.ended_at)
    mk_payment(v2, Decimal("40"))

    # Visit 3: Control 2 meses (120 días atrás)
    v3 = mk_consultation(roberto, today - timedelta(days=120), ConsultationStatus.COMPLETED,
                         "Control HTA y diabetes — 2 meses")
    mk_record(roberto, {
        "chief_complaint": "Control de TA y glucemia",
        "background": "Mantiene tratamiento. HA mejorado dieta.",
        "assessment": "TA 130/82. Glucemia ayunas 140. HbA1c 7.2% (mejora desde 8.5%).",
        "plan": "Mantener. Repetir HbA1c en 3 meses. Analítica completa.",
        "allergies": "Sin alergias conocidas",
        "medications": "Enalapril 10 mg, Metformina 850 mg BID",
    }, v3.ended_at)
    mk_payment(v3, Decimal("40"))

    # Visit 4: Control 3 meses (60 días atrás)
    v4 = mk_consultation(roberto, today - timedelta(days=60), ConsultationStatus.COMPLETED,
                         "Control trimestral HTA y diabetes")
    mk_record(roberto, {
        "chief_complaint": "Control trimestral con analítica",
        "background": "Buen cumplimiento. Analítica: HbA1c 6.8%, colesterol 190.",
        "assessment": "Control metabólico adecuado. Riesgo cardiovascular bajo.",
        "plan": "Mantener tratamiento. Control en 3 meses. Añadir Atorvastatina por dislipemia.",
        "allergies": "Sin alergias conocidas",
        "medications": "Enalapril 10 mg, Metformina 850 mg BID, Atorvastatina 20 mg",
    }, v4.ended_at)
    mk_payment(v4, Decimal("40"))

    # Visit 5: Control reciente (10 días atrás)
    v5 = mk_consultation(roberto, today - timedelta(days=10), ConsultationStatus.COMPLETED,
                         "Control de seguimiento", duration=20)
    mk_record(roberto, {
        "chief_complaint": "Control de TA",
        "background": "TA domiciliaria 128/80. Sin síntomas. Analítica pendiente.",
        "assessment": "Control estable. Buen cumplimiento terapéutico.",
        "plan": "Mantener tratamiento. Solicitar analítica completa. Próxima cita en 2 meses.",
        "allergies": "Sin alergias conocidas",
        "medications": "Enalapril 10 mg, Metformina 850 mg BID, Atorvastatina 20 mg",
    }, v5.ended_at)
    mk_payment(v5, Decimal("35"))

    # Invoice for Roberto
    mk_invoice(roberto, "Consulta de seguimiento — HTA/DM2", Decimal("40"), when=now - timedelta(days=10))

    # ═══════════════════════════════════════════════════════════════════════
    # PATIENT 2: Laura Fernández Ruiz — Aguda (infección respiratoria)
    # ═══════════════════════════════════════════════════════════════════════
    laura = mk_patient(
        "Laura Fernández Ruiz", "laura.fernandez.ruiz@example.test", "612345002",
        "23456789B", "Av. de la Constitución 12, 1ºA, Madrid"
    )
    mk_consent(laura, "data_processing", now - timedelta(days=45))

    # Visit 1: Infección aguda (15 días atrás)
    lv1 = mk_consultation(laura, today - timedelta(days=15), ConsultationStatus.COMPLETED,
                          "Tos, fiebre y malestar general — 3 días")
    mk_record(laura, {
        "chief_complaint": "Tos productiva, fiebre 38.5°C, mialgias — 3 días",
        "background": "Sin antecedentes de interés. Contacto con hijo escolar con cuadro similar.",
        "assessment": "Infección viral de vías respiratorias superiores. Sin neumonía.",
        "plan": "Paracetamol si fiebre >38.5°C. Hidratación. Reposo. Reevaluar si persiste >7 días.",
        "allergies": "Alergia a penicilina",
        "medications": "Paracetamol 1 g c/8h si precisa",
    }, lv1.ended_at)
    mk_payment(lv1, Decimal("40"))

    # Visit 2: Mejora (5 días atrás)
    lv2 = mk_consultation(laura, today - timedelta(days=5), ConsultationStatus.COMPLETED,
                          "Control post-infección respiratoria", consultation_type="phone", duration=15)
    mk_record(laura, {
        "chief_complaint": "Control telefónico: mejoría significativa",
        "background": "Fiebre remitida. Tos residual leve. Sin disnea.",
        "assessment": "Evolución favorable. Cuadro en fase de resolución.",
        "plan": "Dar de alta. Si tos persiste >2 semanas, solicitar radiografía.",
        "allergies": "Alergia a penicilina",
        "medications": "Ninguna",
    }, lv2.ended_at)
    mk_payment(lv2, Decimal("25"))

    # Invoice for Laura
    mk_invoice(laura, "Consulta aguda — infección respiratoria", Decimal("40"), when=now - timedelta(days=15))

    # ═══════════════════════════════════════════════════════════════════════
    # PATIENT 3: Antonio López Serrano — Post-operatorio (prótesis cadera)
    # ═══════════════════════════════════════════════════════════════════════
    antonio = mk_patient(
        "Antonio López Serrano", "antonio.lopez.serrano@example.test", "612345003",
        "34567890C", "Calle Princesa 78, 2ºC, Madrid"
    )
    mk_consent(antonio, "data_processing", now - timedelta(days=90))

    # Visit 1: Pre-operatorio (45 días atrás)
    av1 = mk_consultation(antonio, today - timedelta(days=45), ConsultationStatus.COMPLETED,
                          "Valoración pre-operatoria — prótesis de cadera", duration=30)
    mk_record(antonio, {
        "chief_complaint": "Dolor de cadera derecha progresivo — 6 meses",
        "background": "Coxartrosis severa. Falla de tratamiento conservador. Cirugía programada.",
        "assessment": "Indicación quirúrgica para prótesis total de cadera derecha. Riesgo quirúrgico bajo.",
        "plan": "Preparación quirúrgica. Analítica preoperatoria. Consentimiento informado.",
        "allergies": "Sin alergias conocidas",
        "medications": "Diclofenaco 50 mg c/8h si dolor",
    }, av1.ended_at)
    mk_payment(av1, Decimal("60"))

    # Visit 2: Post-operatorio 1 (20 días atrás)
    av2 = mk_consultation(antonio, today - timedelta(days=20), ConsultationStatus.COMPLETED,
                          "Control post-operatorio — prótesis cadera (día 15)")
    mk_record(antonio, {
        "chief_complaint": "Control post-operatorio día 15 tras prótesis cadera derecha",
        "background": "Cirugía sin complicaciones. Inicio de marcha con andador.",
        "assessment": "Cicatriz limpia. Rango de movimiento 90°. Dolor leve con marcha.",
        "plan": "Continuar fisioterapia. Progresar a bastón. Control en 2 semanas.",
        "allergies": "Sin alergias conocidas",
        "medications": "Paracetamol 1 g c/8h si dolor, Enoxaparina 40 mg (profilaxis)",
    }, av2.ended_at)
    mk_payment(av2, Decimal("40"))

    # Visit 3: Post-operatorio 2 (5 días atrás)
    av3 = mk_consultation(antonio, today - timedelta(days=5), ConsultationStatus.COMPLETED,
                          "Control post-operatorio — prótesis cadera (día 30)")
    mk_record(antonio, {
        "chief_complaint": "Control post-operatorio día 30",
        "background": "Marcha independiente sin ayuda. Dolor mínimo.",
        "assessment": "Recuperación excelente. Rango de movimiento completo. Cicatriz consolidada.",
        "plan": "Dar de alta quirúrgico. Mantener ejercicio. Control en 3 meses.",
        "allergies": "Sin alergias conocidas",
        "medications": "Ninguna",
    }, av3.ended_at)
    mk_payment(av3, Decimal("40"))

    # Invoice for Antonio
    mk_invoice(antonio, "Control post-operatorio — prótesis cadera", Decimal("40"), when=now - timedelta(days=5))

    # ═══════════════════════════════════════════════════════════════════════
    # PATIENT 4: Carmen Martín Vega — Primera consulta (ansiedad)
    # ═══════════════════════════════════════════════════════════════════════
    carmen = mk_patient(
        "Carmen Martín Vega", "carmen.martin.vega@example.test", "612345004",
        "45678901D", "Calle Alcalá 200, 4ºD, Madrid"
    )
    mk_consent(carmen, "data_processing", now - timedelta(days=2))

    # Visit 1: Primera consulta (2 días atrás)
    cv1 = mk_consultation(carmen, today - timedelta(days=2), ConsultationStatus.COMPLETED,
                          "Primera consulta — ansiedad y problemas de sueño", duration=45, price=Decimal("60"))
    mk_record(carmen, {
        "chief_complaint": "Ansiedad generalizada, insomnio, palpitaciones — 3 meses",
        "background": "Sin antecedentes médicos. Estrés laboral reciente. Sin tratamiento previo.",
        "assessment": "Trastorno de ansiedad generalizada leve-moderado. Insomnio de conciliación.",
        "plan": "Psicoeducación. Técnicas de relajación. Ejercicio regular. Valorar psicoterapia. Control en 4 semanas.",
        "allergies": "Sin alergias conocidas",
        "medications": "Sin medicación — valorar SSRIs si no mejora en 4 semanas",
    }, cv1.ended_at)
    mk_payment(cv1, Decimal("60"))

    # Invoice for Carmen
    mk_invoice(carmen, "Primera consulta — ansiedad", Decimal("60"), when=now - timedelta(days=2))

    # ═══════════════════════════════════════════════════════════════════════
    # PATIENT 5: Miguel Sánchez Torres — Con aseguradora (Sanitas)
    # ═══════════════════════════════════════════════════════════════════════
    miguel = mk_patient(
        "Miguel Sánchez Torres", "miguel.sanchez.torres@example.test", "612345005",
        "56789012E", "Paseo de la Castellana 55, 6ºA, Madrid"
    )
    mk_consent(miguel, "data_processing", now - timedelta(days=120))
    mk_insurance(miguel, sanitas, "SAN-2024-789012", Decimal("80"))

    # Visit 1: Dolor de espalda (30 días atrás)
    mv1 = mk_consultation(miguel, today - timedelta(days=30), ConsultationStatus.COMPLETED,
                          "Dolor lumbar agudo — con aseguradora", price=Decimal("50"))
    mk_record(miguel, {
        "chief_complaint": "Dolor lumbar agudo tras levantar peso — 5 días",
        "background": "Sin antecedentes lumbares. Trabajo de oficina. Sanitas póliza SAN-2024-789012.",
        "assessment": "Lumbalgia aguda mecánica. Sin signos de alarma neurológicos.",
        "plan": "AINE 7 días. Calor local. Reposo relativo. Fisioterapia si no mejora en 10 días.",
        "allergies": "Sin alergias conocidas",
        "medications": "Naproxeno 500 mg c/12h, Paracetamol 1 g c/8h si precisa",
    }, mv1.ended_at)
    # Copay only (80% covered by Sanitas)
    mk_payment(mv1, Decimal("10"), method="card")  # 10€ copay of 50€

    # Visit 2: Control (10 días atrás)
    mv2 = mk_consultation(miguel, today - timedelta(days=10), ConsultationStatus.COMPLETED,
                          "Control lumbalgia — mejora", price=Decimal("40"))
    mk_record(miguel, {
        "chief_complaint": "Control lumbalgia: mejoría significativa",
        "background": "Dolor residual leve. Movilidad casi completa. Sanitas cubre 80%.",
        "assessment": "Evolución favorable. Lumbalgia en fase de resolución.",
        "plan": "Suspender AINE. Ejercicios de core. Control en 2 semanas si precisa.",
        "allergies": "Sin alergias conocidas",
        "medications": "Ninguna",
    }, mv2.ended_at)
    mk_payment(mv2, Decimal("8"), method="card")  # 8€ copay of 40€

    # Invoice for Miguel
    mk_invoice(miguel, "Consulta con aseguradora (copago Sanitas)", Decimal("10"), when=now - timedelta(days=30))

    # ═══════════════════════════════════════════════════════════════════════
    # CONSULTATIONS WITH VARIED STATUSES (for demo)
    # ═══════════════════════════════════════════════════════════════════════

    # CONFIRMED for tomorrow (Roberto — control programado)
    mk_consultation(roberto, today + timedelta(days=1, hours=10, minutes=0), ConsultationStatus.CONFIRMED,
                    "Control trimestral HTA y diabetes — programado")

    # CONFIRMED for tomorrow (Laura — nueva consulta)
    mk_consultation(laura, today + timedelta(days=1, hours=11, minutes=30), ConsultationStatus.CONFIRMED,
                    "Revisión: tos residual leve")


    # CANCELLED (Carmen — canceló y reprogramó)
    mk_consultation(carmen, today + timedelta(days=3, hours=9, minutes=0), ConsultationStatus.CANCELLED,
                    "Control ansiedad — cancelado por paciente")

    # NO_SHOW (Miguel — no acudió)
    mk_consultation(miguel, today - timedelta(days=3, hours=14, minutes=0), ConsultationStatus.NO_SHOW,
                    "Control post-lumbalgia — no-show")

    # ── Commit and return stats ────────────────────────────────────────────
    db.commit()

    patients_created = 5
    consultations_created = (  # count all consultations
        5 +  # Roberto
        2 +  # Laura
        3 +  # Antonio
        1 +  # Carmen
        2 +  # Miguel
        4    # varied statuses
    )
    invoices_created = 5
    consents_created = 5
    insurances_created = 1

    return {
        "skipped": False,
        "patients": patients_created,
        "consultations": consultations_created,
        "invoices": invoices_created,
        "consents": consents_created,
        "insurances": insurances_created,
        "star_patients": [
            "Roberto García Méndez (crónico HTA+DM2, 5 visitas)",
            "Laura Fernández Ruiz (aguda, 2 visitas)",
            "Antonio López Serrano (post-operatorio, 3 visitas)",
            "Carmen Martín Vega (primera consulta, ansiedad)",
            "Miguel Sánchez Torres (Sanitas, copagos)",
        ],
    }
