"""Per-user full JSON backup export & import endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.db import get_conn
from app.schemas import BackupImportPayload
from app.services.auth_service import get_current_user
from app.services.backup_service import export_backup, import_backup

router = APIRouter(prefix="/api/backup", tags=["backup"])


@router.get("/export")
def backup_export(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_conn() as conn:
        return export_backup(
            conn,
            user_id=int(current_user["id"]),
            is_admin=bool(current_user.get("is_admin")),
        )


@router.post("/import")
def backup_import(
    payload: BackupImportPayload,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return import_backup(
            conn,
            user_id=int(current_user["id"]),
            is_admin=bool(current_user.get("is_admin")),
            payload=payload.model_dump(),
        )
