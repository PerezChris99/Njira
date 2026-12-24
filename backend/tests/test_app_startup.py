from app.main import app


def test_app_import_registers_privacy_and_operator_management_routes():
    paths = {route.path for route in app.routes}
    assert "/healthz" in paths
    assert "/api/privacy/requests" in paths
    assert "/api/operators/{operator_id}" in paths


def test_cors_allows_patch_for_operator_and_privacy_mutations():
    cors = next(
        middleware
        for middleware in app.user_middleware
        if middleware.cls.__name__ == "CORSMiddleware"
    )
    assert "PATCH" in cors.kwargs["allow_methods"]
