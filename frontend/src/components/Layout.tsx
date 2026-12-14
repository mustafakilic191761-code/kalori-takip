import React, { useState } from 'react';
import {
  Activity,
  Bot,
  ChevronRight,
  Crown,
  Dumbbell,
  Flame,
  LayoutGrid,
  LogOut,
  Moon,
  Pill,
  Scale,
  Settings,
  Sparkles,
  Sun,
  User as UserIcon,
  Users,
  Utensils,
  X,
  Zap,
} from 'lucide-react';
import type { AuthUser, HealthResponse, Profile } from '../types/api';
import type { ThemeMode } from '../lib/theme';
import { useModalBehavior } from '../lib/useModal';

export type NavTab =
  | 'dashboard'
  | 'nutrition'
  | 'whatif'
  | 'workout'
  | 'weight'
  | 'supplements'
  | 'coaches'
  | 'chat'
  | 'settings';

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  user: AuthUser;
  onLogout: () => void;
  profile: Profile | null;
  health: HealthResponse | null;
  onOpenCravingRescue: () => void;
  children: React.ReactNode;
}

interface NavItem {
  id: NavTab;
  label: string;
  shortLabel: string;
  icon: React.FC<{ className?: string }>;
  accent?: string;
}

const ALL_NAV_ITEMS: NavItem[] = [
  { id: 'dashboard', label: 'Bugün', shortLabel: 'Bugün', icon: Flame },
  { id: 'nutrition', label: 'Beslenme & Plan', shortLabel: 'Beslenme', icon: Utensils },
  { id: 'whatif', label: 'Bunu Yesem?', shortLabel: 'Ne Olur?', icon: Sparkles, accent: 'text-amber-400' },
  { id: 'workout', label: 'Antrenman', shortLabel: 'İdman', icon: Dumbbell },
  { id: 'weight', label: 'Kilo & Trend', shortLabel: 'Kilo', icon: Scale },
  { id: 'supplements', label: 'Takviye & Vitamin', shortLabel: 'Takviye', icon: Pill, accent: 'text-cyan-400' },
  { id: 'coaches', label: 'Türk Koçlar', shortLabel: 'Koçlar', icon: Users },
  { id: 'chat', label: 'AI Koç Sohbet', shortLabel: 'AI Koç', icon: Bot, accent: 'text-emerald-400' },
  { id: 'settings', label: 'Ayarlar & Yedek', shortLabel: 'Ayarlar', icon: Settings },
];

const MOBILE_PRIMARY_TABS: NavTab[] = ['dashboard', 'nutrition', 'whatif', 'workout', 'chat'];
const MOBILE_MORE_TABS: NavTab[] = ['weight', 'supplements', 'coaches', 'settings'];

function getHealthAiSummary(health: HealthResponse | null): {
  aiReady: boolean;
  providerLabel: string;
  modelLabel: string;
  subLabel: string;
} {
  if (!health) {
    return {
      aiReady: false,
      providerLabel: 'Sunucu',
      modelLabel: 'Bağlanıyor...',
      subLabel: 'Bağlantı kontrol ediliyor',
    };
  }
  const provider = health.ai_provider || 'ollama';
  const aiReady =
    typeof health.ai_ready === 'boolean'
      ? health.ai_ready
      : provider === 'ollama'
      ? Boolean(health.ollama_connected)
      : false;
  const activeModel =
    health.active_model || (provider === 'ollama' ? health.ollama_model || 'gemma3:4b' : 'model yok');

  const providerLabel =
    provider === 'ollama'
      ? 'Ollama'
      : provider === 'gemini'
      ? 'Gemini'
      : provider === 'openai_compat'
      ? 'API'
      : provider.toUpperCase();

  return {
    aiReady,
    providerLabel,
    modelLabel: `${providerLabel} • ${activeModel}`,
    subLabel: aiReady
      ? provider === 'ollama'
        ? 'Yerel GPU AI Hazır'
        : 'Bulut AI Hazır'
      : 'Çevrimdışı RAG Modu',
  };
}

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  theme,
  onToggleTheme,
  user,
  onLogout,
  profile,
  health,
  onOpenCravingRescue,
  children,
}) => {
  const [moreOpen, setMoreOpen] = useState(false);
  useModalBehavior(moreOpen, () => setMoreOpen(false));

  const aiSummary = getHealthAiSummary(health);
  const activeItem = ALL_NAV_ITEMS.find((n) => n.id === activeTab) || ALL_NAV_ITEMS[0];
  const isMoreActive = MOBILE_MORE_TABS.includes(activeTab);
  const isChatTab = activeTab === 'chat';

  const hasQuotaLimit = !user.is_admin && typeof user.daily_ai_limit === 'number' && user.daily_ai_limit > 0;
  const aiUsed = user.daily_ai_used ?? 0;
  const aiLimit = user.daily_ai_limit ?? 40;
  const quotaPct = hasQuotaLimit ? Math.min(100, Math.round((aiUsed / aiLimit) * 100)) : 0;

  const handleSelect = (tab: NavTab) => {
    onSelectTab(tab);
    setMoreOpen(false);
  };

  return (
    <div
      className={`min-h-[100svh] bg-[#09090b] text-zinc-100 flex overflow-x-clip w-full max-w-full ${
        isChatTab ? 'h-[100svh] overflow-hidden' : ''
      }`}
    >
      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 border-r border-zinc-800/80 bg-[#0c0c0f]/95 backdrop-blur-xl z-30">
        {/* Brand */}
        <div className="px-5 pt-5 pb-4 border-b border-zinc-800/60">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500/20 via-cyan-500/15 to-amber-500/15 border border-emerald-500/30 flex items-center justify-center shadow-lg shadow-emerald-950/40">
              <Zap className="w-5 h-5 text-emerald-400 fill-emerald-400/20" />
            </div>
            <div className="min-w-0">
              <h1 className="font-bold text-base tracking-tight text-zinc-50 leading-none">
                Kalori Takip
              </h1>
              <p className="text-[11px] text-zinc-400 mt-1 truncate">
                {profile?.target_calories
                  ? `${Math.round(profile.target_calories)} kcal hedef`
                  : 'Kişisel Fitness OS'}
              </p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-3.5 space-y-1 overflow-y-auto">
          {ALL_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleSelect(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm shadow-emerald-950/30'
                    : 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800/60 border border-transparent'
                }`}
              >
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    isActive ? 'text-emerald-400' : item.accent || 'text-zinc-400'
                  }`}
                />
                <span className="flex-1 text-left">{item.label}</span>
                {item.id === 'whatif' && (
                  <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/25">
                    HERO
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Bottom Area: Theme Toggle + Craving Rescue + AI Engine + User Card & Logout */}
        <div className="p-3 border-t border-zinc-800/60 space-y-2">
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={theme === 'light' ? 'Yumuşak Gece temasına geç' : 'Ferah Açık temaya geç'}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-zinc-900/80 hover:bg-zinc-800/60 border border-zinc-800/80 text-xs font-semibold text-zinc-200 transition-all duration-200 active:scale-[0.98]"
          >
            <span className="flex items-center gap-2">
              {theme === 'light' ? (
                <Moon className="w-3.5 h-3.5 text-cyan-400" />
              ) : (
                <Sun className="w-3.5 h-3.5 text-amber-400" />
              )}
              <span>{theme === 'light' ? 'Yumuşak Gece' : 'Ferah Açık'}</span>
            </span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 font-bold">
              {theme === 'light' ? 'Açık' : 'Gece'}
            </span>
          </button>

          <button
            onClick={onOpenCravingRescue}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-gradient-to-r from-amber-500/15 to-rose-500/10 hover:from-amber-500/25 hover:to-rose-500/20 border border-amber-500/25 text-amber-200 text-xs font-semibold transition-all duration-200 active:scale-[0.98]"
          >
            <span className="flex items-center gap-2">
              <Zap className="w-3.5 h-3.5 text-amber-400" />
              Acil Açlık Kriz Modu
            </span>
            <ChevronRight className="w-3.5 h-3.5 opacity-70" />
          </button>

          <button
            onClick={() => handleSelect('settings')}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl bg-zinc-900/80 border border-zinc-800/80 hover:border-zinc-700 transition-colors"
          >
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                aiSummary.aiReady
                  ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]'
                  : 'bg-amber-400'
              }`}
            />
            <div className="text-left min-w-0 flex-1">
              <p className="text-[11px] font-semibold text-zinc-200 truncate">
                {aiSummary.modelLabel}
              </p>
              <p className="text-[10px] text-zinc-500 truncate">{aiSummary.subLabel}</p>
            </div>
            <Activity className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
          </button>

          {/* Active User Card + Role / AI Quota + Logout */}
          <div className="rounded-xl bg-zinc-900/90 border border-zinc-800/90 p-2.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <div
                  className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 border ${
                    user.is_admin
                      ? 'bg-amber-500/15 border-amber-500/35 text-amber-300'
                      : 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                  }`}
                >
                  {user.is_admin ? <Crown className="w-3.5 h-3.5" /> : <UserIcon className="w-3.5 h-3.5" />}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <p className="text-xs font-bold text-zinc-100 truncate">{user.display_name}</p>
                    {user.is_admin && (
                      <span className="px-1.5 py-0.2 rounded bg-amber-500/20 border border-amber-400/40 text-[9px] font-extrabold text-amber-300 uppercase shrink-0">
                        Admin
                      </span>
                    )}
                  </div>
                  <p className="text-[10px] text-zinc-500 truncate">@{user.username}</p>
                </div>
              </div>

              <button
                onClick={onLogout}
                className="p-1.5 rounded-lg text-zinc-400 hover:text-rose-300 hover:bg-rose-500/10 transition-colors shrink-0"
                title="Çıkış Yap"
                aria-label="Çıkış Yap"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>

            {hasQuotaLimit && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[10px] tabular-nums">
                  <span className="text-zinc-400">Günlük AI Kotası</span>
                  <span
                    className={`font-bold ${
                      quotaPct >= 100
                        ? 'text-rose-400'
                        : quotaPct >= 80
                        ? 'text-amber-300'
                        : 'text-emerald-300'
                    }`}
                  >
                    {aiUsed}/{aiLimit} AI
                  </span>
                </div>
                <div className="h-1 rounded-full bg-zinc-800 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      quotaPct >= 100
                        ? 'bg-rose-500'
                        : quotaPct >= 80
                        ? 'bg-amber-400'
                        : 'bg-emerald-400'
                    }`}
                    style={{ width: `${quotaPct}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div
        className={`flex-1 lg:pl-64 flex flex-col min-w-0 max-w-full overflow-x-clip ${
          isChatTab ? 'h-[100svh] overflow-hidden' : ''
        }`}
      >
        {/* Mobile Top Bar (Fixed, rock-solid on iOS Safari) */}
        <header className="lg:hidden fixed top-0 inset-x-0 z-30 bg-[#09090b]/95 backdrop-blur-md border-b border-zinc-800/70 safe-top-bar">
          <div className="px-4 h-13 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center shrink-0">
                <Zap className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="min-w-0">
                <h1 className="text-sm font-bold text-zinc-50 truncate leading-tight flex items-center gap-1.5">
                  <span className="truncate">{activeItem.label}</span>
                  {user.is_admin && (
                    <span className="px-1.5 py-0.2 rounded bg-amber-500/20 border border-amber-400/40 text-[9px] font-extrabold text-amber-300 uppercase shrink-0">
                      Admin
                    </span>
                  )}
                </h1>
                <p className="text-[10px] text-zinc-400 flex items-center gap-1.5 truncate">
                  <span
                    className={`inline-block w-1.5 h-1.5 rounded-full shrink-0 ${
                      aiSummary.aiReady ? 'bg-emerald-400' : 'bg-amber-400'
                    }`}
                  />
                  <span className="truncate">
                    {isChatTab
                      ? aiSummary.modelLabel
                      : `${user.display_name}${
                          hasQuotaLimit
                            ? ` • ${aiUsed}/${aiLimit} AI`
                            : profile?.target_calories
                            ? ` • ${Math.round(profile.target_calories)} kcal`
                            : ''
                        }`}
                  </span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={onToggleTheme}
                aria-label={theme === 'light' ? 'Yumuşak Gece temasına geç' : 'Ferah Açık temaya geç'}
                title={theme === 'light' ? 'Yumuşak Gece' : 'Ferah Açık'}
                className="p-2 rounded-lg bg-zinc-900/90 border border-zinc-800 text-zinc-300 hover:text-zinc-100 transition-opacity active:opacity-75"
              >
                {theme === 'light' ? (
                  <Moon className="w-3.5 h-3.5 text-cyan-400" />
                ) : (
                  <Sun className="w-3.5 h-3.5 text-amber-400" />
                )}
              </button>
              <button
                onClick={onOpenCravingRescue}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] font-semibold transition-opacity active:opacity-75"
                title="Acil Açlık Kriz Modu"
              >
                <Zap className="w-3.5 h-3.5" />
                <span>Kriz</span>
              </button>
              <button
                onClick={() => setMoreOpen(true)}
                className={`p-2 rounded-lg border transition-opacity active:opacity-75 ${
                  isMoreActive
                    ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                    : 'bg-zinc-900/90 border-zinc-800 text-zinc-300'
                }`}
                aria-label="Daha Fazla"
              >
                <LayoutGrid className="w-4 h-4" />
              </button>
            </div>
          </div>
        </header>

        {/* Page Container */}
        <main
          className={
            isChatTab
              ? 'flex-1 min-h-0 w-full max-w-6xl mx-auto px-2.5 sm:px-6 lg:px-8 pt-[calc(3.5rem+env(safe-area-inset-top,0px))] lg:pt-4 pb-[calc(4.4rem+env(safe-area-inset-bottom,0px))] lg:pb-4 flex flex-col overflow-hidden'
              : 'flex-1 w-full max-w-6xl mx-auto px-3.5 sm:px-6 lg:px-8 pt-[calc(4rem+env(safe-area-inset-top,0px))] lg:pt-6 pb-4 safe-pb-nav lg:pb-10 overflow-x-clip'
          }
        >
          {children}
        </main>
      </div>

      {/* Mobile Bottom Tab Bar (5 Main Tabs + "Daha" Drawer Trigger) */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-[#09090b]/95 backdrop-blur-md border-t border-zinc-800/80 safe-bottom">
        <div className="grid grid-cols-6 max-w-lg mx-auto px-1 pt-1.5">
          {MOBILE_PRIMARY_TABS.map((tabId) => {
            const item = ALL_NAV_ITEMS.find((i) => i.id === tabId)!;
            const Icon = item.icon;
            const active = activeTab === tabId;
            return (
              <button
                key={tabId}
                onClick={() => handleSelect(tabId)}
                className={`flex flex-col items-center justify-center py-1.5 px-0.5 rounded-xl transition-opacity active:opacity-75 ${
                  active ? 'text-emerald-400' : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                <div
                  className={`p-1 rounded-lg transition-colors ${
                    active ? 'bg-emerald-500/15' : ''
                  }`}
                >
                  <Icon className="w-[19px] h-[19px]" />
                </div>
                <span className="text-[10px] font-medium mt-0.5 leading-none truncate max-w-full">
                  {item.shortLabel}
                </span>
              </button>
            );
          })}

          <button
            onClick={() => setMoreOpen((v) => !v)}
            className={`flex flex-col items-center justify-center py-1.5 px-0.5 rounded-xl transition-opacity active:opacity-75 ${
              isMoreActive || moreOpen ? 'text-emerald-400' : 'text-zinc-400 hover:text-zinc-200'
            }`}
          >
            <div
              className={`p-1 rounded-lg transition-colors ${
                isMoreActive || moreOpen ? 'bg-emerald-500/15' : ''
              }`}
            >
              <LayoutGrid className="w-[19px] h-[19px]" />
            </div>
            <span className="text-[10px] font-medium mt-0.5 leading-none">Daha</span>
          </button>
        </div>
      </nav>

      {/* Mobile "Daha Fazla" Bottom Sheet Drawer */}
      {moreOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex flex-col justify-end">
          <div
            className="absolute inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMoreOpen(false)}
          />
          <div className="relative bg-[#121216] border-t border-zinc-800 rounded-t-3xl p-5 safe-bottom max-h-[85dvh] overflow-y-auto shadow-2xl space-y-3">
            <div className="w-10 h-1 rounded-full bg-zinc-700 mx-auto mb-1" />
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5 min-w-0">
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 border ${
                    user.is_admin
                      ? 'bg-amber-500/15 border-amber-500/35 text-amber-300'
                      : 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                  }`}
                >
                  {user.is_admin ? <Crown className="w-4 h-4" /> : <UserIcon className="w-4 h-4" />}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <h2 className="text-sm font-bold text-zinc-100 truncate">{user.display_name}</h2>
                    {user.is_admin && (
                      <span className="px-1.5 py-0.5 rounded bg-amber-500/20 border border-amber-400/40 text-[9px] font-extrabold text-amber-300 uppercase">
                        Admin
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-zinc-400 truncate">
                    @{user.username}
                    {hasQuotaLimit ? ` • ${aiUsed}/${aiLimit} günlük AI` : ''}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setMoreOpen(false)}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-300"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              {MOBILE_MORE_TABS.map((tabId) => {
                const item = ALL_NAV_ITEMS.find((i) => i.id === tabId)!;
                const Icon = item.icon;
                const active = activeTab === tabId;
                return (
                  <button
                    key={tabId}
                    onClick={() => handleSelect(tabId)}
                    className={`flex items-center gap-3 p-3.5 rounded-2xl border text-left transition-all active:scale-[0.98] ${
                      active
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                        : 'bg-zinc-900/90 border-zinc-800 text-zinc-200 hover:border-zinc-700'
                    }`}
                  >
                    <Icon className="w-5 h-5 shrink-0 text-emerald-400" />
                    <span className="text-sm font-semibold">{item.label}</span>
                  </button>
                );
              })}

              <button
                onClick={() => {
                  setMoreOpen(false);
                  onOpenCravingRescue();
                }}
                className="flex items-center gap-3 p-3.5 rounded-2xl border border-amber-500/35 bg-amber-500/10 text-amber-200 text-left active:scale-[0.98]"
              >
                <Zap className="w-5 h-5 shrink-0 text-amber-400" />
                <span className="text-sm font-semibold">Acil Kriz Modu</span>
              </button>
            </div>

            {health && (
              <div className="p-3 rounded-xl bg-zinc-900/80 border border-zinc-800/80 flex items-center justify-between gap-2 text-xs text-zinc-400">
                <span className="flex items-center gap-2 min-w-0 truncate">
                  <span
                    className={`w-2 h-2 rounded-full shrink-0 ${
                      aiSummary.aiReady ? 'bg-emerald-400' : 'bg-amber-400'
                    }`}
                  />
                  <span className="truncate">{aiSummary.modelLabel}</span>
                </span>
                <span className="text-emerald-400 font-medium shrink-0">
                  {health.db_ok ? 'DB Aktif' : 'DB Hatası'}
                </span>
              </div>
            )}

            <button
              onClick={() => {
                setMoreOpen(false);
                onLogout();
              }}
              className="w-full py-2.5 rounded-xl bg-rose-500/12 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 text-xs font-bold flex items-center justify-center gap-2"
            >
              <LogOut className="w-4 h-4" />
              Çıkış Yap
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
