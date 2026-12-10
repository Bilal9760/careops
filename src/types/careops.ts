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
  code: string;
  name: string;
  role: string;
  departmentScope: string;
  status: AgentStatus;
  mvpImplemented: boolean;
  previewOnly: boolean;
  guardrailRule: string;
  lastAction: string;
  lastUpdated: string;
  capabilities: string[];
}

export type WorkflowStepStatus =
  | 'Completed'
  | 'In Progress'
  | 'Waiting for Approval'
  | 'Queued'
  | 'Failed'
  | 'Cancelled'
  | 'Rejected';

export type WorkflowRunStatus =
  | 'Draft'
  | 'Pending'
  | 'Running'
  | 'Waiting for Approval'
  | 'Completed'
  | 'Failed'
  | 'Cancelled';

export interface WorkflowStep {
  id: string;
  stepKey: string;
  stepOrder: number;
  title: string;
  agentCode: string;
  agentName: string;
  status: string;
  summary: string;
  outputPayload: Record<string, unknown>;
  requiresApproval: boolean;
  timestamp: string;
}

export interface WorkflowPipeline {
  id: string;
  title: string;
  instruction: string;
  department: string;
  createdAt: string;
  status: WorkflowRunStatus;
  threadId: string;
  executionPlan: Record<string, unknown>;
  errorMessage: string | null;
  completedAt: string | null;
  steps: WorkflowStep[];
}

export type ApprovalStatus =
  | 'Pending'
  | 'Approved'
  | 'Revision Requested'
  | 'Rejected'
  | 'Cancelled'
  | 'Expired';

export interface ApprovalItem {
  id: string;
  workflowRunId: string | null;
  title: string;
  category: string;
  department: string;
  proposedByAgent: string;
  actionType: string;
  actionHash: string;
  summary: string;
  rationale: string;
  draftPayload: Record<string, unknown>;
  status: ApprovalStatus;
  createdAt: string;
  linkedRecordType: string | null;
  linkedRecordId: string | null;
}

export interface AppointmentRecord {
  id: string;
  patientId: string;
  clinicianId: string;
  department: string;
  startAt: string;
  endAt: string;
  date: string;
  timeSlot: string;
  localTimezone: string;
  visitType: string;
  status: string;
  provisionalExpiresAt: string | null;
  matchedByAgent: boolean;
  approvalId: string | null;
  notes: string;
}

export interface AvailabilitySlot {
  clinicianId: string;
  clinicianName: string;
  department: string;
  startAtUtc: string;
  endAtUtc: string;
  localTimezone: string;
  localDate: string;
  localTimeRange: string;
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
  escalationReason?: string | null;
  classification: string;
  confidence: number | null;
  status: EnquiryStatus;
  assignedTeam: string;
  aiDraftReply: string | null;
}

export interface ExtractedDocument {
  id: string;
  fileName: string;
  mimeType: string;
  fileSizeBytes: number;
  fileSha256: string;
  storagePath: string;
  documentType: 'GP Referral' | 'Intake Packet' | 'Insurance Authorization' | 'Discharge Summary';
  department: string;
  uploadedAt: string;
  extractionStatus: string;
  status: 'Extracted' | 'Verified' | 'Needs Review';
  extractedFields: Record<string, unknown>;
  reviewRequiredFields: string[];
  verifiedFields: Record<string, unknown>;
  verifiedAt: string | null;
}

export type TaskPriority = 'High' | 'Standard' | 'Low';
export type TaskStatus = 'Pending' | 'In Progress' | 'Completed' | 'Cancelled';
export type TaskTeam =
  | 'Reception'
  | 'Cardiology'
  | 'Radiology'
  | 'General Surgery'
  | 'Billing'
  | 'Ward B'
  | 'Executive Administration';

export interface StaffTask {
  id: string;
  workflowRunId: string | null;
  title: string;
  team: string;
  assigneeId: string | null;
  assignee: string;
  priority: TaskPriority;
  dueTime: string;
  sourceAgent: string;
  status: TaskStatus;
  completed: boolean;
  notes: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  actorType: string;
  action: string;
  target: string;
  department: string;
  policyCheck: string;
  details: string;
  workflowRunId: string | null;
}

export interface IntegrationConnector {
  id: string;
  name: string;
  vendor: string;
  protocol: string;
  category: string;
  status: string;
  isSimulated: boolean;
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
  organizationId: string;
  organizationName: string;
  permissions: string[];
}

export interface WorkspaceSettings {
  hospitalName: string;
  campusCode: string;
  requireApprovalBookings: boolean;
  requireApprovalOutboundReplies: boolean;
  requireApprovalBillingOverLimit: boolean;
  billingApprovalThreshold: number;
  requireApprovalDischargePackets: boolean;
  auditRetentionDays: number;
}

export interface AnalyticsSummary {
  totalWorkflows: number;
  completedWorkflows: number;
  waitingForApprovalWorkflows: number;
  failedWorkflows: number;
  pendingApprovals: number;
  confirmedAppointments: number;
  provisionalAppointments: number;
  openTasks: number;
  escalatedEnquiries: number;
  documentsNeedingReview: number;
}

export interface BackendHealth {
  status: string;
  database: string;
  geminiConfigured: boolean;
  supabaseStorageConfigured: boolean;
}
