import React, { useEffect, useState } from 'react';
import {
  Search,
  UserPlus,
  Edit3,
  Trash2,
  Eye,
  FileDown,
  Users,
  Mail,
  Phone,
  Building2,
} from 'lucide-react';
import { apiRequest, downloadDocumentFile } from '../lib/api';
import { DEPARTMENTS, EMPLOYEE_STATUSES, type Employee, type EmployeeDetail } from '../types';
import {
  Avatar,
  EmptyState,
  Modal,
  PageLoader,
  PriorityBadge,
  SentimentBadge,
  StatusBadge,
} from '../components/UI';

const emptyForm = {
  employee_id: '',
  name: '',
  email: '',
  department: DEPARTMENTS[0],
  designation: '',
  phone: '',
  manager_name: '',
  status: 'Active',
};

export const EmployeesPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ notify }) => {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [dept, setDept] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');

  // Add/Edit modal
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Employee | null>(null);
  const [form, setForm] = useState(emptyForm);
  const [managers, setManagers] = useState<{ name: string; label: string }[]>([]);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  // Detail modal
  const [detail, setDetail] = useState<EmployeeDetail | null>(null);
  const [detailTab, setDetailTab] = useState<'meetings' | 'tasks' | 'documents'>('meetings');
  const [deleteTarget, setDeleteTarget] = useState<Employee | null>(null);

  const load = async () => {
    try {
      const qs = new URLSearchParams();
      if (search.trim()) qs.set('search', search.trim());
      if (dept !== 'All') qs.set('department', dept);
      if (statusFilter !== 'All') qs.set('status', statusFilter);
      const res = await apiRequest<Employee[]>(`/api/employees?${qs.toString()}`);
      setEmployees(res);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load employees.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [search, dept, statusFilter]);

  const loadManagers = async (excludeId?: number) => {
    try {
      const qs = excludeId ? `?exclude_id=${excludeId}` : '';
      const list = await apiRequest<{ name: string; label: string }[]>(`/api/employees/managers${qs}`);
      setManagers(list);
    } catch {
      setManagers([]);
    }
  };

  const openAdd = async () => {
    setEditing(null);
    setFormError('');
    let suggested = 'EMP-1011';
    try {
      const [r] = await Promise.all([
        apiRequest<{ employee_id: string }>('/api/employees/next-id'),
        loadManagers(),
      ]);
      suggested = r.employee_id;
    } catch {
      await loadManagers();
    }
    setForm({ ...emptyForm, employee_id: suggested });
    setFormOpen(true);
  };

  const openEdit = async (emp: Employee) => {
    setEditing(emp);
    setFormError('');
    await loadManagers(emp.id);
    setForm({
      employee_id: emp.employee_id,
      name: emp.name,
      email: emp.email,
      department: emp.department,
      designation: emp.designation,
      phone: emp.phone,
      manager_name: emp.manager_name,
      status: emp.status,
    });
    setFormOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    if (!form.employee_id.trim() || !form.name.trim() || !form.email.trim() || !form.designation.trim()) {
      setFormError('Please fill in all required fields.');
      return;
    }
    setSaving(true);
    try {
      if (editing) {
        await apiRequest(`/api/employees/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(form),
        });
        notify('success', `Updated ${form.name}.`);
      } else {
        await apiRequest('/api/employees', {
          method: 'POST',
          body: JSON.stringify(form),
        });
        notify('success', `Added ${form.name} to directory.`);
      }
      setFormOpen(false);
      load();
    } catch (err: any) {
      setFormError(err?.message || 'Unable to save employee.');
    } finally {
      setSaving(false);
    }
  };

  const openDetail = async (emp: Employee) => {
    try {
      const res = await apiRequest<EmployeeDetail>(`/api/employees/${emp.id}`);
      setDetailTab('meetings');
      setDetail(res);
    } catch (err: any) {
      notify('error', err?.message || 'Could not load employee profile.');
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiRequest(`/api/employees/${deleteTarget.id}`, { method: 'DELETE' });
      notify('success', `Removed ${deleteTarget.name}.`);
      setDeleteTarget(null);
      if (detail?.employee.id === deleteTarget.id) setDetail(null);
      load();
    } catch (err: any) {
      notify('error', err?.message || 'Failed to delete employee.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Employee CRM
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Searchable directory with employee-wise meeting history, follow-ups, and documents.
          </p>
        </div>
        <button onClick={openAdd} className="btn-primary shrink-0">
          <UserPlus className="h-4 w-4" />
          Add Employee
        </button>
      </div>

      {/* Filters */}
      <div className="card flex flex-col gap-3 p-4 md:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, ID, email, department or designation..."
            className="input-field pl-10"
          />
        </div>
        <select value={dept} onChange={(e) => setDept(e.target.value)} className="input-field md:w-48">
          <option value="All">All Departments</option>
          {DEPARTMENTS.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field md:w-40">
          <option value="All">All Statuses</option>
          {EMPLOYEE_STATUSES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {loading ? (
        <PageLoader label="Loading employee directory..." />
      ) : employees.length === 0 ? (
        <EmptyState
          icon={<Users className="h-6 w-6" />}
          title="No employees found"
          description="Try adjusting your search criteria or register a new employee."
          action={<button onClick={openAdd} className="btn-primary">Add Employee</button>}
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-navy-950/60 dark:text-slate-400">
                <tr>
                  <th className="px-5 py-3.5">Employee</th>
                  <th className="px-4 py-3.5">ID</th>
                  <th className="px-4 py-3.5">Department</th>
                  <th className="px-4 py-3.5">Manager</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5 text-center">Activity</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {employees.map((emp) => (
                  <tr
                    key={emp.id}
                    className="hover:bg-slate-50/80 dark:hover:bg-navy-800/40 transition-colors"
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <Avatar name={emp.name} size="md" />
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-slate-900 dark:text-white">
                            {emp.name}
                          </div>
                          <div className="truncate text-xs text-slate-500 dark:text-slate-400">
                            {emp.designation} • {emp.email}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono text-xs font-semibold text-slate-600 dark:text-slate-300">
                      {emp.employee_id}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                      {emp.department}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600 dark:text-slate-400">
                      {emp.manager_name || '—'}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={emp.status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-center text-xs text-slate-600 dark:text-slate-300">
                      <span className="font-semibold text-indigo-700 dark:text-indigo-300">{emp.meeting_count}</span> mtg ·{' '}
                      <span className="font-semibold text-violet-700 dark:text-violet-300">{emp.open_task_count}</span> open ·{' '}
                      <span className="font-semibold text-emerald-700 dark:text-emerald-300">{emp.document_count}</span> doc
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => openDetail(emp)}
                          title="View profile & history"
                          className="rounded-lg p-2 text-slate-500 hover:bg-violet-50 hover:text-violet-700 dark:hover:bg-violet-950/60 dark:hover:text-violet-300"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => openEdit(emp)}
                          title="Edit employee"
                          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:hover:bg-navy-800 dark:hover:text-white"
                        >
                          <Edit3 className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(emp)}
                          title="Delete employee"
                          className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Add / Edit Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? `Edit ${editing.name}` : 'Add New Employee'}
        subtitle="Store core HR directory and reporting details."
      >
        {formError && (
          <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
            {formError}
          </div>
        )}
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Employee ID *</label>
              <input className="input-field" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Full Name *</label>
              <input className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required placeholder="e.g. Anjali Verma" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Work Email *</label>
              <input type="email" className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required placeholder="anjali@company.com" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Department *</label>
              <select className="input-field" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                {DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Designation *</label>
              <input className="input-field" value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} required placeholder="Senior Product Designer" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Reporting Manager (Existing Org Members Only)
              </label>
              <select
                className="input-field"
                value={form.manager_name}
                onChange={(e) => setForm({ ...form, manager_name: e.target.value })}
              >
                <option value="">No Manager (Top-level)</option>
                {managers.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Phone</label>
              <input className="input-field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+91-98765-00000" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Status</label>
              <select className="input-field" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                {EMPLOYEE_STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFormOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Saving...' : editing ? 'Save Changes' : 'Create Employee'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirm Modal */}
      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Delete Employee Record?"
        subtitle="This will also remove all associated meetings, follow-up tasks, and documents."
        maxWidth="max-w-md"
      >
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Are you sure you want to permanently delete <strong>{deleteTarget?.name}</strong> ({deleteTarget?.employee_id})?
        </p>
        <div className="mt-6 flex justify-end gap-2">
          <button onClick={() => setDeleteTarget(null)} className="btn-secondary">Cancel</button>
          <button
            onClick={confirmDelete}
            className="inline-flex items-center justify-center rounded-xl bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-rose-700 transition"
          >
            Delete Permanently
          </button>
        </div>
      </Modal>

      {/* Employee Detail History Modal */}
      <Modal
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail?.employee.name || ''}
        subtitle={detail ? `${detail.employee.employee_id} • ${detail.employee.designation}` : ''}
        maxWidth="max-w-3xl"
      >
        {detail && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-navy-950/60">
              <Avatar name={detail.employee.name} size="lg" />
              <div className="min-w-0 flex-1 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={detail.employee.status} />
                  <span className="inline-flex items-center gap-1"><Building2 className="h-3.5 w-3.5" /> {detail.employee.department}</span>
                  <span>Manager: <strong>{detail.employee.manager_name || '—'}</strong></span>
                </div>
                <div className="flex flex-wrap items-center gap-4">
                  <span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5" /> {detail.employee.email}</span>
                  {detail.employee.phone && <span className="inline-flex items-center gap-1"><Phone className="h-3.5 w-3.5" /> {detail.employee.phone}</span>}
                </div>
              </div>
            </div>

            <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
              {([
                ['meetings', `Meetings (${detail.meetings.length})`],
                ['tasks', `Follow-ups (${detail.tasks.length})`],
                ['documents', `Documents (${detail.documents.length})`],
              ] as const).map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setDetailTab(key)}
                  className={`border-b-2 px-3 py-2 text-xs font-semibold transition ${
                    detailTab === key
                      ? 'border-violet-600 text-violet-700 dark:text-violet-400'
                      : 'border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-white'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {detailTab === 'meetings' && (
              <div className="space-y-3">
                {detail.meetings.length === 0 ? (
                  <p className="text-sm text-slate-500">No meetings recorded yet.</p>
                ) : (
                  detail.meetings.map((m) => (
                    <div key={m.id} className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h4 className="text-sm font-bold text-slate-900 dark:text-white">{m.title}</h4>
                        <div className="flex items-center gap-2">
                          <SentimentBadge sentiment={m.sentiment} />
                          <span className="text-xs text-slate-500">{m.meeting_date}</span>
                        </div>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{m.summary}</p>
                    </div>
                  ))
                )}
              </div>
            )}

            {detailTab === 'tasks' && (
              <div className="space-y-2.5">
                {detail.tasks.length === 0 ? (
                  <p className="text-sm text-slate-500">No follow-up tasks yet.</p>
                ) : (
                  detail.tasks.map((t) => (
                    <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-4 py-3 dark:border-slate-800">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-900 dark:text-white">{t.title}</span>
                          <StatusBadge status={t.status} isOverdue={t.is_overdue} />
                          <PriorityBadge priority={t.priority} />
                        </div>
                        <p className="mt-0.5 text-xs text-slate-500">
                          Owner: {t.responsible_person} • Deadline: {t.due_date || 'Not set'}
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {detailTab === 'documents' && (
              <div className="space-y-2.5">
                {detail.documents.length === 0 ? (
                  <p className="text-sm text-slate-500">No documents saved for this employee yet.</p>
                ) : (
                  detail.documents.map((d) => (
                    <div key={d.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 px-4 py-3 dark:border-slate-800">
                      <div>
                        <p className="text-sm font-semibold text-slate-900 dark:text-white">{d.title}</p>
                        <p className="text-xs text-slate-500">{d.doc_type} • {d.created_at}</p>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => downloadDocumentFile(d.id, 'pdf', d.title).catch((e) => notify('error', e.message))}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <FileDown className="h-3.5 w-3.5" /> PDF
                        </button>
                        <button
                          onClick={() => downloadDocumentFile(d.id, 'docx', d.title).catch((e) => notify('error', e.message))}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <FileDown className="h-3.5 w-3.5" /> DOCX
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
