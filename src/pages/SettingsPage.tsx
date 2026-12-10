import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface SettingsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onNavigate }) => {
  const { settings, hasPermission, updateSettings } = useCareOps();
  const [form, setForm] = useState(settings);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    setForm(settings);
  }, [settings]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    setErrorMsg(null);
    setSavedNotice(null);
    try {
      await updateSettings(form);
      setSavedNotice('Hospital governance settings saved and logged to Audit Logs.');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/settings"
      title="Settings"
      subtitle="Configure Northstar Medical Centre human-in-the-loop approval gates and retention rules."
      onNavigate={onNavigate}
    >
      {savedNotice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
          {savedNotice}
        </div>
      )}
      {errorMsg && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px]">
          {errorMsg}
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
                disabled
                value={form.hospitalName}
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-surface-container text-[13px] text-light-on-surface-variant"
              />
            </div>
            <div>
              <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
                Campus Code
              </label>
              <input
                type="text"
                disabled
                value={form.campusCode}
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-surface-container text-[13px] font-mono text-light-on-surface-variant"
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
                disabled={!hasPermission('settings:update')}
                onChange={(e) => setForm({ ...form, [item.key]: e.target.checked })}
                className="mt-1 h-4 w-4 accent-[#005A5D]"
              />
              <span className="text-[13px] text-light-on-surface">{item.label}</span>
            </label>
          ))}

          <div className="pt-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
                Billing Approval Threshold (USD)
              </label>
              <input
                type="number"
                min={0}
                step={50}
                disabled={!hasPermission('settings:update')}
                value={form.billingApprovalThreshold}
                onChange={(e) =>
                  setForm({ ...form, billingApprovalThreshold: Number(e.target.value) || 0 })
                }
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px] font-mono tabular-nums"
              />
            </div>
            <div>
              <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
                Audit Retention (Days)
              </label>
              <input
                type="number"
                min={30}
                max={3650}
                disabled={!hasPermission('settings:update')}
                value={form.auditRetentionDays}
                onChange={(e) =>
                  setForm({ ...form, auditRetentionDays: Number(e.target.value) || 365 })
                }
                className="w-full px-3.5 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px] font-mono tabular-nums"
              />
            </div>
          </div>
        </section>

        <section className="bg-light-surface border border-light-outline-variant rounded-lg p-6 space-y-2">
          <h2 className="font-title text-[16px] font-semibold text-light-on-surface">
            Clinical Escalation Guardrail Policy
          </h2>
          <p className="text-[13px] text-light-on-surface-variant">
            Two-layer fail-closed clinical screening is enforced server-side across all incoming patient enquiries and cannot be disabled.
          </p>
        </section>

        {hasPermission('settings:update') && (
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[13px] font-medium cursor-pointer"
            >
              <Save className="w-4 h-4" />
              {saving ? 'Saving...' : 'Save Governance Settings'}
            </button>
          </div>
        )}
      </form>
    </WorkspaceLayout>
  );
};
