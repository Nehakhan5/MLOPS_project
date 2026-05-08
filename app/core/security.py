from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import Depends

from app.core.config import get_settings


@dataclass
class CurrentUser:
    username: str
    role: str


bearer_scheme = HTTPBearer(auto_error=False)

# Demo users for a self-contained project. In a real bank deployment, replace this
# with LDAP/AD/OIDC/SAML integration.
DEMO_USERS = {
    "admin": {"password": "admin123", "role": "Admin"},
    "analyst": {"password": "analyst123", "role": "Business Analyst"},
    "risk": {"password": "risk123", "role": "Risk Officer"},
    "viewer": {"password": "viewer123", "role": "Viewer"},
    "ml": {"password": "ml123", "role": "ML Engineer"},
    "auditor": {"password": "auditor123", "role": "Auditor"},
}


def create_access_token(username: str, role: str, expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: dict[str, Any] = {"sub": username, "role": role, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> CurrentUser:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        username = payload.get("sub")
        role = payload.get("role")
        if not username or not role:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload.")
        return CurrentUser(username=username, role=role)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token.") from exc


def authenticate_demo_user(username: str, password: str) -> CurrentUser | None:
    user = DEMO_USERS.get(username)
    if not user or user["password"] != password:
        return None
    return CurrentUser(username=username, role=user["role"])


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    x_user: str = Header(default="demo_user", alias="X-User"),
    x_role: str = Header(default="Admin", alias="X-Role"),
) -> CurrentUser:
    settings = get_settings()

    if credentials and credentials.scheme.lower() == "bearer":
        return decode_access_token(credentials.credentials)

    if x_api_key and x_api_key == settings.api_key:
        return CurrentUser(username="api_key_client", role="Admin")

    # Developer/demo fallback keeps the project easy to run locally. Disable it in
    # production by setting ALLOW_HEADER_AUTH_FALLBACK=false.
    if settings.allow_header_auth_fallback:
        return CurrentUser(username=x_user, role=x_role)

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")


def require_roles(user: CurrentUser, allowed_roles: set[str]) -> None:
    if user.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role}' is not allowed for this action.",
        )
