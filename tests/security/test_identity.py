import secrets

import jwt
import pytest

from app.security.tokens import ALGORITHM, decode
from scripts.seed_database import identifier

API = "/api/v1"


@pytest.mark.parametrize("reason", ["expired", "wrong-signature", "wrong-audience", "wrong-issuer",
                                    "wrong-token-type", "missing-session"])
def test_access_validation_rejects_incompatible_token_configuration(lab, login, reason):
    client, app, _ = lab
    settings = app.state.settings
    pair = login()
    claims = decode(pair["access_token"], settings)
    key = settings.signing_key.get_secret_value()
    if reason == "expired":
        claims["exp"] = 0
    elif reason == "wrong-signature":
        key = secrets.token_urlsafe(48)
    elif reason == "wrong-audience":
        claims["aud"] = "different-service"
    elif reason == "wrong-issuer":
        claims["iss"] = "different-issuer"
    elif reason == "wrong-token-type":
        claims["typ"] = "other"
    else:
        claims.pop("sid")
    raw = jwt.encode(claims, key, algorithm=ALGORITHM)
    response = client.get(f"{API}/me", headers={"Authorization": f"Bearer {raw}"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication failed"}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer malformed"},
                                     {"Authorization": "Basic example"}])
def test_rejects_invalid_authorization_header(lab, headers):
    client, _, _ = lab
    assert client.get(f"{API}/me", headers=headers).status_code == 401


def test_unknown_and_wrong_credential_failures_match(lab):
    client, _, _ = lab
    base = {"organization": "meridian", "password": secrets.token_urlsafe(24)}
    wrong = client.post(f"{API}/auth/login", json={**base, "email": "employee-1@meridian.example"})
    unknown = client.post(f"{API}/auth/login", json={**base, "email": "unknown@meridian.example"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Authentication failed"}


def test_refresh_rotation_and_revocation_on_reuse(lab, login):
    client, _, _ = lab
    first = login()
    request = {"refresh_token": first["refresh_token"]}
    result = client.post(f"{API}/auth/refresh", json=request)
    assert result.status_code == 200
    second = result.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer " + second["access_token"]}).status_code == 200
    assert client.post(f"{API}/auth/refresh", json=request).status_code == 401
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer " + second["access_token"]}).status_code == 401


def test_logout_revokes_access_and_refresh_tokens(lab, login):
    client, _, _ = lab
    pair = login()
    headers = {"Authorization": "Bearer " + pair["access_token"]}
    assert client.post(f"{API}/auth/logout", headers=headers).status_code == 204
    assert client.get(f"{API}/me", headers=headers).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401


def test_deactivation_revokes_session_and_disables_login(lab, auth, login):
    client, _, credentials = lab
    pair = login()
    target = identifier("meridian", "user", 3)
    response = client.post(f"{API}/admin/users/{target}/deactivate", headers=auth("tenant_admin"))
    assert response.json()["active"] is False
    assert client.get(f"{API}/me", headers={"Authorization": "Bearer " + pair["access_token"]}).status_code == 401
    credential = next(row for row in credentials if row["email"] == "employee-1@meridian.example")
    assert client.post(f"{API}/auth/login", json=credential).status_code == 401


@pytest.mark.parametrize("method", ["role", "deactivate"])
def test_tenant_admin_cannot_manage_own_admin_role(lab, auth, method):
    client, _, _ = lab
    target = identifier("meridian", "user", 0)
    url = f"{API}/admin/users/{target}/{method}"
    headers = auth("tenant_admin")
    response = client.put(url, headers=headers, json={"role": "employee"}) if method == "role" else (
        client.post(url, headers=headers)
    )
    assert response.status_code == 403


def test_active_employee_session_does_not_expose_credential_fields(lab, auth):
    client, _, _ = lab
    data = client.get(f"{API}/me", headers=auth()).json()
    assert set(data) == {"id", "email", "role", "active"}
