"""Focused navigation checks; run with python -m unittest discover -s tests."""
from copy import deepcopy
from html import escape
import json
import unittest

from streamlit.testing.v1 import AppTest

from frontend.components import matching_criteria, matching_fields


def review_fixture() -> list[dict]:
    return [
        {
            "criterion_id": f"USER-{index:03d}",
            "criterion_description": description,
            "evidence_status": "mock_only",
            "evidence_excerpts": [],
            "page_references": [],
            "missing_requirements": [],
            "improvement_suggestions": [],
        }
        for index, description in enumerate(
            ["  **Plan** <script> & scope  ", "تحليل الأدلة Mixed CASE", "Repeated", "Repeated"], 1
        )
    ]


def nested_fixture() -> list[dict]:
    results = review_fixture()
    results[1].update(
        evidence_excerpts=["  **Needle** <script> & دليل  ", "Another NEEDLE excerpt"],
        page_references=[17, 217],
        missing_requirements=["Needle requirement", "متطلب ناقص"],
        improvement_suggestions=["Improve the needle", "اقتراح للتحسين"],
    )
    return results


def review_app(language: str = "English", results: list[dict] | None = None) -> AppTest:
    # Capture the actual download argument as well as rendering the real widget.
    script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results

st.session_state["language"] = {language!r}
original_download = st.download_button
def capture_download(label, data, **kwargs):
    st.session_state["downloaded_json"] = data
    return original_download(label, data, **kwargs)
with patch("streamlit.download_button", capture_download):
    render_results({(results if results is not None else review_fixture())!r}, "test_download")
"""
    return AppTest.from_string(script).run()


class CriterionSearchTests(unittest.TestCase):
    def test_literal_search_preserves_original_objects_order_and_text(self):
        results = review_fixture()
        original = deepcopy(results)
        self.assertEqual(matching_criteria(results, "  "), list(enumerate(results, 1)))
        self.assertEqual([i for i, _ in matching_criteria(results, "USER-00")], [1, 2, 3, 4])
        self.assertEqual([i for i, _ in matching_criteria(results, "repeated")], [3, 4])
        self.assertIs(matching_criteria(results, "**Plan**")[0][1], results[0])
        self.assertEqual(matching_criteria(results, ".*"), [])
        self.assertEqual(results, original)

    def test_arabic_and_case_insensitive_search(self):
        results = review_fixture()
        for query in ("الأدلة", "mixed case", "  user-002  "):
            with self.subTest(query=query):
                self.assertEqual(matching_criteria(results, query), [(2, results[1])])

    def test_long_map_keeps_original_numbering(self):
        results = [
            dict(review_fixture()[0], criterion_id=f"USER-{index:03d}")
            for index in range(1, 301)
        ]
        self.assertEqual(matching_criteria(results, "USER-299"), [(299, results[298])])

    def test_nested_scope_is_opt_in_and_never_duplicates_rows(self):
        results = nested_fixture()
        original = deepcopy(results)
        for query, fields in (
            ("  nEEdLe  ", ["evidence_excerpts", "missing_requirements", "improvement_suggestions"]),
            ("17", ["page_references"]),
            ("دليل", ["evidence_excerpts"]),
            ("ناقص", ["missing_requirements"]),
            ("للتحسين", ["improvement_suggestions"]),
        ):
            with self.subTest(query=query):
                self.assertEqual(matching_criteria(results, query), [])
                self.assertEqual(matching_criteria(results, query, True), [(2, results[1])])
                self.assertEqual(matching_fields(results[1], query, True), fields)
                self.assertIs(matching_criteria(results, query, True)[0][1], results[1])
        self.assertEqual(matching_criteria(results, " ", True), list(enumerate(results, 1)))
        self.assertEqual(matching_fields(results[1], " ", True), [])
        self.assertEqual(matching_criteria(results, "mock_only", True), [])
        self.assertEqual(matching_criteria(results, ".*", True), [])
        self.assertEqual(results, original)

    def test_original_and_nested_matches_share_one_row(self):
        results = nested_fixture()
        results[1]["criterion_description"] = "Needle description"
        results[1]["criterion_id"] = "NEEDLE-ID"
        self.assertEqual(matching_criteria(results, "needle", True), [(2, results[1])])
        self.assertEqual(matching_fields(results[1], "needle", True), [
            "criterion_id", "criterion_description", "evidence_excerpts",
            "missing_requirements", "improvement_suggestions",
        ])

    def test_nested_scope_labels_tabs_counts_reset_and_export_in_both_languages(self):
        results = nested_fixture()
        for language, heading, labels, count, criterion in (
            ("English", "Matched fields", ["Evidence excerpts", "Missing requirements",
                                         "Improvement suggestions"], "1 of 4", "Criterion 2"),
            ("العربية", "الحقول المطابقة", ["مقتطفات الأدلة", "المتطلبات الناقصة",
                                           "اقتراحات التحسين"], "عرض 1 من 4", "المعيار 2"),
        ):
            with self.subTest(language=language):
                app = review_app(language, results)
                self.assertFalse(app.checkbox[0].value)
                app.text_input[0].set_value("needle").run()
                self.assertEqual(len(app.expander), 0)
                app.checkbox[0].check().run()
                self.assertEqual(list(app.exception), [])
                self.assertEqual(len(app.expander), 1)
                self.assertIn(criterion, app.expander[0].label)
                overview = app.tabs[0].markdown[0].value
                self.assertEqual(overview.count("USER-002"), 1)
                self.assertIn(heading, overview)
                for label in labels:
                    self.assertIn(label, overview)
                    self.assertTrue(any(label in c.value for c in app.tabs[1].caption))
                markup = "\n".join(m.value for m in app.markdown)
                self.assertIn(count, markup)
                self.assertIn(escape(results[1]["evidence_excerpts"][0]), markup)
                self.assertNotIn("<script>", markup)
                self.assertIn('dir="auto"', markup)
                self.assertIn('dir="ltr"', markup)
                self.assertTrue(app.warning)
                self.assertEqual(json.loads(app.session_state["downloaded_json"]), results)
                app.text_input[0].set_value("217").run()
                self.assertEqual(len(app.expander), 1)
                self.assertIn("Page references" if language == "English" else "مراجع الصفحات",
                              app.tabs[0].markdown[0].value)
                app.checkbox[0].uncheck().run()
                self.assertEqual(len(app.expander), 0)
                app.button[0].click().run()
                self.assertEqual(app.text_input[0].value, "")
                self.assertEqual(len(app.expander), 4)
                self.assertEqual(json.loads(app.session_state["downloaded_json"]), results)

    def assert_clean(self, app):
        self.assertEqual(list(app.exception), [])
        self.assertEqual(json.loads(app.session_state["downloaded_json"]), review_fixture())

    def test_overview_details_counts_and_download_stay_consistent(self):
        app = review_app()
        app.text_input[0].set_value("user-002").run()
        self.assert_clean(app)
        self.assertEqual(len(app.expander), 1)
        self.assertIn("Criterion 2", app.expander[0].label)
        markup = "\n".join(item.value for item in app.markdown)
        self.assertIn("Navigation only: 1 of 4 criteria shown", markup)
        self.assertIn('aria-live="polite"', markup)
        self.assertIn("تحليل الأدلة Mixed CASE", app.tabs[0].markdown[0].value)
        self.assertNotIn("USER-001", app.tabs[0].markdown[0].value)
        self.assertIn("<strong>4</strong>", markup)  # full-map total remains unchanged
        self.assertIn("placeholders are never counted as findings", "\n".join(c.value for c in app.caption))

    def test_empty_matches_keep_download_and_reset_available(self):
        app = review_app()
        app.text_input[0].set_value("no such criterion").run()
        self.assert_clean(app)
        self.assertEqual(len(app.expander), 0)
        for tab in app.tabs:
            self.assertIn('role="status"', tab.markdown[0].value)
            self.assertIn("No matching criteria", tab.markdown[0].value)
        self.assertIn("0 of 4 criteria shown", "\n".join(m.value for m in app.markdown))
        app.button[0].click().run()
        self.assert_clean(app)
        self.assertEqual(app.text_input[0].value, "")
        self.assertEqual(len(app.expander), 4)
        self.assertTrue(app.button[0].disabled)

    def test_arabic_labels_reset_and_source_is_verbatim(self):
        app = review_app("العربية")
        self.assertIn("المعرّف المحلي", app.text_input[0].label)
        app.text_input[0].set_value("الأدلة").run()
        self.assert_clean(app)
        self.assertIn("المعيار 2", app.expander[0].label)
        self.assertIn("عرض 1 من 4", "\n".join(m.value for m in app.markdown))
        self.assertIn("تحليل الأدلة Mixed CASE", app.tabs[0].markdown[0].value)
        self.assertEqual(app.button[0].label, "إعادة ضبط البحث")
        app.text_input[0].set_value("غير موجود").run()
        self.assertIn("لا توجد معايير مطابقة", app.tabs[0].markdown[0].value)
        app.button[0].click().run()
        self.assert_clean(app)
        self.assertEqual(len(app.expander), 4)

    def test_search_never_renders_source_as_markup(self):
        app = review_app()
        app.text_input[0].set_value("<script>").run()
        self.assert_clean(app)
        overview = app.tabs[0].markdown[0].value
        self.assertIn(escape(review_fixture()[0]["criterion_description"]), overview)
        self.assertNotIn("<script>", overview)


if __name__ == "__main__":
    unittest.main()
