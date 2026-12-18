"""
Tender Impulse Commercial Aggregator API Adapter.

Implements the official Tender Impulse REST API (https://tenderimpulse.co.in/api-docs):
- Base URL: https://tenderimpulse.co.in/api/user
- Auth Headers: X-API-Key + Authorization: Bearer <secret_token>
- Endpoints:
    * GET /me.php
    * GET /search.php (search_in=tenders|contract_awards, page, per_page, from_deadline_date, etc.)
    * GET /tender.php?tender_id=...
    * GET /contract-award.php?ca_id=...
    * GET /document.php?tender_id=...&n=...
- Rate Limits: 60 req/min, 5000 req/day with Retry-After handling on HTTP 429
- Optional Paid Provider: Remains disabled/AUTH_REQUIRED unless valid credentials
  are supplied via environment variables. Never fabricates live notices or credentials.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import get_settings
from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord
from app.services.ingestion.source_registry import normalize_indian_state

logger = logging.getLogger(__name__)


def _parse_ti_datetime(raw: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    ist = timezone(timedelta(hours=5, minutes=30))
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            if fmt == "%Y-%m-%d" and end_of_day:
                dt = dt.replace(hour=17, minute=0, second=0)
            return dt.replace(tzinfo=ist).astimezone(timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ist)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _infer_origin_portal(notice_no: Optional[str], org: Optional[str]) -> str:
    combined = f"{notice_no or ''} {org or ''}".upper()
    if "GEM/" in combined or "GOVERNMENT E MARKETPLACE" in combined:
        return "GEM"
    if "KFD/" in combined or "KARNATAKA" in combined:
        return "KPPP"
    if "RAILWAY" in combined or "IREPS" in combined:
        return "IREPS"
    if "CPPP" in combined or "EPROC" in combined or "NIC" in combined:
        return "CPPP"
    return "GEPNIC"


class TenderImpulseConnector(BaseTenderConnector):
    """Official REST API connector for Tender Impulse aggregator."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        secret_token: Optional[str] = None,
        base_url: Optional[str] = None,
        download_docs: Optional[bool] = None,
        client: Optional[httpx.AsyncClient] = None,
        timeout: float = 25.0,
        max_retries: int = 3,
    ):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else getattr(settings, "TENDER_IMPULSE_API_KEY", None)
        self.secret_token = secret_token if secret_token is not None else getattr(settings, "TENDER_IMPULSE_SECRET_TOKEN", None)
        self.base_url = (base_url or getattr(settings, "TENDER_IMPULSE_BASE_URL", "https://tenderimpulse.co.in/api/user")).rstrip("/")
        self.download_docs = download_docs if download_docs is not None else bool(getattr(settings, "TENDER_IMPULSE_DOWNLOAD_DOCS", False))
        self._custom_client = client
        self.timeout = timeout
        self.max_retries = max_retries
        self.last_sync_checkpoint: Optional[str] = None
        self.last_crawl_metadata: Dict[str, Any] = {}

    def __repr__(self) -> str:
        return f"<TenderImpulseConnector base_url={self.base_url!r} configured={self.is_configured}>"

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.secret_token)

    @property
    def portal_name(self) -> str:
        return "TENDER_IMPULSE"

    @property
    def portal_title(self) -> str:
        return "Tender Impulse India Tenders API"

    @property
    def official_url(self) -> str:
        return "https://tenderimpulse.co.in/api-docs"

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        if self.secret_token:
            headers["Authorization"] = f"Bearer {self.secret_token}"
        return headers

    async def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> httpx.Response:
        url = f"{self.base_url}/{path.lstrip('/')}"
        for attempt in range(1, self.max_retries + 1):
            if self._custom_client:
                resp = await self._custom_client.get(url, params=params, headers=self._headers(), timeout=self.timeout)
            else:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(url, params=params, headers=self._headers())

            if resp.status_code == 429 and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After")
                delay = min(float(retry_after), 10.0) if retry_after else 1.5 * attempt
                await asyncio.sleep(delay)
                continue
            return resp
        return resp

    async def check_availability(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "portal_name": self.portal_name,
            "portal_title": self.portal_title,
            "official_url": self.official_url,
            "authenticated": False,
            "access_mode": "Commercial Aggregator REST API (Enterprise Credentials Required)",
        }
        if not self.is_configured:
            info["status"] = "AUTH_REQUIRED"
            info["online"] = True
            info["blocker_details"] = (
                "Tender Impulse is an optional paid commercial API. Set TENDER_IMPULSE_API_KEY and "
                "TENDER_IMPULSE_SECRET_TOKEN in backend/.env to enable automated nationwide ingestion."
            )
            return info

        try:
            resp = await self._get("me.php")
            info["online"] = True
            if resp.status_code == 200 and resp.json().get("status") == "success":
                info["authenticated"] = True
                info["status"] = "ACTIVE"
                info["blocker_details"] = None
                info["rate_limit"] = resp.json().get("rate_limit")
            else:
                info["status"] = "AUTH_REQUIRED"
                info["blocker_details"] = f"Credential verification returned HTTP {resp.status_code}"
        except Exception as exc:
            info["online"] = False
            info["status"] = "BLOCKED"
            info["blocker_details"] = f"Tender Impulse API check error: {exc}"
        return info

    def _normalize_item(self, item: Dict[str, Any], detail: Optional[Dict[str, Any]] = None) -> Optional[RawTenderRecord]:
        src_id = item.get("tender_id") or (detail or {}).get("tender_id")
        if src_id is None:
            return None
        title = str(item.get("title") or (detail or {}).get("title") or f"Tender {src_id}").strip()
        if len(title) > 255:
            title = title[:252] + "..."

        notice_no = str(item.get("tender_notice_no") or (detail or {}).get("tender_notice_no") or f"TI-{src_id}").strip()
        org = str(item.get("organisation") or (detail or {}).get("organisation") or "Government of India").strip()

        pub_dt = _parse_ti_datetime(item.get("publish_date") or (detail or {}).get("publish_date"))
        close_dt = _parse_ti_datetime(item.get("deadline_date") or (detail or {}).get("deadline_date"), end_of_day=True)
        if not close_dt:
            return None

        states_list = item.get("states") or (detail or {}).get("states") or []
        raw_state = states_list[0].get("name") if states_list and isinstance(states_list[0], dict) else (states_list[0] if states_list else None)
        state = normalize_indian_state(raw_state)

        sectors_list = item.get("sectors") or (detail or {}).get("sectors") or []
        sector = (
            sectors_list[0].get("name")
            if sectors_list and isinstance(sectors_list[0], dict)
            else (str(sectors_list[0]) if sectors_list else "Government Procurement")
        )

        origin = _infer_origin_portal(notice_no, org)
        docs_raw = (detail or {}).get("documents") or []
        doc_links: List[Dict[str, Any]] = []
        for idx, d in enumerate(docs_raw, start=1):
            doc_links.append(
                {
                    "filename": d.get("file") or f"tender_{src_id}_{idx}.pdf",
                    "url": f"{self.base_url}/document.php?tender_id={src_id}&n={idx}",
                    "external_url": d.get("url"),
                    "document_type": item.get("document_type") or "Tender Notice",
                }
            )

        bidding_type = ((detail or {}).get("bidding_type") or {}).get("name") or item.get("document_type")
        est_val = None
        raw_est = (detail or {}).get("estimated_value")
        if isinstance(raw_est, dict) and raw_est.get("amount") is not None:
            try:
                est_val = Decimal(str(raw_est["amount"]))
            except Exception:
                est_val = None

        status = "CLOSED" if close_dt <= datetime.now(timezone.utc) else "OPEN"

        return RawTenderRecord(
            tender_reference=notice_no[:100],
            title=title,
            issuing_authority=org[:255],
            sector=str(sector)[:100],
            submission_deadline=close_dt,
            source_portal="TENDER_IMPULSE",
            source_tender_id=str(src_id),
            estimated_budget_inr=est_val,
            emd_amount_inr=None,
            msme_emd_exemption=True,
            publication_date=pub_dt,
            official_portal_url=f"https://tenderimpulse.co.in/tenders/{src_id}",
            structured_requirements={
                "description": (detail or {}).get("description"),
                "cpvs": (detail or {}).get("cpvs") or [],
            },
            ingestion_metadata={
                "is_fixture": False,
                "data_source_mode": "LIVE_TENDER_IMPULSE_API",
                "origin_portal": origin,
                "aggregator": "TENDER_IMPULSE",
                "aggregator_tender_id": str(src_id),
                "document_links": doc_links,
                "state": state,
            },
            origin_portal=origin,
            aggregator_source="TENDER_IMPULSE",
            state=state,
            tender_type=str(bidding_type)[:100] if bidding_type else None,
            tender_status=status,
            document_links=doc_links,
        )

    async def fetch_tenders(
        self,
        limit: int = 50,
        start_page: int = 1,
        from_publish_date: Optional[str] = None,
    ) -> List[RawTenderRecord]:
        if not self.is_configured:
            logger.info("[TenderImpulse Connector] Unconfigured credentials; skipping paid API fetch.")
            return []

        records: List[RawTenderRecord] = []
        page = max(1, start_page)
        per_page = min(100, max(1, limit))
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        while len(records) < limit:
            params: Dict[str, Any] = {
                "search_in": "tenders",
                "from_deadline_date": today_str,
                "page": page,
                "per_page": per_page,
            }
            if from_publish_date:
                params["from_publish_date"] = from_publish_date

            resp = await self._get("search.php", params=params)
            if resp.status_code != 200:
                logger.warning("[TenderImpulse Connector] search.php page=%d failed HTTP %d", page, resp.status_code)
                break
            data = resp.json()
            results = data.get("results") or []
            if not results:
                break

            for idx, item in enumerate(results):
                if len(records) >= limit:
                    break
                detail = None
                if idx < 10:  # Enrich top results per page politely
                    tid = item.get("tender_id")
                    if tid is not None:
                        d_resp = await self._get("tender.php", params={"tender_id": tid})
                        if d_resp.status_code == 200:
                            detail = d_resp.json().get("tender")
                rec = self._normalize_item(item, detail)
                if rec:
                    records.append(rec)

            if not data.get("has_more"):
                break
            page += 1

        self.last_sync_checkpoint = str(page)
        self.last_crawl_metadata = {"tenders_retrieved": len(records), "last_page": page}
        return records
