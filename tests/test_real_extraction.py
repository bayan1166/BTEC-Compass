import os
import re
import unittest
from unittest.mock import patch, MagicMock

from backend.config import load_config
from backend.errors import ReviewError
from backend.pdf_parser import parse_pdf
from evidence_helpers import pdf


class ExtractionTests(unittest.TestCase):
    def assert_error(self, code, data):
        with self.assertRaises(ReviewError) as caught:
            parse_pdf(data)
        self.assertEqual(caught.exception.code, code)
        self.assertTrue(caught.exception.arabic)
        self.assertNotIn("Traceback", str(caught.exception))

    def test_actual_numbers_blank_pages_and_bilingual_text(self):
        pages = parse_pdf(pdf("English evidence.", "", "هذه أدلة عربية."))
        self.assertEqual([p["page_number"] for p in pages], [1, 2, 3])
        self.assertIn("English evidence.", pages[0]["text"])
        self.assertEqual(pages[1]["text"], "")
        # PDF font maps may expose Arabic presentation forms rather than base
        # letters. Extraction preserves these instead of silently rewriting them.
        self.assertRegex(pages[2]["text"], r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]")

    def test_empty_invalid_damaged_and_encrypted(self):
        for code, data in (("empty", b""), ("not_pdf", b"not pdf"),
                           ("corrupt", b"%PDF-1.4\nbroken"), ("unreadable", pdf(""))):
            self.assert_error(code, data)
        self.assert_error("encrypted", pdf("Private", encrypted=True))
        import pymupdf
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_text((40, 50), "Owner-only encrypted synthetic text")
            owner_only = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="test")
        self.assert_error("encrypted", owner_only)
        # Removing the PDF cross-reference tail makes PyMuPDF repair the file.
        valid = pdf("Some text")
        self.assert_error("corrupt", valid[:valid.index(b"xref")])

    def test_scanned_mixed_images_and_vectors_are_rejected(self):
        for data in (pdf("", image=True), pdf("Text", "", image=True),
                     pdf("Header", image=True), pdf("", graphic=True),
                     pdf("Header", graphic=True)):
            self.assert_error("scanned", data)

    def test_size_page_and_extracted_text_exact_boundaries(self):
        data = pdf("Evidence.")
        size = len(data)
        for limit, accepted in ((size - 1, False), (size, True), (size + 1, True)):
            with patch.dict(os.environ, {"BTEC_MAX_PDF_BYTES": str(limit)}):
                if accepted:
                    self.assertEqual(len(parse_pdf(data)), 1)
                else:
                    self.assert_error("limit", data)
        with patch.dict(os.environ, {"BTEC_MAX_PAGES": "2"}):
            self.assertEqual(len(parse_pdf(pdf("One", ""))), 2)
            self.assert_error("limit", pdf("One", "", "Three"))
        text_size = len(parse_pdf(data)[0]["text"].encode())
        for limit, accepted in ((text_size - 1, False), (text_size, True), (text_size + 1, True)):
            with patch.dict(os.environ, {"BTEC_MAX_INPUT_BYTES": str(limit)}):
                if accepted:
                    parse_pdf(data)
                else:
                    self.assert_error("limit", data)

    def test_document_closes_on_success_and_failure(self):
        for image, text, code in ((False, "Text", None), (True, "Text", "scanned"),
                                  (False, "\ufffd", "scanned"), (False, "\x01", "scanned")):
            document = MagicMock()
            document.__enter__.return_value = document
            document.is_encrypted = document.needs_pass = document.is_repaired = False
            document.is_pdf = True
            document.metadata = {"encryption": None}
            document.page_count = 1
            page = MagicMock()
            page.get_text.return_value = text
            page.get_images.return_value = [1] if image else []
            page.get_image_info.return_value = page.get_drawings.return_value = []
            document.__iter__.return_value = iter([page])
            with patch("backend.pdf_parser.pymupdf.open", return_value=document):
                if code:
                    self.assert_error(code, b"%PDF-fake\n%%EOF")
                else:
                    parse_pdf(b"%PDF-fake\n%%EOF")
            document.__exit__.assert_called_once()

    def test_invalid_limit_settings(self):
        for key, value in (("BTEC_MAX_PAGES", "0"), ("BTEC_TIMEOUT_MS", "bad"),
                           ("BTEC_MAX_INPUT_BYTES", "500001"), ("GEMINI_MODEL", " ")):
            with patch.dict(os.environ, {key: value}):
                with self.assertRaises(ReviewError) as caught:
                    load_config()
                self.assertEqual(caught.exception.code, "config")
