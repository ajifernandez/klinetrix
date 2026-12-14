"""Ordered API router registry with an explicit feature owner for each route."""
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.billing import router as billing_router
from app.api.consultations import router as consultations_router
from app.api.doctor import router as doctor_router
from app.api.payments import router as payments_router
from app.api.rgpd import router as rgpd_router
from app.api.video import router as video_router
from app.api.templates import router as templates_router
from app.api.pdf_clinica import router as pdf_router
from app.api.monitoring import router as monitoring_router
from app.api.waiting_room import public_router as waiting_room_public_router
from app.api.waiting_room import require_waiting_room_access
from app.api.waiting_room import router as waiting_room_router
from app.api.impersonation import router as impersonation_router

from app.api.addons import router as addons_router
from app.api.clinic import legacy_router as clinic_router
from app.api.platform import router as platform_router
from app.api.agenda import router as agenda_router
from app.api.documents import router as documents_router
from app.api.portal import router as portal_router
from app.api.labs import router as labs_router
from app.api.leads import admin_router as leads_admin_router
from app.api.leads import public_router as leads_public_router
from app.api.signup import router as signup_router
from app.api.whatsapp_bulk import router as whatsapp_bulk_router
from app.api.imaging import router as imaging_router
from app.api.calendar_sync import router as calendar_sync_router
from app.api.fhir_export import router as fhir_export_router
from app.api.webhooks import router as webhooks_router
from app.api.support import router as support_router
from app.api.version import router as version_router
from app.core.permissions import require_addon, require_clinic_module
from app.features.clinic_analytics.api.dashboard import router as clinic_analytics_router
from app.features.clinic_operations.api.financial import router as clinic_financial_router
from app.features.clinic_operations.api.insurance import router as clinic_insurance_router
from app.features.clinic_operations.api.imports import router as clinic_imports_router
from app.features.clinic_operations.api.settings import router as clinic_settings_router
from app.features.clinic_operations.api.tariffs import router as clinic_tariffs_router
from app.features.clinical_management.api.tanita import router as tanita_router
from app.features.clinical_management.api.nutrition import router as nutrition_router
from app.features.clinical_management.api.therapy import router as therapy_router
from app.features.clinical_management.api.audiology import router as audiology_router
from app.features.clinical_management.api.diagnostics import router as diagnostics_router
from app.features.clinical_management.api.dental import router as dental_router
from app.features.identity.api.memberships import router as memberships_router


SERVICE_TARGET_BY_CONTEXT = {
    "clinical_care": "clinical_management",
    "clinic_operations": "clinical_management",
    "clinic_analytics": "analytics",
    "patient_engagement": "patient_engagement",
    "notifications": "notifications",
    "identity": "backoffice_monolith",
    "saas_platform": "backoffice_monolith",
    "privacy_compliance": "backoffice_monolith",
    "integrations": "backoffice_monolith",
    "operations": "backoffice_monolith",
}


@dataclass(frozen=True)
class FeatureRoute:
    """One API router registration, logical owner, and intended service target."""

    context: str
    router: APIRouter
    prefix: str = ""
    tags: tuple[str, ...] = ()
    dependencies: tuple[Any, ...] = ()
    deployment_target: str | None = None

    @property
    def target_service(self) -> str:
        return self.deployment_target or SERVICE_TARGET_BY_CONTEXT.get(
            self.context, "backoffice_monolith"
        )


def _routes_by_path(router: APIRouter, *, public: bool) -> APIRouter:
    """Select public booking routes without changing the legacy router's API."""
    selected_router = APIRouter()
    selected_router.routes.extend(
        route
        for route in router.routes
        if str(getattr(route, "path", "")).startswith("/public/") == public
    )
    return selected_router


def _routes_matching(router: APIRouter, predicate) -> APIRouter:
    selected_router = APIRouter()
    selected_router.routes.extend(
        route for route in router.routes if predicate(str(getattr(route, "path", "")))
    )
    return selected_router


public_booking_router = _routes_by_path(consultations_router, public=True)
clinical_consultations_router = _routes_by_path(consultations_router, public=False)
doctor_history_router = _routes_matching(
    doctor_router,
    lambda path: "/patients/" in path and "/history" in path,
)
doctor_general_router = _routes_matching(
    doctor_router,
    lambda path: not ("/patients/" in path and "/history" in path),
)


# Keep the existing registration order: it is part of the current HTTP routing
# behavior. Contexts establish domain ownership; target services are future
# deployment boundaries and do not imply code or data isolation.
FEATURE_ROUTES = (
    FeatureRoute("operations", version_router, tags=("version",)),
    FeatureRoute("identity", auth_router, prefix="/auth", tags=("authentication",)),
    FeatureRoute("identity", memberships_router, tags=("memberships",)),
    FeatureRoute("clinic_operations", admin_router, prefix="/admin", tags=("admin",)),
    FeatureRoute("saas_platform", billing_router, prefix="/billing", tags=("billing",)),
    FeatureRoute(
        "patient_engagement",
        public_booking_router,
        prefix="/consultations",
        tags=("consultations",),
    ),
    FeatureRoute(
        "clinical_care",
        clinical_consultations_router,
        prefix="/consultations",
        tags=("consultations",),
        dependencies=(Depends(require_clinic_module("agenda_by_practitioner", "agenda_by_chair")),),
    ),
    FeatureRoute(
        "clinical_care",
        doctor_general_router,
        prefix="/doctor",
        tags=("doctor",),
        dependencies=(Depends(require_clinic_module(
            "clinical_notes", "odontogram", "periodontogram", "dental_treatment_plans",
            "evolution_notes", "therapy_notes_encrypted", "body_map", "podogram_biomechanics",
            "refraction_optometry", "before_after_photos",
        )),),
    ),
    FeatureRoute(
        "clinical_care",
        doctor_history_router,
        prefix="/doctor",
        tags=("doctor", "clinical-history"),
        dependencies=(Depends(require_clinic_module("clinical_notes")),),
    ),
    FeatureRoute(
        "clinical_care",
        tanita_router,
        prefix="/doctor",
        tags=("doctor", "tanita"),
        dependencies=(Depends(require_clinic_module("clinical_notes", "tanita_measurements")),),
    ),
    FeatureRoute(
        "clinical_care",
        nutrition_router,
        prefix="/doctor",
        tags=("doctor", "nutrition"),
        dependencies=(Depends(require_clinic_module("nutrition_followup")),),
    ),
    FeatureRoute(
        "clinical_care",
        therapy_router,
        prefix="/doctor",
        tags=("doctor", "therapy"),
        dependencies=(Depends(require_clinic_module("therapy_management")),),
    ),
    FeatureRoute(
        "clinical_care",
        audiology_router,
        prefix="/doctor",
        tags=("doctor", "audiology"),
        dependencies=(Depends(require_clinic_module("audiology_assessments")),),
    ),
    FeatureRoute(
        "clinical_care",
        diagnostics_router,
        prefix="/doctor",
        tags=("doctor", "diagnostics"),
        dependencies=(Depends(require_clinic_module("diagnostic_workflow")),),
    ),
    FeatureRoute("clinical_care", dental_router, tags=("dental",)),
    FeatureRoute(
        "clinic_operations",
        clinic_financial_router,
        prefix="/financial",
        tags=("financial",),
        dependencies=(Depends(require_clinic_module("standard_billing", "installment_billing")),),
    ),
    FeatureRoute(
        "clinic_analytics",
        clinic_analytics_router,
        prefix="/financial",
        tags=("financial",),
        dependencies=(Depends(require_clinic_module("standard_billing", "installment_billing")),),
    ),
    FeatureRoute(
        "clinic_operations",
        payments_router,
        prefix="/payments",
        tags=("payments",),
        dependencies=(Depends(require_clinic_module("standard_billing", "installment_billing")),),
    ),
    FeatureRoute(
        "privacy_compliance", rgpd_router, prefix="/rgpd", tags=("rgpd",)
    ),
    FeatureRoute(
        "operations", monitoring_router, prefix="/monitoring", tags=("monitoring",)
    ),
    FeatureRoute(
        "patient_engagement",
        waiting_room_router,
        tags=("waiting-room",),
        dependencies=(Depends(require_waiting_room_access),),
    ),
    FeatureRoute(
        "patient_engagement", waiting_room_public_router, tags=("waiting-room",)
    ),
    FeatureRoute(
        "clinical_care", video_router, prefix="/video", tags=("video",)
    ),
    FeatureRoute(
        "clinical_care",
        templates_router,
        prefix="/templates",
        tags=("templates",),
        dependencies=(Depends(require_clinic_module("clinical_notes")),),
    ),
    FeatureRoute("clinical_care", pdf_router, prefix="/pdf", tags=("pdf",)),
    FeatureRoute(
        "identity",
        impersonation_router,
        prefix="/impersonation",
        tags=("impersonation",),
    ),
    FeatureRoute(
        "clinic_operations",
        clinic_settings_router,
        prefix="/clinic",
        tags=("clinic",),
    ),
    FeatureRoute(
        "clinic_operations",
        clinic_tariffs_router,
        prefix="/clinic",
        tags=("clinic",),
        dependencies=(Depends(require_clinic_module("standard_billing", "installment_billing")),),
    ),
    FeatureRoute(
        "clinic_operations",
        clinic_insurance_router,
        prefix="/clinic",
        tags=("clinic",),
        dependencies=(Depends(require_clinic_module("standard_billing")),),
    ),
    FeatureRoute(
        "clinic_operations", clinic_router, prefix="/clinic", tags=("clinic",)
    ),
    FeatureRoute(
        "clinic_operations",
        clinic_imports_router,
        prefix="/clinic",
        tags=("clinic",),
    ),
    FeatureRoute(
        "saas_platform", platform_router, prefix="/platform", tags=("platform",)
    ),
    FeatureRoute("saas_platform", addons_router, prefix="/addons", tags=("addons",)),
    FeatureRoute(
        "clinical_care",
        agenda_router,
        prefix="/agenda",
        tags=("agenda",),
        dependencies=(Depends(require_clinic_module("agenda_by_practitioner", "agenda_by_chair")),),
    ),
    FeatureRoute(
        "clinical_care",
        documents_router,
        prefix="/documents",
        tags=("documents",),
    ),
    FeatureRoute(
        "patient_engagement",
        portal_router,
        prefix="/portal",
        tags=("patient-portal",),
    ),
    FeatureRoute("clinical_care", labs_router, prefix="/labs", tags=("labs",)),
    FeatureRoute(
        "clinical_care",
        imaging_router,
        prefix="/imaging",
        tags=("imaging",),
        dependencies=(Depends(require_addon("medical_imaging")),),
    ),
    FeatureRoute("identity", signup_router, prefix="/public", tags=("public",)),
    FeatureRoute(
        "saas_platform", leads_public_router, prefix="/public", tags=("public",)
    ),
    FeatureRoute(
        "saas_platform", leads_admin_router, prefix="/platform", tags=("platform",)
    ),
    FeatureRoute(
        "notifications",
        whatsapp_bulk_router,
        prefix="/addons",
        tags=("addons",),
        dependencies=(Depends(require_addon("whatsapp_reminders")),),
    ),
    FeatureRoute(
        "integrations",
        calendar_sync_router,
        prefix="/calendar-sync",
        tags=("calendar-sync",),
        deployment_target="clinical_management",
    ),
    FeatureRoute(
        "integrations",
        fhir_export_router,
        prefix="/fhir-export",
        tags=("fhir-export",),
        dependencies=(Depends(require_addon("fhir_export")),),
        deployment_target="clinical_management",
    ),
    FeatureRoute("integrations", webhooks_router),
    FeatureRoute("saas_platform", support_router),
)


def register_feature_routes(api_router: APIRouter) -> None:
    """Compose feature-owned routers without changing their public API paths."""
    for route in FEATURE_ROUTES:
        api_router.include_router(
            route.router,
            prefix=route.prefix,
            tags=list(route.tags) if route.tags else None,
            dependencies=list(route.dependencies) if route.dependencies else None,
        )