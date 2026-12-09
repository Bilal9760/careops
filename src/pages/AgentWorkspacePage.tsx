import React, { useState } from 'react';
import { Bot, Pause, Play, ShieldAlert } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { CareAgent, RoutePath } from '../types/careops';

interface AgentWorkspacePageProps {
  onNavigate: (route: RoutePath) => void;
}

export const AgentWorkspacePage: React.FC<AgentWorkspacePageProps> = ({ onNavigate }) => {
  const { agents, toggleAgentStatus, runCommandWorkflow } = useCareOps();
  const [selectedAgentId, setSelectedAgentId] = useState<string>(agents[0]?.id || 'agent-comm');
  const [statusFilter, setStatusFilter] = useState<'All' | 'Active' | 'Paused' | 'Reviewing'>('All');
  const [dispatchNotice, setDispatchNotice] = useState<string | null>(null);

  const filteredAgents = agents.filter((a) => (statusFilter === 'All' ? true : a.status === statusFilter));
  const selectedAgent: CareAgent = agents.find((a) => a.id === selectedAgentId) || agents[0];

  const handleDispatchFromAgent = (agent: CareAgent) => {
    const res = runCommandWorkflow(`${agent.name}: Run ${agent.role.toLowerCase()} check`);
    setDispatchNotice(`${agent.name} initiated ${res.workflowId} (${res.approvalId} queued).`);
  };

  return (
    <WorkspaceLayout
      currentRoute="/agent-workspace"
      title="8 Specialized AI Agents"
      subtitle="Monitor agent operational scope, safety guardrails, and daily throughput across Northstar Medical Centre."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => onNavigate('/workflow-studio')}
          className="px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          Open Workflow Studio
        </button>
      }
    >
      {/* Filter Segmented Bar */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {(['All', 'Active', 'Reviewing', 'Paused'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`px-3 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                statusFilter === tab
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        {dispatchNotice && (
          <div className="text-[12px] font-medium text-light-primary bg-light-primary-container px-3.5 py-2 rounded-md">
            {dispatchNotice}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* 8 Agents Grid */}
        <div className="lg:col-span-8 grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredAgents.map((agent) => {
            const isSelected = agent.id === selectedAgent.id;
            const statusTextClass =
              agent.status === 'Active'
                ? 'text-success'
                : agent.status === 'Reviewing'
                  ? 'text-warning'
                  : 'text-light-outline';

            return (
              <div
                key={agent.id}
                onClick={() => setSelectedAgentId(agent.id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') setSelectedAgentId(agent.id);
                }}
                className={`text-left bg-light-surface border rounded-lg p-5 transition-colors cursor-pointer flex flex-col justify-between gap-4 ${
                  isSelected
                    ? 'border-light-primary ring-1 ring-light-primary/20'
                    : 'border-light-outline-variant hover:border-light-primary/60'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="w-9 h-9 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center shrink-0">
                        <Bot className="w-[18px] h-[18px]" />
                      </span>
                      <div className="min-w-0">
                        <h2 className="font-title text-[15px] font-semibold text-light-on-surface truncate">
                          {agent.name}
                        </h2>
                        <p className="text-[12px] text-light-on-surface-variant truncate">{agent.role}</p>
                      </div>
                    </div>
                    <span className={`text-[12px] font-semibold shrink-0 ${statusTextClass}`}>
                      {agent.status}
                    </span>
                  </div>

                  <p className="mt-3 text-[13px] text-light-on-surface-variant leading-relaxed">
                    {agent.lastAction}
                  </p>
                </div>

                <div className="pt-3 border-t border-light-outline-variant flex items-center justify-between text-[12px] text-light-on-surface-variant">
                  <span className="tabular-nums font-medium text-light-on-surface">
                    {agent.tasksCompletedToday} tasks · {agent.avgTurnaroundMinutes}m avg
                  </span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleAgentStatus(agent.id);
                    }}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-light-outline-variant hover:border-light-primary text-[12px] font-medium text-light-on-surface bg-light-background cursor-pointer"
                  >
                    {agent.status === 'Paused' ? (
                      <>
                        <Play className="w-3 h-3" /> Resume
                      </>
                    ) : (
                      <>
                        <Pause className="w-3 h-3" /> Pause
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {/* Selected Agent Inspector */}
        <aside className="lg:col-span-4 bg-light-surface border border-light-outline-variant rounded-lg p-6 h-fit sticky top-20">
          <div className="flex items-center gap-3">
            <span className="w-10 h-10 rounded-md bg-sidebar text-[#81D4D8] flex items-center justify-center shrink-0">
              <Bot className="w-5 h-5" />
            </span>
            <div>
              <h3 className="font-title text-[16px] font-semibold text-light-on-surface">
                {selectedAgent.name}
              </h3>
              <p className="text-[12px] text-light-on-surface-variant">{selectedAgent.departmentScope}</p>
            </div>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-3 py-4 border-y border-light-outline-variant">
            <div>
              <p className="text-[11px] text-light-on-surface-variant">Completed Today</p>
              <p className="mt-1 font-headline text-[20px] font-semibold text-light-on-surface tabular-nums">
                {selectedAgent.tasksCompletedToday}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-light-on-surface-variant">Avg Turnaround</p>
              <p className="mt-1 font-headline text-[20px] font-semibold text-light-on-surface tabular-nums">
                {selectedAgent.avgTurnaroundMinutes} min
              </p>
            </div>
          </div>

          <div className="mt-4">
            <p className="text-[12px] font-semibold text-light-on-surface flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-light-primary" />
              Operational Guardrail
            </p>
            <p className="mt-1.5 text-[13px] text-light-on-surface-variant leading-relaxed">
              {selectedAgent.guardrailRule}
            </p>
          </div>

          <div className="mt-5">
            <p className="text-[12px] font-semibold text-light-on-surface">Scoped Capabilities</p>
            <ul className="mt-2 space-y-1.5 text-[13px] text-light-on-surface-variant">
              {selectedAgent.capabilities.map((cap) => (
                <li key={cap} className="flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-light-primary shrink-0" aria-hidden="true" />
                  <span>{cap}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-6 flex flex-col gap-2.5">
            <button
              type="button"
              onClick={() => handleDispatchFromAgent(selectedAgent)}
              className="w-full py-2 px-4 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium transition-colors cursor-pointer"
            >
              Run Operational Check
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/audit-logs')}
              className="w-full py-2 px-4 rounded-md border border-light-outline-variant hover:bg-light-surface-container text-[13px] font-medium text-light-on-surface transition-colors cursor-pointer"
            >
              View Agent Audit Logs
            </button>
          </div>
        </aside>
      </div>
    </WorkspaceLayout>
  );
};
