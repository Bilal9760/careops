import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AgentWorkspacePage } from '../pages/AgentWorkspacePage';
import { AppointmentsPage } from '../pages/AppointmentsPage';
import { AuditLogsPage } from '../pages/AuditLogsPage';
import { DocumentsPage } from '../pages/DocumentsPage';
import { IntegrationsPage } from '../pages/IntegrationsPage';
import { PatientEnquiriesPage } from '../pages/PatientEnquiriesPage';
import { ReportsAnalyticsPage } from '../pages/ReportsAnalyticsPage';
import { SettingsPage } from '../pages/SettingsPage';
import { StaffTasksPage } from '../pages/StaffTasksPage';

const mockUseCareOps = vi.fn();
vi.mock('../context/CareOpsContext', () => ({
  useCareOps: () => mockUseCareOps(),
}));

function makeFullMockContext() {
  return {
    isAuthenticated: true,
    authLoading: false,
    dataLoading: false,
    supabaseConfigured: true,
    errorBanner: null,
    clearError: vi.fn(),
    signOut: vi.fn(),
    hasPermission: (_permission: string) => true,
    currentUser: {
      id: 'staff-1',
      name: 'Dr. Hannah Mercer',
      role: 'admin',
      department: 'Executive Administration',
      initials: 'HM',
      email: 'h.mercer@northstarmed.org',
      organizationId: 'org-1',
      organizationName: 'Northstar Medical Centre',
      permissions: ['org:read', 'settings:update', 'documents:verify', 'tasks:update_status'],
    },
    health: {
      status: 'ok',
      database: 'connected',
      geminiConfigured: false,
      supabaseStorageConfigured: false,
    },
    agents: [
      { id: 'a1', code: 'patient_communication', name: 'Patient Communication Agent', role: 'Triage', departmentScope: 'Front Desk', status: 'Active', mvpImplemented: true, previewOnly: false, guardrailRule: 'Clinical guardrail', lastAction: 'Ready', lastUpdated: '10:00', capabilities: ['Triage'] },
      { id: 'a2', code: 'finance', name: 'Finance Agent', role: 'Billing', departmentScope: 'Billing', status: 'Paused', mvpImplemented: false, previewOnly: true, guardrailRule: 'Preview', lastAction: 'Preview only', lastUpdated: '—', capabilities: ['Billing preview'] },
    ],
    workflows: [{ id: 'wf-1', title: 'Test', instruction: 'Test', department: 'Cardiology', createdAt: '10:00', status: 'Completed', threadId: 't1', executionPlan: {}, errorMessage: null, completedAt: '10:05', steps: [] }],
    approvals: [],
    appointments: [
      { id: 'apt-1', patientId: 'p1', clinicianId: 'c1', department: 'Cardiology', startAt: '2026-12-12T10:00:00Z', endAt: '2026-12-12T10:30:00Z', date: 'Dec 12, 2026', timeSlot: '10:00 - 10:30', localTimezone: 'UTC', visitType: 'Echo', status: 'Provisional AI Match', provisionalExpiresAt: null, matchedByAgent: true, approvalId: null, notes: 'Provisional' },
    ],
    enquiries: [
      { id: 'enq-1', patientName: 'Clinical Case', mrn: 'SYN-1', channel: 'Patient Portal', subject: 'Chest tightness', message: 'My chest feels tight', receivedAt: '10:00', isClinicalEscalation: true, escalationReason: 'Deterministic clinical screen triggered', classification: 'clinical_question', confidence: 1.0, status: 'Escalated to Clinician', assignedTeam: 'Clinical Triage', aiDraftReply: null },
    ],
    documents: [
      { id: 'doc-1', fileName: 'referral.pdf', mimeType: 'application/pdf', fileSizeBytes: 1024, fileSha256: 'abc1234567890123', storagePath: 'org/doc-1', documentType: 'GP Referral', department: 'Cardiology', uploadedAt: '10:00', extractionStatus: 'extracted', status: 'Needs Review', extractedFields: { patient_name: { value: 'Marcus Chen', verified: false } }, reviewRequiredFields: ['insurance_id'], verifiedFields: {}, verifiedAt: null },
    ],
    tasks: [
      { id: 'task-1', workflowRunId: 'wf-1', title: 'Follow up reception', team: 'Reception', assigneeId: 'staff-1', assignee: 'David Okafor', priority: 'Standard', dueTime: 'Unscheduled', sourceAgent: 'Staff Workflow Agent', status: 'Pending', completed: false, notes: '' },
    ],
    auditLogs: [
      { id: 'aud-1', timestamp: '10:05', actor: 'Dr. Hannah Mercer', actorType: 'staff_member', action: 'Workflow Completed', target: 'workflow_run:wf-1', department: 'Cardiology', policyCheck: 'Passed', details: 'Done', workflowRunId: 'wf-1' },
    ],
    integrations: [
      { id: 'int-1', name: 'Hospital EHR Bridge', vendor: 'Demo EHR', protocol: 'FHIR Mock', category: 'EHR', status: 'Simulated (Demo)', isSimulated: true, lastSync: 'Never (Simulated)', recordsSyncedToday: 0, endpointSummary: 'Simulated demo connector' },
    ],
    analytics: {
      totalWorkflows: 1,
      completedWorkflows: 1,
      waitingForApprovalWorkflows: 0,
      failedWorkflows: 0,
      pendingApprovals: 0,
      confirmedAppointments: 0,
      provisionalAppointments: 1,
      openTasks: 1,
      escalatedEnquiries: 1,
      documentsNeedingReview: 1,
    },
    settings: {
      hospitalName: 'Northstar Medical Centre',
      campusCode: 'NMC-MAIN',
      requireApprovalBookings: true,
      requireApprovalOutboundReplies: true,
      requireApprovalBillingOverLimit: true,
      billingApprovalThreshold: 500,
      requireApprovalDischargePackets: true,
      auditRetentionDays: 365,
    },
    toggleAgentStatus: vi.fn(),
    runCommandWorkflow: vi.fn(),
    checkAvailability: vi.fn().mockResolvedValue([
      { clinicianId: 'c1', clinicianName: 'Dr. Priya Nair', department: 'Cardiology', startAtUtc: '2026-12-12T11:00:00Z', endAtUtc: '2026-12-12T11:30:00Z', localTimezone: 'UTC', localDate: '2026-12-12', localTimeRange: '11:00 - 11:30' },
    ]),
    confirmAppointment: vi.fn(),
    createEnquiry: vi.fn(),
    sendEnquiryReply: vi.fn(),
    escalateEnquiry: vi.fn(),
    uploadDocument: vi.fn(),
    verifyDocument: vi.fn(),
    updateTaskStatus: vi.fn(),
    addStaffTask: vi.fn(),
    updateSettings: vi.fn(),
  };
}

describe('Hospital modules and governance pages', () => {
  it('separates unverified extracted fields from verified fields in DocumentsPage', async () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);
    render(<DocumentsPage onNavigate={vi.fn()} />);

    expect(screen.getByText(/Fields Requiring Staff Review/i)).toBeInTheDocument();
    expect(screen.getByText(/Unverified Extracted Proposals/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Verify Fields/i }));

    await waitFor(() => {
      expect(ctx.verifyDocument).toHaveBeenCalledWith(
        'doc-1',
        expect.objectContaining({ patient_name: 'Marcus Chen' }),
        'Verified by hospital staff.'
      );
    });
  });

  it('checks deterministic availability in AppointmentsPage', async () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);
    render(<AppointmentsPage onNavigate={vi.fn()} />);

    fireEvent.click(screen.getByRole('button', { name: /Find Open Slots/i }));
    await waitFor(() => {
      expect(screen.getByText('Dr. Priya Nair')).toBeInTheDocument();
      expect(screen.getByText(/11:00 - 11:30/i)).toBeInTheDocument();
    });
  });

  it('blocks autonomous replies on clinical escalations in PatientEnquiriesPage', () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);
    render(<PatientEnquiriesPage onNavigate={vi.fn()} />);

    expect(screen.getByText(/Clinical Escalation Guardrail Enforced/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Send Reply/i })).not.toBeInTheDocument();
  });

  it('hides enquiry creation for roles without the create permission', () => {
    const ctx = makeFullMockContext();
    ctx.hasPermission = (permission: string) => permission !== 'enquiries:create';
    mockUseCareOps.mockReturnValue(ctx);
    render(<PatientEnquiriesPage onNavigate={vi.fn()} />);

    expect(screen.queryByRole('button', { name: /Log Enquiry/i })).not.toBeInTheDocument();
  });

  it('uses explicit status transition dropdown in StaffTasksPage', async () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);
    render(<StaffTasksPage onNavigate={vi.fn()} />);

    const select = screen.getByLabelText(/Status for Follow up reception/i);
    fireEvent.change(select, { target: { value: 'In Progress' } });

    await waitFor(() => {
      expect(ctx.updateTaskStatus).toHaveBeenCalledWith('task-1', 'In Progress', 'Pending');
    });
  });

  it('distinguishes MVP implemented vs Preview Only agents in AgentWorkspacePage', () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);
    render(<AgentWorkspacePage onNavigate={vi.fn()} />);

    expect(screen.getAllByText('MVP Implemented').length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Preview Only/i).length).toBeGreaterThan(0);
  });

  it('renders backend-derived analytics, audit logs, unconfigured integrations, and settings', async () => {
    const ctx = makeFullMockContext();
    mockUseCareOps.mockReturnValue(ctx);

    const { unmount } = render(<AuditLogsPage onNavigate={vi.fn()} />);
    expect(screen.getByText('Workflow Completed')).toBeInTheDocument();
    unmount();

    const r2 = render(<ReportsAnalyticsPage onNavigate={vi.fn()} />);
    expect(screen.getByText(/1 \/ 1/)).toBeInTheDocument();
    expect(screen.getByText(/100% completion rate/i)).toBeInTheDocument();
    r2.unmount();

    const r3 = render(<IntegrationsPage onNavigate={vi.fn()} />);
    expect(screen.getByText('Simulated (Demo)')).toBeInTheDocument();
    expect(screen.getAllByText(/Not configured in backend\/\.env/i)).toHaveLength(2);
    r3.unmount();

    render(<SettingsPage onNavigate={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: /Save Governance Settings/i }));
    await waitFor(() => {
      expect(ctx.updateSettings).toHaveBeenCalled();
    });
  });
});
