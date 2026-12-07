"""Bounded in-memory PDF validation and extraction; no OCR or disk writes."""
from typing import TypedDict

import pymupdf

from backend.config import load_config
from backend.errors import ReviewError, failure
from backend.pdf_runtime import serialized_pdf
from backend.analysis_runtime import reuse_extraction


class PdfValidationError(ReviewError):
    """Specific PDF outcome, compatible with all existing ReviewError callers."""

    def __init__(self, code: str):
        error = failure(code)
        super().__init__(code, error.english, error.arabic)


class ParsedPage(TypedDict):
    page_number: int
    text: str


@serialized_pdf
@reuse_extraction
def parse_pdf(pdf_bytes: bytes) -> list[ParsedPage]:
    """Validate a complete unencrypted text PDF, preserving original page numbers.

    Reject automatic repairs and unsupported visual content, even alongside
    extractable text, so headers cannot conceal unread scanned assignments.
    Retain blank pages in otherwise readable documents. Enforce configured byte,
    page and extraction budgets without truncating or partially accepting input.
    """
    config = load_config()
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes:
        raise PdfValidationError("empty")
    if len(pdf_bytes) > config.max_pdf_bytes:
        raise failure("limit")
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise PdfValidationError("not_pdf")
    # MuPDF may accept a truncated document without reporting automatic repair.
    if not pdf_bytes.rstrip().endswith(b"%%EOF"):
        raise PdfValidationError("corrupt")
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if (document.is_encrypted or document.needs_pass
                    or (document.metadata or {}).get("encryption")):
                raise PdfValidationError("encrypted")
            if document.is_repaired or not document.is_pdf or not document.page_count:
                raise PdfValidationError("corrupt")
            if document.page_count > config.max_pages:
                raise failure("limit")
            pages = []
            size = 0
            for number, page in enumerate(document, 1):
                try:
                    content = page.get_text("text", sort=True)
                    unsupported = (
                        page.get_images(full=True) or page.get_image_info() or page.get_drawings()
                        or "\ufffd" in content
                        or any(ord(c) < 32 and c not in "\n\r\t" for c in content)
                    )
                except Exception:
                    raise PdfValidationError("unreadable") from None
                if unsupported:
                    raise failure("scanned")
                size += len(content.encode("utf-8"))
                if size > config.max_input_bytes:
                    raise failure("limit")
                pages.append(ParsedPage(page_number=number, text=content))
            if not any(
                any(char.isprintable() and not char.isspace() for char in page["text"])
                for page in pages
            ):
                raise PdfValidationError("unreadable")
            return pages
    except ReviewError:
        raise
    except Exception:
        raise PdfValidationError("corrupt") from None
