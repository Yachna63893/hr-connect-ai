import React from 'react';

export const BrandLogo: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div className="flex items-center gap-3">
    <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 via-indigo-600 to-violet-800 shadow-lg shadow-violet-900/40 ring-1 ring-white/20">
      <svg viewBox="0 0 24 24" className="h-5 w-5 text-white" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M19 8v6M22 11h-6" />
      </svg>
    </div>
    {!compact && (
      <div className="min-w-0 leading-tight">
        <div className="truncate text-[15px] font-bold tracking-tight text-white">HR Connect AI</div>
        <div className="truncate text-[10.5px] font-medium uppercase tracking-wider text-violet-300">
          CRM &amp; Automation
        </div>
      </div>
    )}
  </div>
);
