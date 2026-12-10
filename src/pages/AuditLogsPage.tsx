import React, { useState } from 'react';
import { Search } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface AuditLogsPageProps {
  onNavigate: (route: RoutePath) => void;
}

const ACTOR_LABEL_MAP: Record<string, string> = {
  ai_agent: 'AI Agent',
  staff_member: 'Staff Member',
  system_policy: 'System Policy',
};

export const AuditLogsPage: React.FC<AuditLogsPageProps> = ({ onNavigate }) => {
  const { auditLogs } = useCareOps();
  const [query, setQuery] = useState('');
  const [actorFilter, setActorFilter] = useState<'All' | 'ai_agent' | 'staff_member' | 'system_policy'>('All');

  const filtered = auditLogs.filter((entry) => {
    const matchesActor = actorFilter === 'All' ? true : entry.actorType === actorFilter;
    const q = query.trim().toLowerCase();
    const matchesQuery =
      !q ||
      entry.action.toLowerCase().includes(q) ||
      entry.actor.toLowerCase().includes(q) ||
      entry.target.toLowerCase().includes(q) ||
      entry.department.toLowerCase().includes(q) ||
      entry.details.toLowerCase().includes(q);
    return matchesActor && matchesQuery;
  });

  return (
    <WorkspaceLayout
      currentRoute="/audit-logs"
      title="Audit Logs"
      subtitle="Append-only operational ledger recording every AI agent proposal, clinical escalation, and staff authorization."
      onNavigate={onNavigate}
    >
      <div className="mb-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-light-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search actor, target, action, or department..."
            className="w-full pl-10 pr-4 py-2 rounded-md border border-light-outline-variant bg-light-surface text-[13px] focus:outline-none focus:border-light-primary"
          />
        </div>

        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {(['All', 'ai_agent', 'staff_member', 'system_policy'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setActorFilter(tab)}
              className={`px-3 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                actorFilter === tab
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {tab === 'All' ? 'All' : ACTOR_LABEL_MAP[tab]}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-light-surface border border-light-outline-variant rounded-lg overflow-hidden">
        {filtered.length === 0 ? (
          <div className="p-8 text-center text-[13px] text-light-on-surface-variant">
            No audit events match the current filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant bg-light-surface-container-low text-[12px] font-semibold text-light-on-surface-variant">
                  <th className="py-3 px-5">Time</th>
                  <th className="py-3 px-4">Actor</th>
                  <th className="py-3 px-4">Action &amp; Details</th>
                  <th className="py-3 px-4">Department</th>
                  <th className="py-3 px-5 text-right">Policy Check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-outline-variant text-[13px]">
                {filtered.map((log) => (
                  <tr key={log.id} className="hover:bg-light-surface-container-low/60 align-top">
                    <td className="py-3.5 px-5 font-mono text-[12px] text-light-on-surface-variant tabular-nums whitespace-nowrap">
                      <div>{log.timestamp}</div>
                      <div className="text-[11px] text-light-outline">{log.id.slice(0, 8)}</div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <div className="font-semibold text-light-on-surface">{log.actor}</div>
                      <div className="text-[11px] text-light-on-surface-variant">
                        {ACTOR_LABEL_MAP[log.actorType] || log.actorType}
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-light-on-surface">{log.action}</div>
                      <div className="text-[12px] font-mono text-light-primary mt-0.5">{log.target}</div>
                      <div className="text-[12px] text-light-on-surface-variant mt-1 leading-relaxed">
                        {log.details}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-light-on-surface-variant whitespace-nowrap">
                      {log.department}
                    </td>
                    <td className="py-3.5 px-5 text-right whitespace-nowrap">
                      <span
                        className={`text-[12px] font-semibold ${
                          log.policyCheck === 'Passed'
                            ? 'text-success'
                            : log.policyCheck === 'Escalated'
                              ? 'text-light-error'
                              : 'text-warning'
                        }`}
                      >
                        {log.policyCheck}
                      </span>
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
