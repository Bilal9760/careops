import React, { useState } from 'react';
import { ArrowDown, CheckCircle2, Clock, GitBranch, Plus, ShieldCheck } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface WorkflowStudioPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const WorkflowStudioPage: React.FC<WorkflowStudioPageProps> = ({ onNavigate }) => {
  const { workflows, advanceWorkflowStep, runCommandWorkflow } = useCareOps();
  const [selectedId, setSelectedId] = useState<string>(workflows[0]?.id || '');
  const [newDirective, setNewDirective] = useState('');
  const [showCreate, setShowCreate] = useState(false);

  const selectedWorkflow = workflows.find((w) => w.id === selectedId) || workflows[0];

  const handleCreateWorkflow = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDirective.trim()) return;
    const { workflowId } = runCommandWorkflow(newDirective);
    setSelectedId(workflowId);
    setNewDirective('');
    setShowCreate(false);
  };

  return (
    <WorkspaceLayout
      currentRoute="/workflow-studio"
      title="Workflow Studio"
      subtitle="Inspect multi-agent handoff sequences, output payloads, and human-in-the-loop approval gates."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => setShowCreate((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          New Workflow
        </button>
      }
    >
      {showCreate && (
        <form
          onSubmit={handleCreateWorkflow}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 flex flex-col sm:flex-row gap-3 items-stretch sm:items-end"
        >
          <div className="flex-1">
            <label htmlFor="wf-directive" className="block text-[12px] font-semibold text-light-on-surface mb-1.5">
              Workflow Directive
            </label>
            <input
              id="wf-directive"
              type="text"
              value={newDirective}
              onChange={(e) => setNewDirective(e.target.value)}
              placeholder="e.g., Coordinate Cardiology consult booking and verify GP referral PDF"
              className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[14px] focus:outline-none focus:border-light-primary"
            />
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="submit"
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium hover:bg-[#00494B] cursor-pointer"
            >
              Launch Pipeline
            </button>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-3 py-2 rounded-md border border-light-outline-variant text-[13px] text-light-on-surface-variant hover:bg-light-surface-container cursor-pointer"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Pipeline List */}
        <div className="lg:col-span-4 space-y-3">
          {workflows.map((wf) => {
            const isSelected = wf.id === selectedWorkflow?.id;
            const statusColor =
              wf.status === 'Completed'
                ? 'text-success'
                : wf.status === 'Awaiting Approval'
                  ? 'text-warning'
                  : 'text-info';

            return (
              <button
                key={wf.id}
                type="button"
                onClick={() => setSelectedId(wf.id)}
                className={`w-full text-left bg-light-surface border rounded-lg p-4 transition-colors cursor-pointer ${
                  isSelected
                    ? 'border-light-primary ring-1 ring-light-primary/20'
                    : 'border-light-outline-variant hover:border-light-primary/50'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-[12px]">
                  <span className="font-mono font-medium text-light-primary">{wf.id}</span>
                  <span className={`font-semibold ${statusColor}`}>{wf.status}</span>
                </div>
                <h2 className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface">
                  {wf.title}
                </h2>
                <p className="mt-1 text-[12px] text-light-on-surface-variant">
                  {wf.department} · {wf.patientRef}
                </p>
                <p className="mt-2 text-[11px] text-light-outline tabular-nums">
                  Initiated {wf.createdAt} · {wf.steps.filter((s) => s.status === 'Completed').length}/{wf.steps.length} steps complete
                </p>
              </button>
            );
          })}
        </div>

        {/* Visual Step-by-Step Handoff View */}
        <div className="lg:col-span-8 bg-light-surface border border-light-outline-variant rounded-lg p-6">
          {selectedWorkflow ? (
            <>
              <div className="pb-4 border-b border-light-outline-variant flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 text-[12px] text-light-on-surface-variant">
                    <GitBranch className="w-4 h-4 text-light-primary" />
                    <span className="font-mono font-semibold text-light-on-surface">{selectedWorkflow.id}</span>
                    <span aria-hidden="true">·</span>
                    <span>{selectedWorkflow.department}</span>
                    <span aria-hidden="true">·</span>
                    <span>{selectedWorkflow.patientRef}</span>
                  </div>
                  <h2 className="mt-1 font-headline text-[20px] font-semibold text-light-on-surface">
                    {selectedWorkflow.title}
                  </h2>
                </div>

                {selectedWorkflow.status === 'Awaiting Approval' && (
                  <button
                    type="button"
                    onClick={() => onNavigate('/approval-centre')}
                    className="px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    Open Approval Gate
                  </button>
                )}
              </div>

              <div className="mt-6 space-y-3">
                {selectedWorkflow.steps.map((step, idx) => {
                  const isDone = step.status === 'Completed';
                  const isGate = step.status === 'Awaiting Approval';

                  return (
                    <div key={step.id}>
                      <div
                        className={`border rounded-lg p-4 transition-colors ${
                          isGate
                            ? 'bg-warning-container/30 border-warning/40'
                            : isDone
                              ? 'bg-light-background border-light-outline-variant'
                              : 'bg-light-surface border-light-primary/40'
                        }`}
                      >
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            {isDone ? (
                              <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                            ) : isGate ? (
                              <ShieldCheck className="w-4 h-4 text-warning shrink-0" />
                            ) : (
                              <Clock className="w-4 h-4 text-info shrink-0" />
                            )}
                            <span className="text-[14px] font-semibold text-light-on-surface">
                              {String(idx + 1).padStart(2, '0')}. {step.title}
                            </span>
                          </div>
                          <div className="flex items-center gap-3 text-[12px]">
                            <span className="font-medium text-light-primary">{step.agentName}</span>
                            <span className="font-mono text-light-on-surface-variant tabular-nums">
                              {step.timestamp}
                            </span>
                          </div>
                        </div>

                        <p className="mt-2 text-[13px] text-light-on-surface-variant">{step.summary}</p>
                        <div className="mt-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2.5 border-t border-light-outline-variant/70">
                          <code className="text-[12px] font-mono text-light-on-surface">
                            {step.outputPayload}
                          </code>

                          {!isDone && !isGate && (
                            <button
                              type="button"
                              onClick={() => advanceWorkflowStep(selectedWorkflow.id, step.id)}
                              className="px-3 py-1 rounded-md bg-light-surface border border-light-outline-variant hover:border-light-primary text-[12px] font-medium text-light-on-surface shrink-0 cursor-pointer"
                            >
                              Complete Step
                            </button>
                          )}
                          {isGate && (
                            <button
                              type="button"
                              onClick={() => onNavigate('/approval-centre')}
                              className="px-3 py-1 rounded-md bg-warning text-white text-[12px] font-medium shrink-0 cursor-pointer"
                            >
                              Review in Approval Centre
                            </button>
                          )}
                        </div>
                      </div>

                      {idx < selectedWorkflow.steps.length - 1 && (
                        <div className="flex justify-center py-1.5 text-light-outline" aria-hidden="true">
                          <ArrowDown className="w-4 h-4" />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          ) : (
            <p className="text-[14px] text-light-on-surface-variant">Select a workflow pipeline to inspect.</p>
          )}
        </div>
      </div>
    </WorkspaceLayout>
  );
};
