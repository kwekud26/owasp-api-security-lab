import secrets

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.models.records import AuditEvent, Incident, Tenant, Ticket, User
from app.security.tokens import PASSWORDS, digest
from scripts.seed_database import identifier, seed


def test_argon2id_password_hash():
    value = secrets.token_urlsafe(24)
    encoded = PASSWORDS.hash(value)
    assert encoded.startswith("$argon2id$")
    assert PASSWORDS.verify(value, encoded)
    assert not PASSWORDS.verify(secrets.token_urlsafe(24), encoded)


def test_opaque_refresh_digest_is_one_way_representation():
    raw = secrets.token_urlsafe(32)
    assert len(digest(raw)) == 64
    assert digest(raw) != raw
    assert digest(raw) == digest(raw)


def test_configuration_rejects_low_entropy_signing_key():
    with pytest.raises(ValidationError, match="randomly generated"):
        Settings(signing_key="a" * 72)


@pytest.mark.parametrize("origin", ["*", "https://example.invalid/path", "data:text/plain,hello"])
def test_configuration_rejects_unsafe_cors_origin(origin):
    with pytest.raises(ValidationError, match="explicit HTTP"):
        Settings(signing_key=secrets.token_urlsafe(48), cors_origins=[origin])


def test_seed_is_idempotent_and_has_required_counts(lab):
    _, app, _ = lab
    with app.state.sessions() as db:
        assert seed(db) == []
        for model, count in [(Tenant, 2), (User, 16), (Ticket, 40), (Incident, 20), (AuditEvent, 50)]:
            assert db.scalar(select(func.count()).select_from(model)) == count


def test_database_rejects_cross_tenant_ticket_owner(lab):
    _, app, _ = lab
    with app.state.sessions() as db:
        db.add(Ticket(tenant_id=identifier("meridian"), owner_id=identifier("northbridge", "user", 3),
                      title="Relationship check", description="Foreign key isolation"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_duplicate_email_within_tenant(lab):
    _, app, _ = lab
    with app.state.sessions() as db:
        user = db.get(User, identifier("meridian", "user", 3))
        db.add(User(tenant_id=user.tenant_id, email=user.email, role=user.role,
                    password_hash=user.password_hash))
        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_invalid_ticket_status(lab):
    _, app, _ = lab
    with app.state.sessions() as db:
        ticket = db.get(Ticket, identifier("meridian", "ticket", 0))
        ticket.status = "invalid"
        with pytest.raises(IntegrityError):
            db.flush()
