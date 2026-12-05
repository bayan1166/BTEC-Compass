"""Bounded renderer checks in both languages, without a browser or real uploads."""
from copy import deepcopy
import json
import unittest

from streamlit.testing.v1 import AppTest

from benchmark_evidence_map import large_review


def paging_app(language="English", size=61):
    script = f"""
import streamlit as st
from unittest.mock import patch
from frontend.components import render_results
if "language" not in st.session_state:
    st.session_state["language"] = {language!r}
if "payload" not in st.session_state:
    st.session_state["payload"] = {large_review(size)!r}
original_download = st.download_button
def capture_download(label, data, **kwargs):
    st.session_state["downloaded_json"] = data
    return original_download(label, data, **kwargs)
with patch("streamlit.download_button", capture_download):
    render_results(st.session_state["payload"], "paging_test")
"""
    return AppTest.from_string(script).run()


class EvidencePagingTests(unittest.TestCase):
    def assert_page(self, app, indices, language="English", total=61):
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), len(indices))
        overview = "\n".join(m.value for m in app.tabs[0].markdown)
        self.assertEqual(overview.count("<tr><td>"), len(indices))
        position = -1
        for expander, index in zip(app.expander, indices):
            word = "المعيار" if language == "العربية" else "Criterion"
            self.assertIn(f"{word} {index} ·", expander.label)
            marker = f"USER-{index:04d}"
            self.assertIn(marker, expander.label)
            self.assertGreater(overview.index(marker), position)
            position = overview.index(marker)
        self.assertEqual(json.loads(app.session_state["downloaded_json"]), large_review(total))
        markup = "\n".join(m.value for m in app.markdown)
        self.assertIn(f"<strong>{total}</strong>", markup)

    def test_both_languages_navigate_same_slice_and_boundaries(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = paging_app(language)
                self.assert_page(app, range(1, 26), language)
                self.assertTrue(app.button(key="paging_test_evidence_page_previous").disabled)
                self.assertIn(
                    "صفحة" if language == "العربية" else "page", app.number_input[0].label
                )
                app.button(key="paging_test_evidence_page_next").click().run()
                self.assert_page(app, range(26, 51), language)
                app.number_input[0].set_value(3).run()
                self.assert_page(app, range(51, 62), language)
                self.assertTrue(app.button(key="paging_test_evidence_page_next").disabled)
                app.button(key="paging_test_evidence_page_previous").click().run()
                self.assert_page(app, range(26, 51), language)
                markup = "\n".join(m.value for m in app.markdown)
                self.assertIn("26–50", markup)
                self.assertIn(
                    "ليست تغطية للأدلة" if language == "العربية" else "not evidence coverage", markup
                )

    def test_searches_full_review_and_resets_page_for_query_changes(self):
        app = paging_app()
        app.number_input[0].set_value(3).run()
        app.text_input[0].set_value("USER-0060").run()
        self.assert_page(app, [60])
        self.assertEqual(len(app.number_input), 0)
        app.text_input[0].set_value("not present").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 0)
        self.assertIn("No matching criteria", app.tabs[0].markdown[0].value)
        self.assertEqual(len(json.loads(app.session_state["downloaded_json"])), 61)
        app.button[0].click().run()
        self.assert_page(app, range(1, 26))
        app.number_input[0].set_value(2).run()
        app.text_input[0].set_value("تحليل الأدلة").run()
        self.assert_page(app, range(1, 26))
        self.assertEqual(app.number_input[0].value, 1)

    def test_filtered_pages_keep_nonconsecutive_original_indices(self):
        app = paging_app(size=120)
        payload = deepcopy(large_review(120))
        for index, result in enumerate(payload, 1):
            result["criterion_description"] = "match" if index % 2 == 0 else "other"
        app.session_state["payload"] = payload
        app.run()
        app.text_input[0].set_value("match").run()
        app.number_input[0].set_value(2).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 25)
        self.assertIn("Criterion 52 ·", app.expander[0].label)
        self.assertIn("Criterion 100 ·", app.expander[-1].label)
        self.assertEqual(json.loads(app.session_state["downloaded_json"]), payload)
        self.assertEqual(app.session_state["payload"], payload)

    def test_nested_scope_searches_all_pages_and_resets_page_on_scope_change(self):
        payload = large_review(61)
        for index, result in enumerate(payload, 1):
            result["criterion_description"] = "needle" if index % 2 == 0 else "other"
            result["evidence_excerpts"] = ["needle excerpt", "another needle"]
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = paging_app(language)
                app.session_state["payload"] = deepcopy(payload)
                app.run()
                app.text_input[0].set_value("needle").run()
                app.number_input[0].set_value(2).run()
                self.assertEqual(len(app.expander), 5)
                self.assertIn("USER-0052", app.expander[0].label)
                app.checkbox[0].check().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.number_input[0].value, 1)
                self.assertEqual(len(app.expander), 25)
                self.assertIn("USER-0001", app.expander[0].label)
                app.number_input[0].set_value(3).run()
                self.assertEqual(len(app.expander), 11)
                self.assertIn("USER-0061", app.expander[-1].label)
                overview = app.tabs[0].markdown[0].value
                self.assertEqual(overview.count("<tr><td>"), 11)
                self.assertIn("مقتطفات الأدلة" if language == "العربية"
                              else "Evidence excerpts", overview)
                self.assertEqual(json.loads(app.session_state["downloaded_json"]), payload)
                app.checkbox[0].uncheck().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.number_input[0].value, 1)
                self.assertEqual(len(app.expander), 25)
                self.assertIn("USER-0002", app.expander[0].label)
                self.assertEqual(app.session_state["payload"], payload)

    def test_new_payload_resets_page_even_with_same_size(self):
        app = paging_app()
        app.number_input[0].set_value(3).run()
        changed = large_review(61)
        changed[0]["criterion_description"] = "New review"
        app.session_state["payload"] = changed
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.number_input[0].value, 1)
        app.number_input[0].set_value(3).run()
        app.session_state["payload"] = large_review(2)
        app.run()
        self.assert_page(app, [1, 2], total=2)
        self.assertEqual(len(app.number_input), 0)

    def test_page_size_boundary_and_invalid_payload(self):
        for size in (1, 25, 26, 300):
            app = paging_app(size=size)
            self.assert_page(app, range(1, min(size, 25) + 1), total=size)
            self.assertEqual(len(app.number_input), int(size > 25))
        app.session_state["payload"] = [{"criterion_id": "invalid"}]
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.error), 1)
        self.assertEqual(len(app.expander), 0)
        self.assertEqual(len(app.get("download_button")), 0)

    def test_language_change_preserves_current_page(self):
        app = paging_app()
        app.number_input[0].set_value(2).run()
        app.session_state["language"] = "العربية"
        app.run()
        self.assert_page(app, range(26, 51), "العربية")

    def test_input_order_and_whole_payload_summary_survive_paging(self):
        app = paging_app()
        payload = list(reversed(large_review(61)))
        for result in payload:
            result["evidence_status"] = "evidence_found"
        payload[-1]["evidence_status"] = "missing"
        app.session_state["payload"] = payload
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Criterion 1 ·", app.expander[0].label)
        self.assertIn("USER-0061", app.expander[0].label)
        markup = "\n".join(m.value for m in app.markdown)
        self.assertIn("<strong>60</strong>", markup)
        self.assertIn("<strong>1</strong>", markup)
        self.assertEqual(json.loads(app.session_state["downloaded_json"]), payload)
        # A real unable-to-assess item is counted separately, never as missing.
        payload[-1]["evidence_status"] = "not_reviewed"
        app.session_state["payload"] = payload
        app.run()
        markup = "\n".join(m.value for m in app.markdown)
        self.assertEqual(markup.count("<strong>—</strong>"), 0)
        self.assertIn("<strong>60</strong>", markup)
        self.assertIn("<strong>1</strong>", markup)
        self.assertEqual(json.loads(app.session_state["downloaded_json"]), payload)


if __name__ == "__main__":
    unittest.main()
