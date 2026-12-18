"""
GePNIC India State & Central e-Procurement Network Connector.

Covers NIC GePNIC portals across 30+ Indian States/UTs (e.g. mahatenders.gov.in,
tntenders.gov.in, wbtenders.gov.in, etenders.kerala.gov.in, etenders.gov.in).

Honesty & Compliance Invariant:
- Live NIC GePNIC Tapestry tables enforce graphical session CAPTCHAs.
- This connector never bypasses CAPTCHAs or fabricates live state records.
- It monitors official GePNIC reachability, surfaces the nationwide state portal
  catalog and CPPP overlap mapping, and exposes an ingestion hook when an
  authorized state/enterprise feed key is provided.
"""

import logging
import re
from typing import Any, Dict, List, Optional
import httpx

from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord
from app.services.ingestion.source_registry import GEPNIC_STATE_PORTALS

logger = logging.getLogger(__name__)


class GePNICPortalConnector(BaseTenderConnector):
    """Unified configurable GePNIC State/UT Network connector."""

    def __init__(
        self,
        probe_url: str = "https://etenders.gov.in/eprocure/app",
        client: Optional[httpx.AsyncClient] = None,
    ):
        self.probe_url = probe_url
        self._custom_client = client

    @property
    def portal_name(self) -> str:
        return "GEPNIC"

    @property
    def portal_title(self) -> str:
        return "GePNIC National & State e-Procurement Network (30+ States/UTs)"

    @property
    def official_url(self) -> str:
        return "https://gepnic.gov.in/"

    async def check_availability(self) -> Dict[str, Any]:
        status_info: Dict[str, Any] = {
            "portal_name": self.portal_name,
            "portal_title": self.portal_title,
            "official_url": self.official_url,
            "authenticated": False,
            "access_mode": "NIC GePNIC Directory + Captcha Check (Aggregator Bridge Supported)",
            "state_portals_catalogued": len(GEPNIC_STATE_PORTALS),
        }

        try:
            if self._custom_client:
                resp = await self._custom_client.get(self.probe_url)
            else:
                async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                    resp = await client.get(self.probe_url, headers={"User-Agent": "Mozilla/5.0"})

            has_captcha = bool(re.search(r"captcha|Enter Captcha", resp.text, re.I))
            status_info["online"] = resp.status_code < 400
            if has_captcha:
                status_info["status"] = "BLOCKED_CAPTCHA"
                status_info["blocker_details"] = (
                    f"NIC GePNIC state/central portals ({len(GEPNIC_STATE_PORTALS)} catalogued; e.g. Maharashtra, "
                    "Tamil Nadu, West Bengal, Kerala, Odisha, UP) enforce Tapestry graphical CAPTCHAs on public tender tables "
                    "and overlap partially with CPPP. Configure TenderKart or Tender Impulse aggregators to ingest live state GePNIC feeds."
                )
            else:
                status_info["status"] = "BLOCKED"
                status_info["blocker_details"] = (
                    "GePNIC Tapestry session state required; public unauthenticated JSON feed is unavailable."
                )
        except Exception as exc:
            status_info["online"] = False
            status_info["status"] = "BLOCKED"
            status_info["blocker_details"] = f"GePNIC probe error: {exc}"

        return status_info

    async def fetch_tenders(self, limit: int = 50) -> List[RawTenderRecord]:
        """
        GePNIC public web tables require graphical CAPTCHA. Returns empty list cleanly
        rather than bypassing CAPTCHA or fabricating live state tenders.
        State GePNIC tenders discovered via TenderKart / Tender Impulse are automatically
        tagged with origin_portal='GEPNIC' and their respective Indian State.
        """
        logger.info(
            "[GePNIC Connector] Skipping unauthenticated scrape of %d NIC GePNIC portals (graphical CAPTCHA enforced).",
            len(GEPNIC_STATE_PORTALS),
        )
        return []
