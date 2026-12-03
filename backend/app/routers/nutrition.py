"""Daily nutrition tracking, copy-yesterday, daily metrics, and meal templates endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.db import get_conn
from app.schemas import (
    CopyYesterdayRequest,
    DailyMetricsUpdate,
    NutritionEntryCreate,
    NutritionEntryPatch,
    TemplateApplyRequest,
    TemplateCreate,
)
from app.services.nutrition_service import (
    apply_template,
    copy_yesterday_entries,
    create_nutrition_entry,
    create_template,
    get_day_summary,
    list_templates,
    patch_nutrition_entry,
    upsert_daily_metrics,
)
from app.utils import today_iso

router = APIRouter(prefix="/api", tags=["nutrition"])


@router.get("/nutrition/day")
def get_nutrition_day(date: str | None = Query(default=None)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_day_summary(conn, date or today_iso())


@router.post("/nutrition/entries", status_code=201)
def add_nutrition_entry(payload: NutritionEntryCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return create_nutrition_entry(conn, payload.model_dump())


@router.patch("/nutrition/entries/{entry_id}")
def update_nutrition_entry(entry_id: int, payload: NutritionEntryPatch) -> dict[str, Any]:
    with get_conn() as conn:
        return patch_nutrition_entry(conn, entry_id, payload.model_dump(exclude_unset=True))


@router.delete("/nutrition/entries/{entry_id}")
def delete_nutrition_entry(entry_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM nutrition_entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Öğün kaydı bulunamadı (id={entry_id}).")
        conn.execute("DELETE FROM nutrition_entries WHERE id = ?", (entry_id,))
    return {"status": "deleted", "id": entry_id}


@router.post("/nutrition/copy-yesterday")
def copy_yesterday(payload: CopyYesterdayRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return copy_yesterday_entries(conn, payload.target_date, payload.as_status)


@router.put("/nutrition/metrics")
def put_daily_metrics(payload: DailyMetricsUpdate) -> dict[str, Any]:
    with get_conn() as conn:
        return upsert_daily_metrics(conn, payload.model_dump(exclude_unset=True))


@router.get("/templates")
def get_templates() -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_templates(conn)


@router.post("/templates", status_code=201)
def post_template(payload: TemplateCreate) -> dict[str, Any]:
    with get_conn() as conn:
        return create_template(conn, payload.model_dump())


@router.delete("/templates/{template_id}")
def remove_template(template_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM meal_templates WHERE id = ?", (template_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Şablon bulunamadı (id={template_id}).")
        conn.execute("DELETE FROM meal_templates WHERE id = ?", (template_id,))
    return {"status": "deleted", "id": template_id}


@router.post("/templates/{template_id}/apply")
def apply_meal_template(template_id: int, payload: TemplateApplyRequest) -> dict[str, Any]:
    with get_conn() as conn:
        return apply_template(
            conn,
            template_id=template_id,
            target_date=payload.date,
            status=payload.status,
            meal_type_override=payload.meal_type,
        )
