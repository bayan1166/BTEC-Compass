"""Bilingual dashboard renderer/navigation tests; no auth bypass in production."""
from html import escape
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend.evidence_progress import review_summary, compare_snapshots
from test_dashboard_services import snapshot
from evidence_helpers import result


EMPTY_STUDENT = dict(total_saved=0, shared_reviews=0, received_feedback=0,
                     recent_reviews=[], recent_feedback=[])
EMPTY_TEACHER = dict(authorized_submissions=0, pending_feedback=0,
                     returned_feedback=0, recent_submissions=[])
EMPTY_PROGRESS = dict(total=0, reviews=[], options=[])


def rendered(screen, language="English", data=None, rows=None):
    role = "teacher" if screen == "teacher" else "student"
    function = {"student": "student_overview", "teacher": "teacher_overview",
                "progress": "student_progress"}[screen]
    default = {"student": EMPTY_STUDENT, "teacher": EMPTY_TEACHER,
               "progress": EMPTY_PROGRESS}[screen]
    script = f"""
from unittest.mock import patch
import streamlit as st
from backend.evidence_progress import compare_snapshots
from frontend import dashboards, progress
st.session_state["language"] = {language!r}
def compare(access, a, b, *, same_assignment=False):
    rows = st.session_state["comparison_rows"]
    return compare_snapshots(rows[a], rows[b], same_assignment=same_assignment)
with patch("backend.identity.current_access", return_value=(None, {{"role": {role!r}}})), \\
     patch("backend.dashboard.{function}", return_value=st.session_state.get("fixture", {default!r})), \\
     patch("backend.dashboard.compare_reviews", side_effect=compare):
    {{"student": dashboards.render_student, "teacher": dashboards.render_teacher, "progress": progress.render}}[{screen!r}]()
"""
    app = AppTest.from_string(script, default_timeout=15).run()
    if data is not None:
        app.session_state["fixture"] = data
        if rows is not None:
            app.session_state["comparison_rows"] = rows
        app.run()
    return app


def progress_data(rows):
    return {
        "total": len(rows), "reviews": [review_summary(r) for r in rows],
        "options": [{k: r[k] for k in ("id", "title", "created_at", "mode")} for r in rows],
    }


class DashboardUITests(unittest.TestCase):
    def test_bilingual_empty_states_keep_real_navigation(self):
        for screen in ("student", "teacher", "progress"):
            for language in ("English", "العربية"):
                with self.subTest(screen=screen, language=language):
                    app = rendered(screen, language)
                    self.assertFalse(app.exception)
                    markup = "\n".join(m.value for m in app.markdown)
                    self.assertIn("لا توجد" if language == "العربية" else "No ", markup)
                    key = {"student": "sdash_student", "teacher": "tdash_inbox",
                           "progress": "prog_new"}[screen]
                    app.button(key=key).click().run()
                    self.assertEqual(app.session_state["compass_navigation"],
                                     "teacher" if screen == "teacher" else "student")

    def test_student_counts_charts_feedback_and_open_actions_are_bilingual_and_escaped(self):
        row = snapshot("first", title="<script>Assignment & title</script>")
        data = dict(total_saved=12, shared_reviews=4, received_feedback=2,
                    recent_reviews=[review_summary(row)],
                    recent_feedback=[dict(review_id="first", title=row["title"], teacher_id="teacher",
                                          returned_text="<script>Feedback</script>", returned_at=row["created_at"])])
        for language in ("English", "العربية"):
            app = rendered("student", language, data)
            self.assertFalse(app.exception)
            markup = "\n".join(m.value for m in app.markdown)
            self.assertIn(escape(row["title"]), markup)
            self.assertIn("&lt;script&gt;Feedback&lt;/script&gt;", markup)
            self.assertNotIn("<script>", markup)
            for count in ("12", "4", "2"):
                self.assertTrue(any(f">{count}<" in m.value for m in app.markdown))
            self.assertTrue(app.get("vega_lite_chart"))
            app.button(key="sdash_open_first").click().run()
            self.assertEqual(app.session_state["dashboard_history_target"], "first")
            self.assertEqual(app.session_state["compass_navigation"], "history")

    def test_teacher_overview_opens_authorized_feedback_editor(self):
        row = dict(id="submission", title="Shared synthetic", student_id="student",
                   shared_at=snapshot()["created_at"], returned_at=None, mode="real")
        data = dict(authorized_submissions=5, pending_feedback=3, returned_feedback=2,
                    recent_submissions=[row])
        for language in ("English", "العربية"):
            app = rendered("teacher", language, data)
            self.assertFalse(app.exception)
            app.button(key="tdash_open_submission").click().run()
            self.assertEqual(app.session_state["dashboard_submission_target"], "submission")
            self.assertEqual(app.session_state["inbox_page"], 1)
            self.assertEqual(app.session_state["compass_navigation"], "teacher")

    def test_progress_requires_fresh_confirmation_for_each_selected_pair(self):
        rows = [snapshot("a", payload=[result(state="partial")]), snapshot("b"), snapshot("c")]
        for language in ("English", "العربية"):
            app = rendered("progress", language, progress_data(rows), {r["id"]: r for r in rows})
            self.assertFalse(app.exception)
            self.assertFalse(app.checkbox(key="prog_same").value)
            self.assertFalse(app.get("vega_lite_chart"))
            app.checkbox(key="prog_same").check().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.success)
            self.assertTrue(app.get("vega_lite_chart"))
            self.assertTrue(app.dataframe)
            app.selectbox(key="prog_b").set_value("b").run()
            self.assertFalse(app.exception)
            self.assertFalse(app.checkbox(key="prog_same").value)
            self.assertFalse(app.get("vega_lite_chart"))

    def test_incomparable_reviews_never_render_change_chart_and_one_review_is_graceful(self):
        first, second = snapshot("a"), snapshot("b", title="Different assignment")
        for language in ("English", "العربية"):
            app = rendered("progress", language, progress_data([first]))
            self.assertFalse(app.exception)
            self.assertFalse(app.selectbox)
            self.assertTrue(app.info)
            app = rendered("progress", language, progress_data([first, second]),
                           {"a": first, "b": second})
            app.checkbox(key="prog_same").check().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.warning)
            self.assertFalse(app.get("vega_lite_chart"))
            self.assertFalse(app.dataframe)

    def test_protected_dashboard_renderers_reject_denied_access_and_clear_private_state(self):
        script = """
from unittest.mock import patch
import streamlit as st
from frontend import dashboards, progress
from backend.workflow_db import WorkflowError
st.session_state["prog_same"] = True
st.session_state["comparison_rows"] = {"private": "must clear"}
with patch("backend.identity.current_access", side_effect=WorkflowError("denied")):
    dashboards.render_student()
    dashboards.render_teacher()
    progress.render()
"""
        with patch("backend.dashboard.student_overview") as student, \
             patch("backend.dashboard.teacher_overview") as teacher, \
             patch("backend.dashboard.student_progress") as progress:
            app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.error), 3)
        self.assertNotIn("comparison_rows", app.session_state)
        self.assertNotIn("prog_same", app.session_state)
        student.assert_not_called()
        teacher.assert_not_called()
        progress.assert_not_called()

    def test_root_navigation_routes_and_forged_teacher_destination_do_not_grant_access(self):
        with patch("streamlit.user", SimpleNamespace(is_logged_in=True)), \
             patch("backend.identity.current_access", return_value=(None, {"role": "student", "id": "synthetic"})), \
             patch("backend.dashboard.student_overview", return_value=EMPTY_STUDENT), \
             patch("backend.dashboard.student_progress", return_value=EMPTY_PROGRESS), \
             patch("backend.dashboard.teacher_overview") as teacher:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                    default_timeout=15).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.radio(key="compass_navigation").value, "student_dashboard")
            app.button(key="sdash_student").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.get("file_uploader"))
            app.text_area(key="criteria_input").set_value("Keep unsaved criterion.").run()
            app.radio(key="compass_navigation").set_value("student_dashboard").run()
            app.button(key="sdash_student").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.text_area(key="criteria_input").value, "Keep unsaved criterion.")
            # Seed a stale destination before widget creation. Mutating an
            # already-created radio to an absent option only tests AppTest's
            # serializer, which rejects it before app.py can run its guard.
            forged = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                       default_timeout=15)
            forged.session_state["compass_navigation"] = "teacher_dashboard"
            forged.session_state["compass_nav_role"] = "student"
            forged.run()
            self.assertFalse(forged.exception)
            self.assertEqual(forged.radio(key="compass_navigation").value, "student_dashboard")
            teacher.assert_not_called()
