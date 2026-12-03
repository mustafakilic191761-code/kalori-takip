import React, { useState } from 'react';
import {
  Activity,
  Bot,
  ChevronRight,
  Dumbbell,
  Flame,
  LayoutGrid,
  Scale,
  Settings,
  Sparkles,
  Users,
  Utensils,
  X,
  Zap,
} from 'lucide-react';
import type { HealthResponse, Profile } from '../types/api';

export type NavTab =
  | 'dashboard'
  | 'nutrition'
  | 'whatif'
  | 'workout'
  | 'weight'
  | 'coaches'
  | 'chat'
  | 'settings';

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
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
  badge?: string;
}

const ALL_NAV_ITEMS: NavItem[] = [
  { id: 'dashboard', label: 'Bugün', shortLabel: 'Bugün', icon: Flame },
  { id: 'nutrition', label: 'Beslenme & Plan', shortLabel: 'Beslenme', icon: Utensils },
  { id: 'whatif', label: 'Bunu Yesem?', shortLabel: 'Ne Olur?', icon: Sparkles, accent: 'text-amber-400' },
  { id: 'workout', label: 'Antrenman', shortLabel: 'İdman', icon: Dumbbell },
  { id: 'weight', label: 'Kilo & Trend', shortLabel: 'Kilo', icon: Scale },
  { id: 'coaches', label: 'Türk Koçlar', shortLabel: 'Koçlar', icon: Users },
  { id: 'chat', label: 'AI Koç Sohbet', shortLabel: 'AI Koç', icon: Bot, accent: 'text-emerald-400' },
  { id: 'settings', label: 'Ayarlar & Yedek', shortLabel: 'Ayarlar', icon: Settings },
];

const MOBILE_PRIMARY_TABS: NavTab[] = ['dashboard', 'nutrition', 'whatif', 'workout', 'chat'];
const MOBILE_MORE_TABS: NavTab[] = ['weight', 'coaches', 'settings'];

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  profile,
  health,
  onOpenCravingRescue,
  children,
}) => {
  const [moreOpen, setMoreOpen] = useState(false);

  const aiReady = health ? (health.ai_provider === 'ollama' ? health.ollama_connected : true) : false;
  const activeItem = ALL_NAV_ITEMS.find((n) => n.id === activeTab) || ALL_NAV_ITEMS[0];
  const isMoreActive = MOBILE_MORE_TABS.includes(activeTab);

  const handleSelect = (tab: NavTab) => {
    onSelectTab(tab);
    setMoreOpen(false);
  };

  return (
    <div className="min-h-screen bg-[#09090b] text-zinc-100 flex">
      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 border-r border-zinc-800/80 bg-[#0c0c0f]/95 backdrop-blur-xl z-30">
        {/* Brand */}
        <div className="px-5 pt-6 pb-5 border-b border-zinc-800/60">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500/20 via-cyan-500/15 to-amber-500/15 border border-emerald-500/30 flex items-center justify-center shadow-lg shadow-emerald-950/40">
              <Zap className="w-5 h-5 text-emerald-400 fill-emerald-400/20" />
            </div>
            <div>
              <h1 className="font-bold text-base tracking-tight text-zinc-50 leading-none">
                Kalori Takip
              </h1>
              <p className="text-[11px] text-zinc-400 mt-1">
                {profile?.name ? `${profile.name} • Cutting OS` : 'Kişisel Fitness OS'}
              </p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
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

        {/* Quick Craving Rescue + AI Engine Status */}
        <div className="p-3.5 border-t border-zinc-800/60 space-y-2.5">
          <button
            onClick={onOpenCravingRescue}
            className="w-full flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-amber-500/15 to-rose-500/10 hover:from-amber-500/25 hover:to-rose-500/20 border border-amber-500/25 text-amber-200 text-xs font-semibold transition-all"
          >
            <span className="flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-400" />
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
                aiReady
                  ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]'
                  : 'bg-amber-400'
              }`}
            />
            <div className="text-left min-w-0 flex-1">
              <p className="text-[11px] font-semibold text-zinc-200 truncate">
                {health?.ai_provider === 'ollama'
                  ? `Ollama • ${health.ollama_model || 'qwen2.5:7b'}`
                  : health?.ai_provider
                  ? `AI: ${health.ai_provider.toUpperCase()}`
                  : 'Sunucu Bağlantısı'}
              </p>
              <p className="text-[10px] text-zinc-500 truncate">
                {aiReady ? 'Yerel/API AI Hazır' : 'Çevrimdışı RAG Modu'}
              </p>
            </div>
            <Activity className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Mobile Top Bar (iPhone 17 Dynamic Island Safe-Area aware) */}
        <header className="lg:hidden sticky top-0 z-30 bg-[#09090b]/85 backdrop-blur-xl border-b border-zinc-800/70 safe-top-bar">
          <div className="px-4 h-13 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center shrink-0">
                <Zap className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="min-w-0">
                <h1 className="text-sm font-bold text-zinc-50 truncate leading-tight">
                  {activeItem.label}
                </h1>
                <p className="text-[10px] text-zinc-400 flex items-center gap-1.5 truncate">
                  <span
                    className={`inline-block w-1.5 h-1.5 rounded-full ${
                      aiReady ? 'bg-emerald-400' : 'bg-amber-400'
                    }`}
                  />
                  {profile?.name || 'Kalori Takip'}
                  {profile?.target_calories ? ` • ${Math.round(profile.target_calories)} kcal` : ''}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={onOpenCravingRescue}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] font-semibold active:scale-95 transition-transform"
                title="Acil Açlık Kriz Modu"
              >
                <Zap className="w-3.5 h-3.5" />
                <span>Kriz</span>
              </button>
              <button
                onClick={() => setMoreOpen(true)}
                className={`p-2 rounded-lg border transition-colors ${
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
        <main className="flex-1 w-full max-w-6xl mx-auto px-3.5 sm:px-6 lg:px-8 py-4 sm:py-6 safe-pb-nav lg:pb-10">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Tab Bar (5 Main Tabs + "Daha Fazla" Drawer Trigger) */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-[#0b0b0e]/92 backdrop-blur-2xl border-t border-zinc-800/80 safe-bottom">
        <div className="grid grid-cols-6 max-w-lg mx-auto px-1 pt-1.5">
          {MOBILE_PRIMARY_TABS.map((tabId) => {
            const item = ALL_NAV_ITEMS.find((i) => i.id === tabId)!;
            const Icon = item.icon;
            const active = activeTab === tabId;
            return (
              <button
                key={tabId}
                onClick={() => handleSelect(tabId)}
                className={`flex flex-col items-center justify-center py-1.5 px-0.5 rounded-xl transition-all active:scale-95 ${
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
            className={`flex flex-col items-center justify-center py-1.5 px-0.5 rounded-xl transition-all active:scale-95 ${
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
          <div className="relative bg-[#121216] border-t border-zinc-800 rounded-t-3xl p-5 safe-bottom shadow-2xl">
            <div className="w-10 h-1 rounded-full bg-zinc-700 mx-auto mb-4" />
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-bold text-zinc-100">Tüm Ekranlar & Araçlar</h2>
              <button
                onClick={() => setMoreOpen(false)}
                className="p-1.5 rounded-lg bg-zinc-800 text-zinc-300"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2.5 mb-3">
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
              <div className="mt-2 p-3 rounded-xl bg-zinc-900/80 border border-zinc-800/80 flex items-center justify-between text-xs text-zinc-400">
                <span className="flex items-center gap-2">
                  <span
                    className={`w-2 h-2 rounded-full ${aiReady ? 'bg-emerald-400' : 'bg-amber-400'}`}
                  />
                  AI: {health.ai_provider} ({health.ollama_model || 'hazır'})
                </span>
                <span className="text-emerald-400 font-medium">
                  {health.db_ok ? 'DB Aktif' : 'DB Hatası'}
                </span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
