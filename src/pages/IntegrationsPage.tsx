import React from 'react';
import { AlertTriangle, CheckCircle2, Plug } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface IntegrationsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const IntegrationsPage: React.FC<IntegrationsPageProps> = ({ onNavigate }) => {
  const { integrations, health } = useCareOps();

  return (
    <WorkspaceLayout
      currentRoute="/integrations"
      title="Integrations"
      subtitle="Platform readiness for Gemini, Supabase Storage, and clearly labeled simulated hospital connectors."
      onNavigate={onNavigate}
    >
      {/* Real Backend Service Readiness */}
      <div className="mb-6 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5 flex items-start gap-3">
          {health?.geminiConfigured ? (
            <CheckCircle2 className="w-5 h-5 text-success shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="w-5 h-5 text-warning shrink-0 mt-0.5" />
          )}
          <div>
            <h2 className="font-title text-[14px] font-semibold text-light-on-surface">
              Google Gemini API (Server-Side)
            </h2>
            <p className="text-[12px] text-light-on-surface-variant mt-1">
              {health?.geminiConfigured
                ? 'Configured in backend/.env for structured planning, clinical classification, and extraction.'
                : 'Not configured in backend/.env. Deterministic fallbacks and fail-closed escalation are active.'}
            </p>
          </div>
        </div>

        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-5 flex items-start gap-3">
          {health?.supabaseStorageConfigured ? (
            <CheckCircle2 className="w-5 h-5 text-success shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="w-5 h-5 text-warning shrink-0 mt-0.5" />
          )}
          <div>
            <h2 className="font-title text-[14px] font-semibold text-light-on-surface">
              Supabase Private Document Storage
            </h2>
            <p className="text-[12px] text-light-on-surface-variant mt-1">
              {health?.supabaseStorageConfigured
                ? 'Configured for immutable source PDF/DOCX storage.'
                : 'Not configured in backend/.env. Live document uploads require SUPABASE_URL and SUPABASE_SECRET_KEY.'}
            </p>
          </div>
        </div>
      </div>

      {/* Simulated Hospital Connectors */}
      {integrations.length === 0 ? (
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-8 text-center text-[13px] text-light-on-surface-variant">
          No connectors configured for this organization.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {integrations.map((conn) => (
            <div
              key={conn.id}
              className="bg-light-surface border border-light-outline-variant rounded-lg p-6 flex flex-col justify-between gap-4"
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
                  <span className="text-[12px] font-semibold text-warning shrink-0">
                    {conn.isSimulated ? 'Simulated (Demo)' : conn.status}
                  </span>
                </div>

                <div className="mt-4 p-3 rounded-md bg-light-background border border-light-outline-variant text-[12px] font-mono text-light-on-surface-variant">
                  {conn.endpointSummary}
                </div>
              </div>

              <div className="pt-4 border-t border-light-outline-variant flex items-center justify-between gap-3 text-[12px] text-light-on-surface-variant">
                <span>
                  {conn.isSimulated
                    ? 'External hospital bridge deferred beyond MVP'
                    : `Last sync: ${conn.lastSync}`}
                </span>
                <span className="font-mono tabular-nums">{conn.category}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </WorkspaceLayout>
  );
};
