import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Check,
  Clock,
  Globe,
  Loader2,
  Plus,
  ScanBarcode,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import type {
  ExternalFoodCandidate,
  Food,
  FoodState,
  MealType,
  RecentFood,
} from '../types/api';
import { api, getCurrentTimeStr } from '../lib/api';
import { MEAL_LABELS, fmtNum, normalizeTr, previewFoodMacros } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';

interface QuickFoodDrawerProps {
  date: string;
  initialMealType: MealType;
  allFoods: Food[];
  onClose: () => void;
  onEntryAdded: (food: Food, grams: number, state: FoodState, mealType: MealType) => void;
  onSelectForDetail: (food: Food, mealType: MealType) => void;
  onOpenBarcode: () => void;
  onImportedExternal: (food: Food) => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const DRAWER_MEALS: MealType[] = ['kahvalti', 'ogle', 'aksam', 'ara_ogun'];

export const QuickFoodDrawer: React.FC<QuickFoodDrawerProps> = ({
  date,
  initialMealType,
  allFoods,
  onClose,
  onEntryAdded,
  onSelectForDetail,
  onOpenBarcode,
  onImportedExternal,
  onToast,
}) => {
  useModalBehavior(true, onClose);

  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const [mealType, setMealType] = useState<MealType>(initialMealType);
  const [query, setQuery] = useState('');
  const [recentFoods, setRecentFoods] = useState<RecentFood[]>([]);
  const [loadingRecent, setLoadingRecent] = useState(true);

  const [addedCount, setAddedCount] = useState(0);
  const [addingFoodId, setAddingFoodId] = useState<number | null>(null);
  const [justAddedIds, setJustAddedIds] = useState<Record<number, boolean>>({});

  // External Open Food Facts fallback inside drawer
  const [externalResults, setExternalResults] = useState<ExternalFoodCandidate[]>([]);
  const [searchingExternal, setSearchingExternal] = useState(false);
  const [importingIdx, setImportingIdx] = useState<number | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => {
      searchInputRef.current?.focus();
    }, 60);
    return () => window.clearTimeout(t);
  }, []);

  useEffect(() => {
    let active = true;
    setLoadingRecent(true);
    api
      .getRecentFoods(15)
      .then((list) => {
        if (active) setRecentFoods(list);
      })
      .catch(() => {
        if (active) setRecentFoods([]);
      })
      .finally(() => {
        if (active) setLoadingRecent(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    setExternalResults([]);
  }, [query]);

  const searchMatches = useMemo(() => {
    const qNorm = normalizeTr(query);
    if (!qNorm) return [];
    const tokens = qNorm.split(/\s+/).filter(Boolean);
    const scored: Array<{ score: number; food: Food }> = [];

    for (const food of allFoods) {
      const nameN = normalizeTr(food.name);
      const haystack = [
        nameN,
        normalizeTr(food.brand || ''),
        normalizeTr(food.barcode || ''),
        normalizeTr(food.market_tag || ''),
        normalizeTr(food.category || ''),
      ].join(' ');
      if (!tokens.every((tok) => haystack.includes(tok))) continue;
      let score = -1;
      if (nameN.startsWith(qNorm)) score = -3;
      else if (nameN.includes(qNorm)) score = -2;
      scored.push({ score, food });
    }

    scored.sort((a, b) => {
      if (a.score !== b.score) return a.score - b.score;
      if (a.food.is_favorite !== b.food.is_favorite) return a.food.is_favorite ? -1 : 1;
      return a.food.name.localeCompare(b.food.name, 'tr');
    });
    return scored.slice(0, 30).map((s) => s.food);
  }, [allFoods, query]);

  const fallbackPopular = useMemo(() => {
    return allFoods
      .filter((f) => f.is_favorite)
      .concat(allFoods.filter((f) => !f.is_favorite))
      .slice(0, 15);
  }, [allFoods]);

  const handleQuickAdd = async (food: Food | RecentFood) => {
    const rec = food as Partial<RecentFood>;
    const grams =
      (rec.last_grams && rec.last_grams > 0 ? rec.last_grams : null) ||
      (food.serving_grams && food.serving_grams > 0 ? food.serving_grams : null) ||
      (food.unit_grams && food.unit_grams > 0 ? food.unit_grams : null) ||
      100;
    const state: FoodState =
      rec.last_state === 'cooked' || rec.last_state === 'raw'
        ? rec.last_state
        : food.default_state === 'cooked'
        ? 'cooked'
        : 'raw';

    setAddingFoodId(food.id);
    try {
      await api.createNutritionEntry({
        date,
        meal_type: mealType,
        status: 'eaten',
        food_id: food.id,
        grams,
        state,
        logged_at: getCurrentTimeStr(),
      });
      setAddedCount((c) => c + 1);
      setJustAddedIds((prev) => ({ ...prev, [food.id]: true }));
      window.setTimeout(() => {
        setJustAddedIds((prev) => {
          const next = { ...prev };
          delete next[food.id];
          return next;
        });
      }, 1000);
      onEntryAdded(food, grams, state, mealType);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Besin eklenemedi.');
    } finally {
      setAddingFoodId(null);
    }
  };

  const handleSearchExternal = async () => {
    const q = query.trim();
    if (q.length < 2) return;
    setSearchingExternal(true);
    try {
      const items = await api.searchExternalFoods(q);
      setExternalResults(items);
      if (items.length === 0) {
        onToast('info', `"${q}" için Open Food Facts üzerinde ürün bulunamadı.`);
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Canlı market araması başarısız.');
    } finally {
      setSearchingExternal(false);
    }
  };

  const handleImportAndQuickAdd = async (cand: ExternalFoodCandidate, idx: number) => {
    setImportingIdx(idx);
    try {
      const saved = await api.importExternalFood(cand);
      onImportedExternal(saved);
      await handleQuickAdd(saved);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Ürün eklenemedi.');
    } finally {
      setImportingIdx(null);
    }
  };

  const renderFoodRow = (food: Food | RecentFood) => {
    const rec = food as Partial<RecentFood>;
    const grams =
      (rec.last_grams && rec.last_grams > 0 ? rec.last_grams : null) ||
      (food.serving_grams && food.serving_grams > 0 ? food.serving_grams : null) ||
      (food.unit_grams && food.unit_grams > 0 ? food.unit_grams : null) ||
      100;
    const state: FoodState =
      rec.last_state === 'cooked' || rec.last_state === 'raw'
        ? rec.last_state
        : food.default_state === 'cooked'
        ? 'cooked'
        : 'raw';
    const preview = previewFoodMacros(food, grams, state);
    const isAdding = addingFoodId === food.id;
    const isJustAdded = Boolean(justAddedIds[food.id]);

    return (
      <div
        key={food.id}
        className="rounded-2xl bg-zinc-950/90 border border-zinc-800 hover:border-emerald-500/40 px-3.5 py-2.5 flex items-center justify-between gap-2.5 transition-all duration-150"
      >
        <button
          type="button"
          onClick={() => onSelectForDetail(food, mealType)}
          className="min-w-0 flex-1 text-left space-y-0.5"
        >
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="text-sm font-bold text-zinc-100 truncate">{food.name}</span>
            {rec.eat_count && rec.eat_count > 1 && (
              <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px] font-bold tabular-nums">
                {rec.eat_count}×
              </span>
            )}
          </div>
          <p className="text-[11px] text-zinc-400 truncate tabular-nums">
            <strong className="text-zinc-200">{fmtNum(grams, grams < 5 ? 1 : 0)}g</strong> •{' '}
            <span className="text-emerald-300 font-bold">
              {fmtNum(Math.round(preview.calories))} kcal
            </span>{' '}
            • P {fmtNum(preview.protein_g, 1)}g • K {fmtNum(preview.carbs_g, 1)}g • Y{' '}
            {fmtNum(preview.fat_g, 1)}g
          </p>
        </button>

        <button
          type="button"
          disabled={isAdding}
          onClick={() => handleQuickAdd(food)}
          aria-label={`${food.name} hızlı ekle`}
          className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 font-extrabold transition-all duration-150 active:scale-90 ${
            isJustAdded
              ? 'bg-emerald-500 text-zinc-950 shadow-lg shadow-emerald-500/30'
              : 'bg-emerald-500 hover:bg-emerald-400 text-zinc-950'
          }`}
        >
          {isAdding ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : isJustAdded ? (
            <Check className="w-5 h-5 stroke-[2.5]" />
          ) : (
            <Plus className="w-5 h-5 stroke-[2.5]" />
          )}
        </button>
      </div>
    );
  };

  const showingSearch = query.trim().length > 0;

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full sm:max-w-xl bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-3xl shadow-2xl flex flex-col max-h-[90dvh] overflow-hidden">
        {/* Top Header + Meal Switcher */}
        <div className="px-4 pt-4 pb-3 border-b border-zinc-800/80 space-y-3 shrink-0">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-emerald-400" />
              <h3 className="text-base font-extrabold text-zinc-50">
                Hızlı Besin Ekle — {MEAL_LABELS[mealType]}
              </h3>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg bg-zinc-900 text-zinc-400 hover:text-zinc-100"
              aria-label="Kapat"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Meal Selector Pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar">
            {DRAWER_MEALS.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMealType(m)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold shrink-0 border transition-all duration-150 ${
                  mealType === m
                    ? 'bg-emerald-500 text-zinc-950 border-emerald-400'
                    : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-100'
                }`}
              >
                {MEAL_LABELS[m]}
              </button>
            ))}
          </div>

          {/* Auto-focused Search + Barcode Button */}
          <div className="flex items-center gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                ref={searchInputRef}
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Besin veya barkod ara... (satıra dokun = gramaj, + = anında ekle)"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500"
              />
            </div>
            <button
              type="button"
              onClick={onOpenBarcode}
              className="px-3 py-2.5 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center gap-1.5 shrink-0"
              title="Barkod Tara"
            >
              <ScanBarcode className="w-4 h-4" />
              <span className="hidden sm:inline">Barkod</span>
            </button>
          </div>
        </div>

        {/* Scrollable Food List */}
        <div className="flex-1 overflow-y-auto px-4 py-3 space-y-2.5">
          {!showingSearch ? (
            <>
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span className="font-bold flex items-center gap-1.5 text-zinc-200">
                  <Clock className="w-3.5 h-3.5 text-emerald-400" />
                  {recentFoods.length > 0 ? 'Son & Sık Yediklerim' : 'Hızlı Seçim'}
                </span>
                <span className="text-[11px] text-zinc-500">
                  + anında ekler • isim = özel gramaj
                </span>
              </div>
              {loadingRecent ? (
                <div className="py-8 flex items-center justify-center gap-2 text-xs text-zinc-400">
                  <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
                  Son yediklerin yükleniyor...
                </div>
              ) : (
                <div className="space-y-2">
                  {(recentFoods.length > 0 ? recentFoods : fallbackPopular).map((f) =>
                    renderFoodRow(f)
                  )}
                </div>
              )}
            </>
          ) : (
            <>
              {searchMatches.length > 0 ? (
                <div className="space-y-2">
                  {searchMatches.map((f) => renderFoodRow(f))}
                </div>
              ) : (
                <p className="text-xs text-zinc-400 text-center py-4">
                  Yerel katalogda &quot;{query.trim()}&quot; bulunamadı.
                </p>
              )}

              {/* Open Food Facts Live Search Fallback */}
              {query.trim().length >= 2 && (
                <div className="pt-2 space-y-2 border-t border-zinc-800/80">
                  <button
                    type="button"
                    disabled={searchingExternal}
                    onClick={handleSearchExternal}
                    className="w-full py-2.5 px-3 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center justify-center gap-1.5"
                  >
                    {searchingExternal ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Globe className="w-3.5 h-3.5" />
                    )}
                    {searchingExternal
                      ? 'Open Food Facts Aranıyor...'
                      : `"${query.trim()}" Canlı Market Veritabanında Ara (Open Food Facts)`}
                  </button>

                  {externalResults.length > 0 && (
                    <div className="space-y-2">
                      {externalResults.map((cand, idx) => (
                        <div
                          key={`${cand.barcode || cand.name}-${idx}`}
                          className="rounded-xl bg-zinc-950 border border-zinc-800 p-2.5 flex items-center justify-between gap-2"
                        >
                          <div className="min-w-0 flex-1">
                            <p className="text-xs font-bold text-zinc-100 truncate">{cand.name}</p>
                            <p className="text-[11px] text-zinc-400 truncate">
                              {cand.brand || 'Open Food Facts'} •{' '}
                              {fmtNum(Math.round(cand.calories_per_100g))} kcal/100g
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={importingIdx === idx}
                            onClick={() => handleImportAndQuickAdd(cand, idx)}
                            className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs shrink-0 flex items-center gap-1"
                          >
                            {importingIdx === idx ? (
                              <Loader2 className="w-3 h-3 animate-spin" />
                            ) : (
                              <Plus className="w-3 h-3" />
                            )}
                            Ekle
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>

        {/* Sticky Footer Counter & Done CTA */}
        <div className="px-4 py-3 border-t border-zinc-800/80 bg-zinc-950/90 safe-bottom flex items-center justify-between gap-3 shrink-0">
          <span className="text-xs font-semibold text-zinc-300 tabular-nums">
            {addedCount > 0
              ? `${addedCount} ürün ${MEAL_LABELS[mealType]} öğününe eklendi ✓`
              : 'İstediğin kadar ürüne + dokunup ekle'}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs transition-all active:scale-[0.98] shrink-0"
          >
            {addedCount > 0 ? `${addedCount} ürün eklendi • Tamam` : 'Tamam'}
          </button>
        </div>
      </div>
    </div>
  );
};
