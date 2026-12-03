"""Mifflin-St Jeor BMR/TDEE/Macro calculator, aggressive deficit guard & raw<->cooked conversion."""

from __future__ import annotations

from typing import Any

from app.utils import r1

# Standard Mifflin-St Jeor / ISSN activity multipliers
ACTIVITY_MULTIPLIERS: dict[str, float] = {
    "sedentary": 1.20,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.90,
}


def compute_deficit_warning(
    weight_kg: float,
    weekly_loss: float,
    bmr: int,
    tdee: int,
    target_calories: int,
) -> str | None:
    """Return a clear Turkish safety warning if the selected cut speed/deficit is overly aggressive."""
    if weekly_loss <= 0:
        return None
    daily_deficit = (weekly_loss * 7700.0) / 7.0
    raw_target = tdee - daily_deficit
    pct_bw = (weekly_loss / max(weight_kg, 30.0)) * 100.0

    is_aggressive = (
        weekly_loss > weight_kg * 0.0085
        or daily_deficit > tdee * 0.25
        or raw_target < bmr * 1.05
        or target_calories < bmr * 1.05
    )
    if not is_aggressive:
        return None

    rec_low = round(max(0.3, weight_kg * 0.005), 1)
    rec_high = round(max(rec_low + 0.1, weight_kg * 0.0075), 1)
    rec_kcal_low = max(round(bmr * 1.05), round(tdee - (rec_high * 7700.0 / 7.0)))
    rec_kcal_high = max(rec_kcal_low + 50, round(tdee - (rec_low * 7700.0 / 7.0)))

    low_str = f"{rec_kcal_low:,}".replace(",", ".")
    high_str = f"{rec_kcal_high:,}".replace(",", ".")
    return (
        f"Seçtiğin hız agresif (haftada vücut ağırlığının %{pct_bw:.2f}'i, günlük ~{round(daily_deficit)} kcal açık). "
        f"Kas kütlesini ve antrenman performansını korumak için {rec_low:.1f}–{rec_high:.1f} kg/hafta "
        f"(~{low_str}–{high_str} kcal) bandı önerilir."
    )


def calculate_profile_targets(data: dict[str, Any]) -> dict[str, Any]:
    """Compute BMR, TDEE, muscle-preserving macros, and optional deficit_warning.

    Uses standard Mifflin-St Jeor for BMR, standard activity multipliers for TDEE,
    weekly_loss_target_kg * 7700 / 7 for daily deficit, safe BMR floor,
    2.0–2.2 g/kg protein, 0.7–0.8 g/kg healthy fat, and remaining calories from carbs.
    """
    age = int(data.get("age", 22))
    gender = str(data.get("gender", "male")).lower()
    height_cm = float(data.get("height_cm", 178.0))
    weight_kg = float(data.get("current_weight_kg", 82.0))
    target_weight_kg = float(data.get("target_weight_kg", weight_kg))
    weekly_loss = float(data.get("weekly_loss_target_kg", 0.5))
    activity_level = str(data.get("activity_level", "moderate")).lower()
    training_days = int(data.get("training_days_per_week", 4))
    step_goal = int(data.get("daily_step_goal", 10000))

    # Mifflin-St Jeor BMR
    base = 10.0 * weight_kg + 6.25 * height_cm - 5.0 * age
    if gender == "male":
        bmr_float = base + 5.0
    elif gender == "female":
        bmr_float = base - 161.0
    else:
        bmr_float = base - 78.0
    bmr = max(900, round(bmr_float))

    # Standard activity multiplier + subtle step/training refinement
    mult = ACTIVITY_MULTIPLIERS.get(activity_level, 1.55)
    training_bonus = max(-0.03, min(0.06, (training_days - 4) * 0.015))
    step_bonus = max(-0.02, min(0.05, ((step_goal - 8000) / 10000.0) * 0.04))
    tdee = max(bmr + 150, round(bmr_float * (mult + training_bonus + step_bonus)))

    # Daily caloric deficit (positive weekly_loss = cutting, negative = bulking, 0 = maintenance)
    daily_deficit = (weekly_loss * 7700.0) / 7.0
    min_safe_kcal = max(1200 if gender == "female" else 1500, round(bmr * 1.03))
    target_calories = max(min_safe_kcal, round(tdee - daily_deficit))

    # Muscle-preserving protein (2.0–2.2 g/kg, capped reasonably if very high BMI vs target)
    ref_weight_for_protein = weight_kg
    if target_weight_kg > 0 and weight_kg > target_weight_kg * 1.25:
        ref_weight_for_protein = (weight_kg + target_weight_kg) / 2.0
    protein_factor = 2.15 if weekly_loss > 0 else 1.95
    target_protein_g = max(80, round(ref_weight_for_protein * protein_factor))

    # Healthy fat floor (0.7–0.8 g/kg, min 45g for hormonal health)
    fat_factor = 0.75
    target_fat_g = max(45, round(ref_weight_for_protein * fat_factor))

    # Ensure protein + fat doesn't exceed target calories leaving < 50g carbs
    remaining_kcal_for_carbs = target_calories - (target_protein_g * 4) - (target_fat_g * 9)
    if remaining_kcal_for_carbs < 200:
        target_fat_g = max(40, round(ref_weight_for_protein * 0.62))
        remaining_kcal_for_carbs = target_calories - (target_protein_g * 4) - (target_fat_g * 9)

    target_carbs_g = max(40, round(remaining_kcal_for_carbs / 4.0))

    # Re-align target_calories cleanly if carbs hit floor
    macro_kcal = target_protein_g * 4 + target_carbs_g * 4 + target_fat_g * 9
    if abs(macro_kcal - target_calories) > 35:
        target_calories = macro_kcal

    # Fiber: 14g per 1000 kcal (minimum 25g)
    target_fiber_g = max(25, round((target_calories / 1000.0) * 14.0))

    # Water: 35 ml/kg + training sweat allowance, rounded to nearest 100ml
    raw_water = weight_kg * 35.0 + training_days * 120.0
    target_water_ml = max(2000, int(round(raw_water / 100.0) * 100))

    deficit_warning = compute_deficit_warning(
        weight_kg=weight_kg,
        weekly_loss=weekly_loss,
        bmr=bmr,
        tdee=tdee,
        target_calories=int(target_calories),
    )

    return {
        "bmr": int(bmr),
        "tdee": int(tdee),
        "target_calories": int(target_calories),
        "target_protein_g": int(target_protein_g),
        "target_carbs_g": int(target_carbs_g),
        "target_fat_g": int(target_fat_g),
        "target_fiber_g": int(target_fiber_g),
        "target_water_ml": int(target_water_ml),
        "deficit_warning": deficit_warning,
    }


def compute_food_macros(
    food: dict[str, Any],
    grams: float,
    state: str | None = None,
) -> dict[str, float]:
    """Calculate exact calories and macros for a food with raw<->cooked conversion.

    All *_per_100g values on a food record correspond to food['default_state'].
    - If default_state == 'raw' and user enters state == 'cooked':
      effective_grams = grams / cooked_weight_ratio
    - If default_state == 'cooked' and user enters state == 'raw':
      effective_grams = grams * cooked_weight_ratio
    """
    default_state = str(food.get("default_state") or "raw").lower()
    active_state = str(state or default_state).lower()
    ratio = float(food.get("cooked_weight_ratio") or 1.0)
    if ratio <= 0.05:
        ratio = 1.0

    if active_state == default_state:
        effective_grams = float(grams)
    elif default_state == "raw" and active_state == "cooked":
        effective_grams = float(grams) / ratio
    elif default_state == "cooked" and active_state == "raw":
        effective_grams = float(grams) * ratio
    else:
        effective_grams = float(grams)

    factor = effective_grams / 100.0
    return {
        "effective_grams": r1(effective_grams),
        "calories": r1(float(food["calories_per_100g"]) * factor),
        "protein_g": r1(float(food["protein_per_100g"]) * factor),
        "carbs_g": r1(float(food["carbs_per_100g"]) * factor),
        "fat_g": r1(float(food["fat_per_100g"]) * factor),
        "fiber_g": r1(float(food["fiber_per_100g"]) * factor),
        "sodium_mg": r1(float(food["sodium_mg_per_100g"]) * factor),
    }
