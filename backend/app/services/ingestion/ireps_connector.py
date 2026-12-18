"""
Indian Railways E-Procurement System (IREPS) Official Connector.

Official website: https://www.ireps.gov.in/
Covers Indian Railways Materials, Electrical, Engineering Works, and Services tenders.

Honesty & Compliance Invariant:
- IREPS public tender search (/epsn/guestLogin.do) enforces graphical session CAPTCHA.
- This connector never bypasses CAPTCHAs or fabricates live Railway tenders.
- It monitors official IREPS availability and documents the CAPTCHA boundary honestly.
"""

import logging
import re
from typing import Any, Dict, List, Optional
import httpx

from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord

logger = logging.getLogger(__name__)


class IREPSTenderConnector(BaseTenderConnector):
    """Official Indian Railways E-Procurement System (IREPS) connector."""

    def __init__(
        self,
        guest_search_url: str = "https://www.ireps.gov.in/epsn/guestLogin.do",
        client: Optional[httpx.AsyncClient] = None,
    ):
        self.guest_search_url = guest_search_url
        self._custom_client = client

    @property
    def portal_name(self) -> str:
        return "IREPS"

    @property
    def portal_title(self) -> str:
        return "Indian Railways E-Procurement System (IREPS)"

    @property
    def official_url(self) -> str:
        return "https://www.ireps.gov.in/"

    async def check_availability(self) -> Dict[str, Any]:
        status_info: Dict[str, Any] = {
            "portal_name": self.portal_name,
            "portal_title": self.portal_title,
            "official_url": self.official_url,
            "authenticated": False,
            "access_mode": "Official Portal Reachable (Public Search CAPTCHA Protected)",
        }
        try:
            if self._custom_client:
                resp = await self._custom_client.get(self.guest_search_url)
            else:
                async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                    resp = await client.get(self.guest_search_url, headers={"User-Agent": "Mozilla/5.0"})

            has_captcha = bool(re.search(r"captcha|Enter Captcha", resp.text, re.I))
            status_info["online"] = resp.status_code < 400
            if has_captcha:
                status_info["status"] = "BLOCKED_CAPTCHA"
                status_info["blocker_details"] = (
                    "IREPS public guest tender search (/epsn/guestLogin.do) enforces graphical CAPTCHA & session validation. "
                    "Automated CAPTCHA bypass is prohibited. Railway tenders are ingested when discovered via authorized aggregators "
                    "or inspected directly on ireps.gov.in."
                )
            else:
                status_info["status"] = "BLOCKED"
                status_info["blocker_details"] = "IREPS does not expose an unauthenticated public JSON endpoint."
        except Exception as exc:
            status_info["online"] = False
            status_info["status"] = "BLOCKED"
            status_info["blocker_details"] = f"IREPS probe error: {exc}"
        return status_info

    async def fetch_tenders(self, limit: int = 50) -> List[RawTenderRecord]:
        """Returns [] honestly when public search is CAPTCHA-gated; never fabricates Railway notices."""
        logger.info("[IREPS Connector] Public guest search requires graphical CAPTCHA; skipping automated scrape.")
        return []
