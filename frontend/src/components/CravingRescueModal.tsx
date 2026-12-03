import React, { useEffect, useState } from 'react';
import { Bot, Loader2, Sparkles, X, Zap } from 'lucide-react';
import type { CravingRescueResponse } from '../types/api';
import { api } from '../lib/api';
import { fmtNum } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';

interface CravingRescueModalProps {
  date: string;
  onClose: () => void;
  onAskCoach: (prompt: string) => void;
}

export const CravingRescueModal: React.FC<CravingRescueModalProps> = ({
  date,
  onClose,
  onAskCoach,
}) => {
  useModalBehavior(true, onClose);
  const [data, setData] = useState<CravingRescueResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getCravingRescue(date)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Veri yüklenemedi.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [date]);

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/75 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full sm:max-w-xl bg-[#121216] border border-amber-500/30 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] overflow-y-auto shadow-2xl">
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center shrink-0">
              <Zap className="w-5 h-5 text-amber-400" />
            </div>
            <div>
              <h3 className="text-base font-bold text-zinc-50">Acil Açlık & Kriz Modu</h3>
              <p className="text-xs text-zinc-400">
                Kalan bütçene uygun tok tutan Türk market seçenekleri + kalori bankacılığı analizi
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400 hover:text-zinc-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {loading && (
          <div className="py-12 flex flex-col items-center gap-2 text-zinc-400">
            <Loader2 className="w-6 h-6 animate-spin text-amber-400" />
            <span className="text-xs">Kalan makroların analiz ediliyor...</span>
          </div>
        )}

        {error && (
          <div className="p-3.5 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-200 text-sm">
            {error}
          </div>
        )}

        {data && !loading && (
          <div className="space-y-4">
            {/* Kalan Bütçe Özeti */}
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3.5">
                <p className="text-[11px] text-zinc-400 uppercase font-semibold">Kalan Kalori</p>
                <p
                  className={`text-2xl font-extrabold tabular-nums mt-0.5 ${
                    data.remaining_calories >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {fmtNum(Math.round(data.remaining_calories))} kcal
                </p>
              </div>
              <div className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3.5">
                <p className="text-[11px] text-zinc-400 uppercase font-semibold">Kalan Protein</p>
                <p className="text-2xl font-extrabold tabular-nums text-cyan-400 mt-0.5">
                  {fmtNum(Math.round(data.remaining_protein_g))} g
                </p>
              </div>
            </div>

            {/* Yarına Aktarayım mı? (Calorie Banking) */}
            {data.banking_analysis && (
              <div className="rounded-2xl bg-gradient-to-br from-emerald-500/10 via-cyan-500/5 to-transparent border border-emerald-500/25 p-4">
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" />
                    Yarına Aktarayım mı? (Calorie Banking)
                  </span>
                  <span
                    className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                      data.banking_analysis.can_bank
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-amber-500/20 text-amber-300'
                    }`}
                  >
                    {data.banking_analysis.verdict}
                  </span>
                </div>
                <p className="text-xs text-zinc-300 leading-relaxed">
                  {data.banking_analysis.explanation}
                </p>
              </div>
            )}

            {/* Tok Tutan Seçenekler */}
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-zinc-400 mb-2">
                Bütçene Sığan Yüksek Hacimli Seçenekler
              </h4>
              <div className="space-y-2">
                {(data.snack_options || []).map((opt, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl bg-zinc-900/90 border border-zinc-800/90 p-3.5 hover:border-zinc-700 transition-colors"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-bold text-zinc-100">{opt.name}</p>
                        <p className="text-xs text-zinc-400">{opt.portion}</p>
                      </div>
                      <span className="text-sm font-extrabold text-emerald-400 tabular-nums shrink-0">
                        {fmtNum(Math.round(opt.calories))} kcal
                      </span>
                    </div>
                    <div className="flex items-center gap-3 mt-2 text-[11px] tabular-nums">
                      <span className="text-cyan-300 font-semibold">P: {fmtNum(opt.protein_g, 1)}g</span>
                      <span className="text-amber-300 font-semibold">K: {fmtNum(opt.carbs_g, 1)}g</span>
                      <span className="text-rose-300 font-semibold">Y: {fmtNum(opt.fat_g, 1)}g</span>
                    </div>
                    {opt.why_good && (
                      <p className="text-xs text-zinc-400 mt-1.5 leading-snug">{opt.why_good}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={() => {
                onClose();
                onAskCoach(
                  `Bugün ${Math.round(data.remaining_calories)} kcal ve ${Math.round(
                    data.remaining_protein_g
                  )}g proteinim kaldı, biraz açlık bastırdı. Şu an ne yesem ya da bunu yarına aktarsam nasıl olur?`
                );
              }}
              className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/35 text-emerald-300 font-bold text-sm transition-all"
            >
              <Bot className="w-4 h-4" />
              AI Koç&apos;a Sor (Canlı Verimle Yorumla)
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
