"""Authentication, password hashing (bcrypt), JWT sessions, RBAC, and audit logging."""
from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db.models import AuditEvent, Role, User
from backend.db.session import get_db

logger = logging.getLogger("shoreshift.auth")

bearer_scheme = HTTPBearer(auto_error=False)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user: User, role_name: str) -> tuple[str, str]:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": user.id,
        "username": user.username,
        "role": role_name,
        "exp": expires,
        "iat": datetime.now(timezone.utc),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, expires.isoformat()


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
        ) from exc


def record_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    status_str: str = "SUCCESS",
    details: dict | None = None,
    user: User | None = None,
    username: str | None = None,
    ip_address: str | None = None,
) -> AuditEvent:
    ev = AuditEvent(
        id=f"aud-{secrets.token_hex(6)}",
        user_id=user.id if user else None,
        username=user.username if user else (username or "system"),
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status_str,
        details_json=json.dumps(details or {}, default=str),
        ip_address=ip_address,
        created_at=utc_now_iso(),
    )
    db.add(ev)
    return ev


def record_audit_event_isolated(
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    status_str: str = "SUCCESS",
    details: dict | None = None,
    username: str | None = None,
    ip_address: str | None = None,
) -> None:
    """Write an audit row in its own short session.

    Auditing must never break authentication: if the write contends with
    another SQLite writer it retries briefly, then gives up with a log line.
    """
    import time

    from sqlalchemy.exc import OperationalError

    from backend.db.session import SessionLocal

    for attempt in range(4):
        try:
            with SessionLocal() as s:
                s.add(
                    AuditEvent(
                        id=f"aud-{secrets.token_hex(6)}",
                        user_id=None,
                        username=username or "system",
                        action=action,
                        resource_type=resource_type,
                        resource_id=resource_id,
                        status=status_str,
                        details_json=json.dumps(details or {}, default=str),
                        ip_address=ip_address,
                        created_at=utc_now_iso(),
                    )
                )
                s.commit()
            return
        except OperationalError as exc:
            if "locked" not in str(exc).lower():
                logger.warning("Audit write failed (%s): %s", action, exc)
                return
            time.sleep(0.05 * (2**attempt))
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Audit write failed (%s): %s", action, exc)
            return
    logger.warning("Audit write dropped after retries (%s): database busy", action)


class CurrentUserContext:
    def __init__(self, user: User, role: Role, permissions: set[str]):
        self.user = user
        self.role = role
        self.permissions = permissions

    @property
    def id(self) -> str:
        return self.user.id

    @property
    def username(self) -> str:
        return self.user.username

    @property
    def role_name(self) -> str:
        return self.role.name

    def has_permission(self, perm: str) -> bool:
        return "*" in self.permissions or perm in self.permissions


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUserContext:
    token: str | None = creds.credentials if creds else None
    if not token:
        token = request.query_params.get("token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in to obtain a bearer token.",
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token subject.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or not found.")
    role = db.query(Role).filter(Role.id == user.role_id).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User role is missing.")
    try:
        perms = set(json.loads(role.permissions_json or "[]"))
    except Exception:
        perms = set()
    return CurrentUserContext(user=user, role=role, permissions=perms)


def get_optional_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUserContext | None:
    if not creds and not request.query_params.get("token"):
        return None
    return get_current_user(request, creds, db)


def require_permission(perm: str) -> Callable:
    def _dep(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if not ctx.has_permission(perm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{perm}' required (current role: {ctx.role_name}).",
            )
        return ctx

    return _dep


def require_roles(*role_names: str) -> Callable:
    allowed = set(role_names)

    def _dep(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if ctx.role_name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(sorted(allowed))}.",
            )
        return ctx

    return _dep
