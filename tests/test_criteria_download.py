"""Criteria exports are verbatim UTF-8 and disappear with their session input."""
import json
import unittest

from streamlit.proto.Common_pb2 import FileURLs
from streamlit.runtime.uploaded_file_manager import UploadedFile, UploadedFileRec
from pdf_fixtures import valid_pdf
from streamlit.testing.v1 import AppTest


APP = """
import streamlit as st
from unittest.mock import patch
from frontend import student
from ui_harness import renderer_identity

st.session_state["language"] = st.selectbox("Language", ["English", "العربية"])
# Capture real widget arguments without keeping exports from earlier renders.
st.session_state["downloads"] = {}
original_download = st.download_button
def capture_download(label, data, **kwargs):
    data = data() if callable(data) else data
    st.session_state["downloads"][kwargs["key"]] = {"label": label, "data": data, **kwargs}
    return original_download(label, data, **kwargs)
with renderer_identity(), patch("streamlit.download_button", capture_download):
    student.render()
"""


class CriteriaDownloadTests(unittest.TestCase):
    def app(self, language):
        app = AppTest.from_string(APP).run()
        app.selectbox[0].set_value(language).run()
        self.assertFalse(app.exception)
        return app

    def test_empty_and_whitespace_have_no_download(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = self.app(language)
                for value in ("", " \n\t\n "):
                    app.text_area(key="criteria_input").set_value(value).run()
                    self.assertFalse(app.exception)
                    self.assertFalse(app.get("download_button"))
                    self.assertEqual(app.session_state["downloads"], {})

    def test_export_preserves_text_and_updates_without_a_pdf_or_review(self):
        raw = "  Second criterion\r\n\nالمِعيار الأول — **نص**\r\nSecond criterion  \n"
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = self.app(language)
                for value in (raw, "معيار جديد\n  New criterion  "):
                    app.text_area(key="criteria_input").set_value(value).run()
                    self.assertFalse(app.exception)
                    export = app.session_state["downloads"]["student_criteria_download"]
                    self.assertEqual(export["data"], value.encode("utf-8"))
                    self.assertEqual(export["data"].decode("utf-8"), value)
                    self.assertEqual(export["file_name"], "btec-compass-criteria.txt")
                    self.assertEqual(export["mime"], "text/plain; charset=utf-8")
                    self.assertEqual(export["on_click"], "ignore")
                    self.assertEqual(export["label"], (
                        "Download entered criteria (.txt)" if language == "English"
                        else "تنزيل المعايير المُدخلة (.txt)"
                    ))
                    self.assertNotIn("review_results", app.session_state)
                captions = "\n".join(c.value for c in app.caption)
                self.assertIn(
                    "remain on your device after Reset session" if language == "English"
                    else "تبقى الملفات المُنزَّلة على جهازك بعد إعادة ضبط الجلسة",
                    captions,
                )
                app.text_area(key="criteria_input").set_value("").run()
                self.assertFalse(app.get("download_button"))

    def test_cancel_preserves_download_and_confirm_reset_removes_it(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = self.app(language)
                raw = "Criterion one\nمعيار ثانٍ"
                app.text_area(key="criteria_input").set_value(raw).run()
                app.button(key="request_session_reset").click().run()
                self.assertIn("student_criteria_download", app.session_state["downloads"])
                app.button(key="cancel_session_reset").click().run()
                self.assertEqual(
                    app.session_state["downloads"]["student_criteria_download"]["data"],
                    raw.encode("utf-8"),
                )
                app.button(key="request_session_reset").click().run()
                app.button(key="confirm_session_reset").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.text_area(key="criteria_input").value, "")
                self.assertFalse(app.get("download_button"))
                self.assertEqual(app.session_state["downloads"], {})
                app.run()
                self.assertFalse(app.get("download_button"))

    def test_criteria_export_does_not_change_review_download(self):
        app = self.app("English")
        raw = "Criterion one\nمعيار ثانٍ"
        app.session_state["assignment_pdf"] = UploadedFile(
            UploadedFileRec("criteria-export-test", "assignment.pdf", "application/pdf", valid_pdf()),
            FileURLs(),
        )
        app.text_area(key="criteria_input").set_value(raw).run()
        next(b for b in app.button if b.proto.type == "primary").click().run()
        self.assertFalse(app.exception)
        downloads = app.session_state["downloads"]
        self.assertEqual(len(downloads), 2)
        self.assertEqual(downloads["student_criteria_download"]["data"], raw.encode("utf-8"))
        payload = json.loads(downloads["student_download"]["data"])
        self.assertEqual(payload, app.session_state["review_results"])
        self.assertTrue(all(len(result) == 7 for result in payload))


if __name__ == "__main__":
    unittest.main()
