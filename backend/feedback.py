"""Teacher-only draft feedback, optimistic edits and explicit return."""
import json

from backend.identity import guard
from backend.reviews import identifier
from backend.workflow_db import WorkflowError, transaction

SCOPE = """
    FROM compass_submissions s
    JOIN compass_reviews r ON r.id=s.review_id
    JOIN compass_links l ON l.student_id=r.student_id AND l.teacher_id=s.teacher_id
      AND l.active AND l.generation=s.link_generation
    JOIN compass_profiles p ON p.id=r.student_id AND p.role='student' AND NOT p.disabled
    LEFT JOIN compass_feedback f ON f.submission_id=s.id
"""
FIELDS = """s.id,s.shared_at,r.student_id,r.title,r.mode,r.guidance_language,r.payload,
            f.draft_text,f.returned_text,f.returned_at,coalesce(f.version,0) AS version"""


def inbox(access, page=1):
    with transaction() as conn:
        user = guard(conn, access, "teacher")
        return conn.execute(f"""
            SELECT s.id,r.title,r.mode,r.student_id,s.shared_at,f.returned_at
            {SCOPE} WHERE s.teacher_id=%s ORDER BY s.shared_at DESC,s.id DESC LIMIT 21 OFFSET %s
        """, (user["id"], (max(1, int(page))-1)*20)).fetchall()


def scoped(conn, user, submission_id):
    row = conn.execute(f"""
        SELECT {FIELDS} {SCOPE} WHERE s.id=%s AND s.teacher_id=%s
        FOR SHARE OF s,r,l,p
    """, (identifier(submission_id), user["id"])).fetchone()
    if not row:
        raise WorkflowError("denied")
    return row


def read(access, submission_id):
    with transaction() as conn:
        return scoped(conn, guard(conn, access, "teacher"), submission_id)


def export(access, submission_id):
    return json.dumps(read(access, submission_id)["payload"], ensure_ascii=False, indent=2).encode()


def write(access, submission_id, body, version, operation_key, *, return_to_student=False):
    if (not isinstance(body, str) or not body.strip() or len(body) > 20000
            or type(version) is not int or version < 0 or type(return_to_student) is not bool):
        raise WorkflowError("invalid")
    key = identifier(operation_key)
    kind = "return" if return_to_student else "draft"
    with transaction() as conn:
        user = guard(conn, access, "teacher")
        row = scoped(conn, user, submission_id)
        conn.execute("""
            INSERT INTO compass_feedback(submission_id) VALUES (%s) ON CONFLICT DO NOTHING
        """, (row["id"],))
        old = conn.execute("SELECT * FROM compass_feedback WHERE submission_id=%s FOR UPDATE",
                           (row["id"],)).fetchone()
        if old["operation_key"] and str(old["operation_key"]) == key:
            if old["operation_kind"] == kind and old["draft_text"] == body:
                return old  # Network retry of this exact successful operation.
            raise WorkflowError("conflict")
        if old["version"] != version:
            raise WorkflowError("conflict")
        return conn.execute("""
            UPDATE compass_feedback SET draft_text=%s,version=version+1,
                returned_text=CASE WHEN %s THEN %s ELSE returned_text END,
                returned_at=CASE WHEN %s THEN now() ELSE returned_at END,
                updated_at=now(),operation_key=%s,operation_kind=%s
            WHERE submission_id=%s RETURNING *
        """, (body, return_to_student, body, return_to_student, key, kind, row["id"])).fetchone()
