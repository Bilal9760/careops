import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import docx
import pymupdf

from app.core.errors import ValidationError

ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    },
}

MIN_MEANINGFUL_TEXT_CHARS = 30
MAX_RAW_TEXT_CHARS = 50000
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class RawExtractionResult:
    extension: str
    mime_type: str
    extraction_status: str  # extracted | scanned_ocr_required | encrypted_unreadable | empty_document | corrupted_unreadable
    raw_text: str | None
    notes: str


def sanitize_untrusted_text(text: str) -> str:
    cleaned = CONTROL_CHARS_RE.sub("", text).strip()
    return cleaned[:MAX_RAW_TEXT_CHARS]


def validate_upload_signature(
    *,
    file_name: str,
    mime_type: str,
    content: bytes,
    max_bytes: int,
) -> tuple[str, str]:
    """Validate file size, extension, MIME type, and actual binary signature."""
    if not content:
        raise ValidationError("Uploaded document is empty (0 bytes).")

    if len(content) > max_bytes:
        raise ValidationError(
            f"Document exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    ext = Path(file_name).suffix.lower()
    if ext not in ALLOWED_MIME_BY_EXT:
        raise ValidationError("Unsupported file extension. Only .pdf and .docx are accepted.")

    normalized_mime = mime_type.split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_MIME_BY_EXT[ext]:
        raise ValidationError(
            f"MIME type '{normalized_mime}' does not match expected type for {ext}."
        )

    if ext == ".pdf":
        if not content.lstrip().startswith(b"%PDF-"):
            raise ValidationError("Invalid PDF file signature (magic bytes mismatch).")
        return ext, "application/pdf"

    # DOCX must be a valid ZIP archive containing word/document.xml
    if not content.startswith(b"PK"):
        raise ValidationError("Invalid DOCX file signature (expected ZIP container).")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                raise ValidationError("Invalid DOCX structure: missing word/document.xml.")
    except ValidationError:
        raise
    except zipfile.BadZipFile as exc:
        raise ValidationError("Corrupted DOCX container (bad ZIP archive).") from exc

    return (
        ext,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def extract_document_text(*, ext: str, mime_type: str, content: bytes) -> RawExtractionResult:
    """Safely extract text from PDF (PyMuPDF) or DOCX (python-docx)."""
    if ext == ".pdf":
        return _extract_pdf(mime_type=mime_type, content=content)
    if ext == ".docx":
        return _extract_docx(mime_type=mime_type, content=content)
    raise ValidationError("Unsupported document extension.")


def _extract_pdf(*, mime_type: str, content: bytes) -> RawExtractionResult:
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception:
        return RawExtractionResult(
            extension=".pdf",
            mime_type=mime_type,
            extraction_status="corrupted_unreadable",
            raw_text=None,
            notes="PDF could not be parsed; flagged for manual review.",
        )

    try:
        if doc.is_encrypted or doc.needs_pass:
            return RawExtractionResult(
                extension=".pdf",
                mime_type=mime_type,
                extraction_status="encrypted_unreadable",
                raw_text=None,
                notes="PDF is encrypted or password-protected; flagged for manual review.",
            )

        if doc.page_count == 0:
            return RawExtractionResult(
                extension=".pdf",
                mime_type=mime_type,
                extraction_status="empty_document",
                raw_text=None,
                notes="PDF contains zero pages.",
            )

        pages_text = [page.get_text("text") or "" for page in doc]
        joined = sanitize_untrusted_text("\n".join(pages_text))
        non_ws_len = len(re.sub(r"\s+", "", joined))

        if non_ws_len == 0:
            return RawExtractionResult(
                extension=".pdf",
                mime_type=mime_type,
                extraction_status="scanned_ocr_required",
                raw_text=None,
                notes="PDF contains no embedded text (likely scanned image); manual review/OCR required.",
            )
        if non_ws_len < MIN_MEANINGFUL_TEXT_CHARS:
            return RawExtractionResult(
                extension=".pdf",
                mime_type=mime_type,
                extraction_status="scanned_ocr_required",
                raw_text=joined,
                notes="PDF text content is too sparse for reliable automated extraction; manual review required.",
            )

        return RawExtractionResult(
            extension=".pdf",
            mime_type=mime_type,
            extraction_status="extracted",
            raw_text=joined,
            notes=f"Extracted {non_ws_len} characters across {doc.page_count} page(s).",
        )
    except Exception:
        return RawExtractionResult(
            extension=".pdf",
            mime_type=mime_type,
            extraction_status="corrupted_unreadable",
            raw_text=None,
            notes="PDF extraction encountered an unreadable page stream; manual review required.",
        )
    finally:
        doc.close()


def _extract_docx(*, mime_type: str, content: bytes) -> RawExtractionResult:
    try:
        document = docx.Document(io.BytesIO(content))
        parts: list[str] = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        joined = sanitize_untrusted_text("\n".join(parts))
        non_ws_len = len(re.sub(r"\s+", "", joined))
        if non_ws_len < MIN_MEANINGFUL_TEXT_CHARS:
            return RawExtractionResult(
                extension=".docx",
                mime_type=mime_type,
                extraction_status="empty_document",
                raw_text=joined or None,
                notes="DOCX document contains insufficient text for extraction; manual review required.",
            )
        return RawExtractionResult(
            extension=".docx",
            mime_type=mime_type,
            extraction_status="extracted",
            raw_text=joined,
            notes=f"Extracted {non_ws_len} characters from DOCX.",
        )
    except Exception:
        return RawExtractionResult(
            extension=".docx",
            mime_type=mime_type,
            extraction_status="corrupted_unreadable",
            raw_text=None,
            notes="DOCX could not be parsed; manual review required.",
        )
