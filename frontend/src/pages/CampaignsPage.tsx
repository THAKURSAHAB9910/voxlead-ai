import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { campaignsApi } from '../api/campaigns';
import toast from 'react-hot-toast';
import {
  Megaphone, Plus, Play, Pause, CheckCircle, Clock,
  ChevronLeft, ChevronRight, Users, ShieldAlert, Sparkles
} from 'lucide-react';
import { clsx } from 'clsx';

export default function CampaignsPage() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    name: '',
    description: '',
    script: '',
    qualification_questions: ['What is your estimated purchase budget?', 'What is your decision timeline?'],
    max_calls_per_day: 100,
    calling_start_hour: 9,
    calling_end_hour: 18,
    retry_count: 2,
  });

  const { data, isLoading } = useQuery({
    queryKey: ['campaigns', page],
    queryFn: () => campaignsApi.list({ page, per_page: 20 }),
  });

  const createMutation = useMutation({
    mutationFn: (data: any) => campaignsApi.create(data),
    onSuccess: () => {
      toast.success('Campaign created');
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['campaigns'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to create campaign'),
  });

  const startMutation = useMutation({
    mutationFn: (id: string) => campaignsApi.start(id),
    onSuccess: () => {
      toast.success('Campaign started');
      qc.invalidateQueries({ queryKey: ['campaigns'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Could not start campaign'),
  });

  const pauseMutation = useMutation({
    mutationFn: (id: string) => campaignsApi.pause(id),
    onSuccess: () => {
      toast.success('Campaign paused');
      qc.invalidateQueries({ queryKey: ['campaigns'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Could not pause campaign'),
  });

  const campaigns = data?.data?.items || [];
  const total = data?.data?.total || 0;
  const pages = data?.data?.pages || 1;

  const handleAddQuestion = () => {
    setForm({ ...form, qualification_questions: [...form.qualification_questions, ''] });
  };

  const handleQuestionChange = (index: number, val: string) => {
    const copy = [...form.qualification_questions];
    copy[index] = val;
    setForm({ ...form, qualification_questions: copy });
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Outbound Campaigns</h1>
          <p className="text-gray-500 text-sm">Automated sales calling sequences with scripts & qualification</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="btn-primary text-sm flex items-center gap-2"
        >
          <Plus className="w-4 h-4" /> New Campaign
        </button>
      </div>

      {/* Grid of Campaigns */}
      {isLoading ? (
        <div className="py-16 text-center text-gray-400">Loading campaigns...</div>
      ) : campaigns.length === 0 ? (
        <div className="bg-white rounded-xl p-12 text-center border border-gray-100 shadow-sm space-y-3">
          <Megaphone className="w-10 h-10 text-indigo-400 mx-auto" />
          <h3 className="text-base font-semibold text-gray-900">No campaigns launched yet</h3>
          <p className="text-sm text-gray-500 max-w-sm mx-auto">
            Design targeted outbound calling campaigns with tailored sales scripts, calling hours, and qualification questions.
          </p>
          <button
            onClick={() => setShowCreate(true)}
            className="btn-primary text-sm inline-flex items-center gap-1.5 mt-2"
          >
            <Plus className="w-4 h-4" /> Create Your First Campaign
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {campaigns.map((camp: any) => (
            <div key={camp.id} className="bg-white rounded-xl p-5 border border-gray-200 shadow-sm flex flex-col justify-between space-y-4">
              <div>
                <div className="flex items-start justify-between gap-2 mb-2">
                  <h3 className="font-bold text-gray-900 text-base">{camp.name}</h3>
                  <span
                    className={clsx(
                      'text-xs font-semibold px-2 py-0.5 rounded-full capitalize',
                      camp.status === 'active' ? 'bg-emerald-50 text-emerald-700' :
                      camp.status === 'paused' ? 'bg-amber-50 text-amber-700' :
                      camp.status === 'completed' ? 'bg-purple-50 text-purple-700' : 'bg-gray-100 text-gray-700'
                    )}
                  >
                    {camp.status}
                  </span>
                </div>
                {camp.description && (
                  <p className="text-xs text-gray-500 line-clamp-2 mb-3">{camp.description}</p>
                )}

                <div className="bg-gray-50 p-3 rounded-lg border border-gray-100 space-y-2 text-xs text-gray-600">
                  <div className="flex justify-between">
                    <span className="text-gray-400">Assigned Leads:</span>
                    <span className="font-semibold text-gray-800">{camp.total_leads}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Calls Completed:</span>
                    <span className="font-semibold text-gray-800">{camp.leads_called}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-400">Calling Window:</span>
                    <span className="font-semibold text-gray-800">{camp.calling_start_hour}:00 - {camp.calling_end_hour}:00 ({camp.timezone})</span>
                  </div>
                </div>
              </div>

              {/* Action buttons */}
              <div className="pt-3 border-t border-gray-100 flex items-center justify-between gap-2">
                {camp.status === 'active' ? (
                  <button
                    onClick={() => pauseMutation.mutate(camp.id)}
                    className="btn-secondary text-xs flex-1 flex items-center justify-center gap-1.5 text-amber-700"
                  >
                    <Pause className="w-3.5 h-3.5" /> Pause
                  </button>
                ) : (
                  <button
                    onClick={() => startMutation.mutate(camp.id)}
                    className="btn-primary text-xs flex-1 flex items-center justify-center gap-1.5"
                  >
                    <Play className="w-3.5 h-3.5" /> Launch
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-xl max-h-[90vh] overflow-y-auto p-6 space-y-4">
            <h3 className="text-lg font-bold text-gray-900">Create Outbound Campaign</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createMutation.mutate(form);
              }}
              className="space-y-4"
            >
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Campaign Name *</label>
                <input
                  required
                  className="input text-sm"
                  placeholder="e.g. Q4 Real Estate Buyer Outreach"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Description</label>
                <input
                  className="input text-sm"
                  placeholder="Target audience and campaign goal"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Sales Conversation Script & Guide *</label>
                <textarea
                  required
                  className="input text-sm resize-none font-mono text-xs"
                  rows={4}
                  placeholder="Explain your core pitch, customer hooks, value proposition, and call closing objectives..."
                  value={form.script}
                  onChange={(e) => setForm({ ...form, script: e.target.value })}
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="block text-xs font-medium text-gray-700">Qualification Questions for AI</label>
                  <button
                    type="button"
                    onClick={handleAddQuestion}
                    className="text-xs text-indigo-600 hover:underline font-medium"
                  >
                    + Add Question
                  </button>
                </div>
                <div className="space-y-2">
                  {form.qualification_questions.map((q, idx) => (
                    <input
                      key={idx}
                      className="input text-sm"
                      placeholder={`Question ${idx + 1}...`}
                      value={q}
                      onChange={(e) => handleQuestionChange(idx, e.target.value)}
                    />
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">Start Hour (24h)</label>
                  <input
                    type="number"
                    min={0}
                    max={23}
                    className="input text-sm"
                    value={form.calling_start_hour}
                    onChange={(e) => setForm({ ...form, calling_start_hour: parseInt(e.target.value) || 9 })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">End Hour (24h)</label>
                  <input
                    type="number"
                    min={0}
                    max={23}
                    className="input text-sm"
                    value={form.calling_end_hour}
                    onChange={(e) => setForm({ ...form, calling_end_hour: parseInt(e.target.value) || 18 })}
                  />
                </div>
              </div>

              <div className="flex gap-3 pt-3 border-t border-gray-100">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="btn-secondary flex-1 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="btn-primary flex-1 text-sm disabled:opacity-50"
                >
                  {createMutation.isPending ? 'Creating...' : 'Create Campaign'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
