"""Seed fictional records and store newly generated demo credentials in a local file."""

import argparse
import json
import os
import secrets
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select

from app.config import Settings
from app.database import make_engine, sessions
from app.models.records import AuditEvent, Incident, Role, Tenant, Ticket, User
from app.security.tokens import PASSWORDS

ORGANIZATIONS = (
    ("meridian", "Meridian Health Systems"),
    ("northbridge", "Northbridge Technologies"),
)
ROLES = ("tenant_admin", "support_analyst", "security_analyst", "employee")
TITLES = (
    "VPN profile renewal", "Device enrollment review", "Badge portal reset", "SSO group request",
    "Conference room display", "Shared mailbox access", "Workstation patch scheduling",
    "Document printer outage", "Repository permission review", "Service desk routing update",
)
INCIDENTS = (
    "Unexpected device enrollment", "Unusual service account activity", "Endpoint isolation review",
    "Privileged access recertification", "Alert rule reliability", "Certificate trust investigation",
    "Firewall rules verification", "Suspicious mailbox forwarding review",
    "Identity proofing escalation", "Unsigned package investigation",
)


def identifier(*parts):
    return str(uuid5(NAMESPACE_URL, "https://helpdesk.example.invalid/" + "/".join(map(str, parts))))


def seed(db):
    credentials = []
    for role in ROLES:
        if not db.get(Role, role):
            db.add(Role(name=role))
    db.flush()
    for slug, name in ORGANIZATIONS:
        tenant_id = identifier(slug)
        if not db.get(Tenant, tenant_id):
            db.add(Tenant(id=tenant_id, slug=slug, name=name))
            db.flush()
        for index in range(8):
            user_id = identifier(slug, "user", index)
            if db.get(User, user_id) is None:
                role = ROLES[index % 4]
                email = f"{role.replace('_', '-')}-{index // 4 + 1}@{slug}.example"
                password = secrets.token_urlsafe(24)
                db.add(User(id=user_id, tenant_id=tenant_id, email=email, role=role,
                            password_hash=PASSWORDS.hash(password)))
                credentials.append({"organization": slug, "email": email, "password": password})
        db.flush()
        for index in range(20):
            ticket_id = identifier(slug, "ticket", index)
            if db.get(Ticket, ticket_id) is None:
                db.add(Ticket(
                    id=ticket_id, tenant_id=tenant_id, owner_id=identifier(slug, "user", (index % 2) * 4 + 3),
                    assignee_id=identifier(slug, "user", (index % 2) * 4 + 1) if index % 3 else None,
                    title=TITLES[index % len(TITLES)],
                    description=f"Fictional internal support request {index + 1} for the lab.",
                    priority=("low", "normal", "high")[index % 3],
                    status=("open", "in_progress", "closed")[(index // 2) % 3],
                ))
        for index, title in enumerate(INCIDENTS):
            incident_id = identifier(slug, "incident", index)
            if db.get(Incident, incident_id) is None:
                status = ("open", "investigating", "closed")[index % 3]
                db.add(Incident(
                    id=incident_id, tenant_id=tenant_id, owner_id=identifier(slug, "user", 2),
                    title=title, description="Synthetic security event for access-control verification.",
                    severity=("low", "medium", "high", "critical")[index % 4], status=status,
                    remediation="Reviewed baseline and confirmed restored access controls."
                    if status == "closed" else None,
                ))
        for index in range(25):
            event_id = identifier(slug, "audit", index)
            if db.get(AuditEvent, event_id) is None:
                is_ticket = index < 20
                db.add(AuditEvent(
                    id=event_id, tenant_id=tenant_id,
                    user_id=identifier(slug, "user", (index % 2) * 4 + 3 if is_ticket else 2),
                    resource_id=identifier(slug, "ticket" if is_ticket else "incident", index if is_ticket
                                           else index - 20),
                    request_id=identifier(slug, "request", index),
                    type="ticket_created" if is_ticket else "incident_created", outcome="allowed",
                ))
    return credentials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials-file", type=Path, default=Path("output/demo-credentials.json"))
    args = parser.parse_args()
    engine = make_engine(Settings())
    try:
        with sessions(engine)() as db:
            db.execute(select(Tenant.id).limit(1))
            credentials = seed(db)
            if credentials:
                args.credentials_file.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(args.credentials_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as stream:
                        json.dump(credentials, stream, indent=2)
                    db.commit()
                except Exception:
                    args.credentials_file.unlink(missing_ok=True)
                    raise
            else:
                db.commit()
            print(f"Seeding complete. New synthetic users: {len(credentials)}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
