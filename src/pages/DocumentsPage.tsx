import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, FileText, Upload } from 'lucide-react';
import { WorkspaceLayout } from '../components/WorkspaceLayout';
import { useCareOps } from '../context/CareOpsContext';
import { ExtractedDocument, RoutePath } from '../types/careops';

interface DocumentsPageProps {
  onNavigate: (route: RoutePath) => void;
}

const REQUIRED_FIELDS = [
  'patient_name',
  'date_of_birth',
  'department',
  'referral_reason',
  'insurance_id',
];

function extractVal(fields: Record<string, unknown>, key: string): string {
  const entry = fields[key];
  if (entry && typeof entry === 'object' && 'value' in entry) {
    return String((entry as { value?: unknown }).value ?? '');
  }
  return typeof entry === 'string' ? entry : '';
}

export const DocumentsPage: React.FC<DocumentsPageProps> = ({ onNavigate }) => {
  const { documents, hasPermission, uploadDocument, verifyDocument } = useCareOps();
  const [selectedId, setSelectedId] = useState<string>(documents[0]?.id || '');
  const [showUpload, setShowUpload] = useState(false);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<ExtractedDocument['documentType']>('GP Referral');
  const [department, setDepartment] = useState('Cardiology');
  const [uploading, setUploading] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [verifyDraft, setVerifyDraft] = useState<Record<string, string>>({});

  const activeDoc = documents.find((d) => d.id === selectedId) || documents[0];

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile || uploading) return;
    setUploading(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      const uploaded = await uploadDocument(selectedFile, docType, department);
      setSelectedId(uploaded.id);
      setSelectedFile(null);
      setShowUpload(false);
      setNotice(`Uploaded ${uploaded.fileName} (${uploaded.extractionStatus}).`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Document upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDoc || verifying) return;
    setVerifying(true);
    setErrorMsg(null);
    setNotice(null);

    const payload: Record<string, string> = {};
    for (const key of REQUIRED_FIELDS) {
      const val =
        verifyDraft[key] ??
        (extractVal(activeDoc.verifiedFields, key) ||
          extractVal(activeDoc.extractedFields, key));
      if (val && val.trim()) {
        payload[key] = val.trim();
      }
    }

    try {
      await verifyDocument(activeDoc.id, payload, 'Verified by hospital staff.');
      setNotice(`Verified fields recorded for ${activeDoc.fileName}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Verification failed.');
    } finally {
      setVerifying(false);
    }
  };

  return (
    <WorkspaceLayout
      currentRoute="/documents"
      title="Documents & Records"
      subtitle="Upload synthetic PDF/DOCX intake files; extracted fields stay separate from staff-verified records."
      onNavigate={onNavigate}
      primaryAction={
        hasPermission('documents:upload') ? (
          <button
            type="button"
            onClick={() => setShowUpload((v) => !v)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[13px] font-medium whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Upload className="w-4 h-4" />
            Upload PDF / DOCX
          </button>
        ) : undefined
      }
    >
      {notice && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-success-container text-on-success-container text-[13px] font-medium">
          {notice}
        </div>
      )}
      {errorMsg && (
        <div className="mb-5 px-4 py-2.5 rounded-md bg-light-error/10 border border-light-error/30 text-light-error text-[13px]">
          {errorMsg}
        </div>
      )}

      {showUpload && (
        <form
          onSubmit={handleUpload}
          className="mb-6 bg-light-surface border border-light-primary/40 rounded-lg p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
        >
          <div className="sm:col-span-2">
            <label htmlFor="doc-file-input" className="block text-[12px] font-semibold text-light-on-surface mb-1">
              PDF or DOCX File (max 10 MB)
            </label>
            <input
              id="doc-file-input"
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              required
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              className="w-full px-3 py-1.5 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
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
              disabled={!selectedFile || uploading}
              className="px-4 py-2 rounded-md bg-light-primary text-light-on-primary text-[13px] font-medium disabled:opacity-50 shrink-0 cursor-pointer"
            >
              {uploading ? 'Extracting...' : 'Upload'}
            </button>
          </div>
        </form>
      )}

      {documents.length === 0 ? (
        <div className="bg-light-surface border border-light-outline-variant rounded-lg p-10 text-center">
          <FileText className="w-8 h-8 text-light-primary mx-auto mb-2" />
          <p className="text-[15px] font-semibold text-light-on-surface">No documents uploaded yet</p>
          <p className="text-[13px] text-light-on-surface-variant mt-1">
            Upload a synthetic PDF or DOCX referral packet to extract fields for staff verification.
          </p>
        </div>
      ) : (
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
                  onClick={() => {
                    setSelectedId(doc.id);
                    setVerifyDraft({});
                  }}
                  className={`w-full text-left bg-light-surface border rounded-lg p-4 transition-colors cursor-pointer ${
                    isSelected
                      ? 'border-light-primary ring-1 ring-light-primary/20'
                      : 'border-light-outline-variant hover:border-light-primary/50'
                  }`}
                >
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="font-mono font-medium text-light-primary">{doc.id.slice(0, 8)}</span>
                    <span className={`font-semibold ${statusColor}`}>{doc.status}</span>
                  </div>
                  <p className="mt-1.5 font-title text-[14px] font-semibold text-light-on-surface truncate">
                    {doc.fileName}
                  </p>
                  <p className="mt-1 text-[12px] text-light-on-surface-variant">
                    {doc.documentType} · {doc.department} · {doc.extractionStatus}
                  </p>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-7 bg-light-surface border border-light-outline-variant rounded-lg p-6 h-fit space-y-5">
            {activeDoc && (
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
                        {activeDoc.documentType} · {activeDoc.department} · Uploaded {activeDoc.uploadedAt}
                      </p>
                      <p className="text-[11px] font-mono text-light-outline mt-1">
                        SHA-256: {activeDoc.fileSha256.slice(0, 16)} · Extraction: {activeDoc.extractionStatus}
                      </p>
                    </div>
                  </div>
                  <span className="text-[12px] font-semibold text-light-primary shrink-0">
                    {activeDoc.status}
                  </span>
                </div>

                {activeDoc.reviewRequiredFields.length > 0 && (
                  <div className="p-3.5 rounded-md bg-warning/10 border border-warning/30 text-[12px] flex items-start gap-2.5">
                    <AlertTriangle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-light-on-surface">Fields Requiring Staff Review</p>
                      <p className="text-light-on-surface-variant mt-0.5">
                        {activeDoc.reviewRequiredFields.join(', ')}
                      </p>
                    </div>
                  </div>
                )}

                <div>
                  <h3 className="text-[12px] font-semibold text-light-on-surface-variant mb-2">
                    Unverified Extracted Proposals (Model / Parser Output)
                  </h3>
                  <div className="divide-y divide-light-outline-variant border border-light-outline-variant rounded-md text-[13px]">
                    {Object.keys(activeDoc.extractedFields).length === 0 ? (
                      <div className="px-4 py-3 text-light-on-surface-variant">No extracted fields recorded.</div>
                    ) : (
                      Object.entries(activeDoc.extractedFields).map(([k, v]) => (
                        <div key={k} className="px-4 py-2.5 flex justify-between gap-4">
                          <span className="text-light-on-surface-variant font-medium">{k}</span>
                          <span className="font-medium text-light-on-surface text-right break-all">
                            {v && typeof v === 'object' && 'value' in v
                              ? String((v as { value?: unknown }).value ?? '')
                              : typeof v === 'object'
                                ? JSON.stringify(v)
                                : String(v)}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <form onSubmit={handleVerify} className="space-y-3 pt-2 border-t border-light-outline-variant">
                  <h3 className="text-[12px] font-semibold text-light-on-surface-variant">
                    Staff-Verified Fields
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {REQUIRED_FIELDS.map((key) => {
                      const val =
                        verifyDraft[key] ??
                        (extractVal(activeDoc.verifiedFields, key) ||
                          extractVal(activeDoc.extractedFields, key));
                      return (
                        <div key={key}>
                          <label className="block text-[11px] font-medium text-light-on-surface-variant mb-1">
                            {key}
                          </label>
                          <input
                            type="text"
                            value={val}
                            onChange={(e) =>
                              setVerifyDraft((prev) => ({ ...prev, [key]: e.target.value }))
                            }
                            placeholder={`Enter verified ${key}`}
                            className="w-full px-3 py-1.5 rounded-md border border-light-outline-variant bg-light-background text-[13px]"
                          />
                        </div>
                      );
                    })}
                  </div>

                  <div className="pt-2 flex items-center justify-between">
                    <span className="text-[12px] text-light-on-surface-variant">
                      {activeDoc.status === 'Verified' ? (
                        <span className="inline-flex items-center gap-1 text-success font-semibold">
                          <CheckCircle2 className="w-4 h-4" />
                          Verified by Staff {activeDoc.verifiedAt ? `(${activeDoc.verifiedAt})` : ''}
                        </span>
                      ) : (
                        'Unverified until confirmed by staff'
                      )}
                    </span>
                    {hasPermission('documents:verify') && (
                      <button
                        type="submit"
                        disabled={verifying}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[13px] font-medium cursor-pointer"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        {verifying ? 'Saving...' : 'Verify Fields'}
                      </button>
                    )}
                  </div>
                </form>
              </>
            )}
          </div>
        </div>
      )}
    </WorkspaceLayout>
  );
};
