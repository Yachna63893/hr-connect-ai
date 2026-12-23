import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  ArrowDown,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  FastForward,
  FileSearch,
  GitBranch,
  History,
  MessageSquare,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UserCheck,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  Cell,
  PieChart,
  Pie,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { apiRequest } from '../lib/api';
import { BRIEFING_DEPARTMENTS } from '../types';
import { EmptyState, KpiCard, Modal, PageLoader } from '../components/UI';
import type { PageId } from '../components/Layout';

const TABS = [
  'All Issues',
  'Critical Issues',
  'Dependency Map',
  'Recurring Issues',
  'Escalations',
  'Resolution History',
] as const;

type TabId = (typeof TABS)[number];

const STATUS_STYLE: Record<string, string> = {
  Detected: 'bg-slate-100 text-slate-700 ring-slate-300 dark:bg-slate-800 dark:text-slate-300',
  'Under Review': 'bg-indigo-100 text-indigo-800 ring-indigo-300 dark:bg-indigo-950/60 dark:text-indigo-300',
  Assigned: 'bg-blue-100 text-blue-800 ring-blue-300 dark:bg-blue-950/60 dark:text-blue-300',
  'In Progress': 'bg-sky-100 text-sky-800 ring-sky-300 dark:bg-sky-950/60 dark:text-sky-300',
  'Pending Verification': 'bg-violet-100 text-violet-800 ring-violet-300 dark:bg-violet-950/60 dark:text-violet-300',
  Blocked: 'bg-orange-100 text-orange-800 ring-orange-300 dark:bg-orange-950/60 dark:text-orange-300',
  Escalated: 'bg-rose-100 text-rose-800 ring-rose-300 dark:bg-rose-950/60 dark:text-rose-300',
  Overdue: 'bg-red-100 text-red-800 ring-red-300 dark:bg-red-950/60 dark:text-red-300',
  Resolved: 'bg-emerald-100 text-emerald-800 ring-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-300',
  Closed: 'bg-emerald-100 text-emerald-900 ring-emerald-400 dark:bg-emerald-950/70 dark:text-emerald-200',
  Reopened: 'bg-amber-100 text-amber-800 ring-amber-300 dark:bg-amber-950/60 dark:text-amber-300',
  Completed: 'bg-emerald-500 text-white ring-emerald-600',
  Pending: 'bg-amber-400 text-slate-900 ring-amber-500',
};

const NODE_STYLE: Record<string, string> = {
  Completed: 'border-emerald-500 bg-emerald-50 text-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200',
  Pending: 'border-amber-400 bg-amber-50 text-amber-900 dark:bg-amber-950/50 dark:text-amber-200',
  Overdue: 'border-red-500 bg-red-50 text-red-900 dark:bg-red-950/50 dark:text-red-200',
  Blocked: 'border-orange-500 bg-orange-50 text-orange-900 dark:bg-orange-950/50 dark:text-orange-200',
  'In Progress': 'border-blue-500 bg-blue-50 text-blue-900 dark:bg-blue-950/50 dark:text-blue-200',
};

const PRIO_COLORS: Record<string, string> = {
  Critical: '#DC2626',
  High: '#EA580C',
  Medium: '#7C3AED',
  Low: '#64748B',
};

export const ResolutionCenterPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
  onNavigate?: (page: PageId) => void;
  initialFilter?: string;
}> = ({ notify, onNavigate, initialFilter }) => {
  const [tab, setTab] = useState<TabId>(initialFilter === 'Critical' ? 'Critical Issues' : 'All Issues');
  const [includeDemo, setIncludeDemo] = useState(true);
  const [dash, setDash] = useState<any>(null);
  const [issuesResp, setIssuesResp] = useState<{ total: number; items: any[] }>({ total: 0, items: [] });
  const [deps, setDeps] = useState<any[]>([]);
  const [recurring, setRecurring] = useState<any[]>([]);
  const [escData, setEscData] = useState<any>({ rules: [], history: [], notifications: [] });
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Filters
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState(initialFilter || 'All');
  const [prioFilter, setPrioFilter] = useState('All');
  const [deptFilter, setDeptFilter] = useState('All');
  const [sortBy, setSortBy] = useState('impact');
  const [page, setPage] = useState(1);

  // Time simulator
  const [simDays, setSimDays] = useState(7);

  // Modals
  const [detail, setDetail] = useState<any>(null);
  const [selectedNode, setSelectedNode] = useState<any>(null);
  const [commentText, setCommentText] = useState('');
  const [resolveRemarks, setResolveRemarks] = useState('');
  const [resolveOpen, setResolveOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [assignForm, setAssignForm] = useState({ assigned_person: '', responsible_department: 'HR', due_date: '' });
  const [planDraft, setPlanDraft] = useState<any>(null);

  const loadAll = async () => {
    try {
      const qs = new URLSearchParams({
        include_demo: String(includeDemo),
        search,
        status: tab === 'Critical Issues' ? 'Critical' : statusFilter,
        priority: prioFilter,
        department: deptFilter,
        sort_by: sortBy,
        page: String(page),
        page_size: '15',
      });
      const [d, iss, dp, rec, esc, hist] = await Promise.all([
        apiRequest<any>(`/api/resolution/dashboard?include_demo=${includeDemo}`),
        apiRequest<any>(`/api/resolution/issues?${qs.toString()}`),
        apiRequest<any[]>('/api/resolution/dependencies'),
        apiRequest<any[]>('/api/resolution/recurring'),
        apiRequest<any>('/api/resolution/escalations'),
        apiRequest<any[]>('/api/resolution/history'),
      ]);
      setDash(d);
      setIssuesResp(iss);
      setDeps(dp);
      setRecurring(rec);
      setEscData(esc);
      setHistoryList(hist);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load AI Resolution Center.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(loadAll, 150);
    return () => clearTimeout(t);
  }, [tab, includeDemo, search, statusFilter, prioFilter, deptFilter, sortBy, page]);

  const openIssue = async (id: number) => {
    try {
      const res = await apiRequest<any>(`/api/resolution/issues/${id}`);
      setDetail(res);
      setAssignForm({
        assigned_person: res.issue.assigned_person === 'Unassigned' ? '' : res.issue.assigned_person,
        responsible_department: res.issue.responsible_department,
        due_date: res.issue.due_date || '',
      });
      setPlanDraft(res.action_plans?.[0] && !res.action_plans[0].approved ? res.action_plans[0] : null);
    } catch (err: any) {
      notify('error', err?.message || 'Could not load issue details.');
    }
  };

  const handleDetect = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>('/api/resolution/detect', { method: 'POST' });
      notify('success', res.message);
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Detection failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleDemoSetup = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>('/api/resolution/demo/setup', { method: 'POST' });
      notify('success', res.message);
      await loadAll();
      if (res.issue_id) await openIssue(res.issue_id);
    } catch (err: any) {
      notify('error', err?.message || 'Could not load demo scenario.');
    } finally {
      setBusy(false);
    }
  };

  const handleDemoAdvance = async (action: string) => {
    setBusy(true);
    try {
      const res = await apiRequest<any>('/api/resolution/demo/advance', {
        method: 'POST',
        body: JSON.stringify({ action }),
      });
      notify('success', res.message);
      await loadAll();
      if (detail?.issue?.id && action !== 'reset') await openIssue(detail.issue.id);
      if (action === 'reset') setDetail(null);
    } catch (err: any) {
      notify('error', err?.message || 'Demo step failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSimulateEscalation = async (days: number) => {
    setBusy(true);
    try {
      const res = await apiRequest<any>('/api/resolution/escalations/evaluate', {
        method: 'POST',
        body: JSON.stringify({ simulated_days_offset: days }),
      });
      notify('success', res.message);
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Escalation evaluation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleIssueAction = async (fn: () => Promise<any>, okMsg: string) => {
    setBusy(true);
    try {
      await fn();
      notify('success', okMsg);
      await loadAll();
      if (detail?.issue?.id) await openIssue(detail.issue.id);
    } catch (err: any) {
      notify('error', err?.message || 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <PageLoader label="Loading AI Resolution Center..." />;

  const kpis = dash?.kpis || {};
  const charts = dash?.charts || {};

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="relative overflow-hidden rounded-2xl border-b-4 border-violet-600 bg-gradient-to-r from-navy-900 via-navy-800 to-indigo-950 p-6 text-white shadow-lg">
        <div className="relative z-10 flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <div className="mb-1 inline-flex items-center gap-1.5 rounded-full bg-violet-500/25 px-2.5 py-0.5 text-[10.5px] font-bold uppercase tracking-wider text-violet-200">
              <ShieldAlert className="h-3 w-3" /> Enterprise Accountability Engine
            </div>
            <h1 className="text-2xl font-bold tracking-tight">AI Resolution Center</h1>
            <p className="mt-1 text-sm text-slate-300">
              Detect blockers, analyze root causes, visualize dependencies, automate escalations &amp; close issues end-to-end.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={handleDetect} disabled={busy} className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-violet-500 transition">
              <Sparkles className="h-3.5 w-3.5" /> Scan &amp; Detect Blockers
            </button>
            <button onClick={() => handleSimulateEscalation(0)} disabled={busy} className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs font-semibold hover:bg-white/20 transition">
              <Bell className="h-3.5 w-3.5" /> Check Escalations
            </button>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs">
              <input type="checkbox" checked={includeDemo} onChange={(e) => setIncludeDemo(e.target.checked)} />
              Show Demo
            </label>
          </div>
        </div>
      </div>

      {/* Interactive 16-Step Demo Scenario Panel */}
      <div className="card border-violet-300/80 bg-gradient-to-r from-violet-50 via-white to-indigo-50 p-4 dark:border-violet-800 dark:from-violet-950/30 dark:via-navy-900 dark:to-indigo-950/30">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-violet-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">Demo Mode</span>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                HR Hiring (10/20) → Finance Budget (19/20) → Management Approval Workflow
              </h2>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {dash?.demo_active
                ? `Active at Step ${dash.demo_step}/16 • Isolated demo data (kept separate from production records).`
                : 'Load an isolated demo scenario to walk through detection, AI dependency, escalation simulation & closure.'}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {!dash?.demo_active ? (
              <button onClick={handleDemoSetup} disabled={busy} className="btn-primary px-3.5 py-2 text-xs">
                <Play className="h-3.5 w-3.5" /> Load Demo Scenario
              </button>
            ) : (
              <>
                <button onClick={() => openIssue(dash.demo_issue_id)} className="btn-secondary px-2.5 py-1.5 text-xs">Open Issue</button>
                <button onClick={() => handleDemoAdvance('verify_blocker')} disabled={busy} className="btn-secondary px-2.5 py-1.5 text-xs">5. Verify</button>
                <button onClick={() => handleDemoAdvance('simulate_escalation')} disabled={busy} className="btn-secondary px-2.5 py-1.5 text-xs">
                  <FastForward className="h-3 w-3" /> 10. Simulate +7d
                </button>
                <button onClick={() => handleDemoAdvance('approve_budget')} disabled={busy} className="btn-secondary px-2.5 py-1.5 text-xs">11. Approve Budget</button>
                <button onClick={() => handleDemoAdvance('release_budget')} disabled={busy} className="btn-secondary px-2.5 py-1.5 text-xs">12. Release Funds</button>
                <button onClick={() => handleDemoAdvance('confirm_and_close')} disabled={busy} className="btn-primary px-2.5 py-1.5 text-xs">15. Close</button>
                <button onClick={() => handleDemoAdvance('reset')} disabled={busy} className="btn-secondary px-2.5 py-1.5 text-xs text-rose-600">
                  <RotateCcw className="h-3 w-3" /> Reset
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-8">
        <KpiCard label="Total Issues" value={kpis.total_issues ?? 0} subtitle="Tracked" icon={<AlertOctagon className="h-4 w-4" />} />
        <KpiCard label="Critical" value={kpis.critical_issues ?? 0} subtitle="Open critical" icon={<ShieldAlert className="h-4 w-4" />} accentClass="from-rose-600 to-red-500" iconBgClass="bg-rose-50 text-rose-700" />
        <KpiCard label="Blocked" value={kpis.blocked_tasks ?? 0} subtitle="Waiting" icon={<AlertTriangle className="h-4 w-4" />} accentClass="from-orange-500 to-amber-500" iconBgClass="bg-orange-50 text-orange-700" />
        <KpiCard label="Overdue Appr." value={kpis.overdue_approvals ?? 0} subtitle="Approvals" icon={<Clock className="h-4 w-4" />} accentClass="from-red-600 to-rose-500" iconBgClass="bg-red-50 text-red-700" />
        <KpiCard label="Escalated" value={kpis.escalated_issues ?? 0} subtitle="Active esc." icon={<Bell className="h-4 w-4" />} accentClass="from-amber-500 to-orange-500" iconBgClass="bg-amber-50 text-amber-700" />
        <KpiCard label="Resolved" value={kpis.resolved_issues ?? 0} subtitle="Closed/Done" icon={<CheckCircle2 className="h-4 w-4" />} accentClass="from-emerald-600 to-teal-500" iconBgClass="bg-emerald-50 text-emerald-700" />
        <KpiCard label="Avg Res. Time" value={kpis.avg_resolution_days != null ? `${kpis.avg_resolution_days}d` : '—'} subtitle="Days" icon={<TrendingUp className="h-4 w-4" />} />
        <KpiCard label="Res. Rate" value={`${kpis.resolution_rate ?? 0}%`} subtitle="Completion" icon={<ShieldCheck className="h-4 w-4" />} accentClass="from-indigo-600 to-violet-600" />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="card p-4 lg:col-span-4">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">Issues by Department</h3>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.by_department || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="department" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#6D28D9" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card p-4 lg:col-span-4">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">Monthly Trends (Open vs Resolved)</h3>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_trends || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="open" fill="#EA580C" radius={[4, 4, 0, 0]} />
                <Bar dataKey="resolved" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card p-4 lg:col-span-4">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">Priority Distribution</h3>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={(charts.by_priority || []).filter((x: any) => x.count > 0)} dataKey="count" nameKey="priority" innerRadius={42} outerRadius={68} paddingAngle={3}>
                  {(charts.by_priority || []).filter((x: any) => x.count > 0).map((e: any) => (
                    <Cell key={e.priority} fill={PRIO_COLORS[e.priority] || '#64748B'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1.5 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-1.5 dark:border-slate-800 dark:bg-navy-900">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => { setTab(t); setPage(1); }}
            className={`whitespace-nowrap rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              tab === t
                ? 'bg-gradient-to-r from-violet-700 to-indigo-600 text-white shadow-sm'
                : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* ALL ISSUES & CRITICAL ISSUES */}
      {(tab === 'All Issues' || tab === 'Critical Issues') && (
        <div className="space-y-4">
          <div className="card grid grid-cols-1 gap-3 p-4 md:grid-cols-12">
            <div className="relative md:col-span-4">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search issue ID, title, owner..." className="input-field pl-9 py-2 text-xs" />
            </div>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field py-2 text-xs md:col-span-2">
              <option value="All">All Statuses</option>
              <option value="Blocked">Blocked</option>
              <option value="Escalated">Escalated</option>
              <option value="Detected">Detected</option>
              <option value="In Progress">In Progress</option>
              <option value="Pending Verification">Pending Verification</option>
              <option value="Resolved">Resolved / Closed</option>
            </select>
            <select value={prioFilter} onChange={(e) => setPrioFilter(e.target.value)} className="input-field py-2 text-xs md:col-span-2">
              <option value="All">All Priorities</option>
              <option value="Critical">Critical</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
            <select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} className="input-field py-2 text-xs md:col-span-2">
              <option value="All">All Depts</option>
              {BRIEFING_DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
            <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="input-field py-2 text-xs md:col-span-2">
              <option value="impact">Sort: Impact</option>
              <option value="delay">Sort: Oldest Blocked</option>
              <option value="recent">Sort: Recent</option>
            </select>
          </div>

          {issuesResp.items.length === 0 ? (
            <EmptyState
              icon={<Sparkles className="h-6 w-6" />}
              title="No issues detected yet"
              description="Click 'Scan & Detect Blockers' to analyze existing tasks, meetings & updates, or click 'Load Demo Scenario'."
              action={<button onClick={handleDetect} className="btn-primary text-xs">Scan &amp; Detect Blockers</button>}
            />
          ) : (
            <div className="space-y-3">
              {issuesResp.items.map((i) => (
                <div key={i.id} onClick={() => openIssue(i.id)} className="card cursor-pointer p-4 transition hover:border-violet-400 hover:shadow-md">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-bold text-violet-700 dark:text-violet-300">{i.issue_code}</span>
                        {i.is_demo && <span className="rounded bg-violet-600 px-1.5 py-0.5 text-[10px] font-bold text-white">DEMO</span>}
                        <span className={`rounded-full px-2 py-0.5 text-[10.5px] font-bold ring-1 ring-inset ${STATUS_STYLE[i.status] || STATUS_STYLE.Detected}`}>{i.status}</span>
                        <span className="rounded-full px-2 py-0.5 text-[10.5px] font-bold text-white" style={{ backgroundColor: PRIO_COLORS[i.priority] || '#64748B' }}>{i.priority}</span>
                        {i.escalation_level > 0 && <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[10px] font-bold text-rose-700">L{i.escalation_level} Escalated</span>}
                      </div>
                      <h3 className="text-sm font-bold text-slate-900 dark:text-white">{i.title}</h3>
                      <p className="text-xs text-slate-500">
                        {i.source_department} → <strong>{i.responsible_department}</strong> • Owner: <strong>{i.assigned_person}</strong> • Blocked {i.delay_days}d • Due: {i.due_date || 'Not set'}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1 text-right">
                      <div className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-bold text-slate-900 dark:bg-navy-800 dark:text-white">
                        Impact {i.impact_score}
                      </div>
                      {i.affected_employees_count != null && (
                        <span className="text-[11px] font-semibold text-rose-600">{i.affected_employees_count} affected</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
              {issuesResp.total > 15 && (
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Showing page {page} ({issuesResp.total} total)</span>
                  <div className="flex gap-2">
                    <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="btn-secondary px-3 py-1 text-xs">Prev</button>
                    <button disabled={page * 15 >= issuesResp.total} onClick={() => setPage((p) => p + 1)} className="btn-secondary px-3 py-1 text-xs">Next</button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* DEPENDENCY MAP */}
      {tab === 'Dependency Map' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Legend:</span>
            {['Completed', 'Pending', 'Overdue', 'Blocked', 'In Progress'].map((s) => (
              <span key={s} className={`rounded-full border px-2.5 py-0.5 font-semibold ${NODE_STYLE[s]}`}>{s}</span>
            ))}
          </div>
          {deps.length === 0 ? (
            <EmptyState
              icon={<GitBranch className="h-6 w-6" />}
              title="No dependency chains yet"
              description="Click 'Load Demo Scenario' above to inspect the full Management → Finance → HR → IT → Onboarding chain."
              action={<button onClick={handleDemoSetup} className="btn-primary text-xs">Load Demo Scenario</button>}
            />
          ) : (
            <div className="card p-6">
              <div className="mx-auto flex max-w-xl flex-col items-center space-y-2">
                {deps.map((d, idx) => (
                  <React.Fragment key={d.id}>
                    <button
                      onClick={() => setSelectedNode(d)}
                      className={`w-full rounded-2xl border-2 p-4 text-left shadow-sm transition hover:scale-[1.01] ${NODE_STYLE[d.status] || NODE_STYLE.Pending}`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-bold">{d.node_from}</span>
                        <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-[10.5px] font-bold text-slate-900">{d.status}</span>
                      </div>
                      <p className="mt-1 text-xs opacity-85">{d.node_from_dept} → {d.node_to} ({d.node_to_dept})</p>
                      <p className="mt-0.5 text-[11px] opacity-75">{d.description}</p>
                    </button>
                    {idx < deps.length - 1 && <ArrowDown className="h-5 w-5 text-slate-400" />}
                    {idx === deps.length - 1 && (
                      <>
                        <ArrowDown className="h-5 w-5 text-slate-400" />
                        <div className={`w-full rounded-2xl border-2 p-4 text-center ${d.status === 'Completed' ? NODE_STYLE.Completed : NODE_STYLE.Pending}`}>
                          <span className="text-sm font-bold">{d.node_to}</span>
                          <p className="text-xs opacity-80">{d.node_to_dept} (Final Outcome)</p>
                        </div>
                      </>
                    )}
                  </React.Fragment>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* RECURRING ISSUES */}
      {tab === 'Recurring Issues' && (
        <div className="space-y-3">
          {recurring.length === 0 ? (
            <EmptyState icon={<RefreshCw className="h-6 w-6" />} title="No recurring patterns yet" description="Load Monthly Briefing demo data or record multiple meetings to detect repeat issues." />
          ) : (
            recurring.map((r, i) => (
              <div key={i} className="card space-y-2 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">{r.title}</h3>
                  <span className="rounded-full bg-rose-100 px-3 py-0.5 text-xs font-bold text-rose-700">Occurred {r.frequency}×</span>
                </div>
                <p className="text-xs text-slate-500">
                  Departments: <strong>{r.departments}</strong> • First: {r.first_reported_date} • Last: {r.last_reported_date}
                </p>
                <p className="text-xs text-slate-700 dark:text-slate-300"><strong>Suggested Permanent Fix:</strong> {r.suggested_permanent_action}</p>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {r.occurrences.map((o: string, j: number) => (
                    <span key={j} className="rounded bg-slate-100 px-2 py-0.5 text-[10.5px] text-slate-600 dark:bg-navy-800 dark:text-slate-300">{o}</span>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* ESCALATIONS & TIME SIMULATOR */}
      {tab === 'Escalations' && (
        <div className="space-y-5">
          <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Demo Time Simulation (Escalation Testing)</h3>
              <p className="text-xs text-slate-500">Simulate future days to trigger reminders &amp; escalations immediately (in-app only, no real emails sent).</p>
            </div>
            <div className="flex items-center gap-2">
              <select value={simDays} onChange={(e) => setSimDays(Number(e.target.value))} className="input-field w-36 py-1.5 text-xs">
                <option value={1}>+1 Day</option>
                <option value={3}>+3 Days (L3)</option>
                <option value={5}>+5 Days (L4)</option>
                <option value={7}>+7 Days (Critical)</option>
              </select>
              <button onClick={() => handleSimulateEscalation(simDays)} disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
                <FastForward className="h-3.5 w-3.5" /> Run Simulation
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="card space-y-2.5 p-5">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Configured Escalation Rules</h3>
              {escData.rules.map((r: any) => (
                <div key={r.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                  <div>
                    <div className="font-bold text-slate-900 dark:text-white">L{r.level}: {r.name}</div>
                    <div className="text-slate-500">{r.action_label} → Notify: {r.notify_role}</div>
                  </div>
                  <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${r.enabled ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-500'}`}>
                    {r.enabled ? 'Active' : 'Off'}
                  </span>
                </div>
              ))}
            </div>

            <div className="card space-y-2.5 p-5">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Escalation History ({escData.history.length})</h3>
              {escData.history.length === 0 ? (
                <p className="text-xs text-slate-500">No escalations triggered yet.</p>
              ) : (
                escData.history.slice(0, 10).map((h: any) => (
                  <div key={h.id} className="rounded-xl border border-rose-200 bg-rose-50/60 p-3 text-xs dark:border-rose-900 dark:bg-rose-950/30">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-rose-800 dark:text-rose-300">{h.issue_code} • L{h.level} {h.rule_name}</span>
                      {h.simulated && <span className="rounded bg-violet-600 px-1.5 py-0.5 text-[9.5px] font-bold text-white">SIM</span>}
                    </div>
                    <p className="mt-1 text-slate-700 dark:text-slate-300">{h.message}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* RESOLUTION HISTORY */}
      {tab === 'Resolution History' && (
        <div className="space-y-3">
          {historyList.length === 0 ? (
            <EmptyState icon={<History className="h-6 w-6" />} title="No status transitions yet" description="Resolve or update issues to build the audit trail." />
          ) : (
            historyList.map((h) => (
              <div key={h.id} className="card p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-slate-900 dark:text-white">{h.issue_code} — {h.issue_title}</span>
                  <span className="text-slate-400">{h.created_at}</span>
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">
                  <strong>{h.from_status}</strong> → <strong className="text-emerald-600">{h.to_status}</strong> by {h.actor_name}
                </p>
                {h.remarks && <p className="mt-1 text-slate-500">Remarks: {h.remarks}</p>}
              </div>
            ))
          )}
        </div>
      )}

      {/* Node Detail Modal */}
      <Modal open={!!selectedNode} onClose={() => setSelectedNode(null)} title={selectedNode?.node_from || 'Dependency Node'} maxWidth="max-w-md">
        {selectedNode && (
          <div className="space-y-3 text-sm">
            <p><span className="font-semibold">Status:</span> <span className={`rounded-full border px-2 py-0.5 text-xs font-bold ${NODE_STYLE[selectedNode.status]}`}>{selectedNode.status}</span></p>
            <p><span className="font-semibold">Flow:</span> {selectedNode.node_from_dept} ({selectedNode.node_from}) → {selectedNode.node_to_dept} ({selectedNode.node_to})</p>
            <p className="text-xs text-slate-600 dark:text-slate-300">{selectedNode.description}</p>
            {selectedNode.upstream_issue_id && (
              <button onClick={() => { setSelectedNode(null); openIssue(selectedNode.upstream_issue_id); }} className="btn-primary w-full text-xs">
                Open Linked Issue Details
              </button>
            )}
          </div>
        )}
      </Modal>

      {/* Complete Issue Detail Modal */}
      <Modal
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail ? `${detail.issue.issue_code} — ${detail.issue.title}` : ''}
        subtitle={detail ? `${detail.issue.source_department} → ${detail.issue.responsible_department} • Owner: ${detail.issue.assigned_person}` : ''}
        maxWidth="max-w-4xl"
      >
        {detail && (
          <div className="space-y-5 text-xs">
            {/* Functional Action Buttons Row */}
            <div className="flex flex-wrap gap-2">
              <button onClick={() => handleIssueAction(() => apiRequest(`/api/resolution/issues/${detail.issue.id}/remind`, { method: 'POST' }), 'Reminder sent (in-app draft).')} className="btn-secondary px-3 py-1.5 text-xs">
                <Bell className="h-3.5 w-3.5" /> Send Reminder ({detail.issue.reminder_count})
              </button>
              <button onClick={() => setAssignOpen(true)} className="btn-secondary px-3 py-1.5 text-xs">
                <UserCheck className="h-3.5 w-3.5" /> Assign Owner
              </button>
              <button onClick={() => handleIssueAction(() => apiRequest(`/api/resolution/issues/${detail.issue.id}/escalate`, { method: 'POST' }), 'Issue escalated!')} className="btn-secondary px-3 py-1.5 text-xs text-rose-600">
                <AlertTriangle className="h-3.5 w-3.5" /> Escalate
              </button>
              <button onClick={() => { setDetail(null); onNavigate?.('briefings'); }} className="btn-secondary px-3 py-1.5 text-xs">
                <Calendar className="h-3.5 w-3.5" /> Schedule Meeting
              </button>
              <button
                onClick={async () => {
                  const p = await apiRequest<any>(`/api/resolution/issues/${detail.issue.id}/action-plan/generate`, { method: 'POST' });
                  setPlanDraft(p);
                  notify('success', 'Action plan generated! Review & approve below.');
                }}
                className="btn-primary px-3 py-1.5 text-xs"
              >
                <Sparkles className="h-3.5 w-3.5" /> Generate Action Plan
              </button>
              <button onClick={() => handleIssueAction(() => apiRequest(`/api/resolution/issues/${detail.issue.id}/analyze`, { method: 'POST' }), 'AI root cause updated.')} className="btn-secondary px-3 py-1.5 text-xs">
                <FileSearch className="h-3.5 w-3.5" /> Run AI Root Cause
              </button>
              {detail.issue.status !== 'Resolved' && detail.issue.status !== 'Closed' ? (
                <button onClick={() => setResolveOpen(true)} className="btn-primary bg-emerald-600 px-3 py-1.5 text-xs">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Mark Resolved
                </button>
              ) : (
                <button onClick={() => handleIssueAction(() => apiRequest(`/api/resolution/issues/${detail.issue.id}/status`, { method: 'POST', body: JSON.stringify({ status: 'Reopened', remarks: 'Reopened by HR' }) }), 'Issue reopened.')} className="btn-secondary px-3 py-1.5 text-xs">
                  <RotateCcw className="h-3.5 w-3.5" /> Reopen Issue
                </button>
              )}
            </div>

            {/* AI Root Cause & Business Impact */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-violet-200 bg-violet-50/60 p-4 dark:border-violet-800 dark:bg-violet-950/30">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-violet-800 dark:text-violet-300">AI Root Cause Analysis</span>
                  <span className="rounded bg-white px-2 py-0.5 text-[10px] font-bold text-slate-700">{detail.issue.ai_confidence || 'Pending'} Confidence</span>
                </div>
                <p className="mt-2 leading-relaxed text-slate-700 dark:text-slate-200">{detail.issue.ai_root_cause || 'Click "Run AI Root Cause" to analyze.'}</p>
                {detail.issue.ai_recommended_solution && <p className="mt-2 text-slate-600 dark:text-slate-300"><strong>Recommended:</strong> {detail.issue.ai_recommended_solution}</p>}
                {!detail.issue.hr_verified && detail.issue.ai_root_cause && (
                  <button onClick={() => handleIssueAction(() => apiRequest(`/api/resolution/issues/${detail.issue.id}/verify`, { method: 'POST' }), 'HR verified AI finding.')} className="btn-primary mt-3 px-3 py-1 text-[11px]">
                    <ShieldCheck className="h-3 w-3" /> Verify AI Finding (HR)
                  </button>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-navy-950/50">
                <span className="font-bold text-slate-900 dark:text-white">Business Impact Analysis</span>
                <div className="mt-2 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-lg bg-white p-2 dark:bg-navy-900"><div className="text-base font-extrabold">{detail.issue.affected_tasks_count}</div><div className="text-[10px] text-slate-500">Tasks</div></div>
                  <div className="rounded-lg bg-white p-2 dark:bg-navy-900"><div className="text-base font-extrabold">{detail.issue.affected_departments_count}</div><div className="text-[10px] text-slate-500">Depts</div></div>
                  <div className="rounded-lg bg-white p-2 dark:bg-navy-900"><div className="text-base font-extrabold">{detail.issue.affected_employees_count ?? '—'}</div><div className="text-[10px] text-slate-500">Affected</div></div>
                </div>
                <p className="mt-2 text-slate-600 dark:text-slate-300">{detail.issue.operational_impact}</p>
                <p className="mt-1 text-slate-500">{detail.issue.predicted_consequences}</p>
              </div>
            </div>

            {/* Editable Action Plan */}
            {planDraft && !planDraft.approved && (
              <div className="space-y-2 rounded-xl border border-emerald-300 bg-emerald-50/50 p-4 dark:border-emerald-800 dark:bg-emerald-950/20">
                <div className="font-bold text-emerald-900 dark:text-emerald-200">Draft Action Plan (Approving creates real Follow-up Tracker tasks)</div>
                {planDraft.items.map((it: any, idx: number) => (
                  <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                    <input className="input-field py-1.5 text-xs sm:col-span-5" value={it.title} onChange={(e) => {
                      const next = [...planDraft.items]; next[idx] = { ...it, title: e.target.value }; setPlanDraft({ ...planDraft, items: next });
                    }} />
                    <input className="input-field py-1.5 text-xs sm:col-span-2" value={it.department} onChange={(e) => {
                      const next = [...planDraft.items]; next[idx] = { ...it, department: e.target.value }; setPlanDraft({ ...planDraft, items: next });
                    }} />
                    <input className="input-field py-1.5 text-xs sm:col-span-3" value={it.owner_name} onChange={(e) => {
                      const next = [...planDraft.items]; next[idx] = { ...it, owner_name: e.target.value }; setPlanDraft({ ...planDraft, items: next });
                    }} />
                    <input type="date" className="input-field py-1.5 text-xs sm:col-span-2" value={it.due_date || ''} onChange={(e) => {
                      const next = [...planDraft.items]; next[idx] = { ...it, due_date: e.target.value }; setPlanDraft({ ...planDraft, items: next });
                    }} />
                  </div>
                ))}
                <button
                  onClick={() => handleIssueAction(async () => {
                    await apiRequest(`/api/resolution/action-plans/${planDraft.id}/approve`, {
                      method: 'POST',
                      body: JSON.stringify({ items: planDraft.items, expected_outcome: planDraft.expected_outcome }),
                    });
                    setPlanDraft(null);
                  }, 'Action plan approved & synced to Follow-up Tracker!')}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Create Follow-up Tasks
                </button>
              </div>
            )}

            {/* Evidence & Activity Timeline */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <h4 className="font-bold text-slate-900 dark:text-white">Supporting Evidence ({detail.evidence.length})</h4>
                {detail.evidence.map((ev: any) => (
                  <div key={ev.id} className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <div className="font-semibold">{ev.title}</div>
                    <div className="text-slate-500">{ev.content}</div>
                  </div>
                ))}
              </div>
              <div className="space-y-2">
                <h4 className="font-bold text-slate-900 dark:text-white">Activity Timeline ({detail.activities.length})</h4>
                <div className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
                  {detail.activities.map((a: any) => (
                    <div key={a.id} className="rounded-lg bg-slate-50 p-2 dark:bg-navy-950/60">
                      <span className="font-semibold">{a.action}</span> • <span className="text-slate-500">{a.actor_name} ({a.created_at})</span>
                      {a.details && <div className="text-slate-500">{a.details}</div>}
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Comments */}
            <div className="space-y-2">
              <h4 className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                <MessageSquare className="h-3.5 w-3.5" /> Comments ({detail.comments.length})
              </h4>
              <div className="flex gap-2">
                <input value={commentText} onChange={(e) => setCommentText(e.target.value)} placeholder="Add update or comment..." className="input-field py-2 text-xs" />
                <button
                  onClick={() => {
                    if (!commentText.trim()) return;
                    handleIssueAction(async () => {
                      await apiRequest(`/api/resolution/issues/${detail.issue.id}/comments`, { method: 'POST', body: JSON.stringify({ content: commentText }) });
                      setCommentText('');
                    }, 'Comment posted.');
                  }}
                  className="btn-secondary px-3 text-xs"
                >
                  Post
                </button>
              </div>
              {detail.comments.map((c: any) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                  <span className="font-semibold">{c.author_name}</span> <span className="text-slate-400">({c.created_at})</span>: {c.content}
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>

      {/* Assign Owner Modal */}
      <Modal open={assignOpen} onClose={() => setAssignOpen(false)} title="Assign Issue Owner" maxWidth="max-w-md">
        <div className="space-y-3">
          <input className="input-field" placeholder="Assigned person name" value={assignForm.assigned_person} onChange={(e) => setAssignForm({ ...assignForm, assigned_person: e.target.value })} />
          <select className="input-field" value={assignForm.responsible_department} onChange={(e) => setAssignForm({ ...assignForm, responsible_department: e.target.value })}>
            {BRIEFING_DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
          <input type="date" className="input-field" value={assignForm.due_date} onChange={(e) => setAssignForm({ ...assignForm, due_date: e.target.value })} />
          <button
            onClick={() => handleIssueAction(async () => {
              await apiRequest(`/api/resolution/issues/${detail.issue.id}/assign`, { method: 'POST', body: JSON.stringify(assignForm) });
              setAssignOpen(false);
            }, 'Owner assigned!')}
            className="btn-primary w-full"
          >
            Save Assignment
          </button>
        </div>
      </Modal>

      {/* Resolve Remarks Modal */}
      <Modal open={resolveOpen} onClose={() => setResolveOpen(false)} title="Mark Issue Resolved" subtitle="Resolution remarks are required for audit trail." maxWidth="max-w-md">
        <div className="space-y-3">
          <textarea rows={3} className="input-field" placeholder="Enter resolution remarks and evidence summary..." value={resolveRemarks} onChange={(e) => setResolveRemarks(e.target.value)} />
          <button
            onClick={() => handleIssueAction(async () => {
              await apiRequest(`/api/resolution/issues/${detail.issue.id}/status`, { method: 'POST', body: JSON.stringify({ status: 'Resolved', remarks: resolveRemarks }) });
              setResolveOpen(false);
              setResolveRemarks('');
            }, 'Issue marked resolved!')}
            className="btn-primary w-full"
          >
            Confirm Resolution
          </button>
        </div>
      </Modal>
    </div>
  );
};
