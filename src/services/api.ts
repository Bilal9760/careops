import { getActiveAccessToken } from '../lib/supabase';

const configuredApiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim();
const API_BASE_URL = (configuredApiBaseUrl || (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/$/, '');

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

type TokenProvider = () => Promise<string | null>;
type UnauthorizedHandler = () => void;

let tokenProvider: TokenProvider = getActiveAccessToken;
let onUnauthorizedHandler: UnauthorizedHandler | null = null;

export function configureApiClient(opts: {
  getToken?: TokenProvider;
  onUnauthorized?: UnauthorizedHandler;
}): void {
  if (opts.getToken) tokenProvider = opts.getToken;
  if (opts.onUnauthorized) onUnauthorizedHandler = opts.onUnauthorized;
}

function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export interface ApiRequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  formData?: FormData;
  idempotencyKey?: string;
  requiresAuth?: boolean;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    formData,
    idempotencyKey,
    requiresAuth = true,
  } = options;

  const headers: Record<string, string> = {};
  if (requiresAuth) {
    const token = await tokenProvider();
    if (!token) {
      if (onUnauthorizedHandler) onUnauthorizedHandler();
      throw new ApiError(401, 'unauthenticated', 'Your staff session has expired or is missing. Please sign in.');
    }
    headers.Authorization = `Bearer ${token}`;
  }

  if (method === 'POST' || method === 'PATCH') {
    headers['Idempotency-Key'] = idempotencyKey || generateIdempotencyKey();
  }

  let payloadBody: BodyInit | undefined;
  if (formData) {
    payloadBody = formData;
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payloadBody = JSON.stringify(body);
  }

  let response: Response;
  if (!API_BASE_URL) {
    throw new ApiError(
      0,
      'configuration_error',
      'CareOps API is not configured for this deployment. Set VITE_API_BASE_URL in the Vercel project.'
    );
  }

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: payloadBody,
    });
  } catch {
    throw new ApiError(
      0,
      'network_error',
      `Unable to reach CareOps API at ${API_BASE_URL}. Ensure the FastAPI backend is running.`
    );
  }

  if (response.status === 401 && requiresAuth && onUnauthorizedHandler) {
    onUnauthorizedHandler();
  }

  const contentType = response.headers.get('content-type') || '';
  const parsed = contentType.includes('application/json') ? await response.json() : null;

  if (!response.ok) {
    const errObj = parsed?.error || {};
    const msg =
      errObj.message ||
      (typeof parsed?.detail === 'string' ? parsed.detail : null) ||
      `Request failed with status ${response.status}.`;
    const code = errObj.code || `http_${response.status}`;
    throw new ApiError(response.status, code, msg, errObj.details);
  }

  return parsed as T;
}

export interface ApiHealthResponse {
  status: string;
  database: string;
  workflow_checkpointer?: string;
  gemini_configured: boolean;
  supabase_storage_configured: boolean;
}

export interface ApiAuthMeResponse {
  user_id: string;
  email: string;
  full_name: string;
  organization_id: string;
  organization_name: string;
  role: string;
  department: string;
  permissions: string[];
}

export interface ApiAgent {
  id: string;
  code: string;
  name: string;
  role: string;
  department_scope: string;
  status: 'Active' | 'Paused' | 'Reviewing';
  mvp_implemented: boolean;
  preview_only: boolean;
  guardrail_rule: string;
  capabilities: string[];
  last_action: string;
  last_activity_at: string | null;
}

export interface ApiWorkflowStep {
  id: string;
  step_key: string;
  step_order: number;
  title: string;
  agent_code: string;
  agent_name: string;
  status: string;
  summary: string;
  output_payload: Record<string, unknown>;
  requires_approval: boolean;
  executed_at: string | null;
}

export interface ApiWorkflowRun {
  id: string;
  organization_id: string;
  title: string;
  instruction: string;
  department: string;
  status: string;
  langgraph_thread_id: string;
  execution_plan: Record<string, unknown>;
  error_message: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApiApproval {
  id: string;
  organization_id: string;
  workflow_run_id: string | null;
  category: string;
  department: string;
  proposed_by_agent: string;
  title: string;
  summary: string;
  rationale: string;
  action_type: string;
  action_hash: string;
  draft_payload: Record<string, unknown>;
  linked_record_type: string | null;
  linked_record_id: string | null;
  status: 'Pending' | 'Approved' | 'Revision Requested' | 'Rejected' | 'Cancelled' | 'Expired';
  created_at: string;
  updated_at: string;
}

export interface ApiWorkflowDetail {
  workflow: ApiWorkflowRun;
  steps: ApiWorkflowStep[];
  approvals: ApiApproval[];
}

export interface ApiAppointment {
  id: string;
  organization_id: string;
  patient_id: string;
  clinician_id: string;
  department: string;
  start_at: string;
  end_at: string;
  local_timezone: string;
  local_time_range: string;
  visit_type: string;
  status: string;
  provisional_expires_at: string | null;
  matched_by_agent: boolean;
  approval_id: string | null;
  notes: string;
}

export interface ApiAvailabilitySlot {
  clinician_id: string;
  clinician_name: string;
  department: string;
  start_at_utc: string;
  end_at_utc: string;
  local_timezone: string;
  local_date: string;
  local_time_range: string;
}

export interface ApiEnquiry {
  id: string;
  organization_id: string;
  patient_id: string | null;
  patient_name: string;
  mrn: string;
  channel: 'Patient Portal' | 'Email' | 'SMS Intake';
  subject: string;
  message: string;
  received_at: string;
  is_clinical_escalation: boolean;
  escalation_reason: string | null;
  classification: string;
  confidence: number | null;
  status: 'New' | 'Draft Ready' | 'Escalated to Clinician' | 'Sent';
  assigned_team: string;
  ai_draft_reply: string | null;
}

export interface ApiDocument {
  id: string;
  organization_id: string;
  patient_id: string | null;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  file_sha256: string;
  storage_path: string;
  document_type: 'GP Referral' | 'Intake Packet' | 'Insurance Authorization' | 'Discharge Summary';
  department: string;
  extraction_status: string;
  status: 'Extracted' | 'Verified' | 'Needs Review';
  extracted_fields: Record<string, unknown>;
  review_required_fields: string[];
  verified_fields: Record<string, unknown>;
  verified_by: string | null;
  verified_at: string | null;
  created_at: string;
}

export interface ApiTask {
  id: string;
  organization_id: string;
  workflow_run_id: string | null;
  title: string;
  team: string;
  assignee_id: string | null;
  assignee_name: string;
  priority: 'High' | 'Standard' | 'Low';
  due_at: string | null;
  source_agent: string;
  status: 'Pending' | 'In Progress' | 'Completed' | 'Cancelled';
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface ApiAnalyticsSummary {
  total_workflows: number;
  completed_workflows: number;
  waiting_for_approval_workflows: number;
  failed_workflows: number;
  pending_approvals: number;
  confirmed_appointments: number;
  provisional_appointments: number;
  open_tasks: number;
  escalated_enquiries: number;
  documents_needing_review: number;
}

export interface ApiAuditLog {
  id: string;
  organization_id: string;
  timestamp: string;
  actor_id: string | null;
  actor_type: string;
  actor_label: string;
  action: string;
  target_type: string;
  target_id: string;
  department: string;
  policy_check: string;
  details: string;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  workflow_run_id: string | null;
}

export interface ApiIntegration {
  id: string;
  name: string;
  vendor: string;
  protocol: string;
  category: string;
  status: string;
  is_simulated: boolean;
  last_sync_at: string | null;
  records_synced_today: number;
  endpoint_summary: string;
}

export interface ApiSettingsResponse {
  organization_id: string;
  hospital_name: string;
  campus_code: string;
  settings: Record<string, unknown>;
}

export const careopsApi = {
  health: () => apiRequest<ApiHealthResponse>('/api/v1/health', { requiresAuth: false }),
  authMe: () => apiRequest<ApiAuthMeResponse>('/api/v1/auth/me'),

  listAgents: () => apiRequest<ApiAgent[]>('/api/v1/agents'),
  patchAgentStatus: (agentId: string, status: 'Active' | 'Paused' | 'Reviewing') =>
    apiRequest<ApiAgent>(`/api/v1/agents/${agentId}/status`, { method: 'PATCH', body: { status } }),

  listWorkflows: () => apiRequest<ApiWorkflowRun[]>('/api/v1/workflows'),
  getWorkflowDetail: (id: string) => apiRequest<ApiWorkflowDetail>(`/api/v1/workflows/${id}`),
  runWorkflow: (payload: {
    instruction: string;
    document_id?: string | null;
    enquiry_id?: string | null;
    patient_name?: string | null;
    preferred_date?: string | null;
  }) =>
    apiRequest<ApiWorkflowDetail>('/api/v1/workflows/run', { method: 'POST', body: payload }),
  cancelWorkflow: (id: string) =>
    apiRequest<ApiWorkflowRun>(`/api/v1/workflows/${id}/cancel`, { method: 'POST' }),

  listApprovals: () => apiRequest<ApiApproval[]>('/api/v1/approvals'),
  decideApproval: (
    approvalId: string,
    payload: { decision: 'Approved' | 'Rejected' | 'Cancelled'; expected_action_hash: string; notes?: string }
  ) =>
    apiRequest<{ approval: ApiApproval; workflow_status: string | null }>(
      `/api/v1/approvals/${approvalId}/decision`,
      { method: 'POST', body: payload }
    ),

  listAppointments: () => apiRequest<ApiAppointment[]>('/api/v1/appointments'),
  checkAvailability: (params: { department: string; target_date: string; timezone?: string }) => {
    const qs = new URLSearchParams({
      department: params.department,
      target_date: params.target_date,
      ...(params.timezone ? { timezone: params.timezone } : {}),
    });
    return apiRequest<ApiAvailabilitySlot[]>(`/api/v1/appointments/availability?${qs.toString()}`);
  },
  createProvisionalHold: (payload: {
    patient_id: string;
    clinician_id: string;
    department: string;
    start_at: string;
    end_at: string;
    visit_type: string;
    notes?: string;
  }) =>
    apiRequest<ApiAppointment>('/api/v1/appointments/provisional', { method: 'POST', body: payload }),
  confirmAppointment: (appointmentId: string, payload: { approval_id?: string; notes?: string }) =>
    apiRequest<ApiAppointment>(`/api/v1/appointments/${appointmentId}/confirm`, {
      method: 'PATCH',
      body: payload,
    }),

  listEnquiries: () => apiRequest<ApiEnquiry[]>('/api/v1/enquiries'),
  createEnquiry: (payload: {
    patient_name: string;
    channel: 'Patient Portal' | 'Email' | 'SMS Intake';
    subject: string;
    message: string;
    assigned_team?: string;
  }) => apiRequest<ApiEnquiry>('/api/v1/enquiries', { method: 'POST', body: payload }),
  replyEnquiry: (enquiryId: string, payload: { final_reply: string; approval_id?: string }) =>
    apiRequest<ApiEnquiry>(`/api/v1/enquiries/${enquiryId}/reply`, { method: 'POST', body: payload }),
  escalateEnquiry: (enquiryId: string, reason: string) =>
    apiRequest<ApiEnquiry>(`/api/v1/enquiries/${enquiryId}/escalate`, {
      method: 'POST',
      body: { reason },
    }),

  listDocuments: () => apiRequest<ApiDocument[]>('/api/v1/documents'),
  uploadDocument: (formData: FormData) =>
    apiRequest<ApiDocument>('/api/v1/documents/upload', { method: 'POST', formData }),
  verifyDocument: (documentId: string, verified_fields: Record<string, string>, notes?: string) =>
    apiRequest<ApiDocument>(`/api/v1/documents/${documentId}/verify`, {
      method: 'PATCH',
      body: { verified_fields, notes },
    }),

  listTasks: () => apiRequest<ApiTask[]>('/api/v1/tasks'),
  createTask: (payload: {
    title: string;
    team: string;
    priority: 'High' | 'Standard' | 'Low';
    notes?: string;
  }) => apiRequest<ApiTask>('/api/v1/tasks', { method: 'POST', body: payload }),
  updateTaskStatus: (
    taskId: string,
    payload: {
      status: 'Pending' | 'In Progress' | 'Completed' | 'Cancelled';
      expected_status?: 'Pending' | 'In Progress' | 'Completed' | 'Cancelled';
    }
  ) => apiRequest<ApiTask>(`/api/v1/tasks/${taskId}/status`, { method: 'PATCH', body: payload }),

  getAnalyticsSummary: () => apiRequest<ApiAnalyticsSummary>('/api/v1/analytics/summary'),
  listAuditLogs: () => apiRequest<ApiAuditLog[]>('/api/v1/audit-logs'),
  listIntegrations: () => apiRequest<ApiIntegration[]>('/api/v1/integrations'),
  getSettings: () => apiRequest<ApiSettingsResponse>('/api/v1/settings'),
  updateSettings: (partial: Record<string, unknown>) =>
    apiRequest<ApiSettingsResponse>('/api/v1/settings', { method: 'PATCH', body: partial }),
};
