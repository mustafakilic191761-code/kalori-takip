import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Check,
  Clock,
  Coffee,
  Loader2,
  Pill,
  Plus,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Utensils,
  X,
} from 'lucide-react';
import type {
  MealSupplementReminder,
  MealType,
  SupplementAiReviewResponse,
  SupplementCatalogItem,
  SupplementTimingRule,
  UserSupplement,
  UserSupplementsResponse,
} from '../types/api';
import { api, getCurrentTimeStr } from '../lib/api';
import { MEAL_LABELS, MEAL_ORDER, fmtDateTr } from '../lib/format';
import { MarkdownText } from '../components/MarkdownText';
import { NumericInput } from '../components/NumericInput';

interface SupplementsPageProps {
  selectedDate: string;
  onQuotaRefresh?: () => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const TIMING_RULE_META: Record<
  string,
  { label: string; badgeClass: string }
> = {
  yagli_ogunle: {
    label: 'Yağlı Öğünle',
    badgeClass: 'bg-amber-500/15 border-amber-500/35 text-amber-300',
  },
  herhangi_ogun: {
    label: 'Herhangi Öğün',
    badgeClass: 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300',
  },
  ac_karnina: {
    label: 'Aç Karnına',
    badgeClass: 'bg-rose-500/15 border-rose-500/35 text-rose-300',
  },
  antrenman_oncesi: {
    label: 'Antrenman Öncesi',
    badgeClass: 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300',
  },
  antrenman_sonrasi: {
    label: 'Antrenman Sonrası',
    badgeClass: 'bg-violet-500/15 border-violet-500/35 text-violet-300',
  },
  gece_yatmadan: {
    label: 'Yatmadan Önce',
    badgeClass: 'bg-indigo-500/15 border-indigo-500/35 text-indigo-300',
  },
};

function getTimingMeta(rule?: string | null) {
  return (
    TIMING_RULE_META[rule || 'herhangi_ogun'] || {
      label: rule || 'Günlük',
      badgeClass: 'bg-zinc-800 border-zinc-700 text-zinc-300',
    }
  );
}

function getEvidenceBadge(grade?: string | null) {
  const g = (grade || 'B').toUpperCase();
  if (g === 'A') {
    return {
      text: 'Kanıt A • Güçlü',
      cls: 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300',
    };
  }
  if (g === 'C') {
    return {
      text: 'Kanıt C • Sınırlı',
      cls: 'bg-amber-500/15 border-amber-500/35 text-amber-300',
    };
  }
  return {
    text: 'Kanıt B • Orta',
    cls: 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300',
  };
}

function getReminderStyle(action: string) {
  switch (action) {
    case 'take_now':
      return {
        label: 'ŞİMDİ AL',
        box: 'bg-emerald-500/12 border-emerald-500/35',
        pill: 'bg-emerald-500 text-zinc-950',
      };
    case 'take_with_fatty_meal':
      return {
        label: 'YAĞLI ÖĞÜNLE AL',
        box: 'bg-amber-500/12 border-amber-500/35',
        pill: 'bg-amber-400 text-zinc-950',
      };
    case 'delay':
      return {
        label: 'ERTELE (2 SAAT)',
        box: 'bg-rose-500/12 border-rose-500/35',
        pill: 'bg-rose-500 text-zinc-950',
      };
    case 'tonight':
      return {
        label: 'BU AKŞAM',
        box: 'bg-indigo-500/12 border-indigo-500/35',
        pill: 'bg-indigo-400 text-zinc-950',
      };
    default:
      return {
        label: 'HATIRLATMA',
        box: 'bg-zinc-900 border-zinc-700',
        pill: 'bg-zinc-700 text-zinc-100',
      };
  }
}

export const SupplementsPage: React.FC<SupplementsPageProps> = ({
  selectedDate,
  onQuotaRefresh,
  onToast,
}) => {
  // User's active supplement stack
  const [myData, setMyData] = useState<UserSupplementsResponse | null>(null);
  const [loadingMy, setLoadingMy] = useState(true);
  const [togglingId, setTogglingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // Quick meal-trigger state
  const [triggerTime, setTriggerTime] = useState<string>(() => getCurrentTimeStr());
  const [triggerMealType, setTriggerMealType] = useState<MealType>('ogle');
  const [triggerFatG, setTriggerFatG] = useState<number | null>(15);
  const [triggerCarbsG, setTriggerCarbsG] = useState<number | null>(50);
  const [triggerCaffeineDairy, setTriggerCaffeineDairy] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [triggerReminders, setTriggerReminders] = useState<MealSupplementReminder[] | null>(null);
  const [triggerSummary, setTriggerSummary] = useState<string | null>(null);

  // AI Stack Review
  const [reviewingAi, setReviewingAi] = useState(false);
  const [aiReview, setAiReview] = useState<SupplementAiReviewResponse | null>(null);

  // Catalog state (300+ Turkish supplements)
  const [catalogItems, setCatalogItems] = useState<SupplementCatalogItem[]>([]);
  const [catalogTotal, setCatalogTotal] = useState<number>(0);
  const [categories, setCategories] = useState<string[]>([]);
  const [brands, setBrands] = useState<string[]>([]);
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [q, setQ] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [brandFilter, setBrandFilter] = useState('');
  const [addingCatalogId, setAddingCatalogId] = useState<number | null>(null);

  // Custom Supplement Form
  const [customOpen, setCustomOpen] = useState(false);
  const [customName, setCustomName] = useState('');
  const [customBrand, setCustomBrand] = useState('');
  const [customDose, setCustomDose] = useState('1 kapsül / 5g');
  const [customTiming, setCustomTiming] = useState<SupplementTimingRule>('herhangi_ogun');
  const [customTime, setCustomTime] = useState('12:00');
  const [customNotes, setCustomNotes] = useState('');
  const [savingCustom, setSavingCustom] = useState(false);

  const loadMySupplements = useCallback(async () => {
    setLoadingMy(true);
    try {
      const res = await api.getMySupplements(selectedDate);
      setMyData(res);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Takviye listen yüklenemedi.');
    } finally {
      setLoadingMy(false);
    }
  }, [selectedDate, onToast]);

  useEffect(() => {
    loadMySupplements();
  }, [loadMySupplements]);

  const loadCatalog = useCallback(
    async (searchQ: string, cat: string, br: string) => {
      setLoadingCatalog(true);
      try {
        const res = await api.getSupplementCatalog({
          q: searchQ.trim() || undefined,
          category: cat || undefined,
          brand: br || undefined,
          limit: 60,
        });
        setCatalogItems(res.items);
        setCatalogTotal(res.total ?? res.items.length);
        if (res.categories && res.categories.length > 0) {
          setCategories((prev) => (prev.length > 0 ? prev : res.categories!));
        }
        if (res.brands && res.brands.length > 0) {
          setBrands((prev) => (prev.length > 0 ? prev : res.brands!));
        }
      } catch (err) {
        onToast('error', err instanceof Error ? err.message : 'Supplement kataloğu yüklenemedi.');
      } finally {
        setLoadingCatalog(false);
      }
    },
    [onToast]
  );

  useEffect(() => {
    const t = window.setTimeout(() => {
      loadCatalog(q, categoryFilter, brandFilter);
    }, 220);
    return () => window.clearTimeout(t);
  }, [q, categoryFilter, brandFilter, loadCatalog]);

  const myItems = myData?.items || [];
  const takenCount =
    myData?.taken_count ?? myItems.filter((item) => item.taken_today).length;
  const totalCount =
    myData?.total_active ?? myData?.total_count ?? myItems.length;
  const compliancePct =
    myData?.adherence_pct ??
    myData?.compliance_pct ??
    (totalCount > 0 ? Math.round((takenCount / totalCount) * 100) : 0);

  const ownedCatalogIds = useMemo(() => {
    const s = new Set<number>();
    myItems.forEach((m) => {
      if (m.catalog_id) s.add(m.catalog_id);
    });
    return s;
  }, [myItems]);

  const handleToggleTaken = async (item: UserSupplement, mealContext = '') => {
    setTogglingId(item.id);
    try {
      if (item.taken_today) {
        await api.undoSupplementLog(item.id, selectedDate);
        onToast('info', `${item.name} alındı işareti geri alındı.`);
      } else {
        await api.logSupplementTaken({
          user_supplement_id: item.id,
          date: selectedDate,
          meal_context: mealContext,
        });
        onToast('success', `${item.name} alındı ✓`);
      }
      await loadMySupplements();
      setTriggerReminders((prev) =>
        prev ? prev.filter((r) => r.user_supplement_id !== item.id) : prev
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Takviye kaydı güncellenemedi.');
    } finally {
      setTogglingId(null);
    }
  };

  const handleMarkReminderTaken = async (rem: MealSupplementReminder) => {
    setTogglingId(rem.user_supplement_id);
    try {
      await api.logSupplementTaken({
        user_supplement_id: rem.user_supplement_id,
        date: selectedDate,
        meal_context: `${MEAL_LABELS[triggerMealType]} (${triggerTime})`,
      });
      onToast('success', `${rem.name} alındı ✓`);
      setTriggerReminders((prev) =>
        prev ? prev.filter((r) => r.user_supplement_id !== rem.user_supplement_id) : prev
      );
      await loadMySupplements();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Alındı işaretlenemedi.');
    } finally {
      setTogglingId(null);
    }
  };

  const handleDeleteMySupplement = async (item: UserSupplement) => {
    setDeletingId(item.id);
    try {
      await api.deleteMySupplement(item.id);
      onToast('info', `${item.name} listenden çıkarıldı.`);
      await loadMySupplements();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Takviye silinemedi.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleAddFromCatalog = async (catItem: SupplementCatalogItem) => {
    setAddingCatalogId(catItem.id);
    try {
      await api.addMySupplement({
        catalog_id: catItem.id,
        name: catItem.name,
        brand: catItem.brand,
        category: catItem.category,
        dose: catItem.serving_size,
        timing_rule: catItem.timing_rule,
        reminder_time: catItem.default_time,
      });
      onToast('success', `${catItem.name} takviye listene eklendi!`);
      await loadMySupplements();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Listeye eklenemedi.');
    } finally {
      setAddingCatalogId(null);
    }
  };

  const handleAddCustomSupplement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (customName.trim().length < 2) {
      onToast('error', 'Takviye adı en az 2 karakter olmalıdır.');
      return;
    }
    setSavingCustom(true);
    try {
      await api.addMySupplement({
        name: customName.trim(),
        brand: customBrand.trim() || 'Özel',
        category: 'Özel',
        dose: customDose.trim() || '1 porsiyon',
        timing_rule: customTiming,
        reminder_time: customTime || '12:00',
        notes: customNotes.trim(),
      });
      setCustomName('');
      setCustomBrand('');
      setCustomDose('1 kapsül / 5g');
      setCustomNotes('');
      setCustomOpen(false);
      onToast('success', 'Özel takviye listene eklendi!');
      await loadMySupplements();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Özel takviye eklenemedi.');
    } finally {
      setSavingCustom(false);
    }
  };

  const handleMealTriggerCheck = async (e: React.FormEvent) => {
    e.preventDefault();
    setTriggering(true);
    try {
      const res = await api.triggerMealSupplements({
        date: selectedDate,
        meal_time: triggerTime || getCurrentTimeStr(),
        meal_type: triggerMealType,
        meal_fat_g: triggerFatG ?? 0,
        meal_carbs_g: triggerCarbsG ?? 0,
        has_caffeine_or_dairy: triggerCaffeineDairy,
        meal_note: `${MEAL_LABELS[triggerMealType]} (${triggerTime})`,
      });
      setTriggerReminders(res.reminders || []);
      setTriggerSummary(res.summary || null);
      if (!res.reminders || res.reminders.length === 0) {
        onToast('info', 'Bugün için bekleyen takviye hatırlatması yok — hepsini almışsın!');
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Öğün hatırlatıcısı çalıştırılamadı.');
    } finally {
      setTriggering(false);
    }
  };

  const handleAiReview = async () => {
    setReviewingAi(true);
    try {
      const res = await api.getSupplementAiReview();
      setAiReview(res);
      onQuotaRefresh?.();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'AI Supplement analizi alınamadı.');
    } finally {
      setReviewingAi(false);
    }
  };

  const aiReviewText =
    aiReview?.review || aiReview?.analysis || aiReview?.comment || aiReview?.ai_comment || '';

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
            <Pill className="w-5 h-5 text-cyan-400" />
            Takviye & Vitamin Takibi
          </h1>
          <p className="text-xs text-zinc-400">
            Seçili gün: <span className="text-emerald-300 font-semibold">{fmtDateTr(selectedDate)}</span> •
            Öğün zamanına göre akıllı emilim hatırlatıcısı & 300+ Türkiye supplement kataloğu
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            disabled={reviewingAi || myItems.length === 0}
            onClick={handleAiReview}
            className="px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 transition-all active:scale-95"
          >
            {reviewingAi ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Bot className="w-4 h-4" />
            )}
            {reviewingAi ? 'AI Analiz Ediyor...' : 'AI Supplement Yorumlat'}
          </button>

          <button
            type="button"
            onClick={() => setCustomOpen((v) => !v)}
            className="px-3 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-cyan-500/35 text-cyan-300 text-xs font-bold flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            Özel Takviye Ekle
          </button>
        </div>
      </div>

      {/* Custom Supplement Collapsible Form */}
      {customOpen && (
        <form
          onSubmit={handleAddCustomSupplement}
          className="card-athletic rounded-2xl p-4 space-y-3 border-cyan-500/35"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-cyan-300">Özel Takviye / İlaç / Vitamin Ekle</h2>
            <button
              type="button"
              onClick={() => setCustomOpen(false)}
              className="p-1 text-zinc-400 hover:text-zinc-200"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <input
              type="text"
              required
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              placeholder="Takviye adı (Örn: Vitamin D3 + K2)"
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
            <input
              type="text"
              value={customBrand}
              onChange={(e) => setCustomBrand(e.target.value)}
              placeholder="Marka (Örn: Ocean, Solgar)"
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
            <input
              type="text"
              value={customDose}
              onChange={(e) => setCustomDose(e.target.value)}
              placeholder="Doz (Örn: 5g / 1 kapsül)"
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <select
              value={customTiming}
              onChange={(e) => setCustomTiming(e.target.value as SupplementTimingRule)}
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            >
              <option value="yagli_ogunle">Yağlı Öğünle (D3, Omega-3)</option>
              <option value="herhangi_ogun">Herhangi Öğün (Kreatin, Multi)</option>
              <option value="ac_karnina">Aç Karnına (Demir, B12)</option>
              <option value="antrenman_oncesi">Antrenman Öncesi (Pre-Workout)</option>
              <option value="antrenman_sonrasi">Antrenman Sonrası (Whey, Elektrolit)</option>
              <option value="gece_yatmadan">Yatmadan Önce (Magnezyum, ZMA)</option>
            </select>
            <input
              type="time"
              value={customTime}
              onChange={(e) => setCustomTime(e.target.value)}
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
            <input
              type="text"
              value={customNotes}
              onChange={(e) => setCustomNotes(e.target.value)}
              placeholder="Not (opsiyonel)"
              className="rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingCustom}
              className="px-4 py-2 rounded-xl bg-cyan-400 hover:bg-cyan-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5"
            >
              {savingCustom ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
              Listeme Kaydet
            </button>
          </div>
        </form>
      )}

      {/* 1. Bugünkü Takviyelerim + Uyum Barı */}
      <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-extrabold text-zinc-50 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Bugünkü Takviyelerim
            </h2>
            <p className="text-xs text-zinc-400">
              {totalCount > 0
                ? `${takenCount} / ${totalCount} takviye alındı (%${compliancePct} günlük uyum)`
                : 'Henüz listene takviye eklemedin. Aşağıdaki 300+ Türkiye kataloğundan tek tıkla ekle!'}
            </p>
          </div>
          {totalCount > 0 && (
            <span className="px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-300 text-xs font-extrabold tabular-nums self-start sm:self-auto">
              %{compliancePct}
            </span>
          )}
        </div>

        {totalCount > 0 && (
          <div className="h-2 rounded-full bg-zinc-900 overflow-hidden border border-zinc-800">
            <div
              className="h-full bg-gradient-to-r from-emerald-500 to-cyan-400 transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(0, compliancePct))}%` }}
            />
          </div>
        )}

        {loadingMy ? (
          <div className="py-8 flex items-center justify-center gap-2 text-zinc-400 text-xs">
            <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
            Takviye listen yükleniyor...
          </div>
        ) : myItems.length === 0 ? (
          <div className="rounded-xl bg-zinc-950/70 border border-dashed border-zinc-800 p-6 text-center text-xs text-zinc-400">
            Kreatin, Vitamin D3+K2, Omega-3, Magnezyum gibi günlük takviyelerini aşağıdaki katalogdan
            eklediğinde her öğün sonrası otomatik hatırlatma alırsın.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {myItems.map((item) => {
              const tMeta = getTimingMeta(item.timing_rule);
              const busy = togglingId === item.id;
              return (
                <div
                  key={item.id}
                  className={`rounded-2xl p-3.5 border transition-all flex flex-col justify-between gap-3 ${
                    item.taken_today
                      ? 'bg-emerald-500/10 border-emerald-500/35'
                      : 'bg-zinc-950/80 border-zinc-800'
                  }`}
                >
                  <div className="space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="text-sm font-bold text-zinc-100 leading-snug">
                          {item.name}
                        </h3>
                        <p className="text-[11px] text-zinc-400">
                          {[item.brand, item.dose].filter(Boolean).join(' • ')}
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={deletingId === item.id}
                        onClick={() => handleDeleteMySupplement(item)}
                        className="p-1.5 rounded-lg text-zinc-500 hover:text-rose-400 hover:bg-zinc-900 shrink-0"
                        title="Listeden çıkar"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span
                        className={`px-2 py-0.5 rounded-md border text-[10px] font-bold ${tMeta.badgeClass}`}
                      >
                        {tMeta.label}
                      </span>
                      {item.reminder_time && (
                        <span className="px-2 py-0.5 rounded-md bg-zinc-900 border border-zinc-800 text-[10px] text-zinc-300 font-mono flex items-center gap-1">
                          <Clock className="w-3 h-3 text-zinc-400" />
                          {item.reminder_time}
                        </span>
                      )}
                      {item.taken_today && item.taken_at && (
                        <span className="text-[10px] text-emerald-300 font-semibold">
                          ✓ {item.taken_at.slice(11, 16) || item.taken_at}
                        </span>
                      )}
                    </div>

                    {item.meal_trigger_tip && (
                      <p className="text-[11px] text-zinc-400 leading-relaxed">
                        {item.meal_trigger_tip}
                      </p>
                    )}
                    {item.interaction_warning && (
                      <p className="text-[11px] text-amber-300/90 flex items-start gap-1">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>{item.interaction_warning}</span>
                      </p>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleToggleTaken(item)}
                    className={`w-full py-2 rounded-xl text-xs font-extrabold flex items-center justify-center gap-1.5 transition-all active:scale-[0.99] ${
                      item.taken_today
                        ? 'bg-zinc-900 hover:bg-zinc-800 border border-emerald-500/40 text-emerald-300'
                        : 'bg-emerald-500 hover:bg-emerald-400 text-zinc-950'
                    }`}
                  >
                    {busy ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : item.taken_today ? (
                      <RotateCcw className="w-3.5 h-3.5" />
                    ) : (
                      <Check className="w-3.5 h-3.5" />
                    )}
                    {item.taken_today ? 'Alındı ✓ (Geri Al)' : 'Aldım ✓'}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 2. "Şimdi Öğün Yedim → Ne Almalıyım?" Quick Meal Trigger */}
      <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3.5 border-amber-500/25">
        <div className="flex items-center gap-2">
          <Utensils className="w-4 h-4 text-amber-400" />
          <div>
            <h2 className="text-sm font-extrabold text-zinc-50">
              Şimdi Öğün Yedim → Ne Almalıyım?
            </h2>
            <p className="text-xs text-zinc-400">
              Saatini ve öğünün yağ/kahve durumunu seç; bugün henüz almadığın vitamin/kreatinleri
              emilim kuralına göre anında sıralayalım.
            </p>
          </div>
        </div>

        <form onSubmit={handleMealTriggerCheck} className="grid grid-cols-2 sm:grid-cols-12 gap-2.5 items-end">
          <div className="col-span-1 sm:col-span-2">
            <label className="text-[11px] text-zinc-400 block mb-1">Saat</label>
            <input
              type="time"
              value={triggerTime}
              onChange={(e) => setTriggerTime(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100"
            />
          </div>
          <div className="col-span-1 sm:col-span-3">
            <label className="text-[11px] text-zinc-400 block mb-1">Öğün</label>
            <select
              value={triggerMealType}
              onChange={(e) => setTriggerMealType(e.target.value as MealType)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100"
            >
              {MEAL_ORDER.map((m) => (
                <option key={m} value={m}>
                  {MEAL_LABELS[m]}
                </option>
              ))}
            </select>
          </div>
          <div className="col-span-1 sm:col-span-2">
            <label className="text-[11px] text-zinc-400 block mb-1">Yağ (g)</label>
            <NumericInput
              allowDecimal
              min={0}
              max={200}
              value={triggerFatG}
              onValueChange={setTriggerFatG}
              placeholder="15"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100 tabular-nums"
            />
          </div>
          <div className="col-span-1 sm:col-span-2">
            <label className="text-[11px] text-zinc-400 block mb-1">Karb (g)</label>
            <NumericInput
              allowDecimal
              min={0}
              max={500}
              value={triggerCarbsG}
              onValueChange={setTriggerCarbsG}
              placeholder="50"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100 tabular-nums"
            />
          </div>
          <div className="col-span-2 sm:col-span-3">
            <button
              type="submit"
              disabled={triggering}
              className="w-full py-2.5 px-3 rounded-xl bg-amber-400 hover:bg-amber-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center justify-center gap-1.5"
            >
              {triggering ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Sparkles className="w-3.5 h-3.5" />
              )}
              Kontrol Et
            </button>
          </div>

          <label className="col-span-2 sm:col-span-12 inline-flex items-center gap-2 text-xs text-zinc-300 cursor-pointer pt-0.5">
            <input
              type="checkbox"
              checked={triggerCaffeineDairy}
              onChange={(e) => setTriggerCaffeineDairy(e.target.checked)}
              className="w-4 h-4 accent-amber-400 rounded"
            />
            <Coffee className="w-3.5 h-3.5 text-amber-300" />
            Bu öğünde kahve / siyah çay / süt ürünü var (Demir & mineral emilim çakışması kontrolü)
          </label>
        </form>

        {triggerReminders !== null && (
          <div className="space-y-2 pt-1">
            {triggerSummary && (
              <p className="text-xs text-zinc-300 font-medium">{triggerSummary}</p>
            )}
            {triggerReminders.length === 0 ? (
              <p className="text-xs text-emerald-300">
                Bugün için alınmamış takviye uyarısı kalmadı!
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {triggerReminders.map((rem) => {
                  const st = getReminderStyle(rem.action);
                  return (
                    <div
                      key={rem.user_supplement_id}
                      className={`rounded-xl border p-3 flex flex-col justify-between gap-2 ${st.box}`}
                    >
                      <div className="space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-extrabold text-zinc-100">
                            {rem.name}
                          </span>
                          <span className={`px-2 py-0.5 rounded-md text-[10px] font-extrabold ${st.pill}`}>
                            {st.label}
                          </span>
                        </div>
                        <p className="text-[11px] text-zinc-200 leading-relaxed">{rem.message}</p>
                        {rem.suggested_time && (
                          <p className="text-[11px] text-cyan-300 font-mono">
                            Önerilen saat: {rem.suggested_time}
                          </p>
                        )}
                        {rem.warning && (
                          <p className="text-[11px] text-amber-300 flex items-start gap-1">
                            <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                            <span>{rem.warning}</span>
                          </p>
                        )}
                      </div>
                      <button
                        type="button"
                        disabled={togglingId === rem.user_supplement_id}
                        onClick={() => handleMarkReminderTaken(rem)}
                        className="w-full py-1.5 rounded-lg bg-zinc-950/80 hover:bg-emerald-500 hover:text-zinc-950 border border-zinc-700 text-emerald-300 text-[11px] font-bold flex items-center justify-center gap-1 transition-colors"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Aldım ✓
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* 3. AI Supplement Review Result */}
      {aiReviewText && (
        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3 border-emerald-500/35">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Bot className="w-4 h-4 text-emerald-400" />
              <h2 className="text-sm font-extrabold text-emerald-300">
                AI Koç — Bilimsel Supplement Stack Analizi
              </h2>
            </div>
            <div className="flex items-center gap-2">
              {aiReview?.model_used && (
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-zinc-400">
                  {aiReview.model_used}
                </span>
              )}
              <button
                type="button"
                onClick={() => setAiReview(null)}
                className="p-1 text-zinc-400 hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
          <MarkdownText text={aiReviewText} className="text-xs sm:text-sm text-zinc-200 leading-relaxed" />
        </div>
      )}

      {/* 4. Türkiye Supplement Kataloğu (300+ Ürün) */}
      <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3.5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-extrabold text-zinc-50">
              Türkiye Supplement & Vitamin Kataloğu
            </h2>
            <p className="text-xs text-zinc-400">
              {catalogTotal > 0 ? `${catalogTotal} ürün` : '300+ gerçek ürün'} • Kanıt derecesi (A/B/C) ve emilim ipucuyla tek tıkla listene ekle
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-12 gap-2">
          <div className="relative sm:col-span-6">
            <Search className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Kreatin, D3+K2, Magnezyum, Ocean, Hardline, HIQ, Solgar..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-zinc-950 border border-zinc-800 text-xs sm:text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500"
            />
          </div>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="sm:col-span-3 rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2.5 text-xs text-zinc-200"
          >
            <option value="">Tüm Kategoriler</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={brandFilter}
            onChange={(e) => setBrandFilter(e.target.value)}
            className="sm:col-span-3 rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2.5 text-xs text-zinc-200"
          >
            <option value="">Tüm Markalar</option>
            {brands.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </div>

        {loadingCatalog ? (
          <div className="py-10 flex items-center justify-center gap-2 text-zinc-400 text-xs">
            <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
            Katalog yükleniyor...
          </div>
        ) : catalogItems.length === 0 ? (
          <div className="py-8 text-center text-xs text-zinc-400">
            Aramanla eşleşen supplement bulunamadı. Filtreleri temizleyebilir veya yukarıdan "Özel
            Takviye Ekle" ile ekleyebilirsin.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {catalogItems.map((cat) => {
              const tMeta = getTimingMeta(cat.timing_rule);
              const ev = getEvidenceBadge(cat.evidence_grade);
              const alreadyAdded = ownedCatalogIds.has(cat.id);
              const adding = addingCatalogId === cat.id;
              return (
                <div
                  key={cat.id}
                  className="rounded-2xl bg-zinc-950/80 border border-zinc-800/90 p-3.5 flex flex-col justify-between gap-2.5"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="text-sm font-bold text-zinc-100 leading-snug">
                          {cat.name}
                        </h3>
                        <p className="text-[11px] text-zinc-400">
                          {[cat.brand, cat.category, cat.serving_size].filter(Boolean).join(' • ')}
                        </p>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-md border text-[10px] font-bold shrink-0 ${ev.cls}`}
                      >
                        {ev.text}
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span
                        className={`px-2 py-0.5 rounded-md border text-[10px] font-bold ${tMeta.badgeClass}`}
                      >
                        {tMeta.label}
                      </span>
                      {cat.key_ingredients && (
                        <span className="text-[10px] text-zinc-400 truncate max-w-full">
                          {cat.key_ingredients}
                        </span>
                      )}
                    </div>

                    {cat.meal_trigger_tip && (
                      <p className="text-[11px] text-zinc-400 leading-relaxed">
                        {cat.meal_trigger_tip}
                      </p>
                    )}
                    {cat.interaction_warning && (
                      <p className="text-[11px] text-amber-300/90 flex items-start gap-1">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>{cat.interaction_warning}</span>
                      </p>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={adding || alreadyAdded}
                    onClick={() => handleAddFromCatalog(cat)}
                    className={`w-full py-2 rounded-xl text-xs font-extrabold flex items-center justify-center gap-1.5 transition-all ${
                      alreadyAdded
                        ? 'bg-emerald-500/15 border border-emerald-500/35 text-emerald-300 cursor-default'
                        : 'bg-zinc-900 hover:bg-emerald-500 hover:text-zinc-950 border border-zinc-700 text-zinc-100'
                    }`}
                  >
                    {adding ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : alreadyAdded ? (
                      <Check className="w-3.5 h-3.5" />
                    ) : (
                      <Plus className="w-3.5 h-3.5" />
                    )}
                    {alreadyAdded ? 'Listende ✓' : 'Listeme Ekle'}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
