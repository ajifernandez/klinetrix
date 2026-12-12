def test_feature_registry_preserves_core_api_paths_and_contexts():
    from app.api.api_v1 import api_router
    from app.features.api_registry import FEATURE_ROUTES

    paths = {route.path for route in api_router.routes if hasattr(route, "path")}
    contexts = {route.context for route in FEATURE_ROUTES}

    assert {
        "/auth/login",
        "/clinic/settings",
        "/consultations/public/clinic",
        "/portal/login-link",
    }.issubset(paths)
    assert contexts == {
        "clinical_care",
        "clinic_operations",
        "identity",
        "integrations",
        "operations",
        "patient_engagement",
        "privacy_compliance",
        "saas_platform",
    }