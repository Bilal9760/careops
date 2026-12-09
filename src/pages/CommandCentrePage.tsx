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
  'Schedule Cardiology echo follow-up and extract referral packet',
  'Prepare Ward B Room 412-B discharge transport and EVS alert',
  'Audit pending outpatient radiology invoice variance over $500',
];

export const CommandCentrePage: React.FC<CommandCentrePageProps> = ({ onNavigate }) => {
  const {
    agents,
    workflows,
    approvals,
    enquiries,
    tasks,
    auditLogs,
    runCommandWorkflow,
  } = useCareOps();

  const [commandInput, setCommandInput] = useState('');
  const [lastSpawned, setLastSpawned] = useState<{ workflowId: string; approvalId: string; text: string } | null>(null);

  const pendingApprovals = approvals.filter((a) => a.status === 'Pending');
  const totalTasksToday = agents.reduce((sum, a) => sum + a.tasksCompletedToday, 0);
  const openStaffTasks = tasks.filter((t) => !t.completed).length;
  const clinicalEscalations = enquiries.filter((e) => e.isClinicalEscalation && e.status !== 'Sent');

  const departments = [
    {
      name: 'Cardiology',
      lead: 'Dr. Priya Nair / C. Lin',
      activeFlows: workflows.filter((w) => w.department === 'Cardiology' && w.status !== 'Completed').length,
      pendingApprovals: pendingApprovals.filter((a) => a.department === 'Cardiology').length,
      avgTurnaround: '1.8 min',
      state: 'Normal Load',
    },
    {
      name: 'Radiology',
      lead: 'Dr. Samuel Boateng',
      activeFlows: workflows.filter((w) => w.department === 'Radiology' && w.status !== 'Completed').length,
      pendingApprovals: pendingApprovals.filter((a) => a.department === 'Radiology').length,
      avgTurnaround: '2.1 min',
      state: 'Normal Load',
    },
    {
      name: 'Outpatient Billing',
      lead: 'Martin Alvarez',
      activeFlows: workflows.filter((w) => w.department === 'Outpatient Billing' && w.status !== 'Completed').length,
      pendingApprovals: pendingApprovals.filter((a) => a.department === 'Outpatient Billing').length,
      avgTurnaround: '3.2 min',
      state: 'Review Queue',
    },
    {
      name: 'Ward B',
      lead: 'Charge Nurse K. Vance',
      activeFlows: workflows.filter((w) => w.department === 'Ward B' && w.status !== 'Completed').length,
      pendingApprovals: pendingApprovals.filter((a) => a.department === 'Ward B').length,
      avgTurnaround: '3.6 min',
      state: 'Discharge Window',
    },
    {
      name: 'General Surgery',
      lead: 'Dr. Elena Rostova',
      activeFlows: workflows.filter((w) => w.department === 'General Surgery' && w.status !== 'Completed').length,
      pendingApprovals: pendingApprovals.filter((a) => a.department === 'General Surgery').length,
      avgTurnaround: '1.4 min',
      state: 'Nominal',
    },
  ];

  const handleSubmitCommand = (e: React.FormEvent) => {
    e.preventDefault();
    if (!commandInput.trim()) return;
    const result = runCommandWorkflow(commandInput);
    setLastSpawned({ ...result, text: commandInput.trim() });
    setCommandInput('');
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
          <p className="text-[12px] font-medium text-light-on-surface-variant">Agent Actions Today</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {totalTasksToday}
          </p>
          <p className="mt-1 text-[12px] text-success">Across {agents.filter((a) => a.status !== 'Paused').length} active agents</p>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('/approval-centre')}
          className="text-left bg-light-surface border border-light-outline-variant hover:border-light-primary rounded-lg p-5 transition-colors cursor-pointer"
        >
          <p className="text-[12px] font-medium text-light-on-surface-variant">Pending Staff Approvals</p>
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
            {workflows.filter((w) => w.status !== 'Completed').length}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">
            {workflows.filter((w) => w.status === 'Completed').length} completed today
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
            {clinicalEscalations.length} clinical escalation alert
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
              Describe an operational coordination directive; CareOps routes steps across specialized agents and queues a staff approval gate.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmitCommand} className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={commandInput}
            onChange={(e) => setCommandInput(e.target.value)}
            placeholder="e.g., Coordinate Cardiology echo follow-up and extract GP referral for outpatient desk"
            className="flex-1 px-4 py-2.5 rounded-md border border-light-outline-variant bg-light-background text-[14px] text-light-on-surface placeholder:text-light-outline focus:outline-none focus:border-light-primary"
          />
          <button
            type="submit"
            disabled={!commandInput.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[14px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Send className="w-4 h-4" />
            Dispatch Workflow
          </button>
        </form>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-[12px] text-light-on-surface-variant mr-1">Quick directives:</span>
          {PRESET_COMMANDS.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => setCommandInput(preset)}
              className="px-3 py-1 rounded-md bg-light-surface-container hover:bg-light-primary-container text-[12px] text-light-on-surface hover:text-light-on-primary-container border border-light-outline-variant transition-colors cursor-pointer"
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
                  Workflow {lastSpawned.workflowId} initiated and queued at {lastSpawned.approvalId}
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
              View Throughput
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
                  <th className="py-3 px-5 text-right">Avg Turnaround</th>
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
                      {dept.avgTurnaround}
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
                      {clinicalEscalations[0].patientName} ({clinicalEscalations[0].id}) reported cardiac symptoms. Automated reply blocked; routed to Cardiology Triage Nurse.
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
                Awaiting Staff Authorization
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
                        {item.id} · {item.department} · {item.proposedByAgent}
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
          </div>
        </section>
      </div>
    </WorkspaceLayout>
  );
};
