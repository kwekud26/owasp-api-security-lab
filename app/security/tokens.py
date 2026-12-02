import hashlib
import secrets
import time
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select, update

from app.models.records import RefreshToken, new_id
from app.schemas.contracts import Tokens

PASSWORDS = PasswordHash.recommended()
ALGORITHM = "HS256"


def verify_password(password, stored_hash, dummy_hash):
    # An unknown user still incurs Argon2id work. Use the same public failure for all outcomes.
    verified = PASSWORDS.verify(password, stored_hash or dummy_hash)
    return bool(stored_hash and verified)


def now_epoch():
    return int(time.time())


def digest(raw):
    # The input has 256 bits of random entropy. A one-way digest supports lookup without storage
    # of a reusable credential. Passwords use Argon2id because passwords lack this entropy.
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(db, user, settings, family_id=None, expires=None):
    now = now_epoch()
    family_id = family_id or new_id()
    refresh = secrets.token_urlsafe(32)
    db.add(RefreshToken(
        digest=digest(refresh), family_id=family_id, user_id=user.id, tenant_id=user.tenant_id,
        expires=expires if expires is not None else now + settings.refresh_seconds,
    ))
    payload = {
        "sub": user.id, "sid": family_id, "iss": settings.issuer, "aud": settings.audience,
        "iat": now, "exp": now + settings.access_seconds, "typ": "access",
    }
    access = jwt.encode(payload, settings.signing_key.get_secret_value(), algorithm=ALGORITHM)
    return Tokens(access_token=access, refresh_token=refresh, expires_in=settings.access_seconds)


def decode(raw, settings):
    claims = jwt.decode(
        raw, settings.signing_key.get_secret_value(), algorithms=[ALGORITHM],
        audience=settings.audience, issuer=settings.issuer,
        options={"require": ["sub", "sid", "iss", "aud", "iat", "exp", "typ"], "strict_aud": True},
    )
    if claims["typ"] != "access" or not isinstance(claims["sid"], str):
        raise jwt.InvalidTokenError("Invalid token type")
    try:
        if any(str(UUID(claims[key])) != claims[key] for key in ("sub", "sid")):
            raise ValueError("Noncanonical identifier")
    except ValueError as exc:
        raise jwt.InvalidTokenError("Invalid identity claim") from exc
    return claims


def active_family(db, user, family_id):
    return db.scalar(select(RefreshToken.digest).where(
        RefreshToken.user_id == user.id, RefreshToken.family_id == family_id,
        RefreshToken.used.is_(False), RefreshToken.revoked.is_(False),
        RefreshToken.expires > now_epoch(),
    ).limit(1)) is not None


def consume(db, token):
    # A conditional write has one winner even if two refreshes reach the service together.
    changed = db.execute(update(RefreshToken).where(
        RefreshToken.digest == token.digest, RefreshToken.revoked.is_(False),
        RefreshToken.used.is_(False), RefreshToken.expires > now_epoch(),
    ).values(used=True))
    return changed.rowcount == 1


def revoke(db, user_id, family_id=None):
    statement = update(RefreshToken).where(RefreshToken.user_id == user_id)
    if family_id is not None:
        statement = statement.where(RefreshToken.family_id == family_id)
    db.execute(statement.values(revoked=True))
