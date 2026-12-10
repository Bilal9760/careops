import React, { useState } from 'react';
import { Check, ClipboardCheck, X } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { ApprovalItem, RoutePath } from '../types/careops';

interface ApprovalCentrePageProps {
  onNavigate: (route: RoutePath) => void;
}

export const ApprovalCentrePage: React.FC<ApprovalCentrePageProps> = ({ onNavigate }) => {
  const { approvals, hasPermission, resolveApproval } = useCareOps();
  const [filter, setFilter] = useState<'Pending' | 'Approved' | 'All'>('Pending');
  const [selectedId, setSelectedId] = useState<string>(
    approvals.find((a) => a.status === 'Pending')?.id || approvals[0]?.id || ''
  );
  const [reviewNotes, setReviewNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [feedbackBanner, setFeedbackBanner] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const visibleList = approvals.filter((item) => {
    if (filter === 'Pending') return item.status === 'Pending';
    if (filter === 'Approved') return item.status === 'Approved';
    return true;
  });

  const activeItem: ApprovalItem | undefined =
    visibleList.find((a) => a.id === selectedId) || visibleList[0];

  const handleDecision = async (decision: 'Approved' | 'Rejected') => {
    if (!activeItem || submitting) return;
    setSubmitting(true);
    setErrorBanner(null);
    setFeedbackBanner(null);
    try {
      const res = await resolveApproval(
        activeItem.id,
        decision,
        activeItem.actionHash,
        reviewNotes.trim() || undefined
      );
      setReviewNotes('');
      setFeedbackBanner(
        `Proposal ${activeItem.id.slice(0, 8)} marked ${decision}.` +
          (res.workflowStatus ? ` Workflow status: ${res.workflowStatus}.` : '')
      );
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Approval decision failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/approval-centre"
      title="Approval Centre"
      subtitle="Human-in-the-loop review queue ensuring authorized staff approve bookings, replies, and task dispatches."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => onNavigate('/audit-logs')}
          className="px-4 py-2 rounded-md border border-light-outline-variant bg-light-surface hover:bg-light-surface-container text-[13px] font-medium text-light-on-surface whitespace-nowrap shrink-0 cursor-pointer"
        >
          View Audit Trail
        </button>
      }
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {(['Pending', 'Approved', 'All'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`px-3.5 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                filter === tab
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {tab} (
              {tab === 'All'
                ? approvals.length
                : approvals.filter((a) => a.status === tab).length}
              )
            </button>
          ))}
        </div>

        {feedbackBanner && (
          <div className="px-4 py-2 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
            {feedbackBanner}
          </div>
        )}
        {errorBanner && (
          <div className="px-4 py-2 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px] font-medium">
            {errorBanner}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Queue */}
        <div className="lg:col-span-5 space-y-3">
          {visibleList.length === 0 ? (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-8 text-center">
              <ClipboardCheck className="w-8 h-8 text-light-primary mx-auto mb-2" />
              <p className="text-[14px] font-semibold text-light-on-surface">Queue is clear</p>
              <p className="text-[13px] text-light-on-surface-variant mt-1">
                No proposals match this filter. Switch to All to review past authorizations.
              </p>
            </div>
          ) : (
            visibleList.map((item) => {
              const isSelected = item.id === activeItem?.id;
              const statusColor =
                item.status === 'Approved'
                  ? 'text-success'
                  : item.status === 'Pending'
                    ? 'text-warning'
                    : 'text-light-error';

              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full text-left bg-light-surface border rounded-lg p-4 transition-colors cursor-pointer ${
                    isSelected
                      ? 'border-light-primary ring-1 ring-light-primary/20'
                      : 'border-light-outline-variant hover:border-light-primary/60'
                  }`}
                >
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="font-mono font-semibold text-light-primary">
                      {item.id.slice(0, 8)}
                    </span>
                    <span className={`font-semibold ${statusColor}`}>{item.status}</span>
                  </div>
                  <h2 className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface">
                    {item.title}
                  </h2>
                  <p className="mt-1 text-[12px] text-light-on-surface-variant">
                    {item.category} · {item.department}
                  </p>
                  <p className="mt-1.5 text-[11px] text-light-outline">
                    Proposed by {item.proposedByAgent} · {item.createdAt}
                  </p>
                </button>
              );
            })
          )}
        </div>

        {/* Right Detail Review Panel */}
        <div className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6 h-fit">
          {activeItem ? (
            <>
              <div className="pb-4 border-b border-light-outline-variant flex items-start justify-between gap-4">
                <div>
                  <p className="text-[12px] font-medium text-light-primary">
                    {activeItem.category} · {activeItem.department} · {activeItem.actionType}
                  </p>
                  <h2 className="mt-1 font-headline text-[20px] font-semibold text-light-on-surface">
                    {activeItem.title}
                  </h2>
                  <p className="mt-1 text-[13px] text-light-on-surface-variant">
                    Proposed by {activeItem.proposedByAgent} · Created {activeItem.createdAt}
                  </p>
                </div>
                <span
                  className={`text-[12px] font-semibold shrink-0 ${
                    activeItem.status === 'Approved'
                      ? 'text-success'
                      : activeItem.status === 'Pending'
                        ? 'text-warning'
                        : 'text-light-error'
                  }`}
                >
                  {activeItem.status}
                </span>
              </div>

              <div className="mt-5 space-y-5">
                <div>
                  <h3 className="text-[12px] font-semibold text-light-on-surface-variant">
                    Proposed Operational Action
                  </h3>
                  <p className="mt-1 text-[14px] text-light-on-surface leading-relaxed">
                    {activeItem.summary}
                  </p>
                </div>

                <div>
                  <h3 className="text-[12px] font-semibold text-light-on-surface-variant">
                    Agent Rationale &amp; Policy Check
                  </h3>
                  <p className="mt-1 text-[13px] text-light-on-surface-variant leading-relaxed">
                    {activeItem.rationale}
                  </p>
                </div>

                <div className="bg-light-background border border-light-outline-variant rounded-md p-4">
                  <div className="flex items-center justify-between mb-2.5">
                    <h3 className="text-[12px] font-semibold text-light-on-surface">
                      Payload Scheduled for Execution
                    </h3>
                    <span className="text-[11px] font-mono text-light-outline">
                      hash:{activeItem.actionHash.slice(0, 12)}
                    </span>
                  </div>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[13px]">
                    {Object.entries(activeItem.draftPayload).map(([key, val]) => (
                      <div key={key}>
                        <dt className="text-[11px] font-medium text-light-on-surface-variant">{key}</dt>
                        <dd className="mt-0.5 font-medium text-light-on-surface break-words">
                          {val === null || val === undefined
                            ? '—'
                            : typeof val === 'object'
                              ? JSON.stringify(val)
                              : String(val)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>

                {activeItem.status === 'Pending' ? (
                  <div className="pt-2 space-y-4">
                    <div>
                      <label htmlFor="review-notes" className="block text-[12px] font-semibold text-light-on-surface mb-1.5">
                        Reviewer Notes (Recorded in Audit Log)
                      </label>
                      <textarea
                        id="review-notes"
                        rows={2}
                        value={reviewNotes}
                        onChange={(e) => setReviewNotes(e.target.value)}
                        placeholder="Optional verification note or rejection reason..."
                        className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-surface text-[13px] focus:outline-none focus:border-light-primary"
                      />
                    </div>

                    {!hasPermission('approvals:decide') ? (
                      <p className="text-[12px] text-warning">
                        Your current role is read-only for approvals; an authorized coordinator or supervisor must approve.
                      </p>
                    ) : (
                      <div className="flex flex-wrap items-center gap-3">
                        <button
                          type="button"
                          disabled={submitting}
                          onClick={() => handleDecision('Approved')}
                          className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[13px] font-medium transition-colors cursor-pointer"
                        >
                          <Check className="w-4 h-4" />
                          {submitting ? 'Resuming Workflow...' : 'Approve & Execute'}
                        </button>
                        <button
                          type="button"
                          disabled={submitting}
                          onClick={() => handleDecision('Rejected')}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-md border border-light-error/40 text-light-error hover:bg-light-error-container/40 disabled:opacity-50 text-[13px] font-medium transition-colors cursor-pointer"
                        >
                          <X className="w-4 h-4" />
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-4 rounded-md bg-light-surface-container border border-light-outline-variant text-[13px]">
                    <p className="font-semibold text-light-on-surface">
                      Decision recorded: {activeItem.status}
                    </p>
                  </div>
                )}
              </div>
            </>
          ) : (
            <p className="text-[14px] text-light-on-surface-variant">Select a proposal to review.</p>
          )}
        </div>
      </div>
    </WorkspaceLayout>
  );
};
