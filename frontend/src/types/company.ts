export interface AddressInfo {
  address_line_1?: string | null;
  address_line_2?: string | null;
  building_name?: string | null;
  street_area?: string | null;
  city?: string | null;
  district?: string | null;
  state?: string | null;
  pin_code?: string | null;
  country?: string | null;
}

export interface PrimaryContactInfo {
  name?: string | null;
  designation?: string | null;
  mobile?: string | null;
  alternate_mobile?: string | null;
  email?: string | null;
  alternate_email?: string | null;
}

export interface CompanyContactInfo {
  phone?: string | null;
  support_email?: string | null;
  website?: string | null;
  other_info?: string | null;
}

export interface DirectorRecord {
  id?: string;
  full_name: string;
  designation?: string | null;
  role_type: string;
  din?: string | null;
  pan?: string | null;
  contact_number?: string | null;
  email?: string | null;
}

export interface RegistrationRecord {
  id?: string;
  registration_type: string;
  registration_number?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  expiry_date?: string | null;
  status: string;
  document_id?: string | null;
  is_verified?: boolean;
}

export interface TurnoverRecord {
  id?: string;
  fiscal_year: string;
  turnover_inr: number;
  currency?: string;
  audit_status?: string;
  document_id?: string | null;
}

export interface FinancialSummaryInfo {
  average_annual_turnover_inr?: number | null;
  net_worth_inr?: number | null;
  paid_up_capital_inr?: number | null;
  working_capital_inr?: number | null;
  annual_revenue_inr?: number | null;
  profit_loss_inr?: number | null;
  previous_year_revenue_inr?: number | null;
  notes?: string | null;
}

export interface BankDetailsInput {
  bank_name?: string | null;
  account_holder_name?: string | null;
  account_number?: string | null;
  confirm_account_number?: string | null;
  ifsc_code?: string | null;
  branch_name?: string | null;
  branch_address?: string | null;
  account_type?: string | null;
}

export interface BankDetailsResponse {
  bank_name?: string | null;
  account_holder_name?: string | null;
  account_number_masked?: string | null;
  has_account_number: boolean;
  ifsc_code?: string | null;
  branch_name?: string | null;
  branch_address?: string | null;
  account_type?: string | null;
}

export interface ProductServiceRecord {
  id?: string;
  name: string;
  category?: string | null;
  description?: string | null;
  industry?: string | null;
  offering_type: string;
  production_capacity?: string | null;
  service_capacity?: string | null;
  technical_specifications?: string | null;
  geographic_coverage?: string | null;
}

export interface FacilityRecord {
  id?: string;
  facility_type: string;
  name: string;
  location?: string | null;
  capacity_or_specs?: string | null;
  details?: string | null;
}

export interface OperationalSummaryInfo {
  total_workforce?: number | null;
  technical_staff?: number | null;
  geographic_coverage?: string | null;
  other_capabilities?: string | null;
}

export interface CertificationRecord {
  id?: string;
  name: string;
  certificate_number?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  valid_until?: string | null;
  status?: string;
  document_id?: string | null;
  description?: string | null;
}

export interface WorkExperienceRecord {
  id?: string;
  project_title: string;
  client_name: string;
  client_type?: string | null;
  description?: string | null;
  location?: string | null;
  contract_value_inr: number;
  start_date?: string | null;
  completion_date?: string | null;
  project_status?: string;
  industry?: string | null;
  work_performed?: string | null;
  work_order_number?: string | null;
  completion_certificate_doc_id?: string | null;
  supporting_doc_id?: string | null;
}

export interface LicenseRecord {
  id?: string;
  license_type: string;
  license_name: string;
  license_number?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  expiry_date?: string | null;
  status: string;
  document_id?: string | null;
}

export interface ProfileCompletionSection {
  key: string;
  label: string;
  status: 'COMPLETED' | 'PARTIAL' | 'PENDING' | string;
  completed_fields: number;
  total_fields: number;
  tab_id: string;
}

export interface ProfileCompletionResponse {
  percentage: number;
  completed_sections: number;
  total_sections: number;
  sections: ProfileCompletionSection[];
}

export interface CompanyCreatePayload {
  legal_name: string;
  trade_name?: string | null;
  registration_number?: string | null;
  cin_number?: string | null;
  udyam_number?: string | null;
  pan_number?: string | null;
  gstin_number?: string | null;
  tan_number?: string | null;
  business_type?: string;
  entity_type?: string | null;
  ownership_type?: string | null;
  sector?: string | null;
  secondary_industry?: string | null;
  primary_business_activity?: string | null;
  website?: string | null;
  incorporation_date?: string | null;
  year_of_establishment?: number | null;
  employee_count?: number | null;
  business_overview?: string | null;
  registered_address?: AddressInfo | null;
  business_same_as_registered?: boolean;
  business_address?: AddressInfo | null;
  primary_contact?: PrimaryContactInfo | null;
  company_contact?: CompanyContactInfo | null;
  financial_summary?: FinancialSummaryInfo | null;
  bank_details?: BankDetailsInput | null;
  operational_summary?: OperationalSummaryInfo | null;
  directors?: DirectorRecord[];
  registrations?: RegistrationRecord[];
  annual_turnover?: TurnoverRecord[];
  products_services?: ProductServiceRecord[];
  facilities?: FacilityRecord[];
  certifications?: CertificationRecord[];
  work_experience?: WorkExperienceRecord[];
  licenses?: LicenseRecord[];
}

export type CompanyUpdatePayload = Partial<CompanyCreatePayload>;

export interface CompanyResponse {
  id: string;
  owner_id: string;
  legal_name: string;
  trade_name?: string | null;
  registration_number?: string | null;
  cin_number?: string | null;
  udyam_number?: string | null;
  pan_number?: string | null;
  gstin_number?: string | null;
  tan_number?: string | null;
  business_type: string;
  entity_type?: string | null;
  ownership_type?: string | null;
  sector?: string | null;
  secondary_industry?: string | null;
  primary_business_activity?: string | null;
  website?: string | null;
  incorporation_date?: string | null;
  year_of_establishment?: number | null;
  employee_count?: number | null;
  business_overview?: string | null;
  years_in_business: number;
  registered_address?: AddressInfo | null;
  business_same_as_registered?: boolean;
  business_address?: AddressInfo | null;
  primary_contact?: PrimaryContactInfo | null;
  company_contact?: CompanyContactInfo | null;
  financial_summary?: FinancialSummaryInfo | null;
  bank_details?: BankDetailsResponse | null;
  operational_summary?: OperationalSummaryInfo | null;
  directors?: DirectorRecord[];
  registrations?: RegistrationRecord[];
  annual_turnover: TurnoverRecord[];
  products_services?: ProductServiceRecord[];
  facilities?: FacilityRecord[];
  certifications: CertificationRecord[];
  work_experience: WorkExperienceRecord[];
  licenses?: LicenseRecord[];
  profile_completion?: ProfileCompletionResponse | null;
  created_at: string;
  updated_at: string;
}
