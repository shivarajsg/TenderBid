import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.document import Document
    from app.models.company_details import (
        CompanyDirector,
        CompanyRegistration,
        CompanyFinancialYear,
        CompanyProductService,
        CompanyFacility,
        CompanyCertification,
        CompanyProject,
        CompanyLicense,
    )


class Company(Base):
    """Comprehensive MSME business profile with structured relational capabilities."""

    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    # Core General Information (only legal_name strictly required; others optional for gradual completion)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    trade_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    registration_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=True,
    )
    cin_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    udyam_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    pan_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    gstin_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    tan_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    business_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="SMALL",  # MSME Classification: MICRO, SMALL, MEDIUM, NON_MSME
    )
    entity_type: Mapped[Optional[str]] = mapped_column(
        String(80),
        nullable=True,  # Proprietorship, Partnership, LLP, Private Limited Company, etc.
    )
    ownership_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(
        String(100),
        index=True,
        nullable=True,
    )
    secondary_industry: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    primary_business_activity: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    incorporation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    year_of_establishment: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    employee_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    business_overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Structured 1:1 sections
    registered_address: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    business_same_as_registered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    business_address: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    primary_contact: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    company_contact: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    financial_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    bank_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    operational_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Legacy JSON arrays maintained in sync for backward compatibility with existing consumers
    annual_turnover: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    certifications: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    work_experience: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="company")
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="company", cascade="all, delete-orphan"
    )
    directors: Mapped[List["CompanyDirector"]] = relationship(
        "CompanyDirector", back_populates="company", cascade="all, delete-orphan"
    )
    registrations: Mapped[List["CompanyRegistration"]] = relationship(
        "CompanyRegistration", back_populates="company", cascade="all, delete-orphan"
    )
    financial_years: Mapped[List["CompanyFinancialYear"]] = relationship(
        "CompanyFinancialYear", back_populates="company", cascade="all, delete-orphan"
    )
    products_services: Mapped[List["CompanyProductService"]] = relationship(
        "CompanyProductService", back_populates="company", cascade="all, delete-orphan"
    )
    facilities: Mapped[List["CompanyFacility"]] = relationship(
        "CompanyFacility", back_populates="company", cascade="all, delete-orphan"
    )
    company_certifications: Mapped[List["CompanyCertification"]] = relationship(
        "CompanyCertification", back_populates="company", cascade="all, delete-orphan"
    )
    projects: Mapped[List["CompanyProject"]] = relationship(
        "CompanyProject", back_populates="company", cascade="all, delete-orphan"
    )
    licenses: Mapped[List["CompanyLicense"]] = relationship(
        "CompanyLicense", back_populates="company", cascade="all, delete-orphan"
    )
