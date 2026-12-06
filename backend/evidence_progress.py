"""Read-only evidence counts and conservative snapshot comparisons, never grades."""
from hashlib import sha256
import json

from shared.schemas import validate_results

COUNT_STATES = ("evidence_found", "partial", "missing", "not_reviewed")


def criteria_identity(payload):
    """Exact IDs AND descriptions; ordering alone does not change the criteria."""
    validate_results(payload)
    return tuple(sorted((r["criterion_id"], r["criterion_description"]) for r in payload))


def evidence_counts(payload):
    validate_results(payload)
    counts = dict.fromkeys(COUNT_STATES, 0)
    for row in payload:
        state = row["evidence_status"]
        counts["not_reviewed" if state == "mock_only" else state] += 1
    return counts


def review_summary(row):
    """Return no quotations, source PDFs, full payload, or mutable cached data."""
    criteria = criteria_identity(row["payload"])
    return {
        **{key: row[key] for key in
           ("id", "title", "created_at", "mode", "guidance_language")},
        "counts": evidence_counts(row["payload"]),
        "criteria_key": sha256(json.dumps(criteria, ensure_ascii=False).encode()).hexdigest(),
    }


def compare_snapshots(first, second, *, same_assignment=False):
    """A title is only a candidate match, never proof of assignment identity.

    No assignment identifier exists in the current schema. Require exact title,
    criteria and guidance language plus explicit confirmation of same-assignment
    revisions. Offline mocks never become evidence of progress.
    """
    before, after = sorted(
        (first, second), key=lambda r: (r["created_at"], str(r["id"])),
    )
    result = {"comparable": False, "reason": "", "before": review_summary(before),
              "after": review_summary(after), "changes": {}}
    if str(first["id"]) == str(second["id"]):
        reason = "same_review"
    elif before["title"] != after["title"]:
        reason = "different_assignment"
    elif criteria_identity(before["payload"]) != criteria_identity(after["payload"]):
        reason = "different_criteria"
    elif before["mode"] != "real" or after["mode"] != "real":
        reason = "mock_review"
    elif before["guidance_language"] != after["guidance_language"]:
        reason = "different_guidance_language"
    elif same_assignment is not True:
        reason = "confirmation_required"
    else:
        reason = "comparable"
        result["comparable"] = True
        result["changes"] = {
            state: result["after"]["counts"][state] - result["before"]["counts"][state]
            for state in COUNT_STATES
        }
    result["reason"] = reason
    return result
