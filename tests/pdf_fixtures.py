"""Synthetic PDFs generated entirely in memory, without student data."""
import pymupdf


def valid_pdf(texts=("Synthetic assignment text.",), *, encrypted=False, user_password=""):
    with pymupdf.open() as document:
        for text in texts:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        options = {}
        if encrypted:
            options = dict(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="synthetic-owner",
                user_pw=user_password,
            )
        return document.tobytes(**options)


def sized_pdf(size):
    """Pad after the xref table, retaining offsets and EOF near the end."""
    data = valid_pdf()
    if size < len(data):
        raise ValueError("Requested size is too small for the synthetic PDF.")
    prefix, suffix = data.rsplit(b"startxref", 1)
    return prefix + b"\n" * (size - len(data)) + b"startxref" + suffix


def corrupt_pdf():
    # Has header and EOF, but no objects, trailer, catalog or page tree.
    return b"%PDF-1.7\nbroken document\n%%EOF"


def repaired_pdf():
    # Destroy the xref table pointer. MuPDF can rebuild it; we must reject it.
    data = valid_pdf()
    prefix, suffix = data.rsplit(b"startxref\n", 1)
    offset, end = suffix.split(b"\n", 1)
    return prefix + b"startxref\n" + b"0" * len(offset) + b"\n" + end
