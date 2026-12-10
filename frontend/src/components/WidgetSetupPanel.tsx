import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BellRing,
  Copy,
  Download,
  Droplets,
  Flame,
  KeyRound,
  LayoutGrid,
  Loader2,
  Pill,
  RefreshCw,
  ShieldAlert,
  Smartphone,
} from 'lucide-react';
import type { WidgetSummaryResponse, WidgetTokenResponse } from '../types/api';
import { api, getCurrentTimeStr } from '../lib/api';
import { fmtNum } from '../lib/format';

interface WidgetSetupPanelProps {
  shareBaseOrigin: string;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

type WidgetGuideTab = 'ios' | 'android' | 'instant';

async function copyText(text: string): Promise<boolean> {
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

export const WidgetSetupPanel: React.FC<WidgetSetupPanelProps> = ({
  shareBaseOrigin,
  onToast,
}) => {
  const [guideTab, setGuideTab] = useState<WidgetGuideTab>('ios');
  const [tokenInfo, setTokenInfo] = useState<WidgetTokenResponse | null>(null);
  const [summary, setSummary] = useState<WidgetSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [rotating, setRotating] = useState(false);
  const [creatingInstantReminder, setCreatingInstantReminder] = useState(false);

  const loadWidgetData = useCallback(async (isManualRefresh = false) => {
    if (isManualRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    try {
      const tok = await api.getWidgetToken();
      setTokenInfo(tok);
      const sum = await api.getWidgetSummary(tok.token);
      setSummary(sum);
    } catch {
      // non-fatal during initial load
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadWidgetData(false);
  }, [loadWidgetData]);

  const summaryUrl = useMemo(() => {
    if (!tokenInfo) return '';
    const p = tokenInfo.summary_path.startsWith('/')
      ? tokenInfo.summary_path
      : `/${tokenInfo.summary_path}`;
    return `${shareBaseOrigin}${p}`;
  }, [shareBaseOrigin, tokenInfo]);

  const iosScriptUrl = useMemo(() => {
    if (!tokenInfo) return '';
    const p = tokenInfo.ios_script_path.startsWith('/')
      ? tokenInfo.ios_script_path
      : `/${tokenInfo.ios_script_path}`;
    return `${shareBaseOrigin}${p}`;
  }, [shareBaseOrigin, tokenInfo]);

  const handleCopyJsonUrl = async () => {
    if (!summaryUrl) return;
    const ok = await copyText(summaryUrl);
    if (ok) {
      onToast('success', 'Canlı Widget JSON URL panoya kopyalandı!');
    } else {
      onToast('error', 'Panoya kopyalanamadı.');
    }
  };

  const handleDownloadIosScript = async () => {
    if (!iosScriptUrl) return;
    try {
      const res = await fetch(iosScriptUrl);
      if (!res.ok) throw new Error('Script indirilemedi.');
      const text = await res.text();
      const blob = new Blob([text], { type: 'text/javascript;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'KaloriTakipWidget.js';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      onToast('success', 'KaloriTakipWidget.js indirildi! Scriptable uygulamasına aktarabilirsin.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Widget scripti indirilemedi.');
    }
  };

  const handleRotateToken = async () => {
    setRotating(true);
    try {
      const next = await api.rotateWidgetToken();
      setTokenInfo(next);
      const sum = await api.getWidgetSummary(next.token);
      setSummary(sum);
      onToast(
        'success',
        'Widget anahtarı yenilendi! Eski linkler iptal edildi, yeni link/script hazır.'
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Widget anahtarı yenilenemedi.');
    } finally {
      setRotating(false);
    }
  };

  const handleCreateInstantSummaryReminder = async () => {
    setCreatingInstantReminder(true);
    try {
      await api.createReminder({
        reminder_type: 'summary_lockscreen',
        title: 'Kilit Ekranı Günlük Özet',
        body: 'Kalan kalori, protein ve alınmayan takviyelerinin canlı özeti.',
        time_hhmm: '20:30',
        enabled: true,
      });
      onToast(
        'success',
        'Her akşam 20:30 için Kilit Ekranı Canlı Özet bildirimi kuruldu!'
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Özet bildirimi oluşturulamadı.');
    } finally {
      setCreatingInstantReminder(false);
    }
  };

  return (
    <div className="card-athletic rounded-2xl p-4 sm:p-5 space-y-5 border-emerald-500/30">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-500/35 flex items-center justify-center shrink-0">
            <LayoutGrid className="w-5 h-5 text-emerald-400" />
          </div>
          <div>
            <h2 className="text-base font-extrabold text-zinc-50">
              Kilit Ekranı & Ana Ekran Canlı Widget&apos;ı
            </h2>
            <p className="text-xs text-zinc-400">
              Uygulamayı açmadan telefon kilit ekranında kalan kalori, protein ve bekleyen
              takviyelerini gör.
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={refreshing || loading}
          onClick={() => loadWidgetData(true)}
          className="px-3 py-1.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-zinc-200 text-xs font-bold inline-flex items-center gap-1.5 self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-emerald-400 ${refreshing ? 'animate-spin' : ''}`} />
          Önizlemeyi Yenile
        </button>
      </div>

      {/* Live Lockscreen Preview Card */}
      <div className="rounded-3xl bg-gradient-to-br from-zinc-900 via-[#0d1117] to-emerald-950/50 border border-zinc-700/70 p-4 sm:p-5 shadow-xl space-y-3.5">
        <div className="flex items-center justify-between text-[11px] text-zinc-400">
          <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-300">
            <Smartphone className="w-3.5 h-3.5 text-emerald-400" />
            Canlı Kilit Ekranı Önizlemesi
          </span>
          <span className="font-mono text-zinc-400">
            {summary?.date || ''} • {getCurrentTimeStr()}
          </span>
        </div>

        {loading ? (
          <div className="py-6 flex items-center justify-center gap-2 text-xs text-zinc-400">
            <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
            Canlı widget verisi hazırlanıyor...
          </div>
        ) : summary ? (
          <div className="space-y-3">
            {/* Compact Lockscreen Accessory Rectangular Simulation */}
            <div className="rounded-2xl bg-black/55 backdrop-blur-md border border-white/10 p-3.5 space-y-1.5">
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-emerald-400">
                KALORİ TAKİP • {summary.display_name}
              </p>
              <p className="text-xs sm:text-sm font-bold text-zinc-100 leading-snug">
                {summary.lockscreen_line}
              </p>
            </div>

            {/* Detailed Metrics Strip */}
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-xl bg-zinc-950/75 border border-zinc-800/80 p-2.5">
                <p className="text-[10px] text-zinc-400 flex items-center justify-center gap-1">
                  <Flame className="w-3 h-3 text-emerald-400" /> Kalan Kalori
                </p>
                <p className="text-sm font-extrabold text-emerald-300 tabular-nums mt-0.5">
                  {fmtNum(Math.round(summary.calories_left))} kcal
                </p>
              </div>
              <div className="rounded-xl bg-zinc-950/75 border border-zinc-800/80 p-2.5">
                <p className="text-[10px] text-zinc-400">Kalan Protein</p>
                <p className="text-sm font-extrabold text-cyan-300 tabular-nums mt-0.5">
                  {fmtNum(Math.round(summary.protein_left))}g
                </p>
              </div>
              <div className="rounded-xl bg-zinc-950/75 border border-zinc-800/80 p-2.5">
                <p className="text-[10px] text-zinc-400 flex items-center justify-center gap-1">
                  <Droplets className="w-3 h-3 text-cyan-400" /> Su & Takviye
                </p>
                <p className="text-sm font-extrabold text-amber-300 tabular-nums mt-0.5">
                  {fmtNum(summary.water_liters, 1)}L • {summary.supplements_taken}/
                  {summary.supplements_total}
                </p>
              </div>
            </div>

            {summary.supplements_pending && summary.supplements_pending.length > 0 && (
              <p className="text-[11px] text-amber-300/90 flex items-center gap-1.5">
                <Pill className="w-3.5 h-3.5 shrink-0" />
                <span>
                  Bekleyen takviyeler: <strong>{summary.supplements_pending.join(', ')}</strong>
                </span>
              </p>
            )}
          </div>
        ) : (
          <p className="text-xs text-zinc-500 text-center py-4">
            Widget özeti şu an yüklenemedi. Yenile butonunu deneyebilirsin.
          </p>
        )}
      </div>

      {/* 3-Tab Setup Guide */}
      <div className="space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-1.5 p-1 rounded-xl bg-zinc-950 border border-zinc-800">
          {(
            [
              { id: 'ios', label: '1. iPhone Kilit Ekranı (0 TL)' },
              { id: 'android', label: '2. Android Widget (KWGT/APK)' },
              { id: 'instant', label: '3. Her Telefonda Anında' },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setGuideTab(t.id)}
              className={`px-3 py-2 rounded-lg text-xs font-bold transition-colors ${
                guideTab === t.id
                  ? 'bg-emerald-500 text-zinc-950'
                  : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {guideTab === 'ios' && (
          <div className="rounded-2xl bg-zinc-950/90 border border-zinc-800 p-4 space-y-3">
            <p className="text-xs font-bold text-zinc-100">
              iPhone Kilit Ekranı & Ana Ekran Widget&apos;ı (Ücretsiz — Scriptable)
            </p>
            <ol className="space-y-1.5 text-xs text-zinc-300 list-decimal list-inside leading-relaxed">
              <li>
                App Store&apos;dan ücretsiz <strong className="text-zinc-100">Scriptable</strong>{' '}
                uygulamasını indir.
              </li>
              <li>
                Aşağıdan <strong className="text-emerald-300">KaloriTakipWidget.js</strong> dosyasını
                indirip Scriptable içine aktar (senin özel gizli token&apos;ın hazır gömülüdür).
              </li>
              <li>
                Kilit ekranına veya Ana ekrana <strong className="text-zinc-100">Scriptable</strong>{' '}
                widget&apos;ı ekle ve script olarak <code className="text-cyan-300">KaloriTakipWidget</code>{' '}
                seç!
              </li>
            </ol>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <button
                type="button"
                disabled={!iosScriptUrl}
                onClick={handleDownloadIosScript}
                className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                Widget Scriptini İndir (.js)
              </button>
              <button
                type="button"
                disabled={!summaryUrl}
                onClick={handleCopyJsonUrl}
                className="px-3.5 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 border border-zinc-700 text-cyan-300 font-bold text-xs flex items-center gap-1.5"
              >
                <Copy className="w-3.5 h-3.5" />
                Canlı JSON URL Kopyala
              </button>
            </div>
          </div>
        )}

        {guideTab === 'android' && (
          <div className="rounded-2xl bg-zinc-950/90 border border-zinc-800 p-4 space-y-3">
            <p className="text-xs font-bold text-zinc-100">
              Android Ana Ekran & Kilit Ekranı Widget&apos;ı (KWGT veya Native APK)
            </p>
            <ol className="space-y-1.5 text-xs text-zinc-300 list-decimal list-inside leading-relaxed">
              <li>
                Aşağıdan <strong className="text-cyan-300">Canlı JSON URL</strong>&apos;ini kopyala.
              </li>
              <li>
                <strong>KWGT</strong> kullanıyorsan bir metin öğesine{' '}
                <code className="px-1.5 py-0.5 rounded bg-zinc-900 text-emerald-300 font-mono text-[11px]">
                  $wg(&quot;URL&quot;, json, .lockscreen_line)$
                </code>{' '}
                yazarak canlı satırı anında gösterebilirsin.
              </li>
              <li>
                Alternatif olarak proje içindeki <code className="text-cyan-300">mobile/android-widget</code>{' '}
                şablonuyla kendi Native Android APK widget&apos;ını kurabilirsin.
              </li>
            </ol>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <button
                type="button"
                disabled={!summaryUrl}
                onClick={handleCopyJsonUrl}
                className="px-4 py-2 rounded-xl bg-cyan-400 hover:bg-cyan-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs flex items-center gap-1.5"
              >
                <Copy className="w-3.5 h-3.5" />
                Canlı JSON URL Kopyala
              </button>
            </div>
          </div>
        )}

        {guideTab === 'instant' && (
          <div className="rounded-2xl bg-zinc-950/90 border border-zinc-800 p-4 space-y-3">
            <p className="text-xs font-bold text-zinc-100">
              Ek Uygulama Kurmadan — Kilit Ekranı Canlı Özet Bildirimi
            </p>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Hiçbir ek widget uygulaması kurmadan her akşam saat <strong className="text-zinc-200">20:30</strong>&apos;da
              kalan kalori, kalan protein ve henüz almadığın takviyelerin dinamik olarak kilit
              ekranına düşsün!
            </p>
            <button
              type="button"
              disabled={creatingInstantReminder}
              onClick={handleCreateInstantSummaryReminder}
              className="px-4 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-300 disabled:opacity-50 text-zinc-950 font-extrabold text-xs inline-flex items-center gap-1.5"
            >
              {creatingInstantReminder ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <BellRing className="w-4 h-4" />
              )}
              20:30 Kilit Ekranı Özet Bildirimi Kur
            </button>
          </div>
        )}
      </div>

      {/* Security: Rotate Widget Key */}
      <div className="pt-2 border-t border-zinc-800/80 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="flex items-start gap-2 text-[11px] text-zinc-400">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <span>
            Widget linkin sana özel gizli anahtar içerir. Paylaştıysan veya sıfırlamak istersen tek
            tıkla yenileyebilirsin.
          </span>
        </div>
        <button
          type="button"
          disabled={rotating}
          onClick={handleRotateToken}
          className="px-3.5 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 border border-amber-500/35 text-amber-300 font-bold text-xs inline-flex items-center gap-1.5 shrink-0 self-start sm:self-auto"
        >
          {rotating ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <KeyRound className="w-3.5 h-3.5" />
          )}
          Widget Anahtarını Yenile (Rotate)
        </button>
      </div>
    </div>
  );
};
