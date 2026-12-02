from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from app.models.records import RefreshToken, Tenant, User
from app.schemas.contracts import Login, Refresh, Tokens, UserView
from app.security.access import current_user, db_session, deny
from app.security.tokens import consume, digest, issue, revoke, verify_password
from app.services.audit import record

router = APIRouter(tags=["authentication"])


@router.post("/auth/login", response_model=Tokens)
def login(data: Login, request: Request, db=Depends(db_session)):
    user = db.scalar(select(User).join(Tenant).where(
        Tenant.slug == data.organization, User.email == data.email.casefold(),
    ))
    valid = verify_password(data.password, user.password_hash if user else None,
                            request.app.state.dummy_hash)
    if not valid or not user.active:
        deny(request, 401, "login_failed")
    request.state.actor = user
    result = issue(db, user, request.app.state.settings)
    record(db, request, "login_succeeded", resource_id=user.id)
    db.commit()
    return result


@router.post("/auth/refresh", response_model=Tokens)
def refresh(data: Refresh, request: Request, db=Depends(db_session)):
    token = db.get(RefreshToken, digest(data.refresh_token))
    if not token or token.revoked:
        deny(request, 401, "refresh_denied")
    user = db.get(User, token.user_id)
    if not user or not user.active:
        deny(request, 401, "refresh_denied")
    if not consume(db, token):
        request.state.actor = user
        revoke(db, user.id, token.family_id)
        record(db, request, "token_revoked", "denied", user.id)
        db.commit()
        deny(request, 401, "refresh_denied")
    request.state.actor = user
    pair = issue(db, user, request.app.state.settings, token.family_id, token.expires)
    record(db, request, "token_rotated", resource_id=user.id)
    db.commit()
    return pair


@router.post("/auth/logout", status_code=204)
def logout(request: Request, actor=Depends(current_user), db=Depends(db_session)):
    revoke(db, actor.id, request.state.family)
    record(db, request, "token_revoked", resource_id=actor.id)
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserView)
def me(actor=Depends(current_user)):
    return actor
