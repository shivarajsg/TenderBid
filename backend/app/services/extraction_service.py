import io
import logging
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import pymupdf  # PyMuPDF v2.0+

from app.services.ocr_service import OCRService, get_ocr_service

logger = logging.getLogger(__name__)

# Minimum character count to qualify as a valid text-dense PDF page
LOW_DENSITY_CHAR_THRESHOLD = 100
MAX_ZIP_ENTRIES = 20
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB decompression bomb guard


@dataclass
class PageExtractionResult:
    """Structured extraction outcome for a single physical PDF page or document section."""
    page_number: int  # 1-based index
    text: str
    char_count: int
    ocr_applied: bool
    extraction_method: str  # "pymupdf_direct", "tesseract_ocr", "pymupdf_degraded", "ooxml_docx", "ooxml_xlsx", "legacy_office_text", "archive_extract"
    density_score: float  # Non-whitespace chars / total chars


@dataclass
class DocumentExtractionResult:
    """Full extraction outcome for a document."""
    total_pages: int
    total_characters: int
    pages: List[PageExtractionResult] = field(default_factory=list)
    ocr_pages_count: int = 0
    degraded_pages_count: int = 0

    def to_metadata_dict(self) -> dict:
        """Serialize extraction metadata for storage in the relational database."""
        return {
            "total_pages": self.total_pages,
            "total_characters": self.total_characters,
            "ocr_pages_count": self.ocr_pages_count,
            "degraded_pages_count": self.degraded_pages_count,
            "pages": [
                {
                    "page_number": p.page_number,
                    "char_count": p.char_count,
                    "ocr_applied": p.ocr_applied,
                    "extraction_method": p.extraction_method,
                    "density_score": round(p.density_score, 4),
                }
                for p in self.pages
            ],
        }


def _density(text: str) -> float:
    if not text:
        return 0.0
    non_ws = len("".join(text.split()))
    return non_ws / len(text)


def _strip_html_or_rtf(raw_bytes: bytes) -> str:
    txt = raw_bytes.decode("utf-8", errors="ignore")
    if "<html" in txt[:1024].lower() or "<table" in txt[:1024].lower():
        txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", txt, flags=re.S | re.I)
        txt = re.sub(r"<[^>]+>", " ", txt)
        return re.sub(r"\s+", " ", txt).strip()
    if txt.lstrip().startswith("{\\rtf"):
        # Basic safe RTF control stripping
        cleaned = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", txt)
        cleaned = re.sub(r"[{}]", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()
    return ""


def _extract_legacy_binary_runs(raw_bytes: bytes) -> str:
    """Safely extract readable Unicode (UTF-16LE) and ASCII text runs from legacy .doc/.xls files."""
    # Check HTML or RTF disguised as .doc/.xls first
    markup_text = _strip_html_or_rtf(raw_bytes)
    if len(markup_text) > 80:
        return markup_text

    segments: List[str] = []
    # Extract UTF-16LE readable runs (common in MS Word binary)
    utf16_matches = re.findall(rb"(?:[ -~\r\n\t]\x00){6,}", raw_bytes)
    for m in utf16_matches:
        try:
            decoded = m.decode("utf-16le", errors="ignore").strip()
            if decoded and len(decoded) >= 6:
                segments.append(decoded)
        except Exception:
            pass

    # Extract ASCII printable runs
    ascii_matches = re.findall(rb"[A-Za-z0-9 ,.;:()/%INR\-]{8,}", raw_bytes)
    for m in ascii_matches:
        decoded = m.decode("ascii", errors="ignore").strip()
        if decoded and sum(c.isalpha() for c in decoded) >= 3:
            segments.append(decoded)

    # Deduplicate while preserving order
    seen = set()
    ordered = []
    for seg in segments:
        norm = re.sub(r"\s+", " ", seg).strip()
        if norm and norm not in seen:
            seen.add(norm)
            ordered.append(norm)
    return "\n".join(ordered)


class DocumentExtractionService:
    """Extracts text from PDF (with OCR fallback), DOCX, XLSX, DOC, XLS, CSV, TXT, and safe ZIP archives."""

    def __init__(self, ocr_service: Optional[OCRService] = None):
        self.ocr_service = ocr_service or get_ocr_service()

    def _extract_pdf_bytes(self, pdf_bytes: bytes) -> DocumentExtractionResult:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        return self._extract_pymupdf_doc(doc)

    def _extract_pymupdf_doc(self, doc: pymupdf.Document) -> DocumentExtractionResult:
        total_pages = len(doc)
        pages_result: List[PageExtractionResult] = []
        total_characters = 0
        ocr_count = 0
        degraded_count = 0

        try:
            for page_idx in range(total_pages):
                page_number = page_idx + 1
                page = doc[page_idx]
                extracted_text = page.get_text("text").strip()
                char_count = len(extracted_text)

                if char_count < LOW_DENSITY_CHAR_THRESHOLD:
                    if self.ocr_service.is_available():
                        try:
                            pix = page.get_pixmap(dpi=200)
                            ocr_text = self.ocr_service.extract_text_from_pixmap_bytes(pix.tobytes("png"))
                            if len(ocr_text) > char_count:
                                extracted_text = ocr_text
                                char_count = len(extracted_text)
                                ocr_applied = True
                                method = "tesseract_ocr"
                                ocr_count += 1
                            else:
                                ocr_applied = False
                                method = "pymupdf_direct"
                        except Exception as e:
                            logger.warning(f"OCR failed for page {page_number}: {e}")
                            ocr_applied = False
                            method = "pymupdf_degraded"
                            degraded_count += 1
                    else:
                        ocr_applied = False
                        method = "pymupdf_degraded"
                        degraded_count += 1
                else:
                    ocr_applied = False
                    method = "pymupdf_direct"

                pages_result.append(
                    PageExtractionResult(
                        page_number=page_number,
                        text=extracted_text,
                        char_count=char_count,
                        ocr_applied=ocr_applied,
                        extraction_method=method,
                        density_score=_density(extracted_text),
                    )
                )
                total_characters += char_count

            return DocumentExtractionResult(
                total_pages=total_pages,
                total_characters=total_characters,
                pages=pages_result,
                ocr_pages_count=ocr_count,
                degraded_pages_count=degraded_count,
            )
        finally:
            doc.close()

    def _extract_docx_bytes(self, raw_bytes: bytes) -> DocumentExtractionResult:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            xml_names = [
                n for n in zf.namelist()
                if n == "word/document.xml" or n.startswith("word/header") or n.startswith("word/footer")
            ]
            chunks: List[str] = []
            for name in xml_names:
                try:
                    root = ET.fromstring(zf.read(name))
                    # Collect paragraph text cleanly
                    for para in root.iter():
                        if para.tag.endswith("}p"):
                            texts = [el.text for el in para.iter() if el.tag.endswith("}t") and el.text]
                            line = "".join(texts).strip()
                            if line:
                                chunks.append(line)
                except Exception as exc:
                    logger.debug("DOCX XML part parse notice (%s): %s", name, exc)

        full_text = "\n".join(chunks).strip()
        if not full_text:
            return DocumentExtractionResult(
                total_pages=1,
                total_characters=0,
                pages=[PageExtractionResult(1, "", 0, False, "ooxml_docx", 0.0)],
                degraded_pages_count=1,
            )

        # Split cleanly into ~3000 char virtual sections for bounded chunking
        sections = [full_text[i:i + 3000] for i in range(0, len(full_text), 3000)]
        pages = [
            PageExtractionResult(
                page_number=idx + 1,
                text=sec,
                char_count=len(sec),
                ocr_applied=False,
                extraction_method="ooxml_docx",
                density_score=_density(sec),
            )
            for idx, sec in enumerate(sections)
        ]
        return DocumentExtractionResult(
            total_pages=len(pages),
            total_characters=len(full_text),
            pages=pages,
        )

    def _extract_xlsx_bytes(self, raw_bytes: bytes) -> DocumentExtractionResult:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                try:
                    ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                    for si in ss_root:
                        texts = [t.text or "" for t in si.iter() if t.tag.endswith("}t")]
                        shared_strings.append("".join(texts))
                except Exception:
                    pass

            sheet_names = sorted(
                n for n in zf.namelist()
                if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
            )
            pages: List[PageExtractionResult] = []
            total_chars = 0

            for idx, sname in enumerate(sheet_names, start=1):
                rows_text: List[str] = []
                try:
                    s_root = ET.fromstring(zf.read(sname))
                    for row in s_root.iter():
                        if not row.tag.endswith("}row"):
                            continue
                        cell_vals: List[str] = []
                        for c in row:
                            if not c.tag.endswith("}c"):
                                continue
                            ctype = c.attrib.get("t")
                            val = None
                            for child in c:
                                if child.tag.endswith("}v") and child.text is not None:
                                    val = child.text
                                    break
                                if child.tag.endswith("}is"):
                                    val = "".join(t.text or "" for t in child.iter() if t.tag.endswith("}t"))
                                    break
                            if val is None:
                                continue
                            if ctype == "s":
                                try:
                                    val = shared_strings[int(val)]
                                except Exception:
                                    pass
                            if str(val).strip():
                                cell_vals.append(str(val).strip())
                        if cell_vals:
                            rows_text.append(" | ".join(cell_vals))
                except Exception as exc:
                    logger.debug("XLSX sheet parse notice (%s): %s", sname, exc)

                txt = "\n".join(rows_text).strip()
                total_chars += len(txt)
                pages.append(
                    PageExtractionResult(
                        page_number=idx,
                        text=txt,
                        char_count=len(txt),
                        ocr_applied=False,
                        extraction_method="ooxml_xlsx",
                        density_score=_density(txt),
                    )
                )

        if not pages:
            return DocumentExtractionResult(
                total_pages=1,
                total_characters=0,
                pages=[PageExtractionResult(1, "", 0, False, "ooxml_xlsx", 0.0)],
                degraded_pages_count=1,
            )
        return DocumentExtractionResult(
            total_pages=len(pages),
            total_characters=total_chars,
            pages=pages,
        )

    def _extract_zip_bytes(self, raw_bytes: bytes) -> DocumentExtractionResult:
        pages: List[PageExtractionResult] = []
        total_chars = 0
        cumulative_uncompressed = 0

        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()][:MAX_ZIP_ENTRIES]
            for info in infos:
                # Zip-Slip guard
                if ".." in Path(info.filename).parts or info.filename.startswith(("/", "\\")):
                    logger.warning("Skipping unsafe ZIP entry path: %s", info.filename)
                    continue
                cumulative_uncompressed += info.file_size
                if cumulative_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    logger.warning("ZIP uncompressed limit exceeded; truncating archive extraction.")
                    break

                ext = Path(info.filename).suffix.lower()
                entry_bytes = zf.read(info.filename)
                sub_res: Optional[DocumentExtractionResult] = None
                try:
                    if ext == ".pdf" or entry_bytes.startswith(b"%PDF"):
                        sub_res = self._extract_pdf_bytes(entry_bytes)
                    elif ext == ".docx":
                        sub_res = self._extract_docx_bytes(entry_bytes)
                    elif ext == ".xlsx":
                        sub_res = self._extract_xlsx_bytes(entry_bytes)
                    elif ext in (".doc", ".xls"):
                        txt = _extract_legacy_binary_runs(entry_bytes)
                        sub_res = DocumentExtractionResult(
                            1, len(txt), [PageExtractionResult(1, txt, len(txt), False, "legacy_office_text", _density(txt))]
                        )
                    elif ext in (".txt", ".csv"):
                        txt = entry_bytes.decode("utf-8", errors="ignore").strip()
                        sub_res = DocumentExtractionResult(
                            1, len(txt), [PageExtractionResult(1, txt, len(txt), False, "archive_extract", _density(txt))]
                        )
                except Exception as exc:
                    logger.debug("Skipping unreadable ZIP entry %s: %s", info.filename, exc)

                if sub_res:
                    for p in sub_res.pages:
                        next_num = len(pages) + 1
                        pages.append(
                            PageExtractionResult(
                                page_number=next_num,
                                text=f"[{Path(info.filename).name}]\n{p.text}" if p.text else "",
                                char_count=p.char_count,
                                ocr_applied=p.ocr_applied,
                                extraction_method=p.extraction_method,
                                density_score=p.density_score,
                            )
                        )
                        total_chars += p.char_count

        if not pages:
            return DocumentExtractionResult(
                total_pages=1,
                total_characters=0,
                pages=[PageExtractionResult(1, "", 0, False, "archive_extract", 0.0)],
                degraded_pages_count=1,
            )
        return DocumentExtractionResult(total_pages=len(pages), total_characters=total_chars, pages=pages)

    def extract_document(self, file_path: Path) -> DocumentExtractionResult:
        """
        Open supported tender/company documents (PDF, DOCX, XLSX, DOC, XLS, CSV, TXT, ZIP)
        and extract structured page/section text for indexing and rule evaluation.
        """
        if not file_path.is_file():
            raise FileNotFoundError(f"Document not found at: {file_path}")

        suffix = file_path.suffix.lower()
        raw_head = file_path.read_bytes()[:8]

        if suffix == ".pdf" or raw_head.startswith(b"%PDF"):
            doc = pymupdf.open(str(file_path))
            return self._extract_pymupdf_doc(doc)

        raw_bytes = file_path.read_bytes()
        if suffix == ".docx":
            if raw_head.startswith(b"PK\x03\x04"):
                return self._extract_docx_bytes(raw_bytes)
            txt = _extract_legacy_binary_runs(raw_bytes)
            return DocumentExtractionResult(
                1, len(txt), [PageExtractionResult(1, txt, len(txt), False, "legacy_office_text", _density(txt))]
            )

        if suffix == ".xlsx":
            if raw_head.startswith(b"PK\x03\x04"):
                return self._extract_xlsx_bytes(raw_bytes)
            txt = _extract_legacy_binary_runs(raw_bytes)
            return DocumentExtractionResult(
                1, len(txt), [PageExtractionResult(1, txt, len(txt), False, "legacy_office_text", _density(txt))]
            )

        if suffix == ".zip" and raw_head.startswith(b"PK\x03\x04"):
            return self._extract_zip_bytes(raw_bytes)

        if suffix in (".doc", ".xls"):
            # If someone saved OOXML inside .doc/.xls extension, check PK header
            if raw_head.startswith(b"PK\x03\x04"):
                try:
                    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                        names = zf.namelist()
                        if "word/document.xml" in names:
                            return self._extract_docx_bytes(raw_bytes)
                        if any(n.startswith("xl/worksheets/") for n in names):
                            return self._extract_xlsx_bytes(raw_bytes)
                except Exception:
                    pass
            txt = _extract_legacy_binary_runs(raw_bytes)
            degraded = 1 if len(txt) < 20 else 0
            return DocumentExtractionResult(
                total_pages=1,
                total_characters=len(txt),
                pages=[PageExtractionResult(1, txt, len(txt), False, "legacy_office_text", _density(txt))],
                degraded_pages_count=degraded,
            )

        if suffix in (".txt", ".csv"):
            txt = raw_bytes.decode("utf-8", errors="ignore").strip()
            return DocumentExtractionResult(
                total_pages=1,
                total_characters=len(txt),
                pages=[PageExtractionResult(1, txt, len(txt), False, "plain_text", _density(txt))],
            )

        # Fallback to PyMuPDF attempt
        doc = pymupdf.open(str(file_path))
        return self._extract_pymupdf_doc(doc)


_extraction_service = DocumentExtractionService()


def get_extraction_service() -> DocumentExtractionService:
    """Dependency provider for DocumentExtractionService."""
    return _extraction_service
