import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  LayoutDashboard,
  Users,
  Sparkles,
  FileText,
  CheckSquare,
  Presentation,
  ShieldAlert,
  Menu,
  X,
  Sun,
  Moon,
  LogOut,
  Database,
} from 'lucide-react';
import { BrandLogo } from './BrandLogo';
import { Avatar } from './UI';
import { useAuth } from '../lib/auth';
import { useTheme } from '../lib/theme';

export type PageId = 'dashboard' | 'employees' | 'assistant' | 'briefings' | 'resolution' | 'documents' | 'followups';

const NAV_ITEMS: { id: PageId; label: string; icon: React.FC<{ className?: string }> }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'employees', label: 'Employee CRM', icon: Users },
  { id: 'assistant', label: 'AI Meeting Assistant', icon: Sparkles },
  { id: 'briefings', label: 'Monthly Briefings', icon: Presentation },
  { id: 'resolution', label: 'AI Resolution Center', icon: ShieldAlert },
  { id: 'documents', label: 'Documents', icon: FileText },
  { id: 'followups', label: 'Follow-up Tracker', icon: CheckSquare },
];

export const Layout: React.FC<{
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  children: React.ReactNode;
}> = ({ activePage, onNavigate, children }) => {
  const { user, meta, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleNav = (id: PageId) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-gradient-to-b from-navy-900 via-navy-900 to-[#16133a] p-4 text-slate-200">
      <div>
        <div className="flex items-center justify-between px-1 pb-6 pt-1">
          <BrandLogo />
          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mb-2 px-3 text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">
          Workspace
        </p>

        <nav className="space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activePage === id;
            return (
              <button
                key={id}
                onClick={() => handleNav(id)}
                className={`relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  active
                    ? 'bg-gradient-to-r from-violet-700 to-indigo-600 text-white shadow-lg shadow-violet-900/40'
                    : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="h-[18px] w-[18px] shrink-0" />
                <span className="truncate">{label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="space-y-3 border-t border-white/10 pt-4">
        <div className="rounded-xl border border-white/10 bg-white/5 px-3 py-2.5 text-[11px]">
          <div className="flex items-center gap-2 font-semibold text-white">
            <span
              className={`h-2 w-2 rounded-full ${
                meta?.gemini_configured ? 'bg-emerald-400' : 'bg-violet-400'
              }`}
            />
            {meta?.gemini_configured ? 'Gemini AI Active' : 'Offline Rules Engine'}
          </div>
          <div className="mt-1 flex items-center gap-1.5 text-slate-400">
            <Database className="h-3 w-3" />
            <span>{meta?.database_mode || 'SQLite local'}</span>
          </div>
        </div>

        {user && (
          <div className="flex items-center gap-2.5 rounded-xl bg-white/5 px-2.5 py-2">
            <Avatar name={user.name} size="sm" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-xs font-semibold text-white">{user.name}</div>
              <div className="truncate text-[10.5px] text-slate-400">{user.role}</div>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-rose-300 transition"
              aria-label="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      {/* Desktop fixed navy sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 lg:fixed lg:inset-y-0 lg:flex lg:flex-col">
        {sidebarContent}
      </aside>

      {/* Mobile slide-over drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', stiffness: 360, damping: 32 }}
              className="fixed inset-y-0 left-0 w-64 shadow-2xl"
            >
              {sidebarContent}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur-md dark:border-slate-800 dark:bg-navy-900/85 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-navy-800 lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">
              {NAV_ITEMS.find((n) => n.id === activePage)?.label}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={toggleTheme}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-800 dark:text-slate-200 dark:hover:bg-navy-700 transition"
              aria-label="Toggle color theme"
            >
              {theme === 'light' ? <Moon className="h-4 w-4 text-violet-600" /> : <Sun className="h-4 w-4 text-amber-400" />}
              <span className="hidden sm:inline">{theme === 'light' ? 'Dark' : 'Light'}</span>
            </button>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 dark:border-slate-700 dark:text-slate-300 dark:hover:border-rose-900 dark:hover:bg-rose-950/40 dark:hover:text-rose-300 transition"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1380px] flex-1 p-4 sm:p-6 lg:p-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={activePage}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
            >
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
};
