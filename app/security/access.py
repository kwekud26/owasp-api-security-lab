from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from app.models.records import User
from app.security.tokens import active_family, decode

BEARER = HTTPBearer(auto_error=False)


def db_session(request: Request):
    with request.app.state.sessions() as db:
        yield db


def deny(request, status, kind):
    request.state.denial = kind
    messages = {401: "Authentication failed", 403: "Access denied", 404: "Resource not found"}
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    raise HTTPException(status, messages[status], headers=headers)


def current_user(
    request: Request,
    db=Depends(db_session),
    auth: HTTPAuthorizationCredentials | None = Security(BEARER),
):
    if not auth or len(auth.credentials) > 4096:
        deny(request, 401, "authentication_denied")
    try:
        claims = decode(auth.credentials, request.app.state.settings)
    except InvalidTokenError:
        deny(request, 401, "authentication_denied")
    user = db.get(User, claims["sub"])
    if not user or not user.active or not active_family(db, user, claims["sid"]):
        deny(request, 401, "authentication_denied")
    request.state.actor = user
    request.state.family = claims["sid"]
    return user


def require(*roles):
    def authorized(request: Request, user=Depends(current_user)):
        if user.role not in roles:
            deny(request, 403, "function_access_denied")
        return user

    return authorized


administrator = require("tenant_admin")
investigator = require("security_analyst", "tenant_admin")
