"""Authentication & session endpoints."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.models import Role, User
from backend.db.session import get_db
from backend.security.auth import (
    CurrentUserContext,
    create_access_token,
    get_current_user,
    hash_password,
    record_audit_event,
    record_audit_event_isolated,
    utc_now_iso,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
logger = logging.getLogger("shoreshift.auth")


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=256)


@router.post("/login")
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username.strip()).first()
    if not user or not verify_password(body.password, user.password_hash):
        record_audit_event_isolated(
            action="AUTH_LOGIN_FAILED",
            resource_type="user",
            resource_id=body.username,
            status_str="FAILURE",
            username=body.username,
            ip_address=request.client.host if request.client else None,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    role = db.query(Role).filter(Role.id == user.role_id).first()
    role_name = role.name if role else "viewer"
    try:
        permissions = sorted(json.loads(role.permissions_json or "[]")) if role else []
    except (TypeError, ValueError):
        permissions = []
    token, expires_at = create_access_token(user, role_name)
    user_id = user.id
    user_payload = {
        "id": user_id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": role_name,
        "permissions": permissions,
    }
    user.last_login_at = utc_now_iso()
    try:
        db.commit()
    except Exception:  # last-login timestamp is not worth failing a login
        db.rollback()
        logger.warning("Could not persist last_login_at")
    record_audit_event_isolated(
        action="AUTH_LOGIN",
        resource_type="user",
        resource_id=user_id,
        username=user_payload["username"],
        ip_address=request.client.host if request.client else None,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at,
        "user": user_payload,
    }


@router.post("/logout")
def logout(request: Request, ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    record_audit_event_isolated(
        action="AUTH_LOGOUT",
        resource_type="user",
        resource_id=ctx.id,
        username=ctx.username,
        ip_address=request.client.host if request.client else None,
    )
    return {"ok": True, "message": "Signed out."}


@router.get("/me")
def me(ctx: CurrentUserContext = Depends(get_current_user)):
    return {
        "id": ctx.id,
        "username": ctx.username,
        "email": ctx.user.email,
        "full_name": ctx.user.full_name,
        "role": ctx.role_name,
        "permissions": sorted(ctx.permissions),
        "last_login_at": ctx.user.last_login_at,
    }


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(body.current_password, ctx.user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    user = db.query(User).filter(User.id == ctx.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.password_hash = hash_password(body.new_password)
    record_audit_event(db, action="AUTH_PASSWORD_CHANGED", resource_type="user", resource_id=user.id, user=user)
    db.commit()
    return {"ok": True, "message": "Password updated."}
