import inspect
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.repositories.ingestion_runs import IngestionRunRepository
from app.db.repositories.tenders import TenderRepository
from app.models.ingestion_run import IngestionRun
from app.models.tender import Tender
from app.schemas.ingestion import (
    IngestionPortalStatus,
    IngestionRunResponse,
    IngestionStatusOverviewResponse,
)
from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord
from app.services.ingestion.apify_connector import ApifyTenderConnector
from app.services.ingestion.cppp_connector import CPPPTenderConnector
from app.services.ingestion.gem_connector import GeMTenderConnector
from app.services.ingestion.gepnic_connector import GePNICPortalConnector
from app.services.ingestion.ireps_connector import IREPSTenderConnector
from app.services.ingestion.kppp_connector import KPPPTenderConnector
from app.services.ingestion.open_gov_connector import OpenGovDataConnector
from app.services.ingestion.source_registry import get_source_type, normalize_indian_state
from app.services.ingestion.tenderimpulse_connector import TenderImpulseConnector
from app.services.ingestion.tenderkart_connector import TenderKartConnector

logger = logging.getLogger(__name__)


def _normalize_tz(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _derive_origin_and_aggregator(rec: RawTenderRecord) -> tuple[str, Optional[str]]:
    """Keep originating government portal identity strictly separate from commercial aggregator."""
    meta = rec.ingestion_metadata or {}
    agg = rec.aggregator_source
    if not agg and rec.source_portal in ("TENDERKART", "TENDER_IMPULSE", "APIFY"):
        agg = rec.source_portal

    origin = rec.origin_portal or meta.get("origin_portal")
    if not origin:
        origin = rec.source_portal if not agg else "CPPP"
    return str(origin).upper(), (str(agg).upper() if agg else None)


def _merge_corrigenda(
    existing_list: Optional[List[Dict[str, Any]]],
    incoming_list: Optional[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    merged = list(existing_list or [])
    seen = {
        json.dumps(item, sort_keys=True, default=str) if isinstance(item, dict) else str(item)
        for item in merged
    }
    for item in (incoming_list or []):
        sig = json.dumps(item, sort_keys=True, default=str) if isinstance(item, dict) else str(item)
        if sig not in seen:
            merged.append(item)
            seen.add(sig)
    return merged


def _build_source_ref(rec: RawTenderRecord, synced_at: datetime) -> Dict[str, Any]:
    meta = rec.ingestion_metadata or {}
    return {
        "source_portal": rec.source_portal,
        "origin_portal": rec.origin_portal or meta.get("origin_portal") or rec.source_portal,
        "source_tender_id": rec.source_tender_id,
        "tender_reference": rec.tender_reference,
        "official_portal_url": rec.official_portal_url,
        "is_fixture": bool(meta.get("is_fixture", False)),
        "last_synced_at": synced_at.isoformat(),
    }


def _merge_source_references(
    existing_refs: Optional[List[Dict[str, Any]]],
    new_ref: Dict[str, Any],
) -> List[Dict[str, Any]]:
    refs = list(existing_refs or [])
    for idx, r in enumerate(refs):
        if (
            r.get("source_portal") == new_ref.get("source_portal")
            and r.get("source_tender_id") == new_ref.get("source_tender_id")
        ):
            first_seen = r.get("first_seen_at") or r.get("last_synced_at")
            updated = dict(new_ref)
            updated["first_seen_at"] = first_seen
            refs[idx] = updated
            return refs
    added = dict(new_ref)
    added["first_seen_at"] = new_ref["last_synced_at"]
    refs.append(added)
    return refs


class TenderIngestionService:
    """
    Central orchestration service for automated India-wide government tender ingestion,
    cross-source deduplication, incremental checkpoints, circuit breakers, and DB sync.
    """

    def __init__(
        self,
        session: AsyncSession,
        connectors: Optional[List[BaseTenderConnector]] = None,
    ):
        self.session = session
        self.settings = get_settings()
        self.tender_repo = TenderRepository(session)
        self.run_repo = IngestionRunRepository(session)
        self.connectors: Dict[str, BaseTenderConnector] = {}

        if connectors is not None:
            configured_connectors = connectors
        else:
            configured_connectors = [
                GeMTenderConnector(),
                KPPPTenderConnector(),
                CPPPTenderConnector(),
                GePNICPortalConnector(),
                IREPSTenderConnector(),
                OpenGovDataConnector(),
                TenderKartConnector(),
                TenderImpulseConnector(),
                ApifyTenderConnector(),
            ]
        for conn in configured_connectors:
            self.connectors[conn.portal_name] = conn

    async def get_overview(
        self,
        scheduler_running: bool = False,
        scheduler_interval_seconds: int = 3600,
    ) -> IngestionStatusOverviewResponse:
        """Collect real-time health, legal access modes, checkpoints, and sync status for all portals."""
        portal_counts = await self.run_repo.count_tenders_by_portal()
        checkpoints = await self.run_repo.list_checkpoints()
        portal_statuses: List[IngestionPortalStatus] = []
        now = datetime.now(timezone.utc)

        for name, connector in self.connectors.items():
            avail = await connector.check_availability()
            latest_run = await self.run_repo.get_latest_by_portal(name)
            cp = checkpoints.get(name)
            source_type = get_source_type(name)

            status_val = avail.get("status", "ACTIVE")
            enabled = cp.enabled if cp is not None else True
            if not enabled:
                status_val = "DISABLED"
            elif cp and cp.circuit_open_until and _normalize_tz(cp.circuit_open_until) > now:
                status_val = "CIRCUIT_OPEN"

            last_synced = (
                (cp.last_synced_at if cp and cp.last_synced_at else None)
                or (latest_run.completed_at if latest_run else None)
            )

            portal_statuses.append(
                IngestionPortalStatus(
                    portal_name=name,
                    portal_title=connector.portal_title,
                    source_type=source_type,
                    status=status_val,
                    enabled=enabled,
                    official_url=connector.official_url,
                    access_mode=avail.get("access_mode", "Automated Connector"),
                    blocker_details=(cp.last_error if status_val == "CIRCUIT_OPEN" and cp else avail.get("blocker_details")),
                    last_synced_at=last_synced,
                    last_success_at=cp.last_success_at if cp else None,
                    consecutive_failures=cp.consecutive_failures if cp else 0,
                    circuit_open_until=cp.circuit_open_until if cp else None,
                    total_tenders_ingested=portal_counts.get(name, 0),
                    stats=cp.stats if cp else None,
                )
            )

        latest_runs = await self.run_repo.list_runs(limit=12)

        return IngestionStatusOverviewResponse(
            scheduler_running=scheduler_running,
            scheduler_interval_seconds=scheduler_interval_seconds,
            portals=portal_statuses,
            latest_runs=[IngestionRunResponse.model_validate(r) for r in latest_runs],
        )

    def _upsert_fields_from_record(
        self,
        existing: Tender,
        rec: RawTenderRecord,
        now: datetime,
        force: bool,
    ) -> tuple[bool, str]:
        """
        Apply authoritative cross-source merge rules onto an existing canonical Tender.
        Official government portals take precedence over aggregator payloads while retaining
        supplementary aggregator links, state tags, corrigenda, and audit trail.
        Returns (changed_flag, action_name).
        """
        incoming_meta = rec.ingestion_metadata or {}
        incoming_origin, incoming_agg = _derive_origin_and_aggregator(rec)
        incoming_is_official_live = incoming_agg is None and not bool(incoming_meta.get("is_fixture"))
        existing_is_aggregator = bool(existing.aggregator_source)

        existing_dl = _normalize_tz(existing.submission_deadline)
        rec_dl = _normalize_tz(rec.submission_deadline)
        deadline_changed = (
            existing_dl is None
            or rec_dl is None
            or abs((existing_dl - rec_dl).total_seconds()) > 60
        )

        # Merge source references and corrigenda regardless
        new_ref = _build_source_ref(rec, now)
        merged_refs = _merge_source_references(existing.source_references, new_ref)
        merged_corrigenda = _merge_corrigenda(existing.corrigenda, rec.corrigenda)
        new_corrigenda_added = len(merged_corrigenda) > len(existing.corrigenda or [])

        existing.source_references = merged_refs
        if merged_corrigenda:
            existing.corrigenda = merged_corrigenda

        # Fill missing geographic/classification attributes
        norm_state = normalize_indian_state(rec.state or incoming_meta.get("state"))
        if norm_state and not existing.state:
            existing.state = norm_state
        if (rec.city or incoming_meta.get("city")) and not existing.city:
            existing.city = rec.city or incoming_meta.get("city")
        if rec.department and not existing.department:
            existing.department = rec.department[:255]
        if rec.tender_type and not existing.tender_type:
            existing.tender_type = rec.tender_type[:100]
        if not existing.origin_portal and incoming_origin:
            existing.origin_portal = incoming_origin
        if rec.award_info and not existing.award_info:
            existing.award_info = rec.award_info

        # Preserve supplementary aggregator info without overwriting official portal identity
        merged_meta = dict(existing.ingestion_metadata or {})
        if rec.document_links:
            existing_docs = list(merged_meta.get("document_links") or [])
            seen_urls = {d.get("url") for d in existing_docs if isinstance(d, dict)}
            for doc in rec.document_links:
                if isinstance(doc, dict) and doc.get("url") not in seen_urls:
                    existing_docs.append(doc)
                    seen_urls.add(doc.get("url"))
            merged_meta["document_links"] = existing_docs

        promote_official = incoming_is_official_live and existing_is_aggregator
        changed = bool(force or deadline_changed or new_corrigenda_added or promote_official)

        if promote_official:
            # Promote authoritative official government source fields
            existing.title = rec.title
            existing.issuing_authority = rec.issuing_authority
            existing.submission_deadline = rec.submission_deadline
            existing.official_portal_url = rec.official_portal_url or existing.official_portal_url
            existing.source_portal = rec.source_portal
            existing.source_tender_id = rec.source_tender_id
            existing.origin_portal = incoming_origin
            if rec.estimated_budget_inr is not None:
                existing.estimated_budget_inr = rec.estimated_budget_inr
            if rec.emd_amount_inr is not None:
                existing.emd_amount_inr = rec.emd_amount_inr
            merged_meta["promoted_to_official_at"] = now.isoformat()
            if rec.structured_requirements:
                existing.structured_requirements = rec.structured_requirements
        elif incoming_is_official_live or not existing_is_aggregator or not existing_meta_is_official(existing):
            if force or deadline_changed:
                existing.submission_deadline = rec.submission_deadline
                if rec.official_portal_url:
                    existing.official_portal_url = rec.official_portal_url
                if rec.structured_requirements:
                    existing.structured_requirements = rec.structured_requirements
                for k, v in incoming_meta.items():
                    if k != "document_links":
                        merged_meta[k] = v

        existing.ingestion_metadata = merged_meta
        existing.last_synced_at = now

        # Update lifecycle status accurately
        if new_corrigenda_added or rec.tender_status == "CORRIGENDUM_UPDATED":
            existing.tender_status = "CORRIGENDUM_UPDATED"
        elif rec.tender_status in ("AWARDED", "CLOSED"):
            existing.tender_status = rec.tender_status
        elif existing.submission_deadline and _normalize_tz(existing.submission_deadline) <= now:
            existing.tender_status = "CLOSED"
        elif existing.tender_status == "CLOSED" and rec_dl and rec_dl > now:
            existing.tender_status = "OPEN"

        # Append concise audit trail entry on meaningful change
        if changed:
            trail = list(existing.audit_trail or [])
            trail.append(
                {
                    "timestamp": now.isoformat(),
                    "source_portal": rec.source_portal,
                    "action": "PROMOTED_OFFICIAL" if promote_official else ("CORRIGENDUM_ADDED" if new_corrigenda_added else "UPDATED"),
                    "deadline_changed": deadline_changed,
                }
            )
            existing.audit_trail = trail[-25:]

        return changed, ("UPDATED" if changed else "SKIPPED")

    async def sync_portal(
        self,
        source_portal: str = "ALL",
        limit: int = 50,
        force: bool = False,
    ) -> IngestionRun:
        """
        Execute discovery and normalization tick across selected or all procurement portals.
        Performs idempotent atomic upserts, cross-source dedup, checkpoints, and circuit breakers.
        """
        portal_key = source_portal.upper()
        target_connectors: List[BaseTenderConnector] = []
        if portal_key == "ALL":
            target_connectors = list(self.connectors.values())
        elif portal_key in self.connectors:
            target_connectors = [self.connectors[portal_key]]
        else:
            raise ValueError(
                f"Unknown source portal '{source_portal}'. Supported: ALL, {', '.join(self.connectors.keys())}"
            )

        run = await self.run_repo.create_run(
            source_portal=portal_key,
            run_metadata={
                "limit_per_portal": limit,
                "force": force,
                "connectors": [c.portal_name for c in target_connectors],
            },
        )
        run_id = run.id

        total_found = 0
        total_ingested = 0
        total_updated = 0
        total_skipped = 0
        total_fixtures = 0
        total_live = 0
        now = datetime.now(timezone.utc)
        error_msgs: List[str] = []
        sync_checkpoints: Dict[str, str] = {}
        portal_outcomes: Dict[str, Dict[str, Any]] = {}

        circuit_threshold = int(getattr(self.settings, "INGESTION_CIRCUIT_BREAKER_THRESHOLD", 3))
        circuit_cooldown = int(getattr(self.settings, "INGESTION_CIRCUIT_BREAKER_COOLDOWN_SECONDS", 900))

        try:
            checkpoints = await self.run_repo.list_checkpoints()

            for connector in target_connectors:
                cname = connector.portal_name
                ctype = get_source_type(cname)
                cp = checkpoints.get(cname) or await self.run_repo.get_or_create_checkpoint(cname, source_type=ctype)

                # Respect admin disable flag or open circuit breaker during ALL runs (unless force=True)
                if portal_key == "ALL" and not cp.enabled:
                    logger.info("[TenderIngestionService] Source %s is disabled; skipping.", cname)
                    portal_outcomes[cname] = {"status": "DISABLED", "found": 0}
                    continue
                if portal_key == "ALL" and not force and cp.circuit_open_until and _normalize_tz(cp.circuit_open_until) > now:
                    logger.warning("[TenderIngestionService] Circuit breaker open for %s until %s; skipping.", cname, cp.circuit_open_until)
                    portal_outcomes[cname] = {"status": "CIRCUIT_OPEN", "found": 0}
                    continue

                logger.info(
                    "[TenderIngestionService] Syncing portal %s (%s)...",
                    cname,
                    connector.portal_title,
                )
                p_ingested = 0
                p_updated = 0
                p_skipped = 0
                try:
                    # Incremental sync checkpoint lookup
                    fetch_sig = inspect.signature(connector.fetch_tenders)
                    updated_after = None
                    if cname == "TENDERKART" and "updated_after" in fetch_sig.parameters:
                        latest_success = await self.run_repo.get_latest_successful_run(cname)
                        if latest_success and latest_success.run_metadata:
                            saved_filter_checkpoints = latest_success.run_metadata.get("filter_checkpoints", {})
                            target_f_id = getattr(connector, "default_filter_id", None)
                            if target_f_id and target_f_id in saved_filter_checkpoints:
                                updated_after = saved_filter_checkpoints[target_f_id]
                            else:
                                updated_after = latest_success.run_metadata.get("next_updated_after")
                        records = await connector.fetch_tenders(limit=limit, updated_after=updated_after)
                        checkpoint = getattr(connector, "last_sync_checkpoint", None)
                        if checkpoint:
                            sync_checkpoints[cname] = checkpoint
                    elif cname == "GEM" and "start_page" in fetch_sig.parameters:
                        start_page = 1
                        if not force and portal_key == "GEM":
                            latest_success = await self.run_repo.get_latest_successful_run(cname)
                            if latest_success and latest_success.run_metadata:
                                gm = latest_success.run_metadata.get("checkpoints", {}).get("GEM")
                                if gm:
                                    try:
                                        cp_data = json.loads(gm) if isinstance(gm, str) else gm
                                        start_page = int(cp_data.get("next_page", 1))
                                    except Exception:
                                        start_page = 1
                        records = await connector.fetch_tenders(limit=limit, start_page=start_page)
                        checkpoint = getattr(connector, "last_sync_checkpoint", None)
                        if checkpoint:
                            sync_checkpoints[cname] = checkpoint
                    else:
                        records = await connector.fetch_tenders(limit=limit)
                        checkpoint = getattr(connector, "last_sync_checkpoint", None)
                        if checkpoint:
                            sync_checkpoints[cname] = str(checkpoint)

                    total_found += len(records)

                    for rec in records:
                        is_fix = bool(rec.ingestion_metadata and rec.ingestion_metadata.get("is_fixture"))
                        if is_fix:
                            total_fixtures += 1
                        else:
                            total_live += 1

                        existing = await self.tender_repo.find_cross_source_match(
                            source_portal=rec.source_portal,
                            source_tender_id=rec.source_tender_id,
                            tender_reference=rec.tender_reference,
                            issuing_authority=rec.issuing_authority,
                            origin_portal=rec.origin_portal,
                            official_portal_url=rec.official_portal_url,
                        )

                        if existing:
                            changed, _ = self._upsert_fields_from_record(existing, rec, now, force)
                            if changed:
                                total_updated += 1
                                p_updated += 1
                            else:
                                total_skipped += 1
                                p_skipped += 1
                        else:
                            candidate_ref = rec.tender_reference
                            ref_collision = await self.tender_repo.get_by_reference(candidate_ref)
                            if ref_collision:
                                prefix = "TK" if rec.source_portal == "TENDERKART" else rec.source_portal
                                candidate_ref = f"{rec.tender_reference} ({prefix}-{rec.source_tender_id[:8]})"[:100]

                            origin_portal, agg_source = _derive_origin_and_aggregator(rec)
                            meta = dict(rec.ingestion_metadata or {})
                            if rec.document_links and "document_links" not in meta:
                                meta["document_links"] = rec.document_links
                            norm_state = normalize_indian_state(rec.state or meta.get("state"))
                            norm_city = rec.city or meta.get("city")
                            first_ref = _build_source_ref(rec, now)
                            first_ref["first_seen_at"] = now.isoformat()

                            t_status = rec.tender_status or "OPEN"
                            if rec.corrigenda and t_status == "OPEN":
                                t_status = "CORRIGENDUM_UPDATED"
                            if _normalize_tz(rec.submission_deadline) and _normalize_tz(rec.submission_deadline) <= now:
                                t_status = "CLOSED"

                            new_tender = Tender(
                                id=uuid.uuid4(),
                                tender_reference=candidate_ref,
                                title=rec.title[:255],
                                issuing_authority=rec.issuing_authority[:255],
                                sector=rec.sector[:100],
                                estimated_budget_inr=rec.estimated_budget_inr,
                                emd_amount_inr=rec.emd_amount_inr,
                                msme_emd_exemption=rec.msme_emd_exemption,
                                publication_date=rec.publication_date,
                                submission_deadline=rec.submission_deadline,
                                official_portal_url=rec.official_portal_url,
                                source_portal=rec.source_portal,
                                source_tender_id=rec.source_tender_id,
                                origin_portal=origin_portal,
                                aggregator_source=agg_source,
                                state=norm_state,
                                city=norm_city,
                                department=(rec.department[:255] if rec.department else None),
                                tender_type=(rec.tender_type[:100] if rec.tender_type else None),
                                tender_status=t_status,
                                last_synced_at=now,
                                ingestion_metadata=meta,
                                source_references=[first_ref],
                                corrigenda=rec.corrigenda or None,
                                award_info=rec.award_info,
                                audit_trail=[
                                    {
                                        "timestamp": now.isoformat(),
                                        "source_portal": rec.source_portal,
                                        "action": "INGESTED",
                                    }
                                ],
                                structured_requirements=rec.structured_requirements,
                                processing_status="PENDING",
                            )
                            self.session.add(new_tender)
                            total_ingested += 1
                            p_ingested += 1

                    await self.session.commit()

                    await self.run_repo.update_checkpoint(
                        cname,
                        source_type=ctype,
                        last_status="ACTIVE" if records else (cp.last_status or "ACTIVE"),
                        last_cursor=sync_checkpoints.get(cname),
                        success=True,
                        stats={
                            "last_found": len(records),
                            "last_ingested": p_ingested,
                            "last_updated": p_updated,
                            "last_skipped": p_skipped,
                            "crawl": getattr(connector, "last_crawl_metadata", None),
                        },
                    )
                    portal_outcomes[cname] = {
                        "status": "SUCCESS",
                        "found": len(records),
                        "ingested": p_ingested,
                        "updated": p_updated,
                    }

                except Exception as p_err:
                    logger.error(
                        "[TenderIngestionService] Error syncing portal %s: %s",
                        cname,
                        p_err,
                        exc_info=True,
                    )
                    await self.session.rollback()
                    error_msgs.append(f"{cname}: {str(p_err)}")
                    portal_outcomes[cname] = {"status": "FAILED", "error": str(p_err)}
                    try:
                        await self.run_repo.update_checkpoint(
                            cname,
                            source_type=ctype,
                            last_status="FAILED",
                            last_error=str(p_err),
                            success=False,
                            circuit_threshold=circuit_threshold,
                            circuit_cooldown_seconds=circuit_cooldown,
                        )
                    except Exception:
                        pass

            error_msg = " | ".join(error_msgs) if error_msgs else None
            has_progress = (total_ingested > 0 or total_updated > 0 or total_skipped > 0)
            final_status = (
                "PARTIAL"
                if error_msg and (has_progress or len(portal_outcomes) > len(error_msgs))
                else ("FAILED" if error_msg else "SUCCESS")
            )

            run_meta: Dict[str, Any] = {
                "limit_per_portal": limit,
                "force": force,
                "fixture_records_count": total_fixtures,
                "live_records_count": total_live,
                "portal_outcomes": portal_outcomes,
                "completed_at": now.isoformat(),
            }
            if final_status in ("SUCCESS", "PARTIAL"):
                if sync_checkpoints:
                    run_meta["checkpoints"] = sync_checkpoints
                    if "TENDERKART" in sync_checkpoints:
                        run_meta["next_updated_after"] = sync_checkpoints["TENDERKART"]

                gem_conn = self.connectors.get("GEM")
                if gem_conn and getattr(gem_conn, "last_crawl_metadata", None):
                    run_meta["gem_crawl"] = gem_conn.last_crawl_metadata
                    if gem_conn.last_crawl_metadata.get("unretrieved_pages") and final_status == "SUCCESS":
                        final_status = "PARTIAL"

                tk_conn = self.connectors.get("TENDERKART")
                if tk_conn and getattr(tk_conn, "filter_checkpoints", None):
                    existing_run = await self.run_repo.get_latest_successful_run("TENDERKART")
                    merged_filters: Dict[str, Any] = {}
                    if existing_run and existing_run.run_metadata and "filter_checkpoints" in existing_run.run_metadata:
                        merged_filters.update(existing_run.run_metadata["filter_checkpoints"])
                    merged_filters.update(tk_conn.filter_checkpoints)
                    run_meta["filter_checkpoints"] = merged_filters

                apify_conn = self.connectors.get("APIFY")
                if apify_conn and getattr(apify_conn, "last_run_metadata", None):
                    run_meta["apify"] = apify_conn.last_run_metadata

            updated_run = await self.run_repo.update_run(
                run_id=run_id,
                status=final_status,
                tenders_found=total_found,
                tenders_ingested=total_ingested,
                tenders_updated=total_updated,
                tenders_skipped=total_skipped,
                error_message=error_msg,
                run_metadata=run_meta,
            )
            return updated_run

        except Exception as top_err:
            logger.critical("[TenderIngestionService] Ingestion failed: %s", top_err, exc_info=True)
            await self.session.rollback()
            updated_run = await self.run_repo.update_run(
                run_id=run_id,
                status="FAILED",
                tenders_found=total_found,
                tenders_ingested=total_ingested,
                tenders_updated=total_updated,
                tenders_skipped=total_skipped,
                error_message=str(top_err),
            )
            return updated_run


def existing_meta_is_official(tender: Tender) -> bool:
    meta = tender.ingestion_metadata or {}
    return not tender.aggregator_source and not bool(meta.get("is_fixture"))
