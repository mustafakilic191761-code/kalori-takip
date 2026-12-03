"""Full JSON backup export & import endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.db import get_conn
from app.schemas import BackupImportPayload
from app.services.backup_service import export_backup, import_backup

router = APIRouter(prefix="/api/backup", tags=["backup"])


@router.get("/export")
def backup_export() -> dict[str, Any]:
    with get_conn() as conn:
        return export_backup(conn)


@router.post("/import")
def backup_import(payload: BackupImportPayload) -> dict[str, Any]:
    with get_conn() as conn:
        return import_backup(conn, payload.model_dump())
