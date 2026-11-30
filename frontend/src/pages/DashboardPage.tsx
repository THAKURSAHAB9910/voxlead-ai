import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { dashboardApi } from '../api/dashboard';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts';
import { UserCheck, Phone, Calendar, Megaphone, TrendingUp, AlertCircle } from 'lucide-react';

const COLORS = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#ec4899'];

function StatCard({ icon: Icon, label, value, sub, color }: any) {
  return (
    <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100 flex items-center gap-4">
      <div className={`w-12 h-12 rounded-xl flex items-center justify-center ${color}`}>
        <Icon className="w-6 h-6 text-white" />
      </div>
      <div>
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <p className="text-sm text-gray-500">{label}</p>
        {sub && <p className="text-xs text-indigo-600 font-medium mt-0.5">{sub}</p>}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => dashboardApi.overview(),
    refetchInterval: 60_000,
  });

  if (isLoading) return (
    <div className="p-8 flex items-center justify-center min-h-96">
      <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-indigo-600" />
    </div>
  );

  if (error) return (
    <div className="p-8">
      <div className="bg-red-50 border border-red-200 rounded-xl p-6 flex items-center gap-3">
        <AlertCircle className="w-5 h-5 text-red-500" />
        <span className="text-red-700">Failed to load dashboard data. Please try again.</span>
      </div>
    </div>
  );

  const d = data?.data;
  if (!d) return null;

  const statusData = Object.entries(d.leads?.status_breakdown || {}).map(([status, count]) => ({
    name: status, value: count as number,
  }));

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 text-sm mt-1">Your sales performance at a glance</p>
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={UserCheck} label="Total Leads" value={d.leads?.total ?? 0} sub={`${d.leads?.qualified ?? 0} qualified`} color="bg-indigo-500" />
        <StatCard icon={Phone} label="Calls Made" value={d.calls?.total ?? 0} sub={`${d.calls?.success_rate ?? 0}% success rate`} color="bg-purple-500" />
        <StatCard icon={TrendingUp} label="Conversion Rate" value={`${d.leads?.conversion_rate ?? 0}%`} sub={`${d.leads?.converted ?? 0} converted`} color="bg-emerald-500" />
        <StatCard icon={Calendar} label="Pending Follow-ups" value={d.followups?.pending ?? 0} sub={d.followups?.overdue > 0 ? `${d.followups.overdue} overdue` : 'All on time'} color="bg-amber-500" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Calls per day */}
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Calls — Last 7 Days</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={d.calls?.per_day || []} barSize={28}>
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#9ca3af' }} tickFormatter={v => v.slice(5)} />
              <YAxis tick={{ fontSize: 11, fill: '#9ca3af' }} allowDecimals={false} />
              <Tooltip formatter={(v: any) => [v, 'Calls']} labelFormatter={l => `Date: ${l}`} />
              <Bar dataKey="calls" fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Lead status pie */}
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="text-base font-semibold text-gray-900 mb-4">Lead Status Breakdown</h2>
          {statusData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie data={statusData} cx="50%" cy="50%" innerRadius={55} outerRadius={85} paddingAngle={3} dataKey="value">
                  {statusData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">No lead data yet</div>
          )}
        </div>
      </div>

      {/* Bottom row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <p className="text-xs text-gray-500 uppercase tracking-wide font-medium mb-1">Active Campaigns</p>
          <p className="text-3xl font-bold text-indigo-600">{d.campaigns?.active ?? 0}</p>
          <p className="text-sm text-gray-400 mt-1">of {d.campaigns?.total ?? 0} total</p>
        </div>
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <p className="text-xs text-gray-500 uppercase tracking-wide font-medium mb-1">Avg Call Duration</p>
          <p className="text-3xl font-bold text-purple-600">
            {d.calls?.avg_duration_seconds ? `${Math.round(d.calls.avg_duration_seconds / 60)}m` : '—'}
          </p>
          <p className="text-sm text-gray-400 mt-1">per completed call</p>
        </div>
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <p className="text-xs text-gray-500 uppercase tracking-wide font-medium mb-1">New Leads</p>
          <p className="text-3xl font-bold text-emerald-600">{d.leads?.new ?? 0}</p>
          <p className="text-sm text-gray-400 mt-1">awaiting contact</p>
        </div>
      </div>
    </div>
  );
}
