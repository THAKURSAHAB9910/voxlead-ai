import React, { useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { leadsApi } from '../api/leads';
import { callsApi } from '../api/calls';
import { followupsApi } from '../api/followups';
import toast from 'react-hot-toast';
import {
  Phone, ArrowLeft, Calendar, Clock, CheckCircle2, AlertCircle,
  FileText, User, ShieldCheck, ShieldAlert, Sparkles, Plus, MessageSquare
} from 'lucide-react';
import { clsx } from 'clsx';

const STATUS_OPTIONS = [
  'New', 'Contacted', 'Qualified', 'Interested',
  'Follow-up Required', 'Converted', 'Not Interested', 'Invalid'
];

export default function LeadDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [callModalOpen, setCallModalOpen] = useState(false);
  const [followupModalOpen, setFollowupModalOpen] = useState(false);
  const [fuTitle, setFuTitle] = useState('');
  const [fuDesc, setFuDesc] = useState('');
  const [fuDate, setFuDate] = useState('');
  const [fuPriority, setFuPriority] = useState('medium');

  const { data: leadData, isLoading, error } = useQuery({
    queryKey: ['lead', id],
    queryFn: () => leadsApi.get(id!),
    enabled: !!id,
  });

  const { data: activityData } = useQuery({
    queryKey: ['lead-activity', id],
    queryFn: () => leadsApi.activity(id!),
    enabled: !!id,
  });

  const updateLeadMutation = useMutation({
    mutationFn: (data: any) => leadsApi.update(id!, data),
    onSuccess: () => {
      toast.success('Lead updated');
      qc.invalidateQueries({ queryKey: ['lead', id] });
      qc.invalidateQueries({ queryKey: ['leads'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Update failed'),
  });

  const initiateCallMutation = useMutation({
    mutationFn: () => callsApi.initiateOutbound(id!),
    onSuccess: (res) => {
      toast.success(`Outbound call initiated! (Call ID: ${res.data.id.slice(0, 8)}...)`);
      setCallModalOpen(false);
      qc.invalidateQueries({ queryKey: ['lead', id] });
      qc.invalidateQueries({ queryKey: ['lead-activity', id] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Call initiation failed'),
  });

  const createFollowupMutation = useMutation({
    mutationFn: (data: any) => followupsApi.create(data),
    onSuccess: () => {
      toast.success('Follow-up scheduled');
      setFollowupModalOpen(false);
      setFuTitle('');
      setFuDesc('');
      setFuDate('');
      qc.invalidateQueries({ queryKey: ['lead-activity', id] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to schedule follow-up'),
  });

  if (isLoading) {
    return (
      <div className="p-8 flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-indigo-600" />
      </div>
    );
  }

  if (error || !leadData?.data) {
    return (
      <div className="p-8">
        <div className="bg-red-50 text-red-700 p-4 rounded-xl flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-red-500" />
          Lead not found or access denied.
        </div>
      </div>
    );
  }

  const lead = leadData.data;
  const customer = lead.customer;
  const activity = activityData?.data?.items || [];

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-gray-200">
        <div className="flex items-center gap-4">
          <button
            onClick={() => navigate('/leads')}
            className="p-2 text-gray-500 hover:text-gray-900 rounded-lg hover:bg-gray-100"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-gray-900">{customer?.full_name || 'Unnamed Lead'}</h1>
              <select
                className="input py-1 px-3 text-xs font-semibold rounded-full w-auto"
                value={lead.status}
                onChange={(e) => updateLeadMutation.mutate({ status: e.target.value })}
              >
                {STATUS_OPTIONS.map((st) => (
                  <option key={st} value={st}>{st}</option>
                ))}
              </select>
            </div>
            <p className="text-sm text-gray-500 mt-0.5">
              Source: <span className="capitalize">{lead.source?.replace(/_/g, ' ') || 'Unknown'}</span> · Created on {new Date(lead.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 w-full sm:w-auto">
          <button
            onClick={() => setFollowupModalOpen(true)}
            className="btn-secondary text-sm flex items-center gap-2 flex-1 sm:flex-initial justify-center"
          >
            <Calendar className="w-4 h-4 text-indigo-600" /> Follow-up
          </button>
          <button
            onClick={() => setCallModalOpen(true)}
            disabled={!lead.consent_given || lead.opted_out}
            className="btn-primary text-sm flex items-center gap-2 flex-1 sm:flex-initial justify-center disabled:opacity-50"
            title={!lead.consent_given ? 'Requires customer consent' : undefined}
          >
            <Phone className="w-4 h-4" /> Trigger AI Call
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Customer & Qualification Profile */}
        <div className="space-y-6 lg:col-span-1">
          {/* Customer Info Card */}
          <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-200">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400 mb-4 flex items-center gap-2">
              <User className="w-4 h-4" /> Contact Information
            </h2>
            <div className="space-y-3 text-sm">
              <div>
                <span className="text-gray-400 block text-xs">Phone</span>
                <span className="font-medium text-gray-900">{customer?.phone || '—'}</span>
              </div>
              <div>
                <span className="text-gray-400 block text-xs">Email</span>
                <span className="font-medium text-gray-900">{customer?.email || '—'}</span>
              </div>
              <div>
                <span className="text-gray-400 block text-xs">Company</span>
                <span className="font-medium text-gray-900">{customer?.company || '—'}</span>
              </div>
              <div className="pt-2 border-t border-gray-100 flex items-center justify-between">
                <span className="text-gray-600 text-xs">Call Consent</span>
                {lead.consent_given ? (
                  <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">
                    <ShieldCheck className="w-3.5 h-3.5" /> Consent Active
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-600 bg-amber-50 px-2 py-0.5 rounded-full">
                    <ShieldAlert className="w-3.5 h-3.5" /> No Consent
                  </span>
                )}
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-600 text-xs">Opt-out Status</span>
                <span className={clsx('text-xs font-medium', lead.opted_out ? 'text-red-600' : 'text-gray-500')}>
                  {lead.opted_out ? 'Opted Out' : 'Active'}
                </span>
              </div>
            </div>
          </div>

          {/* AI Qualification Score Card */}
          <div className="bg-gradient-to-br from-indigo-900 to-indigo-950 rounded-xl p-5 shadow-md text-white">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-indigo-200 flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-indigo-400" /> AI Qualification Score
              </h2>
              {lead.score !== null && (
                <span className="text-2xl font-black text-indigo-300">{lead.score}<span className="text-xs text-indigo-400 font-normal">/100</span></span>
              )}
            </div>

            {lead.score !== null ? (
              <div className="space-y-3">
                <div className="w-full bg-indigo-950/80 rounded-full h-2.5 overflow-hidden border border-indigo-700/50">
                  <div
                    className={clsx(
                      'h-full rounded-full transition-all duration-500',
                      lead.score >= 70 ? 'bg-emerald-400' : lead.score >= 40 ? 'bg-amber-400' : 'bg-rose-400'
                    )}
                    style={{ width: `${lead.score}%` }}
                  />
                </div>
                {lead.score_explanation && (
                  <p className="text-xs text-indigo-200 bg-indigo-950/60 p-3 rounded-lg border border-indigo-800/40">
                    {lead.score_explanation}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-xs text-indigo-300/80 py-2">
                No score yet. Initiate an AI outbound call to automatically evaluate customer intent, budget, and requirements.
              </p>
            )}

            <div className="mt-4 pt-3 border-t border-indigo-800/50 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-indigo-300">Interest Level:</span>
                <span className="font-semibold capitalize text-white">{lead.interest_level || 'Not assessed'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-indigo-300">Budget Confirmed:</span>
                <span className="font-semibold text-white">{lead.budget_confirmed ? 'Yes' : 'No'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-indigo-300">Timeline:</span>
                <span className="font-semibold text-white">{lead.purchase_timeline || 'Unknown'}</span>
              </div>
            </div>
          </div>

          {/* Notes Card */}
          <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-200">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400 mb-2">Requirements & Notes</h2>
            {lead.requirements && (
              <div className="mb-3">
                <span className="text-xs text-gray-400 block">Extracted Requirements:</span>
                <p className="text-sm text-gray-800 bg-gray-50 p-2.5 rounded-lg border border-gray-100">{lead.requirements}</p>
              </div>
            )}
            {lead.objections && (
              <div className="mb-3">
                <span className="text-xs text-gray-400 block">Reported Objections:</span>
                <p className="text-sm text-rose-800 bg-rose-50 p-2.5 rounded-lg border border-rose-100">{lead.objections}</p>
              </div>
            )}
            <textarea
              className="input resize-none text-sm"
              rows={3}
              defaultValue={lead.notes || ''}
              placeholder="Add internal notes..."
              onBlur={(e) => updateLeadMutation.mutate({ notes: e.target.value })}
            />
          </div>
        </div>

        {/* Right Column: Activity History, Calls & Follow-ups */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-200">
            <h2 className="text-base font-semibold text-gray-900 mb-4 flex items-center gap-2">
              <Clock className="w-5 h-5 text-indigo-600" /> Activity History & Call Records
            </h2>

            {activity.length === 0 ? (
              <div className="text-center py-12 text-gray-400 text-sm">
                No recorded interactions yet. Trigger a call to begin engagement.
              </div>
            ) : (
              <div className="relative pl-6 space-y-6 before:absolute before:left-2 before:top-2 before:bottom-2 before:w-0.5 before:bg-gray-200">
                {activity.map((item: any, i: number) => (
                  <div key={i} className="relative group">
                    <div className="absolute -left-[27px] top-1 w-4 h-4 rounded-full border-2 border-white bg-indigo-600 shadow-sm" />
                    <div className="bg-gray-50 border border-gray-100 p-4 rounded-xl space-y-2">
                      <div className="flex items-center justify-between text-xs text-gray-400">
                        <span className="font-semibold uppercase tracking-wider text-indigo-700">
                          {item.type}
                        </span>
                        <span>{new Date(item.created_at).toLocaleString()}</span>
                      </div>

                      {item.type === 'call' && (
                        <div>
                          <p className="text-sm font-medium text-gray-900">
                            Outbound Call · <span className="capitalize">{item.status}</span>
                            {item.duration_seconds && ` (${Math.round(item.duration_seconds)}s)`}
                          </p>
                          <Link to="/calls" className="text-xs text-indigo-600 hover:underline inline-block mt-1">
                            View transcript & full analysis →
                          </Link>
                        </div>
                      )}

                      {item.type === 'followup' && (
                        <div>
                          <p className="text-sm font-medium text-gray-900">{item.title}</p>
                          <p className="text-xs text-gray-500">Due: {new Date(item.due_date).toLocaleDateString()} · Status: {item.status}</p>
                        </div>
                      )}

                      {item.type === 'audit' && (
                        <div>
                          <p className="text-sm text-gray-800">{item.action.replace(/_/g, ' ')}</p>
                          {item.details && (
                            <pre className="text-xs text-gray-500 bg-white p-2 rounded border border-gray-100 overflow-x-auto">
                              {JSON.stringify(item.details, null, 2)}
                            </pre>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Trigger Call Modal */}
      {callModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold text-gray-900">Initiate Outbound Call</h3>
            <p className="text-sm text-gray-600">
              You are about to launch an AI outbound call to <strong>{customer?.full_name}</strong> at <strong>{customer?.phone}</strong>.
            </p>
            <div className="bg-indigo-50 border border-indigo-100 rounded-lg p-3 text-xs text-indigo-800 space-y-1">
              <p className="font-medium">The AI assistant will:</p>
              <ul className="list-disc pl-4 space-y-0.5">
                <li>Introduce your business and reason for calling</li>
                <li>Answer questions using your RAG knowledge base</li>
                <li>Qualify interest, budget, timeline, and needs</li>
                <li>Log full transcript and summary to CRM</li>
              </ul>
            </div>
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setCallModalOpen(false)}
                className="btn-secondary flex-1 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => initiateCallMutation.mutate()}
                disabled={initiateCallMutation.isPending}
                className="btn-primary flex-1 text-sm flex items-center justify-center gap-1.5"
              >
                {initiateCallMutation.isPending ? 'Calling...' : 'Confirm & Call'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Follow-up Modal */}
      {followupModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold text-gray-900">Schedule Follow-up</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Title *</label>
                <input
                  className="input text-sm"
                  placeholder="e.g. Pricing walkthrough callback"
                  value={fuTitle}
                  onChange={(e) => setFuTitle(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Due Date & Time *</label>
                <input
                  type="datetime-local"
                  className="input text-sm"
                  value={fuDate}
                  onChange={(e) => setFuDate(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Priority</label>
                <select
                  className="input text-sm"
                  value={fuPriority}
                  onChange={(e) => setFuPriority(e.target.value)}
                >
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Description</label>
                <textarea
                  className="input text-sm resize-none"
                  rows={2}
                  placeholder="Notes about the follow-up..."
                  value={fuDesc}
                  onChange={(e) => setFuDesc(e.target.value)}
                />
              </div>
            </div>
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setFollowupModalOpen(false)}
                className="btn-secondary flex-1 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!fuTitle || !fuDate || createFollowupMutation.isPending}
                onClick={() => createFollowupMutation.mutate({
                  lead_id: id,
                  title: fuTitle,
                  description: fuDesc || undefined,
                  due_date: new Date(fuDate).toISOString(),
                  priority: fuPriority,
                })}
                className="btn-primary flex-1 text-sm disabled:opacity-50"
              >
                {createFollowupMutation.isPending ? 'Saving...' : 'Save Task'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
