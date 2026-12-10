import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApprovalCentrePage } from '../pages/ApprovalCentrePage';
import { CommandCentrePage } from '../pages/CommandCentrePage';
import { WorkflowStudioPage } from '../pages/WorkflowStudioPage';

const mockUseCareOps = vi.fn();
vi.mock('../context/CareOpsContext', () => ({
  useCareOps: () => mockUseCareOps(),
}));

function makeBaseContext(overrides: Record<string, unknown> = {}) {
  return {
    isAuthenticated: true,
    authLoading: false,
    dataLoading: false,
    supabaseConfigured: true,
    errorBanner: null,
    clearError: vi.fn(),
    signOut: vi.fn(),
    hasPermission: () => true,
    currentUser: {
      id: 'staff-1',
      name: 'Dr. Hannah Mercer',
      role: 'admin',
      department: 'Executive Administration',
      initials: 'HM',
      email: 'h.mercer@northstarmed.org',
      organizationId: 'org-1',
      organizationName: 'Northstar Medical Centre',
      permissions: ['workflows:run', 'approvals:decide', 'workflows:cancel'],
    },
    agents: [
      { id: 'a1', code: 'patient_communication', name: 'Patient Communication Agent', role: 'Triage', departmentScope: 'Front Desk', status: 'Active', mvpImplemented: true, previewOnly: false, guardrailRule: 'Escalate clinical', lastAction: 'Screened enquiry', lastUpdated: 'Just now', capabilities: [] },
      { id: 'a2', code: 'finance', name: 'Finance Agent', role: 'Billing', departmentScope: 'Billing', status: 'Paused', mvpImplemented: false, previewOnly: true, guardrailRule: 'Preview', lastAction: 'Preview', lastUpdated: '—', capabilities: [] },
    ],
    workflows: [
      {
        id: 'wf-run-1111',
        title: 'Signature appointment workflow',
        instruction: 'Process appointment enquiry',
        department: 'Cardiology',
        createdAt: '10:00',
        status: 'Waiting for Approval',
        threadId: 'careops-wf-1',
        executionPlan: {},
        errorMessage: null,
        completedAt: null,
        steps: [
          {
            id: 's1',
            stepKey: 'communication',
            stepOrder: 1,
            title: 'Screen Patient Enquiry',
            agentCode: 'patient_communication',
            agentName: 'Patient Communication Agent',
            status: 'Completed',
            summary: 'Classified administrative enquiry.',
            outputPayload: { classification: 'appointment_scheduling' },
            requiresApproval: false,
            timestamp: '10:00',
          },
          {
            id: 's2',
            stepKey: 'approval_gate',
            stepOrder: 5,
            title: 'Human Approval Gate',
            agentCode: 'staff_workflow',
            agentName: 'Approval Governance Gate',
            status: 'Waiting for Approval',
            summary: 'Waiting for authorized staff decision.',
            outputPayload: { approval_id: 'apr-1' },
            requiresApproval: true,
            timestamp: '10:01',
          },
        ],
      },
    ],
    approvals: [
      {
        id: 'apr-1111-2222',
        workflowRunId: 'wf-run-1111',
        title: 'Confirm Cardiology appointment & assign reception follow-up',
        category: 'Appointment',
        department: 'Cardiology',
        proposedByAgent: 'CareOps Orchestrator',
        actionType: 'confirm_appointment',
        actionHash: 'a'.repeat(64),
        summary: 'Confirm Thu 10:00 provisional slot and assign task to Reception.',
        rationale: 'Human sign-off required before booking confirmation.',
        draftPayload: { slot_start_utc: '2026-12-12T10:00:00Z' },
        status: 'Pending',
        createdAt: '10:01',
        linkedRecordType: 'appointment',
        linkedRecordId: 'apt-1',
      },
    ],
    appointments: [],
    enquiries: [],
    documents: [{ id: 'doc-1', fileName: 'referral.pdf', status: 'Extracted' }],
    tasks: [{ id: 't1', status: 'Pending', team: 'Reception', title: 'Verify referral' }],
    auditLogs: [],
    analytics: {
      totalWorkflows: 1,
      completedWorkflows: 0,
      waitingForApprovalWorkflows: 1,
      failedWorkflows: 0,
      pendingApprovals: 1,
      confirmedAppointments: 2,
      provisionalAppointments: 1,
      openTasks: 1,
      escalatedEnquiries: 0,
      documentsNeedingReview: 0,
    },
    runCommandWorkflow: vi.fn().mockResolvedValue({ workflowId: 'wf-new-1', approvalId: 'apr-new-1' }),
    loadWorkflowDetail: vi.fn(),
    cancelWorkflowRun: vi.fn(),
    resolveApproval: vi.fn().mockResolvedValue({ workflowStatus: 'Completed' }),
    ...overrides,
  };
}

describe('CommandCentre, WorkflowStudio, and ApprovalCentre', () => {
  it('renders backend summary metrics and dispatches signature workflow from Command Centre', async () => {
    const ctx = makeBaseContext();
    mockUseCareOps.mockReturnValue(ctx);

    render(<CommandCentrePage onNavigate={vi.fn()} />);
    expect(screen.getByText(/1 \/ 1/)).toBeInTheDocument();
    expect(screen.getByText(/1 preview-only agents/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Process this patient's appointment enquiry/i));
    fireEvent.click(screen.getByRole('button', { name: /Dispatch Workflow/i }));

    await waitFor(() => {
      expect(ctx.runCommandWorkflow).toHaveBeenCalledWith({
        instruction: expect.stringContaining("Process this patient's appointment enquiry"),
        documentId: null,
      });
      expect(screen.getByText(/Workflow wf-new-1 waiting for your approval/i)).toBeInTheDocument();
    });
  });

  it('displays workflow execution status and steps in Workflow Studio', () => {
    const ctx = makeBaseContext();
    mockUseCareOps.mockReturnValue(ctx);

    render(<WorkflowStudioPage onNavigate={vi.fn()} />);
    expect(screen.getAllByText(/Waiting for your approval/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/01\. Screen Patient Enquiry/i)).toBeInTheDocument();
    expect(screen.getByText(/02\. Human Approval Gate/i)).toBeInTheDocument();
  });

  it('approves and rejects proposals in Approval Centre with exact action hash', async () => {
    const ctx = makeBaseContext();
    mockUseCareOps.mockReturnValue(ctx);

    render(<ApprovalCentrePage onNavigate={vi.fn()} />);
    fireEvent.change(screen.getByLabelText(/Reviewer Notes/i), {
      target: { value: 'Verified slot.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Approve & Execute/i }));

    await waitFor(() => {
      expect(ctx.resolveApproval).toHaveBeenCalledWith(
        'apr-1111-2222',
        'Approved',
        'a'.repeat(64),
        'Verified slot.'
      );
      expect(screen.getByText(/Workflow status: Completed/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Reject$/i }));
    await waitFor(() => {
      expect(ctx.resolveApproval).toHaveBeenCalledWith(
        'apr-1111-2222',
        'Rejected',
        'a'.repeat(64),
        undefined
      );
    });
  });
});
