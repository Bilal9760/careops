import React, { createContext, useContext, useEffect, useState } from 'react';
import {
  INITIAL_AGENTS,
  INITIAL_APPROVALS,
  INITIAL_APPOINTMENTS,
  INITIAL_AUDIT_LOGS,
  INITIAL_DOCUMENTS,
  INITIAL_ENQUIRIES,
  INITIAL_INTEGRATIONS,
  INITIAL_SETTINGS,
  INITIAL_TASKS,
  INITIAL_WORKFLOWS,
  STAFF_PROFILES,
} from '../data/initialData';
import {
  ApprovalItem,
  AppointmentRecord,
  AuditLogEntry,
  CareAgent,
  ExtractedDocument,
  IntegrationConnector,
  PatientEnquiry,
  StaffProfile,
  StaffTask,
  WorkflowPipeline,
  WorkspaceSettings,
} from '../types/careops';

interface CareOpsState {
  currentUser: StaffProfile;
  agents: CareAgent[];
  workflows: WorkflowPipeline[];
  approvals: ApprovalItem[];
  appointments: AppointmentRecord[];
  enquiries: PatientEnquiry[];
  documents: ExtractedDocument[];
  tasks: StaffTask[];
  auditLogs: AuditLogEntry[];
  integrations: IntegrationConnector[];
  settings: WorkspaceSettings;
}

interface CareOpsContextValue extends CareOpsState {
  signInAsStaff: (staffId: string) => void;
  toggleAgentStatus: (agentId: string) => void;
  runCommandWorkflow: (commandText: string) => { workflowId: string; approvalId: string };
  advanceWorkflowStep: (workflowId: string, stepId: string) => void;
  resolveApproval: (approvalId: string, decision: 'Approved' | 'Revision Requested' | 'Rejected', notes?: string) => void;
  confirmAppointment: (appointmentId: string) => void;
  addAppointment: (appt: Omit<AppointmentRecord, 'id'>) => void;
  sendEnquiryReply: (enquiryId: string, finalReply: string) => void;
  escalateEnquiry: (enquiryId: string, reason: string) => void;
  verifyDocument: (docId: string) => void;
  simulateDocumentUpload: (fileName: string, docType: ExtractedDocument['documentType'], patientName: string, department: string) => void;
  toggleTaskComplete: (taskId: string) => void;
  addStaffTask: (task: Omit<StaffTask, 'id' | 'completed'>) => void;
  toggleIntegration: (integrationId: string) => void;
  testIntegration: (integrationId: string) => void;
  updateSettings: (partial: Partial<WorkspaceSettings>) => void;
  resetDemoData: () => void;
}

const STORAGE_KEY = 'careops_ai_workspace_v1';

const getInitialState = (): CareOpsState => {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as CareOpsState;
      if (parsed && Array.isArray(parsed.agents) && Array.isArray(parsed.approvals)) {
        return parsed;
      }
    }
  } catch {
    // Fallback to clean initial state
  }
  return {
    currentUser: STAFF_PROFILES[0],
    agents: INITIAL_AGENTS,
    workflows: INITIAL_WORKFLOWS,
    approvals: INITIAL_APPROVALS,
    appointments: INITIAL_APPOINTMENTS,
    enquiries: INITIAL_ENQUIRIES,
    documents: INITIAL_DOCUMENTS,
    tasks: INITIAL_TASKS,
    auditLogs: INITIAL_AUDIT_LOGS,
    integrations: INITIAL_INTEGRATIONS,
    settings: INITIAL_SETTINGS,
  };
};

const formatNowTime = () => {
  const d = new Date();
  return d.toTimeString().slice(0, 8);
};

const formatShortTime = () => {
  const d = new Date();
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

const CareOpsContext = createContext<CareOpsContextValue | null>(null);

export const CareOpsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState<CareOpsState>(getInitialState);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // Ignore storage quota errors
    }
  }, [state]);

  const makeAuditEntry = (
    actor: string,
    actorType: AuditLogEntry['actorType'],
    action: string,
    target: string,
    department: string,
    policyCheck: AuditLogEntry['policyCheck'],
    details: string
  ): AuditLogEntry => ({
    id: `AUD-${Math.floor(1000 + Math.random() * 8999)}`,
    timestamp: formatNowTime(),
    actor,
    actorType,
    action,
    target,
    department,
    policyCheck,
    details,
  });

  const signInAsStaff = (staffId: string) => {
    const found = STAFF_PROFILES.find((s) => s.id === staffId);
    if (!found) return;
    setState((prev) => ({
      ...prev,
      currentUser: found,
      auditLogs: [
        makeAuditEntry(
          found.name,
          'Staff Member',
          'Staff Session Authenticated',
          `${found.role}`,
          found.department,
          'Passed',
          `Signed into Northstar CareOps Workspace as ${found.email}.`
        ),
        ...prev.auditLogs,
      ],
    }));
  };

  const toggleAgentStatus = (agentId: string) => {
    setState((prev) => {
      const target = prev.agents.find((a) => a.id === agentId);
      if (!target) return prev;
      const nextStatus = target.status === 'Paused' ? 'Active' : 'Paused';
      return {
        ...prev,
        agents: prev.agents.map((a) =>
          a.id === agentId ? { ...a, status: nextStatus, lastUpdated: 'Just now' } : a
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            `Agent ${nextStatus === 'Active' ? 'Resumed' : 'Paused'}`,
            target.name,
            target.departmentScope,
            'Passed',
            `${target.name} status changed from ${target.status} to ${nextStatus}.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const runCommandWorkflow = (commandText: string) => {
    const clean = commandText.trim();
    const lower = clean.toLowerCase();
    const dept = lower.includes('billing') || lower.includes('invoice')
      ? 'Outpatient Billing'
      : lower.includes('discharge') || lower.includes('ward') || lower.includes('room')
        ? 'Ward B'
        : lower.includes('radiology') || lower.includes('mri') || lower.includes('ultrasound')
          ? 'Radiology'
          : 'Cardiology';

    const wfId = `WF-${Math.floor(2100 + Math.random() * 800)}`;
    const aprId = `APR-${Math.floor(910 + Math.random() * 80)}`;
    const nowShort = formatShortTime();

    const newWorkflow: WorkflowPipeline = {
      id: wfId,
      title: clean.length > 58 ? `${clean.slice(0, 58)}...` : clean,
      department: dept,
      patientRef: 'Console-Initiated Case',
      initiatedBy: state.currentUser.name,
      createdAt: nowShort,
      status: 'Awaiting Approval',
      steps: [
        {
          id: `${wfId}-1`,
          title: 'Parse Operational Directive & Context',
          agentId: 'agent-doc',
          agentName: 'Documentation Agent',
          status: 'Completed',
          summary: `Indexed hospital records and policy rules for ${dept}.`,
          outputPayload: `Command scoped to ${dept} · Compliance checks passed`,
          timestamp: nowShort,
        },
        {
          id: `${wfId}-2`,
          title: dept === 'Outpatient Billing' ? 'Prepare Claim Reconciliation' : dept === 'Ward B' ? 'Coordinate Bed & Transport Hold' : 'Match Slot & Operational Plan',
          agentId: dept === 'Outpatient Billing' ? 'agent-fin' : dept === 'Ward B' ? 'agent-disch' : 'agent-appt',
          agentName: dept === 'Outpatient Billing' ? 'Finance Agent' : dept === 'Ward B' ? 'Discharge Agent' : 'Appointment Agent',
          status: 'Completed',
          summary: `Generated structured action proposal for "${clean}".`,
          outputPayload: `Draft queued for human authorization (${aprId})`,
          timestamp: nowShort,
        },
        {
          id: `${wfId}-3`,
          title: 'Staff Approval Gate',
          agentId: 'agent-support',
          agentName: 'Support & Governance Agent',
          status: 'Awaiting Approval',
          summary: 'Awaiting authorized staff sign-off in Approval Centre before execution.',
          outputPayload: `Ticket ${aprId} created`,
          requiresApproval: true,
          timestamp: nowShort,
        },
      ],
    };

    const newApproval: ApprovalItem = {
      id: aprId,
      title: `Execute: ${clean.length > 52 ? `${clean.slice(0, 52)}...` : clean}`,
      category: dept === 'Outpatient Billing' ? 'Billing' : dept === 'Ward B' ? 'Discharge' : 'Appointment',
      department: dept,
      proposedByAgent: dept === 'Outpatient Billing' ? 'Finance Agent' : dept === 'Ward B' ? 'Discharge Agent' : 'Appointment Agent',
      patientName: 'Console Case Queue',
      mrn: 'NMC-OPS',
      summary: `Triggered via Command Centre directive: "${clean}"`,
      rationale: 'Multi-agent handoff completed initial validation; human sign-off required before external commit.',
      draftPayload: {
        WorkflowID: wfId,
        Department: dept,
        InitiatedBy: state.currentUser.name,
        Directive: clean,
      },
      status: 'Pending',
      createdAt: nowShort,
      linkedWorkflowId: wfId,
    };

    setState((prev) => ({
      ...prev,
      workflows: [newWorkflow, ...prev.workflows],
      approvals: [newApproval, ...prev.approvals],
      agents: prev.agents.map((a) =>
        a.id === 'agent-doc' || a.id === 'agent-support'
          ? { ...a, tasksCompletedToday: a.tasksCompletedToday + 1, lastUpdated: 'Just now' }
          : a
      ),
      auditLogs: [
        makeAuditEntry(
          prev.currentUser.name,
          'Staff Member',
          'Command Console Workflow Initiated',
          `${wfId} · ${dept}`,
          dept,
          'Human Approval Required',
          `Directive "${clean}" spawned ${wfId} and approval gate ${aprId}.`
        ),
        ...prev.auditLogs,
      ],
    }));

    return { workflowId: wfId, approvalId: aprId };
  };

  const advanceWorkflowStep = (workflowId: string, stepId: string) => {
    setState((prev) => {
      const updatedWorkflows = prev.workflows.map((wf) => {
        if (wf.id !== workflowId) return wf;
        let markNextInProgress = false;
        const nextSteps = wf.steps.map((step) => {
          if (step.id === stepId) {
            markNextInProgress = true;
            return { ...step, status: 'Completed' as const, timestamp: formatShortTime() };
          }
          if (markNextInProgress && step.status === 'Queued') {
            markNextInProgress = false;
            return { ...step, status: 'In Progress' as const, timestamp: formatShortTime() };
          }
          return step;
        });
        const allDone = nextSteps.every((s) => s.status === 'Completed');
        return {
          ...wf,
          status: allDone ? ('Completed' as const) : wf.status,
          steps: nextSteps,
        };
      });

      return {
        ...prev,
        workflows: updatedWorkflows,
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            'Workflow Step Completed',
            workflowId,
            prev.workflows.find((w) => w.id === workflowId)?.department || 'Operations',
            'Passed',
            `Manually advanced step ${stepId} inside Workflow Studio.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const resolveApproval = (
    approvalId: string,
    decision: 'Approved' | 'Revision Requested' | 'Rejected',
    notes?: string
  ) => {
    setState((prev) => {
      const target = prev.approvals.find((a) => a.id === approvalId);
      if (!target) return prev;
      const nowShort = formatShortTime();

      const nextApprovals = prev.approvals.map((a) =>
        a.id === approvalId
          ? {
              ...a,
              status: decision,
              reviewedBy: prev.currentUser.name,
              reviewedAt: nowShort,
              reviewNotes: notes || (decision === 'Approved' ? 'Authorized for execution.' : 'Returned for review.'),
            }
          : a
      );

      let nextAppointments = prev.appointments;
      if (decision === 'Approved' && target.linkedRecordId?.startsWith('APT-')) {
        nextAppointments = prev.appointments.map((apt) =>
          apt.id === target.linkedRecordId
            ? { ...apt, status: 'Confirmed', notes: `Confirmed via ${approvalId} by ${prev.currentUser.name}.` }
            : apt
        );
      }

      let nextEnquiries = prev.enquiries;
      if (decision === 'Approved' && target.linkedRecordId?.startsWith('ENQ-')) {
        nextEnquiries = prev.enquiries.map((enq) =>
          enq.id === target.linkedRecordId ? { ...enq, status: 'Sent' } : enq
        );
      }

      let nextWorkflows = prev.workflows;
      if (target.linkedWorkflowId) {
        nextWorkflows = prev.workflows.map((wf) => {
          if (wf.id !== target.linkedWorkflowId) return wf;
          const nextSteps = wf.steps.map((s) => {
            if (s.requiresApproval && s.status !== 'Completed') {
              return {
                ...s,
                status: decision === 'Approved' ? ('Completed' as const) : ('Awaiting Approval' as const),
                timestamp: nowShort,
              };
            }
            if (decision === 'Approved' && s.status === 'Queued') {
              return { ...s, status: 'Completed' as const, timestamp: nowShort };
            }
            return s;
          });
          const allDone = nextSteps.every((s) => s.status === 'Completed');
          return {
            ...wf,
            status: decision === 'Approved' && allDone ? ('Completed' as const) : wf.status,
            steps: nextSteps,
          };
        });
      }

      return {
        ...prev,
        approvals: nextApprovals,
        appointments: nextAppointments,
        enquiries: nextEnquiries,
        workflows: nextWorkflows,
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            `Approval ${decision}`,
            `${approvalId} · ${target.patientName}`,
            target.department,
            'Passed',
            `${decision} proposal "${target.title}". ${notes ? `Notes: ${notes}` : ''}`.trim()
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const confirmAppointment = (appointmentId: string) => {
    setState((prev) => {
      const apt = prev.appointments.find((a) => a.id === appointmentId);
      if (!apt) return prev;
      return {
        ...prev,
        appointments: prev.appointments.map((a) =>
          a.id === appointmentId
            ? { ...a, status: 'Confirmed', notes: `Confirmed by ${prev.currentUser.name} at ${formatShortTime()}.` }
            : a
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            'Appointment Confirmed',
            `${apt.id} · ${apt.patientName}`,
            apt.department,
            'Passed',
            `Confirmed ${apt.visitType} with ${apt.clinician} on ${apt.date} (${apt.timeSlot}).`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const addAppointment = (appt: Omit<AppointmentRecord, 'id'>) => {
    const id = `APT-${Math.floor(510 + Math.random() * 400)}`;
    setState((prev) => ({
      ...prev,
      appointments: [{ ...appt, id }, ...prev.appointments],
      auditLogs: [
        makeAuditEntry(
          prev.currentUser.name,
          'Staff Member',
          'Appointment Created',
          `${id} · ${appt.patientName}`,
          appt.department,
          'Passed',
          `Scheduled ${appt.visitType} with ${appt.clinician} on ${appt.date} (${appt.timeSlot}).`
        ),
        ...prev.auditLogs,
      ],
    }));
  };

  const sendEnquiryReply = (enquiryId: string, finalReply: string) => {
    setState((prev) => {
      const enq = prev.enquiries.find((e) => e.id === enquiryId);
      if (!enq) return prev;
      return {
        ...prev,
        enquiries: prev.enquiries.map((e) =>
          e.id === enquiryId ? { ...e, aiDraftReply: finalReply, status: 'Sent' } : e
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            'Patient Enquiry Reply Sent',
            `${enq.id} · ${enq.patientName}`,
            enq.assignedTeam,
            'Passed',
            `Authorized and dispatched administrative reply via ${enq.channel}.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const escalateEnquiry = (enquiryId: string, reason: string) => {
    setState((prev) => {
      const enq = prev.enquiries.find((e) => e.id === enquiryId);
      if (!enq) return prev;
      return {
        ...prev,
        enquiries: prev.enquiries.map((e) =>
          e.id === enquiryId
            ? {
                ...e,
                isClinicalEscalation: true,
                escalationReason: reason,
                status: 'Escalated to Clinician',
              }
            : e
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            'Enquiry Escalated to Clinician',
            `${enq.id} · ${enq.patientName}`,
            enq.assignedTeam,
            'Escalated',
            reason
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const verifyDocument = (docId: string) => {
    setState((prev) => {
      const doc = prev.documents.find((d) => d.id === docId);
      if (!doc) return prev;
      return {
        ...prev,
        documents: prev.documents.map((d) =>
          d.id === docId ? { ...d, status: 'Verified', confidencePercent: Math.max(d.confidencePercent, 98) } : d
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            'Document Extraction Verified',
            `${doc.id} · ${doc.patientName}`,
            doc.department,
            'Passed',
            `Verified extracted structured fields for ${doc.fileName} and synced to EHR.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const simulateDocumentUpload = (
    fileName: string,
    docType: ExtractedDocument['documentType'],
    patientName: string,
    department: string
  ) => {
    const id = `DOC-${Math.floor(720 + Math.random() * 200)}`;
    const mrn = `MRN-${Math.floor(40000 + Math.random() * 50000)}`;
    const newDoc: ExtractedDocument = {
      id,
      fileName: fileName.endsWith('.pdf') ? fileName : `${fileName.replace(/\s+/g, '_')}.pdf`,
      documentType: docType,
      patientName,
      mrn,
      department,
      uploadedAt: formatShortTime(),
      confidencePercent: 95,
      status: 'Extracted',
      extractedFields: [
        { label: 'Patient Name', value: patientName },
        { label: 'Assigned Department', value: department },
        { label: 'Document Classification', value: docType },
        { label: 'Intake Checksum', value: 'FHIR-R4 Validated' },
      ],
    };

    setState((prev) => ({
      ...prev,
      documents: [newDoc, ...prev.documents],
      agents: prev.agents.map((a) =>
        a.id === 'agent-doc' ? { ...a, tasksCompletedToday: a.tasksCompletedToday + 1, lastUpdated: 'Just now' } : a
      ),
      auditLogs: [
        makeAuditEntry(
          'Documentation Agent',
          'AI Agent',
          'Document Fields Extracted',
          `${id} · ${patientName}`,
          department,
          'Passed',
          `Extracted 4 structured fields from ${newDoc.fileName} at 95% confidence.`
        ),
        ...prev.auditLogs,
      ],
    }));
  };

  const toggleTaskComplete = (taskId: string) => {
    setState((prev) => {
      const task = prev.tasks.find((t) => t.id === taskId);
      if (!task) return prev;
      const nextDone = !task.completed;
      return {
        ...prev,
        tasks: prev.tasks.map((t) => (t.id === taskId ? { ...t, completed: nextDone } : t)),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            nextDone ? 'Staff Task Completed' : 'Staff Task Reopened',
            `${task.id} · ${task.team}`,
            task.team,
            'Passed',
            task.title
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const addStaffTask = (task: Omit<StaffTask, 'id' | 'completed'>) => {
    const id = `TSK-${Math.floor(110 + Math.random() * 800)}`;
    setState((prev) => ({
      ...prev,
      tasks: [{ ...task, id, completed: false }, ...prev.tasks],
      auditLogs: [
        makeAuditEntry(
          prev.currentUser.name,
          'Staff Member',
          'Staff Task Assigned',
          `${id} · ${task.team}`,
          task.team,
          'Passed',
          `Assigned "${task.title}" to ${task.assignee}.`
        ),
        ...prev.auditLogs,
      ],
    }));
  };

  const toggleIntegration = (integrationId: string) => {
    setState((prev) => {
      const item = prev.integrations.find((i) => i.id === integrationId);
      if (!item) return prev;
      const nextStatus = item.status === 'Connected' ? 'Sync Paused' : 'Connected';
      return {
        ...prev,
        integrations: prev.integrations.map((i) =>
          i.id === integrationId ? { ...i, status: nextStatus, lastSync: 'Just now' } : i
        ),
        auditLogs: [
          makeAuditEntry(
            prev.currentUser.name,
            'Staff Member',
            `Integration ${nextStatus}`,
            item.name,
            'IT & Integrations',
            'Passed',
            `${item.protocol} bridge changed to ${nextStatus}.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const testIntegration = (integrationId: string) => {
    setState((prev) => {
      const item = prev.integrations.find((i) => i.id === integrationId);
      if (!item) return prev;
      return {
        ...prev,
        integrations: prev.integrations.map((i) =>
          i.id === integrationId
            ? { ...i, lastSync: 'Verified just now', recordsSyncedToday: i.recordsSyncedToday + 4 }
            : i
        ),
        auditLogs: [
          makeAuditEntry(
            'Support & Governance Agent',
            'AI Agent',
            'Connector Handshake Verified',
            item.name,
            'IT & Integrations',
            'Passed',
            `Endpoint ${item.endpointSummary} responded 200 OK over ${item.protocol}.`
          ),
          ...prev.auditLogs,
        ],
      };
    });
  };

  const updateSettings = (partial: Partial<WorkspaceSettings>) => {
    setState((prev) => ({
      ...prev,
      settings: { ...prev.settings, ...partial },
      auditLogs: [
        makeAuditEntry(
          prev.currentUser.name,
          'Staff Member',
          'Governance Policy Updated',
          'Workspace Settings',
          'Administration',
          'Passed',
          `Updated CareOps operational governance settings.`
        ),
        ...prev.auditLogs,
      ],
    }));
  };

  const resetDemoData = () => {
    localStorage.removeItem(STORAGE_KEY);
    setState({
      currentUser: STAFF_PROFILES[0],
      agents: INITIAL_AGENTS,
      workflows: INITIAL_WORKFLOWS,
      approvals: INITIAL_APPROVALS,
      appointments: INITIAL_APPOINTMENTS,
      enquiries: INITIAL_ENQUIRIES,
      documents: INITIAL_DOCUMENTS,
      tasks: INITIAL_TASKS,
      auditLogs: INITIAL_AUDIT_LOGS,
      integrations: INITIAL_INTEGRATIONS,
      settings: INITIAL_SETTINGS,
    });
  };

  return (
    <CareOpsContext.Provider
      value={{
        ...state,
        signInAsStaff,
        toggleAgentStatus,
        runCommandWorkflow,
        advanceWorkflowStep,
        resolveApproval,
        confirmAppointment,
        addAppointment,
        sendEnquiryReply,
        escalateEnquiry,
        verifyDocument,
        simulateDocumentUpload,
        toggleTaskComplete,
        addStaffTask,
        toggleIntegration,
        testIntegration,
        updateSettings,
        resetDemoData,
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
