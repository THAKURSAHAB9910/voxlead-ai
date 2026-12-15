import React, { useState, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { dashboardApi } from '../api/dashboard';
import apiClient from '../api/client';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts';
import { UserCheck, Phone, Calendar, Megaphone, TrendingUp, AlertCircle, Mic, MicOff, PhoneOff, Send, Volume2, Headphones } from 'lucide-react';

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
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => dashboardApi.overview(),
    refetchInterval: 60_000,
  });

  // Live Interactive "Talk with AI Sales Agent" State
  const [liveActive, setLiveActive] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [liveThinking, setLiveThinking] = useState(false);
  const [liveInput, setLiveInput] = useState('');
  const [micStatus, setMicStatus] = useState<string | null>(null);
  const [liveMessages, setLiveMessages] = useState<Array<{ role: 'ai' | 'user'; text: string; tools?: string[] }>>([]);
  const recognitionRef = useRef<any>(null);

  const speakText = (text: string) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.rate = 1.02;
      u.onstart = () => setIsSpeaking(true);
      u.onend = () => setIsSpeaking(false);
      u.onerror = () => setIsSpeaking(false);
      window.speechSynthesis.speak(u);
    } catch {
      setIsSpeaking(false);
    }
  };

  const sendVoiceTurn = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setLiveMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setLiveThinking(true);
    try {
      const res = await apiClient.post('/vapi/chat-turn', { message: trimmed });
      const reply = res.data?.reply || 'How can I assist you today?';
      setLiveMessages((prev) => [...prev, { role: 'ai', text: reply, tools: res.data?.tools_used || [] }]);
      speakText(reply);
    } catch {
      setLiveMessages((prev) => [...prev, { role: 'ai', text: 'Could not reach AI voice engine.' }]);
    } finally {
      setLiveThinking(false);
    }
  };

  const startLiveCall = () => {
    setLiveActive(true);
    const greeting = 'Hello! Welcome to VoxLead AI Sales. Ask me about our pricing or say schedule a demo for tomorrow!';
    setLiveMessages([{ role: 'ai', text: greeting }]);
    speakText(greeting);
  };

  const endLiveCall = async () => {
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch {}
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setIsListening(false);
    setIsSpeaking(false);
    setLiveActive(false);
    if (liveMessages.length > 0) {
      const transcript = liveMessages.map((m) => `${m.role === 'ai' ? 'AI' : 'Prospect'}: ${m.text}`).join('\n');
      try {
        await apiClient.post('/vapi/chat-turn', { end_call: true, transcript });
        queryClient.invalidateQueries({ queryKey: ['dashboard'] });
      } catch {}
    }
  };

  const toggleMic = () => {
    setMicStatus(null);
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setMicStatus('Speech recognition is not supported in this browser. Use the quick prompt buttons or type below.');
      return;
    }
    if (isListening && recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch {}
      setIsListening(false);
      return;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    try {
      const rec = new SR();
      rec.lang = 'en-US';
      rec.interimResults = false;
      rec.onstart = () => {
        setIsListening(true);
        setMicStatus('Listening... Speak now!');
      };
      rec.onresult = (e: any) => {
        const spoken = e.results?.[0]?.[0]?.transcript;
        setMicStatus(null);
        if (spoken) sendVoiceTurn(spoken);
      };
      rec.onerror = (e: any) => {
        setIsListening(false);
        const err = e?.error || 'unknown';
        if (err === 'not-allowed' || err === 'service-not-allowed') {
          setMicStatus('Microphone permission denied by browser. Allow mic access or use the quick prompts / text box below.');
        } else if (err === 'network') {
          setMicStatus('Speech recognition network error (blocked in embedded browser). Open in Chrome or use the quick prompts below.');
        } else {
          setMicStatus(`Mic error (${err}). Use the quick prompts or type below.`);
        }
      };
      rec.onend = () => setIsListening(false);
      recognitionRef.current = rec;
      rec.start();
    } catch (e: any) {
      setIsListening(false);
      setMicStatus(`Could not start microphone (${e?.message || 'unsupported'}). Use the quick prompts below.`);
    }
  };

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
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-500 text-sm mt-1">Your sales performance at a glance</p>
        </div>
        {!liveActive ? (
          <button
            type="button"
            onClick={startLiveCall}
            className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm flex items-center gap-2 shadow-sm"
          >
            <Mic className="w-4 h-4" />
            Talk with AI Sales Agent
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleMic}
              disabled={liveThinking}
              className={`px-4 py-2.5 rounded-xl font-semibold text-sm flex items-center gap-2 ${
                isListening ? 'bg-rose-600 text-white animate-pulse' : 'bg-emerald-600 hover:bg-emerald-700 text-white'
              }`}
            >
              {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              {isListening ? 'Listening... (Stop)' : 'Click & Speak'}
            </button>
            <button
              type="button"
              onClick={endLiveCall}
              className="px-4 py-2.5 rounded-xl bg-rose-100 hover:bg-rose-200 text-rose-700 font-semibold text-sm flex items-center gap-1.5"
            >
              <PhoneOff className="w-4 h-4" />
              End & Save Call
            </button>
          </div>
        )}
      </div>

      {liveActive && (
        <div className="bg-white rounded-xl p-5 shadow-sm border border-indigo-200 space-y-3">
          <div className="flex items-center justify-between text-xs text-gray-500">
            <span className="font-semibold text-indigo-700 flex items-center gap-1.5">
              <Headphones className="w-4 h-4" /> Live Voice Call Connected
            </span>
            {isSpeaking && (
              <span className="text-emerald-600 flex items-center gap-1 font-medium">
                <Volume2 className="w-3.5 h-3.5" /> AI Speaking...
              </span>
            )}
          </div>
          <div className="bg-gray-50 border border-gray-200 rounded-lg p-3 max-h-56 overflow-y-auto space-y-2">
            {liveMessages.map((m, idx) => (
              <div key={idx} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                <div className={`max-w-[85%] rounded-lg px-3 py-2 text-xs ${m.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-white border border-gray-200 text-gray-800'}`}>
                  <span className="font-bold text-[10px] uppercase block opacity-75">{m.role === 'user' ? 'You' : 'VoxLead AI'}</span>
                  {m.text}
                </div>
                {m.tools && m.tools.length > 0 && (
                  <div className="flex gap-1 mt-1">
                    {m.tools.map((t, ti) => (
                      <span key={ti} className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-mono">tool: {t}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {liveThinking && <div className="text-xs text-gray-400 italic">AI is responding...</div>}
          </div>
          {micStatus && (
            <div className="px-3 py-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{micStatus}</span>
            </div>
          )}
          <div className="flex flex-wrap gap-1.5">
            {[
              'What is your pricing?',
              'Schedule a demo for tomorrow',
              'Transfer me to a human',
            ].map((prompt) => (
              <button
                key={prompt}
                type="button"
                disabled={liveThinking}
                onClick={() => sendVoiceTurn(prompt)}
                className="text-xs px-2.5 py-1 rounded-full bg-indigo-50 border border-indigo-200 hover:bg-indigo-100 text-indigo-700 transition-colors"
              >
                "{prompt}"
              </button>
            ))}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendVoiceTurn(liveInput);
              setLiveInput('');
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              value={liveInput}
              onChange={(e) => setLiveInput(e.target.value)}
              placeholder="Or type to speak (e.g. 'What is your pricing?' or 'Schedule a demo for tomorrow')"
              className="flex-1 px-3 py-2 border border-gray-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <button
              type="submit"
              disabled={liveThinking || !liveInput.trim()}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1"
            >
              <Send className="w-3.5 h-3.5" /> Send
            </button>
          </form>
        </div>
      )}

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
