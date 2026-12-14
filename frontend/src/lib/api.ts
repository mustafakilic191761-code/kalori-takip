import type {
  AdminMagicLinkResponse,
  AdminOverviewResponse,
  AdminQuickCreateUserRequest,
  AdminQuickCreateUserResponse,
  AdminSettingsResponse,
  AiMemoryItem,
  AiSettings,
  AiTestConnectionResponse,
  AuthStatusResponse,
  AuthTokenResponse,
  AuthUser,
  ChatMessage,
  ChatSendRequest,
  ChatSendResponse,
  ChatSession,
  Coach,
  CoachCompareResponse,
  CopyMealRequest,
  CopyMealResponse,
  CravingRescueResponse,
  DailyMetrics,
  Exercise,
  ExerciseHistoryResponse,
  ExternalFoodCandidate,
  Food,
  FoodCreateInput,
  HealthResponse,
  LastExerciseSetItem,
  MealSupplementTriggerRequest,
  MealSupplementTriggerResponse,
  MealTemplate,
  MealTemplateItem,
  MealType,
  NotificationTestResponse,
  NutritionDayResponse,
  NutritionEntry,
  NutritionEntryCreate,
  NutritionEntryPatch,
  PostMealReminderRequest,
  Profile,
  ProfileUpdateInput,
  PushSubscribeRequest,
  RecentFood,
  SupplementAiReviewResponse,
  SupplementCatalogItem,
  SupplementCatalogResponse,
  UserReminder,
  UserReminderCreateInput,
  UserReminderPatchInput,
  UserSupplement,
  UserSupplementCreateInput,
  UserSupplementsResponse,
  VapidPublicKeyResponse,
  WidgetSummaryResponse,
  WidgetTokenResponse,
  WeightLog,
  WeightSummaryResponse,
  WhatIfApplyRequest,
  WhatIfSimulateRequest,
  WhatIfSimulateResponse,
  WorkoutAnalyzeResponse,
  WorkoutCreateInput,
  WorkoutDetail,
  WorkoutSummary,
} from '../types/api';

export const TOKEN_STORAGE_KEY = 'kalori_takip_token';

type UnauthorizedListener = () => void;
let unauthorizedListener: UnauthorizedListener | null = null;

export function setUnauthorizedListener(cb: UnauthorizedListener | null): void {
  unauthorizedListener = cb;
}

export function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string): void {
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // ignore storage quota/privacy mode errors
  }
}

export function clearAuthToken(): void {
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // ignore
  }
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra || {}) };
  const token = getAuthToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

const SKIP_401_LOGOUT_PATHS = [
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/setup-admin',
  '/api/auth/change-password',
];

function handlePotential401(path: string, status: number): void {
  if (status !== 401) return;
  if (SKIP_401_LOGOUT_PATHS.some((p) => path.startsWith(p))) return;
  clearAuthToken();
  if (unauthorizedListener) {
    unauthorizedListener();
  }
}

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail || `HTTP ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = authHeaders(init?.headers as Record<string, string> | undefined);
  if (init?.body && !(init.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    handlePotential401(path, res.status);
    let detail = `Sunucu hatası (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === 'string') detail = data.detail;
      else if (Array.isArray(data?.detail))
        detail = data.detail.map((d: { msg?: string }) => d.msg || '').join(', ');
      else if (data?.message) detail = data.message;
    } catch {
      const text = await res.text().catch(() => '');
      if (text) detail = text.slice(0, 200);
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

function unwrapArray<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>;
    for (const key of [
      'items',
      'foods',
      'entries',
      'workouts',
      'exercises',
      'coaches',
      'sessions',
      'messages',
      'memories',
      'templates',
      'logs',
      'users',
      'data',
    ]) {
      if (Array.isArray(obj[key])) return obj[key] as T[];
    }
  }
  return [];
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  }
  const s = sp.toString();
  return s ? `?${s}` : '';
}

export const api = {
  // 3.1 Auth (Public + Authenticated)
  getAuthStatus: () => request<AuthStatusResponse>('/api/auth/status'),
  setupAdmin: (body: {
    username: string;
    display_name: string;
    password: string;
    invite_code: string;
  }) =>
    request<AuthTokenResponse>('/api/auth/setup-admin', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  login: (body: { username: string; password: string }) =>
    request<AuthTokenResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  register: (body: {
    username: string;
    display_name: string;
    password: string;
    invite_code: string;
  }) =>
    request<AuthTokenResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  magicLogin: (token: string) =>
    request<AuthTokenResponse>('/api/auth/magic-login', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),
  getMe: () => request<AuthUser>('/api/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    request<{ ok: boolean; token?: string }>('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),

  // 3.2 Admin Management
  getAdminOverview: () => request<AdminOverviewResponse>('/api/admin/overview'),
  updateAdminSettings: (body: { invite_code?: string; daily_ai_limit?: number }) =>
    request<AdminSettingsResponse>('/api/admin/settings', {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
  adminQuickCreateUser: (body: AdminQuickCreateUserRequest) =>
    request<AdminQuickCreateUserResponse>('/api/admin/users/quick-create', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  adminCreateUserMagicLink: (userId: number) =>
    request<AdminMagicLinkResponse>(`/api/admin/users/${userId}/magic-link`, {
      method: 'POST',
    }),
  deleteAdminUser: (userId: number) =>
    request<{ ok: boolean }>(`/api/admin/users/${userId}`, { method: 'DELETE' }),
  resetAdminUserPassword: (userId: number, new_password: string) =>
    request<{ ok: boolean }>(`/api/admin/users/${userId}/reset-password`, {
      method: 'POST',
      body: JSON.stringify({ new_password }),
    }),

  // 3.3 Health
  getHealth: () => request<HealthResponse>('/api/health'),

  // 3.4 Profile
  getProfile: () => request<Profile>('/api/profile'),
  updateProfile: (body: ProfileUpdateInput) =>
    request<Profile>('/api/profile', { method: 'PUT', body: JSON.stringify(body) }),
  calculateProfile: (body: ProfileUpdateInput) =>
    request<Profile>('/api/profile/calculate', { method: 'POST', body: JSON.stringify(body) }),

  // Foods
  getFoods: async (params?: {
    q?: string;
    category?: string;
    market?: string;
    favorites_only?: boolean;
  }) => {
    const data = await request<unknown>(
      `/api/foods${qs({
        q: params?.q,
        category: params?.category,
        market: params?.market,
        favorites_only: params?.favorites_only ? 'true' : undefined,
      })}`
    );
    return unwrapArray<Food>(data);
  },
  createFood: (body: FoodCreateInput) =>
    request<Food>('/api/foods', { method: 'POST', body: JSON.stringify(body) }),
  updateFood: (id: number, body: Partial<FoodCreateInput>) =>
    request<Food>(`/api/foods/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteFood: (id: number) => request<void>(`/api/foods/${id}`, { method: 'DELETE' }),
  toggleFavoriteFood: (id: number) =>
    request<Food>(`/api/foods/${id}/favorite`, { method: 'POST' }),
  lookupBarcode: (barcode: string) =>
    request<Food>(`/api/foods/barcode/${encodeURIComponent(barcode.trim())}`),
  searchExternalFoods: async (q: string) => {
    const data = await request<unknown>(`/api/foods/external-search${qs({ q: q.trim() })}`);
    return unwrapArray<ExternalFoodCandidate>(data);
  },
  importExternalFood: (body: ExternalFoodCandidate) =>
    request<Food>('/api/foods/import-external', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Nutrition & Templates
  getNutritionDay: (date: string) =>
    request<NutritionDayResponse>(`/api/nutrition/day${qs({ date })}`),
  createNutritionEntry: (body: NutritionEntryCreate) =>
    request<NutritionEntry>('/api/nutrition/entries', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  patchNutritionEntry: (id: number, body: NutritionEntryPatch) =>
    request<NutritionEntry>(`/api/nutrition/entries/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  deleteNutritionEntry: (id: number) =>
    request<void>(`/api/nutrition/entries/${id}`, { method: 'DELETE' }),
  copyYesterday: (target_date: string, as_status: 'planned' | 'eaten' = 'planned') =>
    request<{ copied_count?: number; entries?: NutritionEntry[] }>('/api/nutrition/copy-yesterday', {
      method: 'POST',
      body: JSON.stringify({ target_date, as_status }),
    }),
  getRecentFoods: async (limit = 20) => {
    const data = await request<unknown>(`/api/nutrition/recent-foods${qs({ limit })}`);
    return unwrapArray<RecentFood>(data);
  },
  copyMeal: (body: CopyMealRequest) =>
    request<CopyMealResponse>('/api/nutrition/copy-meal', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateDailyMetrics: (body: Partial<DailyMetrics> & { date: string }) =>
    request<DailyMetrics>('/api/nutrition/metrics', { method: 'PUT', body: JSON.stringify(body) }),

  getTemplates: async () => unwrapArray<MealTemplate>(await request<unknown>('/api/templates')),
  createTemplate: (body: { name: string; meal_type: MealType; items: MealTemplateItem[] }) =>
    request<MealTemplate>('/api/templates', { method: 'POST', body: JSON.stringify(body) }),
  deleteTemplate: (id: number) => request<void>(`/api/templates/${id}`, { method: 'DELETE' }),
  applyTemplate: (
    id: number,
    body: { date: string; status: 'planned' | 'eaten'; meal_type?: MealType }
  ) =>
    request<unknown>(`/api/templates/${id}/apply`, { method: 'POST', body: JSON.stringify(body) }),

  // What-If & Craving Rescue
  simulateWhatIf: (body: WhatIfSimulateRequest) =>
    request<WhatIfSimulateResponse>('/api/whatif/simulate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  applyWhatIf: (body: WhatIfApplyRequest) =>
    request<unknown>('/api/whatif/apply', { method: 'POST', body: JSON.stringify(body) }),
  getCravingRescue: (date: string) =>
    request<CravingRescueResponse>(`/api/whatif/craving-rescue${qs({ date })}`),

  // Weight
  getWeightSummary: (days = 60) => request<WeightSummaryResponse>(`/api/weight${qs({ days })}`),
  logWeight: (body: { date: string; weight_kg: number; notes?: string }) =>
    request<WeightLog>('/api/weight', { method: 'POST', body: JSON.stringify(body) }),
  deleteWeight: (id: number) => request<void>(`/api/weight/${id}`, { method: 'DELETE' }),

  // Workouts & Exercises
  getExercises: async (params?: { q?: string; muscle_group?: string }) =>
    unwrapArray<Exercise>(
      await request<unknown>(
        `/api/exercises${qs({ q: params?.q, muscle_group: params?.muscle_group })}`
      )
    ),
  createExercise: (body: { name: string; muscle_group: string; equipment: string }) =>
    request<Exercise>('/api/exercises', { method: 'POST', body: JSON.stringify(body) }),
  getWorkouts: async (days = 60) =>
    unwrapArray<WorkoutSummary>(await request<unknown>(`/api/workouts${qs({ days })}`)),
  getWorkout: (id: number) => request<WorkoutDetail>(`/api/workouts/${id}`),
  createWorkout: (body: WorkoutCreateInput) =>
    request<WorkoutDetail>('/api/workouts', { method: 'POST', body: JSON.stringify(body) }),
  updateWorkout: (id: number, body: WorkoutCreateInput) =>
    request<WorkoutDetail>(`/api/workouts/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteWorkout: (id: number) => request<void>(`/api/workouts/${id}`, { method: 'DELETE' }),
  getExerciseHistory: (exerciseId: number, days = 90) =>
    request<ExerciseHistoryResponse>(`/api/workouts/exercise-history/${exerciseId}${qs({ days })}`),
  getLastExerciseSets: () =>
    request<Record<string, LastExerciseSetItem[]>>('/api/workouts/last-exercise-sets'),
  analyzeWorkout: (id: number) =>
    request<WorkoutAnalyzeResponse>(`/api/workouts/${id}/analyze`, { method: 'POST' }),

  // Turkish Coaches
  getCoaches: async (params?: { q?: string; school?: string; topic?: string }) =>
    unwrapArray<Coach>(
      await request<unknown>(
        `/api/coaches${qs({ q: params?.q, school: params?.school, topic: params?.topic })}`
      )
    ),
  compareCoaches: (topic: string) =>
    request<CoachCompareResponse>(`/api/coaches/compare${qs({ topic })}`),

  // AI Chat, Memory, Feedback, Settings, LoRA
  getChatSessions: async () =>
    unwrapArray<ChatSession>(await request<unknown>('/api/chat/sessions')),
  createChatSession: (title?: string) =>
    request<ChatSession>('/api/chat/sessions', {
      method: 'POST',
      body: JSON.stringify(title ? { title } : {}),
    }),
  getChatMessages: async (sessionId: number) =>
    unwrapArray<ChatMessage>(await request<unknown>(`/api/chat/sessions/${sessionId}/messages`)),
  deleteChatSession: (sessionId: number) =>
    request<void>(`/api/chat/sessions/${sessionId}`, { method: 'DELETE' }),
  sendChatMessage: (body: ChatSendRequest) =>
    request<ChatSendResponse>('/api/chat/send', { method: 'POST', body: JSON.stringify(body) }),

  getMemories: async () => unwrapArray<AiMemoryItem>(await request<unknown>('/api/memory')),
  createMemory: (fact: string, category = 'genel') =>
    request<AiMemoryItem>('/api/memory', {
      method: 'POST',
      body: JSON.stringify({ fact, category, source: 'manual' }),
    }),
  deleteMemory: (id: number) => request<void>(`/api/memory/${id}`, { method: 'DELETE' }),

  sendMessageFeedback: (messageId: number, rating: 1 | -1, ideal_response = '') =>
    request<unknown>(`/api/chat/messages/${messageId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ rating, ideal_response }),
    }),

  getAiSettings: () => request<AiSettings>('/api/ai/settings'),
  updateAiSettings: (body: Partial<AiSettings>) =>
    request<AiSettings>('/api/ai/settings', { method: 'PUT', body: JSON.stringify(body) }),
  testAiConnection: (body?: Partial<AiSettings>) =>
    request<AiTestConnectionResponse>('/api/ai/test-connection', {
      method: 'POST',
      body: JSON.stringify(body || {}),
    }),

  downloadLoraExport: async (): Promise<{ empty: boolean; lines: number }> => {
    const res = await fetch('/api/ai/lora-export', { headers: authHeaders() });
    if (!res.ok) {
      handlePotential401('/api/ai/lora-export', res.status);
      throw new ApiError(res.status, 'LoRA dışa aktarımı başarısız oldu.');
    }
    const text = await res.text();
    const lines = text
      .split('\n')
      .map((l) => l.trim())
      .filter(Boolean);
    if (lines.length === 0) {
      return { empty: true, lines: 0 };
    }
    const blob = new Blob([text], { type: 'application/x-ndjson;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'lora_dataset.jsonl';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    return { empty: false, lines: lines.length };
  },

  // Backup & Restore (User-scoped!)
  exportBackup: async () => {
    const res = await fetch('/api/backup/export', { headers: authHeaders() });
    if (!res.ok) {
      handlePotential401('/api/backup/export', res.status);
      throw new ApiError(res.status, 'Yedek alınamadı.');
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const dateStr = toLocalDateStr(new Date());
    a.href = url;
    a.download = `kalori-takip-yedek-${dateStr}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  },
  importBackup: (payload: unknown) =>
    request<{ ok?: boolean; message?: string }>('/api/backup/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Supplements & Meal-Triggered Reminders
  getSupplementCatalog: async (params?: {
    q?: string;
    category?: string;
    brand?: string;
    limit?: number;
  }): Promise<SupplementCatalogResponse> => {
    const data = await request<unknown>(
      `/api/supplements/catalog${qs({
        q: params?.q,
        category: params?.category,
        brand: params?.brand,
        limit: params?.limit ?? 60,
      })}`
    );
    if (Array.isArray(data)) {
      return { items: data as SupplementCatalogItem[], total: data.length };
    }
    const obj = (data || {}) as Partial<SupplementCatalogResponse>;
    return {
      items: Array.isArray(obj.items) ? obj.items : unwrapArray<SupplementCatalogItem>(data),
      total: obj.total,
      categories: Array.isArray(obj.categories) ? obj.categories : [],
      brands: Array.isArray(obj.brands) ? obj.brands : [],
    };
  },
  getMySupplements: (date?: string) =>
    request<UserSupplementsResponse>(`/api/supplements/my${qs({ date })}`),
  addMySupplement: (body: UserSupplementCreateInput) =>
    request<UserSupplement>('/api/supplements/my', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateMySupplement: (
    itemId: number,
    body: Partial<UserSupplementCreateInput & { is_active: boolean }>
  ) =>
    request<UserSupplement>(`/api/supplements/my/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  deleteMySupplement: (itemId: number) =>
    request<{ ok: boolean }>(`/api/supplements/my/${itemId}`, { method: 'DELETE' }),
  logSupplementTaken: (body: {
    user_supplement_id: number;
    date: string;
    meal_context?: string;
  }) =>
    request<{ ok: boolean; taken_at?: string }>('/api/supplements/log', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  undoSupplementLog: (userSupplementId: number, date: string) =>
    request<{ ok: boolean }>(`/api/supplements/log/${userSupplementId}${qs({ date })}`, {
      method: 'DELETE',
    }),
  triggerMealSupplements: (body: MealSupplementTriggerRequest) =>
    request<MealSupplementTriggerResponse>('/api/supplements/meal-trigger', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  getSupplementAiReview: () =>
    request<SupplementAiReviewResponse>('/api/supplements/ai-review', {
      method: 'POST',
    }),

  // Web Push Notifications & Scheduled Reminders
  getVapidPublicKey: () =>
    request<VapidPublicKeyResponse>('/api/notifications/vapid-public-key'),
  subscribePush: (body: PushSubscribeRequest) =>
    request<{ ok: boolean }>('/api/notifications/subscribe', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  unsubscribePush: (endpoint: string) =>
    request<{ ok: boolean }>('/api/notifications/subscribe', {
      method: 'DELETE',
      body: JSON.stringify({ endpoint }),
    }),
  sendTestNotification: () =>
    request<NotificationTestResponse>('/api/notifications/test', {
      method: 'POST',
    }),
  getReminders: async () => {
    const data = await request<unknown>('/api/notifications/reminders');
    return unwrapArray<UserReminder>(data);
  },
  createReminder: (body: UserReminderCreateInput) =>
    request<UserReminder>('/api/notifications/reminders', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateReminder: (id: number, body: UserReminderPatchInput) =>
    request<UserReminder>(`/api/notifications/reminders/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  deleteReminder: (id: number) =>
    request<{ ok: boolean }>(`/api/notifications/reminders/${id}`, {
      method: 'DELETE',
    }),
  schedulePostMealReminder: (body: PostMealReminderRequest) =>
    request<UserReminder>('/api/notifications/schedule-post-meal', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Live Lockscreen & Homescreen Widget
  getWidgetToken: () => request<WidgetTokenResponse>('/api/widget/token'),
  rotateWidgetToken: () =>
    request<WidgetTokenResponse>('/api/widget/token/rotate', { method: 'POST' }),
  getWidgetSummary: (wt: string) =>
    request<WidgetSummaryResponse>(`/api/widget/summary${qs({ wt })}`),
};

export function toLocalDateStr(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function shiftDate(dateStr: string, deltaDays: number): string {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(y, (m || 1) - 1, d || 1);
  dt.setDate(dt.getDate() + deltaDays);
  return toLocalDateStr(dt);
}

export function getTodayStr(): string {
  return toLocalDateStr(new Date());
}

export function getCurrentTimeStr(): string {
  const now = new Date();
  return `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
}
