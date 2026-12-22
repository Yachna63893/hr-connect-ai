import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowRight, CheckCircle2, ShieldCheck, Sparkles, Lock, Mail } from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { useAuth } from '../lib/auth';
import { useTheme } from '../lib/theme';
import { Sun, Moon } from 'lucide-react';

export const LoginPage: React.FC = () => {
  const { login, meta } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [email, setEmail] = useState(meta?.demo_email || 'hr@hrconnect.ai');
  const [password, setPassword] = useState('HRConnect@2026');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Please enter both your email and password.');
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (err: any) {
      setError(err?.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = () => {
    setEmail(meta?.demo_email || 'hr@hrconnect.ai');
    setPassword('HRConnect@2026');
    setError('');
  };

  return (
    <div className="flex min-h-screen flex-col lg:flex-row bg-slate-50 dark:bg-navy-950">
      {/* Left Brand Panel */}
      <div className="relative flex flex-col justify-between overflow-hidden bg-gradient-to-br from-navy-900 via-[#151836] to-violet-950 p-8 text-white lg:w-[48%] lg:p-12">
        <div className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-violet-600/25 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-24 h-72 w-72 rounded-full bg-indigo-500/20 blur-3xl" />

        <div className="relative z-10 flex items-center justify-between">
          <BrandLogo />
          <button
            onClick={toggleTheme}
            className="rounded-xl border border-white/15 bg-white/10 p-2 text-slate-200 hover:bg-white/20 transition"
            aria-label="Toggle color theme"
          >
            {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4 text-amber-300" />}
          </button>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="relative z-10 my-10 lg:my-0"
        >
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-violet-400/30 bg-violet-500/15 px-3 py-1 text-xs font-semibold text-violet-200">
            <Sparkles className="h-3.5 w-3.5" />
            AI-Powered People Operations
          </div>
          <h1 className="text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">
            Every employee conversation, documented and tracked.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-300">
            Centralize employee relationship records, transform unstructured meeting notes into
            approved minutes with accurate deadlines, and export executive PDF &amp; Word reports in seconds.
          </p>

          <div className="mt-8 space-y-3 text-sm text-slate-200">
            {[
              'Server-side Gemini AI with offline rules fallback',
              'Atomic approval saves minutes & follow-up tasks together',
              'Instant PDF & Word (.docx) executive document exports',
            ].map((item) => (
              <div key={item} className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-violet-400" />
                <span>{item}</span>
              </div>
            ))}
          </div>
        </motion.div>

        <div className="relative z-10 flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>Demo workspace • Fictional employee records only</span>
        </div>
      </div>

      {/* Right Login Form */}
      <div className="flex flex-1 items-center justify-center p-6 sm:p-10">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="w-full max-w-md"
        >
          <div className="card p-7 sm:p-8 shadow-xl shadow-slate-200/50 dark:shadow-black/30">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Welcome back
            </h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Sign in to access your HR Connect AI workspace.
            </p>

            {error && (
              <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Work Email
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="hr@hrconnect.ai"
                    autoComplete="email"
                    required
                    className="input-field pl-10"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter password"
                    autoComplete="current-password"
                    required
                    className="input-field pl-10"
                  />
                </div>
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                {submitting ? 'Signing in...' : 'Sign In to Workspace'}
                {!submitting && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            {/* Demo Account Card */}
            <div className="mt-6 rounded-xl border border-violet-200/80 bg-violet-50/70 p-4 dark:border-violet-900/60 dark:bg-violet-950/30">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-violet-700 dark:text-violet-300">
                    Demo HR Credentials
                  </p>
                  <p className="mt-1 font-mono text-xs text-slate-700 dark:text-slate-300">
                    {meta?.demo_email || 'hr@hrconnect.ai'} &nbsp;/&nbsp; HRConnect@2026
                  </p>
                </div>
                <button
                  type="button"
                  onClick={fillDemo}
                  className="rounded-lg border border-violet-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-100 dark:border-violet-700 dark:bg-navy-900 dark:text-violet-300 dark:hover:bg-violet-900/50 transition"
                >
                  Auto-fill
                </button>
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
};
