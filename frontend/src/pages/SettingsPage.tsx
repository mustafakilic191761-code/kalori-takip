import React, { useEffect, useRef, useState } from 'react';
import {
  Bot,
  Check,
  Cpu,
  Download,
  Eye,
  EyeOff,
  Loader2,
  Save,
  Settings,
  Smartphone,
  Upload,
  Wifi,
  Zap,
} from 'lucide-react';
import type {
  AiSettings,
  AiTestConnectionResponse,
  HealthResponse,
  Profile,
  ProfileUpdateInput,
} from '../types/api';
import { api } from '../lib/api';
import { ACTIVITY_LABELS, MEAL_PATTERN_LABELS, fmtNum } from '../lib/format';

interface SettingsPageProps {
  profile: Profile | null;
  health: HealthResponse | null;
  onProfileUpdated: (profile: Profile) => void;
  onHealthRefresh: () => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  profile,
  health,
  onProfileUpdated,
  onHealthRefresh,
  onToast,
}) => {
  const [pForm, setPForm] = useState<ProfileUpdateInput>({});
  const [savingProfile, setSavingProfile] = useState(false);

  const [aiForm, setAiForm] = useState<AiSettings>({
    provider: 'ollama',
    ollama_url: 'http://127.0.0.1:11434',
    ollama_model: 'qwen2.5:7b',
    api_base_url: 'https://api.openai.com/v1',
    api_key: '',
    api_model: 'gemini-2.5-flash',
    tone: 'samimi',
    enable_auto_web_search: false,
  });
  const [showKey, setShowKey] = useState(false);
  const [loadingAi, setLoadingAi] = useState(true);
  const [savingAi, setSavingAi] = useState(false);
  const [testingAi, setTestingAi] = useState(false);
  const [testResult, setTestResult] = useState<AiTestConnectionResponse | null>(null);
  const [importing, setImporting] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (profile) {
      setPForm({
        name: profile.name,
        age: profile.age,
        gender: profile.gender,
        height_cm: profile.height_cm,
        current_weight_kg: profile.current_weight_kg,
        target_weight_kg: profile.target_weight_kg,
        weekly_loss_target_kg: profile.weekly_loss_target_kg,
        activity_level: profile.activity_level,
        training_days_per_week: profile.training_days_per_week,
        daily_step_goal: profile.daily_step_goal,
        meal_pattern: profile.meal_pattern,
        supplements: profile.supplements,
        allergies: profile.allergies,
        manual_macros: profile.manual_macros,
        target_calories: profile.target_calories,
        target_protein_g: profile.target_protein_g,
        target_carbs_g: profile.target_carbs_g,
        target_fat_g: profile.target_fat_g,
        target_fiber_g: profile.target_fiber_g,
        target_water_ml: profile.target_water_ml,
        onboarding_completed: true,
      });
    }
  }, [profile]);

  useEffect(() => {
    setLoadingAi(true);
    api
      .getAiSettings()
      .then((res) => setAiForm((prev) => ({ ...prev, ...res })))
      .catch(() => {})
      .finally(() => setLoadingAi(false));
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const payload: ProfileUpdateInput = {
        ...pForm,
        age: pForm.age != null ? Math.round(pForm.age) : undefined,
        training_days_per_week:
          pForm.training_days_per_week != null ? Math.round(pForm.training_days_per_week) : undefined,
        daily_step_goal: pForm.daily_step_goal != null ? Math.round(pForm.daily_step_goal) : undefined,
        target_water_ml: pForm.target_water_ml != null ? Math.round(pForm.target_water_ml) : undefined,
        onboarding_completed: true,
      };
      if (pForm.manual_macros) {
        payload.target_calories = pForm.target_calories != null ? Math.round(pForm.target_calories) : undefined;
        payload.target_protein_g = pForm.target_protein_g != null ? Math.round(pForm.target_protein_g) : undefined;
        payload.target_carbs_g = pForm.target_carbs_g != null ? Math.round(pForm.target_carbs_g) : undefined;
        payload.target_fat_g = pForm.target_fat_g != null ? Math.round(pForm.target_fat_g) : undefined;
        payload.target_fiber_g = pForm.target_fiber_g != null ? Math.round(pForm.target_fiber_g) : undefined;
      } else {
        delete payload.target_calories;
        delete payload.target_protein_g;
        delete payload.target_carbs_g;
        delete payload.target_fat_g;
        delete payload.target_fiber_g;
      }
      const updated = await api.updateProfile(payload);
      onProfileUpdated(updated);
      onToast('success', 'Profil ve makro hedeflerin güncellendi!');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Profil kaydedilemedi.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSaveAi = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingAi(true);
    try {
      const updated = await api.updateAiSettings(aiForm);
      setAiForm((prev) => ({ ...prev, ...updated }));
      onHealthRefresh();
      onToast('success', 'AI Koç ayarları kaydedildi!');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'AI ayarları kaydedilemedi.');
    } finally {
      setSavingAi(false);
    }
  };

  const handleTestAi = async () => {
    setTestingAi(true);
    setTestResult(null);
    try {
      await api.updateAiSettings(aiForm);
      const res = await api.testAiConnection(aiForm);
      setTestResult(res);
      onHealthRefresh();
      if (res.ok) onToast('success', 'AI bağlantısı başarılı!');
      else onToast('error', res.message || 'Bağlantı başarısız.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Bağlantı testi başarısız.');
    } finally {
      setTestingAi(false);
    }
  };

  const handleDownloadLora = async () => {
    try {
      await api.downloadLoraExport();
      onToast('success', 'lora_dataset.jsonl indirildi.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'LoRA dışa aktarımı başarısız.');
    }
  };

  const handleExportBackup = async () => {
    try {
      await api.exportBackup();
      onToast('success', 'Tam JSON yedeği indirildi.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Yedek alınamadı.');
    }
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      await api.importBackup(parsed);
      onToast('success', 'Yedek başarıyla geri yüklendi! Sayfa yenileniyor...');
      setTimeout(() => window.location.reload(), 900);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'JSON dosyası okunamadı veya geçersiz.');
    } finally {
      setImporting(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
          <Settings className="w-5 h-5 text-emerald-400" />
          Ayarlar, AI Motoru & Yedekleme
        </h1>
        <p className="text-xs text-zinc-400">
          Profil/makro hedeflerini düzenle, yerel Ollama (RTX 4050) ile Gemini/OpenAI/Groq arasında
          geçiş yap, LoRA ve tam JSON yedeğini al.
        </p>
      </div>

      {/* 1. AI PROVIDER & COACH TONE SETTINGS */}
      <form onSubmit={handleSaveAi} className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4 border-emerald-500/25">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Cpu className="w-5 h-5 text-emerald-400" />
            <div>
              <h2 className="text-base font-extrabold text-zinc-50">AI Sağlayıcı & Koç Tonu</h2>
              <p className="text-xs text-zinc-400">
                Ücretsiz yerel Ollama (RTX 4050 GPU) veya bulut API (Gemini / OpenAI / Groq) seç.
              </p>
            </div>
          </div>
          {loadingAi && <Loader2 className="w-4 h-4 animate-spin text-zinc-400" />}
        </div>

        {/* Provider Switcher Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          {[
            {
              id: 'ollama',
              title: 'Yerel Ollama (Ücretsiz)',
              sub: 'RTX 4050 GPU • Gizli • İnternetsiz',
            },
            {
              id: 'gemini',
              title: 'Google Gemini API',
              sub: 'gemini-2.5-flash / pro',
            },
            {
              id: 'openai_compat',
              title: 'OpenAI / Groq / Özel',
              sub: 'OpenAI uyumlu tüm API uçları',
            },
          ].map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setAiForm({ ...aiForm, provider: p.id })}
              className={`p-3.5 rounded-xl border text-left transition-all ${
                aiForm.provider === p.id
                  ? 'bg-emerald-500/15 border-emerald-500/50 text-zinc-50'
                  : 'bg-zinc-900/80 border-zinc-800 text-zinc-300 hover:border-zinc-700'
              }`}
            >
              <p className="text-xs font-extrabold">{p.title}</p>
              <p className="text-[11px] text-zinc-400 mt-0.5">{p.sub}</p>
            </button>
          ))}
        </div>

        {aiForm.provider === 'ollama' ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-zinc-400 block mb-1">Ollama Sunucu URL</label>
              <input
                type="text"
                value={aiForm.ollama_url || ''}
                onChange={(e) => setAiForm({ ...aiForm, ollama_url: e.target.value })}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
            </div>
            <div>
              <label className="text-xs text-zinc-400 block mb-1">Yerel Model Adı</label>
              <input
                type="text"
                value={aiForm.ollama_model || ''}
                onChange={(e) => setAiForm({ ...aiForm, ollama_model: e.target.value })}
                placeholder="qwen2.5:7b"
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
              {health?.available_models && health.available_models.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {health.available_models.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setAiForm({ ...aiForm, ollama_model: m })}
                      className="text-[10px] px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-emerald-300 hover:border-emerald-500/40"
                    >
                      {m}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {aiForm.provider === 'openai_compat' && (
              <div className="flex flex-wrap gap-1.5">
                <span className="text-[11px] text-zinc-400 mr-1">Hızlı URL:</span>
                {[
                  { label: 'OpenAI', url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
                  { label: 'Groq', url: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile' },
                  { label: 'OpenRouter', url: 'https://openrouter.ai/api/v1', model: 'qwen/qwen-2.5-72b-instruct' },
                ].map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() =>
                      setAiForm({ ...aiForm, api_base_url: preset.url, api_model: preset.model })
                    }
                    className="px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-[11px] font-semibold text-cyan-300 hover:border-cyan-500/40"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {aiForm.provider === 'openai_compat' && (
                <div>
                  <label className="text-xs text-zinc-400 block mb-1">API Base URL</label>
                  <input
                    type="text"
                    value={aiForm.api_base_url || ''}
                    onChange={(e) => setAiForm({ ...aiForm, api_base_url: e.target.value })}
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                  />
                </div>
              )}
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Model Adı</label>
                <input
                  type="text"
                  value={aiForm.api_model || ''}
                  onChange={(e) => setAiForm({ ...aiForm, api_model: e.target.value })}
                  placeholder={aiForm.provider === 'gemini' ? 'gemini-2.5-flash' : 'gpt-4o-mini'}
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
              </div>
              <div className={aiForm.provider === 'gemini' ? 'sm:col-span-2' : ''}>
                <label className="text-xs text-zinc-400 block mb-1">API Anahtarı</label>
                <div className="relative">
                  <input
                    type={showKey ? 'text' : 'password'}
                    value={aiForm.api_key || ''}
                    onChange={(e) => setAiForm({ ...aiForm, api_key: e.target.value })}
                    placeholder="API Key..."
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 pl-3 pr-10 py-2 text-sm text-zinc-100"
                  />
                  <button
                    type="button"
                    onClick={() => setShowKey((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-200"
                  >
                    {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Coach Tone + Auto Web Search */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
          <div>
            <label className="text-xs text-zinc-400 block mb-1.5">AI Koç Konuşma Tonu</label>
            <div className="grid grid-cols-3 gap-1.5">
              {[
                { id: 'samimi', label: 'Samimi Abi' },
                { id: 'dengeli', label: 'Dengeli' },
                { id: 'akademik', label: 'Akademik' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setAiForm({ ...aiForm, tone: t.id })}
                  className={`py-2 rounded-xl text-xs font-bold border transition-colors ${
                    aiForm.tone === t.id
                      ? 'bg-emerald-500 text-zinc-950 border-emerald-400'
                      : 'bg-zinc-950 border-zinc-800 text-zinc-400'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-end">
            <label className="w-full flex items-center justify-between gap-3 p-3 rounded-xl bg-zinc-950 border border-zinc-800 cursor-pointer">
              <div>
                <p className="text-xs font-bold text-zinc-200">Otomatik Makale / Web Taraması</p>
                <p className="text-[11px] text-zinc-500">Yerel bilgi bankası yetmezse EuropePMC/Web tara</p>
              </div>
              <input
                type="checkbox"
                checked={aiForm.enable_auto_web_search}
                onChange={(e) => setAiForm({ ...aiForm, enable_auto_web_search: e.target.checked })}
                className="w-4 h-4 accent-emerald-500 rounded"
              />
            </label>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 pt-1">
          <button
            type="submit"
            disabled={savingAi}
            className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs sm:text-sm flex items-center gap-1.5"
          >
            {savingAi ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            AI Ayarlarını Kaydet
          </button>
          <button
            type="button"
            onClick={handleTestAi}
            disabled={testingAi}
            className="px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-cyan-500/40 text-cyan-300 font-bold text-xs sm:text-sm flex items-center gap-1.5"
          >
            {testingAi ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
            Bağlantıyı Test Et
          </button>
        </div>

        {testResult && (
          <div
            className={`rounded-xl p-3 border text-xs ${
              testResult.ok
                ? 'bg-emerald-500/12 border-emerald-500/35 text-emerald-200'
                : 'bg-rose-500/12 border-rose-500/35 text-rose-200'
            }`}
          >
            <p className="font-bold">
              {testResult.ok ? '✓ Bağlantı Başarılı' : '✗ Bağlantı Hatası'}
              {testResult.latency_ms ? ` (${testResult.latency_ms} ms)` : ''}
            </p>
            {testResult.message && <p className="mt-1">{testResult.message}</p>}
            {testResult.reply_preview && (
              <p className="mt-1 text-zinc-300 italic">&ldquo;{testResult.reply_preview}&rdquo;</p>
            )}
          </div>
        )}
      </form>

      {/* 2. PROFILE & MACRO TARGETS */}
      <form onSubmit={handleSaveProfile} className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-extrabold text-zinc-50">Profil & Hedef Makrolar</h2>
            <p className="text-xs text-zinc-400">
              Otomatik hesaplama veya manuel özel kalori/makro hedefi kullanabilirsin.
            </p>
          </div>
          {profile && (
            <span className="text-xs text-zinc-400 tabular-nums">
              BMR: <strong className="text-zinc-200">{fmtNum(Math.round(profile.bmr))}</strong> • TDEE:{' '}
              <strong className="text-zinc-200">{fmtNum(Math.round(profile.tdee))}</strong>
            </span>
          )}
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Ad</label>
            <input
              type="text"
              value={pForm.name || ''}
              onChange={(e) => setPForm({ ...pForm, name: e.target.value })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Yaş</label>
            <input
              type="number"
              value={pForm.age ?? 22}
              onChange={(e) => setPForm({ ...pForm, age: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Cinsiyet</label>
            <select
              value={pForm.gender || 'male'}
              onChange={(e) => setPForm({ ...pForm, gender: e.target.value })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              <option value="male">Erkek</option>
              <option value="female">Kadın</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Boy (cm)</label>
            <input
              type="number"
              value={pForm.height_cm ?? 178}
              onChange={(e) => setPForm({ ...pForm, height_cm: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Mevcut Kilo (kg)</label>
            <input
              type="number"
              step="0.1"
              value={pForm.current_weight_kg ?? 82}
              onChange={(e) => setPForm({ ...pForm, current_weight_kg: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Hedef Kilo (kg)</label>
            <input
              type="number"
              step="0.1"
              value={pForm.target_weight_kg ?? 74}
              onChange={(e) => setPForm({ ...pForm, target_weight_kg: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-emerald-300 font-bold tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Haftalık Hız (kg)</label>
            <input
              type="number"
              step="0.1"
              value={pForm.weekly_loss_target_kg ?? 0.6}
              onChange={(e) => setPForm({ ...pForm, weekly_loss_target_kg: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Günlük Adım Hedefi</label>
            <input
              type="number"
              step={500}
              value={pForm.daily_step_goal ?? 10000}
              onChange={(e) => setPForm({ ...pForm, daily_step_goal: Number(e.target.value) })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Aktivite Seviyesi</label>
            <select
              value={pForm.activity_level || 'moderate'}
              onChange={(e) => setPForm({ ...pForm, activity_level: e.target.value })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              {Object.entries(ACTIVITY_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Öğün Düzeni</label>
            <select
              value={pForm.meal_pattern || '3_ogun'}
              onChange={(e) => setPForm({ ...pForm, meal_pattern: e.target.value })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            >
              {Object.entries(MEAL_PATTERN_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Supplementler</label>
            <input
              type="text"
              value={pForm.supplements || ''}
              onChange={(e) => setPForm({ ...pForm, supplements: e.target.value })}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
        </div>

        {/* Manual Macro Override */}
        <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3.5 space-y-3">
          <label className="flex items-center justify-between gap-2 cursor-pointer">
            <div>
              <p className="text-xs font-bold text-zinc-200">Manuel Kalori / Makro Hedefi Kullan</p>
              <p className="text-[11px] text-zinc-500">
                Kapalıysa profil verilerinden Mifflin-St Jeor + kas koruyucu protein otomatik hesaplanır.
              </p>
            </div>
            <input
              type="checkbox"
              checked={Boolean(pForm.manual_macros)}
              onChange={(e) => setPForm({ ...pForm, manual_macros: e.target.checked })}
              className="w-4 h-4 accent-emerald-500 rounded"
            />
          </label>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <div>
              <label className="text-[11px] text-emerald-400 font-semibold block mb-1">Kalori</label>
              <input
                type="number"
                disabled={!pForm.manual_macros}
                value={pForm.target_calories ?? 2100}
                onChange={(e) => setPForm({ ...pForm, target_calories: Number(e.target.value) })}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-cyan-400 font-semibold block mb-1">Protein (g)</label>
              <input
                type="number"
                disabled={!pForm.manual_macros}
                value={pForm.target_protein_g ?? 175}
                onChange={(e) => setPForm({ ...pForm, target_protein_g: Number(e.target.value) })}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-amber-400 font-semibold block mb-1">Karb (g)</label>
              <input
                type="number"
                disabled={!pForm.manual_macros}
                value={pForm.target_carbs_g ?? 215}
                onChange={(e) => setPForm({ ...pForm, target_carbs_g: Number(e.target.value) })}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-rose-400 font-semibold block mb-1">Yağ (g)</label>
              <input
                type="number"
                disabled={!pForm.manual_macros}
                value={pForm.target_fat_g ?? 60}
                onChange={(e) => setPForm({ ...pForm, target_fat_g: Number(e.target.value) })}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-zinc-400 font-semibold block mb-1">Su (ml)</label>
              <input
                type="number"
                step={250}
                value={pForm.target_water_ml ?? 3500}
                onChange={(e) => setPForm({ ...pForm, target_water_ml: Number(e.target.value) })}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={savingProfile}
          className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs sm:text-sm flex items-center gap-1.5"
        >
          {savingProfile ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
          Profili & Hedefleri Kaydet
        </button>
      </form>

      {/* 3. iPhone 17 PWA Access + LoRA & Full JSON Backup */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center gap-2 text-cyan-300 font-extrabold text-sm">
            <Smartphone className="w-4 h-4" />
            iPhone 17 Safari &ldquo;Ana Ekrana Ekle&rdquo; (PWA)
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Aynı Wi-Fi ağındayken iPhone 17 Safari&apos;den aşağıdaki yerel adresi aç, ardından{' '}
            <strong className="text-zinc-200">Paylaş → Ana Ekrana Ekle</strong> de. Uygulama tam
            ekran koyu tema PWA olarak çalışır.
          </p>
          <div className="space-y-1.5">
            {(health?.local_network_urls || []).length > 0 ? (
              health!.local_network_urls.map((url) => (
                <div
                  key={url}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-xs font-mono text-emerald-300"
                >
                  <span className="flex items-center gap-2 truncate">
                    <Wifi className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                    {url}
                  </span>
                </div>
              ))
            ) : (
              <p className="text-xs text-zinc-500 font-mono">http://&lt;PC-YEREL-IP&gt;:8080</p>
            )}
          </div>
        </div>

        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-300 font-extrabold text-sm">
            <Bot className="w-4 h-4" />
            LoRA Veri Seti & Tam JSON Yedekleme
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            AI Koç sohbetlerinde 👍 verdiğin yanıtları ChatML formatında LoRA ince ayar veri seti
            olarak indir veya tüm veritabanını JSON yedeğe al/geri yükle.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <button
              type="button"
              onClick={handleDownloadLora}
              className="py-2.5 px-3 rounded-xl bg-violet-500/15 hover:bg-violet-500/25 border border-violet-500/35 text-violet-200 text-xs font-bold flex items-center justify-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              LoRA (.jsonl)
            </button>

            <button
              type="button"
              onClick={handleExportBackup}
              className="py-2.5 px-3 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-200 text-xs font-bold flex items-center justify-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              JSON Yedekle
            </button>

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={importing}
              className="py-2.5 px-3 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-zinc-200 text-xs font-bold flex items-center justify-center gap-1.5"
            >
              {importing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
              Geri Yükle
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              onChange={handleImportFile}
              className="hidden"
            />
          </div>
        </div>
      </div>
    </div>
  );
};
