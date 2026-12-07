"""Parser and bilingual upload regressions; synthetic documents, no AI calls."""
import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pymupdf

from backend.ai_analyzer import analyze_assignment
from backend.errors import ReviewError
from backend.pdf_parser import PdfValidationError, parse_pdf
from pdf_fixtures import corrupt_pdf, repaired_pdf, valid_pdf
from shared.schemas import validate_results
from test_pdf_upload_limit import generate, student_app, upload


def invalid_documents():
    return [
        ("empty", b""),
        ("not_pdf", b"plain text"),
        ("corrupt", b"%PDF-1.4\nheader only"),
        ("corrupt", corrupt_pdf()),
        ("corrupt", valid_pdf()[:-20]),
        ("corrupt", repaired_pdf()),
        ("encrypted", valid_pdf(encrypted=True, user_password="synthetic-password")),
        ("encrypted", valid_pdf(encrypted=True)),
        ("unreadable", valid_pdf(("",))),
        ("unreadable", valid_pdf(("   ",))),
        ("scanned", image_only_pdf()),
    ]


def image_only_pdf():
    with pymupdf.open() as document:
        page = document.new_page()
        image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 5, 5), False)
        image.clear_with(255)
        page.insert_image(pymupdf.Rect(10, 10, 60, 60), pixmap=image)
        return document.tobytes()


class PdfParserTests(unittest.TestCase):
    def test_extracts_real_text_and_preserves_one_based_page_numbers(self):
        data = valid_pdf(("Page one.", "", "Page three."))
        self.assertEqual(parse_pdf(data), [
            {"page_number": 1, "text": "Page one."},
            {"page_number": 2, "text": ""},
            {"page_number": 3, "text": "Page three."},
        ])

    def test_invalid_documents_raise_stable_value_errors_at_both_boundaries(self):
        criteria = [{"criterion_id": "LOCAL", "criterion_description": "Synthetic criterion"}]
        for code, data in invalid_documents() + [("empty", None), ("empty", "not bytes")]:
            with self.subTest(code=code, length=len(data) if data is not None else None):
                for call in (lambda: parse_pdf(data), lambda: analyze_assignment(data, criteria)):
                    with self.assertRaises(ReviewError) as error:
                        call()
                    self.assertIsInstance(error.exception, ValueError)
                    self.assertEqual(error.exception.code, code)

    def test_document_is_closed_on_success_and_extraction_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                data = valid_pdf()
                document = pymupdf.open(stream=data, filetype="pdf")
                with patch("backend.pdf_parser.pymupdf.open", return_value=document):
                    if fail:
                        with patch.object(pymupdf.Page, "get_text", side_effect=RuntimeError("private details")):
                            with self.assertRaises(PdfValidationError) as error:
                                parse_pdf(data)
                            self.assertEqual(error.exception.code, "unreadable")
                            self.assertNotIn("private details", str(error.exception))
                    else:
                        parse_pdf(data)
                self.assertTrue(document.is_closed)

    def test_mock_contract_cases_use_real_generated_pdf(self):
        cases = json.loads((Path(__file__).parent / "test_cases.json").read_text())["cases"]
        for case in cases:
            with self.subTest(case=case["id"]):
                # Literal invalid byte cases remain literal. Other cases refer
                # to a factory, not a binary PDF checked into source control.
                inputs = case["input"]
                data = (valid_pdf() if inputs.get("pdf_fixture") == "valid"
                        else inputs["pdf_bytes"].encode("utf-8"))
                criteria = deepcopy(inputs["criteria"])
                before = deepcopy(criteria)
                if "expected_error" in case:
                    with self.assertRaises(ValueError):
                        analyze_assignment(data, criteria)
                else:
                    results = analyze_assignment(data, criteria)
                    validate_results(results)
                    self.assertEqual(len(results), case["expected"]["result_count"])
                    self.assertEqual([row["criterion_id"] for row in results],
                                     [row["criterion_id"] for row in criteria])
                    self.assertEqual([row["criterion_description"] for row in results],
                                     [row["criterion_description"] for row in criteria])
                    for row in results:
                        self.assertEqual(row["evidence_status"], "mock_only")
                        self.assertEqual(row["evidence_excerpts"], [])
                        self.assertEqual(row["page_references"], [])
                self.assertEqual(criteria, before)


class StudentPdfValidationTests(unittest.TestCase):
    def test_invalid_uploads_show_localized_recovery_and_block_review(self):
        expected = {
            "English": {
                "empty": "non-empty PDF", "not_pdf": "Export your document",
                "corrupt": "export a new PDF", "encrypted": "Do not share your password",
                "unreadable": "OCR is not provided here",
                "scanned": "Export a fully text-based PDF",
            },
            "العربية": {
                "empty": "غير فارغ", "not_pdf": "صدّر المستند",
                "corrupt": "صدّر ملف PDF جديداً", "encrypted": "لا تشارك كلمة المرور",
                "unreadable": "لا تتوفر خدمة OCR هنا",
                "scanned": "صدّر PDF نصياً بالكامل",
            },
        }
        for language in expected:
            app = student_app(language)
            for index, (code, data) in enumerate(invalid_documents()):
                with self.subTest(language=language, code=code, index=index):
                    app.get("file_uploader")[0].set_value(
                        (f"invalid-{index}.pdf", data, "application/pdf")
                    ).run()
                    app.text_area(key="criteria_input").set_value("Keep my criterion").run()
                    with patch("frontend.student.analyze_assignment") as analyzer:
                        generate(app)
                    self.assertFalse(app.exception)
                    analyzer.assert_not_called()
                    self.assertNotIn("review_results", app.session_state)
                    self.assertNotIn("review_input", app.session_state)
                    self.assertEqual(app.text_area(key="criteria_input").value, "Keep my criterion")
                    self.assertIn(expected[language][code], "\n".join(e.value for e in app.error))
                    self.assertFalse(any("accepted" in s.value or "قُبل" in s.value for s in app.success))

    def test_damaged_replacement_clears_review_then_valid_retry_succeeds(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = student_app(language)
                app.session_state["assignment_pdf"] = upload(0, content=valid_pdf())
                app.text_area(key="criteria_input").set_value("Keep this criterion").run()
                generate(app)
                self.assertIn("review_results", app.session_state)
                app.get("file_uploader")[0].set_value(
                    ("broken.pdf", corrupt_pdf(), "application/pdf")
                ).run()
                self.assertNotIn("review_results", app.session_state)
                self.assertNotIn("review_input", app.session_state)
                app.get("file_uploader")[0].set_value(
                    ("retry.pdf", valid_pdf(), "application/pdf")
                ).run()
                self.assertFalse(app.error)
                generate(app)
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["review_results"][0]["criterion_description"],
                                 "Keep this criterion")

    def test_late_parser_error_uses_same_actionable_message(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = student_app(language)
                app.session_state["assignment_pdf"] = upload(0, content=valid_pdf())
                app.text_area(key="criteria_input").set_value("Criterion").run()
                with patch("frontend.student.analyze_assignment",
                           side_effect=PdfValidationError("encrypted")):
                    generate(app)
                self.assertFalse(app.exception)
                self.assertNotIn("review_results", app.session_state)
                self.assertIn("password" if language == "English" else "كلمة المرور",
                              "\n".join(e.value for e in app.error))


if __name__ == "__main__":
    unittest.main()
