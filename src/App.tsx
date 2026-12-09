/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */
import React, { useEffect, useState } from 'react';
import { CareOpsProvider } from './context/CareOpsContext';
import { AgentWorkspacePage } from './pages/AgentWorkspacePage';
import { AppointmentsPage } from './pages/AppointmentsPage';
import { ApprovalCentrePage } from './pages/ApprovalCentrePage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { CommandCentrePage } from './pages/CommandCentrePage';
import { DocumentsPage } from './pages/DocumentsPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { LandingPage } from './pages/LandingPage';
import { PatientEnquiriesPage } from './pages/PatientEnquiriesPage';
import { ReportsAnalyticsPage } from './pages/ReportsAnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import { StaffSignInPage } from './pages/StaffSignInPage';
import { StaffTasksPage } from './pages/StaffTasksPage';
import { WorkflowStudioPage } from './pages/WorkflowStudioPage';
import { RoutePath } from './types/careops';

const VALID_ROUTES: RoutePath[] = [
  '/',
  '/login',
  '/command-centre',
  '/agent-workspace',
  '/workflow-studio',
  '/approval-centre',
  '/appointments',
  '/patient-enquiries',
  '/documents',
  '/staff-tasks',
  '/reports-analytics',
  '/audit-logs',
  '/integrations',
  '/settings',
];

function getInitialRoute(): RoutePath {
  const hash = window.location.hash.replace(/^#/, '') as RoutePath;
  if (VALID_ROUTES.includes(hash)) return hash;
  const path = window.location.pathname as RoutePath;
  if (VALID_ROUTES.includes(path)) return path;
  return '/';
}

const CareOpsRouter: React.FC = () => {
  const [route, setRoute] = useState<RoutePath>(getInitialRoute);

  useEffect(() => {
    const onHashChange = () => {
      const next = window.location.hash.replace(/^#/, '') as RoutePath;
      if (VALID_ROUTES.includes(next)) {
        setRoute(next);
      }
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  const navigate = (next: RoutePath) => {
    setRoute(next);
    window.location.hash = next === '/' ? '' : next;
    window.scrollTo({ top: 0, behavior: 'auto' });
  };

  switch (route) {
    case '/':
      return <LandingPage onNavigate={navigate} />;
    case '/login':
      return <StaffSignInPage onNavigate={navigate} />;
    case '/command-centre':
      return <CommandCentrePage onNavigate={navigate} />;
    case '/agent-workspace':
      return <AgentWorkspacePage onNavigate={navigate} />;
    case '/workflow-studio':
      return <WorkflowStudioPage onNavigate={navigate} />;
    case '/approval-centre':
      return <ApprovalCentrePage onNavigate={navigate} />;
    case '/appointments':
      return <AppointmentsPage onNavigate={navigate} />;
    case '/patient-enquiries':
      return <PatientEnquiriesPage onNavigate={navigate} />;
    case '/documents':
      return <DocumentsPage onNavigate={navigate} />;
    case '/staff-tasks':
      return <StaffTasksPage onNavigate={navigate} />;
    case '/reports-analytics':
      return <ReportsAnalyticsPage onNavigate={navigate} />;
    case '/audit-logs':
      return <AuditLogsPage onNavigate={navigate} />;
    case '/integrations':
      return <IntegrationsPage onNavigate={navigate} />;
    case '/settings':
      return <SettingsPage onNavigate={navigate} />;
    default:
      return <LandingPage onNavigate={navigate} />;
  }
};

export default function App() {
  return (
    <CareOpsProvider>
      <CareOpsRouter />
    </CareOpsProvider>
  );
}
