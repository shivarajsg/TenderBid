"""
Karnataka Public Procurement Portal (KPPP) Official Live Connector.

Connects to the public KPPP JSON portal-service endpoints at:
https://kppp.karnataka.gov.in/supplier-registration-service/v1/api

Capabilities:
- Unauthenticated public search across WORKS, GOODS, and SERVICES categories
- Pagination via ?page=0..N&size=..&order-by-tender-publish=true + X-Total-Count
- Per-tender enrichment via full-view (EMD, tender fee, evaluation type)
- Public downloadable NIT/BOQ attachment discovery via get-{cat}-tender-files
- Corrigendum discovery via {cat}-tender-corrigendums
- Polite rate limiting and exponential backoff retries
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import get_settings
from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord

logger = logging.getLogger(__name__)

IST_TZ = timezone(timedelta(hours=5, minutes=30))

KPPP_BASE_API = "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api"

KPPP_CATEGORY_ENDPOINTS: Dict[str, Dict[str, str]] = {
    "WORKS": {
        "search": "portal-service/works/search-eproc-tenders",
        "full_view": "portal-service/{nit_id}/works-tender-full-view",
        "files": "portal-service/{tender_id}/get-works-tender-files",
        "download": "portal-service/{tender_id}/works-tender-file/{file_uuid}/download-file",
        "corrigenda": "portal-service/{tender_id}/works-tender-corrigendums",
    },
    "GOODS": {
        "search": "portal-service/search-eproc-tenders",
        "full_view": "portal-service/{nit_id}/goods-tender-full-view",
        "files": "portal-service/{tender_id}/get-goods-tender-files",
        "download": "portal-service/{tender_id}/goods-tender-file/{file_uuid}/download-file",
        "corrigenda": "portal-service/{tender_id}/goods-tender-corrigendums",
    },
    "SERVICES": {
        "search": "portal-service/services/search-eproc-tenders",
        "full_view": "portal-service/{nit_id}/service-tender-full-view",
        "files": "portal-service/{tender_id}/get-services-tender-files",
        "download": "portal-service/{tender_id}/services-tender-file/{file_uuid}/download-file",
        "corrigenda": "portal-service/{tender_id}/services-tender-corrigendums",
    },
}


def parse_kppp_ist_datetime(raw: Optional[str]) -> Optional[datetime]:
    """Parse KPPP 'DD-MM-YYYY HH:MM:SS' (IST) strings into UTC timezone-aware datetimes."""
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.replace(tzinfo=IST_TZ).astimezone(timezone.utc)
        except ValueError:
            continue
    try:
        iso_dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if iso_dt.tzinfo is None:
            iso_dt = iso_dt.replace(tzinfo=IST_TZ)
        return iso_dt.astimezone(timezone.utc)
    except Exception:
        return None


def _infer_kppp_sector(category: str, title: str, work_category: Optional[str]) -> str:
    text = f"{title} {work_category or ''}".lower()
    if any(k in text for k in ["solar", "renewable", "photovoltaic", "wind"]):
        return "Renewable Energy"
    if any(k in text for k in ["electrical", "transformer", "switchgear", "substation", "ups", "led", "cable"]):
        return "Electrical & Electronics"
    if any(k in text for k in ["software", "server", "computer", "network", "it ", "data center", "cctv"]):
        return "Information Technology"
    if any(k in text for k in ["hospital", "medical", "forensic", "laboratory", "pharma", "clinic", "analyzer"]):
        return "Medical & Healthcare"
    if any(k in text for k in ["road", "highway", "bridge", "transport", "vehicle", "bus"]):
        return "Transportation"
    if any(k in text for k in ["water", "sewage", "pipeline", "drain", "canal", "borewell"]):
        return "Infrastructure"
    if category == "WORKS":
        return "Civil & Construction"
    if category == "GOODS":
        return "Machinery & Equipment"
    return "Other Sectors"


def _extract_karnataka_city(location_name: Optional[str]) -> Optional[str]:
    if not location_name:
        return None
    known_cities = [
        "Bengaluru", "Bangalore", "Mysuru", "Mysore", "Mangaluru", "Mangalore",
        "Hubballi", "Dharwad", "Belagavi", "Kalaburagi", "Ballari", "Davangere",
        "Shivamogga", "Tumakuru", "Udupi", "Raichur", "Bidar", "Hassan", "Mandya",
        "Kolar", "Chikkamagaluru", "Kodagu", "Bagalkot", "Vijayapura", "Gadag",
        "Haveri", "Koppal", "Yadgir", "Chamarajanagar", "Chikkaballapur", "Ramanagara",
        "Bhadravathi", "Karkala", "Uttara Kannada", "Dakshina Kannada",
    ]
    lower = location_name.lower()
    for city in known_cities:
        if city.lower() in lower:
            return "Bengaluru" if city == "Bangalore" else ("Mysuru" if city == "Mysore" else city)
    return None


class KPPPTenderConnector(BaseTenderConnector):
    """
    Live Karnataka Public Procurement Portal (KPPP) connector.
    Retrieves genuine published Works, Goods, and Services tenders along with
    financial/EMD metadata, corrigenda, and direct PDF/DOCX document download URLs.
    """

    def __init__(
        self,
        base_url: str = KPPP_BASE_API,
        client: Optional[httpx.AsyncClient] = None,
        timeout: float = 20.0,
        max_retries: int = 3,
        enrich_details_limit: int = 15,
    ):
        settings = get_settings()
        self.base_url = base_url.rstrip("/")
        self._custom_client = client
        self.timeout = timeout
        self.max_retries = max_retries
        self.enrich_details_limit = enrich_details_limit
        self.rate_delay = max(0.0, float(getattr(settings, "INGESTION_RATE_LIMIT_DELAY_SECONDS", 0.25)))
        self.last_crawl_metadata: Dict[str, Any] = {}
        self.last_sync_checkpoint: Optional[str] = None

    @property
    def portal_name(self) -> str:
        return "KPPP"

    @property
    def portal_title(self) -> str:
        return "Karnataka Public Procurement Portal (KPPP)"

    @property
    def official_url(self) -> str:
        return "https://kppp.karnataka.gov.in/#/portal/searchTender/live"

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": "https://kppp.karnataka.gov.in",
            "Referer": "https://kppp.karnataka.gov.in/",
        }

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> httpx.Response:
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = await client.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    json=json_body,
                    params=params,
                )
                if resp.status_code in (429, 502, 503, 504) and attempt < self.max_retries:
                    await asyncio.sleep(0.5 * attempt)
                    continue
                return resp
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * attempt)
        if last_exc:
            raise last_exc
        raise RuntimeError(f"KPPP request failed after {self.max_retries} attempts")

    async def check_availability(self) -> Dict[str, Any]:
        status_info: Dict[str, Any] = {
            "portal_name": self.portal_name,
            "portal_title": self.portal_title,
            "official_url": self.official_url,
            "authenticated": True,
            "access_mode": "Live Public KPPP REST API (Works / Goods / Services)",
            "status": "ACTIVE",
            "blocker_details": None,
        }
        try:
            async def _probe(c: httpx.AsyncClient) -> httpx.Response:
                return await self._request(
                    c,
                    "POST",
                    KPPP_CATEGORY_ENDPOINTS["WORKS"]["search"],
                    json_body={"category": "WORKS", "status": "PUBLISHED", "tenderType": "OPEN"},
                    params={"page": 0, "size": 1, "order-by-tender-publish": "true"},
                )

            if self._custom_client:
                resp = await _probe(self._custom_client)
            else:
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                    resp = await _probe(client)

            status_info["online"] = resp.status_code == 200
            if resp.status_code == 200:
                total = resp.headers.get("X-Total-Count") or resp.headers.get("x-total-count")
                if total:
                    status_info["live_works_count"] = int(total)
            else:
                status_info["status"] = "BLOCKED"
                status_info["blocker_details"] = f"KPPP search endpoint returned HTTP {resp.status_code}"
        except Exception as exc:
            status_info["online"] = False
            status_info["status"] = "BLOCKED"
            status_info["blocker_details"] = f"KPPP probe failed: {exc}"
        return status_info

    async def _enrich_item(
        self,
        client: httpx.AsyncClient,
        category: str,
        item: Dict[str, Any],
    ) -> Dict[str, Any]:
        endpoints = KPPP_CATEGORY_ENDPOINTS[category]
        tender_id = item.get("id")
        nit_id = item.get("nitId") or tender_id
        enriched: Dict[str, Any] = {"detail": None, "files": [], "corrigenda": []}

        if tender_id is None:
            return enriched

        # 1. Fetch files list (direct download URLs)
        try:
            if self.rate_delay > 0:
                await asyncio.sleep(self.rate_delay * 0.5)
            f_resp = await self._request(
                client,
                "GET",
                endpoints["files"].format(tender_id=tender_id),
            )
            if f_resp.status_code == 200 and isinstance(f_resp.json(), list):
                for f in f_resp.json():
                    file_uuid = f.get("uuid")
                    file_name = f.get("fileName") or f"kppp_{tender_id}.pdf"
                    if file_uuid:
                        dl_url = f"{self.base_url}/{endpoints['download'].format(tender_id=tender_id, file_uuid=file_uuid)}"
                        enriched["files"].append(
                            {
                                "uuid": file_uuid,
                                "filename": file_name,
                                "document_type": f.get("documentType") or "Tender Document",
                                "url": dl_url,
                            }
                        )
        except Exception as exc:
            logger.debug("[KPPP Connector] Files lookup skipped for %s/%s: %s", category, tender_id, exc)

        # 2. Fetch tender full-view for EMD, tenderFee, evaluationTypeText
        if nit_id is not None:
            try:
                d_resp = await self._request(
                    client,
                    "GET",
                    endpoints["full_view"].format(nit_id=nit_id),
                )
                if d_resp.status_code == 200 and isinstance(d_resp.json(), dict):
                    enriched["detail"] = d_resp.json().get("noticeInvitingTenderDTO") or d_resp.json()
            except Exception as exc:
                logger.debug("[KPPP Connector] Full-view lookup skipped for %s/%s: %s", category, nit_id, exc)

        # 3. Fetch corrigenda if flagged
        if item.get("canViewCorrigendum"):
            try:
                c_resp = await self._request(
                    client,
                    "GET",
                    endpoints["corrigenda"].format(tender_id=tender_id),
                )
                if c_resp.status_code == 200 and isinstance(c_resp.json(), list):
                    enriched["corrigenda"] = c_resp.json()
            except Exception as exc:
                logger.debug("[KPPP Connector] Corrigendum lookup skipped for %s: %s", tender_id, exc)

        return enriched

    def _normalize_item(
        self,
        category: str,
        item: Dict[str, Any],
        enriched: Optional[Dict[str, Any]] = None,
    ) -> Optional[RawTenderRecord]:
        tender_id = item.get("id")
        tender_num = str(item.get("tenderNumber") or f"KPPP-{category}-{tender_id}").strip()
        title = str(item.get("title") or item.get("description") or tender_num).strip()
        if len(title) > 255:
            title = title[:252] + "..."

        dept = str(item.get("deptName") or "Government of Karnataka").strip()
        location_name = str(item.get("locationName") or "").strip() or None
        issuing_authority = f"{dept} ({location_name})" if location_name else dept
        if len(issuing_authority) > 255:
            issuing_authority = issuing_authority[:252] + "..."

        detail = (enriched or {}).get("detail") or {}
        closing_dt = parse_kppp_ist_datetime(
            item.get("tenderClosureDate") or detail.get("tenderReceiptClose")
        )
        if not closing_dt:
            return None
        pub_dt = parse_kppp_ist_datetime(item.get("publishedDate") or detail.get("publishedDate"))

        raw_ecv = item.get("ecv")
        budget = None
        if raw_ecv is not None:
            try:
                budget = Decimal(str(raw_ecv))
            except Exception:
                budget = None

        raw_emd = detail.get("emd")
        emd = None
        if raw_emd is not None:
            try:
                emd = Decimal(str(raw_emd))
            except Exception:
                emd = None

        files = (enriched or {}).get("files") or []
        corrigenda = (enriched or {}).get("corrigenda") or []
        has_corrigendum = bool(item.get("canViewCorrigendum") or corrigenda)

        tender_status = "CORRIGENDUM_UPDATED" if has_corrigendum else "OPEN"
        if closing_dt <= datetime.now(timezone.utc):
            tender_status = "CLOSED"

        evaluation_type = detail.get("evaluationTypeText") or item.get("tenderType") or item.get("invitingStrategyText")
        sector = _infer_kppp_sector(category, title, item.get("workCategoryName"))
        city = _extract_karnataka_city(location_name)

        meta: Dict[str, Any] = {
            "is_fixture": False,
            "data_source_mode": "LIVE_KPPP_API",
            "kppp_id": tender_id,
            "kppp_nit_id": item.get("nitId"),
            "kppp_category": category,
            "work_category_name": item.get("workCategoryName"),
            "location_name": location_name,
            "evaluation_type": evaluation_type,
            "tender_fee": detail.get("tenderFee"),
            "contact_person": detail.get("contactPerson"),
            "document_links": files,
            "state": "Karnataka",
            "city": city,
        }

        structured_reqs: Dict[str, Any] = {
            "mandatory_documents": ["GST Registration Certificate", "KPPP Vendor Registration / PAN"],
            "technical_clauses": [item.get("description")] if item.get("description") else [],
            "tender_fee_inr": float(detail["tenderFee"]) if detail.get("tenderFee") else None,
            "evaluation_type": evaluation_type,
        }
        if files:
            structured_reqs["published_attachment_names"] = [f["filename"] for f in files]

        # Official portal URL links directly to KPPP live tender search or primary PDF if present
        portal_url = "https://kppp.karnataka.gov.in/#/portal/searchTender/live"

        return RawTenderRecord(
            tender_reference=tender_num[:100],
            title=title,
            issuing_authority=issuing_authority,
            sector=sector[:100],
            submission_deadline=closing_dt,
            source_portal="KPPP",
            source_tender_id=f"KPPP-{category}-{tender_id}",
            estimated_budget_inr=budget,
            emd_amount_inr=emd,
            msme_emd_exemption=True,
            publication_date=pub_dt,
            official_portal_url=portal_url,
            structured_requirements=structured_reqs,
            ingestion_metadata=meta,
            origin_portal="KPPP",
            aggregator_source=None,
            state="Karnataka",
            city=city,
            department=dept[:255],
            tender_type=str(evaluation_type)[:100] if evaluation_type else category,
            tender_status=tender_status,
            document_links=files,
            corrigenda=corrigenda,
        )

    async def fetch_tenders(
        self,
        limit: int = 50,
        start_page: int = 0,
        categories: Optional[List[str]] = None,
    ) -> List[RawTenderRecord]:
        """Fetch live Karnataka government tenders across WORKS, GOODS, and SERVICES."""
        target_cats = categories or ["WORKS", "GOODS", "SERVICES"]
        per_cat_limit = max(1, (limit + len(target_cats) - 1) // len(target_cats))
        records: List[RawTenderRecord] = []
        seen_ids = set()
        enriched_count = 0
        cat_totals: Dict[str, int] = {}

        async def _run(client: httpx.AsyncClient) -> None:
            nonlocal enriched_count
            for cat in target_cats:
                if len(records) >= limit:
                    break
                ep = KPPP_CATEGORY_ENDPOINTS[cat]["search"]
                page = max(0, start_page)
                cat_collected = 0
                page_size = min(20, per_cat_limit)

                while cat_collected < per_cat_limit and len(records) < limit:
                    payload = {
                        "tenderNumber": None,
                        "category": cat,
                        "status": "PUBLISHED",
                        "deptId": None,
                        "publishedFromDate": None,
                        "publishedToDate": None,
                        "tenderType": "OPEN",
                        "title": None,
                        "ecv": None,
                        "location": None,
                        "tenderClosureFromDate": None,
                        "tenderClosureToDate": None,
                    }
                    resp = await self._request(
                        client,
                        "POST",
                        ep,
                        json_body=payload,
                        params={
                            "page": page,
                            "size": page_size,
                            "order-by-tender-publish": "true",
                        },
                    )
                    if resp.status_code != 200:
                        logger.warning("[KPPP Connector] Search %s page=%d failed HTTP %d", cat, page, resp.status_code)
                        break

                    total_hdr = resp.headers.get("X-Total-Count") or resp.headers.get("x-total-count")
                    if total_hdr:
                        try:
                            cat_totals[cat] = int(total_hdr)
                        except ValueError:
                            pass

                    items = resp.json()
                    if not isinstance(items, list) or not items:
                        break

                    for item in items:
                        if cat_collected >= per_cat_limit or len(records) >= limit:
                            break
                        uid = f"KPPP-{cat}-{item.get('id')}"
                        if uid in seen_ids:
                            continue
                        seen_ids.add(uid)

                        enriched = None
                        if enriched_count < self.enrich_details_limit:
                            enriched = await self._enrich_item(client, cat, item)
                            enriched_count += 1

                        rec = self._normalize_item(cat, item, enriched)
                        if rec:
                            records.append(rec)
                            cat_collected += 1

                    if len(items) < page_size:
                        break
                    page += 1
                    if self.rate_delay > 0:
                        await asyncio.sleep(self.rate_delay)

        if self._custom_client:
            await _run(self._custom_client)
        else:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                await _run(client)

        self.last_crawl_metadata = {
            "category_totals": cat_totals,
            "tenders_retrieved": len(records),
            "details_enriched": enriched_count,
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }
        self.last_sync_checkpoint = str(start_page)
        logger.info("[KPPP Connector] Retrieved %d live Karnataka tender records (totals=%s).", len(records), cat_totals)
        return records
