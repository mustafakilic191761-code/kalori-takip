import React, { useCallback, useEffect, useState } from 'react';
import { Layout, type NavTab } from './components/Layout';
import { OnboardingModal } from './components/OnboardingModal';
import { CravingRescueModal } from './components/CravingRescueModal';
import { ToastContainer, type ToastItem } from './components/Toast';
import { DashboardPage } from './pages/DashboardPage';
import { NutritionPage } from './pages/NutritionPage';
import { WhatIfPage } from './pages/WhatIfPage';
import { WorkoutPage } from './pages/WorkoutPage';
import { WeightPage } from './pages/WeightPage';
import { CoachesPage } from './pages/CoachesPage';
import { CoachChatPage, type PendingChatIntent } from './pages/CoachChatPage';
import { SettingsPage } from './pages/SettingsPage';
import { api, getTodayStr } from './lib/api';
import type { HealthResponse, MealType, Profile } from './types/api';

const TAB_ROUTES: Record<NavTab, string> = {
  dashboard: '/',
  nutrition: '/beslenme',
  whatif: '/bunu-yesem',
  workout: '/antrenman',
  weight: '/kilo',
  coaches: '/koclar',
  chat: '/ai-koc',
  settings: '/ayarlar',
};

function pathToTab(pathname: string): NavTab {
  const clean = pathname.replace(/\/+$/, '') || '/';
  for (const [tab, route] of Object.entries(TAB_ROUTES) as Array<[NavTab, string]>) {
    if (route === clean) return tab;
  }
  return 'dashboard';
}

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>(() => pathToTab(window.location.pathname));
  const [selectedDate, setSelectedDate] = useState<string>(() => getTodayStr());
  const [nutritionMealHint, setNutritionMealHint] = useState<MealType>('ogle');

  const [profile, setProfile] = useState<Profile | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [onboardingDismissed, setOnboardingDismissed] = useState(false);
  const [cravingModalOpen, setCravingModalOpen] = useState(false);
  const [pendingChatIntent, setPendingChatIntent] = useState<PendingChatIntent | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((type: 'success' | 'error' | 'info', message: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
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

  useEffect(() => {
    refreshHealth();
    api
      .getProfile()
      .then(setProfile)
      .catch(() => {});
  }, [refreshHealth]);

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

  const showOnboarding = Boolean(profile && !profile.onboarding_completed && !onboardingDismissed);

  return (
    <>
      <Layout
        activeTab={activeTab}
        onSelectTab={navigate}
        profile={profile}
        health={health}
        onOpenCravingRescue={() => setCravingModalOpen(true)}
      >
        {activeTab === 'dashboard' && (
          <DashboardPage
            selectedDate={selectedDate}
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
            onContinueInChat={(prompt, workoutId) =>
              handleOpenChatWithPrompt(prompt, 'workout', workoutId)
            }
            onToast={pushToast}
          />
        )}

        {activeTab === 'weight' && (
          <WeightPage
            profile={profile}
            onAskCoach={(prompt) => handleOpenChatWithPrompt(prompt, 'general')}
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
            pendingIntent={pendingChatIntent}
            onClearPendingIntent={() => setPendingChatIntent(null)}
            onToast={pushToast}
          />
        )}

        {activeTab === 'settings' && (
          <SettingsPage
            profile={profile}
            health={health}
            onProfileUpdated={setProfile}
            onHealthRefresh={refreshHealth}
            onToast={pushToast}
          />
        )}
      </Layout>

      {showOnboarding && profile && (
        <OnboardingModal
          profile={profile}
          onComplete={(updated) => {
            setProfile(updated);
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

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </>
  );
}

export default App;
