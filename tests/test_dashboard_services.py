"""Synthetic-only dashboard security and exact evidence-count regressions."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import unittest
from uuid import uuid4

from backend import dashboard, feedback, reviews
from backend.evidence_progress import (
    compare_snapshots, criteria_identity, evidence_counts, review_summary,
)
from backend.workflow_db import transaction
from evidence_helpers import result
import test_secure_workflow as secure


def snapshot(identifier="first", **changes):
    return {
        "id": identifier, "title": "Synthetic assignment", "mode": "real",
        "guidance_language": "en", "created_at": datetime(2026, 12, 6, tzinfo=timezone.utc),
        "payload": [result()], **changes,
    }


class EvidenceProgressTests(unittest.TestCase):
    def test_all_states_count_exactly_and_mock_is_unassessed(self):
        payload = [result({"criterion_id": str(i), "criterion_description": "Synthetic"},
                          state=state, quotes=[], pages=[])
                   for i, state in enumerate(
                       ("evidence_found", "partial", "missing", "not_reviewed", "mock_only"))]
        original = deepcopy(payload)
        self.assertEqual(evidence_counts(payload),
                         dict(evidence_found=1, partial=1, missing=1, not_reviewed=2))
        self.assertEqual(payload, original)

    def test_summary_is_minimal_and_does_not_export_quotations(self):
        row = snapshot()
        summary = review_summary(row)
        self.assertEqual(set(summary), {"id", "title", "mode", "guidance_language",
                                       "created_at", "counts", "criteria_key"})
        self.assertNotIn("payload", summary)
        summary["counts"]["missing"] = 99
        self.assertEqual(evidence_counts(row["payload"])["missing"], 0)

    def test_matching_titles_are_never_automatic_assignment_identity(self):
        first, second = snapshot(), snapshot("second")
        for confirmation in (False, None, 1, "yes"):
            comparison = compare_snapshots(first, second, same_assignment=confirmation)
            self.assertFalse(comparison["comparable"])
            self.assertEqual(comparison["reason"], "confirmation_required")
            self.assertEqual(comparison["changes"], {})

    def test_complete_criteria_identity_is_order_independent_but_exact(self):
        payload = [result(), result({"criterion_id": "OTHER", "criterion_description": "Other."})]
        first = snapshot(payload=payload)
        second = snapshot("second", payload=list(reversed(deepcopy(payload))))
        self.assertEqual(criteria_identity(first["payload"]), criteria_identity(second["payload"]))
        self.assertTrue(compare_snapshots(first, second, same_assignment=True)["comparable"])
        for field in ("criterion_id", "criterion_description"):
            changed = deepcopy(second)
            changed["payload"][0][field] += " changed"
            self.assertEqual(compare_snapshots(first, changed, same_assignment=True)["reason"],
                             "different_criteria")

    def test_different_assignments_mock_and_guidance_languages_never_compare(self):
        first = snapshot()
        for change, reason in (
            ({"title": "Other assignment"}, "different_assignment"),
            ({"title": "synthetic assignment"}, "different_assignment"),
            ({"mode": "mock"}, "mock_review"),
            ({"guidance_language": "ar"}, "different_guidance_language"),
        ):
            comparison = compare_snapshots(first, snapshot("second", **change), same_assignment=True)
            self.assertFalse(comparison["comparable"])
            self.assertEqual(comparison["reason"], reason)
        self.assertEqual(compare_snapshots(first, first, same_assignment=True)["reason"], "same_review")

    def test_comparison_orders_time_and_returns_only_signed_count_changes(self):
        older = snapshot(payload=[result(state="partial")])
        newer = snapshot("second", created_at=older["created_at"]+timedelta(days=1))
        original = deepcopy((older, newer))
        comparison = compare_snapshots(newer, older, same_assignment=True)
        self.assertTrue(comparison["comparable"])
        self.assertEqual(comparison["before"]["id"], older["id"])
        self.assertEqual(comparison["changes"],
                         dict(evidence_found=1, partial=-1, missing=0, not_reviewed=0))
        self.assertEqual(sum(comparison["changes"].values()), 0)
        self.assertEqual((older, newer), original)

    def test_invalid_contract_never_silently_becomes_an_evidence_count(self):
        payload = [result()]
        payload[0]["evidence_status"] = "passed"
        with self.assertRaises(ValueError):
            evidence_counts(payload)


class DashboardServiceTests(unittest.TestCase):
    # Reuse only synthetic fixture lifecycle, NOT the existing test methods.
    # Cleanup deletes exclusively UUIDs created by this test, never real users.
    setUp = secure.WorkflowMatrix.setUp
    tearDown = secure.WorkflowMatrix.tearDown
    principal = secure.WorkflowMatrix.principal
    save = secure.WorkflowMatrix.save
    shared = secure.WorkflowMatrix.shared
    denied = secure.WorkflowMatrix.denied

    def test_empty_overviews_and_progress_are_real_zeroes(self):
        student = dashboard.student_overview(self.s1)
        self.assertEqual((student["total_saved"], student["shared_reviews"],
                          student["received_feedback"]), (0, 0, 0))
        self.assertEqual(student["recent_reviews"], [])
        self.assertEqual(student["recent_feedback"], [])
        self.assertEqual(dashboard.teacher_overview(self.t1),
                         dict(authorized_submissions=0, pending_feedback=0,
                              returned_feedback=0, recent_submissions=[]))
        self.assertEqual(dashboard.student_progress(self.s1),
                         dict(total=0, reviews=[], options=[]))

    def test_distinct_shared_reviews_and_returned_feedback_not_drafts(self):
        row, submission = self.shared()
        self.save(title="Private synthetic review")
        self.save(access=self.s2, title="Unrelated private review")
        with transaction() as conn:
            secure.apply(conn, "link", str(self.uid[self.s1.identity.subject]),
                         str(self.uid[self.t2.identity.subject]))
        reviews.share(self.s1, row["id"], [self.uid[self.t2.identity.subject]])
        feedback.write(self.t1, submission["id"], "Private draft", 0, str(uuid4()))
        initial = dashboard.student_overview(self.s1)
        self.assertEqual((initial["total_saved"], initial["shared_reviews"],
                          initial["received_feedback"]), (2, 1, 0))
        self.assertEqual(initial["recent_feedback"], [])
        self.assertEqual(dashboard.teacher_overview(self.t1)["pending_feedback"], 1)
        feedback.write(self.t1, submission["id"], "Returned synthetic feedback", 1,
                       str(uuid4()), return_to_student=True)
        current = dashboard.student_overview(self.s1)
        self.assertEqual(current["received_feedback"], 1)
        self.assertEqual(current["recent_feedback"][0]["review_id"], row["id"])
        self.assertEqual(current["recent_feedback"][0]["returned_text"], "Returned synthetic feedback")
        self.assertNotIn("draft_text", current["recent_feedback"][0])
        teacher = dashboard.teacher_overview(self.t1)
        self.assertEqual((teacher["authorized_submissions"], teacher["pending_feedback"],
                          teacher["returned_feedback"]), (1, 0, 1))

    def test_overview_recent_limits_and_full_counts_are_not_first_page_counts(self):
        for i in range(23):
            self.save(title=f"Synthetic review {i:02}")
        current = dashboard.student_overview(self.s1)
        self.assertEqual(current["total_saved"], 23)
        self.assertEqual(len(current["recent_reviews"]), 5)
        self.assertEqual(current["recent_reviews"][0]["title"], "Synthetic review 22")
        progress = dashboard.student_progress(self.s1)
        self.assertEqual(progress["total"], 23)
        self.assertEqual(len(progress["options"]), 23)
        self.assertEqual(len(progress["reviews"]), 20)
        self.assertEqual(progress["reviews"][0]["title"], "Synthetic review 00")
        self.assertEqual(len(dashboard.student_progress(self.s1, page=2)["reviews"]), 3)
        self.assertNotIn("payload", progress["options"][0])
        self.assertNotIn("payload", progress["reviews"][0])
        oldest = progress["reviews"][0]["id"]
        self.assertEqual(dashboard.review_history_page(self.s1, oldest), 2)
        self.denied(dashboard.review_history_page, self.s2, oldest)

    def test_wrong_role_other_account_and_revoked_session_cannot_read_dashboards(self):
        own = self.save()
        other = self.save(access=self.s2)
        self.denied(dashboard.student_overview, self.t1)
        self.denied(dashboard.student_progress, self.t1)
        self.denied(dashboard.teacher_overview, self.s1)
        self.denied(dashboard.compare_reviews, self.t1, own["id"], own["id"])
        self.denied(dashboard.compare_reviews, self.s1, own["id"], other["id"], same_assignment=True)
        self.assertEqual(dashboard.student_overview(self.s2)["total_saved"], 1)
        secure.identity.revoke(self.s1)
        self.denied(dashboard.student_overview, self.s1)
        self.denied(dashboard.student_progress, self.s1)
        self.denied(dashboard.compare_reviews, self.s1, own["id"], own["id"])

    def test_unlink_relink_and_disabled_student_hide_teacher_summaries(self):
        _, submission = self.shared()
        feedback.write(self.t1, submission["id"], "Returned text", 0,
                       str(uuid4()), return_to_student=True)
        sid, tid = self.uid[self.s1.identity.subject], self.uid[self.t1.identity.subject]
        with transaction() as conn:
            secure.apply(conn, "unlink", str(sid), str(tid))
        self.assertEqual(dashboard.teacher_overview(self.t1)["authorized_submissions"], 0)
        self.assertEqual(dashboard.student_overview(self.s1)["received_feedback"], 0)
        self.assertEqual(dashboard.student_overview(self.s1)["shared_reviews"], 0)
        with transaction() as conn:
            secure.apply(conn, "link", str(sid), str(tid))
        self.assertEqual(dashboard.teacher_overview(self.t1)["authorized_submissions"], 0)
        row = reviews.history(self.s1)[0]
        reviews.share(self.s1, row["id"], [tid])
        self.assertEqual(dashboard.teacher_overview(self.t1)["pending_feedback"], 1)
        with transaction() as conn:
            secure.apply(conn, "disable", str(sid))
        self.assertEqual(dashboard.teacher_overview(self.t1)["authorized_submissions"], 0)

    def test_teacher_scope_excludes_unshared_unrelated_and_unlinked_reviews(self):
        shared, _ = self.shared()
        self.save(title="Not shared")
        self.save(access=self.s2, title="Unrelated")
        self.assertEqual(dashboard.teacher_overview(self.t2)["recent_submissions"], [])
        first = dashboard.teacher_overview(self.t1)
        self.assertEqual(first["authorized_submissions"], 1)
        self.assertEqual(first["recent_submissions"][0]["title"], shared["title"])
        self.assertNotIn("payload", first["recent_submissions"][0])
        self.assertEqual(dashboard.student_overview(self.s2)["shared_reviews"], 0)

    def test_real_saved_comparisons_use_owned_records_and_explicit_confirmation(self):
        first = reviews.save(self.s1, "Revision", [result(state="partial")], "real", "en",
                             str(uuid4()), disclosed=True)
        second = reviews.save(self.s1, "Revision", [result()], "real", "en",
                              str(uuid4()), disclosed=True)
        self.assertEqual(dashboard.compare_reviews(self.s1, first["id"], second["id"])["reason"],
                         "confirmation_required")
        compared = dashboard.compare_reviews(self.s1, second["id"], first["id"], same_assignment=True)
        self.assertEqual(compared["before"]["id"], first["id"])
        self.assertEqual(compared["changes"]["evidence_found"], 1)
        self.denied(dashboard.compare_reviews, self.s2, first["id"], second["id"], same_assignment=True)
        before = reviews.read(self.s1, first["id"])["payload"]
        dashboard.student_overview(self.s1)
        dashboard.student_progress(self.s1)
        self.assertEqual(reviews.read(self.s1, first["id"])["payload"], before)
