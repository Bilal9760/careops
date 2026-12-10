import React, { useState } from 'react';
import { CalendarDays, Check, Search } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { AvailabilitySlot, RoutePath } from '../types/careops';

interface AppointmentsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const AppointmentsPage: React.FC<AppointmentsPageProps> = ({ onNavigate }) => {
  const {
    appointments,
    approvals,
    hasPermission,
    checkAvailability,
    confirmAppointment,
  } = useCareOps();
  const [deptFilter, setDeptFilter] = useState<string>('All');
  const [availDept, setAvailDept] = useState('Cardiology');
  const [availDate, setAvailDate] = useState(
    new Date(Date.now() + 86400000).toISOString().slice(0, 10)
  );
  const [slots, setSlots] = useState<AvailabilitySlot[] | null>(null);
  const [checking, setChecking] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  const departments = ['All', 'Cardiology', 'Radiology', 'General Surgery'];
  const filtered = appointments.filter((a) =>
    deptFilter === 'All' ? true : a.department === deptFilter
  );

  const handleCheckAvailability = async (e: React.FormEvent) => {
    e.preventDefault();
    setChecking(true);
    setActionError(null);
    try {
      const found = await checkAvailability(availDept, availDate);
      setSlots(found);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to check availability.');
    } finally {
      setChecking(false);
    }
  };

  const handleConfirm = async (appointmentId: string) => {
    setActionError(null);
    setActionNotice(null);
    const matchingApproved = approvals.find(
      (a) =>
        a.status === 'Approved' &&
        a.actionType === 'confirm_appointment' &&
        a.linkedRecordId === appointmentId
    );
    try {
      await confirmAppointment(appointmentId, matchingApproved?.id);
      setActionNotice(`Confirmed appointment ${appointmentId.slice(0, 8)}.`);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Confirmation blocked by policy.');
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/appointments"
      title="Appointments"
      subtitle="Deterministic clinician schedule availability, provisional AI holds, and approval-enforced booking confirmation."
      onNavigate={onNavigate}
    >
      {actionNotice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
          {actionNotice}
        </div>
      )}
      {actionError && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px]">
          {actionError}
        </div>
      )}

      {/* Deterministic Availability Lookup */}
      <section className="mb-6 bg-light-surface border border-light-outline-variant rounded-lg p-5">
        <h2 className="font-title text-[15px] font-semibold text-light-on-surface mb-3">
          Check Deterministic Clinician Availability
        </h2>
        <form onSubmit={handleCheckAvailability} className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
              Department
            </label>
            <select
              value={availDept}
              onChange={(e) => setAvailDept(e.target.value)}
              className="px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>Cardiology</option>
              <option>Radiology</option>
              <option>General Surgery</option>
            </select>
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">
              Date
            </label>
            <input
              type="date"
              value={availDate}
              onChange={(e) => setAvailDate(e.target.value)}
              className="px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <button
            type="submit"
            disabled={checking}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[13px] font-medium cursor-pointer"
          >
            <Search className="w-4 h-4" />
            {checking ? 'Checking...' : 'Find Open Slots'}
          </button>
        </form>

        {slots !== null && (
          <div className="mt-4">
            {slots.length === 0 ? (
              <p className="text-[13px] text-light-on-surface-variant">
                No open slots available for {availDept} on {availDate}.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {slots.slice(0, 8).map((slot) => (
                  <div
                    key={`${slot.clinicianId}-${slot.startAtUtc}`}
                    className="px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[12px]"
                  >
                    <p className="font-semibold text-light-on-surface">{slot.clinicianName}</p>
                    <p className="font-mono text-light-primary">
                      {slot.localDate} · {slot.localTimeRange} ({slot.localTimezone})
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {departments.map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDeptFilter(d)}
              className={`px-3 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                deptFilter === d
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {d}
            </button>
          ))}
        </div>
        <span className="text-[12px] text-light-on-surface-variant tabular-nums">
          {filtered.length} appointments shown
        </span>
      </div>

      <div className="bg-light-surface border border-light-outline-variant rounded-lg overflow-hidden">
        {filtered.length === 0 ? (
          <div className="p-8 text-center text-[13px] text-light-on-surface-variant">
            No appointments scheduled in this filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant bg-light-surface-container-low text-[12px] font-semibold text-light-on-surface-variant">
                  <th className="py-3 px-5">Appointment</th>
                  <th className="py-3 px-4">Department</th>
                  <th className="py-3 px-4">Date &amp; Slot</th>
                  <th className="py-3 px-4">Visit Type</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant text-[13px]">
                {filtered.map((apt) => (
                  <tr key={apt.id} className="hover:bg-light-surface-container-low/60">
                    <td className="py-3.5 px-5">
                      <p className="font-mono text-[12px] font-semibold text-light-primary">
                        {apt.id.slice(0, 8)}
                      </p>
                      <p className="text-[12px] text-light-on-surface-variant truncate max-w-[220px]">
                        {apt.notes || 'Scheduled slot'}
                      </p>
                    </td>
                    <td className="py-3.5 px-4">
                      <p className="font-medium text-light-on-surface">{apt.department}</p>
                    </td>
                    <td className="py-3.5 px-4 font-mono tabular-nums text-[12px]">
                      <p className="text-light-on-surface">{apt.date}</p>
                      <p className="text-light-on-surface-variant">
                        {apt.timeSlot} ({apt.localTimezone})
                      </p>
                    </td>
                    <td className="py-3.5 px-4 text-light-on-surface-variant">{apt.visitType}</td>
                    <td className="py-3.5 px-4">
                      <span
                        className={`text-[12px] font-semibold ${
                          apt.status === 'Confirmed' || apt.status === 'Checked In'
                            ? 'text-success'
                            : apt.status === 'Cancelled' || apt.status === 'Expired'
                              ? 'text-light-error'
                              : 'text-warning'
                        }`}
                      >
                        {apt.status}
                      </span>
                    </td>
                    <td className="py-3.5 px-5 text-right">
                      {apt.status === 'Provisional AI Match' && hasPermission('appointments:confirm') ? (
                        <button
                          type="button"
                          onClick={() => handleConfirm(apt.id)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary text-[12px] font-medium hover:bg-[#00494B] cursor-pointer"
                        >
                          <Check className="w-3.5 h-3.5" />
                          Confirm Slot
                        </button>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[12px] text-light-on-surface-variant">
                          <CalendarDays className="w-3.5 h-3.5" />
                          {apt.status}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </WorkspaceLayout>
  );
};
