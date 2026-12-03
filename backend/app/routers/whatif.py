"""Per-user What-If simulator (lock-free LLM commentary), dynamic plan apply & craving rescue."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import get_conn
from app.schemas import WhatIfApplyRequest, WhatIfSimulateRequest, validate_iso_date
from app.services.ai_coach import generate_whatif_ai_comment_detached, get_merged_runtime_settings
from app.services.auth_service import (
    finalize_ai_usage_slot,
    get_current_user,
    reserve_ai_usage_slot,
)
from app.services.nutrition_service import get_profile_dict
from app.services.whatif import apply_whatif_plan, get_craving_rescue, simulate_whatif
from app.utils import today_iso

router = APIRouter(prefix="/api/whatif", tags=["whatif"])


@router.post("/simulate")
def whatif_simulate(
    payload: WhatIfSimulateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    data = payload.model_dump()

    usage_log_id: int | None = None
    ai_allowed = False
    with get_conn() as conn:
        result = simulate_whatif(conn, user_id, data, ai_comment_fn=None)
        settings_raw = get_merged_runtime_settings(conn, user_id) if payload.include_ai_comment else None
        profile = get_profile_dict(conn, user_id) if payload.include_ai_comment else None
        if payload.include_ai_comment:
            usage_log_id, ai_allowed = reserve_ai_usage_slot(
                conn, current_user, endpoint="whatif", raise_on_limit=False
            )

    if payload.include_ai_comment and settings_raw is not None and profile is not None:
        if not ai_allowed:
            result["ai_commentary"] = (
                f"{result['ai_commentary']} "
                "(Not: Bugünkü yapay zeka yorum kotan dolduğu için matematiksel dengeleme ücretsiz sunuldu; kota gece yarısı UTC'de yenilenir.)"
            )
            result["model_used"] = "quota-template"
            result["fallback_reason"] = "daily_ai_limit_reached"
            return result

        overshoot_kcal = max(0.0, -float(result["after_remaining"]["calories"]))
        try:
            llm_text, llm_model, llm_err = generate_whatif_ai_comment_detached(
                settings_raw=settings_raw,
                profile=profile,
                food_label=result["food_label"],
                extra_macros=result["extra_macros"],
                overshoot_kcal=overshoot_kcal,
                theoretical_fat_g=result["theoretical_fat_g"],
                predicted_water_kg=result["predicted_water_retention_kg"],
                rebalance_suggestions=result["rebalance_suggestions"],
                post_rebalance_remaining=result["post_rebalance_remaining"],
            )
        except Exception:
            with get_conn() as conn:
                finalize_ai_usage_slot(conn, usage_log_id, None)
            raise

        with get_conn() as conn:
            finalize_ai_usage_slot(conn, usage_log_id, llm_model if llm_text else "default-template")

        if llm_text:
            result["ai_commentary"] = llm_text
            result["model_used"] = llm_model
            result["fallback_reason"] = None
        else:
            result["model_used"] = "default-template"
            result["fallback_reason"] = llm_err

    return result


@router.post("/apply")
def whatif_apply(
    payload: WhatIfApplyRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_conn() as conn:
        return apply_whatif_plan(conn, int(current_user["id"]), payload.model_dump())


@router.get("/craving-rescue")
def whatif_craving_rescue(
    date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    target = date or today_iso()
    try:
        validate_iso_date(target)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with get_conn() as conn:
        return get_craving_rescue(conn, int(current_user["id"]), target)
