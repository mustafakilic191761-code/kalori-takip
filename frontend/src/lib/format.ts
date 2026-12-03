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

export const SEED_FOOD_CATEGORIES: string[] = [
  'Et & Tavuk',
  'Balık & Deniz Ürünleri',
  'Yumurta & Süt Ürünleri',
  'Tahıl & Bakliyat',
  'Ekmek & Hamur İşi',
  'Sebze',
  'Meyve',
  'Yağ & Kuruyemiş',
  'Baharat & Tuz',
  'Ev Yemeği',
  'Fast Food & Dışarıda',
  'Tatlı & Atıştırmalık',
  'İçecek',
  'Supplement',
  'Genel',
];

export interface KitchenMeasure {
  key: string;
  label: string;
  grams: number;
}

export function getKitchenMeasuresForFood(food: Food): KitchenMeasure[] {
  const n = normalizeTr(`${food.name} ${food.category}`);
  const isOil = n.includes('yag') || n.includes('zeytinyagi') || n.includes('tereyag') || n.includes('hindistan cevizi');
  const isSpiceOrSalt =
    n.includes('tuz') ||
    n.includes('biber') ||
    n.includes('baharat') ||
    n.includes('tarcin') ||
    n.includes('kimyon') ||
    n.includes('kekik') ||
    n.includes('sumak') ||
    n.includes('zerdecal') ||
    n.includes('kore') ||
    n.includes('nane');
  const isDenseSpoon =
    n.includes('yogurt') ||
    n.includes('bal') ||
    n.includes('pekmez') ||
    n.includes('salca') ||
    n.includes('fistik ezmesi') ||
    n.includes('tahin') ||
    n.includes('recel');
  const isOat = n.includes('yulaf') || n.includes('granola') || n.includes('musli');
  const isGrain = n.includes('pirinc') || n.includes('bulgur') || n.includes('mercimek') || n.includes('nohut') || n.includes('fasulye');

  return [
    { key: 'tutam', label: 'Tutam', grams: 0.5 },
    { key: 'cay_kasigi', label: 'Çay Kaşığı', grams: isOil ? 4.5 : isSpiceOrSalt ? 3 : 5 },
    { key: 'tatli_kasigi', label: 'Tatlı Kaşığı', grams: isOil ? 8 : 10 },
    { key: 'yemek_kasigi', label: 'Yemek Kaşığı', grams: isOil ? 10 : isDenseSpoon ? 20 : 15 },
    { key: 'avuc', label: 'Avuç', grams: 28 },
    { key: 'kepce', label: 'Kepçe', grams: 130 },
    { key: 'cay_bardagi', label: 'Çay Bardağı', grams: 100 },
    { key: 'su_bardagi', label: 'Su Bardağı', grams: isOat ? 90 : isGrain ? 180 : 200 },
  ];
}

export const CONTEXT_MODE_LABELS: Record<string, string> = {
  general: 'Genel',
  whatif: 'Bunu Yesem',
  workout: 'Antrenman',
  craving: 'Kriz Modu',
};

/**
 * Computes preview macros for a food item given weight in grams and state ('raw' | 'cooked').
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

/**
 * Turkish-safe normalization: maps uppercase Turkish characters BEFORE .toLowerCase()
 * to avoid JS 'İ'.toLowerCase() === 'i\u0307' combining-dot mismatch.
 */
export function normalizeTr(s: string): string {
  return (s || '')
    .replace(/İ/g, 'i')
    .replace(/I/g, 'i')
    .replace(/Ğ/g, 'g')
    .replace(/Ü/g, 'u')
    .replace(/Ş/g, 's')
    .replace(/Ö/g, 'o')
    .replace(/Ç/g, 'c')
    .toLowerCase()
    .replace(/ı/g, 'i')
    .replace(/ğ/g, 'g')
    .replace(/ü/g, 'u')
    .replace(/ş/g, 's')
    .replace(/ö/g, 'o')
    .replace(/ç/g, 'c')
    .replace(/\u0307/g, '');
}

export interface ModelBadgeMeta {
  label: string;
  tone: 'ollama' | 'cloud' | 'offline';
  isOffline: boolean;
}

export function getModelBadgeMeta(modelUsed?: string | null): ModelBadgeMeta {
  const raw = (modelUsed || '').trim();
  const lower = raw.toLowerCase();
  if (!raw || lower === 'offline-rag' || lower.includes('offline')) {
    return {
      label: 'Çevrimdışı RAG',
      tone: 'offline',
      isOffline: true,
    };
  }
  if (lower.startsWith('ollama/')) {
    return {
      label: `Ollama ${raw.slice(7)}`,
      tone: 'ollama',
      isOffline: false,
    };
  }
  if (lower.startsWith('gemini/')) {
    return {
      label: `Gemini ${raw.slice(7)}`,
      tone: 'cloud',
      isOffline: false,
    };
  }
  if (lower.startsWith('openai_compat/') || lower.startsWith('openai/')) {
    const clean = raw.split('/').slice(1).join('/');
    return {
      label: `API ${clean}`,
      tone: 'cloud',
      isOffline: false,
    };
  }
  if (lower.includes('gemini') || lower.includes('gpt') || lower.includes('llama-3.3')) {
    return { label: raw, tone: 'cloud', isOffline: false };
  }
  return {
    label: `Ollama ${raw}`,
    tone: 'ollama',
    isOffline: false,
  };
}
