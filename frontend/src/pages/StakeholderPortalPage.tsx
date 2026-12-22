import React, { useEffect, useState } from 'react';
import { CheckCircle2, Save, Send, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { BrandLogo } from '../components/BrandLogo';
import { PageLoader } from '../components/UI';

export const StakeholderPortalPage: React.FC<{ token: string }> = ({ token }) => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [stakeholder, setStakeholder] = useState<any>(null);
  const [cycle, setCycle] = useState<any>(null);
  const [savedMsg, setSavedMsg] = useState('');
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    monthly_targets: '',
    target_value: '' as string,
    actual_value: '' as string,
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
  });

  useEffect(() => {
    const load = async () => {
      try {
        const res = await apiRequest<any>(`/api/briefings/portal/${encodeURIComponent(token)}`);
        setStakeholder(res.stakeholder);
        setCycle(res.cycle);
        if (res.update) {
          const u = res.update;
          setForm({
            monthly_targets: u.monthly_targets || '',
            target_value: u.target_value ?? '',
            actual_value: u.actual_value ?? '',
            metric_unit: u.metric_unit || '%',
            actual_achievements: u.actual_achievements || '',
            key_accomplishments: u.key_accomplishments || '',
            pending_work: u.pending_work || '',
            challenges_blockers: u.challenges_blockers || '',
            has_critical_blocker: !!u.has_critical_blocker,
            dependencies_text: u.dependencies_text || '',
            resources_required: u.resources_required || '',
            decisions_required: u.decisions_required || '',
            next_month_goals: u.next_month_goals || '',
          });
        }
      } catch (err: any) {
        setError(err?.message || 'Invalid or expired submission link.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [token]);

  const handleSave = async (status: 'Draft' | 'Submitted') => {
    setSavedMsg('');
    setError('');
    if (status === 'Submitted' && !form.actual_achievements.trim()) {
      setError('Please enter Actual Achievements before submitting.');
      return;
    }
    setSaving(true);
    try {
      await apiRequest(`/api/briefings/portal/${encodeURIComponent(token)}`, {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          target_value: form.target_value === '' ? null : Number(form.target_value),
          actual_value: form.actual_value === '' ? null : Number(form.actual_value),
          submission_status: status,
        }),
      });
      setSavedMsg(
        status === 'Submitted'
          ? 'Your monthly update has been submitted to HR!'
          : 'Draft saved successfully. You can return anytime using this link.'
      );
    } catch (err: any) {
      setError(err?.message || 'Failed to save update.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <PageLoader label="Loading stakeholder submission portal..." />;

  if (error && !stakeholder) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6 dark:bg-navy-950">
        <div className="card max-w-md p-6 text-center">
          <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-rose-600" />
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Access Denied</h2>
          <p className="mt-1 text-sm text-slate-500">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 pb-12 dark:bg-navy-950">
      <header className="border-b-4 border-violet-600 bg-navy-900 px-6 py-4 text-white">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-4">
          <BrandLogo />
          <div className="text-right text-xs">
            <div className="font-semibold text-violet-300">{cycle?.title}</div>
            <div className="text-slate-300">Deadline: {cycle?.submission_deadline}</div>
          </div>
        </div>
      </header>

      <main className="mx-auto mt-8 max-w-4xl px-4">
        <div className="card space-y-5 p-6 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 dark:border-slate-800">
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">
                Monthly Stakeholder Update — {stakeholder.department}
              </h1>
              <p className="text-xs text-slate-500">
                Submitted by <strong>{stakeholder.name}</strong> ({stakeholder.designation}) • {cycle?.reporting_month}
              </p>
            </div>
            <span className="rounded-full bg-violet-100 px-3 py-1 text-xs font-semibold text-violet-700">
              Token-Verified Access
            </span>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-700">
              {error}
            </div>
          )}
          {savedMsg && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {savedMsg}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Monthly Targets (Description)</label>
              <input className="input-field" value={form.monthly_targets} onChange={(e) => setForm({ ...form, monthly_targets: e.target.value })} placeholder="e.g. Hire 12 engineers" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Numeric Target</label>
              <input type="number" step="any" className="input-field" value={form.target_value} onChange={(e) => setForm({ ...form, target_value: e.target.value })} placeholder="Optional" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Actual Value ({form.metric_unit})</label>
              <div className="flex gap-2">
                <input type="number" step="any" className="input-field" value={form.actual_value} onChange={(e) => setForm({ ...form, actual_value: e.target.value })} placeholder="Optional" />
                <input className="input-field w-20" value={form.metric_unit} onChange={(e) => setForm({ ...form, metric_unit: e.target.value })} placeholder="%" />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Actual Achievements *</label>
              <textarea rows={3} className="input-field" value={form.actual_achievements} onChange={(e) => setForm({ ...form, actual_achievements: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Key Accomplishments</label>
              <textarea rows={3} className="input-field" value={form.key_accomplishments} onChange={(e) => setForm({ ...form, key_accomplishments: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Pending Work</label>
              <textarea rows={2} className="input-field" value={form.pending_work} onChange={(e) => setForm({ ...form, pending_work: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Challenges &amp; Blockers</label>
              <textarea rows={2} className="input-field" value={form.challenges_blockers} onChange={(e) => setForm({ ...form, challenges_blockers: e.target.value })} />
              <label className="mt-2 inline-flex items-center gap-2 text-xs font-medium text-rose-700 dark:text-rose-300">
                <input type="checkbox" checked={form.has_critical_blocker} onChange={(e) => setForm({ ...form, has_critical_blocker: e.target.checked })} />
                Mark as Critical Blocker (triggers RED alert)
              </label>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Dependencies on Other Departments</label>
              <textarea rows={2} className="input-field" value={form.dependencies_text} onChange={(e) => setForm({ ...form, dependencies_text: e.target.value })} placeholder="e.g. Blocked because Finance has not approved hiring budget" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Resources Required</label>
              <textarea rows={2} className="input-field" value={form.resources_required} onChange={(e) => setForm({ ...form, resources_required: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Decisions Required from Management</label>
              <textarea rows={2} className="input-field" value={form.decisions_required} onChange={(e) => setForm({ ...form, decisions_required: e.target.value })} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Next Month's Goals</label>
              <textarea rows={2} className="input-field" value={form.next_month_goals} onChange={(e) => setForm({ ...form, next_month_goals: e.target.value })} />
            </div>
          </div>

          <div className="flex flex-wrap gap-3 pt-2">
            <button type="button" disabled={saving} onClick={() => handleSave('Draft')} className="btn-secondary">
              <Save className="h-4 w-4" /> Save Draft
            </button>
            <button type="button" disabled={saving} onClick={() => handleSave('Submitted')} className="btn-primary">
              <Send className="h-4 w-4" /> Submit Final Update
            </button>
          </div>
        </div>
      </main>
    </div>
  );
};
