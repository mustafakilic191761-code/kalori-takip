import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpen,
  Bot,
  Loader2,
  Scale,
  Search,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import type { Coach, CoachCompareResponse } from '../types/api';
import { api } from '../lib/api';
import { COACH_TOPICS } from '../lib/format';
import { useModalBehavior } from '../lib/useModal';

interface CoachesPageProps {
  onAskCoach: (prompt: string) => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

export const CoachesPage: React.FC<CoachesPageProps> = ({ onAskCoach, onToast }) => {
  const [tab, setTab] = useState<'profiles' | 'compare'>('profiles');
  const [coaches, setCoaches] = useState<Coach[]>([]);
  const [allSchools, setAllSchools] = useState<string[]>([]);
  const [loadingCoaches, setLoadingCoaches] = useState(true);
  const [query, setQuery] = useState('');
  const [schoolFilter, setSchoolFilter] = useState('');
  const [selectedCoach, setSelectedCoach] = useState<Coach | null>(null);

  useModalBehavior(Boolean(selectedCoach), () => setSelectedCoach(null));

  // Topic Compare State
  const [activeTopic, setActiveTopic] = useState<string>(COACH_TOPICS[0].key);
  const [compareData, setCompareData] = useState<CoachCompareResponse | null>(null);
  const [loadingCompare, setLoadingCompare] = useState(false);

  // Load full unfiltered school list once so selecting a school never erases other options!
  useEffect(() => {
    api
      .getCoaches()
      .then((all) => {
        const set = new Set<string>();
        all.forEach((c) => c.school && set.add(c.school));
        setAllSchools(Array.from(set).sort((a, b) => a.localeCompare(b, 'tr')));
      })
      .catch(() => {});
  }, []);

  const loadCoaches = useCallback(async () => {
    setLoadingCoaches(true);
    try {
      const list = await api.getCoaches({
        q: query.trim() || undefined,
        school: schoolFilter || undefined,
      });
      setCoaches(list);
      if (!query.trim() && !schoolFilter && list.length > 0) {
        const set = new Set<string>();
        list.forEach((c) => c.school && set.add(c.school));
        setAllSchools(Array.from(set).sort((a, b) => a.localeCompare(b, 'tr')));
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Koç kütüphanesi yüklenemedi.');
    } finally {
      setLoadingCoaches(false);
    }
  }, [query, schoolFilter, onToast]);

  useEffect(() => {
    const t = setTimeout(() => {
      loadCoaches();
    }, 180);
    return () => clearTimeout(t);
  }, [loadCoaches]);

  useEffect(() => {
    if (tab !== 'compare') return;
    let active = true;
    setLoadingCompare(true);
    api
      .compareCoaches(activeTopic)
      .then((res) => {
        if (active) setCompareData(res);
      })
      .catch((err) => {
        if (active) onToast('error', err instanceof Error ? err.message : 'Karşılaştırma yüklenemedi.');
      })
      .finally(() => {
        if (active) setLoadingCompare(false);
      });
    return () => {
      active = false;
    };
  }, [tab, activeTopic, onToast]);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-zinc-50 tracking-tight flex items-center gap-2">
            <Users className="w-5 h-5 text-emerald-400" />
            Türk Sporcular & Koçlar Kütüphanesi
          </h1>
          <p className="text-xs text-zinc-400">
            12 Türk fitness figürünün ekollerini nesnel biçimde incele, 9 kritik konuda bilimsel
            özetle yan yana karşılaştır.
          </p>
        </div>

        <div className="inline-flex rounded-xl bg-zinc-900 border border-zinc-800 p-1 self-start">
          <button
            onClick={() => setTab('profiles')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 ${
              tab === 'profiles'
                ? 'bg-emerald-500 text-zinc-950'
                : 'text-zinc-400 hover:text-zinc-100'
            }`}
          >
            <Users className="w-3.5 h-3.5" />
            12 Koç Profili
          </button>
          <button
            onClick={() => setTab('compare')}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 ${
              tab === 'compare'
                ? 'bg-emerald-500 text-zinc-950'
                : 'text-zinc-400 hover:text-zinc-100'
            }`}
          >
            <Scale className="w-3.5 h-3.5" />
            Konu Karşılaştırması
          </button>
        </div>
      </div>

      {tab === 'profiles' ? (
        <div className="space-y-4">
          {/* Search & School Filter */}
          <div className="card-athletic rounded-2xl p-3.5 flex flex-col sm:flex-row gap-2.5">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Koç adı veya ekol ara (Ağırsağlam, Ege Fitness, Güray Aydın, Şahan Yağcı...)"
                className="w-full pl-10 pr-4 py-2 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
              />
            </div>
            <select
              value={schoolFilter}
              onChange={(e) => setSchoolFilter(e.target.value)}
              className="sm:w-56 rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-200"
            >
              <option value="">Tüm Ekoller</option>
              {allSchools.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          {loadingCoaches ? (
            <div className="py-12 flex justify-center text-zinc-400">
              <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
            </div>
          ) : coaches.length === 0 ? (
            <div className="card-athletic rounded-2xl p-8 text-center space-y-3">
              <p className="text-sm font-semibold text-zinc-300">
                Aramanla eşleşen sporcu veya koç bulunamadı.
              </p>
              <button
                onClick={() => {
                  setQuery('');
                  setSchoolFilter('');
                }}
                className="px-4 py-2 rounded-xl bg-emerald-500 text-zinc-950 text-xs font-bold"
              >
                Filtreleri Temizle
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
              {coaches.map((c) => (
                <div
                  key={c.id}
                  onClick={() => setSelectedCoach(c)}
                  className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-3 hover:border-emerald-500/40 cursor-pointer transition-all group"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-base font-extrabold text-zinc-50 group-hover:text-emerald-300 transition-colors">
                        {c.name}
                      </h3>
                      <span className="px-2 py-0.5 rounded-lg bg-emerald-500/12 border border-emerald-500/25 text-emerald-300 text-[10px] font-bold shrink-0">
                        {c.school}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-300 leading-relaxed line-clamp-3">
                      {c.bio || c.philosophy || c.known_for}
                    </p>
                  </div>

                  <div className="pt-2 border-t border-zinc-800/70 flex items-center justify-between gap-2">
                    <span className="text-[11px] text-zinc-400">
                      {c.stances ? `${c.stances.length} konuda görüş` : 'Detayı gör'}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onAskCoach(
                          `${c.name} (${c.school}) ekolü benim mevcut hedeflerim ve definasyon sürecim için ne kadar uygun? Artıları ve dikkat etmem gerekenler neler?`
                        );
                      }}
                      className="px-2.5 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-300 text-[11px] font-bold flex items-center gap-1"
                    >
                      <Bot className="w-3 h-3" />
                      AI Koç&apos;a Sor
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        /* TOPIC COMPARISON MATRIX TAB */
        <div className="space-y-4">
          <div className="flex items-center gap-1.5 flex-wrap">
            {COACH_TOPICS.map((t) => (
              <button
                key={t.key}
                onClick={() => setActiveTopic(t.key)}
                className={`px-3 py-2 rounded-xl text-xs font-bold border transition-all ${
                  activeTopic === t.key
                    ? 'bg-emerald-500 text-zinc-950 border-emerald-400 shadow-sm'
                    : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-zinc-700'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {loadingCompare ? (
            <div className="card-athletic rounded-2xl p-12 flex justify-center text-zinc-400">
              <Loader2 className="w-6 h-6 animate-spin text-emerald-400" />
            </div>
          ) : compareData ? (
            <div className="space-y-4">
              <div className="rounded-2xl bg-gradient-to-br from-emerald-500/15 via-cyan-500/8 to-zinc-900 border border-emerald-500/35 p-5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-emerald-400 shrink-0" />
                    <h2 className="text-base sm:text-lg font-extrabold text-zinc-50">
                      {compareData.topic_title} — Bilimsel Özet
                    </h2>
                  </div>
                  <button
                    onClick={() =>
                      onAskCoach(
                        `"${compareData.topic_title}" konusunda Türk koçların yaklaşımlarını benim mevcut kalori ve antrenman durumuma göre yorumlar mısın? Hangisi bana daha uygun?`
                      )
                    }
                    className="self-start sm:self-center px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-xs flex items-center gap-1.5 shrink-0"
                  >
                    <Bot className="w-4 h-4" />
                    Bu Konuyu AI Koç&apos;a Sor
                  </button>
                </div>
                <p className="text-xs sm:text-sm text-zinc-200 leading-relaxed">
                  {compareData.scientific_verdict}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {(compareData.entries || []).map((entry) => (
                  <div
                    key={entry.coach_id}
                    className="card-athletic rounded-2xl p-4 flex flex-col justify-between gap-2.5"
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-extrabold text-zinc-100">
                            {entry.coach_name}
                          </h3>
                          <p className="text-[11px] text-zinc-400">{entry.school}</p>
                        </div>
                        <span className="px-2 py-0.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[10px] font-bold shrink-0">
                          {entry.stance}
                        </span>
                      </div>
                      <p className="text-xs font-semibold text-emerald-300 leading-snug">
                        {entry.summary}
                      </p>
                      {entry.detail && (
                        <p className="text-xs text-zinc-400 leading-relaxed">{entry.detail}</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* Coach Detail Modal */}
      {selectedCoach && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
          <div
            className="absolute inset-0 bg-black/75 backdrop-blur-sm"
            onClick={() => setSelectedCoach(null)}
          />
          <div className="relative w-full sm:max-w-xl bg-[#121216] border border-zinc-800 rounded-t-3xl sm:rounded-2xl p-5 safe-bottom max-h-[92dvh] overflow-y-auto space-y-4 shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300">
                  {selectedCoach.school}
                </span>
                <h2 className="text-lg font-extrabold text-zinc-50 mt-1">{selectedCoach.name}</h2>
              </div>
              <button
                onClick={() => setSelectedCoach(null)}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {(selectedCoach.bio || selectedCoach.philosophy) && (
              <p className="text-xs sm:text-sm text-zinc-300 leading-relaxed">
                {selectedCoach.bio || selectedCoach.philosophy}
              </p>
            )}

            {(selectedCoach.stances || []).length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-bold uppercase text-zinc-400 flex items-center gap-1.5">
                  <BookOpen className="w-3.5 h-3.5 text-emerald-400" /> Konu Bazlı Yaklaşımları
                </h3>
                {selectedCoach.stances!.map((st, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-3 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-zinc-100">
                        {st.topic_title ||
                          COACH_TOPICS.find((t) => t.key === st.topic)?.label ||
                          st.topic}
                      </span>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-500/15 text-amber-300">
                        {st.stance}
                      </span>
                    </div>
                    <p className="text-xs text-emerald-300 font-medium">{st.summary}</p>
                    {st.detail && <p className="text-[11px] text-zinc-400">{st.detail}</p>}
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={() => {
                const coachName = selectedCoach.name;
                setSelectedCoach(null);
                onAskCoach(
                  `${coachName} yaklaşımını benim definasyon planıma göre değerlendirir misin? Neleri uygulamalıyım?`
                );
              }}
              className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-sm flex items-center justify-center gap-2"
            >
              <Bot className="w-4 h-4" />
              AI Koç&apos;a Sor
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
