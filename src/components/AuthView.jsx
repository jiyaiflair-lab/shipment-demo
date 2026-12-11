import React, { useMemo, useState } from 'react';
import {
  Sparkles,
  ShieldCheck,
  Boxes,
  Truck,
  BellRing,
  Eye,
  EyeOff,
  AlertCircle,
  Check,
  Sun,
  Moon,
  ArrowRight,
} from 'lucide-react';

const ROLES = [
  'Lead Supply Planner',
  'Logistics Analyst',
  'Warehouse Manager',
  'Operations Director',
];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const COMMON_WEAK = new Set([
  'password',
  'password1',
  '12345678',
  '123456789',
  'qwerty123',
  'admin123',
  'welcome1',
  'letmein1',
  'meridian1',
]);

function evaluatePassword(password, fullName, email) {
  const checks = [
    { id: 'len', label: '8+ characters', ok: password.length >= 8 },
    {
      id: 'case',
      label: 'Upper & lowercase',
      ok: /[A-Z]/.test(password) && /[a-z]/.test(password),
    },
    { id: 'num', label: 'Number (0–9)', ok: /\d/.test(password) },
    { id: 'sym', label: 'Special character (!@#$...)', ok: /[^A-Za-z0-9]/.test(password) },
  ];

  const lower = password.toLowerCase();
  const emailLocal = email.split('@')[0]?.trim().toLowerCase() || '';
  const nameTokens = fullName
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter((t) => t.length >= 3);

  let customError = '';
  if (password && COMMON_WEAK.has(lower)) {
    customError = 'Password is too common — choose a more unique passphrase.';
  } else if (password && emailLocal.length >= 3 && lower.includes(emailLocal)) {
    customError = 'Password cannot contain your email username.';
  } else if (password && nameTokens.some((t) => lower.includes(t))) {
    customError = 'Password cannot contain parts of your name.';
  }

  const passedCount = checks.filter((c) => c.ok).length;
  const allChecksPassed = passedCount === checks.length && !customError;

  const strength =
    passedCount <= 1
      ? { label: 'Weak', barClass: 'bg-rose-500', textClass: 'text-rose-600 dark:text-rose-400' }
      : passedCount === 2
      ? { label: 'Fair', barClass: 'bg-amber-500', textClass: 'text-amber-600 dark:text-amber-400' }
      : passedCount === 3
      ? { label: 'Good', barClass: 'bg-sky-500', textClass: 'text-sky-600 dark:text-sky-400' }
      : { label: 'Strong', barClass: 'bg-emerald-500', textClass: 'text-emerald-600 dark:text-emerald-400' };

  return { checks, passedCount, allChecksPassed, customError, strength };
}

export default function AuthView({
  darkMode,
  onToggleDarkMode,
  backendOnline,
  onLogin,
  onSignup,
  onOfflineDemo,
}) {
  const [mode, setMode] = useState('login'); // 'login' | 'signup'
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [role, setRole] = useState(ROLES[0]);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [formError, setFormError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});

  const pwdEval = useMemo(
    () => evaluatePassword(password, fullName, email),
    [password, fullName, email]
  );

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setFormError('');
    setFieldErrors({});
  };

  const validateSingleField = (name, value) => {
    const val = String(value ?? '');
    if (name === 'fullName') {
      const clean = val.trim().replace(/\s+/g, ' ');
      const letterCount = (clean.match(/[A-Za-zÀ-ÖØ-öø-ÿ]/g) || []).length;
      if (!clean) return 'Full name is required.';
      if (clean.length < 2 || letterCount < 2 || /\d/.test(clean)) {
        return 'Enter at least 2 letters with no numbers.';
      }
      return '';
    }
    if (name === 'email') {
      const clean = val.trim();
      if (!clean) return 'Work email is required.';
      if (!EMAIL_RE.test(clean)) return 'Enter a valid email address (e.g. name@company.com).';
      return '';
    }
    if (name === 'password') {
      if (!val) return 'Password is required.';
      if (mode === 'signup') {
        if (!pwdEval.allChecksPassed) {
          return pwdEval.customError || 'Meet all 4 password strength requirements below.';
        }
      }
      return '';
    }
    if (name === 'confirmPassword' && mode === 'signup') {
      if (!val) return 'Please confirm your password.';
      if (val !== password) return 'Passwords do not match.';
      return '';
    }
    return '';
  };

  const handleFieldBlur = (name, value) => {
    const msg = validateSingleField(name, value);
    setFieldErrors((prev) => ({ ...prev, [name]: msg }));
  };

  const clearFieldError = (name) => {
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) setFormError('');
  };

  const validateAll = () => {
    const next = {};
    if (mode === 'signup') {
      const nErr = validateSingleField('fullName', fullName);
      if (nErr) next.fullName = nErr;
    }
    const eErr = validateSingleField('email', email);
    if (eErr) next.email = eErr;

    const pErr = validateSingleField('password', password);
    if (pErr) next.password = pErr;

    if (mode === 'signup') {
      const cErr = validateSingleField('confirmPassword', confirmPassword);
      if (cErr) next.confirmPassword = cErr;
    }

    setFieldErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    if (!validateAll()) return;

    if (!backendOnline) {
      setFormError(
        'FastAPI backend is not reachable on port 8000. Start uvicorn or use Offline Demo Mode below.'
      );
      return;
    }

    setLoading(true);
    try {
      if (mode === 'login') {
        await onLogin({ email: email.trim().toLowerCase(), password });
      } else {
        await onSignup({
          fullName: fullName.trim().replace(/\s+/g, ' '),
          email: email.trim().toLowerCase(),
          password,
          role,
        });
      }
    } catch (err) {
      setFormError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoFillAndLogin = async () => {
    setFormError('');
    setFieldErrors({});
    setMode('login');
    setEmail('ananya@meridian-eu.com');
    setPassword('MeridianEU2026!');

    if (!backendOnline) {
      onOfflineDemo({
        id: 1,
        fullName: 'Ananya Mehta',
        email: 'ananya@meridian-eu.com',
        role: 'Lead Supply Planner',
        initials: 'AM',
      });
      return;
    }

    setLoading(true);
    try {
      await onLogin({
        email: 'ananya@meridian-eu.com',
        password: 'MeridianEU2026!',
      });
    } catch (err) {
      setFormError(err.message || 'Demo login failed');
    } finally {
      setLoading(false);
    }
  };

  const getInputCls = (err) =>
    `w-full rounded-lg border px-3.5 py-2.5 text-xs text-slate-900 outline-none transition dark:bg-slate-800 dark:text-slate-100 ${
      err
        ? 'border-rose-400 bg-rose-50/40 focus:border-rose-500 focus:ring-2 focus:ring-rose-100 dark:border-rose-700 dark:bg-rose-950/20 dark:focus:ring-rose-950'
        : 'border-slate-200 bg-white focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 dark:border-slate-700 dark:focus:border-indigo-500 dark:focus:ring-indigo-950'
    }`;

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <button
        onClick={onToggleDarkMode}
        title="Toggle theme"
        className="absolute right-6 top-6 flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
      >
        {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
      </button>

      <div className="grid w-full max-w-4xl grid-cols-1 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900 lg:grid-cols-12">
        {/* Left editorial overview */}
        <div className="flex flex-col justify-between bg-slate-900 p-8 text-white dark:bg-slate-950 lg:col-span-5">
          <div>
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600">
                <Sparkles className="h-4 w-4 text-white" />
              </div>
              <div>
                <p className="text-sm font-semibold tracking-tight">Meridian Tower</p>
                <p className="text-[11px] text-slate-400">EU Supply Chain Control</p>
              </div>
            </div>

            <h1 className="mt-8 text-xl font-semibold leading-snug tracking-tight">
              AI-assisted European logistics, human-in-the-loop control.
            </h1>
            <p className="mt-2.5 text-xs leading-relaxed text-slate-400">
              Monitor European freight hubs, predict transit delays, optimize warehouse safety stock, and dispatch live Slack escalations.
            </p>

            <div className="mt-7 space-y-3 text-xs text-slate-300">
              <div className="flex items-center gap-2.5">
                <Truck className="h-4 w-4 shrink-0 text-indigo-400" />
                <span>Live Leaflet European corridor map &amp; OpenWeather telemetry</span>
              </div>
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Explainable XGBoost delay risk &amp; What-If mitigation</span>
              </div>
              <div className="flex items-center gap-2.5">
                <Boxes className="h-4 w-4 shrink-0 text-amber-400" />
                <span>Quantile demand forecasting &amp; smart PO drafts</span>
              </div>
              <div className="flex items-center gap-2.5">
                <BellRing className="h-4 w-4 shrink-0 text-rose-400" />
                <span>spaCy NER triage, pgvector SOP RAG &amp; Slack alerts</span>
              </div>
            </div>
          </div>

          <div className="mt-8 border-t border-slate-800 pt-4 text-[11px] text-slate-400">
            Backend status:{' '}
            <span className={backendOnline ? 'font-medium text-emerald-400' : 'font-medium text-amber-400'}>
              {backendOnline ? 'PostgreSQL + FastAPI Connected' : 'Local Offline Mode'}
            </span>
          </div>
        </div>

        {/* Right Login / Sign Up Card */}
        <div className="p-8 lg:col-span-7">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              {mode === 'login' ? 'Sign in to Control Tower' : 'Create Operator Account'}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              {mode === 'login'
                ? 'Access your European corridors, forecasts, and Copilot memory.'
                : 'Register a planner profile stored securely in PostgreSQL.'}
            </p>
          </div>

          {/* Mode Tabs */}
          <div className="mt-5 grid grid-cols-2 rounded-lg border border-slate-200 bg-slate-100 p-1 dark:border-slate-800 dark:bg-slate-950">
            <button
              type="button"
              onClick={() => switchMode('login')}
              className={`rounded-md py-1.5 text-xs font-medium transition ${
                mode === 'login'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-800 dark:text-slate-100'
                  : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => switchMode('signup')}
              className={`rounded-md py-1.5 text-xs font-medium transition ${
                mode === 'signup'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-800 dark:text-slate-100'
                  : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
              }`}
            >
              Create Account
            </button>
          </div>

          <form noValidate onSubmit={handleSubmit} className="mt-5 space-y-3.5">
            {formError && (
              <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-300">
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            {mode === 'signup' && (
              <>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                    Full Name
                  </label>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => {
                      setFullName(e.target.value);
                      clearFieldError('fullName');
                    }}
                    onBlur={(e) => handleFieldBlur('fullName', e.target.value)}
                    placeholder="e.g. Lukas Weber"
                    className={getInputCls(fieldErrors.fullName)}
                  />
                  {fieldErrors.fullName && (
                    <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">
                      {fieldErrors.fullName}
                    </p>
                  )}
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                    Operations Role
                  </label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                    className={getInputCls('')}
                  >
                    {ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                Work Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  clearFieldError('email');
                }}
                onBlur={(e) => handleFieldBlur('email', e.target.value)}
                placeholder="name@meridian-eu.com"
                className={getInputCls(fieldErrors.email)}
              />
              {fieldErrors.email && (
                <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">
                  {fieldErrors.email}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    clearFieldError('password');
                  }}
                  onBlur={(e) => handleFieldBlur('password', e.target.value)}
                  placeholder={mode === 'signup' ? '8+ chars with upper, number & symbol' : 'Enter password'}
                  className={`${getInputCls(fieldErrors.password)} pr-9`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {fieldErrors.password && (
                <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">
                  {fieldErrors.password}
                </p>
              )}

              {/* Password Strength Bar & Checklist on Sign Up */}
              {mode === 'signup' && password.length > 0 && (
                <div className="mt-2.5 space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-500 dark:text-slate-400">Password strength</span>
                    <span className={`font-semibold ${pwdEval.strength.textClass}`}>
                      {pwdEval.strength.label}
                    </span>
                  </div>
                  <div className="grid grid-cols-4 gap-1">
                    {[0, 1, 2, 3].map((idx) => (
                      <div
                        key={idx}
                        className={`h-1 rounded-full transition-colors ${
                          idx < pwdEval.passedCount
                            ? pwdEval.strength.barClass
                            : 'bg-slate-200 dark:bg-slate-800'
                        }`}
                      />
                    ))}
                  </div>
                  <div className="grid grid-cols-2 gap-1.5 pt-0.5 text-[11px]">
                    {pwdEval.checks.map((c) => (
                      <div
                        key={c.id}
                        className={`flex items-center gap-1 ${
                          c.ok
                            ? 'text-emerald-700 dark:text-emerald-400'
                            : 'text-slate-400 dark:text-slate-500'
                        }`}
                      >
                        <Check className="h-3 w-3 shrink-0" />
                        <span>{c.label}</span>
                      </div>
                    ))}
                  </div>
                  {pwdEval.customError && (
                    <p className="text-[11px] text-rose-600 dark:text-rose-400">
                      {pwdEval.customError}
                    </p>
                  )}
                </div>
              )}
            </div>

            {mode === 'signup' && (
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
                  Confirm Password
                </label>
                <div className="relative">
                  <input
                    type={showConfirm ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => {
                      setConfirmPassword(e.target.value);
                      clearFieldError('confirmPassword');
                    }}
                    onBlur={(e) => handleFieldBlur('confirmPassword', e.target.value)}
                    placeholder="Re-enter password"
                    className={`${getInputCls(fieldErrors.confirmPassword)} pr-9`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirm((v) => !v)}
                    className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                  >
                    {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {fieldErrors.confirmPassword && (
                  <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">
                    {fieldErrors.confirmPassword}
                  </p>
                )}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <span>
                {loading
                  ? mode === 'login'
                    ? 'Signing in…'
                    : 'Creating account…'
                  : mode === 'login'
                  ? 'Sign In'
                  : 'Create Account & Enter'}
              </span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </form>

          {/* 1-Click Demo Planner Sign-In */}
          <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50/80 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-medium text-slate-800 dark:text-slate-200">
                  Quick Demo Access
                </p>
                <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  ananya@meridian-eu.com · Lead Supply Planner
                </p>
              </div>
              <button
                type="button"
                onClick={handleDemoFillAndLogin}
                disabled={loading}
                className="rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-50 disabled:opacity-60 dark:border-indigo-800 dark:bg-slate-900 dark:text-indigo-300 dark:hover:bg-indigo-950/60"
              >
                {backendOnline ? '1-Click Demo Login' : 'Enter Offline Demo'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
