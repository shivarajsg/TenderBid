import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class IngestionTriggerRequest(BaseModel):
    source_portal: Optional[str] = Field(
        default="ALL",
        description="Portal to synchronize: ALL, GEM, CPPP, OPEN_GOV, or TENDERKART",
    )
    force: bool = Field(
        default=False,
        description="Whether to force re-evaluation of tenders even if already synced",
    )
    batch_size: Optional[int] = Field(
        default=50,
        ge=1,
        le=200,
        description="Maximum tenders to ingest per portal source",
    )


class IngestionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_portal: str
    status: str
    tenders_found: int
    tenders_ingested: int
    tenders_updated: int
    tenders_skipped: int
    error_message: Optional[str] = None
    run_metadata: Optional[Dict[str, Any]] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class IngestionPortalStatus(BaseModel):
    portal_name: str
    portal_title: str
    source_type: str = "OFFICIAL"  # OFFICIAL or AGGREGATOR
    status: str  # ACTIVE, MOCK_FALLBACK, BLOCKED, BLOCKED_CAPTCHA, AUTH_REQUIRED, CIRCUIT_OPEN, DISABLED
    enabled: bool = True
    official_url: str
    access_mode: str
    blocker_details: Optional[str] = None
    last_synced_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    consecutive_failures: int = 0
    circuit_open_until: Optional[datetime] = None
    total_tenders_ingested: int = 0
    stats: Optional[Dict[str, Any]] = None


class SourceToggleRequest(BaseModel):
    enabled: Optional[bool] = None
    reset_circuit: bool = False


class TenderSourceStatsResponse(BaseModel):
    total_tenders: int
    by_origin_portal: Dict[str, int] = {}
    by_source_portal: Dict[str, int] = {}
    by_aggregator: Dict[str, int] = {}
    by_state: Dict[str, int] = {}
    by_tender_status: Dict[str, int] = {}


class IngestionStatusOverviewResponse(BaseModel):
    scheduler_running: bool
    scheduler_interval_seconds: int
    portals: List[IngestionPortalStatus]
    latest_runs: List[IngestionRunResponse] = []
