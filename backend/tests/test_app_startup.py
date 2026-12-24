from app.main import app


def test_app_import_registers_privacy_and_operator_management_routes():
    paths = {route.path for route in app.routes}
    assert "/healthz" in paths
    assert "/api/privacy/requests" in paths
    assert "/api/privacy/requests/{request_id}/export" in paths
    assert "/api/operators/{operator_id}" in paths
    assert "/api/operations/health" in paths
    assert "/api/auth/mfa" in paths
    assert "/api/auth/mfa/enroll" in paths
    assert "/api/auth/mfa/confirm" in paths
    assert "/api/auth/mfa/disable" in paths
