import io
import json
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest
from sqlalchemy import select

from app.core.security import UserRole, create_access_token, hash_password
from app.models.tender import Tender
from app.models.user import User
from app.services.extraction_service import DocumentExtractionService
from app.services.ingestion.base_connector import BaseTenderConnector, RawTenderRecord
from app.services.ingestion.gepnic_connector import GePNICPortalConnector
from app.services.ingestion.ingestion_service import TenderIngestionService
from app.services.ingestion.ireps_connector import IREPSTenderConnector
from app.services.ingestion.kppp_connector import KPPPTenderConnector
from app.services.ingestion.source_registry import normalize_indian_state
from app.services.ingestion.tenderimpulse_connector import TenderImpulseConnector


def _build_minimal_docx_bytes(paragraph_text: str) -> bytes:
    buf = io.BytesIO()
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{paragraph_text}</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _build_minimal_xlsx_bytes(cell_text: str) -> bytes:
    buf = io.BytesIO()
    ss_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<si><t>{cell_text}</t></si></sst>"
    )
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData>'
        "</worksheet>"
    )
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("xl/sharedStrings.xml", ss_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_kppp_connector_fetch_and_enrich():
    """Verify KPPP connector parses WORKS/GOODS listings, enriches EMD/files/corrigenda, and normalizes state."""
    future_str = (datetime.now(timezone.utc) + timedelta(days=12)).strftime("%d-%m-%Y %H:%M:%S")
    pub_str = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%d-%m-%Y %H:%M:%S")

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "works/search-eproc-tenders" in url:
            return httpx.Response(
                200,
                headers={"X-Total-Count": "1"},
                json=[
                    {
                        "id": 9001,
                        "nitId": 9002,
                        "tenderNumber": "KPWD/2026-27/ROAD/101",
                        "title": "Upgradation of District Highway near Mysuru",
                        "description": "Road resurfacing and drainage work",
                        "category": "WORKS",
                        "ecv": 4500000.0,
                        "deptName": "Karnataka Public Works Department",
                        "locationName": "Mysuru Division",
                        "publishedDate": pub_str,
                        "tenderClosureDate": future_str,
                        "canViewCorrigendum": True,
                        "workCategoryName": "Road Works",
                    }
                ],
            )
        if "get-works-tender-files" in url:
            return httpx.Response(
                200,
                json=[{"uuid": "file-uuid-1", "fileName": "NIT_Mysuru.pdf", "documentType": "Tender Document"}],
            )
        if "works-tender-full-view" in url:
            return httpx.Response(
                200,
                json={
                    "noticeInvitingTenderDTO": {
                        "emd": "90000.00",
                        "tenderFee": "1000.00",
                        "evaluationTypeText": "Two Cover System",
                    }
                },
            )
        if "works-tender-corrigendums" in url:
            return httpx.Response(200, json=[{"id": 1, "remarks": "Extended submission date"}])
        return httpx.Response(200, json=[])

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    conn = KPPPTenderConnector(client=mock_client, rate_delay=0.0) if hasattr(KPPPTenderConnector, "rate_delay") else KPPPTenderConnector(client=mock_client)
    conn.rate_delay = 0.0
    records = await conn.fetch_tenders(limit=5, categories=["WORKS"])
    await mock_client.aclose()

    assert len(records) == 1
    rec = records[0]
    assert rec.source_portal == "KPPP"
    assert rec.origin_portal == "KPPP"
    assert rec.state == "Karnataka"
    assert rec.city == "Mysuru"
    assert rec.emd_amount_inr == Decimal("90000.00")
    assert rec.tender_status == "CORRIGENDUM_UPDATED"
    assert len(rec.document_links) == 1
    assert rec.document_links[0]["filename"] == "NIT_Mysuru.pdf"


@pytest.mark.asyncio
async def test_gepnic_and_ireps_honest_captcha_detection():
    """Verify GePNIC & IREPS report BLOCKED_CAPTCHA honestly and return empty list without bypassing."""
    def captcha_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html><body><form>Enter Captcha <img src='captcha.png'/></form></body></html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(captcha_handler)) as mc:
        gepnic = GePNICPortalConnector(client=mc)
        g_avail = await gepnic.check_availability()
        assert g_avail["status"] == "BLOCKED_CAPTCHA"
        assert await gepnic.fetch_tenders(limit=10) == []

        ireps = IREPSTenderConnector(client=mc)
        i_avail = await ireps.check_availability()
        assert i_avail["status"] == "BLOCKED_CAPTCHA"
        assert await ireps.fetch_tenders(limit=10) == []


@pytest.mark.asyncio
async def test_tender_impulse_adapter_unconfigured_and_configured():
    """Verify TenderImpulseConnector returns AUTH_REQUIRED unconfigured, and fetches/normalizes cleanly when configured."""
    unconf = TenderImpulseConnector()
    avail = await unconf.check_availability()
    assert avail["status"] == "AUTH_REQUIRED"
    assert await unconf.fetch_tenders(limit=10) == []

    future_date = (datetime.now(timezone.utc) + timedelta(days=10)).strftime("%Y-%m-%d")

    def ti_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert request.headers.get("X-API-Key") == "ti_test_key"
        assert request.headers.get("Authorization") == "Bearer tis_test_secret"
        if "me.php" in url:
            return httpx.Response(200, json={"status": "success", "rate_limit": {"per_minute": 60}})
        if "search.php" in url:
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "has_more": False,
                    "results": [
                        {
                            "tender_id": 771234,
                            "title": "Supply of Solar Microgrid Equipment",
                            "organisation": "Maharashtra Energy Development Agency",
                            "tender_notice_no": "MEDA/SOLAR/2026/88",
                            "publish_date": "2026-12-10 10:00:00",
                            "deadline_date": future_date,
                            "states": [{"id": 14, "name": "Maharashtra"}],
                            "sectors": [{"id": 41, "name": "Energy Tenders"}],
                        }
                    ],
                },
            )
        if "tender.php" in url:
            return httpx.Response(
                200,
                json={
                    "status": "success",
                    "tender": {
                        "tender_id": 771234,
                        "description": "Turnkey solar installation",
                        "bidding_type": {"id": 2, "name": "Open Tender"},
                        "documents": [{"file": "RFP_Solar.pdf", "url": "https://tenderimpulse.com/upload/RFP.pdf"}],
                    },
                },
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(ti_handler)) as mc:
        ti = TenderImpulseConnector(api_key="ti_test_key", secret_token="tis_test_secret", client=mc)
        check = await ti.check_availability()
        assert check["status"] == "ACTIVE"
        recs = await ti.fetch_tenders(limit=5)
        assert len(recs) == 1
        assert recs[0].source_portal == "TENDER_IMPULSE"
        assert recs[0].aggregator_source == "TENDER_IMPULSE"
        assert recs[0].state == "Maharashtra"
        assert recs[0].origin_portal == "GEPNIC"
        assert len(recs[0].document_links) == 1


@pytest.mark.asyncio
async def test_cross_source_dedup_official_promotion_and_circuit_breaker(db_session):
    """
    Verify:
    1. Same tender ingested from aggregator first, then official source promotes official fields & preserves source_references.
    2. Unrelated tender with identical title on a different authority/reference is NOT wrongly merged.
    3. Failing connector trips circuit breaker without aborting healthy connectors.
    """
    deadline = datetime.now(timezone.utc) + timedelta(days=15)

    class AggStub(BaseTenderConnector):
        portal_name = "TENDERKART"
        portal_title = "TenderKart"
        official_url = "https://tenderkart.in"

        async def check_availability(self):
            return {"status": "ACTIVE"}

        async def fetch_tenders(self, limit: int = 50):
            return [
                RawTenderRecord(
                    tender_reference="CPPP/2026/MH/5501",
                    title="Supply of Substation Panels",
                    issuing_authority="MSEDCL Pune",
                    sector="Electrical",
                    submission_deadline=deadline,
                    source_portal="TENDERKART",
                    source_tender_id="tk-uuid-5501",
                    official_portal_url="https://tenderkart.in/tender/tk-uuid-5501",
                    origin_portal="CPPP",
                    aggregator_source="TENDERKART",
                    state="Maharashtra",
                    ingestion_metadata={"is_fixture": False},
                )
            ]

    class OfficialStub(BaseTenderConnector):
        portal_name = "CPPP"
        portal_title = "CPPP"
        official_url = "https://eprocure.gov.in"

        async def check_availability(self):
            return {"status": "ACTIVE"}

        async def fetch_tenders(self, limit: int = 50):
            return [
                RawTenderRecord(
                    tender_reference="CPPP/2026/MH/5501",
                    title="Official CPPP: Supply of 33kV Substation Panels",
                    issuing_authority="MSEDCL Pune",
                    sector="Electrical",
                    submission_deadline=deadline + timedelta(days=2),
                    source_portal="CPPP",
                    source_tender_id="2026_MSEDCL_5501",
                    estimated_budget_inr=Decimal("8500000.00"),
                    official_portal_url="https://eprocure.gov.in/eprocure/app?tenderId=2026_MSEDCL_5501",
                    origin_portal="CPPP",
                    aggregator_source=None,
                    corrigenda=[{"no": 1, "note": "Date extended by 2 days"}],
                    ingestion_metadata={"is_fixture": False},
                ),
                # Distinct tender with similar title but different reference & authority -> must NOT merge
                RawTenderRecord(
                    tender_reference="CPPP/2026/GJ/9999",
                    title="Supply of Substation Panels",
                    issuing_authority="GUVNL Vadodara",
                    sector="Electrical",
                    submission_deadline=deadline,
                    source_portal="CPPP",
                    source_tender_id="2026_GUVNL_9999",
                    origin_portal="CPPP",
                    state="Gujarat",
                    ingestion_metadata={"is_fixture": False},
                ),
            ]

    class BrokenStub(BaseTenderConnector):
        portal_name = "BROKEN_PORTAL"
        portal_title = "Broken"
        official_url = "https://example.gov.in"

        async def check_availability(self):
            return {"status": "ACTIVE"}

        async def fetch_tenders(self, limit: int = 50):
            raise RuntimeError("Simulated upstream timeout")

    # Sync Aggregator first
    svc1 = TenderIngestionService(db_session, connectors=[AggStub()])
    run1 = await svc1.sync_portal("ALL")
    assert run1.status == "SUCCESS"
    assert run1.tenders_ingested == 1

    # Sync Official + BrokenStub -> Official promotes & inserts distinct GJ tender; BrokenStub fails gracefully
    svc2 = TenderIngestionService(db_session, connectors=[BrokenStub(), OfficialStub()])
    run2 = await svc2.sync_portal("ALL")
    assert run2.status == "PARTIAL"
    assert run2.tenders_ingested == 1  # GJ distinct tender
    assert run2.tenders_updated == 1   # MH promoted from aggregator to official

    rows = (await db_session.execute(select(Tender).order_by(Tender.tender_reference))).scalars().all()
    assert len(rows) == 2
    mh = next(r for r in rows if r.tender_reference == "CPPP/2026/MH/5501")
    assert mh.source_portal == "CPPP"
    assert mh.origin_portal == "CPPP"
    assert mh.state == "Maharashtra"  # Retained from aggregator enrichment
    assert mh.estimated_budget_inr == Decimal("8500000.00")
    assert mh.tender_status == "CORRIGENDUM_UPDATED"
    assert len(mh.source_references or []) == 2
    assert len(mh.audit_trail or []) >= 2


def test_multi_format_document_extraction_and_zip_slip_guard(tmp_path: Path):
    """Verify DOCX, XLSX, legacy DOC, and safe ZIP extraction with path traversal protection."""
    svc = DocumentExtractionService()

    docx_path = tmp_path / "nit.docx"
    docx_path.write_bytes(_build_minimal_docx_bytes("Minimum annual turnover INR 50 Lakhs and GST Certificate mandatory."))
    docx_res = svc.extract_document(docx_path)
    assert docx_res.total_characters > 20
    assert "turnover" in docx_res.pages[0].text.lower()
    assert docx_res.pages[0].extraction_method == "ooxml_docx"

    xlsx_path = tmp_path / "boq.xlsx"
    xlsx_path.write_bytes(_build_minimal_xlsx_bytes("33kV Vacuum Circuit Breaker Qty 12 Units"))
    xlsx_res = svc.extract_document(xlsx_path)
    assert "Vacuum Circuit Breaker" in xlsx_res.pages[0].text
    assert xlsx_res.pages[0].extraction_method == "ooxml_xlsx"

    doc_path = tmp_path / "legacy.doc"
    doc_path.write_bytes(b"{\\rtf1\\ansi Eligible MSME bidder must submit Udyam Certificate and ISO 9001.}")
    doc_res = svc.extract_document(doc_path)
    assert "Udyam Certificate" in doc_res.pages[0].text

    zip_path = tmp_path / "bundle.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../../evil.txt", "SHOULD_NOT_BE_EXTRACTED")
        zf.writestr("specs.txt", "Transformer oil dielectric test mandatory 60 kV.")
    zip_res = svc.extract_document(zip_path)
    combined = "\n".join(p.text for p in zip_res.pages)
    assert "Transformer oil dielectric" in combined
    assert "SHOULD_NOT_BE_EXTRACTED" not in combined


@pytest.mark.asyncio
async def test_multi_portal_api_endpoints_and_admin_toggle(client, db_session):
    """Verify /tenders state filter, /tenders/sources/stats, and admin source toggle RBAC."""
    msme = User(
        id=uuid.uuid4(),
        email="msme_mp@example.com",
        hashed_password=hash_password("Pass123!"),
        full_name="MSME User",
        role=UserRole.MSME_USER,
        is_active=True,
    )
    admin = User(
        id=uuid.uuid4(),
        email="admin_mp@example.com",
        hashed_password=hash_password("Pass123!"),
        full_name="Admin User",
        role=UserRole.ADMIN,
        is_active=True,
    )
    t_ka = Tender(
        id=uuid.uuid4(),
        tender_reference="KPPP/TEST/KA/001",
        title="Supply of Street Lights in Mysuru",
        issuing_authority="Mysuru City Corp",
        sector="Electrical",
        submission_deadline=datetime.now(timezone.utc) + timedelta(days=5),
        source_portal="KPPP",
        origin_portal="KPPP",
        state="Karnataka",
        city="Mysuru",
        tender_status="OPEN",
    )
    db_session.add_all([msme, admin, t_ka])
    await db_session.commit()

    msme_token = create_access_token(subject=str(msme.id), role=msme.role)
    admin_token = create_access_token(subject=str(admin.id), role=admin.role)

    # Filter by state
    res = await client.get(
        "/api/v1/tenders?state=Karnataka",
        headers={"Authorization": f"Bearer {msme_token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["state"] == "Karnataka"

    # Source stats
    stats_res = await client.get(
        "/api/v1/tenders/sources/stats",
        headers={"Authorization": f"Bearer {msme_token}"},
    )
    assert stats_res.status_code == 200
    assert stats_res.json()["by_state"]["Karnataka"] == 1

    # RBAC: MSME cannot toggle source; Admin can
    forbid = await client.patch(
        "/api/v1/tenders/ingestion/sources/KPPP",
        json={"enabled": False},
        headers={"Authorization": f"Bearer {msme_token}"},
    )
    assert forbid.status_code == 403

    ok = await client.patch(
        "/api/v1/tenders/ingestion/sources/KPPP",
        json={"enabled": False, "reset_circuit": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert ok.status_code == 200
    assert ok.json()["enabled"] is False


def test_state_normalization_helper():
    assert normalize_indian_state("bengaluru") == "Karnataka"
    assert normalize_indian_state("NCT of Delhi") == "Delhi"
    assert normalize_indian_state("Tamilnadu") == "Tamil Nadu"
