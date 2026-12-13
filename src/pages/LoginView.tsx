import { useState, type FormEvent } from 'react';
import { Eye, EyeOff, Lock, Radio, ShieldCheck, Satellite } from 'lucide-react';
import { api, setStoredToken } from '../api/client';
import type { AuthUser } from '../types/shoreshift';

interface LoginViewProps {
  onSuccess: (user: AuthUser) => void;
}

export function LoginView({ onSuccess }: LoginViewProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(username.trim(), password);
      setStoredToken(res.access_token);
      onSuccess(res.user);
    } catch (err: any) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-[#07121d]">
      {/* Brand panel */}
      <div className="relative hidden w-[46%] max-w-[720px] flex-col justify-between overflow-hidden p-10 lg:flex xl:p-12">
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(900px 520px at 12% 4%, rgba(20,133,124,0.34), transparent 60%), radial-gradient(700px 420px at 88% 100%, rgba(23,92,211,0.20), transparent 62%), linear-gradient(160deg, #0a1b2a 0%, #07131f 62%, #05101a 100%)',
          }}
        />
        <svg
          className="pointer-events-none absolute inset-x-0 bottom-0 h-[42%] w-full opacity-[0.22]"
          viewBox="0 0 900 340"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path d="M0 210 C 150 150, 300 270, 450 205 S 750 145, 900 215 L 900 340 L 0 340 Z" fill="#14857c" />
          <path d="M0 250 C 170 195, 330 305, 480 245 S 760 195, 900 255 L 900 340 L 0 340 Z" fill="#0a6a63" opacity="0.75" />
          <path d="M0 292 C 200 250, 360 332, 520 290 S 780 248, 900 296 L 900 340 L 0 340 Z" fill="#083f3b" opacity="0.9" />
        </svg>
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.055]"
          style={{
            backgroundImage:
              'linear-gradient(to right, #ffffff 1px, transparent 1px), linear-gradient(to bottom, #ffffff 1px, transparent 1px)',
            backgroundSize: '56px 56px',
          }}
        />

        <div className="relative">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#12857c] to-[#0a5c56] shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]">
              <svg width="21" height="21" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M2.5 14.5c2.2-2.1 4.4-2.1 6.6 0s4.4 2.1 6.6 0 4.4-2.1 6.6 0" stroke="#fff" strokeWidth="1.9" strokeLinecap="round" />
                <path d="M2.5 9.5c2.2-2.1 4.4-2.1 6.6 0s4.4 2.1 6.6 0 4.4-2.1 6.6 0" stroke="#9fe4dc" strokeWidth="1.6" strokeLinecap="round" opacity="0.85" />
              </svg>
            </span>
            <div>
              <p className="font-display text-[17px] font-bold tracking-tight text-white">ShoreShift</p>
              <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-teal-200/70">
                Operational Coastal Monitoring
              </p>
            </div>
          </div>
        </div>

        <div className="relative max-w-[520px]">
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-teal-300/25 bg-teal-400/10 px-3 py-1 font-mono text-[10px] font-semibold tracking-[0.14em] text-teal-200">
            <Radio className="h-3 w-3" />
            EVENT-DRIVEN · TAMIL NADU COAST
          </p>
          <h1 className="font-display text-[30px] font-bold leading-[1.18] tracking-[-0.025em] text-white xl:text-[34px]">
            Satellite shoreline intelligence, with the uncertainty left in.
          </h1>
          <p className="mt-4 max-w-[460px] text-[13.5px] leading-relaxed text-slate-300/90">
            Discovers newly published Landsat and Sentinel-2 scenes, runs the validated Path C pipeline,
            and reports cross-sensor consistency and reliability — never a measurement it cannot support.
          </p>

          <dl className="mt-8 grid max-w-[460px] grid-cols-3 gap-3">
            {[
              { k: '4', v: 'monitored sites' },
              { k: '26 / 32', v: 'successful pairs' },
              { k: '2,464', v: 'manifest entries' },
            ].map((s) => (
              <div key={s.v} className="rounded-xl border border-white/10 bg-white/[0.045] px-3 py-2.5">
                <dt className="font-mono text-[15px] font-semibold text-white">{s.k}</dt>
                <dd className="mt-0.5 text-[10.5px] leading-snug text-slate-400">{s.v}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="relative flex items-center gap-2 text-[10.5px] text-slate-500">
          <ShieldCheck className="h-3.5 w-3.5 text-teal-400/80" />
          Research status <span className="font-mono text-slate-400">IMPLEMENTED_WITH_LIMITATIONS</span>
        </div>
      </div>

      {/* Form panel */}
      <div className="relative flex flex-1 items-center justify-center bg-[#f6f8fa] px-5 py-10 sm:px-8">
        <div className="w-full max-w-[400px]">
          <div className="mb-7 flex items-center gap-3 lg:hidden">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-[10px] bg-gradient-to-br from-[#12857c] to-[#0a5c56]">
              <Satellite className="h-4 w-4 text-white" />
            </span>
            <div>
              <p className="font-display text-[15px] font-bold tracking-tight text-[var(--ink)]">ShoreShift</p>
              <p className="text-[10.5px] text-[var(--muted)]">Operational Coastal Monitoring</p>
            </div>
          </div>

          <p className="ss-eyebrow">Secure access</p>
          <h2 className="mt-1.5 font-display text-[24px] font-bold tracking-[-0.02em] text-[var(--ink)]">
            Sign in to the console
          </h2>
          <p className="mt-1.5 text-[12.5px] leading-relaxed text-[var(--muted)]">
            Operational accounts are issued by the platform administrator. All data routes require a bearer token.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4" aria-busy={loading}>
            {error && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-[10px] border border-rose-200 bg-rose-50 px-3 py-2.5 text-[12px] leading-relaxed text-rose-800"
              >
                <span className="mt-[3px] h-1.5 w-1.5 shrink-0 rounded-full bg-rose-500" />
                {error}
              </div>
            )}

            <div>
              <label htmlFor="username" className="ss-label">
                Username
              </label>
              <input
                id="username"
                type="text"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                  className="ss-input h-10"
              />
            </div>

            <div>
              <div className="flex items-baseline justify-between">
                <label htmlFor="password" className="ss-label">
                  Password
                </label>
                <span className="mb-[5px] text-[10.5px] text-[var(--faint)]">Case sensitive</span>
              </div>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="ss-input h-10 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-[9px] text-[var(--faint)] transition hover:text-[var(--ink)]"
                  aria-controls="password"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={loading} className="ss-btn ss-btn-primary h-10 w-full text-[13px]">
              {loading ? (
                <>
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/35 border-t-white" />
                  Authenticating…
                </>
              ) : (
                <>
                  <Lock className="h-3.5 w-3.5" />
                  Sign in
                </>
              )}
            </button>
          </form>

          <div className="mt-6 rounded-[10px] border border-[var(--line)] bg-white px-3.5 py-3">
            <p className="flex items-start gap-2 text-[11px] leading-relaxed text-[var(--muted)]">
              <ShieldCheck className="mt-[1px] h-3.5 w-3.5 shrink-0 text-[var(--sea)]" />
              <span>
                The console reports what the observations support. Insufficient evidence produces an explicit
                abstention, never a zero-change claim.
              </span>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
