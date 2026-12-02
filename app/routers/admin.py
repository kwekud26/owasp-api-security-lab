from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError

from app.models.records import AuditEvent, User
from app.repositories import scoped as repo
from app.routers.tickets import Limit, Offset
from app.schemas.contracts import AuditView, CreateUser, UserRole, UserView
from app.security.access import administrator, db_session, deny
from app.security.tokens import PASSWORDS, revoke
from app.services.audit import record, utc_view

router = APIRouter(prefix="/admin", tags=["tenant administration"])


@router.get("/users", response_model=list[UserView])
def users(limit: Limit = 20, offset: Offset = 0, actor=Depends(administrator), db=Depends(db_session)):
    return repo.page(db, repo.scoped(User, actor), User, limit, offset)


@router.post("/users", response_model=UserView, status_code=201)
def create(data: CreateUser, request: Request, actor=Depends(administrator), db=Depends(db_session)):
    user = User(tenant_id=actor.tenant_id, email=data.email.casefold(), role=data.role,
                password_hash=PASSWORDS.hash(data.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account could not be created") from None
    record(db, request, "account_created", resource_id=user.id)
    db.commit()
    return user


def managed(db, request, actor, user_id):
    user = repo.user(db, request, actor, user_id)
    if user.role == "tenant_admin" or user.id == actor.id:
        deny(request, 403, "admin_account_protected")
    return user


@router.put("/users/{user_id}/role", response_model=UserView)
def role(user_id: UUID, data: UserRole, request: Request, actor=Depends(administrator),
         db=Depends(db_session)):
    user = managed(db, request, actor, user_id)
    user.role = data.role
    revoke(db, user.id)
    record(db, request, "role_changed", resource_id=user.id)
    record(db, request, "token_revoked", resource_id=user.id)
    db.commit()
    return user


@router.post("/users/{user_id}/deactivate", response_model=UserView)
def deactivate(user_id: UUID, request: Request, actor=Depends(administrator), db=Depends(db_session)):
    user = managed(db, request, actor, user_id)
    user.active = False
    revoke(db, user.id)
    record(db, request, "account_deactivated", resource_id=user.id)
    record(db, request, "token_revoked", resource_id=user.id)
    db.commit()
    return user


@router.get("/audit-events", response_model=list[AuditView])
def logs(limit: Limit = 20, offset: Offset = 0, actor=Depends(administrator), db=Depends(db_session)):
    rows = db.scalars(repo.scoped(AuditEvent, actor).order_by(
        AuditEvent.timestamp.desc(), AuditEvent.id,
    ).offset(offset).limit(limit))
    return [utc_view(row) for row in rows]
