import React, { useCallback, useEffect, useState } from 'react';
import {
  Bell,
  BellOff,
  BellRing,
  Check,
  Clock,
  Download,
  Loader2,
  Plus,
  Send,
  Share,
  Smartphone,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type { ReminderType, UserReminder } from '../types/api';
import { api } from '../lib/api';

interface NotificationsPwaPanelProps {
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
}

const REMINDER_PRESETS: Array<{
  title: string;
  body: string;
  time_hhmm: string;
  reminder_type: ReminderType;
  badge: string;
}> = [
  {
    title: 'Sabah Tartı & Su',
    body: 'Aç karnına sabah tartını al ve 500 ml suyla güne başla!',
    time_hhmm: '08:30',
    reminder_type: 'water_weight',
    badge: '08:30',
  },
  {
    title: 'Öğle Kreatin & Vitamin',
    body: 'Öğle öğününle birlikte kreatin ve yağda çözünen vitaminlerini almayı unutma.',
    time_hhmm: '13:30',
    reminder_type: 'supplement',
    badge: '13:30',
  },
  {
    title: 'Kilit Ekranı Günlük Özet',
    body: 'Kalan kalori, protein ve alınmayan takviyelerinin canlı özeti.',
    time_hhmm: '20:30',
    reminder_type: 'summary_lockscreen',
    badge: '20:30 • Canlı',
  },
  {
    title: 'Gece Magnezyum',
    body: 'Yatmadan 30–60 dk önce Magnezyum / ZMA zamanı — kaliteli uyku ve toparlanma!',
    time_hhmm: '22:30',
    reminder_type: 'supplement',
    badge: '22:30',
  },
];

const REMINDER_TYPE_LABELS: Record<string, string> = {
  supplement: 'Takviye',
  summary_lockscreen: 'Canlı Özet',
  water_weight: 'Tartı & Su',
  meal: 'Öğün',
  post_meal: 'Öğün Sonrası',
  custom: 'Özel',
};

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const buffer = new ArrayBuffer(rawData.length);
  const outputArray = new Uint8Array(buffer);
  for (let i = 0; i < rawData.length; i++) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

function arrayBufferToBase64Url(buf: ArrayBuffer | null): string {
  if (!buf) return '';
  const bytes = new Uint8Array(buf);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return window.btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export const NotificationsPwaPanel: React.FC<NotificationsPwaPanelProps> = ({ onToast }) => {
  // PWA Install State
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [isStandalone, setIsStandalone] = useState(false);

  // Push Notification State
  const [pushSupported, setPushSupported] = useState(false);
  const [pushSubscribed, setPushSubscribed] = useState(false);
  const [subscribingPush, setSubscribingPush] = useState(false);
  const [testingPush, setTestingPush] = useState(false);

  // Reminders State
  const [reminders, setReminders] = useState<UserReminder[]>([]);
  const [loadingReminders, setLoadingReminders] = useState(true);
  const [addingPresetTitle, setAddingPresetTitle] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // Custom Reminder Form
  const [customTime, setCustomTime] = useState('18:00');
  const [customTitle, setCustomTitle] = useState('');
  const [customBody, setCustomBody] = useState('');
  const [customType, setCustomType] = useState<ReminderType>('supplement');
  const [creatingCustom, setCreatingCustom] = useState(false);

  useEffect(() => {
    const standalone =
      window.matchMedia?.('(display-mode: standalone)').matches ||
      Boolean((window.navigator as unknown as { standalone?: boolean }).standalone);
    setIsStandalone(standalone);

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };
    window.addEventListener('beforeinstallprompt', onBeforeInstall);

    const supported =
      'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
    setPushSupported(supported);

    if (supported) {
      navigator.serviceWorker.ready
        .then((reg) => reg.pushManager.getSubscription())
        .then((sub) => setPushSubscribed(Boolean(sub)))
        .catch(() => {});
    }

    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
    };
  }, []);

  const loadReminders = useCallback(async () => {
    setLoadingReminders(true);
    try {
      const list = await api.getReminders();
      setReminders(list);
    } catch {
      // non-fatal
    } finally {
      setLoadingReminders(false);
    }
  }, []);

  useEffect(() => {
    loadReminders();
  }, [loadReminders]);

  const handleInstallPwa = async () => {
    if (!installPrompt) return;
    try {
      await installPrompt.prompt();
      const choice = await installPrompt.userChoice;
      if (choice.outcome === 'accepted') {
        setInstallPrompt(null);
        setIsStandalone(true);
        onToast('success', 'Kalori Takip ana ekranına eklendi!');
      }
    } catch {
      onToast('info', 'Tarayıcı menüsünden "Ana Ekrana Ekle" seçeneğini kullanabilirsin.');
    }
  };

  const handleEnablePush = async () => {
    if (!pushSupported) {
      onToast(
        'info',
        'Web Push bildirimleri için iPhone’da önce Safari’den "Ana Ekrana Ekle" yapıp uygulamayı ana ekrandan açmalısın.'
      );
      return;
    }

    setSubscribingPush(true);
    try {
      const perm = await Notification.requestPermission();
      if (perm !== 'granted') {
        onToast('error', 'Bildirim izni verilmedi. Tarayıcı/telefon ayarlarından izin verebilirsin.');
        return;
      }

      const vapid = await api.getVapidPublicKey();
      if (!vapid.public_key) {
        onToast('error', 'Sunucu VAPID anahtarı alınamadı.');
        return;
      }

      const reg = await navigator.serviceWorker.register('/sw.js');
      await navigator.serviceWorker.ready;

      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(vapid.public_key),
        });
      }

      const p256dh = arrayBufferToBase64Url(sub.getKey('p256dh'));
      const auth = arrayBufferToBase64Url(sub.getKey('auth'));
      await api.subscribePush({
        endpoint: sub.endpoint,
        p256dh,
        auth,
        user_agent: navigator.userAgent.slice(0, 200),
      });

      setPushSubscribed(true);
      onToast('success', 'Web Push bildirimleri bu cihazda aktifleştirildi!');
    } catch (err) {
      onToast(
        'error',
        err instanceof Error ? err.message : 'Bildirim aboneliği başlatılamadı.'
      );
    } finally {
      setSubscribingPush(false);
    }
  };

  const handleSendTestPush = async () => {
    setTestingPush(true);
    try {
      const res = await api.sendTestNotification();
      if (res.sent > 0) {
        onToast('success', `Test bildirimi ${res.sent} cihaza gönderildi!`);
      } else if (res.subscriptions === 0) {
        onToast('info', 'Kayıtlı bildirim cihazın yok — önce "Bildirimleri Aç" butonuna bas.');
      } else {
        onToast('error', res.message || 'Test bildirimi gönderilemedi.');
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Test bildirimi başarısız.');
    } finally {
      setTestingPush(false);
    }
  };

  const handleAddPreset = async (preset: (typeof REMINDER_PRESETS)[number]) => {
    setAddingPresetTitle(preset.title);
    try {
      await api.createReminder({
        title: preset.title,
        body: preset.body,
        time_hhmm: preset.time_hhmm,
        reminder_type: preset.reminder_type,
        enabled: true,
      });
      onToast('success', `"${preset.title}" (${preset.time_hhmm}) eklendi!`);
      await loadReminders();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hatırlatma eklenemedi.');
    } finally {
      setAddingPresetTitle(null);
    }
  };

  const handleCreateCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (customTitle.trim().length < 2) {
      onToast('error', 'Hatırlatma başlığı en az 2 karakter olmalıdır.');
      return;
    }
    setCreatingCustom(true);
    try {
      await api.createReminder({
        title: customTitle.trim(),
        body: customBody.trim() || customTitle.trim(),
        time_hhmm: customTime || '18:00',
        reminder_type: customType,
        enabled: true,
      });
      setCustomTitle('');
      setCustomBody('');
      onToast('success', 'Saatli hatırlatma kaydedildi!');
      await loadReminders();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hatırlatma kaydedilemedi.');
    } finally {
      setCreatingCustom(false);
    }
  };

  const handleToggleReminder = async (rem: UserReminder) => {
    setTogglingId(rem.id);
    try {
      const updated = await api.updateReminder(rem.id, { enabled: !rem.enabled });
      setReminders((prev) => prev.map((r) => (r.id === rem.id ? updated : r)));
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Durum güncellenemedi.');
    } finally {
      setTogglingId(null);
    }
  };

  const handleDeleteReminder = async (rem: UserReminder) => {
    setDeletingId(rem.id);
    try {
      await api.deleteReminder(rem.id);
      setReminders((prev) => prev.filter((r) => r.id !== rem.id));
      onToast('info', `"${rem.title}" silindi.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hatırlatma silinemedi.');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-5 border-cyan-500/30">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-cyan-500/15 border border-cyan-500/35 flex items-center justify-center shrink-0">
            <BellRing className="w-5 h-5 text-cyan-400" />
          </div>
          <div>
            <h2 className="text-base font-extrabold text-zinc-50">
              Bildirimler, Saatli Hatırlatmalar & Ana Ekrana Ekle
            </h2>
            <p className="text-xs text-zinc-400">
              Telefon kilit ekranına canlı kalori/protein özeti ve vitamin/kreatin saatli
              hatırlatmaları al.
            </p>
          </div>
        </div>
        {pushSubscribed && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-[11px] font-bold text-emerald-300 self-start sm:self-auto">
            <Check className="w-3.5 h-3.5" />
            Bu Cihazda Bildirimler Açık
          </span>
        )}
      </div>

      {/* 1. Ana Ekrana Uygulama Olarak Ekle (PWA) */}
      <div className="rounded-2xl bg-zinc-950/90 border border-zinc-800 p-4 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <Smartphone className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-bold text-zinc-100 flex items-center gap-2 flex-wrap">
                Ana Ekrana Uygulama Olarak Ekle (PWA)
                {isStandalone && (
                  <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 text-[10px] font-bold">
                    Kurulu ✓
                  </span>
                )}
              </h3>
              <p className="text-xs text-zinc-400 mt-0.5">
                Tam ekran uygulama deneyimi ve iPhone&apos;da Web Push bildirimleri için ana ekrana
                ekle.
              </p>
            </div>
          </div>

          {installPrompt && (
            <button
              type="button"
              onClick={handleInstallPwa}
              className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 shrink-0"
            >
              <Download className="w-4 h-4" />
              Ana Ekrana Ekle
            </button>
          )}
        </div>

        {/* 2-Step iPhone Safari Guide */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
          <div className="rounded-xl bg-zinc-900/80 border border-zinc-800/80 p-2.5 flex items-start gap-2">
            <span className="w-5 h-5 rounded-full bg-cyan-500/20 text-cyan-300 font-extrabold text-[11px] flex items-center justify-center shrink-0">
              1
            </span>
            <p className="text-zinc-300 leading-relaxed">
              <strong className="text-zinc-100">iPhone Safari:</strong> Alt çubuktaki{' '}
              <span className="inline-flex items-center gap-0.5 text-cyan-300 font-semibold">
                <Share className="w-3 h-3" /> Paylaş
              </span>{' '}
              butonuna dokun.
            </p>
          </div>
          <div className="rounded-xl bg-zinc-900/80 border border-zinc-800/80 p-2.5 flex items-start gap-2">
            <span className="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-300 font-extrabold text-[11px] flex items-center justify-center shrink-0">
              2
            </span>
            <p className="text-zinc-300 leading-relaxed">
              Aşağı kaydırıp <strong className="text-emerald-300">&quot;Ana Ekrana Ekle&quot;</strong>{' '}
              seçeneğine dokun ve uygulamayı ana ekrandan aç.
            </p>
          </div>
        </div>
      </div>

      {/* 2. Web Push Controls */}
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          disabled={subscribingPush}
          onClick={handleEnablePush}
          className="px-4 py-2.5 rounded-xl bg-cyan-400 hover:bg-cyan-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5 transition-all active:scale-95"
        >
          {subscribingPush ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Bell className="w-4 h-4" />
          )}
          {pushSubscribed ? 'Bildirim Aboneliğini Yenile' : 'Bildirimleri Aç'}
        </button>

        <button
          type="button"
          disabled={testingPush}
          onClick={handleSendTestPush}
          className="px-4 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 border border-zinc-700 text-zinc-100 font-bold text-xs flex items-center gap-1.5"
        >
          {testingPush ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <Send className="w-3.5 h-3.5 text-emerald-400" />
          )}
          Test Bildirimi Gönder
        </button>
      </div>

      {/* 3. Ready-Made One-Tap Reminder Presets */}
      <div className="space-y-2">
        <p className="text-xs font-bold text-zinc-300 flex items-center gap-1.5">
          <Sparkles className="w-3.5 h-3.5 text-amber-400" />
          Tek Tıkla Hazır Hatırlatma Şablonları
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {REMINDER_PRESETS.map((p) => {
            const busy = addingPresetTitle === p.title;
            return (
              <button
                key={p.title}
                type="button"
                disabled={busy}
                onClick={() => handleAddPreset(p)}
                className="text-left rounded-xl bg-zinc-950/80 hover:bg-zinc-900 border border-zinc-800 hover:border-cyan-500/40 p-3 flex items-center justify-between gap-2 transition-colors"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="text-xs font-bold text-zinc-100">{p.title}</span>
                    <span className="px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 text-[10px] font-mono font-bold">
                      {p.badge}
                    </span>
                  </div>
                  <p className="text-[11px] text-zinc-400 truncate mt-0.5">{p.body}</p>
                </div>
                {busy ? (
                  <Loader2 className="w-4 h-4 animate-spin text-cyan-400 shrink-0" />
                ) : (
                  <Plus className="w-4 h-4 text-emerald-400 shrink-0" />
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* 4. Custom Reminder Form */}
      <form
        onSubmit={handleCreateCustom}
        className="rounded-xl bg-zinc-950/70 border border-zinc-800/90 p-3.5 space-y-2.5"
      >
        <p className="text-xs font-bold text-zinc-300">Özel Saatli Hatırlatma Ekle</p>
        <div className="grid grid-cols-2 sm:grid-cols-12 gap-2">
          <input
            type="time"
            required
            value={customTime}
            onChange={(e) => setCustomTime(e.target.value)}
            className="col-span-1 sm:col-span-2 rounded-xl bg-zinc-900 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100"
          />
          <select
            value={customType}
            onChange={(e) => setCustomType(e.target.value as ReminderType)}
            className="col-span-1 sm:col-span-3 rounded-xl bg-zinc-900 border border-zinc-800 px-2.5 py-2 text-xs text-zinc-100"
          >
            <option value="supplement">Takviye / Vitamin</option>
            <option value="summary_lockscreen">Canlı Kilit Ekranı Özeti</option>
            <option value="water_weight">Tartı & Su</option>
            <option value="meal">Öğün</option>
            <option value="custom">Özel</option>
          </select>
          <input
            type="text"
            required
            value={customTitle}
            onChange={(e) => setCustomTitle(e.target.value)}
            placeholder="Başlık (Örn: Akşam Omega-3)"
            className="col-span-2 sm:col-span-3 rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
          />
          <input
            type="text"
            value={customBody}
            onChange={(e) => setCustomBody(e.target.value)}
            placeholder="Mesaj (opsiyonel)"
            className="col-span-2 sm:col-span-4 rounded-xl bg-zinc-900 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
          />
        </div>
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={creatingCustom}
            className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5"
          >
            {creatingCustom ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Plus className="w-3.5 h-3.5" />
            )}
            Hatırlatma Ekle
          </button>
        </div>
      </form>

      {/* 5. Active Reminders List */}
      <div className="space-y-2">
        <p className="text-xs font-bold uppercase tracking-wider text-zinc-400">
          Kayıtlı Hatırlatmaların ({reminders.length})
        </p>
        {loadingReminders ? (
          <div className="py-4 flex items-center gap-2 text-xs text-zinc-400">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-cyan-400" />
            Hatırlatmalar yükleniyor...
          </div>
        ) : reminders.length === 0 ? (
          <p className="text-xs text-zinc-500">
            Henüz saatli hatırlatman yok. Yukarıdaki hazır şablonlardan tek tıkla ekleyebilirsin.
          </p>
        ) : (
          <div className="space-y-2">
            {reminders.map((rem) => (
              <div
                key={rem.id}
                className={`rounded-xl border p-3 flex items-center justify-between gap-3 ${
                  rem.enabled
                    ? 'bg-zinc-950/85 border-zinc-800'
                    : 'bg-zinc-950/40 border-zinc-800/60 opacity-65'
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2 py-0.5 rounded-md bg-zinc-900 border border-zinc-700 font-mono text-xs font-bold text-cyan-300 inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {rem.time_hhmm}
                    </span>
                    <span className="text-xs font-bold text-zinc-100">{rem.title}</span>
                    <span className="px-1.5 py-0.5 rounded bg-zinc-900 text-zinc-400 text-[10px]">
                      {REMINDER_TYPE_LABELS[rem.reminder_type] || rem.reminder_type}
                    </span>
                  </div>
                  {rem.body && <p className="text-[11px] text-zinc-400 mt-1 truncate">{rem.body}</p>}
                </div>

                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    type="button"
                    disabled={togglingId === rem.id}
                    onClick={() => handleToggleReminder(rem)}
                    className={`px-2.5 py-1.5 rounded-lg text-[11px] font-bold border flex items-center gap-1 ${
                      rem.enabled
                        ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                        : 'bg-zinc-900 border-zinc-700 text-zinc-400'
                    }`}
                    title={rem.enabled ? 'Duraklat' : 'Aktifleştir'}
                  >
                    {rem.enabled ? <Bell className="w-3 h-3" /> : <BellOff className="w-3 h-3" />}
                    {rem.enabled ? 'Açık' : 'Kapalı'}
                  </button>
                  <button
                    type="button"
                    disabled={deletingId === rem.id}
                    onClick={() => handleDeleteReminder(rem)}
                    className="p-1.5 rounded-lg bg-zinc-900 hover:bg-rose-500/20 border border-zinc-800 hover:border-rose-500/40 text-zinc-400 hover:text-rose-300"
                    title="Sil"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
