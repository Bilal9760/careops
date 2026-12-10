import React, { useState } from 'react';
import {
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  FolderOpen,
  GitBranch,
  Inbox,
  LayoutDashboard,
  LineChart,
  LogOut,
  Menu,
  Network,
  Plug,
  ScrollText,
  Settings,
  X,
} from 'lucide-react';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';
import { BrandMark } from './BrandMark';

interface WorkspaceLayoutProps {
  currentRoute: RoutePath;
  title: string;
  subtitle?: string;
  onNavigate: (route: RoutePath) => void;
  primaryAction?: React.ReactNode;
  children: React.ReactNode;
}

interface NavGroup {
  label: string;
  items: Array<{
    route: RoutePath;
    label: string;
    icon: React.ReactNode;
    count?: number;
  }>;
}

export const WorkspaceLayout: React.FC<WorkspaceLayoutProps> = ({
  currentRoute,
  title,
  subtitle,
  onNavigate,
  primaryAction,
  children,
}) => {
  const {
    isAuthenticated,
    authLoading,
    dataLoading,
    errorBanner,
    clearError,
    currentUser,
    approvals,
    enquiries,
    tasks,
    agents,
    workflows,
    signOut,
  } = useCareOps();
  const [mobileOpen, setMobileOpen] = useState(false);

  const pendingApprovals = approvals.filter((a) => a.status === 'Pending').length;
  const openEnquiries = enquiries.filter((e) => e.status !== 'Sent').length;
  const openTasks = tasks.filter((t) => t.status === 'Pending' || t.status === 'In Progress').length;

  const navGroups: NavGroup[] = [
    {
      label: 'Operations',
      items: [
        { route: '/command-centre', label: 'Command Centre', icon: <LayoutDashboard className="w-4 h-4" /> },
        { route: '/agent-workspace', label: '8 AI Agents', icon: <Network className="w-4 h-4" /> },
        { route: '/workflow-studio', label: 'Workflow Studio', icon: <GitBranch className="w-4 h-4" /> },
        {
          route: '/approval-centre',
          label: 'Approval Centre',
          icon: <ClipboardCheck className="w-4 h-4" />,
          count: pendingApprovals,
        },
      ],
    },
    {
      label: 'Hospital Queues',
      items: [
        { route: '/appointments', label: 'Appointments', icon: <CalendarDays className="w-4 h-4" /> },
        {
          route: '/patient-enquiries',
          label: 'Patient Enquiries',
          icon: <Inbox className="w-4 h-4" />,
          count: openEnquiries,
        },
        { route: '/documents', label: 'Documents & Records', icon: <FolderOpen className="w-4 h-4" /> },
        {
          route: '/staff-tasks',
          label: 'Staff Tasks',
          icon: <CheckCircle2 className="w-4 h-4" />,
          count: openTasks,
        },
      ],
    },
    {
      label: 'Governance',
      items: [
        { route: '/reports-analytics', label: 'Reports & Analytics', icon: <LineChart className="w-4 h-4" /> },
        { route: '/audit-logs', label: 'Audit Logs', icon: <ScrollText className="w-4 h-4" /> },
        { route: '/integrations', label: 'Integrations', icon: <Plug className="w-4 h-4" /> },
        { route: '/settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
      ],
    },
  ];

  const handleNav = (route: RoutePath) => {
    onNavigate(route);
    setMobileOpen(false);
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-sidebar text-on-sidebar select-none">
      <div className="h-14 px-5 flex items-center justify-between border-b border-sidebar-border shrink-0">
        <button
          type="button"
          onClick={() => handleNav('/')}
          className="cursor-pointer focus-visible:outline-2 focus-visible:outline-[#81D4D8] rounded-sm"
        >
          <BrandMark size="sm" onDark />
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 text-sidebar-muted hover:text-on-sidebar cursor-pointer"
          aria-label="Close navigation menu"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav aria-label="Workspace Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {navGroups.map((group) => (
          <div key={group.label}>
            <p className="px-3 mb-1.5 text-[11px] font-semibold tracking-wide text-sidebar-muted">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active = currentRoute === item.route;
                return (
                  <button
                    key={item.route}
                    type="button"
                    onClick={() => handleNav(item.route)}
                    className={`w-full flex items-center justify-between gap-2.5 px-3 py-2 rounded-md text-[13px] font-medium transition-colors cursor-pointer ${
                      active
                        ? 'bg-sidebar-active text-[#81D4D8]'
                        : 'text-on-sidebar/90 hover:bg-sidebar-hover hover:text-on-sidebar'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <span className="shrink-0">{item.icon}</span>
                      <span className="truncate">{item.label}</span>
                    </span>
                    {typeof item.count === 'number' && item.count > 0 && (
                      <span
                        className={`text-[11px] font-mono tabular-nums shrink-0 ${
                          active ? 'text-[#81D4D8]' : 'text-sidebar-muted'
                        }`}
                      >
                        {item.count}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-3 border-t border-sidebar-border shrink-0">
        {currentUser ? (
          <div className="flex items-center justify-between gap-2 px-2 py-2 rounded-md bg-sidebar-hover/60">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="w-8 h-8 rounded-md bg-sidebar-active text-[#81D4D8] text-[12px] font-semibold flex items-center justify-center shrink-0">
                {currentUser.initials}
              </span>
              <div className="min-w-0">
                <p className="text-[12px] font-semibold text-on-sidebar truncate">{currentUser.name}</p>
                <p className="text-[11px] text-sidebar-muted truncate">{currentUser.department}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={async () => {
                await signOut();
                handleNav('/login');
              }}
              title="Sign Out"
              aria-label="Sign Out"
              className="p-1.5 text-sidebar-muted hover:text-on-sidebar rounded-md cursor-pointer shrink-0"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => handleNav('/login')}
            className="w-full py-2 px-3 rounded-md bg-sidebar-active text-[#81D4D8] text-[12px] font-semibold cursor-pointer"
          >
            Staff Sign In
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-light-background text-light-on-background">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-sidebar-border sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#0B1C30]/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative w-64 max-w-[80vw] h-full z-50">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Content Viewport */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 bg-light-surface border-b border-light-outline-variant px-4 lg:px-8 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 -ml-1 rounded-md text-light-on-surface-variant hover:bg-light-surface-container cursor-pointer"
              aria-label="Open navigation menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-[13px] min-w-0">
              <button
                type="button"
                onClick={() => onNavigate('/')}
                className="hidden sm:inline text-light-on-surface-variant hover:text-light-primary whitespace-nowrap shrink-0 cursor-pointer"
              >
                Northstar Medical Centre
              </button>
              <span className="hidden sm:inline text-light-outline" aria-hidden="true">/</span>
              <span className="font-semibold text-light-on-surface truncate">{title}</span>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            {primaryAction}
            <button
              type="button"
              onClick={() => onNavigate('/')}
              className="hidden sm:inline-flex items-center px-3 py-1.5 rounded-md border border-light-outline-variant text-[12px] font-medium text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Landing Page
            </button>
          </div>
        </header>

        <main className="flex-1 p-5 lg:p-8 max-w-[1320px] w-full mx-auto">
          <div className="mb-6 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <h1 className="font-headline text-[24px] font-semibold tracking-tight text-light-on-surface">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-1 text-[14px] text-light-on-surface-variant">{subtitle}</p>
              )}
            </div>
          </div>
          {errorBanner && (
            <div className="mb-5 px-4 py-3 rounded-md border border-light-error/30 bg-light-error/10 text-light-error text-[13px] flex items-center justify-between gap-3">
              <span>{errorBanner}</span>
              <button
                type="button"
                onClick={clearError}
                className="text-[12px] font-semibold underline shrink-0 cursor-pointer"
              >
                Dismiss
              </button>
            </div>
          )}
          {authLoading ? (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-10 text-center text-[14px] text-light-on-surface-variant">
              Verifying hospital staff session...
            </div>
          ) : !isAuthenticated ? (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-8 max-w-lg mx-auto text-center space-y-4">
              <h2 className="font-title text-[18px] font-semibold text-light-on-surface">
                Staff Authentication Required
              </h2>
              <p className="text-[13px] text-light-on-surface-variant">
                Sign in with your Supabase hospital staff credentials to view and authorize operational workflows.
              </p>
              <button
                type="button"
                onClick={() => onNavigate('/login')}
                className="px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium cursor-pointer"
              >
                Go to Staff Sign In
              </button>
            </div>
          ) : dataLoading && agents.length === 0 && workflows.length === 0 ? (
            <div className="bg-light-surface border border-light-outline-variant rounded-lg p-10 text-center text-[14px] text-light-on-surface-variant">
              Loading operational workspace from CareOps API...
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
};
