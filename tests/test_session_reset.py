"""Session-reset regressions, run with python -m unittest discover -s tests."""
from pathlib import Path
import unittest

from streamlit.proto.Common_pb2 import FileURLs
from streamlit.runtime.uploaded_file_manager import UploadedFile, UploadedFileRec
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
# Stable harness labels avoid AppTest evaluating the application's translated
# radio format_func outside Streamlit's script context. The evidence page is a
# test-only common renderer harness, NOT the now-protected teacher inbox.
APP = """
import streamlit as st
from unittest.mock import patch
from frontend import home, student
from frontend.components import retain_inputs, session_reset_controls, render_results
from ui_harness import renderer_identity
def evidence():
    retain_inputs()
    session_reset_controls()
    if "review_results" in st.session_state:
        render_results(st.session_state["review_results"], "evidence_download",
                       st.session_state.get("review_guidance_language"))
original_radio = st.radio
def stable_radio(label, options, **kwargs):
    formatter = kwargs.get("format_func")
    if formatter:
        labels = {option: formatter(option) for option in options}
        kwargs["format_func"] = labels.__getitem__
    return original_radio(label, options, **kwargs)
with st.sidebar:
    st.session_state["language"] = st.selectbox("Language", ["English", "العربية"])
    page = st.radio("Page", ["home", "student", "evidence"])
with renderer_identity(), patch("streamlit.radio", side_effect=stable_radio):
    {"home": home.render, "student": student.render, "evidence": evidence}[page]()
"""


class SessionResetTests(unittest.TestCase):
    def navigate(self, app, page):
        app.sidebar.radio[0].set_value(page).run()
        self.assertFalse(app.exception)

    def prepared_session(self, language="English"):
        app = AppTest.from_string(APP).run()
        app.sidebar.selectbox[0].set_value(language).run()
        self.navigate(app, "student")
        # AppTest has no upload control. Seed a real in-memory UploadedFile;
        # subsequent callbacks, analyzer calls and navigation run normally.
        app.session_state["assignment_pdf"] = UploadedFile(
            UploadedFileRec("test-upload", "assignment.pdf", "application/pdf", b"%PDF-1.4\nmock"),
            FileURLs(),
        )
        app.text_area(key="criteria_input").set_value("Criterion one\nمعيار ثانٍ").run()
        next(button for button in app.button if button.proto.type == "primary").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state["review_results"]), 2)
        return app

    def assert_cleared(self, app):
        self.assertFalse(app.exception)
        for key in ("assignment_pdf", "review_results", "review_input", "session_reset_pending"):
            self.assertNotIn(key, app.session_state)
        if "criteria_input" in app.session_state:
            self.assertEqual(app.session_state["criteria_input"], "")

    def test_confirm_on_either_page_in_both_languages_and_repeat(self):
        fixture = (ROOT / "data/mock_results.json").read_bytes()
        for language in ("English", "العربية"):
            for page in ("student", "evidence"):
                with self.subTest(language=language, page=page):
                    app = self.prepared_session(language)
                    self.navigate(app, page)
                    app.button(key="request_session_reset").click().run()
                    warning = "\n".join(item.value for item in app.warning)
                    for phrase in (
                        ("in-memory PDF", "entered criteria", "session review", "Saved history",
                         "not sign-out", "server-wide")
                        if language == "English" else
                        ("PDF", "المعايير", "المراجعة", "السجل المحفوظ", "تسجيل خروج", "الخادم")
                    ):
                        self.assertIn(phrase, warning)
                    self.assertIn("review_results", app.session_state)
                    app.button(key="confirm_session_reset").click().run()
                    self.assert_cleared(app)
                    self.assertTrue(app.success)
                    self.assertEqual(app.session_state["language"], language)
                    for destination in ("home", "evidence", "student"):
                        self.navigate(app, destination)
                        self.assert_cleared(app)
                    self.assertEqual(app.text_area(key="criteria_input").value, "")
                    self.assertIsNone(app.session_state["assignment_pdf_1"])
                    # A new review can still be prepared after reset.
                    app.session_state["assignment_pdf_1"] = UploadedFile(
                        UploadedFileRec("new-upload", "new.pdf", "application/pdf", b"%PDF-1.4\nnew"),
                        FileURLs(),
                    )
                    app.text_area(key="criteria_input").set_value("New criterion").run()
                    next(button for button in app.button if button.proto.type == "primary").click().run()
                    self.assertIn("review_results", app.session_state)
                    app.button(key="request_session_reset").click().run()
                    app.button(key="confirm_session_reset").click().run()
                    self.assert_cleared(app)
                    self.assertIsNone(app.session_state["assignment_pdf_2"])
                    self.assertEqual((ROOT / "data/mock_results.json").read_bytes(), fixture)

    def test_cancel_and_navigation_keep_inputs_and_review(self):
        app = self.prepared_session()
        review = app.session_state["review_results"]
        app.button(key="request_session_reset").click().run()
        self.navigate(app, "home")
        self.navigate(app, "evidence")
        app.button(key="cancel_session_reset").click().run()
        self.assertNotIn("session_reset_pending", app.session_state)
        self.assertEqual(app.session_state["review_results"], review)
        self.navigate(app, "student")
        self.assertEqual(app.text_area(key="criteria_input").value, "Criterion one\nمعيار ثانٍ")
        self.assertEqual(app.session_state["assignment_pdf"].name, "assignment.pdf")
        self.assertEqual(app.session_state["review_results"], review)

    def test_other_session_is_not_cleared(self):
        app = self.prepared_session()
        other = self.prepared_session()
        self.navigate(app, "evidence")
        app.button(key="request_session_reset").click().run()
        app.button(key="confirm_session_reset").click().run()
        self.assert_cleared(app)
        self.assertFalse(app.get("download_button"))
        other.run()
        self.assertIn("review_results", other.session_state)
        self.assertEqual(other.session_state["assignment_pdf"].name, "assignment.pdf")

    def test_reset_empty_session_is_safe(self):
        app = AppTest.from_string(APP).run()
        self.navigate(app, "evidence")
        app.button(key="request_session_reset").click().run()
        app.button(key="confirm_session_reset").click().run()
        self.assert_cleared(app)
        self.navigate(app, "student")
        self.assertIsNone(app.session_state["assignment_pdf_1"])
        self.assertEqual(app.text_area(key="criteria_input").value, "")


if __name__ == "__main__":
    unittest.main()
