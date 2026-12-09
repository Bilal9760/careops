import React, { useState } from 'react';
import { CheckCircle2, FileText, Upload } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { ExtractedDocument, RoutePath } from '../types/careops';

interface DocumentsPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const DocumentsPage: React.FC<DocumentsPageProps> = ({ onNavigate }) => {
  const { documents, verifyDocument, simulateDocumentUpload } = useCareOps();
  const [selectedId, setSelectedId] = useState<string>(documents[0]?.id || '');
  const [showUpload, setShowUpload] = useState(false);

  const [fileName, setFileName] = useState('Referral_Packet_Outpatient.pdf');
  const [patientName, setPatientName] = useState('');
  const [docType, setDocType] = useState<ExtractedDocument['documentType']>('GP Referral');
  const [department, setDepartment] = useState('Cardiology');

  const activeDoc = documents.find((d) => d.id === selectedId) || documents[0];

  const handleSimulateUpload = (e: React.FormEvent) => {
    e.preventDefault();
    if (!patientName.trim()) return;
    simulateDocumentUpload(fileName, docType, patientName.trim(), department);
    setPatientName('');
    setShowUpload(false);
  };

  return (
    <WorkspaceLayout
      currentRoute="/documents"
      title="Documents & Records"
      subtitle="Automated field extraction from GP referrals, surgical intake packets, and insurance authorizations."
      onNavigate={onNavigate}
      primaryAction={
        <button
          type="button"
          onClick={() => setShowUpload((v) => !v)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
        >
          <Upload className="w-4 h-4" />
          Extract New Document
        </button>
      }
    >
      {showUpload && (
        <form
          onSubmit={handleSimulateUpload}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
        >
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">PDF File Name</label>
            <input
              type="text"
              required
              value={fileName}
              onChange={(e) => setFileName(e.target.value)}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Patient Name</label>
            <input
              type="text"
              required
              value={patientName}
              onChange={(e) => setPatientName(e.target.value)}
              placeholder="e.g., Evelyn Mercer"
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-semibold text-light-on-surface mb-1">Document Type</label>
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value as ExtractedDocument['documentType'])}
              className="w-full px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>GP Referral</option>
              <option>Intake Packet</option>
              <option>Insurance Authorization</option>
              <option>Discharge Summary</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="flex-1 px-3 py-2 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
            >
              <option>Cardiology</option>
              <option>Radiology</option>
              <option>General Surgery</option>
              <option>Ward B</option>
            </select>
            <button
              type="submit"
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium shrink-0 cursor-pointer"
            >
              Run OCR
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-3">
          {documents.map((doc) => {
            const isSelected = doc.id === activeDoc?.id;
            const statusColor =
              doc.status === 'Verified'
                ? 'text-success'
                : doc.status === 'Needs Review'
                  ? 'text-warning'
                  : 'text-info';

            return (
              <button
                key={doc.id}
                type="button"
                onClick={() => setSelectedId(doc.id)}
                className={`w-full text-left bg-light-surface border rounded-lg p-4 transition-colors cursor-pointer ${
                  isSelected
                    ? 'border-light-primary ring-1 ring-light-primary/20'
                    : 'border-light-outline-variant hover:border-light-primary/50'
                }`}
              >
                <div className="flex items-center justify-between text-[12px]">
                  <span className="font-mono font-medium text-light-primary">{doc.id}</span>
                  <span className={`font-semibold ${statusColor}`}>{doc.status}</span>
                </div>
                <p className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface truncate">
                  {doc.fileName}
                </p>
                <p className="mt-1 text-[12px] text-light-on-surface-variant">
                  {doc.patientName} · {doc.documentType} · {doc.confidencePercent}% OCR
                </p>
              </button>
            );
          })}
        </div>

        <div className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6 h-fit">
          {activeDoc ? (
            <>
              <div className="pb-4 border-b border-light-outline-variant flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <span className="w-10 h-10 rounded-md bg-light-primary-container text-light-primary flex items-center justify-center shrink-0">
                    <FileText className="w-5 h-5" />
                  </span>
                  <div>
                    <h2 className="font-headline text-[18px] font-semibold text-light-on-surface">
                      {activeDoc.fileName}
                    </h2>
                    <p className="text-[13px] text-light-on-surface-variant mt-0.5">
                      {activeDoc.patientName} ({activeDoc.mrn}) · {activeDoc.department} · Uploaded {activeDoc.uploadedAt}
                    </p>
                  </div>
                </div>
                <span className="font-mono text-[13px] font-semibold text-light-primary tabular-nums">
                  {activeDoc.confidencePercent}% match
                </span>
              </div>

              <div className="mt-5">
                <h3 className="text-[12px] font-semibold text-light-on-surface-variant mb-3">
                  Structured Fields Extracted by Documentation Agent
                </h3>
                <div className="divide-y divide-light-outline-variant border border-light-outline-variant rounded-md">
                  {activeDoc.extractedFields.map((field) => (
                    <div key={field.label} className="px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-[13px]">
                      <span className="text-light-on-surface-variant font-medium">{field.label}</span>
                      <span className="font-semibold text-light-on-surface">{field.value}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-6 flex items-center justify-between">
                <span className="text-[12px] text-light-on-surface-variant">
                  Status: <strong className="text-light-on-surface">{activeDoc.status}</strong>
                </span>
                {activeDoc.status !== 'Verified' ? (
                  <button
                    type="button"
                    onClick={() => verifyDocument(activeDoc.id)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium cursor-pointer"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    Verify &amp; Sync to EHR
                  </button>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-success">
                    <CheckCircle2 className="w-4 h-4" />
                    Synced to Epic FHIR
                  </span>
                )}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </WorkspaceLayout>
  );
};
