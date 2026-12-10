import React, { useMemo, useState } from 'react';
import {
  Crown,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  LogIn,
  ShieldCheck,
  Sparkles,
  Ticket,
  UserPlus,
  Zap,
} from 'lucide-react';
import type { AuthStatusResponse, AuthUser } from '../types/api';
import { api, setAuthToken } from '../lib/api';

interface AuthPageProps {
  authStatus: AuthStatusResponse;
  onAuthenticated: (user: AuthUser) => void;
}

function readInviteFromUrl(): string {
  try {
    const sp = new URLSearchParams(window.location.search);
    return (sp.get('davet') || sp.get('invite') || '').trim();
  } catch {
    return '';
  }
}

function cleanInviteFromUrl(): void {
  try {
    const url = new URL(window.location.href);
    if (url.searchParams.has('davet') || url.searchParams.has('invite')) {
      url.searchParams.delete('davet');
      url.searchParams.delete('invite');
      const clean = `${url.pathname}${url.search}${url.hash}`;
      window.history.replaceState({}, '', clean || '/');
    }
  } catch {
    // ignore
  }
}

const TR_CHAR_MAP: Record<string, string> = {
  ç: 'c',
  Ç: 'c',
  ğ: 'g',
  Ğ: 'g',
  ı: 'i',
  I: 'i',
  İ: 'i',
  ö: 'o',
  Ö: 'o',
  ş: 's',
  Ş: 's',
  ü: 'u',
  Ü: 'u',
};

function slugifyTurkishUsername(input: string): string {
  const mapped = input
    .split('')
    .map((ch) => TR_CHAR_MAP[ch] ?? ch)
    .join('')
    .toLowerCase();
  return mapped
    .replace(/[^a-z0-9_]+/g, '_')
    .replace(/_+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 24);
}

export const AuthPage: React.FC<AuthPageProps> = ({ authStatus, onAuthenticated }) => {
  const urlInvite = useMemo(() => readInviteFromUrl(), []);
  const isAdminSetup = Boolean(authStatus.needs_admin_setup);

  const [mode, setMode] = useState<'login' | 'register'>(() =>
    urlInvite ? 'register' : 'login'
  );

  // Admin setup state
  const [setupUsername, setSetupUsername] = useState(
    authStatus.existing_admin_username || 'mustafa'
  );
  const [setupDisplayName, setSetupDisplayName] = useState(
    authStatus.existing_admin_username
      ? authStatus.existing_admin_username.charAt(0).toUpperCase() +
          authStatus.existing_admin_username.slice(1)
      : 'Mustafa'
  );
  const [setupPassword, setSetupPassword] = useState('');
  const [setupPasswordConfirm, setSetupPasswordConfirm] = useState('');
  const [setupInviteCode, setSetupInviteCode] = useState('KALORI2026');

  // Login state
  const [loginUsername, setLoginUsername] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  // Register state
  const [regDisplayName, setRegDisplayName] = useState('');
  const [regUsername, setRegUsername] = useState('');
  const [regUsernameTouched, setRegUsernameTouched] = useState(false);
  const [regPassword, setRegPassword] = useState('');
  const [regInviteCode, setRegInviteCode] = useState(urlInvite || '');

  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleAdminSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (setupUsername.trim().length < 3) {
      setError('Kullanıcı adı en az 3 karakter olmalıdır.');
      return;
    }
    if (setupPassword.length < 6) {
      setError('Şifre en az 6 karakter olmalıdır.');
      return;
    }
    if (setupPassword !== setupPasswordConfirm) {
      setError('Şifreler birbiriyle eşleşmiyor.');
      return;
    }
    if (setupInviteCode.trim().length < 3) {
      setError('Davet kodu en az 3 karakter olmalıdır.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.setupAdmin({
        username: setupUsername.trim(),
        display_name: setupDisplayName.trim() || setupUsername.trim(),
        password: setupPassword,
        invite_code: setupInviteCode.trim() || 'KALORI2026',
      });
      setAuthToken(res.token);
      cleanInviteFromUrl();
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kurucu hesap aktifleştirilemedi.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await api.login({
        username: loginUsername.trim(),
        password: loginPassword,
      });
      setAuthToken(res.token);
      cleanInviteFromUrl();
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Giriş yapılamadı. Bilgilerini kontrol et.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (regUsername.trim().length < 3) {
      setError('Kullanıcı adı en az 3 karakter olmalıdır.');
      return;
    }
    if (regPassword.length < 6) {
      setError('Şifre en az 6 karakter olmalıdır.');
      return;
    }
    if (authStatus.invite_required && !regInviteCode.trim()) {
      setError('Kayıt için davet kodu gerekli.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.register({
        username: regUsername.trim(),
        display_name: regDisplayName.trim() || regUsername.trim(),
        password: regPassword,
        invite_code: regInviteCode.trim(),
      });
      setAuthToken(res.token);
      cleanInviteFromUrl();
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kayıt başarısız oldu.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[100dvh] bg-[#09090b] text-zinc-100 flex flex-col items-center justify-center px-4 py-8 safe-top safe-bottom relative overflow-hidden">
      {/* Subtle athletic ambient glow */}
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 w-[520px] h-[520px] rounded-full bg-emerald-500/10 blur-[120px]" />
      <div className="pointer-events-none absolute -bottom-40 right-0 w-[380px] h-[380px] rounded-full bg-cyan-500/8 blur-[120px]" />

      <div className="relative w-full max-w-md space-y-5">
        {/* Brand Header */}
        <div className="text-center space-y-2.5">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-emerald-500/25 via-cyan-500/15 to-amber-500/15 border border-emerald-500/35 flex items-center justify-center shadow-xl shadow-emerald-950/40">
            <Zap className="w-7 h-7 text-emerald-400 fill-emerald-400/20" />
          </div>
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-50">Kalori Takip</h1>
            <p className="text-xs text-zinc-400 mt-0.5">
              Kişisel Makro, Antrenman & Bilimsel AI Fitness Koçu
            </p>
          </div>
        </div>

        {/* Main Card */}
        <div className="card-athletic rounded-3xl p-5 sm:p-6 space-y-5">
          {isAdminSetup ? (
            /* MODE A: Founder / Admin First-Time Activation */
            <form onSubmit={handleAdminSetup} className="space-y-4">
              <div className="space-y-1.5">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/15 border border-amber-500/35 text-amber-300 text-[11px] font-bold">
                  <Crown className="w-3.5 h-3.5" />
                  KURUCU YÖNETİCİ KURULUMU
                </div>
                <h2 className="text-lg font-extrabold text-zinc-50">
                  Kurucu Hesabını Aktifleştir (Admin)
                </h2>
                {authStatus.existing_admin_username ? (
                  <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-3 text-xs text-emerald-200 leading-relaxed flex items-start gap-2">
                    <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>
                      Mevcut tüm verilerin (profil, yemek, tartı, antrenman ve AI hafızası){' '}
                      <strong>%100 korunacak</strong>; sadece yönetici şifreni ve arkadaşların için
                      davet kodunu belirle.
                    </span>
                  </div>
                ) : (
                  <p className="text-xs text-zinc-400">
                    İlk kurucu hesabını oluştur; arkadaşlarını davet koduyla kolayca ekleyebileceksin.
                  </p>
                )}
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/35 text-rose-200 text-xs">
                  {error}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-zinc-400 block mb-1">Kullanıcı Adı</label>
                  <input
                    type="text"
                    required
                    minLength={3}
                    autoComplete="username"
                    autoCapitalize="none"
                    autoCorrect="off"
                    spellCheck={false}
                    value={setupUsername}
                    onChange={(e) => setSetupUsername(e.target.value)}
                    placeholder="mustafa"
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                  />
                </div>
                <div>
                  <label className="text-xs text-zinc-400 block mb-1">Görünen Ad</label>
                  <input
                    type="text"
                    required
                    value={setupDisplayName}
                    onChange={(e) => setSetupDisplayName(e.target.value)}
                    placeholder="Mustafa"
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs text-zinc-400 block mb-1">Şifre Belirle</label>
                <div className="relative">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={6}
                    autoComplete="new-password"
                    value={setupPassword}
                    onChange={(e) => setSetupPassword(e.target.value)}
                    placeholder="En az 6 karakter"
                    className="w-full rounded-xl bg-zinc-950 border border-zinc-800 pl-3.5 pr-10 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-200"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="text-xs text-zinc-400 block mb-1">Şifre Tekrar</label>
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={setupPasswordConfirm}
                  onChange={(e) => setSetupPasswordConfirm(e.target.value)}
                  placeholder="Şifreni tekrar gir"
                  className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                />
              </div>

              <div>
                <label className="text-xs text-amber-300 font-semibold flex items-center gap-1.5 mb-1">
                  <Ticket className="w-3.5 h-3.5" />
                  Arkadaşlar İçin Davet Kodu (İstediğin zaman değişir)
                </label>
                <input
                  type="text"
                  required
                  minLength={3}
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  value={setupInviteCode}
                  onChange={(e) => setSetupInviteCode(e.target.value.toUpperCase())}
                  placeholder="KALORI2026"
                  className="w-full rounded-xl bg-zinc-950 border border-amber-500/35 px-3.5 py-2.5 text-sm font-mono font-bold tracking-wider text-amber-200 focus:outline-none focus:border-amber-400"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2 transition-all active:scale-[0.99]"
              >
                {submitting ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Crown className="w-4 h-4" />
                )}
                {submitting ? 'Aktifleştiriliyor...' : 'Kurucu Hesabını Aktifleştir'}
              </button>
            </form>
          ) : (
            /* MODE B: Normal Login & Invite Register Tabs */
            <div className="space-y-4">
              {/* WhatsApp Invite Banner */}
              {urlInvite && mode === 'register' && (
                <div className="rounded-2xl bg-gradient-to-r from-emerald-500/15 via-cyan-500/10 to-amber-500/10 border border-emerald-500/35 p-3.5 flex items-start gap-2.5">
                  <Sparkles className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                  <div className="text-xs leading-relaxed">
                    <p className="font-bold text-emerald-200">
                      Mustafa&apos;nın davetiyle geldin — 10 saniyede hesabını oluştur!
                    </p>
                    <p className="text-zinc-300 mt-0.5">
                      Davet kodun otomatik dolduruldu. Tüm beslenme, tartı, antrenman ve AI Koç
                      verilerin tamamen sana özel ve gizlidir.
                    </p>
                  </div>
                </div>
              )}

              {/* Segmented Tabs */}
              <div className="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-zinc-950 border border-zinc-800">
                <button
                  type="button"
                  onClick={() => {
                    setMode('login');
                    setError('');
                  }}
                  className={`py-2.5 rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all ${
                    mode === 'login'
                      ? 'bg-emerald-500 text-zinc-950 shadow-sm'
                      : 'text-zinc-400 hover:text-zinc-100'
                  }`}
                >
                  <LogIn className="w-3.5 h-3.5" />
                  Giriş Yap
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode('register');
                    setError('');
                  }}
                  className={`py-2.5 rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all ${
                    mode === 'register'
                      ? 'bg-emerald-500 text-zinc-950 shadow-sm'
                      : 'text-zinc-400 hover:text-zinc-100'
                  }`}
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  Kayıt Ol (Davetle)
                </button>
              </div>

              {error && (
                <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/35 text-rose-200 text-xs">
                  {error}
                </div>
              )}

              {mode === 'login' ? (
                <form onSubmit={handleLogin} className="space-y-3.5">
                  <div>
                    <label className="text-xs text-zinc-400 block mb-1">Kullanıcı Adı</label>
                    <input
                      type="text"
                      required
                      autoComplete="username"
                      autoCapitalize="none"
                      autoCorrect="off"
                      spellCheck={false}
                      value={loginUsername}
                      onChange={(e) => setLoginUsername(e.target.value)}
                      placeholder="kullanici_adin"
                      className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-zinc-400 block mb-1">Şifre</label>
                    <div className="relative">
                      <input
                        type={showPassword ? 'text' : 'password'}
                        required
                        autoComplete="current-password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full rounded-xl bg-zinc-950 border border-zinc-800 pl-3.5 pr-10 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((v) => !v)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-200"
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2 transition-all active:scale-[0.99]"
                  >
                    {submitting ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <KeyRound className="w-4 h-4" />
                    )}
                    {submitting ? 'Giriş Yapılıyor...' : 'Giriş Yap'}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleRegister} className="space-y-3.5">
                  <div>
                    <label className="text-xs text-amber-300 font-semibold flex items-center gap-1.5 mb-1">
                      <Ticket className="w-3.5 h-3.5" />
                      Davet Kodu
                    </label>
                    <input
                      type="text"
                      required={authStatus.invite_required}
                      autoCapitalize="none"
                      autoCorrect="off"
                      spellCheck={false}
                      value={regInviteCode}
                      onChange={(e) => setRegInviteCode(e.target.value.toUpperCase())}
                      placeholder="Örn: KALORI2026"
                      className="w-full rounded-xl bg-zinc-950 border border-amber-500/40 px-3.5 py-2.5 text-sm font-mono font-bold tracking-wider text-amber-200 focus:outline-none focus:border-amber-400"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs text-zinc-400 block mb-1">Adın (Görünen Ad)</label>
                      <input
                        type="text"
                        required
                        value={regDisplayName}
                        onChange={(e) => {
                          const next = e.target.value;
                          setRegDisplayName(next);
                          if (!regUsernameTouched) {
                            setRegUsername(slugifyTurkishUsername(next));
                          }
                        }}
                        placeholder="Örn: Zeynep, Emre"
                        className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                      />
                    </div>
                    <div>
                      <label className="text-xs text-zinc-400 block mb-1">Kullanıcı Adı</label>
                      <input
                        type="text"
                        required
                        minLength={3}
                        autoComplete="username"
                        autoCapitalize="none"
                        autoCorrect="off"
                        spellCheck={false}
                        value={regUsername}
                        onChange={(e) => {
                          const next = e.target.value;
                          setRegUsername(next);
                          setRegUsernameTouched(next.trim().length > 0);
                        }}
                        placeholder="Örn: elif, ahmet_99"
                        className="w-full rounded-xl bg-zinc-950 border border-zinc-800 px-3.5 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                      />
                      <p className="text-[10px] text-zinc-500 mt-1">
                        Türkçe karakter ve boşluk olmadan (ör. elif, ahmet_99)
                      </p>
                    </div>
                  </div>

                  <div>
                    <label className="text-xs text-zinc-400 block mb-1">Şifre</label>
                    <div className="relative">
                      <input
                        type={showPassword ? 'text' : 'password'}
                        required
                        minLength={6}
                        autoComplete="new-password"
                        value={regPassword}
                        onChange={(e) => setRegPassword(e.target.value)}
                        placeholder="En az 6 karakter"
                        className="w-full rounded-xl bg-zinc-950 border border-zinc-800 pl-3.5 pr-10 py-2.5 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((v) => !v)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-200"
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-zinc-950 font-extrabold text-sm flex items-center justify-center gap-2 transition-all active:scale-[0.99]"
                  >
                    {submitting ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <UserPlus className="w-4 h-4" />
                    )}
                    {submitting ? 'Hesap Oluşturuluyor...' : 'Hesabımı Oluştur ve Başla'}
                  </button>
                </form>
              )}
            </div>
          )}
        </div>

        {/* Footer subtle privacy / PWA hint */}
        <p className="text-center text-[11px] text-zinc-500">
          Her kullanıcının beslenme, tartı, antrenman ve AI hafıza verileri %100 izole saklanır.
          {authStatus.cloud_mode ? ' • 7/24 Bulut Modu' : ''}
        </p>
      </div>
    </div>
  );
};
