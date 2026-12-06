import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend.pdf_report import ReportError
from backend.workflow_db import WorkflowError
from report_fixtures import sample

PAYLOAD = sample(count=2)
CAPTURE = """
def capture(label, data, **kwargs):
    st.session_state["captured"][kwargs["key"]] = {"data": data, **kwargs}
st.session_state["captured"] = {}
"""


class PdfDownloadUiTests(unittest.TestCase):
    def current(self):
        script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.pdf_download import render_current_pdf
{CAPTURE}
with patch("streamlit.download_button", side_effect=capture):
    render_current_pdf("opaque-access", {PAYLOAD!r}, mode="real",
                       guidance_language="en", reviewed_at=None)
"""
        return AppTest.from_string(script, default_timeout=15).run()

    def test_pdf_options_are_explicit_and_do_not_generate_on_rerenders(self):
        with patch("frontend.pdf_download.current_report", side_effect=AssertionError("Unexpected layout")):
            app = self.current()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["captured"], {})
            app.button(key="pdf_current_options").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["captured"]["pdf_current_download"]["disabled"])
            self.assertEqual(app.session_state["captured"]["pdf_current_download"]["data"], b"")

    def test_current_title_and_language_are_frozen_without_feedback_or_payload_mutation(self):
        app = self.current()
        app.button(key="pdf_current_options").click().run()
        app.text_input(key="pdf_current_title").set_value("مراجعة خيالية").run()
        app.selectbox(key="pdf_current_language").set_value("ar").run()
        download = app.session_state["captured"]["pdf_current_download"]
        self.assertEqual(download["mime"], "application/pdf")
        self.assertEqual(download["file_name"], "btec-compass-evidence-review.pdf")
        with patch("frontend.pdf_download.current_report", return_value=b"%PDF-test") as generate:
            self.assertEqual(download["data"](), b"%PDF-test")
        self.assertEqual(generate.call_args.kwargs["title"], "مراجعة خيالية")
        self.assertEqual(generate.call_args.kwargs["language"], "ar")
        self.assertNotIn("feedback", generate.call_args.kwargs)
        self.assertEqual(generate.call_args.args[1], PAYLOAD)

    def test_saved_reports_default_feedback_off_and_require_explicit_opt_in(self):
        for role in ("student", "teacher"):
            with self.subTest(role=role):
                script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.pdf_download import render_saved_pdf
{CAPTURE}
with patch("streamlit.download_button", side_effect=capture):
    render_saved_pdf("opaque-access", "synthetic-identifier", role={role!r})
"""
                key = f"pdf_{role}_synthetic-identifier"
                app = AppTest.from_string(script).run()
                app.button(key=key + "_options").click().run()
                with patch("frontend.pdf_download.saved_report", return_value=b"%PDF") as generate:
                    app.session_state["captured"][key + "_download"]["data"]()
                    self.assertIs(generate.call_args.kwargs["include_feedback"], False)
                    self.assertEqual(generate.call_args.kwargs["role"], role)
                app.checkbox(key=key + "_feedback").check().run()
                with patch("frontend.pdf_download.saved_report", return_value=b"%PDF") as generate:
                    app.session_state["captured"][key + "_download"]["data"]()
                    self.assertIs(generate.call_args.kwargs["include_feedback"], True)

    def test_download_errors_are_safe_and_do_not_return_partial_or_private_data(self):
        app = self.current()
        app.button(key="pdf_current_options").click().run()
        app.text_input(key="pdf_current_title").set_value("Fictional report").run()
        callback = app.session_state["captured"]["pdf_current_download"]["data"]
        for error in (ReportError("PRIVATE_ERROR_DETAIL"), WorkflowError("denied")):
            with patch("frontend.pdf_download.current_report", side_effect=error):
                with self.assertRaises(RuntimeError) as raised:
                    callback()
                self.assertNotIn("PRIVATE_ERROR_DETAIL", str(raised.exception))

    def test_input_invalidation_clears_only_current_report_options_and_timestamp(self):
        script = """
import streamlit as st
from frontend.components import clear_review
st.session_state["pdf_current_title"] = "private title"
st.session_state["pdf_current_open"] = True
st.session_state["review_created_at"] = "synthetic date"
st.session_state["pdf_student_saved_open"] = True
st.session_state["language"] = "English"
clear_review()
"""
        app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        for key in ("pdf_current_title", "pdf_current_open", "review_created_at"):
            self.assertNotIn(key, app.session_state)
        self.assertTrue(app.session_state["pdf_student_saved_open"])
        self.assertEqual(app.session_state["language"], "English")

    def test_json_export_remains_available_and_pdf_uses_all_unfiltered_criteria(self):
        script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results
from frontend.pdf_download import render_current_pdf
{CAPTURE}
with patch("streamlit.download_button", side_effect=capture):
    render_results({PAYLOAD!r}, "existing_json", "en")
    render_current_pdf("opaque-access", {PAYLOAD!r}, mode="real",
                       guidance_language="en", reviewed_at=None)
"""
        app = AppTest.from_string(script, default_timeout=15).run()
        self.assertEqual(json.loads(app.session_state["captured"]["existing_json"]["data"]), PAYLOAD)
        app.text_input[0].set_value("will match no criterion").run()
        app.button(key="pdf_current_options").click().run()
        app.text_input(key="pdf_current_title").set_value("All fictional criteria").run()
        with patch("frontend.pdf_download.current_report", return_value=b"%PDF") as generate:
            app.session_state["captured"]["pdf_current_download"]["data"]()
            self.assertEqual(generate.call_args.args[1], PAYLOAD)


if __name__ == "__main__":
    unittest.main()
