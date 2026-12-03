import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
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
import type { AiMemoryItem, ChatMessage, ChatSession, ChatSource } from '../types/api';
import { api } from '../lib/api';
import { MarkdownText } from '../components/MarkdownText';

export interface PendingChatIntent {
  prompt: string;
  contextMode?: 'general' | 'whatif' | 'workout' | 'craving';
  workoutId?: number | null;
}

interface CoachChatPageProps {
  pendingIntent: PendingChatIntent | null;
  onClearPendingIntent: () => void;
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
  pendingIntent,
  onClearPendingIntent,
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

  const [sending, setSending] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sessionsOpen, setSessionsOpen] = useState(false);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [newMemoryFact, setNewMemoryFact] = useState('');
  const [ratings, setRatings] = useState<Record<number, 1 | -1>>({});

  const bottomRef = useRef<HTMLDivElement>(null);

  const loadSessionsAndMemory = useCallback(async () => {
    try {
      const [sList, memList] = await Promise.all([api.getChatSessions(), api.getMemories()]);
      setSessions(sList);
      setMemories(memList);
      if (sList.length > 0 && !activeSessionId) {
        setActiveSessionId(sList[0].id);
      }
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Sohbet verileri yüklenemedi.');
    }
  }, [activeSessionId, onToast]);

  useEffect(() => {
    loadSessionsAndMemory();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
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

  useEffect(() => {
    if (pendingIntent) {
      setInput(pendingIntent.prompt);
      setContextMode(pendingIntent.contextMode || 'general');
      setContextWorkoutId(pendingIntent.workoutId ?? null);
      onClearPendingIntent();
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

  const handleSend = async (customText?: string) => {
    const text = (customText ?? input).trim();
    if (!text || sending) return;
    setInput('');
    setSending(true);

    // Optimistic user bubble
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
        session_id: activeSessionId,
        message: text,
        use_web_search: useWebSearch,
        context_mode: contextMode,
        workout_id: contextWorkoutId,
      });

      if (res.session_id && res.session_id !== activeSessionId) {
        setActiveSessionId(res.session_id);
        api.getChatSessions().then(setSessions).catch(() => {});
      }

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempId),
        res.user_message,
        res.assistant_message,
      ]);
      setContextMode('general');
      setContextWorkoutId(null);

      // Refresh memories in case the AI learned something new
      if (res.assistant_message.memory_updates && res.assistant_message.memory_updates.length > 0) {
        api.getMemories().then(setMemories).catch(() => {});
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setInput(text);
      onToast('error', err instanceof Error ? err.message : 'AI Koç yanıt veremedi.');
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

  return (
    <div className="flex flex-col h-[calc(100vh-8.5rem)] lg:h-[calc(100vh-3.5rem)] gap-3">
      {/* Top Action Bar */}
      <div className="flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <button
            onClick={() => setSessionsOpen((v) => !v)}
            className="lg:hidden px-2.5 py-1.5 rounded-xl bg-zinc-900 border border-zinc-800 text-xs font-bold text-zinc-200 flex items-center gap-1.5"
          >
            <MessageSquare className="w-3.5 h-3.5 text-emerald-400" />
            Sohbetler
          </button>
          <div className="min-w-0">
            <h1 className="text-base sm:text-lg font-extrabold text-zinc-50 truncate flex items-center gap-2">
              <Bot className="w-5 h-5 text-emerald-400 shrink-0" />
              AI Koç Sohbeti
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setMemoryOpen((v) => !v)}
            className={`px-3 py-1.5 rounded-xl border text-xs font-bold flex items-center gap-1.5 transition-colors ${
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
            className="px-3 py-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 text-xs font-bold flex items-center gap-1"
          >
            <Plus className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Yeni Sohbet</span>
          </button>
        </div>
      </div>

      {/* Main Split Container */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-3.5">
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
          } flex flex-col card-athletic rounded-2xl overflow-hidden min-h-0`}
        >
          {/* Messages Scroll Stream */}
          <div className="flex-1 overflow-y-auto p-3.5 sm:p-5 space-y-4">
            {loadingMessages ? (
              <div className="py-12 flex justify-center text-zinc-400">
                <Loader2 className="w-5 h-5 animate-spin text-emerald-400" />
              </div>
            ) : messages.length === 0 ? (
              <div className="py-8 text-center space-y-4 max-w-lg mx-auto">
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
                return (
                  <div
                    key={msg.id}
                    className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[90%] sm:max-w-[82%] rounded-2xl px-4 py-3 space-y-2 ${
                        isUser
                          ? 'bg-emerald-500/20 border border-emerald-500/35 text-zinc-50 rounded-br-sm'
                          : 'bg-zinc-900/95 border border-zinc-800 text-zinc-100 rounded-bl-sm'
                      }`}
                    >
                      {isUser ? (
                        <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                      ) : (
                        <MarkdownText text={msg.content} />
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

                          {/* Footer: Model + LoRA Feedback 👍 / 👎 */}
                          <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-zinc-800/70">
                            <span className="text-[10px] text-zinc-500">
                              {msg.model_used || 'AI Koç'}
                            </span>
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

          {/* Quick Chips Strip (when messages exist) */}
          {messages.length > 0 && (
            <div className="px-3.5 py-2 border-t border-zinc-800/60 flex items-center gap-1.5 overflow-x-auto no-scrollbar">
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
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-3 border-t border-zinc-800 bg-zinc-950/70 space-y-2"
          >
            <div className="flex items-center justify-between gap-2 px-1">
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
                <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 font-bold">
                  Bağlam: {contextMode}
                </span>
              )}
            </div>

            <div className="flex items-end gap-2">
              <textarea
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
                className="flex-1 resize-none rounded-xl bg-zinc-900 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-emerald-500 max-h-28"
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
              <button onClick={() => setMemoryOpen(false)} className="text-zinc-400 hover:text-zinc-100">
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
                  Sohbet ettikçe AI Koç alışkanlıklarını buraya kaydeder. İstersen elle de ekleyebilirsin.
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
          <div className="relative w-72 max-w-[85vw] bg-[#121216] border-r border-zinc-800 p-4 safe-top flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-zinc-100">Sohbet Oturumları</h3>
              <button onClick={() => setSessionsOpen(false)} className="p-1 text-zinc-400">
                <X className="w-4 h-4" />
              </button>
            </div>
            <button
              onClick={handleNewSession}
              className="w-full py-2 rounded-xl bg-emerald-500 text-zinc-950 font-bold text-xs flex items-center justify-center gap-1"
            >
              <Plus className="w-4 h-4" /> Yeni Sohbet
            </button>
            <div className="flex-1 overflow-y-auto space-y-1.5">
              {sessions.map((s) => (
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
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Mobile Memory Sheet */}
      {memoryOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex flex-col justify-end">
          <div className="absolute inset-0 bg-black/70" onClick={() => setMemoryOpen(false)} />
          <div className="relative bg-[#121216] border-t border-violet-500/30 rounded-t-3xl p-5 safe-bottom max-h-[80vh] flex flex-col gap-3">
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
              {memories.map((m) => (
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
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
