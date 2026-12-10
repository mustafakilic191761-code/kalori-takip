import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  BookOpen,
  Bot,
  Calendar,
  Check,
  Clock,
  Dumbbell,
  Flame,
  Loader2,
  Pencil,
  Plus,
  Search,
  Sparkles,
  Trash2,
  TrendingDown,
  TrendingUp,
  Trophy,
  X,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type {
  CardioLogInput,
  ChatSource,
  Exercise,
  ExerciseHistoryResponse,
  WorkoutAnalyzeResponse,
  WorkoutDetail,
  WorkoutSetInput,
  WorkoutSummary,
} from '../types/api';
import { ApiError, api, getCurrentTimeStr, getTodayStr } from '../lib/api';
import {
  fmtDateTr,
  fmtNum,
  fmtShortDate,
  fmtSigned,
  getModelBadgeMeta,
  normalizeTr,
} from '../lib/format';
import { MarkdownText } from '../components/MarkdownText';
import { useModalBehavior } from '../lib/useModal';
import { NumericInput } from '../components/NumericInput';

interface WorkoutPageProps {
  selectedDate: string;
  onQuotaRefresh: () => void;
  onContinueInChat: (prompt: string, workoutId?: number) => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

interface DraftExerciseBlock {
  exercise: Exercise;
  sets: Array<{
    weight_kg: string;
    reps: string;
    rpe: string;
    is_warmup: boolean;
    notes: string;
  }>;
}

const TITLE_PRESETS = ['Push A', 'Pull A', 'Legs A', 'Push B', 'Pull B', 'Upper', 'Lower', 'Full Body', 'Kardiyo'];
const CARDIO_TYPES = [
  'Eğimli Yürüyüş (Incline)',
  'Koşu Bandı',
  'Kondisyon Bisikleti',
  'Eliptik',
  'StairMaster',
  'Açık Hava Yürüyüş',
];
const FALLBACK_MUSCLE_GROUPS = [
  'Göğüs',
  'Sırt',
  'Omuz',
  'Bacak',
  'Biceps',
  'Triceps',
  'Karın & Core',
  'Diğer',
];

function formatRagSource(s: string | ChatSource): string {
  if (typeof s === 'string') return s;
  return s.title || s.name || s.source || 'Bilimsel Kaynak';
}

export const WorkoutPage: React.FC<WorkoutPageProps> = ({
  selectedDate,
  onQuotaRefresh,
  onContinueInChat,
  onToast,
}) => {
  const [view, setView] = useState<'history' | 'new' | 'progress'>('history');

  // Lists
  const [workouts, setWorkouts] = useState<WorkoutSummary[]>([]);
  const [exercises, setExercises] = useState<Exercise[]>([]);
  const [loadingList, setLoadingList] = useState(true);

  // Selected Workout Detail
  const [selectedWorkoutId, setSelectedWorkoutId] = useState<number | null>(null);
  const activeWorkoutIdRef = useRef<number | null>(null);
  const [detail, setDetail] = useState<WorkoutDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [aiAnalysis, setAiAnalysis] = useState<WorkoutAnalyzeResponse | null>(null);
  const [analyzeQuotaMsg, setAnalyzeQuotaMsg] = useState<string | null>(null);

  // Exercise Progress View
  const [progressExerciseId, setProgressExerciseId] = useState<number | null>(null);
  const [exerciseHistory, setExerciseHistory] = useState<ExerciseHistoryResponse | null>(null);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // New / Edit Workout Builder Form
  const [editingWorkoutId, setEditingWorkoutId] = useState<number | null>(null);
  const [wDate, setWDate] = useState(selectedDate || getTodayStr());
  const [startTime, setStartTime] = useState(getCurrentTimeStr());
  const [title, setTitle] = useState('Push A');
  const [durationMin, setDurationMin] = useState(65);
  const [energyScore, setEnergyScore] = useState(4);
  const [sleepHours, setSleepHours] = useState<string>('7.5');
  const [notes, setNotes] = useState('');
  const [blocks, setBlocks] = useState<DraftExerciseBlock[]>([]);
  const [cardioRows, setCardioRows] = useState<CardioLogInput[]>([]);
  const [savingWorkout, setSavingWorkout] = useState(false);

  // Exercise picker modal
  const [exPickerOpen, setExPickerOpen] = useState(false);
  const [exQuery, setExQuery] = useState('');
  const [exMuscle, setExMuscle] = useState('');
  const [newExName, setNewExName] = useState('');
  const [newExMuscle, setNewExMuscle] = useState('Göğüs');
  const [newExEquipment, setNewExEquipment] = useState('Barbell');
  const [creatingEx, setCreatingEx] = useState(false);

  useModalBehavior(exPickerOpen, () => setExPickerOpen(false));

  // No selectedWorkoutId/progressExerciseId in deps → clicking items NEVER reloads the whole list!
  const loadBaseData = useCallback(async () => {
    setLoadingList(true);
    try {
      const [wList, exList] = await Promise.all([api.getWorkouts(60), api.getExercises()]);
      setWorkouts(wList);
      setExercises(exList);
      setSelectedWorkoutId((prev) => prev ?? (wList[0]?.id ?? null));
      setProgressExerciseId((prev) => prev ?? (exList[0]?.id ?? null));
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Antrenman verileri yüklenemedi.');
    } finally {
      setLoadingList(false);
    }
  }, [onToast]);

  useEffect(() => {
    loadBaseData();
  }, [loadBaseData]);

  useEffect(() => {
    activeWorkoutIdRef.current = selectedWorkoutId;
    if (!selectedWorkoutId) {
      setDetail(null);
      setAiAnalysis(null);
      return;
    }
    let active = true;
    setLoadingDetail(true);
    setAiAnalysis(null);
    setAnalyzeQuotaMsg(null);
    setAnalyzing(false);
    api
      .getWorkout(selectedWorkoutId)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch((err) => {
        if (active) onToast('error', err instanceof Error ? err.message : 'Antrenman detayı alınamadı.');
      })
      .finally(() => {
        if (active) setLoadingDetail(false);
      });
    return () => {
      active = false;
    };
  }, [selectedWorkoutId, onToast]);

  useEffect(() => {
    if (view !== 'progress' || !progressExerciseId) return;
    let active = true;
    setLoadingHistory(true);
    api
      .getExerciseHistory(progressExerciseId, 90)
      .then((res) => {
        if (active) setExerciseHistory(res);
      })
      .catch(() => {
        if (active) setExerciseHistory(null);
      })
      .finally(() => {
        if (active) setLoadingHistory(false);
      });
    return () => {
      active = false;
    };
  }, [view, progressExerciseId]);

  // Dynamic muscle groups from backend exercises (guarantees "Karın & Core" exact match!)
  const muscleGroups = useMemo(() => {
    const set = new Set<string>();
    exercises.forEach((ex) => {
      if (ex.muscle_group) set.add(ex.muscle_group);
    });
    if (set.size === 0) {
      FALLBACK_MUSCLE_GROUPS.forEach((g) => set.add(g));
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'tr'));
  }, [exercises]);

  const filteredExercises = useMemo(() => {
    const qNorm = normalizeTr(exQuery.trim());
    const mNorm = normalizeTr(exMuscle);
    return exercises.filter((ex) => {
      const matchQ =
        !qNorm ||
        normalizeTr(ex.name).includes(qNorm) ||
        normalizeTr(ex.muscle_group || '').includes(qNorm) ||
        normalizeTr(ex.equipment || '').includes(qNorm);
      const matchM = !mNorm || normalizeTr(ex.muscle_group || '') === mNorm;
      return matchQ && matchM;
    });
  }, [exercises, exQuery, exMuscle]);

  const addExerciseBlock = (ex: Exercise) => {
    setBlocks((prev) => [
      ...prev,
      {
        exercise: ex,
        sets: [
          { weight_kg: '40', reps: '10', rpe: '8', is_warmup: false, notes: '' },
          { weight_kg: '40', reps: '10', rpe: '8.5', is_warmup: false, notes: '' },
          { weight_kg: '40', reps: '8', rpe: '9', is_warmup: false, notes: '' },
        ],
      },
    ]);
    setExPickerOpen(false);
  };

  const handleCreateCustomExercise = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newExName.trim()) return;
    setCreatingEx(true);
    try {
      const created = await api.createExercise({
        name: newExName.trim(),
        muscle_group: newExMuscle,
        equipment: newExEquipment.trim() || 'Serbest Ağırlık',
      });
      setExercises((prev) => [created, ...prev]);
      addExerciseBlock(created);
      setNewExName('');
      onToast('success', `"${created.name}" egzersiz listesine eklendi.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Egzersiz oluşturulamadı.');
    } finally {
      setCreatingEx(false);
    }
  };

  const updateSet = (
    blockIdx: number,
    setIdx: number,
    patch: Partial<DraftExerciseBlock['sets'][number]>
  ) => {
    setBlocks((prev) =>
      prev.map((b, bi) =>
        bi !== blockIdx
          ? b
          : {
              ...b,
              sets: b.sets.map((s, si) => (si !== setIdx ? s : { ...s, ...patch })),
            }
      )
    );
  };

  const addSetToBlock = (blockIdx: number) => {
    setBlocks((prev) =>
      prev.map((b, bi) => {
        if (bi !== blockIdx) return b;
        const last = b.sets[b.sets.length - 1] || {
          weight_kg: '40',
          reps: '10',
          rpe: '8',
          is_warmup: false,
          notes: '',
        };
        return { ...b, sets: [...b.sets, { ...last, is_warmup: false }] };
      })
    );
  };

  const removeSetFromBlock = (blockIdx: number, setIdx: number) => {
    setBlocks((prev) =>
      prev
        .map((b, bi) =>
          bi !== blockIdx ? b : { ...b, sets: b.sets.filter((_, si) => si !== setIdx) }
        )
        .filter((b) => b.sets.length > 0)
    );
  };

  const addCardioRow = () => {
    setCardioRows((prev) => [
      ...prev,
      {
        cardio_type: 'Eğimli Yürüyüş (Incline)',
        duration_min: 30,
        fasted: false,
        distance_km: 2.5,
        kcal_est: 240,
        notes: '',
      },
    ]);
  };

  const resetWorkoutForm = () => {
    setEditingWorkoutId(null);
    setWDate(selectedDate || getTodayStr());
    setStartTime(getCurrentTimeStr());
    setTitle('Push A');
    setDurationMin(65);
    setEnergyScore(4);
    setSleepHours('7.5');
    setNotes('');
    setBlocks([]);
    setCardioRows([]);
  };

  const startEditWorkout = (d: WorkoutDetail) => {
    setWDate(d.date || selectedDate || getTodayStr());
    setStartTime(d.start_time || getCurrentTimeStr());
    setTitle(d.title || 'Antrenman');
    setDurationMin(d.duration_min || 60);
    setEnergyScore(d.energy_score || 4);
    setSleepHours(d.sleep_hours !== null && d.sleep_hours !== undefined ? String(d.sleep_hours) : '');
    setNotes(d.notes || '');

    // Group existing sets by exercise_id while preserving order
    const grouped = new Map<number, DraftExerciseBlock>();
    for (const s of d.sets || []) {
      const exObj: Exercise =
        exercises.find((ex) => ex.id === s.exercise_id) || {
          id: s.exercise_id,
          name: s.exercise_name || 'Hareket',
          muscle_group: 'Diğer',
          equipment: '',
        };
      const draftSet = {
        weight_kg: String(s.weight_kg ?? 0),
        reps: String(s.reps ?? 1),
        rpe: s.rpe !== null && s.rpe !== undefined ? String(s.rpe) : '',
        is_warmup: Boolean(s.is_warmup),
        notes: s.notes || '',
      };
      const existing = grouped.get(s.exercise_id);
      if (existing) {
        existing.sets.push(draftSet);
      } else {
        grouped.set(s.exercise_id, { exercise: exObj, sets: [draftSet] });
      }
    }
    setBlocks(Array.from(grouped.values()));

    setCardioRows(
      (d.cardio || []).map((c) => ({
        cardio_type: c.cardio_type || 'Eğimli Yürüyüş (Incline)',
        duration_min: c.duration_min || 20,
        fasted: Boolean(c.fasted),
        distance_km: c.distance_km ?? null,
        kcal_est: c.kcal_est ?? null,
        notes: c.notes || '',
      }))
    );

    setEditingWorkoutId(d.id);
    setView('new');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleSaveWorkout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (blocks.length === 0 && cardioRows.length === 0) {
      onToast('error', 'En az 1 egzersiz seti veya kardiyo eklemelisin.');
      return;
    }

    const flatSets: WorkoutSetInput[] = [];
    blocks.forEach((b) => {
      b.sets.forEach((s, idx) => {
        const wNum = parseFloat(s.weight_kg.replace(',', '.'));
        const rNum = parseInt(s.reps, 10);
        const rpeNum = s.rpe.trim() ? parseFloat(s.rpe.replace(',', '.')) : null;
        flatSets.push({
          exercise_id: b.exercise.id,
          exercise_name: b.exercise.name,
          set_number: idx + 1,
          weight_kg: Number.isFinite(wNum) && wNum >= 0 ? wNum : 0,
          reps: Number.isFinite(rNum) && rNum >= 1 ? rNum : 1,
          rpe: rpeNum !== null && Number.isFinite(rpeNum) ? Math.min(10, Math.max(1, rpeNum)) : null,
          is_warmup: s.is_warmup,
          notes: s.notes.trim(),
        });
      });
    });

    const payload = {
      date: wDate,
      start_time: startTime,
      title: title.trim() || 'Antrenman',
      duration_min: Math.max(5, Number(durationMin) || 60),
      energy_score: energyScore,
      sleep_hours: sleepHours ? Number(sleepHours) : null,
      notes: notes.trim(),
      sets: flatSets,
      cardio: cardioRows.map((c) => ({ ...c, notes: (c.notes || '').trim() })),
    };

    setSavingWorkout(true);
    try {
      if (editingWorkoutId !== null) {
        const updated = await api.updateWorkout(editingWorkoutId, payload);
        setDetail(updated);
        setSelectedWorkoutId(updated.id);
        setEditingWorkoutId(null);
        setBlocks([]);
        setCardioRows([]);
        setNotes('');
        const wList = await api.getWorkouts(60);
        setWorkouts(wList);
        onToast('success', 'İdman güncellendi!');
        setView('history');
      } else {
        const created = await api.createWorkout(payload);
        onToast('success', `"${created.title}" antrenmanı kaydedildi!`);
        setBlocks([]);
        setCardioRows([]);
        setNotes('');
        const wList = await api.getWorkouts(60);
        setWorkouts(wList);
        setSelectedWorkoutId(created.id);
        setView('history');
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Antrenman kaydedilemedi.');
    } finally {
      setSavingWorkout(false);
    }
  };

  const handleDeleteWorkout = async (id: number) => {
    try {
      await api.deleteWorkout(id);
      onToast('info', 'Antrenman silindi.');
      const next = workouts.filter((w) => w.id !== id);
      setWorkouts(next);
      setSelectedWorkoutId(next[0]?.id ?? null);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Antrenman silinemedi.');
    }
  };

  // Active workout_id guard prevents stale report overwriting when switching workouts mid-analysis!
  const handleAnalyzeWorkout = async () => {
    if (!detail) return;
    const targetId = detail.id;
    setAnalyzing(true);
    setAnalyzeQuotaMsg(null);
    try {
      const res = await api.analyzeWorkout(targetId);
      if (activeWorkoutIdRef.current !== targetId) return;
      setAiAnalysis(res);
      onQuotaRefresh();
    } catch (err) {
      if (activeWorkoutIdRef.current !== targetId) return;
      if (err instanceof ApiError && err.status === 429) {
        const msg =
          err.detail ||
          'Günlük AI analiz limitine ulaştın. Yarın kotan otomatik yenilenecek — antrenman ve set takibin sınırsız devam eder.';
        setAnalyzeQuotaMsg(msg);
        onQuotaRefresh();
        onToast('info', msg);
      } else {
        onToast('error', err instanceof Error ? err.message : 'AI fizyolojik analiz başarısız.');
      }
    } finally {
      if (activeWorkoutIdRef.current === targetId) {
        setAnalyzing(false);
      }
    }
  };

  const openExerciseGraph = (exId: number) => {
    setProgressExerciseId(exId);
    setView('progress');
  };

  const detailGroupedSets = useMemo(() => {
    if (!detail?.sets) return [];
    const map = new Map<number, { exercise_id: number; name: string; sets: typeof detail.sets }>();
    for (const s of detail.sets) {
      const existing = map.get(s.exercise_id);
      const exName =
        s.exercise_name ||
        exercises.find((e) => e.id === s.exercise_id)?.name ||
        `Hareket #${s.exercise_id}`;
      if (existing) existing.sets.push(s);
      else map.set(s.exercise_id, { exercise_id: s.exercise_id, name: exName, sets: [s] });
    }
    return Array.from(map.values());
  }, [detail, exercises]);

  const renderDeltaBadge = (
    label: string,
    diffObj?: { weight_diff_kg?: number; volume_diff_pct?: number; summary?: string } | null
  ) => {
    if (!diffObj) return null;
    const wDiff = diffObj.weight_diff_kg;
    const vPct = diffObj.volume_diff_pct;
    const positive = (wDiff ?? 0) > 0 || ((wDiff ?? 0) === 0 && (vPct ?? 0) > 0);
    const negative = (wDiff ?? 0) < 0 || ((wDiff ?? 0) === 0 && (vPct ?? 0) < 0);
    return (
      <span
        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-[11px] font-bold tabular-nums border ${
          positive
            ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
            : negative
            ? 'bg-rose-500/15 border-rose-500/35 text-rose-300'
            : 'bg-zinc-800 border-zinc-700 text-zinc-300'
        }`}
      >
        {positive ? (
          <TrendingUp className="w-3 h-3" />
        ) : negative ? (
          <TrendingDown className="w-3 h-3" />
        ) : null}
        <span>{label}:</span>
        {wDiff !== undefined && wDiff !== null && <span>{fmtSigned(wDiff, 1, ' kg')}</span>}
        {vPct !== undefined && vPct !== null && (
          <span className="opacity-85">({fmtSigned(vPct, 0, '%')})</span>
        )}
      </span>
    );
  };

  const analysisBadge = aiAnalysis?.model_used ? getModelBadgeMeta(aiAnalysis.model_used) : null;

  return (
    <div className="space-y-5">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
            <Dumbbell className="w-5 h-5 text-emerald-400" />
            Antrenman & Ağırlık Takibi
          </h1>
          <p className="text-xs text-zinc-400">
            Set-set progresif yükleme, 1-2 haftalık fark rozetleri, antrenman öncesi yakıt ve AI
            fizyoloji analizi
          </p>
        </div>

        <div className="inline-flex rounded-xl bg-zinc-900 border border-zinc-800 p-1 self-start">
          <button
            onClick={() => setView('history')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
              view === 'history'
                ? 'bg-emerald-500 text-zinc-950'
                : 'text-zinc-400 hover:text-zinc-100'
            }`}
          >
            Geçmiş ({workouts.length})
          </button>
          <button
            onClick={() => {
              if (editingWorkoutId !== null) {
                resetWorkoutForm();
              }
              setView('new');
            }}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors flex items-center gap-1 ${
              view === 'new' ? 'bg-emerald-500 text-zinc-950' : 'text-zinc-400 hover:text-zinc-100'
            }`}
          >
            <Plus className="w-3.5 h-3.5" />
            Yeni İdman
          </button>
          <button
            onClick={() => setView('progress')}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
              view === 'progress'
                ? 'bg-emerald-500 text-zinc-950'
                : 'text-zinc-400 hover:text-zinc-100'
            }`}
          >
            1RM Grafik
          </button>
        </div>
      </div>

      {/* VIEW 1: NEW / EDIT WORKOUT BUILDER */}
      {view === 'new' && (
        <form onSubmit={handleSaveWorkout} className="space-y-4">
          {editingWorkoutId !== null && (
            <div className="rounded-2xl bg-cyan-500/12 border border-cyan-500/40 px-4 py-3 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="px-2.5 py-0.5 rounded-full bg-cyan-400 text-zinc-950 text-[11px] font-extrabold inline-flex items-center gap-1">
                  <Pencil className="w-3 h-3" />
                  İdmanı Düzenle &amp; Hareket Ekle
                </span>
                <span className="text-xs text-cyan-100">
                  Mevcut setlerini güncelleyebilir, yeni hareket, set veya kardiyo ekleyebilirsin.
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  resetWorkoutForm();
                  setView('history');
                }}
                className="px-3 py-1.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-zinc-200 text-xs font-bold shrink-0"
              >
                İptal
              </button>
            </div>
          )}

          <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap gap-1.5">
              {TITLE_PRESETS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setTitle(p)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors ${
                    title === p
                      ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300'
                      : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div className="col-span-2">
                <label className="text-xs text-zinc-400 block mb-1">Antrenman Başlığı</label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Tarih</label>
                <input
                  type="date"
                  value={wDate}
                  onChange={(e) => setWDate(e.target.value)}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <div>
                <label className="text-xs text-amber-300 font-semibold block mb-1">
                  Başlangıç Saati
                </label>
                <input
                  type="time"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  className="w-full rounded-xl bg-zinc-950 border border-amber-500/40 px-3 py-2 text-sm font-bold text-zinc-100"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Süre (dk)</label>
                <NumericInput
                  min={5}
                  max={240}
                  value={durationMin}
                  onValueChange={(v) => setDurationMin(v ?? 60)}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Enerji Puanı (1-5)</label>
                <div className="grid grid-cols-5 gap-1.5">
                  {[1, 2, 3, 4, 5].map((e) => (
                    <button
                      key={e}
                      type="button"
                      onClick={() => setEnergyScore(e)}
                      className={`py-2 rounded-xl text-xs font-extrabold border transition-colors ${
                        energyScore === e
                          ? 'bg-emerald-500 text-zinc-950 border-emerald-400'
                          : 'bg-zinc-950 border-zinc-800 text-zinc-400'
                      }`}
                    >
                      {e}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="text-xs text-zinc-400 block mb-1">Önceki Gece Uyku (saat)</label>
                <NumericInput
                  allowDecimal
                  min={0}
                  max={24}
                  placeholder="7.5"
                  value={sleepHours === '' ? null : Number(sleepHours)}
                  onValueChange={(v) => setSleepHours(v === null ? '' : String(v))}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>

              <div>
                <label className="text-xs text-zinc-400 block mb-1">Not (Opsiyonel)</label>
                <input
                  type="text"
                  placeholder="Örn: Sağ omuz biraz gergindi, pump harikaydı"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
            </div>
            <p className="text-[11px] text-amber-300/80">
              💡 Başlangıç saatini doğru girersen sistem o gün idman saatinden önce yediğin tüm
              karbonhidrat/protein/tuzu otomatik eşleştirir.
            </p>
          </div>

          {/* Exercise Blocks */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-zinc-400">
                Ağırlık Hareketleri & Setler
              </h2>
              <button
                type="button"
                onClick={() => setExPickerOpen(true)}
                className="px-3.5 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-300 text-xs font-bold flex items-center gap-1.5"
              >
                <Plus className="w-4 h-4" />
                Egzersiz Ekle ({exercises.length || 67}+)
              </button>
            </div>

            {blocks.length === 0 ? (
              <div className="card-athletic rounded-2xl p-6 text-center space-y-2">
                <p className="text-sm text-zinc-300 font-semibold">Henüz hareket eklenmedi.</p>
                <button
                  type="button"
                  onClick={() => setExPickerOpen(true)}
                  className="px-4 py-2 rounded-xl bg-emerald-500 text-zinc-950 text-xs font-bold"
                >
                  + İlk Hareketi Seç
                </button>
              </div>
            ) : (
              blocks.map((block, bIdx) => (
                <div
                  key={`${block.exercise.id}-${bIdx}`}
                  className="card-athletic rounded-2xl p-4 space-y-3"
                >
                  <div className="flex items-center justify-between gap-2 pb-2 border-b border-zinc-800/80">
                    <div>
                      <h3 className="text-sm font-extrabold text-zinc-50">{block.exercise.name}</h3>
                      <p className="text-[11px] text-zinc-400">
                        {block.exercise.muscle_group} • {block.exercise.equipment}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setBlocks((prev) => prev.filter((_, i) => i !== bIdx))}
                      className="p-1.5 rounded-lg text-zinc-500 hover:text-rose-400"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="space-y-2">
                    {block.sets.map((s, sIdx) => {
                      const currentW = parseFloat(s.weight_kg.replace(',', '.')) || 0;
                      return (
                        <div
                          key={sIdx}
                          className={`rounded-xl p-2.5 border space-y-2 ${
                            s.is_warmup
                              ? 'bg-amber-500/8 border-amber-500/25'
                              : 'bg-zinc-950/70 border-zinc-800/80'
                          }`}
                        >
                          <div className="grid grid-cols-12 gap-2 items-center">
                            <div className="col-span-2 sm:col-span-1 flex items-center gap-1">
                              <span className="text-xs font-extrabold text-zinc-400 tabular-nums">
                                #{sIdx + 1}
                              </span>
                            </div>

                            <div className="col-span-5 sm:col-span-3">
                              <label className="text-[10px] text-zinc-500 block">Ağırlık (kg)</label>
                              <NumericInput
                                allowDecimal
                                min={0}
                                max={1000}
                                value={s.weight_kg === '' ? null : Number(s.weight_kg)}
                                onValueChange={(v) =>
                                  updateSet(bIdx, sIdx, { weight_kg: v === null ? '' : String(v) })
                                }
                                placeholder="40"
                                className="w-full rounded-lg bg-zinc-900 border border-zinc-700 px-2.5 py-1.5 text-sm font-extrabold text-emerald-300 tabular-nums"
                              />
                            </div>

                            <div className="col-span-3 sm:col-span-2">
                              <label className="text-[10px] text-zinc-500 block">Tekrar</label>
                              <NumericInput
                                min={1}
                                max={100}
                                value={s.reps === '' ? null : Number(s.reps)}
                                onValueChange={(v) =>
                                  updateSet(bIdx, sIdx, { reps: v === null ? '' : String(v) })
                                }
                                placeholder="10"
                                className="w-full rounded-lg bg-zinc-900 border border-zinc-700 px-2.5 py-1.5 text-sm font-extrabold text-zinc-100 tabular-nums"
                              />
                            </div>

                            <div className="col-span-2 sm:col-span-2">
                              <label className="text-[10px] text-zinc-500 block">RPE</label>
                              <NumericInput
                                allowDecimal
                                min={5}
                                max={10}
                                placeholder="8.5"
                                value={s.rpe === '' ? null : Number(s.rpe)}
                                onValueChange={(v) =>
                                  updateSet(bIdx, sIdx, { rpe: v === null ? '' : String(v) })
                                }
                                className="w-full rounded-lg bg-zinc-900 border border-zinc-800 px-2 py-1.5 text-xs text-zinc-200 tabular-nums"
                              />
                            </div>

                            <div className="col-span-12 sm:col-span-4 flex items-center justify-between sm:justify-end gap-1.5 pt-1 sm:pt-4">
                              <button
                                type="button"
                                onClick={() => updateSet(bIdx, sIdx, { is_warmup: !s.is_warmup })}
                                className={`px-2 py-1 rounded-lg text-[11px] font-bold border ${
                                  s.is_warmup
                                    ? 'bg-amber-400 text-zinc-950 border-amber-300'
                                    : 'bg-zinc-900 border-zinc-800 text-zinc-400'
                                }`}
                              >
                                Isınma
                              </button>
                              <input
                                type="text"
                                placeholder="Set notu"
                                value={s.notes}
                                onChange={(e) => updateSet(bIdx, sIdx, { notes: e.target.value })}
                                className="flex-1 sm:w-24 rounded-lg bg-zinc-900 border border-zinc-800 px-2 py-1 text-xs text-zinc-200"
                              />
                              <button
                                type="button"
                                onClick={() => removeSetFromBlock(bIdx, sIdx)}
                                className="p-1 text-zinc-500 hover:text-rose-400"
                              >
                                <X className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>

                          {/* Micro-plate steppers (0.5 / 1.25 / 2.5 kg) */}
                          <div className="flex items-center gap-1 flex-wrap pl-1">
                            <span className="text-[10px] text-zinc-500 mr-1">Hızlı kg:</span>
                            {[-2.5, -1.25, +0.5, +1.25, +2.5].map((delta) => (
                              <button
                                key={delta}
                                type="button"
                                onClick={() =>
                                  updateSet(bIdx, sIdx, {
                                    weight_kg: String(
                                      Math.max(0, Math.round((currentW + delta) * 100) / 100)
                                    ),
                                  })
                                }
                                className="px-2 py-0.5 rounded bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-[10px] font-bold tabular-nums text-zinc-300"
                              >
                                {delta > 0 ? `+${delta}` : delta}
                              </button>
                            ))}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <button
                    type="button"
                    onClick={() => addSetToBlock(bIdx)}
                    className="w-full py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-dashed border-zinc-700 text-xs font-bold text-zinc-300"
                  >
                    + Set Ekle
                  </button>
                </div>
              ))
            )}
          </div>

          {/* Cardio Section */}
          <div className="card-athletic rounded-2xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-cyan-300 flex items-center gap-1.5">
                <Activity className="w-4 h-4" /> Kardiyo Kaydı (Opsiyonel)
              </h2>
              <button
                type="button"
                onClick={addCardioRow}
                className="px-3 py-1.5 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" /> Kardiyo Ekle
              </button>
            </div>

            {cardioRows.map((c, idx) => (
              <div
                key={idx}
                className="rounded-xl bg-zinc-950/80 border border-zinc-800 p-3 space-y-2.5"
              >
                <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
                  <select
                    value={c.cardio_type}
                    onChange={(e) =>
                      setCardioRows((prev) =>
                        prev.map((row, i) =>
                          i === idx ? { ...row, cardio_type: e.target.value } : row
                        )
                      )
                    }
                    className="sm:col-span-2 rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
                  >
                    {CARDIO_TYPES.map((ct) => (
                      <option key={ct} value={ct}>
                        {ct}
                      </option>
                    ))}
                  </select>
                  <div className="flex items-center gap-1.5">
                    <NumericInput
                      min={1}
                      fallbackOnBlur={20}
                      value={c.duration_min}
                      onValueChange={(v) =>
                        setCardioRows((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, duration_min: v ?? 0 } : row
                          )
                        )
                      }
                      className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100 tabular-nums"
                      placeholder="Süre"
                    />
                    <span className="text-[11px] text-zinc-500">dk</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <NumericInput
                      allowDecimal
                      min={0}
                      value={c.distance_km ?? ''}
                      onValueChange={(v) =>
                        setCardioRows((prev) =>
                          prev.map((row, i) =>
                            i === idx
                              ? {
                                  ...row,
                                  distance_km: v,
                                }
                              : row
                          )
                        )
                      }
                      className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100 tabular-nums"
                      placeholder="Mesafe"
                    />
                    <span className="text-[11px] text-zinc-500">km</span>
                  </div>
                </div>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <label className="inline-flex items-center gap-2 text-xs font-semibold text-amber-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={c.fasted}
                      onChange={(e) =>
                        setCardioRows((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, fasted: e.target.checked } : row
                          )
                        )
                      }
                      className="w-4 h-4 accent-amber-400 rounded"
                    />
                    Sabah aç karnına (Fasted Cardio)
                  </label>
                  <div className="flex items-center gap-2">
                    <NumericInput
                      min={0}
                      placeholder="Tahmini kcal"
                      value={c.kcal_est ?? ''}
                      onValueChange={(v) =>
                        setCardioRows((prev) =>
                          prev.map((row, i) =>
                            i === idx
                              ? {
                                  ...row,
                                  kcal_est: v,
                                }
                              : row
                          )
                        )
                      }
                      className="w-24 rounded-lg bg-zinc-900 border border-zinc-800 px-2 py-1 text-xs text-zinc-200 tabular-nums"
                    />
                    <button
                      type="button"
                      onClick={() => setCardioRows((prev) => prev.filter((_, i) => i !== idx))}
                      className="p-1 text-zinc-500 hover:text-rose-400"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <button
            type="submit"
            disabled={savingWorkout}
            className="w-full py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2"
          >
            {savingWorkout ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Check className="w-4 h-4" />
            )}
            {savingWorkout
              ? editingWorkoutId !== null
                ? 'Güncelleniyor...'
                : 'Kaydediliyor...'
              : editingWorkoutId !== null
              ? 'Değişiklikleri Kaydet'
              : 'Antrenmanı Kaydet & Karşılaştır'}
          </button>
        </form>
      )}

      {/* VIEW 2: HISTORY & DETAIL + PRE-WORKOUT + AI PHYSIOLOGY */}
      {view === 'history' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Workout List */}
          <div className="lg:col-span-4 space-y-2.5">
            {loadingList ? (
              <div className="card-athletic rounded-2xl p-8 flex justify-center text-zinc-400">
                <Loader2 className="w-5 h-5 animate-spin text-emerald-400" />
              </div>
            ) : workouts.length === 0 ? (
              <div className="card-athletic rounded-2xl p-6 text-center space-y-3">
                <p className="text-sm font-semibold text-zinc-200">Henüz kayıtlı antrenman yok.</p>
                <p className="text-xs text-zinc-400">
                  İlk antrenmanını kaydettiğinde 1-2 haftalık güç farkı ve antrenman öncesi yakıt
                  analizi otomatik çalışacak.
                </p>
                <button
                  onClick={() => setView('new')}
                  className="px-4 py-2 rounded-xl bg-emerald-500 text-zinc-950 text-xs font-bold"
                >
                  + İlk Antrenmanı Kaydet
                </button>
              </div>
            ) : (
              workouts.map((w) => {
                const active = selectedWorkoutId === w.id;
                return (
                  <button
                    key={w.id}
                    onClick={() => setSelectedWorkoutId(w.id)}
                    className={`w-full text-left rounded-2xl p-3.5 border transition-all ${
                      active
                        ? 'bg-emerald-500/12 border-emerald-500/45 shadow-lg shadow-emerald-950/20'
                        : 'card-athletic hover:border-zinc-700'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-zinc-100">{w.title}</h3>
                        <p className="text-[11px] text-zinc-400 mt-0.5 flex items-center gap-2">
                          <span className="flex items-center gap-1">
                            <Calendar className="w-3 h-3" /> {fmtDateTr(w.date)}
                          </span>
                          {w.start_time && (
                            <span className="flex items-center gap-0.5">
                              <Clock className="w-3 h-3" /> {w.start_time}
                            </span>
                          )}
                        </p>
                      </div>
                      {w.energy_score && (
                        <span className="px-2 py-0.5 rounded-lg bg-zinc-900 border border-zinc-800 text-[11px] font-bold text-amber-300">
                          ⚡ {w.energy_score}/5
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 mt-2 text-[11px] text-zinc-400 tabular-nums">
                      <span>{w.duration_min} dk</span>
                      {w.total_sets !== undefined && <span>• {w.total_sets} set</span>}
                      {w.total_volume !== undefined && w.total_volume > 0 && (
                        <span>• {fmtNum(Math.round(w.total_volume))} kg hacim</span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Selected Workout Detail */}
          <div className="lg:col-span-8 space-y-4">
            {loadingDetail ? (
              <div className="card-athletic rounded-2xl p-12 flex justify-center text-zinc-400">
                <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
              </div>
            ) : detail ? (
              <>
                <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-extrabold text-zinc-50">{detail.title}</h2>
                      <p className="text-xs text-zinc-400 mt-0.5">
                        {fmtDateTr(detail.date)}
                        {detail.start_time ? ` • Saat ${detail.start_time}` : ''} •{' '}
                        {detail.duration_min} dk
                        {detail.sleep_hours ? ` • Uyku ${detail.sleep_hours}s` : ''}
                      </p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => startEditWorkout(detail)}
                        className="px-3 py-2 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-cyan-300 text-xs font-bold inline-flex items-center gap-1.5 transition-colors"
                        title="Bu idmanı düzenle veya yeni hareket/set ekle"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                        Düzenle / Hareket Ekle
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteWorkout(detail.id)}
                        className="p-2 rounded-xl bg-zinc-900 border border-zinc-800 text-zinc-400 hover:text-rose-400"
                        title="Antrenmanı Sil"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {detail.notes && (
                    <p className="text-xs text-zinc-300 bg-zinc-900/90 border border-zinc-800 rounded-xl p-3">
                      📝 {detail.notes}
                    </p>
                  )}

                  {/* Pre-Workout Fuel Summary */}
                  {detail.pre_workout_nutrition && (
                    <div className="rounded-2xl bg-gradient-to-r from-amber-500/12 via-zinc-900 to-cyan-500/10 border border-amber-500/30 p-3.5 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-amber-300 flex items-center gap-1.5">
                          <Flame className="w-4 h-4" />
                          Antrenman Öncesi Yenilenler (Pre-Workout Yakıt)
                        </span>
                        <span className="text-xs font-extrabold text-zinc-100 tabular-nums">
                          {fmtNum(Math.round(detail.pre_workout_nutrition.calories))} kcal
                        </span>
                      </div>
                      <div className="flex items-center gap-4 text-xs tabular-nums flex-wrap">
                        <span className="text-cyan-300 font-bold">
                          Protein: {fmtNum(detail.pre_workout_nutrition.protein_g, 1)}g
                        </span>
                        <span className="text-amber-300 font-bold">
                          Karb: {fmtNum(detail.pre_workout_nutrition.carbs_g, 1)}g
                        </span>
                        <span className="text-rose-300 font-bold">
                          Yağ: {fmtNum(detail.pre_workout_nutrition.fat_g, 1)}g
                        </span>
                        {detail.pre_workout_nutrition.sodium_mg !== undefined && (
                          <span className="text-zinc-300">
                            Tuz: {fmtNum(Math.round(detail.pre_workout_nutrition.sodium_mg))}mg
                          </span>
                        )}
                      </div>
                    </div>
                  )}

                  {/* AI Physiological Analysis CTA */}
                  <div className="space-y-3">
                    <button
                      onClick={handleAnalyzeWorkout}
                      disabled={analyzing}
                      className="w-full py-3 rounded-xl bg-gradient-to-r from-emerald-500/20 to-cyan-500/20 hover:from-emerald-500/30 hover:to-cyan-500/30 border border-emerald-500/40 text-emerald-200 font-bold text-xs sm:text-sm flex items-center justify-center gap-2 transition-all"
                    >
                      {analyzing ? (
                        <>
                          <Loader2 className="w-4 h-4 animate-spin" />
                          Antrenman Öncesi Yakıt, Uyku & 2 Haftalık Trend Analiz Ediliyor...
                        </>
                      ) : (
                        <>
                          <Sparkles className="w-4 h-4 text-emerald-400" />
                          Bu Antrenmanı AI ile Fizyolojik Analiz Et
                        </>
                      )}
                    </button>

                    {analyzeQuotaMsg && (
                      <div className="rounded-xl bg-amber-500/12 border border-amber-500/35 px-3.5 py-2.5 text-xs text-amber-200">
                        ⚠️ {analyzeQuotaMsg}
                      </div>
                    )}

                    {aiAnalysis && (
                      <div className="rounded-2xl bg-zinc-950/90 border border-emerald-500/35 p-4 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                              <Bot className="w-4 h-4" /> AI Fizyoloji Raporu
                            </span>
                            {analysisBadge && (
                              <span
                                className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                                  analysisBadge.tone === 'ollama'
                                    ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                                    : analysisBadge.tone === 'cloud'
                                    ? 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300'
                                    : 'bg-amber-500/15 border-amber-500/35 text-amber-300'
                                }`}
                              >
                                <span
                                  className={`w-1.5 h-1.5 rounded-full ${
                                    analysisBadge.tone === 'ollama'
                                      ? 'bg-emerald-400'
                                      : analysisBadge.tone === 'cloud'
                                      ? 'bg-cyan-400'
                                      : 'bg-amber-400'
                                  }`}
                                />
                                {analysisBadge.label}
                              </span>
                            )}
                          </div>
                          <button
                            onClick={() =>
                              onContinueInChat(
                                `${fmtDateTr(detail.date)} tarihli "${detail.title}" antrenmanımı ve ağırlık performansımı daha detaylı konuşalım.`,
                                detail.id
                              )
                            }
                            className="text-[11px] font-bold text-cyan-300 hover:underline"
                          >
                            Sohbette Devam Et →
                          </button>
                        </div>

                        {aiAnalysis.fallback_reason && (
                          <div className="rounded-lg bg-amber-500/10 border border-amber-500/30 px-2.5 py-1.5 text-[11px] text-amber-200">
                            ⚠️ Canlı LLM yerine çevrimdışı analiz kullanıldı: {aiAnalysis.fallback_reason}
                          </div>
                        )}

                        <MarkdownText text={aiAnalysis.analysis || aiAnalysis.content || ''} />

                        {aiAnalysis.rag_sources && aiAnalysis.rag_sources.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-1 border-t border-zinc-800/70">
                            {aiAnalysis.rag_sources.map((src, i) => (
                              <span
                                key={i}
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/12 border border-emerald-500/25 text-[10px] font-semibold text-emerald-300"
                              >
                                <BookOpen className="w-2.5 h-2.5" /> RAG: {formatRagSource(src)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                {/* Exercise Sets & 1w/2w Comparisons */}
                <div className="space-y-3">
                  {detailGroupedSets.map((group) => {
                    const comp = detail.comparisons?.find((c) => c.exercise_id === group.exercise_id);
                    return (
                      <div
                        key={group.exercise_id}
                        className="card-athletic rounded-2xl p-4 space-y-3"
                      >
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div>
                            <h3 className="text-sm font-extrabold text-zinc-100">{group.name}</h3>
                            <div className="flex items-center gap-1.5 flex-wrap mt-1">
                              {renderDeltaBadge('1 Hafta Önce', comp?.vs_1w_ago)}
                              {renderDeltaBadge('2 Hafta Önce', comp?.vs_2w_ago)}
                            </div>
                          </div>
                          <button
                            onClick={() => openExerciseGraph(group.exercise_id)}
                            className="self-start sm:self-center px-2.5 py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-[11px] font-bold text-cyan-300"
                          >
                            📈 1RM Grafiği
                          </button>
                        </div>

                        <div className="overflow-x-auto">
                          <table className="w-full text-xs text-left">
                            <thead>
                              <tr className="text-zinc-500 border-b border-zinc-800/80">
                                <th className="py-1.5 pr-2">Set</th>
                                <th className="py-1.5 px-2">Ağırlık</th>
                                <th className="py-1.5 px-2">Tekrar</th>
                                <th className="py-1.5 px-2">RPE</th>
                                <th className="py-1.5 pl-2">Not</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-zinc-800/50 tabular-nums">
                              {group.sets.map((s, idx) => (
                                <tr
                                  key={idx}
                                  className={s.is_warmup ? 'text-amber-300/80' : 'text-zinc-200'}
                                >
                                  <td className="py-2 pr-2 font-bold">
                                    {s.is_warmup ? 'Isınma' : `#${s.set_number}`}
                                  </td>
                                  <td className="py-2 px-2 font-extrabold text-emerald-300">
                                    {fmtNum(s.weight_kg, 1)} kg
                                  </td>
                                  <td className="py-2 px-2 font-bold">{s.reps}</td>
                                  <td className="py-2 px-2 text-zinc-400">{s.rpe ?? '—'}</td>
                                  <td className="py-2 pl-2 text-zinc-400">{s.notes || '—'}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    );
                  })}

                  {(detail.cardio || []).length > 0 && (
                    <div className="card-athletic rounded-2xl p-4 space-y-2">
                      <h3 className="text-sm font-bold text-cyan-300 flex items-center gap-1.5">
                        <Activity className="w-4 h-4" /> Kardiyo Kayıtları
                      </h3>
                      {detail.cardio.map((c, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between gap-2 rounded-xl bg-zinc-900/90 border border-zinc-800 p-3 text-xs"
                        >
                          <div>
                            <span className="font-bold text-zinc-100">{c.cardio_type}</span>
                            {c.fasted && (
                              <span className="ml-2 px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 text-[10px] font-bold">
                                Aç Karnına
                              </span>
                            )}
                          </div>
                          <div className="tabular-nums text-zinc-300 font-semibold">
                            {c.duration_min} dk
                            {c.distance_km ? ` • ${fmtNum(c.distance_km, 1)} km` : ''}
                            {c.kcal_est ? ` • ~${c.kcal_est} kcal` : ''}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            ) : (
              <div className="card-athletic rounded-2xl p-8 text-center text-zinc-400 text-sm">
                Soldan bir antrenman seç veya yeni antrenman kaydet.
              </div>
            )}
          </div>
        </div>
      )}

      {/* VIEW 3: EXERCISE PROGRESS & 1RM CHART */}
      {view === 'progress' && (
        <div className="space-y-4">
          <div className="card-athletic rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center gap-3">
            <label className="text-xs font-bold text-zinc-400 shrink-0">Hareket Seç:</label>
            <select
              value={progressExerciseId ?? ''}
              onChange={(e) => setProgressExerciseId(Number(e.target.value))}
              className="flex-1 rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm font-semibold text-zinc-100"
            >
              {exercises.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name} ({ex.muscle_group})
                </option>
              ))}
            </select>
          </div>

          {loadingHistory ? (
            <div className="card-athletic rounded-2xl p-12 flex justify-center text-zinc-400">
              <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
            </div>
          ) : exerciseHistory && exerciseHistory.history.length > 0 ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="card-athletic rounded-2xl p-4">
                  <p className="text-[11px] text-zinc-400 flex items-center gap-1">
                    <Trophy className="w-3.5 h-3.5 text-amber-400" /> Maks Ağırlık PR
                  </p>
                  <p className="text-2xl font-extrabold text-amber-300 tabular-nums mt-1">
                    {fmtNum(exerciseHistory.pr_weight_kg, 1)} kg
                  </p>
                </div>
                <div className="card-athletic rounded-2xl p-4">
                  <p className="text-[11px] text-zinc-400 flex items-center gap-1">
                    <Sparkles className="w-3.5 h-3.5 text-emerald-400" /> Tahmini 1RM PR
                  </p>
                  <p className="text-2xl font-extrabold text-emerald-400 tabular-nums mt-1">
                    {fmtNum(exerciseHistory.pr_est_1rm, 1)} kg
                  </p>
                </div>
                <div className="card-athletic rounded-2xl p-4">
                  <p className="text-[11px] text-zinc-400">Kayıtlı Seans</p>
                  <p className="text-2xl font-extrabold text-zinc-100 tabular-nums mt-1">
                    {exerciseHistory.history.length}
                  </p>
                </div>
                <div className="card-athletic rounded-2xl p-4">
                  <p className="text-[11px] text-zinc-400">Son Top Set</p>
                  <p className="text-2xl font-extrabold text-cyan-300 tabular-nums mt-1">
                    {fmtNum(
                      exerciseHistory.history[exerciseHistory.history.length - 1]?.top_weight_kg,
                      1
                    )}{' '}
                    kg
                  </p>
                </div>
              </div>

              <div className="card-athletic rounded-2xl p-4 sm:p-5">
                <h3 className="text-sm font-bold text-zinc-100 mb-4">
                  {exerciseHistory.exercise.name} — Maks Ağırlık & Tahmini 1RM Trendi
                </h3>
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={exerciseHistory.history.map((h) => ({
                        ...h,
                        label: fmtShortDate(h.date),
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                      <XAxis dataKey="label" stroke="#71717a" fontSize={11} />
                      <YAxis stroke="#71717a" fontSize={11} domain={['auto', 'auto']} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#121216',
                          borderColor: '#27272a',
                          borderRadius: '12px',
                          fontSize: '12px',
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="best_est_1rm"
                        name="Tahmini 1RM (kg)"
                        stroke="#10b981"
                        strokeWidth={3}
                        dot={{ r: 4, fill: '#10b981' }}
                      />
                      <Line
                        type="monotone"
                        dataKey="top_weight_kg"
                        name="Maks Ağırlık (kg)"
                        stroke="#06b6d4"
                        strokeWidth={2}
                        strokeDasharray="4 4"
                        dot={{ r: 3, fill: '#06b6d4' }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card-athletic rounded-2xl p-4 space-y-2">
                <h4 className="text-xs font-bold uppercase text-zinc-400">Seans Geçmişi</h4>
                {exerciseHistory.history
                  .slice()
                  .reverse()
                  .map((h, i) => (
                    <div
                      key={i}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 rounded-xl bg-zinc-900/80 border border-zinc-800/80 p-3 text-xs"
                    >
                      <div>
                        <span className="font-bold text-zinc-100">{fmtDateTr(h.date)}</span>
                        <span className="text-zinc-400 ml-2">{h.sets_text}</span>
                      </div>
                      <div className="flex items-center gap-3 tabular-nums">
                        <span className="text-cyan-300 font-bold">
                          Maks {fmtNum(h.top_weight_kg, 1)}kg
                        </span>
                        <span className="text-emerald-300 font-bold">
                          1RM {fmtNum(h.best_est_1rm, 1)}kg
                        </span>
                        <span className="text-zinc-400">Hacim {fmtNum(Math.round(h.total_volume))}</span>
                      </div>
                    </div>
                  ))}
              </div>
            </>
          ) : (
            <div className="card-athletic rounded-2xl p-8 text-center text-zinc-400 text-sm">
              Bu hareket için henüz geçmiş set verisi bulunmuyor. Antrenman kaydettikçe burada 1RM
              ve ağırlık trendin oluşacak.
            </div>
          )}
        </div>
      )}

      {/* Exercise Picker Modal */}
      {exPickerOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
          <div
            className="absolute inset-0 bg-black/75 backdrop-blur-sm"
            onClick={() => setExPickerOpen(false)}
          />
          <div className="relative w-full sm:max-w-xl bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] flex flex-col gap-3 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-zinc-50">Egzersiz Seç veya Oluştur</h3>
              <button
                onClick={() => setExPickerOpen(false)}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex gap-2">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={exQuery}
                  onChange={(e) => setExQuery(e.target.value)}
                  placeholder="Bench Press, Squat, Lat Pulldown, gogus, sirt, karin..."
                  className="w-full pl-9 pr-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
                />
              </div>
              <select
                value={exMuscle}
                onChange={(e) => setExMuscle(e.target.value)}
                className="rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-200"
              >
                <option value="">Tüm Kaslar</option>
                {muscleGroups.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            <div className="overflow-y-auto space-y-1.5 max-h-60 pr-1">
              {filteredExercises.length === 0 ? (
                <p className="text-xs text-zinc-400 text-center py-6">
                  Eşleşen hareket bulunamadı. Aşağıdan kendi hareketini ekleyebilirsin.
                </p>
              ) : (
                filteredExercises.map((ex) => (
                  <button
                    key={ex.id}
                    type="button"
                    onClick={() => addExerciseBlock(ex)}
                    className="w-full flex items-center justify-between p-3 rounded-xl bg-zinc-900/90 hover:bg-emerald-500/15 border border-zinc-800 hover:border-emerald-500/40 text-left transition-colors"
                  >
                    <div>
                      <p className="text-sm font-bold text-zinc-100">{ex.name}</p>
                      <p className="text-[11px] text-zinc-400">
                        {ex.muscle_group} • {ex.equipment}
                      </p>
                    </div>
                    <Plus className="w-4 h-4 text-emerald-400 shrink-0" />
                  </button>
                ))
              )}
            </div>

            {/* Inline Create Custom Exercise (with Equipment field!) */}
            <form
              onSubmit={handleCreateCustomExercise}
              className="pt-3 border-t border-zinc-800 space-y-2"
            >
              <p className="text-xs font-bold text-zinc-400">Listede Yoksa Özel Hareket Oluştur</p>
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-2">
                <input
                  type="text"
                  placeholder="Hareket adı"
                  value={newExName}
                  onChange={(e) => setNewExName(e.target.value)}
                  className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
                />
                <select
                  value={newExMuscle}
                  onChange={(e) => setNewExMuscle(e.target.value)}
                  className="rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100"
                >
                  {muscleGroups.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  placeholder="Ekipman (Dumbbell/Makine)"
                  value={newExEquipment}
                  onChange={(e) => setNewExEquipment(e.target.value)}
                  className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
                />
                <button
                  type="submit"
                  disabled={creatingEx || !newExName.trim()}
                  className="rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs py-2"
                >
                  {creatingEx ? 'Ekleniyor...' : '+ Oluştur'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
