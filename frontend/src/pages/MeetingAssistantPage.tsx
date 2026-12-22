import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Sparkles,
  Plus,
  Trash2,
  CheckCircle2,
  FileDown,
  RotateCcw,
  Calendar,
} from 'lucide-react';
import { apiRequest, downloadDocumentFile } from '../lib/api';
import {
  MEETING_TYPES,
  TASK_PRIORITIES,
  type ActionItemDraft,
  type AnalyzeMeetingResponse,
  type DocumentRecord,
  type Employee,
  type Meeting,
  type Task,
} from '../types';
import { PageLoader, SentimentBadge } from '../components/UI';
import { DocumentPreview } from '../components/DocumentPreview';

const DEMO_NOTES = 'Rahul requested work from home. Manager approval is required. HR must send confirmation by Friday.';

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export const MeetingAssistantPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ notify }) => {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);

  const [selectedEmpId, setSelectedEmpId] = useState<number | ''>('');
  const [meetingDate, setMeetingDate] = useState(todayIso());
  const [rawNotes, setRawNotes] = useState('');
  const [analyzing, setAnalyzing] = useState(false);

  // Editable AI Draft
  const [draft, setDraft] = useState<AnalyzeMeetingResponse | null>(null);
  const [title, setTitle] = useState('');
  const [meetingType, setMeetingType] = useState(MEETING_TYPES[0]);
  const [sentiment, setSentiment] = useState('Neutral');
  const [summary, setSummary] = useState('');
  const [keyPointsText, setKeyPointsText] = useState('');
  const [actionItems, setActionItems] = useState<ActionItemDraft[]>([]);
  const [approving, setApproving] = useState(false);

  // Saved result
  const [savedResult, setSavedResult] = useState<{
    meeting: Meeting;
    tasks: Task[];
    document: DocumentRecord;
  } | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const list = await apiRequest<Employee[]>('/api/employees');
        setEmployees(list);
        if (list.length > 0) setSelectedEmpId(list[0].id);
      } catch (err: any) {
        notify('error', err?.message || 'Failed to load employees.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const populateDraft = (res: AnalyzeMeetingResponse) => {
    setDraft(res);
    setTitle(res.title);
    setMeetingType(res.meeting_type);
    setSentiment(res.sentiment);
    setSummary(res.summary);
    setKeyPointsText(res.key_points.join('\n'));
    setActionItems(res.action_items.map((a) => ({ ...a })));
    setSavedResult(null);
  };

  const runAnalyze = async (empId: number, notes: string, mDate: string) => {
    setAnalyzing(true);
    try {
      const res = await apiRequest<AnalyzeMeetingResponse>('/api/meetings/analyze', {
        method: 'POST',
        body: JSON.stringify({
          employee_pk: empId,
          meeting_date: mDate,
          raw_notes: notes,
        }),
      });
      populateDraft(res);
      notify('success', `Generated draft using ${res.ai_source}. Review and edit before approval.`);
    } catch (err: any) {
      notify('error', err?.message || 'Could not analyze meeting notes.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleLoadDemo = async () => {
    if (employees.length === 0) {
      notify('error', 'Please add an employee first.');
      return;
    }
    const rahul = employees.find((e) => e.name.toLowerCase().includes('rahul')) || employees[0];
    setSelectedEmpId(rahul.id);
    setRawNotes(DEMO_NOTES);
    await runAnalyze(rahul.id, DEMO_NOTES, meetingDate);
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEmpId) {
      notify('error', 'Please select an employee.');
      return;
    }
    if (rawNotes.trim().length < 5) {
      notify('error', 'Please enter at least a short meeting note.');
      return;
    }
    await runAnalyze(Number(selectedEmpId), rawNotes.trim(), meetingDate);
  };

  const updateAction = (idx: number, patch: Partial<ActionItemDraft>) => {
    setActionItems((prev) => prev.map((it, i) => (i === idx ? { ...it, ...patch } : it)));
  };

  const addActionRow = () => {
    setActionItems((prev) => [
      ...prev,
      { title: '', description: '', responsible_person: 'HR', due_date: null, priority: 'Medium' },
    ]);
  };

  const removeActionRow = (idx: number) => {
    setActionItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleApprove = async () => {
    if (!draft) return;
    if (!title.trim() || !summary.trim()) {
      notify('error', 'Meeting title and summary are required.');
      return;
    }
    const cleanItems = actionItems
      .filter((a) => a.title.trim())
      .map((a) => ({ ...a, due_date: a.due_date ? a.due_date : null }));

    setApproving(true);
    try {
      const saved = await apiRequest<{ meeting: Meeting; tasks: Task[]; document: DocumentRecord }>(
        '/api/meetings/approve',
        {
          method: 'POST',
          body: JSON.stringify({
            employee_pk: draft.employee_pk,
            meeting_date: draft.meeting_date,
            title: title.trim(),
            meeting_type: meetingType,
            sentiment,
            raw_notes: draft.raw_notes,
            summary: summary.trim(),
            key_points: keyPointsText.split('\n').map((s) => s.trim()).filter(Boolean),
            ai_source: draft.ai_source,
            action_items: cleanItems,
          }),
        }
      );
      setSavedResult(saved);
      setDraft(null);
      notify('success', `Saved meeting minutes and ${saved.tasks.length} follow-up task(s) together.`);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to approve and save.');
    } finally {
      setApproving(false);
    }
  };

  const resetAll = () => {
    setRawNotes('');
    setDraft(null);
    setSavedResult(null);
  };

  if (loading) return <PageLoader label="Preparing AI Meeting Assistant..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            AI Meeting Assistant
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Convert raw HR notes into editable summaries, assigned follow-ups, and approved minutes.
          </p>
        </div>
        <button onClick={handleLoadDemo} disabled={analyzing} className="btn-primary shrink-0">
          <Sparkles className="h-4 w-4" />
          One-Click WFH Demo
        </button>
      </div>

      {/* Step 1: Notes Input */}
      <form onSubmit={handleGenerate} className="card space-y-4 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            1. Select Employee &amp; Enter Unstructured Notes
          </h2>
          <span className="rounded-full bg-violet-50 px-3 py-1 text-[11px] font-semibold text-violet-700 dark:bg-violet-950/60 dark:text-violet-300">
            Deadlines bind strictly to the task that states them
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Employee *</label>
            <select
              value={selectedEmpId}
              onChange={(e) => setSelectedEmpId(Number(e.target.value))}
              className="input-field"
              required
            >
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.name} ({e.employee_id} • {e.department})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Meeting Date</label>
            <input
              type="date"
              value={meetingDate}
              onChange={(e) => setMeetingDate(e.target.value)}
              className="input-field"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Meeting Notes *
          </label>
          <textarea
            rows={4}
            value={rawNotes}
            onChange={(e) => setRawNotes(e.target.value)}
            placeholder={DEMO_NOTES}
            className="input-field resize-y"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="submit" disabled={analyzing} className="btn-primary">
            <Sparkles className="h-4 w-4" />
            {analyzing ? 'Analyzing Notes...' : 'Generate Summary & Actions'}
          </button>
          <button type="button" onClick={resetAll} className="btn-secondary">
            <RotateCcw className="h-4 w-4" /> Clear
          </button>
        </div>
      </form>

      {/* Step 2: Review & Edit Draft */}
      {draft && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="card space-y-5 border-violet-300/80 p-5 dark:border-violet-800/70 sm:p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                2. Review &amp; Edit Before Approval
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Employee: <strong>{draft.employee_name}</strong> ({draft.employee_code}) • Engine: <strong>{draft.ai_source}</strong>
              </p>
            </div>
            <SentimentBadge sentiment={sentiment} />
          </div>

          {draft.fallback_reason && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
              {draft.fallback_reason}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className="md:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Meeting Title *</label>
              <input value={title} onChange={(e) => setTitle(e.target.value)} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Category</label>
              <select value={meetingType} onChange={(e) => setMeetingType(e.target.value)} className="input-field">
                {MEETING_TYPES.map((mt) => <option key={mt} value={mt}>{mt}</option>)}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Sentiment</label>
              <select value={sentiment} onChange={(e) => setSentiment(e.target.value)} className="input-field">
                <option value="Positive">Positive</option>
                <option value="Neutral">Neutral</option>
                <option value="Needs Attention">Needs Attention</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Editable Executive Summary *
            </label>
            <textarea rows={3} value={summary} onChange={(e) => setSummary(e.target.value)} className="input-field" />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Key Discussion Points (one per line)
            </label>
            <textarea rows={3} value={keyPointsText} onChange={(e) => setKeyPointsText(e.target.value)} className="input-field" />
          </div>

          {/* Editable Action Items */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Extracted Action Items ({actionItems.length})
              </h3>
              <button type="button" onClick={addActionRow} className="btn-secondary px-3 py-1.5 text-xs">
                <Plus className="h-3.5 w-3.5" /> Add Task
              </button>
            </div>

            <div className="space-y-3">
              {actionItems.map((item, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-navy-950/60 lg:grid-cols-12 lg:items-end"
                >
                  <div className="lg:col-span-4">
                    <label className="mb-1 block text-[11px] font-semibold text-slate-500">Task Title</label>
                    <input
                      value={item.title}
                      onChange={(e) => updateAction(idx, { title: e.target.value })}
                      className="input-field py-2 text-xs"
                      placeholder="Action item"
                    />
                  </div>
                  <div className="lg:col-span-3">
                    <label className="mb-1 block text-[11px] font-semibold text-slate-500">Responsible Owner</label>
                    <input
                      value={item.responsible_person}
                      onChange={(e) => updateAction(idx, { responsible_person: e.target.value })}
                      className="input-field py-2 text-xs"
                    />
                  </div>
                  <div className="lg:col-span-2">
                    <label className="mb-1 flex items-center gap-1 text-[11px] font-semibold text-slate-500">
                      <Calendar className="h-3 w-3" /> Deadline
                    </label>
                    <input
                      type="date"
                      value={item.due_date || ''}
                      onChange={(e) => updateAction(idx, { due_date: e.target.value || null })}
                      className="input-field py-2 text-xs"
                    />
                  </div>
                  <div className="lg:col-span-2">
                    <label className="mb-1 block text-[11px] font-semibold text-slate-500">Priority</label>
                    <select
                      value={item.priority}
                      onChange={(e) => updateAction(idx, { priority: e.target.value })}
                      className="input-field py-2 text-xs"
                    >
                      {TASK_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
                    </select>
                  </div>
                  <div className="flex justify-end lg:col-span-1">
                    <button
                      type="button"
                      onClick={() => removeActionRow(idx)}
                      className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                      title="Remove task"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button type="button" onClick={handleApprove} disabled={approving} className="btn-primary">
              <CheckCircle2 className="h-4 w-4" />
              {approving ? 'Saving...' : 'Approve & Save Minutes + Tasks'}
            </button>
            <button type="button" onClick={() => setDraft(null)} className="btn-secondary">
              Discard Draft
            </button>
          </div>
        </motion.div>
      )}

      {/* Step 3: Confirmation & Preview */}
      {savedResult && (
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
          <div className="flex flex-col justify-between gap-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 dark:border-emerald-900 dark:bg-emerald-950/35 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <div>
                <h3 className="text-sm font-bold text-emerald-900 dark:text-emerald-200">
                  Approved &amp; Saved Atomically
                </h3>
                <p className="mt-0.5 text-xs text-emerald-800 dark:text-emerald-300">
                  Saved meeting minutes for <strong>{savedResult.meeting.employee_name}</strong> along with{' '}
                  <strong>{savedResult.tasks.length} follow-up task(s)</strong> to the database.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => downloadDocumentFile(savedResult.document.id, 'pdf', savedResult.document.title).catch((e) => notify('error', e.message))}
                className="btn-primary"
              >
                <FileDown className="h-4 w-4" /> Download PDF
              </button>
              <button
                onClick={() => downloadDocumentFile(savedResult.document.id, 'docx', savedResult.document.title).catch((e) => notify('error', e.message))}
                className="btn-secondary"
              >
                <FileDown className="h-4 w-4" /> Download Word
              </button>
            </div>
          </div>

          <DocumentPreview content={savedResult.document.content} />
        </motion.div>
      )}
    </div>
  );
};
