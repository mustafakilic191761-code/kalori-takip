export type ThemeMode = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'kalori_theme';

export const THEME_COLORS: Record<ThemeMode, { bg: string; fg: string }> = {
  light: { bg: '#f5f7fb', fg: '#0f172a' },
  dark: { bg: '#131824', fg: '#f1f5f9' },
};

export function getStoredTheme(): ThemeMode {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY) === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

export function applyTheme(mode: ThemeMode): void {
  if (typeof document === 'undefined') return;
  const palette = THEME_COLORS[mode];
  const root = document.documentElement;
  root.dataset.theme = mode;
  root.classList.toggle('dark', mode === 'dark');
  root.style.backgroundColor = palette.bg;
  root.style.color = palette.fg;

  if (document.body) {
    document.body.style.backgroundColor = palette.bg;
    document.body.style.color = palette.fg;
  }

  const themeMeta = document.querySelector('meta[name="theme-color"]');
  if (themeMeta) {
    themeMeta.setAttribute('content', palette.bg);
  }
  const bgMeta = document.querySelector('meta[name="background-color"]');
  if (bgMeta) {
    bgMeta.setAttribute('content', palette.bg);
  }

  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, mode);
  } catch {
    // ignore storage errors in private browsing
  }
}
