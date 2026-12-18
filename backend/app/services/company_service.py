from datetime import date
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.companies import CompanyRepository
from app.models.company import Company
from app.models.company_details import (
    CompanyCertification,
    CompanyDirector,
    CompanyFacility,
    CompanyFinancialYear,
    CompanyLicense,
    CompanyProductService,
    CompanyProject,
    CompanyRegistration,
)
from app.models.user import User
from app.schemas.company import (
    AddressInfo,
    BankDetailsInput,
    BankDetailsResponse,
    CertificationRecord,
    CompanyContactInfo,
    CompanyCreateRequest,
    CompanyResponse,
    CompanyUpdateRequest,
    DirectorRecord,
    FacilityRecord,
    FinancialSummaryInfo,
    LicenseRecord,
    OperationalSummaryInfo,
    PrimaryContactInfo,
    ProductServiceRecord,
    ProfileCompletionResponse,
    ProfileCompletionSection,
    RegistrationRecord,
    TurnoverRecord,
    WorkExperienceRecord,
)


class CompanyNotFoundError(Exception):
    """Raised when an expected company profile is not found."""
    pass


class CompanyConflictError(Exception):
    """Raised when attempting duplicate company creation or registration number conflict."""
    pass


class CompanyService:
    """Service handling comprehensive MSME business profile lifecycle, security masking, and completion metrics."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.company_repo = CompanyRepository(session)

    @staticmethod
    def _calculate_years_in_business(
        incorporation_date: Optional[date],
        year_of_establishment: Optional[int] = None,
    ) -> int:
        """Calculate completed years of operation from incorporation date or year of establishment."""
        today = date.today()
        if incorporation_date:
            years = today.year - incorporation_date.year
            if (today.month, today.day) < (incorporation_date.month, incorporation_date.day):
                years -= 1
            return max(0, years)
        if year_of_establishment and 1800 <= year_of_establishment <= today.year:
            return max(0, today.year - year_of_establishment)
        return 0

    @staticmethod
    def _mask_account_number(raw: Optional[str]) -> Optional[str]:
        if not raw:
            return None
        cleaned = raw.strip()
        if not cleaned:
            return None
        if len(cleaned) <= 4:
            return "X" * len(cleaned)
        return ("X" * max(4, len(cleaned) - 4)) + cleaned[-4:]

    @staticmethod
    def _prepare_bank_storage(
        incoming: Optional[BankDetailsInput],
        existing_bank: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Normalize banking details for persistence while preserving existing account numbers on partial edits."""
        if incoming is None:
            return existing_bank

        raw_acct = (incoming.account_number or "").strip()
        prev_acct = (existing_bank or {}).get("account_number") or ""

        # If user sent a masked value or left blank while updating other fields, preserve stored account
        if not raw_acct or raw_acct.startswith("X") or raw_acct.startswith("*"):
            stored_acct = prev_acct if (raw_acct.startswith("X") or raw_acct.startswith("*")) else prev_acct
        else:
            stored_acct = raw_acct

        payload = {
            "bank_name": (incoming.bank_name or "").strip() or None,
            "account_holder_name": (incoming.account_holder_name or "").strip() or None,
            "account_number": stored_acct or None,
            "ifsc_code": (incoming.ifsc_code or "").strip().upper() or None,
            "branch_name": (incoming.branch_name or "").strip() or None,
            "branch_address": (incoming.branch_address or "").strip() or None,
            "account_type": (incoming.account_type or "").strip() or None,
        }
        # If every field is empty, clear bank_details
        if not any(payload.values()):
            return None
        return payload

    @classmethod
    def _to_bank_response(cls, stored: Optional[Dict[str, Any]]) -> Optional[BankDetailsResponse]:
        if not stored:
            return None
        acct = stored.get("account_number")
        masked = cls._mask_account_number(acct)
        return BankDetailsResponse(
            bank_name=stored.get("bank_name"),
            account_holder_name=stored.get("account_holder_name"),
            account_number_masked=masked,
            has_account_number=bool(acct),
            ifsc_code=stored.get("ifsc_code"),
            branch_name=stored.get("branch_name"),
            branch_address=stored.get("branch_address"),
            account_type=stored.get("account_type"),
        )

    @staticmethod
    def _has_verified_doc(company: Company, doc_id: Optional[UUID]) -> bool:
        """Registrations are verified ONLY if backed by a verified document in the company's vault."""
        if not doc_id:
            return False
        for doc in getattr(company, "documents", []) or []:
            if doc.id == doc_id and getattr(doc, "verification_status", "") == "VERIFIED_VALID":
                return True
        return False

    @staticmethod
    def _count_filled(values: List[Any]) -> int:
        count = 0
        for v in values:
            if v is None:
                continue
            if isinstance(v, str) and not v.strip():
                continue
            if isinstance(v, (list, dict)) and len(v) == 0:
                continue
            count += 1
        return count

    @classmethod
    def _compute_profile_completion(
        cls,
        company: Company,
        turnovers: List[Dict[str, Any]],
        certifications: List[Dict[str, Any]],
        projects: List[Dict[str, Any]],
    ) -> ProfileCompletionResponse:
        """Compute informational completion breakdown across profile tabs."""
        sections: List[ProfileCompletionSection] = []

        # 1. Basic Information
        basic_vals = [
            company.legal_name,
            company.entity_type,
            company.business_type,
            company.sector,
            company.incorporation_date or company.year_of_establishment,
            company.udyam_number or company.registration_number,
            company.pan_number,
            company.gstin_number,
        ]
        basic_done = cls._count_filled(basic_vals)
        sections.append(ProfileCompletionSection(
            key="basic_info",
            label="Basic Information",
            status="COMPLETED" if basic_done >= 6 else ("PARTIAL" if basic_done >= 1 else "PENDING"),
            completed_fields=basic_done,
            total_fields=len(basic_vals),
            tab_id="general",
        ))

        # 2. Address Information
        reg_addr = company.registered_address or {}
        addr_vals = [
            reg_addr.get("address_line_1"),
            reg_addr.get("city"),
            reg_addr.get("state"),
            reg_addr.get("pin_code"),
        ]
        addr_done = cls._count_filled(addr_vals)
        sections.append(ProfileCompletionSection(
            key="address",
            label="Address Information",
            status="COMPLETED" if addr_done == len(addr_vals) else ("PARTIAL" if addr_done >= 1 else "PENDING"),
            completed_fields=addr_done,
            total_fields=len(addr_vals),
            tab_id="address-contact",
        ))

        # 3. Contact Information
        p_contact = company.primary_contact or {}
        c_contact = company.company_contact or {}
        contact_vals = [
            p_contact.get("name"),
            p_contact.get("mobile"),
            p_contact.get("email"),
            c_contact.get("phone") or c_contact.get("support_email"),
        ]
        contact_done = cls._count_filled(contact_vals)
        sections.append(ProfileCompletionSection(
            key="contact",
            label="Contact Information",
            status="COMPLETED" if contact_done >= 3 else ("PARTIAL" if contact_done >= 1 else "PENDING"),
            completed_fields=contact_done,
            total_fields=len(contact_vals),
            tab_id="address-contact",
        ))

        # 4. Registrations
        reg_count = len(getattr(company, "registrations", []) or [])
        reg_fields = cls._count_filled([company.udyam_number, company.gstin_number, company.pan_number])
        reg_status = "COMPLETED" if reg_count >= 2 else ("PARTIAL" if (reg_count == 1 or reg_fields >= 1) else "PENDING")
        sections.append(ProfileCompletionSection(
            key="registrations",
            label="Registrations",
            status=reg_status,
            completed_fields=min(2, reg_count + (1 if reg_fields else 0)),
            total_fields=2,
            tab_id="registrations",
        ))

        # 5. Financial Information
        fin_sum = company.financial_summary or {}
        fin_extra = cls._count_filled([fin_sum.get("net_worth_inr"), fin_sum.get("annual_revenue_inr")])
        fin_status = (
            "COMPLETED" if (len(turnovers) >= 1 and fin_extra >= 1)
            else ("PARTIAL" if (len(turnovers) >= 1 or fin_extra >= 1) else "PENDING")
        )
        sections.append(ProfileCompletionSection(
            key="financial",
            label="Financial Information",
            status=fin_status,
            completed_fields=(1 if len(turnovers) >= 1 else 0) + min(1, fin_extra),
            total_fields=2,
            tab_id="financial",
        ))

        # 6. Products & Services
        ps_count = len(getattr(company, "products_services", []) or [])
        sections.append(ProfileCompletionSection(
            key="products_services",
            label="Products & Services",
            status="COMPLETED" if ps_count >= 1 else "PENDING",
            completed_fields=min(1, ps_count),
            total_fields=1,
            tab_id="products-services",
        ))

        # 7. Certifications
        sections.append(ProfileCompletionSection(
            key="certifications",
            label="Certifications",
            status="COMPLETED" if len(certifications) >= 1 else "PENDING",
            completed_fields=min(1, len(certifications)),
            total_fields=1,
            tab_id="certifications",
        ))

        # 8. Work Experience
        sections.append(ProfileCompletionSection(
            key="work_experience",
            label="Work Experience",
            status="COMPLETED" if len(projects) >= 1 else "PENDING",
            completed_fields=min(1, len(projects)),
            total_fields=1,
            tab_id="work-experience",
        ))

        # 9. Documents Vault
        docs_count = len(getattr(company, "documents", []) or [])
        sections.append(ProfileCompletionSection(
            key="documents",
            label="Company Documents",
            status="COMPLETED" if docs_count >= 2 else ("PARTIAL" if docs_count == 1 else "PENDING"),
            completed_fields=min(2, docs_count),
            total_fields=2,
            tab_id="documents",
        ))

        total_weight = sum(s.total_fields for s in sections) or 1
        done_weight = sum(s.completed_fields for s in sections)
        percentage = min(100, round((done_weight / total_weight) * 100))
        completed_sections = sum(1 for s in sections if s.status == "COMPLETED")

        return ProfileCompletionResponse(
            percentage=percentage,
            completed_sections=completed_sections,
            total_sections=len(sections),
            sections=sections,
        )

    def _to_response(self, company: Company) -> CompanyResponse:
        """Convert Company ORM entity (including relational children & legacy fallback) into CompanyResponse."""
        years = self._calculate_years_in_business(
            company.incorporation_date,
            company.year_of_establishment,
        )

        # Dual-read child tables vs legacy JSON arrays for seamless backward compatibility
        fy_rows = getattr(company, "financial_years", []) or []
        if fy_rows:
            turnovers_out = [
                TurnoverRecord.model_validate(fy).model_dump(mode="json") for fy in fy_rows
            ]
        else:
            turnovers_out = company.annual_turnover or []

        cert_rows = getattr(company, "company_certifications", []) or []
        if cert_rows:
            certs_out = [
                CertificationRecord.model_validate(c).model_dump(mode="json") for c in cert_rows
            ]
        else:
            certs_out = company.certifications or []

        proj_rows = getattr(company, "projects", []) or []
        if proj_rows:
            projects_out = [
                WorkExperienceRecord.model_validate(p).model_dump(mode="json") for p in proj_rows
            ]
        else:
            projects_out = company.work_experience or []

        completion = self._compute_profile_completion(
            company, turnovers_out, certs_out, projects_out
        )

        reg_address = AddressInfo(**company.registered_address) if company.registered_address else None
        bus_address = (
            reg_address
            if company.business_same_as_registered
            else (AddressInfo(**company.business_address) if company.business_address else None)
        )

        return CompanyResponse(
            id=company.id,
            owner_id=company.owner_id,
            legal_name=company.legal_name,
            trade_name=company.trade_name,
            registration_number=company.registration_number,
            cin_number=company.cin_number,
            udyam_number=company.udyam_number,
            pan_number=company.pan_number,
            gstin_number=company.gstin_number,
            tan_number=company.tan_number,
            business_type=company.business_type,
            entity_type=company.entity_type,
            ownership_type=company.ownership_type,
            sector=company.sector,
            secondary_industry=company.secondary_industry,
            primary_business_activity=company.primary_business_activity,
            website=company.website,
            incorporation_date=company.incorporation_date,
            year_of_establishment=company.year_of_establishment,
            employee_count=company.employee_count,
            business_overview=company.business_overview,
            years_in_business=years,
            registered_address=reg_address,
            business_same_as_registered=company.business_same_as_registered,
            business_address=bus_address,
            primary_contact=PrimaryContactInfo(**company.primary_contact) if company.primary_contact else None,
            company_contact=CompanyContactInfo(**company.company_contact) if company.company_contact else None,
            financial_summary=FinancialSummaryInfo(**company.financial_summary) if company.financial_summary else None,
            bank_details=self._to_bank_response(company.bank_details),
            operational_summary=OperationalSummaryInfo(**company.operational_summary) if company.operational_summary else None,
            directors=[DirectorRecord.model_validate(d) for d in (getattr(company, "directors", []) or [])],
            registrations=[RegistrationRecord.model_validate(r) for r in (getattr(company, "registrations", []) or [])],
            annual_turnover=turnovers_out,
            products_services=[ProductServiceRecord.model_validate(p) for p in (getattr(company, "products_services", []) or [])],
            facilities=[FacilityRecord.model_validate(f) for f in (getattr(company, "facilities", []) or [])],
            certifications=certs_out,
            work_experience=projects_out,
            licenses=[LicenseRecord.model_validate(l) for l in (getattr(company, "licenses", []) or [])],
            profile_completion=completion,
            created_at=company.created_at,
            updated_at=company.updated_at,
        )

    def _apply_child_collections(
        self,
        company: Company,
        directors: Optional[List[DirectorRecord]] = None,
        registrations: Optional[List[RegistrationRecord]] = None,
        annual_turnover: Optional[List[TurnoverRecord]] = None,
        products_services: Optional[List[ProductServiceRecord]] = None,
        facilities: Optional[List[FacilityRecord]] = None,
        certifications: Optional[List[CertificationRecord]] = None,
        work_experience: Optional[List[WorkExperienceRecord]] = None,
        licenses: Optional[List[LicenseRecord]] = None,
    ) -> None:
        if directors is not None:
            company.directors = [
                CompanyDirector(
                    full_name=d.full_name.strip(),
                    designation=d.designation,
                    role_type=d.role_type or "Director",
                    din=d.din,
                    pan=d.pan.upper() if d.pan else None,
                    contact_number=d.contact_number,
                    email=d.email,
                )
                for d in directors
                if d.full_name.strip()
            ]

        if registrations is not None:
            company.registrations = [
                CompanyRegistration(
                    registration_type=r.registration_type.strip(),
                    registration_number=r.registration_number.strip().upper() if r.registration_number else None,
                    issuing_authority=r.issuing_authority,
                    issue_date=r.issue_date,
                    expiry_date=r.expiry_date,
                    status=r.status or "ACTIVE",
                    document_id=r.document_id,
                    # Never auto-verify from number entry alone; require verified vault doc
                    is_verified=self._has_verified_doc(company, r.document_id),
                )
                for r in registrations
                if r.registration_type.strip()
            ]

        if annual_turnover is not None:
            company.financial_years = [
                CompanyFinancialYear(
                    fiscal_year=t.fiscal_year.strip(),
                    turnover_inr=float(t.turnover_inr),
                    currency=t.currency or "INR",
                    audit_status=t.audit_status or "AUDITED",
                    document_id=t.document_id,
                )
                for t in annual_turnover
                if t.fiscal_year.strip()
            ]
            company.annual_turnover = [t.model_dump(mode="json") for t in annual_turnover]

        if products_services is not None:
            company.products_services = [
                CompanyProductService(
                    name=ps.name.strip(),
                    category=ps.category,
                    description=ps.description,
                    industry=ps.industry,
                    offering_type=ps.offering_type or "SERVICE_PROVIDER",
                    production_capacity=ps.production_capacity,
                    service_capacity=ps.service_capacity,
                    technical_specifications=ps.technical_specifications,
                    geographic_coverage=ps.geographic_coverage,
                )
                for ps in products_services
                if ps.name.strip()
            ]

        if facilities is not None:
            company.facilities = [
                CompanyFacility(
                    facility_type=fac.facility_type.strip(),
                    name=fac.name.strip(),
                    location=fac.location,
                    capacity_or_specs=fac.capacity_or_specs,
                    details=fac.details,
                )
                for fac in facilities
                if fac.name.strip()
            ]

        if certifications is not None:
            company.company_certifications = [
                CompanyCertification(
                    name=c.name.strip(),
                    certificate_number=c.certificate_number,
                    issuing_authority=c.issuing_authority,
                    issue_date=c.issue_date,
                    valid_until=c.valid_until,
                    status=c.status or "ACTIVE",
                    document_id=c.document_id,
                    description=c.description,
                )
                for c in certifications
                if c.name.strip()
            ]
            company.certifications = [c.model_dump(mode="json") for c in certifications if c.name.strip()]

        if work_experience is not None:
            company.projects = [
                CompanyProject(
                    project_title=w.project_title.strip(),
                    client_name=w.client_name.strip(),
                    client_type=w.client_type,
                    description=w.description,
                    location=w.location,
                    contract_value_inr=float(w.contract_value_inr),
                    start_date=w.start_date,
                    completion_date=w.completion_date,
                    project_status=w.project_status or "COMPLETED",
                    industry=w.industry,
                    work_performed=w.work_performed,
                    work_order_number=w.work_order_number,
                    completion_certificate_doc_id=w.completion_certificate_doc_id,
                    supporting_doc_id=w.supporting_doc_id,
                )
                for w in work_experience
                if w.project_title.strip()
            ]
            company.work_experience = [w.model_dump(mode="json") for w in work_experience if w.project_title.strip()]

        if licenses is not None:
            company.licenses = [
                CompanyLicense(
                    license_type=lic.license_type.strip(),
                    license_name=lic.license_name.strip(),
                    license_number=lic.license_number,
                    issuing_authority=lic.issuing_authority,
                    issue_date=lic.issue_date,
                    expiry_date=lic.expiry_date,
                    status=lic.status or "ACTIVE",
                    document_id=lic.document_id,
                )
                for lic in licenses
                if lic.license_name.strip()
            ]

    async def get_by_user(self, user: User) -> CompanyResponse:
        """Fetch the authenticated user's company profile."""
        company = await self.company_repo.get_by_owner_id(user.id)
        if not company:
            raise CompanyNotFoundError("Company profile has not been initialized for this account")
        return self._to_response(company)

    async def create_profile(
        self,
        user: User,
        request: CompanyCreateRequest,
    ) -> CompanyResponse:
        """Create a new company profile (supports partial creation with minimal required fields)."""
        existing = await self.company_repo.get_by_owner_id(user.id)
        if existing:
            raise CompanyConflictError("User already has an associated company profile")

        reg_num_clean = request.registration_number.strip().upper() if request.registration_number else None
        if reg_num_clean:
            reg_check = await self.company_repo.get_by_registration_number(reg_num_clean)
            if reg_check:
                raise CompanyConflictError("A company with this registration number already exists")

        company = Company(
            owner_id=user.id,
            legal_name=request.legal_name.strip(),
            trade_name=request.trade_name.strip() if request.trade_name else None,
            registration_number=reg_num_clean,
            cin_number=request.cin_number.strip().upper() if request.cin_number else None,
            udyam_number=request.udyam_number.strip().upper() if request.udyam_number else None,
            pan_number=request.pan_number.strip().upper() if request.pan_number else None,
            gstin_number=request.gstin_number.strip().upper() if request.gstin_number else None,
            tan_number=request.tan_number.strip().upper() if request.tan_number else None,
            business_type=(request.business_type or "SMALL").strip(),
            entity_type=request.entity_type,
            ownership_type=request.ownership_type,
            sector=request.sector.strip() if request.sector else None,
            secondary_industry=request.secondary_industry,
            primary_business_activity=request.primary_business_activity,
            website=request.website,
            incorporation_date=request.incorporation_date,
            year_of_establishment=request.year_of_establishment,
            employee_count=request.employee_count,
            business_overview=request.business_overview,
            registered_address=request.registered_address.model_dump(mode="json") if request.registered_address else None,
            business_same_as_registered=request.business_same_as_registered,
            business_address=(
                None
                if request.business_same_as_registered
                else (request.business_address.model_dump(mode="json") if request.business_address else None)
            ),
            primary_contact=request.primary_contact.model_dump(mode="json") if request.primary_contact else None,
            company_contact=request.company_contact.model_dump(mode="json") if request.company_contact else None,
            financial_summary=request.financial_summary.model_dump(mode="json") if request.financial_summary else None,
            bank_details=self._prepare_bank_storage(request.bank_details, None),
            operational_summary=request.operational_summary.model_dump(mode="json") if request.operational_summary else None,
        )

        self._apply_child_collections(
            company=company,
            directors=request.directors,
            registrations=request.registrations,
            annual_turnover=request.annual_turnover,
            products_services=request.products_services,
            facilities=request.facilities,
            certifications=request.certifications,
            work_experience=request.work_experience,
            licenses=request.licenses,
        )

        created = await self.company_repo.create_entity(company)
        return self._to_response(created)

    async def update_profile(
        self,
        user: User,
        request: CompanyUpdateRequest,
    ) -> CompanyResponse:
        """Partially update company profile fields without overwriting omitted sections."""
        company = await self.company_repo.get_by_owner_id(user.id)
        if not company:
            raise CompanyNotFoundError("Company profile not found")

        fields_set = request.model_fields_set

        if "registration_number" in fields_set:
            new_reg = request.registration_number.strip().upper() if request.registration_number else None
            if new_reg and new_reg != company.registration_number:
                reg_check = await self.company_repo.get_by_registration_number(new_reg)
                if reg_check and reg_check.id != company.id:
                    raise CompanyConflictError("Registration number is already in use by another company")
            company.registration_number = new_reg

        scalar_upper_fields = ("cin_number", "udyam_number", "pan_number", "gstin_number", "tan_number")
        for f in scalar_upper_fields:
            if f in fields_set:
                val = getattr(request, f)
                setattr(company, f, val.strip().upper() if isinstance(val, str) and val.strip() else None)

        scalar_text_fields = (
            "legal_name",
            "trade_name",
            "business_type",
            "entity_type",
            "ownership_type",
            "sector",
            "secondary_industry",
            "primary_business_activity",
            "website",
            "business_overview",
        )
        for f in scalar_text_fields:
            if f in fields_set:
                val = getattr(request, f)
                if f == "legal_name" and val is not None:
                    company.legal_name = val.strip()
                elif f == "business_type" and val is not None:
                    company.business_type = val.strip()
                else:
                    setattr(company, f, val.strip() if isinstance(val, str) and val.strip() else None)

        for f in ("incorporation_date", "year_of_establishment", "employee_count", "business_same_as_registered"):
            if f in fields_set:
                val = getattr(request, f)
                if f == "business_same_as_registered" and val is None:
                    continue
                setattr(company, f, val)

        if "registered_address" in fields_set:
            company.registered_address = (
                request.registered_address.model_dump(mode="json") if request.registered_address else None
            )
        if "business_address" in fields_set or "business_same_as_registered" in fields_set:
            if company.business_same_as_registered:
                company.business_address = None
            elif "business_address" in fields_set:
                company.business_address = (
                    request.business_address.model_dump(mode="json") if request.business_address else None
                )

        if "primary_contact" in fields_set:
            company.primary_contact = (
                request.primary_contact.model_dump(mode="json") if request.primary_contact else None
            )
        if "company_contact" in fields_set:
            company.company_contact = (
                request.company_contact.model_dump(mode="json") if request.company_contact else None
            )
        if "financial_summary" in fields_set:
            company.financial_summary = (
                request.financial_summary.model_dump(mode="json") if request.financial_summary else None
            )
        if "bank_details" in fields_set:
            company.bank_details = self._prepare_bank_storage(request.bank_details, company.bank_details)
        if "operational_summary" in fields_set:
            company.operational_summary = (
                request.operational_summary.model_dump(mode="json") if request.operational_summary else None
            )

        self._apply_child_collections(
            company=company,
            directors=request.directors if "directors" in fields_set else None,
            registrations=request.registrations if "registrations" in fields_set else None,
            annual_turnover=request.annual_turnover if "annual_turnover" in fields_set else None,
            products_services=request.products_services if "products_services" in fields_set else None,
            facilities=request.facilities if "facilities" in fields_set else None,
            certifications=request.certifications if "certifications" in fields_set else None,
            work_experience=request.work_experience if "work_experience" in fields_set else None,
            licenses=request.licenses if "licenses" in fields_set else None,
        )

        updated = await self.company_repo.update(company)
        return self._to_response(updated)
