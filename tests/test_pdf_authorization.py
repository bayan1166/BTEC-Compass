import unittest
from unittest.mock import patch
from uuid import uuid4

import pymupdf

from backend import feedback, reviews
from backend.report_exports import current_report, saved_report
from backend.workflow_db import WorkflowError, transaction
from scripts.compass_operator import apply
from report_fixtures import DATE, extracted
import test_secure_workflow as secure


class PdfAuthorizationTests(unittest.TestCase):
    # Reuse only synthetic-account setup/cleanup, not inherited test methods.
    setUp = secure.WorkflowMatrix.setUp
    tearDown = secure.WorkflowMatrix.tearDown
    principal = secure.WorkflowMatrix.principal
    save = secure.WorkflowMatrix.save
    shared = secure.WorkflowMatrix.shared
    denied = secure.WorkflowMatrix.denied

    def returned_then_drafted(self):
        row, submission = self.shared()
        feedback.write(self.t1, submission["id"], "RETURNED_ALPHA", 0, str(uuid4()),
                       return_to_student=True)
        feedback.write(self.t1, submission["id"], "PRIVATE_DRAFT_AFTER_RETURN", 1, str(uuid4()))
        return row, submission

    def rendered(self, data):
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = extracted(doc)
            for identifier in self.uid.values():
                self.assertNotIn(str(identifier), text)
            self.assertNotIn("PRIVATE_DRAFT_AFTER_RETURN", text)
            return text

    def test_student_defaults_exclude_even_returned_feedback(self):
        row, _ = self.returned_then_drafted()
        text = self.rendered(saved_report(self.s1, row["id"], role="student"))
        self.assertNotIn("RETURNED_ALPHA", text)
        self.assertIn("Synthetic assignment", text)

    def test_student_opt_in_includes_returned_not_private_draft(self):
        row, _ = self.returned_then_drafted()
        text = self.rendered(saved_report(self.s1, row["id"], role="student", include_feedback=True))
        self.assertIn("RETURNED_ALPHA", text)
        self.assertIn("separate from AI", text)

    def test_teacher_report_contains_only_their_own_returned_feedback(self):
        row, first = self.returned_then_drafted()
        with transaction() as conn:
            apply(conn, "link", str(self.uid[self.s1.identity.subject]), str(self.uid[self.t2.identity.subject]))
        reviews.share(self.s1, row["id"], [str(self.uid[self.t2.identity.subject])])
        second = feedback.inbox(self.t2)[0]
        feedback.write(self.t2, second["id"], "OTHER_TEACHER_RETURNED", 0, str(uuid4()), return_to_student=True)
        text = self.rendered(saved_report(self.t1, first["id"], role="teacher", include_feedback=True))
        self.assertIn("RETURNED_ALPHA", text)
        self.assertNotIn("OTHER_TEACHER_RETURNED", text)

    def test_wrong_owner_role_or_teacher_denied_before_rendering(self):
        row, submission = self.shared()
        with patch("backend.report_exports.generate_pdf") as render:
            for access, identifier, role in (
                (self.s2, row["id"], "student"), (self.t1, row["id"], "student"),
                (self.s1, submission["id"], "teacher"), (self.t2, submission["id"], "teacher")):
                self.denied(saved_report, access, identifier, role=role, include_feedback=True)
            render.assert_not_called()

    def test_unlinked_teacher_denied_and_student_feedback_visibility_revoked(self):
        row, submission = self.returned_then_drafted()
        with transaction() as conn:
            apply(conn, "unlink", str(self.uid[self.s1.identity.subject]), str(self.uid[self.t1.identity.subject]))
        self.denied(saved_report, self.t1, submission["id"], role="teacher", include_feedback=True)
        text = self.rendered(saved_report(self.s1, row["id"], role="student", include_feedback=True))
        self.assertNotIn("RETURNED_ALPHA", text)

    def test_authorization_rechecked_after_layout_before_returning_bytes(self):
        _, submission = self.shared()
        def revoke(**kwargs):
            with transaction() as conn:
                apply(conn, "unlink", str(self.uid[self.s1.identity.subject]), str(self.uid[self.t1.identity.subject]))
            return b"%PDF-must-not-be-released"
        with patch("backend.report_exports.generate_pdf", side_effect=revoke):
            self.denied(saved_report, self.t1, submission["id"], role="teacher")

    def test_returned_feedback_visibility_rechecked_after_layout(self):
        row, _ = self.returned_then_drafted()
        def revoke(**kwargs):
            with transaction() as conn:
                apply(conn, "unlink", str(self.uid[self.s1.identity.subject]), str(self.uid[self.t1.identity.subject]))
            return b"%PDF-must-not-be-released"
        with patch("backend.report_exports.generate_pdf", side_effect=revoke):
            self.denied(saved_report, self.s1, row["id"], role="student", include_feedback=True)

    def test_new_private_draft_during_layout_cannot_enter_report(self):
        row, submission = self.returned_then_drafted()
        def draft(**kwargs):
            self.assertNotIn("draft_text", str(kwargs))
            self.assertEqual(kwargs["feedback"][0]["text"], "RETURNED_ALPHA")
            feedback.write(self.t1, submission["id"], "NEW_PRIVATE_DRAFT", 2, str(uuid4()))
            return b"%PDF-safe-whitelisted-snapshot"
        with patch("backend.report_exports.generate_pdf", side_effect=draft):
            self.assertEqual(saved_report(self.s1, row["id"], role="student", include_feedback=True),
                             b"%PDF-safe-whitelisted-snapshot")

    def test_current_export_is_student_only_and_rechecks_revocation(self):
        options = dict(title="Current fictional review", reviewed_at=DATE, mode="mock")
        data = current_report(self.s1, secure.PAYLOAD, **options)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.denied(current_report, self.t1, secure.PAYLOAD, **options)
        def revoke(*args, **kwargs):
            with transaction() as conn:
                conn.execute("UPDATE compass_profiles SET disabled=true WHERE id=%s",
                             (self.uid[self.s1.identity.subject],))
            return b"%PDF-must-not-be-released"
        with patch("backend.report_exports.generate_pdf", side_effect=revoke):
            self.denied(current_report, self.s1, secure.PAYLOAD, **options)

    def test_deleted_reviews_and_non_boolean_feedback_options_fail_closed(self):
        row = self.save()
        reviews.delete(self.s1, row["id"], confirmed=True)
        with patch("backend.report_exports.generate_pdf") as render:
            self.denied(saved_report, self.s1, row["id"], role="student")
            self.denied(saved_report, self.s1, row["id"], role="student", include_feedback="true")
            self.denied(saved_report, self.s1, row["id"], role="unknown")
            render.assert_not_called()


if __name__ == "__main__":
    unittest.main()
