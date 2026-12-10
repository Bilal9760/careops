import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  GitBranch,
  Send,
  Sparkles,
} from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface CommandCentrePageProps {
  onNavigate: (route: RoutePath) => void;
}

const PRESET_COMMANDS = [
  "Process this patient's appointment enquiry, extract their registration details, find an available appointment slot, prepare a confirmation and assign a follow-up task to reception.",
  'Schedule Cardiology echo follow-up and assign a reception intake verification task.',
  'Coordinate Radiology diagnostic slot check and prepare patient confirmation.',
];

export const CommandCentrePage: React.FC<CommandCentrePageProps> = ({ onNavigate }) => {
  const {
    agents,
    workflows,
    approvals,
    enquiries,
    documents,
    tasks,
    auditLogs,
    analytics,
    hasPermission,
    runCommandWorkflow,
  } = useCareOps();

  const [commandInput, setCommandInput] = useState('');
  const [selectedDocumentId, setSelectedDocumentId] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [lastSpawned, setLastSpawned] = useState<{
    workflowId: string;
    approvalId: string | null;
    text: string;
  } | null>(null);

  const pendingApprovals = approvals.filter((a) => a.status === 'Pending');
  const activeAgentsCount = agents.filter((a) => a.mvpImplemented && a.status !== 'Paused').length;
  const openStaffTasks =
    analytics?.openTasks ??
    tasks.filter((t) => t.status === 'Pending' || t.status === 'In Progress').length;
  const clinicalEscalations = enquiries.filter(
    (e) => e.isClinicalEscalation && e.status !== 'Sent'
  );
  const activeWorkflowsCount = workflows.filter(
    (w) => !['Completed', 'Cancelled', 'Failed'].includes(w.status)
  ).length;
  const completedWorkflowsCount =
    analytics?.completedWorkflows ?? workflows.filter((w) => w.status === 'Completed').length;

  const departments = [
    { name: 'Cardiology', lead: 'Dr. Priya Nair / C. Lin' },
    { name: 'Radiology', lead: 'Dr. Samuel Boateng' },
    { name: 'General Surgery', lead: 'Dr. Elena Rostova' },
    { name: 'Outpatient Billing', lead: 'Martin Alvarez' },
    { name: 'Ward B', lead: 'Ward Charge Desk' },
  ].map((d) => ({
    ...d,
    activeFlows: workflows.filter(
      (w) => w.department === d.name && !['Completed', 'Cancelled', 'Failed'].includes(w.status)
    ).length,
    pendingApprovals: pendingApprovals.filter((a) => a.department === d.name).length,
    openTasks: tasks.filter(
      (t) => t.team === d.name && (t.status === 'Pending' || t.status === 'In Progress')
    ).length,
  }));

  const handleSubmitCommand = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commandInput.trim() || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const result = await runCommandWorkflow({
        instruction: commandInput.trim(),
        documentId: selectedDocumentId || null,
      });
      setLastSpawned({ ...result, text: commandInput.trim() });
      setCommandInput('');
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Failed to initiate workflow.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/command-centre"
      title="Command Centre"
      subtitle="Live operational KPIs, natural-language workflow console, and Northstar Medical Centre departmental status."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => onNavigate('/approval-centre')}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          <ClipboardCheck className="w-4 h-4" />
          <span className="tabular-nums">Approval Queue ({pendingApprovals.length})</span>
        </button>
      }
    >
      {/* 4-Column Operational KPI Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] font-medium text-light-on-surface-variant">Active MVP Agents</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {activeAgentsCount} / {agents.filter((a) => a.mvpImplemented).length || 4}
          </p>
          <p className="mt-1 text-[12px] text-success">
            {agents.filter((a) => a.previewOnly).length} preview-only agents
          </p>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('/approval-centre')}
          className="text-left bg-light-surface border border-light-outline-variant hover:border-light-primary rounded-lg p-5 transition-colors cursor-pointer"
        >
          <p className="text-[12px] font-medium text-light-on-surface-variant">Waiting for Your Approval</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-primary tabular-nums">
            {pendingApprovals.length}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">Human-in-the-loop gates</p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('/workflow-studio')}
          className="text-left bg-light-surface border border-light-outline-variant hover:border-light-primary rounded-lg p-5 transition-colors cursor-pointer"
        >
          <p className="text-[12px] font-medium text-light-on-surface-variant">Active Workflows</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {activeWorkflowsCount}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">
            {completedWorkflowsCount} completed
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('/staff-tasks')}
          className="text-left bg-light-surface border border-light-outline-variant hover:border-light-primary rounded-lg p-5 transition-colors cursor-pointer"
        >
          <p className="text-[12px] font-medium text-light-on-surface-variant">Open Staff Tasks</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {openStaffTasks}
          </p>
          <p className="mt-1 text-[12px] text-warning tabular-nums">
            {clinicalEscalations.length} clinical escalation alert{clinicalEscalations.length === 1 ? '' : 's'}
          </p>
        </button>
      </section>

      {/* Natural-Language Workflow Console */}
      <section className="bg-light-surface border border-light-outline-variant rounded-lg p-6 mb-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="font-title text-[16px] font-semibold text-light-on-surface flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-light-primary" />
              Natural-Language Workflow Console
            </h2>
            <p className="text-[13px] text-light-on-surface-variant mt-0.5">
              Describe an operational coordination directive; CareOps orchestrates specialized agents and pauses for staff approval.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmitCommand} className="space-y-3">
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              value={commandInput}
              onChange={(e) => setCommandInput(e.target.value)}
              placeholder="Process this patient's appointment enquiry, extract their registration details..."
              className="flex-1 px-4 py-2.5 rounded-md border border-light-outline-variant bg-light-background text-[14px] text-light-on-surface placeholder:text-light-outline focus:outline-none focus:border-light-primary"
            />
            <select
              aria-label="Attach uploaded document"
              value={selectedDocumentId}
              onChange={(e) => setSelectedDocumentId(e.target.value)}
              className="px-3 py-2.5 rounded-md border border-light-outline-variant bg-light-background text-[13px] text-light-on-surface sm:w-56"
            >
              <option value="">No attached document</option>
              {documents.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.fileName} ({doc.status})
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={!commandInput.trim() || submitting || !hasPermission('workflows:run')}
              className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[14px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Send className="w-4 h-4" />
              {submitting ? 'Running Agents...' : 'Dispatch Workflow'}
            </button>
          </div>

          {!hasPermission('workflows:run') && (
            <p className="text-[12px] text-warning">
              Your current role does not have permission to initiate new workflows.
            </p>
          )}
          {submitError && <p className="text-[12px] text-light-error">{submitError}</p>}
        </form>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-[12px] text-light-on-surface-variant mr-1">Quick directives:</span>
          {PRESET_COMMANDS.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => setCommandInput(preset)}
              className="px-3 py-1 rounded-md bg-light-surface-container hover:bg-light-primary-container text-[12px] text-light-on-surface hover:text-light-on-primary-container border border-light-outline-variant transition-colors cursor-pointer text-left"
            >
              {preset}
            </button>
          ))}
        </div>

        {lastSpawned && (
          <div className="mt-4 p-4 rounded-md bg-light-primary-container/70 border border-light-primary/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="w-4 h-4 text-light-primary shrink-0 mt-0.5" />
              <div className="text-[13px]">
                <p className="font-semibold text-light-on-primary-container">
                  Workflow {lastSpawned.workflowId} waiting for your approval
                  {lastSpawned.approvalId ? ` (Proposal ${lastSpawned.approvalId})` : ''}
                </p>
                <p className="text-light-on-surface-variant mt-0.5">{lastSpawned.text}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => onNavigate('/workflow-studio')}
                className="px-3 py-1.5 rounded-md bg-light-surface border border-light-outline-variant text-[12px] font-medium text-light-on-surface hover:border-light-primary cursor-pointer"
              >
                Inspect Pipeline
              </button>
              <button
                type="button"
                onClick={() => onNavigate('/approval-centre')}
                className="px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary text-[12px] font-medium hover:bg-[#00494B] cursor-pointer"
              >
                Review Approval
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Two-Column Operations Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Departmental Status Table */}
        <section className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg overflow-hidden">
          <div className="px-5 py-4 border-b border-light-outline-variant flex items-center justify-between">
            <h2 className="font-title text-[15px] font-semibold text-light-on-surface">
              Departmental Operational Status
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('/reports-analytics')}
              className="text-[12px] font-medium text-light-primary hover:underline cursor-pointer"
            >
              View Analytics
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant bg-light-surface-container-low text-[12px] font-semibold text-light-on-surface-variant">
                  <th className="py-3 px-5">Department</th>
                  <th className="py-3 px-4">Coordinator</th>
                  <th className="py-3 px-4 text-right">Active Flows</th>
                  <th className="py-3 px-4 text-right">Approvals</th>
                  <th className="py-3 px-5 text-right">Open Tasks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant text-[13px]">
                {departments.map((dept) => (
                  <tr key={dept.name} className="hover:bg-light-surface-container-low/70 transition-colors">
                    <td className="py-3 px-5 font-semibold text-light-on-surface">{dept.name}</td>
                    <td className="py-3 px-4 text-light-on-surface-variant">{dept.lead}</td>
                    <td className="py-3 px-4 text-right font-mono tabular-nums text-light-on-surface">
                      {dept.activeFlows}
                    </td>
                    <td className="py-3 px-4 text-right font-mono tabular-nums">
                      <span className={dept.pendingApprovals > 0 ? 'text-warning font-semibold' : 'text-light-on-surface-variant'}>
                        {dept.pendingApprovals}
                      </span>
                    </td>
                    <td className="py-3 px-5 text-right font-mono tabular-nums text-light-on-surface-variant">
                      {dept.openTasks}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Human-in-the-Loop & Clinical Guardrail Feed */}
        <section className="lg:col-span-5 space-y-5">
          {clinicalEscalations.length > 0 && (
            <div className="bg-light-error-container/50 border border-light-error/30 rounded-lg p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 text-light-error shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-[14px] font-semibold text-light-on-error-container">
                      Clinical Escalation Guardrail Active
                    </h3>
                    <p className="mt-1 text-[13px] text-light-on-surface-variant">
                      {clinicalEscalations[0].patientName} requires clinician review. Automated reply blocked.
                    </p>
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('/patient-enquiries')}
                className="mt-3 inline-flex items-center gap-1.5 text-[12px] font-semibold text-light-error hover:underline cursor-pointer"
              >
                Open Patient Enquiries <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-title text-[15px] font-semibold text-light-on-surface">
                Waiting for Your Approval
              </h2>
              <button
                type="button"
                onClick={() => onNavigate('/approval-centre')}
                className="text-[12px] font-medium text-light-primary hover:underline cursor-pointer"
              >
                Review All
              </button>
            </div>

            {pendingApprovals.length === 0 ? (
              <p className="text-[13px] text-light-on-surface-variant py-4">
                All pending proposals have been reviewed.
              </p>
            ) : (
              <div className="divide-y divide-light-outline-variant">
                {pendingApprovals.slice(0, 3).map((item) => (
                  <div key={item.id} className="py-3 first:pt-0 last:pb-0 flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[13px] font-semibold text-light-on-surface truncate">
                        {item.title}
                      </p>
                      <p className="text-[12px] text-light-on-surface-variant mt-0.5">
                        {item.department} · {item.proposedByAgent}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onNavigate('/approval-centre')}
                      className="px-2.5 py-1 rounded-md border border-light-outline-variant hover:border-light-primary text-[12px] font-medium text-light-primary shrink-0 cursor-pointer"
                    >
                      Review
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-title text-[15px] font-semibold text-light-on-surface flex items-center gap-2">
                <GitBranch className="w-4 h-4 text-light-primary" />
                Recent Audit Trail
              </h2>
              <button
                type="button"
                onClick={() => onNavigate('/audit-logs')}
                className="text-[12px] font-medium text-light-primary hover:underline cursor-pointer"
              >
                Full Ledger
              </button>
            </div>
            {auditLogs.length === 0 ? (
              <p className="text-[13px] text-light-on-surface-variant">No audit events recorded yet.</p>
            ) : (
              <div className="space-y-2.5">
                {auditLogs.slice(0, 3).map((entry) => (
                  <div key={entry.id} className="text-[12px] flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <span className="font-semibold text-light-on-surface">{entry.action}</span>
                      <span className="text-light-on-surface-variant"> · {entry.actor}</span>
                    </div>
                    <span className="font-mono text-light-on-surface-variant tabular-nums shrink-0">
                      {entry.timestamp}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </WorkspaceLayout>
  );
};
