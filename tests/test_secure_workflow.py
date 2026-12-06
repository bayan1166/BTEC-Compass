"""Security matrix against development PostgreSQL; no provider/Gemini requests.

Synthetic principals exercise the server service layer, NOT a claim that Google
has authenticated real test users. Every synthetic row is removed in tearDown.
"""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from streamlit.testing.v1 import AppTest
from backend import identity, reviews, feedback
from backend.identity import Identity, Access
from backend.oidc_config import ISSUER, prepare, settings, ready
from backend.workflow_db import WorkflowError, transaction
from scripts.compass_operator import apply

PAYLOAD = json.loads((Path(__file__).resolve().parents[1] / "data/mock_results.json").read_text())


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "Development PostgreSQL not configured")
class WorkflowMatrix(unittest.TestCase):
    def setUp(self):
        self.ids = []
        self.subjects = []
        self.s1, self.s2, self.t1, self.t2 = [self.principal() for _ in range(4)]
        with transaction() as conn:
            for access in (self.t1, self.t2):
                user = identity.guard(conn, access)
                conn.execute("UPDATE compass_profiles SET role='teacher' WHERE id=%s", (user["id"],))
            self.uid = {a.identity.subject: identity.guard(conn, a)["id"]
                        for a in (self.s1, self.s2, self.t1, self.t2)}
        with transaction() as conn:
            apply(conn, "link", str(self.uid[self.s1.identity.subject]), str(self.uid[self.t1.identity.subject]))

    def tearDown(self):
        with transaction() as conn:
            conn.execute("DELETE FROM compass_profiles WHERE id=ANY(%s::uuid[])", (self.ids,))

    def principal(self):
        subject = "synthetic-test-" + str(uuid4())
        now = int(time.time())
        access, user = identity.establish(Identity(ISSUER, subject, now-10, now+300))
        self.ids.append(user["id"])
        self.subjects.append(subject)
        return access

    def save(self, access=None, **kwargs):
        return reviews.save(access or self.s1, kwargs.get("title", "Synthetic assignment"),
                            deepcopy(PAYLOAD), "mock", "en", kwargs.get("key", str(uuid4())),
                            disclosed=kwargs.get("disclosed", True))

    def shared(self):
        row = self.save()
        reviews.share(self.s1, row["id"], [str(self.uid[self.t1.identity.subject])])
        return row, feedback.inbox(self.t1)[0]

    def denied(self, function, *args, **kwargs):
        with self.assertRaises(WorkflowError):
            function(*args, **kwargs)

    def test_default_student_and_ownership_read_write_export_delete(self):
        row = self.save()
        self.assertEqual(len(reviews.history(self.s1)), 1)
        self.assertEqual(reviews.history(self.s2), [])
        self.assertEqual(feedback.inbox(self.t1), [])
        for actor in (self.s2, self.t1, self.t2):
            self.denied(reviews.read, actor, row["id"])
            self.denied(reviews.export, actor, row["id"])
            self.denied(reviews.share, actor, row["id"], [str(self.uid[self.t1.identity.subject])])
        reviews.delete(self.s2, row["id"], confirmed=True)
        self.assertEqual(reviews.read(self.s1, row["id"])["payload"], PAYLOAD)
        self.denied(feedback.inbox, self.s1)
        self.denied(self.save, self.t1)
        self.denied(reviews.read, self.s1, "forged id")
        self.denied(reviews.read, self.s1, str(uuid4()))
        self.denied(self.save, disclosed=False)

    def test_explicit_share_live_links_no_directory_and_retry(self):
        row = self.save()
        linked = str(self.uid[self.t1.identity.subject])
        other = str(self.uid[self.t2.identity.subject])
        self.assertEqual([str(r["id"]) for r in reviews.teachers(self.s1)], [linked])
        self.assertEqual(reviews.teachers(self.s2), [])
        self.denied(reviews.share, self.s1, row["id"], [other])
        reviews.share(self.s1, row["id"], [linked, linked])
        reviews.share(self.s1, row["id"], [linked])
        submissions = feedback.inbox(self.t1)
        self.assertEqual(len(submissions), 1)
        self.assertEqual(feedback.inbox(self.t2), [])
        self.denied(feedback.read, self.t2, submissions[0]["id"])
        self.denied(feedback.export, self.t2, submissions[0]["id"])
        self.denied(feedback.write, self.t2, submissions[0]["id"], "Forged", 0, str(uuid4()))
        # Atomic multi-teacher share: the unlinked teacher makes the whole action fail.
        row2 = self.save()
        self.denied(reviews.share, self.s1, row2["id"], [linked, other])
        self.assertEqual(len(feedback.inbox(self.t1)), 1)

    def test_save_retry_immutable_payload_and_title(self):
        key = str(uuid4())
        row = self.save(key=key)
        self.assertEqual(self.save(key=key)["id"], row["id"])
        self.denied(self.save, key=key, title="Changed title")
        changed = deepcopy(PAYLOAD)
        changed[0]["criterion_description"] = "Changed input"
        self.denied(reviews.save, self.s1, "Synthetic assignment", changed, "mock", "en", key, disclosed=True)
        self.assertEqual(reviews.read(self.s1, row["id"])["payload"], PAYLOAD)
        self.assertEqual(len(reviews.history(self.s1)), 1)

    def test_feedback_drafts_return_retry_and_concurrent_versions(self):
        row, submission = self.shared()
        sid = submission["id"]
        op = str(uuid4())
        draft = feedback.write(self.t1, sid, "Private draft", 0, op)
        self.assertEqual(feedback.write(self.t1, sid, "Private draft", 0, op)["version"], 1)
        returned = reviews.returned_feedback(self.s1, row["id"])[0]
        self.assertIsNone(returned["returned_text"])
        self.assertNotIn("draft_text", returned)
        self.denied(feedback.write, self.t1, sid, "Stale overwrite", 0, str(uuid4()))
        result = feedback.write(self.t1, sid, "Returned feedback", draft["version"], str(uuid4()),
                                return_to_student=True)
        self.assertEqual(result["version"], 2)
        self.assertEqual(reviews.returned_feedback(self.s1, row["id"])[0]["returned_text"], "Returned feedback")
        feedback.write(self.t1, sid, "New private draft", 2, str(uuid4()))
        self.assertEqual(reviews.returned_feedback(self.s1, row["id"])[0]["returned_text"], "Returned feedback")
        self.denied(reviews.returned_feedback, self.s2, row["id"])
        self.assertEqual(json.loads(feedback.export(self.t1, sid)), PAYLOAD)

    def test_simultaneous_save_share_and_feedback_are_safe(self):
        key = str(uuid4())
        with ThreadPoolExecutor(max_workers=2) as workers:
            saved = list(workers.map(lambda _: self.save(key=key), range(2)))
        self.assertEqual(saved[0]["id"], saved[1]["id"])
        teacher = str(self.uid[self.t1.identity.subject])
        with ThreadPoolExecutor(max_workers=2) as workers:
            list(workers.map(lambda _: reviews.share(self.s1, saved[0]["id"], [teacher]), range(2)))
        submissions = feedback.inbox(self.t1)
        self.assertEqual(len(submissions), 1)
        def edit(number):
            try:
                feedback.write(self.t1, submissions[0]["id"], f"Draft {number}", 0, str(uuid4()))
                return "saved"
            except WorkflowError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(edit, range(2)))
        self.assertCountEqual(outcomes, ["saved", "conflict"])

    def test_link_revocation_regrant_never_restores_old_share(self):
        row, submission = self.shared()
        feedback.write(self.t1, submission["id"], "Old feedback", 0, str(uuid4()), return_to_student=True)
        student, teacher = map(str, (self.uid[self.s1.identity.subject], self.uid[self.t1.identity.subject]))
        with transaction() as conn:
            apply(conn, "unlink", student, teacher)
            apply(conn, "unlink", student, teacher)
        self.assertEqual(feedback.inbox(self.t1), [])
        self.assertEqual(reviews.returned_feedback(self.s1, row["id"]), [])
        for fn in (feedback.read, feedback.export):
            self.denied(fn, self.t1, submission["id"])
        self.denied(feedback.write, self.t1, submission["id"], "After revoke", 1, str(uuid4()))
        self.denied(reviews.share, self.s1, row["id"], [teacher])
        with transaction() as conn:
            apply(conn, "link", student, teacher)
            apply(conn, "link", student, teacher)
        self.assertEqual(feedback.inbox(self.t1), [])
        reviews.share(self.s1, row["id"], [teacher])
        self.assertEqual(len(feedback.inbox(self.t1)), 1)
        self.assertNotEqual(feedback.inbox(self.t1)[0]["id"], submission["id"])
        self.assertIsNone(reviews.returned_feedback(self.s1, row["id"])[0]["returned_text"])

    def test_logout_other_tabs_cookie_reuse_expiry_and_forged_role(self):
        row = self.save()
        tab2, _ = identity.establish(self.s1.identity)
        forged = Access(self.s2.identity, self.s1.token)
        self.denied(reviews.read, forged, row["id"])
        identity.revoke(self.s1)
        for tab in (self.s1, tab2):
            self.denied(reviews.history, tab)
            self.denied(self.save, tab)
            self.denied(reviews.export, tab, row["id"])
        self.denied(identity.establish, self.s1.identity)  # stale native cookie cannot re-mint
        self.denied(reviews.history, replace(self.s2, identity=replace(self.s2.identity, expires_at=0)))
        with transaction() as conn:
            conn.execute("UPDATE compass_sessions SET expires_at=now()-interval '1 second' WHERE token_hash=%s",
                         (identity.digest(self.s2.token),))
        self.denied(reviews.history, self.s2)

    def test_native_tab_without_app_handle_revokes_other_tabs(self):
        class NativeUser(dict):
            is_logged_in = True
        claims = NativeUser(iss=ISSUER, sub=self.s1.identity.subject,
                            iat=self.s1.identity.issued_at, exp=int(time.time())-1,
                            aud="synthetic.apps.googleusercontent.com", email_verified=True)
        with patch("streamlit.user", claims), patch("backend.oidc_config.ready", return_value=True), \
             patch.dict(os.environ, {"OIDC_CLIENT_ID": claims["aud"]}):
            identity.revoke_native()
        self.denied(reviews.history, self.s1)
        self.denied(identity.establish, self.s1.identity)

    def test_role_and_disabled_revocation(self):
        row, submission = self.shared()
        teacher = str(self.uid[self.t1.identity.subject])
        with transaction() as conn:
            apply(conn, "revoke-teacher", teacher)
        self.denied(feedback.read, self.t1, submission["id"])
        self.denied(identity.establish, self.t1.identity)
        self.assertEqual(reviews.teachers(self.s1), [])
        with transaction() as conn:
            apply(conn, "disable", str(self.uid[self.s1.identity.subject]))
        self.denied(reviews.read, self.s1, row["id"])
        self.denied(identity.establish, self.s1.identity)

    def test_delete_transactionally_removes_submission_and_feedback(self):
        row, submission = self.shared()
        feedback.write(self.t1, submission["id"], "Private text", 0, str(uuid4()))
        self.denied(reviews.delete, self.s1, row["id"], confirmed=False)
        reviews.delete(self.s1, row["id"], confirmed=True)
        reviews.delete(self.s1, row["id"], confirmed=True)
        self.denied(feedback.export, self.t1, submission["id"])
        self.denied(feedback.write, self.t1, submission["id"], "Too late", 1, str(uuid4()))
        with transaction() as conn:
            self.assertIsNone(conn.execute("SELECT * FROM compass_submissions WHERE id=%s", (submission["id"],)).fetchone())
            self.assertIsNone(conn.execute("SELECT * FROM compass_feedback WHERE submission_id=%s", (submission["id"],)).fetchone())

    def test_pagination_and_persistence_from_new_process(self):
        row = self.save()
        script = """
import json,sys
from backend.identity import Access,Identity
from backend.reviews import read
data=json.load(sys.stdin)
access=Access(Identity(**data['identity']), data['token'])
print(read(access,data['id'])['title'])
from backend.workflow_db import pool
pool().close()
"""
        result = subprocess.run([sys.executable, "-c", script], input=json.dumps({
            "identity": self.s1.identity.__dict__, "token": self.s1.token, "id": str(row["id"])
        }), text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "Synthetic assignment")
        for _ in range(21):
            self.save()
        self.assertEqual(len(reviews.history(self.s1, 1)), 21)
        self.assertEqual(len(reviews.history(self.s1, 2)), 2)

    def dashboard(self, access, page, language="English"):
        # Real dashboard and database services, mocked verified native identity
        # only. This does not simulate the Google redirect/login browser flow.
        script = f"""
import streamlit as st
from unittest.mock import patch
from backend.identity import Identity
from frontend import history,teacher,student
st.session_state["language"] = {language!r}
with patch("backend.identity.verified_identity", return_value=Identity(**{access.identity.__dict__!r})):
    {page}.render()
"""
        app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        return app

    def test_bilingual_history_share_feedback_return_and_delete_controls(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                row = self.save()
                app = self.dashboard(self.s1, "history", language)
                teacher_id = str(self.uid[self.t1.identity.subject])
                app.multiselect[0].set_value([teacher_id]).run()
                share_label = "Share chosen review" if language == "English" else "مشاركة المراجعة المختارة"
                next(b for b in app.button if b.label == share_label).click().run()
                self.assertFalse(app.exception)
                self.assertTrue(app.success)
                teacher_app = self.dashboard(self.t1, "teacher", language)
                teacher_app.text_area[0].set_value("Private only")
                draft_label = "Save private draft" if language == "English" else "حفظ مسودة خاصة"
                next(b for b in teacher_app.button if b.label == draft_label).click().run()
                self.assertFalse(teacher_app.exception)
                self.assertTrue(teacher_app.success, [e.value for e in teacher_app.error])
                self.assertIsNone(reviews.returned_feedback(self.s1, row["id"])[0]["returned_text"])
                teacher_app.text_area[0].set_value("Returned separately")
                return_label = "Return feedback to student" if language == "English" else "إعادة الملاحظات للطالب"
                next(b for b in teacher_app.button if b.label == return_label).click().run()
                self.assertFalse(teacher_app.exception)
                app.run()
                self.assertTrue(any("Returned separately" in m.value for m in app.markdown))
                # Deletion requires its separate explicit confirmation.
                delete_label = "Delete saved review" if language == "English" else "حذف المراجعة المحفوظة"
                self.assertTrue(next(b for b in app.button if b.label == delete_label).disabled)
                app.checkbox(key=f"delete_{row['id']}").check().run()
                next(b for b in app.button if b.label == delete_label).click().run()
                self.assertFalse(app.exception)
                self.denied(reviews.read, self.s1, row["id"])
                self.assertEqual(feedback.inbox(self.t1), [])

    def test_student_save_form_discloses_and_persists_once(self):
        script = f"""
import streamlit as st
from unittest.mock import patch
from backend.identity import Identity
from frontend.history import save_current
st.session_state["review_results"] = {PAYLOAD!r}
st.session_state["review_mode"] = "mock"
with patch("backend.identity.verified_identity", return_value=Identity(**{self.s1.identity.__dict__!r})):
    save_current()
"""
        app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        info = "\\n".join(i.value for i in app.info)
        for phrase in ("criterion text", "quotations", "page references", "missing requirements",
                       "improvement guidance", "assignment title", "workflow metadata", "separate from Gemini"):
            self.assertIn(phrase, info)
        app.text_input[0].set_value("Saved through form")
        app.button[0].click().run()
        self.assertEqual(reviews.history(self.s1), [])
        self.assertTrue(app.error)
        app.text_input[0].set_value("Saved through form")
        app.checkbox[0].check()
        app.button[0].click().run()
        self.assertTrue(app.success, [e.value for e in app.error])
        app.button[0].click().run()
        self.assertEqual(len(reviews.history(self.s1)), 1)

    def test_dashboard_revocation_clears_private_editor_state(self):
        _, submission = self.shared()
        app = self.dashboard(self.t1, "teacher")
        app.text_area[0].set_value("Unsaved sensitive text").run()
        with transaction() as conn:
            apply(conn, "revoke-teacher", str(self.uid[self.t1.identity.subject]))
        app.run()
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertFalse(app.text_area)
        self.assertFalse(app.get("download_button"))
        self.assertNotIn(f"feedback_{submission['id']}_body", app.session_state)


class AuthConfigurationTests(unittest.TestCase):
    def test_missing_and_invalid_configuration_fail_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(ready())
            with tempfile.TemporaryDirectory() as tmp:
                self.assertFalse(prepare(Path(tmp)))
            with self.assertRaises(ValueError):
                settings()

    def test_generated_supported_settings_permissions_and_cleanup(self):
        config = {"OIDC_CLIENT_ID": "synthetic.apps.googleusercontent.com",
                  "OIDC_CLIENT_SECRET": "synthetic-only", "AUTH_COOKIE_SECRET": "a" * 50,
                  "OIDC_REDIRECT_URI": "https://example.test/oauth2callback"}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, config, clear=True):
            root = Path(tmp)
            self.assertTrue(prepare(root))
            path = root / ".streamlit/oidc.generated.toml"
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            import tomllib
            auth = tomllib.loads(path.read_text())["auth"]
            self.assertEqual(auth["client_kwargs"]["scope"], "openid email")
            self.assertNotIn("expose_tokens", auth)
            self.assertEqual(os.environ["STREAMLIT_SECRETS_FILES"], str(path))
            del os.environ["OIDC_CLIENT_SECRET"]
            self.assertFalse(prepare(root))
            self.assertFalse(path.exists())
        with patch.dict(os.environ, {**config, "OIDC_REDIRECT_URI": "http://example.test/oauth2callback"}, clear=True):
            self.assertFalse(ready())

    def test_verified_claim_checks_no_roles_from_claims(self):
        now = int(time.time())
        good = {"iss": ISSUER, "sub": "synthetic", "iat": now-10, "exp": now+60,
                "aud": "synthetic.apps.googleusercontent.com", "email_verified": True}
        with patch.dict(os.environ, {"OIDC_CLIENT_ID": good["aud"]}):
            self.assertEqual(identity.claims_identity({**good, "role": "teacher"}).subject, "synthetic")
            for bad in ({"iss": "https://attacker.test"}, {"sub": ""}, {"exp": now},
                        {"aud": "attacker"}, {"iat": True}, {"email_verified": False}):
                with self.assertRaises(WorkflowError):
                    identity.claims_identity({**good, **bad})

    def test_protected_pages_ignore_forged_role_and_ids(self):
        script = """
import streamlit as st
from frontend import student,teacher,history
st.session_state['role']='teacher'
st.session_state['user_id']='forged'
st.session_state['review_results']=[{'secret':'must not render'}]
teacher.render()
student.render()
history.render()
"""
        with patch("backend.identity.verified_identity", side_effect=WorkflowError("signin")):
            app = AppTest.from_string(script).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.get("download_button"))
        self.assertFalse(app.get("file_uploader"))
        self.assertNotIn("review_results", app.session_state)
        self.assertEqual(len(app.error), 3)


if __name__ == "__main__":
    unittest.main()
