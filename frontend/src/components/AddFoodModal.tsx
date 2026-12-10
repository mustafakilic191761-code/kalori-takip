import React, { useMemo, useState } from 'react';
import { Check, Clock, Flame, Scale, UtensilsCrossed, X } from 'lucide-react';
import type { EntryStatus, Food, FoodState, MealType } from '../types/api';
import {
  MEAL_LABELS,
  MEAL_ORDER,
  fmtNum,
  getKitchenMeasuresForFood,
  previewFoodMacros,
  type KitchenMeasure,
} from '../lib/format';
import { getCurrentTimeStr } from '../lib/api';
import { useModalBehavior } from '../lib/useModal';
import { NumericInput } from './NumericInput';

interface AddFoodModalProps {
  food: Food;
  date: string;
  initialMealType?: MealType;
  initialStatus?: EntryStatus;
  onClose: () => void;
  onSubmit: (payload: {
    date: string;
    meal_type: MealType;
    status: EntryStatus;
    food_id: number;
    grams: number;
    state: FoodState;
    unit_count?: number | null;
    logged_at?: string | null;
    notes?: string;
  }) => Promise<void>;
}

export const AddFoodModal: React.FC<AddFoodModalProps> = ({
  food,
  date,
  initialMealType = 'ogle',
  initialStatus = 'planned',
  onClose,
  onSubmit,
}) => {
  useModalBehavior(true, onClose);

  // Ürünün kendi default_state'ini koru (pişmiş Lahmacun/Menemen "pişmiş", çiğ Pirinç/Tavuk "çiğ" açılır!)
  const [state, setState] = useState<FoodState>(food.default_state === 'cooked' ? 'cooked' : 'raw');
  const effectiveServingGrams =
    food.serving_grams && food.serving_grams > 0
      ? food.serving_grams
      : food.unit_grams && food.unit_grams > 0
      ? food.unit_grams
      : null;
  const hasServingPortion =
    Boolean(effectiveServingGrams && effectiveServingGrams !== 100) ||
    Boolean(food.serving_label && food.serving_label.trim().length > 0);
  const servingBaseGrams = effectiveServingGrams || 100;
  const initialGrams = effectiveServingGrams ?? 100;
  const [gramsVal, setGramsVal] = useState<number | null>(initialGrams);
  const [selectedMeasure, setSelectedMeasure] = useState<KitchenMeasure | null>(null);
  const [measureCount, setMeasureCount] = useState<number>(1);
  const [mealType, setMealType] = useState<MealType>(initialMealType);
  const [status, setStatus] = useState<EntryStatus>(initialStatus);
  const [loggedAt, setLoggedAt] = useState<string>(getCurrentTimeStr());
  const [notes, setNotes] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const kitchenMeasures = useMemo(() => getKitchenMeasuresForFood(food), [food]);

  const grams = gramsVal !== null && Number.isFinite(gramsVal) && gramsVal > 0 ? gramsVal : 0;

  const preview = useMemo(() => previewFoodMacros(food, grams, state), [food, grams, state]);

  const unitCount = useMemo(() => {
    if (!food.unit_grams || food.unit_grams <= 0 || grams <= 0) return null;
    return Math.round((grams / food.unit_grams) * 100) / 100;
  }, [food.unit_grams, grams]);

  const applyKitchenMeasure = (measure: KitchenMeasure, count: number) => {
    setSelectedMeasure(measure);
    setMeasureCount(count);
    const totalG = Math.round(measure.grams * count * 10) / 10;
    setGramsVal(totalG);
    const countText = Number.isInteger(count) ? String(count) : fmtNum(count, 1);
    setNotes(`${countText} ${measure.label.toLowerCase()}`);
  };

  const applyUnitCount = (cnt: number) => {
    setSelectedMeasure(null);
    const g = Math.round((food.unit_grams || 0) * cnt * 10) / 10;
    setGramsVal(g);
    if (food.unit_name) {
      setNotes(`${cnt} ${food.unit_name}`);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!grams || grams < 0.1) {
      setError('Lütfen en az 0.1 gram (ör. 1 tutam = 0.5g) geçerli bir miktar gir.');
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      await onSubmit({
        date,
        meal_type: mealType,
        status,
        food_id: food.id,
        grams,
        state,
        unit_count: unitCount,
        logged_at: status === 'eaten' ? loggedAt : null,
        notes: notes.trim(),
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Besin kaydedilirken bir hata oluştu.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/75 backdrop-blur-sm" onClick={onClose} />
      <form
        onSubmit={handleSave}
        className="relative w-full sm:max-w-lg bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] overflow-y-auto shadow-2xl space-y-4"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-1.5 flex-wrap">
              <h3 className="text-base font-bold text-zinc-50 leading-snug">{food.name}</h3>
              {Boolean(food.is_estimated) && (
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/35 text-amber-300 font-bold">
                  Esnaf / Taslak Porsiyon
                </span>
              )}
            </div>
            <p className="text-xs text-zinc-400 mt-0.5">
              {[food.brand, food.market_tag, food.category].filter(Boolean).join(' • ')}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg bg-zinc-800/80 text-zinc-400 hover:text-zinc-100"
            aria-label="Kapat"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/35 text-rose-200 text-xs">
            {error}
          </div>
        )}

        {/* Çiğ / Pişmiş Anahtarı */}
        <div>
          <label className="text-xs font-medium text-zinc-400 block mb-1.5">
            Tartım Durumu (Ürün varsayılanı: {food.default_state === 'cooked' ? 'Pişmiş / Hazır' : 'Çiğ'})
          </label>
          <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-zinc-900 border border-zinc-800">
            <button
              type="button"
              onClick={() => setState('raw')}
              className={`py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
                state === 'raw'
                  ? 'bg-emerald-500 text-zinc-950 shadow-sm'
                  : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              Çiğ Tartım (Ham)
            </button>
            <button
              type="button"
              onClick={() => setState('cooked')}
              className={`py-2 px-3 rounded-lg text-xs font-semibold transition-all ${
                state === 'cooked'
                  ? 'bg-amber-400 text-zinc-950 shadow-sm'
                  : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              Pişmiş / Hazır
            </button>
          </div>
          {state !== food.default_state && food.cooked_weight_ratio && food.cooked_weight_ratio !== 1 && (
            <p className="text-[11px] text-amber-300/90 mt-1.5">
              Pişme katsayısı {food.cooked_weight_ratio}x → ≈ {fmtNum(preview.effectiveGrams, 1)}g baz
              karşılığı hesaplanır.
            </p>
          )}
        </div>

        {/* Gramaj & Hızlı Birim Butonları */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <label className="text-xs font-medium text-zinc-400 flex items-center gap-1.5">
              <Scale className="w-3.5 h-3.5 text-emerald-400" />
              Miktar (gram)
            </label>
            {food.serving_label ? (
              <span className="text-[11px] text-amber-300 font-semibold">
                {food.serving_label}
              </span>
            ) : food.unit_name && food.unit_grams ? (
              <span className="text-[11px] text-zinc-400">
                1 {food.unit_name} = {fmtNum(food.unit_grams, food.unit_grams < 5 ? 1 : 0)}g
              </span>
            ) : null}
          </div>

          {hasServingPortion && (
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  {
                    key: '0.5',
                    label: '0.5 porsiyon',
                    grams: Math.round(servingBaseGrams * 0.5 * 10) / 10,
                    note: `0.5 porsiyon${food.serving_label ? ` (${food.serving_label})` : ''}`,
                  },
                  {
                    key: '1',
                    label: `1 adet/porsiyon (${fmtNum(servingBaseGrams, servingBaseGrams < 5 ? 1 : 0)}g)`,
                    grams: Math.round(servingBaseGrams * 10) / 10,
                    note: food.serving_label || '1 porsiyon',
                  },
                  {
                    key: '1.5',
                    label: '1.5',
                    grams: Math.round(servingBaseGrams * 1.5 * 10) / 10,
                    note: `1.5 porsiyon`,
                  },
                  {
                    key: '2',
                    label: '2 adet',
                    grams: Math.round(servingBaseGrams * 2 * 10) / 10,
                    note: `2 porsiyon`,
                  },
                  {
                    key: '100g',
                    label: '100g',
                    grams: 100,
                    note: '',
                  },
                ] as const
              ).map((opt) => {
                const active = Math.abs(grams - opt.grams) < 0.05 && !selectedMeasure;
                return (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => {
                      setSelectedMeasure(null);
                      setGramsVal(opt.grams);
                      if (opt.note) setNotes(opt.note);
                    }}
                    className={`px-2.5 py-1.5 rounded-lg text-xs font-bold border transition-colors ${
                      active
                        ? 'bg-emerald-500 text-zinc-950 border-emerald-400'
                        : 'bg-emerald-500/12 border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/22'
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex items-center gap-2">
            <NumericInput
              allowDecimal
              min={0.1}
              max={10000}
              value={gramsVal}
              onValueChange={(v) => {
                setGramsVal(v);
                setSelectedMeasure(null);
              }}
              placeholder="100"
              className="flex-1 rounded-xl bg-zinc-900 border border-zinc-700/80 px-3.5 py-2.5 text-zinc-100 font-bold tabular-nums focus:outline-none focus:border-emerald-500"
              required
            />
            <span className="text-xs font-semibold text-zinc-400 px-2">gram</span>
          </div>

          {/* Ürünün kendi birimleri + standart gramlar */}
          <div className="flex flex-wrap gap-1.5">
            {food.unit_name && food.unit_grams && (
              <>
                {[1, 2, 3].map((cnt) => (
                  <button
                    key={`u-${cnt}`}
                    type="button"
                    onClick={() => applyUnitCount(cnt)}
                    className="px-2.5 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-medium hover:bg-emerald-500/25"
                  >
                    {cnt} {food.unit_name} ({fmtNum((food.unit_grams || 0) * cnt, (food.unit_grams || 0) < 5 ? 1 : 0)}g)
                  </button>
                ))}
              </>
            )}
            {[50, 100, 150, 200, 300].map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => {
                  setSelectedMeasure(null);
                  setGramsVal(g);
                }}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${
                  Math.abs(grams - g) < 0.05 && !selectedMeasure
                    ? 'bg-zinc-200 text-zinc-950 border-zinc-200'
                    : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-zinc-700'
                }`}
              >
                {g}g
              </button>
            ))}
          </div>

          {/* Pratik Mutfak Ölçüleri (Tutam, Çay/Tatlı/Yemek Kaşığı, Avuç, Kepçe, Bardak) */}
          <div className="rounded-xl bg-zinc-900/80 border border-zinc-800/90 p-3 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-bold text-cyan-300 flex items-center gap-1.5">
                <UtensilsCrossed className="w-3.5 h-3.5" />
                Mutfak Ölçüsü (Hassas tartı yoksa!)
              </span>
              {selectedMeasure && (
                <div className="flex items-center gap-1">
                  {[0.5, 1, 2, 3].map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() => applyKitchenMeasure(selectedMeasure, c)}
                      className={`px-2 py-0.5 rounded-md text-[11px] font-bold border ${
                        measureCount === c
                          ? 'bg-cyan-400 text-zinc-950 border-cyan-300'
                          : 'bg-zinc-950 border-zinc-800 text-zinc-300'
                      }`}
                    >
                      {c}×
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-1.5">
              {kitchenMeasures.map((m) => {
                const active = selectedMeasure?.key === m.key;
                return (
                  <button
                    key={m.key}
                    type="button"
                    onClick={() => applyKitchenMeasure(m, active ? measureCount : 1)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-all ${
                      active
                        ? 'bg-cyan-500/20 border-cyan-400/60 text-cyan-200'
                        : 'bg-zinc-950/90 border-zinc-800 text-zinc-300 hover:border-zinc-700'
                    }`}
                  >
                    {m.label} <span className="text-zinc-500">({fmtNum(m.grams, m.grams < 5 ? 1 : 0)}g)</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Canlı Makro & Sodyum Önizleme */}
        <div className="rounded-2xl bg-zinc-900/95 border border-zinc-800 p-3.5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium text-zinc-400 flex items-center gap-1.5">
              <Flame className="w-3.5 h-3.5 text-emerald-400" />
              Canlı Makro & Sodyum Önizleme
            </span>
            <span className="text-lg font-extrabold text-emerald-400 tabular-nums">
              {fmtNum(preview.calories)} kcal
            </span>
          </div>
          <div className="grid grid-cols-4 gap-2 text-center">
            <div className="rounded-lg bg-zinc-950/80 py-1.5 px-2">
              <p className="text-[10px] text-cyan-400 font-semibold">Protein</p>
              <p className="text-xs font-bold text-zinc-100 tabular-nums">{fmtNum(preview.protein_g, 1)}g</p>
            </div>
            <div className="rounded-lg bg-zinc-950/80 py-1.5 px-2">
              <p className="text-[10px] text-amber-400 font-semibold">Karb</p>
              <p className="text-xs font-bold text-zinc-100 tabular-nums">{fmtNum(preview.carbs_g, 1)}g</p>
            </div>
            <div className="rounded-lg bg-zinc-950/80 py-1.5 px-2">
              <p className="text-[10px] text-rose-400 font-semibold">Yağ</p>
              <p className="text-xs font-bold text-zinc-100 tabular-nums">{fmtNum(preview.fat_g, 1)}g</p>
            </div>
            <div className="rounded-lg bg-zinc-950/80 py-1.5 px-2">
              <p className="text-[10px] text-zinc-400 font-semibold">Sodyum</p>
              <p className="text-xs font-bold text-amber-200 tabular-nums">{fmtNum(preview.sodium_mg)}mg</p>
            </div>
          </div>
        </div>

        {/* Öğün ve Durum */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1.5">Öğün</label>
            <select
              value={mealType}
              onChange={(e) => setMealType(e.target.value as MealType)}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
            >
              {MEAL_ORDER.map((m) => (
                <option key={m} value={m}>
                  {MEAL_LABELS[m]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1.5">Durum</label>
            <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-zinc-900 border border-zinc-800">
              <button
                type="button"
                onClick={() => setStatus('planned')}
                className={`py-1.5 rounded-lg text-xs font-semibold ${
                  status === 'planned' ? 'bg-cyan-500 text-zinc-950' : 'text-zinc-400'
                }`}
              >
                Planla
              </button>
              <button
                type="button"
                onClick={() => setStatus('eaten')}
                className={`py-1.5 rounded-lg text-xs font-semibold ${
                  status === 'eaten' ? 'bg-emerald-500 text-zinc-950' : 'text-zinc-400'
                }`}
              >
                Yedim ✓
              </button>
            </div>
          </div>
        </div>

        {/* Saat (eaten için) & Not (hem planned hem eaten için!) */}
        <div className={`grid gap-3 ${status === 'eaten' ? 'grid-cols-2' : 'grid-cols-1'}`}>
          {status === 'eaten' && (
            <div>
              <label className="text-xs font-medium text-zinc-400 flex items-center gap-1 mb-1">
                <Clock className="w-3 h-3" /> Saat (İdman öncesi için)
              </label>
              <input
                type="time"
                value={loggedAt}
                onChange={(e) => setLoggedAt(e.target.value)}
                className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
            </div>
          )}
          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1">Not / Ölçü (Opsiyonel)</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Örn: 1 tutam, 2 yemek kaşığı, airfryer..."
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting || grams < 0.1}
          className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-sm transition-all active:scale-[0.99]"
        >
          <Check className="w-4 h-4" />
          {submitting
            ? 'Kaydediliyor...'
            : status === 'eaten'
            ? 'Yedim Olarak Kaydet'
            : 'Bugünün Planına Ekle'}
        </button>
      </form>
    </div>
  );
};
