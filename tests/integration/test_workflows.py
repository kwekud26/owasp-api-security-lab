import secrets

from fastapi.testclient import TestClient

from scripts.seed_database import identifier

API = "/api/v1"


def test_health_and_local_swagger(make_lab):
    app, _ = make_lab(environment="local")
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        docs = client.get("/docs")
        assert docs.status_code == 200
        assert "script-src 'self'" in docs.headers["Content-Security-Policy"]
        assert "style-src 'self'" in docs.headers["Content-Security-Policy"]
        assert "'unsafe-inline'" not in docs.headers["Content-Security-Policy"]
        for asset in ("swagger-ui-bundle.js", "swagger-ui.css", "init.js"):
            path = f"/docs/assets/{asset}"
            assert f'="{path}"' in docs.text
            assert client.get(path).status_code == 200
        inventory = client.get("/openapi.json").json()
        assert inventory["paths"]["/api/v1/tickets"]["get"]["security"]


def test_hardened_disables_documentation(lab):
    client, _, _ = lab
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs/assets/swagger-ui-bundle.js").status_code == 404


def test_login_and_me(lab, auth):
    client, _, _ = lab
    reply = client.get(f"{API}/me", headers=auth())
    assert reply.status_code == 200
    assert reply.json()["role"] == "employee"
    assert reply.json()["active"] is True


def test_create_and_retrieve_own_ticket(lab, auth):
    client, _, _ = lab
    employee = auth()
    reply = client.post(f"{API}/tickets", json={"title": "VPN reset", "description": "Expired profile"},
                        headers=employee)
    assert reply.status_code == 201
    assert reply.json()["owner_id"] == identifier("meridian", "user", 3)
    assert client.get(f"{API}/tickets/{reply.json()['id']}", headers=employee).json() == reply.json()


def test_filter_tickets_and_paginate(lab, auth):
    client, _, _ = lab
    headers = auth("tenant_admin")
    query = {"status": "open", "priority": "normal", "limit": 1}
    one = client.get(f"{API}/tickets", params=query, headers=headers).json()
    two = client.get(f"{API}/tickets", params={**query, "offset": 1}, headers=headers).json()
    assert len(one) == len(two) == 1
    assert one[0]["id"] != two[0]["id"]
    assert all(row["status"] == "open" and row["priority"] == "normal" for row in one + two)


def test_support_analyst_ticket_listing_only_assigned(lab, auth):
    client, _, _ = lab
    headers = auth("support_analyst")
    result = client.get(f"{API}/tickets", headers=headers).json()
    assert result
    assert all(row["assignee_id"] == identifier("meridian", "user", 1) for row in result)


def test_owner_edits_description(lab, auth):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 0)
    response = client.patch(f"{API}/tickets/{ticket}/description", headers=auth(),
                            json={"description": "New details"})
    assert response.status_code == 200
    assert response.json()["description"] == "New details"


def test_admin_assigns_then_analyst_updates_status(lab, auth):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 0)
    assignee = identifier("meridian", "user", 1)
    response = client.put(f"{API}/tickets/{ticket}/assignment", headers=auth("tenant_admin"),
                          json={"assignee_id": assignee})
    assert response.json()["assignee_id"] == assignee
    result = client.patch(f"{API}/tickets/{ticket}/status", headers=auth("support_analyst"),
                          json={"status": "in_progress"})
    assert result.json()["status"] == "in_progress"


def test_comments_and_sanitized_ticket_activity(lab, auth):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 0)
    headers = auth()
    comment = client.post(f"{API}/tickets/{ticket}/comments", headers=headers,
                          json={"body": "Please renew the profile"})
    assert comment.status_code == 201
    assert client.get(f"{API}/tickets/{ticket}/comments", headers=headers).json() == [comment.json()]
    events = client.get(f"{API}/tickets/{ticket}/activity", headers=headers).json()
    assert "ticket_comment_added" in {row["type"] for row in events}
    assert all("tenant_id" not in row for row in events)


def test_close_and_delete_ticket_along_with_comments(lab, auth):
    client, _, _ = lab
    ticket = identifier("meridian", "ticket", 0)
    headers = auth("tenant_admin")
    assert client.delete(f"{API}/tickets/{ticket}", headers=headers).status_code == 409
    assert client.post(f"{API}/tickets/{ticket}/comments", headers=headers, json={"body": "Closed"}).status_code == 201
    assert client.patch(f"{API}/tickets/{ticket}/status", headers=headers,
                        json={"status": "closed"}).status_code == 200
    assert client.delete(f"{API}/tickets/{ticket}", headers=headers).status_code == 204
    assert client.get(f"{API}/tickets/{ticket}", headers=headers).status_code == 404


def test_incident_lifecycle(lab, auth):
    client, _, _ = lab
    headers = auth("security_analyst")
    reply = client.post(f"{API}/incidents", headers=headers, json={
        "title": "Device triage", "description": "Synthetic investigation", "severity": "medium",
    })
    assert reply.status_code == 201
    url = f"{API}/incidents/{reply.json()['id']}"
    assert client.get(url, headers=headers).json() == reply.json()
    update = {"severity": "high", "status": "closed", "remediation": "Reviewed enrollment"}
    assert client.put(url, headers=headers, json=update).json()["severity"] == "high"
    assert client.put(url, headers=headers, json=update).status_code == 409
    filtered = client.get(f"{API}/incidents", headers=headers, params={"status": "closed"}).json()
    assert reply.json()["id"] in {item["id"] for item in filtered}


def test_admin_creates_changes_role_and_revokes_prior_session(lab, auth):
    client, _, _ = lab
    headers = auth("tenant_admin")
    value = secrets.token_urlsafe(24)
    user = {"email": "new.analyst@meridian.example", "password": value}
    response = client.post(f"{API}/admin/users", json=user, headers=headers)
    assert response.status_code == 201
    account = response.json()
    assert set(account) == {"id", "email", "role", "active"}
    login = client.post(f"{API}/auth/login", json={**user, "organization": "meridian"}).json()
    result = client.put(f"{API}/admin/users/{account['id']}/role", headers=headers,
                        json={"role": "support_analyst"})
    assert result.json()["role"] == "support_analyst"
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {login['access_token']}"}).status_code == 401


def test_user_list_is_scoped(lab, auth):
    client, _, _ = lab
    response = client.get(f"{API}/admin/users", headers=auth("tenant_admin"))
    assert response.status_code == 200
    assert len(response.json()) == 8
    assert all(row["email"].endswith("@meridian.example") for row in response.json())


def test_tenant_can_reuse_email_from_another_tenant(lab, auth, login):
    client, _, _ = lab
    northbridge_user = login(org="northbridge")
    assert northbridge_user["token_type"] == "bearer"
    same_email = {"email": "employee-1@northbridge.example", "password": secrets.token_urlsafe(24)}
    assert client.post(f"{API}/admin/users", headers=auth("tenant_admin"), json=same_email).status_code == 201
    assert client.post(f"{API}/auth/login", json={**same_email, "organization": "meridian"}).status_code == 200


def test_duplicate_user_create_returns_safe_conflict(lab, auth):
    client, _, _ = lab
    data = {"email": "employee-1@meridian.example", "password": secrets.token_urlsafe(24)}
    response = client.post(f"{API}/admin/users", headers=auth("tenant_admin"), json=data)
    assert response.status_code == 409
    assert response.json() == {"detail": "Account could not be created"}
