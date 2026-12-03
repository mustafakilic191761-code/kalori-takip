import type { Food, FoodState, MealType } from '../types/api';

export function fmtNum(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return new Intl.NumberFormat('tr-TR', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(n);
}

export function fmtSigned(n: number | null | undefined, digits = 1, suffix = ''): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  const sign = n > 0 ? '+' : '';
  return `${sign}${fmtNum(n, digits)}${suffix}`;
}

export function fmtDateTr(dateStr: string): string {
  if (!dateStr) return '';
  const [y, m, d] = dateStr.split('-').map(Number);
  if (!y || !m || !d) return dateStr;
  const dt = new Date(y, m - 1, d);
  return new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric',
    month: 'short',
    weekday: 'short',
  }).format(dt);
}

export function fmtShortDate(dateStr: string): string {
  if (!dateStr) return '';
  const [y, m, d] = dateStr.split('-').map(Number);
  if (!y || !m || !d) return dateStr;
  const dt = new Date(y, m - 1, d);
  return new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric',
    month: 'short',
  }).format(dt);
}

export const MEAL_LABELS: Record<MealType, string> = {
  kahvalti: 'Kahvaltı',
  ogle: 'Öğle',
  aksam: 'Akşam',
  ara_ogun: 'Ara Öğün',
  antrenman_oncesi: 'Antrenman Öncesi',
  antrenman_sonrasi: 'Antrenman Sonrası',
};

export const MEAL_ORDER: MealType[] = [
  'kahvalti',
  'ogle',
  'antrenman_oncesi',
  'antrenman_sonrasi',
  'aksam',
  'ara_ogun',
];

export const MEAL_ICONS: Record<MealType, string> = {
  kahvalti: '☀️',
  ogle: '🍽️',
  aksam: '🌙',
  ara_ogun: '🥜',
  antrenman_oncesi: '⚡',
  antrenman_sonrasi: '💪',
};

export const ACTIVITY_LABELS: Record<string, string> = {
  sedentary: 'Hareketsiz (Masa başı)',
  light: 'Hafif Aktif (Haftada 1-2 idman)',
  moderate: 'Orta Aktif (Haftada 3-5 idman)',
  active: 'Çok Aktif (Haftada 5-6 idman)',
  very_active: 'Atlet / Yoğun Fiziksel İş',
};

export const MEAL_PATTERN_LABELS: Record<string, string> = {
  '2_ogun': '2 Ana Öğün (IF / 16:8)',
  '3_ogun': '3 Ana Öğün',
  '3_ogun_ara': '3 Ana + 1-2 Ara Öğün',
  '4_ogun': '4 Dengeli Öğün (Sporcu)',
  '5_ogun': '5 Öğün (Yüksek Frekans)',
};

export const COACH_TOPICS: Array<{ key: string; label: string; short: string }> = [
  { key: 'fasted_cardio', label: 'Aç Karnına Kardiyo', short: 'Aç Kardiyo' },
  { key: 'carb_strategy', label: 'Karbonhidrat Stratejisi', short: 'Karbonhidrat' },
  { key: 'protein_target', label: 'Protein Hedefi', short: 'Protein' },
  { key: 'deficit_size', label: 'Kalori Açığı Şiddeti', short: 'Kalori Açığı' },
  { key: 'refeed', label: 'Refeed & Cheat Meal', short: 'Refeed' },
  { key: 'cardio_type', label: 'Kardiyo Türü (LISS/HIIT)', short: 'Kardiyo Türü' },
  { key: 'training_in_cut', label: 'Definasyonda Antrenman', short: 'İdman (Cut)' },
  { key: 'water_sodium', label: 'Su & Sodyum Yönetimi', short: 'Su & Tuz' },
  { key: 'supplements', label: 'Supplement Yaklaşımı', short: 'Supplement' },
];

/**
 * Computes preview macros for a food item given weight in grams and state ('raw' | 'cooked').
 * Matches backend logic: food nutritional values are stored per 100g of its `default_state` (mostly raw).
 * If user picks cooked on a raw-default food, raw_equivalent_grams = grams / cooked_weight_ratio.
 */
export function previewFoodMacros(food: Food, grams: number, state: FoodState) {
  const safeGrams = Math.max(0, Number.isFinite(grams) ? grams : 0);
  const ratio = food.cooked_weight_ratio && food.cooked_weight_ratio > 0 ? food.cooked_weight_ratio : 1;

  let effectiveGrams = safeGrams;
  if (food.default_state === 'raw' && state === 'cooked') {
    effectiveGrams = safeGrams / ratio;
  } else if (food.default_state === 'cooked' && state === 'raw') {
    effectiveGrams = safeGrams * ratio;
  }

  const mult = effectiveGrams / 100;
  return {
    effectiveGrams: Math.round(effectiveGrams * 10) / 10,
    calories: Math.round(food.calories_per_100g * mult),
    protein_g: Math.round(food.protein_per_100g * mult * 10) / 10,
    carbs_g: Math.round(food.carbs_per_100g * mult * 10) / 10,
    fat_g: Math.round(food.fat_per_100g * mult * 10) / 10,
    fiber_g: Math.round((food.fiber_per_100g || 0) * mult * 10) / 10,
    sodium_mg: Math.round((food.sodium_mg_per_100g || 0) * mult),
  };
}

export function normalizeTr(s: string): string {
  return s
    .toLowerCase()
    .replace(/ç/g, 'c')
    .replace(/ğ/g, 'g')
    .replace(/ı/g, 'i')
    .replace(/İ/g, 'i')
    .replace(/ö/g, 'o')
    .replace(/ş/g, 's')
    .replace(/ü/g, 'u');
}
