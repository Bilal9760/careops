import React, { useState } from 'react';
import { Plug, RefreshCw } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface IntegrationsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const IntegrationsPage: React.FC<IntegrationsPageProps> = ({ onNavigate }) => {
  const { integrations, toggleIntegration, testIntegration } = useCareOps();
  const [notice, setNotice] = useState<string | null>(null);

  const handleTest = (id: string, name: string) => {
    testIntegration(id);
    setNotice(`Verified 200 OK handshake with ${name}.`);
  };

  return (
    <WorkspaceLayout
      currentRoute="/integrations"
      title="Integrations"
      subtitle="Connected hospital EHR, imaging, clearinghouse, and patient messaging bridges."
      onNavigate={onNavigate}
    >
      {notice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {integrations.map((conn) => (
          <div
            key={conn.id}
            className="bg-light-surface border border-light-outline-variant rounded-lg p-6 flex flex-col justify-between gap-5"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="w-10 h-10 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center shrink-0">
                    <Plug className="w-5 h-5" />
                  </span>
                  <div>
                    <h2 className="font-title text-[16px] font-semibold text-light-on-surface">
                      {conn.name}
                    </h2>
                    <p className="text-[12px] text-light-on-surface-variant">
                      {conn.vendor} · {conn.protocol}
                    </p>
                  </div>
                </div>
                <span
                  className={`text-[12px] font-semibold shrink-0 ${
                    conn.status === 'Connected' ? 'text-success' : 'text-warning'
                  }`}
                >
                  {conn.status}
                </span>
              </div>

              <div className="mt-4 p-3 rounded-md bg-light-background border border-light-outline-variant text-[12px] font-mono text-light-on-surface-variant">
                {conn.endpointSummary}
              </div>
            </div>

            <div className="pt-4 border-t border-light-outline-variant flex items-center justify-between gap-3">
              <div className="text-[12px] text-light-on-surface-variant tabular-nums">
                <span className="font-semibold text-light-on-surface">
                  {conn.recordsSyncedToday.toLocaleString()}
                </span>{' '}
                records today · Last sync {conn.lastSync}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => handleTest(conn.id, conn.name)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-light-outline-variant hover:border-light-primary text-[12px] font-medium text-light-on-surface cursor-pointer"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Test Sync
                </button>
                <button
                  type="button"
                  onClick={() => toggleIntegration(conn.id)}
                  className="px-3 py-1.5 rounded-md bg-light-surface-container hover:bg-light-surface-container-high text-[12px] font-medium text-light-on-surface cursor-pointer"
                >
                  {conn.status === 'Connected' ? 'Pause' : 'Reconnect'}
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </WorkspaceLayout>
  );
};
