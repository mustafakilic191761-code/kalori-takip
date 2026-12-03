import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Brain,
  Globe,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Users,
  X,
} from 'lucide-react';
import type {
  AiMemoryItem,
  AuthUser,
  ChatMessage,
  ChatSession,
  ChatSource,
  HealthResponse,
} from '../types/api';
import { ApiError, api } from '../lib/api';
import { CONTEXT_MODE_LABELS, getModelBadgeMeta } from '../lib/format';
import { MarkdownText } from '../components/MarkdownText';
import { useModalBehavior } from '../lib/useModal';

export interface PendingChatIntent {
  prompt: string;
  contextMode?: 'general' | 'whatif' | 'workout' | 'craving';
  workoutId?: number | null;
}

interface CoachChatPageProps {
  user: AuthUser;
  health: HealthResponse | null;
  pendingIntent: PendingChatIntent | null;
  onClearPendingIntent: () => void;
  onQuotaRefresh: () => void;
  onToast: (type: 'success' | 'error' | 'info', msg: string) => void;
}

const QUICK_CHIPS = [
  'Sabah aç karnına kardiyoya gitsem?',
  'Yeşil çay mı siyah çay mı?',
  '180 kcal kaldı yarına aktarayım mı?',
  'Dün kaçırdım bugün ne yapayım?',
  'Neden bu kadar su tutuyorum?',
];

function sourceLabel(src: string | ChatSource): { label: string; url?: string } {
  if (typeof src === 'string') return { label: src };
  return {
    label: src.title || src.coach_name || src.name || src.source || 'Kaynak',
    url: src.url,
  };
}

export const CoachChatPage: React.FC<CoachChatPageProps> = ({
  user,
  health,
  pendingIntent,
  onClearPendingIntent,
  onQuotaRefresh,
  onToast,
}) => {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [memories, setMemories] = useState<AiMemoryItem[]>([]);

  const [input, setInput] = useState('');
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [contextMode, setContextMode] = useState<'general' | 'whatif' | 'workout' | 'craving'>('general');
  const [contextWorkoutId, setContextWorkoutId] = useState<number | null>(null);
  const [quotaErrorBanner, setQuotaErrorBanner] = useState<string | null>(null);

  const [sending, setSending] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sessionsOpen, setSessionsOpen] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [newMemoryFact, setNewMemoryFact] = useState('');
  const [ratings, setRatings] = useState<Record<number, 1 | -1>>({});

  // Critical race-condition guard: prevents useEffect([activeSessionId]) from wiping freshly returned AI reply!
  const skipNextLoadRef = useRef(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useModalBehavior(sessionsOpen, () => setSessionsOpen(false));
  useModalBehavior(memoryOpen && window.innerWidth < 1024, () => setMemoryOpen(false));

  const loadSessionsAndMemory = useCallback(async () => {
    try {
      const [sList, memList] = await Promise.all([api.getChatSessions(), api.getMemories()]);
      setSessions(sList);
      setMemories(memList);
      setActiveSessionId((prev) => prev ?? (sList[0]?.id ?? null));
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Sohbet verileri yüklenemedi.');
    }
  }, [onToast]);

  useEffect(() => {
    loadSessionsAndMemory();
  }, [loadSessionsAndMemory]);

  useEffect(() => {
    if (skipNextLoadRef.current) {
      skipNextLoadRef.current = false;
      return;
    }
    if (!activeSessionId) {
      setMessages([]);
      return;
    }
    let active = true;
    setLoadingMessages(true);
    api
      .getChatMessages(activeSessionId)
      .then((list) => {
        if (active) setMessages(list);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoadingMessages(false);
      });
    return () => {
      active = false;
    };
  }, [activeSessionId]);

  // Auto-resize composer textarea cleanly whenever input changes
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(128, Math.max(42, el.scrollHeight))}px`;
  }, [input]);

  // Smooth cross-page "AI Koç'a Sor" handoff: populate, auto-resize, focus!
  useEffect(() => {
    if (pendingIntent) {
      setInput(pendingIntent.prompt);
      setContextMode(pendingIntent.contextMode || 'general');
      setContextWorkoutId(pendingIntent.workoutId ?? null);
      onClearPendingIntent();
      setTimeout(() => {
        textareaRef.current?.focus();
      }, 60);
    }
  }, [pendingIntent, onClearPendingIntent]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const handleNewSession = async () => {
    try {
      const created = await api.createChatSession('Yeni Sohbet');
      setSessions((prev) => [created, ...prev]);
      setActiveSessionId(created.id);
      setMessages([]);
      setSessionsOpen(false);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Yeni oturum açılamadı.');
    }
  };

  const handleDeleteSession = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.deleteChatSession(id);
      const next = sessions.filter((s) => s.id !== id);
      setSessions(next);
      if (activeSessionId === id) {
        setActiveSessionId(next[0]?.id ?? null);
      }
      onToast('info', 'Sohbet silindi.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Sohbet silinemedi.');
    }
  };

  const handleSend = async (customText?: string, forceNewSession = false) => {
    const text = (customText ?? input).trim();
    if (!text || sending) return;
    setInput('');
    setSending(true);

    const targetSessionId = forceNewSession ? null : activeSessionId;
    if (forceNewSession) {
      setMessages([]);
    }

    const tempId = Date.now();
    const optimisticUser: ChatMessage = {
      id: tempId,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await api.sendChatMessage({
        session_id: targetSessionId,
        message: text,
        use_web_search: useWebSearch,
        context_mode: contextMode,
        workout_id: contextWorkoutId,
      });

      const currentSession = sessions.find((s) => s.id === res.session_id);
      const needsTitleRefresh =
        res.session_id !== activeSessionId ||
        !currentSession ||
        currentSession.title === 'Yeni Sohbet';

      if (res.session_id && res.session_id !== activeSessionId) {
        skipNextLoadRef.current = true;
        setActiveSessionId(res.session_id);
      }

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempId),
        res.user_message,
        res.assistant_message,
      ]);
      setContextMode('general');
      setContextWorkoutId(null);

      if (needsTitleRefresh) {
        api.getChatSessions().then(setSessions).catch(() => {});
      }

      if (res.assistant_message.memory_updates && res.assistant_message.memory_updates.length > 0) {
        api.getMemories().then(setMemories).catch(() => {});
      }
      setQuotaErrorBanner(null);
      onQuotaRefresh();
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setInput(text);
      if (err instanceof ApiError && err.status === 429) {
        const msg =
          err.detail ||
          'Günlük AI Koç mesaj limitine ulaştın. Yarın kotan otomatik yenilenecek — kalori, beslenme, tartı ve antrenman takibini sınırsız kullanmaya devam edebilirsin!';
        setQuotaErrorBanner(msg);
        onQuotaRefresh();
        onToast('info', msg);
      } else {
        onToast('error', err instanceof Error ? err.message : 'AI Koç yanıt veremedi.');
      }
    } finally {
      setSending(false);
    }
  };

  const handleFeedback = async (msgId: number, rating: 1 | -1) => {
    try {
      await api.sendMessageFeedback(msgId, rating);
      setRatings((prev) => ({ ...prev, [msgId]: rating }));
      onToast(
        'success',
        rating === 1
          ? 'Olumlu geri bildirim LoRA veri setine kaydedildi 👍'
          : 'Geri bildirim kaydedildi 👎'
      );
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Geri bildirim kaydedilemedi.');
    }
  };

  const handleAddMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newMemoryFact.trim()) return;
    try {
      const item = await api.createMemory(newMemoryFact.trim());
      setMemories((prev) => [item, ...prev]);
      setNewMemoryFact('');
      onToast('success', 'Hafızaya eklendi! AI Koç artık bunu her sohbette bilecek.');
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hafıza eklenemedi.');
    }
  };

  const handleDeleteMemory = async (id: number) => {
    try {
      await api.deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Hafıza silinemedi.');
    }
  };

  // Live AI status badge for top bar (so user sees AI is ON, separate from Web Search toggle!)
  const aiReady = health
    ? typeof health.ai_ready === 'boolean'
      ? health.ai_ready
      : health.ai_provider === 'ollama'
      ? health.ollama_connected
      : false
    : false;
  const liveEngineText = health
    ? `${
        health.ai_provider === 'ollama'
          ? 'Ollama'
          : health.ai_provider === 'gemini'
          ? 'Gemini'
          : health.ai_provider === 'openai_compat'
          ? 'API'
          : health.ai_provider
      } • ${health.active_model || health.ollama_model || 'gemma3:4b'}`
    : 'AI Bağlanıyor';

  return (
    <div className="flex-1 min-h-0 flex flex-col gap-2.5">
      {/* Top Action Bar */}
      <div className="flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <button
            onClick={() => setSessionsOpen((v) => !v)}
            className="lg:hidden px-2.5 py-1.5 rounded-xl bg-zinc-900 border border-zinc-800 text-xs font-bold text-zinc-200 flex items-center gap-1.5 shrink-0"
          >
            <MessageSquare className="w-3.5 h-3.5 text-emerald-400" />
            Sohbetler
          </button>
          <div className="hidden lg:flex items-center gap-2.5 min-w-0">
            <h1 className="text-lg font-extrabold text-zinc-50 truncate flex items-center gap-2">
              <Bot className="w-5 h-5 text-emerald-400 shrink-0" />
              AI Koç Sohbeti
            </h1>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold border truncate ${
              aiReady
                ? 'bg-emerald-500/12 border-emerald-500/35 text-emerald-300'
                : 'bg-amber-500/12 border-amber-500/35 text-amber-300'
            }`}
            title="Canlı Yapay Zeka Motoru"
          >
            <span
              className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                aiReady ? 'bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.9)]' : 'bg-amber-400'
              }`}
            />
            <span className="truncate">{aiReady ? `AI Aktif: ${liveEngineText}` : 'Çevrimdışı RAG'}</span>
          </span>

          {!user.is_admin && typeof user.daily_ai_limit === 'number' && user.daily_ai_limit > 0 && (
            <span
              className={`hidden sm:inline-flex items-center px-2 py-1 rounded-full text-[11px] font-bold border tabular-nums shrink-0 ${
                (user.daily_ai_used ?? 0) >= user.daily_ai_limit
                  ? 'bg-rose-500/15 border-rose-500/35 text-rose-300'
                  : 'bg-zinc-900 border-zinc-800 text-zinc-300'
              }`}
            >
              {user.daily_ai_used ?? 0}/{user.daily_ai_limit} AI
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            onClick={() => setMemoryOpen((v) => !v)}
            className={`px-2.5 sm:px-3 py-1.5 rounded-xl border text-xs font-bold flex items-center gap-1.5 transition-colors ${
              memoryOpen
                ? 'bg-violet-500/20 border-violet-400/50 text-violet-200'
                : 'bg-zinc-900 border-zinc-800 text-zinc-300 hover:border-zinc-700'
            }`}
          >
            <Brain className="w-3.5 h-3.5 text-violet-400" />
            <span>Hafıza ({memories.length})</span>
          </button>
          <button
            onClick={handleNewSession}
            className="px-2.5 sm:px-3 py-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 text-xs font-bold flex items-center gap-1"
            title="Yeni Sohbet"
          >
            <Plus className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Yeni Sohbet</span>
          </button>
        </div>
      </div>

      {/* Main Split Container */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-3.5 overflow-hidden">
        {/* Desktop Sessions Sidebar */}
        <div className="hidden lg:flex lg:col-span-3 flex-col card-athletic rounded-2xl p-3 overflow-hidden">
          <div className="flex items-center justify-between px-1 pb-2 mb-2 border-b border-zinc-800/80">
            <span className="text-xs font-bold text-zinc-400 uppercase">Sohbet Geçmişi</span>
            <button
              onClick={handleNewSession}
              className="p-1 rounded-lg hover:bg-zinc-800 text-emerald-400"
              title="Yeni Sohbet"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            {sessions.length === 0 ? (
              <p className="text-xs text-zinc-500 p-2">İlk mesajını gönderince oturum oluşur.</p>
            ) : (
              sessions.map((s) => (
                <div
                  key={s.id}
                  onClick={() => setActiveSessionId(s.id)}
                  className={`group flex items-center justify-between gap-2 px-3 py-2.5 rounded-xl cursor-pointer text-xs transition-colors ${
                    activeSessionId === s.id
                      ? 'bg-emerald-500/15 border border-emerald-500/35 text-emerald-200 font-bold'
                      : 'bg-zinc-900/60 border border-transparent text-zinc-300 hover:bg-zinc-800/80'
                  }`}
                >
                  <span className="truncate">{s.title || `Sohbet #${s.id}`}</span>
                  <button
                    onClick={(e) => handleDeleteSession(s.id, e)}
                    className="opacity-0 group-hover:opacity-100 p-1 text-zinc-500 hover:text-rose-400 shrink-0"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Center Chat Area */}
        <div
          className={`${
            memoryOpen ? 'lg:col-span-6' : 'lg:col-span-9'
          } flex flex-col card-athletic rounded-2xl overflow-hidden min-h-0 h-full`}
        >
          {/* Messages Scroll Stream */}
          <div className="flex-1 min-h-0 overflow-y-auto p-3.5 sm:p-5 space-y-4">
            {loadingMessages ? (
              <div className="py-12 flex justify-center text-zinc-400">
                <Loader2 className="w-5 h-5 animate-spin text-emerald-400" />
              </div>
            ) : messages.length === 0 ? (
              <div className="py-6 sm:py-8 text-center space-y-4 max-w-lg mx-auto">
                <div className="w-14 h-14 mx-auto rounded-2xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center">
                  <Sparkles className="w-7 h-7 text-emerald-400" />
                </div>
                <div>
                  <h2 className="text-base font-extrabold text-zinc-100">
                    Kişisel AI Koçun Hazır
                  </h2>
                  <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                    Bugünkü ve dünkü beslenmeni, 7-14 günlük tartı trendini, son antrenmanlarını,
                    kalıcı hafızanı ve 12 Türk koçun yaklaşımlarını bilerek yanıt verir.
                  </p>
                </div>
                <div className="flex flex-wrap justify-center gap-2 pt-1">
                  {QUICK_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      onClick={() => handleSend(chip)}
                      className="px-3 py-2 rounded-xl bg-zinc-900 hover:bg-emerald-500/15 border border-zinc-800 hover:border-emerald-500/40 text-xs text-zinc-200 font-medium transition-all text-left"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === 'user';
                const currentRating = ratings[msg.id] ?? msg.rating;
                const badge = !isUser ? getModelBadgeMeta(msg.model_used) : null;

                return (
                  <div
                    key={msg.id}
                    className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[92%] sm:max-w-[84%] rounded-2xl px-4 py-3 space-y-2 ${
                        isUser
                          ? 'bg-emerald-500/20 border border-emerald-500/35 text-zinc-50 rounded-br-sm'
                          : 'bg-zinc-900/95 border border-zinc-800 text-zinc-100 rounded-bl-sm'
                      }`}
                    >
                      {isUser ? (
                        <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                      ) : (
                        <>
                          {msg.fallback_reason && (
                            <div className="rounded-lg bg-amber-500/12 border border-amber-500/30 px-2.5 py-1.5 text-[11px] text-amber-200 flex items-start gap-1.5">
                              <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                              <span>Çevrimdışı bilgi bankası yanıtı: {msg.fallback_reason}</span>
                            </div>
                          )}
                          <MarkdownText text={msg.content} />
                        </>
                      )}

                      {/* Sources & Memory Update Badges (Assistant only) */}
                      {!isUser && (
                        <div className="space-y-2 pt-1">
                          {((msg.rag_sources && msg.rag_sources.length > 0) ||
                            (msg.coach_refs && msg.coach_refs.length > 0) ||
                            (msg.web_sources && msg.web_sources.length > 0)) && (
                            <div className="flex flex-wrap gap-1.5">
                              {(msg.rag_sources || []).map((s, i) => {
                                const info = sourceLabel(s);
                                return (
                                  <span
                                    key={`rag-${i}`}
                                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/12 border border-emerald-500/25 text-[10px] font-semibold text-emerald-300"
                                  >
                                    <BookOpen className="w-2.5 h-2.5" /> RAG: {info.label}
                                  </span>
                                );
                              })}
                              {(msg.coach_refs || []).map((s, i) => {
                                const info = sourceLabel(s);
                                return (
                                  <span
                                    key={`coach-${i}`}
                                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/12 border border-amber-500/25 text-[10px] font-semibold text-amber-300"
                                  >
                                    <Users className="w-2.5 h-2.5" /> Koç: {info.label}
                                  </span>
                                );
                              })}
                              {(msg.web_sources || []).map((s, i) => {
                                const info = sourceLabel(s);
                                return info.url ? (
                                  <a
                                    key={`web-${i}`}
                                    href={info.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-cyan-500/12 border border-cyan-500/30 text-[10px] font-semibold text-cyan-300 hover:bg-cyan-500/20"
                                  >
                                    <Globe className="w-2.5 h-2.5" /> Web: {info.label}
                                  </a>
                                ) : (
                                  <span
                                    key={`web-${i}`}
                                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-cyan-500/12 border border-cyan-500/25 text-[10px] font-semibold text-cyan-300"
                                  >
                                    <Globe className="w-2.5 h-2.5" /> Web: {info.label}
                                  </span>
                                );
                              })}
                            </div>
                          )}

                          {msg.web_search_error && (
                            <p className="text-[10px] text-amber-300/90">
                              🌐 Web tarama notu: {msg.web_search_error}
                            </p>
                          )}

                          {msg.memory_updates && msg.memory_updates.length > 0 && (
                            <div className="flex flex-wrap gap-1.5">
                              {msg.memory_updates.map((m, i) => (
                                <span
                                  key={i}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-violet-500/15 border border-violet-500/30 text-[10px] font-semibold text-violet-300"
                                >
                                  <Brain className="w-2.5 h-2.5" /> Hafızaya Eklendi:{' '}
                                  {typeof m === 'string' ? m : m.fact || m.content}
                                </span>
                              ))}
                            </div>
                          )}

                          {/* Footer: Clear Colored Model Badge + LoRA Feedback 👍 / 👎 */}
                          <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-zinc-800/70">
                            {badge && (
                              <span
                                className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                                  badge.tone === 'ollama'
                                    ? 'bg-emerald-500/12 border-emerald-500/30 text-emerald-300'
                                    : badge.tone === 'cloud'
                                    ? 'bg-cyan-500/12 border-cyan-500/30 text-cyan-300'
                                    : 'bg-amber-500/12 border-amber-500/30 text-amber-300'
                                }`}
                              >
                                <span
                                  className={`w-1.5 h-1.5 rounded-full ${
                                    badge.tone === 'ollama'
                                      ? 'bg-emerald-400'
                                      : badge.tone === 'cloud'
                                      ? 'bg-cyan-400'
                                      : 'bg-amber-400'
                                  }`}
                                />
                                {badge.label}
                              </span>
                            )}
                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => handleFeedback(msg.id, 1)}
                                className={`p-1 rounded-lg transition-colors ${
                                  currentRating === 1
                                    ? 'bg-emerald-500/25 text-emerald-300'
                                    : 'text-zinc-500 hover:text-emerald-300 hover:bg-zinc-800'
                                }`}
                                title="Harika yanıt (LoRA eğitim verisine ekle)"
                              >
                                <ThumbsUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => handleFeedback(msg.id, -1)}
                                className={`p-1 rounded-lg transition-colors ${
                                  currentRating === -1
                                    ? 'bg-rose-500/25 text-rose-300'
                                    : 'text-zinc-500 hover:text-rose-300 hover:bg-zinc-800'
                                }`}
                                title="Geliştirilmeli"
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex justify-start">
                <div className="rounded-2xl rounded-bl-sm bg-zinc-900 border border-zinc-800 px-4 py-3 flex items-center gap-2 text-xs text-zinc-300">
                  <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
                  <span>
                    {useWebSearch
                      ? 'Makaleler & kişisel verilerin taranıyor...'
                      : 'AI Koç verilerini analiz edip yazıyor...'}
                  </span>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Quick Chips Strip */}
          {messages.length > 0 && (
            <div className="px-3 py-1.5 border-t border-zinc-800/60 flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0">
              {QUICK_CHIPS.map((chip) => (
                <button
                  key={chip}
                  onClick={() => handleSend(chip)}
                  disabled={sending}
                  className="px-2.5 py-1 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-[11px] text-zinc-300 shrink-0"
                >
                  {chip}
                </button>
              ))}
            </div>
          )}

          {/* Composer */}
          {quotaErrorBanner && (
            <div className="mx-3 mt-2 rounded-xl bg-amber-500/15 border border-amber-500/40 px-3.5 py-2.5 text-xs text-amber-200 flex items-start justify-between gap-2 shrink-0">
              <div className="flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                <span className="leading-snug">{quotaErrorBanner}</span>
              </div>
              <button
                type="button"
                onClick={() => setQuotaErrorBanner(null)}
                className="text-amber-300 hover:text-amber-100 shrink-0"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-2.5 sm:p-3 border-t border-zinc-800 bg-zinc-950/80 space-y-2 shrink-0"
          >
            <div className="flex items-center justify-between gap-2 flex-wrap px-0.5">
              <div className="flex items-center gap-1.5 flex-wrap">
                <button
                  type="button"
                  onClick={() => setUseWebSearch((v) => !v)}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-bold border transition-colors ${
                    useWebSearch
                      ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                      : 'bg-zinc-900 border-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  <Globe className="w-3.5 h-3.5" />
                  İnternet / Makale Tara: {useWebSearch ? 'AÇIK' : 'KAPALI'}
                </button>

                {contextMode !== 'general' && (
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-1 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 font-bold">
                    Bağlam: {CONTEXT_MODE_LABELS[contextMode] || contextMode}
                    <button
                      type="button"
                      onClick={() => {
                        setContextMode('general');
                        setContextWorkoutId(null);
                      }}
                      className="ml-0.5 hover:text-amber-100"
                      aria-label="Bağlamı temizle"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                )}
              </div>

              {messages.length > 0 && input.trim().length > 0 && contextMode !== 'general' && (
                <button
                  type="button"
                  disabled={sending}
                  onClick={() => handleSend(input, true)}
                  className="text-[11px] font-bold text-cyan-300 hover:underline"
                >
                  Yeni Sohbette Gönder →
                </button>
              )}
            </div>

            <div className="flex items-end gap-2">
              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                placeholder="Koçuna sor (Örn: Bugün 200 kcal kaldı ne yiyeyim?)..."
                className="flex-1 resize-none rounded-xl bg-zinc-900 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500 max-h-32 overflow-y-auto"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="p-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-zinc-950 transition-all shrink-0"
                aria-label="Gönder"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </form>
        </div>

        {/* Desktop Right Memory Panel */}
        {memoryOpen && (
          <div className="hidden lg:flex lg:col-span-3 flex-col card-athletic rounded-2xl p-3.5 overflow-hidden border-violet-500/30">
            <div className="flex items-center justify-between pb-2.5 mb-2.5 border-b border-zinc-800">
              <span className="text-xs font-extrabold text-violet-300 flex items-center gap-1.5">
                <Brain className="w-4 h-4" /> AI&apos;ın Hatırladıkları
              </span>
              <button
                onClick={() => setMemoryOpen(false)}
                className="text-zinc-400 hover:text-zinc-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleAddMemory} className="flex gap-1.5 mb-3">
              <input
                type="text"
                value={newMemoryFact}
                onChange={(e) => setNewMemoryFact(e.target.value)}
                placeholder="Örn: Laktoza hassasım..."
                className="flex-1 rounded-lg bg-zinc-950 border border-zinc-800 px-2.5 py-1.5 text-xs text-zinc-100"
              />
              <button
                type="submit"
                className="px-2.5 py-1.5 rounded-lg bg-violet-500 text-zinc-950 font-bold text-xs"
              >
                Ekle
              </button>
            </form>

            <div className="flex-1 overflow-y-auto space-y-2 pr-1">
              {memories.length === 0 ? (
                <p className="text-xs text-zinc-500">
                  Sohbet ettikçe AI Koç alışkanlıklarını buraya kaydeder. İstersen elle de
                  ekleyebilirsin.
                </p>
              ) : (
                memories.map((m) => (
                  <div
                    key={m.id}
                    className="rounded-xl bg-zinc-900/90 border border-zinc-800 p-2.5 flex items-start justify-between gap-2 text-xs"
                  >
                    <p className="text-zinc-200 leading-snug">{m.fact || m.content}</p>
                    <button
                      onClick={() => handleDeleteMemory(m.id)}
                      className="text-zinc-500 hover:text-rose-400 shrink-0"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {/* Mobile Sessions Drawer */}
      {sessionsOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="absolute inset-0 bg-black/70" onClick={() => setSessionsOpen(false)} />
          <div className="relative w-72 max-w-[85vw] bg-[#121216] border-r border-zinc-800 p-4 safe-top safe-bottom flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-zinc-100">Sohbet Oturumları</h3>
              <button onClick={() => setSessionsOpen(false)} className="p-1 text-zinc-400">
                <X className="w-4 h-4" />
              </button>
            </div>
            <button
              onClick={handleNewSession}
              className="w-full py-2.5 rounded-xl bg-emerald-500 text-zinc-950 font-bold text-xs flex items-center justify-center gap-1"
            >
              <Plus className="w-4 h-4" /> Yeni Sohbet
            </button>
            <div className="flex-1 overflow-y-auto space-y-1.5">
              {sessions.length === 0 ? (
                <p className="text-xs text-zinc-500 p-2">
                  Henüz kayıtlı sohbet yok. Mesaj gönderdiğinde otomatik kaydedilir.
                </p>
              ) : (
                sessions.map((s) => (
                  <div
                    key={s.id}
                    onClick={() => {
                      setActiveSessionId(s.id);
                      setSessionsOpen(false);
                    }}
                    className={`flex items-center justify-between px-3 py-2.5 rounded-xl text-xs ${
                      activeSessionId === s.id
                        ? 'bg-emerald-500/20 text-emerald-300 font-bold'
                        : 'bg-zinc-900 text-zinc-300'
                    }`}
                  >
                    <span className="truncate">{s.title || `Sohbet #${s.id}`}</span>
                    <button
                      onClick={(e) => handleDeleteSession(s.id, e)}
                      className="p-1 text-zinc-500 hover:text-rose-400"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Mobile Memory Sheet */}
      {memoryOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex flex-col justify-end">
          <div className="absolute inset-0 bg-black/70" onClick={() => setMemoryOpen(false)} />
          <div className="relative bg-[#121216] border-t border-violet-500/30 rounded-t-3xl p-5 safe-bottom max-h-[82dvh] flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-extrabold text-violet-300 flex items-center gap-1.5">
                <Brain className="w-4 h-4" /> AI&apos;ın Senin Hakkında Hatırladıkları
              </span>
              <button onClick={() => setMemoryOpen(false)} className="p-1 text-zinc-400">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleAddMemory} className="flex gap-2">
              <input
                type="text"
                value={newMemoryFact}
                onChange={(e) => setNewMemoryFact(e.target.value)}
                placeholder="Hatırlanmasını istediğin bilgi..."
                className="flex-1 rounded-xl bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm text-zinc-100"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-violet-500 text-zinc-950 font-bold text-xs"
              >
                Ekle
              </button>
            </form>
            <div className="overflow-y-auto space-y-2">
              {memories.length === 0 ? (
                <p className="text-xs text-zinc-500 py-4 text-center">
                  Henüz hafıza kaydı yok. Sohbet ettikçe AI alışkanlıklarını buraya ekler.
                </p>
              ) : (
                memories.map((m) => (
                  <div
                    key={m.id}
                    className="rounded-xl bg-zinc-900 border border-zinc-800 p-3 flex items-start justify-between gap-2 text-xs"
                  >
                    <p className="text-zinc-200">{m.fact || m.content}</p>
                    <button
                      onClick={() => handleDeleteMemory(m.id)}
                      className="text-zinc-500 hover:text-rose-400"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
