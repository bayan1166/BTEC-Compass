"""Authorized read-only dashboards over existing review and feedback services."""
from backend.feedback import SCOPE
from backend.identity import guard
from backend.reviews import owned
from backend.evidence_progress import compare_snapshots, review_summary
from backend.workflow_db import transaction

# Same current-link generation and live teacher checks as returned_feedback().
# Never include drafts or a directory of unrelated accounts in student summaries.
STUDENT_SHARES = """
    FROM compass_submissions s
    JOIN compass_reviews r ON r.id=s.review_id
    JOIN compass_links l ON l.student_id=r.student_id AND l.teacher_id=s.teacher_id
      AND l.active AND l.generation=s.link_generation
    JOIN compass_profiles p ON p.id=s.teacher_id AND p.role='teacher' AND NOT p.disabled
    LEFT JOIN compass_feedback f ON f.submission_id=s.id
"""
SUMMARY_FIELDS = "id,title,created_at,mode,guidance_language,payload"


def student_overview(access):
    with transaction() as conn:
        user = guard(conn, access, "student")
        total = conn.execute(
            "SELECT count(*) AS total FROM compass_reviews WHERE student_id=%s",
            (user["id"],),
        ).fetchone()["total"]
        shared = conn.execute(f"""
            SELECT count(DISTINCT r.id) AS shared_reviews,
                   count(f.returned_at) AS received_feedback
            {STUDENT_SHARES} WHERE r.student_id=%s
        """, (user["id"],)).fetchone()
        recent = conn.execute(f"""
            SELECT {SUMMARY_FIELDS} FROM compass_reviews WHERE student_id=%s
            ORDER BY created_at DESC,id DESC LIMIT 5
        """, (user["id"],)).fetchall()
        returned = conn.execute(f"""
            SELECT r.id AS review_id,r.title,s.teacher_id,f.returned_text,f.returned_at
            {STUDENT_SHARES} WHERE r.student_id=%s AND f.returned_at IS NOT NULL
            ORDER BY f.returned_at DESC,s.id DESC LIMIT 5
        """, (user["id"],)).fetchall()
        return {"total_saved": total, **shared,
                "recent_reviews": [review_summary(row) for row in recent],
                "recent_feedback": returned}


def teacher_overview(access):
    with transaction() as conn:
        user = guard(conn, access, "teacher")
        counts = conn.execute(f"""
            SELECT count(*) AS authorized_submissions,
                   count(*) FILTER (WHERE f.returned_at IS NULL) AS pending_feedback,
                   count(f.returned_at) AS returned_feedback
            {SCOPE} WHERE s.teacher_id=%s
        """, (user["id"],)).fetchone()
        recent = conn.execute(f"""
            SELECT s.id,r.title,r.student_id,s.shared_at,f.returned_at,r.mode
            {SCOPE} WHERE s.teacher_id=%s
            ORDER BY s.shared_at DESC,s.id DESC LIMIT 5
        """, (user["id"],)).fetchall()
        return {**counts, "recent_submissions": recent}


def student_progress(access, page=1):
    page = max(1, min(int(page), 100000))
    with transaction() as conn:
        user = guard(conn, access, "student")
        # Only small navigation metadata for selectors across any history page.
        # Full payloads are bounded to one page; no user-data cache is introduced.
        options = conn.execute("""
            SELECT id,title,created_at,mode FROM compass_reviews WHERE student_id=%s
            ORDER BY created_at ASC,id ASC
        """, (user["id"],)).fetchall()
        rows = conn.execute(f"""
            SELECT {SUMMARY_FIELDS} FROM compass_reviews WHERE student_id=%s
            ORDER BY created_at ASC,id ASC LIMIT 20 OFFSET %s
        """, (user["id"], (page-1)*20)).fetchall()
        return {"total": len(options), "options": options,
                "reviews": [review_summary(row) for row in rows]}


def compare_reviews(access, earlier_id, later_id, *, same_assignment=False):
    with transaction() as conn:
        user = guard(conn, access, "student")
        first = owned(conn, user, earlier_id)
        second = owned(conn, user, later_id)
        return compare_snapshots(first, second, same_assignment=same_assignment)


def review_history_page(access, review_id):
    """Locate an owned review without changing the existing history pagination."""
    with transaction() as conn:
        user = guard(conn, access, "student")
        row = owned(conn, user, review_id)
        preceding = conn.execute("""
            SELECT count(*) AS total FROM compass_reviews WHERE student_id=%s
              AND (created_at,id) > (%s,%s)
        """, (user["id"], row["created_at"], row["id"])).fetchone()["total"]
        return preceding // 20 + 1
