import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ingestion_run import IngestionRun, TenderSourceCheckpoint
from app.models.tender import Tender


class IngestionRunRepository:
    """Async database repository for managing tender ingestion execution records."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_run(
        self,
        source_portal: str,
        run_metadata: Optional[Dict[str, Any]] = None,
    ) -> IngestionRun:
        """Create and persist a new running ingestion audit record."""
        run = IngestionRun(
            source_portal=source_portal,
            status="RUNNING",
            run_metadata=run_metadata,
        )
        self.session.add(run)
        await self.session.commit()
        await self.session.refresh(run)
        return run

    async def update_run(
        self,
        run_id: uuid.UUID,
        status: str,
        tenders_found: int = 0,
        tenders_ingested: int = 0,
        tenders_updated: int = 0,
        tenders_skipped: int = 0,
        error_message: Optional[str] = None,
        run_metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[IngestionRun]:
        """Finalize or update status and counts for an ingestion run."""
        stmt = select(IngestionRun).where(IngestionRun.id == run_id)
        result = await self.session.execute(stmt)
        run = result.scalar_one_or_none()
        if not run:
            return None

        run.status = status
        run.tenders_found = tenders_found
        run.tenders_ingested = tenders_ingested
        run.tenders_updated = tenders_updated
        run.tenders_skipped = tenders_skipped
        run.error_message = error_message
        if run_metadata:
            run.run_metadata = run_metadata
        if status in ("SUCCESS", "PARTIAL", "FAILED"):
            run.completed_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(run)
        return run

    async def list_runs(self, limit: int = 20) -> List[IngestionRun]:
        """Fetch latest ingestion runs ordered by descending start time."""
        stmt = (
            select(IngestionRun)
            .order_by(IngestionRun.started_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_latest_by_portal(self, source_portal: str) -> Optional[IngestionRun]:
        """Fetch most recent run for a specific portal or ALL."""
        stmt = (
            select(IngestionRun)
            .where(IngestionRun.source_portal == source_portal)
            .order_by(IngestionRun.started_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_successful_run(self, source_portal: str) -> Optional[IngestionRun]:
        """Fetch most recent successful run for a specific portal to read checkpoint cursors."""
        stmt = (
            select(IngestionRun)
            .where(
                IngestionRun.source_portal == source_portal,
                IngestionRun.status == "SUCCESS",
            )
            .order_by(IngestionRun.started_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_tenders_by_portal(self) -> Dict[str, int]:
        """Group count of active tenders indexed by source portal."""
        stmt = select(Tender.source_portal, func.count(Tender.id)).group_by(Tender.source_portal)
        result = await self.session.execute(stmt)
        return {row[0]: row[1] for row in result.all()}

    async def get_or_create_checkpoint(
        self,
        source_name: str,
        source_type: str = "OFFICIAL",
    ) -> TenderSourceCheckpoint:
        """Fetch or initialize a persisted checkpoint & circuit-breaker record for a source."""
        key = source_name.upper()
        stmt = select(TenderSourceCheckpoint).where(TenderSourceCheckpoint.source_name == key)
        res = await self.session.execute(stmt)
        cp = res.scalar_one_or_none()
        if cp is None:
            cp = TenderSourceCheckpoint(
                source_name=key,
                source_type=source_type,
                enabled=True,
                consecutive_failures=0,
            )
            self.session.add(cp)
            await self.session.commit()
            await self.session.refresh(cp)
        return cp

    async def list_checkpoints(self) -> Dict[str, TenderSourceCheckpoint]:
        """Return all persisted source checkpoints keyed by source_name."""
        stmt = select(TenderSourceCheckpoint)
        res = await self.session.execute(stmt)
        return {cp.source_name: cp for cp in res.scalars().all()}

    async def update_checkpoint(
        self,
        source_name: str,
        *,
        source_type: str = "OFFICIAL",
        last_status: Optional[str] = None,
        last_cursor: Optional[str] = None,
        last_page: Optional[int] = None,
        last_error: Optional[str] = None,
        success: Optional[bool] = None,
        circuit_threshold: int = 3,
        circuit_cooldown_seconds: int = 900,
        stats: Optional[Dict[str, Any]] = None,
    ) -> TenderSourceCheckpoint:
        """Update checkpoint cursor, timestamps, stats, and circuit breaker state."""
        cp = await self.get_or_create_checkpoint(source_name, source_type=source_type)
        now = datetime.now(timezone.utc)
        cp.last_synced_at = now
        if last_status is not None:
            cp.last_status = last_status
        if last_cursor is not None:
            cp.last_cursor = last_cursor
        if last_page is not None:
            cp.last_page = last_page
        if stats is not None:
            cp.stats = stats

        if success is True:
            cp.last_success_at = now
            cp.consecutive_failures = 0
            cp.circuit_open_until = None
            cp.last_error = None
        elif success is False:
            cp.consecutive_failures = (cp.consecutive_failures or 0) + 1
            cp.last_error = last_error
            if cp.consecutive_failures >= max(1, circuit_threshold):
                cp.circuit_open_until = now + timedelta(seconds=circuit_cooldown_seconds)
                cp.last_status = "CIRCUIT_OPEN"

        await self.session.commit()
        await self.session.refresh(cp)
        return cp

    async def set_source_enabled(
        self,
        source_name: str,
        *,
        source_type: str = "OFFICIAL",
        enabled: Optional[bool] = None,
        reset_circuit: bool = False,
    ) -> TenderSourceCheckpoint:
        """Enable/disable a portal source or manually reset its circuit breaker."""
        cp = await self.get_or_create_checkpoint(source_name, source_type=source_type)
        if enabled is not None:
            cp.enabled = enabled
        if reset_circuit:
            cp.consecutive_failures = 0
            cp.circuit_open_until = None
            cp.last_error = None
            if cp.last_status == "CIRCUIT_OPEN":
                cp.last_status = "ACTIVE"
        await self.session.commit()
        await self.session.refresh(cp)
        return cp

    async def get_source_stats(self) -> Dict[str, Any]:
        """Compute cross-portal and cross-state distribution metrics for dashboard analytics."""
        total_res = await self.session.execute(select(func.count(Tender.id)))
        total = int(total_res.scalar() or 0)

        async def _group(col):
            res = await self.session.execute(select(col, func.count(Tender.id)).group_by(col))
            return {str(k): int(v) for k, v in res.all() if k is not None}

        return {
            "total_tenders": total,
            "by_origin_portal": await _group(Tender.origin_portal),
            "by_source_portal": await _group(Tender.source_portal),
            "by_aggregator": await _group(Tender.aggregator_source),
            "by_state": await _group(Tender.state),
            "by_tender_status": await _group(Tender.tender_status),
        }
