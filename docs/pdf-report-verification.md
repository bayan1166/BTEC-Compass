# PDF evidence review reports — verification

Checkpoint date: 2026-12-07 (Asia/Amman). Tests ran on 2026-12-06 UTC.
Foundation: verified Main `c6b315a`, with 138 tests.

## Delivered behavior

- Current Student results, owned saved reviews and authorized Teacher
  submissions expose **Download PDF Report**. The first button opens local
  options; the second downloads the generated PDF. Current reports require an
  explicit title. Saved/shared reports use the saved title and saved date.
- English/Arabic reports include branding, the four evidence-state counts,
  every original criterion, quotation text, original PDF page references,
  missing requirements, improvement suggestions and general command-word help.
  Original source-language text is not translated or rewritten.
- Offline mock evidence remains unassessed. Real-mode text matches are not
  claims about substantive correctness, attainment or grades.
- Returned teacher feedback is separate and opt-in. A student receives only
  currently authorized returned feedback; a teacher receives only their own
  returned feedback on the selected authorized submission. Private drafts,
  internal account identifiers and checklist ticks are not added to the PDF.
- Saved/shared data is fetched afresh on the actual download request. Access and
  returned-feedback visibility are rechecked after rendering before releasing
  bytes. Current exports recheck the live Student session/role.
- Generation uses memory only, local MuPDF and bundled licensed fonts. There
  are no extra Gemini calls, external PDF services or application PDF caches.
  Only the fictional visual-sample script writes ignored diagnostic PDF/PNG files.
- Long tokens wrap without visible content loss. Page numbering and branding
  repeat consistently. Width overflow, byte/page limits or incomplete layout
  fail explicitly, leaving the unchanged complete JSON export available.
- The only change to PDF parsing is a shared native-resource serialization
  decorator. Extraction logic and limits are unchanged.

## Exact automated results

Command: `python -m unittest discover -s tests -v`

**168 tests passed in 158.152 seconds. Zero failures, errors or skips.**

- All **138 existing tests** were preserved and passed; no existing test file
  was changed.
- **14 new rendering tests:** branding/date/count labels, Arabic glyph mapping
  and RTL placement, literal source/quotations/page references, HTML escaping,
  short-report completeness, long multipage reports, long tokens, mock status,
  separate feedback, offline/in-memory operation, invalid inputs, limits,
  missing-date honesty, unchanged JSON and serialized native operations.
- **10 new authorization tests:** owner/role/teacher scope, default feedback
  exclusion, opt-in returned-only inclusion, other-teacher isolation, unlinked
  visibility, post-layout revocation, draft changes, current Student access and
  deletion/invalid option denial. These used only synthetic development accounts,
  with existing fixture cleanup.
- **6 new UI tests:** explicit/deferred generation, required title/language,
  opt-in feedback, safe callback errors, input invalidation and unchanged JSON
  alongside full unfiltered PDF content.

Additional checks passed:

- Identical counts and aggregate content fingerprints across all six existing
  workflow tables before and after testing.
- Generated OAuth settings and `.replit` configuration remained byte-for-byte
  unchanged, including after the existing Streamlit workflow restarted.
- Python compilation, `uv lock --check`, `uv pip check`, `git diff --check`.
  No dependency or lockfile changes.
- Main public `/`, `/_stcore/health` and `/_stcore/host-config`: HTTP 200.
  The existing application workflow started without Python errors.

## Actual PDF visual inspection

Ran `python tests/generate_report_samples.py` and inspected rasterized pages
from the actual generated PDFs, not just their extracted text:

| Fictional sample | Pages | Final PDF bytes |
| --- | ---: | ---: |
| English | 2 | 85,698 |
| Arabic RTL | 2 | 91,049 |
| Long report | 9 | 113,445 |

Checked both-language content, connected Arabic glyphs, true RTL/mixed Latin
placement, reversed RTL summary order, UTC dates, teacher-feedback separation,
long-word wrapping, margins, continued text, and report page numbers. Fixed
implicit-font Unicode corruption and native layout clipping discovered in the
initial samples; added a terminal-content check to reject incomplete layouts.
All samples are explicitly fictional and contain no real accounts or assignments.
Generated files are ignored in Git and deployment packaging.

## Browser verification boundary

This run's screenshot capture stayed on the Streamlit loading skeleton, with
browser endpoint-response errors, despite the public HTTPS endpoints returning
200. Public-page visual rendering therefore was **not confirmed in this run**.
Protected report UI interactions were checked with Streamlit AppTest and actual
authorization services, not a real Google-signed-in browser download.
Authentication was not bypassed or reconfigured to work around the capture.

No additional project tasks, old-task merges, credential changes or publication.
