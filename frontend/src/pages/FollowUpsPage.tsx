import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { followupsApi } from '../api/followups';
import toast from 'react-hot-toast';
import {
  Calendar, CheckCircle2, Clock, AlertCircle, Plus,
  ChevronLeft, ChevronRight, Check, Trash2
} from 'lucide-react';
import { clsx } from 'clsx';

export default function FollowUpsPage() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [overdueOnly, setOverdueOnly] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ['followups', page, statusFilter, overdueOnly],
    queryFn: () => followupsApi.list({
      page,
      per_page: 20,
      status: statusFilter || undefined,
      overdue_only: overdueOnly,
    }),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: any }) => followupsApi.update(id, data),
    onSuccess: () => {
      toast.success('Task updated');
      qc.invalidateQueries({ queryKey: ['followups'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Update failed'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => followupsApi.delete(id),
    onSuccess: () => {
      toast.success('Task removed');
      qc.invalidateQueries({ queryKey: ['followups'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Delete failed'),
  });

  const followups = data?.data?.items || [];
  const total = data?.data?.total || 0;
  const pages = data?.data?.pages || 1;

  const isOverdue = (dateStr: string, status: string) => {
    return status === 'pending' && new Date(dateStr) < new Date();
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Follow-up Tasks</h1>
          <p className="text-gray-500 text-sm">{total} scheduled callback & customer follow-ups</p>
        </div>

        {/* Filters */}
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-xs font-medium text-gray-700 cursor-pointer bg-white px-3 py-2 border rounded-lg shadow-sm">
            <input
              type="checkbox"
              checked={overdueOnly}
              onChange={(e) => { setOverdueOnly(e.target.checked); setPage(1); }}
              className="rounded"
            />
            Overdue only
          </label>

          <select
            className="input text-sm w-auto"
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="completed">Completed</option>
          </select>
        </div>
      </div>

      {/* Task List */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="divide-y divide-gray-100">
          {isLoading ? (
            <div className="py-12 text-center text-gray-400">Loading follow-ups...</div>
          ) : followups.length === 0 ? (
            <div className="py-12 text-center text-gray-400 space-y-2">
              <Calendar className="w-8 h-8 text-gray-300 mx-auto" />
              <p className="text-sm">No follow-up tasks found.</p>
            </div>
          ) : (
            followups.map((fu: any) => {
              const overdue = isOverdue(fu.due_date, fu.status);
              return (
                <div
                  key={fu.id}
                  className={clsx(
                    'p-4 flex items-center justify-between hover:bg-gray-50 transition-colors',
                    fu.status === 'completed' && 'opacity-60 bg-gray-50/50'
                  )}
                >
                  <div className="flex items-start gap-3">
                    <button
                      onClick={() => updateMutation.mutate({
                        id: fu.id,
                        data: { status: fu.status === 'completed' ? 'pending' : 'completed' }
                      })}
                      className={clsx(
                        'w-5 h-5 rounded-full border flex items-center justify-center transition-colors mt-0.5',
                        fu.status === 'completed'
                          ? 'bg-emerald-600 border-emerald-600 text-white'
                          : 'border-gray-300 hover:border-indigo-600'
                      )}
                    >
                      {fu.status === 'completed' && <Check className="w-3.5 h-3.5" />}
                    </button>

                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className={clsx(
                          'text-sm font-semibold',
                          fu.status === 'completed' ? 'line-through text-gray-500' : 'text-gray-900'
                        )}>
                          {fu.title}
                        </span>
                        <span className={clsx(
                          'text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full',
                          fu.priority === 'high' ? 'bg-rose-50 text-rose-700' :
                          fu.priority === 'medium' ? 'bg-amber-50 text-amber-700' : 'bg-gray-100 text-gray-700'
                        )}>
                          {fu.priority}
                        </span>
                        {overdue && (
                          <span className="text-[10px] font-bold text-red-600 bg-red-50 px-2 py-0.5 rounded-full flex items-center gap-1">
                            <AlertCircle className="w-3 h-3" /> Overdue
                          </span>
                        )}
                      </div>

                      {fu.description && (
                        <p className="text-xs text-gray-500 line-clamp-1">{fu.description}</p>
                      )}

                      <div className="flex items-center gap-3 text-xs text-gray-400">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" /> Due {new Date(fu.due_date).toLocaleString()}
                        </span>
                        {fu.callback_preference && (
                          <span>Preference: {fu.callback_preference}</span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        if (confirm('Delete this task?')) {
                          deleteMutation.mutate(fu.id);
                        }
                      }}
                      className="p-1.5 text-gray-400 hover:text-rose-600 rounded hover:bg-gray-100"
                      title="Delete task"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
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
    </div>
  );
}
