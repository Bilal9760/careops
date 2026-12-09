export type RoutePath =
  | '/'
  | '/login'
  | '/command-centre'
  | '/agent-workspace'
  | '/workflow-studio'
  | '/approval-centre'
  | '/appointments'
  | '/patient-enquiries'
  | '/documents'
  | '/staff-tasks'
  | '/reports-analytics'
  | '/audit-logs'
  | '/integrations'
  | '/settings';

export type AgentStatus = 'Active' | 'Paused' | 'Reviewing';

export interface CareAgent {
  id: string;
  name: string;
  role: string;
  departmentScope: string;
  status: AgentStatus;
  tasksCompletedToday: number;
  avgTurnaroundMinutes: number;
  guardrailRule: string;
  lastAction: string;
  lastUpdated: string;
  capabilities: string[];
}

export type WorkflowStepStatus = 'Completed' | 'In Progress' | 'Awaiting Approval' | 'Queued';

export interface WorkflowStep {
  id: string;
  title: string;
  agentId: string;
  agentName: string;
  status: WorkflowStepStatus;
  summary: string;
  outputPayload: string;
  requiresApproval?: boolean;
  timestamp: string;
}

export interface WorkflowPipeline {
  id: string;
  title: string;
  department: string;
  patientRef: string;
  initiatedBy: string;
  createdAt: string;
  status: 'Running' | 'Awaiting Approval' | 'Completed';
  steps: WorkflowStep[];
}

export type ApprovalCategory = 'Appointment' | 'Billing' | 'Patient Reply' | 'Discharge';
export type ApprovalStatus = 'Pending' | 'Approved' | 'Revision Requested' | 'Rejected';

export interface ApprovalItem {
  id: string;
  title: string;
  category: ApprovalCategory;
  department: string;
  proposedByAgent: string;
  patientName: string;
  mrn: string;
  summary: string;
  rationale: string;
  draftPayload: Record<string, string>;
  status: ApprovalStatus;
  createdAt: string;
  reviewedBy?: string;
  reviewedAt?: string;
  reviewNotes?: string;
  linkedRecordId?: string;
  linkedWorkflowId?: string;
}

export type AppointmentStatus = 'Confirmed' | 'Provisional AI Match' | 'Checked In' | 'Rescheduled';

export interface AppointmentRecord {
  id: string;
  patientName: string;
  mrn: string;
  department: string;
  clinician: string;
  date: string;
  timeSlot: string;
  visitType: string;
  status: AppointmentStatus;
  matchedByAgent?: boolean;
  notes: string;
}

export type EnquiryStatus = 'New' | 'Draft Ready' | 'Escalated to Clinician' | 'Sent';

export interface PatientEnquiry {
  id: string;
  patientName: string;
  mrn: string;
  channel: 'Patient Portal' | 'Email' | 'SMS Intake';
  subject: string;
  message: string;
  receivedAt: string;
  isClinicalEscalation: boolean;
  escalationReason?: string;
  status: EnquiryStatus;
  assignedTeam: string;
  aiDraftReply: string;
}

export interface ExtractedDocument {
  id: string;
  fileName: string;
  documentType: 'GP Referral' | 'Intake Packet' | 'Insurance Authorization' | 'Discharge Summary';
  patientName: string;
  mrn: string;
  department: string;
  uploadedAt: string;
  confidencePercent: number;
  status: 'Extracted' | 'Verified' | 'Needs Review';
  extractedFields: Array<{
    label: string;
    value: string;
  }>;
}

export type TaskPriority = 'High' | 'Standard' | 'Low';
export type TaskTeam = 'Reception' | 'Cardiology' | 'Billing' | 'Ward B';

export interface StaffTask {
  id: string;
  title: string;
  team: TaskTeam;
  assignee: string;
  priority: TaskPriority;
  dueTime: string;
  sourceAgent: string;
  completed: boolean;
  notes: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  actorType: 'AI Agent' | 'Staff Member' | 'System Policy';
  action: string;
  target: string;
  department: string;
  policyCheck: 'Passed' | 'Human Approval Required' | 'Escalated';
  details: string;
}

export interface IntegrationConnector {
  id: string;
  name: string;
  vendor: string;
  protocol: string;
  category: 'EHR' | 'Imaging' | 'Billing' | 'Messaging';
  status: 'Connected' | 'Sync Paused';
  lastSync: string;
  recordsSyncedToday: number;
  endpointSummary: string;
}

export interface StaffProfile {
  id: string;
  name: string;
  role: string;
  department: string;
  initials: string;
  email: string;
}

export interface WorkspaceSettings {
  hospitalName: string;
  campusCode: string;
  requireApprovalBookings: boolean;
  requireApprovalOutboundReplies: boolean;
  requireApprovalBillingOverLimit: boolean;
  billingApprovalThreshold: number;
  requireApprovalDischargePackets: boolean;
  autoEscalateClinicalKeywords: string[];
  auditRetentionDays: number;
}
