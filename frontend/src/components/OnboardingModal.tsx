import React, { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, ArrowRight, Check, Flame, Info, Sparkles, X } from 'lucide-react';
import type { Profile, ProfileUpdateInput } from '../types/api';
import { api } from '../lib/api';
import { ACTIVITY_LABELS, MEAL_PATTERN_LABELS, fmtNum } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';
import { NumericInput } from './NumericInput';

interface OnboardingModalProps {
  profile: Profile;
  onComplete: (updated: Profile) => void;
  onSkip: () => void;
}

type GoalMode = 'cut' | 'maintain' | 'bulk';

function goalModeFromWeeklyLoss(val?: number | null): GoalMode {
  const n = Number(val ?? 0);
  if (n > 0.001) return 'cut';
  if (n < -0.001) return 'bulk';
  return 'maintain';
}

export const OnboardingModal: React.FC<OnboardingModalProps> = ({
  profile,
  onComplete,
  onSkip,
}) => {
  useModalBehavior(true, onSkip);

  const initialWeekly = profile.weekly_loss_target_kg ?? 0.5;
  const [step, setStep] = useState<'welcome' | 'form'>('welcome');
  const [goalMode, setGoalMode] = useState<GoalMode>(() => goalModeFromWeeklyLoss(initialWeekly));
  const [weeklySpeed, setWeeklySpeed] = useState<number>(() =>
    Math.abs(initialWeekly) > 0 ? Math.abs(initialWeekly) : 0.5
  );
  const [form, setForm] = useState<ProfileUpdateInput>({
    name: profile?.name || '',
    age: profile.age || 22,
    gender: profile.gender || 'male',
    height_cm: profile.height_cm || 178,
    current_weight_kg: profile.current_weight_kg || 82,
    target_weight_kg: profile.target_weight_kg || 74,
    weekly_loss_target_kg: initialWeekly,
    activity_level: profile.activity_level || 'moderate',
    training_days_per_week: profile.training_days_per_week ?? 5,
    daily_step_goal: profile.daily_step_goal ?? 10000,
    meal_pattern: profile.meal_pattern || '3_ogun',
    supplements: profile?.supplements ?? '',
    allergies: profile.allergies || '',
    manual_macros: false,
  });

  const handleGoalModeChange = (next: GoalMode) => {
    setGoalMode(next);
    if (next === 'maintain') {
      setForm((prev) => ({ ...prev, weekly_loss_target_kg: 0 }));
      return;
    }
    if (next === 'cut') {
      const speed = Math.round(Math.min(2.0, Math.max(0.1, weeklySpeed || 0.5)) * 100) / 100;
      setWeeklySpeed(speed);
      setForm((prev) => ({ ...prev, weekly_loss_target_kg: speed }));
      return;
    }
    const baseBulk = weeklySpeed > 1.5 || weeklySpeed < 0.1 ? 0.25 : weeklySpeed;
    const speed = Math.round(Math.min(1.5, Math.max(0.1, baseBulk)) * 100) / 100;
    setWeeklySpeed(speed);
    setForm((prev) => ({ ...prev, weekly_loss_target_kg: -speed }));
  };

  const handleSpeedChange = (v: number | null) => {
    if (goalMode === 'maintain') return;
    const maxSpeed = goalMode === 'cut' ? 2.0 : 1.5;
    if (v === null) {
      setWeeklySpeed(0);
      setForm((prev) => ({ ...prev, weekly_loss_target_kg: 0 }));
      return;
    }
    const clamped = Math.round(Math.min(maxSpeed, Math.max(0, v)) * 100) / 100;
    setWeeklySpeed(clamped);
    setForm((prev) => ({
      ...prev,
      weekly_loss_target_kg: goalMode === 'cut' ? clamped : -clamped,
    }));
  };

  const [preview, setPreview] = useState<Profile | null>(profile);
  const [calculating, setCalculating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (step !== 'form') return;
    let active = true;
    const timer = setTimeout(() => {
      setCalculating(true);
      api
        .calculateProfile(form)
        .then((res) => {
          if (active) setPreview(res);
        })
        .catch(() => {})
        .finally(() => {
          if (active) setCalculating(false);
        });
    }, 220);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [form, step]);

  const speedGuide = useMemo(() => {
    const bw = Number(form.current_weight_kg) || 76;
    const low = Math.round(bw * 0.005 * 10) / 10;
    const high = Math.round(bw * 0.0075 * 10) / 10;
    const rate = Number(form.weekly_loss_target_kg) || 0;
    const pctBw = bw > 0 ? (rate / bw) * 100 : 0;
    const fallbackWarn =
      rate > 0 && (rate > bw * 0.0085 || (preview && preview.target_calories < preview.bmr * 1.05))
        ? `Seçtiğin hız agresif (haftada vücut ağırlığının %${fmtNum(
            pctBw,
            2
          )}'i). Kas kütleni ve antrenman gücünü korumak için ${fmtNum(low, 1)}–${fmtNum(
            high,
            1
          )} kg/hafta bandı (ISSN / Eric Helms rehberi) önerilir.`
        : null;
    return {
      low,
      high,
      warning: rate > 0 ? preview?.deficit_warning || fallbackWarn : null,
    };
  }, [form.current_weight_kg, form.weekly_loss_target_kg, preview]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      let signedWeekly = 0;
      if (goalMode === 'cut') {
        const mag = Math.abs(form.weekly_loss_target_kg ?? weeklySpeed ?? 0.5);
        signedWeekly = Math.round(Math.min(2.0, Math.max(0.1, mag || 0.5)) * 100) / 100;
      } else if (goalMode === 'bulk') {
        const mag = Math.abs(form.weekly_loss_target_kg ?? weeklySpeed ?? 0.25);
        signedWeekly = -Math.round(Math.min(1.5, Math.max(0.1, mag || 0.25)) * 100) / 100;
      }
      const saved = await api.updateProfile({
        ...form,
        weekly_loss_target_kg: signedWeekly,
        onboarding_completed: true,
      });
      onComplete(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Profil kaydedilemedi.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/80 backdrop-blur-md" onClick={onSkip} />
      <div className="relative w-full sm:max-w-2xl bg-[#111115] border border-zinc-800 rounded-t-3xl sm:rounded-3xl p-5 sm:p-7 safe-bottom max-h-[92dvh] overflow-y-auto shadow-2xl">
        {step === 'welcome' ? (
          <div className="text-center py-4 space-y-5">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-emerald-500/25 via-cyan-500/15 to-amber-500/15 border border-emerald-500/35 flex items-center justify-center">
              <Sparkles className="w-8 h-8 text-emerald-400" />
            </div>
            <div className="space-y-2 max-w-md mx-auto">
              <h2 className="text-2xl font-extrabold tracking-tight text-zinc-50">
                Kalori Takip&apos;e Hoş Geldin!
              </h2>
              <p className="text-sm text-zinc-400 leading-relaxed">
                Sana özel bilimsel BMR, TDEE, kas koruyucu protein ve günlük kalori hedeflerini
                hesaplayalım. Hem planlama hem de AI Koç yorumların tamamen vücut verilerine göre
                kişiselleşecek.
              </p>
            </div>

            <div className="grid grid-cols-3 gap-2.5 max-w-lg mx-auto text-left">
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3">
                <p className="text-xs font-bold text-emerald-400">Canlı Hedef</p>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Mifflin-St Jeor + 2.0g/kg kas koruyucu protein
                </p>
              </div>
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3">
                <p className="text-xs font-bold text-amber-400">What-If Denge</p>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Plansız öğünü kalan planından otomatik dengeler
                </p>
              </div>
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3">
                <p className="text-xs font-bold text-cyan-400">AI Koç & Hafıza</p>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Dününü, idmanını ve su tutumunu hatırlar
                </p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-center gap-2.5 pt-2">
              <button
                onClick={() => setStep('form')}
                className="w-full sm:w-auto px-7 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-sm flex items-center justify-center gap-2 transition-all"
              >
                Hemen Başla
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                onClick={onSkip}
                className="w-full sm:w-auto px-5 py-3 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-300 font-semibold text-sm transition-colors"
              >
                Şimdilik Geç, Sonra Doldur
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSave} className="space-y-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-extrabold text-zinc-50">Kişisel Profil & Hedef Kurulumu</h2>
                <p className="text-xs text-zinc-400">
                  Değerleri değiştirdikçe altta BMR, TDEE ve makroların anlık hesaplanır.
                </p>
              </div>
              <button
                type="button"
                onClick={onSkip}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400 hover:text-zinc-100"
                title="Şimdilik geç"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {error && (
              <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
                {error}
              </div>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="col-span-2">
                <label className="text-xs text-zinc-400 block mb-1">Adın</label>
                <input
                  type="text"
                  value={form.name || ''}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Cinsiyet</label>
                <select
                  value={form.gender}
                  onChange={(e) => setForm({ ...form, gender: e.target.value })}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                >
                  <option value="male">Erkek</option>
                  <option value="female">Kadın</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Yaş</label>
                <NumericInput
                  min={14}
                  max={90}
                  value={form.age}
                  onValueChange={(v) => setForm({ ...form, age: v ?? undefined })}
                  placeholder="22"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>

              <div>
                <label className="text-xs text-zinc-400 block mb-1">Boy (cm)</label>
                <NumericInput
                  min={130}
                  max={230}
                  value={form.height_cm}
                  onValueChange={(v) => setForm({ ...form, height_cm: v ?? undefined })}
                  placeholder="178"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Mevcut Kilo (kg)</label>
                <NumericInput
                  allowDecimal
                  min={35}
                  max={250}
                  value={form.current_weight_kg}
                  onValueChange={(v) => setForm({ ...form, current_weight_kg: v ?? undefined })}
                  placeholder="76"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Hedef Kilo (kg)</label>
                <NumericInput
                  allowDecimal
                  min={35}
                  max={250}
                  value={form.target_weight_kg}
                  onValueChange={(v) => setForm({ ...form, target_weight_kg: v ?? undefined })}
                  placeholder="70"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm font-bold text-emerald-300 tabular-nums"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">
                  {goalMode === 'bulk'
                    ? 'Haftalık Alım (kg)'
                    : goalMode === 'maintain'
                    ? 'Haftalık Değişim (kg)'
                    : 'Haftalık Hız (kg)'}
                </label>
                <NumericInput
                  allowDecimal
                  min={goalMode === 'maintain' ? 0 : 0.1}
                  max={goalMode === 'cut' ? 2.0 : goalMode === 'bulk' ? 1.5 : 0}
                  disabled={goalMode === 'maintain'}
                  fallbackOnBlur={goalMode === 'cut' ? 0.5 : goalMode === 'bulk' ? 0.25 : 0}
                  value={goalMode === 'maintain' ? 0 : weeklySpeed || null}
                  onValueChange={handleSpeedChange}
                  placeholder={goalMode === 'bulk' ? '0.25' : goalMode === 'maintain' ? '0' : '0.5'}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums disabled:opacity-50"
                />
              </div>
            </div>

            {/* 3'lü Hedef Mod Seçicisi: Kilo Ver / Koru / Kilo Al */}
            <div className="space-y-2">
              <label className="text-xs text-zinc-400 block">Hedef Modu</label>
              <div className="grid grid-cols-3 gap-2">
                {(
                  [
                    {
                      id: 'cut',
                      label: 'Kilo Ver',
                      sub: 'Kalori açığı',
                      active: 'bg-emerald-500/20 border-emerald-500/60 text-emerald-300',
                    },
                    {
                      id: 'maintain',
                      label: 'Koru',
                      sub: 'TDEE dengesi',
                      active: 'bg-cyan-500/20 border-cyan-500/60 text-cyan-300',
                    },
                    {
                      id: 'bulk',
                      label: 'Kilo Al',
                      sub: 'Kalori fazlası',
                      active: 'bg-amber-500/20 border-amber-500/60 text-amber-300',
                    },
                  ] as const
                ).map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => handleGoalModeChange(m.id)}
                    className={`px-3 py-2 rounded-xl border text-left transition-colors ${
                      goalMode === m.id
                        ? m.active
                        : 'bg-zinc-900/90 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    <p className="text-xs font-bold">{m.label}</p>
                    <p className="text-[10px] opacity-80">{m.sub}</p>
                  </button>
                ))}
              </div>
            </div>

            {/* ISSN / Eric Helms Bilimsel Hız Rehberi + Hızlı Hız Çipleri */}
            <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3 space-y-2">
              {goalMode === 'cut' ? (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold text-cyan-300 flex items-center gap-1.5">
                      <Info className="w-3.5 h-3.5 shrink-0" />
                      ISSN / Eric Helms Bilimsel Hız Rehberi (vücut ağırlığının %0.5–%0.75&apos;i)
                    </span>
                    <div className="flex items-center gap-1">
                      {[
                        { label: 'Koruma (0.4)', val: 0.4 },
                        { label: `İdeal (${fmtNum(speedGuide.high, 1)})`, val: speedGuide.high },
                        { label: 'Hızlı (0.7)', val: 0.7 },
                      ].map((p) => (
                        <button
                          key={p.label}
                          type="button"
                          onClick={() => handleSpeedChange(p.val)}
                          className={`px-2 py-0.5 rounded-lg text-[10px] font-bold border transition-colors ${
                            Math.abs((form.weekly_loss_target_kg ?? 0) - p.val) < 0.05
                              ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300'
                              : 'bg-zinc-950 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                          }`}
                        >
                          {p.label} kg/hf
                        </button>
                      ))}
                    </div>
                  </div>
                  <p className="text-[11px] text-zinc-400">
                    {fmtNum(form.current_weight_kg, 1)} kg için kas koruyucu optimum aralık:{' '}
                    <strong className="text-emerald-300">
                      {fmtNum(speedGuide.low, 1)}–{fmtNum(speedGuide.high, 1)} kg/hafta
                    </strong>
                    .
                  </p>
                </>
              ) : goalMode === 'maintain' ? (
                <p className="text-[11px] text-cyan-300 flex items-center gap-1.5">
                  <Info className="w-3.5 h-3.5 shrink-0" />
                  Kilo koruma modunda haftalık hedef <strong>0 kg</strong> olarak ayarlanır ve günlük
                  kalori hedefin TDEE&apos;ye eşitlenir.
                </p>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold text-amber-300 flex items-center gap-1.5">
                      <Info className="w-3.5 h-3.5 shrink-0" />
                      Temiz Kas Artışı (Lean Bulk) Hız Rehberi
                    </span>
                    <div className="flex items-center gap-1">
                      {[
                        { label: 'Yavaş (0.2)', val: 0.2 },
                        { label: 'İdeal (0.3)', val: 0.3 },
                        { label: 'Hızlı (0.5)', val: 0.5 },
                      ].map((p) => (
                        <button
                          key={p.label}
                          type="button"
                          onClick={() => handleSpeedChange(p.val)}
                          className={`px-2 py-0.5 rounded-lg text-[10px] font-bold border transition-colors ${
                            Math.abs((form.weekly_loss_target_kg ?? 0) + p.val) < 0.05
                              ? 'bg-amber-500/20 border-amber-500/50 text-amber-300'
                              : 'bg-zinc-950 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                          }`}
                        >
                          +{p.label} kg/hf
                        </button>
                      ))}
                    </div>
                  </div>
                  <p className="text-[11px] text-zinc-400">
                    Yağlanmayı minimumda tutarak kas kazanmak için haftada{' '}
                    <strong className="text-amber-300">0.2–0.4 kg</strong> (+220–440 kcal/gün
                    fazla) önerilir.
                  </p>
                </>
              )}

              {speedGuide.warning && (
                <div className="rounded-lg bg-amber-500/12 border border-amber-500/35 p-2.5 flex items-start gap-2 text-xs text-amber-200">
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                  <span>{speedGuide.warning}</span>
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Aktivite Seviyesi</label>
                <select
                  value={form.activity_level}
                  onChange={(e) => setForm({ ...form, activity_level: e.target.value })}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                >
                  {Object.entries(ACTIVITY_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Haftalık İdman Günü</label>
                <NumericInput
                  min={0}
                  max={7}
                  value={form.training_days_per_week}
                  onValueChange={(v) => setForm({ ...form, training_days_per_week: v ?? undefined })}
                  placeholder="4"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Günlük Adım Hedefi</label>
                <NumericInput
                  min={1000}
                  max={30000}
                  value={form.daily_step_goal}
                  onValueChange={(v) => setForm({ ...form, daily_step_goal: v ?? undefined })}
                  placeholder="10000"
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Öğün Düzeni</label>
                <select
                  value={form.meal_pattern}
                  onChange={(e) => setForm({ ...form, meal_pattern: e.target.value })}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                >
                  {Object.entries(MEAL_PATTERN_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Kullandığın Supplementler</label>
                <input
                  type="text"
                  placeholder="Kreatin, Whey, Omega-3, D3..."
                  value={form.supplements || ''}
                  onChange={(e) => setForm({ ...form, supplements: e.target.value })}
                  className="w-full rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
            </div>

            {/* Canlı BMR / TDEE / Makro Önizleme */}
            {preview && (
              <div className="rounded-2xl bg-gradient-to-br from-emerald-500/12 via-zinc-900 to-cyan-500/10 border border-emerald-500/30 p-4">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                    <Flame className="w-4 h-4" />
                    Canlı Bilimsel Hedef Önizlemesi
                  </span>
                  {calculating && <span className="text-[11px] text-zinc-400">Hesaplanıyor...</span>}
                </div>
                <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 text-center">
                  <div className="rounded-xl bg-zinc-950/75 p-2">
                    <p className="text-[10px] text-zinc-400">BMR</p>
                    <p className="text-sm font-bold text-zinc-200 tabular-nums">
                      {fmtNum(Math.round(preview.bmr))}
                    </p>
                  </div>
                  <div className="rounded-xl bg-zinc-950/75 p-2">
                    <p className="text-[10px] text-zinc-400">TDEE</p>
                    <p className="text-sm font-bold text-zinc-200 tabular-nums">
                      {fmtNum(Math.round(preview.tdee))}
                    </p>
                  </div>
                  <div className="rounded-xl bg-emerald-500/15 border border-emerald-500/30 p-2">
                    <p className="text-[10px] text-emerald-300 font-semibold">Hedef kcal</p>
                    <p className="text-sm font-extrabold text-emerald-300 tabular-nums">
                      {fmtNum(Math.round(preview.target_calories))}
                    </p>
                  </div>
                  <div className="rounded-xl bg-zinc-950/75 p-2">
                    <p className="text-[10px] text-cyan-400">Protein</p>
                    <p className="text-sm font-bold text-zinc-100 tabular-nums">
                      {fmtNum(Math.round(preview.target_protein_g))}g
                    </p>
                  </div>
                  <div className="rounded-xl bg-zinc-950/75 p-2">
                    <p className="text-[10px] text-amber-400">Karb</p>
                    <p className="text-sm font-bold text-zinc-100 tabular-nums">
                      {fmtNum(Math.round(preview.target_carbs_g))}g
                    </p>
                  </div>
                  <div className="rounded-xl bg-zinc-950/75 p-2">
                    <p className="text-[10px] text-rose-400">Yağ</p>
                    <p className="text-sm font-bold text-zinc-100 tabular-nums">
                      {fmtNum(Math.round(preview.target_fat_g))}g
                    </p>
                  </div>
                </div>
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={onSkip}
                className="px-4 py-2.5 rounded-xl bg-zinc-900 border border-zinc-800 text-zinc-300 text-sm font-medium hover:bg-zinc-800"
              >
                Şimdilik Geç
              </button>
              <button
                type="submit"
                disabled={saving}
                className="flex-1 sm:flex-none px-6 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-sm flex items-center justify-center gap-2"
              >
                <Check className="w-4 h-4" />
                {saving ? 'Kaydediliyor...' : 'Hedefleri Kaydet ve Başla'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
