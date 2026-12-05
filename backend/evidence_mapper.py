"""Strict provider-output verification, separate from model judgment."""
import re
import unicodedata

from backend.errors import failure
from backend.pdf_parser import ParsedPage
from shared.schemas import Criterion, CriterionResult, validate_results

REAL_STATES = {"evidence_found", "partial", "missing", "not_reviewed"}


def normalized(value: str) -> str:
    """NFC and collapse Unicode whitespace only; no case/diacritic/punctuation edits."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value)).strip()


def source_excerpt(quote: str, source: str) -> str:
    """Resolve a normalized match back to an exact substring of extracted text.

    NFD offsets let canonically equivalent composed/decomposed characters map
    back to original code points. The final NFC check fails closed on ambiguous
    partial characters or unusual combining-mark ordering. Whitespace spans
    retain the original PDF's newlines and spacing, not the model's formatting.
    """
    target = normalized(quote)
    if not target:
        raise ValueError()
    if quote in source:
        return quote
    chars, spans = [], []
    for match in re.finditer(r"\s+|[^\s]", source):
        chunk = " " if match.group().isspace() else unicodedata.normalize("NFD", match.group())
        for char in chunk:
            chars.append(char)
            spans.append((match.start(), match.end()))
    haystack = "".join(chars)
    needle = unicodedata.normalize("NFD", target)
    position = haystack.find(needle)
    while position >= 0:
        start = spans[position][0]
        end = spans[position + len(needle) - 1][1]
        exact = source[start:end]
        if normalized(exact) == target:
            return exact
        position = haystack.find(needle, position + 1)
    raise ValueError()


def map_evidence(
    pages: list[ParsedPage], criteria: list[Criterion], response: object,
) -> list[CriterionResult]:
    """Require complete ordered coverage and positional excerpt/page pairs."""
    try:
        validate_results(response)
        if len(response) != len(criteria):
            raise ValueError()
        sources = {page["page_number"]: page["text"] for page in pages}
        verified = []
        for result, criterion in zip(response, criteria):
            if any(result[key] != value for key, value in criterion.items()):
                raise ValueError()
            state = result["evidence_status"]
            if state not in REAL_STATES:
                raise ValueError()
            excerpts, refs = result["evidence_excerpts"], result["page_references"]
            if len(excerpts) != len(refs):
                raise ValueError()
            exact_excerpts = []
            for quote, page in zip(excerpts, refs):
                if page not in sources:
                    raise ValueError()
                exact_excerpts.append(source_excerpt(quote, sources[page]))
            if state in {"evidence_found", "partial"} and not excerpts:
                raise ValueError()
            if state in {"missing", "not_reviewed"} and (excerpts or refs):
                raise ValueError()
            if state == "evidence_found" and result["missing_requirements"]:
                raise ValueError()
            if state != "evidence_found" and not result["missing_requirements"]:
                raise ValueError()
            if not result["improvement_suggestions"]:
                raise ValueError()
            for field in ("missing_requirements", "improvement_suggestions"):
                if any(not value.strip() for value in result[field]):
                    raise ValueError()
            verified.append({**result, "evidence_excerpts": exact_excerpts})
        return verified
    except (ValueError, TypeError, KeyError):
        raise failure("response") from None
