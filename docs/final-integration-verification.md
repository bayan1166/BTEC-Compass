# BTEC Compass — Final integration verification

**Team:** Team Zenith  
**Date:** 2026-12-06  
**Scope:** Main after the secure Student/Teacher workflow and synthetic QA fixture
pack were merged. Existing Google OAuth and Gemini configuration were preserved.

## Outcome

**83 automated tests executed: 83 passed, 0 failed, 0 errors, 0 skipped.**
The complete suite finished in **25.856 seconds**.

One additional, explicitly synthetic live Gemini smoke check succeeded. The
running Main homepage rendered successfully through the Preview proxy.

No implementation bugs or integration failures were reproduced. No application
source, UI, authentication settings, credentials, schema, dependencies, or data
migrations needed changes. This report is the only added deliverable.

**Assessment:** suitable as a verified hackathon demonstration baseline, with
the live-browser and assessment-quality limitations below. This is not a
production security certification or proof of reliable academic judgment.

## Actual commands and results

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests -v` | PASS: 83 tests, 25.856 s, no failures/errors/skips |
| `uv lock --check` | PASS: current lockfile, 57 resolved packages |
| `uv pip check` | PASS: 57 installed packages compatible |
| `python -m compileall -q backend frontend shared app.py scripts` | PASS |
| Import all modules in `backend`, `frontend`, `shared` | PASS: 18 package modules |
| `pnpm run typecheck` | PASS: shared libraries, API, Python web wrapper, mockup sandbox and scripts |
| `python scripts/gemini_smoke.py --consent-send-synthetic-text` | PASS: one verified criterion result accepted |
| Read-only database queries before and after suite | PASS: six workflow tables had identical counts and aggregate content fingerprints |
| Current configured secret-value check in tracked files under 2 MB | PASS: no configured secret value found |
| Generated Streamlit auth file safeguards | PASS: ignored, untracked, permission mode `0600`; configured callback and client unchanged |
| Existing `artifacts/btec-compass: web` service | RUNNING: `python run.py` |
| Main Preview screenshot | PASS: homepage and Google sign-in control rendered |

The suite log was captured at `/tmp/compass-integration-suite.log` for this
session. Temporary logs are not durable release artifacts and are not included
in the checkpoint.

## Test breakdown

| Module | Tests passed |
| --- | ---: |
| `test_bilingual_guidance` | 6 |
| `test_criteria_download` | 4 |
| `test_criterion_search` | 10 |
| `test_evidence_paging` | 8 |
| `test_gemini_transport` | 6 |
| `test_pdf_upload_limit` | 5 |
| `test_qa_fixture_pack` | 3 |
| `test_real_evidence` | 6 |
| `test_real_extraction` | 6 |
| `test_real_workflow` | 7 |
| `test_secure_workflow` | 18 |
| `test_session_reset` | 4 |
| **Total** | **83** |

QA scenarios within individual tests are subtests, not additional test-method
counts. The merged pack checks fixture hashes, six valid English/Arabic fixture
cases, and two invalid fixture cases with safe bilingual errors. Its scenario
coverage includes complete, partial, missing, irrelevant, prompt-injection,
empty and corrupted input.

## Verified integration behavior

### PDF and AI contract

- English and Arabic extraction, actual one-based page references and blank-page
  numbering.
- Empty, invalid, damaged and encrypted documents; scanned/image/vector-only or
  mixed unsupported coverage; configured input size, page and text limits.
- Documents closed on successful and failed extraction.
- The unchanged seven-field result contract, exact criterion coverage and
  ordering, all four real evidence states, and explicit offline mock status.
- Excerpt/page pairing, repeated page references and conservative quotation
  normalization. Fabricated quotations, wrong pages, inconsistent states and
  malformed provider output are rejected in deterministic tests.
- Input-bound consent, consent revocation and configuration changes,
  session-local deduplication, safe failures, deliberate retries and no silent
  mock fallback after real errors.
- Structured SDK request configuration, missing credentials and provider-error
  handling through mocked transport tests.
- Student/Teacher result rendering, bilingual guidance and original-payload JSON
  exports, including Arabic text.
- Offline mock workflow is tested with network connections blocked.

The live smoke test used the existing `gemini-4-hydrogen` / `LOW` configuration.
It sent only the script's fixed synthetic PDF text and developer criterion.
One actual provider request returned a result accepted by the shared schema and
source-citation checks. No student document was sent, and no fallback model was
selected.

### Authentication, permissions and persistence

- Synthetic service-layer identities exercise student-default accounts,
  server-controlled roles, linked-teacher sharing and cross-account denial of
  reading, sharing, exporting, editing or accessing private reviews.
- Teacher draft feedback remains private until explicitly returned; later draft
  edits do not overwrite the returned snapshot.
- Immutable saves and idempotent retries; concurrent save/share/feedback
  operations; optimistic feedback version conflicts.
- Link revocation/regrant, role and account disabling, expired/revoked sessions,
  other-tab logout and forged role/record identifiers.
- New-process persistence checks and focused bilingual Streamlit controls.
- Missing or invalid native-auth configuration fails closed.

Database tests created uniquely identified synthetic accounts and associated
records, and cleaned only their own synthetic records. They did not reset the
database. Before/after read-only aggregate checks confirmed the exact contents of
all six existing workflow tables were unchanged, including account, session,
review, relationship, submission and feedback records.

### Runtime and configuration

The existing Streamlit service stayed running using its Python launcher. Preview
rendered the real public homepage and sign-in control, not an import-error page.
No application changes required a restart during this verification.

The working Google callback, client configuration, cookie secret and provider
secret were not modified or regenerated. Gemini settings were not changed.
Configured secret values were never printed. The current generated auth file
remains ignored, untracked and restricted to its owner.

## Automated versus live/manual verification

| Area | Evidence and limit |
| --- | --- |
| Extraction, citations, classifications and negative cases | Automated synthetic PDFs and mocked-provider tests |
| Permissions, sharing, private drafts and persistence | Automated real development-PostgreSQL transactions with synthetic principals |
| Auth claim checks and protected Streamlit screens | Automated synthetic claims and focused UI harnesses; not a real Google browser login |
| Google sign-in | User confirmed it works; this run preserved it but did not independently repeat account selection/cookie/nonce handling |
| Gemini | One real synthetic English review succeeded; not a broad accuracy or reliability benchmark |
| Public homepage | Actual running-app screenshot verified |
| Signed-in student/teacher browser journey | Not independently verified in a real browser during this run |
| Arabic UI and JSON | Automated focused renderer/export tests; no full mobile or cross-browser visual audit |
| Secret exposure | Current configured secret values checked against tracked files under 2 MB, plus generated-auth-file safeguards; not a Git-history/log scan or penetration test |

## Remaining limitations and release conditions

1. **No known implementation blocker was reproduced.** All discovered automated
   tests passed without deletion, weakening, skipping or modification.
2. Before claiming full end-to-end acceptance, demonstrate the signed-in
   Student → save → authorized share → Teacher draft → explicit return →
   Student feedback flow in standalone browsers with consenting test accounts.
   Existing user accounts were not impersonated or altered for a browser test.
3. No teacher-reviewed assessment-accuracy validation was performed. Evidence
   classification relevance and learning guidance still require human review.
4. Exact source matching rejects fabricated quotations, but cannot prove that a
   quotation substantively satisfies a criterion. Prompt instructions prohibit
   grades and assignment answers; finite mocked tests and one smoke request do
   not guarantee every future model response obeys those instructions or resists
   all prompt injection.
5. Scanned/image-only documents remain intentionally unsupported without OCR.
   This is a disclosed product boundary, not a newly found regression.
6. Provider availability, rate limits, larger documents, load, mobile browser
   upload transport and cross-browser auth behavior were not benchmarked here.
   No credentials, model settings or limits were changed to obtain a pass.
7. Public production deployment was not attempted. No production availability,
   production OAuth callback, or production-data migration behavior is claimed.

## Stable checkpoint

This report and the verified application baseline are recorded in a Git
checkpoint named **`btec-compass-verified-2026-12-06`** after the checks above.
This is a code/report reference, not a database backup or a publication.

No additional project tasks were created, no other tasks were merged, and the
application was not published.
