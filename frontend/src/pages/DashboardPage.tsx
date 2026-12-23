import React, { useEffect, useState } from 'react';
import {
  Users,
  CalendarDays,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Bell,
  FileText,
  Sparkles,
  ArrowRight,
  Check,
} from 'lucide-react';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { apiRequest } from '../lib/api';
import type { DashboardData } from '../types';
import { KpiCard, PageLoader, PriorityBadge, StatusBadge, EmptyState } from '../components/UI';
import type { PageId } from '../components/Layout';

const TASK_COLORS: Record<string, string> = {
  Completed: '#059669',
  Pending: '#7C3AED',
  'In Progress': '#2563EB',
  Overdue: '#DC2626',
};

const DEPT_COLORS = ['#0F172A', '#6D28D9', '#4F46E5', '#7C3AED', '#334155', '#6366F1', '#8B5CF6'];

export const DashboardPage: React.FC<{
  onNavigate: (page: PageId) => void;
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ onNavigate, notify }) => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [briefing, setBriefing] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const [res, br] = await Promise.all([
        apiRequest<DashboardData>('/api/dashboard'),
        apiRequest<any>('/api/resolution/daily-briefing').catch(() => null),
      ]);
      setData(res);
      setBriefing(br);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const markDone = async (id: number, title: string) => {
    try {
      await apiRequest(`/api/tasks/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: 'Completed' }),
      });
      notify('success', `Marked "${title}" completed.`);
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Unable to update task.');
    }
  };

  if (loading) return <PageLoader label="Loading dashboard analytics..." />;
  if (!data) {
    return (
      <EmptyState
        icon={<AlertTriangle className="h-6 w-6" />}
        title="Dashboard unavailable"
        description="Could not fetch analytics from the server."
        action={<button onClick={load} className="btn-primary">Retry</button>}
      />
    );
  }

  const { metrics, charts, upcoming_tasks, recent_activity } = data;
  const donutData = charts.task_status.filter((s) => s.value > 0);

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="relative overflow-hidden rounded-2xl border-b-4 border-violet-600 bg-gradient-to-r from-navy-900 via-navy-800 to-indigo-950 p-6 text-white shadow-lg">
        <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-violet-600/25 blur-2xl" />
        <div className="relative z-10 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">HR Executive Dashboard</h1>
            <p className="mt-1 text-sm text-slate-300">
              Monitor employee relationships, AI meeting documentation, and upcoming HR commitments.
            </p>
          </div>
          <button
            onClick={() => onNavigate('assistant')}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-500 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-violet-900/40 hover:from-violet-500 hover:to-indigo-400 transition"
          >
            <Sparkles className="h-4 w-4" />
            New AI Meeting Note
          </button>
        </div>
      </div>

      {/* Today's HR Briefing (AI Resolution Center Integration) */}
      {briefing && (
        <div className="card space-y-4 border-violet-200/80 bg-gradient-to-br from-violet-50/60 via-white to-indigo-50/40 p-5 dark:border-violet-900/60 dark:from-violet-950/20 dark:via-navy-900 dark:to-navy-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Today&apos;s HR Briefing
              </h2>
              <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">{briefing.summary}</p>
            </div>
            <button onClick={() => onNavigate('resolution')} className="btn-primary px-3 py-1.5 text-xs">
              Open Resolution Center <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-8">
            {[
              ['Critical Issues', briefing.stats.critical_issues, 'resolution', 'text-rose-700'],
              ['Pending Approvals', briefing.stats.pending_approvals, 'followups', 'text-amber-700'],
              ['Overdue', briefing.stats.overdue_commitments, 'followups', 'text-red-700'],
              ['Today Meetings', briefing.stats.today_meetings, 'assistant', 'text-indigo-700'],
              ['Follow-ups', briefing.stats.pending_followups, 'followups', 'text-violet-700'],
              ['Blocked Depts', briefing.stats.blocked_departments, 'resolution', 'text-orange-700'],
              ['Due Soon', briefing.stats.upcoming_deadlines, 'followups', 'text-blue-700'],
              ['Resolved', briefing.stats.recently_resolved, 'resolution', 'text-emerald-700'],
            ].map(([lbl, val, target, color]) => (
              <button
                key={String(lbl)}
                onClick={() => onNavigate(target as PageId)}
                className="rounded-xl border border-slate-200/80 bg-white p-2.5 text-left transition hover:border-violet-400 hover:shadow-sm dark:border-slate-800 dark:bg-navy-900"
              >
                <div className={`text-lg font-extrabold ${color} dark:text-white`}>{val}</div>
                <div className="text-[10.5px] font-semibold text-slate-500">{lbl}</div>
              </button>
            ))}
          </div>
          {briefing.top_actions?.length > 0 && (
            <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
              {briefing.top_actions.map((a: any, i: number) => (
                <button
                  key={i}
                  onClick={() => onNavigate('resolution')}
                  className="rounded-xl border border-violet-200 bg-white px-3 py-2 text-left text-xs transition hover:border-violet-500 dark:border-violet-900 dark:bg-navy-900"
                >
                  <span className="font-mono font-bold text-violet-700 dark:text-violet-300">{a.issue_code}</span>{' '}
                  <span className="font-semibold text-slate-900 dark:text-white">{a.title}</span>
                  <div className="mt-0.5 truncate text-[11px] text-slate-500">{a.action}</div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Deadline Alert */}
      {metrics.overdue_tasks > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900/70 dark:bg-red-950/40 dark:text-red-200">
          <div className="flex items-center gap-2.5 font-medium">
            <AlertTriangle className="h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
            <span>
              <strong>{metrics.overdue_tasks} overdue follow-up task(s)</strong> need immediate HR action.
            </span>
          </div>
          <button
            onClick={() => onNavigate('followups')}
            className="inline-flex items-center gap-1 text-xs font-bold text-red-700 hover:underline dark:text-red-300"
          >
            Review Tracker <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard
          label="Total Employees"
          value={metrics.total_employees}
          subtitle={`${metrics.active_employees} active records`}
          icon={<Users className="h-5 w-5" />}
          accentClass="from-navy-900 to-slate-600"
          iconBgClass="bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-200"
          delay={0}
        />
        <KpiCard
          label="Total Meetings"
          value={metrics.total_meetings}
          subtitle={`${metrics.total_documents} docs saved`}
          icon={<CalendarDays className="h-5 w-5" />}
          accentClass="from-indigo-600 to-blue-500"
          iconBgClass="bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
          delay={0.05}
        />
        <KpiCard
          label="Pending Follow-ups"
          value={metrics.pending_followups}
          subtitle={`${metrics.overdue_tasks} overdue`}
          icon={<Clock className="h-5 w-5" />}
          accentClass="from-violet-600 to-purple-500"
          delay={0.1}
        />
        <KpiCard
          label="Completed Tasks"
          value={metrics.completed_tasks}
          subtitle="Action items closed"
          icon={<CheckCircle2 className="h-5 w-5" />}
          accentClass="from-emerald-600 to-teal-500"
          iconBgClass="bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
          delay={0.15}
        />
        <KpiCard
          label="Upcoming Deadlines"
          value={metrics.upcoming_deadlines}
          subtitle="Due in next 7 days"
          icon={<Bell className="h-5 w-5" />}
          accentClass={metrics.overdue_tasks > 0 ? 'from-rose-600 to-red-500' : 'from-amber-500 to-orange-500'}
          iconBgClass="bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
          delay={0.2}
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Meeting Activity Trend
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.meeting_trends}>
                <defs>
                  <linearGradient id="violetFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#7C3AED" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#7C3AED" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" strokeOpacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: '1px solid #6D28D9',
                    borderRadius: '10px',
                    color: '#fff',
                    fontSize: '12px',
                  }}
                />
                <Area type="monotone" dataKey="count" stroke="#6D28D9" strokeWidth={2.5} fill="url(#violetFill)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5 lg:col-span-5">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Follow-up Task Breakdown
          </h2>
          <div className="h-64 w-full">
            {donutData.length === 0 ? (
              <EmptyState icon={<CheckCircle2 className="h-5 w-5" />} title="No tasks" description="Create tasks from meetings." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={donutData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={56}
                    outerRadius={86}
                    paddingAngle={3}
                  >
                    {donutData.map((entry) => (
                      <Cell key={entry.name} fill={TASK_COLORS[entry.name] || '#64748B'} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0F172A',
                      border: '1px solid #6D28D9',
                      borderRadius: '10px',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="card p-5">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Employees by Department
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.departments} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" strokeOpacity={0.2} horizontal={false} />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={105} tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: '1px solid #6D28D9',
                    borderRadius: '10px',
                    color: '#fff',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" radius={[0, 6, 6, 0]}>
                  {charts.departments.map((_, idx) => (
                    <Cell key={idx} fill={DEPT_COLORS[idx % DEPT_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Meetings by Category
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.meetings_by_type} margin={{ bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" strokeOpacity={0.2} vertical={false} />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 10.5, fill: '#64748B' }}
                  axisLine={false}
                  tickLine={false}
                  interval={0}
                  angle={-18}
                  textAnchor="end"
                />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: '1px solid #6D28D9',
                    borderRadius: '10px',
                    color: '#fff',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" fill="#6D28D9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Panels */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Priority &amp; Upcoming Deadlines
            </h2>
            <button
              onClick={() => onNavigate('followups')}
              className="text-xs font-semibold text-violet-700 hover:underline dark:text-violet-400"
            >
              View all
            </button>
          </div>
          {upcoming_tasks.length === 0 ? (
            <EmptyState
              icon={<CheckCircle2 className="h-5 w-5" />}
              title="All caught up!"
              description="No pending follow-up deadlines right now."
            />
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {upcoming_tasks.map((t) => (
                <div key={t.id} className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                        {t.title}
                      </span>
                      <StatusBadge status={t.status} isOverdue={t.is_overdue} />
                      <PriorityBadge priority={t.priority} />
                    </div>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      {t.employee_name} • Owner: <strong className="text-slate-700 dark:text-slate-200">{t.responsible_person}</strong> •{' '}
                      {t.due_date ? (
                        <span className={t.is_overdue ? 'font-semibold text-red-600 dark:text-red-400' : 'text-violet-700 dark:text-violet-400'}>
                          Due {t.due_date}
                        </span>
                      ) : (
                        <span>No deadline</span>
                      )}
                    </p>
                  </div>
                  <button
                    onClick={() => markDone(t.id, t.title)}
                    className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                  >
                    <Check className="h-3.5 w-3.5 text-emerald-600" />
                    Mark Done
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5 lg:col-span-5">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">Recent Activity</h2>
          {recent_activity.length === 0 ? (
            <EmptyState icon={<Clock className="h-5 w-5" />} title="No activity yet" description="New meetings and documents appear here." />
          ) : (
            <div className="space-y-3">
              {recent_activity.map((act, idx) => (
                <div key={idx} className="flex items-start gap-3">
                  <div
                    className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                      act.type === 'meeting'
                        ? 'bg-violet-100 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300'
                        : act.type === 'document'
                        ? 'bg-blue-100 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                        : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                    }`}
                  >
                    {act.type === 'meeting' ? (
                      <CalendarDays className="h-4 w-4" />
                    ) : act.type === 'document' ? (
                      <FileText className="h-4 w-4" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">{act.title}</p>
                    <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">{act.subtitle}</p>
                    <p className="text-[10.5px] text-slate-400">{act.timestamp}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
