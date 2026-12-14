"""Pydantic v2 request and response schemas matching GEMINI.md API contract."""

from __future__ import annotations

import re
from datetime import date as dt_date
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, Field

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_iso_date(v: str) -> str:
    """Strictly validate YYYY-MM-DD calendar date; raises ValueError -> HTTP 422."""
    if not isinstance(v, str) or not _ISO_DATE_RE.match(v):
        raise ValueError("Tarih YYYY-AA-GG (ISO 8601) biçiminde olmalıdır.")
    try:
        dt_date.fromisoformat(v)
    except ValueError as exc:
        raise ValueError(f"Geçersiz takvim tarihi: {v}") from exc
    return v


IsoDate = Annotated[str, AfterValidator(validate_iso_date)]


# ---------- 3.1 Auth & Admin (v2 Multi-User) ----------
class AuthSetupAdminRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    display_name: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)
    invite_code: str | None = Field(default="KALORI2026", min_length=3, max_length=32)


class AuthRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    display_name: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)
    invite_code: str = Field(..., min_length=1, max_length=32)


class AuthLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class AuthChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)


class AdminSettingsUpdate(BaseModel):
    invite_code: str | None = Field(default=None, min_length=3, max_length=32)
    daily_ai_limit: int | None = Field(default=None, ge=1, le=1000)


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=128)


class AdminQuickCreateUserRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=80)
    username: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, max_length=128)
    expires_hours: int = Field(default=168, ge=1, le=720)


class AdminMagicLinkCreateRequest(BaseModel):
    expires_hours: int = Field(default=168, ge=1, le=720)
    max_uses: int = Field(default=5, ge=1, le=50)


class AuthMagicLoginRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=256)


# ---------- 3.3 Health ----------
class HealthResponse(BaseModel):
    status: str = "ok"
    db_ok: bool = True
    db_engine: str = "sqlite"
    ai_provider: str = "ollama"
    ai_ready: bool = False
    active_model: str = "gemma3:4b"
    ollama_connected: bool = False
    ollama_model: str = "gemma3:4b"
    available_models: list[str] = Field(default_factory=list)
    local_network_urls: list[str] = Field(default_factory=list)
    cloud_mode: bool = False


# ---------- 3.2 Profile ----------
class ProfileBase(BaseModel):
    name: str = "Mustafa"
    age: int = Field(default=22, ge=12, le=100)
    gender: Literal["male", "female", "other"] = "male"
    height_cm: float = Field(default=178.0, ge=100, le=240)
    current_weight_kg: float = Field(default=82.0, ge=30, le=250)
    target_weight_kg: float = Field(default=74.0, ge=30, le=250)
    weekly_loss_target_kg: float = Field(default=0.6, ge=-1.5, le=2.0)
    activity_level: Literal["sedentary", "light", "moderate", "active", "very_active"] = "moderate"
    training_days_per_week: int = Field(default=5, ge=0, le=14)
    daily_step_goal: int = Field(default=10000, ge=1000, le=40000)
    meal_pattern: str = "3_ogun"
    supplements: str = "Kreatin, Whey"
    allergies: str = ""
    manual_macros: bool = False
    onboarding_completed: bool = False
    target_calories: int | None = None
    target_protein_g: int | None = None
    target_carbs_g: int | None = None
    target_fat_g: int | None = None
    target_fiber_g: int | None = None
    target_water_ml: int | None = None


class ProfileUpdate(BaseModel):
    name: str | None = None
    age: int | None = Field(default=None, ge=12, le=100)
    gender: Literal["male", "female", "other"] | None = None
    height_cm: float | None = Field(default=None, ge=100, le=240)
    current_weight_kg: float | None = Field(default=None, ge=30, le=250)
    target_weight_kg: float | None = Field(default=None, ge=30, le=250)
    weekly_loss_target_kg: float | None = Field(default=None, ge=-1.5, le=2.0)
    activity_level: Literal["sedentary", "light", "moderate", "active", "very_active"] | None = None
    training_days_per_week: int | None = Field(default=None, ge=0, le=14)
    daily_step_goal: int | None = Field(default=None, ge=1000, le=40000)
    meal_pattern: str | None = None
    supplements: str | None = None
    allergies: str | None = None
    manual_macros: bool | None = None
    onboarding_completed: bool | None = None
    target_calories: int | None = Field(default=None, ge=800, le=10000)
    target_protein_g: int | None = Field(default=None, ge=20, le=500)
    target_carbs_g: int | None = Field(default=None, ge=0, le=1200)
    target_fat_g: int | None = Field(default=None, ge=15, le=300)
    target_fiber_g: int | None = Field(default=None, ge=5, le=120)
    target_water_ml: int | None = Field(default=None, ge=1000, le=10000)


class ProfileResponse(BaseModel):
    id: int = 1
    name: str
    age: int
    gender: str
    height_cm: float
    current_weight_kg: float
    target_weight_kg: float
    weekly_loss_target_kg: float
    activity_level: str
    training_days_per_week: int
    daily_step_goal: int
    meal_pattern: str
    supplements: str
    allergies: str
    bmr: int
    tdee: int
    target_calories: int
    target_protein_g: int
    target_carbs_g: int
    target_fat_g: int
    target_fiber_g: int
    target_water_ml: int
    manual_macros: bool
    onboarding_completed: bool
    deficit_warning: str | None = None


# ---------- 3.3 Foods ----------
class FoodCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    brand: str | None = ""
    barcode: str | None = ""
    market_tag: str | None = "Genel"
    category: str | None = "Genel"
    is_custom: bool = True
    is_favorite: bool = False
    calories_per_100g: float = Field(..., ge=0, le=1000)
    protein_per_100g: float = Field(default=0.0, ge=0, le=100)
    carbs_per_100g: float = Field(default=0.0, ge=0, le=100)
    fat_per_100g: float = Field(default=0.0, ge=0, le=100)
    fiber_per_100g: float | None = Field(default=0.0, ge=0, le=100)
    sodium_mg_per_100g: float | None = Field(default=0.0, ge=0, le=50000)
    default_state: Literal["raw", "cooked"] | None = "raw"
    cooked_weight_ratio: float | None = Field(default=1.0, gt=0.05, le=15.0)
    unit_name: str | None = "porsiyon"
    unit_grams: float | None = Field(default=100.0, gt=0, le=5000)
    serving_label: str | None = ""
    serving_grams: float | None = Field(default=None, gt=0, le=5000)
    source: str | None = "user"
    is_estimated: bool | int = False


class FoodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brand: str | None = None
    barcode: str | None = None
    market_tag: str | None = None
    category: str | None = None
    is_favorite: bool | None = None
    calories_per_100g: float | None = Field(default=None, ge=0, le=1000)
    protein_per_100g: float | None = Field(default=None, ge=0, le=100)
    carbs_per_100g: float | None = Field(default=None, ge=0, le=100)
    fat_per_100g: float | None = Field(default=None, ge=0, le=100)
    fiber_per_100g: float | None = Field(default=None, ge=0, le=100)
    sodium_mg_per_100g: float | None = Field(default=None, ge=0, le=50000)
    default_state: Literal["raw", "cooked"] | None = None
    cooked_weight_ratio: float | None = Field(default=None, gt=0.05, le=15.0)
    unit_name: str | None = None
    unit_grams: float | None = Field(default=None, gt=0, le=5000)
    serving_label: str | None = None
    serving_grams: float | None = Field(default=None, gt=0, le=5000)
    source: str | None = None
    is_estimated: bool | int | None = None


class FoodResponse(BaseModel):
    id: int
    name: str
    brand: str
    barcode: str = ""
    market_tag: str
    category: str
    is_custom: bool
    is_favorite: bool
    calories_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    fiber_per_100g: float
    sodium_mg_per_100g: float
    default_state: str
    cooked_weight_ratio: float
    unit_name: str
    unit_grams: float
    serving_label: str = ""
    serving_grams: float = 100.0
    source: str = "seed"
    is_estimated: bool = False


class ExternalFoodCandidate(BaseModel):
    name: str
    brand: str = ""
    barcode: str = ""
    category: str = "Market"
    calories_per_100g: float
    protein_per_100g: float = 0.0
    carbs_per_100g: float = 0.0
    fat_per_100g: float = 0.0
    fiber_per_100g: float = 0.0
    sodium_mg_per_100g: float = 0.0
    serving_label: str = ""
    serving_grams: float = 100.0
    source: str = "openfoodfacts"
    is_estimated: bool = False


class ExternalFoodImportRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    brand: str = ""
    barcode: str = ""
    category: str = "Market"
    market_tag: str = "Market"
    calories_per_100g: float = Field(..., ge=0, le=1000)
    protein_per_100g: float = Field(default=0.0, ge=0, le=100)
    carbs_per_100g: float = Field(default=0.0, ge=0, le=100)
    fat_per_100g: float = Field(default=0.0, ge=0, le=100)
    fiber_per_100g: float = Field(default=0.0, ge=0, le=100)
    sodium_mg_per_100g: float = Field(default=0.0, ge=0, le=50000)
    serving_label: str = ""
    serving_grams: float = Field(default=100.0, gt=0, le=5000)
    source: str = "openfoodfacts"
    is_estimated: bool = False


# ---------- 3.4 Nutrition & Templates ----------
MealType = Literal[
    "kahvalti",
    "ogle",
    "aksam",
    "ara_ogun",
    "antrenman_oncesi",
    "antrenman_sonrasi",
]


class NutritionEntryCreate(BaseModel):
    date: IsoDate
    meal_type: str = "ogle"
    status: Literal["planned", "eaten"] = "eaten"
    food_id: int | None = None
    custom_name: str | None = None
    grams: float | None = Field(default=None, gt=0, le=10000)
    state: Literal["raw", "cooked"] | None = None
    unit_count: float | None = Field(default=None, gt=0, le=200)
    calories: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    fiber_g: float | None = Field(default=None, ge=0)
    sodium_mg: float | None = Field(default=None, ge=0)
    logged_at: str | None = None
    notes: str | None = ""


class NutritionEntryPatch(BaseModel):
    status: Literal["planned", "eaten"] | None = None
    grams: float | None = Field(default=None, gt=0, le=10000)
    state: Literal["raw", "cooked"] | None = None
    unit_count: float | None = Field(default=None, gt=0, le=200)
    meal_type: str | None = None
    logged_at: str | None = None
    notes: str | None = None


class CopyYesterdayRequest(BaseModel):
    target_date: IsoDate
    as_status: Literal["planned", "eaten"] = "planned"


class DailyMetricsUpdate(BaseModel):
    date: IsoDate
    water_ml: int | None = Field(default=None, ge=0, le=20000)
    steps: int | None = Field(default=None, ge=0, le=100000)
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    sleep_quality: int | None = Field(default=None, ge=1, le=5)
    salt_level: Literal["low", "normal", "high"] | None = None
    stress_level: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = None


class TemplateItemInput(BaseModel):
    food_id: int
    grams: float = Field(..., gt=0, le=5000)
    state: Literal["raw", "cooked"] = "raw"


class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    meal_type: str = "ogle"
    items: list[TemplateItemInput] = Field(..., min_length=1)


class TemplateApplyRequest(BaseModel):
    date: IsoDate
    status: Literal["planned", "eaten"] = "planned"
    meal_type: str | None = None


# ---------- 3.5 What-If ----------
class WhatIfSimulateRequest(BaseModel):
    date: IsoDate
    food_id: int | None = None
    custom_name: str | None = None
    grams: float | None = Field(default=None, gt=0, le=5000)
    unit_count: float | None = Field(default=None, gt=0, le=100)
    state: Literal["raw", "cooked"] | None = None
    custom_calories: float | None = Field(default=None, ge=0)
    custom_protein_g: float | None = Field(default=None, ge=0)
    custom_carbs_g: float | None = Field(default=None, ge=0)
    custom_fat_g: float | None = Field(default=None, ge=0)
    custom_sodium_mg: float | None = Field(default=None, ge=0)
    include_ai_comment: bool = True


class WhatIfExtraEntry(BaseModel):
    food_id: int | None = None
    custom_name: str | None = None
    grams: float = Field(default=100.0, gt=0, le=5000)
    meal_type: str = "ara_ogun"
    state: Literal["raw", "cooked"] | None = None
    calories: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    sodium_mg: float | None = Field(default=None, ge=0)
    notes: str | None = ""


class WhatIfAdjustment(BaseModel):
    entry_id: int
    new_grams: float = Field(..., ge=0, le=5000)


class WhatIfApplyRequest(BaseModel):
    date: IsoDate
    extra_entry: WhatIfExtraEntry
    adjustments: list[WhatIfAdjustment] = Field(default_factory=list)


# ---------- 3.6 Weight ----------
class WeightLogCreate(BaseModel):
    date: IsoDate
    weight_kg: float = Field(..., gt=25, le=300)
    notes: str | None = ""


# ---------- 3.7 Workouts ----------
class ExerciseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    muscle_group: str = Field(..., min_length=1, max_length=80)
    equipment: str | None = "Serbest Ağırlık"


class WorkoutSetInput(BaseModel):
    exercise_id: int | None = None
    exercise_name: str | None = None
    set_number: int = Field(default=1, ge=1, le=50)
    weight_kg: float = Field(default=0.0, ge=0, le=1000)
    reps: int = Field(default=0, ge=0, le=500)
    rpe: float | None = Field(default=None, ge=1, le=10)
    is_warmup: bool = False
    notes: str | None = ""


class CardioLogInput(BaseModel):
    cardio_type: str = "Eğimli Yürüyüş"
    duration_min: int = Field(..., ge=1, le=600)
    fasted: bool = False
    distance_km: float | None = Field(default=None, ge=0, le=200)
    kcal_est: float | None = Field(default=None, ge=0, le=5000)
    notes: str | None = ""


class WorkoutCreate(BaseModel):
    date: IsoDate
    start_time: str | None = "17:30"
    title: str = "Antrenman"
    duration_min: int = Field(default=60, ge=1, le=600)
    energy_score: int | None = Field(default=None, ge=1, le=5)
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    notes: str | None = ""
    sets: list[WorkoutSetInput] = Field(default_factory=list)
    cardio: list[CardioLogInput] = Field(default_factory=list)


# ---------- 3.9 Chat, Memory, AI Settings, Feedback ----------
class ChatSessionCreate(BaseModel):
    title: str | None = None


class ChatSendRequest(BaseModel):
    session_id: int | None = None
    message: str = Field(..., min_length=1, max_length=6000)
    use_web_search: bool = False
    context_mode: Literal["general", "whatif", "workout", "craving"] = "general"
    workout_id: int | None = None


class MemoryCreate(BaseModel):
    category: str = "genel"
    fact: str = Field(..., min_length=2, max_length=600)
    source: str = "manual"


class MessageFeedbackRequest(BaseModel):
    rating: Literal[1, -1]
    ideal_response: str = ""


class AISettingsUpdate(BaseModel):
    provider: Literal["ollama", "openai_compat", "gemini"] | None = None
    ollama_url: str | None = None
    ollama_model: str | None = None
    api_base_url: str | None = None
    api_key: str | None = None
    clear_api_key: bool | None = None
    api_model: str | None = None
    tone: Literal["samimi", "dengeli", "akademik"] | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=1.5)
    enable_auto_web_search: bool | None = None
    coach_persona_notes: str | None = None


class AITestConnectionRequest(BaseModel):
    provider: Literal["ollama", "openai_compat", "gemini"] | None = None
    ollama_url: str | None = None
    ollama_model: str | None = None
    api_base_url: str | None = None
    api_key: str | None = None
    clear_api_key: bool | None = None
    api_model: str | None = None


# ---------- 3.10 Backup ----------
class BackupImportPayload(BaseModel):
    version: int = 1
    exported_at: str | None = None
    data: dict[str, Any]


# ---------- 3.12 Supplements & Vitamins (Paket 3) ----------
TimingRule = Literal[
    "yagli_ogunle",
    "herhangi_ogun",
    "ac_karnina",
    "antrenman_oncesi",
    "antrenman_sonrasi",
    "gece_yatmadan",
]


class UserSupplementCreate(BaseModel):
    catalog_id: int | None = None
    name: str | None = Field(default=None, max_length=200)
    brand: str | None = Field(default="", max_length=80)
    category: str | None = Field(default="genel", max_length=60)
    dose: str | None = Field(default="", max_length=80)
    timing_rule: TimingRule | None = None
    reminder_time: str | None = Field(default=None, max_length=10)
    notes: str | None = Field(default="", max_length=400)


class UserSupplementUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brand: str | None = Field(default=None, max_length=80)
    category: str | None = Field(default=None, max_length=60)
    dose: str | None = Field(default=None, max_length=80)
    timing_rule: TimingRule | None = None
    reminder_time: str | None = Field(default=None, max_length=10)
    notes: str | None = Field(default=None, max_length=400)
    is_active: bool | None = None


class SupplementLogCreate(BaseModel):
    user_supplement_id: int
    date: IsoDate | None = None
    meal_context: str = Field(default="", max_length=120)


class MealSupplementTriggerRequest(BaseModel):
    date: IsoDate | None = None
    meal_time: str = Field(default="13:00", max_length=16)
    meal_type: str = Field(default="ogle", max_length=40)
    meal_fat_g: float = Field(default=0.0, ge=0, le=500)
    meal_carbs_g: float = Field(default=0.0, ge=0, le=1000)
    has_caffeine_or_dairy: bool = False
    meal_note: str = Field(default="", max_length=240)


# ---------- 3.13 Web Push & Reminders (Paket 4) ----------
ReminderType = Literal[
    "supplement",
    "meal",
    "water",
    "weight",
    "summary_lockscreen",
    "custom",
]


class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(..., min_length=10, max_length=512)
    auth: str = Field(..., min_length=6, max_length=256)


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2000)
    keys: PushSubscriptionKeys | None = None
    p256dh: str | None = Field(default=None, max_length=512)
    auth: str | None = Field(default=None, max_length=256)
    user_agent: str = Field(default="", max_length=300)


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=5, max_length=2000)


class UserReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=400)
    reminder_type: ReminderType = "custom"
    schedule_time: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    days_mask: str = Field(default="1,2,3,4,5,6,7", max_length=32)
    is_enabled: bool = True


class UserReminderUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    body: str | None = Field(default=None, min_length=1, max_length=400)
    reminder_type: ReminderType | None = None
    schedule_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    days_mask: str | None = Field(default=None, max_length=32)
    is_enabled: bool | None = None


class PostMealReminderRequest(BaseModel):
    delay_minutes: int = Field(default=15, ge=5, le=360)
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=400)
    reminder_type: ReminderType = "supplement"


# ---------- 3.14 Live Lockscreen & Home Widget (Paket 5) ----------
class WidgetTokenResponse(BaseModel):
    token: str
    summary_path: str
    ios_script_path: str
    rotated_at: str


class WidgetSummaryResponse(BaseModel):
    display_name: str
    date: str
    calories_target: int
    calories_consumed: int
    calories_left: int
    protein_target: int
    protein_consumed: int
    protein_left: int
    carbs_consumed: int
    fat_consumed: int
    water_liters: float
    supplements_total: int
    supplements_taken: int
    supplements_pending: list[str]
    lockscreen_line: str
    updated_at: str


# ---------- 3.15 Fast Flow Helpers (UX Renewal Wave 2 & 3) ----------
class CopyMealRequest(BaseModel):
    from_date: IsoDate
    to_date: IsoDate
    meal_type: Literal["kahvalti", "ogle", "aksam", "ara_ogun"]
    status: Literal["eaten", "planned"] = "eaten"
