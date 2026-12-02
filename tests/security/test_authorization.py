import secrets
from uuid import uuid4

import pytest

from scripts.seed_database import identifier

API = "/api/v1"


@pytest.mark.parametrize(("method", "suffix", "body"), [
    ("GET", "", None),
    ("PATCH", "/description", {"description": "Update request"}),
    ("POST", "/comments", {"body": "Review note"}),
    ("GET", "/activity", None),
])
def test_ticket_owner_boundary(lab, auth, method, suffix, body):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 1)
    response = client.request(method, f"{API}/tickets/{ticket}{suffix}", headers=auth(), json=body)
    assert response.status_code == 404


@pytest.mark.parametrize(("method", "suffix", "body"), [
    ("GET", "", None),
    ("PATCH", "/status", {"status": "closed"}),
    ("DELETE", "", None),
])
def test_admin_cross_tenant_ticket_denial(lab, auth, method, suffix, body):
    client, _, _ = lab
    headers = auth("tenant_admin")
    ticket = identifier("northbridge", "ticket", 1)
    response = client.request(method, f"{API}/tickets/{ticket}{suffix}", headers=headers, json=body)
    absent = client.request(method, f"{API}/tickets/{uuid4()}{suffix}", headers=headers, json=body)
    assert response.status_code == absent.status_code == 404
    assert response.json() == absent.json() == {"detail": "Resource not found"}


@pytest.mark.parametrize("method", ["GET", "PUT"])
def test_cross_tenant_incident_isolation(lab, auth, method):
    client, _, _ = lab
    case = identifier("northbridge", "incident", 0)
    body = {"severity": "high", "status": "investigating", "remediation": None} if method == "PUT" else None
    assert client.request(method, f"{API}/incidents/{case}", headers=auth("security_analyst"),
                          json=body).status_code == 404


@pytest.mark.parametrize(("method", "action"), [("PUT", "role"), ("POST", "deactivate")])
def test_cross_tenant_admin_isolation(lab, auth, method, action):
    client, _, _ = lab
    target = identifier("northbridge", "user", 3)
    data = {"role": "security_analyst"} if method == "PUT" else None
    assert client.request(method, f"{API}/admin/users/{target}/{action}", headers=auth("tenant_admin"),
                          json=data).status_code == 404


@pytest.mark.parametrize("endpoint", ["admin/users", "admin/audit-events", "incidents"])
def test_employee_cannot_access_restricted_functions(lab, auth, endpoint):
    client, _, _ = lab
    assert client.get(f"{API}/{endpoint}", headers=auth()).status_code == 403


def test_employee_cannot_change_role(lab, auth):
    client, _, _ = lab
    user = identifier("meridian", "user", 3)
    reply = client.put(f"{API}/admin/users/{user}/role", headers=auth(),
                       json={"role": "support_analyst"})
    assert reply.status_code == 403


def test_admin_cannot_create_other_tenant_admin_through_api(lab, auth):
    client, _, _ = lab
    reply = client.post(f"{API}/admin/users", headers=auth("tenant_admin"), json={
        "role": "tenant_admin", "email": "new@meridian.example", "password": secrets.token_urlsafe(24),
    })
    assert reply.status_code == 422


def test_assignment_rejects_other_tenant_support_analyst(lab, auth):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 0)
    result = client.put(f"{API}/tickets/{ticket}/assignment", headers=auth("tenant_admin"),
                        json={"assignee_id": identifier("northbridge", "user", 1)})
    assert result.status_code == 404


@pytest.mark.parametrize("field", ["tenant_id", "owner_id", "assignee_id", "status"])
def test_protected_ticket_fields_are_rejected(lab, auth, field):
    client, _, _ = lab
    response = client.post(f"{API}/tickets", headers=auth(),
                           json={"title": "Help needed", "description": "Portal issue", field: "protected"})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}


def test_incident_close_requires_remediation(lab, auth):
    client, _, _ = lab
    target = identifier("meridian", "incident", 0)
    assert client.put(f"{API}/incidents/{target}", headers=auth("security_analyst"), json={
        "status": "closed", "severity": "medium", "remediation": None,
    }).status_code == 422
