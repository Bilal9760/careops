import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  getSupabaseClient,
  isSupabaseConfigured,
  signInWithSupabaseEmail,
  signOutSupabase,
} from '../lib/supabase';
import {
  ApiAgent,
  ApiAppointment,
  ApiApproval,
  ApiAuditLog,
  ApiAuthMeResponse,
  ApiDocument,
  ApiEnquiry,
  ApiError,
  ApiIntegration,
  ApiTask,
  ApiWorkflowDetail,
  ApiWorkflowRun,
  careopsApi,
  configureApiClient,
} from '../services/api';
import {
  AnalyticsSummary,
  AppointmentRecord,
  ApprovalItem,
  AuditLogEntry,
  AvailabilitySlot,
  BackendHealth,
  CareAgent,
  ExtractedDocument,
  IntegrationConnector,
  PatientEnquiry,
  StaffProfile,
  StaffTask,
  TaskPriority,
  TaskStatus,
  WorkflowPipeline,
  WorkflowRunStatus,
  WorkspaceSettings,
} from '../types/careops';

interface CareOpsContextValue {
  isAuthenticated: boolean;
  authLoading: boolean;
  dataLoading: boolean;
  supabaseConfigured: boolean;
  errorBanner: string | null;
  health: BackendHealth | null;
  currentUser: StaffProfile | null;
  agents: CareAgent[];
  workflows: WorkflowPipeline[];
  approvals: ApprovalItem[];
  appointments: AppointmentRecord[];
  enquiries: PatientEnquiry[];
  documents: ExtractedDocument[];
  tasks: StaffTask[];
  auditLogs: AuditLogEntry[];
  integrations: IntegrationConnector[];
  analytics: AnalyticsSummary | null;
  settings: WorkspaceSettings;

  clearError: () => void;
  hasPermission: (permission: string) => boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  refreshAll: () => Promise<void>;

  toggleAgentStatus: (agentId: string) => Promise<void>;
  runCommandWorkflow: (params: {
    instruction: string;
    documentId?: string | null;
    enquiryId?: string | null;
    patientName?: string | null;
    preferredDate?: string | null;
  }) => Promise<{ workflowId: string; approvalId: string | null }>;
  loadWorkflowDetail: (workflowId: string) => Promise<WorkflowPipeline>;
  cancelWorkflowRun: (workflowId: string) => Promise<void>;
  resolveApproval: (
    approvalId: string,
    decision: 'Approved' | 'Rejected' | 'Cancelled',
    expectedActionHash: string,
    notes?: string
  ) => Promise<{ workflowStatus: string | null }>;
  checkAvailability: (
    department: string,
    targetDate: string,
    timezone?: string
  ) => Promise<AvailabilitySlot[]>;
  confirmAppointment: (appointmentId: string, approvalId?: string) => Promise<void>;
  createProvisionalAppointment: (payload: {
    patientId: string;
    clinicianId: string;
    department: string;
    startAt: string;
    endAt: string;
    visitType: string;
    notes?: string;
  }) => Promise<void>;
  createEnquiry: (payload: {
    patientName: string;
    channel: 'Patient Portal' | 'Email' | 'SMS Intake';
    subject: string;
    message: string;
    assignedTeam?: string;
  }) => Promise<PatientEnquiry>;
  sendEnquiryReply: (enquiryId: string, finalReply: string, approvalId?: string) => Promise<void>;
  escalateEnquiry: (enquiryId: string, reason: string) => Promise<void>;
  uploadDocument: (
    file: File,
    docType: ExtractedDocument['documentType'],
    department: string
  ) => Promise<ExtractedDocument>;
  verifyDocument: (
    docId: string,
    verifiedFields: Record<string, string>,
    notes?: string
  ) => Promise<void>;
  updateTaskStatus: (
    taskId: string,
    status: TaskStatus,
    expectedStatus?: TaskStatus
  ) => Promise<void>;
  addStaffTask: (payload: {
    title: string;
    team: string;
    priority: TaskPriority;
    notes?: string;
  }) => Promise<void>;
  updateSettings: (partial: Partial<WorkspaceSettings>) => Promise<void>;
}

const DEFAULT_SETTINGS: WorkspaceSettings = {
  hospitalName: 'Northstar Medical Centre',
  campusCode: 'NMC-MAIN',
  requireApprovalBookings: true,
  requireApprovalOutboundReplies: true,
  requireApprovalBillingOverLimit: true,
  billingApprovalThreshold: 500,
  requireApprovalDischargePackets: true,
  auditRetentionDays: 365,
};

function makeInitials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/);
  if (parts.length === 0) return 'ST';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function formatTime(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function mapAuthMe(me: ApiAuthMeResponse): StaffProfile {
  return {
    id: me.user_id,
    name: me.full_name,
    role: me.role,
    department: me.department,
    initials: makeInitials(me.full_name),
    email: me.email,
    organizationId: me.organization_id,
    organizationName: me.organization_name,
    permissions: me.permissions,
  };
}

function mapAgent(a: ApiAgent): CareAgent {
  return {
    id: a.id,
    code: a.code,
    name: a.name,
    role: a.role,
    departmentScope: a.department_scope,
    status: a.status,
    mvpImplemented: a.mvp_implemented,
    previewOnly: a.preview_only,
    guardrailRule: a.guardrail_rule,
    lastAction: a.last_action || 'No actions executed yet.',
    lastUpdated: formatTime(a.last_activity_at),
    capabilities: a.capabilities || [],
  };
}

function mapWorkflow(w: ApiWorkflowRun, steps: ApiWorkflowDetail['steps'] = []): WorkflowPipeline {
  return {
    id: w.id,
    title: w.title,
    instruction: w.instruction,
    department: w.department,
    createdAt: formatTime(w.created_at),
    status: (w.status as WorkflowRunStatus) || 'Pending',
    threadId: w.langgraph_thread_id,
    executionPlan: w.execution_plan || {},
    errorMessage: w.error_message,
    completedAt: w.completed_at,
    steps: steps.map((s) => ({
      id: s.id,
      stepKey: s.step_key,
      stepOrder: s.step_order,
      title: s.title,
      agentCode: s.agent_code,
      agentName: s.agent_name,
      status: s.status,
      summary: s.summary,
      outputPayload: s.output_payload || {},
      requiresApproval: s.requires_approval,
      timestamp: formatTime(s.executed_at),
    })),
  };
}

function mapApproval(a: ApiApproval): ApprovalItem {
  return {
    id: a.id,
    workflowRunId: a.workflow_run_id,
    title: a.title,
    category: a.category,
    department: a.department,
    proposedByAgent: a.proposed_by_agent,
    actionType: a.action_type,
    actionHash: a.action_hash,
    summary: a.summary,
    rationale: a.rationale,
    draftPayload: a.draft_payload || {},
    status: a.status,
    createdAt: formatTime(a.created_at),
    linkedRecordType: a.linked_record_type,
    linkedRecordId: a.linked_record_id,
  };
}

function mapAppointment(a: ApiAppointment): AppointmentRecord {
  const dt = new Date(a.start_at);
  return {
    id: a.id,
    patientId: a.patient_id,
    clinicianId: a.clinician_id,
    department: a.department,
    startAt: a.start_at,
    endAt: a.end_at,
    date: Number.isNaN(dt.getTime())
      ? a.start_at
      : dt.toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' }),
    timeSlot: a.local_time_range || formatTime(a.start_at),
    localTimezone: a.local_timezone,
    visitType: a.visit_type,
    status: a.status,
    provisionalExpiresAt: a.provisional_expires_at,
    matchedByAgent: a.matched_by_agent,
    approvalId: a.approval_id,
    notes: a.notes,
  };
}

function mapEnquiry(e: ApiEnquiry): PatientEnquiry {
  return {
    id: e.id,
    patientName: e.patient_name,
    mrn: e.mrn,
    channel: e.channel,
    subject: e.subject,
    message: e.message,
    receivedAt: formatTime(e.received_at),
    isClinicalEscalation: e.is_clinical_escalation,
    escalationReason: e.escalation_reason,
    classification: e.classification,
    confidence: e.confidence,
    status: e.status,
    assignedTeam: e.assigned_team,
    aiDraftReply: e.ai_draft_reply,
  };
}

function mapDocument(d: ApiDocument): ExtractedDocument {
  return {
    id: d.id,
    fileName: d.file_name,
    mimeType: d.mime_type,
    fileSizeBytes: d.file_size_bytes,
    fileSha256: d.file_sha256,
    storagePath: d.storage_path,
    documentType: d.document_type,
    department: d.department,
    uploadedAt: formatTime(d.created_at),
    extractionStatus: d.extraction_status,
    status: d.status,
    extractedFields: d.extracted_fields || {},
    reviewRequiredFields: d.review_required_fields || [],
    verifiedFields: d.verified_fields || {},
    verifiedAt: d.verified_at ? formatTime(d.verified_at) : null,
  };
}

function mapTask(t: ApiTask): StaffTask {
  return {
    id: t.id,
    workflowRunId: t.workflow_run_id,
    title: t.title,
    team: t.team,
    assigneeId: t.assignee_id,
    assignee: t.assignee_name,
    priority: t.priority,
    dueTime: t.due_at ? formatTime(t.due_at) : 'Unscheduled',
    sourceAgent: t.source_agent,
    status: t.status,
    completed: t.status === 'Completed',
    notes: t.notes,
  };
}

function mapAudit(a: ApiAuditLog): AuditLogEntry {
  return {
    id: a.id,
    timestamp: formatTime(a.timestamp),
    actor: a.actor_label,
    actorType: a.actor_type,
    action: a.action,
    target: `${a.target_type}:${a.target_id}`,
    department: a.department,
    policyCheck: a.policy_check,
    details: a.details,
    workflowRunId: a.workflow_run_id,
  };
}

function mapIntegration(i: ApiIntegration): IntegrationConnector {
  return {
    id: i.id,
    name: i.name,
    vendor: i.vendor,
    protocol: i.protocol,
    category: i.category,
    status: i.status,
    isSimulated: i.is_simulated,
    lastSync: i.last_sync_at ? formatTime(i.last_sync_at) : 'Never (Simulated)',
    recordsSyncedToday: i.records_synced_today,
    endpointSummary: i.endpoint_summary,
  };
}

const CareOpsContext = createContext<CareOpsContextValue | null>(null);

export const CareOpsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [authLoading, setAuthLoading] = useState(true);
  const [dataLoading, setDataLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [currentUser, setCurrentUser] = useState<StaffProfile | null>(null);

  const [agents, setAgents] = useState<CareAgent[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowPipeline[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [appointments, setAppointments] = useState<AppointmentRecord[]>([]);
  const [enquiries, setEnquiries] = useState<PatientEnquiry[]>([]);
  const [documents, setDocuments] = useState<ExtractedDocument[]>([]);
  const [tasks, setTasks] = useState<StaffTask[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationConnector[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [settings, setSettings] = useState<WorkspaceSettings>(DEFAULT_SETTINGS);

  const resetAuthenticatedState = useCallback(() => {
    setCurrentUser(null);
    setAgents([]);
    setWorkflows([]);
    setApprovals([]);
    setAppointments([]);
    setEnquiries([]);
    setDocuments([]);
    setTasks([]);
    setAuditLogs([]);
    setIntegrations([]);
    setAnalytics(null);
    setSettings(DEFAULT_SETTINGS);
  }, []);

  const refreshAll = useCallback(async () => {
    setDataLoading(true);
    try {
      const me = await careopsApi.authMe();
      const user = mapAuthMe(me);
      setCurrentUser(user);
      const perms = new Set(user.permissions);

      const [
        agentsRes,
        wfRes,
        aprRes,
        apptRes,
        enqRes,
        docRes,
        taskRes,
        auditRes,
        intRes,
        analyticsRes,
        settingsRes,
      ] = await Promise.allSettled([
        perms.has('agents:read') ? careopsApi.listAgents() : Promise.resolve([]),
        perms.has('workflows:read') ? careopsApi.listWorkflows() : Promise.resolve([]),
        perms.has('approvals:read') ? careopsApi.listApprovals() : Promise.resolve([]),
        perms.has('appointments:read') ? careopsApi.listAppointments() : Promise.resolve([]),
        perms.has('enquiries:read') ? careopsApi.listEnquiries() : Promise.resolve([]),
        perms.has('documents:read') ? careopsApi.listDocuments() : Promise.resolve([]),
        perms.has('tasks:read') ? careopsApi.listTasks() : Promise.resolve([]),
        perms.has('audit:read') ? careopsApi.listAuditLogs() : Promise.resolve([]),
        perms.has('integrations:read') ? careopsApi.listIntegrations() : Promise.resolve([]),
        perms.has('analytics:read') ? careopsApi.getAnalyticsSummary() : Promise.resolve(null),
        perms.has('settings:read') ? careopsApi.getSettings() : Promise.resolve(null),
      ]);

      if (agentsRes.status === 'fulfilled') setAgents(agentsRes.value.map(mapAgent));
      if (wfRes.status === 'fulfilled') {
        const baseList = wfRes.value;
        // Fetch step details for the top 5 workflows so Workflow Studio & Command Centre show live steps
        const details = await Promise.allSettled(
          baseList.slice(0, 5).map((w) => careopsApi.getWorkflowDetail(w.id))
        );
        const detailMap = new Map<string, ApiWorkflowDetail>();
        details.forEach((d) => {
          if (d.status === 'fulfilled') detailMap.set(d.value.workflow.id, d.value);
        });
        setWorkflows(
          baseList.map((w) => mapWorkflow(w, detailMap.get(w.id)?.steps || []))
        );
      }
      if (aprRes.status === 'fulfilled') setApprovals(aprRes.value.map(mapApproval));
      if (apptRes.status === 'fulfilled') setAppointments(apptRes.value.map(mapAppointment));
      if (enqRes.status === 'fulfilled') setEnquiries(enqRes.value.map(mapEnquiry));
      if (docRes.status === 'fulfilled') setDocuments(docRes.value.map(mapDocument));
      if (taskRes.status === 'fulfilled') setTasks(taskRes.value.map(mapTask));
      if (auditRes.status === 'fulfilled') setAuditLogs(auditRes.value.map(mapAudit));
      if (intRes.status === 'fulfilled') setIntegrations(intRes.value.map(mapIntegration));
      if (analyticsRes.status === 'fulfilled' && analyticsRes.value) {
        const a = analyticsRes.value;
        setAnalytics({
          totalWorkflows: a.total_workflows,
          completedWorkflows: a.completed_workflows,
          waitingForApprovalWorkflows: a.waiting_for_approval_workflows,
          failedWorkflows: a.failed_workflows,
          pendingApprovals: a.pending_approvals,
          confirmedAppointments: a.confirmed_appointments,
          provisionalAppointments: a.provisional_appointments,
          openTasks: a.open_tasks,
          escalatedEnquiries: a.escalated_enquiries,
          documentsNeedingReview: a.documents_needing_review,
        });
      }
      if (settingsRes.status === 'fulfilled' && settingsRes.value) {
        const s = settingsRes.value;
        const cfg = s.settings || {};
        setSettings({
          hospitalName: s.hospital_name,
          campusCode: s.campus_code,
          requireApprovalBookings: Boolean(cfg.require_approval_bookings ?? true),
          requireApprovalOutboundReplies: Boolean(cfg.require_approval_outbound_replies ?? true),
          requireApprovalBillingOverLimit: Boolean(cfg.require_approval_billing_over_limit ?? true),
          billingApprovalThreshold: Number(cfg.billing_approval_threshold ?? 500),
          requireApprovalDischargePackets: Boolean(cfg.require_approval_discharge_packets ?? true),
          auditRetentionDays: Number(cfg.audit_retention_days ?? 365),
        });
      }
      setErrorBanner(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to load workspace data.';
      setErrorBanner(msg);
      if (err instanceof ApiError && err.status === 401) {
        resetAuthenticatedState();
      }
    } finally {
      setDataLoading(false);
    }
  }, [resetAuthenticatedState]);

  useEffect(() => {
    configureApiClient({
      onUnauthorized: () => {
        resetAuthenticatedState();
        setErrorBanner('Your staff session has expired or is invalid. Please sign in again.');
      },
    });

    careopsApi
      .health()
      .then((h) =>
        setHealth({
          status: h.status,
          database: h.database,
          geminiConfigured: h.gemini_configured,
          supabaseStorageConfigured: h.supabase_storage_configured,
        })
      )
      .catch(() => {
        setHealth(null);
      });

    const supabase = getSupabaseClient();
    if (!supabase) {
      setAuthLoading(false);
      return;
    }

    let mounted = true;
    supabase.auth.getSession().then(async ({ data }) => {
      if (!mounted) return;
      if (data.session) {
        await refreshAll();
      }
      setAuthLoading(false);
    });

    const { data: subscription } = supabase.auth.onAuthStateChange(async (event, session) => {
      if (!mounted) return;
      if (event === 'SIGNED_OUT' || !session) {
        resetAuthenticatedState();
      } else if (event === 'SIGNED_IN' || event === 'TOKEN_REFRESHED') {
        await refreshAll();
      }
    });

    return () => {
      mounted = false;
      subscription.subscription.unsubscribe();
    };
  }, [refreshAll, resetAuthenticatedState]);

  const signIn = async (email: string, password: string) => {
    setErrorBanner(null);
    await signInWithSupabaseEmail(email, password);
    await refreshAll();
  };

  const signOut = async () => {
    await signOutSupabase();
    resetAuthenticatedState();
  };

  const hasPermission = (permission: string) =>
    Boolean(currentUser?.permissions.includes(permission));

  const toggleAgentStatus = async (agentId: string) => {
    const target = agents.find((a) => a.id === agentId);
    if (!target) return;
    const next = target.status === 'Paused' ? 'Active' : 'Paused';
    await careopsApi.patchAgentStatus(agentId, next);
    await refreshAll();
  };

  const runCommandWorkflow: CareOpsContextValue['runCommandWorkflow'] = async (params) => {
    const detail = await careopsApi.runWorkflow({
      instruction: params.instruction,
      document_id: params.documentId ?? null,
      enquiry_id: params.enquiryId ?? null,
      patient_name: params.patientName ?? null,
      preferred_date: params.preferredDate ?? null,
    });
    await refreshAll();
    return {
      workflowId: detail.workflow.id,
      approvalId: detail.approvals[0]?.id ?? null,
    };
  };

  const loadWorkflowDetail = async (workflowId: string): Promise<WorkflowPipeline> => {
    const detail = await careopsApi.getWorkflowDetail(workflowId);
    const mapped = mapWorkflow(detail.workflow, detail.steps);
    setWorkflows((prev) => prev.map((w) => (w.id === workflowId ? mapped : w)));
    return mapped;
  };

  const cancelWorkflowRun = async (workflowId: string) => {
    await careopsApi.cancelWorkflow(workflowId);
    await refreshAll();
  };

  const resolveApproval: CareOpsContextValue['resolveApproval'] = async (
    approvalId,
    decision,
    expectedActionHash,
    notes
  ) => {
    const res = await careopsApi.decideApproval(approvalId, {
      decision,
      expected_action_hash: expectedActionHash,
      notes,
    });
    await refreshAll();
    return { workflowStatus: res.workflow_status };
  };

  const checkAvailability = async (
    department: string,
    targetDate: string,
    timezone?: string
  ): Promise<AvailabilitySlot[]> => {
    const slots = await careopsApi.checkAvailability({
      department,
      target_date: targetDate,
      timezone,
    });
    return slots.map((s) => ({
      clinicianId: s.clinician_id,
      clinicianName: s.clinician_name,
      department: s.department,
      startAtUtc: s.start_at_utc,
      endAtUtc: s.end_at_utc,
      localTimezone: s.local_timezone,
      localDate: s.local_date,
      localTimeRange: s.local_time_range,
    }));
  };

  const confirmAppointment = async (appointmentId: string, approvalId?: string) => {
    await careopsApi.confirmAppointment(appointmentId, { approval_id: approvalId });
    await refreshAll();
  };

  const createProvisionalAppointment: CareOpsContextValue['createProvisionalAppointment'] = async (
    payload
  ) => {
    await careopsApi.createProvisionalHold({
      patient_id: payload.patientId,
      clinician_id: payload.clinicianId,
      department: payload.department,
      start_at: payload.startAt,
      end_at: payload.endAt,
      visit_type: payload.visitType,
      notes: payload.notes,
    });
    await refreshAll();
  };

  const createEnquiry: CareOpsContextValue['createEnquiry'] = async (payload) => {
    const created = await careopsApi.createEnquiry({
      patient_name: payload.patientName,
      channel: payload.channel,
      subject: payload.subject,
      message: payload.message,
      assigned_team: payload.assignedTeam,
    });
    await refreshAll();
    return mapEnquiry(created);
  };

  const sendEnquiryReply = async (enquiryId: string, finalReply: string, approvalId?: string) => {
    await careopsApi.replyEnquiry(enquiryId, {
      final_reply: finalReply,
      approval_id: approvalId,
    });
    await refreshAll();
  };

  const escalateEnquiry = async (enquiryId: string, reason: string) => {
    await careopsApi.escalateEnquiry(enquiryId, reason);
    await refreshAll();
  };

  const uploadDocument = async (
    file: File,
    docType: ExtractedDocument['documentType'],
    department: string
  ): Promise<ExtractedDocument> => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('document_type', docType);
    fd.append('department', department);
    const uploaded = await careopsApi.uploadDocument(fd);
    await refreshAll();
    return mapDocument(uploaded);
  };

  const verifyDocument = async (
    docId: string,
    verifiedFields: Record<string, string>,
    notes?: string
  ) => {
    await careopsApi.verifyDocument(docId, verifiedFields, notes);
    await refreshAll();
  };

  const updateTaskStatus = async (
    taskId: string,
    status: TaskStatus,
    expectedStatus?: TaskStatus
  ) => {
    await careopsApi.updateTaskStatus(taskId, {
      status,
      expected_status: expectedStatus,
    });
    await refreshAll();
  };

  const addStaffTask: CareOpsContextValue['addStaffTask'] = async (payload) => {
    await careopsApi.createTask(payload);
    await refreshAll();
  };

  const updateSettings = async (partial: Partial<WorkspaceSettings>) => {
    await careopsApi.updateSettings({
      require_approval_bookings: partial.requireApprovalBookings,
      require_approval_outbound_replies: partial.requireApprovalOutboundReplies,
      require_approval_billing_over_limit: partial.requireApprovalBillingOverLimit,
      billing_approval_threshold: partial.billingApprovalThreshold,
      require_approval_discharge_packets: partial.requireApprovalDischargePackets,
      audit_retention_days: partial.auditRetentionDays,
    });
    await refreshAll();
  };

  return (
    <CareOpsContext.Provider
      value={{
        isAuthenticated: Boolean(currentUser),
        authLoading,
        dataLoading,
        supabaseConfigured: isSupabaseConfigured,
        errorBanner,
        health,
        currentUser,
        agents,
        workflows,
        approvals,
        appointments,
        enquiries,
        documents,
        tasks,
        auditLogs,
        integrations,
        analytics,
        settings,
        clearError: () => setErrorBanner(null),
        hasPermission,
        signIn,
        signOut,
        refreshAll,
        toggleAgentStatus,
        runCommandWorkflow,
        loadWorkflowDetail,
        cancelWorkflowRun,
        resolveApproval,
        checkAvailability,
        confirmAppointment,
        createProvisionalAppointment,
        createEnquiry,
        sendEnquiryReply,
        escalateEnquiry,
        uploadDocument,
        verifyDocument,
        updateTaskStatus,
        addStaffTask,
        updateSettings,
      }}
    >
      {children}
    </CareOpsContext.Provider>
  );
};

export const useCareOps = () => {
  const ctx = useContext(CareOpsContext);
  if (!ctx) throw new Error('useCareOps must be used within CareOpsProvider');
  return ctx;
};
