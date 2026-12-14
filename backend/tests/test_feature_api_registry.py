def test_feature_registry_preserves_core_api_paths_and_contexts():
    from fastapi import FastAPI

    from app.api.api_v1 import api_router
    from app.features.api_registry import FEATURE_ROUTES

    app = FastAPI()
    app.include_router(api_router)
    paths = set(app.openapi()["paths"])
    contexts = {route.context for route in FEATURE_ROUTES}

    assert {
        "/auth/login",
        "/clinic/settings",
        "/clinic/insurers",
        "/clinic/insurers/{insurer_id}",
        "/clinic/patients/{patient_id}/insurances",
        "/clinic/insurances/{insurance_id}",
        "/clinic/import/patients",
        "/clinic/import/consultations",
        "/clinic/import/template/patients",
        "/clinic/import/template/consultations",
        "/clinic/memberships",
        "/clinic/memberships/invitations",
        "/clinic/invitations/accept",
        "/doctor/patients/{patient_id}/tanita",
        "/doctor/patients/{patient_id}/tanita/preview",
        "/doctor/patients/{patient_id}/tanita/import",
        "/doctor/patients/{patient_id}/tanita/{measurement_id}",
        "/doctor/patients/{patient_id}/tanita/{measurement_id}/pdf",
        "/doctor/patients/{patient_id}/tanita/reports/trend.pdf",
        "/doctor/patients/{patient_id}/nutrition/assessments",
        "/doctor/patients/{patient_id}/therapy/episodes",
        "/doctor/patients/{patient_id}/therapy/episodes/{episode_id}",
        "/doctor/patients/{patient_id}/therapy/episodes/{episode_id}/goals",
        "/doctor/patients/{patient_id}/therapy/episodes/{episode_id}/goals/{goal_id}",
        "/doctor/patients/{patient_id}/therapy/episodes/{episode_id}/sessions",
        "/doctor/patients/{patient_id}/audiology/assessments",
        "/doctor/patients/{patient_id}/diagnostics/orders",
        "/doctor/patients/{patient_id}/diagnostics/orders/{order_id}",
        "/doctor/patients/{patient_id}/diagnostics/orders/{order_id}/results",
        "/financial/summary",
        "/financial/export/csv",
        "/financial/dashboard-stats",
        "/consultations/public/clinic",
        "/portal/login-link",
    }.issubset(paths)
    assert contexts == {
        "clinical_care",
        "clinic_operations",
        "clinic_analytics",
        "identity",
        "integrations",
        "notifications",
        "operations",
        "patient_engagement",
        "privacy_compliance",
        "saas_platform",
    }


def test_feature_routes_map_to_target_services_without_changing_booking_paths():
    from fastapi import FastAPI

    from app.features.api_registry import (
        FEATURE_ROUTES,
        clinical_consultations_router,
        public_booking_router,
    )

    booking_route = next(
        route for route in FEATURE_ROUTES if route.router is public_booking_router
    )
    clinical_route = next(
        route
        for route in FEATURE_ROUTES
        if route.router is clinical_consultations_router
    )
    notifications_route = next(
        route for route in FEATURE_ROUTES if route.context == "notifications"
    )
    clinical_integrations = [
        route
        for route in FEATURE_ROUTES
        if route.prefix in {"/calendar-sync", "/fhir-export"}
    ]

    booking_app = FastAPI()
    booking_app.include_router(public_booking_router, prefix="/consultations")
    booking_paths = set(booking_app.openapi()["paths"])

    clinical_app = FastAPI()
    clinical_app.include_router(clinical_consultations_router, prefix="/consultations")
    clinical_paths = set(clinical_app.openapi()["paths"])

    assert booking_route.target_service == "patient_engagement"
    assert clinical_route.target_service == "clinical_management"
    assert notifications_route.target_service == "notifications"
    assert len(clinical_integrations) == 2
    assert all(
        route.target_service == "clinical_management" for route in clinical_integrations
    )
    assert booking_paths == {
        "/consultations/public/doctors",
        "/consultations/public/clinic",
        "/consultations/public/book",
        "/consultations/public/confirm",
        "/consultations/public/availability",
    }
    assert not any(path.startswith("/consultations/public/") for path in clinical_paths)
    assert {"/consultations", "/consultations/me"}.issubset(clinical_paths)
    assert {route.target_service for route in FEATURE_ROUTES} == {
        "clinical_management",
        "notifications",
        "analytics",
        "patient_engagement",
        "backoffice_monolith",
    }


def test_clinic_settings_tariffs_and_insurance_are_feature_owned_and_legacy_router_is_compatible():
    from fastapi import FastAPI

    from app.api.clinic import (
        ClinicSettings as compatibility_settings,
        PrivateRateIn as compatibility_private_rate,
        ServiceIn as compatibility_service,
        get_settings as compatibility_get_settings,
        legacy_router,
        router as compatibility_router,
        update_settings as compatibility_update_settings,
    )
    from app.features.api_registry import FEATURE_ROUTES
    from app.features.clinic_operations.api.settings import (
        ClinicSettings,
        get_settings,
        router as settings_router,
        update_settings,
    )
    from app.features.clinic_operations.api.tariffs import (
        PrivateRateIn,
        ServiceIn,
        router as tariffs_router,
    )
    from app.features.clinic_operations.api.insurance import router as insurance_router
    from app.features.clinic_operations.api.imports import router as imports_router

    registered_routes = [
        (route.context, route.router)
        for route in FEATURE_ROUTES
        if route.router in (settings_router, tariffs_router, insurance_router, legacy_router)
    ]
    compatibility_app = FastAPI()
    compatibility_app.include_router(compatibility_router, prefix="/clinic")
    compatibility_openapi = compatibility_app.openapi()
    compatibility_paths = set(compatibility_openapi["paths"])

    feature_app = FastAPI()
    feature_app.include_router(settings_router, prefix="/clinic")
    feature_app.include_router(tariffs_router, prefix="/clinic")
    feature_app.include_router(insurance_router, prefix="/clinic")
    feature_app.include_router(legacy_router, prefix="/clinic")
    feature_app.include_router(imports_router, prefix="/clinic")
    feature_paths = set(feature_app.openapi()["paths"])

    legacy_app = FastAPI()
    legacy_app.include_router(legacy_router, prefix="/clinic")
    legacy_paths = set(legacy_app.openapi()["paths"])

    assert registered_routes == [
        ("clinic_operations", settings_router),
        ("clinic_operations", tariffs_router),
        ("clinic_operations", insurance_router),
        ("clinic_operations", legacy_router),
    ]
    assert compatibility_paths == feature_paths
    assert "/clinic/settings" in compatibility_paths
    assert {"/clinic/services", "/clinic/private-rates"}.issubset(compatibility_paths)
    assert {
        "/clinic/services/{service_id}",
        "/clinic/private-rates/{rate_id}",
    }.issubset(compatibility_paths)
    assert {"get", "post"}.issubset(
        compatibility_openapi["paths"]["/clinic/services"].keys()
    )
    assert {"patch", "delete"}.issubset(
        compatibility_openapi["paths"]["/clinic/services/{service_id}"].keys()
    )
    assert {"get", "post"}.issubset(
        compatibility_openapi["paths"]["/clinic/private-rates"].keys()
    )
    assert {"patch", "delete"}.issubset(
        compatibility_openapi["paths"]["/clinic/private-rates/{rate_id}"].keys()
    )
    assert "/clinic/settings" not in legacy_paths
    assert {"/clinic/services", "/clinic/private-rates"}.isdisjoint(legacy_paths)
    assert compatibility_settings is ClinicSettings
    assert compatibility_private_rate is PrivateRateIn
    assert compatibility_service is ServiceIn
    assert compatibility_get_settings is get_settings
    assert compatibility_update_settings is update_settings


def test_clinic_insurance_api_is_feature_owned_and_legacy_router_is_compatible():
    from fastapi import FastAPI

    from app.api.clinic import (
        InsurerIn as compatibility_insurer,
        InsurerUpdate as compatibility_insurer_update,
        PolicyIn as compatibility_policy,
        create_insurer as compatibility_create_insurer,
        legacy_router,
        list_insurers as compatibility_list_insurers,
        router as compatibility_router,
    )
    from app.features.api_registry import FEATURE_ROUTES
    from app.features.clinic_operations.api.insurance import (
        InsurerIn,
        InsurerUpdate,
        PolicyIn,
        create_insurer,
        list_insurers,
        router as insurance_router,
    )
    from app.features.clinic_operations.api.imports import router as imports_router
    from app.features.clinic_operations.api.settings import router as settings_router
    from app.features.clinic_operations.api.tariffs import router as tariffs_router

    registered_routes = [
        (route.context, route.router)
        for route in FEATURE_ROUTES
        if route.router in (settings_router, tariffs_router, insurance_router, legacy_router)
    ]
    compatibility_app = FastAPI()
    compatibility_app.include_router(compatibility_router, prefix="/clinic")
    compatibility_openapi = compatibility_app.openapi()
    compatibility_paths = set(compatibility_openapi["paths"])

    feature_app = FastAPI()
    feature_app.include_router(settings_router, prefix="/clinic")
    feature_app.include_router(tariffs_router, prefix="/clinic")
    feature_app.include_router(insurance_router, prefix="/clinic")
    feature_app.include_router(legacy_router, prefix="/clinic")
    feature_app.include_router(imports_router, prefix="/clinic")
    feature_paths = set(feature_app.openapi()["paths"])

    legacy_app = FastAPI()
    legacy_app.include_router(legacy_router, prefix="/clinic")
    legacy_paths = set(legacy_app.openapi()["paths"])

    assert registered_routes == [
        ("clinic_operations", settings_router),
        ("clinic_operations", tariffs_router),
        ("clinic_operations", insurance_router),
        ("clinic_operations", legacy_router),
    ]
    assert compatibility_paths == feature_paths
    assert {
        "/clinic/insurers",
        "/clinic/insurers/{insurer_id}",
        "/clinic/patients/{patient_id}/insurances",
        "/clinic/insurances/{insurance_id}",
        "/clinic/insurers/{insurer_id}/statement",
    }.issubset(compatibility_paths)
    assert {"get", "post"}.issubset(
        compatibility_openapi["paths"]["/clinic/insurers"].keys()
    )
    assert "patch" in compatibility_openapi["paths"]["/clinic/insurers/{insurer_id}"]
    assert {"get", "post"}.issubset(
        compatibility_openapi["paths"]["/clinic/patients/{patient_id}/insurances"].keys()
    )
    assert {"patch", "delete"}.issubset(
        compatibility_openapi["paths"]["/clinic/insurances/{insurance_id}"].keys()
    )
    assert "/clinic/insurers/{insurer_id}/statement" in legacy_paths
    assert {
        "/clinic/insurers",
        "/clinic/insurers/{insurer_id}",
        "/clinic/patients/{patient_id}/insurances",
        "/clinic/insurances/{insurance_id}",
    }.isdisjoint(legacy_paths)
    assert compatibility_insurer is InsurerIn
    assert compatibility_insurer_update is InsurerUpdate
    assert compatibility_policy is PolicyIn
    assert compatibility_create_insurer is create_insurer
    assert compatibility_list_insurers is list_insurers


def test_clinic_import_api_is_feature_owned_and_legacy_router_is_compatible():
    from fastapi import FastAPI

    from app.api.clinic import (
        download_consultation_template as compatibility_consultation_template,
        download_patient_template as compatibility_patient_template,
        import_consultations_csv as compatibility_import_consultations,
        import_patients_csv as compatibility_import_patients,
        legacy_router,
        router as compatibility_router,
    )
    from app.features.api_registry import FEATURE_ROUTES
    from app.features.clinic_operations.api.imports import (
        download_consultation_template,
        download_patient_template,
        import_consultations_csv,
        import_patients_csv,
        router as imports_router,
    )

    feature_route = next(route for route in FEATURE_ROUTES if route.router is imports_router)
    compatibility_app = FastAPI()
    compatibility_app.include_router(compatibility_router, prefix="/clinic")
    compatibility_openapi = compatibility_app.openapi()
    compatibility_paths = set(compatibility_openapi["paths"])

    legacy_app = FastAPI()
    legacy_app.include_router(legacy_router, prefix="/clinic")
    legacy_paths = set(legacy_app.openapi()["paths"])

    import_paths = {
        "/clinic/import/patients",
        "/clinic/import/consultations",
        "/clinic/import/template/patients",
        "/clinic/import/template/consultations",
    }
    assert feature_route.context == "clinic_operations"
    assert import_paths.issubset(compatibility_paths)
    assert import_paths.isdisjoint(legacy_paths)
    assert {
        path: set(compatibility_openapi["paths"][path]) for path in import_paths
    } == {
        "/clinic/import/patients": {"post"},
        "/clinic/import/consultations": {"post"},
        "/clinic/import/template/patients": {"get"},
        "/clinic/import/template/consultations": {"get"},
    }
    assert compatibility_import_patients is import_patients_csv
    assert compatibility_import_consultations is import_consultations_csv
    assert compatibility_patient_template is download_patient_template
    assert compatibility_consultation_template is download_consultation_template


def test_identity_dependencies_are_feature_owned_and_compatibly_reexported():
    from app.api.auth import get_current_user as auth_get_current_user
    from app.core.permissions import require_addon, require_perm, require_role
    from app.core.tenant_middleware import get_impersonation_info as middleware_impersonation_info
    from app.features.identity.dependencies import get_current_user, get_impersonation_info

    assert auth_get_current_user is get_current_user
    assert middleware_impersonation_info is get_impersonation_info
    assert require_perm("patients.read").__defaults__[0].dependency is get_current_user
    assert require_role(["owner"]).__defaults__[0].dependency is get_current_user
    assert require_addon("fhir_export").__defaults__[0].dependency is get_current_user


def test_identity_membership_queries_are_feature_owned_and_compatibly_reexported():
    from app.features.identity import memberships
    from app.services import membership_service

    assert membership_service.active_memberships is memberships.active_memberships
    assert membership_service.clinical_membership_filter is memberships.clinical_membership_filter
    assert membership_service.ensure_legacy_memberships is memberships.ensure_legacy_memberships
    assert membership_service.resolve_active_membership is memberships.resolve_active_membership


def test_financial_and_analytics_api_ownership_and_compatibility():
    from fastapi import FastAPI

    from app.api.financial import (
        export_financial_csv as compatibility_export_csv,
        get_financial_summary as compatibility_summary,
        router as compatibility_router,
    )
    from app.features.api_registry import FEATURE_ROUTES
    from app.features.clinic_analytics.api.dashboard import router as analytics_router
    from app.features.clinic_operations.api.financial import (
        export_financial_csv,
        get_financial_summary,
        router as financial_router,
    )

    registered_routes = [
        (route.context, route.router)
        for route in FEATURE_ROUTES
        if route.router is financial_router or route.router is analytics_router
    ]
    compatibility_app = FastAPI()
    compatibility_app.include_router(compatibility_router, prefix="/financial")
    compatibility_paths = set(compatibility_app.openapi()["paths"])

    feature_app = FastAPI()
    feature_app.include_router(financial_router, prefix="/financial")
    feature_app.include_router(analytics_router, prefix="/financial")
    feature_paths = set(feature_app.openapi()["paths"])

    assert registered_routes == [
        ("clinic_operations", financial_router),
        ("clinic_analytics", analytics_router),
    ]
    assert compatibility_paths == feature_paths
    assert compatibility_export_csv is export_financial_csv
    assert compatibility_summary is get_financial_summary


def test_identity_membership_api_is_feature_owned_and_compatibly_reexported():
    from app.api.memberships import router as compatibility_router
    from app.features.api_registry import FEATURE_ROUTES
    from app.features.identity.api.memberships import router as identity_router

    registered_route = next(route for route in FEATURE_ROUTES if route.router is identity_router)

    assert compatibility_router is identity_router
    assert registered_route.context == "identity"
