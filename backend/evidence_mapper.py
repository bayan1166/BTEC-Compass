"""Future deterministic evidence-mapping boundary, not used by the mock flow."""
from backend.pdf_parser import ParsedPage
from shared.schemas import Criterion, CriterionResult


def map_evidence(pages: list[ParsedPage], criteria: list[Criterion]) -> list[CriterionResult]:
    """Future: map real source excerpts to criteria without generating answers."""
    raise NotImplementedError("Evidence mapping is not connected in the foundation.")
