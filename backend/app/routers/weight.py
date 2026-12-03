"""Per-user weight tracking, 7-day rolling average, water retention & plateau endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import WeightLogCreate
from app.services.auth_service import get_current_user
from app.services.weight_service import (
    get_weight_analytics,
    log_weight,
    sync_profile_weight_from_logs,
)

router = APIRouter(prefix="/api/weight", tags=["weight"])


@router.get("")
def get_weight(
    days: int = Query(default=60, ge=1, le=730),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return get_weight_analytics(conn, int(current_user["id"]), days=days)


@router.post("", status_code=201)
def post_weight(
    payload: WeightLogCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return log_weight(conn, int(current_user["id"]), payload.date, payload.weight_kg, payload.notes or "")


@router.delete("/{weight_id}")
def delete_weight(
    weight_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM weight_logs WHERE id = ? AND user_id = ?", (weight_id, user_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Tartı kaydı bulunamadı (id={weight_id}).")
        conn.execute("DELETE FROM weight_logs WHERE id = ? AND user_id = ?", (weight_id, user_id))
        sync_profile_weight_from_logs(conn, user_id)
    return {"status": "deleted", "id": weight_id}
