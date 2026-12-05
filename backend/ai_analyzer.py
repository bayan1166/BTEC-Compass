"""Mock implementation only. No Gemini SDK, external requests, or grading."""
import json
from copy import deepcopy
from pathlib import Path

from shared.schemas import Criterion, CriterionResult, validate_criteria, validate_results

FIXTURE = Path(__file__).resolve().parents[1] / "data" / "mock_results.json"


def analyze_assignment(pdf_bytes: bytes, criteria: list[Criterion]) -> list[CriterionResult]:
    """Return one mock result per supplied criterion, preserving IDs and order.

    pdf_bytes must be non-empty PDF-like bytes. Only the header is checked;
    neither text extraction nor evidence assessment happens in this version.
    """
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes:
        raise ValueError("Provide non-empty PDF bytes.")
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError("The file must have a PDF header.")
    validate_criteria(criteria)
    template = json.loads(FIXTURE.read_text(encoding="utf-8"))[0]
    results = []
    for criterion in criteria:
        result = deepcopy(template)
        result.update(criterion)
        results.append(result)
    validate_results(results)
    return results
