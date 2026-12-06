from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import unittest
import unicodedata
import time
from unittest.mock import patch

import pymupdf

from backend.pdf_layout import report_html
from backend.pdf_report import generate_pdf, ReportError
from backend.pdf_runtime import serialized_pdf
from report_fixtures import DATE, extracted, sample


class PdfRenderingTests(unittest.TestCase):
    def generate(self, rows=None, **kwargs):
        options = dict(title="Fictional practice review", reviewed_at=DATE, mode="real")
        options.update(kwargs)
        return generate_pdf(rows if rows is not None else sample(), **options)

    def test_english_brand_title_date_summary_and_disclaimer(self):
        with pymupdf.open(stream=self.generate(), filetype="pdf") as doc:
            text = extracted(doc)
            for phrase in ("BTEC Compass", "Team Zenith", "Fictional practice review",
                           "2026-12-07", "Evidence Found", "Partial Evidence", "Missing Evidence",
                           "Unable to Assess", "not an official assessment",
                           "General learning guidance", "not official Pearson"):
                self.assertIn(phrase, text)
            self.assertTrue(all("BTEC Compass" in p.get_text() for p in doc))

    def test_arabic_shaping_unicode_mapping_direction_and_fonts(self):
        with pymupdf.open(stream=self.generate(sample("ar"), language="ar", guidance_language="ar",
                                             title="مراجعة خيالية للتجربة"), filetype="pdf") as doc:
            text = extracted(doc)
            for phrase in ("تقرير مراجعة الأدلة", "مراجعة خيالية للتجربة",
                           "اقتباسات متحقق من تطابق نصها", "ملاحظات المعلم", "الصفحة 1"):
                self.assertIn(phrase, text)
            fonts = [f[3] for page in doc for f in page.get_fonts()]
            self.assertTrue(any("DejaVuSans" in font.replace(" ", "") for font in fonts))
            # Arabic paragraphs occupy the right-aligned text column.
            lines = [line for b in doc[0].get_text("dict")["blocks"] for line in b.get("lines", [])]
            title = next(line["bbox"] for line in lines if "مراجعة خيالية" in
                         unicodedata.normalize("NFKC", "".join(s["text"] for s in line["spans"])))
            self.assertGreater(title[0], 250)
            self.assertLessEqual(title[2], 554)

    def test_original_text_quotations_page_numbers_and_guidance_preserved(self):
        rows = sample(count=1)
        rows[0]["criterion_description"] = "Explain <img src='https://invalid.example/private'> & compare."
        before = deepcopy(rows)
        with pymupdf.open(stream=self.generate(rows), filetype="pdf") as doc:
            text = extracted(doc)
            for value in (rows[0]["criterion_description"], *rows[0]["evidence_excerpts"],
                          *rows[0]["improvement_suggestions"]):
                self.assertIn("".join(value.split()), "".join(text.split()))
            self.assertIn("17", text)
            self.assertIn("Possible meanings only", text)
            self.assertFalse(any(page.get_images() for page in doc))
            self.assertEqual(doc.embfile_count(), 0)
        self.assertEqual(rows, before)

    def test_html_is_literal_and_cannot_reference_external_images_or_files(self):
        rows = sample(count=1)
        rows[0]["evidence_excerpts"] = ['<script>alert(1)</script><img src="file:///secret">']
        html = report_html(rows, "<b>Not markup</b>", DATE, "real", "en", "en", [], "saved")
        self.assertNotIn("<img ", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;b&gt;Not markup&lt;/b&gt;", html)

    def test_multipage_long_text_and_last_criterion_are_complete(self):
        rows = sample(count=8)
        rows[1]["evidence_excerpts"] = ["Fictional long evidence paragraph. " * 180 + "QUOTE_END_MARKER"]
        rows[-1]["improvement_suggestions"] = ["FINAL_CRITERION_MARKER"]
        with pymupdf.open(stream=self.generate(rows), filetype="pdf") as doc:
            self.assertGreaterEqual(len(doc), 5)
            text = extracted(doc)
            self.assertIn("QUOTE_END_MARKER", text)
            self.assertIn("FINAL_CRITERION_MARKER", text)
            for index, page in enumerate(doc, 1):
                self.assertIn(f"Page {index} of {len(doc)}", page.get_text())

    def test_short_reports_do_not_silently_clip_second_criterion_or_feedback(self):
        for language in ("en", "ar"):
            with self.subTest(language=language):
                data = self.generate(sample(language, 2), language=language, guidance_language=language,
                                     feedback=[{"text": "RETURNED_TAIL_MARKER", "returned_at": DATE}])
                with pymupdf.open(stream=data, filetype="pdf") as doc:
                    text = extracted(doc)
                    self.assertIn("SYNTHETIC-002", text)
                    self.assertIn("RETURNED_TAIL_MARKER", text)
                    self.assertIn("End of report" if language == "en" else "نهاية التقرير", text)

    def test_long_unbroken_tokens_wrap_without_losing_characters_or_clipping(self):
        rows = sample(count=1)
        rows[0]["criterion_description"] = "Q" * 1500
        with pymupdf.open(stream=self.generate(rows), filetype="pdf") as doc:
            self.assertEqual(extracted(doc).count("Q"), 1500)
            for page in doc:
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            self.assertGreaterEqual(span["bbox"][0], 30)
                            self.assertLessEqual(span["bbox"][2], 554)

    def test_mock_is_unassessed_not_verified_evidence(self):
        rows = sample()
        for row in rows:
            row["evidence_status"] = "mock_only"
            row["evidence_excerpts"] = []
            row["page_references"] = []
        with pymupdf.open(stream=self.generate(rows, mode="mock"), filetype="pdf") as doc:
            text = extracted(doc)
            self.assertIn("Offline mock", text)
            self.assertIn("unassessed", text)
            self.assertNotIn("Verified text quotations", text)

    def test_feedback_is_separate_and_only_supplied_returned_entries_are_accepted(self):
        with pymupdf.open(stream=self.generate(feedback=[{"text": "RETURNED_FEEDBACK_MARKER",
                                                         "returned_at": DATE}]), filetype="pdf") as doc:
            text = extracted(doc)
            self.assertIn("Returned teacher feedback — separate from AI", text)
            self.assertIn("RETURNED_FEEDBACK_MARKER", text)
        with self.assertRaises(ReportError):
            self.generate(feedback=[{"text": "text", "returned_at": DATE, "draft_text": "PRIVATE"}])

    def test_no_credentials_network_requests_or_persistent_output_needed(self):
        with patch("socket.create_connection", side_effect=AssertionError("External request")), \
             patch("backend.ai_analyzer.analyze_assignment", side_effect=AssertionError("AI request")), \
             patch("pathlib.Path.write_bytes", side_effect=AssertionError("Persistent PDF")):
            data = self.generate()
        self.assertTrue(data.startswith(b"%PDF-"))
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            self.assertEqual(doc.metadata["author"], "Team Zenith")
            self.assertNotIn("student_id", str(doc.metadata))
            self.assertFalse(doc.is_encrypted)

    def test_invalid_contract_metadata_language_and_feedback_fail_safely(self):
        for updates in ({"title": ""}, {"language": "fr"}, {"mode": "mock"},
                        {"reviewed_at": "2026"}, {"feedback": {}}, {"guidance_language": "xx"}):
            with self.subTest(updates=updates), self.assertRaises(ReportError):
                self.generate(**updates)
        row = sample(count=1)
        row[0]["draft_text"] = "PRIVATE"
        with self.assertRaises(ReportError):
            self.generate(row)

    def test_size_and_page_limits_fail_explicitly_without_partial_pdf(self):
        with patch("backend.pdf_report.MAX_REPORT_BYTES", 1), self.assertRaises(ReportError):
            self.generate()
        with patch("backend.pdf_report.MAX_HTML_BYTES", 1), self.assertRaises(ReportError):
            self.generate()
        with patch("backend.pdf_report.MAX_REPORT_PAGES", 1), self.assertRaises(ReportError):
            self.generate(sample(count=5))

    def test_missing_date_is_not_invented_and_snapshot_json_is_untouched(self):
        rows = sample(count=1)
        original = json.dumps(rows, ensure_ascii=False)
        with pymupdf.open(stream=self.generate(rows, reviewed_at=None, date_kind="current"),
                          filetype="pdf") as doc:
            self.assertIn("Not recorded", extracted(doc))
        self.assertEqual(original, json.dumps(rows, ensure_ascii=False))

    def test_native_parser_and_renderer_share_serialization_for_concurrent_requests(self):
        from backend.pdf_parser import parse_pdf
        self.assertTrue(hasattr(parse_pdf, "__wrapped__"))
        self.assertTrue(hasattr(generate_pdf, "__wrapped__"))
        active = 0
        maximum = 0
        @serialized_pdf
        def native_probe(index):
            nonlocal active, maximum
            active += 1
            maximum = max(maximum, active)
            time.sleep(.01)
            active -= 1
            return index
        with ThreadPoolExecutor(max_workers=3) as workers:
            self.assertEqual(list(workers.map(native_probe, range(6))), list(range(6)))
        self.assertEqual(maximum, 1)


if __name__ == "__main__":
    unittest.main()
