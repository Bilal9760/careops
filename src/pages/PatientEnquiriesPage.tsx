import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, Send, ShieldAlert } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { PatientEnquiry, RoutePath } from '../types/careops';

interface PatientEnquiriesPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const PatientEnquiriesPage: React.FC<PatientEnquiriesPageProps> = ({ onNavigate }) => {
  const { enquiries, sendEnquiryReply, escalateEnquiry } = useCareOps();
  const [selectedId, setSelectedId] = useState<string>(enquiries[0]?.id || '');
  const [draftEdits, setDraftEdits] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState<string | null>(null);

  const activeEnquiry: PatientEnquiry | undefined =
    enquiries.find((e) => e.id === selectedId) || enquiries[0];

  const currentReplyText = activeEnquiry
    ? draftEdits[activeEnquiry.id] ?? activeEnquiry.aiDraftReply
    : '';

  const handleSend = () => {
    if (!activeEnquiry || !currentReplyText.trim()) return;
    sendEnquiryReply(activeEnquiry.id, currentReplyText.trim());
    setNotice(`Authorized reply dispatched to ${activeEnquiry.patientName} (${activeEnquiry.channel}).`);
  };

  const handleEscalate = () => {
    if (!activeEnquiry) return;
    escalateEnquiry(
      activeEnquiry.id,
      'Manually flagged by operations staff for clinician review.'
    );
    setNotice(`${activeEnquiry.id} escalated to clinical triage team.`);
  };

  return (
    <WorkspaceLayout
      currentRoute="/patient-enquiries"
      title="Patient Enquiries"
      subtitle="Non-clinical intake triage, clinical escalation guardrails, and staff-approved outbound replies."
      onNavigate={onNavigate}
    >
      {notice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-primary-container text-light-on-primary-container text-[13px] font-medium">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Inbox List */}
        <div className="lg:col-span-5 space-y-3">
          {enquiries.map((enq) => {
            const isSelected = enq.id === activeEnquiry?.id;
            return (
              <button
                key={enq.id}
                type="button"
                onClick={() => {
                  setSelectedId(enq.id);
                  setNotice(null);
                }}
                className={`w-full text-left bg-light-surface border rounded-lg p-4 transition-colors cursor-pointer ${
                  isSelected
                    ? 'border-light-primary ring-1 ring-light-primary/20'
                    : 'border-light-outline-variant hover:border-light-primary/50'
                }`}
              >
                <div className="flex items-center justify-between text-[12px]">
                  <span className="font-mono font-medium text-light-primary">{enq.id}</span>
                  <span
                    className={`font-semibold ${
                      enq.isClinicalEscalation
                        ? 'text-light-error'
                        : enq.status === 'Sent'
                          ? 'text-success'
                          : 'text-info'
                    }`}
                  >
                    {enq.status}
                  </span>
                </div>
                <h2 className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface">
                  {enq.subject}
                </h2>
                <p className="mt-1 text-[12px] text-light-on-surface-variant">
                  {enq.patientName} · {enq.channel} · {enq.receivedAt}
                </p>
              </button>
            );
          })}
        </div>

        {/* Message & Guardrail Detail */}
        <div className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6 h-fit">
          {activeEnquiry ? (
            <>
              <div className="pb-4 border-b border-light-outline-variant flex items-start justify-between gap-4">
                <div>
                  <p className="text-[12px] text-light-on-surface-variant">
                    {activeEnquiry.id} · {activeEnquiry.channel} · Assigned to {activeEnquiry.assignedTeam}
                  </p>
                  <h2 className="mt-1 font-headline text-[19px] font-semibold text-light-on-surface">
                    {activeEnquiry.subject}
                  </h2>
                  <p className="mt-1 text-[13px] font-medium text-light-on-surface">
                    {activeEnquiry.patientName} ({activeEnquiry.mrn})
                  </p>
                </div>
                <span className="text-[12px] font-mono text-light-on-surface-variant">
                  {activeEnquiry.receivedAt}
                </span>
              </div>

              <div className="mt-4 p-4 rounded-md bg-light-background border border-light-outline-variant">
                <p className="text-[11px] font-semibold text-light-on-surface-variant mb-1">
                  Patient Message
                </p>
                <p className="text-[14px] text-light-on-surface leading-relaxed">
                  {activeEnquiry.message}
                </p>
              </div>

              {activeEnquiry.isClinicalEscalation ? (
                <div className="mt-5 p-5 rounded-md bg-light-error-container/50 border border-light-error/30">
                  <div className="flex items-start gap-3">
                    <ShieldAlert className="w-5 h-5 text-light-error shrink-0 mt-0.5" />
                    <div>
                      <h3 className="text-[14px] font-semibold text-light-on-error-container">
                        Clinical Escalation Guardrail Enforced
                      </h3>
                      <p className="mt-1 text-[13px] text-light-on-surface-variant leading-relaxed">
                        {activeEnquiry.escalationReason}
                      </p>
                      <p className="mt-2 text-[12px] font-medium text-light-on-surface">
                        AI automated drafting is disabled for clinical safety. Assigned to {activeEnquiry.assignedTeam}.
                      </p>
                    </div>
                  </div>
                </div>
              ) : activeEnquiry.status === 'Sent' ? (
                <div className="mt-5 p-4 rounded-md bg-success-container/60 border border-success/30 flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-success shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-[14px] font-semibold text-on-success-container">
                      Staff-Authorized Reply Sent
                    </h3>
                    <p className="mt-1 text-[13px] text-light-on-surface">
                      {activeEnquiry.aiDraftReply}
                    </p>
                  </div>
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <label htmlFor="reply-draft" className="text-[13px] font-semibold text-light-on-surface">
                      Communication Agent Administrative Draft
                    </label>
                    <button
                      type="button"
                      onClick={handleEscalate}
                      className="inline-flex items-center gap-1 text-[12px] font-medium text-warning hover:underline cursor-pointer"
                    >
                      <AlertTriangle className="w-3.5 h-3.5" />
                      Escalate to Clinician
                    </button>
                  </div>
                  <textarea
                    id="reply-draft"
                    rows={4}
                    value={currentReplyText}
                    onChange={(e) =>
                      setDraftEdits((prev) => ({ ...prev, [activeEnquiry.id]: e.target.value }))
                    }
                    className="w-full px-3.5 py-2.5 rounded-md border border-light-outline-variant bg-light-surface text-[13px] text-light-on-surface focus:outline-none focus:border-light-primary"
                  />
                  <div className="flex items-center justify-end gap-3">
                    <button
                      type="button"
                      onClick={handleSend}
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium cursor-pointer"
                    >
                      <Send className="w-4 h-4" />
                      Approve &amp; Send Reply
                    </button>
                  </div>
                </div>
              )}
            </>
          ) : null}
        </div>
      </div>
    </WorkspaceLayout>
  );
};
