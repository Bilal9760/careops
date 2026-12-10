import React, { useState } from 'react';
import {
  BarChart3,
  Bot,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  FolderOpen,
  GitBranch,
  Inbox,
  LayoutDashboard,
  LineChart,
  Network,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface LandingPageProps {
  onNavigate: (route: RoutePath) => void;
}

const HERO_IMAGE_URL =
  'https://lh3.googleusercontent.com/aida/ALJJyrDwwEdhzNfmCUXUGi_bD84kJL1eShydUiBwJ7h1em--uu5MwQNBRmcfowu3J-ThSyJ9voDIt41gdND21RQ_yxeAVa_K9Z1QgTngg6eCmMVFLEMsUS3Pwpca5-kNta3akiwD50sUOAzviflxCvw-eNaJ7XHXm6MdoVBIv-PZJS7vNsvaFpt5d2KIZWHOYYmNzdhAk2GUDszWXuUmw3lWmDd4sZBw1SVH_-TdTU2R0_sIzX9qOWlz5skZC18OAXWW';

export const LandingPage: React.FC<LandingPageProps> = ({ onNavigate }) => {
  const { agents, approvals, workflows, appointments, enquiries, documents, tasks } = useCareOps();
  const [heroImgFailed, setHeroImgFailed] = useState(false);

  const activeAgentsCount = agents.filter((a) => a.status !== 'Paused').length;
  const pendingApprovalsCount = approvals.filter((a) => a.status === 'Pending').length;
  const openTasksCount = tasks.filter((t) => !t.completed).length;

  const scrollToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  const suiteItems: Array<{
    route: RoutePath;
    title: string;
    description: string;
    meta: string;
    icon: React.ReactNode;
  }> = [
    {
      route: '/command-centre',
      title: 'Command Centre',
      description: 'Live operational KPIs, natural-language workflow console, and departmental status.',
      meta: `${workflows.length} active flows`,
      icon: <LayoutDashboard className="w-[18px] h-[18px]" />,
    },
    {
      route: '/agent-workspace',
      title: '8 Specialized AI Agents',
      description: 'Communication, Appointment, Documentation, Finance, Discharge, Staff, Reporting & Support.',
      meta: `${activeAgentsCount} active now`,
      icon: <Network className="w-[18px] h-[18px]" />,
    },
    {
      route: '/workflow-studio',
      title: 'Workflow Studio',
      description: 'Visual step-by-step agent handoffs, live task progression, and workflow creation.',
      meta: `${workflows.filter((w) => w.status === 'Waiting for Approval').length} awaiting gate`,
      icon: <GitBranch className="w-[18px] h-[18px]" />,
    },
    {
      route: '/approval-centre',
      title: 'Approval Centre',
      description: 'Human-in-the-loop review panels before bookings, invoices, or communications execute.',
      meta: `${pendingApprovalsCount} pending review`,
      icon: <ClipboardCheck className="w-[18px] h-[18px]" />,
    },
    {
      route: '/appointments',
      title: 'Appointments',
      description: 'Departmental scheduling, provisional AI slot matching, and clinician calendar coordination.',
      meta: `${appointments.length} scheduled`,
      icon: <CalendarDays className="w-[18px] h-[18px]" />,
    },
    {
      route: '/patient-enquiries',
      title: 'Patient Enquiries',
      description: 'Non-clinical intake triage, clinical escalation guardrails, and staff-approved replies.',
      meta: `${enquiries.filter((e) => e.status !== 'Sent').length} open enquiries`,
      icon: <Inbox className="w-[18px] h-[18px]" />,
    },
    {
      route: '/documents',
      title: 'Documents & Records',
      description: 'Automated extraction from intake forms, referrals, and administrative packets.',
      meta: `${documents.length} packets indexed`,
      icon: <FolderOpen className="w-[18px] h-[18px]" />,
    },
    {
      route: '/staff-tasks',
      title: 'Staff Tasks',
      description: 'Role-routed operational follow-ups for Reception, Cardiology, Billing, and Ward teams.',
      meta: `${openTasksCount} open tasks`,
      icon: <CheckCircle2 className="w-[18px] h-[18px]" />,
    },
    {
      route: '/reports-analytics',
      title: 'Reports, Audit & Governance',
      description: 'Throughput analytics, immutable audit logs, EHR integrations, and workspace settings.',
      meta: 'Full audit trail',
      icon: <LineChart className="w-[18px] h-[18px]" />,
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-light-background text-light-on-background">
      {/* Top Navigation Bar — 3-Zone Contract */}
      <header className="bg-light-surface border-b border-light-outline-variant sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-6 lg:px-10 h-16 flex items-center justify-between gap-8">
          <button
            type="button"
            onClick={() => onNavigate('/')}
            className="text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-light-primary rounded-sm cursor-pointer"
          >
            <BrandMark />
          </button>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-7 text-[14px] font-medium text-light-on-surface-variant">
            <button
              type="button"
              onClick={() => scrollToSection('features')}
              className="hover:text-light-primary hover:underline underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Capabilities
            </button>
            <button
              type="button"
              onClick={() => scrollToSection('solutions')}
              className="hover:text-light-primary hover:underline underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Workspace
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/agent-workspace')}
              className="hover:text-light-primary hover:underline underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              AI Agents
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/workflow-studio')}
              className="hover:text-light-primary hover:underline underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Workflows
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/approval-centre')}
              className="hover:text-light-primary hover:underline underline-offset-4 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Approvals
            </button>
          </nav>

          <button
            type="button"
            onClick={() => onNavigate('/login')}
            className="inline-flex items-center justify-center px-5 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[14px] font-medium shadow-sm transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            Staff Sign In
          </button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-light-surface-container-low border-b border-light-outline-variant">
        {!heroImgFailed ? (
          <img
            src={HERO_IMAGE_URL}
            alt="Hospital operations and administrative leadership team"
            referrerPolicy="no-referrer"
            onError={() => setHeroImgFailed(true)}
            className="absolute inset-0 w-full h-full object-cover object-right pointer-events-none"
          />
        ) : (
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-br from-[#E6F4F4] via-[#EFF3F8] to-[#D9E6EC]"
          />
        )}

        {/* Soft Light-Surface Readability Scrim */}
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            background:
              'linear-gradient(90deg, rgba(248,250,252,0.97) 0%, rgba(241,245,249,0.90) 45%, rgba(241,245,249,0.28) 75%, rgba(15,23,42,0.06) 100%)',
          }}
          aria-hidden="true"
        />

        <div className="relative z-10 max-w-7xl mx-auto px-6 lg:px-10 py-14 lg:py-20 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          {/* Left Content Column */}
          <div className="lg:col-span-6 flex flex-col items-start">
            <p className="text-[12px] font-semibold tracking-wide text-light-primary mb-3">
              Northstar Medical Centre · Enterprise Operations
            </p>
            <h1 className="font-headline text-[34px] sm:text-[40px] lg:text-[44px] font-bold tracking-tight text-light-on-surface leading-[1.15] [text-wrap:balance]">
              An AI Workforce for Hospital <span className="text-light-primary">Operations</span>
            </h1>

            <p className="mt-5 font-body text-[15px] sm:text-[16px] text-light-on-surface-variant leading-relaxed max-w-lg">
              Coordinate hospital scheduling, patient enquiries, intake documentation, and staff follow-ups through eight specialized AI agents—with human-in-the-loop approvals built into every workflow.
            </p>

            {/* Dual CTAs */}
            <div className="mt-7 flex flex-wrap items-center gap-3.5">
              <button
                type="button"
                onClick={() => onNavigate('/command-centre')}
                className="inline-flex items-center justify-center px-6 py-2.5 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[14px] font-medium shadow-sm transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                Open Command Centre
              </button>
              <button
                type="button"
                onClick={() => onNavigate('/agent-workspace')}
                className="inline-flex items-center justify-center px-6 py-2.5 rounded-md bg-light-surface hover:bg-light-surface-container border border-light-outline-variant text-light-on-surface text-[14px] font-medium shadow-sm transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                Explore 8 Agents
              </button>
            </div>

            {/* 3-Item Trust Strip Card */}
            <div className="mt-10 bg-light-surface border border-light-outline-variant rounded-lg px-4 py-3.5 shadow-sm inline-flex flex-wrap items-center gap-6">
              <div className="flex items-center gap-2 text-[13px] font-medium text-light-on-surface">
                <Network className="w-4 h-4 text-light-primary shrink-0" aria-hidden="true" />
                <span>8 Specialized Agents</span>
              </div>
              <div className="flex items-center gap-2 text-[13px] font-medium text-light-on-surface">
                <ClipboardCheck className="w-4 h-4 text-light-primary shrink-0" aria-hidden="true" />
                <span>Human-in-the-Loop</span>
              </div>
              <div className="flex items-center gap-2 text-[13px] font-medium text-light-on-surface">
                <ShieldCheck className="w-4 h-4 text-light-primary shrink-0" aria-hidden="true" />
                <span>Full Audit Trail</span>
              </div>
            </div>
          </div>

          {/* Right Operational Summary Badge over Hero Photography */}
          <div className="lg:col-span-6 flex items-center justify-center lg:justify-start lg:pl-12 min-h-[180px] lg:min-h-[320px]">
            <button
              type="button"
              onClick={() => onNavigate('/agent-workspace')}
              className="bg-light-surface/95 backdrop-blur-sm border border-light-outline-variant rounded-lg px-4 py-3 shadow-md flex items-center gap-3 -mt-8 hover:border-light-primary transition-colors text-left cursor-pointer"
            >
              <div className="w-9 h-9 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <p className="font-title text-[14px] font-semibold text-light-on-surface leading-tight">
                  CareOps Agents
                </p>
                <p className="text-[12px] font-medium text-success mt-0.5 tabular-nums">
                  {activeAgentsCount} Active · Northstar
                </p>
              </div>
            </button>
          </div>
        </div>
      </section>

      {/* Feature Cards Section */}
      <section id="features" className="bg-light-background py-14 px-6 lg:px-10">
        <div className="max-w-6xl mx-auto">
          <h2 className="font-headline text-[24px] font-semibold tracking-tight text-light-on-surface text-center">
            Built for Hospital Operations Teams
          </h2>

          <div className="mt-9 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <article className="bg-light-surface border border-light-outline-variant rounded-lg p-6 shadow-sm flex flex-col items-start gap-4">
              <div className="w-10 h-10 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center">
                <Bot className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <h3 className="font-title text-[15px] font-semibold text-light-on-surface">
                  Patient Communication
                </h3>
                <p className="mt-1.5 font-body text-[13px] text-light-on-surface-variant leading-relaxed">
                  Triage administrative enquiries, escalate clinical questions to staff, and draft clear replies.
                </p>
              </div>
            </article>

            <article className="bg-light-surface border border-light-outline-variant rounded-lg p-6 shadow-sm flex flex-col items-start gap-4">
              <div className="w-10 h-10 rounded-md bg-success-container text-success flex items-center justify-center">
                <BarChart3 className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <h3 className="font-title text-[15px] font-semibold text-light-on-surface">
                  Operations Analytics
                </h3>
                <p className="mt-1.5 font-body text-[13px] text-light-on-surface-variant leading-relaxed">
                  Monitor departmental turnaround times, workflow throughput, and agent completion rates.
                </p>
              </div>
            </article>

            <article className="bg-light-surface border border-light-outline-variant rounded-lg p-6 shadow-sm flex flex-col items-start gap-4">
              <div className="w-10 h-10 rounded-md bg-warning-container text-warning flex items-center justify-center">
                <Zap className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <h3 className="font-title text-[15px] font-semibold text-light-on-surface">
                  Multi-Agent Workflows
                </h3>
                <p className="mt-1.5 font-body text-[13px] text-light-on-surface-variant leading-relaxed">
                  Orchestrate appointment booking, form extraction, billing checks, and staff tasks in one flow.
                </p>
              </div>
            </article>

            <article className="bg-light-surface border border-light-outline-variant rounded-lg p-6 shadow-sm flex flex-col items-start gap-4">
              <div className="w-10 h-10 rounded-md bg-info-container text-info flex items-center justify-center">
                <ShieldCheck className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <h3 className="font-title text-[15px] font-semibold text-light-on-surface">
                  Governance &amp; Approvals
                </h3>
                <p className="mt-1.5 font-body text-[13px] text-light-on-surface-variant leading-relaxed">
                  Require staff authorization before outbound actions execute and record immutable audit logs.
                </p>
              </div>
            </article>
          </div>
        </div>
      </section>

      {/* Complete Hospital Operations Suite */}
      <section id="solutions" className="bg-light-surface border-t border-light-outline-variant py-14 px-6 lg:px-10 flex-1">
        <div className="max-w-6xl mx-auto">
          <div className="text-center max-w-2xl mx-auto">
            <p className="text-[12px] font-semibold text-light-primary">Full Workspace Architecture</p>
            <h2 className="mt-2 font-headline text-[24px] sm:text-[26px] font-semibold tracking-tight text-light-on-surface [text-wrap:balance]">
              Every Hospital Operations Feature in One Workspace
            </h2>
            <p className="mt-2 font-body text-[14px] text-light-on-surface-variant">
              Coordinate specialized AI agents, staff approvals, and departmental workflows from intake to audit.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {suiteItems.map((item) => (
              <button
                key={item.route}
                type="button"
                onClick={() => onNavigate(item.route)}
                className="group text-left bg-light-background hover:bg-light-surface border border-light-outline-variant hover:border-light-primary rounded-lg p-5 transition-colors flex items-start gap-3.5 cursor-pointer"
              >
                <span className="w-9 h-9 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center shrink-0">
                  {item.icon}
                </span>
                <div className="min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-title text-[14px] font-semibold text-light-on-surface group-hover:text-light-primary">
                      {item.title}
                    </h3>
                  </div>
                  <p className="mt-1 font-body text-[13px] text-light-on-surface-variant leading-relaxed">
                    {item.description}
                  </p>
                  <p className="mt-2 text-[12px] font-medium text-light-primary tabular-nums">
                    {item.meta}
                  </p>
                </div>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Deep Navy Footer */}
      <footer className="bg-sidebar text-on-sidebar border-t border-sidebar-border py-8 px-6 lg:px-10">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-[12px] font-medium text-sidebar-muted">
          <span>CareOps AI · An AI workforce for hospital operations · Northstar Medical Centre</span>
          <div className="flex items-center gap-5">
            <button
              type="button"
              onClick={() => onNavigate('/login')}
              className="hover:text-on-sidebar transition-colors cursor-pointer"
            >
              Staff Sign In
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/audit-logs')}
              className="hover:text-on-sidebar transition-colors cursor-pointer"
            >
              Audit Logs
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/integrations')}
              className="hover:text-on-sidebar transition-colors cursor-pointer"
            >
              Integrations
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/settings')}
              className="hover:text-on-sidebar transition-colors cursor-pointer"
            >
              Settings
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
