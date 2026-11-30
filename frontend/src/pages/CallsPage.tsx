import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { callsApi } from '../api/calls';
import {
  Phone, Clock, FileText, CheckCircle2, XCircle, AlertCircle,
  Search, ChevronLeft, ChevronRight, Sparkles, MessageSquare, Shield
} from 'lucide-react';
import { clsx } from 'clsx';

export default function CallsPage() {
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedCallId, setSelectedCallId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['calls', page, statusFilter],
    queryFn: () => callsApi.list({ page, per_page: 20, status: statusFilter || undefined }),
  });

  const { data: transcriptData, isLoading: loadingTranscript } = useQuery({
    queryKey: ['call-transcript', selectedCallId],
    queryFn: () => callsApi.transcript(selectedCallId!),
    enabled: !!selectedCallId,
  });

  const { data: summaryData, isLoading: loadingSummary } = useQuery({
    queryKey: ['call-summary', selectedCallId],
    queryFn: () => callsApi.summary(selectedCallId!),
    enabled: !!selectedCallId,
  });

  const calls = data?.data?.items || [];
  const total = data?.data?.total || 0;
  const pages = data?.data?.pages || 1;

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'completed':
        return <span className="bg-emerald-50 text-emerald-700 px-2.5 py-1 rounded-full text-xs font-semibold flex items-center gap-1 w-max"><CheckCircle2 className="w-3 h-3" /> Completed</span>;
      case 'in_progress':
        return <span className="bg-indigo-50 text-indigo-700 px-2.5 py-1 rounded-full text-xs font-semibold flex items-center gap-1 w-max animate-pulse"><Phone className="w-3 h-3" /> In Progress</span>;
      case 'failed':
        return <span className="bg-rose-50 text-rose-700 px-2.5 py-1 rounded-full text-xs font-semibold flex items-center gap-1 w-max"><XCircle className="w-3 h-3" /> Failed</span>;
      case 'no_answer':
        return <span className="bg-amber-50 text-amber-700 px-2.5 py-1 rounded-full text-xs font-semibold flex items-center gap-1 w-max"><AlertCircle className="w-3 h-3" /> No Answer</span>;
      default:
        return <span className="bg-gray-100 text-gray-700 px-2.5 py-1 rounded-full text-xs font-semibold flex items-center gap-1 w-max capitalize">{status}</span>;
    }
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Calls & Transcripts</h1>
          <p className="text-gray-500 text-sm">{total} logged outbound conversations</p>
        </div>

        {/* Status filter */}
        <div className="flex items-center gap-3">
          <select
            className="input text-sm w-auto"
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          >
            <option value="">All Call Outcomes</option>
            <option value="completed">Completed</option>
            <option value="in_progress">In Progress</option>
            <option value="no_answer">No Answer</option>
            <option value="failed">Failed</option>
          </select>
        </div>
      </div>

      {/* Main Table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-gray-50 border-b border-gray-100 text-xs font-semibold text-gray-500 uppercase">
              <tr>
                <th className="px-5 py-3.5">Call ID</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5">Direction</th>
                <th className="px-5 py-3.5">Duration</th>
                <th className="px-5 py-3.5">Timestamp</th>
                <th className="px-5 py-3.5 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 text-sm">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-gray-400">Loading call history...</td>
                </tr>
              ) : calls.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-gray-400">No calls found.</td>
                </tr>
              ) : (
                calls.map((call: any) => (
                  <tr key={call.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-5 py-3.5 font-mono text-xs text-gray-600">
                      {call.id.slice(0, 8)}...
                      {call.vapi_call_id && (
                        <span className="block text-[10px] text-gray-400">Vapi: {call.vapi_call_id.slice(0, 8)}...</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      {getStatusBadge(call.status)}
                    </td>
                    <td className="px-5 py-3.5 capitalize text-gray-700">
                      {call.direction}
                    </td>
                    <td className="px-5 py-3.5 text-gray-700 font-medium">
                      {call.duration_seconds ? `${Math.round(call.duration_seconds)}s` : '—'}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-gray-400">
                      {new Date(call.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        onClick={() => setSelectedCallId(call.id)}
                        className="btn-secondary text-xs px-2.5 py-1.5 inline-flex items-center gap-1.5"
                      >
                        <FileText className="w-3.5 h-3.5 text-indigo-600" /> Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {pages > 1 && (
          <div className="flex items-center justify-between px-5 py-3 border-t border-gray-100 text-sm">
            <span className="text-gray-500">Page {page} of {pages}</span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage(p => Math.max(1, p - 1))}
                className="p-1.5 border rounded hover:bg-gray-50 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                disabled={page >= pages}
                onClick={() => setPage(p => Math.min(pages, p + 1))}
                className="p-1.5 border rounded hover:bg-gray-50 disabled:opacity-40"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Inspect Modal */}
      {selectedCallId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gray-50">
              <div>
                <h3 className="text-base font-bold text-gray-900">Call Intelligence & Transcript</h3>
                <p className="text-xs text-gray-400 font-mono">ID: {selectedCallId}</p>
              </div>
              <button
                onClick={() => setSelectedCallId(null)}
                className="p-1 text-gray-400 hover:text-gray-700 rounded-lg"
              >
                ✕
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6">
              {/* Call Summary Section */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-indigo-700 flex items-center gap-1.5 mb-2">
                  <Sparkles className="w-4 h-4" /> AI Generated Summary & Intent
                </h4>
                {loadingSummary ? (
                  <div className="text-xs text-gray-400 py-4">Extracting call intelligence...</div>
                ) : summaryData?.data ? (
                  <div className="bg-indigo-50/50 border border-indigo-100 rounded-xl p-4 space-y-3">
                    <p className="text-sm text-gray-800 leading-relaxed font-medium">
                      {summaryData.data.summary}
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-indigo-100 text-xs">
                      <div>
                        <span className="text-gray-400 block">Outcome</span>
                        <span className="font-semibold text-gray-800 capitalize">{summaryData.data.outcome}</span>
                      </div>
                      <div>
                        <span className="text-gray-400 block">Sentiment</span>
                        <span className="font-semibold text-gray-800 capitalize">{summaryData.data.sentiment}</span>
                      </div>
                      <div>
                        <span className="text-gray-400 block">Intent</span>
                        <span className="font-semibold text-gray-800">{summaryData.data.intent || '—'}</span>
                      </div>
                      <div>
                        <span className="text-gray-400 block">Follow-up Needed</span>
                        <span className="font-semibold text-gray-800">{summaryData.data.follow_up_recommended ? 'Yes' : 'No'}</span>
                      </div>
                    </div>
                    {summaryData.data.objections && (
                      <div className="pt-2 text-xs text-rose-700 bg-rose-50 p-2.5 rounded-lg border border-rose-100">
                        <strong>Objections Noted:</strong> {summaryData.data.objections}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="text-xs text-gray-400 bg-gray-50 p-3 rounded-lg border border-gray-100">
                    Summary pending or not generated for this call.
                  </div>
                )}
              </div>

              {/* Transcript Section */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-500 flex items-center gap-1.5 mb-2">
                  <MessageSquare className="w-4 h-4" /> Full Conversation Transcript
                </h4>
                {loadingTranscript ? (
                  <div className="text-xs text-gray-400 py-4">Fetching transcript...</div>
                ) : transcriptData?.data?.transcript_text ? (
                  <div className="bg-gray-900 text-gray-100 rounded-xl p-4 font-mono text-xs leading-relaxed max-h-72 overflow-y-auto whitespace-pre-wrap selection:bg-indigo-500">
                    {transcriptData.data.transcript_text}
                  </div>
                ) : (
                  <div className="text-xs text-gray-400 bg-gray-50 p-3 rounded-lg border border-gray-100">
                    No transcript recorded.
                  </div>
                )}
              </div>
            </div>

            <div className="px-6 py-3 border-t border-gray-100 bg-gray-50 text-right">
              <button
                onClick={() => setSelectedCallId(null)}
                className="btn-secondary text-xs"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
