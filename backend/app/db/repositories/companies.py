from datetime import date
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.company import Company


def _company_load_options():
    return (
        selectinload(Company.documents),
        selectinload(Company.directors),
        selectinload(Company.registrations),
        selectinload(Company.financial_years),
        selectinload(Company.products_services),
        selectinload(Company.facilities),
        selectinload(Company.company_certifications),
        selectinload(Company.projects),
        selectinload(Company.licenses),
    )


class CompanyRepository:
    """Repository handling database operations for the Company entity and its child records."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, company_id: UUID) -> Optional[Company]:
        """Fetch company by UUID primary key with all structured relations."""
        stmt = (
            select(Company)
            .options(*_company_load_options())
            .where(Company.id == company_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_owner_id(self, owner_id: UUID) -> Optional[Company]:
        """Fetch company owned by a specific user UUID with all structured relations."""
        stmt = (
            select(Company)
            .options(*_company_load_options())
            .where(Company.owner_id == owner_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_registration_number(self, reg_num: str) -> Optional[Company]:
        """Fetch company by its primary registration number (e.g. Udyam / CIN)."""
        if not reg_num or not reg_num.strip():
            return None
        stmt = select(Company).where(Company.registration_number == reg_num.strip().upper())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        owner_id: UUID,
        legal_name: str,
        registration_number: Optional[str] = None,
        business_type: str = "SMALL",
        sector: Optional[str] = None,
        incorporation_date: Optional[date] = None,
        annual_turnover: Optional[List[Dict[str, Any]]] = None,
        certifications: Optional[List[Dict[str, Any]]] = None,
        work_experience: Optional[List[Dict[str, Any]]] = None,
    ) -> Company:
        """Backward-compatible helper to create and persist a new company record."""
        company = Company(
            owner_id=owner_id,
            legal_name=legal_name.strip(),
            registration_number=registration_number.strip().upper() if registration_number else None,
            business_type=business_type.strip(),
            sector=sector.strip() if sector else None,
            incorporation_date=incorporation_date,
            annual_turnover=annual_turnover or [],
            certifications=certifications or [],
            work_experience=work_experience or [],
        )
        return await self.create_entity(company)

    async def create_entity(self, company: Company) -> Company:
        """Persist a newly constructed Company entity with its child collections."""
        self.session.add(company)
        await self.session.flush()
        loaded = await self.get_by_id(company.id)
        return loaded or company

    async def update(self, company: Company) -> Company:
        """Persist updates to an existing company record and reload relationships."""
        self.session.add(company)
        await self.session.flush()
        loaded = await self.get_by_id(company.id)
        return loaded or company
