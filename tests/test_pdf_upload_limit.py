"""Upload limits and retry checks using real in-memory Streamlit uploads."""
import unittest
from unittest.mock import Mock, patch

from streamlit.proto.Common_pb2 import FileURLs
from streamlit.runtime.uploaded_file_manager import UploadedFile, UploadedFileRec
from streamlit.testing.v1 import AppTest

from backend.ai_analyzer import analyze_assignment
from frontend.student import PDF_UPLOAD_LIMIT_BYTES, PDF_UPLOAD_LIMIT_MB
from shared.schemas import validate_results
from pdf_fixtures import sized_pdf, valid_pdf


def student_app(language="English"):
    # Render the real page and uploader; AppTest does not drive browser transport.
    return AppTest.from_string(f"""
import streamlit as st
from frontend.student import render
from ui_harness import renderer_identity
st.session_state["language"] = {language!r}
with renderer_identity():
    render()
""").run()


def upload(size, file_id="test-pdf", content=None):
    data = content if content is not None else sized_pdf(size)
    result = UploadedFile(
        UploadedFileRec(file_id, "assignment.pdf", "application/pdf", data),
        FileURLs(),
    )
    return result


def generate(app):
    next(button for button in app.button if button.proto.type == "primary").click().run()


class PdfUploadLimitTests(unittest.TestCase):
    def test_native_limit_and_bilingual_recovery_are_visible_without_an_upload(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = student_app(language)
                self.assertFalse(app.exception)
                uploader = app.get("file_uploader")[0].proto
                self.assertEqual(uploader.max_upload_size_mb, PDF_UPLOAD_LIMIT_MB)
                self.assertEqual(list(uploader.type), [".pdf"])
                self.assertFalse(uploader.multiple_files)
                captions = "\n".join(item.value for item in app.caption)
                phrases = (
                    ("10 MB", "10,485,760", "remove", "compress", "re-export", "select it again",
                     "criteria stay here")
                    if language == "English" else
                    ("10", "10,485,760", "فأزله", "واضغطه", "تصديره", "اختره مجدداً", "تبقى معاييرك")
                )
                for phrase in phrases:
                    self.assertIn(phrase, captions)

    def test_boundary_and_contract_in_both_languages(self):
        for language in ("English", "العربية"):
            for delta in (-1, 0, 1):
                with self.subTest(language=language, delta=delta):
                    app = student_app(language)
                    selected = upload(PDF_UPLOAD_LIMIT_BYTES + delta)
                    app.session_state["assignment_pdf"] = selected
                    app.text_area(key="criteria_input").set_value("First criterion\nمعيار ثانٍ").run()
                    with patch("frontend.student.analyze_assignment", wraps=analyze_assignment) as analyzer:
                        generate(app)
                    self.assertFalse(app.exception)
                    if delta <= 0:
                        analyzer.assert_called_once()
                        pdf_bytes, criteria = analyzer.call_args.args
                        self.assertIsInstance(pdf_bytes, bytes)
                        self.assertEqual(len(pdf_bytes), PDF_UPLOAD_LIMIT_BYTES + delta)
                        self.assertEqual(criteria, [
                            {"criterion_id": "USER-001", "criterion_description": "First criterion"},
                            {"criterion_id": "USER-002", "criterion_description": "معيار ثانٍ"},
                        ])
                        results = app.session_state["review_results"]
                        validate_results(results)
                        self.assertEqual([row["criterion_id"] for row in results], ["USER-001", "USER-002"])
                        self.assertTrue(all(row["evidence_status"] == "mock_only" for row in results))
                    else:
                        analyzer.assert_not_called()
                        self.assertNotIn("review_results", app.session_state)
                        errors = "\n".join(item.value for item in app.error)
                        self.assertIn("exceeds" if language == "English" else "يتجاوز", errors)
                        self.assertIn("compress" if language == "English" else "واضغطه", errors)

    def test_oversized_replacement_removal_and_retry_preserve_criteria(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = student_app(language)
                app.session_state["assignment_pdf"] = upload(0, "original", content=valid_pdf())
                app.text_area(key="criteria_input").set_value("Keep this criterion").run()
                generate(app)
                self.assertIn("review_results", app.session_state)

                oversized = upload(PDF_UPLOAD_LIMIT_BYTES + 1, "oversized")
                app.session_state["assignment_pdf"] = oversized
                app.run()
                self.assertNotIn("review_results", app.session_state)
                self.assertNotIn("review_input", app.session_state)
                with patch("frontend.student.analyze_assignment") as analyzer:
                    generate(app)
                analyzer.assert_not_called()

                # Removal as reported by the uploader, followed by a smaller retry.
                app.get("file_uploader")[0].clear().run()
                self.assertFalse(app.error)
                generate(app)
                self.assertTrue(app.error)
                self.assertNotIn("review_results", app.session_state)
                app.get("file_uploader")[0].set_value(
                    ("smaller.pdf", valid_pdf(), "application/pdf")
                ).run()
                self.assertFalse(app.error)
                self.assertEqual(app.text_area(key="criteria_input").value, "Keep this criterion")
                generate(app)
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["review_input"][0],
                                 app.session_state["assignment_pdf"].file_id)
                self.assertEqual(app.session_state["review_results"][0]["criterion_description"],
                                 "Keep this criterion")

    def test_oversized_file_is_not_read_by_the_student_page(self):
        # AppTest itself copies UploadedFile.getvalue() when registering uploads.
        # Inject at the uploader return boundary to isolate the page's reads.
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = student_app(language)
                oversized = upload(PDF_UPLOAD_LIMIT_BYTES + 1)
                oversized.getvalue = Mock(side_effect=AssertionError("Must not read oversized bytes"))
                with patch("frontend.student.st.file_uploader", return_value=oversized):
                    app.text_area(key="criteria_input").set_value("Criterion").run()
                    with patch("frontend.student.analyze_assignment") as analyzer:
                        generate(app)
                self.assertFalse(app.exception)
                oversized.getvalue.assert_not_called()
                analyzer.assert_not_called()
                self.assertTrue(app.error)
                self.assertNotIn("review_results", app.session_state)

    def test_existing_invalid_file_checks_still_block_the_analyzer(self):
        for content in (b"", b"not a pdf"):
            with self.subTest(content=content):
                app = student_app()
                app.session_state["assignment_pdf"] = upload(0, content=content)
                app.text_area(key="criteria_input").set_value("Criterion").run()
                with patch("frontend.student.analyze_assignment") as analyzer:
                    generate(app)
                analyzer.assert_not_called()
                self.assertFalse(app.exception)
                self.assertTrue(app.error)
                self.assertNotIn("review_results", app.session_state)


if __name__ == "__main__":
    unittest.main()
