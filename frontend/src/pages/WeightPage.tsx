import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Droplets,
  Loader2,
  Plus,
  Scale,
  Trash2,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { Profile, WeightSummaryResponse } from '../types/api';
import { api, getTodayStr } from '../lib/api';
import { fmtDateTr, fmtNum, fmtShortDate, fmtSigned } from '../lib/format';

interface WeightPageProps {
  profile: Profile | null;
  onProfileRefresh: () => void;
  onAskCoach: (prompt: string) => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export const WeightPage: React.FC<WeightPageProps> = ({
  profile,
  onProfileRefresh,
  onAskCoach,
  onToast,
}) => {
  const [data, setData] = useState<WeightSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [days, setDays] = useState(60);

  const [date, setDate] = useState(getTodayStr());
  const [weightKg, setWeightKg] = useState<string>('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  const loadWeight = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getWeightSummary(days);
      setData(res);
      setWeightKg((prev) => {
        if (prev) return prev;
        if (res.latest_weight) return String(res.latest_weight);
        if (profile?.current_weight_kg) return String(profile.current_weight_kg);
        return '';
      });
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Tartı verileri yüklenemedi.');
    } finally {
      setLoading(false);
    }
  }, [days, onToast, profile?.current_weight_kg]);

  useEffect(() => {
    loadWeight();
  }, [loadWeight]);

  const handleLog = async (e: React.FormEvent) => {
    e.preventDefault();
    const val = Number(weightKg);
    if (!val || val < 30 || val > 300) {
      onToast('error', 'Geçerli bir kilo değeri gir (kg).');
      return;
    }
    setSaving(true);
    try {
      await api.logWeight({ date, weight_kg: val, notes: notes.trim() });
      setNotes('');
      onToast('success', `${fmtNum(val, 1)} kg tartı kaydedildi.`);
      await loadWeight();
      onProfileRefresh();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Tartı kaydedilemedi.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteWeight(id);
      onToast('info', 'Tartı kaydı silindi.');
      await loadWeight();
      onProfileRefresh();
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Kayıt silinemedi.');
    }
  };

  const chartData = (data?.logs || []).map((log) => ({
    ...log,
    label: fmtShortDate(log.date),
  }));

  const targetWeight = profile?.target_weight_kg;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
            <Scale className="w-5 h-5 text-emerald-400" />
            Kilo, Su Tutumu & Trend
          </h1>
          <p className="text-xs text-zinc-400">
            Günlük tartı dalgalanmalarını 7 günlük hareketli ortalama ile filtrele, su tutumu ve
            plato sinyallerini takip et.
          </p>
        </div>

        <div className="inline-flex rounded-xl bg-zinc-900 border border-zinc-800 p-1 self-start">
          {[30, 60, 90].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-3 py-1 rounded-lg text-xs font-bold ${
                days === d ? 'bg-emerald-500 text-zinc-950' : 'text-zinc-400 hover:text-zinc-100'
              }`}
            >
              {d} Gün
            </button>
          ))}
        </div>
      </div>

      {/* Quick Morning Weigh-In Form */}
      <form onSubmit={handleLog} className="card-athletic rounded-2xl p-4 sm:p-5">
        <p className="text-xs font-bold uppercase tracking-wider text-emerald-300 mb-3">
          Hızlı Sabah Tartı Girişi (Aç Karnına)
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5">
          <div className="sm:col-span-3">
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2.5 text-sm text-zinc-100"
            />
          </div>
          <div className="sm:col-span-3">
            <div className="relative">
              <input
                type="number"
                step="0.1"
                min={30}
                max={250}
                inputMode="decimal"
                required
                placeholder="76.0"
                value={weightKg}
                onChange={(e) => setWeightKg(e.target.value)}
                className="w-full rounded-xl bg-zinc-950 border border-emerald-500/40 px-3.5 py-2.5 pr-10 text-base font-extrabold text-emerald-300 tabular-nums focus:outline-none focus:border-emerald-400"
              />
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-zinc-400 font-bold">
                kg
              </span>
            </div>
          </div>
          <div className="sm:col-span-4">
            <input
              type="text"
              placeholder="Not (Örn: Dün geç yedim / yüksek tuz)"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2.5 text-sm text-zinc-100"
            />
          </div>
          <div className="sm:col-span-2">
            <button
              type="submit"
              disabled={saving}
              className="w-full h-full py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-1.5"
            >
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
              Kaydet
            </button>
          </div>
        </div>
      </form>

      {loading && !data ? (
        <div className="card-athletic rounded-2xl p-12 flex justify-center text-zinc-400">
          <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
        </div>
      ) : data ? (
        <>
          {/* KPI Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="card-athletic rounded-2xl p-4">
              <p className="text-[11px] text-zinc-400 font-semibold">Son Tartı</p>
              <p className="text-2xl font-extrabold text-zinc-100 tabular-nums mt-1">
                {data.latest_weight != null ? `${fmtNum(data.latest_weight, 1)} kg` : '—'}
              </p>
            </div>
            <div className="card-athletic rounded-2xl p-4 border-emerald-500/30">
              <p className="text-[11px] text-emerald-300 font-semibold">7 Günlük Ortalama</p>
              <p className="text-2xl font-extrabold text-emerald-400 tabular-nums mt-1">
                {data.rolling_7d_avg != null ? `${fmtNum(data.rolling_7d_avg, 2)} kg` : '—'}
              </p>
            </div>
            <div className="card-athletic rounded-2xl p-4">
              <p className="text-[11px] text-zinc-400 font-semibold">7 Gün Değişim</p>
              <p
                className={`text-xl font-extrabold tabular-nums mt-1 flex items-center gap-1 ${
                  (data.change_7d_kg ?? 0) <= 0 ? 'text-emerald-300' : 'text-amber-300'
                }`}
              >
                {data.change_7d_kg != null ? (
                  <>
                    {data.change_7d_kg <= 0 ? (
                      <TrendingDown className="w-4 h-4" />
                    ) : (
                      <TrendingUp className="w-4 h-4" />
                    )}
                    {fmtSigned(data.change_7d_kg, 2, ' kg')}
                  </>
                ) : (
                  '—'
                )}
              </p>
            </div>
            <div className="card-athletic rounded-2xl p-4">
              <p className="text-[11px] text-zinc-400 font-semibold">14 Gün Değişim</p>
              <p
                className={`text-xl font-extrabold tabular-nums mt-1 ${
                  (data.change_14d_kg ?? 0) <= 0 ? 'text-emerald-300' : 'text-amber-300'
                }`}
              >
                {data.change_14d_kg != null ? fmtSigned(data.change_14d_kg, 2, ' kg') : '—'}
              </p>
            </div>
            <div className="col-span-2 lg:col-span-1 card-athletic rounded-2xl p-4">
              <p className="text-[11px] text-zinc-400 font-semibold">Haftalık Hız</p>
              <p className="text-xl font-extrabold text-cyan-300 tabular-nums mt-1">
                {data.weekly_rate_kg != null ? `${fmtSigned(data.weekly_rate_kg, 2)} kg/hf` : '—'}
              </p>
            </div>
          </div>

          {/* Chart: Daily Dotted + 7d Moving Avg Thick Emerald + Target Line */}
          <div className="card-athletic rounded-2xl p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="text-sm font-extrabold text-zinc-100">
                  Tartı & 7 Günlük Hareketli Ortalama Grafiği
                </h2>
                <p className="text-[11px] text-zinc-400">
                  Noktalı çizgi günlük tartıyı, kalın zümrüt çizgi gerçek trendini gösterir.
                </p>
              </div>
              {targetWeight && (
                <span className="px-2.5 py-1 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 text-xs font-bold tabular-nums">
                  Hedef: {fmtNum(targetWeight, 1)} kg
                </span>
              )}
            </div>

            {chartData.length === 0 ? (
              <div className="py-14 text-center text-sm text-zinc-400">
                Grafik için yukarıdan ilk sabah tartını gir.
              </div>
            ) : (
              <div className="h-72 sm:h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                    <XAxis dataKey="label" stroke="#71717a" fontSize={11} />
                    <YAxis
                      stroke="#71717a"
                      fontSize={11}
                      domain={['dataMin - 1', 'dataMax + 1']}
                      tickFormatter={(v) => `${Number(v).toFixed(1)}kg`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#121216',
                        borderColor: '#27272a',
                        borderRadius: '12px',
                        fontSize: '12px',
                      }}
                    />
                    {targetWeight && (
                      <ReferenceLine
                        y={targetWeight}
                        ifOverflow="extendDomain"
                        stroke="#f59e0b"
                        strokeDasharray="6 4"
                        label={{
                          value: `Hedef ${fmtNum(targetWeight, 1)}kg`,
                          fill: '#fbbf24',
                          fontSize: 11,
                          position: 'insideTopRight',
                        }}
                      />
                    )}
                    <Line
                      type="monotone"
                      dataKey="weight_kg"
                      name="Günlük Tartı (kg)"
                      stroke="#71717a"
                      strokeWidth={1.5}
                      strokeDasharray="3 4"
                      dot={{ r: 4, fill: '#06b6d4', stroke: '#09090b', strokeWidth: 1.5 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="rolling_7d_avg"
                      name="7 Günlük Ortalama (kg)"
                      stroke="#10b981"
                      strokeWidth={3.5}
                      dot={chartData.length <= 1 ? { r: 5, fill: '#10b981' } : false}
                      activeDot={{ r: 6, fill: '#34d399' }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Water Retention Analysis + Plateau Detector */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="card-athletic rounded-2xl p-4 sm:p-5 border-cyan-500/30 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-extrabold text-cyan-300 flex items-center gap-2">
                  <Droplets className="w-4 h-4" />
                  Su Tutumu & Dalgalanma Analizi
                </h3>
                <button
                  onClick={() =>
                    onAskCoach(
                      'Son günlerdeki tartı dalgalanmalarım ve su tutumum hakkında ne düşünüyorsun?'
                    )
                  }
                  className="text-[11px] font-bold text-emerald-300 hover:underline flex items-center gap-1"
                >
                  <Bot className="w-3.5 h-3.5" /> AI Koç&apos;a Sor
                </button>
              </div>
              <p className="text-xs sm:text-sm text-zinc-200 leading-relaxed">
                {data.water_retention_analysis ||
                  'Tartı ve günlük tuz/uyku verilerin biriktikçe olası ödem ve glikojen kaynaklı su tutumu analizleri burada görünecek.'}
              </p>
            </div>

            <div
              className={`rounded-2xl p-4 sm:p-5 border space-y-2.5 ${
                data.plateau_detected
                  ? 'bg-amber-500/10 border-amber-500/40'
                  : 'card-athletic border-emerald-500/25'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <h3
                  className={`text-sm font-extrabold flex items-center gap-2 ${
                    data.plateau_detected ? 'text-amber-300' : 'text-emerald-300'
                  }`}
                >
                  <AlertTriangle className="w-4 h-4" />
                  Plato Dedektörü
                </h3>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                    data.plateau_detected
                      ? 'bg-amber-500/20 text-amber-300'
                      : 'bg-emerald-500/15 text-emerald-300'
                  }`}
                >
                  {data.plateau_detected ? `Plato (${data.plateau_days} gün)` : 'Trend Sağlıklı'}
                </span>
              </div>

              <p className="text-xs sm:text-sm text-zinc-200 leading-relaxed">
                {data.plateau_reason ||
                  'Şu an için belirgin bir 10-14 günlük plato tespit edilmedi. Planına istikrarlı devam et.'}
              </p>

              {(data.plateau_suggestions || []).length > 0 && (
                <ul className="space-y-1.5 pt-1">
                  {data.plateau_suggestions.map((sug, i) => (
                    <li key={i} className="text-xs text-zinc-300 flex items-start gap-2">
                      <span className="text-amber-400 font-bold">•</span>
                      <span>{sug}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Weight History List */}
          {data.logs.length > 0 && (
            <div className="card-athletic rounded-2xl p-4 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-400 mb-2">
                Tartı Geçmişi ({data.logs.length} kayıt)
              </h3>
              <div className="space-y-1.5 max-h-80 overflow-y-auto pr-1">
                {data.logs
                  .slice()
                  .reverse()
                  .map((log) => (
                    <div
                      key={log.id}
                      className="flex items-center justify-between gap-2 rounded-xl bg-zinc-900/80 border border-zinc-800/80 px-3.5 py-2.5 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-zinc-100">{fmtDateTr(log.date)}</span>
                          <span className="text-sm font-extrabold text-emerald-300 tabular-nums">
                            {fmtNum(log.weight_kg, 1)} kg
                          </span>
                          {log.rolling_7d_avg != null && (
                            <span className="text-[11px] text-zinc-400 tabular-nums">
                              (7g ort: {fmtNum(log.rolling_7d_avg, 2)} kg)
                            </span>
                          )}
                          {log.water_flag && (
                            <span className="px-2 py-0.5 rounded-full bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 text-[10px] font-bold">
                              💧{' '}
                              {typeof log.water_flag === 'string'
                                ? log.water_flag
                                : 'Olası Su Tutumu'}
                            </span>
                          )}
                        </div>
                        {log.notes && (
                          <p className="text-[11px] text-zinc-400 mt-0.5">{log.notes}</p>
                        )}
                      </div>
                      <button
                        onClick={() => handleDelete(log.id)}
                        className="p-1.5 text-zinc-500 hover:text-rose-400 shrink-0"
                        aria-label="Sil"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </>
      ) : null}
    </div>
  );
};
