"""Per-user daily nutrition tracking, copy-yesterday, daily metrics, and meal templates endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import (
    CopyMealRequest,
    CopyYesterdayRequest,
    DailyMetricsUpdate,
    NutritionEntryCreate,
    NutritionEntryPatch,
    TemplateApplyRequest,
    TemplateCreate,
    validate_iso_date,
)
from app.services.auth_service import get_current_user
from app.services.nutrition_service import (
    apply_template,
    copy_meal_entries,
    copy_yesterday_entries,
    create_nutrition_entry,
    create_template,
    get_day_summary,
    get_recent_foods,
    list_templates,
    patch_nutrition_entry,
    upsert_daily_metrics,
)
from app.utils import today_iso

router = APIRouter(prefix="/api", tags=["nutrition"])


@router.get("/nutrition/day")
def get_nutrition_day(
    date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    target = date or today_iso()
    try:
        validate_iso_date(target)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with get_conn() as conn:
        return get_day_summary(conn, int(current_user["id"]), target)


@router.post("/nutrition/entries", status_code=201)
def add_nutrition_entry(
    payload: NutritionEntryCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return create_nutrition_entry(conn, int(current_user["id"]), payload.model_dump())


@router.patch("/nutrition/entries/{entry_id}")
def update_nutrition_entry(
    entry_id: int,
    payload: NutritionEntryPatch,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return patch_nutrition_entry(
            conn, int(current_user["id"]), entry_id, payload.model_dump(exclude_unset=True)
        )


@router.delete("/nutrition/entries/{entry_id}")
def delete_nutrition_entry(
    entry_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM nutrition_entries WHERE id = ? AND user_id = ?", (entry_id, user_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Öğün kaydı bulunamadı (id={entry_id}).")
        conn.execute("DELETE FROM nutrition_entries WHERE id = ? AND user_id = ?", (entry_id, user_id))
    return {"status": "deleted", "id": entry_id}


@router.post("/nutrition/copy-yesterday")
def copy_yesterday(
    payload: CopyYesterdayRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return copy_yesterday_entries(
            conn, int(current_user["id"]), payload.target_date, payload.as_status
        )


@router.get("/nutrition/recent-foods")
def recent_foods(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return get_recent_foods(conn, int(current_user["id"]), limit=limit)


@router.post("/nutrition/copy-meal")
def copy_meal(
    payload: CopyMealRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return copy_meal_entries(
            conn,
            user_id=int(current_user["id"]),
            from_date=payload.from_date,
            to_date=payload.to_date,
            meal_type=payload.meal_type,
            status=payload.status,
        )


@router.put("/nutrition/metrics")
def put_daily_metrics(
    payload: DailyMetricsUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return upsert_daily_metrics(
            conn, int(current_user["id"]), payload.model_dump(exclude_unset=True)
        )


@router.get("/templates")
def get_templates(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_templates(conn, int(current_user["id"]))


@router.post("/templates", status_code=201)
def post_template(
    payload: TemplateCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return create_template(conn, int(current_user["id"]), payload.model_dump())


@router.delete("/templates/{template_id}")
def remove_template(
    template_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM meal_templates WHERE id = ? AND user_id = ?", (template_id, user_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Şablon bulunamadı (id={template_id}).")
        conn.execute("DELETE FROM meal_templates WHERE id = ? AND user_id = ?", (template_id, user_id))
    return {"status": "deleted", "id": template_id}


@router.post("/templates/{template_id}/apply")
def apply_meal_template(
    template_id: int,
    payload: TemplateApplyRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return apply_template(
            conn,
            user_id=int(current_user["id"]),
            template_id=template_id,
            target_date=payload.date,
            status=payload.status,
            meal_type_override=payload.meal_type,
        )
