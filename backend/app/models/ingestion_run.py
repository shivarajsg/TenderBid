import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IngestionRun(Base):
    """Authoritative audit record of automated government tender ingestion executions."""

    __tablename__ = "ingestion_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    source_portal: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,  # ALL, GEM, CPPP, OPEN_GOV
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="RUNNING",
        index=True,
        nullable=False,  # RUNNING, SUCCESS, PARTIAL, FAILED
    )
    tenders_found: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    tenders_ingested: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    tenders_updated: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    tenders_skipped: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    run_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class TenderSourceCheckpoint(Base):
    """Persistent incremental synchronization checkpoint, enable flag, and circuit breaker state per source."""

    __tablename__ = "tender_source_checkpoints"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    source_name: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        String(20),
        default="OFFICIAL",
        server_default="OFFICIAL",
        nullable=False,  # OFFICIAL, AGGREGATOR
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_success_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_cursor: Mapped[Optional[str]] = mapped_column(
        String(512),
        nullable=True,
    )
    last_page: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    last_status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    consecutive_failures: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    circuit_open_until: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_error: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    stats: Mapped[Optional[dict]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
