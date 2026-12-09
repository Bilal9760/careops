import React, { useState } from 'react';
import { CalendarDays, Check, Plus } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface AppointmentsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const AppointmentsPage: React.FC<AppointmentsPageProps> = ({ onNavigate }) => {
  const { appointments, confirmAppointment, addAppointment } = useCareOps();
  const [deptFilter, setDeptFilter] = useState<string>('All');
  const [showModal, setShowModal] = useState(false);

  const [patientName, setPatientName] = useState('');
  const [department, setDepartment] = useState('Cardiology');
  const [clinician, setClinician] = useState('Dr. Priya Nair');
  const [date, setDate] = useState('Dec 12, 2026');
  const [timeSlot, setTimeSlot] = useState('14:00 – 14:30');
  const [visitType, setVisitType] = useState('Outpatient Consultation');

  const departments = ['All', 'Cardiology', 'Radiology', 'General Surgery'];
  const filtered = appointments.filter((a) => (deptFilter === 'All' ? true : a.department === deptFilter));

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientName.trim()) return;
    addAppointment({
      patientName: patientName.trim(),
      mrn: `MRN-${Math.floor(10000 + Math.random() * 89999)}`,
      department,
      clinician,
      date,
      timeSlot,
      visitType,
      status: 'Confirmed',
      matchedByAgent: false,
      notes: 'Scheduled directly by hospital coordinator.',
    });
    setPatientName('');
    setShowModal(false);
  };

  return (
    <WorkspaceLayout
      currentRoute="/appointments"
      title="Appointments"
      subtitle="Departmental scheduling, provisional AI slot matching, and clinician calendar coordination."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => setShowModal((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Schedule Slot
        </button>
      }
    >
      {showModal && (
        <form
          onSubmit={handleAdd}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
        >
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Patient Full Name</label>
            <input
              type="text"
              required
              value={patientName}
              onChange={(e) => setPatientName(e.target.value)}
              placeholder="e.g., Jordan Patel"
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Department</label>
            <select
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>Cardiology</option>
              <option>Radiology</option>
              <option>General Surgery</option>
            </select>
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Clinician</label>
            <input
              type="text"
              value={clinician}
              onChange={(e) => setClinician(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Date</label>
            <input
              type="text"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Time Slot</label>
            <input
              type="text"
              value={timeSlot}
              onChange={(e) => setTimeSlot(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Visit Type</label>
            <input
              type="text"
              value={visitType}
              onChange={(e) => setVisitType(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3 flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setShowModal(false)}
              className="px-4 py-2 rounded-md border border-light-outline-variant text-[13px] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium cursor-pointer"
            >
              Confirm Booking
            </button>
          </div>
        </form>
      )}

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
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant bg-light-surface-container-low text-[12px] font-semibold text-light-on-surface-variant">
                <th className="py-3 px-5">Patient</th>
                <th className="py-3 px-4">Department &amp; Clinician</th>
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
                    <p className="font-semibold text-light-on-surface">{apt.patientName}</p>
                    <p className="text-[12px] font-mono text-light-on-surface-variant">{apt.mrn}</p>
                  </td>
                  <td className="py-3.5 px-4">
                    <p className="font-medium text-light-on-surface">{apt.department}</p>
                    <p className="text-[12px] text-light-on-surface-variant">{apt.clinician}</p>
                  </td>
                  <td className="py-3.5 px-4 font-mono tabular-nums text-[12px]">
                    <p className="text-light-on-surface">{apt.date}</p>
                    <p className="text-light-on-surface-variant">{apt.timeSlot}</p>
                  </td>
                  <td className="py-3.5 px-4 text-light-on-surface-variant">{apt.visitType}</td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`text-[12px] font-semibold ${
                        apt.status === 'Confirmed' || apt.status === 'Checked In'
                          ? 'text-success'
                          : 'text-warning'
                      }`}
                    >
                      {apt.status}
                    </span>
                  </td>
                  <td className="py-3.5 px-5 text-right">
                    {apt.status === 'Provisional AI Match' ? (
                      <button
                        type="button"
                        onClick={() => confirmAppointment(apt.id)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md bg-light-primary text-light-on-primary text-[12px] font-medium hover:bg-[#00494B] cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Confirm Slot
                      </button>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[12px] text-light-on-surface-variant">
                        <CalendarDays className="w-3.5 h-3.5" />
                        Scheduled
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </WorkspaceLayout>
  );
};
