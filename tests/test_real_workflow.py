"""Focused bilingual Streamlit checks; all model calls are synthetic mocks."""
import json
import os
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend.ai_analyzer import analyze_assignment
from backend.errors import failure
from evidence_helpers import pdf, result
from test_pdf_upload_limit import student_app, upload, generate
from test_session_reset import APP


UI_CRITERION = {"criterion_id": "USER-001", "criterion_description": "Explain the process."}


def prepared(language="English"):
    app = student_app(language)
    data = pdf("A process uses evidence.")
    app.session_state["assignment_pdf"] = upload(0, content=data)
    app.text_area(key="criteria_input").set_value(UI_CRITERION["criterion_description"]).run()
    app.radio(key="analysis_mode").set_value("real").run()
    return app


class RealWorkflowTests(unittest.TestCase):
    def setUp(self):
        config = patch.dict(os.environ, {"GEMINI_MODEL": "synthetic-model"})
        config.start()
        self.addCleanup(config.stop)

    def test_bilingual_disclosure_consent_results_dedup_and_revocation(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language), \
                 patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
                app = prepared(language)
                self.assertFalse(app.checkbox(key="analysis_consent").value)
                info = "\n".join(i.value for i in app.info)
                for phrase in (("Google Gemini", "page numbers", "criteria", "not sent", "confidential")
                               if language == "English" else
                               ("Google Gemini", "الصفحات", "المعايير", "لا يُرسل", "سرية")):
                    self.assertIn(phrase, info)
                generate(app)
                provider.assert_not_called()
                self.assertTrue(app.error)
                app.checkbox(key="analysis_consent").check().run()
                provider.assert_not_called()
                generate(app)
                self.assertFalse(app.exception)
                self.assertFalse(app.error)
                self.assertEqual(app.session_state["review_results"], [result(UI_CRITERION)])
                self.assertEqual(provider.call_count, 1)
                self.assertIn("AI" if language == "English" else "بالذكاء", "\n".join(w.value for w in app.warning))
                self.assertFalse(any("MOCK RESULTS" in w.value for w in app.warning))
                generate(app)
                app.run()
                self.assertEqual(provider.call_count, 1)
                app.checkbox(key="analysis_consent").uncheck().run()
                self.assertNotIn("review_results", app.session_state)
                generate(app)
                self.assertEqual(provider.call_count, 1)
                app.checkbox(key="analysis_consent").check().run()
                app.text_area(key="criteria_input").set_value("Changed requirement").run()
                self.assertFalse(app.checkbox(key="analysis_consent").value)
                self.assertNotIn("review_results", app.session_state)

    def test_upload_mode_config_and_reset_revoke_consent(self):
        for change in ("upload", "mode", "configuration", "reset"):
            with self.subTest(change=change), \
                 patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
                app = prepared()
                app.checkbox(key="analysis_consent").check().run()
                generate(app)
                if change == "upload":
                    app.get("file_uploader")[0].set_value(
                        ("replacement.pdf", pdf("Changed PDF."), "application/pdf")).run()
                elif change == "mode":
                    app.radio(key="analysis_mode").set_value("mock").run()
                    app.radio(key="analysis_mode").set_value("real").run()
                elif change == "configuration":
                    with patch.dict(os.environ, {"GEMINI_MODEL": "new-model"}):
                        app.run()
                else:
                    app.button(key="request_session_reset").click().run()
                    app.button(key="confirm_session_reset").click().run()
                    app.radio(key="analysis_mode").set_value("real").run()
                self.assertFalse(app.exception)
                self.assertFalse(app.checkbox(key="analysis_consent").value)
                self.assertNotIn("review_results", app.session_state)
                self.assertEqual(provider.call_count, 1)

    def test_provider_error_has_no_mock_fallback_and_deliberate_retry(self):
        for code in ("credentials", "rate", "timeout", "response", "service"):
            with self.subTest(code=code):
                app = prepared()
                app.checkbox(key="analysis_consent").check().run()
                with patch("backend.ai_analyzer.generate_review", side_effect=failure(code)) as provider:
                    generate(app)
                    self.assertFalse(app.exception)
                    self.assertNotIn("review_results", app.session_state)
                    self.assertIn(failure(code).english, app.error[0].value)
                    app.run()
                    self.assertEqual(provider.call_count, 1)
                with patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
                    generate(app)
                    provider.assert_called_once()
                    self.assertIn("review_results", app.session_state)

    def test_interrupted_request_is_not_automatically_repeated(self):
        app = prepared()
        app.checkbox(key="analysis_consent").check().run()
        app.session_state["analysis_pending"] = app.session_state["consent_context"]
        with patch("backend.ai_analyzer.generate_review") as provider:
            generate(app)
            self.assertFalse(app.exception)
            provider.assert_not_called()
            self.assertTrue(app.warning)

    def test_renderer_navigation_retains_real_mode_and_consent_but_config_change_clears(self):
        app = AppTest.from_string(APP).run()
        app.sidebar.radio[0].set_value("student").run()
        app.session_state["assignment_pdf"] = upload(0, content=pdf("A process uses evidence."))
        app.text_area(key="criteria_input").set_value(UI_CRITERION["criterion_description"]).run()
        app.radio(key="analysis_mode").set_value("real").run()
        app.checkbox(key="analysis_consent").check().run()
        with patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
            generate(app)
            app.sidebar.radio[0].set_value("evidence").run()
            self.assertFalse(app.exception)
            self.assertFalse(any("MOCK RESULTS" in w.value for w in app.warning))
            app.sidebar.radio[0].set_value("student").run()
            self.assertTrue(app.checkbox(key="analysis_consent").value)
            self.assertEqual(app.radio(key="analysis_mode").value, "real")
            generate(app)
            provider.assert_called_once()
            app.sidebar.radio[0].set_value("evidence").run()
            with patch.dict(os.environ, {"BTEC_MAX_PAGES": "4"}):
                app.run()
                self.assertNotIn("review_results", app.session_state)

    def test_real_renderer_download_is_original_payload_in_both_languages(self):
        rows = [result(UI_CRITERION, "evidence_found"),
                result({"criterion_id": "B", "criterion_description": "معيار آخر"}, "not_reviewed")]
        for language in ("English", "العربية"):
            script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results
st.session_state["language"] = {language!r}
original = st.download_button
def capture(label, data, **kwargs):
    st.session_state["download"] = (label, data, kwargs["file_name"])
    return original(label, data, **kwargs)
with patch("streamlit.download_button", capture):
    render_results({rows!r}, "real_download")
"""
            app = AppTest.from_string(script).run()
            self.assertFalse(app.exception)
            label, payload, filename = app.session_state["download"]
            self.assertEqual(json.loads(payload), rows)
            self.assertIn("ai-evidence-review", filename)
            self.assertNotIn("mock", label.lower())
            markup = "\n".join(m.value for m in app.markdown)
            self.assertIn("Unable to assess" if language == "English" else "تعذّر التقييم", markup)

    def test_offline_workflow_remains_zero_network(self):
        app = student_app()
        app.session_state["assignment_pdf"] = upload(0, content=pdf("Synthetic offline review."))
        app.text_area(key="criteria_input").set_value("A criterion").run()
        # AppTest needs a local socketpair for its event loop, but never a
        # connection. Block connections rather than socket construction.
        with patch("socket.socket.connect", side_effect=AssertionError("network forbidden")), \
             patch("socket.create_connection", side_effect=AssertionError("network forbidden")), \
             patch("frontend.student.analyze_assignment", wraps=analyze_assignment) as analyzer, \
             patch("backend.ai_analyzer.generate_review", side_effect=AssertionError("provider forbidden")):
            generate(app)
            analyzer.assert_called_once()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["review_results"][0]["evidence_status"], "mock_only")
