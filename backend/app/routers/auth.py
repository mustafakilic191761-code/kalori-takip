"""Authentication endpoints: status, admin setup, invite-code register, login, me, change-password."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.db import get_conn
from app.schemas import (
    AuthChangePasswordRequest,
    AuthLoginRequest,
    AuthMagicLoginRequest,
    AuthRegisterRequest,
    AuthSetupAdminRequest,
)
from app.services.auth_service import (
    change_user_password,
    check_auth_rate_limit,
    get_auth_status,
    get_current_user,
    login_user,
    login_with_magic_token,
    register_user,
    setup_admin,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    xff = (request.headers.get("X-Forwarded-For") or "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("/status")
def auth_status() -> dict[str, Any]:
    with get_conn() as conn:
        return get_auth_status(conn)


@router.post("/setup-admin")
def auth_setup_admin(payload: AuthSetupAdminRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return setup_admin(
            conn,
            username=payload.username,
            display_name=payload.display_name,
            password=payload.password,
            invite_code=payload.invite_code,
        )


@router.post("/register", status_code=201)
def auth_register(payload: AuthRegisterRequest, request: Request) -> dict[str, Any]:
    check_auth_rate_limit(_client_ip(request), "register")
    with get_conn() as conn:
        return register_user(
            conn,
            username=payload.username,
            display_name=payload.display_name,
            password=payload.password,
            invite_code=payload.invite_code,
        )


@router.post("/login")
def auth_login(payload: AuthLoginRequest, request: Request) -> dict[str, Any]:
    check_auth_rate_limit(_client_ip(request), "login")
    with get_conn() as conn:
        return login_user(conn, username=payload.username, password=payload.password)


@router.post("/magic-login")
def auth_magic_login(payload: AuthMagicLoginRequest, request: Request) -> dict[str, Any]:
    check_auth_rate_limit(_client_ip(request), "magic-login")
    with get_conn() as conn:
        return login_with_magic_token(conn, token=payload.token)


@router.get("/me")
def auth_me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return current_user


@router.post("/change-password")
def auth_change_password(
    payload: AuthChangePasswordRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return change_user_password(
            conn,
            user_id=int(current_user["id"]),
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
