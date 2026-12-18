import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.models.tender import Tender
from app.models.user import User
from app.schemas.requirements import (
    CommercialRequirement,
    ExperienceRequirement,
    LegalRequirement,
    MandatoryDocumentRequirement,
    NormalizedTenderRequirements,
)
from app.services.compliance.rule_engine import DeterministicRuleEngine
from app.services.workflows.compliance_graph import ComplianceWorkflowOrchestrator


async def get_auth_token(client: AsyncClient, email: str) -> str:
    """Helper creating user and returning JWT token."""
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Test Company Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    return login_res.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_and_get_company_profile(client: AsyncClient):
    """Verify MSME user can create and retrieve company profile."""
    token = await get_auth_token(client, "owner1@company.com")
    headers = {"Authorization": f"Bearer {token}"}

    create_payload = {
        "legal_name": "Apex Engineering Solutions Pvt Ltd",
        "registration_number": "UDYAM-DL-01-0012345",
        "business_type": "SMALL",
        "sector": "Precision Fabrication",
        "incorporation_date": "2018-04-10",
        "annual_turnover": [
            {"fiscal_year": "2023-2024", "turnover_inr": 25000000.0, "currency": "INR"},
            {"fiscal_year": "2024-2025", "turnover_inr": 31000000.0, "currency": "INR"},
        ],
        "certifications": [
            {"name": "ISO 9001:2015", "issuing_authority": "BSI"}
        ],
        "work_experience": [
            {"project_title": "Supply of CNC Flanges", "client_name": "BHEL", "contract_value_inr": 8500000.0}
        ],
    }

    create_res = await client.post("/api/v1/company/profile", json=create_payload, headers=headers)
    assert create_res.status_code == 201
    body = create_res.json()
    assert body["success"] is True
    assert body["data"]["legal_name"] == "Apex Engineering Solutions Pvt Ltd"
    assert body["data"]["years_in_business"] >= 7
    assert body["data"]["profile_completion"]["percentage"] > 0

    # Retrieve profile
    get_res = await client.get("/api/v1/company/profile", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["data"]["registration_number"] == "UDYAM-DL-01-0012345"


@pytest.mark.asyncio
async def test_minimal_partial_create_and_gradual_section_updates(client: AsyncClient):
    """Verify user can save with ONLY legal_name and gradually update independent sections without overwriting."""
    token = await get_auth_token(client, "minimal@company.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Step 1: Create with ONLY legal_name (no optional fields)
    create_res = await client.post(
        "/api/v1/company/profile",
        json={"legal_name": "Minimal MSME Traders"},
        headers=headers,
    )
    assert create_res.status_code == 201
    data = create_res.json()["data"]
    assert data["legal_name"] == "Minimal MSME Traders"
    assert data["years_in_business"] == 0
    assert data["profile_completion"]["percentage"] < 50

    # Step 2: Update Address & Contact section only
    res_addr = await client.put(
        "/api/v1/company/profile",
        json={
            "registered_address": {
                "address_line_1": "Plot 12, Industrial Estate",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560058",
                "country": "India",
            },
            "business_same_as_registered": True,
            "primary_contact": {"name": "Asha Rao", "mobile": "9876543210", "email": "asha@traders.in"},
        },
        headers=headers,
    )
    assert res_addr.status_code == 200
    assert res_addr.json()["data"]["registered_address"]["city"] == "Bengaluru"
    assert res_addr.json()["data"]["business_address"]["city"] == "Bengaluru"

    # Step 3: Add Registrations, Products/Services, Certifications, Projects, Licenses
    res_multi = await client.put(
        "/api/v1/company/profile",
        json={
            "registrations": [
                {"registration_type": "GST Registration", "registration_number": "29AABCT1234F1Z5", "status": "ACTIVE"},
                {"registration_type": "Udyam MSME Registration", "registration_number": "UDYAM-KA-01-0099112"},
            ],
            "products_services": [
                {"name": "LED Streetlights Supply", "offering_type": "TRADING", "category": "Lighting"},
            ],
            "certifications": [
                {"name": "ISO 9001:2015", "certificate_number": "ISO-101"},
                {"name": "BIS Certification", "certificate_number": "BIS-202"},
            ],
            "work_experience": [
                {"project_title": "Municipal Lighting Phase 1", "client_name": "BBMP", "contract_value_inr": 4500000, "project_status": "COMPLETED"},
                {"project_title": "Ongoing Solar Park", "client_name": "KREDL", "contract_value_inr": 9000000, "project_status": "ONGOING"},
            ],
            "licenses": [
                {"license_type": "Trade License", "license_name": "BBMP Trade License", "license_number": "TL-5566"},
            ],
        },
        headers=headers,
    )
    assert res_multi.status_code == 200
    updated = res_multi.json()["data"]
    # Verify earlier Address section was NOT overwritten!
    assert updated["registered_address"]["city"] == "Bengaluru"
    assert len(updated["registrations"]) == 2
    # Registration number entry MUST NOT auto-mark verified
    assert all(r["is_verified"] is False for r in updated["registrations"])
    assert len(updated["certifications"]) == 2
    assert len(updated["work_experience"]) == 2
    assert len(updated["licenses"]) == 1
    assert len(updated["products_services"]) == 1


@pytest.mark.asyncio
async def test_banking_masking_and_financial_validation(client: AsyncClient):
    """Verify bank account numbers are masked on retrieval and negative turnover is rejected."""
    token = await get_auth_token(client, "bank_fin@company.com")
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/v1/company/profile",
        json={"legal_name": "Secure Finance MSME Pvt Ltd"},
        headers=headers,
    )

    # Mismatched bank confirmation should fail 422
    bad_bank = await client.put(
        "/api/v1/company/profile",
        json={
            "bank_details": {
                "bank_name": "SBI",
                "account_number": "123456789012",
                "confirm_account_number": "999999999999",
            }
        },
        headers=headers,
    )
    assert bad_bank.status_code == 422

    # Valid bank details -> account number must be masked in response
    good_bank = await client.put(
        "/api/v1/company/profile",
        json={
            "bank_details": {
                "bank_name": "State Bank of India",
                "account_holder_name": "Secure Finance MSME Pvt Ltd",
                "account_number": "123456789012",
                "confirm_account_number": "123456789012",
                "ifsc_code": "SBIN0001234",
                "account_type": "Current Account",
            }
        },
        headers=headers,
    )
    assert good_bank.status_code == 200
    bank_resp = good_bank.json()["data"]["bank_details"]
    assert bank_resp["has_account_number"] is True
    assert bank_resp["account_number_masked"].endswith("9012")
    assert "12345678" not in bank_resp["account_number_masked"]
    assert "account_number" not in bank_resp

    # Negative turnover must be rejected
    neg_fin = await client.put(
        "/api/v1/company/profile",
        json={"annual_turnover": [{"fiscal_year": "2024-2025", "turnover_inr": -50000}]},
        headers=headers,
    )
    assert neg_fin.status_code == 422


@pytest.mark.asyncio
async def test_update_company_profile(client: AsyncClient):
    """Verify company profile can be updated."""
    token = await get_auth_token(client, "update_owner@company.com")
    headers = {"Authorization": f"Bearer {token}"}

    create_payload = {
        "legal_name": "Beta Labs",
        "registration_number": "UDYAM-KA-02-0054321",
        "business_type": "MICRO",
        "sector": "Information Technology",
        "incorporation_date": "2020-01-01",
    }
    await client.post("/api/v1/company/profile", json=create_payload, headers=headers)

    update_payload = {
        "legal_name": "Beta Labs Advanced Technologies",
        "business_type": "SMALL",
    }
    update_res = await client.put("/api/v1/company/profile", json=update_payload, headers=headers)
    assert update_res.status_code == 200
    assert update_res.json()["data"]["legal_name"] == "Beta Labs Advanced Technologies"
    assert update_res.json()["data"]["business_type"] == "SMALL"


@pytest.mark.asyncio
async def test_cross_company_isolation(client: AsyncClient):
    """Verify Tenant A cannot access or modify Tenant B's company data."""
    token_a = await get_auth_token(client, "tenant_a@msme.com")
    token_b = await get_auth_token(client, "tenant_b@msme.com")

    await client.post(
        "/api/v1/company/profile",
        json={
            "legal_name": "Tenant A Enterprises",
            "registration_number": "UDYAM-TN-01-111111",
            "business_type": "SMALL",
            "sector": "Textiles",
            "incorporation_date": "2015-05-15",
        },
        headers={"Authorization": f"Bearer {token_a}"},
    )

    res_b = await client.get("/api/v1/company/profile", headers={"Authorization": f"Bearer {token_b}"})
    assert res_b.status_code == 404
    assert "not been initialized" in res_b.json()["message"]


@pytest.mark.asyncio
async def test_compliance_integration_excludes_bank_and_distinguishes_self_entered_numbers(db_session: AsyncSession):
    """Verify compliance engine integrates expanded profile fields, excludes banking details, and requires certificate uploads."""
    engine = DeterministicRuleEngine()

    # 1. Legal GST check with ONLY user-entered GSTIN number (no vault file) -> MISSING_EVIDENCE (never auto-PASS)
    legal_req = LegalRequirement(title="GST Registration Certificate", registration_type="GST", is_mandatory=True)
    company_prof = {
        "gstin_number": "29AABCT1234F1Z5",
        "udyam_number": "UDYAM-KA-01-0099112",
        "business_type": "SMALL",
    }
    legal_finding = engine.evaluate_legal(legal_req, company_prof, [])
    assert legal_finding.status == "MISSING_EVIDENCE"
    assert "29AABCT1234F1Z5" in legal_finding.observed_value["applicable_company_info"]

    # 2. Experience skips ONGOING projects
    exp_req = ExperienceRequirement(min_experience_years=1, min_completed_projects=1, is_mandatory=True)
    exp_finding = engine.evaluate_experience(
        exp_req,
        [{"project_title": "Ongoing Work", "contract_value_inr": 1000000, "project_status": "ONGOING"}],
    )
    assert exp_finding.status == "FAIL"

    # 3. Commercial MSME exemption recognizes udyam_number field
    comm_req = CommercialRequirement(title="EMD", condition_type="EMD", amount_inr=Decimal("50000"), msme_exemptible=True)
    comm_finding = engine.evaluate_commercial(comm_req, company_prof, [])
    assert comm_finding.status == "PASS"

    # 4. ComplianceWorkflowOrchestrator excludes bank_details from company_data context
    user = User(id=uuid.uuid4(), email=f"orch_{uuid.uuid4().hex[:6]}@msme.com", hashed_password="pw", full_name="Orch")
    db_session.add(user)
    await db_session.flush()
    comp = Company(
        id=uuid.uuid4(),
        owner_id=user.id,
        legal_name="Bank Isolation Co",
        bank_details={"bank_name": "SBI", "account_number": "998877665544"},
    )
    tender = Tender(
        id=uuid.uuid4(),
        tender_reference=f"TND_{uuid.uuid4().hex[:6]}",
        title="Test Tender",
        issuing_authority="Govt",
        sector="IT",
        submission_deadline=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    db_session.add_all([comp, tender])
    await db_session.commit()

    orch = ComplianceWorkflowOrchestrator(db_session)
    ctx = await orch._node_load_context({"tender_id": tender.id, "company_id": comp.id, "errors": []})
    assert "bank_details" not in ctx["company_data"]
