import React from 'react';
import { StatusBadge } from './UI';

export const DocumentPreview: React.FC<{ content: Record<string, any> }> = ({ content }) => {
  const docType = content?.doc_type || 'Meeting Minutes';
  const emp = content?.employee || {};
  const items: any[] = content?.action_items || [];
  const meeting = content?.meeting || {};
  const metrics = content?.metrics || {};
  const meetings: any[] = content?.meetings || [];

  return (
    <div className="mx-auto max-w-4xl overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-xl dark:border-slate-700">
      {/* Navy & Violet Paper Banner */}
      <div className="border-b-4 border-violet-600 bg-gradient-to-r from-navy-900 via-navy-800 to-indigo-950 px-6 py-5 text-white sm:px-8">
        <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-violet-300">
          HR Connect AI • Official Record
        </p>
        <h3 className="mt-1 text-lg font-bold sm:text-xl">{content?.title || docType}</h3>
        <p className="mt-1 text-xs text-slate-300">
          Document Type: {docType} &nbsp;|&nbsp; Generated: {content?.generated_date || '—'}
        </p>
      </div>

      <div className="space-y-6 p-5 sm:p-8">
        {/* Employee Grid */}
        <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3">
          {[
            ['Employee Name', emp.name],
            ['Employee ID', emp.employee_id],
            ['Department', emp.department],
            ['Designation', emp.designation],
            ['Email', emp.email],
            ['Reporting Manager', emp.manager_name || 'Not Assigned'],
          ].map(([label, val]) => (
            <div key={String(label)} className="min-w-0">
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{label}</div>
              <div className="truncate text-xs font-semibold text-slate-900 sm:text-sm">{val || '—'}</div>
            </div>
          ))}
        </div>

        {docType === 'Meeting Minutes' ? (
          <>
            <div className="grid grid-cols-2 gap-3 rounded-xl border-l-4 border-violet-600 bg-violet-50/70 px-4 py-3 text-xs sm:grid-cols-4">
              <div><span className="text-slate-500">Date:</span> <strong>{meeting.meeting_date || '—'}</strong></div>
              <div><span className="text-slate-500">Category:</span> <strong>{meeting.meeting_type || '—'}</strong></div>
              <div><span className="text-slate-500">Sentiment:</span> <strong>{meeting.sentiment || 'Neutral'}</strong></div>
              <div><span className="text-slate-500">Engine:</span> <strong>{meeting.ai_source || '—'}</strong></div>
            </div>

            <div>
              <h4 className="mb-2 border-b-2 border-violet-600 pb-1 text-sm font-bold text-slate-900">
                Executive Summary
              </h4>
              <p className="text-sm leading-relaxed text-slate-700">{meeting.summary || 'No summary provided.'}</p>
            </div>

            {Array.isArray(meeting.key_points) && meeting.key_points.length > 0 && (
              <div>
                <h4 className="mb-2 border-b border-slate-200 pb-1 text-sm font-bold text-slate-900">
                  Key Discussion Points
                </h4>
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {meeting.key_points.map((kp: string, idx: number) => (
                    <li key={idx}>{kp}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {[
                ['Meetings', metrics.total_meetings ?? 0, 'bg-violet-50 text-slate-900 border-violet-200'],
                ['Total Tasks', metrics.total_tasks ?? 0, 'bg-violet-50 text-slate-900 border-violet-200'],
                ['Completed', metrics.completed_tasks ?? 0, 'bg-emerald-50 text-emerald-800 border-emerald-200'],
                ['Pending', metrics.pending_tasks ?? 0, 'bg-amber-50 text-amber-800 border-amber-200'],
                ['Overdue', metrics.overdue_tasks ?? 0, 'bg-rose-50 text-rose-800 border-rose-200'],
              ].map(([lbl, val, cls]) => (
                <div key={String(lbl)} className={`rounded-xl border p-3 text-center ${cls}`}>
                  <div className="text-xl font-extrabold">{val}</div>
                  <div className="text-[10px] font-bold uppercase tracking-wider opacity-75">{lbl}</div>
                </div>
              ))}
            </div>

            <div>
              <h4 className="mb-3 border-b-2 border-violet-600 pb-1 text-sm font-bold text-slate-900">
                Interaction History
              </h4>
              {meetings.length === 0 ? (
                <p className="text-sm text-slate-500">No meetings recorded yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {meetings.map((m: any, idx: number) => (
                    <div key={idx} className="rounded-r-lg border-l-4 border-violet-600 bg-slate-50 px-4 py-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {idx + 1}. {m.title}
                        </span>
                        <span className="text-xs text-slate-500">
                          {m.meeting_date} • {m.meeting_type}
                        </span>
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">{m.summary}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {/* Action Items Table */}
        <div>
          <h4 className="mb-2 border-b-2 border-violet-600 pb-1 text-sm font-bold text-slate-900">
            Action Items &amp; Follow-up Tracker
          </h4>
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full min-w-[540px] border-collapse text-left text-xs">
              <thead>
                <tr className="bg-navy-900 text-white">
                  <th className="px-3 py-2.5 font-semibold">#</th>
                  <th className="px-3 py-2.5 font-semibold">Action Item</th>
                  <th className="px-3 py-2.5 font-semibold">Owner</th>
                  <th className="px-3 py-2.5 font-semibold">Deadline</th>
                  <th className="px-3 py-2.5 font-semibold">Priority</th>
                  <th className="px-3 py-2.5 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-4 text-center text-slate-500">
                      No action items recorded.
                    </td>
                  </tr>
                ) : (
                  items.map((it, idx) => (
                    <tr key={idx} className={idx % 2 === 1 ? 'bg-slate-50' : 'bg-white'}>
                      <td className="border-t border-slate-200 px-3 py-2.5 text-slate-500">{idx + 1}</td>
                      <td className="border-t border-slate-200 px-3 py-2.5 font-medium text-slate-900">{it.title}</td>
                      <td className="border-t border-slate-200 px-3 py-2.5 text-slate-700">{it.responsible_person}</td>
                      <td className="border-t border-slate-200 px-3 py-2.5 text-slate-700">{it.due_date || 'Not set'}</td>
                      <td className="border-t border-slate-200 px-3 py-2.5 text-slate-700">{it.priority}</td>
                      <td className="border-t border-slate-200 px-3 py-2.5">
                        <StatusBadge status={it.status || 'Pending'} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-6 py-3 text-[11px] text-slate-500">
        <span>HR Connect AI • Confidential Internal HR Record</span>
        <span>Generated {content?.generated_date || '—'}</span>
      </div>
    </div>
  );
};
