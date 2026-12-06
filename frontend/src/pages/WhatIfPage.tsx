import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Check,
  Droplets,
  Flame,
  Footprints,
  Loader2,
  Scale,
  Search,
  Sparkles,
} from 'lucide-react';
import type {
  Food,
  MealType,
  WhatIfSimulateResponse,
} from '../types/api';
import { api } from '../lib/api';
import {
  MEAL_LABELS,
  MEAL_ORDER,
  fmtDateTr,
  fmtNum,
  fmtSigned,
  getModelBadgeMeta,
} from '../lib/format';
import { MarkdownText } from '../components/MarkdownText';
import { NumericInput } from '../components/NumericInput';

interface WhatIfPageProps {
  selectedDate: string;
  onApplied: () => void;
  onContinueInChat: (prompt: string) => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

interface ExtraSnapshot {
  food_id: number | null;
  custom_name: string;
  grams: number;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  sodium_mg: number;
}

const QUICK_SCENARIOS = [
  { label: '2 Lahmacun', query: 'lahmacun', units: 2 },
  { label: 'Tavuk Döner', query: 'tavuk döner', units: 1 },
  { label: '3 Dilim Baklava', query: 'baklava', units: 3 },
  { label: '1 Simit', query: 'simit', units: 1 },
  { label: '2 Dilim Pizza', query: 'pizza', units: 2 },
];

export const WhatIfPage: React.FC<WhatIfPageProps> = ({
  selectedDate,
  onApplied,
  onContinueInChat,
  onToast,
}) => {
  const [mode, setMode] = useState<'catalog' | 'custom'>('catalog');

  // Catalog picker state
  const [searchQ, setSearchQ] = useState('');
  const [searchResults, setSearchResults] = useState<Food[]>([]);
  const [searching, setSearching] = useState(false);
  const [selectedFood, setSelectedFood] = useState<Food | null>(null);
  const [grams, setGrams] = useState<number>(260);
  const lastValidGramsRef = useRef<number>(260);
  const [unitCount, setUnitCount] = useState<number | null>(2);

  // Custom entry state
  const [customName, setCustomName] = useState('2 Adet Lahmacun');
  const [customCalories, setCustomCalories] = useState<number>(680);
  const [customProtein, setCustomProtein] = useState<number>(26);
  const [customCarbs, setCustomCarbs] = useState<number>(78);
  const [customFat, setCustomFat] = useState<number>(28);
  const [customSodium, setCustomSodium] = useState<number>(1650);

  const [mealType, setMealType] = useState<MealType>('ogle');
  const [includeAi, setIncludeAi] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [applying, setApplying] = useState(false);
  const [result, setResult] = useState<WhatIfSimulateResponse | null>(null);
  const [extraSnapshot, setExtraSnapshot] = useState<ExtraSnapshot | null>(null);
  const [editedAdjustments, setEditedAdjustments] = useState<Record<number, number>>({});
  const [enabledAdjustments, setEnabledAdjustments] = useState<Record<number, boolean>>({});

  useEffect(() => {
    if (mode !== 'catalog') return;
    let active = true;
    const t = setTimeout(() => {
      setSearching(true);
      api
        .getFoods({ q: searchQ.trim() || undefined })
        .then((list) => {
          if (active) setSearchResults(list.slice(0, 12));
        })
        .catch(() => {})
        .finally(() => {
          if (active) setSearching(false);
        });
    }, 200);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [searchQ, mode]);

  const handleSelectFood = (food: Food, defaultUnits = 1) => {
    setSelectedFood(food);
    if (food.unit_grams && food.unit_grams > 0) {
      const nextGrams = Math.max(1, Math.min(5000, Math.round(food.unit_grams * defaultUnits)));
      setUnitCount(defaultUnits);
      setGrams(nextGrams);
      lastValidGramsRef.current = nextGrams;
    } else {
      setUnitCount(null);
      setGrams(150);
      lastValidGramsRef.current = 150;
    }
  };

  const handleQuickScenario = async (sc: (typeof QUICK_SCENARIOS)[number]) => {
    setMode('catalog');
    setSearchQ(sc.query);
    try {
      const list = await api.getFoods({ q: sc.query });
      setSearchResults(list.slice(0, 12));
      if (list.length > 0) {
        const picked = list[0];
        handleSelectFood(picked, sc.units);
        await runSimulationWithFood(
          picked,
          picked.unit_grams ? Math.round(picked.unit_grams * sc.units) : 200,
          picked.unit_grams ? sc.units : null
        );
      } else {
        onToast('info', `"${sc.query}" katalogda bulunamadı, serbest girişle deneyebilirsin.`);
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Simülasyon başlatılamadı.');
    }
  };

  const initAdjustmentsFromResult = (res: WhatIfSimulateResponse, snap: ExtraSnapshot) => {
    setResult(res);
    setExtraSnapshot(snap);
    const edits: Record<number, number> = {};
    const enabled: Record<number, boolean> = {};
    (res.rebalance_suggestions || []).forEach((s) => {
      edits[s.entry_id] = s.suggested_grams;
      enabled[s.entry_id] = true;
    });
    setEditedAdjustments(edits);
    setEnabledAdjustments(enabled);
  };

  const runSimulationWithFood = async (food: Food, g: number, uCount: number | null) => {
    setSimulating(true);
    try {
      const res = await api.simulateWhatIf({
        date: selectedDate,
        food_id: food.id,
        grams: g,
        unit_count: uCount,
        include_ai_comment: includeAi,
      });
      initAdjustmentsFromResult(res, {
        food_id: food.id,
        custom_name: res.food_label || food.name,
        grams: g,
        calories: res.extra_macros.calories,
        protein_g: res.extra_macros.protein_g,
        carbs_g: res.extra_macros.carbs_g,
        fat_g: res.extra_macros.fat_g,
        sodium_mg: res.extra_macros.sodium_mg ?? 0,
      });
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Simülasyon başarısız oldu.');
    } finally {
      setSimulating(false);
    }
  };

  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (mode === 'catalog') {
      if (!selectedFood) {
        onToast('error', 'Lütfen katalogdan bir besin seç veya Serbest Giriş moduna geç.');
        return;
      }
      const safeGrams =
        Number.isFinite(grams) && grams >= 1
          ? Math.min(5000, grams)
          : Math.max(1, lastValidGramsRef.current || 100);
      if (safeGrams !== grams) {
        setGrams(safeGrams);
      }
      await runSimulationWithFood(selectedFood, safeGrams, unitCount);
      return;
    }

    setSimulating(true);
    try {
      const label = customName.trim() || 'Ekstra Öğün';
      const res = await api.simulateWhatIf({
        date: selectedDate,
        custom_name: label,
        grams: 100,
        custom_calories: customCalories,
        custom_protein_g: customProtein,
        custom_carbs_g: customCarbs,
        custom_fat_g: customFat,
        custom_sodium_mg: customSodium,
        include_ai_comment: includeAi,
      });
      initAdjustmentsFromResult(res, {
        food_id: null,
        custom_name: label,
        grams: 100,
        calories: res.extra_macros.calories,
        protein_g: res.extra_macros.protein_g,
        carbs_g: res.extra_macros.carbs_g,
        fat_g: res.extra_macros.fat_g,
        sodium_mg: res.extra_macros.sodium_mg ?? customSodium ?? 0,
      });
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Simülasyon başarısız oldu.');
    } finally {
      setSimulating(false);
    }
  };

  // Live dynamic recalculation of each row's saved macros & post-rebalance remaining when checkboxes or grams change!
  const liveRebalance = useMemo(() => {
    if (!result) return null;
    const rows = (result.rebalance_suggestions || []).map((s) => {
      const checked = enabledAdjustments[s.entry_id] ?? true;
      const newG = Math.max(0, editedAdjustments[s.entry_id] ?? s.suggested_grams);
      const baseCut = Math.max(0.0001, s.current_grams - s.suggested_grams);
      const actualCut = checked ? s.current_grams - newG : 0;
      const ratio = s.current_grams - s.suggested_grams > 0 ? actualCut / baseCut : 0;
      return {
        ...s,
        checked,
        newG,
        delta: newG - s.current_grams,
        liveSavedCalories: Math.round(s.saved_calories * ratio),
        liveSavedProtein: Math.round(s.saved_protein_g * ratio * 10) / 10,
        liveSavedCarbs: Math.round(s.saved_carbs_g * ratio * 10) / 10,
        liveSavedFat: Math.round(s.saved_fat_g * ratio * 10) / 10,
      };
    });

    const totalSavedCal = rows.reduce((acc, r) => acc + r.liveSavedCalories, 0);
    const totalSavedPro = rows.reduce((acc, r) => acc + r.liveSavedProtein, 0);
    const totalSavedCarb = rows.reduce((acc, r) => acc + r.liveSavedCarbs, 0);
    const totalSavedFat = rows.reduce((acc, r) => acc + r.liveSavedFat, 0);

    return {
      rows,
      postRemaining: {
        calories: (result.after_remaining?.calories ?? 0) + totalSavedCal,
        protein_g: (result.after_remaining?.protein_g ?? 0) + totalSavedPro,
        carbs_g: (result.after_remaining?.carbs_g ?? 0) + totalSavedCarb,
        fat_g: (result.after_remaining?.fat_g ?? 0) + totalSavedFat,
      },
    };
  }, [result, editedAdjustments, enabledAdjustments]);

  const handleApplyPlan = async () => {
    if (!result || !extraSnapshot) return;
    setApplying(true);
    try {
      const adjustments = (result.rebalance_suggestions || [])
        .filter((s) => enabledAdjustments[s.entry_id])
        .map((s) => ({
          entry_id: s.entry_id,
          new_grams: Math.max(0, editedAdjustments[s.entry_id] ?? s.suggested_grams),
        }));

      await api.applyWhatIf({
        date: selectedDate,
        extra_entry: {
          food_id: extraSnapshot.food_id,
          custom_name: extraSnapshot.custom_name,
          grams: extraSnapshot.grams,
          meal_type: mealType,
          calories: extraSnapshot.calories,
          protein_g: extraSnapshot.protein_g,
          carbs_g: extraSnapshot.carbs_g,
          fat_g: extraSnapshot.fat_g,
          sodium_mg: extraSnapshot.sodium_mg,
        },
        adjustments,
      });
      onToast(
        'success',
        `"${result.food_label}" eklendi ve ${adjustments.length} planlı öğün otomatik dengelendi!`
      );
      onApplied();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Plan güncellenemedi.');
    } finally {
      setApplying(false);
    }
  };

  const aiBadge = result?.model_used ? getModelBadgeMeta(result.model_used) : null;

  return (
    <div className="space-y-5">
      {/* Hero Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-amber-500/15 via-zinc-900 to-emerald-500/10 border border-amber-500/25 p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              DİNAMİK PLAN DENGELEYİCİ
            </div>
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-zinc-50">
              &ldquo;Bunu Yesem Ne Olur?&rdquo;
            </h1>
            <p className="text-xs sm:text-sm text-zinc-300 max-w-2xl leading-relaxed">
              Plansız bir öğün yemek zorunda kaldığında panik yok. Gerçek yağ vs su tutumu etkisini
              gör, kalan planlı öğünlerindeki (pirinç, tavuk vb.) gramajları tek tıkla yeniden
              dengele.{' '}
              <span className="text-emerald-300 font-semibold">({fmtDateTr(selectedDate)})</span>
            </p>
          </div>
        </div>

        {/* Quick Scenario Chips */}
        <div className="flex items-center gap-2 flex-wrap mt-4">
          <span className="text-[11px] font-semibold text-zinc-400">Hızlı Dene:</span>
          {QUICK_SCENARIOS.map((sc) => (
            <button
              key={sc.label}
              type="button"
              onClick={() => handleQuickScenario(sc)}
              className="px-3 py-1.5 rounded-xl bg-zinc-950/75 hover:bg-zinc-900 border border-zinc-800 hover:border-amber-500/40 text-xs font-semibold text-zinc-200 transition-all active:scale-95"
            >
              ⚡ {sc.label}
            </button>
          ))}
        </div>
      </div>

      {/* Input Card */}
      <form onSubmit={handleSimulate} className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="inline-flex rounded-xl bg-zinc-900 border border-zinc-800 p-1">
            <button
              type="button"
              onClick={() => setMode('catalog')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                mode === 'catalog'
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              Katalogdan Seç
            </button>
            <button
              type="button"
              onClick={() => setMode('custom')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                mode === 'custom'
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              Serbest Kalori / Makro
            </button>
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-zinc-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeAi}
              onChange={(e) => setIncludeAi(e.target.checked)}
              className="rounded border-zinc-700 accent-emerald-500 w-4 h-4"
            />
            AI Koç Yorumu Dahil Et
          </label>
        </div>

        {mode === 'catalog' ? (
          <div className="space-y-3">
            <div className="relative">
              <Search className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Ne yemek istiyorsun? (Lahmacun, Baklava, İskender, Döner, Çikolata...)"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-amber-400"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 max-h-52 overflow-y-auto pr-1">
              {searching && searchResults.length === 0 ? (
                <div className="col-span-full py-4 text-center text-xs text-zinc-400">
                  Aranıyor...
                </div>
              ) : (
                searchResults.map((f) => {
                  const isSelected = selectedFood?.id === f.id;
                  return (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => handleSelectFood(f, 1)}
                      className={`text-left p-2.5 rounded-xl border transition-all ${
                        isSelected
                          ? 'bg-amber-500/15 border-amber-400/60 text-zinc-50'
                          : 'bg-zinc-900/80 border-zinc-800/80 text-zinc-300 hover:border-zinc-700'
                      }`}
                    >
                      <p className="text-xs font-bold truncate">{f.name}</p>
                      <p className="text-[11px] text-zinc-400 tabular-nums mt-0.5">
                        {fmtNum(Math.round(f.calories_per_100g))} kcal/100g
                        {f.unit_name && f.unit_grams
                          ? ` • 1 ${f.unit_name}=${fmtNum(f.unit_grams)}g`
                          : ''}
                      </p>
                    </button>
                  );
                })
              )}
            </div>

            {selectedFood && (
              <div className="rounded-2xl bg-zinc-900/90 border border-amber-500/30 p-3.5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="text-xs text-amber-300 font-semibold">Seçilen Besin</p>
                    <p className="text-sm font-bold text-zinc-50">{selectedFood.name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <NumericInput
                      allowDecimal
                      min={1}
                      max={5000}
                      fallbackOnBlur={lastValidGramsRef.current || 100}
                      value={grams}
                      onValueChange={(v) => {
                        if (v === null || !Number.isFinite(v)) return;
                        const clamped = Math.min(5000, Math.max(0, v));
                        if (clamped >= 1) {
                          lastValidGramsRef.current = clamped;
                        }
                        setGrams(clamped);
                        setUnitCount(
                          selectedFood.unit_grams && clamped > 0
                            ? Math.round((clamped / selectedFood.unit_grams) * 100) / 100
                            : null
                        );
                      }}
                      onBlur={(e) => {
                        const rawStr = e.currentTarget.value.trim().replace(',', '.');
                        const parsed = Number(rawStr);
                        const fallback = Math.max(1, Math.min(5000, lastValidGramsRef.current || 100));
                        const safe =
                          rawStr === '' || !Number.isFinite(parsed) || parsed < 1
                            ? fallback
                            : Math.min(5000, parsed);
                        lastValidGramsRef.current = safe;
                        setGrams(safe);
                        setUnitCount(
                          selectedFood.unit_grams
                            ? Math.round((safe / selectedFood.unit_grams) * 100) / 100
                            : null
                        );
                      }}
                      className="w-24 rounded-xl bg-zinc-950 border border-zinc-700 px-3 py-1.5 text-sm font-bold text-zinc-100 tabular-nums text-right"
                    />
                    <span className="text-xs text-zinc-400">gram</span>
                  </div>
                </div>

                {selectedFood.unit_name && selectedFood.unit_grams && (
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {[1, 2, 3, 4].map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        onClick={() => {
                          const nextGrams = Math.max(
                            1,
                            Math.min(5000, Math.round((selectedFood.unit_grams || 0) * cnt))
                          );
                          setUnitCount(cnt);
                          setGrams(nextGrams);
                          lastValidGramsRef.current = nextGrams;
                        }}
                        className={`px-3 py-1 rounded-lg text-xs font-bold border transition-colors ${
                          unitCount === cnt
                            ? 'bg-amber-400 text-zinc-950 border-amber-300'
                            : 'bg-zinc-950 border-zinc-800 text-zinc-300'
                        }`}
                      >
                        {cnt} {selectedFood.unit_name} (
                        {Math.round((selectedFood.unit_grams || 0) * cnt)}g)
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-6 gap-3">
            <div className="col-span-2 sm:col-span-6">
              <label className="text-xs text-zinc-400 block mb-1">Yiyecek / Öğün Adı</label>
              <input
                type="text"
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                placeholder="Örn: 2 Adet Lahmacun + Ayran"
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2 text-sm text-zinc-100"
              />
            </div>
            <div>
              <label className="text-[11px] text-emerald-400 font-semibold block mb-1">
                Kalori (kcal)
              </label>
              <NumericInput
                min={0}
                value={customCalories}
                onValueChange={(v) => setCustomCalories(v ?? 0)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-cyan-400 font-semibold block mb-1">Protein (g)</label>
              <NumericInput
                allowDecimal
                min={0}
                value={customProtein}
                onValueChange={(v) => setCustomProtein(v ?? 0)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-amber-400 font-semibold block mb-1">Karb (g)</label>
              <NumericInput
                allowDecimal
                min={0}
                value={customCarbs}
                onValueChange={(v) => setCustomCarbs(v ?? 0)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-rose-400 font-semibold block mb-1">Yağ (g)</label>
              <NumericInput
                allowDecimal
                min={0}
                value={customFat}
                onValueChange={(v) => setCustomFat(v ?? 0)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
            <div className="col-span-2">
              <label className="text-[11px] text-zinc-400 block mb-1">Sodyum / Tuz (mg)</label>
              <NumericInput
                min={0}
                value={customSodium}
                onValueChange={(v) => setCustomSodium(v ?? 0)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={simulating}
          className="w-full py-3 rounded-xl bg-gradient-to-r from-amber-400 to-emerald-400 hover:from-amber-300 hover:to-emerald-300 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2 transition-all active:scale-[0.99]"
        >
          {simulating ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Fizyolojik Etki & Dengeleme Hesaplanıyor...
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              Simüle Et: Bunu Yesem Ne Olur?
            </>
          )}
        </button>
      </form>

      {/* Simulation Results */}
      {result && liveRebalance && (
        <div className="space-y-4">
          {/* 1. Extra Food & Before vs After Remaining */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-3.5">
            <div className="card-athletic rounded-2xl p-4 space-y-2 border-amber-500/30">
              <p className="text-[11px] font-bold uppercase text-amber-300 flex items-center gap-1.5">
                <Flame className="w-3.5 h-3.5" /> Ekstra Öğün Yükü
              </p>
              <h3 className="text-base font-extrabold text-zinc-50">{result.food_label}</h3>
              <p className="text-2xl font-extrabold text-amber-400 tabular-nums">
                +{fmtNum(Math.round(result.extra_macros.calories))} kcal
              </p>
              <div className="flex items-center gap-3 text-xs tabular-nums pt-1">
                <span className="text-cyan-300 font-semibold">
                  P {fmtNum(result.extra_macros.protein_g, 1)}g
                </span>
                <span className="text-amber-300 font-semibold">
                  K {fmtNum(result.extra_macros.carbs_g, 1)}g
                </span>
                <span className="text-rose-300 font-semibold">
                  Y {fmtNum(result.extra_macros.fat_g, 1)}g
                </span>
              </div>
            </div>

            <div className="lg:col-span-2 card-athletic rounded-2xl p-4">
              <p className="text-[11px] font-bold uppercase text-zinc-400 mb-3">
                Önce vs Sonra Kalan Günlük Bütçe
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                {[
                  {
                    label: 'Kalori',
                    before: result.before_remaining.calories,
                    after: result.after_remaining.calories,
                    unit: 'kcal',
                    color: 'text-emerald-300',
                  },
                  {
                    label: 'Protein',
                    before: result.before_remaining.protein_g,
                    after: result.after_remaining.protein_g,
                    unit: 'g',
                    color: 'text-cyan-300',
                  },
                  {
                    label: 'Karb',
                    before: result.before_remaining.carbs_g,
                    after: result.after_remaining.carbs_g,
                    unit: 'g',
                    color: 'text-amber-300',
                  },
                  {
                    label: 'Yağ',
                    before: result.before_remaining.fat_g,
                    after: result.after_remaining.fat_g,
                    unit: 'g',
                    color: 'text-rose-300',
                  },
                ].map((m) => (
                  <div key={m.label} className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3">
                    <p className="text-[11px] text-zinc-400 font-semibold">{m.label}</p>
                    <p className="text-xs text-zinc-500 tabular-nums mt-1">
                      Önce: {fmtNum(Math.round(m.before))} {m.unit}
                    </p>
                    <p
                      className={`text-base font-extrabold tabular-nums mt-0.5 ${
                        m.after < 0 ? 'text-rose-400' : m.color
                      }`}
                    >
                      {fmtNum(Math.round(m.after))} {m.unit}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* 2. Theoretical Fat vs Water Retention Scale Warning Card */}
          <div className="rounded-2xl bg-gradient-to-br from-cyan-500/12 via-zinc-900 to-rose-500/10 border border-cyan-500/30 p-4 sm:p-5 space-y-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0" />
              <h3 className="text-sm sm:text-base font-extrabold text-zinc-50">
                Teorik Yağ vs Su Tutumu (Tartı Uyarısı)
              </h3>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="rounded-xl bg-zinc-950/70 border border-zinc-800 p-3.5 flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center shrink-0">
                  <Scale className="w-5 h-5 text-rose-400" />
                </div>
                <div>
                  <p className="text-[11px] text-zinc-400 font-semibold">
                    Gerçek Teorik Yağ Karşılığı
                  </p>
                  <p className="text-xl font-extrabold text-rose-300 tabular-nums">
                    {fmtNum(result.theoretical_fat_g, 0)} gram
                  </p>
                  <p className="text-[11px] text-zinc-500">Kalıcı doku değişimi (dengelemezsen)</p>
                </div>
              </div>

              <div className="rounded-xl bg-zinc-950/70 border border-cyan-500/25 p-3.5 flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center shrink-0">
                  <Droplets className="w-5 h-5 text-cyan-400" />
                </div>
                <div>
                  <p className="text-[11px] text-zinc-400 font-semibold">
                    Beklenen Geçici Su Tutumu
                  </p>
                  <p className="text-xl font-extrabold text-cyan-300 tabular-nums">
                    {fmtSigned(result.predicted_water_retention_kg, 2, ' kg')}
                  </p>
                  <p className="text-[11px] text-zinc-500">
                    Glikojen + sodyum suyu (2-3 günde atılır)
                  </p>
                </div>
              </div>
            </div>

            {result.scale_warning && (
              <p className="text-xs sm:text-sm text-zinc-200 leading-relaxed bg-zinc-950/60 rounded-xl p-3 border border-zinc-800/80">
                {result.scale_warning}
              </p>
            )}
          </div>

          {/* 3. Dynamic Rebalance Table (Live-updating!) */}
          <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-extrabold text-emerald-300">
                  Bugünün Planını Yeniden Dengele
                </h3>
                <p className="text-xs text-zinc-400">
                  Kalan planlı öğünlerden önce karbonhidrat/yağ gramajı kısılarak protein hedefin
                  korunur. Kutucukları veya gramajları değiştirdiğinde aşağıdaki kalan özet anında
                  güncellenir.
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <label className="text-xs text-zinc-400">Eklenecek Öğün:</label>
                <select
                  value={mealType}
                  onChange={(e) => setMealType(e.target.value as MealType)}
                  className="rounded-xl bg-zinc-900 border border-zinc-800 px-2.5 py-1.5 text-xs text-zinc-100"
                >
                  {MEAL_ORDER.map((m) => (
                    <option key={m} value={m}>
                      {MEAL_LABELS[m]}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {liveRebalance.rows.length === 0 ? (
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-4 text-xs text-zinc-300">
                Bugün için henüz yenmemiş planlı bir öğün kalmamış veya aşım yok. İstersen sadece bu
                öğünü günlüğe ekleyebilir ya da aşağıdaki yarına aktarma / yürüyüş seçeneğini
                kullanabilirsin.
              </div>
            ) : (
              <div className="space-y-2">
                {liveRebalance.rows.map((s) => (
                  <div
                    key={s.entry_id}
                    className={`rounded-xl p-3.5 border transition-all ${
                      s.checked
                        ? 'bg-emerald-500/8 border-emerald-500/30'
                        : 'bg-zinc-900/50 border-zinc-800/60 opacity-60'
                    }`}
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                      <div className="flex items-start gap-2.5">
                        <input
                          type="checkbox"
                          checked={s.checked}
                          onChange={(e) =>
                            setEnabledAdjustments((prev) => ({
                              ...prev,
                              [s.entry_id]: e.target.checked,
                            }))
                          }
                          className="mt-1 w-4 h-4 accent-emerald-500 rounded"
                        />
                        <div>
                          <p className="text-sm font-bold text-zinc-100">
                            {s.food_name}{' '}
                            <span className="text-[11px] font-normal text-zinc-400">
                              ({MEAL_LABELS[s.meal_type as MealType] || s.meal_type})
                            </span>
                          </p>
                          <p className="text-xs text-zinc-400 mt-0.5">{s.reason}</p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2 shrink-0 pl-6 sm:pl-0">
                        <span className="text-xs text-zinc-400 tabular-nums line-through">
                          {fmtNum(s.current_grams)}g
                        </span>
                        <ArrowRight className="w-3.5 h-3.5 text-emerald-400" />
                        <NumericInput
                          allowDecimal
                          min={0}
                          max={s.current_grams}
                          fallbackOnBlur={s.suggested_grams}
                          value={s.newG}
                          disabled={!s.checked}
                          onValueChange={(v) => {
                            if (v === null || !Number.isFinite(v)) return;
                            const clamped = Math.min(s.current_grams, Math.max(0, v));
                            setEditedAdjustments((prev) => ({
                              ...prev,
                              [s.entry_id]: clamped,
                            }));
                          }}
                          onBlur={(e) => {
                            const rawStr = e.currentTarget.value.trim().replace(',', '.');
                            const parsed = Number(rawStr);
                            const safe =
                              rawStr === '' || !Number.isFinite(parsed)
                                ? s.suggested_grams
                                : Math.min(s.current_grams, Math.max(0, parsed));
                            setEditedAdjustments((prev) => ({
                              ...prev,
                              [s.entry_id]: safe,
                            }));
                          }}
                          className="w-20 rounded-lg bg-zinc-950 border border-emerald-500/40 px-2 py-1 text-sm font-extrabold text-emerald-300 tabular-nums text-right"
                        />
                        <span className="text-xs font-bold text-amber-300 tabular-nums min-w-[52px]">
                          ({fmtSigned(s.checked ? s.delta : 0, 0, 'g')})
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 text-[11px] text-zinc-400 mt-2 pl-6 tabular-nums">
                      <span className="text-emerald-300 font-semibold">
                        -{fmtNum(Math.round(s.liveSavedCalories))} kcal tasarruf
                      </span>
                      <span>P: -{fmtNum(s.liveSavedProtein, 1)}g</span>
                      <span>K: -{fmtNum(s.liveSavedCarbs, 1)}g</span>
                      <span>Y: -{fmtNum(s.liveSavedFat, 1)}g</span>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Live Post-Rebalance Summary + 1-Click Apply */}
            <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-zinc-400 font-semibold">Dengeleme Sonrası Canlı Kalan:</span>
              <div className="flex items-center gap-3 tabular-nums font-bold">
                <span
                  className={
                    liveRebalance.postRemaining.calories >= -50
                      ? 'text-emerald-400'
                      : 'text-amber-300'
                  }
                >
                  {fmtNum(Math.round(liveRebalance.postRemaining.calories))} kcal
                </span>
                <span className="text-cyan-300">
                  P {fmtNum(Math.round(liveRebalance.postRemaining.protein_g))}g
                </span>
                <span className="text-amber-300">
                  K {fmtNum(Math.round(liveRebalance.postRemaining.carbs_g))}g
                </span>
                <span className="text-rose-300">
                  Y {fmtNum(Math.round(liveRebalance.postRemaining.fat_g))}g
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={handleApplyPlan}
              disabled={applying}
              className="w-full py-3.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2 transition-all active:scale-[0.99]"
            >
              {applying ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Check className="w-4 h-4" />
              )}
              {applying ? 'Uygulanıyor...' : 'Yedim ve Planı Güncelle'}
            </button>
          </div>

          {/* 4. Next-Day Banking & Walk Option + AI Commentary */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3.5">
            {result.next_day_banking_option && (
              <div className="card-athletic rounded-2xl p-4 space-y-2.5">
                <div className="flex items-center gap-2 text-cyan-300 font-bold text-sm">
                  <Footprints className="w-4 h-4" />
                  Alternatif Telafi: Yarına Aktarma & Yürüyüş
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  <div className="rounded-xl bg-zinc-900 p-3 border border-zinc-800">
                    <p className="text-[11px] text-zinc-400">Yarına Aktarım</p>
                    <p className="text-lg font-extrabold text-amber-300 tabular-nums">
                      {fmtNum(Math.round(result.next_day_banking_option.carry_over_kcal))} kcal
                    </p>
                  </div>
                  <div className="rounded-xl bg-zinc-900 p-3 border border-zinc-800">
                    <p className="text-[11px] text-zinc-400">Tempolu Yürüyüş Karşılığı</p>
                    <p className="text-lg font-extrabold text-emerald-300 tabular-nums">
                      ~{fmtNum(Math.round(result.next_day_banking_option.walk_minutes_equivalent))} dk
                    </p>
                  </div>
                </div>
                <p className="text-xs text-zinc-300 leading-relaxed">
                  {result.next_day_banking_option.explanation}
                </p>
              </div>
            )}

            <div className="card-athletic rounded-2xl p-4 space-y-3 border-emerald-500/25">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="text-sm font-bold text-emerald-300 flex items-center gap-1.5">
                  <Bot className="w-4 h-4" /> AI Koç Yorumu
                </span>
                {aiBadge && (
                  <span
                    className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                      aiBadge.tone === 'ollama'
                        ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                        : aiBadge.tone === 'cloud'
                        ? 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300'
                        : 'bg-amber-500/15 border-amber-500/35 text-amber-300'
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        aiBadge.tone === 'ollama'
                          ? 'bg-emerald-400'
                          : aiBadge.tone === 'cloud'
                          ? 'bg-cyan-400'
                          : 'bg-amber-400'
                      }`}
                    />
                    {aiBadge.label}
                  </span>
                )}
              </div>

              {result.fallback_reason && (
                <div className="rounded-lg bg-amber-500/10 border border-amber-500/30 px-2.5 py-1.5 text-[11px] text-amber-200">
                  ⚠️ Canlı LLM yerine çevrimdışı analiz kullanıldı: {result.fallback_reason}
                </div>
              )}

              {result.ai_commentary ? (
                <MarkdownText text={result.ai_commentary} />
              ) : (
                <p className="text-xs text-zinc-400">
                  Detaylı kişisel öneri ve sohbet için aşağıdan AI Koç ile devam edebilirsin.
                </p>
              )}
              <button
                type="button"
                onClick={() =>
                  onContinueInChat(
                    `Az önce "${result.food_label}" (${Math.round(
                      result.extra_macros.calories
                    )} kcal) için What-If simülasyonu yaptım. Kalan planımı nasıl yönetmeliyim, yarın tartıda ne beklemeliyim?`
                  )
                }
                className="w-full py-2.5 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-300 font-bold text-xs flex items-center justify-center gap-1.5 transition-colors"
              >
                <Bot className="w-4 h-4" />
                AI Koç Sohbetinde Devam Et
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
