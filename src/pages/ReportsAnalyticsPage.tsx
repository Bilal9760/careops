import React from 'react';
import { Download } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface ReportsAnalyticsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const ReportsAnalyticsPage: React.FC<ReportsAnalyticsPageProps> = ({ onNavigate }) => {
  const { analytics, workflows, appointments, tasks, auditLogs } = useCareOps();

  const totalWf = analytics?.totalWorkflows ?? workflows.length;
  const completedWf = analytics?.completedWorkflows ?? workflows.filter((w) => w.status === 'Completed').length;
  const successRate = totalWf > 0 ? Math.round((completedWf / totalWf) * 100) : 0;

  const deptNames = Array.from(
    new Set([
      'Cardiology',
      'Radiology',
      'General Surgery',
      ...workflows.map((w) => w.department),
      ...tasks.map((t) => t.team),
    ])
  );

  const deptRows = deptNames.map((name) => ({
    name,
    workflowsCount: workflows.filter((w) => w.department === name).length,
    confirmedAppts: appointments.filter((a) => a.department === name && a.status === 'Confirmed').length,
    openTasks: tasks.filter(
      (t) => t.team === name && (t.status === 'Pending' || t.status === 'In Progress')
    ).length,
  }));

  const maxCount = Math.max(...deptRows.map((d) => d.workflowsCount + d.openTasks + d.confirmedAppts), 1);

  const handleExportCsv = () => {
    const rows = [
      ['Department', 'Workflows', 'Confirmed Appointments', 'Open Tasks'],
      ...deptRows.map((d) => [
        d.name,
        String(d.workflowsCount),
        String(d.confirmedAppts),
        String(d.openTasks),
      ]),
    ];
    const csv = rows.map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'careops-verified-analytics.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <WorkspaceLayout
      currentRoute="/reports-analytics"
      title="Reports & Analytics"
      subtitle="Verified operational metrics computed strictly from PostgreSQL workflow, appointment, task, and audit records."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={handleExportCsv}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Download className="w-4 h-4" />
          Download CSV
        </button>
      }
    >
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Completed Workflows</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {completedWf} / {totalWf}
          </p>
          <p className="mt-1 text-[12px] text-success">{successRate}% completion rate</p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Pending Approvals</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-primary tabular-nums">
            {analytics?.pendingApprovals ?? 0}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">
            {analytics?.waitingForApprovalWorkflows ?? 0} paused workflows
          </p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Confirmed Appointments</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {analytics?.confirmedAppointments ?? 0}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">
            {analytics?.provisionalAppointments ?? 0} provisional holds
          </p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Audit Events Logged</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {auditLogs.length}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">
            {analytics?.escalatedEnquiries ?? 0} clinical escalations
          </p>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6">
          <h2 className="font-title text-[15px] font-semibold text-light-on-surface mb-4">
            Departmental Operational Workload (Verified Records)
          </h2>
          <div className="space-y-4">
            {deptRows.map((dept) => {
              const total = dept.workflowsCount + dept.openTasks + dept.confirmedAppts;
              const pct = Math.round((total / maxCount) * 100);
              return (
                <div key={dept.name}>
                  <div className="flex items-center justify-between text-[13px] mb-1.5">
                    <span className="font-medium text-light-on-surface">{dept.name}</span>
                    <span className="font-mono text-[12px] text-light-on-surface-variant tabular-nums">
                      {dept.workflowsCount} flows · {dept.confirmedAppts} confirmed · {dept.openTasks} open tasks
                    </span>
                  </div>
                  <div className="h-2.5 w-full bg-light-surface-container rounded-full overflow-hidden">
                    <div
                      className="h-full bg-light-primary rounded-full transition-all"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="lg:col-span-5 bg-light-surface border border-light-outline-variant rounded-lg p-6">
          <h2 className="font-title text-[15px] font-semibold text-light-on-surface mb-4">
            Operational Bottlenecks &amp; Review Queues
          </h2>
          <div className="divide-y divide-light-outline-variant text-[13px]">
            <div className="py-3 flex items-center justify-between">
              <span className="text-light-on-surface-variant">Documents Needing Review</span>
              <span className="font-mono font-semibold text-light-on-surface tabular-nums">
                {analytics?.documentsNeedingReview ?? 0}
              </span>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-light-on-surface-variant">Open Staff Tasks</span>
              <span className="font-mono font-semibold text-light-on-surface tabular-nums">
                {analytics?.openTasks ?? 0}
              </span>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-light-on-surface-variant">Failed Workflows</span>
              <span className="font-mono font-semibold text-light-error tabular-nums">
                {analytics?.failedWorkflows ?? 0}
              </span>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-light-on-surface-variant">Clinical Escalations</span>
              <span className="font-mono font-semibold text-warning tabular-nums">
                {analytics?.escalatedEnquiries ?? 0}
              </span>
            </div>
          </div>
        </section>
      </div>
    </WorkspaceLayout>
  );
};
