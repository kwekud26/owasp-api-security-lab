"""Verify the seeded PostgreSQL Compose lab and print a credential-free result."""

import json
from http.client import HTTPConnection
from pathlib import Path

from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.database import make_engine
from app.models.records import AuditEvent, Ticket, TicketComment, User

API = "/api/v1"
TENANTS = ("meridian", "northbridge")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def request(client, method, path, expected, *, token=None, payload=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    client.request(method, path, body=json.dumps(payload) if payload is not None else None, headers=headers)
    response = client.getresponse()
    body = response.read()
    require(response.status == expected, f"{method} {path}: expected {expected}, got {response.status}")
    return json.loads(body), response.headers


def check_api(credentials):
    client = HTTPConnection("127.0.0.1", 8000, timeout=8)
    try:
        health, headers = request(client, "GET", "/healthz", 200)
        require(health == {"status": "ok"}, "Unexpected health response")
        require(headers.get("X-Content-Type-Options") == "nosniff", "Missing content type protection")
        require(headers.get("Cache-Control") == "no-store", "Missing cache protection")
        require("Server" not in headers, "Server header exposed")
        for path in ("/docs", "/openapi.json"):
            request(client, "GET", path, 404)
        request(client, "GET", f"{API}/me", 401)
        tokens = {}
        for tenant in TENANTS:
            profile = next(item for item in credentials if item["email"] == f"tenant-admin-1@{tenant}.example")
            login, _ = request(client, "POST", f"{API}/auth/login", 200, payload=profile)
            tokens[tenant] = login["access_token"]

        result = {"health": 200, "hardened_docs": 404, "hardened_openapi": 404, "anonymous_identity": 401}
        first, second = TENANTS
        denial_ids = []
        for resource in ("tickets", "incidents"):
            path = f"{API}/{resource}"
            own = {}
            for tenant, token in tokens.items():
                records, _ = request(client, "GET", f"{path}?limit=50", 200, token=token)
                own[tenant] = {record["id"] for record in records}
                require(own[tenant], f"Missing seeded {resource}")
            require(own[first].isdisjoint(own[second]), f"Tenant {resource} lists overlap")
            for tenant, other in ((first, second), (second, first)):
                request(client, "GET", f"{path}/{min(own[tenant])}", 200, token=tokens[tenant])
                _, denial = request(client, "GET", f"{path}/{min(own[other])}", 404, token=tokens[tenant])
                denial_ids.append(denial["X-Request-ID"])
            result[resource] = {"rows_per_tenant": [len(own[tenant]) for tenant in TENANTS],
                                "own_detail": 200, "other_tenant_detail": 404}

        tickets, _ = request(client, "GET", f"{API}/tickets?status=open", 200, token=tokens[first])
        comment, _ = request(client, "POST", f"{API}/tickets/{tickets[0]['id']}/comments", 201,
                             token=tokens[first], payload={"body": "PostgreSQL verification comment"})
        result["same_tenant_comment_write"] = 201
        return result, tickets[0]["id"], comment["id"], denial_ids
    finally:
        client.close()


def check_db(engine, ticket_id, comment_id, denial_ids):
    with engine.connect() as db:
        version = db.scalar(text("SHOW server_version"))
        revision = db.scalar(text("SELECT version_num FROM alembic_version"))
        role = db.execute(text(
            "SELECT current_user, rolsuper, rolcreaterole, rolcreatedb, rolreplication, rolbypassrls "
            "FROM pg_roles WHERE rolname = current_user"
        )).one()
        require(role[0] == "lab" and not any(role[1:]), "The application has privileged database role flags")
        require(db.scalar(select(TicketComment.id).where(TicketComment.id == comment_id)) == comment_id,
                "The API write did not persist in PostgreSQL")
        recorded = db.scalars(select(AuditEvent.request_id).where(
            AuditEvent.request_id.in_(denial_ids), AuditEvent.outcome == "denied"
        ))
        require(set(recorded) == set(denial_ids), "Missing correlated denials in PostgreSQL")
        tenant = db.scalar(select(Ticket.tenant_id).where(Ticket.id == ticket_id))
        foreign_owner = db.scalar(select(User.id).where(User.tenant_id != tenant).limit(1))
        require(tenant and foreign_owner, "Missing records for the foreign-key check")
        try:
            with db.begin_nested():
                db.execute(update(Ticket).where(Ticket.id == ticket_id).values(owner_id=foreign_owner))
        except IntegrityError as error:
            require(error.orig.sqlstate == "23503", "Expected a PostgreSQL foreign-key violation")
        else:
            raise RuntimeError("PostgreSQL accepted a cross-tenant ticket owner")

    return {"server_version": version, "alembic_revision": revision, "application_role": role[0],
            "privileged_role_flags": False, "comment_persisted": True, "correlated_denials": len(denial_ids),
            "cross_tenant_owner_sqlstate": "23503"}


def main():
    settings = Settings()
    engine = make_engine(settings)
    try:
        require(engine.url.drivername == "postgresql+psycopg" and engine.url.host == "postgres",
                "Run this check inside the PostgreSQL Compose API service")
        credentials = json.loads(Path("/srv/lab/data/demo-credentials.json").read_text(encoding="utf-8"))
        api, ticket_id, comment_id, denial_ids = check_api(credentials)
        database = check_db(engine, ticket_id, comment_id, denial_ids)
    finally:
        engine.dispose()
    print(json.dumps({"api": api, "postgresql": database}, indent=2))


if __name__ == "__main__":
    main()
