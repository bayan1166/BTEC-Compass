"""Local learning guidance: synthetic criteria only, never provider requests."""
from copy import deepcopy
from html import escape
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend.command_words import detect_command_words, load_guide, MAX_CRITERION_CHARS
from backend.workflow_db import WorkflowError
from evidence_helpers import result
from test_dashboard_ui import EMPTY_STUDENT
from test_pdf_upload_limit import student_app
import test_secure_workflow as secure

ROOT = Path(__file__).resolve().parents[1]


def guide_app(language="English"):
    script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.criteria_guide import render
st.session_state.setdefault("language", {language!r})
with patch("backend.identity.current_access", return_value=(None, {{"role": "student"}})):
    render()
"""
    return AppTest.from_string(script, default_timeout=15).run()


class CommandWordDetectionTests(unittest.TestCase):
    def test_ten_entries_have_complete_parallel_bilingual_learning_content(self):
        guide = load_guide()
        self.assertEqual({e["id"] for e in guide}, {
            "describe", "identify", "explain", "compare", "analyse",
            "justify", "discuss", "demonstrate", "assess", "evaluate"})
        self.assertEqual(len(guide), 10)
        for word in guide:
            self.assertRegex(word["name"]["ar"], r"[\u0600-\u06ff]")
            self.assertEqual(len(word["checklist"]["en"]), len(word["checklist"]["ar"]))
            self.assertTrue(word["questions"]["en"] and word["questions"]["ar"])
            self.assertTrue(word["example"]["en"].startswith("Fictional practice prompt:"))
            self.assertTrue(word["contrast"]["en"] and word["contrast"]["ar"])
        self.assertEqual(json.loads((ROOT/"data/criteria.json").read_text()), [])

    def test_catalog_loads_are_independent_and_never_mutate_public_content(self):
        first = load_guide()
        first[0]["definition"]["en"] = "Changed test-only copy"
        self.assertNotEqual(load_guide()[0]["definition"]["en"], first[0]["definition"]["en"])

    def test_invalid_or_misaligned_content_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)/"guide.json"
            for content in ({}, [], [{"id": "broken"}]):
                path.write_text(json.dumps(content), encoding="utf-8")
                with patch("backend.command_words.CATALOG", path), self.assertRaises(ValueError):
                    load_guide()
            guide = load_guide()
            guide[0]["checklist"]["ar"].pop()
            path.write_text(json.dumps(guide), encoding="utf-8")
            with patch("backend.command_words.CATALOG", path), self.assertRaises(ValueError):
                load_guide()

    def test_english_whole_words_case_punctuation_and_american_spelling(self):
        for entry in load_guide():
            text = "P1: " + entry["id"].upper() + " the fictional process."
            found = detect_command_words(text)
            self.assertEqual(found["matches"], [entry["id"]])
            self.assertEqual(found["status"], "single")
        self.assertEqual(detect_command_words("Analyze the toy.")["matches"], ["analyse"])
        self.assertEqual(detect_command_words("descriptive explanation evaluation comparison")["matches"], [])

    def test_arabic_diacritics_tatweel_alef_and_conjunctions(self):
        for phrase, expected in (
            ("صِفْ اللعبة.", ["describe"]), ("حَدِّدْ السمات", ["identify"]),
            ("إشرح السبب", ["explain"]), ("فَسِّرْ السبب", ["explain"]),
            ("قَارِنْ الشكلين", ["compare"]), ("حَـلِّلْ العلاقة", ["analyse"]),
            ("بَرِّرْ اختيارك", ["justify"]), ("نَاقِشْ الآراء", ["discuss"]),
            ("أَظْهِرْ الخطوات", ["demonstrate"]), ("صِف واشرح اللعبة", ["describe", "explain"]),
        ):
            self.assertEqual(detect_command_words(phrase)["matches"], expected)

    def test_shared_translations_never_silently_choose_a_meaning(self):
        for phrase, expected in (("قيّم الفكرة", ["assess", "evaluate"]),
                                 ("وضّح العملية", ["explain", "demonstrate"])):
            detected = detect_command_words(phrase)
            self.assertEqual(detected["matches"], expected)
            self.assertEqual(detected["status"], "ambiguous")
            self.assertEqual(detected["reason"], "shared_translation")

    def test_unknown_invalid_and_over_limit_inputs_do_not_guess(self):
        for criterion in ("", "   ", "Outline the toy.", "اشرحية", None, [], 9):
            self.assertEqual(detect_command_words(criterion)["status"], "unknown")
            self.assertEqual(detect_command_words(criterion)["matches"], [])
        self.assertEqual(detect_command_words("Explain "+"x"*MAX_CRITERION_CHARS)["reason"], "too_long")

    def test_multiple_commands_are_ordered_and_deduplicated_without_a_hierarchy(self):
        self.assertEqual(detect_command_words("Evaluate, compare and evaluate.")["matches"],
                         ["evaluate", "compare"])
        self.assertEqual(detect_command_words("Analyse and analyze.")["matches"], ["analyse"])
        self.assertEqual(detect_command_words("Explain and describe.")["status"], "multiple")

    def test_negation_quoted_meta_language_and_markup_are_uncertain(self):
        for value in ("Do not explain the toy.", "Don't evaluate this.",
                      "What does the word 'Describe' mean?", "Explain <script>not trusted</script>",
                      "لا Explain هذه الخطوة"):
            original = value
            self.assertEqual(detect_command_words(value)["status"], "ambiguous")
            self.assertEqual(value, original)

    def test_detection_needs_no_credentials_or_network_and_does_not_call_analysis(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "GEMINI_MODEL": ""}), \
             patch("socket.socket.connect", side_effect=AssertionError("network")), \
             patch("socket.create_connection", side_effect=AssertionError("network")), \
             patch("backend.ai_analyzer.analyze_assignment", side_effect=AssertionError("analysis")):
            self.assertEqual(detect_command_words("Explain the fictional toy.")["matches"], ["explain"])


class CommandWordRenderingTests(unittest.TestCase):
    def test_all_ten_words_render_in_both_languages_with_integrity_warnings(self):
        for language in ("English", "العربية"):
            app = guide_app(language)
            for word in load_guide():
                app.selectbox(key="guide_word").set_value(word["id"]).run()
                self.assertFalse(app.exception)
                lang = "en" if language == "English" else "ar"
                markup = "\n".join(m.value for m in app.markdown)
                self.assertIn(escape(word["definition"][lang]), markup)
                self.assertIn(escape(word["example"][lang]), markup)
                self.assertIn(escape(word["contrast"][lang]), markup)
                self.assertEqual(len(app.checkbox), len(word["checklist"][lang]))
                self.assertTrue(app.warning)
                self.assertFalse(app.text_area)
                self.assertFalse(app.get("download_button"))

    def test_checklists_survive_word_and_language_changes_and_clear_only_the_selected_word(self):
        app = guide_app()
        app.session_state["review_results"] = [result()]
        original = deepcopy(app.session_state["review_results"])
        app.session_state["criteria_input"] = "Unchanged original criterion."
        app.session_state["analysis_consent"] = True
        app.checkbox(key="guide_check_describe_0").check().run()
        app.selectbox(key="guide_word").set_value("explain").run()
        app.checkbox(key="guide_check_explain_0").check().run()
        app.selectbox(key="guide_word").set_value("describe").run()
        self.assertTrue(app.checkbox(key="guide_check_describe_0").value)
        app.session_state["language"] = "العربية"
        app.run()
        self.assertTrue(app.checkbox(key="guide_check_describe_0").value)
        app.button(key="guide_clear_describe").click().run()
        self.assertFalse(app.checkbox(key="guide_check_describe_0").value)
        app.selectbox(key="guide_word").set_value("explain").run()
        self.assertTrue(app.checkbox(key="guide_check_explain_0").value)
        self.assertEqual(app.session_state["review_results"], original)
        self.assertEqual(app.session_state["criteria_input"], "Unchanged original criterion.")
        self.assertTrue(app.session_state["analysis_consent"])

    def test_two_sessions_do_not_share_reflections(self):
        first, second = guide_app(), guide_app()
        first.checkbox(key="guide_check_describe_0").check().run()
        second.run()
        self.assertTrue(first.checkbox(key="guide_check_describe_0").value)
        self.assertFalse(second.checkbox(key="guide_check_describe_0").value)

    def test_confirmed_session_reset_clears_learning_reflections_without_logging_out(self):
        script = """
import streamlit as st
from frontend.components import reset_session
st.session_state["guide_check_describe_0"] = True
st.session_state["guide_check_explain_1"] = True
st.session_state["guide_word"] = "explain"
st.session_state["criteria_learning_selection"] = 2
st.session_state["_app_session"] = "synthetic-capability-not-a-real-session"
reset_session()
"""
        app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        for key in ("guide_check_describe_0", "guide_check_explain_1",
                    "guide_word", "criteria_learning_selection"):
            self.assertNotIn(key, app.session_state)
        self.assertEqual(app.session_state["_app_session"], "synthetic-capability-not-a-real-session")

    def test_guide_ui_makes_no_external_or_analysis_requests(self):
        with patch("socket.socket.connect", side_effect=AssertionError("network")), \
             patch("socket.create_connection", side_effect=AssertionError("network")), \
             patch("backend.ai_analyzer.analyze_assignment", side_effect=AssertionError("analysis")):
            app = guide_app()
            app.checkbox(key="guide_check_describe_0").check().run()
            self.assertFalse(app.exception)

    def test_unavailable_guide_is_safe_and_cannot_be_mistaken_for_official_rules(self):
        with patch("frontend.criteria_guide.load_guide", side_effect=ValueError("synthetic")):
            app = guide_app()
        self.assertFalse(app.exception)
        self.assertFalse(app.selectbox)
        self.assertTrue(app.warning)
        self.assertTrue(any("Guide unavailable" in m.value for m in app.markdown))

    def test_teacher_criteria_input_is_verbatim_with_ambiguous_and_unknown_help(self):
        original = "  قيّم اللعبة <script>not executable</script>  \nOutline a fictional cloud."
        for language in ("English", "العربية"):
            app = student_app(language)
            app.text_area(key="criteria_input").set_value(original).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.text_area(key="criteria_input").value, original)
            markup = "\n".join(m.value for m in app.markdown)
            self.assertIn(escape(original.splitlines()[0]), markup)
            self.assertNotIn("<script>", markup)
            self.assertTrue(app.warning)
            app.selectbox(key="criteria_learning_selection").set_value(1).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.info)
            self.assertEqual(app.text_area(key="criteria_input").value, original)

    def test_result_help_preserves_original_text_and_seven_field_export(self):
        fixture = [result({"criterion_id": "LOCAL", "criterion_description": "  Explain <b>fiction</b>  "})]
        script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results
original = st.download_button
def capture(label, data, **kwargs):
    st.session_state["captured"] = data
    return original(label, data, **kwargs)
with patch("streamlit.download_button", capture):
    render_results({fixture!r}, "guide_export")
"""
        app = AppTest.from_string(script, default_timeout=15).run()
        self.assertFalse(app.exception)
        self.assertEqual(json.loads(app.session_state["captured"]), fixture)
        markup = "\n".join(m.value for m in app.markdown)
        self.assertIn(escape(fixture[0]["criterion_description"]), markup)
        self.assertTrue(any("Possible command-word matches" in c.value for c in app.caption))

    def test_dashboard_link_sidebar_route_and_student_work_survive_guide_navigation(self):
        with patch("streamlit.user", SimpleNamespace(is_logged_in=True)), \
             patch("backend.identity.current_access", return_value=(None, {"role": "student", "id": "synthetic"})), \
             patch("backend.dashboard.student_overview", return_value=EMPTY_STUDENT):
            app = AppTest.from_file(str(ROOT/"app.py"), default_timeout=15).run()
            app.button(key="sdash_criteria_guide").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.radio(key="compass_navigation").value, "criteria_guide")
            app.button(key="guide_nav_review").click().run()
            app.text_area(key="criteria_input").set_value("Explain the original process.").run()
            app.radio(key="compass_navigation").set_value("criteria_guide").run()
            app.button(key="guide_nav_review").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.text_area(key="criteria_input").value, "Explain the original process.")


class CommandGuidePermissionsTests(unittest.TestCase):
    setUp = secure.WorkflowMatrix.setUp
    tearDown = secure.WorkflowMatrix.tearDown
    principal = secure.WorkflowMatrix.principal

    def native_app(self, identity):
        script = f"""
import streamlit as st
from unittest.mock import patch
from backend.identity import Identity
from frontend.criteria_guide import render
native = Identity(**st.session_state.get("_test_identity", {identity.__dict__!r}))
with patch("backend.identity.verified_identity", return_value=native):
    render()
"""
        return AppTest.from_string(script, default_timeout=15).run()

    def test_live_role_and_logged_out_checks_deny_guide_access(self):
        teacher = self.native_app(self.t1.identity)
        self.assertFalse(teacher.exception)
        self.assertTrue(teacher.error)
        self.assertFalse(teacher.selectbox)
        with patch("backend.identity.verified_identity", side_effect=WorkflowError("signin")):
            app = AppTest.from_string(
                "from frontend.criteria_guide import render\nrender()", default_timeout=15,
            ).run()
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertFalse(app.selectbox)

    def test_native_identity_switch_clears_reflections_and_existing_private_work(self):
        app = self.native_app(self.s1.identity)
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        app.checkbox(key="guide_check_describe_0").check().run()
        app.session_state["review_results"] = [result()]
        app.session_state["analysis_consent"] = True
        app.session_state["_test_identity"] = self.s2.identity.__dict__
        app.run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertFalse(app.checkbox(key="guide_check_describe_0").value)
        self.assertNotIn("review_results", app.session_state)
        self.assertNotIn("analysis_consent", app.session_state)
