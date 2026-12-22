import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, CheckCircle2, AlertCircle } from 'lucide-react';

const AVATAR_GRADIENTS = [
  'from-violet-600 to-indigo-600',
  'from-slate-800 to-indigo-700',
  'from-fuchsia-600 to-violet-600',
  'from-indigo-600 to-blue-600',
  'from-emerald-600 to-teal-600',
  'from-rose-600 to-pink-600',
];

function getInitials(name: string): string {
  const parts = (name || 'HR').trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function getGradient(name: string): string {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) % AVATAR_GRADIENTS.length;
  return AVATAR_GRADIENTS[Math.abs(hash) % AVATAR_GRADIENTS.length];
}

export const Avatar: React.FC<{ name: string; size?: 'sm' | 'md' | 'lg' }> = ({ name, size = 'md' }) => {
  const dims =
    size === 'sm' ? 'h-8 w-8 text-xs' : size === 'lg' ? 'h-12 w-12 text-base' : 'h-10 w-10 text-sm';
  return (
    <div
      className={`${dims} ${getGradient(name)} shrink-0 rounded-xl bg-gradient-to-br flex items-center justify-center font-bold text-white shadow-sm`}
      aria-hidden="true"
    >
      {getInitials(name)}
    </div>
  );
};

export const StatusBadge: React.FC<{ status: string; isOverdue?: boolean }> = ({ status, isOverdue }) => {
  const label = isOverdue && status !== 'Completed' ? 'Overdue' : status;
  const styles: Record<string, string> = {
    Overdue: 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300 ring-red-200 dark:ring-red-900',
    Completed: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 ring-emerald-200 dark:ring-emerald-900',
    Pending: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 ring-amber-200 dark:ring-amber-900',
    'In Progress': 'bg-blue-100 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300 ring-blue-200 dark:ring-blue-900',
    Active: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 ring-emerald-200 dark:ring-emerald-900',
    'On Leave': 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 ring-amber-200 dark:ring-amber-900',
    Inactive: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300 ring-slate-200 dark:ring-slate-700',
    Approved: 'bg-violet-100 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300 ring-violet-200 dark:ring-violet-900',
  };
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${styles[label] || styles.Inactive}`}>
      {label}
    </span>
  );
};

export const PriorityBadge: React.FC<{ priority: string }> = ({ priority }) => {
  const styles: Record<string, string> = {
    High: 'bg-red-50 text-red-700 dark:bg-red-950/50 dark:text-red-300 ring-red-200/80 dark:ring-red-900',
    Medium: 'bg-violet-50 text-violet-700 dark:bg-violet-950/50 dark:text-violet-300 ring-violet-200/80 dark:ring-violet-900',
    Low: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300 ring-slate-200 dark:ring-slate-700',
  };
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${styles[priority] || styles.Low}`}>
      {priority}
    </span>
  );
};

export const SentimentBadge: React.FC<{ sentiment: string }> = ({ sentiment }) => {
  const styles: Record<string, string> = {
    Positive: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 ring-emerald-200 dark:ring-emerald-900',
    Neutral: 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300 ring-indigo-200 dark:ring-indigo-900',
    'Needs Attention': 'bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300 ring-rose-200 dark:ring-rose-900',
  };
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${styles[sentiment] || styles.Neutral}`}>
      {sentiment}
    </span>
  );
};

export const KpiCard: React.FC<{
  label: string;
  value: number | string;
  subtitle: string;
  icon: React.ReactNode;
  accentClass?: string;
  iconBgClass?: string;
  delay?: number;
}> = ({
  label,
  value,
  subtitle,
  icon,
  accentClass = 'from-violet-600 to-indigo-600',
  iconBgClass = 'bg-violet-50 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300',
  delay = 0,
}) => (
  <motion.div
    initial={{ opacity: 0, y: 12 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.28, delay }}
    whileHover={{ y: -2 }}
    className="card relative overflow-hidden p-5 transition-shadow hover:shadow-md"
  >
    <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${accentClass}`} />
    <div className="flex items-start justify-between gap-2">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {label}
        </p>
        <p className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          {value}
        </p>
        <p className="mt-1 text-xs font-medium text-slate-500 dark:text-slate-400">{subtitle}</p>
      </div>
      <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${iconBgClass}`}>
        {icon}
      </div>
    </div>
  </motion.div>
);

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 bg-slate-50/50 dark:bg-navy-900/40 px-6 py-12 text-center">
    <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-100 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300">
      {icon}
    </div>
    <h3 className="text-sm font-semibold text-slate-900 dark:text-white">{title}</h3>
    <p className="mt-1 max-w-sm text-xs text-slate-500 dark:text-slate-400">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}> = ({ open, onClose, title, subtitle, children, maxWidth = 'max-w-xl' }) => (
  <AnimatePresence>
    {open && (
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
        />
        <motion.div
          initial={{ opacity: 0, scale: 0.96, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.96, y: 12 }}
          transition={{ duration: 0.18 }}
          className={`relative z-10 w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 p-6 shadow-2xl`}
        >
          <div className="mb-5 flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">{title}</h2>
              {subtitle && <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
            </div>
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-navy-800 dark:hover:text-slate-200"
              aria-label="Close modal"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          {children}
        </motion.div>
      </div>
    )}
  </AnimatePresence>
);

export const Toast: React.FC<{
  message: { type: 'success' | 'error'; text: string } | null;
  onDismiss: () => void;
}> = ({ message, onDismiss }) => (
  <AnimatePresence>
    {message && (
      <motion.div
        initial={{ opacity: 0, y: 20, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: 16, scale: 0.96 }}
        className={`fixed bottom-5 right-5 z-[60] flex max-w-md items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium shadow-xl ${
          message.type === 'success'
            ? 'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
            : 'border-red-200 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950 dark:text-red-200'
        }`}
      >
        {message.type === 'success' ? (
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
        ) : (
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
        )}
        <span className="flex-1">{message.text}</span>
        <button onClick={onDismiss} className="opacity-60 hover:opacity-100" aria-label="Dismiss notification">
          <X className="h-4 w-4" />
        </button>
      </motion.div>
    )}
  </AnimatePresence>
);

export const PageLoader: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div className="flex min-h-[260px] flex-col items-center justify-center gap-3 text-slate-500 dark:text-slate-400">
    <div className="h-8 w-8 animate-spin rounded-full border-2 border-violet-200 border-t-violet-700 dark:border-slate-700 dark:border-t-violet-400" />
    <span className="text-sm font-medium">{label}</span>
  </div>
);
