import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../stores/authStore';
import { Phone, Loader2 } from 'lucide-react';
import toast from 'react-hot-toast';

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ organization_name: '', email: '', password: '', full_name: '' });
  const [loading, setLoading] = useState(false);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.password.length < 8) { toast.error('Password must be at least 8 characters'); return; }
    setLoading(true);
    try {
      await register(form);
      toast.success('Account created! Welcome to VoxLead AI.');
      navigate('/dashboard');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoRegister = async () => {
    setLoading(true);
    try {
      const suffix = Date.now().toString().slice(-6);
      await register({
        organization_name: 'VoxLead Demo Corp',
        full_name: 'Vishesh',
        email: `vishesh.${suffix}@voxlead.ai`,
        password: 'DemoPass123!',
      });
      toast.success('Demo account created! Welcome to VoxLead AI.');
      navigate('/dashboard');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Demo registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-950 via-indigo-900 to-purple-900 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-indigo-500 rounded-2xl mb-4 shadow-xl">
            <Phone className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-3xl font-bold text-white">VoxLead AI</h1>
          <p className="text-indigo-300 mt-1">Start your free account</p>
        </div>
        <div className="bg-white/10 backdrop-blur-md rounded-2xl p-8 shadow-2xl border border-white/10">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-xl font-semibold text-white">Create your organization</h2>
            <button
              type="button"
              disabled={loading}
              onClick={handleDemoRegister}
              className="px-3 py-1.5 bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/40 text-emerald-200 font-semibold rounded-lg text-xs transition-colors"
            >
              1-Click Demo
            </button>
          </div>
          <form onSubmit={handleSubmit} className="space-y-4">
            {[
              { key: 'organization_name', label: 'Company / Organization Name', placeholder: 'Acme Real Estate', type: 'text' },
              { key: 'full_name', label: 'Your Full Name', placeholder: 'John Smith', type: 'text' },
              { key: 'email', label: 'Work Email', placeholder: 'you@company.com', type: 'email' },
              { key: 'password', label: 'Password (min 8 chars)', placeholder: '••••••••', type: 'password' },
            ].map(({ key, label, placeholder, type }) => (
              <div key={key}>
                <label className="block text-sm font-medium text-indigo-200 mb-1.5">{label}</label>
                <input
                  type={type}
                  value={(form as any)[key]}
                  onChange={set(key)}
                  required
                  placeholder={placeholder}
                  className="w-full px-4 py-2.5 bg-white/10 border border-white/20 rounded-lg text-white placeholder-indigo-300 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-transparent"
                />
              </div>
            ))}
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 px-4 bg-indigo-500 hover:bg-indigo-400 text-white font-semibold rounded-lg transition-colors disabled:opacity-60 flex items-center justify-center gap-2 mt-2"
            >
              {loading && <Loader2 className="w-4 h-4 animate-spin" />}
              {loading ? 'Creating account...' : 'Create Account'}
            </button>
          </form>
          <p className="mt-5 text-center text-indigo-300 text-sm">
            Already have an account?{' '}
            <Link to="/login" className="text-indigo-200 font-medium hover:text-white underline">Sign in</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
