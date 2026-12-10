import React, { useState } from 'react';
import { Plus } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath, TaskPriority, TaskStatus, TaskTeam } from '../types/careops';

interface StaffTasksPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const StaffTasksPage: React.FC<StaffTasksPageProps> = ({ onNavigate }) => {
  const { tasks, hasPermission, updateTaskStatus, addStaffTask } = useCareOps();
  const [teamFilter, setTeamFilter] = useState<'All' | TaskTeam>('All');
  const [showAdd, setShowAdd] = useState(false);

  const [title, setTitle] = useState('');
  const [team, setTeam] = useState<TaskTeam>('Reception');
  const [priority, setPriority] = useState<TaskPriority>('Standard');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const visibleTasks = tasks.filter((t) => (teamFilter === 'All' ? true : t.team === teamFilter));

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await addStaffTask({
        title: title.trim(),
        team,
        priority,
        notes: 'Created in Staff Tasks queue.',
      });
      setTitle('');
      setShowAdd(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to create task.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (
    taskId: string,
    nextStatus: TaskStatus,
    currentStatus: TaskStatus
  ) => {
    if (nextStatus === currentStatus) return;
    setErrorMsg(null);
    try {
      await updateTaskStatus(taskId, nextStatus, currentStatus);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update task status.');
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/staff-tasks"
      title="Staff Tasks"
      subtitle="Role-routed operational follow-ups with explicit status transitions and audit tracking."
      onNavigate={onNavigate}
      primaryAction={
        hasPermission('tasks:create') ? (
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Assign Task
          </button>
        ) : undefined
      }
    >
      {errorMsg && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px]">
          {errorMsg}
        </div>
      )}

      {showAdd && (
        <form
          onSubmit={handleAdd}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
        >
          <div className="sm:col-span-2">
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Task Description</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Confirm referral registration details with patient"
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Team</label>
            <select
              value={team}
              onChange={(e) => setTeam(e.target.value as TaskTeam)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>Reception</option>
              <option>Cardiology</option>
              <option>Radiology</option>
              <option>General Surgery</option>
              <option>Billing</option>
              <option>Ward B</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value as TaskPriority)}
              className="flex-1 px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>High</option>
              <option>Standard</option>
              <option>Low</option>
            </select>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium disabled:opacity-50 shrink-0 cursor-pointer"
            >
              {submitting ? 'Saving...' : 'Create'}
            </button>
          </div>
        </form>
      )}

      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex items-center gap-1 p-1 bg-light-surface-container border border-light-outline-variant rounded-lg">
          {(['All', 'Reception', 'Cardiology', 'Billing', 'Ward B'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setTeamFilter(tab)}
              className={`px-3 py-1.5 rounded-md text-[12px] font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                teamFilter === tab
                  ? 'bg-light-surface text-light-on-surface shadow-sm'
                  : 'text-light-on-surface-variant hover:text-light-on-surface'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
        <span className="text-[12px] text-light-on-surface-variant tabular-nums">
          {visibleTasks.filter((t) => t.status === 'Pending' || t.status === 'In Progress').length} open ·{' '}
          {visibleTasks.filter((t) => t.status === 'Completed').length} completed
        </span>
      </div>

      <div className="bg-light-surface border border-light-outline-variant rounded-lg divide-y divide-light-outline-variant">
        {visibleTasks.length === 0 ? (
          <div className="p-8 text-center text-[13px] text-light-on-surface-variant">
            No tasks match this filter.
          </div>
        ) : (
          visibleTasks.map((task) => {
            const isTerminal = task.status === 'Completed' || task.status === 'Cancelled';
            return (
              <div
                key={task.id}
                className="p-4 sm:px-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-light-surface-container-low/60"
              >
                <div className="min-w-0">
                  <p
                    className={`text-[14px] font-semibold ${
                      task.status === 'Completed'
                        ? 'line-through text-light-outline'
                        : 'text-light-on-surface'
                    }`}
                  >
                    {task.title}
                  </p>
                  <p className="text-[12px] text-light-on-surface-variant mt-0.5">
                    {task.id.slice(0, 8)} · {task.team} · Assignee: {task.assignee} · Source: {task.sourceAgent}
                  </p>
                </div>

                <div className="flex items-center gap-3 shrink-0 text-[12px]">
                  <span
                    className={`font-semibold ${
                      task.priority === 'High' ? 'text-light-error' : 'text-light-on-surface-variant'
                    }`}
                  >
                    {task.priority}
                  </span>
                  <select
                    aria-label={`Status for ${task.title}`}
                    disabled={isTerminal || !hasPermission('tasks:update_status')}
                    value={task.status}
                    onChange={(e) =>
                      handleStatusChange(task.id, e.target.value as TaskStatus, task.status)
                    }
                    className="px-2.5 py-1.5 rounded-md border border-light-outline-variant bg-light-background text-[12px] font-medium disabled:opacity-60"
                  >
                    <option value="Pending">Pending</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Completed">Completed</option>
                    <option value="Cancelled">Cancelled</option>
                  </select>
                </div>
              </div>
            );
          })
        )}
      </div>
    </WorkspaceLayout>
  );
};
