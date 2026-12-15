import React, { useState, useEffect, useRef } from 'react';
import apiClient from '../api/client';
import {
  Bot, Mic, MicOff, PhoneOff, Send, Volume2, Headphones, AlertCircle, Sparkles, Save
} from 'lucide-react';
import toast from 'react-hot-toast';

interface PersonaPreset {
  id: string;
  label: string;
  companyName: string;
  agentRole: string;
  greeting: string;
  systemPrompt: string;
  quickPrompts: string[];
}

const PERSONA_PRESETS: PersonaPreset[] = [
  {
    id: 'saas',
    label: 'SaaS / B2B',
    companyName: 'CloudPulse AI',
    agentRole: 'Enterprise Account Executive',
    greeting: 'Hello! Thank you for connecting with CloudPulse AI. How can we automate your team workflows today?',
    systemPrompt: 'Focus on 14-day free trial, annual team plans starting at $49/month, SOC2 security, and booking a 15-minute live product demo.',
    quickPrompts: ['What is your pricing?', 'Schedule a demo for tomorrow', 'Transfer me to a human'],
  },
  {
    id: 'realestate',
    label: 'Real Estate',
    companyName: 'Skyline Luxury Estates',
    agentRole: 'Senior Property Advisor',
    greeting: 'Welcome to Skyline Luxury Estates! Looking to buy, rent, or schedule a site visit today?',
    systemPrompt: 'Highlight 2BHK and 3BHK luxury apartments in Bandra and Powai starting at 1.4 Cr INR, zero brokerage on select towers, and weekend site visits.',
    quickPrompts: ['What are the property prices?', 'Schedule a site visit tomorrow', 'Transfer me to a human'],
  },
  {
    id: 'clinic',
    label: 'Healthcare Clinic',
    companyName: 'Apex Dental & Health',
    agentRole: 'Patient Care Coordinator',
    greeting: 'Hello! Thank you for calling Apex Dental & Health. How may I assist with your care today?',
    systemPrompt: 'Explain general consultations at 500 INR, painless dental checkups, digital X-rays, and flexible morning or evening appointment slots.',
    quickPrompts: ['What are consultation fees?', 'Book an appointment for tomorrow', 'Transfer me to a human'],
  },
  {
    id: 'edtech',
    label: 'EdTech Academy',
    companyName: 'BrightFuture Academy',
    agentRole: 'Admissions Counselor',
    greeting: 'Hi! Welcome to BrightFuture Academy. Are you exploring our AI, Data Science, or Full-Stack cohorts?',
    systemPrompt: 'Share 12-week live mentor-led batches, 100% placement support, scholarship discounts up to 30%, and free 1-on-1 career counseling sessions.',
    quickPrompts: ['What are the course fees?', 'Schedule a counseling session tomorrow', 'Transfer me to a human'],
  },
  {
    id: 'salon',
    label: 'Salon & Spa',
    companyName: 'Luxe Velvet Salon & Spa',
    agentRole: 'Client Concierge',
    greeting: 'Welcome to Luxe Velvet Salon & Spa! How can we pamper you today?',
    systemPrompt: 'Offer signature haircuts, keratin spa treatments, bridal packages starting at 2500 INR, and priority weekend bookings.',
    quickPrompts: ['What are your spa package prices?', 'Book a session for tomorrow', 'Transfer me to a human'],
  },
];

export default function VoiceAgentPage() {
  const saved = (() => {
    try {
      const raw = localStorage.getItem('voxlead_persona');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  })();

  const [companyName, setCompanyName] = useState<string>(saved?.companyName || PERSONA_PRESETS[0].companyName);
  const [agentRole, setAgentRole] = useState<string>(saved?.agentRole || PERSONA_PRESETS[0].agentRole);
  const [greeting, setGreeting] = useState<string>(saved?.greeting || PERSONA_PRESETS[0].greeting);
  const [systemPrompt, setSystemPrompt] = useState<string>(saved?.systemPrompt || PERSONA_PRESETS[0].systemPrompt);
  const [quickPrompts, setQuickPrompts] = useState<string[]>(saved?.quickPrompts || PERSONA_PRESETS[0].quickPrompts);

  const [liveActive, setLiveActive] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [liveThinking, setLiveThinking] = useState(false);
  const [liveInput, setLiveInput] = useState('');
  const [micStatus, setMicStatus] = useState<string | null>(null);
  const [liveMessages, setLiveMessages] = useState<Array<{ role: 'ai' | 'user'; text: string; tools?: string[] }>>([]);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [selectedVoiceURI, setSelectedVoiceURI] = useState('');
  const [voiceLang, setVoiceLang] = useState<'en-US' | 'hi-IN' | 'pa-IN'>('en-US');
  const recognitionRef = useRef<any>(null);

  useEffect(() => {
    try {
      localStorage.setItem(
        'voxlead_persona',
        JSON.stringify({ companyName, agentRole, greeting, systemPrompt, quickPrompts })
      );
    } catch {}
  }, [companyName, agentRole, greeting, systemPrompt, quickPrompts]);

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const loadVoices = () => {
      const all = window.speechSynthesis.getVoices() || [];
      const prefix = voiceLang.split('-')[0].toLowerCase();
      const langMatches = all.filter((v) => v.lang.toLowerCase().startsWith(prefix));
      const fallbackEn = all.filter((v) => v.lang.toLowerCase().startsWith('en'));
      const list = langMatches.length > 0 ? langMatches : (fallbackEn.length > 0 ? fallbackEn : all);
      setVoices(list);
      if (list.length > 0) {
        const preferred =
          list.find((v) => /aria|jenny|swara|madhur|kalpana|google|natural/i.test(v.name)) ||
          list[0];
        if (preferred) setSelectedVoiceURI(preferred.voiceURI);
      }
    };
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
    return () => {
      window.speechSynthesis.onvoiceschanged = null;
    };
  }, [voiceLang]);

  const applyPreset = (preset: PersonaPreset) => {
    setCompanyName(preset.companyName);
    setAgentRole(preset.agentRole);
    setGreeting(preset.greeting);
    setSystemPrompt(preset.systemPrompt);
    setQuickPrompts(preset.quickPrompts);
    if (liveActive) {
      const switchMsg = `Switched role to ${preset.agentRole} at ${preset.companyName}. ${preset.greeting}`;
      setLiveMessages((prev) => [...prev, { role: 'ai', text: switchMsg }]);
      speakText(switchMsg);
    } else {
      toast.success(`Loaded ${preset.label} role (${preset.companyName})`);
    }
  };

  const handleSavePersona = () => {
    try {
      localStorage.setItem(
        'voxlead_persona',
        JSON.stringify({ companyName, agentRole, greeting, systemPrompt, quickPrompts })
      );
      toast.success(`Saved role: ${agentRole} • ${companyName}`);
    } catch {
      toast.success('Persona applied!');
    }
  };

  const speakText = (text: string, overrideLang?: string) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = overrideLang || voiceLang;
      const chosen = voices.find((v) => v.voiceURI === selectedVoiceURI);
      if (chosen) u.voice = chosen;
      u.rate = 0.96;
      u.pitch = 1.0;
      u.volume = 1.0;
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
      const res = await apiClient.post('/vapi/chat-turn', {
        message: trimmed,
        company_name: companyName,
        role: agentRole,
        system_prompt: systemPrompt,
        greeting,
        language: voiceLang,
      });
      const reply = res.data?.reply || 'How can I assist you today?';
      setLiveMessages((prev) => [...prev, { role: 'ai', text: reply, tools: res.data?.tools_used || [] }]);
      const respLang = res.data?.language === 'hi' ? 'hi-IN' : (res.data?.language === 'pa' ? 'pa-IN' : voiceLang);
      speakText(reply, respLang);
    } catch {
      setLiveMessages((prev) => [...prev, { role: 'ai', text: 'Could not reach AI voice engine.' }]);
    } finally {
      setLiveThinking(false);
    }
  };

  const startLiveCall = () => {
    setLiveActive(true);
    setMicStatus(null);
    const intro =
      voiceLang === 'hi-IN'
        ? `नमस्ते! ${companyName} में आपका स्वागत है। मैं आपकी ${agentRole} हूँ। आज मैं आपकी क्या मदद कर सकती हूँ?`
        : voiceLang === 'pa-IN'
          ? `ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ${companyName} ਵਿੱਚ ਤੁਹਾਡਾ ਸੁਆਗਤ ਹੈ। ਮੈਂ ਤੁਹਾਡੀ ${agentRole} ਹਾਂ। ਅੱਜ ਮੈਂ ਤੁਹਾਡੀ ਕੀ ਮਦਦ ਕਰ ਸਕਦੀ ਹਾਂ?`
          : `${greeting} I am speaking as your ${agentRole} at ${companyName}.`;
    setLiveMessages([{ role: 'ai', text: intro }]);
    speakText(intro);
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
        await apiClient.post('/vapi/chat-turn', {
          end_call: true,
          transcript,
          company_name: companyName,
          role: agentRole,
        });
        toast.success('Voice call saved to Leads & Call Logs!');
      } catch {}
    }
  };

  const toggleMic = () => {
    setMicStatus(null);
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setMicStatus('Browser voice recognition is not supported here. Use the quick prompt buttons or type below.');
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
      rec.lang = voiceLang;
      rec.interimResults = true;
      let finalTranscript = '';
      rec.onstart = () => {
        setIsListening(true);
        setMicStatus('Listening... Speak clearly into your microphone.');
      };
      rec.onresult = (e: any) => {
        let interim = '';
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const piece = e.results[i][0]?.transcript || '';
          if (e.results[i].isFinal) {
            finalTranscript += piece;
          } else {
            interim += piece;
          }
        }
        if (interim) setMicStatus(`Hearing: "${interim}"`);
        if (finalTranscript.trim()) {
          const textToSend = finalTranscript.trim();
          finalTranscript = '';
          setMicStatus(null);
          try { rec.stop(); } catch {}
          sendVoiceTurn(textToSend);
        }
      };
      rec.onerror = (e: any) => {
        setIsListening(false);
        const err = e?.error || 'unknown';
        setMicStatus(
          err === 'network'
            ? 'Speech recognition network error (blocked in embedded browser). Open in Chrome or use the quick prompts below.'
            : `Mic error (${err}). Use the quick prompts or type below.`
        );
      };
      rec.onend = () => setIsListening(false);
      recognitionRef.current = rec;
      rec.start();
    } catch (e: any) {
      setIsListening(false);
      setMicStatus(`Could not start microphone (${e?.message || 'unsupported'}). Use the quick prompts below.`);
    }
  };

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <Headphones className="w-6 h-6 text-indigo-600" />
            AI Voice Agent
          </h1>
          <p className="text-gray-500 text-sm mt-1">
            Switch industries in 1 click or enter your own company &amp; role to test a dynamic live voice conversation.
          </p>
        </div>
      </div>

      {/* 1-Click Dynamic Industry Presets */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider mr-1">Load Role Preset:</span>
        {PERSONA_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            onClick={() => applyPreset(preset)}
            className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-all flex items-center gap-1.5 ${
              companyName === preset.companyName
                ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                : 'bg-white text-gray-700 border-gray-200 hover:border-indigo-400 hover:text-indigo-700'
            }`}
          >
            <Sparkles className="w-3 h-3" />
            {preset.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Role & Credentials Configuration */}
        <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100 space-y-4">
          <div className="flex items-center justify-between border-b border-gray-100 pb-3">
            <h2 className="text-base font-bold text-gray-900 flex items-center gap-2">
              <Bot className="w-5 h-5 text-indigo-600" />
              Role-Specific Persona &amp; Script
            </h2>
            <button
              type="button"
              onClick={handleSavePersona}
              className="px-3 py-1.5 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold flex items-center gap-1"
            >
              <Save className="w-3.5 h-3.5" /> Save Role
            </button>
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Company / Organization Name</label>
            <input
              type="text"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Agent Role (e.g. SaaS Sales Executive, Real Estate Advisor)</label>
            <input
              type="text"
              value={agentRole}
              onChange={(e) => setAgentRole(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Opening Greeting</label>
            <textarea
              rows={2}
              value={greeting}
              onChange={(e) => setGreeting(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Role Instructions / Pitch Details</label>
            <textarea
              rows={3}
              value={systemPrompt}
              onChange={(e) => setSystemPrompt(e.target.value)}
              className="w-full px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="p-3 bg-indigo-50 border border-indigo-100 rounded-lg text-xs text-indigo-700 flex items-center gap-2">
            <Sparkles className="w-4 h-4 shrink-0" />
            Every edit or preset updates the live AI voice agent on the right immediately!
          </div>
        </div>

        {/* Live Voice Call Panel */}
        <div className="bg-white rounded-xl p-6 shadow-sm border border-indigo-200 space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-100 pb-3">
              <div>
                <h2 className="text-base font-bold text-gray-900">Talk with AI Sales Agent</h2>
                <p className="text-xs text-indigo-600 font-medium">Role: {agentRole} • {companyName}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={voiceLang}
                  onChange={(e) => setVoiceLang(e.target.value as 'en-US' | 'hi-IN' | 'pa-IN')}
                  className="px-2 py-1 border border-indigo-200 bg-indigo-50 rounded-lg text-xs text-indigo-700 font-semibold"
                >
                  <option value="en-US">English</option>
                  <option value="hi-IN">हिंदी (Hindi)</option>
                  <option value="pa-IN">ਪੰਜਾਬੀ (Punjabi)</option>
                </select>
                {voices.length > 0 && (
                  <select
                    value={selectedVoiceURI}
                    onChange={(e) => setSelectedVoiceURI(e.target.value)}
                    className="px-2 py-1 border border-gray-200 rounded-lg text-xs text-gray-700"
                  >
                    {voices.slice(0, 12).map((v) => (
                      <option key={v.voiceURI} value={v.voiceURI}>
                        Voice: {v.name}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </div>

            {!liveActive ? (
              <div className="py-8 text-center space-y-4">
                <p className="text-sm text-gray-500">
                  Click below to start a live role-specific voice conversation as <strong>{agentRole}</strong> at <strong>{companyName}</strong>.
                </p>
                <button
                  type="button"
                  onClick={startLiveCall}
                  className="px-6 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm inline-flex items-center gap-2 shadow-md"
                >
                  <Mic className="w-4 h-4" />
                  Start Live Voice Call
                </button>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={toggleMic}
                    disabled={liveThinking}
                    className={`px-4 py-2 rounded-lg font-semibold text-xs flex items-center gap-2 ${
                      isListening ? 'bg-rose-600 text-white animate-pulse' : 'bg-emerald-600 hover:bg-emerald-700 text-white'
                    }`}
                  >
                    {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                    {isListening ? 'Listening... (Stop)' : 'Click & Speak'}
                  </button>
                  {isSpeaking && (
                    <span className="text-xs text-emerald-600 flex items-center gap-1 font-medium">
                      <Volume2 className="w-3.5 h-3.5" /> AI Speaking...
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={endLiveCall}
                    className="px-3 py-2 rounded-lg bg-rose-100 hover:bg-rose-200 text-rose-700 font-semibold text-xs flex items-center gap-1"
                  >
                    <PhoneOff className="w-3.5 h-3.5" />
                    End &amp; Save Call
                  </button>
                </div>

                <div className="bg-gray-50 border border-gray-200 rounded-lg p-3 h-56 overflow-y-auto space-y-2">
                  {liveMessages.map((m, idx) => (
                    <div key={idx} className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                      <div className={`max-w-[85%] rounded-lg px-3 py-2 text-xs ${m.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-white border border-gray-200 text-gray-800'}`}>
                        <span className="font-bold text-[10px] uppercase block opacity-75">{m.role === 'user' ? 'You' : agentRole}</span>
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
                  {(voiceLang === 'hi-IN'
                    ? ['प्राइसिंग के बारे में बताएं', 'कल के लिए डेमो शेड्यूल करें', 'किसी एजेंट से बात कराएं']
                    : voiceLang === 'pa-IN'
                      ? ['ਪ੍ਰਾਈਸਿੰਗ ਬਾਰੇ ਦੱਸੋ', 'ਕੱਲ੍ਹ ਲਈ ਡੈਮੋ ਬੁੱਕ ਕਰੋ', 'ਕਿਸੇ ਏਜੰਟ ਨਾਲ ਗੱਲ ਕਰਵਾਓ']
                      : quickPrompts
                  ).map((prompt) => (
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
                    placeholder="Or type what you want to say..."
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
          </div>
        </div>
      </div>
    </div>
  );
}
