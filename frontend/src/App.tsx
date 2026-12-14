import { useCallback, useEffect, useRef, useState } from 'react';
import { Dumbbell, Loader2, RotateCcw, WifiOff, Zap } from 'lucide-react';
import { Layout, type NavTab } from './components/Layout';
import { OnboardingModal } from './components/OnboardingModal';
import { CravingRescueModal } from './components/CravingRescueModal';
import { ToastContainer, type ToastItem } from './components/Toast';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { NutritionPage } from './pages/NutritionPage';
import { WhatIfPage } from './pages/WhatIfPage';
import { WorkoutPage, hasSavedWorkoutDraft } from './pages/WorkoutPage';
import { WeightPage } from './pages/WeightPage';
import { SupplementsPage } from './pages/SupplementsPage';
import { CoachesPage } from './pages/CoachesPage';
import { CoachChatPage, type PendingChatIntent } from './pages/CoachChatPage';
import { SettingsPage } from './pages/SettingsPage';
import {
  ApiError,
  api,
  clearAuthToken,
  getAuthToken,
  getTodayStr,
  setAuthToken,
  setUnauthorizedListener,
} from './lib/api';
import { applyTheme, getStoredTheme, type ThemeMode } from './lib/theme';
import type { AuthStatusResponse, AuthUser, HealthResponse, MealType, Profile } from './types/api';

const TAB_ROUTES: Record<NavTab, string> = {
  dashboard: '/',
  nutrition: '/beslenme',
  whatif: '/bunu-yesem',
  workout: '/antrenman',
  weight: '/kilo',
  supplements: '/takviye',
  coaches: '/koclar',
  chat: '/ai-koc',
  settings: '/ayarlar',
};

const ROUTE_ALIASES: Record<string, NavTab> = {
  '/': 'dashboard',
  '/dashboard': 'dashboard',
  '/beslenme': 'nutrition',
  '/nutrition': 'nutrition',
  '/bunu-yesem': 'whatif',
  '/whatif': 'whatif',
  '/what-if': 'whatif',
  '/antrenman': 'workout',
  '/workout': 'workout',
  '/workouts': 'workout',
  '/kilo': 'weight',
  '/weight': 'weight',
  '/takviye': 'supplements',
  '/takviyeler': 'supplements',
  '/supplements': 'supplements',
  '/koclar': 'coaches',
  '/coaches': 'coaches',
  '/ai-koc': 'chat',
  '/chat': 'chat',
  '/coach': 'chat',
  '/ayarlar': 'settings',
  '/settings': 'settings',
};

function pathToTab(pathname: string): NavTab {
  const clean = (pathname.replace(/\/+$/, '') || '/').toLowerCase();
  return ROUTE_ALIASES[clean] || 'dashboard';
}

export function App() {
  const [theme, setTheme] = useState<ThemeMode>(() => getStoredTheme());
  const [authReady, setAuthReady] = useState(false);
  const [bootstrapMsg, setBootstrapMsg] = useState('Kalori Takip hazırlanıyor...');
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);
  const [authStatus, setAuthStatus] = useState<AuthStatusResponse>({
    multi_user: true,
    user_count: 0,
    needs_admin_setup: false,
    invite_required: true,
  });
  const [user, setUser] = useState<AuthUser | null>(null);

  const [activeTab, setActiveTab] = useState<NavTab>(() => pathToTab(window.location.pathname));
  const [selectedDate, setSelectedDate] = useState<string>(() => getTodayStr());
  const [nutritionMealHint, setNutritionMealHint] = useState<MealType>('ogle');

  const [profile, setProfile] = useState<Profile | null>(null);
  const [profileVersion, setProfileVersion] = useState(0);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [onboardingDismissed, setOnboardingDismissed] = useState(false);
  const [cravingModalOpen, setCravingModalOpen] = useState(false);
  const [pendingChatIntent, setPendingChatIntent] = useState<PendingChatIntent | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [hasWorkoutDraft, setHasWorkoutDraft] = useState<boolean>(() => hasSavedWorkoutDraft());
  const bootstrappingRef = useRef(true);

  useEffect(() => {
    const syncDraft = () => setHasWorkoutDraft(hasSavedWorkoutDraft());
    syncDraft();
    window.addEventListener('kalori-workout-draft-change', syncDraft);
    window.addEventListener('storage', syncDraft);
    return () => {
      window.removeEventListener('kalori-workout-draft-change', syncDraft);
      window.removeEventListener('storage', syncDraft);
    };
  }, [activeTab]);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'light' ? 'dark' : 'light'));
  }, []);

  const pushToast = useCallback((type: 'success' | 'error' | 'info', message: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const navigate = useCallback((tab: NavTab) => {
    setActiveTab(tab);
    const targetPath = TAB_ROUTES[tab] || '/';
    if (window.location.pathname !== targetPath) {
      window.history.pushState({ tab }, '', targetPath);
    }
    window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
  }, []);

  useEffect(() => {
    const onPop = () => setActiveTab(pathToTab(window.location.pathname));
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const refreshHealth = useCallback(() => {
    api
      .getHealth()
      .then(setHealth)
      .catch(() => {});
  }, []);

  const handleProfileSet = useCallback((updated: Profile) => {
    setProfile(updated);
    setProfileVersion((v) => v + 1);
  }, []);

  const refreshProfile = useCallback(() => {
    if (!getAuthToken()) return;
    api
      .getProfile()
      .then((p) => {
        setProfile(p);
        setProfileVersion((v) => v + 1);
      })
      .catch(() => {});
  }, []);

  const refreshUser = useCallback(() => {
    if (!getAuthToken()) return;
    api
      .getMe()
      .then(setUser)
      .catch(() => {});
  }, []);

  const resetSessionState = useCallback(
    (showExpiredToast = false, skipStatusFetch = false) => {
      clearAuthToken();
      setUser(null);
      setProfile(null);
      setActiveTab('dashboard');
      setSelectedDate(getTodayStr());
      setNutritionMealHint('ogle');
      setOnboardingDismissed(false);
      setCravingModalOpen(false);
      setPendingChatIntent(null);
      try {
        const sp = new URLSearchParams(window.location.search);
        const preserved = new URLSearchParams();
        if (sp.has('davet')) preserved.set('davet', sp.get('davet') || '');
        if (sp.has('invite')) preserved.set('invite', sp.get('invite') || '');
        const qs = preserved.toString();
        window.history.replaceState({}, '', qs ? `/?${qs}` : '/');
      } catch {
        // ignore
      }
      if (!skipStatusFetch) {
        api
          .getAuthStatus()
          .then(setAuthStatus)
          .catch(() => {});
      }
      if (showExpiredToast) {
        pushToast('info', 'Oturumun sona erdi, lütfen tekrar giriş yap.');
      }
    },
    [pushToast]
  );

  // Register global 401 listener once (skip during initial bootstrap to prevent duplicate /api/auth/status!)
  useEffect(() => {
    setUnauthorizedListener(() => {
      if (bootstrappingRef.current) return;
      resetSessionState(true);
    });
    return () => setUnauthorizedListener(null);
  }, [resetSessionState]);

  // Initial bootstrap with cold-start wakeup resilience (Render free tier 502/503/504/network):
  // NEVER clears token unless backend explicitly returns HTTP 401!
  const runBootstrap = useCallback(async (isActiveRef?: { current: boolean }) => {
    const alive = () => !isActiveRef || isActiveRef.current;
    bootstrappingRef.current = true;
    if (alive()) {
      setAuthReady(false);
      setBootstrapError(null);
      setBootstrapMsg('Kalori Takip hazırlanıyor...');
    }

    const MAX_RETRIES = 10;
    const RETRY_DELAY_MS = 3500;
    const isTransientErr = (err: unknown) => {
      if (err instanceof ApiError) {
        return err.status >= 500 || err.status === 408 || err.status === 429;
      }
      return true; // TypeError / Failed to fetch / network wakeup
    };

    const readMagicTokenFromUrl = (): string => {
      try {
        const sp = new URLSearchParams(window.location.search);
        return (sp.get('giris') || sp.get('magic') || '').trim();
      } catch {
        return '';
      }
    };

    const cleanMagicTokenFromUrl = (): void => {
      try {
        const url = new URL(window.location.href);
        if (url.searchParams.has('giris') || url.searchParams.has('magic')) {
          url.searchParams.delete('giris');
          url.searchParams.delete('magic');
          const clean = `${url.pathname}${url.search}${url.hash}`;
          window.history.replaceState({}, '', clean || '/');
        }
      } catch {
        // ignore
      }
    };

    try {
      for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
        if (!alive()) return;
        if (attempt > 0) {
          setBootstrapMsg(`Sunucu uyanıyor, bağlanılıyor... (${attempt}/${MAX_RETRIES})`);
          await new Promise((r) => setTimeout(r, RETRY_DELAY_MS));
          if (!alive()) return;
        }

        try {
          const [statusRes, healthRes] = await Promise.all([
            api.getAuthStatus(),
            api.getHealth().catch(() => null),
          ]);
          if (!alive()) return;
          setAuthStatus(statusRes);
          if (healthRes) setHealth(healthRes);

          // 1) Tek tıkla şifresiz giriş linki (?giris=<token> veya ?magic=<token>)
          const magicToken = readMagicTokenFromUrl();
          if (magicToken && !statusRes.needs_admin_setup) {
            setBootstrapMsg('Tek tıkla giriş yapılıyor...');
            try {
              const magicRes = await api.magicLogin(magicToken);
              if (!alive()) return;
              setAuthToken(magicRes.token);
              cleanMagicTokenFromUrl();
              setOnboardingDismissed(false);
              setUser(magicRes.user);
              setBootstrapError(null);
              setAuthReady(true);
              pushToast('success', `Hoş geldin, ${magicRes.user.display_name}!`);
              return;
            } catch (magicErr) {
              if (isTransientErr(magicErr) && attempt < MAX_RETRIES) {
                continue;
              }
              cleanMagicTokenFromUrl();
              if (alive()) {
                const msg =
                  magicErr instanceof Error && magicErr.message
                    ? magicErr.message
                    : 'Giriş linki geçersiz veya süresi dolmuş. Lütfen yeni link iste.';
                pushToast('error', msg);
              }
              // Fall through to normal token check / AuthPage
            }
          }

          const token = getAuthToken();
          if (token && !statusRes.needs_admin_setup) {
            try {
              const me = await api.getMe();
              if (!alive()) return;
              setUser(me);
            } catch (meErr) {
              if (meErr instanceof ApiError && meErr.status === 401) {
                // Only clear token on genuine 401 Unauthorized!
                clearAuthToken();
                if (alive()) setUser(null);
              } else if (isTransientErr(meErr) && attempt < MAX_RETRIES) {
                continue;
              } else {
                // Keep token intact; show retry screen instead of logging user out!
                if (alive()) {
                  setBootstrapError(
                    'Sunucuya ulaşılamadı (uyanıyor olabilir). Oturumun korundu, tekrar dene.'
                  );
                }
                return;
              }
            }
          }

          if (alive()) {
            setBootstrapError(null);
            setAuthReady(true);
          }
          return;
        } catch (err) {
          if (isTransientErr(err) && attempt < MAX_RETRIES) {
            continue;
          }
          if (alive()) {
            setBootstrapError(
              'Sunucu ile bağlantı kurulamadı (uyanıyor olabilir). Oturumun korundu, lütfen tekrar dene.'
            );
          }
          return;
        }
      }
    } finally {
      bootstrappingRef.current = false;
    }
  }, [pushToast]);

  useEffect(() => {
    const activeRef = { current: true };
    runBootstrap(activeRef);
    return () => {
      activeRef.current = false;
    };
  }, [runBootstrap]);

  // Load user's isolated profile ONLY after authenticated
  useEffect(() => {
    if (!user) {
      setProfile(null);
      return;
    }
    refreshProfile();
    refreshHealth();
  }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAuthenticated = useCallback(
    (loggedInUser: AuthUser) => {
      setOnboardingDismissed(false);
      setUser(loggedInUser);
      setAuthStatus((prev) => ({ ...prev, needs_admin_setup: false }));
      pushToast('success', `Hoş geldin, ${loggedInUser.display_name}!`);
    },
    [pushToast]
  );

  const handleLogout = useCallback(() => {
    resetSessionState(false);
    pushToast('info', 'Çıkış yapıldı.');
  }, [resetSessionState, pushToast]);

  const handleOpenChatWithPrompt = useCallback(
    (
      prompt: string,
      contextMode: 'general' | 'whatif' | 'workout' | 'craving' = 'general',
      workoutId?: number
    ) => {
      setPendingChatIntent({ prompt, contextMode, workoutId: workoutId ?? null });
      navigate('chat');
    },
    [navigate]
  );

  if (!authReady) {
    return (
      <div className="min-h-[100dvh] bg-[#09090b] text-zinc-100 flex flex-col items-center justify-center gap-4 p-6">
        <div
          className={`w-12 h-12 rounded-2xl border flex items-center justify-center ${
            bootstrapError
              ? 'bg-amber-500/15 border-amber-500/35'
              : 'bg-emerald-500/15 border-emerald-500/30'
          }`}
        >
          {bootstrapError ? (
            <WifiOff className="w-6 h-6 text-amber-400" />
          ) : (
            <Zap className="w-6 h-6 text-emerald-400" />
          )}
        </div>

        {bootstrapError ? (
          <div className="max-w-xs text-center space-y-3">
            <p className="text-sm font-bold text-zinc-100">Bağlantı Kurulamadı</p>
            <p className="text-xs text-zinc-400 leading-relaxed">{bootstrapError}</p>
            <button
              type="button"
              onClick={() => runBootstrap()}
              className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-bold text-xs inline-flex items-center gap-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Tekrar Dene
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
            <span>{bootstrapMsg}</span>
          </div>
        )}
      </div>
    );
  }

  if (!user) {
    return (
      <>
        <AuthPage authStatus={authStatus} onAuthenticated={handleAuthenticated} />
        <ToastContainer toasts={toasts} onDismiss={dismissToast} />
      </>
    );
  }

  const showOnboarding = Boolean(profile && !profile.onboarding_completed && !onboardingDismissed);

  return (
    <>
      <Layout
        activeTab={activeTab}
        onSelectTab={navigate}
        theme={theme}
        onToggleTheme={toggleTheme}
        user={user}
        onLogout={handleLogout}
        profile={profile}
        health={health}
        onOpenCravingRescue={() => setCravingModalOpen(true)}
      >
        {activeTab === 'dashboard' && (
          <DashboardPage
            selectedDate={selectedDate}
            profileVersion={profileVersion}
            onDateChange={setSelectedDate}
            onOpenCravingRescue={() => setCravingModalOpen(true)}
            onGoToNutrition={(meal) => {
              if (meal) setNutritionMealHint(meal);
              navigate('nutrition');
            }}
            onGoToWhatIf={() => navigate('whatif')}
            onToast={pushToast}
          />
        )}

        {activeTab === 'nutrition' && (
          <NutritionPage
            selectedDate={selectedDate}
            profileVersion={profileVersion}
            initialMealType={nutritionMealHint}
            onToast={pushToast}
          />
        )}

        {activeTab === 'whatif' && (
          <WhatIfPage
            selectedDate={selectedDate}
            onApplied={() => navigate('dashboard')}
            onContinueInChat={(prompt) => handleOpenChatWithPrompt(prompt, 'whatif')}
            onToast={pushToast}
          />
        )}

        {activeTab === 'workout' && (
          <WorkoutPage
            selectedDate={selectedDate}
            onQuotaRefresh={refreshUser}
            onContinueInChat={(prompt, workoutId) =>
              handleOpenChatWithPrompt(prompt, 'workout', workoutId)
            }
            onToast={pushToast}
          />
        )}

        {activeTab === 'weight' && (
          <WeightPage
            profile={profile}
            onProfileRefresh={refreshProfile}
            onAskCoach={(prompt) => handleOpenChatWithPrompt(prompt, 'general')}
            onToast={pushToast}
          />
        )}

        {activeTab === 'supplements' && (
          <SupplementsPage
            selectedDate={selectedDate}
            onQuotaRefresh={refreshUser}
            onToast={pushToast}
          />
        )}

        {activeTab === 'coaches' && (
          <CoachesPage
            onAskCoach={(prompt) => handleOpenChatWithPrompt(prompt, 'general')}
            onToast={pushToast}
          />
        )}

        {activeTab === 'chat' && (
          <CoachChatPage
            user={user}
            health={health}
            pendingIntent={pendingChatIntent}
            onClearPendingIntent={() => setPendingChatIntent(null)}
            onQuotaRefresh={refreshUser}
            onToast={pushToast}
          />
        )}

        {activeTab === 'settings' && (
          <SettingsPage
            user={user}
            profile={profile}
            health={health}
            onProfileUpdated={handleProfileSet}
            onHealthRefresh={refreshHealth}
            onUserRefresh={refreshUser}
            onToast={pushToast}
          />
        )}
      </Layout>

      {showOnboarding && profile && (
        <OnboardingModal
          profile={profile}
          onComplete={(updated) => {
            handleProfileSet(updated);
            pushToast('success', 'Profilin ve hedeflerin hazır! Başarılar 💪');
          }}
          onSkip={() => setOnboardingDismissed(true)}
        />
      )}

      {cravingModalOpen && (
        <CravingRescueModal
          date={selectedDate}
          onClose={() => setCravingModalOpen(false)}
          onAskCoach={(prompt) => handleOpenChatWithPrompt(prompt, 'craving')}
        />
      )}

      {hasWorkoutDraft && activeTab !== 'workout' && (
        <button
          type="button"
          onClick={() => navigate('workout')}
          className="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom,0px))] lg:bottom-6 right-4 lg:right-6 z-40 px-4 py-2.5 rounded-full bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-extrabold text-xs shadow-xl shadow-emerald-950/40 flex items-center gap-2 transition-all duration-200 active:scale-[0.97]"
        >
          <span className="w-2 h-2 rounded-full bg-zinc-950 animate-pulse" />
          <Dumbbell className="w-4 h-4" />
          <span>Aktif İdman Devam Ediyor • İdmana Dön</span>
        </button>
      )}

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </>
  );
}

export default App;
