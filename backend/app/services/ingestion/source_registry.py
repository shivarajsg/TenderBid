"""
India-Wide Procurement Portal Registry & Geographic/Sector Normalization Utilities.

Maintains the authoritative catalog of official Government of India, State/UT,
Railway, PSU, and Commercial Aggregator procurement sources, along with their
technology stack, overlap mapping, and state normalization helpers.
"""

from typing import Dict, List, Optional


INDIA_STATES_AND_UTS: List[str] = [
    "Andhra Pradesh",
    "Arunachal Pradesh",
    "Assam",
    "Bihar",
    "Chhattisgarh",
    "Delhi",
    "Goa",
    "Gujarat",
    "Haryana",
    "Himachal Pradesh",
    "Jammu and Kashmir",
    "Jharkhand",
    "Karnataka",
    "Kerala",
    "Ladakh",
    "Madhya Pradesh",
    "Maharashtra",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Nagaland",
    "Odisha",
    "Punjab",
    "Rajasthan",
    "Sikkim",
    "Tamil Nadu",
    "Telangana",
    "Tripura",
    "Uttar Pradesh",
    "Uttarakhand",
    "West Bengal",
    "Andaman and Nicobar Islands",
    "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu",
    "Lakshadweep",
    "Puducherry",
]

# State/UT portals hosted on NIC GePNIC or dedicated state eProcurement platforms
GEPNIC_STATE_PORTALS: List[Dict[str, str]] = [
    {"code": "GEPNIC_CENTRAL", "state": "All India (Central)", "url": "https://etenders.gov.in/eprocure/app", "tech": "NIC GePNIC", "overlaps_cppp": "yes"},
    {"code": "GEPNIC_AP", "state": "Andhra Pradesh", "url": "https://tender.apeprocurement.gov.in", "tech": "State eProc", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_AR", "state": "Arunachal Pradesh", "url": "https://arunachaltenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_AS", "state": "Assam", "url": "https://assamtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_BR", "state": "Bihar", "url": "https://eproc2.bihar.gov.in", "tech": "Bihar eProc", "overlaps_cppp": "no"},
    {"code": "GEPNIC_CG", "state": "Chhattisgarh", "url": "https://eproc.cgstate.gov.in", "tech": "CG eProc", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_DL", "state": "Delhi", "url": "https://govtprocurement.delhi.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_GA", "state": "Goa", "url": "https://eprocure.goa.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_GJ", "state": "Gujarat", "url": "https://tender.nprocure.com", "tech": "nProcure", "overlaps_cppp": "no"},
    {"code": "GEPNIC_HR", "state": "Haryana", "url": "https://etenders.hry.nic.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_HP", "state": "Himachal Pradesh", "url": "https://hptenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_JK", "state": "Jammu and Kashmir", "url": "https://jktenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_JH", "state": "Jharkhand", "url": "https://jharkhandtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_KL", "state": "Kerala", "url": "https://etenders.kerala.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_LA", "state": "Ladakh", "url": "https://tenders.ladakh.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_MP", "state": "Madhya Pradesh", "url": "https://mptenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_MH", "state": "Maharashtra", "url": "https://mahatenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_MN", "state": "Manipur", "url": "https://manipurtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_ML", "state": "Meghalaya", "url": "https://meghalayatenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_MZ", "state": "Mizoram", "url": "https://mizoramtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_NL", "state": "Nagaland", "url": "https://nagalandtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_OR", "state": "Odisha", "url": "https://tendersodisha.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_PB", "state": "Punjab", "url": "https://eproc.punjab.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_RJ", "state": "Rajasthan", "url": "https://eproc.rajasthan.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_SK", "state": "Sikkim", "url": "https://sikkimtender.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_TN", "state": "Tamil Nadu", "url": "https://tntenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_TG", "state": "Telangana", "url": "https://tender.telangana.gov.in", "tech": "State eProc", "overlaps_cppp": "no"},
    {"code": "GEPNIC_TR", "state": "Tripura", "url": "https://tripuratenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_UP", "state": "Uttar Pradesh", "url": "https://etender.up.nic.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_UK", "state": "Uttarakhand", "url": "https://uktenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_WB", "state": "West Bengal", "url": "https://wbtenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_CH", "state": "Chandigarh", "url": "https://etenders.chd.nic.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
    {"code": "GEPNIC_PY", "state": "Puducherry", "url": "https://pudutenders.gov.in/nicgep/app", "tech": "NIC GePNIC", "overlaps_cppp": "partial"},
]

STATE_ALIAS_MAP: Dict[str, str] = {
    "karnataka": "Karnataka",
    "maharashtra": "Maharashtra",
    "tamil nadu": "Tamil Nadu",
    "tamilnadu": "Tamil Nadu",
    "uttar pradesh": "Uttar Pradesh",
    "madhya pradesh": "Madhya Pradesh",
    "west bengal": "West Bengal",
    "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "himachal pradesh": "Himachal Pradesh",
    "jammu & kashmir": "Jammu and Kashmir",
    "jammu and kashmir": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir",
    "nct of delhi": "Delhi",
    "new delhi": "Delhi",
    "delhi": "Delhi",
    "orissa": "Odisha",
    "odisha": "Odisha",
    "telangana": "Telangana",
    "gujarat": "Gujarat",
    "rajasthan": "Rajasthan",
    "kerala": "Kerala",
    "punjab": "Punjab",
    "haryana": "Haryana",
    "bihar": "Bihar",
    "jharkhand": "Jharkhand",
    "chhattisgarh": "Chhattisgarh",
    "assam": "Assam",
    "uttarakhand": "Uttarakhand",
    "goa": "Goa",
    "tripura": "Tripura",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "sikkim": "Sikkim",
    "ladakh": "Ladakh",
    "chandigarh": "Chandigarh",
    "puducherry": "Puducherry",
    "pondicherry": "Puducherry",
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "mumbai": "Maharashtra",
    "pune": "Maharashtra",
    "chennai": "Tamil Nadu",
    "hyderabad": "Telangana",
    "kolkata": "West Bengal",
    "ahmedabad": "Gujarat",
    "jaipur": "Rajasthan",
    "lucknow": "Uttar Pradesh",
    "noida": "Uttar Pradesh",
    "korba": "Chhattisgarh",
}


def normalize_indian_state(raw_value: Optional[str]) -> Optional[str]:
    """Normalize raw state or location strings into canonical Indian State/UT names where unambiguous."""
    if not raw_value:
        return None
    cleaned = str(raw_value).strip()
    if not cleaned:
        return None
    lowered = cleaned.lower()
    if lowered in STATE_ALIAS_MAP:
        return STATE_ALIAS_MAP[lowered]
    for alias, canonical in STATE_ALIAS_MAP.items():
        if alias in lowered:
            return canonical
    return cleaned


SOURCE_TYPE_MAP: Dict[str, str] = {
    "GEM": "OFFICIAL",
    "CPPP": "OFFICIAL",
    "KPPP": "OFFICIAL",
    "IREPS": "OFFICIAL",
    "GEPNIC": "OFFICIAL",
    "OPEN_GOV": "OFFICIAL",
    "TENDERKART": "AGGREGATOR",
    "TENDER_IMPULSE": "AGGREGATOR",
    "APIFY": "AGGREGATOR",
    "MANUAL": "OFFICIAL",
}


def get_source_type(portal_name: str) -> str:
    return SOURCE_TYPE_MAP.get((portal_name or "").upper(), "OFFICIAL")


CANONICAL_SECTORS: List[str] = [
    "Electrical & Electronics",
    "Civil & Construction",
    "Information Technology",
    "Medical & Healthcare",
    "Renewable Energy",
    "Infrastructure",
    "Machinery & Equipment",
    "Transportation",
    "Consultancy",
    "Other Sectors",
]
