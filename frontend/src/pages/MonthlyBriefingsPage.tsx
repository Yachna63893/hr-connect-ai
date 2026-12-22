import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Bell,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Database,
  FileDown,
  GitBranch,
  Layers,
  ListChecks,
  Mail,
  Plus,
  Presentation,
  Send,
  Sliders,
  Sparkles,
  Trash2,
  Users,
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
import { apiRequest, downloadApiFile } from '../lib/api';
import { BRIEFING_DEPARTMENTS } from '../types';
import { Avatar, EmptyState, KpiCard, Modal, PageLoader, PriorityBadge, StatusBadge } from '../components/UI';

const TABS = [
  'Overview',
  'Stakeholders',
  'Collect Updates',
  'AI Insights',
  'Dependencies',
  'Meeting Agenda',
  'Reports & PPT',
  'Action Tracker',
] as const;

type TabId = (typeof TABS)[number];

const RAG_BADGE: Record<string, string> = {
  GREEN: 'bg-emerald-100 text-emerald-800 ring-emerald-300 dark:bg-emerald-950/70 dark:text-emerald-300 dark:ring-emerald-800',
  YELLOW: 'bg-amber-100 text-amber-800 ring-amber-300 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-800',
  RED: 'bg-rose-100 text-rose-800 ring-rose-300 dark:bg-rose-950/70 dark:text-rose-300 dark:ring-rose-800',
  UNCLASSIFIED: 'bg-slate-100 text-slate-700 ring-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700',
};

const RAG_BAR_COLOR: Record<string, string> = {
  GREEN: '#059669',
  YELLOW: '#D97706',
  RED: '#DC2626',
  UNCLASSIFIED: '#64748B',
};

export const MonthlyBriefingsPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ notify }) => {
  const [tab, setTab] = useState<TabId>('Overview');
  const [cycles, setCycles] = useState<any[]>([]);
  const [selectedMonth, setSelectedMonth] = useState<string>('');
  const [overview, setOverview] = useState<any>(null);
  const [stakeholders, setStakeholders] = useState<any[]>([]);
  const [dependencies, setDependencies] = useState<any[]>([]);
  const [actions, setActions] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Modals
  const [notifOpen, setNotifOpen] = useState(false);
  const [cycleModalOpen, setCycleModalOpen] = useState(false);
  const [newCycle, setNewCycle] = useState({
    reporting_month: new Date().toISOString().slice(0, 7),
    title: 'Monthly Stakeholder Review',
    submission_deadline: new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10),
    green_threshold: 90,
    yellow_threshold: 70,
  });

  // Stakeholder modal
  const [sModalOpen, setSModalOpen] = useState(false);
  const [sForm, setSForm] = useState({
    name: '',
    email: '',
    department: BRIEFING_DEPARTMENTS[0],
    designation: '',
    is_representative: true,
    selected_for_meeting: true,
  });

  // Update collection form
  const [uStakeholderId, setUStakeholderId] = useState<number | ''>('');
  const [uForm, setUForm] = useState({
    monthly_targets: '',
    target_value: '',
    actual_value: '',
    metric_unit: '%',
    actual_achievements: '',
    key_accomplishments: '',
    pending_work: '',
    challenges_blockers: '',
    has_critical_blocker: false,
    dependencies_text: '',
    resources_required: '',
    decisions_required: '',
    next_month_goals: '',
    manual_rag_override: '',
    override_reason: '',
  });

  // Dependency add form
  const [depForm, setDepForm] = useState({
    blocked_department: 'HR',
    responsible_department: 'Finance',
    description: '',
    responsible_stakeholder: '',
    expected_resolution_date: '',
  });

  // Agenda editable state
  const [agendaDraft, setAgendaDraft] = useState<any>(null);
  const [meetingDt, setMeetingDt] = useState('');
  const [meetingLoc, setMeetingLoc] = useState('');

  // Post-meeting notes & AI MOM draft
  const [postNotes, setPostNotes] = useState('');
  const [postDraft, setPostDraft] = useState<any>(null);

  const loadAll = async (monthOverride?: string) => {
    try {
      const cycList = await apiRequest<any[]>('/api/briefings/cycles');
      setCycles(cycList);
      const targetMonth = monthOverride ?? (selectedMonth || cycList[0]?.reporting_month || '');
      if (targetMonth && targetMonth !== selectedMonth) setSelectedMonth(targetMonth);

      const qs = targetMonth ? `?month=${encodeURIComponent(targetMonth)}` : '';
      const [ov, st, deps, acts, notifs] = await Promise.all([
        apiRequest<any>(`/api/briefings/overview${qs}`),
        apiRequest<any[]>(`/api/briefings/stakeholders${qs}`),
        apiRequest<any[]>(`/api/briefings/dependencies${qs}`),
        apiRequest<any[]>(`/api/briefings/actions${qs}`),
        apiRequest<any[]>('/api/briefings/notifications'),
      ]);
      setOverview(ov);
      setStakeholders(st);
      setDependencies(deps);
      setActions(acts);
      setNotifications(notifs);

      if (ov?.cycle) {
        setAgendaDraft(ov.cycle.agenda?.topics ? ov.cycle.agenda : null);
        setMeetingDt(ov.cycle.meeting_datetime || '');
        setMeetingLoc(ov.cycle.meeting_location || 'Executive Boardroom / Zoom');
        setPostNotes(ov.cycle.post_meeting_notes || '');
      }
      if (!uStakeholderId && st.length > 0) setUStakeholderId(st[0].id);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load Monthly Briefings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  // Sync update editor when stakeholder or month changes
  useEffect(() => {
    if (!uStakeholderId || !overview?.updates) return;
    const found = overview.updates.find((u: any) => u.stakeholder_id === Number(uStakeholderId));
    if (found) {
      setUForm({
        monthly_targets: found.monthly_targets || '',
        target_value: found.target_value ?? '',
        actual_value: found.actual_value ?? '',
        metric_unit: found.metric_unit || '%',
        actual_achievements: found.actual_achievements || '',
        key_accomplishments: found.key_accomplishments || '',
        pending_work: found.pending_work || '',
        challenges_blockers: found.challenges_blockers || '',
        has_critical_blocker: !!found.has_critical_blocker,
        dependencies_text: found.dependencies_text || '',
        resources_required: found.resources_required || '',
        decisions_required: found.decisions_required || '',
        next_month_goals: found.next_month_goals || '',
        manual_rag_override: found.manual_rag_override || '',
        override_reason: found.override_reason || '',
      });
    }
  }, [uStakeholderId, overview]);

  const handleLoadDemo = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>('/api/briefings/demo/load', { method: 'POST' });
      notify('success', res.message || 'Demo data loaded.');
      await loadAll('2026-12');
    } catch (err: any) {
      notify('error', err?.message || 'Could not load demo data.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreateCycle = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/api/briefings/cycles', { method: 'POST', body: JSON.stringify(newCycle) });
      notify('success', `Created briefing cycle ${newCycle.reporting_month}.`);
      setCycleModalOpen(false);
      await loadAll(newCycle.reporting_month);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to create cycle.');
    }
  };

  const handleSaveThresholds = async () => {
    if (!overview?.cycle) return;
    try {
      await apiRequest(`/api/briefings/cycles/${overview.cycle.reporting_month}`, {
        method: 'PATCH',
        body: JSON.stringify({
          green_threshold: Number(overview.cycle.green_threshold),
          yellow_threshold: Number(overview.cycle.yellow_threshold),
        }),
      });
      notify('success', 'Updated RAG classification thresholds.');
      await loadAll(overview.cycle.reporting_month);
    } catch (err: any) {
      notify('error', err?.message || 'Invalid thresholds.');
    }
  };

  const handleAddStakeholder = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/api/briefings/stakeholders', { method: 'POST', body: JSON.stringify(sForm) });
      notify('success', `Added stakeholder ${sForm.name}.`);
      setSModalOpen(false);
      setSForm({ name: '', email: '', department: BRIEFING_DEPARTMENTS[0], designation: '', is_representative: true, selected_for_meeting: true });
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Could not add stakeholder.');
    }
  };

  const handleSaveUpdate = async (submissionStatus: 'Draft' | 'Submitted') => {
    if (!uStakeholderId || !selectedMonth) return;
    setBusy(true);
    try {
      await apiRequest('/api/briefings/updates', {
        method: 'POST',
        body: JSON.stringify({
          stakeholder_id: Number(uStakeholderId),
          reporting_month: selectedMonth,
          ...uForm,
          target_value: uForm.target_value === '' ? null : Number(uForm.target_value),
          actual_value: uForm.actual_value === '' ? null : Number(uForm.actual_value),
          manual_rag_override: uForm.manual_rag_override || null,
          submission_status: submissionStatus,
        }),
      });
      notify('success', submissionStatus === 'Submitted' ? 'Department update submitted & classified!' : 'Draft saved.');
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Could not save update.');
    } finally {
      setBusy(false);
    }
  };

  const handleConsolidate = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>(`/api/briefings/consolidate?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
      });
      notify('success', `Consolidated reports (${res.consolidation.ai_source}). Detected ${res.new_suggested_dependencies} new dependency item(s).`);
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Consolidation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateAgenda = async () => {
    setBusy(true);
    try {
      const ag = await apiRequest<any>(`/api/briefings/agenda/generate?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
      });
      setAgendaDraft(ag);
      notify('success', 'Exception-based meeting agenda generated!');
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Failed to generate agenda.');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAgenda = async (approved: boolean) => {
    if (!agendaDraft) return;
    setBusy(true);
    try {
      await apiRequest(`/api/briefings/agenda?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'PUT',
        body: JSON.stringify({
          ...agendaDraft,
          meeting_datetime: meetingDt,
          approved,
        }),
      });
      await apiRequest(`/api/briefings/cycles/${selectedMonth}`, {
        method: 'PATCH',
        body: JSON.stringify({ meeting_datetime: meetingDt, meeting_location: meetingLoc }),
      });
      notify('success', approved ? 'Meeting agenda approved & published!' : 'Agenda draft saved.');
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Could not save agenda.');
    } finally {
      setBusy(false);
    }
  };

  const handleAnalyzePostMeeting = async () => {
    if (postNotes.trim().length < 5) {
      notify('error', 'Enter final meeting discussion notes first.');
      return;
    }
    setBusy(true);
    try {
      const res = await apiRequest<any>(`/api/briefings/post-meeting/analyze?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
        body: JSON.stringify({ notes: postNotes }),
      });
      setPostDraft(res);
      notify('success', 'Generated Minutes of Meeting & action items. Review and approve below.');
    } catch (err: any) {
      notify('error', err?.message || 'Could not analyze post-meeting notes.');
    } finally {
      setBusy(false);
    }
  };

  const handleApprovePostMeeting = async () => {
    if (!postDraft) return;
    setBusy(true);
    try {
      const res = await apiRequest<any>(`/api/briefings/post-meeting/approve?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
        body: JSON.stringify({ notes: postNotes, ...postDraft }),
      });
      notify('success', res.message || 'Approved & synced to Follow-up Tracker!');
      setPostDraft(null);
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Failed to approve post-meeting items.');
    } finally {
      setBusy(false);
    }
  };

  const handleCarryForward = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>(`/api/briefings/carry-forward?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
      });
      notify('success', res.message);
      await loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Carry forward failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSendPendingReminders = async () => {
    setBusy(true);
    try {
      const res = await apiRequest<any>(`/api/briefings/reminders/send-pending?month=${encodeURIComponent(selectedMonth)}`, {
        method: 'POST',
      });
      notify('success', res.message);
      await loadAll();
      setNotifOpen(true);
    } catch (err: any) {
      notify('error', err?.message || 'Could not generate reminders.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <PageLoader label="Loading Monthly Stakeholder Briefings..." />;

  const unreadNotifs = notifications.filter((n) => !n.is_read).length;
  const cyc = overview?.cycle;
  const kpis = overview?.kpis || {};
  const updates: any[] = overview?.updates || [];
  const mom = overview?.mom_comparison || {};
  const consolidation = cyc?.ai_consolidation || {};
  const facts = consolidation?.submitted_facts || {};
  const recs: string[] = consolidation?.ai_recommendations || [];

  const ragPieData = [
    { name: 'GREEN', value: overview?.rag_counts?.GREEN || 0 },
    { name: 'YELLOW', value: overview?.rag_counts?.YELLOW || 0 },
    { name: 'RED', value: overview?.rag_counts?.RED || 0 },
    { name: 'UNCLASSIFIED', value: overview?.rag_counts?.UNCLASSIFIED || 0 },
  ].filter((d) => d.value > 0);

  const deptBarData = updates
    .filter((u) => u.achievement_pct !== null && u.achievement_pct !== undefined)
    .map((u) => ({ department: u.department, achievement: u.achievement_pct, rag: u.effective_rag }));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="relative overflow-hidden rounded-2xl border-b-4 border-violet-600 bg-gradient-to-r from-navy-900 via-navy-800 to-indigo-950 p-6 text-white shadow-lg">
        <div className="relative z-10 flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Monthly Stakeholder Briefings</h1>
            <p className="mt-1 text-sm text-slate-300">
              Exception-based executive governance: focus meetings on Critical &amp; At-Risk departments.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {cycles.length > 0 && (
              <select
                value={selectedMonth}
                onChange={(e) => {
                  setSelectedMonth(e.target.value);
                  loadAll(e.target.value);
                }}
                className="rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs font-semibold text-white focus:outline-none"
              >
                {cycles.map((c) => (
                  <option key={c.reporting_month} value={c.reporting_month} className="text-slate-900">
                    {c.reporting_month} — {c.status}
                  </option>
                ))}
              </select>
            )}
            <button onClick={() => setCycleModalOpen(true)} className="rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-xs font-semibold hover:bg-white/20 transition">
              + New Month
            </button>
            <button onClick={handleLoadDemo} disabled={busy} className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-violet-500 transition">
              <Database className="h-3.5 w-3.5" /> Load Demo Data
            </button>
            <button
              onClick={() => setNotifOpen(true)}
              className="relative rounded-xl border border-white/20 bg-white/10 p-2 hover:bg-white/20 transition"
              title="Notifications & Email Drafts"
            >
              <Bell className="h-4 w-4" />
              {unreadNotifs > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-rose-500 text-[10px] font-bold">
                  {unreadNotifs}
                </span>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Empty State if no cycle exists yet */}
      {overview?.empty ? (
        <EmptyState
          icon={<Presentation className="h-6 w-6" />}
          title="No Monthly Briefing Cycles Yet"
          description="Click 'Load Demo Data' to populate 7 departments across 3 consecutive months, or create a new cycle."
          action={
            <button onClick={handleLoadDemo} disabled={busy} className="btn-primary">
              <Database className="h-4 w-4" /> Load 3-Month Demo Dataset
            </button>
          }
        />
      ) : (
        <>
          {/* 8 Navigation Tabs */}
          <div className="flex gap-1.5 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-1.5 dark:border-slate-800 dark:bg-navy-900">
            {TABS.map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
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

          {/* ============================================================== */}
          {/* TAB 1: OVERVIEW                                                */}
          {/* ============================================================== */}
          {tab === 'Overview' && (
            <div className="space-y-6">
              {overview.previous_unresolved?.length > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                  <div className="flex items-center gap-2 font-medium">
                    <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
                    <span>
                      <strong>{overview.previous_unresolved.length} unresolved commitment(s)</strong> carried from last month need attention.
                    </span>
                  </div>
                  <button onClick={handleCarryForward} disabled={busy} className="font-bold text-amber-800 underline dark:text-amber-300">
                    Sync to Current Action Tracker (No Duplicates)
                  </button>
                </div>
              )}

              {/* 7 KPI Cards */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
                <KpiCard label="Stakeholders" value={kpis.total_stakeholders ?? 0} subtitle="Active leads" icon={<Users className="h-4 w-4" />} />
                <KpiCard label="Submitted" value={kpis.departments_submitted ?? 0} subtitle="Depts reported" icon={<CheckCircle2 className="h-4 w-4" />} accentClass="from-emerald-600 to-teal-500" iconBgClass="bg-emerald-50 text-emerald-700" />
                <KpiCard label="Pending" value={kpis.pending_submissions ?? 0} subtitle="Awaiting update" icon={<Clock className="h-4 w-4" />} accentClass="from-amber-500 to-orange-500" iconBgClass="bg-amber-50 text-amber-700" />
                <KpiCard label="Target Avg" value={kpis.overall_target_achievement !== null ? `${kpis.overall_target_achievement}%` : 'N/A'} subtitle="Numeric depts" icon={<Sparkles className="h-4 w-4" />} />
                <KpiCard label="Blockers" value={kpis.critical_blockers ?? 0} subtitle="Critical / RED" icon={<AlertTriangle className="h-4 w-4" />} accentClass="from-rose-600 to-red-500" iconBgClass="bg-rose-50 text-rose-700" />
                <KpiCard label="Decisions" value={kpis.pending_management_decisions ?? 0} subtitle="Mgmt approvals" icon={<Layers className="h-4 w-4" />} />
                <KpiCard label="Prev Open" value={kpis.previous_unresolved ?? 0} subtitle="Carried over" icon={<ListChecks className="h-4 w-4" />} />
              </div>

              {/* Charts Row */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="card p-5 lg:col-span-7">
                  <h3 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
                    Department Target Achievement (%)
                  </h3>
                  <div className="h-64 w-full">
                    {deptBarData.length === 0 ? (
                      <EmptyState icon={<Presentation className="h-5 w-5" />} title="No numeric targets submitted" description="Submit numeric department targets to view chart." />
                    ) : (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={deptBarData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" strokeOpacity={0.2} />
                          <XAxis dataKey="department" tick={{ fontSize: 11, fill: '#64748B' }} />
                          <YAxis domain={[0, 110]} tick={{ fontSize: 11, fill: '#64748B' }} />
                          <Tooltip />
                          <Bar dataKey="achievement" radius={[6, 6, 0, 0]}>
                            {deptBarData.map((d, i) => (
                              <Cell key={i} fill={RAG_BAR_COLOR[d.rag] || '#6D28D9'} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    )}
                  </div>
                </div>

                <div className="card p-5 lg:col-span-5">
                  <h3 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
                    Exception-Based RAG Classification
                  </h3>
                  <div className="h-64 w-full">
                    {ragPieData.length === 0 ? (
                      <EmptyState icon={<Layers className="h-5 w-5" />} title="No submissions" description="Collect updates to see RAG distribution." />
                    ) : (
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie data={ragPieData} dataKey="value" nameKey="name" innerRadius={52} outerRadius={84} paddingAngle={3}>
                            {ragPieData.map((entry) => (
                              <Cell key={entry.name} fill={RAG_BAR_COLOR[entry.name] || '#64748B'} />
                            ))}
                          </Pie>
                          <Tooltip />
                          <Legend wrapperStyle={{ fontSize: '12px' }} />
                        </PieChart>
                      </ResponsiveContainer>
                    )}
                  </div>
                </div>
              </div>

              {/* Department Heatmap & Thresholds */}
              <div className="card p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Department Exception Heatmap &amp; Meeting Prioritization
                    </h3>
                    <p className="text-xs text-slate-500">
                      GREEN (&ge;{cyc.green_threshold}%) = Summary Only • YELLOW ({cyc.yellow_threshold}%–{cyc.green_threshold - 0.1}%) = At Risk • RED (&lt;{cyc.yellow_threshold}% or Critical Blocker) = Priority Discussion
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <Sliders className="h-3.5 w-3.5 text-slate-400" />
                    <span>Green &ge;</span>
                    <input
                      type="number"
                      className="input-field w-16 py-1 text-xs"
                      value={cyc.green_threshold}
                      onChange={(e) => setOverview({ ...overview, cycle: { ...cyc, green_threshold: Number(e.target.value) } })}
                    />
                    <span>Yellow &ge;</span>
                    <input
                      type="number"
                      className="input-field w-16 py-1 text-xs"
                      value={cyc.yellow_threshold}
                      onChange={(e) => setOverview({ ...overview, cycle: { ...cyc, yellow_threshold: Number(e.target.value) } })}
                    />
                    <button onClick={handleSaveThresholds} className="btn-secondary px-3 py-1 text-xs">Apply</button>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {updates.map((u) => (
                    <div key={u.stakeholder_id} className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-bold text-slate-900 dark:text-white">{u.department}</span>
                        <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ring-inset ${RAG_BADGE[u.effective_rag] || RAG_BADGE.UNCLASSIFIED}`}>
                          {u.effective_rag}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {u.stakeholder_name} • Status: <strong>{u.submission_status}</strong>
                      </p>
                      <div className="mt-3">
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="text-slate-500">Achievement</span>
                          <span className="font-bold text-slate-900 dark:text-white">
                            {u.achievement_pct !== null ? `${u.achievement_pct}%` : u.target_note || 'N/A'}
                          </span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-navy-800">
                          <div
                            className="h-full rounded-full transition-all"
                            style={{
                              width: `${Math.min(100, Math.max(4, u.achievement_pct || 0))}%`,
                              backgroundColor: RAG_BAR_COLOR[u.effective_rag] || '#64748B',
                            }}
                          />
                        </div>
                      </div>
                      <p className="mt-2.5 text-[11px] font-semibold text-violet-700 dark:text-violet-400">
                        {u.meeting_priority}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Month-on-Month Comparison */}
              <div className="card p-5">
                <h3 className="mb-2 text-sm font-bold text-slate-900 dark:text-white">
                  Month-on-Month Comparison ({mom.previous_month || 'N/A'} vs {selectedMonth})
                </h3>
                {!mom.has_previous ? (
                  <p className="text-xs text-slate-500">No previous reporting month found for comparison.</p>
                ) : (
                  <div className="space-y-3">
                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      Overall Numeric Achievement: <strong>{mom.previous_avg ?? 'N/A'}%</strong> →{' '}
                      <strong>{mom.current_avg ?? 'N/A'}%</strong>{' '}
                      {mom.overall_delta !== null && mom.overall_delta !== undefined && (
                        <span className={mom.overall_delta >= 0 ? 'font-bold text-emerald-600' : 'font-bold text-rose-600'}>
                          ({mom.overall_delta >= 0 ? '+' : ''}{mom.overall_delta}%)
                        </span>
                      )}
                    </p>
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                            <th className="py-2">Department</th>
                            <th className="py-2">Previous</th>
                            <th className="py-2">Current</th>
                            <th className="py-2">Change</th>
                            <th className="py-2">Compatibility</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                          {mom.department_trends.map((d: any) => (
                            <tr key={d.department}>
                              <td className="py-2 font-semibold">{d.department}</td>
                              <td className="py-2">{d.previous_pct !== null ? `${d.previous_pct}%` : '—'}</td>
                              <td className="py-2">{d.current_pct !== null ? `${d.current_pct}%` : '—'}</td>
                              <td className={`py-2 font-bold ${d.delta > 0 ? 'text-emerald-600' : d.delta < 0 ? 'text-rose-600' : ''}`}>
                                {d.delta !== null ? `${d.delta > 0 ? '+' : ''}${d.delta}%` : 'N/A'}
                              </td>
                              <td className="py-2 text-slate-500">{d.note}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 2: STAKEHOLDERS                                            */}
          {/* ============================================================== */}
          {tab === 'Stakeholders' && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-slate-500">
                  Manage department representatives, meeting participants, and unique submission links.
                </p>
                <div className="flex gap-2">
                  <button onClick={handleSendPendingReminders} disabled={busy} className="btn-secondary text-xs">
                    <Mail className="h-3.5 w-3.5" /> Draft Pending Reminders
                  </button>
                  <button onClick={() => setSModalOpen(true)} className="btn-primary text-xs">
                    <Plus className="h-3.5 w-3.5" /> Add Stakeholder
                  </button>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500 dark:border-slate-800 dark:bg-navy-950/60">
                      <tr>
                        <th className="px-4 py-3">Stakeholder</th>
                        <th className="px-4 py-3">Department</th>
                        <th className="px-4 py-3">Role</th>
                        <th className="px-4 py-3">Submission</th>
                        <th className="px-4 py-3">Submission Link</th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {stakeholders.map((s) => {
                        const link = `${window.location.origin}/?briefing_token=${s.submission_token}`;
                        return (
                          <tr key={s.id}>
                            <td className="px-4 py-3">
                              <div className="flex items-center gap-2.5">
                                <Avatar name={s.name} size="sm" />
                                <div>
                                  <div className="font-semibold text-slate-900 dark:text-white">{s.name}</div>
                                  <div className="text-[11px] text-slate-500">{s.email}</div>
                                </div>
                              </div>
                            </td>
                            <td className="px-4 py-3 font-semibold">{s.department}</td>
                            <td className="px-4 py-3 text-slate-500">
                              {s.designation} {s.is_representative && <span className="ml-1 rounded bg-violet-100 px-1.5 py-0.5 text-[10px] font-bold text-violet-700">Rep</span>}
                            </td>
                            <td className="px-4 py-3"><StatusBadge status={s.current_submission_status} /></td>
                            <td className="px-4 py-3">
                              <button
                                onClick={() => {
                                  navigator.clipboard.writeText(link);
                                  notify('success', `Copied portal link for ${s.name}.`);
                                }}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-medium text-violet-700 hover:bg-violet-50 dark:border-slate-700 dark:text-violet-300"
                              >
                                <Copy className="h-3 w-3" /> Copy Link
                              </button>
                            </td>
                            <td className="px-4 py-3 text-right">
                              <button
                                onClick={async () => {
                                  await apiRequest(`/api/briefings/stakeholders/${s.id}`, { method: 'DELETE' });
                                  notify('success', `Removed ${s.name}.`);
                                  loadAll();
                                }}
                                className="rounded p-1.5 text-slate-400 hover:text-rose-600"
                              >
                                <Trash2 className="h-4 w-4" />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 3: COLLECT UPDATES                                         */}
          {/* ============================================================== */}
          {tab === 'Collect Updates' && (
            <div className="card space-y-5 p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    Structured Department Update &amp; HR Override
                  </h3>
                  <p className="text-xs text-slate-500">
                    Fill on behalf of a stakeholder or review/override their RAG classification.
                  </p>
                </div>
                <select
                  value={uStakeholderId}
                  onChange={(e) => setUStakeholderId(Number(e.target.value))}
                  className="input-field w-full sm:w-72"
                >
                  {stakeholders.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.department} — {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-semibold">Monthly Targets</label>
                  <input className="input-field" value={uForm.monthly_targets} onChange={(e) => setUForm({ ...uForm, monthly_targets: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Target Value (Numeric)</label>
                  <input type="number" step="any" className="input-field" value={uForm.target_value} onChange={(e) => setUForm({ ...uForm, target_value: e.target.value })} placeholder="Blank if non-numeric" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Actual Value &amp; Unit</label>
                  <div className="flex gap-2">
                    <input type="number" step="any" className="input-field" value={uForm.actual_value} onChange={(e) => setUForm({ ...uForm, actual_value: e.target.value })} />
                    <input className="input-field w-20" value={uForm.metric_unit} onChange={(e) => setUForm({ ...uForm, metric_unit: e.target.value })} />
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold">Actual Achievements</label>
                  <textarea rows={2} className="input-field" value={uForm.actual_achievements} onChange={(e) => setUForm({ ...uForm, actual_achievements: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Key Accomplishments</label>
                  <textarea rows={2} className="input-field" value={uForm.key_accomplishments} onChange={(e) => setUForm({ ...uForm, key_accomplishments: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Pending Work</label>
                  <textarea rows={2} className="input-field" value={uForm.pending_work} onChange={(e) => setUForm({ ...uForm, pending_work: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Challenges &amp; Blockers</label>
                  <textarea rows={2} className="input-field" value={uForm.challenges_blockers} onChange={(e) => setUForm({ ...uForm, challenges_blockers: e.target.value })} />
                  <label className="mt-1.5 inline-flex items-center gap-2 text-xs font-semibold text-rose-600">
                    <input type="checkbox" checked={uForm.has_critical_blocker} onChange={(e) => setUForm({ ...uForm, has_critical_blocker: e.target.checked })} />
                    Critical Blocker (forces RED status)
                  </label>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Dependencies on Other Departments</label>
                  <textarea rows={2} className="input-field" value={uForm.dependencies_text} onChange={(e) => setUForm({ ...uForm, dependencies_text: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Resources Required</label>
                  <textarea rows={2} className="input-field" value={uForm.resources_required} onChange={(e) => setUForm({ ...uForm, resources_required: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Decisions Required from Management</label>
                  <textarea rows={2} className="input-field" value={uForm.decisions_required} onChange={(e) => setUForm({ ...uForm, decisions_required: e.target.value })} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Next Month's Goals</label>
                  <textarea rows={2} className="input-field" value={uForm.next_month_goals} onChange={(e) => setUForm({ ...uForm, next_month_goals: e.target.value })} />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-navy-950/50 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold">Manual HR RAG Override (Optional)</label>
                  <select className="input-field" value={uForm.manual_rag_override} onChange={(e) => setUForm({ ...uForm, manual_rag_override: e.target.value })}>
                    <option value="">Use Automatic Classification</option>
                    <option value="GREEN">Force GREEN (On Track)</option>
                    <option value="YELLOW">Force YELLOW (At Risk)</option>
                    <option value="RED">Force RED (Critical)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Override Reason</label>
                  <input className="input-field" value={uForm.override_reason} onChange={(e) => setUForm({ ...uForm, override_reason: e.target.value })} placeholder="Reason for manual override" />
                </div>
              </div>

              <div className="flex flex-wrap gap-3">
                <button type="button" disabled={busy} onClick={() => handleSaveUpdate('Draft')} className="btn-secondary">Save Draft</button>
                <button type="button" disabled={busy} onClick={() => handleSaveUpdate('Submitted')} className="btn-primary">
                  <Send className="h-4 w-4" /> Submit &amp; Classify
                </button>
              </div>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 4: AI INSIGHTS                                             */}
          {/* ============================================================== */}
          {tab === 'AI Insights' && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    AI Report Consolidation (Facts vs Recommendations)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Grounded strictly in submitted departmental reports. Engine: <strong>{consolidation.ai_source || 'Not run yet'}</strong>
                  </p>
                </div>
                <button onClick={handleConsolidate} disabled={busy} className="btn-primary">
                  <Sparkles className="h-4 w-4" /> {busy ? 'Consolidating...' : 'Run AI Consolidation'}
                </button>
              </div>

              {!facts.executive_summary ? (
                <EmptyState
                  icon={<Sparkles className="h-6 w-6" />}
                  title="No AI Consolidation Yet"
                  description="Click 'Run AI Consolidation' to synthesize submitted reports and auto-detect cross-department dependencies."
                  action={<button onClick={handleConsolidate} className="btn-primary">Run Consolidation</button>}
                />
              ) : (
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                  <div className="space-y-4 lg:col-span-8">
                    <div className="card p-5">
                      <span className="mb-2 inline-block rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                        Submitted Facts Only
                      </span>
                      <h4 className="text-sm font-bold text-slate-900 dark:text-white">Executive Summary</h4>
                      <p className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{facts.executive_summary}</p>
                    </div>

                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div className="card p-4">
                        <h4 className="mb-2 text-xs font-bold uppercase text-emerald-700">Key Achievements</h4>
                        <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                          {(facts.key_achievements || []).map((x: string, i: number) => <li key={i}>• {x}</li>)}
                        </ul>
                      </div>
                      <div className="card p-4">
                        <h4 className="mb-2 text-xs font-bold uppercase text-rose-700">Critical Risks &amp; Gaps</h4>
                        <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                          {[...(facts.critical_risks || []), ...(facts.performance_gaps || [])].map((x: string, i: number) => <li key={i}>• {x}</li>)}
                        </ul>
                      </div>
                      <div className="card p-4">
                        <h4 className="mb-2 text-xs font-bold uppercase text-amber-700">Unresolved Issues &amp; Decisions</h4>
                        <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                          {(facts.unresolved_issues || []).map((x: string, i: number) => <li key={i}>• {x}</li>)}
                        </ul>
                      </div>
                      <div className="card p-4">
                        <h4 className="mb-2 text-xs font-bold uppercase text-violet-700">Next Month's Priorities</h4>
                        <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                          {(facts.next_month_priorities || []).map((x: string, i: number) => <li key={i}>• {x}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>

                  <div className="card border-violet-300 bg-violet-50/60 p-5 dark:border-violet-800 dark:bg-violet-950/30 lg:col-span-4">
                    <span className="mb-2 inline-block rounded-full bg-violet-600 px-2.5 py-0.5 text-[10px] font-bold uppercase text-white">
                      AI Advisory Recommendations
                    </span>
                    <h4 className="text-sm font-bold text-slate-900 dark:text-white">Recommended Management Actions</h4>
                    <ul className="mt-3 space-y-3 text-xs leading-relaxed text-slate-700 dark:text-slate-200">
                      {recs.map((r, i) => (
                        <li key={i} className="rounded-xl border border-violet-200 bg-white p-3 dark:border-violet-900 dark:bg-navy-900">
                          {r}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 5: DEPENDENCIES                                            */}
          {/* ============================================================== */}
          {tab === 'Dependencies' && (
            <div className="space-y-5">
              <div className="card p-5">
                <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
                  Add Cross-Department Dependency
                </h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
                  <select className="input-field sm:col-span-2" value={depForm.blocked_department} onChange={(e) => setDepForm({ ...depForm, blocked_department: e.target.value })}>
                    {BRIEFING_DEPARTMENTS.map((d) => <option key={d} value={d}>{d} (Blocked)</option>)}
                  </select>
                  <select className="input-field sm:col-span-2" value={depForm.responsible_department} onChange={(e) => setDepForm({ ...depForm, responsible_department: e.target.value })}>
                    {BRIEFING_DEPARTMENTS.map((d) => <option key={d} value={d}>{d} (Owner)</option>)}
                  </select>
                  <input className="input-field sm:col-span-4" placeholder="Dependency description..." value={depForm.description} onChange={(e) => setDepForm({ ...depForm, description: e.target.value })} />
                  <input className="input-field sm:col-span-2" placeholder="Owner name" value={depForm.responsible_stakeholder} onChange={(e) => setDepForm({ ...depForm, responsible_stakeholder: e.target.value })} />
                  <button
                    onClick={async () => {
                      if (!depForm.description.trim()) return;
                      await apiRequest('/api/briefings/dependencies', {
                        method: 'POST',
                        body: JSON.stringify({ cycle_id: cyc.id, ...depForm, expected_resolution_date: depForm.expected_resolution_date || null }),
                      });
                      setDepForm({ ...depForm, description: '', responsible_stakeholder: '' });
                      notify('success', 'Dependency added.');
                      loadAll();
                    }}
                    className="btn-primary sm:col-span-2"
                  >
                    Add
                  </button>
                </div>
              </div>

              {dependencies.length === 0 ? (
                <EmptyState icon={<GitBranch className="h-6 w-6" />} title="No dependencies logged" description="Run AI Consolidation to detect dependencies or add one manually." />
              ) : (
                <div className="space-y-3">
                  {dependencies.map((d) => (
                    <div key={d.id} className="card flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
                          <span className="rounded-lg bg-rose-100 px-2.5 py-1 text-rose-800">{d.blocked_department}</span>
                          <ArrowRight className="h-4 w-4 text-slate-400" />
                          <span className="rounded-lg bg-indigo-100 px-2.5 py-1 text-indigo-800">{d.responsible_department}</span>
                          <StatusBadge status={d.status} />
                          {d.ai_suggested && !d.confirmed_by_hr && (
                            <span className="rounded-full bg-violet-100 px-2 py-0.5 text-[10px] font-bold text-violet-700">
                              AI Suggested — Needs HR Confirmation
                            </span>
                          )}
                        </div>
                        <p className="text-sm text-slate-800 dark:text-slate-200">{d.description}</p>
                        <p className="text-xs text-slate-500">
                          Responsible: <strong>{d.responsible_stakeholder || 'TBD'}</strong> • Expected Resolution: {d.expected_resolution_date || 'Not set'}
                        </p>
                      </div>
                      <div className="flex shrink-0 flex-wrap gap-2">
                        {!d.confirmed_by_hr && (
                          <button
                            onClick={async () => {
                              await apiRequest(`/api/briefings/dependencies/${d.id}`, {
                                method: 'PATCH',
                                body: JSON.stringify({ confirmed_by_hr: true, status: 'Active' }),
                              });
                              notify('success', 'Confirmed dependency.');
                              loadAll();
                            }}
                            className="btn-primary px-3 py-1.5 text-xs"
                          >
                            <Check className="h-3.5 w-3.5" /> Confirm
                          </button>
                        )}
                        {d.status !== 'Resolved' && (
                          <button
                            onClick={async () => {
                              await apiRequest(`/api/briefings/dependencies/${d.id}`, {
                                method: 'PATCH',
                                body: JSON.stringify({ status: 'Resolved' }),
                              });
                              notify('success', 'Marked dependency resolved.');
                              loadAll();
                            }}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            Resolve
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 6: MEETING AGENDA & SCHEDULING                             */}
          {/* ============================================================== */}
          {tab === 'Meeting Agenda' && (
            <div className="space-y-5">
              <div className="card grid grid-cols-1 gap-4 p-5 md:grid-cols-12 md:items-end">
                <div className="md:col-span-4">
                  <label className="mb-1 block text-xs font-semibold">Meeting Date &amp; Time</label>
                  <input type="datetime-local" className="input-field" value={meetingDt} onChange={(e) => setMeetingDt(e.target.value)} />
                </div>
                <div className="md:col-span-4">
                  <label className="mb-1 block text-xs font-semibold">Location / Video Link</label>
                  <input className="input-field" value={meetingLoc} onChange={(e) => setMeetingLoc(e.target.value)} />
                </div>
                <div className="flex flex-wrap gap-2 md:col-span-4">
                  <button onClick={handleGenerateAgenda} disabled={busy} className="btn-primary flex-1 text-xs">
                    <Sparkles className="h-3.5 w-3.5" /> Generate Agenda
                  </button>
                  <button
                    onClick={() => downloadApiFile(`/api/briefings/export/ics?month=${encodeURIComponent(selectedMonth)}`, `Briefing_${selectedMonth}.ics`)}
                    className="btn-secondary text-xs"
                  >
                    <Calendar className="h-3.5 w-3.5" /> .ICS Invite
                  </button>
                </div>
              </div>

              {!agendaDraft ? (
                <EmptyState
                  icon={<Calendar className="h-6 w-6" />}
                  title="No Agenda Generated Yet"
                  description="Click 'Generate Agenda' to automatically prioritize Critical (RED) and At-Risk (YELLOW) departments."
                />
              ) : (
                <div className="card space-y-4 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-slate-900 dark:text-white">{agendaDraft.meeting_title}</h3>
                      <p className="text-xs text-slate-500">
                        Total Estimated Duration: <strong>{agendaDraft.total_duration_minutes} mins</strong> • Participants: {(agendaDraft.participants || []).join(', ')}
                      </p>
                    </div>
                    {agendaDraft.approved && <StatusBadge status="Approved" />}
                  </div>

                  <div className="space-y-2.5">
                    {(agendaDraft.topics || []).map((t: any, idx: number) => (
                      <div key={idx} className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800 md:grid-cols-12 md:items-center">
                        <input
                          className="input-field py-1.5 text-xs md:col-span-5"
                          value={t.topic}
                          onChange={(e) => {
                            const next = [...agendaDraft.topics];
                            next[idx] = { ...t, topic: e.target.value };
                            setAgendaDraft({ ...agendaDraft, topics: next });
                          }}
                        />
                        <input
                          className="input-field py-1.5 text-xs md:col-span-3"
                          value={t.responsible_person}
                          onChange={(e) => {
                            const next = [...agendaDraft.topics];
                            next[idx] = { ...t, responsible_person: e.target.value };
                            setAgendaDraft({ ...agendaDraft, topics: next });
                          }}
                        />
                        <input
                          type="number"
                          className="input-field py-1.5 text-xs md:col-span-2"
                          value={t.duration_minutes}
                          onChange={(e) => {
                            const next = [...agendaDraft.topics];
                            next[idx] = { ...t, duration_minutes: Number(e.target.value) };
                            const total = next.reduce((s, x) => s + Number(x.duration_minutes || 0), 0);
                            setAgendaDraft({ ...agendaDraft, topics: next, total_duration_minutes: total });
                          }}
                        />
                        <span className="text-center text-xs font-semibold text-violet-700 md:col-span-2">{t.priority}</span>
                      </div>
                    ))}
                  </div>

                  {agendaDraft.on_track_summary_only?.length > 0 && (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 dark:border-emerald-900 dark:bg-emerald-950/30">
                      <h4 className="text-xs font-bold uppercase text-emerald-800 dark:text-emerald-300">
                        On-Track Departments (Briefing Summary Only — No Discussion Needed)
                      </h4>
                      <ul className="mt-2 space-y-1 text-xs text-emerald-900 dark:text-emerald-200">
                        {agendaDraft.on_track_summary_only.map((g: any, i: number) => (
                          <li key={i}>• <strong>{g.department} ({g.achievement}):</strong> {g.note}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="flex gap-2">
                    <button onClick={() => handleSaveAgenda(true)} disabled={busy} className="btn-primary">
                      <CheckCircle2 className="h-4 w-4" /> Approve &amp; Publish Agenda
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 7: REPORTS & PPT                                           */}
          {/* ============================================================== */}
          {tab === 'Reports & PPT' && (
            <div className="space-y-5">
              <div className="card flex flex-col justify-between gap-4 p-6 sm:flex-row sm:items-center">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    Executive Briefing Deck &amp; Report Exports ({selectedMonth})
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Generates a real 10-slide PowerPoint (.pptx) with native charts, plus formatted PDF and Word reports.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => downloadApiFile(`/api/briefings/export/pptx?month=${encodeURIComponent(selectedMonth)}`, `Monthly_Stakeholder_Briefing_${selectedMonth}.pptx`).catch((e) => notify('error', e.message))}
                    className="btn-primary"
                  >
                    <Presentation className="h-4 w-4" /> Download PowerPoint (.pptx)
                  </button>
                  <button
                    onClick={() => downloadApiFile(`/api/briefings/export/pdf?month=${encodeURIComponent(selectedMonth)}`, `Monthly_Stakeholder_Briefing_${selectedMonth}.pdf`).catch((e) => notify('error', e.message))}
                    className="btn-secondary"
                  >
                    <FileDown className="h-4 w-4" /> PDF Report
                  </button>
                  <button
                    onClick={() => downloadApiFile(`/api/briefings/export/docx?month=${encodeURIComponent(selectedMonth)}`, `Monthly_Stakeholder_Briefing_${selectedMonth}.docx`).catch((e) => notify('error', e.message))}
                    className="btn-secondary"
                  >
                    <FileDown className="h-4 w-4" /> Word (.docx)
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                {[
                  '1. Monthly Stakeholder Review',
                  '2. Executive Summary',
                  '3. Overall KPI Dashboard',
                  '4. Department Performance',
                  '5. Month-on-Month Comparison',
                  '6. Key Achievements',
                  '7. Critical Risks & Blockers',
                  '8. Cross-Dept Dependencies',
                  '9. Pending Mgmt Decisions',
                  '10. Next Month Action Plan',
                ].map((slideTitle) => (
                  <div key={slideTitle} className="card border-t-4 border-t-violet-600 p-4">
                    <p className="text-xs font-bold text-slate-900 dark:text-white">{slideTitle}</p>
                    <p className="mt-1 text-[11px] text-slate-500">Live database-backed slide</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ============================================================== */}
          {/* TAB 8: ACTION TRACKER & POST-MEETING AUTOMATION                */}
          {/* ============================================================== */}
          {tab === 'Action Tracker' && (
            <div className="space-y-5">
              {/* Post-meeting automation */}
              <div className="card space-y-4 p-5">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Post-Meeting Automation (Generate MOM &amp; Sync to Follow-up Tracker)
                </h3>
                <textarea
                  rows={3}
                  className="input-field"
                  value={postNotes}
                  onChange={(e) => setPostNotes(e.target.value)}
                  placeholder="Enter final meeting discussion notes, decisions, and follow-up commitments..."
                />
                <div className="flex flex-wrap gap-2">
                  <button onClick={handleAnalyzePostMeeting} disabled={busy} className="btn-primary text-xs">
                    <Sparkles className="h-3.5 w-3.5" /> Generate MOM &amp; Action Items
                  </button>
                  <button onClick={handleCarryForward} disabled={busy} className="btn-secondary text-xs">
                    Carry Forward Unresolved Last Month Items
                  </button>
                </div>

                {postDraft && (
                  <div className="space-y-3 rounded-xl border border-violet-200 bg-violet-50/50 p-4 dark:border-violet-800 dark:bg-violet-950/30">
                    <p className="text-xs font-bold text-violet-800 dark:text-violet-300">
                      Review Minutes of Meeting &amp; Action Items ({postDraft.action_items?.length || 0})
                    </p>
                    <textarea
                      rows={2}
                      className="input-field text-xs"
                      value={postDraft.minutes_of_meeting}
                      onChange={(e) => setPostDraft({ ...postDraft, minutes_of_meeting: e.target.value })}
                    />
                    <div className="space-y-2">
                      {(postDraft.action_items || []).map((it: any, idx: number) => (
                        <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                          <input className="input-field py-1.5 text-xs sm:col-span-5" value={it.title} onChange={(e) => {
                            const next = [...postDraft.action_items];
                            next[idx] = { ...it, title: e.target.value };
                            setPostDraft({ ...postDraft, action_items: next });
                          }} />
                          <input className="input-field py-1.5 text-xs sm:col-span-2" value={it.department} onChange={(e) => {
                            const next = [...postDraft.action_items];
                            next[idx] = { ...it, department: e.target.value };
                            setPostDraft({ ...postDraft, action_items: next });
                          }} />
                          <input className="input-field py-1.5 text-xs sm:col-span-3" value={it.owner_name} onChange={(e) => {
                            const next = [...postDraft.action_items];
                            next[idx] = { ...it, owner_name: e.target.value };
                            setPostDraft({ ...postDraft, action_items: next });
                          }} />
                          <input type="date" className="input-field py-1.5 text-xs sm:col-span-2" value={it.due_date || ''} onChange={(e) => {
                            const next = [...postDraft.action_items];
                            next[idx] = { ...it, due_date: e.target.value || null };
                            setPostDraft({ ...postDraft, action_items: next });
                          }} />
                        </div>
                      ))}
                    </div>
                    <button onClick={handleApprovePostMeeting} disabled={busy} className="btn-primary text-xs">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Sync to Follow-up Tracker
                    </button>
                  </div>
                )}
              </div>

              {/* Action Items List */}
              {actions.length === 0 ? (
                <EmptyState icon={<ListChecks className="h-6 w-6" />} title="No action items for this month" description="Approve post-meeting notes or carry forward unresolved items from last month." />
              ) : (
                <div className="space-y-2.5">
                  {actions.map((a) => (
                    <div key={a.id} className="card flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-sm text-slate-900 dark:text-white">{a.title}</span>
                          <StatusBadge status={a.status} isOverdue={a.is_overdue} />
                          <PriorityBadge priority={a.priority} />
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {a.department} • Owner: <strong>{a.owner_name}</strong> • Due: {a.due_date || 'Not set'}
                          {a.linked_task_id && <span className="ml-2 text-emerald-600 font-semibold">• Synced to Follow-up Tracker</span>}
                        </p>
                      </div>
                      <button
                        onClick={async () => {
                          const next = a.status === 'Completed' ? 'Pending' : 'Completed';
                          await apiRequest(`/api/briefings/actions/${a.id}`, { method: 'PATCH', body: JSON.stringify({ status: next }) });
                          notify('success', `Marked ${next}.`);
                          loadAll();
                        }}
                        className={a.status === 'Completed' ? 'btn-secondary text-xs' : 'btn-primary text-xs'}
                      >
                        {a.status === 'Completed' ? 'Reopen' : 'Complete'}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* Create Cycle Modal */}
      <Modal open={cycleModalOpen} onClose={() => setCycleModalOpen(false)} title="Create Monthly Briefing Cycle">
        <form onSubmit={handleCreateCycle} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Reporting Month (YYYY-MM)</label>
              <input className="input-field" value={newCycle.reporting_month} onChange={(e) => setNewCycle({ ...newCycle, reporting_month: e.target.value })} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Submission Deadline</label>
              <input type="date" className="input-field" value={newCycle.submission_deadline} onChange={(e) => setNewCycle({ ...newCycle, submission_deadline: e.target.value })} required />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Briefing Title</label>
            <input className="input-field" value={newCycle.title} onChange={(e) => setNewCycle({ ...newCycle, title: e.target.value })} required />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCycleModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Cycle</button>
          </div>
        </form>
      </Modal>

      {/* Add Stakeholder Modal */}
      <Modal open={sModalOpen} onClose={() => setSModalOpen(false)} title="Add Department Stakeholder">
        <form onSubmit={handleAddStakeholder} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Full Name *</label>
              <input className="input-field" value={sForm.name} onChange={(e) => setSForm({ ...sForm, name: e.target.value })} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Email *</label>
              <input type="email" className="input-field" value={sForm.email} onChange={(e) => setSForm({ ...sForm, email: e.target.value })} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Department *</label>
              <select className="input-field" value={sForm.department} onChange={(e) => setSForm({ ...sForm, department: e.target.value })}>
                {BRIEFING_DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Designation *</label>
              <input className="input-field" value={sForm.designation} onChange={(e) => setSForm({ ...sForm, designation: e.target.value })} required />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setSModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Add Stakeholder</button>
          </div>
        </form>
      </Modal>

      {/* Notifications & Email Draft Previews Modal */}
      <Modal
        open={notifOpen}
        onClose={() => setNotifOpen(false)}
        title="Notification Center & Email Draft Previews"
        subtitle="Email drafts are previewed here when SMTP is not configured (never fake-sent)."
        maxWidth="max-w-2xl"
      >
        {notifications.length === 0 ? (
          <p className="text-sm text-slate-500">No notifications yet.</p>
        ) : (
          <div className="space-y-3">
            {notifications.map((n) => (
              <div key={n.id} className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900 dark:text-white">{n.subject}</span>
                  <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                    {n.status}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">To: {n.recipient_name} ({n.recipient_email}) • {n.created_at}</p>
                <pre className="mt-2 whitespace-pre-wrap rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700 dark:bg-navy-950 dark:text-slate-300">
                  {n.body}
                </pre>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};
