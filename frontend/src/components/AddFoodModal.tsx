import React, { useMemo, useState } from 'react';
import { Check, Clock, Flame, Scale, X } from 'lucide-react';
import type { EntryStatus, Food, FoodState, MealType } from '../types/api';
import { MEAL_LABELS, MEAL_ORDER, fmtNum, previewFoodMacros } from '../lib/format';
import { getCurrentTimeStr } from '../lib/api';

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
    notes?: string | null;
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
  // Varsayılan her zaman Çiğ! (Kullanıcı isterse Pişmiş seçer)
  const [state, setState] = useState<FoodState>('raw');
  const [grams, setGrams] = useState<number>(food.unit_grams ? Math.round(food.unit_grams) : 100);
  const [mealType, setMealType] = useState<MealType>(initialMealType);
  const [status, setStatus] = useState<EntryStatus>(initialStatus);
  const [loggedAt, setLoggedAt] = useState<string>(getCurrentTimeStr());
  const [notes, setNotes] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);

  const preview = useMemo(() => previewFoodMacros(food, grams, state), [food, grams, state]);

  const unitCount = useMemo(() => {
    if (!food.unit_grams || food.unit_grams <= 0) return null;
    return Math.round((grams / food.unit_grams) * 100) / 100;
  }, [food.unit_grams, grams]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!grams || grams <= 0) return;
    setSubmitting(true);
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
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/75 backdrop-blur-sm" onClick={onClose} />
      <form
        onSubmit={handleSave}
        className="relative w-full sm:max-w-md bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92vh] overflow-y-auto shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-bold text-zinc-50 leading-snug">{food.name}</h3>
            <p className="text-xs text-zinc-400 mt-0.5">
              {[food.brand, food.market_tag, food.category].filter(Boolean).join(' • ')}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg bg-zinc-800/80 text-zinc-400 hover:text-zinc-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Çiğ / Pişmiş Anahtarı */}
        <div className="mb-4">
          <label className="text-xs font-medium text-zinc-400 block mb-1.5">
            Tartım Durumu (Varsayılan: Çiğ)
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
              Pişmiş Tartım
            </button>
          </div>
          {state === 'cooked' && food.cooked_weight_ratio && food.cooked_weight_ratio !== 1 && (
            <p className="text-[11px] text-amber-300/90 mt-1.5">
              Pişme katsayısı {food.cooked_weight_ratio}x → ≈ {fmtNum(preview.effectiveGrams, 1)}g ham
              karşılığı hesaplanır.
            </p>
          )}
        </div>

        {/* Gramaj & Hızlı Birim Butonları */}
        <div className="mb-4">
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-xs font-medium text-zinc-400 flex items-center gap-1.5">
              <Scale className="w-3.5 h-3.5 text-emerald-400" />
              Miktar (gram)
            </label>
            {food.unit_name && food.unit_grams && (
              <span className="text-[11px] text-zinc-400">
                1 {food.unit_name} = {fmtNum(food.unit_grams)}g
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              step="any"
              value={grams}
              onChange={(e) => setGrams(Math.max(0, Number(e.target.value)))}
              className="flex-1 rounded-xl bg-zinc-900 border border-zinc-700/80 px-3.5 py-2.5 text-zinc-100 font-bold tabular-nums focus:outline-none focus:border-emerald-500"
              required
            />
            <span className="text-xs font-semibold text-zinc-400 px-2">gram</span>
          </div>

          <div className="flex flex-wrap gap-1.5 mt-2">
            {food.unit_name && food.unit_grams && (
              <>
                {[1, 2, 3].map((cnt) => (
                  <button
                    key={cnt}
                    type="button"
                    onClick={() => setGrams(Math.round((food.unit_grams || 0) * cnt))}
                    className="px-2.5 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-medium hover:bg-emerald-500/25"
                  >
                    {cnt} {food.unit_name} ({Math.round((food.unit_grams || 0) * cnt)}g)
                  </button>
                ))}
              </>
            )}
            {[50, 100, 150, 200, 300, 500].map((g) => (
              <button
                key={g}
                type="button"
                onClick={() => setGrams(g)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${
                  grams === g
                    ? 'bg-zinc-200 text-zinc-950 border-zinc-200'
                    : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-zinc-700'
                }`}
              >
                {g}g
              </button>
            ))}
          </div>
        </div>

        {/* Canlı Makro Önizleme */}
        <div className="rounded-2xl bg-zinc-900/95 border border-zinc-800 p-3.5 mb-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium text-zinc-400 flex items-center gap-1.5">
              <Flame className="w-3.5 h-3.5 text-emerald-400" />
              Canlı Makro Önizleme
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
              <p className="text-[10px] text-zinc-400 font-semibold">Tuz</p>
              <p className="text-xs font-bold text-zinc-200 tabular-nums">{fmtNum(preview.sodium_mg)}mg</p>
            </div>
          </div>
        </div>

        {/* Öğün ve Durum */}
        <div className="grid grid-cols-2 gap-3 mb-4">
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

        {status === 'eaten' && (
          <div className="grid grid-cols-2 gap-3 mb-4">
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
            <div>
              <label className="text-xs font-medium text-zinc-400 block mb-1">Not (Opsiyonel)</label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Örn: Airfryer, az yağlı"
                className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={submitting || !grams}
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
