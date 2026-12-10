import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Check,
  Cloud,
  Copy,
  Cpu,
  Crown,
  Download,
  Eye,
  EyeOff,
  Info,
  KeyRound,
  Link2,
  Loader2,
  Lock,
  QrCode,
  Save,
  Settings,
  Share2,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Ticket,
  Trash2,
  Upload,
  UserPlus,
  Users,
  Wifi,
  X,
  Zap,
} from 'lucide-react';
import type {
  AdminOverviewResponse,
  AdminUserStats,
  AiSettings,
  AiTestConnectionResponse,
  AuthUser,
  HealthResponse,
  Profile,
  ProfileUpdateInput,
} from '../types/api';
import { api, setAuthToken } from '../lib/api';
import { ACTIVITY_LABELS, MEAL_PATTERN_LABELS, fmtNum } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';
import { NumericInput } from '../components/NumericInput';
import { NotificationsPwaPanel } from '../components/NotificationsPwaPanel';
import { WidgetSetupPanel } from '../components/WidgetSetupPanel';

interface SettingsPageProps {
  user: AuthUser;
  profile: Profile | null;
  health: HealthResponse | null;
  onProfileUpdated: (profile: Profile) => void;
  onHealthRefresh: () => void;
  onUserRefresh: () => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const GEMINI_PRESETS = ['gemini-3.5-flash-lite', 'gemini-flash-latest', 'gemini-3.1-flash-lite'];

async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fallback below
  }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch {
    return false;
  }
}

function formatShortTimestamp(iso?: string | null): string {
  if (!iso) return 'Henüz yok';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso.slice(0, 10);
  return new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(dt);
}

type GoalMode = 'cut' | 'maintain' | 'bulk';

function goalModeFromWeeklyLoss(val?: number | null): GoalMode {
  const n = Number(val ?? 0);
  if (n > 0.001) return 'cut';
  if (n < -0.001) return 'bulk';
  return 'maintain';
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  user,
  profile,
  health,
  onProfileUpdated,
  onHealthRefresh,
  onUserRefresh,
  onToast,
}) => {
  const isAdmin = Boolean(user.is_admin);

  // Admin Panel State
  const [adminOverview, setAdminOverview] = useState<AdminOverviewResponse | null>(null);
  const [loadingAdmin, setLoadingAdmin] = useState(false);
  const [adminError, setAdminError] = useState<string | null>(null);
  const [inviteCodeInput, setInviteCodeInput] = useState('KALORI2026');
  const [dailyLimitStr, setDailyLimitStr] = useState<string>('40');
  const [savingAdminSettings, setSavingAdminSettings] = useState(false);
  const [resetTarget, setResetTarget] = useState<AdminUserStats | null>(null);
  const [resetNewPassword, setResetNewPassword] = useState('');
  const [resettingPassword, setResettingPassword] = useState(false);
  const [confirmDeleteUserId, setConfirmDeleteUserId] = useState<number | null>(null);
  const [deletingUserId, setDeletingUserId] = useState<number | null>(null);
  const [quickFriendName, setQuickFriendName] = useState('');
  const [creatingQuickUser, setCreatingQuickUser] = useState(false);
  const [magicLoadingUserId, setMagicLoadingUserId] = useState<number | null>(null);
  const [activeMagicShare, setActiveMagicShare] = useState<{
    display_name: string;
    username: string;
    magic_url: string;
    expires_at: string;
    temp_password?: string | null;
    qr_data_url: string | null;
  } | null>(null);

  useModalBehavior(Boolean(resetTarget), () => {
    setResetTarget(null);
    setResetNewPassword('');
  });

  // Profile State
  const [pForm, setPForm] = useState<ProfileUpdateInput>({});
  const [goalMode, setGoalMode] = useState<GoalMode>('cut');
  const [weeklySpeed, setWeeklySpeed] = useState<number>(0.5);
  const [savingProfile, setSavingProfile] = useState(false);

  // AI Settings State
  const [aiForm, setAiForm] = useState<AiSettings>({
    provider: 'ollama',
    ollama_url: 'http://127.0.0.1:11434',
    ollama_model: 'gemma3:4b',
    api_base_url: 'https://api.openai.com/v1',
    api_key: '',
    api_key_masked: '',
    has_api_key: false,
    clear_api_key: false,
    api_model: 'gemini-3.5-flash-lite',
    tone: 'samimi',
    enable_auto_web_search: false,
    env_gemini_configured: false,
  });
  const [showKey, setShowKey] = useState(false);
  const [loadingAi, setLoadingAi] = useState(true);
  const [savingAi, setSavingAi] = useState(false);
  const [testingAi, setTestingAi] = useState(false);
  const [testResult, setTestResult] = useState<AiTestConnectionResponse | null>(null);

  // Change Password State
  const [currentPwd, setCurrentPwd] = useState('');
  const [newPwd, setNewPwd] = useState('');
  const [newPwdConfirm, setNewPwdConfirm] = useState('');
  const [changingPwd, setChangingPwd] = useState(false);

  // Backup Import State
  const [importing, setImporting] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadAdminOverview = useCallback(async () => {
    if (!isAdmin) return;
    setLoadingAdmin(true);
    setAdminError(null);
    try {
      const ov = await api.getAdminOverview();
      setAdminOverview(ov);
      setInviteCodeInput(ov.invite_code || 'KALORI2026');
      setDailyLimitStr(String(ov.daily_ai_limit ?? 40));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Admin paneli yüklenemedi.';
      setAdminError(msg);
      onToast('error', msg);
    } finally {
      setLoadingAdmin(false);
    }
  }, [isAdmin, onToast]);

  useEffect(() => {
    loadAdminOverview();
  }, [loadAdminOverview]);

  useEffect(() => {
    if (profile) {
      const mode = goalModeFromWeeklyLoss(profile.weekly_loss_target_kg);
      const absSpeed = Math.abs(profile.weekly_loss_target_kg ?? 0);
      setGoalMode(mode);
      setWeeklySpeed(absSpeed > 0 ? absSpeed : mode === 'bulk' ? 0.25 : 0.5);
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

  const handleGoalModeChange = (next: GoalMode) => {
    setGoalMode(next);
    if (next === 'maintain') {
      setPForm((prev) => ({ ...prev, weekly_loss_target_kg: 0 }));
      return;
    }
    if (next === 'cut') {
      const speed = Math.round(Math.min(2.0, Math.max(0.1, weeklySpeed || 0.5)) * 100) / 100;
      setWeeklySpeed(speed);
      setPForm((prev) => ({ ...prev, weekly_loss_target_kg: speed }));
      return;
    }
    const baseBulk = weeklySpeed > 1.5 || weeklySpeed < 0.1 ? 0.25 : weeklySpeed;
    const speed = Math.round(Math.min(1.5, Math.max(0.1, baseBulk)) * 100) / 100;
    setWeeklySpeed(speed);
    setPForm((prev) => ({ ...prev, weekly_loss_target_kg: -speed }));
  };

  const handleSpeedChange = (v: number | null) => {
    if (goalMode === 'maintain') return;
    const maxSpeed = goalMode === 'cut' ? 2.0 : 1.5;
    if (v === null) {
      setWeeklySpeed(0);
      setPForm((prev) => ({ ...prev, weekly_loss_target_kg: 0 }));
      return;
    }
    const clamped = Math.round(Math.min(maxSpeed, Math.max(0, v)) * 100) / 100;
    setWeeklySpeed(clamped);
    setPForm((prev) => ({
      ...prev,
      weekly_loss_target_kg: goalMode === 'cut' ? clamped : -clamped,
    }));
  };

  useEffect(() => {
    setLoadingAi(true);
    api
      .getAiSettings()
      .then((res) =>
        setAiForm((prev) => ({
          ...prev,
          ...res,
          api_key: '',
          clear_api_key: false,
        }))
      )
      .catch(() => {})
      .finally(() => setLoadingAi(false));
  }, []);

  const availableOllamaModels = useMemo(() => {
    const set = new Set<string>();
    (health?.available_models || []).forEach((m) => set.add(m));
    if (aiForm.provider === 'ollama') {
      (testResult?.available_models || []).forEach((m) => set.add(m));
    }
    return Array.from(set);
  }, [health?.available_models, testResult?.available_models, aiForm.provider]);

  const availableCloudModels = useMemo(() => {
    if (aiForm.provider === 'ollama') return [];
    return (testResult?.available_models || []).slice(0, 12);
  }, [aiForm.provider, testResult?.available_models]);

  const speedGuide = useMemo(() => {
    const bw = Number(pForm.current_weight_kg) || 76;
    const low = Math.round(bw * 0.005 * 10) / 10;
    const high = Math.round(bw * 0.0075 * 10) / 10;
    const rate = Number(pForm.weekly_loss_target_kg) || 0;
    const pctBw = bw > 0 ? (rate / bw) * 100 : 0;
    const clientWarn =
      rate > 0 && rate > bw * 0.0085
        ? `Seçtiğin hız agresif (haftada vücut ağırlığının %${fmtNum(
            pctBw,
            2
          )}'i). Kas kütleni korumak için ${fmtNum(low, 1)}–${fmtNum(
            high,
            1
          )} kg/hafta bandı önerilir.`
        : null;
    const sameAsSaved =
      pForm.weekly_loss_target_kg === profile?.weekly_loss_target_kg &&
      pForm.current_weight_kg === profile?.current_weight_kg;
    return {
      low,
      high,
      warning: rate > 0 ? (sameAsSaved ? profile?.deficit_warning || clientWarn : clientWarn) : null,
    };
  }, [
    pForm.current_weight_kg,
    pForm.weekly_loss_target_kg,
    profile?.current_weight_kg,
    profile?.weekly_loss_target_kg,
    profile?.deficit_warning,
  ]);

  // Admin Handlers
  const isLocalHost =
    window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  const shareBaseOrigin = useMemo(() => {
    if (isLocalHost && health?.local_network_urls?.[0]) {
      return health.local_network_urls[0].replace(/\/+$/, '');
    }
    return window.location.origin;
  }, [isLocalHost, health?.local_network_urls]);

  const inviteUrl = useMemo(() => {
    const code = encodeURIComponent(adminOverview?.invite_code || inviteCodeInput || 'KALORI2026');
    return `${shareBaseOrigin}/?davet=${code}`;
  }, [adminOverview?.invite_code, inviteCodeInput, shareBaseOrigin]);

  const handleCopyWhatsAppInvite = async () => {
    const code = adminOverview?.invite_code || inviteCodeInput || 'KALORI2026';
    const text = `Selam! Kalori, makro, antrenman ve AI fitness koçu uygulamamız hazır 💪\nBu linkten 10 saniyede kendi gizli hesabını açabilirsin (iPhone Safari'den "Ana Ekrana Ekle" yapmayı unutma):\n${inviteUrl}\nDavet Kodu: ${code}`;
    const ok = await copyTextToClipboard(text);
    if (ok) {
      onToast(
        'success',
        isLocalHost
          ? 'WhatsApp davet linki yerel Wi-Fi adresinle kopyalandı (aynı Wi-Fi ağındakiler açabilir; dış erişim için bulut linkini kullan).'
          : 'WhatsApp davet mesajı ve linki panoya kopyalandı!'
      );
    } else {
      onToast('error', 'Panoya kopyalanamadı, linki manuel seçebilirsin.');
    }
  };

  const handleCopyRawLink = async () => {
    const ok = await copyTextToClipboard(inviteUrl);
    if (ok) {
      onToast(
        'success',
        isLocalHost ? 'Yerel Wi-Fi davet linki kopyalandı!' : 'Davet linki kopyalandı!'
      );
    } else {
      onToast('error', 'Panoya kopyalanamadı.');
    }
  };

  const handleSaveAdminSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsedLimit = parseInt(dailyLimitStr, 10);
    if (!Number.isFinite(parsedLimit) || parsedLimit < 1 || parsedLimit > 1000) {
      onToast('error', 'Günlük AI limiti 1 ile 1000 arasında bir sayı olmalıdır.');
      return;
    }
    setSavingAdminSettings(true);
    try {
      const updated = await api.updateAdminSettings({
        invite_code: inviteCodeInput.trim() || 'KALORI2026',
        daily_ai_limit: parsedLimit,
      });
      setInviteCodeInput(updated.invite_code);
      setDailyLimitStr(String(updated.daily_ai_limit));
      setAdminOverview((prev) =>
        prev
          ? { ...prev, invite_code: updated.invite_code, daily_ai_limit: updated.daily_ai_limit }
          : prev
      );
      onToast('success', 'Davet kodu ve günlük AI kotası güncellendi!');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Admin ayarları kaydedilemedi.');
    } finally {
      setSavingAdminSettings(false);
    }
  };

  const handleResetUserPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetTarget || resetNewPassword.length < 6) {
      onToast('error', 'Yeni şifre en az 6 karakter olmalıdır.');
      return;
    }
    setResettingPassword(true);
    try {
      await api.resetAdminUserPassword(resetTarget.id, resetNewPassword);
      onToast('success', `${resetTarget.display_name} (@${resetTarget.username}) şifresi sıfırlandı.`);
      setResetTarget(null);
      setResetNewPassword('');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şifre sıfırlanamadı.');
    } finally {
      setResettingPassword(false);
    }
  };

  const handleDeleteUser = async (target: AdminUserStats) => {
    setDeletingUserId(target.id);
    try {
      await api.deleteAdminUser(target.id);
      setConfirmDeleteUserId(null);
      onToast('info', `${target.display_name} (@${target.username}) ve tüm verileri silindi.`);
      await loadAdminOverview();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Kullanıcı silinemedi.');
    } finally {
      setDeletingUserId(null);
    }
  };

  const openMagicShareCard = useCallback(
    async (info: {
      display_name: string;
      username: string;
      magic_path: string;
      expires_at: string;
      temp_password?: string | null;
    }) => {
      const cleanPath = info.magic_path.startsWith('/') ? info.magic_path : `/${info.magic_path}`;
      const magicUrl = `${shareBaseOrigin}${cleanPath}`;
      let qrDataUrl: string | null = null;
      try {
        const QRCode = (await import('qrcode')).default;
        qrDataUrl = await QRCode.toDataURL(magicUrl, {
          width: 220,
          margin: 2,
          color: { dark: '#09090b', light: '#ffffff' },
        });
      } catch {
        qrDataUrl = null;
      }
      setActiveMagicShare({
        display_name: info.display_name,
        username: info.username,
        magic_url: magicUrl,
        expires_at: info.expires_at,
        temp_password: info.temp_password ?? null,
        qr_data_url: qrDataUrl,
      });
      return magicUrl;
    },
    [shareBaseOrigin]
  );

  const handleQuickCreateFriend = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = quickFriendName.trim();
    if (trimmed.length < 2) {
      onToast('error', 'Arkadaşının adını en az 2 karakter olarak yaz.');
      return;
    }
    setCreatingQuickUser(true);
    try {
      const res = await api.adminQuickCreateUser({ display_name: trimmed });
      const magicUrl = await openMagicShareCard({
        display_name: res.user.display_name,
        username: res.user.username,
        magic_path: res.magic_path,
        expires_at: res.expires_at,
        temp_password: res.temp_password,
      });
      setQuickFriendName('');
      const copied = await copyTextToClipboard(magicUrl);
      onToast(
        'success',
        copied
          ? `${res.user.display_name} (@${res.user.username}) hesabı açıldı ve giriş linki kopyalandı!`
          : `${res.user.display_name} (@${res.user.username}) hesabı açıldı! QR veya linki paylaşabilirsin.`
      );
      await loadAdminOverview();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hızlı hesap açılamadı.');
    } finally {
      setCreatingQuickUser(false);
    }
  };

  const handleGenerateUserMagicLink = async (target: AdminUserStats) => {
    setMagicLoadingUserId(target.id);
    try {
      const res = await api.adminCreateUserMagicLink(target.id);
      const magicUrl = await openMagicShareCard({
        display_name: res.display_name,
        username: res.username,
        magic_path: res.magic_path,
        expires_at: res.expires_at,
      });
      const copied = await copyTextToClipboard(magicUrl);
      onToast(
        'success',
        copied
          ? `${res.display_name} için taze giriş linki üretildi ve panoya kopyalandı!`
          : `${res.display_name} için taze giriş linki ve QR kod hazır!`
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Giriş linki üretilemedi.');
    } finally {
      setMagicLoadingUserId(null);
    }
  };

  const handleCopyMagicLink = async () => {
    if (!activeMagicShare) return;
    const ok = await copyTextToClipboard(activeMagicShare.magic_url);
    if (ok) {
      onToast('success', `${activeMagicShare.display_name} giriş linki kopyalandı!`);
    } else {
      onToast('error', 'Panoya kopyalanamadı.');
    }
  };

  const handleCopyMagicWhatsApp = async () => {
    if (!activeMagicShare) return;
    const text = `Selam ${activeMagicShare.display_name}! Kalori Takip hesabın hazır 💪\nŞifre girmeden bu linke dokunup tek tıkla girebilirsin (iPhone Safari'den "Ana Ekrana Ekle" yapmayı unutma):\n${activeMagicShare.magic_url}`;
    const ok = await copyTextToClipboard(text);
    if (ok) {
      onToast('success', `${activeMagicShare.display_name} için WhatsApp mesajı kopyalandı!`);
    } else {
      onToast('error', 'Panoya kopyalanamadı.');
    }
  };

  // AI Provider Switch & Save
  const handleSwitchProvider = (nextProvider: string) => {
    setTestResult(null);
    setAiForm((prev) => {
      let nextApiModel = prev.api_model;
      if (
        nextProvider === 'gemini' &&
        (!nextApiModel || !nextApiModel.toLowerCase().includes('gemini'))
      ) {
        nextApiModel = 'gemini-3.5-flash-lite';
      } else if (nextProvider === 'openai_compat' && nextApiModel.toLowerCase().includes('gemini')) {
        nextApiModel = 'gpt-4o-mini';
      }
      return {
        ...prev,
        provider: nextProvider,
        api_model: nextApiModel,
      };
    });
  };

  const handleSaveAi = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingAi(true);
    try {
      let payload: Partial<AiSettings>;
      if (isAdmin) {
        payload = {
          provider: aiForm.provider,
          ollama_url: aiForm.ollama_url,
          ollama_model: aiForm.ollama_model,
          api_base_url: aiForm.api_base_url,
          api_model: aiForm.api_model,
          tone: aiForm.tone,
          enable_auto_web_search: aiForm.enable_auto_web_search,
        };
        if (aiForm.clear_api_key) {
          payload.clear_api_key = true;
          payload.api_key = '';
        } else if (aiForm.api_key.trim()) {
          payload.api_key = aiForm.api_key.trim();
        }
      } else {
        payload = {
          tone: aiForm.tone,
          enable_auto_web_search: aiForm.enable_auto_web_search,
        };
      }
      const updated = await api.updateAiSettings(payload);
      setAiForm((prev) => ({
        ...prev,
        ...updated,
        api_key: '',
        clear_api_key: false,
      }));
      onHealthRefresh();
      onUserRefresh();
      onToast(
        'success',
        isAdmin ? 'AI Koç ve sunucu ayarları kaydedildi!' : 'AI Koç tercihlerin kaydedildi!'
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'AI ayarları kaydedilemedi.');
    } finally {
      setSavingAi(false);
    }
  };

  const handleTestAi = async () => {
    if (!isAdmin) return;
    setTestingAi(true);
    setTestResult(null);
    try {
      const testPayload: Partial<AiSettings> = {
        provider: aiForm.provider,
        ollama_url: aiForm.ollama_url,
        ollama_model: aiForm.ollama_model,
        api_base_url: aiForm.api_base_url,
        api_model: aiForm.api_model,
      };
      if (aiForm.api_key.trim()) {
        testPayload.api_key = aiForm.api_key.trim();
      }
      const res = await api.testAiConnection(testPayload);
      setTestResult(res);
      if (res.ok)
        onToast(
          'success',
          'AI bağlantısı başarılı! Kaydetmek için "AI Ayarlarını Kaydet"e basabilirsin.'
        );
      else onToast('error', res.message || 'Bağlantı başarısız. Mevcut çalışan ayarların korundu.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Bağlantı testi başarısız.');
    } finally {
      setTestingAi(false);
    }
  };

  // Profile Save
  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      let signedWeekly = 0;
      if (goalMode === 'cut') {
        const mag = Math.abs(pForm.weekly_loss_target_kg ?? weeklySpeed ?? 0.5);
        signedWeekly = Math.round(Math.min(2.0, Math.max(0.1, mag || 0.5)) * 100) / 100;
      } else if (goalMode === 'bulk') {
        const mag = Math.abs(pForm.weekly_loss_target_kg ?? weeklySpeed ?? 0.25);
        signedWeekly = -Math.round(Math.min(1.5, Math.max(0.1, mag || 0.25)) * 100) / 100;
      }
      const payload: ProfileUpdateInput = {
        ...pForm,
        weekly_loss_target_kg: signedWeekly,
        age: pForm.age != null ? Math.round(pForm.age) : undefined,
        training_days_per_week:
          pForm.training_days_per_week != null
            ? Math.round(pForm.training_days_per_week)
            : undefined,
        daily_step_goal:
          pForm.daily_step_goal != null ? Math.round(pForm.daily_step_goal) : undefined,
        target_water_ml:
          pForm.target_water_ml != null ? Math.round(pForm.target_water_ml) : undefined,
        onboarding_completed: true,
      };
      if (pForm.manual_macros) {
        payload.target_calories =
          pForm.target_calories != null ? Math.round(pForm.target_calories) : undefined;
        payload.target_protein_g =
          pForm.target_protein_g != null ? Math.round(pForm.target_protein_g) : undefined;
        payload.target_carbs_g =
          pForm.target_carbs_g != null ? Math.round(pForm.target_carbs_g) : undefined;
        payload.target_fat_g =
          pForm.target_fat_g != null ? Math.round(pForm.target_fat_g) : undefined;
        payload.target_fiber_g =
          pForm.target_fiber_g != null ? Math.round(pForm.target_fiber_g) : undefined;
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

  // Change Own Password
  const handleChangeOwnPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPwd.length < 6) {
      onToast('error', 'Yeni şifre en az 6 karakter olmalıdır.');
      return;
    }
    if (newPwd !== newPwdConfirm) {
      onToast('error', 'Yeni şifreler eşleşmiyor.');
      return;
    }
    setChangingPwd(true);
    try {
      const res = await api.changePassword(currentPwd, newPwd);
      if (res?.token) {
        setAuthToken(res.token);
      }
      setCurrentPwd('');
      setNewPwd('');
      setNewPwdConfirm('');
      onToast('success', 'Şifren başarıyla güncellendi!');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Şifre değiştirilemedi.');
    } finally {
      setChangingPwd(false);
    }
  };

  // LoRA & Backup
  const handleDownloadLora = async () => {
    try {
      const res = await api.downloadLoraExport();
      if (res.empty) {
        onToast(
          'info',
          'Henüz dışa aktarılacak 👍 puanlı AI yanıtı yok. Önce AI Koç sohbetinde beğendiğin yanıtları 👍 ile işaretle.'
        );
      } else {
        onToast('success', `lora_dataset.jsonl indirildi (${res.lines} eğitim örneği).`);
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'LoRA dışa aktarımı başarısız.');
    }
  };

  const handleExportBackup = async () => {
    try {
      await api.exportBackup();
      onToast('success', 'Kişisel JSON yedeğin indirildi.');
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

  const friendQuotaUsed = aiForm.daily_ai_used ?? user.daily_ai_used ?? 0;
  const friendQuotaLimit = aiForm.daily_ai_limit ?? user.daily_ai_limit ?? 40;
  const friendQuotaPct =
    friendQuotaLimit && friendQuotaLimit > 0
      ? Math.min(100, Math.round((friendQuotaUsed / friendQuotaLimit) * 100))
      : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
          <Settings className="w-5 h-5 text-emerald-400" />
          {isAdmin ? 'Ayarlar, Admin Paneli & AI Motoru' : 'Ayarlarım, AI Koç & Yedekleme'}
        </h1>
        <p className="text-xs text-zinc-400">
          {isAdmin
            ? 'Arkadaşlarını WhatsApp linkiyle davet et, sunucu AI motorunu yönet, profilini ve yedeklerini kontrol et.'
            : 'Profilini, hedeflerini, AI Koç konuşma tonunu, şifreni ve kişisel yedeğini yönet.'}
        </p>
      </div>

      {/* 0. ADMIN ONLY: FRIENDS & INVITE MANAGEMENT PANEL */}
      {isAdmin && (
        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-5 border-amber-500/35">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-amber-500/15 border border-amber-500/35 flex items-center justify-center shrink-0">
                <Crown className="w-5 h-5 text-amber-400" />
              </div>
              <div>
                <h2 className="text-base font-extrabold text-zinc-50 flex items-center gap-2">
                  Arkadaş & Davet Yönetimi
                  <span className="px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/35 text-[10px] font-bold text-amber-300">
                    ADMIN
                  </span>
                </h2>
                <p className="text-xs text-zinc-400">
                  Kız arkadaşına ve arkadaşlarına tek tıkla WhatsApp davet linki gönder; her hesap
                  %100 izole çalışır.
                </p>
              </div>
            </div>
            {loadingAdmin && <Loader2 className="w-4 h-4 animate-spin text-amber-400" />}
          </div>

          {/* Quick Add Friend — 1-Tap Magic Login Link & Local QR */}
          <div className="rounded-2xl bg-gradient-to-br from-cyan-500/12 via-zinc-950/95 to-emerald-500/10 border border-cyan-500/35 p-4 space-y-3.5">
            <div className="flex items-start justify-between gap-2">
              <div className="space-y-0.5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> Tek Tıkla Arkadaş Ekle (Şifresiz Giriş Linki & QR)
                </span>
                <p className="text-xs text-zinc-400">
                  Sadece adını yaz; hesabı otomatik açılsın, şifresiz giriş linki ve telefon kamerasıyla
                  taranabilir QR kodu anında üretilsin.
                </p>
              </div>
            </div>

            <form
              onSubmit={handleQuickCreateFriend}
              className="flex flex-col sm:flex-row gap-2.5 items-stretch sm:items-center"
            >
              <input
                type="text"
                required
                minLength={2}
                value={quickFriendName}
                onChange={(e) => setQuickFriendName(e.target.value)}
                placeholder="Arkadaşının adı (Örn: Zeynep, Emre, Can)"
                className="flex-1 rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-cyan-400"
              />
              <button
                type="submit"
                disabled={creatingQuickUser || quickFriendName.trim().length < 2}
                className="px-4 py-2.5 rounded-xl bg-cyan-400 hover:bg-cyan-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs sm:text-sm flex items-center justify-center gap-1.5 shrink-0 transition-all active:scale-95"
              >
                {creatingQuickUser ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <UserPlus className="w-4 h-4" />
                )}
                {creatingQuickUser ? 'Oluşturuluyor...' : 'Hesap Aç & Link Üret'}
              </button>
            </form>

            {activeMagicShare && (
              <div className="rounded-2xl bg-zinc-950/90 border border-cyan-500/40 p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-extrabold text-zinc-50">
                        {activeMagicShare.display_name}
                      </span>
                      <span className="text-xs font-mono text-cyan-300">
                        @{activeMagicShare.username}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-[10px] font-bold text-emerald-300">
                        7 Gün / 5 Kullanım
                      </span>
                    </div>
                    <p className="text-[11px] text-zinc-400 mt-0.5">
                      Geçerlilik: {formatShortTimestamp(activeMagicShare.expires_at)} • Şifre girmeden
                      tek dokunuşla giriş yapar.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveMagicShare(null)}
                    className="p-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200"
                    title="Kapat"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="flex flex-col sm:flex-row gap-4 items-center sm:items-start">
                  {activeMagicShare.qr_data_url && (
                    <div className="shrink-0 p-2 rounded-2xl bg-white shadow-lg shadow-black/40">
                      <img
                        src={activeMagicShare.qr_data_url}
                        alt={`${activeMagicShare.display_name} giriş QR kodu`}
                        className="w-40 h-40 sm:w-36 sm:h-36 block"
                      />
                    </div>
                  )}

                  <div className="flex-1 min-w-0 w-full space-y-2.5">
                    <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 px-3 py-2 text-[11px] font-mono text-cyan-200 break-all select-all">
                      {activeMagicShare.magic_url}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={handleCopyMagicLink}
                        className="px-3.5 py-2 rounded-xl bg-cyan-400 hover:bg-cyan-300 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 transition-all active:scale-95"
                      >
                        <Copy className="w-3.5 h-3.5" />
                        Linki Kopyala
                      </button>
                      <button
                        type="button"
                        onClick={handleCopyMagicWhatsApp}
                        className="px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 transition-all active:scale-95"
                      >
                        <Share2 className="w-3.5 h-3.5" />
                        WhatsApp Mesajı Kopyala
                      </button>
                    </div>

                    {activeMagicShare.temp_password && (
                      <p className="text-[11px] text-zinc-500">
                        Yedek geçici şifre:{' '}
                        <span className="font-mono text-zinc-300 select-all">
                          {activeMagicShare.temp_password}
                        </span>
                      </p>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* WhatsApp Invite Share Hero Box */}
          <div className="rounded-2xl bg-gradient-to-br from-emerald-500/12 via-zinc-950/90 to-amber-500/10 border border-emerald-500/30 p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-1 min-w-0">
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-300 flex items-center gap-1.5">
                  <Ticket className="w-3.5 h-3.5" /> Aktif Davet Kodu & Linki
                </span>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="px-3 py-1 rounded-lg bg-amber-500/15 border border-amber-400/40 font-mono text-sm font-extrabold tracking-widest text-amber-200">
                    {adminOverview?.invite_code || inviteCodeInput}
                  </span>
                  <span className="text-xs font-mono text-zinc-400 truncate max-w-full">
                    {inviteUrl}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0 flex-wrap">
                <button
                  type="button"
                  onClick={handleCopyWhatsAppInvite}
                  className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 transition-all active:scale-95"
                >
                  <Share2 className="w-4 h-4" />
                  WhatsApp Davet Linkini Kopyala
                </button>
                <button
                  type="button"
                  onClick={handleCopyRawLink}
                  className="px-3 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-zinc-200 font-bold text-xs flex items-center gap-1.5"
                  title="Sadece URL kopyala"
                >
                  <Link2 className="w-3.5 h-3.5 text-cyan-400" />
                  Linki Kopyala
                </button>
              </div>
            </div>
          </div>

          {/* Invite Code & Daily Friend AI Limit Editor */}
          <form onSubmit={handleSaveAdminSettings} className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
            <div className="sm:col-span-5">
              <label className="text-xs text-zinc-400 block mb-1">Davet Kodu</label>
              <input
                type="text"
                required
                minLength={3}
                value={inviteCodeInput}
                onChange={(e) => setInviteCodeInput(e.target.value.toUpperCase())}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-mono font-bold text-amber-200"
              />
            </div>
            <div className="sm:col-span-4">
              <label className="text-xs text-zinc-400 block mb-1">
                Günlük Arkadaş AI Limiti (mesaj/gün)
              </label>
              <NumericInput
                min={1}
                max={1000}
                value={dailyLimitStr === '' ? null : Number(dailyLimitStr)}
                onValueChange={(v) => setDailyLimitStr(v === null ? '' : String(v))}
                placeholder="40"
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
            <div className="sm:col-span-3">
              <button
                type="submit"
                disabled={savingAdminSettings}
                className="w-full py-2.5 px-4 rounded-xl bg-amber-400 hover:bg-amber-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs sm:text-sm flex items-center justify-center gap-1.5"
              >
                {savingAdminSettings ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}
                Kaydet
              </button>
            </div>
          </form>

          {/* Registered Users Table */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
                <Users className="w-3.5 h-3.5 text-emerald-400" />
                Kayıtlı Kullanıcılar ({adminOverview?.total_users ?? 0})
              </h3>
            </div>

            {adminError ? (
              <div className="rounded-xl bg-rose-500/12 border border-rose-500/35 p-3.5 flex items-center justify-between gap-3 text-xs text-rose-200">
                <span>Kullanıcı listesi yüklenemedi: {adminError}</span>
                <button
                  type="button"
                  onClick={loadAdminOverview}
                  className="px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-400/40 font-bold shrink-0"
                >
                  Tekrar Dene
                </button>
              </div>
            ) : adminOverview && adminOverview.users.length > 0 ? (
              <div className="overflow-x-auto rounded-xl border border-zinc-800/90">
                <table className="w-full text-xs text-left">
                  <thead className="bg-zinc-950/90 text-zinc-400 border-b border-zinc-800">
                    <tr>
                      <th className="px-3 py-2.5 font-bold">Kullanıcı</th>
                      <th className="px-3 py-2.5 font-bold">Son Giriş</th>
                      <th className="px-3 py-2.5 font-bold">Aktivite</th>
                      <th className="px-3 py-2.5 font-bold">Bugün AI</th>
                      <th className="px-3 py-2.5 font-bold text-right">İşlem</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800/70">
                    {adminOverview.users.map((u) => {
                      const isSelf = u.id === user.id;
                      const confirmingDelete = confirmDeleteUserId === u.id;
                      return (
                        <tr key={u.id} className="bg-zinc-900/40 hover:bg-zinc-900/80">
                          <td className="px-3 py-2.5">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="font-bold text-zinc-100">{u.display_name}</span>
                              {u.is_admin && (
                                <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[9px] font-extrabold uppercase">
                                  Admin
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-zinc-500">@{u.username}</p>
                          </td>
                          <td className="px-3 py-2.5 text-zinc-400 whitespace-nowrap">
                            {formatShortTimestamp(u.last_login_at)}
                          </td>
                          <td className="px-3 py-2.5 tabular-nums text-zinc-300 whitespace-nowrap">
                            {u.food_logs_count} öğün • {u.workouts_count} idman • {u.weight_logs_count}{' '}
                            tartı
                          </td>
                          <td className="px-3 py-2.5 tabular-nums whitespace-nowrap">
                            <span className="px-2 py-0.5 rounded-md bg-zinc-950 border border-zinc-800 font-bold text-emerald-300">
                              {u.chat_messages_today}
                              {u.is_admin ? ' / ∞' : ` / ${adminOverview.daily_ai_limit}`}
                            </span>
                          </td>
                          <td className="px-3 py-2.5 text-right whitespace-nowrap">
                            {isSelf ? (
                              <div className="inline-flex items-center gap-1.5">
                                <button
                                  type="button"
                                  disabled={magicLoadingUserId === u.id}
                                  onClick={() => handleGenerateUserMagicLink(u)}
                                  className="px-2 py-1 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 font-semibold text-[11px] inline-flex items-center gap-1 disabled:opacity-50"
                                  title="Tek tıkla giriş linki ve QR üret"
                                >
                                  {magicLoadingUserId === u.id ? (
                                    <Loader2 className="w-3 h-3 animate-spin" />
                                  ) : (
                                    <QrCode className="w-3 h-3" />
                                  )}
                                  Giriş Linki
                                </button>
                                <span className="text-[11px] text-zinc-500">Sen</span>
                              </div>
                            ) : confirmingDelete ? (
                              <div className="inline-flex items-center gap-1">
                                <button
                                  type="button"
                                  disabled={deletingUserId === u.id}
                                  onClick={() => handleDeleteUser(u)}
                                  className="px-2 py-1 rounded-lg bg-rose-500 text-zinc-950 font-bold text-[11px]"
                                >
                                  {deletingUserId === u.id ? '...' : 'Eminim Sil'}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setConfirmDeleteUserId(null)}
                                  className="px-2 py-1 rounded-lg bg-zinc-800 text-zinc-300 text-[11px]"
                                >
                                  İptal
                                </button>
                              </div>
                            ) : (
                              <div className="inline-flex items-center gap-1.5">
                                <button
                                  type="button"
                                  disabled={magicLoadingUserId === u.id}
                                  onClick={() => handleGenerateUserMagicLink(u)}
                                  className="px-2 py-1 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/35 text-cyan-300 font-semibold text-[11px] inline-flex items-center gap-1 disabled:opacity-50"
                                  title="Tek tıkla giriş linki ve QR üret"
                                >
                                  {magicLoadingUserId === u.id ? (
                                    <Loader2 className="w-3 h-3 animate-spin" />
                                  ) : (
                                    <QrCode className="w-3 h-3" />
                                  )}
                                  Giriş Linki
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setResetTarget(u);
                                    setResetNewPassword('');
                                  }}
                                  className="px-2 py-1 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-zinc-200 font-semibold text-[11px]"
                                >
                                  Şifre Sıfırla
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setConfirmDeleteUserId(u.id)}
                                  className="p-1.5 rounded-lg bg-zinc-900 hover:bg-rose-500/20 border border-zinc-800 hover:border-rose-500/40 text-zinc-400 hover:text-rose-300"
                                  title="Kullanıcıyı Sil"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-zinc-500">Kullanıcı listesi yükleniyor...</p>
            )}
          </div>
        </div>
      )}

      {/* 0.5. NOTIFICATIONS, SCHEDULED REMINDERS & PWA INSTALL GUIDE */}
      <NotificationsPwaPanel onToast={onToast} />

      {/* 0.6. LOCKSCREEN & HOMESCREEN LIVE WIDGET CENTER */}
      <WidgetSetupPanel shareBaseOrigin={shareBaseOrigin} onToast={onToast} />

      {/* 1. AI SETTINGS: ADMIN SERVER CONFIG vs FRIEND PREFERENCES */}
      {isAdmin ? (
        <form
          onSubmit={handleSaveAi}
          className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4 border-emerald-500/25"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Cpu className="w-5 h-5 text-emerald-400" />
              <div>
                <h2 className="text-base font-extrabold text-zinc-50">
                  Sunucu AI Motoru & Gemini API
                </h2>
                <p className="text-xs text-zinc-400">
                  Tüm kullanıcıların sohbet edeceği sunucu AI motorunu seç (Yerel Ollama RTX 4050
                  veya 7/24 Bulut Gemini / OpenAI / Groq).
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              {aiForm.env_gemini_configured && (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/40 text-[11px] font-bold text-emerald-300">
                  <Cloud className="w-3.5 h-3.5" />
                  Sunucu GEMINI_API_KEY aktif (7/24 Bulut Hazır)
                </span>
              )}
              {loadingAi && <Loader2 className="w-4 h-4 animate-spin text-zinc-400" />}
            </div>
          </div>

          {/* Provider Switcher Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {[
              {
                id: 'ollama',
                title: 'Yerel Ollama (Ücretsiz)',
                sub: 'RTX 4050 GPU • %100 Gizli • Hızlı',
              },
              {
                id: 'gemini',
                title: 'Google Gemini API',
                sub: '7/24 Bulut • gemini-3.5-flash-lite',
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
                onClick={() => handleSwitchProvider(p.id)}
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
                  placeholder="gemma3:4b"
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                />
                {availableOllamaModels.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 mt-2">
                    <span className="text-[10px] text-zinc-500">Yüklü modeller:</span>
                    {availableOllamaModels.map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setAiForm({ ...aiForm, ollama_model: m })}
                        className={`text-[11px] px-2 py-0.5 rounded-lg border font-semibold transition-colors ${
                          aiForm.ollama_model === m
                            ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-200'
                            : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-emerald-500/40'
                        }`}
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
              {aiForm.provider === 'gemini' && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-zinc-400 mr-1">Gemini Modelleri:</span>
                  {GEMINI_PRESETS.map((gm) => (
                    <button
                      key={gm}
                      type="button"
                      onClick={() => setAiForm({ ...aiForm, api_model: gm })}
                      className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition-colors ${
                        aiForm.api_model === gm
                          ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                          : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-cyan-500/40'
                      }`}
                    >
                      {gm}
                    </button>
                  ))}
                </div>
              )}

              {aiForm.provider === 'openai_compat' && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-zinc-400 mr-1">Hızlı URL:</span>
                  {[
                    { label: 'OpenAI', url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
                    {
                      label: 'Groq',
                      url: 'https://api.groq.com/openai/v1',
                      model: 'llama-3.3-70b-versatile',
                    },
                    {
                      label: 'OpenRouter',
                      url: 'https://openrouter.ai/api/v1',
                      model: 'qwen/qwen-2.5-72b-instruct',
                    },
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
                    placeholder={aiForm.provider === 'gemini' ? 'gemini-3.5-flash-lite' : 'gpt-4o-mini'}
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
                  />
                  {availableCloudModels.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1 mt-1.5">
                      <span className="text-[10px] text-zinc-500">Testten dönen modeller:</span>
                      {availableCloudModels.map((cm) => (
                        <button
                          key={cm}
                          type="button"
                          onClick={() => setAiForm({ ...aiForm, api_model: cm })}
                          className={`text-[10px] px-2 py-0.5 rounded-lg border font-semibold transition-colors ${
                            aiForm.api_model === cm
                              ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                              : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-cyan-500/40'
                          }`}
                        >
                          {cm}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <div className={aiForm.provider === 'gemini' ? 'sm:col-span-2' : ''}>
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-xs text-zinc-400">API Anahtarı</label>
                    {(aiForm.has_db_api_key ?? (aiForm.has_api_key && !aiForm.env_gemini_configured)) &&
                      !aiForm.clear_api_key && (
                        <button
                          type="button"
                          onClick={() =>
                            setAiForm({
                              ...aiForm,
                              api_key: '',
                              clear_api_key: true,
                              has_api_key: false,
                              has_db_api_key: false,
                              api_key_masked: '',
                            })
                          }
                          className="text-[11px] text-rose-400 hover:text-rose-300 flex items-center gap-1 font-semibold"
                        >
                          <Trash2 className="w-3 h-3" /> Anahtarı Temizle
                        </button>
                      )}
                  </div>
                  <div className="relative">
                    <input
                      type={showKey ? 'text' : 'password'}
                      value={aiForm.api_key || ''}
                      onChange={(e) =>
                        setAiForm({ ...aiForm, api_key: e.target.value, clear_api_key: false })
                      }
                      placeholder={
                        aiForm.env_gemini_configured &&
                        aiForm.provider === 'gemini' &&
                        !aiForm.has_db_api_key
                          ? 'Sunucu GEMINI_API_KEY kullanılıyor (değiştirmek için yeni anahtar gir)'
                          : aiForm.has_db_api_key || aiForm.has_api_key
                          ? `Kayıtlı (${aiForm.api_key_masked || '****'}) — değiştirmek için yenisini gir`
                          : 'API anahtarını yapıştır...'
                      }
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
                  {(aiForm.has_db_api_key ?? (aiForm.has_api_key && !aiForm.env_gemini_configured)) &&
                    !aiForm.clear_api_key &&
                    !aiForm.api_key && (
                      <p className="text-[10px] text-emerald-300/90 mt-1 flex items-center gap-1">
                        <KeyRound className="w-3 h-3" />
                        Kayıtlı DB anahtarı ({aiForm.api_key_masked || 'maskeli'}) güvenle
                        korunuyor; boş bırakırsan silinmez.
                      </p>
                    )}
                </div>
              </div>
            </div>
          )}

          {/* Coach Tone + Auto Web Search */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
            <div>
              <label className="text-xs text-zinc-400 block mb-1.5">AI Koç Konuşma Tonun</label>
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
                  <p className="text-[11px] text-zinc-500">
                    Yerel bilgi bankası yetmezse EuropePMC/Web tara
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={aiForm.enable_auto_web_search}
                  onChange={(e) =>
                    setAiForm({ ...aiForm, enable_auto_web_search: e.target.checked })
                  }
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
              {savingAi ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              AI Ayarlarını Kaydet
            </button>
            <button
              type="button"
              onClick={handleTestAi}
              disabled={testingAi}
              className="px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-cyan-500/40 text-cyan-300 font-bold text-xs sm:text-sm flex items-center gap-1.5"
            >
              {testingAi ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Zap className="w-4 h-4" />
              )}
              Bağlantıyı Test Et (Kaydetmeden)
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
      ) : (
        /* FRIEND / NON-ADMIN: CLEAN AI COACH PREFERENCES CARD (NO SERVER KEYS!) */
        <form
          onSubmit={handleSaveAi}
          className="card-athletic rounded-2xl p-4 sm:p-5 space-y-4 border-emerald-500/25"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5 text-emerald-400" />
              <div>
                <h2 className="text-base font-extrabold text-zinc-50">AI Koç Tercihlerim</h2>
                <p className="text-xs text-zinc-400">
                  Sana özel AI Koç konuşma tonunu ve web makale taramasını ayarla.
                </p>
              </div>
            </div>

            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold border self-start sm:self-center ${
                (aiForm.ai_ready ?? health?.ai_ready)
                  ? 'bg-emerald-500/12 border-emerald-500/35 text-emerald-300'
                  : 'bg-amber-500/12 border-amber-500/35 text-amber-300'
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  (aiForm.ai_ready ?? health?.ai_ready) ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              Sunucu AI: {aiForm.active_model || health?.active_model || aiForm.provider || 'Hazır'}
            </span>
          </div>

          {/* Daily AI Quota Card */}
          <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3.5 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-zinc-300">Bugünkü AI Koç Kullanımın</span>
              <span className="font-extrabold tabular-nums text-emerald-300">
                {friendQuotaUsed} / {friendQuotaLimit} mesaj
              </span>
            </div>
            <div className="h-2 rounded-full bg-zinc-800 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  friendQuotaPct >= 100
                    ? 'bg-rose-500'
                    : friendQuotaPct >= 80
                    ? 'bg-amber-400'
                    : 'bg-emerald-400'
                }`}
                style={{ width: `${friendQuotaPct}%` }}
              />
            </div>
            <p className="text-[11px] text-zinc-500">
              Günlük AI mesaj kotan her gece otomatik yenilenir. Kalori, beslenme, tartı ve
              antrenman özellikleri tamamen sınırsızdır.
            </p>
          </div>

          {/* Tone & Web Search */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-zinc-400 block mb-1.5">AI Koç Konuşma Tonu</label>
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { id: 'samimi', label: 'Samimi' },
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
                  <p className="text-[11px] text-zinc-500">Gerektiğinde bilimsel kaynak tara</p>
                </div>
                <input
                  type="checkbox"
                  checked={aiForm.enable_auto_web_search}
                  onChange={(e) =>
                    setAiForm({ ...aiForm, enable_auto_web_search: e.target.checked })
                  }
                  className="w-4 h-4 accent-emerald-500 rounded"
                />
              </label>
            </div>
          </div>

          <button
            type="submit"
            disabled={savingAi}
            className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs sm:text-sm flex items-center gap-1.5"
          >
            {savingAi ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Tercihlerimi Kaydet
          </button>
        </form>
      )}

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
              BMR: <strong className="text-zinc-200">{fmtNum(Math.round(profile.bmr))}</strong> •
              TDEE: <strong className="text-zinc-200">{fmtNum(Math.round(profile.tdee))}</strong>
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
            <NumericInput
              min={12}
              max={100}
              value={pForm.age}
              onValueChange={(v) => setPForm({ ...pForm, age: v ?? undefined })}
              placeholder="22"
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
            <NumericInput
              min={100}
              max={240}
              value={pForm.height_cm}
              onValueChange={(v) => setPForm({ ...pForm, height_cm: v ?? undefined })}
              placeholder="178"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Mevcut Kilo (kg)</label>
            <NumericInput
              allowDecimal
              min={30}
              max={250}
              value={pForm.current_weight_kg}
              onValueChange={(v) => setPForm({ ...pForm, current_weight_kg: v ?? undefined })}
              placeholder="76"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Hedef Kilo (kg)</label>
            <NumericInput
              allowDecimal
              min={30}
              max={250}
              value={pForm.target_weight_kg}
              onValueChange={(v) => setPForm({ ...pForm, target_weight_kg: v ?? undefined })}
              placeholder="70"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-emerald-300 font-bold tabular-nums"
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
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums disabled:opacity-50"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Haftalık İdman Günü</label>
            <NumericInput
              min={0}
              max={14}
              value={pForm.training_days_per_week}
              onValueChange={(v) => setPForm({ ...pForm, training_days_per_week: v ?? undefined })}
              placeholder="4"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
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
                    : 'bg-zinc-950/90 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                }`}
              >
                <p className="text-xs font-bold">{m.label}</p>
                <p className="text-[10px] opacity-80">{m.sub}</p>
              </button>
            ))}
          </div>
        </div>

        {/* ISSN / Eric Helms Speed Guide */}
        <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3 space-y-2">
          {goalMode === 'cut' ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-cyan-300 flex items-center gap-1.5">
                <Info className="w-3.5 h-3.5 shrink-0" />
                ISSN / Eric Helms Hız Rehberi ({fmtNum(pForm.current_weight_kg, 1)} kg için ideal:{' '}
                {fmtNum(speedGuide.low, 1)}–{fmtNum(speedGuide.high, 1)} kg/hafta)
              </span>
              <div className="flex items-center gap-1">
                {[0.4, speedGuide.high, 0.7].map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => handleSpeedChange(val)}
                    className={`px-2 py-0.5 rounded-lg text-[10px] font-bold border ${
                      Math.abs((pForm.weekly_loss_target_kg ?? 0) - val) < 0.05
                        ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300'
                        : 'bg-zinc-950 border-zinc-800 text-zinc-400'
                    }`}
                  >
                    {fmtNum(val, 1)} kg/hf
                  </button>
                ))}
              </div>
            </div>
          ) : goalMode === 'maintain' ? (
            <p className="text-[11px] text-cyan-300 flex items-center gap-1.5">
              <Info className="w-3.5 h-3.5 shrink-0" />
              Kilo koruma modunda haftalık hedef <strong>0 kg</strong> olarak kaydedilir ve günlük
              kalori hedefin TDEE&apos;ye eşitlenir.
            </p>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-amber-300 flex items-center gap-1.5">
                <Info className="w-3.5 h-3.5 shrink-0" />
                Temiz Kas Artışı (Lean Bulk) için ideal: 0.2–0.4 kg/hafta (+220–440 kcal/gün)
              </span>
              <div className="flex items-center gap-1">
                {[0.2, 0.3, 0.5].map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => handleSpeedChange(val)}
                    className={`px-2 py-0.5 rounded-lg text-[10px] font-bold border ${
                      Math.abs((pForm.weekly_loss_target_kg ?? 0) + val) < 0.05
                        ? 'bg-amber-500/20 border-amber-500/50 text-amber-300'
                        : 'bg-zinc-950 border-zinc-800 text-zinc-400'
                    }`}
                  >
                    +{fmtNum(val, 1)} kg/hf
                  </button>
                ))}
              </div>
            </div>
          )}
          {speedGuide.warning && (
            <div className="rounded-lg bg-amber-500/12 border border-amber-500/35 p-2.5 flex items-start gap-2 text-xs text-amber-200">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{speedGuide.warning}</span>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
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
            <label className="text-xs text-zinc-400 block mb-1">Günlük Adım Hedefi</label>
            <NumericInput
              min={1000}
              max={40000}
              value={pForm.daily_step_goal}
              onValueChange={(v) => setPForm({ ...pForm, daily_step_goal: v ?? undefined })}
              placeholder="10000"
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100 tabular-nums"
            />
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

        <div>
          <label className="text-xs text-zinc-400 block mb-1">
            Alerjiler / Besin Kısıtları (AI Koç bunu dikkate alır)
          </label>
          <input
            type="text"
            placeholder="Örn: Laktoz hassasiyeti, yer fıstığı alerjisi... (yoksa boş bırak)"
            value={pForm.allergies || ''}
            onChange={(e) => setPForm({ ...pForm, allergies: e.target.value })}
            className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
          />
        </div>

        {/* Manual Macro Override */}
        <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3.5 space-y-3">
          <label className="flex items-center justify-between gap-2 cursor-pointer">
            <div>
              <p className="text-xs font-bold text-zinc-200">Manuel Kalori / Makro Hedefi Kullan</p>
              <p className="text-[11px] text-zinc-500">
                Kapalıysa profil verilerinden Mifflin-St Jeor + kas koruyucu protein otomatik
                hesaplanır; Su (ml) hedefi her zaman düzenlenebilir.
              </p>
            </div>
            <input
              type="checkbox"
              checked={Boolean(pForm.manual_macros)}
              onChange={(e) => setPForm({ ...pForm, manual_macros: e.target.checked })}
              className="w-4 h-4 accent-emerald-500 rounded"
            />
          </label>

          <div className="grid grid-cols-2 sm:grid-cols-6 gap-2.5">
            <div>
              <label className="text-[11px] text-emerald-400 font-semibold block mb-1">Kalori</label>
              <NumericInput
                min={800}
                max={10000}
                disabled={!pForm.manual_macros}
                value={pForm.target_calories}
                onValueChange={(v) => setPForm({ ...pForm, target_calories: v ?? undefined })}
                placeholder="2100"
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-cyan-400 font-semibold block mb-1">Protein (g)</label>
              <NumericInput
                min={20}
                max={500}
                disabled={!pForm.manual_macros}
                value={pForm.target_protein_g}
                onValueChange={(v) => setPForm({ ...pForm, target_protein_g: v ?? undefined })}
                placeholder="160"
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-amber-400 font-semibold block mb-1">Karb (g)</label>
              <NumericInput
                min={0}
                max={1200}
                disabled={!pForm.manual_macros}
                value={pForm.target_carbs_g}
                onValueChange={(v) => setPForm({ ...pForm, target_carbs_g: v ?? undefined })}
                placeholder="215"
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-rose-400 font-semibold block mb-1">Yağ (g)</label>
              <NumericInput
                min={15}
                max={300}
                disabled={!pForm.manual_macros}
                value={pForm.target_fat_g}
                onValueChange={(v) => setPForm({ ...pForm, target_fat_g: v ?? undefined })}
                placeholder="60"
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-zinc-400 font-semibold block mb-1">Lif (g)</label>
              <NumericInput
                min={5}
                max={120}
                disabled={!pForm.manual_macros}
                value={pForm.target_fiber_g}
                onValueChange={(v) => setPForm({ ...pForm, target_fiber_g: v ?? undefined })}
                placeholder="30"
                className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-sm font-bold text-zinc-100 disabled:opacity-50 tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-cyan-300 font-semibold block mb-1">Su (ml)</label>
              <NumericInput
                min={1000}
                max={10000}
                value={pForm.target_water_ml}
                onValueChange={(v) => setPForm({ ...pForm, target_water_ml: v ?? undefined })}
                placeholder="3500"
                className="w-full rounded-lg bg-zinc-950 border border-cyan-500/30 px-2.5 py-1.5 text-sm font-bold text-zinc-100 tabular-nums"
              />
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={savingProfile}
          className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs sm:text-sm flex items-center gap-1.5"
        >
          {savingProfile ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Check className="w-4 h-4" />
          )}
          Profili & Hedefleri Kaydet
        </button>
      </form>

      {/* 3. CHANGE OWN PASSWORD */}
      <form
        onSubmit={handleChangeOwnPassword}
        className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3.5"
      >
        <div className="flex items-center gap-2 text-zinc-100 font-extrabold text-sm">
          <Lock className="w-4 h-4 text-emerald-400" />
          Şifre Değiştir (@{user.username})
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Mevcut Şifre</label>
            <input
              type="password"
              required
              autoComplete="current-password"
              value={currentPwd}
              onChange={(e) => setCurrentPwd(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Yeni Şifre (En az 6 karakter)</label>
            <input
              type="password"
              required
              minLength={6}
              autoComplete="new-password"
              value={newPwd}
              onChange={(e) => setNewPwd(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Yeni Şifre (Tekrar)</label>
            <input
              type="password"
              required
              minLength={6}
              autoComplete="new-password"
              value={newPwdConfirm}
              onChange={(e) => setNewPwdConfirm(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
            />
          </div>
          <div>
            <button
              type="submit"
              disabled={changingPwd}
              className="w-full py-2.5 px-4 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-emerald-500/40 text-emerald-300 font-bold text-xs sm:text-sm flex items-center justify-center gap-1.5"
            >
              {changingPwd ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <ShieldCheck className="w-4 h-4" />
              )}
              Şifreyi Güncelle
            </button>
          </div>
        </div>
      </form>

      {/* 4. iPhone 17 PWA Access + Personal LoRA & Full JSON Backup */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center gap-2 text-cyan-300 font-extrabold text-sm">
            <Smartphone className="w-4 h-4" />
            iPhone / Telefon &ldquo;Ana Ekrana Ekle&rdquo; (PWA)
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            iPhone Safari&apos;de bu uygulamayı açıp{' '}
            <strong className="text-zinc-200">Paylaş → Ana Ekrana Ekle</strong> dediğinde tam ekran
            koyu tema mobil uygulama gibi çalışır.
          </p>
          <div className="space-y-1.5">
            {health?.cloud_mode ? (
              <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-xs font-mono text-emerald-300">
                <span className="flex items-center gap-2 truncate">
                  <Cloud className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                  {window.location.origin}
                </span>
                <button
                  type="button"
                  onClick={async () => {
                    const ok = await copyTextToClipboard(window.location.origin);
                    if (ok) onToast('success', 'Uygulama adresi kopyalandı!');
                  }}
                  className="text-zinc-400 hover:text-emerald-300 shrink-0"
                >
                  <Copy className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (health?.local_network_urls || []).length > 0 ? (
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
              <p className="text-xs text-zinc-500 font-mono">{window.location.origin}</p>
            )}
          </div>
        </div>

        <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-300 font-extrabold text-sm">
            <Bot className="w-4 h-4" />
            {isAdmin ? 'LoRA Veri Seti & Kişisel JSON Yedekleme' : 'Kendi Verini Yedekle / Geri Yükle'}
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Yedekleme ve geri yükleme işlemleri <strong>yalnızca senin kendi hesabının</strong>{' '}
            verilerini kapsar — diğer kullanıcıların verilerine asla dokunmaz.
          </p>

          <div className={`grid grid-cols-1 ${isAdmin ? 'sm:grid-cols-3' : 'sm:grid-cols-2'} gap-2`}>
            {isAdmin && (
              <button
                type="button"
                onClick={handleDownloadLora}
                className="py-2.5 px-3 rounded-xl bg-violet-500/15 hover:bg-violet-500/25 border border-violet-500/35 text-violet-200 text-xs font-bold flex items-center justify-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                LoRA (.jsonl)
              </button>
            )}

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
              {importing ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Upload className="w-3.5 h-3.5" />
              )}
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

      {/* Admin: Reset User Password Modal */}
      {resetTarget && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
          <div
            className="absolute inset-0 bg-black/75 backdrop-blur-sm"
            onClick={() => {
              setResetTarget(null);
              setResetNewPassword('');
            }}
          />
          <form
            onSubmit={handleResetUserPassword}
            className="relative w-full sm:max-w-md bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] overflow-y-auto space-y-4 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-zinc-50">Kullanıcı Şifresini Sıfırla</h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  {resetTarget.display_name} (@{resetTarget.username}) için yeni geçici şifre
                  belirle.
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setResetTarget(null);
                  setResetNewPassword('');
                }}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div>
              <label className="text-xs text-zinc-400 block mb-1">Yeni Şifre (En az 6 karakter)</label>
              <input
                type="text"
                required
                minLength={6}
                autoFocus
                placeholder="Örn: yeni1234"
                value={resetNewPassword}
                onChange={(e) => setResetNewPassword(e.target.value)}
                className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setResetTarget(null);
                  setResetNewPassword('');
                }}
                className="px-4 py-2 rounded-xl bg-zinc-900 border border-zinc-800 text-xs font-semibold text-zinc-300"
              >
                İptal
              </button>
              <button
                type="submit"
                disabled={resettingPassword || resetNewPassword.length < 6}
                className="px-5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-bold text-xs flex items-center gap-1.5"
              >
                {resettingPassword ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <KeyRound className="w-3.5 h-3.5" />
                )}
                Şifreyi Sıfırla
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
