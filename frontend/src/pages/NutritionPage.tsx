import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  BookmarkPlus,
  Check,
  Copy,
  Globe,
  Layers,
  Loader2,
  Pencil,
  Pill,
  Plus,
  ScanBarcode,
  Search,
  Star,
  Trash2,
  Utensils,
  X,
} from 'lucide-react';
import type {
  EntryStatus,
  ExternalFoodCandidate,
  Food,
  FoodState,
  MealSupplementReminder,
  MealTemplate,
  MealType,
  NutritionDayResponse,
} from '../types/api';
import { api, getCurrentTimeStr, shiftDate } from '../lib/api';
import {
  MEAL_LABELS,
  MEAL_ORDER,
  SEED_FOOD_CATEGORIES,
  fmtDateTr,
  fmtNum,
  previewFoodMacros,
} from '../lib/format';
import { AddFoodModal } from '../components/AddFoodModal';
import { BarcodeScannerModal } from '../components/BarcodeScannerModal';
import { CustomFoodModal } from '../components/CustomFoodModal';
import { QuickFoodDrawer } from '../components/QuickFoodDrawer';

interface NutritionPageProps {
  selectedDate: string;
  profileVersion: number;
  initialMealType?: MealType;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const MARKET_FILTERS = [
  'Tümü',
  'BİM',
  'A101',
  'Migros',
  'CarrefourSA',
  'ŞOK',
  'Online',
  'Ev Yemeği',
  'Dışarıda',
  'Genel',
  'Özel',
];

const PAGE_SIZE = 40;

function normalizeTr(text: string | null | undefined): string {
  if (!text) return '';
  return text
    .replace(/İ/g, 'i')
    .replace(/I/g, 'i')
    .replace(/ı/g, 'i')
    .toLowerCase()
    .replace(/ğ/g, 'g')
    .replace(/ü/g, 'u')
    .replace(/ş/g, 's')
    .replace(/ö/g, 'o')
    .replace(/ç/g, 'c')
    .trim();
}

export const NutritionPage: React.FC<NutritionPageProps> = ({
  selectedDate,
  profileVersion,
  initialMealType = 'ogle',
  onToast,
}) => {
  const [subTab, setSubTab] = useState<'catalog' | 'templates'>('catalog');
  const [allFoods, setAllFoods] = useState<Food[]>([]);
  const [loadingFoods, setLoadingFoods] = useState(true);
  const [query, setQuery] = useState('');
  const [market, setMarket] = useState('Tümü');
  const [category, setCategory] = useState('');
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

  const [selectedFood, setSelectedFood] = useState<Food | null>(null);
  const [selectedMealForModal, setSelectedMealForModal] = useState<MealType>(initialMealType);
  const [customModalOpen, setCustomModalOpen] = useState(false);
  const [editingCustomFood, setEditingCustomFood] = useState<Food | null>(null);
  const [barcodeModalOpen, setBarcodeModalOpen] = useState(false);

  // FatSecret-style stay-open QuickFoodDrawer + Copy-Meal state
  const [quickDrawerMeal, setQuickDrawerMeal] = useState<MealType | null>(null);
  const [copyingMealType, setCopyingMealType] = useState<MealType | null>(null);

  // External Open Food Facts live search state
  const [externalResults, setExternalResults] = useState<ExternalFoodCandidate[]>([]);
  const [externalSearchedFor, setExternalSearchedFor] = useState<string | null>(null);
  const [searchingExternal, setSearchingExternal] = useState(false);
  const [importingExternalIdx, setImportingExternalIdx] = useState<number | null>(null);

  // Post-meal Supplement Reminder banner state
  const [mealReminders, setMealReminders] = useState<MealSupplementReminder[]>([]);
  const [markingReminderId, setMarkingReminderId] = useState<number | null>(null);
  const [schedulingReminderId, setSchedulingReminderId] = useState<number | null>(null);

  const [templates, setTemplates] = useState<MealTemplate[]>([]);
  const [loadingTemplates, setLoadingTemplates] = useState(false);
  const [dayData, setDayData] = useState<NutritionDayResponse | null>(null);
  const [newTplName, setNewTplName] = useState('');
  const [sourceMealType, setSourceMealType] = useState<MealType>(initialMealType);

  // Single /api/foods fetch for catalog + derived categories
  const loadFoods = useCallback(async () => {
    setLoadingFoods(true);
    try {
      const list = await api.getFoods();
      setAllFoods(list);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Besin kataloğu yüklenemedi.');
    } finally {
      setLoadingFoods(false);
    }
  }, [onToast]);

  useEffect(() => {
    loadFoods();
  }, [loadFoods]);

  // Reset pagination to first 40 whenever any filter or search changes
  useEffect(() => {
    setVisibleCount(PAGE_SIZE);
  }, [query, market, category, favoritesOnly]);

  // Clear stale external search results when query changes
  useEffect(() => {
    setExternalResults([]);
    setExternalSearchedFor(null);
  }, [query]);

  const allCategories = useMemo(() => {
    const set = new Set<string>(SEED_FOOD_CATEGORIES);
    allFoods.forEach((f) => {
      if (f.category) set.add(f.category);
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'tr'));
  }, [allFoods]);

  const filteredFoods = useMemo(() => {
    const catNorm = normalizeTr(category);
    const mktNorm = market === 'Tümü' ? '' : normalizeTr(market);
    const qNorm = normalizeTr(query);
    const qTokens = qNorm ? qNorm.split(/\s+/).filter(Boolean) : [];

    const matched: Array<{ score: number; food: Food }> = [];
    for (const food of allFoods) {
      if (favoritesOnly && !food.is_favorite) continue;
      if (catNorm && !normalizeTr(food.category).includes(catNorm)) continue;
      if (mktNorm && !normalizeTr(food.market_tag).includes(mktNorm)) continue;

      let score = 0;
      if (qTokens.length > 0) {
        const nameN = normalizeTr(food.name);
        const haystack = [
          nameN,
          normalizeTr(food.brand),
          normalizeTr(food.barcode),
          normalizeTr(food.market_tag),
          normalizeTr(food.category),
        ].join(' ');
        if (!qTokens.every((tok) => haystack.includes(tok))) continue;
        if (nameN.startsWith(qNorm)) {
          score = -3;
        } else if (nameN.includes(qNorm)) {
          score = -2;
        } else {
          score = -1;
        }
      }
      matched.push({ score, food });
    }

    if (qTokens.length > 0) {
      matched.sort((a, b) => {
        if (a.score !== b.score) return a.score - b.score;
        if (a.food.is_favorite !== b.food.is_favorite) return a.food.is_favorite ? -1 : 1;
        return a.food.name.localeCompare(b.food.name, 'tr');
      });
    }

    return matched.map((m) => m.food);
  }, [allFoods, query, market, category, favoritesOnly]);

  const visibleFoods = useMemo(
    () => filteredFoods.slice(0, visibleCount),
    [filteredFoods, visibleCount]
  );
  const remainingCount = Math.max(0, filteredFoods.length - visibleFoods.length);

  const loadTemplatesAndDay = useCallback(async () => {
    setLoadingTemplates(true);
    try {
      const [tpls, day] = await Promise.all([api.getTemplates(), api.getNutritionDay(selectedDate)]);
      setTemplates(tpls);
      setDayData(day);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şablonlar yüklenemedi.');
    } finally {
      setLoadingTemplates(false);
    }
  }, [selectedDate, onToast]);

  useEffect(() => {
    loadTemplatesAndDay();
  }, [loadTemplatesAndDay, profileVersion]);

  const handleToggleFavorite = async (food: Food, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      const updated = await api.toggleFavoriteFood(food.id);
      setAllFoods((prev) =>
        prev.map((item) =>
          item.id === food.id
            ? { ...item, is_favorite: updated?.is_favorite ?? !item.is_favorite }
            : item
        )
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Favori güncellenemedi.');
    }
  };

  const handleDeleteCustomFood = async (food: Food, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.deleteFood(food.id);
      setAllFoods((prev) => prev.filter((item) => item.id !== food.id));
      onToast('info', `"${food.name}" özel besini silindi.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Özel besin silinemedi.');
    }
  };

  const triggerPostMealCheckForFood = useCallback(
    (foodRef: Food | null, grams: number, state: FoodState, mealType: MealType, loggedAt?: string | null) => {
      const macros = foodRef
        ? previewFoodMacros(foodRef, grams || 100, state || 'raw')
        : { fat_g: 0, carbs_g: 0 };
      const nameLower = normalizeTr(`${foodRef?.name || ''} ${foodRef?.category || ''}`);
      const hasCaffeineOrDairy = /(kahve|espresso|latte|cappuccino|cay|sut|yogurt|peynir|kefir|ayran)/.test(
        nameLower
      );
      api
        .triggerMealSupplements({
          date: selectedDate,
          meal_time: loggedAt || getCurrentTimeStr(),
          meal_type: mealType,
          meal_fat_g: Math.round((macros.fat_g || 0) * 10) / 10,
          meal_carbs_g: Math.round((macros.carbs_g || 0) * 10) / 10,
          has_caffeine_or_dairy: hasCaffeineOrDairy,
          meal_note: foodRef?.name || '',
        })
        .then((res) => {
          if (res.reminders && res.reminders.length > 0) {
            setMealReminders(res.reminders);
          }
        })
        .catch(() => {
          // non-blocking
        });
    },
    [selectedDate]
  );

  const handleCopyMealFromYesterday = async (mealType: MealType) => {
    setCopyingMealType(mealType);
    try {
      const fromDate = shiftDate(selectedDate, -1);
      const res = await api.copyMeal({
        from_date: fromDate,
        to_date: selectedDate,
        meal_type: mealType,
        status: 'eaten',
      });
      if (res.copied_count > 0) {
        onToast(
          'success',
          `${MEAL_LABELS[mealType]} dününden ${res.copied_count} besin bugüne kopyalandı!`
        );
        loadTemplatesAndDay();
      } else {
        onToast('info', `Dün (${fmtDateTr(fromDate)}) ${MEAL_LABELS[mealType]} öğününde kayıt yoktu.`);
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Öğün kopyalanamadı.');
    } finally {
      setCopyingMealType(null);
    }
  };

  const handleAddEntry = async (payload: Parameters<typeof api.createNutritionEntry>[0]) => {
    const foodRef = selectedFood;
    try {
      await api.createNutritionEntry(payload);
      onToast(
        'success',
        payload.status === 'eaten'
          ? 'Besin "Yedim ✓" olarak günlüğe eklendi.'
          : 'Besin bugünün planına eklendi.'
      );
      loadTemplatesAndDay();

      // Background meal-triggered supplement reminder check (non-blocking)
      if (payload.status === 'eaten') {
        triggerPostMealCheckForFood(
          foodRef,
          payload.grams || 100,
          payload.state || 'raw',
          payload.meal_type,
          payload.logged_at
        );
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Besin eklenemedi.';
      onToast('error', msg);
      throw err;
    }
  };

  const handleMarkMealReminderTaken = async (rem: MealSupplementReminder) => {
    setMarkingReminderId(rem.user_supplement_id);
    try {
      await api.logSupplementTaken({
        user_supplement_id: rem.user_supplement_id,
        date: selectedDate,
        meal_context: 'Öğün sonrası hatırlatıcı',
      });
      setMealReminders((prev) =>
        prev.filter((r) => r.user_supplement_id !== rem.user_supplement_id)
      );
      onToast('success', `${rem.name} alındı ✓`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Takviye işaretlenemedi.');
    } finally {
      setMarkingReminderId(null);
    }
  };

  const handleSchedulePostMealPush = async (rem: MealSupplementReminder) => {
    const isDelay = rem.action === 'delay';
    const delayMinutes = isDelay ? 120 : 15;
    setSchedulingReminderId(rem.user_supplement_id);
    try {
      await api.schedulePostMealReminder({
        delay_minutes: delayMinutes,
        title: `${rem.name} Zamanı`,
        body: rem.message || `${rem.name} takviyeni almayı unutma!`,
      });
      onToast(
        'success',
        `${rem.name} için ${isDelay ? '2 saat' : '15 dakika'} sonrasına bildirim kuruldu!`
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Bildirim planlanamadı.');
    } finally {
      setSchedulingReminderId(null);
    }
  };

  const handleSaveCurrentMealAsTemplate = async () => {
    if (!dayData || !newTplName.trim()) {
      onToast('error', 'Lütfen şablon için bir ad yaz.');
      return;
    }
    const mealEntries = dayData.entries.filter((e) => e.meal_type === sourceMealType && e.food_id);
    if (mealEntries.length === 0) {
      onToast('error', `${MEAL_LABELS[sourceMealType]} öğününde şablon yapılacak besin yok.`);
      return;
    }
    try {
      await api.createTemplate({
        name: newTplName.trim(),
        meal_type: sourceMealType,
        items: mealEntries.map((e) => ({
          food_id: e.food_id!,
          food_name: e.food_name,
          grams: e.grams,
          state: e.state,
        })),
      });
      setNewTplName('');
      onToast('success', 'Öğün şablonu kaydedildi!');
      loadTemplatesAndDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şablon kaydedilemedi.');
    }
  };

  const handleApplyTemplate = async (tpl: MealTemplate, status: EntryStatus) => {
    try {
      await api.applyTemplate(tpl.id, {
        date: selectedDate,
        status,
        meal_type: tpl.meal_type,
      });
      onToast(
        'success',
        `"${tpl.name}" şablonu ${fmtDateTr(selectedDate)} gününe ${
          status === 'eaten' ? 'Yedim' : 'Planlı'
        } olarak eklendi.`
      );
      loadTemplatesAndDay();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şablon uygulanamadı.');
    }
  };

  const handleDeleteTemplate = async (tpl: MealTemplate) => {
    try {
      await api.deleteTemplate(tpl.id);
      setTemplates((prev) => prev.filter((t) => t.id !== tpl.id));
      onToast('info', `"${tpl.name}" şablonu silindi.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şablon silinemedi.');
    }
  };

  const handleSearchExternal = async () => {
    const q = query.trim();
    if (q.length < 2) {
      onToast('info', 'Canlı market araması için en az 2 karakter yaz.');
      return;
    }
    setSearchingExternal(true);
    setExternalSearchedFor(q);
    try {
      const items = await api.searchExternalFoods(q);
      setExternalResults(items);
      if (items.length === 0) {
        onToast('info', `"${q}" için Open Food Facts üzerinde eşleşen ürün bulunamadı.`);
      }
    } catch (err) {
      onToast(
        'error',
        err instanceof Error ? err.message : 'Canlı market veritabanı araması başarısız oldu.'
      );
    } finally {
      setSearchingExternal(false);
    }
  };

  const handleImportExternal = async (candidate: ExternalFoodCandidate, idx: number) => {
    setImportingExternalIdx(idx);
    try {
      const saved = await api.importExternalFood(candidate);
      setAllFoods((prev) => {
        if (prev.some((f) => f.id === saved.id)) {
          return prev.map((f) => (f.id === saved.id ? saved : f));
        }
        return [saved, ...prev];
      });
      setSelectedFood(saved);
      onToast('success', `"${saved.name}" kalıcı kataloğa eklendi ve seçildi!`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Ürün kataloğa aktarılamadı.');
    } finally {
      setImportingExternalIdx(null);
    }
  };

  const handleBarcodeFoodFound = (food: Food) => {
    setAllFoods((prev) => {
      if (prev.some((f) => f.id === food.id)) {
        return prev.map((f) => (f.id === food.id ? food : f));
      }
      return [food, ...prev];
    });
    setSelectedFood(food);
    onToast('success', `Barkod eşleşti: ${food.name}`);
  };

  const displayRemaining = dayData?.remaining_all ?? dayData?.remaining;

  return (
    <div className="space-y-4 min-w-0 overflow-x-clip">
      {/* Header & Sub-tab Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight">
            Beslenme & Planlama
          </h1>
          <p className="text-xs text-zinc-400">
            Seçili gün: <span className="text-emerald-300 font-semibold">{fmtDateTr(selectedDate)}</span>
            {displayRemaining && (
              <span className="ml-2 tabular-nums">
                • Plan Dahil Kalan:{' '}
                <strong
                  className={displayRemaining.calories < 0 ? 'text-rose-300' : 'text-zinc-200'}
                >
                  {fmtNum(Math.round(displayRemaining.calories))} kcal
                </strong>{' '}
                ({fmtNum(Math.round(displayRemaining.protein_g))}g P)
              </span>
            )}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-xl bg-zinc-900 border border-zinc-800 p-1">
            <button
              onClick={() => setSubTab('catalog')}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 transition-colors ${
                subTab === 'catalog'
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              <Utensils className="w-3.5 h-3.5" />
              Besin Kataloğu
            </button>
            <button
              onClick={() => setSubTab('templates')}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 transition-colors ${
                subTab === 'templates'
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              Şablonlar ({templates.length})
            </button>
          </div>

          <button
            onClick={() => {
              setEditingCustomFood(null);
              setCustomModalOpen(true);
            }}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-emerald-500/35 text-emerald-300 text-xs font-bold shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Kendi Ürününü Ekle</span>
            <span className="sm:hidden">Ürün Ekle</span>
          </button>
        </div>
      </div>

      {mealReminders.length > 0 && (
        <div className="card-athletic rounded-2xl p-4 space-y-3 border-cyan-500/40 bg-gradient-to-br from-cyan-500/12 via-zinc-950/95 to-emerald-500/10">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-xl bg-cyan-500/15 border border-cyan-500/35 flex items-center justify-center shrink-0">
                <Pill className="w-4 h-4 text-cyan-300" />
              </div>
              <div>
                <h2 className="text-sm font-extrabold text-cyan-200">
                  Öğün Sonrası Vitamin / Kreatin Hatırlatıcısı
                </h2>
                <p className="text-[11px] text-zinc-400">
                  Az önce kaydettiğin öğüne göre bugün henüz almadığın takviyelerin:
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setMealReminders([])}
              className="p-1 rounded-lg text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900"
              aria-label="Hatırlatıcıyı kapat"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {mealReminders.map((rem) => {
              const isDelay = rem.action === 'delay';
              const isTakeNow = rem.action === 'take_now';
              return (
                <div
                  key={rem.user_supplement_id}
                  className={`rounded-xl border p-3 flex items-start justify-between gap-2.5 ${
                    isTakeNow
                      ? 'bg-emerald-500/10 border-emerald-500/35'
                      : isDelay
                      ? 'bg-rose-500/10 border-rose-500/35'
                      : 'bg-amber-500/10 border-amber-500/35'
                  }`}
                >
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-xs font-extrabold text-zinc-100">{rem.name}</span>
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-extrabold ${
                          isTakeNow
                            ? 'bg-emerald-500 text-zinc-950'
                            : isDelay
                            ? 'bg-rose-500 text-zinc-950'
                            : 'bg-amber-400 text-zinc-950'
                        }`}
                      >
                        {isTakeNow ? 'ŞİMDİ AL' : isDelay ? 'ERTELE' : 'HATIRLATMA'}
                      </span>
                    </div>
                    <p className="text-[11px] text-zinc-200 leading-relaxed">{rem.message}</p>
                    {rem.suggested_time && (
                      <p className="text-[10px] text-cyan-300 font-mono">
                        Önerilen saat: {rem.suggested_time}
                      </p>
                    )}
                    {rem.warning && (
                      <p className="text-[10px] text-amber-300 flex items-start gap-1">
                        <AlertTriangle className="w-3 h-3 shrink-0 mt-0.5" />
                        <span>{rem.warning}</span>
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col gap-1.5 shrink-0">
                    <button
                      type="button"
                      disabled={markingReminderId === rem.user_supplement_id}
                      onClick={() => handleMarkMealReminderTaken(rem)}
                      className="px-2.5 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-[11px] flex items-center justify-center gap-1"
                    >
                      {markingReminderId === rem.user_supplement_id ? (
                        <Loader2 className="w-3 h-3 animate-spin" />
                      ) : (
                        <Check className="w-3 h-3" />
                      )}
                      Aldım ✓
                    </button>
                    <button
                      type="button"
                      disabled={schedulingReminderId === rem.user_supplement_id}
                      onClick={() => handleSchedulePostMealPush(rem)}
                      className="px-2.5 py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 border border-cyan-500/35 text-cyan-300 font-bold text-[10px] flex items-center justify-center gap-1 whitespace-nowrap"
                    >
                      {schedulingReminderId === rem.user_supplement_id ? (
                        <Loader2 className="w-3 h-3 animate-spin" />
                      ) : (
                        <Bell className="w-3 h-3" />
                      )}
                      {isDelay ? '2 Saat Sonra Bildir' : '15 dk Sonra Bildir'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* FatSecret / MacroFactor Fast Meal Cards (+ Ekle & Dünden Kopyala) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {(['kahvalti', 'ogle', 'aksam', 'ara_ogun'] as MealType[]).map((mealKey) => {
          const mealEntries = (dayData?.entries || []).filter((e) => e.meal_type === mealKey);
          const mealKcal = mealEntries.reduce((acc, e) => acc + (e.calories || 0), 0);
          const mealProt = mealEntries.reduce((acc, e) => acc + (e.protein_g || 0), 0);
          const copying = copyingMealType === mealKey;
          return (
            <div
              key={mealKey}
              className="card-athletic rounded-2xl p-3.5 flex flex-col justify-between gap-2.5"
            >
              <div className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-extrabold text-zinc-100">
                    {MEAL_LABELS[mealKey]}
                  </h3>
                  <span className="text-xs font-extrabold text-emerald-300 tabular-nums">
                    {fmtNum(Math.round(mealKcal))} kcal
                  </span>
                </div>
                <p className="text-[11px] text-zinc-400 tabular-nums">
                  {mealEntries.length > 0
                    ? `${mealEntries.length} besin • ${fmtNum(Math.round(mealProt))}g protein`
                    : 'Henüz kayıt yok'}
                </p>
                {mealEntries.length > 0 && (
                  <p className="text-[11px] text-zinc-500 truncate">
                    {mealEntries.map((e) => e.food_name).join(', ')}
                  </p>
                )}
              </div>

              <div className="flex items-center gap-1.5 pt-0.5">
                <button
                  type="button"
                  onClick={() => setQuickDrawerMeal(mealKey)}
                  className="flex-1 py-2 px-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs flex items-center justify-center gap-1 transition-all active:scale-[0.98]"
                >
                  <Plus className="w-3.5 h-3.5 stroke-[2.5]" />
                  Ekle
                </button>
                <button
                  type="button"
                  disabled={copying}
                  onClick={() => handleCopyMealFromYesterday(mealKey)}
                  className="py-2 px-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 border border-zinc-800 text-zinc-300 text-[11px] font-bold flex items-center gap-1 shrink-0 transition-all active:scale-[0.98]"
                  title={`Dünkü ${MEAL_LABELS[mealKey]} öğününü bugüne kopyala`}
                >
                  {copying ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5 text-cyan-400" />
                  )}
                  <span className="hidden xl:inline">Dünden Kopyala</span>
                  <span className="xl:hidden">Dün</span>
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {subTab === 'catalog' ? (
        <div className="space-y-3.5">
          {/* Search + Category + Favorites */}
          <div className="card-athletic rounded-2xl p-3.5 space-y-3">
            <div className="flex flex-col sm:flex-row gap-2">
              <div className="flex items-center gap-2 flex-1">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="3.000+ Türk & market besininde ara (ekler, kır pidesi, tavuk, barkod...)"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-950/90 border border-zinc-800 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setBarcodeModalOpen(true)}
                  className="px-3 py-2.5 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center gap-1.5 shrink-0 transition-colors"
                  title="Kamera veya elle barkod tara"
                >
                  <ScanBarcode className="w-4 h-4" />
                  <span className="hidden sm:inline">Barkod Tara</span>
                </button>
              </div>

              <div className="flex items-center gap-2">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="flex-1 sm:w-48 rounded-xl bg-zinc-950/90 border border-zinc-800 px-3 py-2.5 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500"
                >
                  <option value="">Tüm Kategoriler</option>
                  {allCategories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>

                <button
                  onClick={() => setFavoritesOnly((v) => !v)}
                  className={`px-3 py-2.5 rounded-xl border text-xs font-bold flex items-center gap-1.5 transition-colors shrink-0 ${
                    favoritesOnly
                      ? 'bg-amber-400/20 border-amber-400/50 text-amber-300'
                      : 'bg-zinc-950/90 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  <Star
                    className={`w-3.5 h-3.5 ${favoritesOnly ? 'fill-amber-400 text-amber-400' : ''}`}
                  />
                  Favoriler
                </button>
              </div>
            </div>

            {/* Market Pills */}
            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
              {MARKET_FILTERS.map((m) => (
                <button
                  key={m}
                  onClick={() => setMarket(m)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold shrink-0 border transition-colors ${
                    market === m
                      ? 'bg-emerald-500/20 border-emerald-500/45 text-emerald-300'
                      : 'bg-zinc-900/90 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          {/* Food Results Grid */}
          {loadingFoods ? (
            <div className="py-12 flex items-center justify-center gap-2 text-zinc-400 text-sm">
              <Loader2 className="w-5 h-5 animate-spin text-emerald-400" />
              Besinler yükleniyor...
            </div>
          ) : filteredFoods.length === 0 ? (
            <div className="card-athletic rounded-2xl p-8 text-center space-y-2.5">
              <p className="text-sm font-semibold text-zinc-300">
                Aramanla eşleşen besin bulunamadı.
              </p>
              <div className="flex items-center justify-center gap-2 flex-wrap">
                {(query || market !== 'Tümü' || category || favoritesOnly) && (
                  <button
                    onClick={() => {
                      setQuery('');
                      setMarket('Tümü');
                      setCategory('');
                      setFavoritesOnly(false);
                    }}
                    className="px-4 py-2 rounded-xl bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs font-semibold"
                  >
                    Filtreleri Temizle
                  </button>
                )}
                <button
                  onClick={() => {
                    setEditingCustomFood(null);
                    setCustomModalOpen(true);
                  }}
                  className="px-4 py-2 rounded-xl bg-emerald-500 text-zinc-950 text-xs font-bold"
                >
                  + Kendi Ürününü Ekle
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-2.5">
              <p className="text-xs text-zinc-500 px-1 tabular-nums">
                {filteredFoods.length} besin bulundu
                {remainingCount > 0 ? ` (${visibleFoods.length} gösteriliyor)` : ''} • Eklemek için
                bir ürüne tıkla (gram, birim veya tutam/kaşık/bardak)
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {visibleFoods.map((food) => (
                  <div
                    key={food.id}
                    onClick={() => setSelectedFood(food)}
                    className="card-athletic rounded-2xl p-3.5 hover:border-emerald-500/40 transition-colors cursor-pointer group active:opacity-80"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <h3 className="text-sm font-bold text-zinc-100 group-hover:text-emerald-300 transition-colors truncate">
                            {food.name}
                          </h3>
                          {food.is_custom && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-300 font-semibold">
                              Özel
                            </span>
                          )}
                          {Boolean(food.is_estimated) && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 font-semibold">
                              Esnaf / Taslak Porsiyon
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-zinc-400 mt-0.5 truncate">
                          {[food.brand, food.market_tag, food.category].filter(Boolean).join(' • ')}
                        </p>
                      </div>

                      <div className="flex items-center gap-1 shrink-0">
                        {food.is_custom && (
                          <>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setEditingCustomFood(food);
                                setCustomModalOpen(true);
                              }}
                              className="p-1.5 rounded-lg hover:bg-zinc-800 text-zinc-500 hover:text-cyan-300 transition-colors"
                              aria-label="Özel ürünü düzenle"
                              title="Düzenle"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={(e) => handleDeleteCustomFood(food, e)}
                              className="p-1.5 rounded-lg hover:bg-zinc-800 text-zinc-500 hover:text-rose-400 transition-colors"
                              aria-label="Özel ürünü sil"
                              title="Sil"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          onClick={(e) => handleToggleFavorite(food, e)}
                          className="p-1.5 rounded-lg hover:bg-zinc-800 transition-colors"
                          aria-label="Favori"
                        >
                          <Star
                            className={`w-4 h-4 ${
                              food.is_favorite
                                ? 'fill-amber-400 text-amber-400'
                                : 'text-zinc-600 hover:text-amber-300'
                            }`}
                          />
                        </button>
                        <span className="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 text-xs font-extrabold tabular-nums">
                          {fmtNum(Math.round(food.calories_per_100g))} kcal
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 mt-2.5 pt-2 border-t border-zinc-800/70 text-[11px]">
                      <div className="flex items-center gap-2.5 tabular-nums">
                        <span className="text-cyan-300 font-semibold">
                          P {fmtNum(food.protein_per_100g, 1)}g
                        </span>
                        <span className="text-amber-300 font-semibold">
                          K {fmtNum(food.carbs_per_100g, 1)}g
                        </span>
                        <span className="text-rose-300 font-semibold">
                          Y {fmtNum(food.fat_per_100g, 1)}g
                        </span>
                        <span className="text-zinc-500">/100g</span>
                      </div>
                      <span className="text-zinc-400 text-[11px] shrink-0">
                        {food.serving_label
                          ? food.serving_label
                          : food.serving_grams && food.serving_grams !== 100
                          ? `1 porsiyon (${fmtNum(food.serving_grams, food.serving_grams < 5 ? 1 : 0)}g)`
                          : food.unit_name && food.unit_grams
                          ? `1 ${food.unit_name} = ${fmtNum(food.unit_grams, food.unit_grams < 5 ? 1 : 0)}g`
                          : food.default_state === 'raw'
                          ? 'Çiğ baz'
                          : 'Pişmiş / Hazır'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
              {remainingCount > 0 && (
                <div className="pt-2 flex justify-center">
                  <button
                    type="button"
                    onClick={() => setVisibleCount((prev) => prev + PAGE_SIZE)}
                    className="px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-emerald-500/40 text-emerald-300 text-xs font-bold transition-colors active:scale-[0.99] tabular-nums"
                  >
                    Daha Fazla Göster (+{Math.min(PAGE_SIZE, remainingCount)} • {remainingCount}{' '}
                    kaldı)
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Open Food Facts Live Market Search Panel */}
          <div className="card-athletic rounded-2xl p-4 space-y-3 border-cyan-500/25">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
              <div className="flex items-center gap-2">
                <Globe className="w-4 h-4 text-cyan-400 shrink-0" />
                <div>
                  <p className="text-xs font-bold text-zinc-100">
                    Bulamadın mı? Canlı Market Veritabanında Ara (Open Food Facts)
                  </p>
                  <p className="text-[11px] text-zinc-400">
                    Arama kutusundaki terimi canlı market veritabanında arar ve seçtiğin ürünü
                    kataloğa kalıcı olarak ekler.
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={searchingExternal || query.trim().length < 2}
                onClick={handleSearchExternal}
                className="px-3.5 py-2 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 disabled:opacity-50 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center justify-center gap-1.5 shrink-0"
              >
                {searchingExternal ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Globe className="w-3.5 h-3.5" />
                )}
                {searchingExternal
                  ? 'Market Aranıyor...'
                  : query.trim().length >= 2
                  ? `"${query.trim()}" Canlı Ara`
                  : 'Arama Kutusu Boş'}
              </button>
            </div>

            {externalResults.length > 0 && (
              <div className="space-y-2 pt-1">
                <p className="text-[11px] text-cyan-300 font-semibold">
                  Open Food Facts Sonuçları ({externalResults.length} ürün — "{externalSearchedFor}")
                </p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {externalResults.map((cand, idx) => (
                    <div
                      key={`${cand.barcode || cand.name}-${idx}`}
                      className="rounded-xl bg-zinc-950/90 border border-zinc-800 p-3 flex items-center justify-between gap-2.5"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-bold text-zinc-100 truncate">{cand.name}</p>
                        <p className="text-[11px] text-zinc-400 truncate">
                          {[cand.brand, cand.barcode ? `Barkod: ${cand.barcode}` : '']
                            .filter(Boolean)
                            .join(' • ') || 'Open Food Facts'}
                        </p>
                        <div className="flex items-center gap-2 mt-1 text-[11px] tabular-nums">
                          <span className="text-emerald-300 font-bold">
                            {fmtNum(Math.round(cand.calories_per_100g))} kcal
                          </span>
                          <span className="text-cyan-300">P {fmtNum(cand.protein_per_100g, 1)}g</span>
                          <span className="text-amber-300">K {fmtNum(cand.carbs_per_100g, 1)}g</span>
                          <span className="text-rose-300">Y {fmtNum(cand.fat_per_100g, 1)}g</span>
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={importingExternalIdx === idx}
                        onClick={() => handleImportExternal(cand, idx)}
                        className="px-3 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-xs shrink-0 flex items-center gap-1"
                      >
                        {importingExternalIdx === idx ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <Plus className="w-3.5 h-3.5" />
                        )}
                        Ekle & Seç
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Templates Sub-Tab */
        <div className="space-y-4">
          <div className="card-athletic rounded-2xl p-4 space-y-3">
            <div className="flex items-center gap-2">
              <BookmarkPlus className="w-4 h-4 text-emerald-400" />
              <h3 className="text-sm font-bold text-zinc-100">
                Mevcut Öğünü Hızlı Şablon Olarak Kaydet
              </h3>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <select
                value={sourceMealType}
                onChange={(e) => setSourceMealType(e.target.value as MealType)}
                className="rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              >
                {MEAL_ORDER.map((m) => {
                  const cnt = (dayData?.entries || []).filter((e) => e.meal_type === m).length;
                  return (
                    <option key={m} value={m}>
                      {MEAL_LABELS[m]} ({cnt} kalem)
                    </option>
                  );
                })}
              </select>
              <input
                type="text"
                placeholder="Şablon adı (Örn: Klasik Tavuk + Pilav)"
                value={newTplName}
                onChange={(e) => setNewTplName(e.target.value)}
                className="rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
              <button
                onClick={handleSaveCurrentMealAsTemplate}
                className="rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-sm py-2 px-4 flex items-center justify-center gap-1.5"
              >
                <Check className="w-4 h-4" />
                Şablon Yap
              </button>
            </div>
          </div>

          {loadingTemplates ? (
            <div className="py-10 flex justify-center text-zinc-400">
              <Loader2 className="w-5 h-5 animate-spin text-emerald-400" />
            </div>
          ) : templates.length === 0 ? (
            <div className="card-athletic rounded-2xl p-8 text-center text-zinc-400 text-sm">
              Henüz kayıtlı öğün şablonun yok. Bugüne bir öğün ekledikten sonra yukarıdan şablon
              oluşturabilirsin.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {templates.map((tpl) => (
                <div
                  key={tpl.id}
                  className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h4 className="text-sm font-bold text-zinc-100">{tpl.name}</h4>
                        <p className="text-xs text-zinc-400">
                          {MEAL_LABELS[tpl.meal_type] || tpl.meal_type} •{' '}
                          <span className="text-emerald-300 font-bold tabular-nums">
                            {fmtNum(Math.round(tpl.total_calories))} kcal
                          </span>
                        </p>
                      </div>
                      <button
                        onClick={() => handleDeleteTemplate(tpl)}
                        className="p-1.5 text-zinc-500 hover:text-rose-400"
                        aria-label="Şablonu sil"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                    <div className="flex items-center gap-3 mt-2 text-[11px] tabular-nums">
                      <span className="text-cyan-300 font-semibold">
                        P {fmtNum(tpl.total_protein_g, 0)}g
                      </span>
                      <span className="text-amber-300 font-semibold">
                        K {fmtNum(tpl.total_carbs_g, 0)}g
                      </span>
                      <span className="text-rose-300 font-semibold">
                        Y {fmtNum(tpl.total_fat_g, 0)}g
                      </span>
                    </div>
                    <ul className="mt-2.5 space-y-1 text-xs text-zinc-400">
                      {(tpl.items || []).map((item, i) => (
                        <li key={i} className="flex justify-between">
                          <span className="truncate">
                            {item.food_name || `Besin #${item.food_id}`}
                          </span>
                          <span className="tabular-nums text-zinc-300 ml-2 shrink-0">
                            {fmtNum(item.grams, item.grams < 5 ? 1 : 0)}g (
                            {item.state === 'cooked' ? 'pişmiş' : 'çiğ'})
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="grid grid-cols-2 gap-2 pt-2 border-t border-zinc-800/80">
                    <button
                      onClick={() => handleApplyTemplate(tpl, 'planned')}
                      className="py-2 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 text-xs font-bold"
                    >
                      Bugüne Planla
                    </button>
                    <button
                      onClick={() => handleApplyTemplate(tpl, 'eaten')}
                      className="py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 text-xs font-bold"
                    >
                      Yedim Ekle ✓
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {quickDrawerMeal && (
        <QuickFoodDrawer
          date={selectedDate}
          initialMealType={quickDrawerMeal}
          allFoods={allFoods}
          onClose={() => setQuickDrawerMeal(null)}
          onEntryAdded={(food, grams, state, mealType) => {
            loadTemplatesAndDay();
            triggerPostMealCheckForFood(food, grams, state, mealType);
          }}
          onSelectForDetail={(food, mealType) => {
            setSelectedMealForModal(mealType);
            setSelectedFood(food);
          }}
          onOpenBarcode={() => setBarcodeModalOpen(true)}
          onImportedExternal={(saved) => {
            setAllFoods((prev) =>
              prev.some((f) => f.id === saved.id)
                ? prev.map((f) => (f.id === saved.id ? saved : f))
                : [saved, ...prev]
            );
          }}
          onToast={onToast}
        />
      )}

      {barcodeModalOpen && (
        <BarcodeScannerModal
          onClose={() => setBarcodeModalOpen(false)}
          onFoodFound={handleBarcodeFoodFound}
        />
      )}

      {selectedFood && (
        <AddFoodModal
          food={selectedFood}
          date={selectedDate}
          initialMealType={selectedMealForModal}
          onClose={() => setSelectedFood(null)}
          onSubmit={handleAddEntry}
        />
      )}

      {customModalOpen && (
        <CustomFoodModal
          editFood={editingCustomFood}
          availableCategories={allCategories}
          onClose={() => {
            setCustomModalOpen(false);
            setEditingCustomFood(null);
          }}
          onSaved={(food, isEdit) => {
            onToast('success', isEdit ? `"${food.name}" güncellendi.` : `"${food.name}" kataloğa eklendi.`);
            loadFoods();
            if (!isEdit) setSelectedFood(food);
          }}
        />
      )}
    </div>
  );
};
