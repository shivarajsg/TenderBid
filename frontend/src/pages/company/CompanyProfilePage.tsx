import React, { useEffect, useState } from 'react';
import { companyApi } from '../../api/companyApi';
import { documentsApi } from '../../api/documentsApi';
import {
  BankDetailsInput,
  CompanyCreatePayload,
  CompanyResponse,
  CompanyUpdatePayload,
} from '../../types/company';
import { DocumentCategory, DocumentResponse } from '../../types/document';
import { Button } from '../../components/common/Button';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { getErrorMessage } from '../../api/client';
import { ProfileCompletionBanner } from '../../components/company/ProfileCompletionBanner';
import {
  AddressAndContactTab,
  GeneralInformationTab,
  OwnershipTab,
} from '../../components/company/GeneralAndContactTabs';
import {
  BankingDetailsTab,
  FinancialInformationTab,
} from '../../components/company/FinanceAndBankingTabs';
import {
  InfrastructureTab,
  LicensesTab,
  ProductsServicesTab,
} from '../../components/company/OperationsTabs';
import {
  CertificationsTab,
  CompanyDocumentsTab,
  RegistrationsTab,
  WorkExperienceTab,
} from '../../components/company/CredentialsAndDocsTabs';
import {
  Award,
  Briefcase,
  Building2,
  CheckCircle2,
  Factory,
  FileBadge2,
  FolderLock,
  Landmark,
  MapPin,
  Package,
  RotateCcw,
  Save,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';

const DRAFT_STORAGE_KEY = 'tenderbid_company_profile_draft_v1';

const EMPTY_FORM: CompanyCreatePayload = {
  legal_name: '',
  trade_name: '',
  registration_number: '',
  cin_number: '',
  udyam_number: '',
  pan_number: '',
  gstin_number: '',
  tan_number: '',
  business_type: 'SMALL',
  entity_type: '',
  ownership_type: '',
  sector: '',
  secondary_industry: '',
  primary_business_activity: '',
  website: '',
  incorporation_date: null,
  year_of_establishment: null,
  employee_count: null,
  business_overview: '',
  registered_address: { country: 'India' },
  business_same_as_registered: true,
  business_address: { country: 'India' },
  primary_contact: {},
  company_contact: {},
  financial_summary: {},
  operational_summary: {},
  directors: [],
  registrations: [],
  annual_turnover: [],
  products_services: [],
  facilities: [],
  certifications: [],
  work_experience: [],
  licenses: [],
};

function responseToForm(data: CompanyResponse): CompanyCreatePayload {
  return {
    legal_name: data.legal_name || '',
    trade_name: data.trade_name || '',
    registration_number: data.registration_number || '',
    cin_number: data.cin_number || '',
    udyam_number: data.udyam_number || '',
    pan_number: data.pan_number || '',
    gstin_number: data.gstin_number || '',
    tan_number: data.tan_number || '',
    business_type: data.business_type || 'SMALL',
    entity_type: data.entity_type || '',
    ownership_type: data.ownership_type || '',
    sector: data.sector || '',
    secondary_industry: data.secondary_industry || '',
    primary_business_activity: data.primary_business_activity || '',
    website: data.website || '',
    incorporation_date: data.incorporation_date || null,
    year_of_establishment: data.year_of_establishment ?? null,
    employee_count: data.employee_count ?? null,
    business_overview: data.business_overview || '',
    registered_address: data.registered_address || { country: 'India' },
    business_same_as_registered: data.business_same_as_registered ?? true,
    business_address: data.business_address || { country: 'India' },
    primary_contact: data.primary_contact || {},
    company_contact: data.company_contact || {},
    financial_summary: data.financial_summary || {},
    operational_summary: data.operational_summary || {},
    directors: data.directors || [],
    registrations: data.registrations || [],
    annual_turnover: data.annual_turnover || [],
    products_services: data.products_services || [],
    facilities: data.facilities || [],
    certifications: data.certifications || [],
    work_experience: data.work_experience || [],
    licenses: data.licenses || [],
  };
}

function responseToBankInput(data: CompanyResponse): BankDetailsInput {
  return {
    bank_name: data.bank_details?.bank_name || '',
    account_holder_name: data.bank_details?.account_holder_name || '',
    account_number: '',
    confirm_account_number: '',
    ifsc_code: data.bank_details?.ifsc_code || '',
    branch_name: data.bank_details?.branch_name || '',
    branch_address: data.bank_details?.branch_address || '',
    account_type: data.bank_details?.account_type || '',
  };
}

const TABS = [
  { id: 'general', label: 'General Information', icon: Building2 },
  { id: 'address-contact', label: 'Address & Contact', icon: MapPin },
  { id: 'ownership', label: 'Ownership & Management', icon: Users },
  { id: 'registrations', label: 'Registrations', icon: ShieldCheck },
  { id: 'financial', label: 'Financial Information', icon: TrendingUp },
  { id: 'banking', label: 'Banking Details', icon: Landmark },
  { id: 'products-services', label: 'Products & Services', icon: Package },
  { id: 'infrastructure', label: 'Infrastructure', icon: Factory },
  { id: 'certifications', label: 'Certifications', icon: Award },
  { id: 'work-experience', label: 'Work Experience', icon: Briefcase },
  { id: 'licenses', label: 'Licenses & Approvals', icon: FileBadge2 },
  { id: 'documents', label: 'Documents', icon: FolderLock },
] as const;

type TabId = (typeof TABS)[number]['id'];

export const CompanyProfilePage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [activeTab, setActiveTab] = useState<TabId>('general');
  const [company, setCompany] = useState<CompanyResponse | null>(null);
  const [vaultDocuments, setVaultDocuments] = useState<DocumentResponse[]>([]);
  const [form, setForm] = useState<CompanyCreatePayload>(EMPTY_FORM);
  const [bankInput, setBankInput] = useState<BankDetailsInput>({});
  const [hasUnsavedDraft, setHasUnsavedDraft] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const loadVaultDocuments = async () => {
    try {
      const docs = await documentsApi.listDocuments();
      setVaultDocuments(docs);
    } catch {
      setVaultDocuments([]);
    }
  };

  useEffect(() => {
    async function fetchCompany() {
      setLoading(true);
      setError(null);
      try {
        const data = await companyApi.getProfile();
        setCompany(data);
        const serverForm = responseToForm(data);
        const serverBank = responseToBankInput(data);

        // Restore local unsaved draft if user previously edited fields for this company
        try {
          const rawDraft = localStorage.getItem(DRAFT_STORAGE_KEY);
          if (rawDraft) {
            const parsed = JSON.parse(rawDraft);
            if (parsed?.companyId === data.id && parsed?.form) {
              setForm(parsed.form);
              setBankInput(parsed.bankInput || serverBank);
              setHasUnsavedDraft(true);
            } else {
              setForm(serverForm);
              setBankInput(serverBank);
            }
          } else {
            setForm(serverForm);
            setBankInput(serverBank);
          }
        } catch {
          setForm(serverForm);
          setBankInput(serverBank);
        }

        await loadVaultDocuments();
      } catch {
        setCompany(null);
        try {
          const rawDraft = localStorage.getItem(DRAFT_STORAGE_KEY);
          if (rawDraft) {
            const parsed = JSON.parse(rawDraft);
            if (!parsed?.companyId && parsed?.form) {
              setForm(parsed.form);
              setBankInput(parsed.bankInput || {});
              setHasUnsavedDraft(true);
            }
          }
        } catch {
          // ignore storage error
        }
      } finally {
        setLoading(false);
      }
    }
    fetchCompany();
  }, []);

  const persistDraft = (nextForm: CompanyCreatePayload, nextBank: BankDetailsInput) => {
    setHasUnsavedDraft(true);
    try {
      localStorage.setItem(
        DRAFT_STORAGE_KEY,
        JSON.stringify({
          companyId: company?.id || null,
          form: nextForm,
          bankInput: nextBank,
        })
      );
    } catch {
      // ignore storage quota errors
    }
  };

  const clearDraft = () => {
    setHasUnsavedDraft(false);
    try {
      localStorage.removeItem(DRAFT_STORAGE_KEY);
    } catch {
      // ignore
    }
  };

  const updateFormField = <K extends keyof CompanyCreatePayload>(
    field: K,
    value: CompanyCreatePayload[K]
  ) => {
    const next = { ...form, [field]: value };
    setForm(next);
    persistDraft(next, bankInput);
  };

  const handleBankChange = (nextBank: BankDetailsInput) => {
    setBankInput(nextBank);
    persistDraft(form, nextBank);
  };

  const handleDiscardDraft = () => {
    clearDraft();
    if (company) {
      setForm(responseToForm(company));
      setBankInput(responseToBankInput(company));
    } else {
      setForm(EMPTY_FORM);
      setBankInput({});
    }
    setError(null);
    setSuccessMsg(null);
  };

  const buildSectionUpdatePayload = (tab: TabId): CompanyUpdatePayload => {
    switch (tab) {
      case 'general':
        return {
          legal_name: form.legal_name,
          trade_name: form.trade_name,
          registration_number: form.registration_number,
          cin_number: form.cin_number,
          udyam_number: form.udyam_number,
          pan_number: form.pan_number,
          gstin_number: form.gstin_number,
          tan_number: form.tan_number,
          business_type: form.business_type,
          entity_type: form.entity_type,
          ownership_type: form.ownership_type,
          sector: form.sector,
          secondary_industry: form.secondary_industry,
          primary_business_activity: form.primary_business_activity,
          website: form.website,
          incorporation_date: form.incorporation_date,
          year_of_establishment: form.year_of_establishment,
          employee_count: form.employee_count,
          business_overview: form.business_overview,
        };
      case 'address-contact':
        return {
          registered_address: form.registered_address,
          business_same_as_registered: form.business_same_as_registered,
          business_address: form.business_address,
          primary_contact: form.primary_contact,
          company_contact: form.company_contact,
        };
      case 'ownership':
        return { directors: form.directors || [] };
      case 'registrations':
        return { registrations: form.registrations || [] };
      case 'financial':
        return {
          annual_turnover: (form.annual_turnover || []).map((t) => ({
            ...t,
            turnover_inr: Number(t.turnover_inr || 0),
          })),
          financial_summary: form.financial_summary,
        };
      case 'banking':
        return { bank_details: bankInput };
      case 'products-services':
        return { products_services: form.products_services || [] };
      case 'infrastructure':
        return {
          operational_summary: form.operational_summary,
          facilities: form.facilities || [],
        };
      case 'certifications':
        return { certifications: form.certifications || [] };
      case 'work-experience':
        return {
          work_experience: (form.work_experience || []).map((w) => ({
            ...w,
            contract_value_inr: Number(w.contract_value_inr || 0),
          })),
        };
      case 'licenses':
        return { licenses: form.licenses || [] };
      default:
        return {};
    }
  };

  const handleSave = async (mode: 'section' | 'all' = 'section') => {
    setError(null);
    setSuccessMsg(null);

    if (!form.legal_name.trim()) {
      setError('Legal Company Name is required before saving.');
      setActiveTab('general');
      return;
    }

    const acct = (bankInput.account_number || '').trim();
    const confirm = (bankInput.confirm_account_number || '').trim();
    if (acct && !acct.startsWith('X') && confirm && acct !== confirm) {
      setError('Bank Account Number and Confirm Account Number do not match.');
      setActiveTab('banking');
      return;
    }

    setSaving(true);
    try {
      if (!company) {
        const createPayload: CompanyCreatePayload = {
          ...form,
          bank_details:
            bankInput.bank_name || bankInput.account_holder_name || acct || bankInput.ifsc_code
              ? bankInput
              : undefined,
        };
        const created = await companyApi.createProfile(createPayload);
        setCompany(created);
        setForm(responseToForm(created));
        setBankInput(responseToBankInput(created));
        clearDraft();
        setSuccessMsg('Company profile created. You can fill in remaining optional sections anytime.');
      } else {
        const payload: CompanyUpdatePayload =
          mode === 'section' && activeTab !== 'documents'
            ? buildSectionUpdatePayload(activeTab)
            : {
                ...form,
                bank_details: bankInput,
              };
        const updated = await companyApi.updateProfile(payload);
        setCompany(updated);
        if (mode === 'all') {
          setForm(responseToForm(updated));
        } else {
          // Keep other section edits if user switched tabs without saving; sync saved company snapshot
          const synced = responseToForm(updated);
          setForm((prev) => ({
            ...prev,
            ...buildSectionUpdatePayload(activeTab),
            // Refresh server IDs/verification flags for the saved section
            directors: activeTab === 'ownership' ? synced.directors : prev.directors,
            registrations: activeTab === 'registrations' ? synced.registrations : prev.registrations,
            annual_turnover: activeTab === 'financial' ? synced.annual_turnover : prev.annual_turnover,
            products_services: activeTab === 'products-services' ? synced.products_services : prev.products_services,
            facilities: activeTab === 'infrastructure' ? synced.facilities : prev.facilities,
            certifications: activeTab === 'certifications' ? synced.certifications : prev.certifications,
            work_experience: activeTab === 'work-experience' ? synced.work_experience : prev.work_experience,
            licenses: activeTab === 'licenses' ? synced.licenses : prev.licenses,
          }));
        }
        setBankInput(responseToBankInput(updated));
        clearDraft();
        setSuccessMsg(
          mode === 'section'
            ? `${TABS.find((t) => t.id === activeTab)?.label || 'Section'} saved successfully.`
            : 'Company profile updated successfully.'
        );
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleClearBank = async () => {
    const emptyBank: BankDetailsInput = {
      bank_name: '',
      account_holder_name: '',
      account_number: '',
      confirm_account_number: '',
      ifsc_code: '',
      branch_name: '',
      branch_address: '',
      account_type: '',
    };
    setBankInput(emptyBank);
    if (company) {
      setSaving(true);
      setError(null);
      try {
        const updated = await companyApi.updateProfile({ bank_details: emptyBank });
        setCompany(updated);
        setBankInput(responseToBankInput(updated));
        setSuccessMsg('Banking details cleared.');
      } catch (err: unknown) {
        setError(getErrorMessage(err));
      } finally {
        setSaving(false);
      }
    }
  };

  const handleUploadVaultFile = async (
    file: File,
    category: DocumentCategory,
    options?: { valid_from?: string; valid_until?: string }
  ): Promise<DocumentResponse | null> => {
    setError(null);
    try {
      const doc = await documentsApi.uploadDocument(file, category, options);
      await loadVaultDocuments();
      if (company) {
        const refreshed = await companyApi.getProfile();
        setCompany(refreshed);
      }
      setSuccessMsg(`Document "${doc.original_filename}" uploaded to Company Document Vault.`);
      return doc;
    } catch (err: unknown) {
      setError(getErrorMessage(err));
      return null;
    }
  };

  const handleDeleteVaultDocument = async (docId: string, filename: string) => {
    if (!window.confirm(`Remove "${filename}" from Company Document Vault?`)) return;
    setError(null);
    try {
      await documentsApi.deleteDocument(docId);
      await loadVaultDocuments();
      if (company) {
        const refreshed = await companyApi.getProfile();
        setCompany(refreshed);
      }
      setSuccessMsg(`Document "${filename}" removed.`);
    } catch (err: unknown) {
      setError(getErrorMessage(err));
    }
  };

  if (loading) {
    return <LoadingSpinner message="Loading company profile management system..." />;
  }

  return (
    <div className="space-y-6 w-full max-w-full min-w-0">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">MSME Company Profile</h1>
          <p className="text-sm text-slate-500 mt-1">
            Comprehensive business information management system powering compliance evaluation &amp; tender matching
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasUnsavedDraft && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              icon={<RotateCcw className="w-4 h-4" />}
              onClick={handleDiscardDraft}
            >
              Cancel Edits
            </Button>
          )}
          <Button
            type="button"
            variant="primary"
            size="md"
            isLoading={saving}
            icon={<Save className="w-4 h-4" />}
            onClick={() => handleSave(company ? 'section' : 'all')}
          >
            {company ? 'Save This Section' : 'Save Profile'}
          </Button>
        </div>
      </div>

      {error && <ErrorAlert message={error} onDismiss={() => setError(null)} />}

      {successMsg && (
        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Section 14: Profile Completion Indicator */}
      <ProfileCompletionBanner
        completion={company?.profile_completion}
        hasUnsavedDraft={hasUnsavedDraft}
        onSelectTab={(tabId) => setActiveTab(tabId as TabId)}
        onDiscardDraft={handleDiscardDraft}
      />

      {/* Responsive 12-Tab Navigation */}
      <div className="bg-white rounded-2xl border border-slate-200 p-2 shadow-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold transition-colors whitespace-nowrap cursor-pointer ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-xs'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Active Section Form Panel */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSave(company ? 'section' : 'all');
        }}
        className="space-y-6"
      >
        {activeTab === 'general' && (
          <GeneralInformationTab
            form={form}
            yearsInBusiness={company?.years_in_business}
            onChangeField={updateFormField}
          />
        )}

        {activeTab === 'address-contact' && (
          <AddressAndContactTab form={form} onChangeField={updateFormField} />
        )}

        {activeTab === 'ownership' && (
          <OwnershipTab
            entityType={form.entity_type}
            directors={form.directors || []}
            onChangeDirectors={(items) => updateFormField('directors', items)}
          />
        )}

        {activeTab === 'registrations' && (
          <RegistrationsTab
            registrations={form.registrations || []}
            vaultDocuments={vaultDocuments}
            hasSavedCompany={Boolean(company)}
            onChange={(items) => updateFormField('registrations', items)}
            onUploadVaultFile={handleUploadVaultFile}
          />
        )}

        {activeTab === 'financial' && (
          <FinancialInformationTab
            turnovers={form.annual_turnover || []}
            financialSummary={form.financial_summary || {}}
            vaultDocuments={vaultDocuments}
            hasSavedCompany={Boolean(company)}
            onChangeTurnovers={(items) => updateFormField('annual_turnover', items)}
            onChangeSummary={(summary) => updateFormField('financial_summary', summary)}
            onUploadVaultFile={handleUploadVaultFile}
          />
        )}

        {activeTab === 'banking' && (
          <BankingDetailsTab
            bankInput={bankInput}
            savedBank={company?.bank_details}
            onChangeBank={handleBankChange}
            onClearBank={handleClearBank}
          />
        )}

        {activeTab === 'products-services' && (
          <ProductsServicesTab
            items={form.products_services || []}
            onChange={(items) => updateFormField('products_services', items)}
          />
        )}

        {activeTab === 'infrastructure' && (
          <InfrastructureTab
            summary={form.operational_summary || {}}
            facilities={form.facilities || []}
            onChangeSummary={(summary) => updateFormField('operational_summary', summary)}
            onChangeFacilities={(items) => updateFormField('facilities', items)}
          />
        )}

        {activeTab === 'certifications' && (
          <CertificationsTab
            certifications={form.certifications || []}
            vaultDocuments={vaultDocuments}
            hasSavedCompany={Boolean(company)}
            onChange={(items) => updateFormField('certifications', items)}
            onUploadVaultFile={handleUploadVaultFile}
          />
        )}

        {activeTab === 'work-experience' && (
          <WorkExperienceTab
            projects={form.work_experience || []}
            vaultDocuments={vaultDocuments}
            hasSavedCompany={Boolean(company)}
            onChange={(items) => updateFormField('work_experience', items)}
            onUploadVaultFile={handleUploadVaultFile}
          />
        )}

        {activeTab === 'licenses' && (
          <LicensesTab
            sector={form.sector}
            primaryActivity={form.primary_business_activity}
            productsServices={form.products_services || []}
            licenses={form.licenses || []}
            vaultDocuments={vaultDocuments}
            hasSavedCompany={Boolean(company)}
            onChange={(items) => updateFormField('licenses', items)}
            onUploadVaultFile={handleUploadVaultFile}
          />
        )}

        {activeTab === 'documents' && (
          <CompanyDocumentsTab
            hasSavedCompany={Boolean(company)}
            vaultDocuments={vaultDocuments}
            onUploadDocument={handleUploadVaultFile}
            onDeleteDocument={handleDeleteVaultDocument}
          />
        )}

        {/* Sticky Bottom Save Footer */}
        {activeTab !== 'documents' && (
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200">
            <span className="text-xs text-slate-500">
              {company
                ? 'Saving updates only this section and preserves all other saved company records.'
                : 'Fill in only what you have right now and save. You can complete other sections anytime.'}
            </span>
            <div className="flex items-center gap-3">
              {company && (
                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  isLoading={saving}
                  onClick={() => handleSave('all')}
                >
                  Save All Sections
                </Button>
              )}
              <Button
                type="submit"
                size="lg"
                isLoading={saving}
                icon={<Save className="w-4 h-4" />}
              >
                {company ? 'Save Changes' : 'Save Company Profile'}
              </Button>
            </div>
          </div>
        )}
      </form>
    </div>
  );
};
