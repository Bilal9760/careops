import React, { useState } from 'react';
import { RotateCcw, Save } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface SettingsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onNavigate }) => {
  const { settings, updateSettings, resetDemoData } = useCareOps();
  const [form, setForm] = useState(settings);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    updateSettings(form);
    setSavedNotice('Hospital governance settings saved and logged to Audit Logs.');
  };

  const handleReset = () => {
    resetDemoData();
    setSavedNotice('Demo workspace data restored to Northstar Medical Centre baseline.');
  };

  return (
    <WorkspaceLayout
      currentRoute="/settings"
      title="Settings"
      subtitle="Configure Northstar Medical Centre human-in-the-loop approval gates and clinical escalation rules."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={handleReset}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md border border-light-outline-variant bg-light-surface hover:bg-light-surface-container text-[13px] font-medium text-light-on-surface whitespace-nowrap shrink-0 cursor-pointer"
        >
          <RotateCcw className="w-4 h-4" />
          Reset Demo Data
        </button>
      }
    >
      {savedNotice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
          {savedNotice}
        </div>
      )}

      <form onSubmit={handleSave} className="max-w-3xl space-y-6">
        <section className="bg-light-surface border border-light-outline-variant rounded-lg p-6 space-y-4">
          <h2 className="font-title text-[16px] font-semibold text-light-on-surface">
            Facility Profile
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
                Hospital Name
              </label>
              <input
                type="text"
                value={form.hospitalName}
                onChange={(e) => setForm({ ...form, hospitalName: e.target.value })}
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
                Campus Code
              </label>
              <input
                type="text"
                value={form.campusCode}
                onChange={(e) => setForm({ ...form, campusCode: e.target.value })}
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px] font-mono"
              />
            </div>
          </div>
        </section>

        <section className="bg-light-surface border border-light-outline-variant rounded-lg p-6 space-y-4">
          <h2 className="font-title text-[16px] font-semibold text-light-on-surface">
            Human-in-the-Loop Approval Gates
          </h2>

          {[
            {
              key: 'requireApprovalBookings' as const,
              label: 'Require staff sign-off before confirming provisional AI appointment matches',
            },
            {
              key: 'requireApprovalOutboundReplies' as const,
              label: 'Require staff authorization before dispatching patient enquiry replies',
            },
            {
              key: 'requireApprovalBillingOverLimit' as const,
              label: 'Require Revenue Supervisor approval on outpatient claim adjustments over threshold',
            },
            {
              key: 'requireApprovalDischargePackets' as const,
              label: 'Require Ward Charge Nurse sign-off on discharge transport dispatches',
            },
          ].map((item) => (
            <label key={item.key} className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={form[item.key]}
                onChange={(e) => setForm({ ...form, [item.key]: e.target.checked })}
                className="mt-1 h-4 w-4 accent-[#005A5D]"
              />
              <span className="text-[13px] text-light-on-surface">{item.label}</span>
            </label>
          ))}

          <div className="pt-2 max-w-xs">
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
              Billing Approval Threshold (USD)
            </label>
            <input
              type="number"
              min={0}
              step={50}
              value={form.billingApprovalThreshold}
              onChange={(e) =>
                setForm({ ...form, billingApprovalThreshold: Number(e.target.value) || 0 })
              }
              className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px] font-mono tabular-nums"
            />
          </div>
        </section>

        <section className="bg-light-surface border border-light-outline-variant rounded-lg p-6 space-y-3">
          <h2 className="font-title text-[16px] font-semibold text-light-on-surface">
            Clinical Escalation Guardrail Keywords
          </h2>
          <p className="text-[13px] text-light-on-surface-variant">
            Enquiries matching these clinical symptom terms automatically suppress AI reply drafting and route to Triage Nursing.
          </p>
          <input
            type="text"
            value={form.autoEscalateClinicalKeywords.join(', ')}
            onChange={(e) =>
              setForm({
                ...form,
                autoEscalateClinicalKeywords: e.target.value
                  .split(',')
                  .map((s) => s.trim())
                  .filter(Boolean),
              })
            }
            className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
          />
        </section>

        <div className="flex justify-end">
          <button
            type="submit"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium cursor-pointer"
          >
            <Save className="w-4 h-4" />
            Save Governance Settings
          </button>
        </div>
      </form>
    </WorkspaceLayout>
  );
};
