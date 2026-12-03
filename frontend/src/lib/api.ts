import type {
  AiMemoryItem,
  AiSettings,
  AiTestConnectionResponse,
  ChatMessage,
  ChatSendRequest,
  ChatSendResponse,
  ChatSession,
  Coach,
  CoachCompareResponse,
  CravingRescueResponse,
  DailyMetrics,
  Exercise,
  ExerciseHistoryResponse,
  Food,
  FoodCreateInput,
  HealthResponse,
  MealTemplate,
  MealTemplateItem,
  MealType,
  NutritionDayResponse,
  NutritionEntry,
  NutritionEntryCreate,
  NutritionEntryPatch,
  Profile,
  ProfileUpdateInput,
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
  const headers: Record<string, string> = {
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (init?.body && !(init.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    let detail = `Sunucu hatası (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === 'string') detail = data.detail;
      else if (Array.isArray(data?.detail)) detail = data.detail.map((d: { msg?: string }) => d.msg || '').join(', ');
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
    for (const key of ['items', 'foods', 'entries', 'workouts', 'exercises', 'coaches', 'sessions', 'messages', 'memories', 'templates', 'logs', 'data']) {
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
  // 3.1 Health
  getHealth: () => request<HealthResponse>('/api/health'),

  // 3.2 Profile
  getProfile: () => request<Profile>('/api/profile'),
  updateProfile: (body: ProfileUpdateInput) =>
    request<Profile>('/api/profile', { method: 'PUT', body: JSON.stringify(body) }),
  calculateProfile: (body: ProfileUpdateInput) =>
    request<Profile>('/api/profile/calculate', { method: 'POST', body: JSON.stringify(body) }),

  // 3.3 Foods
  getFoods: async (params?: { q?: string; category?: string; market?: string; favorites_only?: boolean }) => {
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

  // 3.4 Nutrition & Templates
  getNutritionDay: (date: string) =>
    request<NutritionDayResponse>(`/api/nutrition/day${qs({ date })}`),
  createNutritionEntry: (body: NutritionEntryCreate) =>
    request<NutritionEntry>('/api/nutrition/entries', { method: 'POST', body: JSON.stringify(body) }),
  patchNutritionEntry: (id: number, body: NutritionEntryPatch) =>
    request<NutritionEntry>(`/api/nutrition/entries/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteNutritionEntry: (id: number) =>
    request<void>(`/api/nutrition/entries/${id}`, { method: 'DELETE' }),
  copyYesterday: (target_date: string, as_status: 'planned' | 'eaten' = 'planned') =>
    request<{ copied_count?: number; entries?: NutritionEntry[] }>('/api/nutrition/copy-yesterday', {
      method: 'POST',
      body: JSON.stringify({ target_date, as_status }),
    }),
  updateDailyMetrics: (body: Partial<DailyMetrics> & { date: string }) =>
    request<DailyMetrics>('/api/nutrition/metrics', { method: 'PUT', body: JSON.stringify(body) }),

  getTemplates: async () => unwrapArray<MealTemplate>(await request<unknown>('/api/templates')),
  createTemplate: (body: { name: string; meal_type: MealType; items: MealTemplateItem[] }) =>
    request<MealTemplate>('/api/templates', { method: 'POST', body: JSON.stringify(body) }),
  deleteTemplate: (id: number) => request<void>(`/api/templates/${id}`, { method: 'DELETE' }),
  applyTemplate: (id: number, body: { date: string; status: 'planned' | 'eaten'; meal_type?: MealType }) =>
    request<unknown>(`/api/templates/${id}/apply`, { method: 'POST', body: JSON.stringify(body) }),

  // 3.5 What-If & Craving Rescue
  simulateWhatIf: (body: WhatIfSimulateRequest) =>
    request<WhatIfSimulateResponse>('/api/whatif/simulate', { method: 'POST', body: JSON.stringify(body) }),
  applyWhatIf: (body: WhatIfApplyRequest) =>
    request<unknown>('/api/whatif/apply', { method: 'POST', body: JSON.stringify(body) }),
  getCravingRescue: (date: string) =>
    request<CravingRescueResponse>(`/api/whatif/craving-rescue${qs({ date })}`),

  // 3.6 Weight
  getWeightSummary: (days = 60) =>
    request<WeightSummaryResponse>(`/api/weight${qs({ days })}`),
  logWeight: (body: { date: string; weight_kg: number; notes?: string }) =>
    request<WeightLog>('/api/weight', { method: 'POST', body: JSON.stringify(body) }),
  deleteWeight: (id: number) => request<void>(`/api/weight/${id}`, { method: 'DELETE' }),

  // 3.7 Workouts & Exercises
  getExercises: async (params?: { q?: string; muscle_group?: string }) =>
    unwrapArray<Exercise>(
      await request<unknown>(`/api/exercises${qs({ q: params?.q, muscle_group: params?.muscle_group })}`)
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
  analyzeWorkout: (id: number) =>
    request<WorkoutAnalyzeResponse>(`/api/workouts/${id}/analyze`, { method: 'POST' }),

  // 3.8 Turkish Coaches
  getCoaches: async (params?: { q?: string; school?: string; topic?: string }) =>
    unwrapArray<Coach>(
      await request<unknown>(
        `/api/coaches${qs({ q: params?.q, school: params?.school, topic: params?.topic })}`
      )
    ),
  compareCoaches: (topic: string) =>
    request<CoachCompareResponse>(`/api/coaches/compare${qs({ topic })}`),

  // 3.9 AI Chat, Memory, Feedback, Settings, LoRA
  getChatSessions: async () => unwrapArray<ChatSession>(await request<unknown>('/api/chat/sessions')),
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

  downloadLoraExport: async () => {
    const res = await fetch('/api/ai/lora-export');
    if (!res.ok) throw new ApiError(res.status, 'LoRA dışa aktarımı başarısız oldu.');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'lora_dataset.jsonl';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // 3.10 Backup & Restore
  exportBackup: async () => {
    const res = await fetch('/api/backup/export');
    if (!res.ok) throw new ApiError(res.status, 'Yedek alınamadı.');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const dateStr = toLocalDateStr(new Date());
    a.href = url;
    a.download = `kalori-takip-yedek-${dateStr}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  importBackup: (payload: unknown) =>
    request<{ ok?: boolean; message?: string }>('/api/backup/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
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
