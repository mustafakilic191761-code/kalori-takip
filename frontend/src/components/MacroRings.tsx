import React from 'react';
import type { MacroTotals, NutritionTargets } from '../types/api';
import { fmtNum } from '../lib/format';

interface MacroRingsProps {
  targets: NutritionTargets;
  eaten: MacroTotals;
  planned: MacroTotals;
  remaining: MacroTotals;
  remainingAll?: MacroTotals;
}

export const MacroRings: React.FC<MacroRingsProps> = ({
  targets,
  eaten,
  planned,
  remaining,
  remainingAll,
}) => {
  const targetKcal = Math.max(1, targets.calories || 2000);
  const eatenKcal = Math.max(0, eaten.calories || 0);
  const plannedKcal = Math.max(0, planned.calories || 0);
  const totalKcal = eatenKcal + plannedKcal;

  // Always compute plan-included remaining consistently with What-If & Craving Rescue!
  const remKcal =
    remainingAll?.calories !== undefined ? remainingAll.calories : targetKcal - totalKcal;
  const isOver = remKcal < 0;

  const radius = 68;
  const circumference = 2 * Math.PI * radius;
  const eatenPct = Math.min(1, eatenKcal / targetKcal);
  const totalPct = Math.min(1, totalKcal / targetKcal);

  const eatenLen = circumference * eatenPct;
  const totalLen = circumference * totalPct;

  const totalSodiumGrams = ((eaten.sodium_mg || 0) + (planned.sodium_mg || 0)) / 1000;
  const totalFiberGrams = (eaten.fiber_g || 0) + (planned.fiber_g || 0);

  const macros = [
    {
      label: 'Protein',
      eaten: eaten.protein_g || 0,
      planned: planned.protein_g || 0,
      target: Math.max(1, targets.protein_g || 160),
      rem:
        remainingAll?.protein_g !== undefined
          ? remainingAll.protein_g
          : (targets.protein_g || 160) - ((eaten.protein_g || 0) + (planned.protein_g || 0)),
      barEaten: 'bg-cyan-400',
      barPlanned: 'bg-cyan-400/35',
      dot: 'bg-cyan-400',
    },
    {
      label: 'Karbonhidrat',
      eaten: eaten.carbs_g || 0,
      planned: planned.carbs_g || 0,
      target: Math.max(1, targets.carbs_g || 200),
      rem:
        remainingAll?.carbs_g !== undefined
          ? remainingAll.carbs_g
          : (targets.carbs_g || 200) - ((eaten.carbs_g || 0) + (planned.carbs_g || 0)),
      barEaten: 'bg-amber-400',
      barPlanned: 'bg-amber-400/35',
      dot: 'bg-amber-400',
    },
    {
      label: 'Yağ',
      eaten: eaten.fat_g || 0,
      planned: planned.fat_g || 0,
      target: Math.max(1, targets.fat_g || 60),
      rem:
        remainingAll?.fat_g !== undefined
          ? remainingAll.fat_g
          : (targets.fat_g || 60) - ((eaten.fat_g || 0) + (planned.fat_g || 0)),
      barEaten: 'bg-rose-400',
      barPlanned: 'bg-rose-400/35',
      dot: 'bg-rose-400',
    },
  ];

  const eatenOnlyRemainingKcal = remaining?.calories ?? targetKcal - eatenKcal;

  return (
    <div className="card-athletic rounded-2xl p-4 sm:p-6">
      <div className="flex flex-col md:flex-row items-center gap-6">
        {/* Calorie Ring */}
        <div className="relative w-44 h-44 shrink-0 flex items-center justify-center">
          <svg className="w-44 h-44 -rotate-90" viewBox="0 0 168 168">
            <circle
              cx="84"
              cy="84"
              r={radius}
              fill="none"
              stroke="rgba(39,39,42,0.9)"
              strokeWidth="13"
            />
            {totalLen > 0 && (
              <circle
                cx="84"
                cy="84"
                r={radius}
                fill="none"
                stroke={isOver ? 'rgba(244,63,94,0.38)' : 'rgba(16,185,129,0.30)'}
                strokeWidth="13"
                strokeLinecap="round"
                strokeDasharray={`${totalLen} ${circumference}`}
                className="transition-all duration-500"
              />
            )}
            {eatenLen > 0 && (
              <circle
                cx="84"
                cy="84"
                r={radius}
                fill="none"
                stroke={isOver ? '#f43f5e' : '#10b981'}
                strokeWidth="13"
                strokeLinecap="round"
                strokeDasharray={`${eatenLen} ${circumference}`}
                className="transition-all duration-500"
              />
            )}
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-3">
            <span className="text-[11px] uppercase tracking-wider font-semibold text-zinc-400">
              {isOver ? 'Plan Aşımı' : plannedKcal > 0 ? 'Plan Dahil Kalan' : 'Kalan'}
            </span>
            <span
              className={`text-3xl font-extrabold tabular-nums tracking-tight leading-none mt-1 ${
                isOver ? 'text-rose-400' : 'text-emerald-400'
              }`}
            >
              {fmtNum(Math.abs(Math.round(remKcal)))}
            </span>
            <span className="text-[11px] text-zinc-400 mt-1 tabular-nums">
              Hedef {fmtNum(Math.round(targetKcal))} kcal
            </span>
          </div>
        </div>

        {/* Summary pills + Macro Progress Bars */}
        <div className="flex-1 w-full space-y-4">
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-xl bg-zinc-900/90 border border-zinc-800/80 px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
                <span className="w-2 h-2 rounded-full bg-emerald-400" />
                Yenilen
              </div>
              <p className="text-base sm:text-lg font-bold tabular-nums text-zinc-100 mt-0.5">
                {fmtNum(Math.round(eatenKcal))}
                <span className="text-[11px] font-normal text-zinc-500 ml-1">kcal</span>
              </p>
              {plannedKcal > 0 && (
                <p className="text-[10px] text-zinc-500 tabular-nums">
                  Şu an boşluk: {fmtNum(Math.round(eatenOnlyRemainingKcal))}
                </p>
              )}
            </div>
            <div className="rounded-xl bg-zinc-900/90 border border-zinc-800/80 px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
                <span className="w-2 h-2 rounded-full bg-emerald-400/40 border border-emerald-400/60" />
                Planlı
              </div>
              <p className="text-base sm:text-lg font-bold tabular-nums text-zinc-200 mt-0.5">
                {fmtNum(Math.round(plannedKcal))}
                <span className="text-[11px] font-normal text-zinc-500 ml-1">kcal</span>
              </p>
            </div>
            <div className="rounded-xl bg-zinc-900/90 border border-zinc-800/80 px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
                <span className="w-2 h-2 rounded-full bg-cyan-400" />
                Lif / Sodyum
              </div>
              <p className="text-sm sm:text-base font-bold tabular-nums text-zinc-200 mt-0.5">
                {fmtNum(Math.round(totalFiberGrams))}g
                <span className="text-[11px] font-normal text-zinc-500 ml-1">
                  / {fmtNum(totalSodiumGrams, 1)}g
                </span>
              </p>
            </div>
          </div>

          <div className="space-y-3">
            {macros.map((m) => {
              const eatenW = Math.min(100, (m.eaten / m.target) * 100);
              const totalW = Math.min(100, ((m.eaten + m.planned) / m.target) * 100);
              const over = m.rem < 0;
              return (
                <div key={m.label}>
                  <div className="flex items-baseline justify-between text-xs mb-1 gap-2">
                    <span className="font-semibold text-zinc-200 flex items-center gap-1.5 shrink-0">
                      <span className={`w-2 h-2 rounded-full ${m.dot}`} />
                      {m.label}
                    </span>
                    <div className="tabular-nums flex items-center gap-1.5 sm:gap-2 flex-wrap justify-end">
                      <span className="text-zinc-100 font-semibold">
                        {fmtNum(Math.round(m.eaten))}g
                      </span>
                      {m.planned > 0 && (
                        <span className="text-zinc-400 text-[11px]">
                          +{fmtNum(Math.round(m.planned))}g plan
                        </span>
                      )}
                      <span className="text-zinc-500">/ {fmtNum(Math.round(m.target))}g</span>
                      <span
                        className={`text-[11px] font-semibold px-1.5 py-0.5 rounded ${
                          over ? 'bg-rose-500/15 text-rose-300' : 'bg-zinc-800 text-zinc-300'
                        }`}
                      >
                        {over
                          ? `+${fmtNum(Math.abs(Math.round(m.rem)))}g aşım`
                          : `${fmtNum(Math.round(m.rem))}g kaldı`}
                      </span>
                    </div>
                  </div>
                  <div className="h-2.5 rounded-full bg-zinc-800/90 overflow-hidden relative">
                    <div
                      className={`absolute inset-y-0 left-0 rounded-full transition-all duration-500 ${m.barPlanned}`}
                      style={{ width: `${totalW}%` }}
                    />
                    <div
                      className={`absolute inset-y-0 left-0 rounded-full transition-all duration-500 ${
                        over ? 'bg-rose-500' : m.barEaten
                      }`}
                      style={{ width: `${eatenW}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
