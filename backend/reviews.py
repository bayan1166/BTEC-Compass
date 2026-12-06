"""Private immutable review snapshots and explicit per-teacher submissions."""
import json
from uuid import UUID

from backend.identity import guard
from backend.workflow_db import WorkflowError, transaction
from shared.schemas import validate_results


def identifier(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise WorkflowError("invalid") from None


def save(access, title, payload, mode, language, save_key, *, disclosed):
    validate_results(payload)
    if (disclosed is not True or not isinstance(title, str) or not 1 <= len(title.strip()) <= 200
            or mode not in ("mock", "real") or language not in ("en", "ar")
            or len(json.dumps(payload).encode()) > 2_000_000
            or (mode == "mock") != all(r["evidence_status"] == "mock_only" for r in payload)
            or (mode == "real" and any(r["evidence_status"] == "mock_only" for r in payload))):
        raise WorkflowError("invalid")
    encoded = json.dumps(payload, ensure_ascii=False)
    key = identifier(save_key)
    with transaction() as conn:
        user = guard(conn, access, "student")
        # Never update an existing snapshot, including on ambiguous save retries.
        conn.execute("""
            INSERT INTO compass_reviews(student_id,save_key,title,payload,mode,guidance_language)
            VALUES (%s,%s,%s,%s::jsonb,%s,%s)
            ON CONFLICT (student_id,save_key) DO NOTHING
        """, (user["id"], key, title.strip(), encoded, mode, language))
        row = conn.execute("""
            SELECT * FROM compass_reviews WHERE student_id=%s AND save_key=%s
        """, (user["id"], key)).fetchone()
        if (row["payload"] != payload or row["title"] != title.strip() or row["mode"] != mode
                or row["guidance_language"] != language):
            raise WorkflowError("conflict")
        return row


def history(access, page=1):
    page = max(1, min(int(page), 100000))
    with transaction() as conn:
        user = guard(conn, access, "student")
        return conn.execute("""
            SELECT id,title,mode,guidance_language,created_at FROM compass_reviews
            WHERE student_id=%s ORDER BY created_at DESC,id DESC LIMIT 21 OFFSET %s
        """, (user["id"], (page-1)*20)).fetchall()


def owned(conn, user, review_id):
    row = conn.execute("SELECT * FROM compass_reviews WHERE id=%s AND student_id=%s FOR SHARE",
                       (identifier(review_id), user["id"])).fetchone()
    if not row:
        raise WorkflowError("denied")
    return row


def read(access, review_id):
    with transaction() as conn:
        return owned(conn, guard(conn, access, "student"), review_id)


def export(access, review_id):
    return json.dumps(read(access, review_id)["payload"], ensure_ascii=False, indent=2).encode()


def teachers(access):
    with transaction() as conn:
        user = guard(conn, access, "student")
        # No public directory, email, name or other unnecessary identity data.
        return conn.execute("""
            SELECT p.id FROM compass_links l JOIN compass_profiles p ON p.id=l.teacher_id
            WHERE l.student_id=%s AND l.active AND NOT p.disabled AND p.role='teacher'
            ORDER BY p.id
        """, (user["id"],)).fetchall()


def share(access, review_id, teacher_ids):
    ids = sorted(set(identifier(value) for value in teacher_ids))
    if not ids or len(ids) > 50:
        raise WorkflowError("invalid")
    with transaction() as conn:
        user = guard(conn, access, "student")
        row = owned(conn, user, review_id)
        for teacher in ids:
            link = conn.execute("""
                SELECT l.generation FROM compass_links l
                JOIN compass_profiles p ON p.id=l.teacher_id
                WHERE l.student_id=%s AND l.teacher_id=%s AND l.active
                  AND p.role='teacher' AND NOT p.disabled FOR SHARE OF l,p
            """, (user["id"], teacher)).fetchone()
            if not link:
                raise WorkflowError("denied")
            conn.execute("""
                INSERT INTO compass_submissions(review_id,teacher_id,link_generation)
                VALUES (%s,%s,%s)
                ON CONFLICT (review_id,teacher_id,link_generation) DO NOTHING
            """, (row["id"], teacher, link["generation"]))


def returned_feedback(access, review_id):
    with transaction() as conn:
        user = guard(conn, access, "student")
        owned(conn, user, review_id)
        return conn.execute("""
            SELECT s.teacher_id,s.shared_at,f.returned_text,f.returned_at
            FROM compass_submissions s
            JOIN compass_links l ON l.student_id=%s AND l.teacher_id=s.teacher_id
              AND l.active AND l.generation=s.link_generation
            JOIN compass_profiles p ON p.id=s.teacher_id AND p.role='teacher' AND NOT p.disabled
            LEFT JOIN compass_feedback f ON f.submission_id=s.id
            WHERE s.review_id=%s ORDER BY s.shared_at DESC
        """, (user["id"], identifier(review_id))).fetchall()


def delete(access, review_id, *, confirmed):
    if confirmed is not True:
        raise WorkflowError("invalid")
    with transaction() as conn:
        user = guard(conn, access, "student")
        # No prior read/lock upgrade: deletion is atomic and repeatable.
        conn.execute("DELETE FROM compass_reviews WHERE id=%s AND student_id=%s",
                     (identifier(review_id), user["id"]))
