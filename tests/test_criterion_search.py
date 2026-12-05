"""Focused navigation checks; run with python -m unittest discover -s tests."""
from copy import deepcopy
from html import escape
import json
import unittest

from streamlit.testing.v1 import AppTest

from frontend.components import matching_criteria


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


def review_app(language: str = "English") -> AppTest:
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
    render_results({review_fixture()!r}, "test_download")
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
