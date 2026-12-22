import React, { useEffect, useState } from 'react';
import { FileText, FileDown, Eye, Trash2, Search, Sparkles } from 'lucide-react';
import { apiRequest, downloadDocumentFile } from '../lib/api';
import type { DocumentRecord, Employee, Meeting } from '../types';
import { EmptyState, Modal, PageLoader } from '../components/UI';
import { DocumentPreview } from '../components/DocumentPreview';

export const DocumentsPage: React.FC<{
  notify: (type: 'success' | 'error', text: string) => void;
}> = ({ notify }) => {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('All');

  // Generator controls
  const [genType, setGenType] = useState<'Meeting Minutes' | 'HR Interaction Report'>('HR Interaction Report');
  const [genEmpId, setGenEmpId] = useState<number | ''>('');
  const [genMeetingId, setGenMeetingId] = useState<number | ''>('');
  const [generating, setGenerating] = useState(false);

  const [previewDoc, setPreviewDoc] = useState<DocumentRecord | null>(null);

  const loadAll = async () => {
    try {
      const qs = new URLSearchParams();
      if (search.trim()) qs.set('search', search.trim());
      if (typeFilter !== 'All') qs.set('doc_type', typeFilter);
      const [dList, eList] = await Promise.all([
        apiRequest<DocumentRecord[]>(`/api/documents?${qs.toString()}`),
        apiRequest<Employee[]>('/api/employees'),
      ]);
      setDocs(dList);
      setEmployees(eList);
      if (!genEmpId && eList.length > 0) setGenEmpId(eList[0].id);
    } catch (err: any) {
      notify('error', err?.message || 'Failed to load documents.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(loadAll, 150);
    return () => clearTimeout(t);
  }, [search, typeFilter]);

  useEffect(() => {
    if (!genEmpId) return;
    apiRequest<Meeting[]>(`/api/meetings?employee_pk=${genEmpId}`)
      .then((list) => {
        setMeetings(list);
        setGenMeetingId(list[0]?.id ?? '');
      })
      .catch(() => setMeetings([]));
  }, [genEmpId]);

  const handleGenerate = async () => {
    if (!genEmpId) return;
    if (genType === 'Meeting Minutes' && !genMeetingId) {
      notify('error', 'No meeting recorded for this employee. Choose HR Interaction Report instead.');
      return;
    }
    setGenerating(true);
    try {
      const doc = await apiRequest<DocumentRecord>('/api/documents/generate', {
        method: 'POST',
        body: JSON.stringify({
          employee_pk: Number(genEmpId),
          doc_type: genType,
          meeting_id: genType === 'Meeting Minutes' ? Number(genMeetingId) : null,
        }),
      });
      notify('success', `Generated "${doc.title}".`);
      setPreviewDoc(doc);
      loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Failed to generate document.');
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (doc: DocumentRecord) => {
    try {
      await apiRequest(`/api/documents/${doc.id}`, { method: 'DELETE' });
      notify('success', 'Document deleted.');
      if (previewDoc?.id === doc.id) setPreviewDoc(null);
      loadAll();
    } catch (err: any) {
      notify('error', err?.message || 'Could not delete document.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Document Automation
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Generate Meeting Minutes and HR Interaction Reports with live preview, PDF, and Word exports.
        </p>
      </div>

      {/* Generator Panel */}
      <div className="card space-y-4 p-5">
        <h2 className="text-sm font-bold text-slate-900 dark:text-white">Generate New Document</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12 md:items-end">
          <div className="md:col-span-3">
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Document Type</label>
            <select
              value={genType}
              onChange={(e) => setGenType(e.target.value as any)}
              className="input-field"
            >
              <option value="HR Interaction Report">HR Interaction Report</option>
              <option value="Meeting Minutes">Meeting Minutes</option>
            </select>
          </div>
          <div className={genType === 'Meeting Minutes' ? 'md:col-span-3' : 'md:col-span-6'}>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Employee</label>
            <select
              value={genEmpId}
              onChange={(e) => setGenEmpId(Number(e.target.value))}
              className="input-field"
            >
              {employees.map((e) => (
                <option key={e.id} value={e.id}>{e.name} ({e.employee_id})</option>
              ))}
            </select>
          </div>
          {genType === 'Meeting Minutes' && (
            <div className="md:col-span-3">
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">Meeting</label>
              <select
                value={genMeetingId}
                onChange={(e) => setGenMeetingId(Number(e.target.value))}
                className="input-field"
              >
                {meetings.length === 0 ? (
                  <option value="">No meetings available</option>
                ) : (
                  meetings.map((m) => (
                    <option key={m.id} value={m.id}>{m.meeting_date} — {m.title}</option>
                  ))
                )}
              </select>
            </div>
          )}
          <div className="md:col-span-3">
            <button onClick={handleGenerate} disabled={generating} className="btn-primary w-full">
              <Sparkles className="h-4 w-4" />
              {generating ? 'Generating...' : 'Generate & Preview'}
            </button>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved documents..."
            className="input-field pl-10"
          />
        </div>
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="input-field sm:w-52">
          <option value="All">All Types</option>
          <option value="Meeting Minutes">Meeting Minutes</option>
          <option value="HR Interaction Report">HR Interaction Report</option>
        </select>
      </div>

      {loading ? (
        <PageLoader label="Loading document library..." />
      ) : docs.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No documents found"
          description="Generate a Meeting Minutes record or HR Interaction Report above."
        />
      ) : (
        <div className="space-y-3">
          {docs.map((d) => (
            <div
              key={d.id}
              className="card flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center"
            >
              <div className="flex items-start gap-3 min-w-0">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300">
                  <FileText className="h-5 w-5" />
                </div>
                <div className="min-w-0">
                  <h3 className="truncate text-sm font-bold text-slate-900 dark:text-white">{d.title}</h3>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    {d.employee_name} ({d.employee_code}) • <strong>{d.doc_type}</strong> • {d.created_at}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <button onClick={() => setPreviewDoc(d)} className="btn-secondary px-3 py-1.5 text-xs">
                  <Eye className="h-3.5 w-3.5" /> Preview
                </button>
                <button
                  onClick={() => downloadDocumentFile(d.id, 'pdf', d.title).catch((e) => notify('error', e.message))}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  <FileDown className="h-3.5 w-3.5" /> PDF
                </button>
                <button
                  onClick={() => downloadDocumentFile(d.id, 'docx', d.title).catch((e) => notify('error', e.message))}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <FileDown className="h-3.5 w-3.5" /> DOCX
                </button>
                <button
                  onClick={() => handleDelete(d)}
                  className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                  title="Delete document"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Document Preview Modal */}
      <Modal
        open={!!previewDoc}
        onClose={() => setPreviewDoc(null)}
        title={previewDoc?.title || 'Document Preview'}
        subtitle={previewDoc ? `${previewDoc.doc_type} • ${previewDoc.employee_name}` : ''}
        maxWidth="max-w-4xl"
      >
        {previewDoc && (
          <div className="space-y-4">
            <div className="flex flex-wrap justify-end gap-2">
              <button
                onClick={() => downloadDocumentFile(previewDoc.id, 'pdf', previewDoc.title).catch((e) => notify('error', e.message))}
                className="btn-primary px-3.5 py-2 text-xs"
              >
                <FileDown className="h-3.5 w-3.5" /> Download PDF
              </button>
              <button
                onClick={() => downloadDocumentFile(previewDoc.id, 'docx', previewDoc.title).catch((e) => notify('error', e.message))}
                className="btn-secondary px-3.5 py-2 text-xs"
              >
                <FileDown className="h-3.5 w-3.5" /> Download Word (.docx)
              </button>
            </div>
            <DocumentPreview content={previewDoc.content} />
          </div>
        )}
      </Modal>
    </div>
  );
};
