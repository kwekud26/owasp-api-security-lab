from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from scripts.seed_database import identifier

API = "/api/v1"


@pytest.mark.parametrize("parameters", [{"limit": 51}, {"limit": 0}, {"offset": 1001}, {"offset": -1}])
def test_pagination_bounds(lab, auth, parameters):
    client, _, _ = lab
    assert client.get(f"{API}/tickets", params=parameters, headers=auth()).status_code == 422


def test_body_limit_returns_413(lab):
    client, _, _ = lab
    result = client.post(f"{API}/auth/login", content=b"x" * 17_000)
    assert result.status_code == 413
    assert result.json() == {"detail": "Request too large"}


def test_streamed_body_limit_is_enforced(make_lab):
    app, _ = make_lab(body_limit=1024)
    with TestClient(app) as client:
        response = client.post(f"{API}/auth/login", content=iter([b"x" * 600, b"y" * 600]))
        assert response.status_code == 413


def test_rate_limit_rejects_auth_burst_and_audits(make_lab):
    from sqlalchemy import select

    from app.models.records import AuditEvent

    app, _ = make_lab(auth_per_minute=1)
    with TestClient(app) as client:
        assert client.post(f"{API}/auth/login", json={}).status_code == 422
        result = client.post(f"{API}/auth/login", json={})
        assert result.status_code == 429
        assert result.headers["Retry-After"] == "60"
    with app.state.sessions() as db:
        audit = db.scalar(select(AuditEvent).where(AuditEvent.type == "rate_limit_exceeded"))
        assert audit.request_id == result.headers["X-Request-ID"]


def test_security_headers_and_correlation(lab):
    client, _, _ = lab
    result = client.get(f"{API}/me")
    assert result.headers["X-Content-Type-Options"] == "nosniff"
    assert result.headers["X-Frame-Options"] == "DENY"
    assert result.headers["Cache-Control"] == "no-store"
    assert result.headers["Referrer-Policy"] == "no-referrer"
    assert "base-uri 'none'" in result.headers["Content-Security-Policy"]
    assert "form-action 'none'" in result.headers["Content-Security-Policy"]
    assert UUID(result.headers["X-Request-ID"])


def test_cors_restricts_origins(make_lab):
    app, _ = make_lab(cors_origins=["https://portal.example"])
    with TestClient(app) as client:
        for origin, code in [("https://other.example", 400), ("https://portal.example", 200)]:
            result = client.options(f"{API}/tickets", headers={
                "Origin": origin, "Access-Control-Request-Method": "GET",
            })
            assert result.status_code == code


def test_validation_does_not_echo_rejected_values(lab, auth):
    client, _, _ = lab
    value = "Fictional rejected data"
    result = client.post(f"{API}/tickets", headers=auth(), json={"private_value": value})
    assert result.status_code == 422
    assert value not in result.text


def test_audit_retains_actor_and_correlation_without_recording_credentials(lab, auth):
    client, _, _ = lab
    denied = client.get(f"{API}/admin/users", headers=auth())
    listing = client.get(f"{API}/admin/audit-events", headers=auth("tenant_admin"))
    found = next(row for row in listing.json() if row["request_id"] == denied.headers["X-Request-ID"])
    assert found["type"] == "function_access_denied"
    assert found["tenant_id"] == identifier("meridian")
    assert found["outcome"] == "denied"
    assert set(found) == {"id", "timestamp", "type", "user_id", "tenant_id", "request_id", "outcome", "resource_id"}


def test_lookup_uses_bound_email_parameters(lab, login):
    _, app, _ = lab
    engine = app.state.sessions.kw["bind"]
    captured = []

    def track(_conn, _cursor, statement, params, _context, _many):
        if statement.startswith("SELECT") and "users.email =" in statement:
            captured.append((statement, params))

    event.listen(engine, "before_cursor_execute", track)
    try:
        login()
    finally:
        event.remove(engine, "before_cursor_execute", track)
    query, params = captured[0]
    assert "employee-1@meridian.example" not in query
    assert "employee-1@meridian.example" in params


def test_internal_error_returns_safe_body_and_logs_only_correlation(lab, caplog):
    client, app, _ = lab
    engine = app.state.sessions.kw["bind"]
    internal_detail = "Fictional internal database detail"

    def unavailable(*_):
        raise RuntimeError(internal_detail)

    event.listen(engine, "before_cursor_execute", unavailable)
    try:
        response = client.get("/healthz")
    finally:
        event.remove(engine, "before_cursor_execute", unavailable)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal error"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Request-ID"] in caplog.text
    assert internal_detail not in caplog.text
