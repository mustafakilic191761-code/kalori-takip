"""Admin management endpoints: overview, invite/quota settings, user delete & password reset."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.db import get_conn
from app.schemas import (
    AdminMagicLinkCreateRequest,
    AdminQuickCreateUserRequest,
    AdminResetPasswordRequest,
    AdminSettingsUpdate,
)
from app.services.auth_service import (
    create_magic_link_for_user_by_admin,
    delete_user_by_admin,
    get_admin_overview,
    quick_create_user_by_admin,
    require_admin,
    reset_user_password_by_admin,
    update_admin_settings,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/overview")
def admin_overview(_admin: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_admin_overview(conn)


@router.put("/settings")
def admin_update_settings(
    payload: AdminSettingsUpdate,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    with get_conn() as conn:
        return update_admin_settings(
            conn,
            invite_code=payload.invite_code,
            daily_ai_limit=payload.daily_ai_limit,
        )


@router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: int,
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, bool]:
    with get_conn() as conn:
        return delete_user_by_admin(conn, admin_id=int(admin["id"]), target_user_id=user_id)


@router.post("/users/quick-create", status_code=201)
def admin_quick_create_user(
    payload: AdminQuickCreateUserRequest,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    with get_conn() as conn:
        return quick_create_user_by_admin(
            conn,
            display_name=payload.display_name,
            username=payload.username,
            password=payload.password,
            expires_hours=payload.expires_hours,
        )


@router.post("/users/{user_id}/magic-link")
def admin_create_magic_link(
    user_id: int,
    payload: AdminMagicLinkCreateRequest | None = None,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    expires_hours = payload.expires_hours if payload is not None else 168
    max_uses = payload.max_uses if payload is not None else 5
    with get_conn() as conn:
        return create_magic_link_for_user_by_admin(
            conn,
            target_user_id=user_id,
            expires_hours=expires_hours,
            max_uses=max_uses,
        )


@router.post("/users/{user_id}/reset-password")
def admin_reset_password(
    user_id: int,
    payload: AdminResetPasswordRequest,
    _admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, bool]:
    with get_conn() as conn:
        return reset_user_password_by_admin(
            conn,
            target_user_id=user_id,
            new_password=payload.new_password,
        )
