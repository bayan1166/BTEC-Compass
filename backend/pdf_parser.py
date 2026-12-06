"""In-memory text extraction. Never run OCR, write files or renumber pages."""
from typing import TypedDict

import pymupdf

from backend.config import load_config
from backend.errors import ReviewError, failure
from backend.pdf_runtime import serialized_pdf

class ParsedPage(TypedDict):
    page_number: int
    text: str


@serialized_pdf
def parse_pdf(pdf_bytes: bytes) -> list[ParsedPage]:
    """Retain blank pages; reject any image/vector-only or mixed visual content.

    Images and vector drawings are rejected even alongside extractable text:
    otherwise a caption/header could conceal an unread scanned assignment.
    This intentionally also rejects benign decorative graphics.
    """
    config = load_config()
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes:
        raise failure("pdf")
    if len(pdf_bytes) > config.max_pdf_bytes:
        raise failure("limit")
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise failure("pdf")
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if (document.is_encrypted or document.needs_pass
                    or (document.metadata or {}).get("encryption")):
                raise failure("encrypted")
            if document.is_repaired or not document.is_pdf or not document.page_count:
                raise failure("pdf")
            if document.page_count > config.max_pages:
                raise failure("limit")
            pages = []
            size = 0
            for number, page in enumerate(document, 1):
                content = page.get_text("text", sort=True)
                if (page.get_images(full=True) or page.get_image_info() or page.get_drawings()
                        or "\ufffd" in content
                        or any(ord(c) < 32 and c not in "\n\r\t" for c in content)):
                    raise failure("scanned")
                size += len(content.encode("utf-8"))
                if size > config.max_input_bytes:
                    raise failure("limit")
                pages.append({"page_number": number, "text": content})
            if not any(page["text"].strip() for page in pages):
                raise failure("pdf")
            return pages
    except ReviewError:
        raise
    except Exception:
        raise failure("pdf") from None
