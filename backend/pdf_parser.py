"""PyMuPDF parsing boundary reserved for the Backend teammate."""
from typing import TypedDict


class ParsedPage(TypedDict):
    page_number: int
    text: str


def parse_pdf(pdf_bytes: bytes) -> list[ParsedPage]:
    """Future implementation: extract text with PyMuPDF, one-based page numbers.

    Scanned/encrypted/corrupt files must produce explicit outcomes. Never invent
    text when extraction fails. Not called by the initial mock analyzer.
    """
    raise NotImplementedError("PDF extraction is not connected in the foundation.")
