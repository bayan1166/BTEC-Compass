"""Stable JSON-compatible contract v1. See README for invariants."""
from typing import Literal, TypedDict


class Criterion(TypedDict):
    criterion_id: str
    criterion_description: str


EvidenceStatus = Literal["mock_only", "not_reviewed", "evidence_found", "partial", "missing"]


class CriterionResult(Criterion):
    evidence_status: EvidenceStatus
    evidence_excerpts: list[str]
    page_references: list[int]
    missing_requirements: list[str]
    improvement_suggestions: list[str]


RESULT_FIELDS = frozenset(CriterionResult.__annotations__) | frozenset(Criterion.__annotations__)
STATUSES = {"mock_only", "not_reviewed", "evidence_found", "partial", "missing"}


def validate_criteria(criteria: list[Criterion]) -> None:
    if not isinstance(criteria, list) or not criteria:
        raise ValueError("Criteria must be a non-empty list.")
    seen = set()
    for criterion in criteria:
        if not isinstance(criterion, dict) or set(criterion) != set(Criterion.__annotations__):
            raise ValueError("Each criterion requires only criterion_id and criterion_description.")
        if any(not isinstance(value, str) or not value.strip() for value in criterion.values()):
            raise ValueError("Criterion IDs and descriptions must be non-empty strings.")
        if criterion["criterion_id"] in seen:
            raise ValueError("Criterion IDs must be unique.")
        seen.add(criterion["criterion_id"])


def validate_results(results: list[CriterionResult]) -> None:
    if not isinstance(results, list) or not results:
        raise ValueError("Results must be a non-empty list.")
    criteria = []
    for result in results:
        if not isinstance(result, dict) or set(result) != RESULT_FIELDS:
            raise ValueError("Result fields do not match contract v1.")
        criteria.append({key: result[key] for key in Criterion.__annotations__})
        if not isinstance(result["evidence_status"], str) or result["evidence_status"] not in STATUSES:
            raise ValueError("Unknown evidence status.")
        for key in ("evidence_excerpts", "missing_requirements", "improvement_suggestions"):
            if not isinstance(result[key], list) or any(not isinstance(v, str) for v in result[key]):
                raise ValueError(f"{key} must be a list of strings.")
        pages = result["page_references"]
        if not isinstance(pages, list) or any(type(p) is not int or p < 1 for p in pages):
            raise ValueError("Page references must be a list of positive, one-based integers.")
    validate_criteria(criteria)
