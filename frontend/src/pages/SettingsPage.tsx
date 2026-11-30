import React, { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { settingsApi } from '../api/settings';
import { useAuth } from '../stores/authStore';
import toast from 'react-hot-toast';
import {
  Building2, Sliders, Users, Shield, Plus,
  Save, CheckCircle2, UserPlus, Trash2, Key
} from 'lucide-react';

export default function SettingsPage() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [activeTab, setActiveTab] = useState<'business' | 'org' | 'team'>('business');

  // Business form state
  const [bizForm, setBizForm] = useState({
    company_name: '',
    company_description: '',
    industry: '',
    phone_number: '',
    language: 'en',
    system_prompt: '',
  });

  // Org form state
  const [orgForm, setOrgForm] = useState({
    name: '',
    timezone: 'UTC',
  });

  // Invite user state
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteForm, setInviteForm] = useState({
    email: '',
    full_name: '',
    role: 'member',
    password: '',
  });

  const { data: bizData, isLoading: loadingBiz } = useQuery({
    queryKey: ['settings-business'],
    queryFn: () => settingsApi.getBusiness(),
  });

  const { data: orgData, isLoading: loadingOrg } = useQuery({
    queryKey: ['settings-org'],
    queryFn: () => settingsApi.getOrganization(),
  });

  const { data: usersData, isLoading: loadingUsers } = useQuery({
    queryKey: ['settings-users'],
    queryFn: () => settingsApi.listUsers(),
    enabled: isAdmin,
  });

  useEffect(() => {
    if (bizData?.data) {
      setBizForm({
        company_name: bizData.data.company_name || '',
        company_description: bizData.data.company_description || '',
        industry: bizData.data.industry || '',
        phone_number: bizData.data.phone_number || '',
        language: bizData.data.language || 'en',
        system_prompt: bizData.data.system_prompt || '',
      });
    }
  }, [bizData]);

  useEffect(() => {
    if (orgData?.data) {
      setOrgForm({
        name: orgData.data.name || '',
        timezone: orgData.data.timezone || 'UTC',
      });
    }
  }, [orgData]);

  const updateBizMutation = useMutation({
    mutationFn: (data: any) => settingsApi.updateBusiness(data),
    onSuccess: () => {
      toast.success('Business settings saved');
      qc.invalidateQueries({ queryKey: ['settings-business'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to update business settings'),
  });

  const updateOrgMutation = useMutation({
    mutationFn: (data: any) => settingsApi.updateOrganization(data),
    onSuccess: () => {
      toast.success('Organization updated');
      qc.invalidateQueries({ queryKey: ['settings-org'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to update organization'),
  });

  const inviteUserMutation = useMutation({
    mutationFn: (data: any) => settingsApi.inviteUser(data),
    onSuccess: () => {
      toast.success('User invited successfully');
      setShowInviteModal(false);
      setInviteForm({ email: '', full_name: '', role: 'member', password: '' });
      qc.invalidateQueries({ queryKey: ['settings-users'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to invite user'),
  });

  const deactivateMutation = useMutation({
    mutationFn: (userId: string) => settingsApi.deactivateUser(userId),
    onSuccess: () => {
      toast.success('User deactivated');
      qc.invalidateQueries({ queryKey: ['settings-users'] });
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to deactivate user'),
  });

  const teamMembers = usersData?.data || [];

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-500 text-sm">Manage business context, AI voice behavior, and organization access</p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-gray-200 gap-6">
        <button
          onClick={() => setActiveTab('business')}
          className={`pb-3 text-sm font-semibold transition-colors flex items-center gap-2 ${
            activeTab === 'business'
              ? 'border-b-2 border-indigo-600 text-indigo-600'
              : 'text-gray-500 hover:text-gray-800'
          }`}
        >
          <Building2 className="w-4 h-4" /> AI Voice & Business Profile
        </button>
        <button
          onClick={() => setActiveTab('org')}
          className={`pb-3 text-sm font-semibold transition-colors flex items-center gap-2 ${
            activeTab === 'org'
              ? 'border-b-2 border-indigo-600 text-indigo-600'
              : 'text-gray-500 hover:text-gray-800'
          }`}
        >
          <Sliders className="w-4 h-4" /> Organization
        </button>
        {isAdmin && (
          <button
            onClick={() => setActiveTab('team')}
            className={`pb-3 text-sm font-semibold transition-colors flex items-center gap-2 ${
              activeTab === 'team'
                ? 'border-b-2 border-indigo-600 text-indigo-600'
                : 'text-gray-500 hover:text-gray-800'
            }`}
          >
            <Users className="w-4 h-4" /> Team Members
          </button>
        )}
      </div>

      {/* Tab 1: AI Voice & Business Settings */}
      {activeTab === 'business' && (
        <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm space-y-5">
          <div>
            <h2 className="text-base font-semibold text-gray-900">Business Profile & AI Voice Behavior</h2>
            <p className="text-xs text-gray-500 mt-0.5">
              These details dynamically personalize all outbound AI phone calls and configure assistant knowledge retrieval.
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateBizMutation.mutate(bizForm);
            }}
            className="space-y-4"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Company / Brand Name *</label>
                <input
                  required
                  className="input text-sm"
                  value={bizForm.company_name}
                  onChange={(e) => setBizForm({ ...bizForm, company_name: e.target.value })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Industry</label>
                <input
                  className="input text-sm"
                  placeholder="e.g. Real Estate, Healthcare, Education"
                  value={bizForm.industry}
                  onChange={(e) => setBizForm({ ...bizForm, industry: e.target.value })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Support / Contact Phone</label>
                <input
                  className="input text-sm"
                  placeholder="+91 9876543210"
                  value={bizForm.phone_number}
                  onChange={(e) => setBizForm({ ...bizForm, phone_number: e.target.value })}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Calling Language</label>
                <select
                  className="input text-sm"
                  value={bizForm.language}
                  onChange={(e) => setBizForm({ ...bizForm, language: e.target.value })}
                >
                  <option value="en">English (Rachel - ElevenLabs)</option>
                  <option value="hi">Hindi / Hinglish (Nova - OpenAI)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 mb-1">Company Description</label>
              <textarea
                className="input text-sm resize-none"
                rows={2}
                placeholder="Briefly explain what your company sells, key value propositions, and offerings..."
                value={bizForm.company_description}
                onChange={(e) => setBizForm({ ...bizForm, company_description: e.target.value })}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 mb-1">
                Custom System Prompt Instructions for AI Sales Rep
              </label>
              <textarea
                className="input text-xs font-mono resize-none leading-relaxed"
                rows={5}
                placeholder="Specific tone rules, objection handling strategies, compliance disclaimers, or specific questions to ask prospects during phone calls..."
                value={bizForm.system_prompt}
                onChange={(e) => setBizForm({ ...bizForm, system_prompt: e.target.value })}
              />
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={updateBizMutation.isPending}
                className="btn-primary text-sm flex items-center gap-2"
              >
                <Save className="w-4 h-4" />
                {updateBizMutation.isPending ? 'Saving...' : 'Save Settings'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Tab 2: Organization Settings */}
      {activeTab === 'org' && (
        <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm space-y-5">
          <div>
            <h2 className="text-base font-semibold text-gray-900">Organization Settings</h2>
            <p className="text-xs text-gray-500 mt-0.5">Manage tenant identifier and timezone configuration.</p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateOrgMutation.mutate(orgForm);
            }}
            className="space-y-4 max-w-md"
          >
            <div>
              <label className="block text-xs font-medium text-gray-700 mb-1">Organization Name</label>
              <input
                className="input text-sm"
                value={orgForm.name}
                onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 mb-1">Timezone</label>
              <select
                className="input text-sm"
                value={orgForm.timezone}
                onChange={(e) => setOrgForm({ ...orgForm, timezone: e.target.value })}
              >
                <option value="UTC">UTC</option>
                <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                <option value="America/New_York">America/New_York (EST)</option>
                <option value="America/Los_Angeles">America/Los_Angeles (PST)</option>
                <option value="Europe/London">Europe/London (GMT)</option>
              </select>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={updateOrgMutation.isPending}
                className="btn-primary text-sm flex items-center gap-2"
              >
                <Save className="w-4 h-4" />
                {updateOrgMutation.isPending ? 'Saving...' : 'Save Organization'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Tab 3: Team Members */}
      {activeTab === 'team' && isAdmin && (
        <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-gray-900">Team Members</h2>
              <p className="text-xs text-gray-500 mt-0.5">Invite sales reps and administrators to your organization.</p>
            </div>
            <button
              onClick={() => setShowInviteModal(true)}
              className="btn-primary text-xs flex items-center gap-1.5"
            >
              <UserPlus className="w-4 h-4" /> Invite Member
            </button>
          </div>

          <div className="divide-y divide-gray-100">
            {loadingUsers ? (
              <div className="py-8 text-center text-gray-400">Loading members...</div>
            ) : (
              teamMembers.map((member: any) => (
                <div key={member.id} className="py-3.5 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold text-gray-900">{member.full_name}</p>
                    <p className="text-xs text-gray-500">{member.email}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-xs font-semibold px-2 py-0.5 rounded-full capitalize bg-indigo-50 text-indigo-700">
                      {member.role}
                    </span>
                    {member.id !== user?.id && member.is_active && (
                      <button
                        onClick={() => {
                          if (confirm(`Deactivate account for ${member.full_name}?`)) {
                            deactivateMutation.mutate(member.id);
                          }
                        }}
                        className="p-1.5 text-gray-400 hover:text-rose-600 rounded hover:bg-gray-50"
                        title="Deactivate account"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Invite Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold text-gray-900">Invite Team Member</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                inviteUserMutation.mutate(inviteForm);
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Full Name *</label>
                <input
                  required
                  className="input text-sm"
                  placeholder="Sales Rep Name"
                  value={inviteForm.full_name}
                  onChange={(e) => setInviteForm({ ...inviteForm, full_name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Email *</label>
                <input
                  type="email"
                  required
                  className="input text-sm"
                  placeholder="rep@company.com"
                  value={inviteForm.email}
                  onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Temporary Password (min 8 chars) *</label>
                <input
                  type="password"
                  required
                  className="input text-sm"
                  placeholder="••••••••"
                  value={inviteForm.password}
                  onChange={(e) => setInviteForm({ ...inviteForm, password: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">Role</label>
                <select
                  className="input text-sm"
                  value={inviteForm.role}
                  onChange={(e) => setInviteForm({ ...inviteForm, role: e.target.value })}
                >
                  <option value="member">Member (Sales Rep)</option>
                  <option value="admin">Admin (Full Management)</option>
                </select>
              </div>

              <div className="flex gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="btn-secondary flex-1 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={inviteUserMutation.isPending}
                  className="btn-primary flex-1 text-sm disabled:opacity-50"
                >
                  {inviteUserMutation.isPending ? 'Inviting...' : 'Send Invite'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
