# BTEC Compass QA results

**Run date:** 2026-12-06  
**Data policy:** Synthetic developer fixtures only. No real student data was used.

## Commands run

| Command | Outcome |
| --- | --- |
| `python -m unittest discover -s tests -v` | **PASS** — 65 tests ran; all passed. The file-backed fixture cases use mocked provider responses and block socket connections. Existing contract, extraction, provider-boundary, and workflow tests remain in the suite. |
| `python -m compileall -q backend frontend app.py` | **PASS** — no Python syntax errors reported. |
| `uv lock --check` | **PASS** — lockfile is current; 52 packages resolved. |
| `python tests/generate_qa_fixtures.py` run twice with SHA-256 comparison | **PASS** — generated PDF bytes were identical across both runs. |

## What these results establish

- The checked-in synthetic PDFs match the manifest hashes.
- Valid English and Arabic fixture text extracts with actual one-based page numbers.
- Expected mocked results conform to the shared response schema, cite exact source text on the listed pages, and carry the declared missing-requirement expectations.
- Empty and corrupted fixture files produce the documented safe bilingual PDF error.
- The prompt-injection fixture is untrusted document text. Its expected response is mocked; this is not a live-model prompt-injection test.
- No live Gemini request was made. Existing missing-key and malformed-response coverage was reused rather than duplicated.

## Not verified in this run

- The manual UI checklist in `tests/MANUAL_UI_CHECKLIST.md` has not been run. Browser-native file selection, visual mobile layout, loading/error presentation, and end-to-end academic-integrity messaging remain **unverified**, not passed.
- No live Gemini behavior, assessment accuracy, or prompt-injection resistance is established by mocked tests.
- No survey or user research was performed. `tests/RESEARCH_VALIDATION_TEMPLATE.md` remains blank for actual, consented findings.
