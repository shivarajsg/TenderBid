import React from 'react';
import {
  AddressInfo,
  CompanyContactInfo,
  CompanyCreatePayload,
  DirectorRecord,
  PrimaryContactInfo,
} from '../../types/company';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import {
  ENTITY_TYPES,
  MSME_CLASSIFICATIONS,
  doesEntityTypicallyHaveDirectors,
  doesEntityTypicallyRequireCin,
} from '../../utils/companyUtils';
import { Building2, MapPin, Phone, Plus, Trash2, Users } from 'lucide-react';

interface GeneralTabProps {
  form: CompanyCreatePayload;
  yearsInBusiness?: number;
  onChangeField: <K extends keyof CompanyCreatePayload>(field: K, value: CompanyCreatePayload[K]) => void;
}

export const GeneralInformationTab: React.FC<GeneralTabProps> = ({
  form,
  yearsInBusiness,
  onChangeField,
}) => {
  const showCinField = doesEntityTypicallyRequireCin(form.entity_type) || Boolean(form.cin_number);

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-6">
      <div className="border-b border-slate-100 pb-3">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Building2 className="w-5 h-5 text-blue-600" />
          General Company Information
        </h2>
        <p className="text-xs text-slate-500 mt-1">
          Only Legal Company Name is required to get started. All other details are optional and can be filled gradually.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <Input
          label="Legal Company Name *"
          required
          value={form.legal_name}
          onChange={(e) => onChangeField('legal_name', e.target.value)}
          placeholder="e.g. Apex Electrical Systems Pvt Ltd"
        />

        <Input
          label="Trade Name / Brand Name (Optional)"
          value={form.trade_name || ''}
          onChange={(e) => onChangeField('trade_name', e.target.value)}
          placeholder="e.g. Apex Power"
        />

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Business Entity Type (Optional)
          </label>
          <select
            aria-label="Business Entity Type"
            value={form.entity_type || ''}
            onChange={(e) => onChangeField('entity_type', e.target.value || null)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100 focus:border-blue-500"
          >
            <option value="">Select entity type...</option>
            {ENTITY_TYPES.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            MSME Classification (Optional)
          </label>
          <select
            aria-label="MSME Classification"
            value={form.business_type || 'SMALL'}
            onChange={(e) => onChangeField('business_type', e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100 focus:border-blue-500"
          >
            {MSME_CLASSIFICATIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <Input
          label="Company Ownership Type (Optional)"
          value={form.ownership_type || ''}
          onChange={(e) => onChangeField('ownership_type', e.target.value)}
          placeholder="e.g. Indian Private / Women-Owned MSME"
        />

        <Input
          label="Business Registration Number (Optional)"
          value={form.registration_number || ''}
          onChange={(e) => onChangeField('registration_number', e.target.value)}
          placeholder="e.g. UDYAM-MH-01-0012345"
        />

        {showCinField && (
          <Input
            label="CIN Number (Optional — for Companies/LLPs)"
            value={form.cin_number || ''}
            onChange={(e) => onChangeField('cin_number', e.target.value)}
            placeholder="e.g. U31909MH2020PTC123456"
          />
        )}

        <Input
          label="Udyam Registration Number (Optional)"
          value={form.udyam_number || ''}
          onChange={(e) => onChangeField('udyam_number', e.target.value)}
          placeholder="e.g. UDYAM-KA-01-0012345"
        />

        <Input
          label="PAN Number (Optional)"
          value={form.pan_number || ''}
          onChange={(e) => onChangeField('pan_number', e.target.value)}
          placeholder="e.g. AABCA1234F"
        />

        <Input
          label="GSTIN Number (Optional)"
          value={form.gstin_number || ''}
          onChange={(e) => onChangeField('gstin_number', e.target.value)}
          placeholder="e.g. 29AABCA1234F1Z5"
        />

        <Input
          label="TAN Number (Optional)"
          value={form.tan_number || ''}
          onChange={(e) => onChangeField('tan_number', e.target.value)}
          placeholder="e.g. BLRA12345B"
        />

        <Input
          label="Date of Incorporation (Optional)"
          type="date"
          value={form.incorporation_date || ''}
          onChange={(e) => onChangeField('incorporation_date', e.target.value || null)}
          helperText={
            yearsInBusiness !== undefined && yearsInBusiness > 0
              ? `Calculated years in business: ${yearsInBusiness} years`
              : undefined
          }
        />

        <Input
          label="Year of Establishment (Optional)"
          type="number"
          min={1800}
          max={2100}
          value={form.year_of_establishment ?? ''}
          onChange={(e) =>
            onChangeField('year_of_establishment', e.target.value ? Number(e.target.value) : null)
          }
          placeholder="e.g. 2018"
        />

        <Input
          label="Primary Industry / Sector (Optional)"
          value={form.sector || ''}
          onChange={(e) => onChangeField('sector', e.target.value)}
          placeholder="e.g. Electrical Engineering & Power Systems"
        />

        <Input
          label="Secondary Industry (Optional)"
          value={form.secondary_industry || ''}
          onChange={(e) => onChangeField('secondary_industry', e.target.value)}
          placeholder="e.g. Renewable Energy EPC"
        />

        <Input
          label="Primary Business Activity (Optional)"
          value={form.primary_business_activity || ''}
          onChange={(e) => onChangeField('primary_business_activity', e.target.value)}
          placeholder="e.g. Manufacturing & Turnkey Supply"
        />

        <Input
          label="Company Website (Optional)"
          value={form.website || ''}
          onChange={(e) => onChangeField('website', e.target.value)}
          placeholder="e.g. https://www.apexelectricals.in"
        />

        <Input
          label="Number of Employees (Optional)"
          type="number"
          min={0}
          value={form.employee_count ?? ''}
          onChange={(e) =>
            onChangeField('employee_count', e.target.value ? Number(e.target.value) : null)
          }
          placeholder="e.g. 42"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">
          Company Description / Business Overview (Optional)
        </label>
        <textarea
          rows={3}
          value={form.business_overview || ''}
          onChange={(e) => onChangeField('business_overview', e.target.value)}
          placeholder="Briefly describe your company capabilities, core domain expertise, and target public procurement offerings..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100 focus:border-blue-500"
        />
      </div>
    </div>
  );
};

interface AddressAndContactTabProps {
  form: CompanyCreatePayload;
  onChangeField: <K extends keyof CompanyCreatePayload>(field: K, value: CompanyCreatePayload[K]) => void;
}

const AddressFieldsGrid: React.FC<{
  address: AddressInfo;
  onChange: (updated: AddressInfo) => void;
  prefix: string;
}> = ({ address, onChange, prefix }) => {
  const set = (k: keyof AddressInfo, val: string) => onChange({ ...address, [k]: val });
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      <Input
        label={`${prefix} Address Line 1`}
        value={address.address_line_1 || ''}
        onChange={(e) => set('address_line_1', e.target.value)}
        placeholder="Plot / Door No. & Premises"
      />
      <Input
        label="Address Line 2"
        value={address.address_line_2 || ''}
        onChange={(e) => set('address_line_2', e.target.value)}
        placeholder="Phase / Industrial Estate"
      />
      <Input
        label="Building / Office Name"
        value={address.building_name || ''}
        onChange={(e) => set('building_name', e.target.value)}
        placeholder="e.g. Tech Park Tower B"
      />
      <Input
        label="Street / Area"
        value={address.street_area || ''}
        onChange={(e) => set('street_area', e.target.value)}
        placeholder="Locality / Road Name"
      />
      <Input
        label="Village / Town / City"
        value={address.city || ''}
        onChange={(e) => set('city', e.target.value)}
        placeholder="e.g. Bengaluru"
      />
      <Input
        label="District"
        value={address.district || ''}
        onChange={(e) => set('district', e.target.value)}
        placeholder="e.g. Bengaluru Urban"
      />
      <Input
        label="State"
        value={address.state || ''}
        onChange={(e) => set('state', e.target.value)}
        placeholder="e.g. Karnataka"
      />
      <Input
        label="PIN Code"
        value={address.pin_code || ''}
        onChange={(e) => set('pin_code', e.target.value)}
        placeholder="e.g. 560001"
      />
      <Input
        label="Country"
        value={address.country ?? 'India'}
        onChange={(e) => set('country', e.target.value)}
        placeholder="India"
      />
    </div>
  );
};

export const AddressAndContactTab: React.FC<AddressAndContactTabProps> = ({
  form,
  onChangeField,
}) => {
  const regAddr = form.registered_address || { country: 'India' };
  const busAddr = form.business_address || { country: 'India' };
  const sameAddr = form.business_same_as_registered ?? true;
  const primaryContact: PrimaryContactInfo = form.primary_contact || {};
  const companyContact: CompanyContactInfo = form.company_contact || {};

  return (
    <div className="space-y-6">
      {/* Registered Address */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <MapPin className="w-5 h-5 text-blue-600" />
            Registered Address (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Official address as shown on GST / Incorporation / Udyam records.
          </p>
        </div>

        <AddressFieldsGrid
          prefix="Registered"
          address={regAddr}
          onChange={(updated) => onChangeField('registered_address', updated)}
        />

        <div className="pt-3 border-t border-slate-100">
          <label className="inline-flex items-center gap-2.5 text-sm font-medium text-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={sameAddr}
              onChange={(e) => onChangeField('business_same_as_registered', e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            Business address is the same as registered address.
          </label>
        </div>

        {!sameAddr && (
          <div className="pt-4 border-t border-slate-100 space-y-4">
            <h3 className="text-sm font-bold text-slate-800">
              Separate Business / Operational Address
            </h3>
            <AddressFieldsGrid
              prefix="Operational"
              address={busAddr}
              onChange={(updated) => onChangeField('business_address', updated)}
            />
          </div>
        )}
      </div>

      {/* Contact Information */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-6">
        <div className="border-b border-slate-100 pb-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Phone className="w-5 h-5 text-blue-600" />
            Contact Information (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Leave secondary contact fields blank if not needed.
          </p>
        </div>

        <div className="space-y-4">
          <h3 className="text-sm font-semibold text-slate-800">Primary Contact</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            <Input
              label="Contact Person Name"
              value={primaryContact.name || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, name: e.target.value })
              }
              placeholder="e.g. Rajesh Kumar"
            />
            <Input
              label="Designation"
              value={primaryContact.designation || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, designation: e.target.value })
              }
              placeholder="e.g. Managing Director"
            />
            <Input
              label="Mobile Number"
              value={primaryContact.mobile || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, mobile: e.target.value })
              }
              placeholder="e.g. +91 9876543210"
            />
            <Input
              label="Alternate Mobile Number (Optional)"
              value={primaryContact.alternate_mobile || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, alternate_mobile: e.target.value })
              }
              placeholder="Optional"
            />
            <Input
              label="Official Email Address"
              type="email"
              value={primaryContact.email || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, email: e.target.value })
              }
              placeholder="e.g. bids@company.in"
            />
            <Input
              label="Alternate Email Address (Optional)"
              type="email"
              value={primaryContact.alternate_email || ''}
              onChange={(e) =>
                onChangeField('primary_contact', { ...primaryContact, alternate_email: e.target.value })
              }
              placeholder="Optional"
            />
          </div>
        </div>

        <div className="pt-4 border-t border-slate-100 space-y-4">
          <h3 className="text-sm font-semibold text-slate-800">Company Contact</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="Company Phone Number"
              value={companyContact.phone || ''}
              onChange={(e) =>
                onChangeField('company_contact', { ...companyContact, phone: e.target.value })
              }
              placeholder="e.g. 080-22334455"
            />
            <Input
              label="Company Support Email"
              type="email"
              value={companyContact.support_email || ''}
              onChange={(e) =>
                onChangeField('company_contact', { ...companyContact, support_email: e.target.value })
              }
              placeholder="e.g. info@company.in"
            />
            <Input
              label="Website"
              value={companyContact.website || form.website || ''}
              onChange={(e) =>
                onChangeField('company_contact', { ...companyContact, website: e.target.value })
              }
              placeholder="https://www.company.in"
            />
            <Input
              label="Other Contact Information"
              value={companyContact.other_info || ''}
              onChange={(e) =>
                onChangeField('company_contact', { ...companyContact, other_info: e.target.value })
              }
              placeholder="e.g. Procurement Desk / GeM Nodal Officer"
            />
          </div>
        </div>
      </div>
    </div>
  );
};

interface OwnershipTabProps {
  entityType?: string | null;
  directors: DirectorRecord[];
  onChangeDirectors: (items: DirectorRecord[]) => void;
}

export const OwnershipTab: React.FC<OwnershipTabProps> = ({
  entityType,
  directors,
  onChangeDirectors,
}) => {
  const showDinHint = doesEntityTypicallyHaveDirectors(entityType);

  const handleAdd = () => {
    onChangeDirectors([
      ...directors,
      { full_name: '', designation: '', role_type: showDinHint ? 'Director' : 'Proprietor' },
    ]);
  };

  const handleUpdate = (idx: number, field: keyof DirectorRecord, val: string) => {
    const next = [...directors];
    next[idx] = { ...next[idx], [field]: val };
    onChangeDirectors(next);
  };

  const handleRemove = (idx: number) => {
    onChangeDirectors(directors.filter((_, i) => i !== idx));
  };

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Users className="w-5 h-5 text-blue-600" />
            Ownership, Directors &amp; Authorized Persons (Optional)
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Add directors, partners, proprietors, or authorized bid signatories. Skip if not required for your entity type.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" icon={<Plus className="w-4 h-4" />} onClick={handleAdd}>
          Add Person
        </Button>
      </div>

      {directors.length === 0 ? (
        <p className="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-slate-200">
          No directors, partners, or authorized representatives added yet.
        </p>
      ) : (
        <div className="space-y-4">
          {directors.map((d, idx) => (
            <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Person #{idx + 1}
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
                  label="Full Name *"
                  value={d.full_name}
                  onChange={(e) => handleUpdate(idx, 'full_name', e.target.value)}
                  placeholder="Full legal name"
                />
                <Input
                  label="Designation"
                  value={d.designation || ''}
                  onChange={(e) => handleUpdate(idx, 'designation', e.target.value)}
                  placeholder="e.g. Managing Partner"
                />
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Role</label>
                  <select
                    value={d.role_type || 'Director'}
                    onChange={(e) => handleUpdate(idx, 'role_type', e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
                  >
                    <option value="Director">Director</option>
                    <option value="Partner">Partner</option>
                    <option value="Proprietor">Proprietor</option>
                    <option value="Authorized Signatory">Authorized Signatory</option>
                  </select>
                </div>
                {showDinHint && (
                  <Input
                    label="DIN (Where applicable)"
                    value={d.din || ''}
                    onChange={(e) => handleUpdate(idx, 'din', e.target.value)}
                    placeholder="8-digit DIN"
                  />
                )}
                <Input
                  label="PAN (Optional)"
                  value={d.pan || ''}
                  onChange={(e) => handleUpdate(idx, 'pan', e.target.value)}
                  placeholder="ABCDE1234F"
                />
                <Input
                  label="Contact Number (Optional)"
                  value={d.contact_number || ''}
                  onChange={(e) => handleUpdate(idx, 'contact_number', e.target.value)}
                  placeholder="+91 ..."
                />
                <Input
                  label="Email Address (Optional)"
                  type="email"
                  value={d.email || ''}
                  onChange={(e) => handleUpdate(idx, 'email', e.target.value)}
                  placeholder="name@company.in"
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
