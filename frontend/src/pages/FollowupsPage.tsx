import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  AlertTriangle,
  Plus,
  Search,
  Edit3,
  Trash2,
  RotateCcw,
  Calendar,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { TASK_PRIORITIES, TASK_STATUSES, type Employee, type Task } from '../types';
import {
  EmptyState,
  KpiCard,
  Modal,
  PageLoader,
  PriorityBadge,
  StatusBadge,
} from '../components/UI';

const TABS = ['All', 'Overdue', 'Pending', 'In Progress', 'Completed'] as const;

export const FollowupsPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ notify }) => {
  const [allTasks, setAllTasks] = useState<Task[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<(typeof TABS)[number]>('All');
  const [search, setSearch] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('All');

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [cForm, setCForm] = useState({
    employee_pk: '' as number | '',
    title: '',
    responsible_person: 'HR',
    due_date: '',
    priority: 'Medium',
    description: '',
  });

  // Edit modal
  const [editTask, setEditTask] = useState<Task | null>(null);
  const [eForm, setEForm] = useState({
    status: 'Pending',
    responsible_person: '',
    due_date: '',
    priority: 'Medium',
  });

  const load = async () => {
    try {
      const [tasks, emps] = await Promise.all([
        apiRequest<Task[]>('/api/tasks'),
        apiRequest<Employee[]>('/api/employees'),
      ]);
      setAllTasks(tasks);
      setEmployees(emps);
      if (!cForm.employee_pk && emps.length > 0) {
        setCForm((f) => ({ ...f, employee_pk: emps[0].id }));
      }
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load tasks.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const overdueCount = allTasks.filter((t) => t.is_overdue).length;
  const pendingCount = allTasks.filter((t) => t.status === 'Pending' && !t.is_overdue).length;
  const inProgCount = allTasks.filter((t) => t.status === 'In Progress' && !t.is_overdue).length;
  const completedCount = allTasks.filter((t) => t.status === 'Completed').length;

  const visibleTasks = allTasks.filter((t) => {
    if (activeTab === 'Overdue' && !t.is_overdue) return false;
    if (activeTab === 'Pending' && !(t.status === 'Pending' && !t.is_overdue)) return false;
    if (activeTab === 'In Progress' && !(t.status === 'In Progress' && !t.is_overdue)) return false;
    if (activeTab === 'Completed' && t.status !== 'Completed') return false;
    if (priorityFilter !== 'All' && t.priority !== priorityFilter) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      if (
        !t.title.toLowerCase().includes(q) &&
        !t.employee_name.toLowerCase().includes(q) &&
        !t.responsible_person.toLowerCase().includes(q)
      ) {
        return false;
      }
    }
    return true;
  });

  const toggleComplete = async (t: Task) => {
    const next = t.status === 'Completed' ? 'Pending' : 'Completed';
    try {
      await apiRequest(`/api/tasks/${t.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: next }),
      });
      notify('success', next === 'Completed' ? `Completed "${t.title}".` : `Reopened "${t.title}".`);
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Unable to update task.');
    }
  };

  const openEdit = (t: Task) => {
    setEditTask(t);
    setEForm({
      status: t.status,
      responsible_person: t.responsible_person,
      due_date: t.due_date || '',
      priority: t.priority,
    });
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTask) return;
    try {
      await apiRequest(`/api/tasks/${editTask.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: eForm.status,
          responsible_person: eForm.responsible_person,
          due_date: eForm.due_date || null,
          clear_due_date: !eForm.due_date,
          priority: eForm.priority,
        }),
      });
      notify('success', 'Follow-up updated.');
      setEditTask(null);
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Failed to update task.');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cForm.employee_pk || !cForm.title.trim()) {
      notify('error', 'Employee and task title are required.');
      return;
    }
    try {
      await apiRequest('/api/tasks', {
        method: 'POST',
        body: JSON.stringify({
          employee_pk: Number(cForm.employee_pk),
          title: cForm.title.trim(),
          responsible_person: cForm.responsible_person.trim() || 'HR',
          due_date: cForm.due_date || null,
          priority: cForm.priority,
          description: cForm.description.trim(),
        }),
      });
      notify('success', 'Created follow-up task.');
      setCreateOpen(false);
      setCForm({ ...cForm, title: '', description: '', due_date: '' });
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Could not create task.');
    }
  };

  const removeTask = async (t: Task) => {
    try {
      await apiRequest(`/api/tasks/${t.id}`, { method: 'DELETE' });
      notify('success', 'Task deleted.');
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Could not delete task.');
    }
  };

  if (loading) return <PageLoader label="Loading follow-up tracker..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Follow-up Tracker
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Track approved meeting actions, update owners and deadlines, and resolve overdue items.
          </p>
        </div>
        <button onClick={() => setCreateOpen(true)} className="btn-primary shrink-0">
          <Plus className="h-4 w-4" /> New Task
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <KpiCard label="Pending" value={pendingCount} subtitle="Awaiting action" icon={<Clock className="h-5 w-5" />} />
        <KpiCard label="In Progress" value={inProgCount} subtitle="Actively moving" icon={<RotateCcw className="h-5 w-5" />} accentClass="from-blue-600 to-indigo-500" iconBgClass="bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300" />
        <KpiCard label="Overdue" value={overdueCount} subtitle="Past deadline" icon={<AlertTriangle className="h-5 w-5" />} accentClass="from-rose-600 to-red-500" iconBgClass="bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300" />
        <KpiCard label="Completed" value={completedCount} subtitle="Closed commitments" icon={<CheckCircle2 className="h-5 w-5" />} accentClass="from-emerald-600 to-teal-500" iconBgClass="bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300" />
      </div>

      {/* Tabs + Filters */}
      <div className="card space-y-4 p-4">
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
          {TABS.map((tab) => {
            const count =
              tab === 'All' ? allTasks.length
                : tab === 'Overdue' ? overdueCount
                : tab === 'Pending' ? pendingCount
                : tab === 'In Progress' ? inProgCount
                : completedCount;
            const active = activeTab === tab;
            return (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? 'bg-gradient-to-r from-violet-700 to-indigo-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-navy-800 dark:text-slate-300 dark:hover:bg-navy-700'
                }`}
              >
                {tab} ({count})
              </button>
            );
          })}
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search task title, employee, or owner..."
              className="input-field pl-10"
            />
          </div>
          <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)} className="input-field sm:w-44">
            <option value="All">All Priorities</option>
            {TASK_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
      </div>

      {/* Task List */}
      {visibleTasks.length === 0 ? (
        <EmptyState
          icon={<CheckCircle2 className="h-6 w-6" />}
          title="No tasks in this view"
          description="Try switching tabs or adjusting your filters."
        />
      ) : (
        <div className="space-y-3">
          {visibleTasks.map((t) => {
            const borderCls = t.is_overdue
              ? 'border-l-rose-600'
              : t.status === 'Completed'
              ? 'border-l-emerald-600'
              : 'border-l-violet-600';
            return (
              <div
                key={t.id}
                className={`card border-l-4 ${borderCls} flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center`}
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className={`text-sm font-bold ${t.status === 'Completed' ? 'line-through text-slate-400' : 'text-slate-900 dark:text-white'}`}>
                      {t.title}
                    </h3>
                    <StatusBadge status={t.status} isOverdue={t.is_overdue} />
                    <PriorityBadge priority={t.priority} />
                  </div>
                  <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                    <span>{t.employee_name} ({t.employee_code})</span>
                    <span>Owner: <strong className="text-slate-700 dark:text-slate-200">{t.responsible_person}</strong></span>
                    <span className={`inline-flex items-center gap-1 ${t.is_overdue ? 'font-semibold text-rose-600 dark:text-rose-400' : ''}`}>
                      <Calendar className="h-3.5 w-3.5" />
                      {t.due_date ? t.due_date : 'No deadline set'}
                    </span>
                  </p>
                  {t.meeting_title && (
                    <p className="mt-0.5 text-[11px] text-slate-400">Source: {t.meeting_title}</p>
                  )}
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <button
                    onClick={() => toggleComplete(t)}
                    className={t.status === 'Completed' ? 'btn-secondary px-3 py-1.5 text-xs' : 'btn-primary px-3 py-1.5 text-xs'}
                  >
                    {t.status === 'Completed' ? 'Reopen' : 'Complete'}
                  </button>
                  <button
                    onClick={() => openEdit(t)}
                    className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:hover:bg-navy-800 dark:hover:text-white"
                    title="Edit task"
                  >
                    <Edit3 className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => removeTask(t)}
                    className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                    title="Delete task"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create Task Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Follow-up Task">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Employee *</label>
            <select value={cForm.employee_pk} onChange={(e) => setCForm({ ...cForm, employee_pk: Number(e.target.value) })} className="input-field">
              {employees.map((e) => <option key={e.id} value={e.id}>{e.name} ({e.employee_id})</option>)}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Task Title *</label>
            <input value={cForm.title} onChange={(e) => setCForm({ ...cForm, title: e.target.value })} className="input-field" required placeholder="Send policy confirmation letter" />
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Owner</label>
              <input value={cForm.responsible_person} onChange={(e) => setCForm({ ...cForm, responsible_person: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Deadline (optional)</label>
              <input type="date" value={cForm.due_date} onChange={(e) => setCForm({ ...cForm, due_date: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Priority</label>
              <select value={cForm.priority} onChange={(e) => setCForm({ ...cForm, priority: e.target.value })} className="input-field">
                {TASK_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Task</button>
          </div>
        </form>
      </Modal>

      {/* Edit Task Modal */}
      <Modal open={!!editTask} onClose={() => setEditTask(null)} title="Update Follow-up Task" subtitle={editTask?.title}>
        <form onSubmit={saveEdit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Status</label>
              <select value={eForm.status} onChange={(e) => setEForm({ ...eForm, status: e.target.value })} className="input-field">
                {TASK_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Priority</label>
              <select value={eForm.priority} onChange={(e) => setEForm({ ...eForm, priority: e.target.value })} className="input-field">
                {TASK_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Responsible Owner</label>
              <input value={eForm.responsible_person} onChange={(e) => setEForm({ ...eForm, responsible_person: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Deadline (leave blank to clear)</label>
              <input type="date" value={eForm.due_date} onChange={(e) => setEForm({ ...eForm, due_date: e.target.value })} className="input-field" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTask(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Changes</button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
