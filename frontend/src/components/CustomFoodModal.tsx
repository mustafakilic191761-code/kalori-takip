import React, { useMemo, useState } from 'react';
import { Check, Plus, X } from 'lucide-react';
import type { Food, FoodCreateInput } from '../types/api';
import { api } from '../lib/api';
import { SEED_FOOD_CATEGORIES } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';

interface CustomFoodModalProps {
  editFood?: Food | null;
  availableCategories?: string[];
  onClose: () => void;
  onSaved: (food: Food, isEdit: boolean) => void;
}

const MARKET_OPTIONS = ['BİM', 'A101', 'Migros', 'CarrefourSA', 'ŞOK', 'Ev Yemeği', 'Dışarıda', 'Genel', 'Özel'];

export const CustomFoodModal: React.FC<CustomFoodModalProps> = ({
  editFood = null,
  availableCategories = [],
  onClose,
  onSaved,
}) => {
  useModalBehavior(true, onClose);

  const categoryOptions = useMemo(() => {
    const merged = new Set<string>([...SEED_FOOD_CATEGORIES, ...availableCategories]);
    if (editFood?.category) merged.add(editFood.category);
    return Array.from(merged);
  }, [availableCategories, editFood?.category]);

  const [form, setForm] = useState<FoodCreateInput>({
    name: editFood?.name || '',
    brand: editFood?.brand || '',
    market_tag: editFood?.market_tag || 'BİM',
    category: editFood?.category || 'Et & Tavuk',
    calories_per_100g: editFood?.calories_per_100g ?? 150,
    protein_per_100g: editFood?.protein_per_100g ?? 20,
    carbs_per_100g: editFood?.carbs_per_100g ?? 5,
    fat_per_100g: editFood?.fat_per_100g ?? 5,
    fiber_per_100g: editFood?.fiber_per_100g ?? 0,
    sodium_mg_per_100g: editFood?.sodium_mg_per_100g ?? 100,
    default_state: editFood?.default_state || 'raw',
    cooked_weight_ratio: editFood?.cooked_weight_ratio ?? 1,
    unit_name: editFood?.unit_name || '',
    unit_grams: editFood?.unit_grams ?? null,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setSaving(true);
    setError('');
    const payload: FoodCreateInput = {
      ...form,
      name: form.name.trim(),
      brand: form.brand?.trim() || 'Özel',
      unit_name: form.unit_name?.trim() || 'porsiyon',
      unit_grams: form.unit_grams && form.unit_grams > 0 ? form.unit_grams : 100,
    };
    try {
      if (editFood) {
        const updated = await api.updateFood(editFood.id, payload);
        onSaved(updated, true);
      } else {
        const created = await api.createFood(payload);
        onSaved(created, false);
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Besin kaydedilemedi.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/75 backdrop-blur-sm" onClick={onClose} />
      <form
        onSubmit={handleSubmit}
        className="relative w-full sm:max-w-lg bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] overflow-y-auto shadow-2xl space-y-4"
      >
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-zinc-50">
              {editFood ? 'Özel Ürünü Düzenle' : 'Kendi Ürününü Ekle'}
            </h3>
            <p className="text-xs text-zinc-400">Ambalaj arkasındaki 100g etiket değerlerini gir.</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400 hover:text-zinc-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="sm:col-span-2">
            <label className="text-xs font-medium text-zinc-400 block mb-1">Ürün Adı *</label>
            <input
              type="text"
              required
              placeholder="Örn: Dost Yüksek Proteinli Süt"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1">Marka</label>
            <input
              type="text"
              placeholder="Örn: Dost, Pınar, İçim"
              value={form.brand || ''}
              onChange={(e) => setForm({ ...form, brand: e.target.value })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1">Market / Kaynak</label>
            <select
              value={form.market_tag}
              onChange={(e) => setForm({ ...form, market_tag: e.target.value })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              {MARKET_OPTIONS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1">Kategori</label>
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              {categoryOptions.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-400 block mb-1">Varsayılan Hal</label>
            <select
              value={form.default_state}
              onChange={(e) =>
                setForm({ ...form, default_state: e.target.value as 'raw' | 'cooked' })
              }
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              <option value="raw">Çiğ / Paket Hali (100g)</option>
              <option value="cooked">Pişmiş / Hazır (100g)</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
          <div>
            <label className="text-[11px] font-semibold text-emerald-400 block mb-1">Kalori / 100g</label>
            <input
              type="number"
              step="any"
              min={0}
              required
              value={form.calories_per_100g}
              onChange={(e) => setForm({ ...form, calories_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-cyan-400 block mb-1">Protein (g)</label>
            <input
              type="number"
              step="any"
              min={0}
              required
              value={form.protein_per_100g}
              onChange={(e) => setForm({ ...form, protein_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-amber-400 block mb-1">Karb (g)</label>
            <input
              type="number"
              step="any"
              min={0}
              required
              value={form.carbs_per_100g}
              onChange={(e) => setForm({ ...form, carbs_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-rose-400 block mb-1">Yağ (g)</label>
            <input
              type="number"
              step="any"
              min={0}
              required
              value={form.fat_per_100g}
              onChange={(e) => setForm({ ...form, fat_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] font-medium text-zinc-400 block mb-1">Lif (g)</label>
            <input
              type="number"
              step="any"
              min={0}
              value={form.fiber_per_100g ?? 0}
              onChange={(e) => setForm({ ...form, fiber_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] font-medium text-zinc-400 block mb-1">Sodyum (mg)</label>
            <input
              type="number"
              step="any"
              min={0}
              value={form.sodium_mg_per_100g ?? 0}
              onChange={(e) => setForm({ ...form, sodium_mg_per_100g: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          <div>
            <label className="text-[11px] text-zinc-400 block mb-1">Birim Adı</label>
            <input
              type="text"
              placeholder="adet / ölçek"
              value={form.unit_name || ''}
              onChange={(e) => setForm({ ...form, unit_name: e.target.value })}
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
          <div>
            <label className="text-[11px] text-zinc-400 block mb-1">1 Birim (g)</label>
            <input
              type="number"
              step="any"
              min={0.1}
              placeholder="Örn: 30"
              value={form.unit_grams ?? ''}
              onChange={(e) =>
                setForm({ ...form, unit_grams: e.target.value ? Number(e.target.value) : null })
              }
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-[11px] text-zinc-400 block mb-1">Pişme Oranı</label>
            <input
              type="number"
              step="any"
              min={0.1}
              max={15}
              value={form.cooked_weight_ratio ?? 1}
              onChange={(e) =>
                setForm({ ...form, cooked_weight_ratio: Number(e.target.value) || 1 })
              }
              className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-sm"
        >
          {editFood ? <Check className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
          {saving ? 'Kaydediliyor...' : editFood ? 'Değişiklikleri Kaydet' : 'Kataloğa Kaydet'}
        </button>
      </form>
    </div>
  );
};
