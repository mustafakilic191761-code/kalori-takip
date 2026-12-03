"""Per-user profile & BMR/TDEE/Macro calculation endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.db import get_conn
from app.schemas import ProfileBase, ProfileResponse, ProfileUpdate
from app.services.auth_service import get_current_user
from app.services.nutrition_calc import calculate_profile_targets, compute_deficit_warning
from app.services.nutrition_service import get_profile_dict
from app.utils import now_iso

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileResponse)
def get_profile(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_conn() as conn:
        return get_profile_dict(conn, int(current_user["id"]))


@router.post("/calculate")
def preview_profile_calculation(
    payload: ProfileBase,
    _current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    data = payload.model_dump()
    calc = calculate_profile_targets(data)
    if data.get("manual_macros"):
        for k in (
            "target_calories",
            "target_protein_g",
            "target_carbs_g",
            "target_fat_g",
            "target_fiber_g",
            "target_water_ml",
        ):
            if data.get(k) is not None:
                calc[k] = int(data[k])
        calc["deficit_warning"] = compute_deficit_warning(
            weight_kg=float(data["current_weight_kg"]),
            weekly_loss=float(data["weekly_loss_target_kg"]),
            bmr=int(calc["bmr"]),
            tdee=int(calc["tdee"]),
            target_calories=int(calc["target_calories"]),
        )
    elif data.get("target_water_ml") is not None:
        calc["target_water_ml"] = int(data["target_water_ml"])
    return {**data, **calc}


@router.put("", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_conn() as conn:
        current = get_profile_dict(conn, user_id)
        patch = payload.model_dump(exclude_unset=True)
        merged = {**current, **patch}

        calc = calculate_profile_targets(merged)
        merged["bmr"] = calc["bmr"]
        merged["tdee"] = calc["tdee"]

        manual = bool(merged.get("manual_macros", False))
        if not manual:
            merged["target_calories"] = calc["target_calories"]
            merged["target_protein_g"] = calc["target_protein_g"]
            merged["target_carbs_g"] = calc["target_carbs_g"]
            merged["target_fat_g"] = calc["target_fat_g"]
            merged["target_fiber_g"] = calc["target_fiber_g"]
            if "target_water_ml" in patch and patch["target_water_ml"] is not None:
                merged["target_water_ml"] = int(patch["target_water_ml"])
            else:
                merged["target_water_ml"] = calc["target_water_ml"]
        else:
            for k in (
                "target_calories",
                "target_protein_g",
                "target_carbs_g",
                "target_fat_g",
                "target_fiber_g",
                "target_water_ml",
            ):
                if merged.get(k) is None:
                    merged[k] = calc[k]

        conn.execute(
            """
            UPDATE profiles SET
                name = ?, age = ?, gender = ?, height_cm = ?,
                current_weight_kg = ?, target_weight_kg = ?, weekly_loss_target_kg = ?,
                activity_level = ?, training_days_per_week = ?, daily_step_goal = ?,
                meal_pattern = ?, supplements = ?, allergies = ?,
                bmr = ?, tdee = ?, target_calories = ?, target_protein_g = ?,
                target_carbs_g = ?, target_fat_g = ?, target_fiber_g = ?, target_water_ml = ?,
                manual_macros = ?, onboarding_completed = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                merged["name"],
                int(merged["age"]),
                merged["gender"],
                float(merged["height_cm"]),
                float(merged["current_weight_kg"]),
                float(merged["target_weight_kg"]),
                float(merged["weekly_loss_target_kg"]),
                merged["activity_level"],
                int(merged["training_days_per_week"]),
                int(merged["daily_step_goal"]),
                merged["meal_pattern"],
                merged["supplements"],
                merged["allergies"],
                int(merged["bmr"]),
                int(merged["tdee"]),
                int(merged["target_calories"]),
                int(merged["target_protein_g"]),
                int(merged["target_carbs_g"]),
                int(merged["target_fat_g"]),
                int(merged["target_fiber_g"]),
                int(merged["target_water_ml"]),
                1 if manual else 0,
                1 if merged.get("onboarding_completed") else 0,
                now_iso(),
                user_id,
            ),
        )
        return get_profile_dict(conn, user_id)
