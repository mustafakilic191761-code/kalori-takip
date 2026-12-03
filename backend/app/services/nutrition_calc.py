"""Mifflin-St Jeor BMR/TDEE/Macro calculator & raw<->cooked weight conversion."""

from __future__ import annotations

from typing import Any

from app.utils import r1

ACTIVITY_MULTIPLIERS: dict[str, float] = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.50,
    "active": 1.65,
    "very_active": 1.80,
}


def calculate_profile_targets(data: dict[str, Any]) -> dict[str, int]:
    """Compute BMR, TDEE, and muscle-preserving macros from profile fields.

    Uses Mifflin-St Jeor for BMR, activity + training days for TDEE,
    weekly_loss_target_kg * 7700 / 7 for daily deficit, 2.0–2.2 g/kg protein,
    0.7–0.8 g/kg healthy fat, and remaining calories from carbs.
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

    # Activity multiplier refined slightly by training frequency & steps
    mult = ACTIVITY_MULTIPLIERS.get(activity_level, 1.50)
    # Fine-tune within modest bounds so 5 training days + 10k steps gives realistic TDEE
    training_bonus = max(-0.04, min(0.08, (training_days - 3) * 0.02))
    step_bonus = max(-0.03, min(0.06, ((step_goal - 8000) / 10000.0) * 0.05))
    tdee = max(bmr + 150, round(bmr_float * (mult + training_bonus + step_bonus)))

    # Daily caloric deficit (positive weekly_loss = cutting, negative = bulking, 0 = maintenance)
    daily_deficit = (weekly_loss * 7700.0) / 7.0
    min_safe_kcal = 1200 if gender == "female" else 1450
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
        # Gently trim fat down to 0.6 g/kg (min 40g) before lowering carbs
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

    return {
        "bmr": int(bmr),
        "tdee": int(tdee),
        "target_calories": int(target_calories),
        "target_protein_g": int(target_protein_g),
        "target_carbs_g": int(target_carbs_g),
        "target_fat_g": int(target_fat_g),
        "target_fiber_g": int(target_fiber_g),
        "target_water_ml": int(target_water_ml),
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
      Example: Baldo Rice (ratio 2.8): 280g cooked -> 100g raw -> 356 kcal.
      Example: Chicken Breast (ratio 0.75): 75g cooked -> 100g raw -> 114 kcal.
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
