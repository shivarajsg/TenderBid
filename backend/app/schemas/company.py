from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _empty_to_none(v: Any) -> Any:
    if isinstance(v, str) and not v.strip():
        return None
    return v


class AddressInfo(BaseModel):
    """Structured registered or operational address."""
    address_line_1: Optional[str] = Field(default=None, max_length=255)
    address_line_2: Optional[str] = Field(default=None, max_length=255)
    building_name: Optional[str] = Field(default=None, max_length=150)
    street_area: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=120)
    district: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    pin_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default="India", max_length=100)


class PrimaryContactInfo(BaseModel):
    """Primary authorized contact person."""
    name: Optional[str] = Field(default=None, max_length=150)
    designation: Optional[str] = Field(default=None, max_length=120)
    mobile: Optional[str] = Field(default=None, max_length=30)
    alternate_mobile: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    alternate_email: Optional[str] = Field(default=None, max_length=255)


class CompanyContactInfo(BaseModel):
    """General corporate contact channels."""
    phone: Optional[str] = Field(default=None, max_length=30)
    support_email: Optional[str] = Field(default=None, max_length=255)
    website: Optional[str] = Field(default=None, max_length=255)
    other_info: Optional[str] = Field(default=None, max_length=500)


class DirectorRecord(BaseModel):
    """Director, partner, proprietor, or authorized signatory."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    full_name: str = Field(min_length=1, max_length=255)
    designation: Optional[str] = Field(default=None, max_length=120)
    role_type: str = Field(default="Director", max_length=80)
    din: Optional[str] = Field(default=None, max_length=30)
    pan: Optional[str] = Field(default=None, max_length=20)
    contact_number: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)


class RegistrationRecord(BaseModel):
    """Government registration or statutory approval."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    registration_type: str = Field(min_length=1, max_length=100)
    registration_number: Optional[str] = Field(default=None, max_length=120)
    issuing_authority: Optional[str] = Field(default=None, max_length=255)
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    status: str = Field(default="ACTIVE", max_length=50)
    document_id: Optional[UUID] = None
    is_verified: bool = Field(default=False)

    @field_validator("issue_date", "expiry_date", "document_id", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class TurnoverRecord(BaseModel):
    """Annual turnover entry (compatible with legacy & expanded financial schema)."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    fiscal_year: str = Field(description="e.g. 2024-2025")
    turnover_inr: float = Field(ge=0, description="Annual turnover in INR")
    currency: str = Field(default="INR")
    audit_status: str = Field(default="AUDITED")
    document_id: Optional[UUID] = Field(default=None)

    @field_validator("document_id", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class FinancialSummaryInfo(BaseModel):
    """Optional additional corporate financial figures (INR)."""
    average_annual_turnover_inr: Optional[float] = Field(default=None, ge=0)
    net_worth_inr: Optional[float] = Field(default=None)
    paid_up_capital_inr: Optional[float] = Field(default=None, ge=0)
    working_capital_inr: Optional[float] = Field(default=None)
    annual_revenue_inr: Optional[float] = Field(default=None, ge=0)
    profit_loss_inr: Optional[float] = Field(default=None)
    previous_year_revenue_inr: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=2000)


class BankDetailsInput(BaseModel):
    """Optional banking details payload (raw account number validated, never returned unmasked)."""
    bank_name: Optional[str] = Field(default=None, max_length=150)
    account_holder_name: Optional[str] = Field(default=None, max_length=150)
    account_number: Optional[str] = Field(default=None, max_length=40)
    confirm_account_number: Optional[str] = Field(default=None, max_length=40)
    ifsc_code: Optional[str] = Field(default=None, max_length=20)
    branch_name: Optional[str] = Field(default=None, max_length=150)
    branch_address: Optional[str] = Field(default=None, max_length=255)
    account_type: Optional[str] = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def validate_account_match(self) -> "BankDetailsInput":
        acct = (self.account_number or "").strip()
        confirm = (self.confirm_account_number or "").strip()
        if acct and not acct.startswith("X") and not acct.startswith("*"):
            if confirm and acct != confirm:
                raise ValueError("Account Number and Confirm Account Number must match")
        return self


class BankDetailsResponse(BaseModel):
    """Masked outbound representation of bank details (never exposes raw account number)."""
    bank_name: Optional[str] = None
    account_holder_name: Optional[str] = None
    account_number_masked: Optional[str] = None
    has_account_number: bool = False
    ifsc_code: Optional[str] = None
    branch_name: Optional[str] = None
    branch_address: Optional[str] = None
    account_type: Optional[str] = None


class ProductServiceRecord(BaseModel):
    """Product, service, or business capability offered by the company."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    name: str = Field(min_length=1, max_length=255)
    category: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    industry: Optional[str] = Field(default=None, max_length=120)
    offering_type: str = Field(default="SERVICE_PROVIDER", max_length=50)
    production_capacity: Optional[str] = Field(default=None, max_length=255)
    service_capacity: Optional[str] = Field(default=None, max_length=255)
    technical_specifications: Optional[str] = Field(default=None, max_length=2000)
    geographic_coverage: Optional[str] = Field(default=None, max_length=255)


class FacilityRecord(BaseModel):
    """Operational facility, factory, office, warehouse, machinery, or testing unit."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    facility_type: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    capacity_or_specs: Optional[str] = Field(default=None, max_length=1000)
    details: Optional[str] = Field(default=None, max_length=1500)


class OperationalSummaryInfo(BaseModel):
    """Overall workforce and operational coverage summary."""
    total_workforce: Optional[int] = Field(default=None, ge=0)
    technical_staff: Optional[int] = Field(default=None, ge=0)
    geographic_coverage: Optional[str] = Field(default=None, max_length=255)
    other_capabilities: Optional[str] = Field(default=None, max_length=2000)


class CertificationRecord(BaseModel):
    """Corporate or quality certification credential."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    name: str = Field(description="e.g. ISO 9001:2015")
    certificate_number: Optional[str] = Field(default=None, max_length=120)
    issuing_authority: Optional[str] = Field(default=None)
    issue_date: Optional[date] = Field(default=None)
    valid_until: Optional[date] = Field(default=None)
    status: str = Field(default="ACTIVE", max_length=50)
    document_id: Optional[UUID] = Field(default=None)
    description: Optional[str] = Field(default=None, max_length=1500)

    @field_validator("issue_date", "valid_until", "document_id", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class WorkExperienceRecord(BaseModel):
    """Past completed or ongoing work contract."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    project_title: str
    client_name: str
    client_type: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = Field(default=None, max_length=2000)
    location: Optional[str] = Field(default=None, max_length=255)
    contract_value_inr: float = Field(default=0.0, ge=0)
    start_date: Optional[date] = None
    completion_date: Optional[date] = None
    project_status: str = Field(default="COMPLETED", max_length=40)
    industry: Optional[str] = Field(default=None, max_length=120)
    work_performed: Optional[str] = Field(default=None, max_length=1500)
    work_order_number: Optional[str] = Field(default=None, max_length=120)
    completion_certificate_doc_id: Optional[UUID] = None
    supporting_doc_id: Optional[UUID] = None

    @field_validator("start_date", "completion_date", "completion_certificate_doc_id", "supporting_doc_id", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class LicenseRecord(BaseModel):
    """Regulatory license or industry permit."""
    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = None
    license_type: str = Field(min_length=1, max_length=120)
    license_name: str = Field(min_length=1, max_length=255)
    license_number: Optional[str] = Field(default=None, max_length=120)
    issuing_authority: Optional[str] = Field(default=None, max_length=255)
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    status: str = Field(default="ACTIVE", max_length=50)
    document_id: Optional[UUID] = None

    @field_validator("issue_date", "expiry_date", "document_id", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class ProfileCompletionSection(BaseModel):
    """Completion breakdown for a single company profile section."""
    key: str
    label: str
    status: str  # COMPLETED, PARTIAL, PENDING
    completed_fields: int
    total_fields: int
    tab_id: str


class ProfileCompletionResponse(BaseModel):
    """Informational completion score across business profile sections."""
    percentage: int
    completed_sections: int
    total_sections: int
    sections: List[ProfileCompletionSection]


class CompanyCreateRequest(BaseModel):
    """Payload to create an MSME company profile (allows partial saving)."""
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: Optional[str] = Field(default=None, max_length=255)
    registration_number: Optional[str] = Field(default=None, max_length=100)
    cin_number: Optional[str] = Field(default=None, max_length=50)
    udyam_number: Optional[str] = Field(default=None, max_length=50)
    pan_number: Optional[str] = Field(default=None, max_length=20)
    gstin_number: Optional[str] = Field(default=None, max_length=30)
    tan_number: Optional[str] = Field(default=None, max_length=20)
    business_type: str = Field(default="SMALL")
    entity_type: Optional[str] = Field(default=None, max_length=80)
    ownership_type: Optional[str] = Field(default=None, max_length=80)
    sector: Optional[str] = Field(default=None, max_length=100)
    secondary_industry: Optional[str] = Field(default=None, max_length=120)
    primary_business_activity: Optional[str] = Field(default=None, max_length=255)
    website: Optional[str] = Field(default=None, max_length=255)
    incorporation_date: Optional[date] = None
    year_of_establishment: Optional[int] = Field(default=None, ge=1800, le=2100)
    employee_count: Optional[int] = Field(default=None, ge=0)
    business_overview: Optional[str] = Field(default=None, max_length=4000)

    registered_address: Optional[AddressInfo] = None
    business_same_as_registered: bool = True
    business_address: Optional[AddressInfo] = None
    primary_contact: Optional[PrimaryContactInfo] = None
    company_contact: Optional[CompanyContactInfo] = None
    financial_summary: Optional[FinancialSummaryInfo] = None
    bank_details: Optional[BankDetailsInput] = None
    operational_summary: Optional[OperationalSummaryInfo] = None

    directors: List[DirectorRecord] = Field(default_factory=list)
    registrations: List[RegistrationRecord] = Field(default_factory=list)
    annual_turnover: List[TurnoverRecord] = Field(default_factory=list)
    products_services: List[ProductServiceRecord] = Field(default_factory=list)
    facilities: List[FacilityRecord] = Field(default_factory=list)
    certifications: List[CertificationRecord] = Field(default_factory=list)
    work_experience: List[WorkExperienceRecord] = Field(default_factory=list)
    licenses: List[LicenseRecord] = Field(default_factory=list)

    @field_validator("registration_number", "sector", "incorporation_date", "year_of_establishment", "employee_count", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class CompanyUpdateRequest(BaseModel):
    """Payload to update an MSME company profile (partial section updates preserve existing data)."""
    legal_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    trade_name: Optional[str] = Field(default=None, max_length=255)
    registration_number: Optional[str] = Field(default=None, max_length=100)
    cin_number: Optional[str] = Field(default=None, max_length=50)
    udyam_number: Optional[str] = Field(default=None, max_length=50)
    pan_number: Optional[str] = Field(default=None, max_length=20)
    gstin_number: Optional[str] = Field(default=None, max_length=30)
    tan_number: Optional[str] = Field(default=None, max_length=20)
    business_type: Optional[str] = None
    entity_type: Optional[str] = Field(default=None, max_length=80)
    ownership_type: Optional[str] = Field(default=None, max_length=80)
    sector: Optional[str] = Field(default=None, max_length=100)
    secondary_industry: Optional[str] = Field(default=None, max_length=120)
    primary_business_activity: Optional[str] = Field(default=None, max_length=255)
    website: Optional[str] = Field(default=None, max_length=255)
    incorporation_date: Optional[date] = None
    year_of_establishment: Optional[int] = Field(default=None, ge=1800, le=2100)
    employee_count: Optional[int] = Field(default=None, ge=0)
    business_overview: Optional[str] = Field(default=None, max_length=4000)

    registered_address: Optional[AddressInfo] = None
    business_same_as_registered: Optional[bool] = None
    business_address: Optional[AddressInfo] = None
    primary_contact: Optional[PrimaryContactInfo] = None
    company_contact: Optional[CompanyContactInfo] = None
    financial_summary: Optional[FinancialSummaryInfo] = None
    bank_details: Optional[BankDetailsInput] = None
    operational_summary: Optional[OperationalSummaryInfo] = None

    directors: Optional[List[DirectorRecord]] = None
    registrations: Optional[List[RegistrationRecord]] = None
    annual_turnover: Optional[List[TurnoverRecord]] = None
    products_services: Optional[List[ProductServiceRecord]] = None
    facilities: Optional[List[FacilityRecord]] = None
    certifications: Optional[List[CertificationRecord]] = None
    work_experience: Optional[List[WorkExperienceRecord]] = None
    licenses: Optional[List[LicenseRecord]] = None

    @field_validator("registration_number", "sector", "incorporation_date", "year_of_establishment", "employee_count", mode="before")
    @classmethod
    def clean_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)


class CompanyResponse(BaseModel):
    """Outbound representation of an MSME company profile (bank account numbers masked)."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    legal_name: str
    trade_name: Optional[str] = None
    registration_number: Optional[str] = None
    cin_number: Optional[str] = None
    udyam_number: Optional[str] = None
    pan_number: Optional[str] = None
    gstin_number: Optional[str] = None
    tan_number: Optional[str] = None
    business_type: str
    entity_type: Optional[str] = None
    ownership_type: Optional[str] = None
    sector: Optional[str] = None
    secondary_industry: Optional[str] = None
    primary_business_activity: Optional[str] = None
    website: Optional[str] = None
    incorporation_date: Optional[date] = None
    year_of_establishment: Optional[int] = None
    employee_count: Optional[int] = None
    business_overview: Optional[str] = None
    years_in_business: int

    registered_address: Optional[AddressInfo] = None
    business_same_as_registered: bool = True
    business_address: Optional[AddressInfo] = None
    primary_contact: Optional[PrimaryContactInfo] = None
    company_contact: Optional[CompanyContactInfo] = None
    financial_summary: Optional[FinancialSummaryInfo] = None
    bank_details: Optional[BankDetailsResponse] = None
    operational_summary: Optional[OperationalSummaryInfo] = None

    directors: List[DirectorRecord] = Field(default_factory=list)
    registrations: List[RegistrationRecord] = Field(default_factory=list)
    annual_turnover: List[Dict[str, Any]] = Field(default_factory=list)
    products_services: List[ProductServiceRecord] = Field(default_factory=list)
    facilities: List[FacilityRecord] = Field(default_factory=list)
    certifications: List[Dict[str, Any]] = Field(default_factory=list)
    work_experience: List[Dict[str, Any]] = Field(default_factory=list)
    licenses: List[LicenseRecord] = Field(default_factory=list)

    profile_completion: Optional[ProfileCompletionResponse] = None
    created_at: datetime
    updated_at: datetime
