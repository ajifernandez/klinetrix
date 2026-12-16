"""Canonical clinic profile catalog and effective module resolution."""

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
    NUTRITION = "nutrition"
    SPEECH_THERAPY = "speech_therapy"
    OCCUPATIONAL_THERAPY = "occupational_therapy"
    CHIROPRACTIC = "chiropractic"
    AUDIOLOGY = "audiology"
    AMBULATORY_DIAGNOSTICS = "ambulatory_diagnostics"


_PROFILE_DATA = {
    ClinicType.GENERAL_MEDICINE.value: {
        "label": "Medicina general y especialidades médicas",
        "short_label": "Medicina",
        "description": "Agenda, historia clínica y facturación para consultas médicas.",
        "specialties": ["Medicina general", "Especialidades médicas"],
        "availability": "available",
        "practitioner_label": "Médico / Especialista",
        "appointment_label": "Consulta",
        "workspace_label": "Consulta",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "standard_billing",
            "whatsapp_reminders", "digital_consents", "multi_site",
        ),
    },
    ClinicType.DENTAL.value: {
        "label": "Clínica odontológica / dental",
        "short_label": "Odontología",
        "description": "Organiza sillones, profesionales, odontograma y planes de tratamiento.",
        "specialties": ["Odontología", "Ortodoncia", "Endodoncia"],
        "availability": "available",
        "practitioner_label": "Odontólogo",
        "appointment_label": "Cita",
        "workspace_label": "Gabinete / Sillón",
        "default_modules": (
            "agenda_by_chair", "odontogram", "periodontogram", "dental_treatment_plans",
            "installment_billing", "whatsapp_reminders", "digital_consents", "multi_site",
        ),
    },
    ClinicType.PHYSIOTHERAPY.value: {
        "label": "Fisioterapia, rehabilitación y osteopatía",
        "short_label": "Fisioterapia",
        "description": "Gestiona sesiones, bonos y evolución de pacientes.",
        "specialties": ["Fisioterapia", "Rehabilitación", "Osteopatía"],
        "availability": "available",
        "practitioner_label": "Fisioterapeuta",
        "appointment_label": "Sesión",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "session_bonos", "body_map", "evolution_notes",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.AESTHETIC.value: {
        "label": "Medicina estética y dermatología",
        "short_label": "Estética",
        "description": "Planifica tratamientos, paquetes y trazabilidad de productos.",
        "specialties": ["Medicina estética", "Dermatología"],
        "availability": "available",
        "practitioner_label": "Especialista",
        "appointment_label": "Tratamiento",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_chair", "before_after_photos", "treatment_packages", "batch_traceability",
            "installment_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.PSYCHOLOGY.value: {
        "label": "Psicología, psiquiatría y salud mental",
        "short_label": "Psicología",
        "description": "Protege notas terapéuticas y organiza sesiones y bonos.",
        "specialties": ["Psicología", "Psiquiatría", "Salud mental"],
        "availability": "available",
        "practitioner_label": "Profesional de salud mental",
        "appointment_label": "Sesión",
        "workspace_label": "Consulta",
        "default_modules": (
            "agenda_by_practitioner", "therapy_notes_encrypted", "session_bonos",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.PODIATRY.value: {
        "label": "Podología y biomecánica",
        "short_label": "Podología",
        "description": "Gestiona consultas, notas clínicas y biomecánica.",
        "specialties": ["Podología", "Biomecánica"],
        "availability": "available",
        "practitioner_label": "Podólogo",
        "appointment_label": "Consulta",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "podogram_biomechanics", "clinical_notes",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.OPHTHALMOLOGY.value: {
        "label": "Oftalmología y optometría",
        "short_label": "Oftalmología",
        "description": "Organiza consultas y registros de refracción y optometría.",
        "specialties": ["Oftalmología", "Optometría"],
        "availability": "available",
        "practitioner_label": "Oftalmólogo / Optometrista",
        "appointment_label": "Consulta",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "refraction_optometry", "clinical_notes",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.POLYCLINIC.value: {
        "label": "Policlínica multidisciplinar",
        "short_label": "Policlínica",
        "description": "Combina profesionales, consultas, gabinetes y especialidades.",
        "specialties": ["Policlínica multidisciplinar"],
        "availability": "available",
        "practitioner_label": "Profesional sanitario",
        "appointment_label": "Cita",
        "workspace_label": "Consulta / Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "agenda_by_chair", "clinical_notes", "odontogram",
            "session_bonos", "installment_billing", "whatsapp_reminders", "digital_consents",
            "multi_site",
        ),
    },
    ClinicType.NUTRITION.value: {
        "label": "Nutrición y dietética",
        "short_label": "Nutrición",
        "description": "Valoración nutricional y seguimiento de composición corporal en la historia clínica.",
        "specialties": ["Nutrición clínica", "Dietética"],
        "availability": "available",
        "practitioner_label": "Nutricionista",
        "appointment_label": "Consulta nutricional",
        "workspace_label": "Consulta",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "nutrition_followup",
            "tanita_measurements", "standard_billing", "whatsapp_reminders",
            "digital_consents",
        ),
    },
    ClinicType.SPEECH_THERAPY.value: {
        "label": "Logopedia / fonoaudiología",
        "short_label": "Logopedia",
        "description": "Evalúa objetivos de comunicación y registra sesiones y evolución.",
        "specialties": ["Logopedia", "Fonoaudiología"],
        "availability": "available",
        "practitioner_label": "Logopeda / Fonoaudiólogo",
        "appointment_label": "Sesión",
        "workspace_label": "Consulta",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "therapy_management",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.OCCUPATIONAL_THERAPY.value: {
        "label": "Terapia ocupacional",
        "short_label": "Terapia ocupacional",
        "description": "Organiza episodios, objetivos funcionales, sesiones y evolución.",
        "specialties": ["Terapia ocupacional"],
        "availability": "available",
        "practitioner_label": "Terapeuta ocupacional",
        "appointment_label": "Sesión",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "therapy_management",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.CHIROPRACTIC.value: {
        "label": "Quiropráctica",
        "short_label": "Quiropráctica",
        "description": "Registra episodios, objetivos acordados y sesiones de seguimiento.",
        "specialties": ["Quiropráctica"],
        "availability": "available",
        "practitioner_label": "Quiropráctico",
        "appointment_label": "Sesión",
        "workspace_label": "Gabinete",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "therapy_management",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.AUDIOLOGY.value: {
        "label": "Audiología",
        "short_label": "Audiología",
        "description": "Registra valoraciones auditivas seriadas con unidades y procedencia explícitas.",
        "specialties": ["Audiología"],
        "availability": "available",
        "practitioner_label": "Audiólogo",
        "appointment_label": "Evaluación",
        "workspace_label": "Cabina",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "audiology_assessments",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
    ClinicType.AMBULATORY_DIAGNOSTICS.value: {
        "label": "Diagnóstico ambulatorio",
        "short_label": "Diagnóstico",
        "description": "Gestiona solicitudes, resultados estructurados e informes clínicos trazables.",
        "specialties": ["Diagnóstico ambulatorio"],
        "availability": "available",
        "practitioner_label": "Profesional de diagnóstico",
        "appointment_label": "Prueba",
        "workspace_label": "Sala de pruebas",
        "default_modules": (
            "agenda_by_practitioner", "clinical_notes", "diagnostic_workflow",
            "standard_billing", "whatsapp_reminders", "digital_consents",
        ),
    },
}

CLINIC_PROFILES = {
    code: {
        "code": code,
        **details,
        "default_modules": (
            list(details["default_modules"])
            if details["availability"] == "available"
            else []
        ),
        "terminology": {
            "practitioner": details["practitioner_label"],
            "appointment": details["appointment_label"],
            "workspace": details["workspace_label"],
        },
    }
    for code, details in _PROFILE_DATA.items()
}

# Compatibility projection retained for callers that still expect clinic_type options.
CLINIC_TYPES = {
    code: {
        key: profile[key]
        for key in (
            "label", "short_label", "practitioner_label", "appointment_label", "workspace_label"
        )
    }
    for code, profile in CLINIC_PROFILES.items()
}


DEFAULT_MODULES_BY_CLINIC_TYPE: dict[str, tuple[str, ...]] = {
    code: tuple(profile["default_modules"])
    for code, profile in CLINIC_PROFILES.items()
}

ALL_MODULES = frozenset(
    module
    for modules in DEFAULT_MODULES_BY_CLINIC_TYPE.values()
    for module in modules
)

MODULE_LABELS = {
    "agenda_by_practitioner": "Agenda por profesional",
    "agenda_by_chair": "Agenda por gabinete/sillón",
    "clinical_notes": "Notas clínicas",
    "prescriptions": "Prescripciones",
    "standard_billing": "Facturación estándar",
    "whatsapp_reminders": "Recordatorios WhatsApp",
    "digital_consents": "Consentimientos digitales",
    "multi_site": "Varias sedes",
    "odontogram": "Odontograma",
    "periodontogram": "Periodontograma",
    "dental_treatment_plans": "Planes de tratamiento dental",
    "installment_billing": "Facturación fraccionada",
    "session_bonos": "Bonos de sesiones",
    "body_map": "Mapa corporal",
    "evolution_notes": "Notas de evolución",
    "before_after_photos": "Fotos de antes y después",
    "treatment_packages": "Paquetes de tratamientos",
    "batch_traceability": "Trazabilidad de lotes",
    "therapy_notes_encrypted": "Notas terapéuticas cifradas",
    "podogram_biomechanics": "Podograma y biomecánica",
    "refraction_optometry": "Refracción y optometría",
    "nutrition_followup": "Valoración y seguimiento nutricional",
    "tanita_measurements": "Mediciones de composición corporal Tanita",
    "therapy_management": "Episodios, objetivos y sesiones terapéuticas",
    "audiology_assessments": "Valoraciones auditivas seriadas",
    "diagnostic_workflow": "Solicitudes y resultados diagnósticos",
}

MODULE_CATALOG = {
    code: {"code": code, "label": label, "availability": "available"}
    for code, label in MODULE_LABELS.items()
}
MODULE_CATALOG["prescriptions"]["availability"] = "retired"
MODULE_CATALOG["external_diagnostic_integrations"] = {
    "code": "external_diagnostic_integrations",
    "label": "Integraciones externas de laboratorio o imagen",
    "availability": "planned",
}


def normalize_clinic_type(value: str | ClinicType | None) -> str:
    clinic_type = value.value if isinstance(value, ClinicType) else value
    clinic_type = clinic_type or ClinicType.GENERAL_MEDICINE.value
    if clinic_type not in CLINIC_TYPES:
        raise ValueError("Tipo de clínica no válido.")
    return clinic_type


def default_modules_for(clinic_type: str | ClinicType | None) -> list[str]:
    return list(DEFAULT_MODULES_BY_CLINIC_TYPE[normalize_clinic_type(clinic_type)])


def normalize_clinic_specialties(specialties: list[str] | tuple[str, ...] | None) -> list[str]:
    if specialties is None:
        return []
    if not isinstance(specialties, (list, tuple)):
        raise ValueError("La lista de disciplinas no es válida.")
    normalized = [value.value if isinstance(value, ClinicType) else value for value in specialties]
    if any(not isinstance(value, str) for value in normalized):
        raise ValueError("La lista contiene disciplinas no válidas.")
    if len(normalized) != len(set(normalized)):
        raise ValueError("La lista contiene disciplinas duplicadas.")
    if any(value not in CLINIC_PROFILES for value in normalized):
        raise ValueError("La lista contiene disciplinas desconocidas.")
    return normalized


def validate_available_specialties(
    specialties: list[str] | tuple[str, ...] | None,
) -> list[str]:
    selected = validate_specialty_selection(specialties)
    unavailable = [
        code for code in selected
        if CLINIC_PROFILES[code]["availability"] != "available"
    ]
    if unavailable:
        raise ValueError("Una o más disciplinas todavía no están disponibles para alta.")
    return selected


def validate_specialty_selection(
    specialties: list[str] | tuple[str, ...] | None,
) -> list[str]:
    selected = normalize_clinic_specialties(specialties)
    if ClinicType.POLYCLINIC.value in selected and len(selected) > 1:
        raise ValueError("Policlínica es una presentación, no una disciplina combinable.")
    return selected


def default_modules_for_specialties(
    specialties: list[str] | tuple[str, ...] | None,
    fallback_clinic_type: str | ClinicType | None = None,
) -> list[str]:
    selected = normalize_clinic_specialties(specialties)
    if not selected:
        return default_modules_for(fallback_clinic_type) if fallback_clinic_type else []
    modules: list[str] = []
    for specialty in selected:
        modules.extend(DEFAULT_MODULES_BY_CLINIC_TYPE[specialty])
    return list(dict.fromkeys(modules))


def normalize_module_overrides(overrides: dict | None) -> dict[str, list[str]]:
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict) or set(overrides) - {"enabled", "disabled"}:
        raise ValueError("Los ajustes de módulos no son válidos.")
    normalized = {}
    for key in ("enabled", "disabled"):
        modules = overrides.get(key, [])
        if not isinstance(modules, list) or any(not isinstance(module, str) for module in modules):
            raise ValueError("La lista de ajustes contiene módulos no válidos.")
        if len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES):
            raise ValueError("La lista de ajustes contiene módulos duplicados o desconocidos.")
        normalized[key] = list(modules)
    if set(normalized["enabled"]) & set(normalized["disabled"]):
        raise ValueError("Un módulo no puede activarse y desactivarse a la vez.")
    return normalized


def resolve_modules(
    specialties: list[str] | tuple[str, ...] | None,
    overrides: dict | None = None,
    fallback_clinic_type: str | ClinicType | None = None,
) -> list[str]:
    modules = default_modules_for_specialties(specialties, fallback_clinic_type)
    normalized_overrides = normalize_module_overrides(overrides)
    effective = set(modules)
    effective.update(normalized_overrides["enabled"])
    effective.difference_update(normalized_overrides["disabled"])
    return [module for module in modules if module in effective] + sorted(effective - set(modules))


def module_overrides_for_modules(
    specialties: list[str] | tuple[str, ...] | None,
    modules: list[str],
    fallback_clinic_type: str | ClinicType | None = None,
) -> dict[str, list[str]]:
    if len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES):
        raise ValueError("La lista contiene módulos duplicados o desconocidos.")
    defaults = set(default_modules_for_specialties(specialties, fallback_clinic_type))
    selected = set(modules)
    return {
        "enabled": sorted(selected - defaults),
        "disabled": sorted(defaults - selected),
    }


def clinic_type_for_specialties(
    specialties: list[str] | tuple[str, ...] | None,
    fallback_clinic_type: str | ClinicType | None = None,
) -> str:
    selected = normalize_clinic_specialties(specialties)
    if len(selected) > 1:
        return ClinicType.POLYCLINIC.value
    return selected[0] if selected else normalize_clinic_type(fallback_clinic_type)


def clinic_profile_options() -> list[dict]:
    return [
        {
            **profile,
            "specialties": list(profile["specialties"]),
            "default_modules": list(profile["default_modules"]),
            "terminology": dict(profile["terminology"]),
        }
        for profile in CLINIC_PROFILES.values()
    ]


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
        if CLINIC_PROFILES[clinic_type]["availability"] == "available"
    ]