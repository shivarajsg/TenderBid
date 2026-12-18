import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select, or_, case
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.tender import Tender
from app.schemas.tender import TenderCreate, TenderUpdate


def get_procurement_clock_now() -> datetime:
    """Return the current Indian Standard Time (IST) procurement clock.
    Official Indian procurement portals (GeM, CPPP) operate in IST (UTC+5:30)
    and format their bid submission deadlines in Indian Standard Time.
    """
    now_ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    return datetime(
        now_ist.year,
        now_ist.month,
        now_ist.day,
        now_ist.hour,
        now_ist.minute,
        now_ist.second,
        tzinfo=timezone.utc,
    )


class TenderRepository:
    """Async database repository for managing Tender relational entities."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, tender_in: TenderCreate, created_by: Optional[uuid.UUID] = None) -> Tender:
        """Create a new Tender opportunity."""
        tender = Tender(
            tender_reference=tender_in.tender_reference,
            title=tender_in.title,
            issuing_authority=tender_in.issuing_authority,
            sector=tender_in.sector,
            estimated_budget_inr=tender_in.estimated_budget_inr,
            emd_amount_inr=tender_in.emd_amount_inr,
            msme_emd_exemption=tender_in.msme_emd_exemption,
            publication_date=tender_in.publication_date,
            submission_deadline=tender_in.submission_deadline,
            official_portal_url=tender_in.official_portal_url,
            source_portal=getattr(tender_in, "source_portal", "MANUAL") or "MANUAL",
            source_tender_id=getattr(tender_in, "source_tender_id", None),
            last_synced_at=getattr(tender_in, "last_synced_at", None),
            ingestion_metadata=getattr(tender_in, "ingestion_metadata", None),
            structured_requirements=tender_in.structured_requirements,
            created_by=created_by,
        )
        self.session.add(tender)
        await self.session.commit()
        await self.session.refresh(tender)
        return tender

    async def get_by_id(self, tender_id: uuid.UUID) -> Optional[Tender]:
        """Retrieve a tender by UUID including attached documents."""
        stmt = (
            select(Tender)
            .options(selectinload(Tender.documents))
            .where(Tender.id == tender_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_reference(self, reference: str) -> Optional[Tender]:
        """Retrieve a tender by unique reference identifier."""
        stmt = (
            select(Tender)
            .options(selectinload(Tender.documents))
            .where(Tender.tender_reference == reference)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_source_portal_and_id(self, source_portal: str, source_tender_id: str) -> Optional[Tender]:
        """Retrieve a tender by source portal and external source tender identifier."""
        stmt = (
            select(Tender)
            .options(selectinload(Tender.documents))
            .where(
                Tender.source_portal == source_portal,
                Tender.source_tender_id == source_tender_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_cross_source_match(
        self,
        *,
        source_portal: str,
        source_tender_id: str,
        tender_reference: str,
        issuing_authority: str,
        origin_portal: Optional[str] = None,
        official_portal_url: Optional[str] = None,
    ) -> Optional[Tender]:
        """
        Multi-signal confidence-based deduplication across official portals and aggregators.
        Never merges tenders based on title similarity alone.
        """
        # 1. Exact (source_portal, source_tender_id)
        exact = await self.get_by_source_portal_and_id(source_portal, source_tender_id)
        if exact:
            return exact

        # 2. Cross-source authoritative (origin_portal, source_tender_id) or (origin_portal, tender_reference)
        effective_origin = (origin_portal or source_portal or "").upper()
        if effective_origin and effective_origin not in ("MANUAL", "GENERIC", "GOVERNMENT_PORTAL"):
            # Direct match against an official row stored with source_portal == effective_origin
            stmt_origin = (
                select(Tender)
                .options(selectinload(Tender.documents))
                .where(
                    or_(Tender.source_portal == effective_origin, Tender.origin_portal == effective_origin),
                    or_(
                        Tender.source_tender_id == source_tender_id,
                        Tender.tender_reference == tender_reference,
                    ),
                )
            )
            res = await self.session.execute(stmt_origin)
            found = res.scalars().first()
            if found:
                return found

        # 3. Direct non-generic official portal URL + tender_reference match
        generic_urls = {
            "https://tenderkart.in",
            "https://kppp.karnataka.gov.in/#/portal/searchTender/live",
            "https://bidplus.gem.gov.in/all-bids",
            "https://eprocure.gov.in/eprocure/app",
        }
        if official_portal_url and official_portal_url not in generic_urls:
            stmt_url = (
                select(Tender)
                .options(selectinload(Tender.documents))
                .where(
                    Tender.official_portal_url == official_portal_url,
                    Tender.tender_reference == tender_reference,
                )
            )
            res = await self.session.execute(stmt_url)
            found = res.scalars().first()
            if found:
                return found

        # 4. Exact tender_reference + matching normalized issuing authority (safe across sources)
        if tender_reference and not tender_reference.startswith("TK/"):
            ref_match = await self.get_by_reference(tender_reference)
            if ref_match:
                norm_existing = " ".join((ref_match.issuing_authority or "").lower().split())
                norm_incoming = " ".join((issuing_authority or "").lower().split())
                if norm_existing and norm_incoming and (
                    norm_existing == norm_incoming
                    or norm_existing[:24] in norm_incoming
                    or norm_incoming[:24] in norm_existing
                ):
                    return ref_match
                # Direct official government portals still dedup by exact tender_reference
                if source_portal not in ("TENDERKART", "APIFY", "TENDER_IMPULSE"):
                    return ref_match

        return None

    async def list(
        self,
        skip: int = 0,
        limit: int = 20,
        sector: Optional[str] = None,
        min_budget: Optional[Decimal] = None,
        max_budget: Optional[Decimal] = None,
        deadline_after: Optional[datetime] = None,
        search: Optional[str] = None,
        source_portal: Optional[str] = None,
        active_only: bool = True,
        origin_portal: Optional[str] = None,
        state: Optional[str] = None,
        city: Optional[str] = None,
        tender_status: Optional[str] = None,
        tender_type: Optional[str] = None,
        department: Optional[str] = None,
        msme_only: Optional[bool] = None,
        closing_within_days: Optional[int] = None,
        sort_by: Optional[str] = None,
    ) -> Tuple[List[Tender], int]:
        """List tenders with multi-portal filtering, geographic search, status filtering, and pagination."""
        from datetime import timedelta as _timedelta

        query = select(Tender).options(selectinload(Tender.documents))
        count_query = select(func.count()).select_from(Tender)

        procurement_now = get_procurement_clock_now()

        filters = []
        if source_portal:
            sp = source_portal.upper()
            filters.append(or_(Tender.source_portal == sp, Tender.origin_portal == sp, Tender.aggregator_source == sp))
        if origin_portal:
            op_val = origin_portal.upper()
            filters.append(or_(Tender.origin_portal == op_val, Tender.source_portal == op_val))
        if state:
            filters.append(Tender.state.ilike(f"%{state}%"))
        if city:
            filters.append(Tender.city.ilike(f"%{city}%"))
        if department:
            filters.append(or_(Tender.department.ilike(f"%{department}%"), Tender.issuing_authority.ilike(f"%{department}%")))
        if tender_type:
            filters.append(Tender.tender_type.ilike(f"%{tender_type}%"))
        if msme_only is True:
            filters.append(Tender.msme_emd_exemption.is_(True))
        if sector:
            filters.append(Tender.sector.ilike(f"%{sector}%"))
        if min_budget is not None:
            filters.append(Tender.estimated_budget_inr >= min_budget)
        if max_budget is not None:
            filters.append(Tender.estimated_budget_inr <= max_budget)

        # Tender status filter
        if tender_status:
            ts = tender_status.upper()
            if ts == "CLOSING_SOON":
                filters.append(Tender.submission_deadline >= procurement_now)
                filters.append(Tender.submission_deadline <= procurement_now + _timedelta(days=7))
            elif ts == "CLOSED":
                filters.append(or_(Tender.tender_status == "CLOSED", Tender.submission_deadline < procurement_now))
            elif ts == "RECENTLY_PUBLISHED":
                filters.append(Tender.publication_date >= procurement_now - _timedelta(days=7))
            else:
                filters.append(Tender.tender_status == ts)

        if closing_within_days is not None:
            filters.append(Tender.submission_deadline >= procurement_now)
            filters.append(Tender.submission_deadline <= procurement_now + _timedelta(days=closing_within_days))

        if active_only and (not tender_status or tender_status.upper() not in ("CLOSED", "AWARDED")):
            effective_deadline = deadline_after if deadline_after is not None else procurement_now
            filters.append(Tender.submission_deadline >= effective_deadline)
        elif deadline_after is not None:
            filters.append(Tender.submission_deadline >= deadline_after)

        if search:
            search_pattern = f"%{search}%"
            filters.append(
                or_(
                    Tender.title.ilike(search_pattern),
                    Tender.tender_reference.ilike(search_pattern),
                    Tender.issuing_authority.ilike(search_pattern),
                    Tender.state.ilike(search_pattern),
                    Tender.department.ilike(search_pattern),
                )
            )

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        # Count total
        total_result = await self.session.execute(count_query)
        total = total_result.scalar_one()

        # Sorting
        if sort_by == "deadline_desc":
            order_clauses = [Tender.submission_deadline.desc(), Tender.created_at.desc()]
        elif sort_by == "budget_desc":
            order_clauses = [Tender.estimated_budget_inr.desc().nullslast(), Tender.submission_deadline.asc()]
        elif sort_by == "newest":
            order_clauses = [Tender.publication_date.desc().nullslast(), Tender.created_at.desc()]
        else:
            order_clauses = [
                case((Tender.submission_deadline >= procurement_now, 0), else_=1),
                Tender.submission_deadline.asc(),
                Tender.publication_date.desc().nullslast(),
                Tender.created_at.desc(),
            ]

        query = query.order_by(*order_clauses).offset(skip).limit(limit)
        result = await self.session.execute(query)
        items = list(result.scalars().all())

        return items, total

    async def update(self, tender: Tender, update_data: Dict[str, Any]) -> Tender:
        """Update fields of an existing tender."""
        for field, value in update_data.items():
            if hasattr(tender, field) and value is not None:
                setattr(tender, field, value)

        await self.session.commit()
        await self.session.refresh(tender)
        return tender

    async def delete(self, tender: Tender) -> None:
        """Delete tender and cascade delete associated documents."""
        await self.session.delete(tender)
        await self.session.commit()
