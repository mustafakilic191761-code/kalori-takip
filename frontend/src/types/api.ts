export interface HealthResponse {
  status: string;
  db_ok: boolean;
  db_engine?: 'sqlite' | 'postgres' | string;
  cloud_mode?: boolean;
  ai_provider: string;
  ollama_connected: boolean;
  ollama_model: string;
  active_model?: string;
  ai_ready?: boolean;
  available_models: string[];
  local_network_urls: string[];
}

// ---------- Auth & Multi-User ----------
export interface AuthStatusResponse {
  multi_user: boolean;
  user_count: number;
  needs_admin_setup: boolean;
  existing_admin_username?: string | null;
  invite_required: boolean;
  cloud_mode?: boolean;
  ai_provider?: string;
}

export interface AuthUser {
  id: number;
  username: string;
  display_name: string;
  is_admin: boolean;
  daily_ai_used: number;
  daily_ai_limit: number | null;
}

export interface AuthTokenResponse {
  token: string;
  user: AuthUser;
}

export interface AdminUserStats {
  id: number;
  username: string;
  display_name: string;
  is_admin: boolean;
  created_at: string;
  last_login_at: string | null;
  food_logs_count: number;
  workouts_count: number;
  weight_logs_count: number;
  chat_messages_today: number;
}

export interface AdminOverviewResponse {
  invite_code: string;
  daily_ai_limit: number;
  total_users: number;
  users: AdminUserStats[];
}

export interface AdminSettingsResponse {
  invite_code: string;
  daily_ai_limit: number;
}

export interface AdminQuickCreateUserRequest {
  display_name: string;
  username?: string;
  password?: string;
  expires_hours?: number;
}

export interface AdminQuickCreateUserResponse {
  user: AuthUser;
  temp_password: string | null;
  magic_token: string;
  magic_path: string;
  expires_at: string;
}

export interface AdminMagicLinkResponse {
  user_id: number;
  username: string;
  display_name: string;
  magic_token: string;
  magic_path: string;
  expires_at: string;
}

export interface Profile {
  id: number;
  name: string;
  age: number;
  gender: 'male' | 'female' | string;
  height_cm: number;
  current_weight_kg: number;
  target_weight_kg: number;
  weekly_loss_target_kg: number;
  activity_level: 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active' | string;
  training_days_per_week: number;
  daily_step_goal: number;
  meal_pattern: string;
  supplements: string;
  allergies: string;
  bmr: number;
  tdee: number;
  target_calories: number;
  target_protein_g: number;
  target_carbs_g: number;
  target_fat_g: number;
  target_fiber_g: number;
  target_water_ml: number;
  manual_macros: boolean;
  onboarding_completed: boolean;
  deficit_warning?: string | null;
}

export type ProfileUpdateInput = Partial<Omit<Profile, 'id'>>;

export interface Food {
  id: number;
  name: string;
  brand?: string;
  barcode?: string | null;
  market_tag: string;
  category: string;
  is_custom: boolean;
  is_favorite: boolean;
  calories_per_100g: number;
  protein_per_100g: number;
  carbs_per_100g: number;
  fat_per_100g: number;
  fiber_per_100g: number;
  sodium_mg_per_100g: number;
  default_state: 'raw' | 'cooked';
  cooked_weight_ratio: number;
  unit_name: string | null;
  unit_grams: number | null;
  serving_label?: string | null;
  serving_grams?: number | null;
  source?: string | null;
  is_estimated?: boolean | number;
}

export interface ExternalFoodCandidate {
  name: string;
  brand?: string;
  barcode?: string;
  market_tag?: string;
  category?: string;
  calories_per_100g: number;
  protein_per_100g: number;
  carbs_per_100g: number;
  fat_per_100g: number;
  fiber_per_100g?: number;
  sodium_mg_per_100g?: number;
  default_state?: 'raw' | 'cooked';
  cooked_weight_ratio?: number;
  unit_name?: string | null;
  unit_grams?: number | null;
  serving_label?: string | null;
  serving_grams?: number | null;
  source?: string;
  is_estimated?: boolean | number;
  image_url?: string | null;
}

export interface FoodCreateInput {
  name: string;
  brand?: string;
  barcode?: string;
  market_tag?: string;
  category?: string;
  calories_per_100g: number;
  protein_per_100g: number;
  carbs_per_100g: number;
  fat_per_100g: number;
  fiber_per_100g?: number;
  sodium_mg_per_100g?: number;
  default_state?: 'raw' | 'cooked';
  cooked_weight_ratio?: number;
  unit_name?: string | null;
  unit_grams?: number | null;
  serving_label?: string | null;
  serving_grams?: number | null;
  source?: string;
  is_estimated?: boolean;
}

export type RecentFood = Food & {
  last_grams: number;
  last_state: FoodState;
  eat_count: number;
};

export interface CopyMealRequest {
  from_date: string;
  to_date: string;
  meal_type: MealType;
  status?: EntryStatus;
}

export interface CopyMealResponse {
  copied_count: number;
  to_date: string;
  meal_type: string;
}

export type MealType =
  | 'kahvalti'
  | 'ogle'
  | 'aksam'
  | 'ara_ogun'
  | 'antrenman_oncesi'
  | 'antrenman_sonrasi';

export type EntryStatus = 'planned' | 'eaten';
export type FoodState = 'raw' | 'cooked';

export interface MacroTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g?: number;
  sodium_mg?: number;
}

export interface NutritionTargets {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  water_ml: number;
  steps: number;
}

export interface NutritionEntry {
  id: number;
  date: string;
  meal_type: MealType;
  status: EntryStatus;
  food_id: number | null;
  food_name: string;
  grams: number;
  state: FoodState;
  unit_count: number | null;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  sodium_mg: number;
  logged_at: string | null;
  notes: string | null;
}

export interface DailyMetrics {
  date: string;
  water_ml: number;
  steps: number;
  sleep_hours: number | null;
  sleep_quality: number | null;
  salt_level: 'low' | 'normal' | 'high';
  stress_level: number | null;
  notes: string | null;
}

export interface NutritionDayResponse {
  date: string;
  targets: NutritionTargets;
  totals_eaten: MacroTotals;
  totals_planned: MacroTotals;
  totals_all: MacroTotals;
  remaining: MacroTotals;
  remaining_all?: MacroTotals;
  entries: NutritionEntry[];
  metrics: DailyMetrics;
}

export interface NutritionEntryCreate {
  date: string;
  meal_type: MealType;
  status: EntryStatus;
  food_id: number;
  grams: number;
  state: FoodState;
  unit_count?: number | null;
  logged_at?: string | null;
  notes?: string;
}

export interface NutritionEntryPatch {
  status?: EntryStatus;
  grams?: number;
  state?: FoodState;
  meal_type?: MealType;
  logged_at?: string | null;
  notes?: string | null;
}

export interface MealTemplateItem {
  food_id: number;
  food_name?: string;
  grams: number;
  state: FoodState;
}

export interface MealTemplate {
  id: number;
  name: string;
  meal_type: MealType;
  items: MealTemplateItem[];
  total_calories: number;
  total_protein_g: number;
  total_carbs_g: number;
  total_fat_g: number;
}

// What-If & Craving Rescue
export interface WhatIfSimulateRequest {
  date: string;
  food_id?: number | null;
  custom_name?: string | null;
  grams?: number | null;
  unit_count?: number | null;
  custom_calories?: number | null;
  custom_protein_g?: number | null;
  custom_carbs_g?: number | null;
  custom_fat_g?: number | null;
  custom_sodium_mg?: number | null;
  include_ai_comment?: boolean;
}

export interface RebalanceSuggestion {
  entry_id: number;
  food_name: string;
  meal_type: MealType | string;
  current_grams: number;
  suggested_grams: number;
  delta_grams: number;
  saved_calories: number;
  saved_protein_g: number;
  saved_carbs_g: number;
  saved_fat_g: number;
  reason: string;
}

export interface WhatIfSimulateResponse {
  food_label: string;
  extra_macros: MacroTotals;
  before_remaining: MacroTotals;
  after_remaining: MacroTotals;
  theoretical_fat_g: number;
  predicted_water_retention_kg: number;
  scale_warning: string;
  rebalance_suggestions: RebalanceSuggestion[];
  post_rebalance_remaining: MacroTotals;
  next_day_banking_option: {
    carry_over_kcal: number;
    walk_minutes_equivalent: number;
    explanation: string;
  };
  ai_commentary: string;
  model_used?: string | null;
  fallback_reason?: string | null;
}

export interface WhatIfApplyRequest {
  date: string;
  extra_entry: {
    food_id?: number | null;
    custom_name?: string | null;
    grams: number;
    meal_type: MealType;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    sodium_mg?: number;
  };
  adjustments: Array<{
    entry_id: number;
    new_grams: number;
  }>;
}

export interface CravingRescueResponse {
  remaining_calories: number;
  remaining_protein_g: number;
  snack_options: Array<{
    name: string;
    portion: string;
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    why_good: string;
  }>;
  banking_analysis: {
    can_bank: boolean;
    verdict: string;
    explanation: string;
  };
}

// Weight & Plateau
export interface WeightLog {
  id: number;
  date: string;
  weight_kg: number;
  rolling_7d_avg: number | null;
  water_flag: string | boolean | null;
  notes: string | null;
}

export interface WeightSummaryResponse {
  logs: WeightLog[];
  latest_weight: number | null;
  rolling_7d_avg: number | null;
  change_7d_kg: number | null;
  change_14d_kg: number | null;
  weekly_rate_kg: number | null;
  plateau_detected: boolean;
  plateau_days: number;
  plateau_reason: string | null;
  plateau_suggestions: string[];
  water_retention_analysis: string | null;
}

// Workouts & Exercises
export interface Exercise {
  id: number;
  name: string;
  muscle_group: string;
  equipment: string;
}

export interface WorkoutSetInput {
  exercise_id: number;
  exercise_name?: string;
  set_number: number;
  weight_kg: number;
  reps: number;
  rpe?: number | null;
  is_warmup: boolean;
  notes?: string;
}

export interface WorkoutSet extends WorkoutSetInput {
  id?: number;
  est_1rm?: number;
}

export interface CardioLogInput {
  cardio_type: string;
  duration_min: number;
  fasted: boolean;
  distance_km?: number | null;
  kcal_est?: number | null;
  notes?: string;
}

export interface CardioLog extends CardioLogInput {
  id?: number;
}

export interface WorkoutSummary {
  id: number;
  date: string;
  start_time: string | null;
  title: string;
  duration_min: number;
  energy_score: number | null;
  sleep_hours: number | null;
  notes: string | null;
  total_sets?: number;
  total_volume?: number;
  exercise_count?: number;
  cardio_minutes?: number;
}

export interface ExerciseComparison {
  exercise_id: number;
  exercise_name: string;
  current_top_weight_kg?: number;
  current_volume?: number;
  current_best_1rm?: number;
  vs_1w_ago?: {
    date?: string;
    weight_diff_kg?: number;
    volume_diff_pct?: number;
    reps_diff?: number;
    prev_top_weight_kg?: number;
    prev_volume?: number;
    summary?: string;
  } | null;
  vs_2w_ago?: {
    date?: string;
    weight_diff_kg?: number;
    volume_diff_pct?: number;
    reps_diff?: number;
    prev_top_weight_kg?: number;
    prev_volume?: number;
    summary?: string;
  } | null;
}

export interface PreWorkoutNutrition {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  sodium_mg?: number;
  entry_count?: number;
  items?: Array<{
    food_name: string;
    grams: number;
    calories: number;
    carbs_g: number;
    protein_g: number;
    logged_at?: string | null;
  }>;
}

export interface WorkoutDetail extends WorkoutSummary {
  sets: WorkoutSet[];
  cardio: CardioLog[];
  pre_workout_nutrition?: PreWorkoutNutrition | null;
  comparisons?: ExerciseComparison[];
}

export interface WorkoutCreateInput {
  date: string;
  start_time: string;
  title: string;
  duration_min: number;
  energy_score: number;
  sleep_hours?: number | null;
  notes?: string;
  sets: WorkoutSetInput[];
  cardio: CardioLogInput[];
}

export interface ExerciseHistoryResponse {
  exercise: Exercise;
  pr_weight_kg: number | null;
  pr_est_1rm: number | null;
  history: Array<{
    date: string;
    workout_id: number;
    top_weight_kg: number;
    best_est_1rm: number;
    total_volume: number;
    total_reps: number;
    sets_text: string;
  }>;
  vs_1w_ago?: Record<string, unknown> | null;
  vs_2w_ago?: Record<string, unknown> | null;
}

export interface WorkoutAnalyzeResponse {
  workout_id?: number;
  analysis?: string;
  content?: string;
  model_used?: string | null;
  fallback_reason?: string | null;
  rag_sources?: Array<string | ChatSource>;
  pre_workout_nutrition?: PreWorkoutNutrition;
}

// Turkish Coaches
export interface CoachStance {
  topic: string;
  topic_title?: string;
  stance: string;
  summary: string;
  detail?: string;
}

export interface Coach {
  id: number | string;
  slug?: string;
  name: string;
  school: string;
  bio?: string;
  philosophy?: string;
  specialties?: string[];
  tags?: string[];
  known_for?: string;
  stances?: CoachStance[];
}

export interface CoachCompareEntry {
  coach_id: number | string;
  coach_name: string;
  school: string;
  stance: string;
  summary: string;
  detail: string;
}

export interface CoachCompareResponse {
  topic: string;
  topic_title: string;
  scientific_verdict: string;
  entries: CoachCompareEntry[];
}

// AI Coach Chat, Memory & Settings
export interface ChatSession {
  id: number;
  title: string;
  created_at: string;
  updated_at?: string;
  message_count?: number;
}

export interface ChatSource {
  title?: string;
  source?: string;
  url?: string;
  snippet?: string;
  coach_name?: string;
  name?: string;
}

export interface ChatMessage {
  id: number;
  session_id?: number;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  model_used?: string | null;
  fallback_reason?: string | null;
  web_search_error?: string | null;
  rag_sources?: Array<string | ChatSource>;
  coach_refs?: Array<string | ChatSource>;
  web_sources?: Array<string | ChatSource>;
  memory_updates?: Array<string | { fact?: string; content?: string }>;
  rating?: number | null;
}

export interface ChatSendRequest {
  session_id?: number | null;
  message: string;
  use_web_search: boolean;
  context_mode: 'general' | 'whatif' | 'workout' | 'craving';
  workout_id?: number | null;
}

export interface ChatSendResponse {
  session_id: number;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

export interface AiMemoryItem {
  id: number;
  category?: string;
  fact?: string;
  content?: string;
  created_at?: string;
}

export interface AiSettings {
  provider: 'ollama' | 'gemini' | 'openai_compat' | string;
  ollama_url: string;
  ollama_model: string;
  api_base_url: string;
  api_key: string;
  api_key_masked?: string;
  has_api_key?: boolean;
  has_db_api_key?: boolean;
  clear_api_key?: boolean;
  api_model: string;
  tone: 'samimi' | 'dengeli' | 'akademik' | string;
  temperature?: number;
  enable_auto_web_search: boolean;
  coach_persona_notes?: string;
  env_gemini_configured?: boolean;
  is_admin?: boolean;
  active_model?: string;
  ai_ready?: boolean;
  daily_ai_used?: number;
  daily_ai_limit?: number | null;
}

export interface AiTestConnectionResponse {
  ok: boolean;
  provider?: string;
  model?: string;
  message?: string;
  latency_ms?: number;
  reply_preview?: string;
  available_models?: string[];
}

// ---------- Supplements & Meal-Triggered Reminders ----------
export type SupplementTimingRule =
  | 'yagli_ogunle'
  | 'herhangi_ogun'
  | 'ac_karnina'
  | 'antrenman_oncesi'
  | 'antrenman_sonrasi'
  | 'gece_yatmadan'
  | string;

export interface SupplementCatalogItem {
  id: number;
  name: string;
  brand: string;
  category: string;
  serving_size: string;
  key_ingredients: string;
  timing_rule: SupplementTimingRule;
  default_time: string;
  meal_trigger_tip: string;
  interaction_warning: string;
  evidence_grade: 'A' | 'B' | 'C' | string;
}

export interface SupplementCatalogResponse {
  items: SupplementCatalogItem[];
  total?: number;
  categories?: string[];
  brands?: string[];
}

export interface UserSupplement {
  id: number;
  catalog_id?: number | null;
  name: string;
  brand: string;
  category: string;
  dose: string;
  timing_rule: SupplementTimingRule;
  reminder_time: string;
  notes: string;
  is_active: boolean;
  taken_today: boolean;
  taken_at?: string | null;
  meal_trigger_tip?: string;
  interaction_warning?: string;
  evidence_grade?: string;
}

export interface UserSupplementsResponse {
  date: string;
  items: UserSupplement[];
  taken_count?: number;
  total_active?: number;
  total_count?: number;
  adherence_pct?: number;
  compliance_pct?: number;
}

export interface UserSupplementCreateInput {
  catalog_id?: number | null;
  name?: string;
  brand?: string;
  category?: string;
  dose?: string;
  timing_rule?: SupplementTimingRule;
  reminder_time?: string;
  notes?: string;
}

export interface MealSupplementTriggerRequest {
  date: string;
  meal_time: string;
  meal_type: MealType | string;
  meal_fat_g: number;
  meal_carbs_g: number;
  has_caffeine_or_dairy: boolean;
  meal_note?: string;
}

export interface MealSupplementReminder {
  user_supplement_id: number;
  name: string;
  brand?: string;
  dose?: string;
  timing_rule: SupplementTimingRule;
  action: 'take_now' | 'take_with_fatty_meal' | 'delay' | 'tonight' | 'info' | string;
  message: string;
  suggested_time?: string | null;
  warning?: string | null;
}

export interface MealSupplementTriggerResponse {
  date?: string;
  meal_time?: string;
  reminders: MealSupplementReminder[];
  summary?: string;
}

export interface SupplementAiReviewResponse {
  review?: string;
  analysis?: string;
  comment?: string;
  ai_comment?: string;
  model_used?: string | null;
  fallback_reason?: string | null;
  adherence_7d_pct?: number | null;
}

// ---------- Web Push Notifications & Scheduled Reminders ----------
export interface VapidPublicKeyResponse {
  public_key: string;
  enabled: boolean;
}

export interface PushSubscribeRequest {
  endpoint: string;
  p256dh: string;
  auth: string;
  user_agent?: string;
}

export type ReminderType =
  | 'supplement'
  | 'summary_lockscreen'
  | 'water_weight'
  | 'meal'
  | 'post_meal'
  | 'custom'
  | string;

export interface UserReminder {
  id: number;
  reminder_type: ReminderType;
  title: string;
  body: string;
  time_hhmm: string;
  days_of_week?: string;
  enabled: boolean;
  one_shot_at?: string | null;
  last_sent_date?: string | null;
  created_at?: string;
}

export interface UserReminderCreateInput {
  reminder_type: ReminderType;
  title: string;
  body?: string;
  time_hhmm: string;
  days_of_week?: string;
  enabled?: boolean;
}

export interface UserReminderPatchInput {
  reminder_type?: ReminderType;
  title?: string;
  body?: string;
  time_hhmm?: string;
  days_of_week?: string;
  enabled?: boolean;
}

export interface PostMealReminderRequest {
  delay_minutes: number;
  title: string;
  body: string;
}

export interface NotificationTestResponse {
  sent: number;
  failed: number;
  subscriptions: number;
  message?: string;
}

// ---------- Lockscreen & Homescreen Live Widget ----------
export interface WidgetTokenResponse {
  token: string;
  summary_path: string;
  ios_script_path: string;
  rotated_at?: string | null;
}

export interface WidgetSummaryResponse {
  calories_target: number;
  calories_consumed: number;
  calories_left: number;
  protein_target: number;
  protein_consumed: number;
  protein_left: number;
  carbs_consumed: number;
  fat_consumed: number;
  water_liters: number;
  supplements_total: number;
  supplements_taken: number;
  supplements_pending: string[];
  lockscreen_line: string;
  display_name: string;
  date: string;
  updated_at: string;
}

export interface LastExerciseSetItem {
  set_number: number;
  weight_kg: number;
  reps: number;
  rpe: number | null;
  is_warmup: boolean;
}
