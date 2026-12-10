import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  CheckCircle2,
  Clock,
  GitBranch,
  Plus,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface WorkflowStudioPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const WorkflowStudioPage: React.FC<WorkflowStudioPageProps> = ({ onNavigate }) => {
  const {
    workflows,
    documents,
    hasPermission,
    runCommandWorkflow,
    loadWorkflowDetail,
    cancelWorkflowRun,
  } = useCareOps();
  const [selectedId, setSelectedId] = useState<string>(workflows[0]?.id || '');
  const [newDirective, setNewDirective] = useState(
    "Process this patient's appointment enquiry, extract their registration details, find an available appointment slot, prepare a confirmation and assign a follow-up task to reception."
  );
  const [selectedDocId, setSelectedDocId] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const selectedWorkflow = workflows.find((w) => w.id === selectedId) || workflows[0];

  useEffect(() => {
    if (selectedWorkflow && selectedWorkflow.steps.length === 0) {
      loadWorkflowDetail(selectedWorkflow.id).catch(() => {});
    }
  }, [selectedWorkflow?.id, selectedWorkflow?.steps.length, loadWorkflowDetail]);

  const handleCreateWorkflow = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDirective.trim() || submitting) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const { workflowId } = await runCommandWorkflow({
        instruction: newDirective.trim(),
        documentId: selectedDocId || null,
      });
      setSelectedId(workflowId);
      setShowCreate(false);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to start workflow.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async (workflowId: string) => {
    setActionError(null);
    try {
      await cancelWorkflowRun(workflowId);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to cancel workflow.');
    }
  };

  const statusDisplay = (s: string) =>
    s === 'Waiting for Approval' ? 'Waiting for your approval' : s;

  return (
    <WorkspaceLayout
      currentRoute="/workflow-studio"
      title="Workflow Studio"
      subtitle="Inspect multi-agent handoff sequences, output payloads, and human-in-the-loop approval gates."
      onNavigate={onNavigate}
      primaryAction={
        hasPermission('workflows:run') ? (
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            New Workflow
          </button>
        ) : undefined
      }
    >
      {actionError && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px]">
          {actionError}
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreateWorkflow}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 space-y-3"
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-end">
            <div className="lg:col-span-7">
              <label htmlFor="wf-directive" className="block text-[12px] font-semibold text-light-on-surface mb-1.5">
                Workflow Directive
              </label>
              <input
                id="wf-directive"
                type="text"
                value={newDirective}
                onChange={(e) => setNewDirective(e.target.value)}
                placeholder="Describe the operational workflow objective..."
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[14px] focus:outline-none focus:border-light-primary"
              />
            </div>
            <div className="lg:col-span-3">
              <label htmlFor="wf-doc" className="block text-[12px] font-semibold text-light-on-surface mb-1.5">
                Optional Document
              </label>
              <select
                id="wf-doc"
                value={selectedDocId}
                onChange={(e) => setSelectedDocId(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
              >
                <option value="">None attached</option>
                {documents.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.fileName}
                  </option>
                ))}
              </select>
            </div>
            <div className="lg:col-span-2 flex items-center gap-2">
              <button
                type="submit"
                disabled={submitting || !newDirective.trim()}
                className="flex-1 px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium hover:bg-[#00494B] disabled:opacity-50 cursor-pointer"
              >
                {submitting ? 'Running...' : 'Launch'}
              </button>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="px-3 py-2 rounded-md border border-light-outline-variant text-[13px] text-light-on-surface-variant hover:bg-light-surface-container cursor-pointer"
              >
                Cancel
              </button>
            </div>
          </div>
        </form>
      )}

      {workflows.length === 0 ? (
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-10 text-center">
          <GitBranch className="w-8 h-8 text-light-primary mx-auto mb-2" />
          <p className="text-[15px] font-semibold text-light-on-surface">No workflows executed yet</p>
          <p className="text-[13px] text-light-on-surface-variant mt-1">
            Launch the signature appointment enquiry workflow to observe multi-agent LangGraph orchestration.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Pipeline List */}
          <div className="lg:col-span-4 space-y-3">
            {workflows.map((wf) => {
              const isSelected = wf.id === selectedWorkflow?.id;
              const statusColor =
                wf.status === 'Completed'
                  ? 'text-success'
                  : wf.status === 'Waiting for Approval'
                    ? 'text-warning'
                    : wf.status === 'Failed' || wf.status === 'Cancelled'
                      ? 'text-light-error'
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
                    <span className="font-mono font-medium text-light-primary truncate">
                      {wf.id.slice(0, 8)}
                    </span>
                    <span className={`font-semibold ${statusColor}`}>
                      {statusDisplay(wf.status)}
                    </span>
                  </div>
                  <h2 className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface line-clamp-2">
                    {wf.title}
                  </h2>
                  <p className="mt-1 text-[12px] text-light-on-surface-variant">
                    {wf.department}
                  </p>
                  <p className="mt-2 text-[11px] text-light-outline tabular-nums">
                    Initiated {wf.createdAt}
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
                      <span className="font-mono font-semibold text-light-on-surface">
                        {selectedWorkflow.id.slice(0, 8)}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span>{selectedWorkflow.department}</span>
                      <span aria-hidden="true">·</span>
                      <span>{statusDisplay(selectedWorkflow.status)}</span>
                    </div>
                    <h2 className="mt-1 font-headline text-[18px] font-semibold text-light-on-surface">
                      {selectedWorkflow.title}
                    </h2>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {selectedWorkflow.status === 'Waiting for Approval' && (
                      <button
                        type="button"
                        onClick={() => onNavigate('/approval-centre')}
                        className="px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap cursor-pointer"
                      >
                        Open Approval Gate
                      </button>
                    )}
                    {!['Completed', 'Cancelled', 'Failed'].includes(selectedWorkflow.status) &&
                      hasPermission('workflows:cancel') && (
                        <button
                          type="button"
                          onClick={() => handleCancel(selectedWorkflow.id)}
                          className="inline-flex items-center gap-1 px-3 py-2 rounded-md border border-light-error/40 text-light-error text-[12px] font-medium cursor-pointer"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          Cancel
                        </button>
                      )}
                  </div>
                </div>

                {selectedWorkflow.errorMessage && (
                  <div className="mt-4 p-3 rounded-md bg-light-error/10 border border-light-error/30 text-[13px] text-light-error flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{selectedWorkflow.errorMessage}</span>
                  </div>
                )}

                <div className="mt-6 space-y-3">
                  {selectedWorkflow.steps.length === 0 ? (
                    <p className="text-[13px] text-light-on-surface-variant">
                      Loading execution steps...
                    </p>
                  ) : (
                    selectedWorkflow.steps.map((step, idx) => {
                      const isDone = step.status === 'Completed';
                      const isGate = step.status === 'Waiting for Approval';
                      const isFailed = step.status === 'Failed' || step.status === 'Rejected';

                      return (
                        <div key={step.id}>
                          <div
                            className={`border rounded-lg p-4 transition-colors ${
                              isGate
                                ? 'bg-warning-container/30 border-warning/40'
                                : isFailed
                                  ? 'bg-light-error/5 border-light-error/40'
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
                                ) : isFailed ? (
                                  <XCircle className="w-4 h-4 text-light-error shrink-0" />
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
                              <code className="text-[11px] font-mono text-light-on-surface break-all">
                                {JSON.stringify(step.outputPayload)}
                              </code>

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
                    })
                  )}
                </div>
              </>
            ) : (
              <p className="text-[14px] text-light-on-surface-variant">Select a workflow pipeline to inspect.</p>
            )}
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
};
