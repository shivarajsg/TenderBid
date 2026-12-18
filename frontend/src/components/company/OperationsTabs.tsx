import React, { useState } from 'react';
import {
  FacilityRecord,
  LicenseRecord,
  OperationalSummaryInfo,
  ProductServiceRecord,
} from '../../types/company';
import { DocumentResponse } from '../../types/document';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import {
  FACILITY_TYPES,
  getRelevantLicenseSuggestions,
} from '../../utils/companyUtils';
import { Factory, FileBadge2, Package, Plus, Trash2, Upload } from 'lucide-react';

interface ProductsServicesTabProps {
  items: ProductServiceRecord[];
  onChange: (items: ProductServiceRecord[]) => void;
}

export const ProductsServicesTab: React.FC<ProductsServicesTabProps> = ({ items, onChange }) => {
  const handleAdd = () => {
    onChange([
      ...items,
      {
        name: '',
        category: '',
        offering_type: 'SERVICE_PROVIDER',
        industry: '',
      },
    ]);
  };

  const handleUpdate = (idx: number, field: keyof ProductServiceRecord, val: string) => {
    const next = [...items];
    next[idx] = { ...next[idx], [field]: val };
    onChange(next);
  };

  const handleRemove = (idx: number) => {
    onChange(items.filter((_, i) => i !== idx));
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Package className="w-5 h-5 text-blue-600" />
            Products, Services &amp; Business Capabilities (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Specify what your company manufactures, trades, or delivers so tender matching aligns accurately with your offerings.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" icon={<Plus className="w-4 h-4" />} onClick={handleAdd}>
          Add Product / Service
        </Button>
      </div>

      {items.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No products or services added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {items.map((item, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Offering #{idx + 1}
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
                  label="Product / Service Name *"
                  value={item.name}
                  onChange={(e) => handleUpdate(idx, 'name', e.target.value)}
                  placeholder="e.g. AMC for Precision Electrical Panels"
                />
                <Input
                  label="Category"
                  value={item.category || ''}
                  onChange={(e) => handleUpdate(idx, 'category', e.target.value)}
                  placeholder="e.g. Electrical Maintenance"
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">
                    Business Role
                  </label>
                  <select
                    value={item.offering_type || 'SERVICE_PROVIDER'}
                    onChange={(e) => handleUpdate(idx, 'offering_type', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white"
                  >
                    <option value="MANUFACTURING">Manufacturing</option>
                    <option value="TRADING">Trading / Authorized Reseller</option>
                    <option value="SERVICE_PROVIDER">Service Provider</option>
                  </select>
                </div>
                <Input
                  label="Industry"
                  value={item.industry || ''}
                  onChange={(e) => handleUpdate(idx, 'industry', e.target.value)}
                  placeholder="e.g. Power & Infrastructure"
                />
                {item.offering_type === 'MANUFACTURING' ? (
                  <Input
                    label="Annual Production Capacity"
                    value={item.production_capacity || ''}
                    onChange={(e) => handleUpdate(idx, 'production_capacity', e.target.value)}
                    placeholder="e.g. 5,000 units/year"
                  />
                ) : (
                  <Input
                    label="Service Capacity"
                    value={item.service_capacity || ''}
                    onChange={(e) => handleUpdate(idx, 'service_capacity', e.target.value)}
                    placeholder="e.g. 25 concurrent sites / SLA 24h"
                  />
                )}
                <Input
                  label="Geographic Service Coverage"
                  value={item.geographic_coverage || ''}
                  onChange={(e) => handleUpdate(idx, 'geographic_coverage', e.target.value)}
                  placeholder="e.g. Pan-India / South India"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Description
                  </label>
                  <textarea
                    rows={2}
                    value={item.description || ''}
                    onChange={(e) => handleUpdate(idx, 'description', e.target.value)}
                    placeholder="Short overview of product/service scope..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Relevant Technical Specifications
                  </label>
                  <textarea
                    rows={2}
                    value={item.technical_specifications || ''}
                    onChange={(e) => handleUpdate(idx, 'technical_specifications', e.target.value)}
                    placeholder="Key standards, grades, ratings, or SLA metrics..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface InfrastructureTabProps {
  summary: OperationalSummaryInfo;
  facilities: FacilityRecord[];
  onChangeSummary: (summary: OperationalSummaryInfo) => void;
  onChangeFacilities: (items: FacilityRecord[]) => void;
}

export const InfrastructureTab: React.FC<InfrastructureTabProps> = ({
  summary,
  facilities,
  onChangeSummary,
  onChangeFacilities,
}) => {
  const handleAddFacility = () => {
    onChangeFacilities([
      ...facilities,
      { facility_type: FACILITY_TYPES[0], name: '', location: '' },
    ]);
  };

  const handleUpdateFacility = (idx: number, field: keyof FacilityRecord, val: string) => {
    const next = [...facilities];
    next[idx] = { ...next[idx], [field]: val };
    onChangeFacilities(next);
  };

  const handleRemoveFacility = (idx: number) => {
    onChangeFacilities(facilities.filter((_, i) => i !== idx));
  };

  return (
    <div className="space-y-6">
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Factory className="w-5 h-5 text-blue-600" />
            Workforce &amp; Operational Coverage (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Helpful when tenders evaluate staffing strength, regional presence, or support centers.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Input
            label="Total Workforce"
            type="number"
            min={0}
            value={summary.total_workforce ?? ''}
            onChange={(e) =>
              onChangeSummary({
                ...summary,
                total_workforce: e.target.value ? Number(e.target.value) : null,
              })
            }
            placeholder="e.g. 60"
          />
          <Input
            label="Technical Staff Count"
            type="number"
            min={0}
            value={summary.technical_staff ?? ''}
            onChange={(e) =>
              onChangeSummary({
                ...summary,
                technical_staff: e.target.value ? Number(e.target.value) : null,
              })
            }
            placeholder="e.g. 24"
          />
          <Input
            label="Geographic Operational Coverage"
            value={summary.geographic_coverage || ''}
            onChange={(e) =>
              onChangeSummary({ ...summary, geographic_coverage: e.target.value })
            }
            placeholder="e.g. Karnataka, Maharashtra, Tamil Nadu"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Other Operational Capabilities
          </label>
          <textarea
            rows={2}
            value={summary.other_capabilities || ''}
            onChange={(e) => onChangeSummary({ ...summary, other_capabilities: e.target.value })}
            placeholder="Describe testing labs, logistics fleet, 24x7 helpdesk, or QA processes..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          />
        </div>
      </div>

      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Facilities, Machinery, Testing Labs &amp; Service Centers (Optional)
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Add factories, offices, warehouses, equipment, or testing infrastructure.
            </p>
          </div>
          <Button type="button" variant="outline" size="sm" icon={<Plus className="w-4 h-4" />} onClick={handleAddFacility}>
            Add Facility / Asset
          </Button>
        </div>

        {facilities.length === 0 ? (
          <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
            No facilities or infrastructure records added yet.
          </p>
        ) : (
          <div className="space-y-3">
            {facilities.map((fac, idx) => (
              <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Entry #{idx + 1}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleRemoveFacility(idx)}
                    className="text-slate-400 hover:text-rose-600 inline-flex items-center gap-1 text-xs font-medium"
                  >
                    <Trash2 className="w-4 h-4" /> Remove
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-1">Type</label>
                    <select
                      value={fac.facility_type}
                      onChange={(e) => handleUpdateFacility(idx, 'facility_type', e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                    >
                      {FACILITY_TYPES.map((ft) => (
                        <option key={ft} value={ft}>
                          {ft}
                        </option>
                      ))}
                    </select>
                  </div>
                  <Input
                    label="Facility / Asset Name *"
                    value={fac.name}
                    onChange={(e) => handleUpdateFacility(idx, 'name', e.target.value)}
                    placeholder="e.g. Peenya Fabrication Unit"
                  />
                  <Input
                    label="Location"
                    value={fac.location || ''}
                    onChange={(e) => handleUpdateFacility(idx, 'location', e.target.value)}
                    placeholder="City / Industrial Area"
                  />
                  <Input
                    label="Capacity / Specifications"
                    value={fac.capacity_or_specs || ''}
                    onChange={(e) => handleUpdateFacility(idx, 'capacity_or_specs', e.target.value)}
                    placeholder="e.g. 12,000 sq ft / NABL calibrated"
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

interface LicensesTabProps {
  sector?: string | null;
  primaryActivity?: string | null;
  productsServices: ProductServiceRecord[];
  licenses: LicenseRecord[];
  vaultDocuments: DocumentResponse[];
  hasSavedCompany: boolean;
  onChange: (items: LicenseRecord[]) => void;
  onUploadVaultFile: (file: File, category: 'LICENSE') => Promise<DocumentResponse | null>;
}

export const LicensesTab: React.FC<LicensesTabProps> = ({
  sector,
  primaryActivity,
  productsServices,
  licenses,
  vaultDocuments,
  hasSavedCompany,
  onChange,
  onUploadVaultFile,
}) => {
  const [uploadingIdx, setUploadingIdx] = useState<number | null>(null);
  const relevantTypes = getRelevantLicenseSuggestions(sector, primaryActivity, productsServices);

  const handleAdd = (presetType?: string) => {
    const type = presetType || relevantTypes[0] || 'Trade License';
    onChange([
      ...licenses,
      {
        license_type: type,
        license_name: presetType || '',
        status: 'ACTIVE',
      },
    ]);
  };

  const handleUpdate = (idx: number, field: keyof LicenseRecord, val: string | null) => {
    const next = [...licenses];
    next[idx] = { ...next[idx], [field]: val };
    onChange(next);
  };

  const handleRemove = (idx: number) => {
    onChange(licenses.filter((_, i) => i !== idx));
  };

  const handleUpload = async (idx: number, file?: File) => {
    if (!file) return;
    setUploadingIdx(idx);
    try {
      const doc = await onUploadVaultFile(file, 'LICENSE');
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
            <FileBadge2 className="w-5 h-5 text-blue-600" />
            Licenses &amp; Regulatory Approvals (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Relevant license types based on your declared sector &amp; activities are highlighted below.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" icon={<Plus className="w-4 h-4" />} onClick={() => handleAdd()}>
          Add License
        </Button>
      </div>

      {/* Activity-filtered Quick Add Pills */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-slate-500">Suggested for your business:</span>
        {relevantTypes.map((lt) => (
          <button
            key={lt}
            type="button"
            onClick={() => handleAdd(lt)}
            className="text-xs px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-200 text-slate-700 font-medium transition-colors"
          >
            + {lt}
          </button>
        ))}
      </div>

      {licenses.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No licenses or regulatory approvals added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {licenses.map((lic, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  License #{idx + 1}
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
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">License Category</label>
                  <select
                    value={lic.license_type}
                    onChange={(e) => handleUpdate(idx, 'license_type', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    {Array.from(new Set([...relevantTypes, lic.license_type])).map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </div>
                <Input
                  label="License Name *"
                  value={lic.license_name}
                  onChange={(e) => handleUpdate(idx, 'license_name', e.target.value)}
                  placeholder="e.g. Class-A Electrical Contractor License"
                />
                <Input
                  label="License Number"
                  value={lic.license_number || ''}
                  onChange={(e) => handleUpdate(idx, 'license_number', e.target.value)}
                  placeholder="License / Permit ID"
                />
                <Input
                  label="Issuing Authority"
                  value={lic.issuing_authority || ''}
                  onChange={(e) => handleUpdate(idx, 'issuing_authority', e.target.value)}
                  placeholder="e.g. Chief Electrical Inspectorate"
                />
                <Input
                  label="Issue Date"
                  type="date"
                  value={lic.issue_date || ''}
                  onChange={(e) => handleUpdate(idx, 'issue_date', e.target.value || null)}
                />
                <Input
                  label="Expiry Date"
                  type="date"
                  value={lic.expiry_date || ''}
                  onChange={(e) => handleUpdate(idx, 'expiry_date', e.target.value || null)}
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Current Status</label>
                  <select
                    value={lic.status || 'ACTIVE'}
                    onChange={(e) => handleUpdate(idx, 'status', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="ACTIVE">Active</option>
                    <option value="RENEWAL_PENDING">Renewal Pending</option>
                    <option value="EXPIRED">Expired</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/70 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-slate-600 font-medium">Supporting Document:</span>
                  <select
                    value={lic.document_id || ''}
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
                    <span>{uploadingIdx === idx ? 'Uploading...' : 'Upload License PDF'}</span>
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
