import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { dashboardApi } from '../api/dashboard';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend, LineChart, Line, CartesianGrid
} from 'recharts';
import { BarChart2, TrendingUp, PhoneCall, Users, Target, ShieldCheck } from 'lucide-react';

const COLORS = ['#6366f1', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6', '#06b6d4', '#ef4444'];

export default function AnalyticsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard-analytics'],
    queryFn: () => dashboardApi.overview(),
  });

  const d = data?.data;

  if (isLoading) {
    return (
      <div className="p-8 flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-indigo-600" />
      </div>
    );
  }

  const funnelData = [
    { stage: 'Total Leads', count: d?.leads?.total || 0 },
    { stage: 'Calls Attempted', count: d?.calls?.total || 0 },
    { stage: 'Connected Calls', count: d?.calls?.successful || 0 },
    { stage: 'Qualified Leads', count: d?.leads?.qualified || 0 },
    { stage: 'Converted Leads', count: d?.leads?.converted || 0 },
  ];

  const sourceData = d?.source_breakdown || [];

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Sales Intelligence & Analytics</h1>
        <p className="text-gray-500 text-sm">Real database-driven metrics on conversion funnel, calls & lead sources</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <span className="text-xs text-gray-400 font-semibold uppercase tracking-wider block mb-1">Conversion Rate</span>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-emerald-600">{d?.leads?.conversion_rate || 0}%</span>
            <span className="text-xs text-gray-500">Lead to Converted</span>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <span className="text-xs text-gray-400 font-semibold uppercase tracking-wider block mb-1">Call Connect Rate</span>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-indigo-600">{d?.calls?.success_rate || 0}%</span>
            <span className="text-xs text-gray-500">Completed vs Attempted</span>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <span className="text-xs text-gray-400 font-semibold uppercase tracking-wider block mb-1">Average Call Length</span>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-purple-600">
              {d?.calls?.avg_duration_seconds ? `${Math.round(d.calls.avg_duration_seconds)}s` : '0s'}
            </span>
            <span className="text-xs text-gray-500">Voice engagement</span>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <span className="text-xs text-gray-400 font-semibold uppercase tracking-wider block mb-1">Pending Follow-ups</span>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-extrabold text-amber-600">{d?.followups?.pending || 0}</span>
            <span className="text-xs text-gray-500">Tasks in queue</span>
          </div>
        </div>
      </div>

      {/* Conversion Funnel */}
      <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm">
        <h2 className="text-base font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Target className="w-5 h-5 text-indigo-600" /> Outbound Sales Conversion Funnel
        </h2>
        <div className="space-y-3 max-w-2xl">
          {funnelData.map((item, i) => {
            const max = funnelData[0].count || 1;
            const pct = Math.round((item.count / max) * 100);
            return (
              <div key={i} className="space-y-1">
                <div className="flex justify-between text-xs font-medium">
                  <span className="text-gray-700">{item.stage}</span>
                  <span className="text-gray-900 font-bold">{item.count} <span className="text-gray-400 font-normal">({pct}%)</span></span>
                </div>
                <div className="w-full bg-gray-100 rounded-full h-3 overflow-hidden">
                  <div
                    className="bg-indigo-600 h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.max(pct, 3)}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Lead Source Breakdown */}
        <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-base font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Users className="w-5 h-5 text-indigo-600" /> Leads by Source
          </h2>
          {sourceData.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={sourceData} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f3f4f6" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#9ca3af' }} />
                <YAxis dataKey="source" type="category" tick={{ fontSize: 11, fill: '#4b5563' }} />
                <Tooltip />
                <Bar dataKey="count" fill="#6366f1" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">
              No lead source data available yet.
            </div>
          )}
        </div>

        {/* 7-Day Call Volume Trend */}
        <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-base font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <PhoneCall className="w-5 h-5 text-indigo-600" /> Call Volume Trend (7 Days)
          </h2>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={d?.calls?.per_day || []}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f3f4f6" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#9ca3af' }} tickFormatter={v => v.slice(5)} />
              <YAxis tick={{ fontSize: 11, fill: '#9ca3af' }} allowDecimals={false} />
              <Tooltip />
              <Line type="monotone" dataKey="calls" stroke="#8b5cf6" strokeWidth={2.5} dot={{ r: 4, fill: '#8b5cf6' }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
