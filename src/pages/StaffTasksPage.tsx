import React, { useState } from 'react';
import { Check, Plus } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath, TaskPriority, TaskTeam } from '../types/careops';

interface StaffTasksPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const StaffTasksPage: React.FC<StaffTasksPageProps> = ({ onNavigate }) => {
  const { tasks, toggleTaskComplete, addStaffTask } = useCareOps();
  const [teamFilter, setTeamFilter] = useState<'All' | TaskTeam>('All');
  const [showAdd, setShowAdd] = useState(false);

  const [title, setTitle] = useState('');
  const [team, setTeam] = useState<TaskTeam>('Reception');
  const [assignee, setAssignee] = useState('David Okafor');
  const [priority, setPriority] = useState<TaskPriority>('Standard');
  const [dueTime, setDueTime] = useState('03:00 PM');

  const visibleTasks = tasks.filter((t) => (teamFilter === 'All' ? true : t.team === teamFilter));

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    addStaffTask({
      title: title.trim(),
      team,
      assignee,
      priority,
      dueTime,
      sourceAgent: 'Staff Coordinator',
      notes: 'Created manually in Staff Tasks queue.',
    });
    setTitle('');
    setShowAdd(false);
  };

  return (
    <WorkspaceLayout
      currentRoute="/staff-tasks"
      title="Staff Tasks"
      subtitle="Role-routed operational follow-ups across Reception, Cardiology, Billing, and Ward B teams."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => setShowAdd((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          Assign Task
        </button>
      }
    >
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
              placeholder="e.g., Confirm insurance card photo for morning intake"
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
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium shrink-0 cursor-pointer"
            >
              Create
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
          {visibleTasks.filter((t) => !t.completed).length} open · {visibleTasks.filter((t) => t.completed).length} completed
        </span>
      </div>

      <div className="bg-light-surface border border-light-outline-variant rounded-lg divide-y divide-light-outline-variant">
        {visibleTasks.map((task) => (
          <div
            key={task.id}
            className="p-4 sm:px-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-light-surface-container-low/60"
          >
            <div className="flex items-start gap-3.5 min-w-0">
              <button
                type="button"
                onClick={() => toggleTaskComplete(task.id)}
                aria-label={task.completed ? 'Mark task open' : 'Mark task complete'}
                className={`mt-0.5 w-5 h-5 rounded border flex items-center justify-center shrink-0 transition-colors cursor-pointer ${
                  task.completed
                    ? 'bg-light-primary border-light-primary text-white'
                    : 'border-light-outline bg-light-surface hover:border-light-primary'
                }`}
              >
                {task.completed && <Check className="w-3.5 h-3.5" />}
              </button>
              <div className="min-w-0">
                <p
                  className={`text-[14px] font-semibold ${
                    task.completed ? 'line-through text-light-outline' : 'text-light-on-surface'
                  }`}
                >
                  {task.title}
                </p>
                <p className="text-[12px] text-light-on-surface-variant mt-0.5">
                  {task.id} · {task.team} · Assignee: {task.assignee} · Source: {task.sourceAgent}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-4 shrink-0 pl-8 sm:pl-0 text-[12px]">
              <span
                className={`font-semibold ${
                  task.priority === 'High' ? 'text-light-error' : 'text-light-on-surface-variant'
                }`}
              >
                {task.priority}
              </span>
              <span className="font-mono text-light-on-surface-variant tabular-nums">{task.dueTime}</span>
            </div>
          </div>
        ))}
      </div>
    </WorkspaceLayout>
  );
};
