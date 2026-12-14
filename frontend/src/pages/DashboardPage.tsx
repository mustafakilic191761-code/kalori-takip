import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Calendar,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Copy,
  Droplets,
  Footprints,
  Loader2,
  Moon,
  Plus,
  Sparkles,
  Trash2,
  Zap,
} from 'lucide-react';
import type { DailyMetrics, MealType, NutritionDayResponse, NutritionEntry } from '../types/api';
import { api, getCurrentTimeStr, getTodayStr, shiftDate } from '../lib/api';
import { MEAL_ICONS, MEAL_LABELS, MEAL_ORDER, fmtDateTr, fmtNum } from '../lib/format';
import { MacroRings } from '../components/MacroRings';
import { NumericInput } from '../components/NumericInput';

interface DashboardPageProps {
  selectedDate: string;
  profileVersion: number;
  onDateChange: (date: string) => void;
  onOpenCravingRescue: () => void;
  onGoToNutrition: (mealType?: MealType) => void;
  onGoToWhatIf: () => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  selectedDate,
  profileVersion,
  onDateChange,
  onOpenCravingRescue,
  onGoToNutrition,
  onGoToWhatIf,
  onToast,
}) => {
  const [day, setDay] = useState<NutritionDayResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [copying, setCopying] = useState(false);
  const [editingEntryId, setEditingEntryId] = useState<number | null>(null);
  const [editGramsStr, setEditGramsStr] = useState<string>('100');
  const [stepsInput, setStepsInput] = useState<string>('');
  const [sleepInput, setSleepInput] = useState<string>('');

  const metricsRef = useRef<DailyMetrics | null>(null);
  const metricReqSeqRef = useRef<number>(0);

  const today = getTodayStr();
  const yesterday = shiftDate(today, -1);
  const tomorrow = shiftDate(today, 1);

  const loadDay = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getNutritionDay(selectedDate);
      setDay(res);
      metricsRef.current = res.metrics;
      setStepsInput(String(res.metrics?.steps ?? 0));
      setSleepInput(res.metrics?.sleep_hours != null ? String(res.metrics.sleep_hours) : '');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Günlük veriler yüklenemedi.');
    } finally {
      setLoading(false);
    }
  }, [selectedDate, onToast]);

  useEffect(() => {
    loadDay();
  }, [loadDay, profileVersion]);

  // Functional atomic update so rapid +250ml / +1000 step clicks NEVER overwrite each other!
  const updateMetric = useCallback(
    async (patchOrFn: Partial<DailyMetrics> | ((current: DailyMetrics) => Partial<DailyMetrics>)) => {
      const current = metricsRef.current;
      if (!current) return;
      const patch = typeof patchOrFn === 'function' ? patchOrFn(current) : patchOrFn;
      const optimistic: DailyMetrics = {
        ...current,
        ...patch,
        date: selectedDate,
      };
      metricsRef.current = optimistic;
      setDay((prev) => (prev ? { ...prev, metrics: optimistic } : prev));
      if (patch.steps !== undefined) {
        setStepsInput(String(optimistic.steps));
      }
      if (patch.sleep_hours !== undefined) {
        setSleepInput(optimistic.sleep_hours != null ? String(optimistic.sleep_hours) : '');
      }

      const seq = ++metricReqSeqRef.current;
      try {
        const updated = await api.updateDailyMetrics(optimistic);
        if (seq === metricReqSeqRef.current) {
          metricsRef.current = updated;
          setDay((prev) => (prev ? { ...prev, metrics: updated } : prev));
        }
      } catch (err) {
        onToast('error', err instanceof Error ? err.message : 'Metrik güncellenemedi.');
      }
    },
    [selectedDate, onToast]
  );

  const handleToggleEaten = async (entry: NutritionEntry) => {
    const nextStatus = entry.status === 'eaten' ? 'planned' : 'eaten';
    try {
      await api.patchNutritionEntry(entry.id, {
        status: nextStatus,
        logged_at: nextStatus === 'eaten' ? getCurrentTimeStr() : null,
      });
      onToast(
        'success',
        nextStatus === 'eaten'
          ? `${entry.food_name} yenildi işaretlendi ✓`
          : `${entry.food_name} planlıya alındı`
      );
      await loadDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Durum güncellenemedi.');
    }
  };

  const handleSaveGrams = async (entry: NutritionEntry) => {
    const parsed = parseFloat(editGramsStr.replace(',', '.'));
    if (!Number.isFinite(parsed) || parsed < 0.1) {
      onToast('error', 'Geçerli bir gramaj gir (en az 0.1g).');
      return;
    }
    try {
      await api.patchNutritionEntry(entry.id, { grams: parsed });
      setEditingEntryId(null);
      onToast('success', `${entry.food_name} → ${fmtNum(parsed, parsed < 5 ? 1 : 0)}g güncellendi.`);
      await loadDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Gramaj güncellenemedi.');
    }
  };

  const handleDeleteEntry = async (entry: NutritionEntry) => {
    try {
      await api.deleteNutritionEntry(entry.id);
      onToast('info', `${entry.food_name} silindi.`);
      await loadDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Kayıt silinemedi.');
    }
  };

  const handleCopyYesterday = async () => {
    setCopying(true);
    try {
      const res = await api.copyYesterday(selectedDate, 'planned');
      const count = res?.copied_count ?? res?.entries?.length ?? 0;
      if (count === 0) {
        onToast('info', 'Dün için kopyalanacak öğün kaydı bulunamadı.');
      } else {
        onToast('success', `Dünden ${count} öğün bugünün planına kopyalandı.`);
        await loadDay();
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Dünü kopyalama başarısız.');
    } finally {
      setCopying(false);
    }
  };

  const handleMarkAllMealEaten = async (entries: NutritionEntry[]) => {
    const pending = entries.filter((e) => e.status === 'planned');
    if (pending.length === 0) return;
    try {
      const nowTime = getCurrentTimeStr();
      await Promise.all(
        pending.map((e) => api.patchNutritionEntry(e.id, { status: 'eaten', logged_at: nowTime }))
      );
      onToast('success', `${pending.length} kalem "Yedim ✓" olarak işaretlendi.`);
      await loadDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Toplu işaretleme başarısız.');
    }
  };

  const groupedMeals = useMemo(() => {
    const map: Record<MealType, NutritionEntry[]> = {
      kahvalti: [],
      ogle: [],
      antrenman_oncesi: [],
      antrenman_sonrasi: [],
      aksam: [],
      ara_ogun: [],
    };
    for (const entry of day?.entries || []) {
      const key = (MEAL_ORDER.includes(entry.meal_type) ? entry.meal_type : 'ara_ogun') as MealType;
      map[key].push(entry);
    }
    return map;
  }, [day]);

  const waterTarget = day?.targets?.water_ml || 3500;
  const waterMl = day?.metrics?.water_ml || 0;
  const waterPct = Math.min(100, Math.round((waterMl / Math.max(1, waterTarget)) * 100));

  const stepTarget = day?.targets?.steps || 10000;
  const steps = day?.metrics?.steps || 0;
  const stepPct = Math.min(100, Math.round((steps / Math.max(1, stepTarget)) * 100));

  return (
    <div className="space-y-5 min-w-0 overflow-x-clip">
      {/* Top Bar: Date Switcher & Quick Hero Actions */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex items-center gap-1.5 flex-wrap">
          <div className="inline-flex items-center rounded-xl bg-zinc-900 border border-zinc-800 p-1">
            <button
              onClick={() => onDateChange(shiftDate(selectedDate, -1))}
              className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800"
              aria-label="Önceki gün"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => onDateChange(yesterday)}
              className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                selectedDate === yesterday
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              Dün
            </button>
            <button
              onClick={() => onDateChange(today)}
              className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                selectedDate === today
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              Bugün
            </button>
            <button
              onClick={() => onDateChange(tomorrow)}
              className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                selectedDate === tomorrow
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              Yarın
            </button>
            <button
              onClick={() => onDateChange(shiftDate(selectedDate, 1))}
              className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800"
              aria-label="Sonraki gün"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          {/* Chrome & iOS Safari reliable date picker */}
          <div className="relative inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-zinc-900 border border-zinc-800 text-xs font-medium text-zinc-200 hover:border-zinc-700 overflow-hidden">
            <Calendar className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
            <span>{fmtDateTr(selectedDate)}</span>
            <input
              type="date"
              aria-label="Tarih seç"
              value={selectedDate}
              onChange={(e) => e.target.value && onDateChange(e.target.value)}
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
            />
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={handleCopyYesterday}
            disabled={copying}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-200 text-xs font-semibold transition-colors"
          >
            {copying ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Copy className="w-3.5 h-3.5 text-cyan-400" />
            )}
            Dünü Kopyala
          </button>

          <button
            onClick={onOpenCravingRescue}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/35 text-amber-200 text-xs font-semibold transition-colors"
          >
            <Zap className="w-3.5 h-3.5 text-amber-400" />
            Acil Açlık / Kriz
          </button>

          <button
            onClick={onGoToWhatIf}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-200 text-xs font-semibold transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
            Bunu Yesem?
          </button>
        </div>
      </div>

      {loading && !day ? (
        <div className="card-athletic rounded-2xl p-12 flex flex-col items-center gap-3 text-zinc-400">
          <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
          <span className="text-sm">Günlük özet yükleniyor...</span>
        </div>
      ) : day ? (
        <>
          {/* Calorie & Macro Rings */}
          <MacroRings
            targets={day.targets}
            eaten={day.totals_eaten}
            planned={day.totals_planned}
            remaining={day.remaining}
            remainingAll={day.remaining_all}
          />

          {/* Quick Daily Metrics Grid: Water, Steps, Sleep, Salt */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {/* Water Card */}
            <div className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-cyan-300 flex items-center gap-1.5">
                  <Droplets className="w-4 h-4" /> Su Takibi
                </span>
                <span className="text-[11px] font-semibold text-zinc-400 tabular-nums">
                  %{waterPct}
                </span>
              </div>
              <div>
                <p className="text-xl font-extrabold tabular-nums text-zinc-100">
                  {fmtNum(waterMl)}{' '}
                  <span className="text-xs font-normal text-zinc-500">/ {fmtNum(waterTarget)} ml</span>
                </p>
                <div className="h-1.5 rounded-full bg-zinc-800 mt-2 overflow-hidden">
                  <div
                    className="h-full bg-cyan-400 rounded-full transition-all duration-300"
                    style={{ width: `${waterPct}%` }}
                  />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                <button
                  onClick={() => updateMetric((cur) => ({ water_ml: Math.max(0, (cur.water_ml || 0) - 250) }))}
                  className="py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-xs font-semibold text-zinc-400 active:opacity-75"
                >
                  -250
                </button>
                <button
                  onClick={() => updateMetric((cur) => ({ water_ml: (cur.water_ml || 0) + 250 }))}
                  className="py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-xs font-bold text-cyan-300 active:opacity-75"
                >
                  +250 ml
                </button>
                <button
                  onClick={() => updateMetric((cur) => ({ water_ml: (cur.water_ml || 0) + 500 }))}
                  className="py-1.5 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-500/40 text-xs font-bold text-cyan-200 active:opacity-75"
                >
                  +500 ml
                </button>
              </div>
            </div>

            {/* Steps Card */}
            <div className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                  <Footprints className="w-4 h-4" /> Adım (NEAT)
                </span>
                <span className="text-[11px] font-semibold text-zinc-400 tabular-nums">
                  %{stepPct}
                </span>
              </div>
              <div>
                <div className="flex items-baseline gap-1.5">
                  <NumericInput
                    min={0}
                    max={100000}
                    fallbackOnBlur={0}
                    value={stepsInput === '' ? null : Number(stepsInput)}
                    onValueChange={(v) => setStepsInput(v === null ? '' : String(v))}
                    onBlur={(e) => {
                      const rawStr = e.currentTarget.value.trim().replace(',', '.');
                      const parsed = rawStr === '' ? 0 : Number(rawStr);
                      const clamped = Number.isFinite(parsed)
                        ? Math.round(Math.min(100000, Math.max(0, parsed)))
                        : 0;
                      setStepsInput(String(clamped));
                      if (clamped !== steps) updateMetric({ steps: clamped });
                    }}
                    placeholder="0"
                    className="w-24 bg-transparent text-xl font-extrabold tabular-nums text-zinc-100 focus:outline-none border-b border-zinc-800 focus:border-emerald-500"
                  />
                  <span className="text-xs text-zinc-500 tabular-nums">/ {fmtNum(stepTarget)}</span>
                </div>
                <div className="h-1.5 rounded-full bg-zinc-800 mt-2 overflow-hidden">
                  <div
                    className="h-full bg-emerald-400 rounded-full transition-all duration-300"
                    style={{ width: `${stepPct}%` }}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                <button
                  onClick={() =>
                    updateMetric((cur) => ({ steps: Math.min(100000, (cur.steps || 0) + 1000) }))
                  }
                  className="py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-xs font-bold text-emerald-300 active:opacity-75"
                >
                  +1.000 adım
                </button>
                <button
                  onClick={() =>
                    updateMetric((cur) => ({ steps: Math.min(100000, (cur.steps || 0) + 2500) }))
                  }
                  className="py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-xs font-semibold text-zinc-200 active:opacity-75"
                >
                  +2.500 adım
                </button>
              </div>
            </div>

            {/* Sleep Card */}
            <div className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-violet-300 flex items-center gap-1.5">
                  <Moon className="w-4 h-4" /> Uyku & Kalite
                </span>
                <span className="text-[11px] text-zinc-400">
                  {day.metrics?.sleep_quality ? `${day.metrics.sleep_quality}/5` : 'Girilmedi'}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <NumericInput
                  allowDecimal
                  min={0}
                  max={24}
                  placeholder="7.5"
                  value={sleepInput === '' ? null : Number(sleepInput)}
                  onValueChange={(v) => setSleepInput(v === null ? '' : String(v))}
                  onBlur={(e) => {
                    const rawStr = e.currentTarget.value.trim().replace(',', '.');
                    if (rawStr === '') {
                      setSleepInput('');
                      if (day.metrics?.sleep_hours != null) updateMetric({ sleep_hours: null });
                      return;
                    }
                    const parsed = Number(rawStr);
                    if (!Number.isFinite(parsed)) {
                      const prev = day.metrics?.sleep_hours ?? null;
                      setSleepInput(prev != null ? String(prev) : '');
                      return;
                    }
                    const clamped = Math.round(Math.min(24, Math.max(0, parsed)) * 10) / 10;
                    setSleepInput(String(clamped));
                    if (clamped !== day.metrics?.sleep_hours) {
                      updateMetric({ sleep_hours: clamped });
                    }
                  }}
                  className="w-20 rounded-lg bg-zinc-900 border border-zinc-800 px-2.5 py-1.5 text-base font-bold text-zinc-100 tabular-nums focus:outline-none focus:border-violet-400"
                />
                <span className="text-xs text-zinc-400">saat uyku</span>
              </div>
              <div className="grid grid-cols-5 gap-1">
                {[1, 2, 3, 4, 5].map((q) => (
                  <button
                    key={q}
                    onClick={() => updateMetric({ sleep_quality: q })}
                    className={`py-1.5 rounded-lg text-xs font-bold border transition-colors ${
                      day.metrics?.sleep_quality === q
                        ? 'bg-violet-500 text-zinc-950 border-violet-400'
                        : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-100'
                    }`}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {/* Salt / Sodium Level Card */}
            <div className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-amber-300">Tuz / Ödem Seviyesi</span>
                <span className="text-[11px] text-zinc-500">Su tutumu için</span>
              </div>
              <p className="text-xs text-zinc-400 leading-snug">
                Yüksek sodyum ertesi sabah tartıda geçici +0.4–1.0 kg su tutumu yapabilir.
              </p>
              <div className="grid grid-cols-3 gap-1.5">
                {(
                  [
                    { key: 'low', label: 'Az', active: 'bg-cyan-500 text-zinc-950 border-cyan-400' },
                    { key: 'normal', label: 'Normal', active: 'bg-emerald-500 text-zinc-950 border-emerald-400' },
                    { key: 'high', label: 'Yüksek', active: 'bg-amber-400 text-zinc-950 border-amber-300' },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.key}
                    onClick={() => updateMetric({ salt_level: opt.key })}
                    className={`py-1.5 rounded-lg text-xs font-bold border transition-colors ${
                      (day.metrics?.salt_level || 'normal') === opt.key
                        ? opt.active
                        : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Meals Timeline */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-zinc-400">
                Günün Öğünleri & Planı
              </h2>
              <button
                onClick={() => onGoToNutrition()}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 text-xs font-bold transition-colors"
              >
                <Plus className="w-3.5 h-3.5" />
                Besin Ekle
              </button>
            </div>

            {day.entries.length === 0 ? (
              <div className="card-athletic rounded-2xl p-8 text-center space-y-3">
                <p className="text-sm font-semibold text-zinc-200">
                  Bu gün için henüz planlanmış veya yenmiş öğün yok.
                </p>
                <p className="text-xs text-zinc-400 max-w-md mx-auto">
                  380+ Türk market besininden bugünü planla, tek tıkla dünkü planı kopyala ya da
                  hazır öğün şablonlarını uygula.
                </p>
                <div className="flex items-center justify-center gap-2 pt-1 flex-wrap">
                  <button
                    onClick={() => onGoToNutrition('kahvalti')}
                    className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 text-xs font-bold"
                  >
                    + Besin Kataloğundan Ekle
                  </button>
                  <button
                    onClick={handleCopyYesterday}
                    className="px-4 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-200 text-xs font-semibold"
                  >
                    Dünü Kopyala
                  </button>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
                {MEAL_ORDER.map((mealType) => {
                  const entries = groupedMeals[mealType];
                  if (entries.length === 0) return null;
                  const mealKcal = entries.reduce((s, e) => s + (e.calories || 0), 0);
                  const mealPro = entries.reduce((s, e) => s + (e.protein_g || 0), 0);
                  const mealCarb = entries.reduce((s, e) => s + (e.carbs_g || 0), 0);
                  const mealFat = entries.reduce((s, e) => s + (e.fat_g || 0), 0);
                  const plannedCount = entries.filter((e) => e.status === 'planned').length;

                  return (
                    <div key={mealType} className="card-athletic rounded-2xl p-4 space-y-3">
                      <div className="flex items-center justify-between gap-2 pb-2 border-b border-zinc-800/80">
                        <div className="flex items-center gap-2">
                          <span className="text-base">{MEAL_ICONS[mealType]}</span>
                          <div>
                            <h3 className="text-sm font-bold text-zinc-100">
                              {MEAL_LABELS[mealType]}
                            </h3>
                            <p className="text-[11px] text-zinc-400 tabular-nums">
                              {fmtNum(Math.round(mealKcal))} kcal • P {fmtNum(mealPro, 0)}g • K{' '}
                              {fmtNum(mealCarb, 0)}g • Y {fmtNum(mealFat, 0)}g
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5">
                          {plannedCount > 0 && (
                            <button
                              onClick={() => handleMarkAllMealEaten(entries)}
                              className="px-2.5 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-300 text-[11px] font-bold"
                            >
                              Tümünü Yedim ✓
                            </button>
                          )}
                          <button
                            onClick={() => onGoToNutrition(mealType)}
                            className="p-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-300"
                            title="Bu öğüne besin ekle"
                          >
                            <Plus className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      <div className="space-y-2">
                        {entries.map((entry) => {
                          const isEaten = entry.status === 'eaten';
                          const isEditing = editingEntryId === entry.id;
                          return (
                            <div
                              key={entry.id}
                              className={`rounded-xl p-3 border transition-all ${
                                isEaten
                                  ? 'bg-emerald-500/8 border-emerald-500/25'
                                  : 'bg-zinc-900/80 border-zinc-800/90'
                              }`}
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="flex items-start gap-2.5 min-w-0 flex-1">
                                  <button
                                    onClick={() => handleToggleEaten(entry)}
                                    className={`mt-0.5 shrink-0 px-2 py-1 rounded-lg text-[11px] font-bold border transition-all active:opacity-75 flex items-center gap-1 ${
                                      isEaten
                                        ? 'bg-emerald-500 text-zinc-950 border-emerald-400'
                                        : 'bg-zinc-950 text-zinc-300 border-zinc-700 hover:border-emerald-500/60 hover:text-emerald-300'
                                    }`}
                                    title={isEaten ? 'Planlıya çevir' : 'Yedim olarak işaretle'}
                                  >
                                    {isEaten ? (
                                      <>
                                        <CheckCircle2 className="w-3 h-3" /> Yedim
                                      </>
                                    ) : (
                                      <>
                                        <Check className="w-3 h-3" /> Yedim ✓
                                      </>
                                    )}
                                  </button>

                                  <div className="min-w-0 flex-1">
                                    <p className="text-sm font-semibold text-zinc-100 truncate">
                                      {entry.food_name}
                                    </p>
                                    <div className="flex items-center gap-2 flex-wrap mt-0.5 text-[11px] text-zinc-400">
                                      {isEditing ? (
                                        <span className="inline-flex items-center gap-1">
                                          <NumericInput
                                            allowDecimal
                                            min={0.1}
                                            max={10000}
                                            value={editGramsStr === '' ? null : Number(editGramsStr)}
                                            onValueChange={(v) =>
                                              setEditGramsStr(v === null ? '' : String(v))
                                            }
                                            className="w-16 rounded bg-zinc-950 border border-emerald-500 px-1.5 py-0.5 text-xs text-zinc-100 tabular-nums"
                                          />
                                          <button
                                            onClick={() => handleSaveGrams(entry)}
                                            className="px-1.5 py-0.5 rounded bg-emerald-500 text-zinc-950 font-bold"
                                          >
                                            Kaydet
                                          </button>
                                          <button
                                            onClick={() => setEditingEntryId(null)}
                                            className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300"
                                          >
                                            İptal
                                          </button>
                                        </span>
                                      ) : (
                                        <button
                                          onClick={() => {
                                            setEditingEntryId(entry.id);
                                            setEditGramsStr(String(entry.grams));
                                          }}
                                          className="underline decoration-dotted underline-offset-2 hover:text-emerald-300 tabular-nums"
                                          title="Gramajı düzenle"
                                        >
                                          {fmtNum(entry.grams, entry.grams < 5 ? 1 : 0)}g (
                                          {entry.state === 'cooked' ? 'pişmiş' : 'çiğ'})
                                        </button>
                                      )}
                                      {entry.notes && (
                                        <span className="text-cyan-300/80">• {entry.notes}</span>
                                      )}
                                      {entry.logged_at && <span>• {entry.logged_at}</span>}
                                      <span className="tabular-nums text-zinc-500">
                                        P {fmtNum(entry.protein_g, 1)} • K {fmtNum(entry.carbs_g, 1)} • Y{' '}
                                        {fmtNum(entry.fat_g, 1)}
                                      </span>
                                    </div>
                                  </div>
                                </div>

                                <div className="flex items-center gap-1.5 shrink-0">
                                  <span className="text-xs font-extrabold tabular-nums text-zinc-100">
                                    {fmtNum(Math.round(entry.calories))} kcal
                                  </span>
                                  <button
                                    onClick={() => handleDeleteEntry(entry)}
                                    className="p-1 text-zinc-500 hover:text-rose-400 transition-colors"
                                    aria-label="Sil"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};
