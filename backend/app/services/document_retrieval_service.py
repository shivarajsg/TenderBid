"""
=============================================================================
Tender Document Retrieval & Verification Service
Project: Agentic AI-Powered Tender Intelligence & Compliance Management for MSMEs
=============================================================================

Secure, authenticated document retrieval pipeline:
1. URL Examination & Classification:
   - Differentiates direct PDF documents, interactive official HTML bid pages,
     and restricted/unavailable links.
2. Enterprise Security & SSRF Protection:
   - Domain whitelisting (*.gov.in, *.nic.in, tenderkart.in, apify.com).
   - Blocks private/loopback/link-local IPv4/IPv6 ranges and metadata services.
   - Strict connection/read timeouts and chunked stream capping (50 MB limit).
3. Format & Integrity Verification:
   - Verifies response status and Content-Type.
   - Enforces file signature validation (magic bytes %PDF-).
   - Validates internal PDF document structure and page count with PyMuPDF.
4. Vault Storage & Deduplication:
   - Non-destructive deduplication via SHA-256 and (tender_id, sha256).
   - Avoids silent overwrites of already stored documents.
5. Ingestion into Vector & Relational Storage:
   - Triggers extraction, physical page tracking, recursive chunking,
     and indexing into ChromaDB and PostgreSQL document_chunks.
"""

from dataclasses import dataclass
import hashlib
import io
import ipaddress
import logging
import re
import socket
from typing import Any, Dict, List, Optional, Set, Tuple
import urllib.parse
import uuid

import fitz  # PyMuPDF
from fastapi import HTTPException, status
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.document import Document
from app.models.tender import Tender
from app.models.user import User
from app.schemas.tender import FetchTenderDocumentsResponse, TenderDocumentResponse
from app.services.storage_service import LocalStorageService, get_storage_service
from app.services.tender_service import TenderService

logger = logging.getLogger(__name__)

# Default allowed domain suffixes for official procurement sources
DEFAULT_ALLOWED_DOMAINS = [
    ".gov.in",
    ".nic.in",
    "gov.in",
    "nic.in",
    "kppp.karnataka.gov.in",
    "ireps.gov.in",
    "eprocure.gov.in",
    "etenders.gov.in",
    "gepnic.gov.in",
    "gem.gov.in",
    "tenderkart.in",
    ".tenderkart.in",
    "tenderimpulse.co.in",
    ".tenderimpulse.co.in",
    "tenderimpulse.com",
    ".tenderimpulse.com",
    "apify.com",
    ".apify.com",
]

OFFICE_EXTENSION_MIME_MAP = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".zip": "application/zip",
    ".csv": "text/csv",
    ".txt": "text/plain",
}


def sanitize_fs_name(name: str, max_length: int = 100) -> str:
    """Sanitize string for Windows & POSIX safe path usage."""
    if not name:
        return "document"
    # Replace illegal filesystem characters: \ / : * ? " < > | \0-\x1f
    cleaned = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '_', str(name))
    cleaned = re.sub(r'[\s_]+', '_', cleaned).strip(' ._')
    return cleaned[:max_length] if cleaned else "document"


@dataclass
class DocumentRetrievalResult:
    """Internal result envelope for a single URL download/classification attempt."""
    url: str
    classification: str  # "PDF_DOCUMENT", "HTML_PORTAL_PAGE", "RESTRICTED_ACCESS", "UNAVAILABLE", "MALFORMED_PDF", "OVERSIZED_DOWNLOAD", "BLOCKED_SSRF", "NON_PDF_RESOURCE"
    status: str          # "DOWNLOADED", "HTML_PAGE", "RESTRICTED", "NOT_FOUND", "ERROR"
    content: Optional[bytes] = None
    sha256_hash: Optional[str] = None
    file_size: int = 0
    total_pages: Optional[int] = None
    suggested_filename: Optional[str] = None
    mime_type: str = "application/pdf"
    message: Optional[str] = None
    error_details: Optional[str] = None


class TenderDocumentRetrievalService:
    """
    Orchestrates secure URL inspection, automatic PDF download, validation,
    deduplication, and document intelligence indexing for public tenders.
    """

    # In-memory lock set to prevent concurrent retrieval runs on the same tender
    _active_fetches: Set[uuid.UUID] = set()

    def __init__(
        self,
        session: AsyncSession,
        storage_service: Optional[LocalStorageService] = None,
        tender_service: Optional[TenderService] = None,
        custom_client: Optional[httpx.AsyncClient] = None,
    ):
        self.session = session
        self.settings = get_settings()
        self.storage = storage_service or get_storage_service()
        self.tender_service = tender_service or TenderService(session, storage_service=self.storage)
        self.custom_client = custom_client

    @classmethod
    def is_fetch_active(cls, tender_id: uuid.UUID) -> bool:
        """Check whether a background retrieval run is currently active for this tender."""
        return tender_id in cls._active_fetches

    def is_safe_url(self, url: str, allow_test_hosts: bool = False) -> Tuple[bool, str]:
        """
        SSRF and URL safety validation:
        - Must be http or https scheme.
        - Hostname must not resolve to private, loopback, multicast, or link-local IPs.
        - Hostname must match allowed government or authorized third-party provider domains.
        """
        if not url or not isinstance(url, str):
            return False, "URL is empty or invalid"

        try:
            parsed = urllib.parse.urlparse(url.strip())
        except Exception as e:
            return False, f"Invalid URL structure: {e}"

        if parsed.scheme.lower() not in ("http", "https"):
            return False, f"Scheme '{parsed.scheme}' is not permitted (must be http or https)"

        hostname = (parsed.hostname or "").lower().strip()
        if not hostname:
            return False, "URL is missing a valid hostname"

        # Explicitly forbidden hostnames
        forbidden_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"}
        if hostname in forbidden_hosts and not allow_test_hosts:
            return False, f"Host '{hostname}' is forbidden by SSRF security policy"

        # Allow testserver / mock domains during automated test execution
        if allow_test_hosts and hostname in ("testserver", "localhost", "127.0.0.1", "test.local"):
            return True, "Allowed test environment host"

        # Check domain suffix against allowed domains
        allowed_domains = getattr(self.settings, "ALLOWED_DOCUMENT_DOMAINS", DEFAULT_ALLOWED_DOMAINS)
        domain_matches = any(
            hostname == dom.lstrip(".") or hostname.endswith(f".{dom.lstrip('.')}")
            for dom in allowed_domains
        )

        if not domain_matches and not allow_test_hosts:
            return False, f"Domain '{hostname}' is not an authorized official tender portal domain"

        # Check if hostname itself is an IP address
        try:
            ip_obj = ipaddress.ip_address(hostname)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast:
                return False, f"Direct access to private or reserved IP '{hostname}' is forbidden"
        except ValueError:
            # Not an IP literal; proceed to DNS resolution check
            pass

        # Validate resolved IP addresses to prevent DNS rebinding attacks
        try:
            addr_info = socket.getaddrinfo(hostname, None)
            for _, _, _, _, sockaddr in addr_info:
                ip_str = sockaddr[0]
                try:
                    ip_obj = ipaddress.ip_address(ip_str)
                    if (
                        ip_obj.is_private
                        or ip_obj.is_loopback
                        or ip_obj.is_link_local
                        or ip_obj.is_multicast
                    ) and not allow_test_hosts:
                        return False, f"Host '{hostname}' resolves to restricted IP '{ip_str}'"
                except ValueError:
                    pass
        except Exception:
            # If DNS resolution fails here in non-test mode, httpx will fail cleanly later
            pass

        return True, "URL passed security checks"

    async def classify_and_download(
        self,
        url: str,
        timeout: float = 25.0,
        max_bytes: int = 50 * 1024 * 1024,
        allow_test_hosts: bool = False,
    ) -> DocumentRetrievalResult:
        """
        Probe and stream a document URL:
        1. SSRF check.
        2. Stream response inspecting status and Content-Type.
        3. Verify file signature (%PDF).
        4. Detect HTML portal pages and prevent treating them as corrupted PDFs.
        5. Enforce size limits and PyMuPDF integrity check.
        """
        is_safe, reason = self.is_safe_url(url, allow_test_hosts=allow_test_hosts)
        if not is_safe:
            return DocumentRetrievalResult(
                url=url,
                classification="BLOCKED_SSRF",
                status="ERROR",
                error_details=reason,
                message="Retrieval blocked by security policy (SSRF prevention).",
            )

        headers = {
            "User-Agent": "TenderBidComplianceBot/1.0 (+https://tenderbid.msme; MSME Procurement Assistant)",
            "Accept": "application/pdf, application/vnd.openxmlformats-officedocument.wordprocessingml.document, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, application/msword, application/vnd.ms-excel, application/zip, text/html, */*",
        }

        client_to_use = self.custom_client

        try:
            if client_to_use:
                return await self._execute_download_stream(
                    client_to_use, url, headers, max_bytes
                )
            else:
                async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                    return await self._execute_download_stream(
                        client, url, headers, max_bytes
                    )
        except httpx.TimeoutException:
            return DocumentRetrievalResult(
                url=url,
                classification="UNAVAILABLE",
                status="NOT_FOUND",
                error_details="Connection to remote tender portal timed out.",
                message="Tender source server did not respond within the allocated timeout.",
            )
        except httpx.RequestError as exc:
            return DocumentRetrievalResult(
                url=url,
                classification="UNAVAILABLE",
                status="NOT_FOUND",
                error_details=f"Network error communicating with portal: {exc}",
                message="Failed to establish a network connection to the document source.",
            )
        except Exception as exc:
            logger.error("Unexpected error retrieving document from %s: %s", url, exc, exc_info=True)
            return DocumentRetrievalResult(
                url=url,
                classification="UNAVAILABLE",
                status="ERROR",
                error_details=str(exc),
                message="An unexpected error occurred during document retrieval.",
            )

    @staticmethod
    def _detect_supported_format(
        raw_bytes: bytes, url: str, content_type: str, content_disp: str = ""
    ) -> Tuple[Optional[str], str, Optional[str]]:
        """
        Inspect magic bytes, Content-Disposition filename, URL extension, and Content-Type.
        Returns (classification_or_None, mime_type, filename_hint).
        """
        if raw_bytes.startswith(b"%PDF"):
            return "PDF_DOCUMENT", "application/pdf", None

        # Extract filename hint from Content-Disposition or URL
        cd_match = re.search(r'filename\*?=(?:UTF-8\'\')?["\']?([^"\';\r\n]+)', content_disp or "", re.I)
        hint_name = cd_match.group(1).strip() if cd_match else None
        path_name = urllib.parse.urlparse(url).path.split("/")[-1].split("?")[0]
        candidate_name = hint_name or path_name or ""
        ext = "." + candidate_name.rsplit(".", 1)[-1].lower() if "." in candidate_name else ""

        # OOXML / ZIP (PK\x03\x04)
        if raw_bytes.startswith(b"PK\x03\x04"):
            if ext == ".xlsx" or "spreadsheetml" in content_type:
                return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[".xlsx"], candidate_name
            if ext == ".docx" or "wordprocessingml" in content_type:
                return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[".docx"], candidate_name
            if ext == ".zip" or "zip" in content_type:
                return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[".zip"], candidate_name
            return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP.get(ext, "application/zip"), candidate_name or None

        # Legacy MS Office OLE2 Compound Binary (\xd0\xcf\x11\xe0) or RTF/HTML saved as .doc/.xls
        if raw_bytes.startswith(b"\xd0\xcf\x11\xe0") or raw_bytes.lstrip().startswith(b"{\\rtf"):
            resolved_ext = ext if ext in (".doc", ".xls") else (".xls" if "excel" in content_type else ".doc")
            return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[resolved_ext], candidate_name or f"tender_attachment{resolved_ext}"

        if ext in (".csv", ".txt") and ("text/" in content_type or "csv" in content_type or "octet-stream" in content_type):
            return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[ext], candidate_name

        # Legacy .doc/.xls HTML disguise
        if ext in (".doc", ".xls") and b"<table" in raw_bytes[:2048].lower():
            return "OFFICE_DOCUMENT", OFFICE_EXTENSION_MIME_MAP[ext], candidate_name

        return None, content_type, candidate_name or None

    async def _execute_download_stream(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: Dict[str, str],
        max_bytes: int,
    ) -> DocumentRetrievalResult:
        """Helper to stream response bytes and evaluate PDF, Office, ZIP, vs HTML signature."""
        async with client.stream("GET", url, headers=headers) as response:
            status_code = response.status_code

            if status_code in (401, 403):
                return DocumentRetrievalResult(
                    url=url,
                    classification="RESTRICTED_ACCESS",
                    status="RESTRICTED",
                    error_details=f"Access denied by remote portal (HTTP {status_code}). WAF or login required.",
                    message="Official portal restricts direct public downloads. Please use the official tender page link.",
                )
            if status_code == 404:
                return DocumentRetrievalResult(
                    url=url,
                    classification="UNAVAILABLE",
                    status="NOT_FOUND",
                    error_details="Remote document not found (HTTP 404).",
                    message="Document notice could not be found at the published URL.",
                )
            if status_code == 429:
                return DocumentRetrievalResult(
                    url=url,
                    classification="RESTRICTED_ACCESS",
                    status="RESTRICTED",
                    error_details="Remote portal rate limit exceeded (HTTP 429).",
                    message="Official portal rate limit encountered. Please retry later.",
                )
            if status_code >= 400:
                return DocumentRetrievalResult(
                    url=url,
                    classification="UNAVAILABLE",
                    status="ERROR",
                    error_details=f"Remote server returned error HTTP {status_code}.",
                    message=f"Official server returned HTTP status {status_code}.",
                )

            content_type = response.headers.get("content-type", "").lower()
            content_disp = response.headers.get("content-disposition", "")

            buffer = io.BytesIO()
            total_size = 0
            initial_checked = False

            async for chunk in response.aiter_bytes():
                total_size += len(chunk)
                if total_size > max_bytes:
                    return DocumentRetrievalResult(
                        url=url,
                        classification="OVERSIZED_DOWNLOAD",
                        status="ERROR",
                        error_details=f"Document exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                        message="Tender document is too large to download automatically.",
                    )
                buffer.write(chunk)
                if not initial_checked and buffer.tell() >= 2048:
                    initial_checked = True
                    preview = buffer.getvalue()
                    fmt_cls, _, _ = self._detect_supported_format(preview, url, content_type, content_disp)
                    if not fmt_cls:
                        lower_preview = preview[:1024].lower()
                        if (
                            b"<html" in lower_preview
                            or b"<!doctype html" in lower_preview
                            or "text/html" in content_type
                        ):
                            return DocumentRetrievalResult(
                                url=url,
                                classification="HTML_PORTAL_PAGE",
                                status="HTML_PAGE",
                                message="URL points to an interactive official web portal page rather than a direct PDF file.",
                                error_details="Source is an HTML bid notice page. Direct PDF download is not available at this link.",
                            )
                        return DocumentRetrievalResult(
                            url=url,
                            classification="NON_PDF_RESOURCE",
                            status="ERROR",
                            error_details=f"Remote file signature is not supported document format (Content-Type: {content_type}).",
                            message="Remote resource is not a supported tender document.",
                        )

            if total_size == 0:
                return DocumentRetrievalResult(
                    url=url,
                    classification="UNAVAILABLE",
                    status="NOT_FOUND",
                    error_details="Remote server returned empty 0-byte response.",
                    message="No data returned from tender document source.",
                )

            file_bytes = buffer.getvalue()
            fmt_cls, detected_mime, filename_hint = self._detect_supported_format(
                file_bytes, url, content_type, content_disp
            )

            if not fmt_cls:
                lower_preview = file_bytes[:1024].lower()
                if (
                    b"<html" in lower_preview
                    or b"<!doctype html" in lower_preview
                    or "text/html" in content_type
                ):
                    return DocumentRetrievalResult(
                        url=url,
                        classification="HTML_PORTAL_PAGE",
                        status="HTML_PAGE",
                        message="URL points to an interactive official web portal page rather than a direct PDF file.",
                        error_details="Source is an HTML bid notice page. Direct PDF download is not available at this link.",
                    )
                return DocumentRetrievalResult(
                    url=url,
                    classification="NON_PDF_RESOURCE",
                    status="ERROR",
                    error_details=f"Remote file signature is not PDF (Content-Type: {content_type}).",
                    message="Remote resource is not a valid PDF document.",
                )

            sha256 = hashlib.sha256(file_bytes).hexdigest()

            if fmt_cls == "PDF_DOCUMENT":
                try:
                    doc = fitz.open(stream=file_bytes, filetype="pdf")
                    total_pages = doc.page_count
                    doc.close()
                    if total_pages <= 0:
                        return DocumentRetrievalResult(
                            url=url,
                            classification="MALFORMED_PDF",
                            status="ERROR",
                            error_details="PDF file opened but contains 0 pages.",
                            message="Corrupted or empty PDF file received from portal.",
                        )
                except Exception as exc:
                    return DocumentRetrievalResult(
                        url=url,
                        classification="MALFORMED_PDF",
                        status="ERROR",
                        error_details=f"PDF integrity validation failed: {exc}",
                        message="File contains %PDF header but cannot be parsed by the PDF engine.",
                    )

                parsed_path = urllib.parse.urlparse(url).path
                suggested_name = filename_hint or parsed_path.split("/")[-1].split("?")[0]
                if not suggested_name or not suggested_name.lower().endswith(".pdf"):
                    suggested_name = f"tender_document_{sha256[:8]}.pdf"

                return DocumentRetrievalResult(
                    url=url,
                    classification="PDF_DOCUMENT",
                    status="DOWNLOADED",
                    content=file_bytes,
                    sha256_hash=sha256,
                    file_size=len(file_bytes),
                    total_pages=total_pages,
                    suggested_filename=suggested_name,
                    mime_type="application/pdf",
                    message="PDF successfully retrieved and verified.",
                )

            # Office / ZIP Document
            suggested_name = filename_hint or f"tender_attachment_{sha256[:8]}"
            return DocumentRetrievalResult(
                url=url,
                classification="OFFICE_DOCUMENT",
                status="DOWNLOADED",
                content=file_bytes,
                sha256_hash=sha256,
                file_size=len(file_bytes),
                total_pages=1,
                suggested_filename=suggested_name,
                mime_type=detected_mime or "application/octet-stream",
                message=f"Tender attachment '{suggested_name}' retrieved and verified.",
            )

    async def fetch_tender_documents(
        self,
        tender_id: uuid.UUID,
        user: Optional[User] = None,
        allow_test_hosts: bool = False,
    ) -> FetchTenderDocumentsResponse:
        """
        Orchestrate document retrieval for a selected tender:
        - Prevents duplicate concurrent fetches.
        - Identifies candidate URLs from tender metadata and official links.
        - Downloads and validates accessible PDFs.
        - Deduplicates against existing tender documents.
        - Triggers physical page extraction, OCR, and ChromaDB indexing.
        - Returns a structured outcome envelope for the React frontend.
        """
        if tender_id in self._active_fetches:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A document retrieval operation is already in progress for this tender.",
            )

        self._active_fetches.add(tender_id)

        try:
            # Load tender with existing documents
            stmt = select(Tender).where(Tender.id == tender_id).options(selectinload(Tender.documents))
            result = await self.session.execute(stmt)
            tender = result.scalar_one_or_none()

            if not tender:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Tender with ID '{tender_id}' not found.",
                )

            candidate_urls = self._extract_candidate_urls(tender)
            url_hints = self._extract_url_hints(tender)

            if not candidate_urls:
                return FetchTenderDocumentsResponse(
                    tender_id=tender.id,
                    status="NO_DOCUMENTS_FOUND",
                    url_classification="NONE",
                    source_url=tender.official_portal_url,
                    documents_retrieved=0,
                    documents_indexed=len(tender.documents),
                    documents=[TenderDocumentResponse.model_validate(d) for d in tender.documents],
                    official_portal_url=tender.official_portal_url,
                    message="No document attachments or direct download URLs are published for this tender notice.",
                )

            downloaded_docs: List[Document] = []
            primary_classification = "NONE"
            primary_url = candidate_urls[0] if candidate_urls else None
            any_pdf_success = False
            overall_message = ""

            for url in candidate_urls:
                retrieval = await self.classify_and_download(
                    url=url,
                    allow_test_hosts=allow_test_hosts,
                )
                primary_classification = retrieval.classification

                if retrieval.classification in ("PDF_DOCUMENT", "OFFICE_DOCUMENT") and retrieval.content:
                    # Check deduplication by SHA-256
                    existing_doc = next(
                        (d for d in tender.documents if d.sha256_hash == retrieval.sha256_hash),
                        None,
                    )

                    if existing_doc:
                        logger.info(
                            "Document with hash %s already exists for tender %s. Skipping duplicate creation.",
                            retrieval.sha256_hash,
                            tender.id,
                        )
                        downloaded_docs.append(existing_doc)
                        any_pdf_success = True
                        overall_message = f"Document '{existing_doc.original_filename}' is already verified and indexed."
                        continue

                    raw_tender_ref = tender.tender_reference or tender.source_tender_id or str(tender.id)
                    tender_dir_name = sanitize_fs_name(raw_tender_ref, max_length=60)
                    raw_title = tender.title or "Tender_Document"
                    sanitized_title = sanitize_fs_name(raw_title, max_length=90)
                    is_pdf = retrieval.classification == "PDF_DOCUMENT"
                    hint_info = url_hints.get(url, {})
                    hint_fn = hint_info.get("filename") or retrieval.suggested_filename or ""
                    ext = ""
                    if "." in hint_fn:
                        ext = "." + hint_fn.rsplit(".", 1)[-1].lower()
                    if not ext:
                        ext = ".pdf" if is_pdf else ".bin"
                    main_filename = f"{sanitized_title}{ext}"

                    is_generic_name = (
                        not hint_fn
                        or hint_fn.startswith("tender_document_")
                        or hint_fn.lower().startswith(("showbid", "showra", "download", "index"))
                        or tender.source_portal == "GEM"
                    )
                    display_filename = main_filename if is_generic_name else hint_fn
                    storage_filename = sanitize_fs_name(display_filename.rsplit(".", 1)[0], max_length=90) + ext

                    doc_id = uuid.uuid4()
                    saved_path, abs_path, file_size, sha256_hash = await self.storage.save_tender_download_file(
                        file_bytes=retrieval.content,
                        tender_dir_name=tender_dir_name,
                        filename=storage_filename,
                        verify_pdf_header=is_pdf,
                    )

                    doc_cat = "TENDER_SPECIFICATION" if "corrigend" not in (hint_info.get("document_type", "")).lower() and not is_pdf else (
                        "TENDER_CORRIGENDUM" if "corrigend" in (hint_info.get("document_type", "")).lower() else "TENDER_NOTICE"
                    )

                    new_doc = Document(
                        id=doc_id,
                        tender_id=tender.id,
                        company_id=None,
                        entity_type="TENDER",
                        uploaded_by=user.id if user else None,
                        document_category=doc_cat,
                        original_filename=display_filename,
                        storage_path=saved_path,
                        mime_type=retrieval.mime_type or ("application/pdf" if is_pdf else "application/octet-stream"),
                        file_size_bytes=file_size,
                        sha256_hash=sha256_hash,
                        processing_status="PENDING",
                        verification_status="UNVERIFIED",
                    )
                    self.session.add(new_doc)
                    await self.session.commit()
                    await self.session.refresh(new_doc)

                    # Trigger extraction, chunking, and ChromaDB vector indexing (now supports PDF, DOCX, XLSX, DOC, XLS, ZIP!)
                    await self.tender_service.process_tender_documents(
                        tender_id=tender.id,
                        document_id=new_doc.id,
                    )
                    await self.session.refresh(new_doc)
                    downloaded_docs.append(new_doc)
                    any_pdf_success = True
                    overall_message = f"Successfully downloaded, verified, and indexed '{new_doc.original_filename}'."

                    # Discover and download embedded attachments if PDF
                    discovered_attachments = (
                        self._discover_pdf_attachments(retrieval.content, allow_test_hosts=allow_test_hosts)
                        if is_pdf else []
                    )
                    for att_idx, (att_url, att_category) in enumerate(discovered_attachments[:5]):
                        try:
                            att_res = await self.classify_and_download(
                                att_url, allow_test_hosts=allow_test_hosts
                            )
                            if att_res.content and len(att_res.content) > 0:
                                existing_att = next(
                                    (d for d in tender.documents if d.sha256_hash == att_res.sha256_hash),
                                    None,
                                )
                                if existing_att:
                                    continue

                                att_id = uuid.uuid4()
                                is_pdf = att_res.classification == "PDF_DOCUMENT" or att_res.content.startswith(b"%PDF")
                                att_ext = "pdf" if is_pdf else (att_url.split("?")[0].split(".")[-1] or "bin")[:5]
                                att_fn = f"{sanitized_title} - {att_category}_{att_idx + 1}.{att_ext}"

                                att_saved_path, _, att_size, att_sha = await self.storage.save_tender_download_file(
                                    file_bytes=att_res.content,
                                    tender_dir_name=tender_dir_name,
                                    filename=att_fn,
                                    verify_pdf_header=is_pdf,
                                )

                                att_doc = Document(
                                    id=att_id,
                                    tender_id=tender.id,
                                    company_id=None,
                                    entity_type="TENDER",
                                    uploaded_by=user.id if user else None,
                                    document_category="TENDER_SPECIFICATION" if att_category in ("Specification", "ATC") else "TENDER_NOTICE",
                                    original_filename=att_fn,
                                    storage_path=att_saved_path,
                                    mime_type="application/pdf" if is_pdf else (
                                        "text/csv" if att_ext == "csv" else (
                                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if att_ext == "xlsx" else "application/octet-stream"
                                        )
                                    ),
                                    file_size_bytes=att_size,
                                    sha256_hash=att_sha,
                                    processing_status="PENDING",
                                    verification_status="UNVERIFIED",
                                )
                                self.session.add(att_doc)
                                await self.session.commit()
                                await self.session.refresh(att_doc)

                                if is_pdf:
                                    await self.tender_service.process_tender_documents(
                                        tender_id=tender.id,
                                        document_id=att_doc.id,
                                    )
                                    await self.session.refresh(att_doc)
                                downloaded_docs.append(att_doc)
                        except Exception as att_err:
                            logger.warning("Failed to fetch discovered attachment %s: %s", att_url, att_err)

                elif retrieval.classification == "HTML_PORTAL_PAGE":
                    if not any_pdf_success:
                        # Store notice in tender ingestion metadata only when no direct documents succeeded
                        metadata = dict(tender.ingestion_metadata or {})
                        metadata["document_source_status"] = "HTML_PORTAL_PAGE"
                        metadata["document_source_notice"] = (
                            "Tender notice is published as an interactive official web portal page. "
                            "Direct PDF download is not available on this endpoint. "
                            "Use the official portal link to view bid documents."
                        )
                        metadata["document_source_url"] = url
                        tender.ingestion_metadata = metadata
                        await self.session.commit()
                        overall_message = "The tender source is an official web portal page. Direct PDF is not published at this link."

                elif retrieval.classification == "RESTRICTED_ACCESS":
                    if not any_pdf_success:
                        metadata = dict(tender.ingestion_metadata or {})
                        metadata["document_source_status"] = "RESTRICTED"
                        metadata["document_source_notice"] = retrieval.error_details
                        tender.ingestion_metadata = metadata
                        await self.session.commit()
                        overall_message = "Access to tender documents is restricted by portal access controls or authentication."

                elif retrieval.classification in ("UNAVAILABLE", "MALFORMED_PDF", "OVERSIZED_DOWNLOAD"):
                    if not any_pdf_success:
                        overall_message = retrieval.message or retrieval.error_details or "Document could not be retrieved."

            if any_pdf_success:
                primary_classification = "PDF_DOCUMENT"

            # Re-fetch updated documents list
            docs_stmt = select(Document).where(Document.tender_id == tender.id).order_by(Document.created_at)
            docs_res = await self.session.execute(docs_stmt)
            all_tender_docs = list(docs_res.scalars().all())

            outcome_status = "COMPLETED" if any_pdf_success else (
                "HTML_PAGE_ONLY" if primary_classification == "HTML_PORTAL_PAGE" else (
                    "RESTRICTED" if primary_classification == "RESTRICTED_ACCESS" else "FAILED"
                )
            )

            return FetchTenderDocumentsResponse(
                tender_id=tender.id,
                status=outcome_status,
                url_classification=primary_classification,
                source_url=primary_url,
                documents_retrieved=len(downloaded_docs),
                documents_indexed=sum(1 for d in all_tender_docs if d.processing_status == "INDEXED"),
                documents=[TenderDocumentResponse.model_validate(d) for d in all_tender_docs],
                official_portal_url=tender.official_portal_url,
                message=overall_message or "Document retrieval completed.",
                error_details=None if any_pdf_success else (
                    "Source returned an interactive HTML page." if primary_classification == "HTML_PORTAL_PAGE" else None
                ),
            )

        finally:
            self._active_fetches.discard(tender_id)

    def _discover_pdf_attachments(
        self, pdf_bytes: bytes, allow_test_hosts: bool = False
    ) -> List[Tuple[str, str]]:
        """
        Scan PDF pages for embedded links pointing to technical specifications,
        BOQs, Buyer ATC, or other attachments on allowed official domains.
        Returns: List of (url, suggested_category_label)
        """
        discovered: List[Tuple[str, str]] = []
        seen_urls: Set[str] = set()
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page in doc:
                for link in page.get_links():
                    uri = (link.get("uri") or "").strip()
                    if not uri or not uri.startswith("http") or uri in seen_urls:
                        continue
                    seen_urls.add(uri)

                    is_safe, _ = self.is_safe_url(uri, allow_test_hosts=allow_test_hosts)
                    if not is_safe:
                        continue

                    uri_lower = uri.lower()
                    if "tech_spec" in uri_lower or "specification" in uri_lower:
                        discovered.append((uri, "Specification"))
                    elif "boq" in uri_lower or uri_lower.endswith((".xlsx", ".csv", ".xls")):
                        discovered.append((uri, "BOQ"))
                    elif "atc" in uri_lower or "buyer" in uri_lower or "sla" in uri_lower:
                        discovered.append((uri, "ATC"))
                    elif uri_lower.endswith(".pdf"):
                        discovered.append((uri, "Specification"))
            doc.close()
        except Exception as e:
            logger.warning("Error scanning PDF for embedded links: %s", e)
        return discovered

    def _extract_url_hints(self, tender: Tender) -> Dict[str, Dict[str, str]]:
        """Collect suggested filename and document_type hints keyed by download URL."""
        hints: Dict[str, Dict[str, str]] = {}
        if tender.ingestion_metadata and isinstance(tender.ingestion_metadata, dict):
            doc_links = tender.ingestion_metadata.get("document_links") or []
            if isinstance(doc_links, list):
                for item in doc_links:
                    if isinstance(item, dict) and item.get("url"):
                        hints[str(item["url"]).strip()] = {
                            "filename": str(item.get("filename") or ""),
                            "document_type": str(item.get("document_type") or "Tender Document"),
                        }
        return hints

    def _extract_candidate_urls(self, tender: Tender) -> List[str]:
        """Collect potential document URLs from tender fields, document_links, and ingestion payload."""
        urls: List[str] = []
        raw_payload = {}
        if tender.ingestion_metadata and isinstance(tender.ingestion_metadata, dict):
            raw_payload = tender.ingestion_metadata.get("raw_payload", {}) or {}
            # 0. Structured direct document_links collected by portal connectors (e.g. KPPP, Tender Impulse)
            doc_links = tender.ingestion_metadata.get("document_links") or []
            if isinstance(doc_links, list):
                for item in doc_links:
                    if isinstance(item, dict) and item.get("url") and str(item["url"]).startswith("http"):
                        urls.append(str(item["url"]).strip())

        # 1. Dedicated document URLs in raw payload
        for key in ("pdfUrl", "documentUrl", "bidDocumentUrl"):
            val = raw_payload.get(key)
            if val and isinstance(val, str) and val.startswith("http"):
                urls.append(val.strip())

        # 2. GeM specific direct document endpoints
        if tender.source_portal == "GEM":
            gem_bid_id = None
            if tender.ingestion_metadata and isinstance(tender.ingestion_metadata, dict):
                gem_bid_id = tender.ingestion_metadata.get("gem_bid_id")
            if not gem_bid_id:
                gem_bid_id = tender.source_tender_id
            if gem_bid_id and str(gem_bid_id).strip():
                clean_gid = str(gem_bid_id).strip()
                urls.append(f"https://bidplus.gem.gov.in/showbidDocument/{clean_gid}")
                urls.append(f"https://bidplus.gem.gov.in/showradocumentPdf/{clean_gid}")
                urls.append(f"https://bidplus.gem.gov.in/showdirectradocumentPdf/{clean_gid}")

        # 3. List of document URLs
        for key in ("documentUrls", "document_urls", "attachments", "files"):
            val = raw_payload.get(key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, str) and item.startswith("http"):
                        urls.append(item.strip())
                    elif isinstance(item, dict) and item.get("url") and str(item["url"]).startswith("http"):
                        urls.append(str(item["url"]).strip())

        # 4. tenderUrl in raw payload
        tender_url = raw_payload.get("tenderUrl")
        if tender_url and isinstance(tender_url, str) and tender_url.startswith("http"):
            urls.append(tender_url.strip())

        # 5. Official portal URL on tender model
        if tender.official_portal_url and tender.official_portal_url.startswith("http"):
            urls.append(tender.official_portal_url.strip())

        # Deduplicate while preserving order
        seen = set()
        unique_urls = []
        for u in urls:
            if u not in seen:
                seen.add(u)
                unique_urls.append(u)

        return unique_urls
