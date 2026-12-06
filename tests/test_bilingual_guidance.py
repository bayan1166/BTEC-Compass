"""Synthetic-only tests: no Gemini requests; provider behavior is mocked."""
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.evidence_mapper import map_evidence, source_excerpt
from backend.gemini_transport import SYSTEM_INSTRUCTION
from backend.pdf_parser import parse_pdf
from frontend.components import criterion_display_label
from shared.schemas import RESULT_FIELDS
from evidence_helpers import pdf, result
from test_pdf_upload_limit import generate, upload
from test_session_reset import APP

CRITERION = {"criterion_id": "USER-001",
             "criterion_description": "P1: Explain the process and discuss its limitations."}
QUOTE = "A process uses evidence."


def localized_row(language):
    row = result(CRITERION, "partial", quotes=[QUOTE], pages=[3])
    row["missing_requirements"] = (
        ["لم تُناقش حدود العملية."] if language == "ar" else ["The process limitations are not discussed."])
    row["improvement_suggestions"] = (
        ["راجع حدود الأدلة واربطها بالمعيار."] if language == "ar" else
        ["Check the limitations of your evidence against the criterion."])
    return row


class BilingualGuidanceTests(unittest.TestCase):
    def setUp(self):
        setting = patch.dict(os.environ, {"GEMINI_MODEL": "synthetic-model"})
        setting.start()
        self.addCleanup(setting.stop)

    def test_context_controls_guidance_and_keeps_all_pages_verbatim(self):
        data = pdf("Introduction only.", "", QUOTE)
        criteria = [deepcopy(CRITERION)]
        original = deepcopy(criteria)
        for language in ("ar", "en"):
            def provider(contents, config):
                sent = json.loads(contents)
                self.assertEqual(sent["preferred_guidance_language"], language)
                self.assertEqual(sent["criteria"], original)
                self.assertEqual(sent["source_pages"], parse_pdf(data))
                self.assertEqual([p["page_number"] for p in sent["source_pages"]], [1, 2, 3])
                return [localized_row(language)]
            with patch("backend.ai_analyzer.generate_review", side_effect=provider) as api:
                with real_analysis(data, criteria, consent=True, guidance_language=language):
                    rows = analyze_assignment(data, criteria)
                api.assert_called_once()
            self.assertEqual(rows, [localized_row(language)])
            self.assertEqual(rows[0]["evidence_excerpts"], [QUOTE])
            self.assertEqual(rows[0]["page_references"], [3])
            self.assertEqual(set(rows[0]), RESULT_FIELDS)
            self.assertEqual(criteria, original)
        self.assertIn("examine ALL supplied source_pages", SYSTEM_INSTRUCTION)
        self.assertIn("professional Arabic even for English criteria", SYSTEM_INSTRUCTION)

    def test_nested_language_scopes_reset_and_invalid_preferences_never_send(self):
        data = pdf(QUOTE)
        criterion = [{"criterion_id": "A", "criterion_description": "Explain process."}]
        row = result(criterion[0])
        with patch("backend.ai_analyzer.generate_review", return_value=[row]) as api:
            with real_analysis(data, criterion, consent=True, guidance_language="ar"):
                with real_analysis(data, criterion, consent=True, guidance_language="en"):
                    analyze_assignment(data, criterion)
                analyze_assignment(data, criterion)
            self.assertEqual([json.loads(c.args[0])["preferred_guidance_language"] for c in api.call_args_list],
                             ["en", "ar"])
            for invalid in ("Arabic", "fr", "", None, ["ar"]):
                with self.assertRaises(ValueError):
                    with real_analysis(data, criterion, consent=True, guidance_language=invalid):
                        analyze_assignment(data, criterion)
            self.assertEqual(api.call_count, 2)
            self.assertEqual(analyze_assignment(b"%PDF-mock", criterion)[0]["evidence_status"], "mock_only")

    def test_quotations_resolve_to_exact_source_without_translation_or_source_mutation(self):
        source = "First line.\n\nA  process uses\nevidence. Café"
        row = result(CRITERION, "partial", quotes=["A process uses evidence.", "Cafe\u0301"], pages=[3, 3])
        original = deepcopy(row)
        mapped = map_evidence([{"page_number": 3, "text": source}], [CRITERION], [row])
        self.assertEqual(mapped[0]["evidence_excerpts"], ["A  process uses\nevidence.", "Café"])
        self.assertEqual(mapped[0]["page_references"], [3, 3])
        self.assertEqual(row, original)
        for quote in ("عملية تستخدم الأدلة.", "café", "Cafe", "evidence!", ""):
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                source_excerpt(quote, source)
        self.assertEqual(source_excerpt("أَدلة", "هذه أَدلة\nأصلية"), "أَدلة")
        with self.assertRaises(ValueError):
            source_excerpt("أدلة", "هذه أَدلة")

    def test_display_codes_are_safe_and_do_not_replace_internal_ids(self):
        for description, expected in (
            ("P1: Do this", "P1 · USER-001"), ("Discuss P2 and M1", "P2 / M1 · USER-001"),
            ("D1 — تقييم", "D1 · USER-001"), ("XP1 and M1X", "USER-001"),
            ("Plain requirement", "USER-001"),
        ):
            row = {**CRITERION, "criterion_description": description}
            self.assertEqual(criterion_display_label(row), expected)
            self.assertEqual(row["criterion_id"], "USER-001")
            self.assertEqual(row["criterion_description"], description)

    def test_language_switch_keeps_results_and_consent_until_explicit_reanalysis(self):
        app = AppTest.from_string(APP).run()
        app.sidebar.radio[0].set_value("student").run()
        app.session_state["assignment_pdf"] = upload(0, content=pdf("Introduction.", "", QUOTE))
        app.text_area(key="criteria_input").set_value(CRITERION["criterion_description"]).run()
        app.radio(key="analysis_mode").set_value("real").run()
        app.checkbox(key="analysis_consent").check().run()
        def provider(contents, config):
            return [localized_row(json.loads(contents)["preferred_guidance_language"])]
        with patch("backend.ai_analyzer.generate_review", side_effect=provider) as api:
            generate(app)
            english = deepcopy(app.session_state["review_results"])
            self.assertEqual(app.session_state["review_guidance_language"], "en")
            app.sidebar.selectbox[0].set_value("العربية").run()
            self.assertFalse(app.exception)
            self.assertEqual(api.call_count, 1)
            self.assertEqual(app.session_state["review_results"], english)
            self.assertTrue(app.checkbox(key="analysis_consent").value)
            self.assertTrue(any("English" in c.value for c in app.caption))
            self.assertTrue(any("تغيير لغة الواجهة لا يرسل طلباً" in i.value for i in app.info))
            app.sidebar.radio[0].set_value("evidence").run()
            self.assertTrue(any("English" in c.value for c in app.caption))
            app.sidebar.radio[0].set_value("student").run()
            generate(app)
            self.assertFalse(app.exception)
            self.assertEqual(api.call_count, 2)
            self.assertEqual(app.session_state["review_guidance_language"], "ar")
            self.assertEqual(app.session_state["review_results"], [localized_row("ar")])
            generate(app)
            self.assertEqual(api.call_count, 2)
            app.sidebar.selectbox[0].set_value("English").run()
            self.assertEqual(api.call_count, 2)
            self.assertEqual(app.session_state["review_results"], [localized_row("ar")])
            self.assertTrue(any("العربية" in c.value for c in app.caption))
            app.checkbox(key="analysis_consent").uncheck().run()
            self.assertNotIn("review_guidance_language", app.session_state)
            self.assertNotIn("review_results", app.session_state)

    def test_real_empty_states_never_claim_mock_and_download_is_unchanged(self):
        rows = [result(CRITERION, "missing")]
        for language in ("English", "العربية"):
            script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results
st.session_state["language"] = {language!r}
original = st.download_button
def capture(label, data, **kwargs):
    st.session_state["download"] = data
    return original(label, data, **kwargs)
with patch("streamlit.download_button", capture):
    render_results({rows!r}, "language_test", "en")
"""
            app = AppTest.from_string(script).run()
            self.assertFalse(app.exception)
            visible = "\n".join(e.value for kind in (app.markdown, app.caption, app.info, app.warning) for e in kind)
            for forbidden in ("mock", "Mock", "تجريبي", "تجريبية"):
                self.assertNotIn(forbidden, visible)
            self.assertIn("P1", app.expander[0].label)
            self.assertIn("USER-001", app.expander[0].label)
            self.assertIn('dir="auto"', visible)
            self.assertIn('dir="ltr"', visible)
            self.assertEqual(json.loads(app.session_state["download"]), rows)
