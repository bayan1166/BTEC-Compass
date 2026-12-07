"""Stable two-argument boundary; offline by default, explicit scoped real consent."""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
from copy import deepcopy
from pathlib import Path
from time import perf_counter

from shared.schemas import Criterion, CriterionResult, validate_criteria, validate_results
from backend.config import configuration_identity, load_config
from backend.errors import failure
from backend.pdf_parser import parse_pdf
from backend.evidence_mapper import map_evidence
from backend.gemini_transport import generate_review, request_budget
from backend.analysis_runtime import stage

FIXTURE = Path(__file__).resolve().parents[1] / "data" / "mock_results.json"
_authorization = ContextVar("review_authorization", default=None)
_guidance_language = ContextVar("review_guidance_language", default="en")


def input_identity(pdf_bytes: bytes, criteria: list[Criterion]) -> str:
    return sha256(pdf_bytes + json.dumps(criteria, ensure_ascii=False).encode()
                  + configuration_identity().encode()).hexdigest()


@contextmanager
def real_analysis(
    pdf_bytes: bytes, criteria: list[Criterion], *, consent: bool,
    guidance_language: str = "en",
):
    """Caller must show disclosure and obtain consent before entering this scope.

    Authorization is context-local and bound to exact content and configuration.
    It is reset even on failure; never set a process-wide mode for Streamlit users.
    """
    if consent is not True:
        raise failure("consent")
    if guidance_language not in ("en", "ar"):
        raise ValueError("Guidance language must be en or ar.")
    token = _authorization.set((input_identity(pdf_bytes, criteria), guidance_language))
    language_token = _guidance_language.set(guidance_language)
    try:
        yield
    finally:
        _guidance_language.reset(language_token)
        _authorization.reset(token)


def analyze_assignment(pdf_bytes: bytes, criteria: list[Criterion]) -> list[CriterionResult]:
    """Return contract v1. Real calls require the disclosed real_analysis scope.

    Both modes require a readable, unencrypted PDF. Outside that scope results
    come only from the offline canonical fixture; no evidence is assessed.
    No environment variable silently switches existing callers to network analysis.
    """
    validate_criteria(criteria)
    if _authorization.get() is not None:
        if _authorization.get() != (input_identity(pdf_bytes, criteria), _guidance_language.get()):
            raise failure("consent")
        config = load_config(require_model=True)
        # Bound criteria before PDF work or external calls, without truncation.
        if len(json.dumps(criteria, ensure_ascii=False).encode()) > config.max_input_bytes:
            raise failure("limit")
        pages = parse_pdf(pdf_bytes)
        started = perf_counter()
        contents = json.dumps({
            "preferred_guidance_language": _guidance_language.get(),
            "criteria": criteria, "source_pages": pages,
        }, ensure_ascii=False)
        size = request_budget(contents)
        if size > config.max_input_bytes:
            raise failure("limit")
        stage("prepared", seconds=perf_counter() - started,
              input_bytes=size, criteria=len(criteria))
        response = generate_review(contents, config)
        # Key/config changes during an in-flight request must not accept stale results.
        if _authorization.get() != (input_identity(pdf_bytes, criteria), _guidance_language.get()):
            raise failure("consent")
        started = perf_counter()
        results = map_evidence(pages, criteria, response)
        stage("validated", seconds=perf_counter() - started)
        return results
    parse_pdf(pdf_bytes)
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    validate_results(fixture)
    if any(row["evidence_status"] != "mock_only" or row["evidence_excerpts"]
           or row["page_references"] for row in fixture):
        raise ValueError("The offline fixture must contain only uncited mock results.")
    template = fixture[0]
    results = []
    for criterion in criteria:
        result = deepcopy(template)
        result.update(criterion)
        results.append(result)
    validate_results(results)
    return results
