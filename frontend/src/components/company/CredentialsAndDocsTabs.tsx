import React, { useState } from 'react';
import {
  CertificationRecord,
  RegistrationRecord,
  WorkExperienceRecord,
} from '../../types/company';
import {
  DOCUMENT_CATEGORIES,
  DocumentCategory,
  DocumentResponse,
} from '../../types/document';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import {
  CERTIFICATION_EXAMPLES,
  REGISTRATION_TYPES,
  formatINRDisplay,
  isUnusuallyLargeINR,
  toPlainNumberString,
} from '../../utils/companyUtils';
import {
  AlertTriangle,
  Award,
  Briefcase,
  CheckCircle2,
  FileText,
  FolderLock,
  Plus,
  ShieldCheck,
  ShieldQuestion,
  Trash2,
  Upload,
} from 'lucide-react';

interface RegistrationsTabProps {
  registrations: RegistrationRecord[];
  vaultDocuments: DocumentResponse[];
  hasSavedCompany: boolean;
  onChange: (items: RegistrationRecord[]) => void;
  onUploadVaultFile: (
    file: File,
    category: DocumentCategory
  ) => Promise<DocumentResponse | null>;
}

export const RegistrationsTab: React.FC<RegistrationsTabProps> = ({
  registrations,
  vaultDocuments,
  hasSavedCompany,
  onChange,
  onUploadVaultFile,
}) => {
  const [uploadingIdx, setUploadingIdx] = useState<number | null>(null);

  const handleAdd = (presetType?: string) => {
    onChange([
      ...registrations,
      {
        registration_type: presetType || REGISTRATION_TYPES[0],
        registration_number: '',
        issuing_authority: '',
        status: 'ACTIVE',
        is_verified: false,
      },
    ]);
  };

  const handleUpdate = (
    idx: number,
    field: keyof RegistrationRecord,
    val: string | null
  ) => {
    const next = [...registrations];
    next[idx] = { ...next[idx], [field]: val };
    onChange(next);
  };

  const handleRemove = (idx: number) => {
    onChange(registrations.filter((_, i) => i !== idx));
  };

  const handleUpload = async (idx: number, file?: File) => {
    if (!file) return;
    setUploadingIdx(idx);
    try {
      const doc = await onUploadVaultFile(file, 'COMPANY_REGISTRATION');
      if (doc) {
        handleUpdate(idx, 'document_id', doc.id);
      }
    } finally {
      setUploadingIdx(null);
    }
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-blue-600" />
            Government Registrations &amp; Approvals (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Add applicable registrations. Entering a number does not mark a registration verified until a supporting certificate is uploaded and verified.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          icon={<Plus className="w-4 h-4" />}
          onClick={() => handleAdd()}
        >
          Add Registration
        </Button>
      </div>

      {/* Quick-add common registrations */}
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs font-medium text-slate-500 mr-1">Quick add:</span>
        {REGISTRATION_TYPES.slice(0, 8).map((rt) => (
          <button
            key={rt}
            type="button"
            onClick={() => handleAdd(rt)}
            className="text-xs px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-200 text-slate-700 font-medium"
          >
            + {rt}
          </button>
        ))}
      </div>

      {registrations.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No government registrations added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {registrations.map((reg, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Registration #{idx + 1}
                  </span>
                  {reg.is_verified ? (
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                      <CheckCircle2 className="w-3 h-3" /> Verified via Vault
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-amber-100 text-amber-900">
                      <ShieldQuestion className="w-3 h-3" /> Self-Entered (Certificate Upload Required)
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => handleRemove(idx)}
                  className="text-slate-400 hover:text-rose-600 inline-flex items-center gap-1 text-xs font-medium"
                >
                  <Trash2 className="w-4 h-4" /> Remove
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Registration Type *
                  </label>
                  <select
                    value={reg.registration_type}
                    onChange={(e) => handleUpdate(idx, 'registration_type', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    {Array.from(new Set([...REGISTRATION_TYPES, reg.registration_type])).map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
                <Input
                  label="Registration Number"
                  value={reg.registration_number || ''}
                  onChange={(e) => handleUpdate(idx, 'registration_number', e.target.value)}
                  placeholder="Enter official ID / number"
                />
                <Input
                  label="Issuing Authority"
                  value={reg.issuing_authority || ''}
                  onChange={(e) => handleUpdate(idx, 'issuing_authority', e.target.value)}
                  placeholder="e.g. Ministry of MSME / GSTN"
                />
                <Input
                  label="Issue Date"
                  type="date"
                  value={reg.issue_date || ''}
                  onChange={(e) => handleUpdate(idx, 'issue_date', e.target.value || null)}
                />
                <Input
                  label="Expiry Date (Where applicable)"
                  type="date"
                  value={reg.expiry_date || ''}
                  onChange={(e) => handleUpdate(idx, 'expiry_date', e.target.value || null)}
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Registration Status
                  </label>
                  <select
                    value={reg.status || 'ACTIVE'}
                    onChange={(e) => handleUpdate(idx, 'status', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="ACTIVE">Active</option>
                    <option value="PENDING">Pending Approval</option>
                    <option value="EXPIRED">Expired</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-slate-600 font-medium">Supporting Certificate:</span>
                  <select
                    value={reg.document_id || ''}
                    onChange={(e) => handleUpdate(idx, 'document_id', e.target.value || null)}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white"
                  >
                    <option value="">No document linked</option>
                    {vaultDocuments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.original_filename}
                      </option>
                    ))}
                  </select>
                </div>
                {hasSavedCompany && (
                  <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 cursor-pointer font-medium">
                    <Upload className="w-3.5 h-3.5" />
                    <span>{uploadingIdx === idx ? 'Uploading...' : 'Upload Certificate PDF'}</span>
                    <input
                      type="file"
                      accept="application/pdf"
                      className="hidden"
                      disabled={uploadingIdx === idx}
                      onChange={(e) => handleUpload(idx, e.target.files?.[0])}
                    />
                  </label>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface CertificationsTabProps {
  certifications: CertificationRecord[];
  vaultDocuments: DocumentResponse[];
  hasSavedCompany: boolean;
  onChange: (items: CertificationRecord[]) => void;
  onUploadVaultFile: (
    file: File,
    category: DocumentCategory
  ) => Promise<DocumentResponse | null>;
}

export const CertificationsTab: React.FC<CertificationsTabProps> = ({
  certifications,
  vaultDocuments,
  hasSavedCompany,
  onChange,
  onUploadVaultFile,
}) => {
  const [uploadingIdx, setUploadingIdx] = useState<number | null>(null);

  const handleAdd = (presetName = '') => {
    onChange([
      ...certifications,
      {
        name: presetName,
        issuing_authority: '',
        status: 'ACTIVE',
      },
    ]);
  };

  const handleUpdate = (
    idx: number,
    field: keyof CertificationRecord,
    val: string | null
  ) => {
    const next = [...certifications];
    next[idx] = { ...next[idx], [field]: val };
    onChange(next);
  };

  const handleRemove = (idx: number) => {
    onChange(certifications.filter((_, i) => i !== idx));
  };

  const handleUpload = async (idx: number, file?: File) => {
    if (!file) return;
    setUploadingIdx(idx);
    try {
      const doc = await onUploadVaultFile(file, 'CERTIFICATION');
      if (doc) handleUpdate(idx, 'document_id', doc.id);
    } finally {
      setUploadingIdx(null);
    }
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Award className="w-5 h-5 text-purple-600" />
            Corporate &amp; Quality Certifications (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Add only certifications your company actually holds. Examples below are optional quick-add templates.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          icon={<Plus className="w-4 h-4" />}
          onClick={() => handleAdd()}
        >
          Add Certification
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs font-medium text-slate-500 mr-1">Common examples:</span>
        {CERTIFICATION_EXAMPLES.map((ex) => (
          <button
            key={ex}
            type="button"
            onClick={() => handleAdd(ex)}
            className="text-xs px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 hover:bg-purple-50 hover:border-purple-200 text-slate-700 font-medium"
          >
            + {ex}
          </button>
        ))}
      </div>

      {certifications.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No certifications added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {certifications.map((cert, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Certification #{idx + 1}
                </span>
                <button
                  type="button"
                  onClick={() => handleRemove(idx)}
                  className="text-slate-400 hover:text-rose-600 inline-flex items-center gap-1 text-xs font-medium"
                >
                  <Trash2 className="w-4 h-4" /> Remove
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                <Input
                  label="Certification Name *"
                  value={cert.name}
                  onChange={(e) => handleUpdate(idx, 'name', e.target.value)}
                  placeholder="e.g. ISO 9001:2015"
                />
                <Input
                  label="Certificate Number"
                  value={cert.certificate_number || ''}
                  onChange={(e) => handleUpdate(idx, 'certificate_number', e.target.value)}
                  placeholder="Certificate ID"
                />
                <Input
                  label="Issuing Organization"
                  value={cert.issuing_authority || ''}
                  onChange={(e) => handleUpdate(idx, 'issuing_authority', e.target.value)}
                  placeholder="e.g. TÜV / BSI / BIS"
                />
                <Input
                  label="Issue Date"
                  type="date"
                  value={cert.issue_date || ''}
                  onChange={(e) => handleUpdate(idx, 'issue_date', e.target.value || null)}
                />
                <Input
                  label="Expiry Date"
                  type="date"
                  value={cert.valid_until || ''}
                  onChange={(e) => handleUpdate(idx, 'valid_until', e.target.value || null)}
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Status</label>
                  <select
                    value={cert.status || 'ACTIVE'}
                    onChange={(e) => handleUpdate(idx, 'status', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="ACTIVE">Active</option>
                    <option value="RENEWAL_PENDING">Renewal Pending</option>
                    <option value="EXPIRED">Expired</option>
                  </select>
                </div>
              </div>

              <Input
                label="Additional Description (Optional)"
                value={cert.description || ''}
                onChange={(e) => handleUpdate(idx, 'description', e.target.value)}
                placeholder="Scope of certification or covered product lines..."
              />

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-slate-600 font-medium">Certificate Document:</span>
                  <select
                    value={cert.document_id || ''}
                    onChange={(e) => handleUpdate(idx, 'document_id', e.target.value || null)}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white"
                  >
                    <option value="">No document linked</option>
                    {vaultDocuments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.original_filename}
                      </option>
                    ))}
                  </select>
                </div>
                {hasSavedCompany && (
                  <label className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 cursor-pointer font-medium">
                    <Upload className="w-3.5 h-3.5" />
                    <span>{uploadingIdx === idx ? 'Uploading...' : 'Upload Certificate PDF'}</span>
                    <input
                      type="file"
                      accept="application/pdf"
                      className="hidden"
                      disabled={uploadingIdx === idx}
                      onChange={(e) => handleUpload(idx, e.target.files?.[0])}
                    />
                  </label>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface WorkExperienceTabProps {
  projects: WorkExperienceRecord[];
  vaultDocuments: DocumentResponse[];
  hasSavedCompany: boolean;
  onChange: (items: WorkExperienceRecord[]) => void;
  onUploadVaultFile: (
    file: File,
    category: DocumentCategory
  ) => Promise<DocumentResponse | null>;
}

export const WorkExperienceTab: React.FC<WorkExperienceTabProps> = ({
  projects,
  vaultDocuments,
  hasSavedCompany,
  onChange,
  onUploadVaultFile,
}) => {
  const [uploadingKey, setUploadingKey] = useState<string | null>(null);

  const handleAdd = (status: 'COMPLETED' | 'ONGOING' = 'COMPLETED') => {
    onChange([
      ...projects,
      {
        project_title: '',
        client_name: '',
        contract_value_inr: 0,
        project_status: status,
      },
    ]);
  };

  const handleUpdate = (
    idx: number,
    field: keyof WorkExperienceRecord,
    val: string | number | null
  ) => {
    const next = [...projects];
    if (field === 'contract_value_inr') {
      const n = Number(val);
      next[idx] = { ...next[idx], contract_value_inr: Number.isNaN(n) || n < 0 ? 0 : n };
    } else {
      next[idx] = { ...next[idx], [field]: val };
    }
    onChange(next);
  };

  const handleRemove = (idx: number) => {
    onChange(projects.filter((_, i) => i !== idx));
  };

  const handleUpload = async (
    idx: number,
    field: 'completion_certificate_doc_id' | 'supporting_doc_id',
    file?: File
  ) => {
    if (!file) return;
    const key = `${idx}-${field}`;
    setUploadingKey(key);
    try {
      const doc = await onUploadVaultFile(file, 'WORK_ORDER');
      if (doc) handleUpdate(idx, field, doc.id);
    } finally {
      setUploadingKey(null);
    }
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Briefcase className="w-5 h-5 text-blue-600" />
            Completed &amp; Ongoing Projects / Work Experience (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Only completed contracts count toward completed tender experience thresholds. New companies without prior projects can leave this empty.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            icon={<Plus className="w-4 h-4" />}
            onClick={() => handleAdd('COMPLETED')}
          >
            Add Completed Project
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            icon={<Plus className="w-4 h-4" />}
            onClick={() => handleAdd('ONGOING')}
          >
            Add Ongoing Project
          </Button>
        </div>
      </div>

      {projects.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No completed or ongoing project records added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {projects.map((proj, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Project #{idx + 1}
                  </span>
                  <span
                    className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                      proj.project_status === 'ONGOING'
                        ? 'bg-blue-100 text-blue-800'
                        : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {proj.project_status === 'ONGOING' ? 'Ongoing' : 'Completed'}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => handleRemove(idx)}
                  className="text-slate-400 hover:text-rose-600 inline-flex items-center gap-1 text-xs font-medium"
                >
                  <Trash2 className="w-4 h-4" /> Remove
                </button>
              </div>

              {isUnusuallyLargeINR(proj.contract_value_inr) && (
                <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                  <span>Unusually large contract value (&gt; ₹ 10,000 Cr). Please verify zeroes.</span>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                <Input
                  label="Project Name *"
                  value={proj.project_title}
                  onChange={(e) => handleUpdate(idx, 'project_title', e.target.value)}
                  placeholder="e.g. Substation Maintenance & Supply"
                />
                <Input
                  label="Client / Organization Name *"
                  value={proj.client_name}
                  onChange={(e) => handleUpdate(idx, 'client_name', e.target.value)}
                  placeholder="e.g. BHEL / NTPC / State PWD"
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Client Type</label>
                  <select
                    value={proj.client_type || ''}
                    onChange={(e) => handleUpdate(idx, 'client_type', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="">Select client type...</option>
                    <option value="Central Government / PSU">Central Government / PSU</option>
                    <option value="State Government">State Government</option>
                    <option value="Autonomous Body / Defense">Autonomous Body / Defense</option>
                    <option value="Private Enterprise">Private Enterprise</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Project Status</label>
                  <select
                    value={proj.project_status || 'COMPLETED'}
                    onChange={(e) => handleUpdate(idx, 'project_status', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="COMPLETED">Completed</option>
                    <option value="ONGOING">Ongoing</option>
                  </select>
                </div>
                <Input
                  label="Contract Value (INR)"
                  type="number"
                  min={0}
                  step="any"
                  value={toPlainNumberString(proj.contract_value_inr)}
                  onChange={(e) => handleUpdate(idx, 'contract_value_inr', e.target.value)}
                  helperText={formatINRDisplay(proj.contract_value_inr)}
                />
                <Input
                  label="Project Location"
                  value={proj.location || ''}
                  onChange={(e) => handleUpdate(idx, 'location', e.target.value)}
                  placeholder="City / State"
                />
                <Input
                  label="Relevant Industry"
                  value={proj.industry || ''}
                  onChange={(e) => handleUpdate(idx, 'industry', e.target.value)}
                  placeholder="e.g. Electrical Engineering"
                />
                <Input
                  label="PO / Work Order Number"
                  value={proj.work_order_number || ''}
                  onChange={(e) => handleUpdate(idx, 'work_order_number', e.target.value)}
                  placeholder="e.g. PO/BHEL/2024/112"
                />
                <Input
                  label="Project Start Date"
                  type="date"
                  value={proj.start_date || ''}
                  onChange={(e) => handleUpdate(idx, 'start_date', e.target.value || null)}
                />
                <Input
                  label="Project Completion Date"
                  type="date"
                  value={proj.completion_date || ''}
                  onChange={(e) => handleUpdate(idx, 'completion_date', e.target.value || null)}
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Project Description</label>
                  <textarea
                    rows={2}
                    value={proj.description || ''}
                    onChange={(e) => handleUpdate(idx, 'description', e.target.value)}
                    placeholder="Summary of scope and deliverables..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Work Performed</label>
                  <textarea
                    rows={2}
                    value={proj.work_performed || ''}
                    onChange={(e) => handleUpdate(idx, 'work_performed', e.target.value)}
                    placeholder="Specific engineering, supply, or service tasks completed..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
                  />
                </div>
              </div>

              {/* Linked Completion Certificate & Supporting Doc */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-200/70 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-slate-600 font-medium">Completion Cert:</span>
                    <select
                      value={proj.completion_certificate_doc_id || ''}
                      onChange={(e) =>
                        handleUpdate(idx, 'completion_certificate_doc_id', e.target.value || null)
                      }
                      className="rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white max-w-[180px]"
                    >
                      <option value="">None linked</option>
                      {vaultDocuments.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.original_filename}
                        </option>
                      ))}
                    </select>
                  </div>
                  {hasSavedCompany && (
                    <label className="inline-flex items-center gap-1 px-2 py-1 rounded border border-blue-200 bg-blue-50 text-blue-700 cursor-pointer font-medium">
                      <Upload className="w-3 h-3" />
                      <span>
                        {uploadingKey === `${idx}-completion_certificate_doc_id` ? 'Uploading...' : 'Upload'}
                      </span>
                      <input
                        type="file"
                        accept="application/pdf"
                        className="hidden"
                        onChange={(e) =>
                          handleUpload(idx, 'completion_certificate_doc_id', e.target.files?.[0])
                        }
                      />
                    </label>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-slate-600 font-medium">Work Order / Supporting:</span>
                    <select
                      value={proj.supporting_doc_id || ''}
                      onChange={(e) =>
                        handleUpdate(idx, 'supporting_doc_id', e.target.value || null)
                      }
                      className="rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white max-w-[180px]"
                    >
                      <option value="">None linked</option>
                      {vaultDocuments.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.original_filename}
                        </option>
                      ))}
                    </select>
                  </div>
                  {hasSavedCompany && (
                    <label className="inline-flex items-center gap-1 px-2 py-1 rounded border border-blue-200 bg-blue-50 text-blue-700 cursor-pointer font-medium">
                      <Upload className="w-3 h-3" />
                      <span>
                        {uploadingKey === `${idx}-supporting_doc_id` ? 'Uploading...' : 'Upload'}
                      </span>
                      <input
                        type="file"
                        accept="application/pdf"
                        className="hidden"
                        onChange={(e) => handleUpload(idx, 'supporting_doc_id', e.target.files?.[0])}
                      />
                    </label>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface DocumentsTabProps {
  hasSavedCompany: boolean;
  vaultDocuments: DocumentResponse[];
  onUploadDocument: (
    file: File,
    category: DocumentCategory,
    options?: { valid_from?: string; valid_until?: string }
  ) => Promise<DocumentResponse | null>;
  onDeleteDocument: (docId: string, filename: string) => Promise<void>;
}

export const CompanyDocumentsTab: React.FC<DocumentsTabProps> = ({
  hasSavedCompany,
  vaultDocuments,
  onUploadDocument,
  onDeleteDocument,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [category, setCategory] = useState<DocumentCategory>('COMPANY_REGISTRATION');
  const [validFrom, setValidFrom] = useState('');
  const [validUntil, setValidUntil] = useState('');
  const [uploading, setUploading] = useState(false);

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    try {
      const uploaded = await onUploadDocument(selectedFile, category, {
        valid_from: validFrom || undefined,
        valid_until: validUntil || undefined,
      });
      if (uploaded) {
        setSelectedFile(null);
        setValidFrom('');
        setValidUntil('');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="border-b border-slate-100 pb-3">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <FolderLock className="w-5 h-5 text-blue-600" />
          Company Documents &amp; Supporting Evidence (Document Vault)
        </h2>
        <p className="text-xs text-slate-500 mt-1">
          Connected directly to your Company Document Vault. Upload Certificate of Incorporation, PAN, GST, Udyam, Audited Balance Sheets, ITR, Bank Solvency, Licenses, or Completion Certificates.
        </p>
      </div>

      {!hasSavedCompany ? (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
          Please save your basic company profile (at least Legal Company Name) first to enable Document Vault uploads.
        </div>
      ) : (
        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-4">
          <h3 className="text-sm font-bold text-slate-800">Upload / Update Document</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 items-end">
            <div className="lg:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Document Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as DocumentCategory)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white text-slate-900"
              >
                {DOCUMENT_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
            <Input
              label="Valid From (Optional)"
              type="date"
              value={validFrom}
              onChange={(e) => setValidFrom(e.target.value)}
            />
            <Input
              label="Valid Until / Expiry (Optional)"
              type="date"
              value={validUntil}
              onChange={(e) => setValidUntil(e.target.value)}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <input
              type="file"
              accept="application/pdf"
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-700"
            />
            <Button
              type="button"
              size="sm"
              isLoading={uploading}
              disabled={!selectedFile || uploading}
              onClick={handleUpload}
              icon={<Upload className="w-4 h-4" />}
            >
              Upload to Document Vault
            </Button>
          </div>
        </div>
      )}

      {vaultDocuments.length === 0 ? (
        <p className="text-sm text-slate-500 italic">No documents uploaded in your Company Vault yet.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold">
              <tr>
                <th className="p-3">Document Name</th>
                <th className="p-3">Category</th>
                <th className="p-3">Validity</th>
                <th className="p-3">Verification</th>
                <th className="p-3">Indexing</th>
                <th className="p-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {vaultDocuments.map((doc) => (
                <tr key={doc.id} className="hover:bg-slate-50/70">
                  <td className="p-3 font-medium text-slate-900 flex items-center gap-2">
                    <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                    <span className="break-all">{doc.original_filename}</span>
                  </td>
                  <td className="p-3 text-slate-700">{doc.document_category}</td>
                  <td className="p-3 text-slate-600">
                    {doc.valid_until ? `Until ${doc.valid_until}` : 'Not specified'}
                  </td>
                  <td className="p-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        doc.verification_status === 'VERIFIED_VALID'
                          ? 'bg-emerald-100 text-emerald-800'
                          : doc.verification_status === 'EXPIRED'
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {doc.verification_status}
                    </span>
                  </td>
                  <td className="p-3 text-slate-600">
                    {doc.processing_status || 'UPLOADED'}
                  </td>
                  <td className="p-3 text-right">
                    <button
                      type="button"
                      onClick={() => onDeleteDocument(doc.id, doc.original_filename)}
                      className="text-slate-400 hover:text-rose-600 p-1"
                      title="Delete from vault"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
