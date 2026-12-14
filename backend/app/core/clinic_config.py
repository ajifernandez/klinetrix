"""Supported clinic verticals and their default feature modules."""

from enum import Enum


class ClinicType(str, Enum):
    GENERAL_MEDICINE = "general_medicine"
    DENTAL = "dental"
    PHYSIOTHERAPY = "physiotherapy"
    AESTHETIC = "aesthetic"
    PSYCHOLOGY = "psychology"
    PODIATRY = "podiatry"
    OPHTHALMOLOGY = "ophthalmology"
    POLYCLINIC = "polyclinic"


CLINIC_TYPES = {
    ClinicType.GENERAL_MEDICINE.value: {
        "label": "Medicina general y especialidades médicas",
        "short_label": "Medicina",
        "practitioner_label": "Médico / Especialista",
        "appointment_label": "Consulta",
        "workspace_label": "Consulta",
    },
    ClinicType.DENTAL.value: {
        "label": "Clínica odontológica / dental",
        "short_label": "Odontología",
        "practitioner_label": "Odontólogo",
        "appointment_label": "Cita",
        "workspace_label": "Gabinete / Sillón",
    },
    ClinicType.PHYSIOTHERAPY.value: {
        "label": "Fisioterapia, rehabilitación y osteopatía",
        "short_label": "Fisioterapia",
        "practitioner_label": "Fisioterapeuta",
        "appointment_label": "Sesión",
        "workspace_label": "Gabinete",
    },
    ClinicType.AESTHETIC.value: {
        "label": "Medicina estética y dermatología",
        "short_label": "Estética",
        "practitioner_label": "Especialista",
        "appointment_label": "Tratamiento",
        "workspace_label": "Gabinete",
    },
    ClinicType.PSYCHOLOGY.value: {
        "label": "Psicología, psiquiatría y salud mental",
        "short_label": "Psicología",
        "practitioner_label": "Profesional de salud mental",
        "appointment_label": "Sesión",
        "workspace_label": "Consulta",
    },
    ClinicType.PODIATRY.value: {
        "label": "Podología y biomecánica",
        "short_label": "Podología",
        "practitioner_label": "Podólogo",
        "appointment_label": "Consulta",
        "workspace_label": "Gabinete",
    },
    ClinicType.OPHTHALMOLOGY.value: {
        "label": "Oftalmología y optometría",
        "short_label": "Oftalmología",
        "practitioner_label": "Oftalmólogo / Optometrista",
        "appointment_label": "Consulta",
        "workspace_label": "Gabinete",
    },
    ClinicType.POLYCLINIC.value: {
        "label": "Policlínica multidisciplinar",
        "short_label": "Policlínica",
        "practitioner_label": "Profesional sanitario",
        "appointment_label": "Cita",
        "workspace_label": "Consulta / Gabinete",
    },
}


DEFAULT_MODULES_BY_CLINIC_TYPE: dict[str, tuple[str, ...]] = {
    ClinicType.GENERAL_MEDICINE.value: (
        "agenda_by_practitioner", "clinical_notes", "prescriptions", "standard_billing",
        "whatsapp_reminders", "digital_consents", "multi_site",
    ),
    ClinicType.DENTAL.value: (
        "agenda_by_chair", "odontogram", "periodontogram", "dental_treatment_plans",
        "installment_billing", "whatsapp_reminders", "digital_consents", "multi_site",
    ),
    ClinicType.PHYSIOTHERAPY.value: (
        "agenda_by_practitioner", "session_bonos", "body_map", "evolution_notes",
        "standard_billing", "whatsapp_reminders", "digital_consents",
    ),
    ClinicType.AESTHETIC.value: (
        "agenda_by_chair", "before_after_photos", "treatment_packages", "batch_traceability",
        "installment_billing", "whatsapp_reminders", "digital_consents",
    ),
    ClinicType.PSYCHOLOGY.value: (
        "agenda_by_practitioner", "therapy_notes_encrypted", "session_bonos",
        "standard_billing", "whatsapp_reminders", "digital_consents",
    ),
    ClinicType.PODIATRY.value: (
        "agenda_by_practitioner", "podogram_biomechanics", "clinical_notes",
        "standard_billing", "whatsapp_reminders", "digital_consents",
    ),
    ClinicType.OPHTHALMOLOGY.value: (
        "agenda_by_practitioner", "refraction_optometry", "clinical_notes",
        "standard_billing", "whatsapp_reminders", "digital_consents",
    ),
    ClinicType.POLYCLINIC.value: (
        "agenda_by_practitioner", "agenda_by_chair", "clinical_notes", "odontogram",
        "session_bonos", "installment_billing", "whatsapp_reminders", "digital_consents",
        "multi_site",
    ),
}

ALL_MODULES = frozenset(
    module
    for modules in DEFAULT_MODULES_BY_CLINIC_TYPE.values()
    for module in modules
)


def normalize_clinic_type(value: str | ClinicType | None) -> str:
    clinic_type = value.value if isinstance(value, ClinicType) else value
    clinic_type = clinic_type or ClinicType.GENERAL_MEDICINE.value
    if clinic_type not in CLINIC_TYPES:
        raise ValueError("Tipo de clínica no válido.")
    return clinic_type


def default_modules_for(clinic_type: str | ClinicType | None) -> list[str]:
    return list(DEFAULT_MODULES_BY_CLINIC_TYPE[normalize_clinic_type(clinic_type)])


def clinic_has_module(clinic: object | None, module: str) -> bool:
    if clinic is None:
        return False
    configured = getattr(clinic, "enabled_modules", None)
    if configured is None:
        configured = default_modules_for(getattr(clinic, "clinic_type", None))
    return module in configured


def clinic_type_options() -> list[dict[str, str]]:
    return [
        {"value": clinic_type, **details}
        for clinic_type, details in CLINIC_TYPES.items()
    ]