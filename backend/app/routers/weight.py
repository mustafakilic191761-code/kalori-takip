"""Weight tracking, 7-day rolling average, water retention & plateau endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db import get_conn
from app.schemas import WeightLogCreate
from app.services.weight_service import get_weight_analytics, log_weight

router = APIRouter(prefix="/api/weight", tags=["weight"])


@router.get("")
def get_weight(days: int = Query(default=60, ge=1, le=730)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_weight_analytics(conn, days=days)


@router.post("", status_code=201)
def post_weight(payload: WeightLogCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return log_weight(conn, payload.date, payload.weight_kg, payload.notes or "")


@router.delete("/{weight_id}")
def delete_weight(weight_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM weight_logs WHERE id = ?", (weight_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Tartı kaydı bulunamadı (id={weight_id}).")
        conn.execute("DELETE FROM weight_logs WHERE id = ?", (weight_id,))
    return {"status": "deleted", "id": weight_id}
