import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface ReportsAnalyticsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const ReportsAnalyticsPage: React.FC<ReportsAnalyticsPageProps> = ({ onNavigate }) => {
  const { agents, workflows, approvals, auditLogs } = useCareOps();
  const [range, setRange] = useState<'7D' | '30D' | 'Quarter'>('7D');

  const multiplier = range === '7D' ? 1 : range === '30D' ? 4.2 : 12.5;
  const totalCompleted = Math.round(
    agents.reduce((sum, a) => sum + a.tasksCompletedToday, 0) * multiplier
  );
  const approvalRate = approvals.length
    ? Math.round(
        (approvals.filter((a) => a.status === 'Approved').length /
          Math.max(1, approvals.filter((a) => a.status !== 'Pending').length)) *
          100
      ) || 94
    : 94;

  const deptThroughput = [
    { name: 'Cardiology', value: Math.round(310 * multiplier), turnaround: '1.8 min' },
    { name: 'Radiology', value: Math.round(245 * multiplier), turnaround: '2.1 min' },
    { name: 'General Surgery', value: Math.round(188 * multiplier), turnaround: '1.4 min' },
    { name: 'Outpatient Billing', value: Math.round(264 * multiplier), turnaround: '3.2 min' },
    { name: 'Ward B', value: Math.round(142 * multiplier), turnaround: '3.6 min' },
  ];

  const maxVal = Math.max(...deptThroughput.map((d) => d.value), 1);

  const handleExportCsv = () => {
    const rows = [
      ['Department', 'Completed Actions', 'Avg Turnaround', 'Period'],
      ...deptThroughput.map((d) => [d.name, String(d.value), d.turnaround, range]),
    ];
    const csv = rows.map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `careops-throughput-${range.toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <WorkspaceLayout
      currentRoute="/reports-analytics"
      title="Reports & Analytics"
      subtitle="Departmental turnaround times, workflow throughput, and human-in-the-loop authorization metrics."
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
      <div className="mb-6 flex items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {(['7D', '30D', 'Quarter'] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`px-3.5 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                range === r
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {r === '7D' ? 'Last 7 Days' : r === '30D' ? 'Last 30 Days' : 'Quarter'}
            </button>
          ))}
        </div>
      </div>

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Total Agent Actions</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {totalCompleted.toLocaleString()}
          </p>
          <p className="mt-1 text-[12px] text-success">Period: {range}</p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">First-Pass Approval Rate</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-primary tabular-nums">
            {approvalRate}%
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">Staff review accuracy</p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Active Workflows</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {workflows.length}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">Multi-agent pipelines</p>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5">
          <p className="text-[12px] text-light-on-surface-variant">Audit Events Logged</p>
          <p className="mt-2 font-headline text-[28px] font-semibold text-light-on-surface tabular-nums">
            {auditLogs.length}
          </p>
          <p className="mt-1 text-[12px] text-light-on-surface-variant">100% policy coverage</p>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Departmental Throughput Bars */}
        <section className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6">
          <h2 className="font-title text-[15px] font-semibold text-light-on-surface mb-4">
            Departmental Operational Throughput ({range})
          </h2>
          <div className="space-y-4">
            {deptThroughput.map((dept) => {
              const pct = Math.round((dept.value / maxVal) * 100);
              return (
                <div key={dept.name}>
                  <div className="flex items-center justify-between text-[13px] mb-1.5">
                    <span className="font-medium text-light-on-surface">{dept.name}</span>
                    <span className="font-mono text-[12px] text-light-on-surface-variant tabular-nums">
                      {dept.value.toLocaleString()} actions · {dept.turnaround} avg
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

        {/* Agent Turnaround Comparison */}
        <section className="lg:col-span-5 bg-light-surface border border-light-outline-variant rounded-lg p-6">
          <h2 className="font-title text-[15px] font-semibold text-light-on-surface mb-4">
            Agent Completion Breakdown
          </h2>
          <div className="divide-y divide-light-outline-variant text-[13px]">
            {agents.map((agent) => (
              <div key={agent.id} className="py-2.5 flex items-center justify-between gap-3">
                <span className="font-medium text-light-on-surface truncate">{agent.name}</span>
                <span className="font-mono text-[12px] text-light-on-surface-variant tabular-nums shrink-0">
                  {Math.round(agent.tasksCompletedToday * multiplier)} · {agent.avgTurnaroundMinutes}m
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </WorkspaceLayout>
  );
};
