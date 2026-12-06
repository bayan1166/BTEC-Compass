"""Fresh authorization and whitelisted report snapshots, never private drafts."""
from copy import deepcopy

from backend import feedback as teacher_feedback, reviews
from backend.identity import guard
from backend.pdf_report import generate_pdf
from backend.workflow_db import WorkflowError, transaction


def _projection(row, *, reviewed_at=None):
    return {"payload": deepcopy(row["payload"]), "title": row["title"],
            "reviewed_at": reviewed_at or row["created_at"], "mode": row["mode"],
            "guidance_language": row["guidance_language"]}


def _student(conn, user, review_id, include_feedback):
    row = reviews.owned(conn, user, review_id)
    selected = []
    if include_feedback:
        rows = conn.execute("""
            SELECT f.returned_text AS text,f.returned_at
            FROM compass_submissions s
            JOIN compass_links l ON l.student_id=%s AND l.teacher_id=s.teacher_id
              AND l.active AND l.generation=s.link_generation
            JOIN compass_profiles p ON p.id=s.teacher_id AND p.role='teacher' AND NOT p.disabled
            JOIN compass_feedback f ON f.submission_id=s.id AND f.returned_at IS NOT NULL
            WHERE s.review_id=%s ORDER BY f.returned_at,s.id
        """, (user["id"], row["id"])).fetchall()
        selected = [{"text": r["text"], "returned_at": r["returned_at"]} for r in rows]
    return {**_projection(row), "feedback": selected}


def _teacher(conn, user, submission_id, include_feedback):
    row = teacher_feedback.scoped(conn, user, submission_id)
    created = conn.execute("""
        SELECT r.created_at FROM compass_reviews r JOIN compass_submissions s ON s.review_id=r.id
        WHERE s.id=%s
    """, (row["id"],)).fetchone()["created_at"]
    selected = ([{"text": row["returned_text"], "returned_at": row["returned_at"]}]
                if include_feedback and row["returned_at"] is not None else [])
    return {**_projection(row, reviewed_at=created), "feedback": selected}


def saved_report(access, identifier, *, role, language="en", include_feedback=False):
    if role not in ("student", "teacher") or type(include_feedback) is not bool:
        raise WorkflowError("invalid")
    snapshot = _student if role == "student" else _teacher
    with transaction() as conn:
        user = guard(conn, access, role)
        before = snapshot(conn, user, identifier, include_feedback)
    data = generate_pdf(**before, language=language)
    # Do not hold profile/link locks throughout potentially long PDF layout.
    # Recheck scope and returned-feedback visibility before releasing any bytes.
    with transaction() as conn:
        user = guard(conn, access, role)
        after = snapshot(conn, user, identifier, include_feedback)
        if before != after:
            raise WorkflowError("conflict")
    return data


def current_report(access, payload, *, title, reviewed_at, mode, guidance_language="en", language="en"):
    with transaction() as conn:
        guard(conn, access, "student")
    data = generate_pdf(deepcopy(payload), title=title, reviewed_at=reviewed_at,
                        mode=mode, guidance_language=guidance_language,
                        language=language, date_kind="current")
    with transaction() as conn:
        guard(conn, access, "student")
    return data
