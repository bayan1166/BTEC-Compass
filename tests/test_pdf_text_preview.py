"""Current protected Student flow; synthetic PDFs, no provider requests."""
from html import escape
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from backend.errors import failure
from backend.pdf_parser import parse_pdf
from evidence_helpers import pdf
from test_pdf_upload_limit import student_app, upload, generate


def preview_app(content=None, language="English"):
    app = student_app(language)
    app.session_state["assignment_pdf"] = upload(
        0, content=pdf("Synthetic preview text.") if content is None else content,
    )
    app.radio(key="analysis_mode").set_value("real").run()
    return app


def preview(app):
    app.button(key="preview_pdf_text").click().run()
    return app


class PdfTextPreviewTests(unittest.TestCase):
    def test_preview_is_opt_in_and_does_not_require_criteria_key_or_consent(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), \
             patch("frontend.pdf_preview.parse_pdf", wraps=parse_pdf) as parser, \
             patch("backend.ai_analyzer.generate_review") as provider:
            os.environ.pop("GEMINI_MODEL", None)
            app = student_app()
            self.assertFalse(app.exception)
            self.assertFalse(any(b.key == "preview_pdf_text" for b in app.button))
            app = preview_app()
            parser.assert_not_called()
            self.assertFalse(app.checkbox(key="analysis_consent").value)
            self.assertEqual(app.text_area(key="criteria_input").value, "")
            preview(app)
            self.assertFalse(app.exception)
            parser.assert_called_once()
            provider.assert_not_called()
            self.assertNotIn("review_results", app.session_state)
            self.assertFalse(app.checkbox(key="analysis_consent").value)

    def test_complete_bilingual_text_and_original_numbers_include_blank_pages(self):
        data = pdf("First page.", "", "هذه أدلة عربية.", "Last page.")
        expected = parse_pdf(data)
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = preview_app(data, language)
                # Native authorization is separately tested against PostgreSQL;
                # this renderer harness mocks identity, not application guards.
                with patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
                     patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
                     patch("backend.ai_analyzer.generate_review", side_effect=AssertionError("provider forbidden")):
                    preview(app)
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["pdf_text_preview"], expected)
                labels = [e.label for e in app.expander]
                for page in expected:
                    prefix = "PDF page" if language == "English" else "صفحة PDF"
                    self.assertIn(f"{prefix} {page['page_number']}", labels)
                    if page["text"]:
                        self.assertTrue(any(escape(page["text"]) in m.value for m in app.markdown))
                self.assertTrue(any(
                    ("No readable text" if language == "English" else "لا يوجد نص مقروء") in c.value
                    for c in app.caption
                ))
                self.assertFalse(app.checkbox(key="analysis_consent").value)

    def test_untrusted_text_is_complete_escaped_and_direction_aware(self):
        body = "<script>not executable</script> **literal** & " + "word " * 4000 + "\nنهاية"
        pages = [{"page_number": 1, "text": body}]
        with patch("frontend.pdf_preview.parse_pdf", return_value=pages):
            app = preview(preview_app())
        self.assertFalse(app.exception)
        rendered = next(m.value for m in app.markdown if escape(body) in m.value)
        self.assertIn('dir="auto"', rendered)
        self.assertNotIn("<script>", rendered)
        self.assertEqual(app.session_state["pdf_text_preview"], pages)

    def test_reruns_and_consent_do_not_reextract_or_send_requests(self):
        with patch("frontend.pdf_preview.parse_pdf", wraps=parse_pdf) as parser, \
             patch("backend.ai_analyzer.generate_review") as provider:
            app = preview(preview_app())
            app.run()
            app.checkbox(key="analysis_consent").check().run()
            app.checkbox(key="analysis_consent").uncheck().run()
            self.assertFalse(app.exception)
            parser.assert_called_once()
            provider.assert_not_called()
            self.assertIn("pdf_text_preview", app.session_state)
            self.assertNotIn("review_results", app.session_state)

    def test_relevant_changes_clear_preview_and_consent(self):
        for change in ("criteria", "upload", "remove", "mode", "configuration", "reset"):
            with self.subTest(change=change):
                app = preview(preview_app())
                app.checkbox(key="analysis_consent").check().run()
                if change == "criteria":
                    app.text_area(key="criteria_input").set_value("Changed criterion").run()
                elif change == "upload":
                    app.get("file_uploader")[0].set_value(
                        ("replacement.pdf", pdf("Changed text."), "application/pdf"),
                    ).run()
                elif change == "remove":
                    app.get("file_uploader")[0].clear().run()
                elif change == "mode":
                    app.radio(key="analysis_mode").set_value("mock").run()
                    app.radio(key="analysis_mode").set_value("real").run()
                elif change == "configuration":
                    with patch.dict(os.environ, {"BTEC_MAX_PAGES": "4"}):
                        app.run()
                else:
                    app.button(key="request_session_reset").click().run()
                    app.button(key="confirm_session_reset").click().run()
                    app.radio(key="analysis_mode").set_value("real").run()
                self.assertFalse(app.exception)
                self.assertNotIn("pdf_text_preview", app.session_state)
                self.assertNotIn("pdf_text_preview_context", app.session_state)
                self.assertFalse(app.checkbox(key="analysis_consent").value)

    def test_real_extraction_limits_are_preserved_without_partial_results(self):
        data = pdf("First.", "Second.")
        for setting, value in (("BTEC_MAX_PDF_BYTES", str(len(data)-1)),
                               ("BTEC_MAX_PAGES", "1"), ("BTEC_MAX_INPUT_BYTES", "1")):
            with self.subTest(setting=setting), patch.dict(os.environ, {setting: value}):
                app = preview_app(data)
                self.assertFalse(app.exception)
                self.assertTrue(app.button(key="preview_pdf_text").disabled)
                self.assertIn(failure("limit").english, "\n".join(e.value for e in app.error))
                self.assertNotIn("pdf_text_preview", app.session_state)

    def test_invalid_encrypted_and_unsupported_pdfs_fail_safely_in_both_languages(self):
        cases = ((b"%PDF-1.4\nbroken", "corrupt"),
                 (pdf("Private", encrypted=True), "encrypted"),
                 (pdf("Header only", image=True), "scanned"),
                 (pdf("Header only", graphic=True), "scanned"))
        for language in ("English", "العربية"):
            for data, code in cases:
                with self.subTest(language=language, code=code):
                    app = preview_app(data, language)
                    self.assertFalse(app.exception)
                    self.assertTrue(app.button(key="preview_pdf_text").disabled)
                    expected = failure(code).english if language == "English" else failure(code).arabic
                    self.assertIn(expected, "\n".join(e.value for e in app.error))
                    self.assertNotIn("pdf_text_preview", app.session_state)
                    self.assertNotIn("pdf_text_preview_context", app.session_state)

    def test_absent_empty_and_non_pdf_uploads_cannot_trigger_extraction(self):
        with patch("frontend.pdf_preview.parse_pdf") as parser:
            app = student_app()
            app.radio(key="analysis_mode").set_value("real").run()
            self.assertTrue(app.button(key="preview_pdf_text").disabled)
            for data in (b"", b"not a pdf"):
                app = preview_app(data)
                self.assertTrue(app.button(key="preview_pdf_text").disabled)
                self.assertFalse(app.exception)
            parser.assert_not_called()

    def test_oversized_upload_is_not_materialized_for_preview(self):
        from frontend.student import PDF_UPLOAD_LIMIT_BYTES
        selected = SimpleNamespace(size=PDF_UPLOAD_LIMIT_BYTES+1, file_id="oversized",
                                   name="synthetic.pdf", getvalue=Mock(side_effect=AssertionError("read")))
        with patch("streamlit.file_uploader", return_value=selected), \
             patch("frontend.pdf_preview.parse_pdf") as parser:
            app = student_app()
            app.radio(key="analysis_mode").set_value("real").run()
            self.assertFalse(app.exception)
            self.assertTrue(app.button(key="preview_pdf_text").disabled)
            selected.getvalue.assert_not_called()
            parser.assert_not_called()

    def test_sessions_are_independent_and_account_clear_removes_source_text(self):
        first = preview(preview_app())
        second = preview_app(pdf("Other session."))
        self.assertIn("pdf_text_preview", first.session_state)
        self.assertNotIn("pdf_text_preview", second.session_state)
        script = """
import streamlit as st
from backend.identity import clear_account_state
st.session_state["pdf_text_preview"] = [{"page_number": 1, "text": "Private source"}]
st.session_state["pdf_text_preview_context"] = ("private-input",)
st.session_state["analysis_consent"] = True
clear_account_state()
"""
        cleared = AppTest.from_string(script).run()
        self.assertFalse(cleared.exception)
        for key in ("pdf_text_preview", "pdf_text_preview_context", "analysis_consent"):
            self.assertNotIn(key, cleared.session_state)

    def test_protected_student_denies_signed_out_and_wrong_role_before_preview(self):
        script = """
from unittest.mock import patch
import streamlit as st
from frontend.student import render
from backend.workflow_db import WorkflowError
st.session_state["pdf_text_preview"] = [{"page_number": 1, "text": "Hidden source"}]
with patch("backend.identity.current_access", side_effect=WorkflowError("denied")):
    render()
"""
        with patch("frontend.pdf_preview.parse_pdf") as parser:
            app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.get("file_uploader"))
        self.assertNotIn("pdf_text_preview", app.session_state)
        self.assertFalse(any("Hidden source" in m.value for m in app.markdown))
        parser.assert_not_called()

    def test_access_is_rechecked_after_extraction_before_text_is_stored(self):
        script = """
import streamlit as st
from unittest.mock import patch
from frontend.account import protected
from frontend.pdf_preview import render_pdf_preview
from backend.workflow_db import WorkflowError
@protected("student")
def render():
    render_pdf_preview(b"%PDF-1.4", ("test",), available=True)
with patch("backend.identity.current_access",
           side_effect=[(None, {"role": "student"}), (None, {"role": "student"}), WorkflowError("denied")]), \\
     patch("streamlit.button", return_value=True), \\
     patch("frontend.pdf_preview.parse_pdf", return_value=[{"page_number": 1, "text": "Revoked source"}]):
    render()
"""
        app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        self.assertNotIn("pdf_text_preview", app.session_state)
        self.assertFalse(any("Revoked source" in m.value for m in app.markdown))

    def test_preview_never_changes_mock_contract_or_persists_source_in_exports(self):
        import json
        expected = json.loads((Path(__file__).resolve().parents[1] / "data/mock_results.json").read_text())
        with patch("backend.ai_analyzer.generate_review") as provider:
            app = preview(preview_app())
            app.radio(key="analysis_mode").set_value("mock").run()
            app.text_area(key="criteria_input").set_value("Teacher supplied criterion.").run()
            generate(app)
        self.assertFalse(app.exception)
        row = app.session_state["review_results"][0]
        self.assertEqual(set(row), set(expected[0]))
        self.assertEqual(row["evidence_status"], "mock_only")
        self.assertNotIn("Synthetic preview text", json.dumps(row))
        self.assertNotIn("pdf_text_preview", app.session_state)
        provider.assert_not_called()
