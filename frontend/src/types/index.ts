// TypeScript types matching all backend models

export type UserRole = 'admin' | 'member';
export type LeadStatus = 'New' | 'Contacted' | 'Qualified' | 'Interested' | 'Follow-up Required' | 'Converted' | 'Not Interested' | 'Invalid';
export type CallStatus = 'initiated' | 'in_progress' | 'completed' | 'failed' | 'no_answer';
export type CampaignStatus = 'draft' | 'active' | 'paused' | 'completed';
export type CampaignLeadStatus = 'pending' | 'called' | 'completed' | 'failed' | 'skipped';
export type DocumentStatus = 'processing' | 'active' | 'failed';
export type FollowUpPriority = 'high' | 'medium' | 'low';
export type FollowUpStatus = 'pending' | 'completed' | 'overdue';

export interface Organization {
  id: string;
  name: string;
  slug: string;
  timezone: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface User {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BusinessSettings {
  id: string;
  organization_id: string;
  company_name: string;
  company_description: string | null;
  industry: string | null;
  phone_number: string | null;
  language: string;
  vapi_assistant_id: string | null;
  system_prompt: string | null;
  created_at: string;
  updated_at: string;
}

export interface Customer {
  id: string;
  organization_id: string;
  full_name: string;
  email: string | null;
  phone: string;
  company: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  organization_id: string;
  customer_id: string | null;
  status: LeadStatus;
  source: string | null;
  assigned_to: string | null;
  campaign_id: string | null;
  consent_given: boolean;
  opted_out: boolean;
  notes: string | null;
  score: number | null;
  score_explanation: string | null;
  interest_level: string | null;
  budget_confirmed: boolean;
  requirements: string | null;
  purchase_timeline: string | null;
  objections: string | null;
  created_at: string;
  updated_at: string;
}

export interface Call {
  id: string;
  organization_id: string;
  lead_id: string | null;
  customer_id: string | null;
  vapi_call_id: string | null;
  status: CallStatus;
  direction: string;
  duration_seconds: number | null;
  started_at: string | null;
  ended_at: string | null;
  failure_reason: string | null;
  call_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface CallTranscript {
  id: string;
  call_id: string;
  transcript_text: string;
  created_at: string;
}

export interface CallSummary {
  id: string;
  call_id: string;
  summary: string;
  outcome: string;
  sentiment: 'positive' | 'neutral' | 'negative' | 'unknown';
  intent: string | null;
  objections: string | null;
  follow_up_recommended: boolean;
  created_at: string;
}

export interface Campaign {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  status: CampaignStatus;
  script: string;
  qualification_questions: unknown[];
  max_calls_per_day: number;
  calling_start_hour: number;
  calling_end_hour: number;
  retry_count: number;
  timezone: string;
  created_at: string;
  updated_at: string;
}

export interface CampaignLead {
  id: string;
  campaign_id: string;
  lead_id: string;
  status: CampaignLeadStatus;
  attempts: number;
  last_attempt_at: string | null;
  created_at: string;
}

export interface Document {
  id: string;
  organization_id: string;
  filename: string;
  file_type: string;
  file_size: number;
  status: DocumentStatus;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface FollowUp {
  id: string;
  organization_id: string;
  lead_id: string;
  call_id: string | null;
  title: string;
  description: string | null;
  due_date: string;
  priority: FollowUpPriority;
  status: FollowUpStatus;
  callback_preference: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: string;
  organization_id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

// API response wrappers
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface DashboardStats {
  total_leads: number;
  total_calls: number;
  total_customers: number;
  conversion_rate: number;
  active_campaigns: number;
  pending_followups: number;
}
