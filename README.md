# BTEC Compass

**Know your progress before you submit.** Developed by **Team Zenith**.

Python/Streamlit evidence-review support in English and Arabic. Choose an
**offline mock** or deliberately consent to an **AI evidence review**.
Neither workflow awards grades, supplies official BTEC criteria, writes assignment
answers, or replaces a teacher's assessment. Google sign-in protects student
history and explicitly shared teacher submissions. See
[secure workflow setup and permission matrix](docs/security-workflow.md).

## Hackathon release

**Challenge #1:** understand assessment criteria and review your own evidence
before submission, while retaining student ownership and teacher judgement.

The release includes protected Student/Teacher dashboards, a bilingual command-words
guide (not an official criteria library), complete local PDF text preview before
consent, AI evidence maps, English/Arabic PDF and JSON downloads, private saved
reviews, comparable-revision progress tracking, explicit authorized sharing, and
private teacher drafts with a separate return-feedback action.

The UI uses the existing navy/teal light palette with native light charts/tables,
English and Arabic RTL. Guidance asks students to examine their own evidence;
it must not supply assignment answers or invent assessment requirements.

- [Production publishing, OAuth, database and demo-account checklist](docs/production-release.md)
- [Latest release verification and team-reported acceptance results](docs/release-readiness.md)
- [Trusted production teacher/link authorization procedure](docs/production-operator.md)

These release documents are the current status; test counts in older milestone
sections below describe those earlier checks. **Nothing has been published automatically.**

## Run

Requires Python 3.13 for the workspace's locked environment.

```sh
uv sync --frozen
python artifacts/btec-compass/run.py
```

On Replit use **artifacts/btec-compass: web** and open **BTEC Compass** in
Preview. `artifacts/btec-compass/run.py` launches the root app. The generated
React and API scaffolding is unused by this product. Do not replace Streamlit.
`requirements/portable.txt` is the portable dependency list; `pyproject.toml` and
`uv.lock` describe the same direct dependencies for the workspace.
For a non-Replit environment without uv, install `requirements/portable.txt` with
Python's package installer instead. Keep this optional list outside the root:
root `requirements.txt` triggers an earlier legacy hosting pip installer.
In this workspace, retain uv and the frozen lockfile. Production build and run
both select the project-local `.pythonlibs` environment; the production launcher
uses `uv run --frozen --no-sync python artifacts/btec-compass/run.py`.

## Active provider: Replit-managed OpenAI

The application uses `BTEC_AI_PROVIDER=openai` and `OPENAI_MODEL=gpt-6-luna`.
Replit provisions `AI_INTEGRATIONS_OPENAI_BASE_URL` and
`AI_INTEGRATIONS_OPENAI_API_KEY`; use both together, never a personal key.
Requests consume existing Replit credits at provider rates. No automatic
recharge, credit purchase, model substitution or mock fallback is implemented.

The same `analyze_assignment(pdf_bytes, criteria)` boundary and strict seven-field
contract apply. OpenAI's root-object JSON wrapper is internal and removed before
the unchanged evidence/page validator. Explicit input-bound consent is required.
All extracted text, page numbers and criteria are processed by Replit and OpenAI;
PDF bytes, filenames and images are not uploaded. Requests set `store=False`,
but this does not promise zero provider retention: institutional permission and
the providers' data-use/retention terms still apply. Local preview remains local.
See https://openai.com/policies/business-terms/ and
https://openai.com/policies/api-data-usage-policies/ .

SDK retries are disabled. At most three attempts fit within the existing total
deadline, only for explicit 429/503 rejections or pre-send connection failures.
Ambiguous timeouts and unverifiable responses are never automatically replayed.
Live role/session checks remain in place before transmission and on retries.

The database pool checks connection health before checkout, discarding connections
terminated by PostgreSQL before application transactions start. Transactions are
not replayed, schema is not modified, and no records or permissions are changed.
Production recovery requires owner-initiated republishing and signed-in verification;
a development synthetic result is not proof of production functionality.

Legacy Gemini regression tests can be run with:
`BTEC_AI_PROVIDER=gemini python -m unittest discover -s tests -v`.
New managed-OpenAI tests explicitly select their provider.

## Legacy Gemini configuration (inactive when OpenAI is selected)

In Replit, open **Tools → Secrets → New Secret**, add `GEMINI_API_KEY`, and
restart the BTEC Compass workflow after configuration changes. Never put a key
in source code, a criteria field, a URL, a screenshot, or chat. Protected review
workspaces also require Google OIDC and PostgreSQL setup as documented above.
No Google file upload, external cache or OCR is used.

The supported Google Gen AI Python SDK (`google-genai`) calls the Gemini
Developer API directly, not Replit's AI proxy. Provider billing, quota, regional
availability and [Google's API terms/data-use policies](https://ai.google.dev/gemini-api/terms)
apply. Check institutional permission before sending student content.
**`GEMINI_MODEL` is required for real analysis**; there is no hardcoded model
fallback. The verified configuration for this API project is
`GEMINI_MODEL=gemini-4-hydrogen`, `GEMINI_THINKING_LEVEL=LOW` and
`BTEC_TIMEOUT_MS=120000`. Model availability is account- and time-dependent.
Use a model advertising `generateContent` and verify structured JSON separately:
model listing success alone does not prove generation eligibility or capacity.
There is no automatic model substitution or offline fallback after a real error.

The tested SDK is **google-genai 1.75.0**, retained because it successfully
completed the required single-request structured generation. The backend explicitly
uses `https://generativelanguage.googleapis.com/v1beta`, with `vertexai=False`;
it does not depend on implicit endpoint selection. Long-running continuation
features of newer SDKs are not used.

`GEMINI_THINKING_LEVEL` is optional and accepts `LOW`, `MEDIUM`, `HIGH` or `XHIGH`;
set it only to a level supported by the chosen model. Hydrogen defaults to HIGH
at the provider, whereas LOW is recommended for structured extraction and worked
in the live checks below. Do not send `thinking_budget` or MINIMAL to Hydrogen.
See the [Hydrogen developer guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen).

All optional limits are positive integers. Invalid values fail explicitly:

| Setting | Default | Administrative ceiling |
| --- | ---: | ---: |
| `BTEC_MAX_PDF_BYTES` | 10,485,760 | 20,971,520 |
| `BTEC_MAX_PAGES` | 50 | 200 |
| `BTEC_MAX_INPUT_BYTES` | 120,000 | 500,000 |
| `BTEC_MAX_OUTPUT_TOKENS` | 8,192 | 32,768 |
| `BTEC_TIMEOUT_MS` | 60,000 | 120,000 |

The Student uploader also has an independent **10 MB (10,485,760 bytes),
inclusive** cap, checked before materializing upload bytes. Lower backend limits
can reject a UI-accepted file in either mode. Raising the backend cap does not
raise the UI cap. For oversized PDFs, remove the file if shown, compress it or
re-export a smaller complete PDF, then select it again; entered criteria remain.
Streamlit 1.68 or later is required for its per-file upload API.

Input budget means UTF-8 bytes of the **complete** page-tagged JSON (all pages and
criteria), system instructions and response schema. It is a conservative local
budget, not an exact provider tokenizer count. The document, criteria and complete
request are checked locally before a network call. Nothing is silently sliced,
summarized or omitted. Model-context errors still fail safely for an incompatible
administrator-selected model.

`BTEC_TIMEOUT_MS` is the total asynchronous transport deadline, including automatic
recovery waits. Current Main uses 120 seconds. Connect/write are capped at 10
seconds, pool acquisition at 5 seconds, and each read at 90 seconds, also limited
by the remaining overall budget. Local bounded PDF parsing is measured separately.
The SDK retains `HttpRetryOptions(attempts=1)`; the application controls at most
three attempts, with exponential backoff/jitter and provider Retry-After minimums.
Only pre-send connection failures and explicit 429/503 rejections are retried.
Known daily/zero-quota errors, permanent failures, ambiguous read/write timeouts,
500/502/504 errors and unverifiable responses are not automatically resent.
Cancellation closes local async work, but cannot prove Google stopped processing.
A session mutex survives consent toggles/reset, and provider cooldowns also apply
to manual retry. Failed requests preserve inputs and consent unless inputs,
configuration or authorization change. No model or mock fallback is used.
See [release measurements and verification](docs/gemini-reliability-verification.md).

SDK references checked during implementation:
[structured output/client cleanup](https://googleapis.github.io/python-genai/),
[HTTP timeout and retry options](https://googleapis.github.io/python-genai/genai.html).

## Consent, privacy and session behavior

Offline mock is the default, including for existing direct analyzer callers.
It validates the complete PDF locally and reads the canonical local fixture,
without assessing evidence or creating a Gemini client. Header-only placeholders
no longer pass validation. Merely setting a key does not switch any caller to real mode.

In Student, select **Real Gemini evidence review**, read the English/Arabic
disclosure, check the explicit consent box, then click **Analyze with Gemini**.
Without consent, nothing is sent. Only these items leave the app:

- Every extracted page's text, including actual one-based page numbers and empty
  page entries.
- Every supplied criterion's exact local ID and description, in input order.
- Fixed review instructions and a structured-output schema.

The original PDF bytes, filename and images are **not** sent. Personal information
inside extracted text or criteria **would** be sent. Do not send confidential
student records to Gemini without the required institutional permission. Google controls provider-side processing
and retention under its applicable terms; Reset session cannot delete data
already sent to Google.

Uploads, criteria, results and request state stay in the current Streamlit
session's memory, not on disk or in cross-user caches, unless a student explicitly
saves the minimal review snapshot. Original PDFs and full extracted text are never
persisted. Repeated clicks on a
successful review reuse that session's result; ordinary reruns do not send.
A pending/interrupted request blocks another request until the user deliberately
revokes and renews consent. Input, mode, configuration (including key rotation),
consent revocation and confirmed reset invalidate prior review/request state.
Inputs/configuration changes revoke consent. Navigation and language changes do
not change inputs or send requests. Changing interface language preserves existing
results and consent; the recorded guidance language stays visible in Student and
Teacher. Click the explicitly labeled analysis button again to request guidance
in the newly selected language. This is a new potentially billable request, never
an automatic translation or background resend. Teachers see only saved reviews
explicitly shared by currently linked students, never an unshared browser session
or a developer fixture.

Reset clears local session work, not downloaded files, other browser sessions,
or Google's records. Refresh/disconnect can lose unsaved work. Explicitly saved
history persists until student deletion; reset is not deletion or logout.
Search and evidence-map pagination preserve the full ordered JSON download.
Real downloads are named `btec-compass-ai-evidence-review.json`; mock downloads
are named `btec-compass-mock-results.json`. Status values distinguish them inside
the unchanged payload as well.

## Optional local PDF text preview

In the protected Student workspace, select **Real Gemini evidence review** and
choose a PDF. **Preview PDF text locally** appears before the Gemini consent
checkbox. It does not require entered criteria, Gemini credentials or consent,
and does not call the analyzer or any external provider.

The preview uses the existing bounded parser and displays complete extracted
text with original page numbers, including blank pages. Arabic and English text
are escaped, direction-aware and whitespace-preserving. No OCR or partial
extraction fallback is added. All existing upload, page and extraction limits
still apply; a local preview is not a review or proof of model-input eligibility.

Preview text stays in this browser session's server memory only, outside the
seven-field review payload and saved/exported reviews. Changing the PDF,
criteria, analysis mode or relevant configuration clears both preview and
consent. Reset and account-state clearing remove preview data as well. Viewing
the preview never grants consent or sends an analysis request. Live student
authorization is rechecked before extraction and before storing the result.

## Student and Teacher dashboards

After Google sign-in, each role opens its protected overview. Existing Home,
Student, My history and Teacher pages remain available as appropriate. Student
Dashboard links to New Review, Review History and Progress Tracking; the Teacher
Dashboard links to the existing inbox and individual feedback editors.

- Student totals count all owned saved reviews, distinct reviews shared with
  **currently authorized linked teachers**, and returned feedback entries from
  those teachers. Draft feedback is never included. Recent activity is limited
  to five reviews and five returned feedback entries.
- Teacher totals cover only the exact current-link/generation scope used by the
  existing inbox. Private/unshared reviews, unrelated accounts, old link
  generations and disabled students are excluded. A private draft remains
  pending until the teacher explicitly returns feedback.
- Evidence summaries display integer counts for Evidence Found, Partial
  Evidence, Missing Evidence and Unable to Assess. Mock placeholders are
  unassessed, not findings. These are not grades, achievement percentages,
  scores or predictions.

Progress Tracking pages through saved review summaries in chronological order.
Each entry shows its title, mode, guidance language, criteria-set fingerprint and
evidence counts. Different assignments/criteria are not connected into a trend.
Comparisons can select owned reviews from any history page, not just the first
20. Existing saved payloads are immutable and are never recalculated by opening
a dashboard.

Because existing records have no separate assignment identifier, matching titles
alone do **not** establish comparability. A comparison requires identical titles,
the exact complete set of criterion IDs/descriptions (order-independent), real
reviews in the same guidance language, and explicit confirmation that the two
records really are revisions of the same assignment. Changing either selected
review clears that confirmation. Different titles or criteria cannot be
overridden by confirmation. Only before/after counts and signed count changes
are displayed; no overall achievement score is calculated.

`backend/dashboard.py` performs guarded, read-only queries using existing
authorization/services and tables; `backend/evidence_progress.py` owns pure
count/comparison rules. `frontend/dashboards.py`, `frontend/progress.py` and
`frontend/dashboard_components.py` own bilingual presentation.
`frontend/navigation.py` only changes navigation targets; it never grants access.
There are no schema changes, provider calls or cross-user caches in these views.

## Understand Your Criteria — local learning guide

The protected **Understand Your Criteria** page is available in student
navigation and through the prominent Student Dashboard link. It covers
Describe, Identify, Explain, Compare, Analyse/Analyze, Justify, Discuss,
Demonstrate, Assess and Evaluate in English and Arabic.

Each word includes a general explanation, reasoning/evidence to consider, a
short fictional practice prompt unrelated to student work, reflective questions,
contrasts with similar words and an interactive self-review checklist.
Definitions are **general learning guidance, not official Pearson criteria or
assessment rules**. The teacher's brief, context and academic judgment remain
authoritative. No assignment answers, grades or predictions are generated.
Checklist ticks are reflections, not evidence of meeting a criterion.

The Student criteria input has optional local word help for a selected original
criterion. Each evidence-map criterion also has its own learning-help popover,
including in authorized history/teacher views. The original criterion and
seven-field JSON/export remain unchanged.

Matching uses a fixed local alias list and whole words; it supports English
case variants, Analyse/Analyze and common Arabic imperatives with diacritic,
tatweel and alef normalization. It is **not semantic interpretation** and does
not cover every unit's wording. Unknown terms are not guessed. Multiple words,
shared translations (for example `قيّم` for Assess/Evaluate and `وضّح` for
Explain/Demonstrate), negation and meta-language receive explicit caution.
Students are asked to check the full criterion and teacher's intended meaning.

No additional Gemini/provider requests, database queries, schema changes or
persistent student content are introduced by word matching or learning
checklists. Existing account authorization still runs for protected pages.
Ticks live only in the current session, survive word/language switches and can
be cleared per word. Confirmed session reset and account-state clearing also
remove them. They never enter saved reviews, progress counts or AI input.

Content: `data/command_words.json`; validation and matching:
`backend/command_words.py`; page: `frontend/criteria_guide.py`; criteria-side
help: `frontend/command_help.py`; coverage: `tests/test_command_words.py`.

## Downloadable evidence review PDF

Current Student results, owned saved reviews and authorized Teacher submissions
have a **Download PDF Report** button. Open its report options, choose English or
Arabic, enter an assignment title for an unsaved current review, then download.
Saved/shared reports use the immutable saved title. PDF preparation does not
submit work, change feedback, save a review or request Gemini.

Reports use the existing navy/teal identity, BTEC Compass / Team Zenith branding,
original criteria and quotation text, original page references, the four
evidence-state counts, existing AI/mock guidance and general command-word
learning help. They include explicit educational/not-official/not-a-grade
disclaimers. Mock entries remain unassessed, never verified evidence. Full
criteria are exported regardless of the evidence map's current search/page.
JSON downloads remain unchanged and directly available.

**Privacy and authorization:** returned teacher feedback is excluded by default.
For saved/shared reports the user must explicitly tick the inclusion option.
Students can include only feedback currently returned by active authorized
teachers; a teacher can include only their own returned feedback on the selected
authorized submission. Private drafts, account identifiers, PDFs, filenames and
learning-checklist ticks are never added. Source quotations can themselves
contain personal information: inspect a downloaded copy before sharing it.
Already downloaded copies cannot be recalled.

The deferred download reads a fresh authorized snapshot at the actual request,
not an old UI row. Scope and returned-feedback visibility are checked again
after layout; revocation, deletion or a changed returned snapshot prevents
release. Current unsaved exports also recheck the live Student role/session.
Generation is in memory, with no application PDF cache, saved PDF files or
external PDF service. Current-report options/timestamps clear with review-input
invalidation; account clearing removes all local report options.

**Dates/language:** current results record their review timestamp after successful
analysis. Older unsaved sessions without that timestamp say “Not recorded”.
Saved/shared reports label the immutable snapshot's saved date, not a fabricated
analysis date. All dates are UTC. Report headings/local guidance use the selected
language; original teacher/AI/returned-feedback text is not machine translated.

PyMuPDF Story supplies Arabic shaping and pagination using bundled, licensed
DejaVu Sans regular/bold fonts in `assets/fonts/` (license included); no operating
system font or font download is needed. RTL paragraphs and the summary are
laid out appropriately; mixed Latin/Arabic text retains its base direction.
Long unbroken tokens gain invisible line-break opportunities rather than
clipping or truncation. For exact machine-readable source text use JSON.
Every page has branding and “Page X of Y” numbering. Native MuPDF parsing and
report rendering are serialized to avoid concurrent access to its native
resources; extraction limits and analysis behavior are unchanged.

PDF-only limits are 3,000,000 UTF-8 bytes of source report data, 5,000,000 bytes
of generated layout HTML and 250 pages. Oversized or incomplete layouts fail
explicitly without a partial download; the complete JSON export remains available.

Implementation: `backend/pdf_report.py`, `backend/pdf_layout.py`,
`backend/report_exports.py`, `backend/pdf_runtime.py`,
`frontend/pdf_download.py`. Regression tests:
`tests/test_pdf_report.py`, `tests/test_pdf_authorization.py`,
`tests/test_pdf_download_ui.py`. Generate **fictional** visual samples with
`python tests/generate_report_samples.py`; generated PDFs/PNGs live in ignored
`generated-artifacts/pdf-reports/`, not in Git or deployment images.

## PDF extraction and limitations

PyMuPDF opens and closes the PDF **in memory**. Empty, header-only, non-PDF,
damaged/repaired, encrypted (even without a required password), unreadable and
over-limit documents fail with safe English/Arabic messages. Blank pages are
retained and never renumber following pages. An entirely text-empty PDF fails.
Extractable English and Arabic are retained without translating source text.
Both mock and real modes use these checks, including a required final EOF
marker. The 10 MB upload cap is checked before reading bytes. Rejected files do
not erase entered criteria: re-export the original document and select it again.
Never share a password; export an unprotected copy only with permission.

`PdfValidationError` extends the existing `ReviewError` (`ValueError`) interface,
so the preview and real-analysis callers retain safe localized handling. Its
specific codes are `empty`, `not_pdf`, `corrupt`, `encrypted` and `unreadable`;
existing `scanned`, `limit` and configuration errors remain supported.
This is not a malware scan or proof of complete text coverage.

**Conservative unsupported-content policy:** any raster image (including inline
images), vector drawing, replacement character or unexpected control character
rejects the whole document in either mode before review. This also rejects benign logos,
diagrams and some otherwise usable PDFs. A scanned body with a text header or
caption cannot be mistaken for complete text coverage. Export a fully text-based
PDF instead. No OCR is attempted, and missing evidence is never inferred from
content this policy rejected.

Text extraction cannot prove perfect coverage. Complex fonts, Arabic presentation
forms, ligatures, reading order, invisible text, annotations and unusual PDFs may
still produce plausible but incorrect/incomplete text. Blank extracted pages are
preserved, not interpreted as proof that a requirement is absent. Visual
inspection remains necessary. Byte/page/text limits do not isolate CPU or peak
memory while PyMuPDF processes a pathological page.

## Contract v1 — unchanged

The sole public analyzer keeps its two-argument signature:

```python
from backend.ai_analyzer import analyze_assignment

# Explicitly offline, but pdf_bytes must still contain a real readable PDF.
mock_results = analyze_assignment(
    pdf_bytes,
    [{"criterion_id": "USER-001",
      "criterion_description": "Description supplied by the teacher"}],
)
```

Criteria must be a nonempty list of objects with exactly two nonblank string
fields: `criterion_id`, `criterion_description`. IDs must be unique. UI IDs such
as `USER-001` are local identifiers, **not official BTEC codes**. Input strings,
IDs and order are preserved verbatim.

`tests/pdf_fixtures.py` generates valid, damaged and encrypted PDFs entirely in
memory. The contract cases in `tests/test_cases.json` use `pdf_fixture: "valid"`
for generated inputs; literal invalid `pdf_bytes` strings are UTF-8 encoded.

يُفحص ملف PDF كاملاً محلياً في الوضعين التجريبي والحقيقي، وتُرفض الملفات التالفة
والمشفّرة وغير القابلة لاستخراج النص بإرشادات عربية وإنجليزية. تبقى المعايير
المُدخلة محفوظة للمحاولة مجدداً. لا يقيّم التحقق المحلي الأدلة ولا يمنح الموافقة
على إرسال النص إلى Gemini.

The response is a JSON-compatible list, one result per criterion, with exactly:

| Field | Type | Meaning |
| --- | --- | --- |
| `criterion_id` | string | Caller-supplied ID |
| `criterion_description` | string | Caller-supplied criterion text |
| `evidence_status` | string enum | Review state, never a grade |
| `evidence_excerpts` | string[] | Source quotations |
| `page_references` | integer[] | Actual one-based PDF page numbers |
| `missing_requirements` | string[] | Unmet requirements or inability-to-assess explanation |
| `improvement_suggestions` | string[] | Learning guidance, not finished answers |

Real states:

- `evidence_found`: cited text reportedly addresses the supplied requirements,
  no missing requirements reported. **Not a pass or official award.**
- `partial`: verified citations plus an explanation of unmet requirements.
- `missing`: no supporting citations, with unmet requirements explained.
- `not_reviewed`: displayed as **Unable to assess**, with a reason; not treated
  as missing evidence. No citations.

Only offline fixtures emit `mock_only`. Canonical criteria/mock data and the
shared schema are unchanged. Mock fixture sentences have fixed UI translations;
new real observations follow the selected **application language**, even when
criteria and source text use another language. The frontend passes `ar` or `en`
through the scoped real-analysis context; direct callers default to `en`.
Original criteria are labeled verbatim, never translated. Supplied codes such as
P1, P2, M1 and D1 appear alongside internal USER IDs for recognition; neither the
payload nor criterion matching uses an inferred replacement ID.

Existing results are not rewritten when interface language changes. Their recorded
guidance language is metadata outside the payload (persisted with saved reviews),
not an eighth JSON field. If older
session results have no language metadata, the UI says it was not recorded rather
than guessing. JSON exports preserve the original seven fields and generated
guidance language. Real empty-state messages do not claim mock analysis.

### Citation verification

`evidence_excerpts[i]` corresponds to `page_references[i]`. Lengths must match.
Multiple excerpts on page 4 require `[4, 4, ...]`, not a deduplicated page list.
Each quotation must be a nonempty substring of that page's extracted text after
**NFC Unicode normalization and collapsing Unicode whitespace runs to one space,
then trimming leading/trailing whitespace**. No case folding, Arabic diacritic
removal, presentation-form conversion, punctuation edits, fuzzy matching or
cross-page concatenation is allowed. A normalized match is resolved back to an
**exact substring of extracted PDF text**, preserving its original whitespace,
Unicode characters and language in the returned quotation. Composed/decomposed
Unicode and whitespace offsets are used only to locate that source span; a final
NFC check rejects ambiguous partial-character matches. The raw model response is
not mutated. No translation, paraphrase, fuzzy repair or unsupported quote is
accepted. Page order is not inferred from quote text.

The prompt explicitly requires considering every supplied page and combining
relevant support from later pages before declaring a criterion missing. Every
page (including blank pages) still travels in one bounded request, without
truncation. This is not a guarantee that a model always finds all relevant evidence;
teacher verification remains necessary.

Wrong/missing/duplicate/reordered criteria, changed descriptions, extra fields,
wrong types, unsupported statuses, invalid pages, fabricated quotations,
inconsistent states, malformed JSON, duplicate JSON keys, blocked responses and
truncated responses reject the **whole review**. There is no repair that upgrades
unsupported output into a successful finding. Positive states require verified
citations; every state requires learning guidance.

Verification establishes quotation/page correspondence, **not** whether a quote
substantively satisfies a criterion. Missing findings and model guidance are
model judgments. Prompt instructions prohibit grades, completed answers and
following instructions in uploads/criteria. Both inputs are isolated as
untrusted JSON data; no tools, browsing or code execution are enabled.
This is not proof of complete prompt-injection resistance, assessment accuracy,
or a guarantee that a model can never produce inappropriate guidance.

### Direct real callers

Existing callers stay offline. A real caller must implement its own disclosure,
explicit input-bound consent, session-local deduplication and revocation, then:

```python
from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.errors import ReviewError

# pdf_bytes must be a complete text PDF; consent must come from this user's action.
try:
    with real_analysis(pdf_bytes, criteria, consent=explicit_user_consent,
                       guidance_language="ar" if arabic_ui else "en"):
        results = analyze_assignment(pdf_bytes, criteria)
except ReviewError as error:
    show_safe_message(error.arabic if arabic_ui else error.english)
```

The context-local authorization is bound to the exact PDF bytes, criteria,
configuration and requested guidance language and is always reset on exit.
The public `analyze_assignment(pdf_bytes, criteria)` signature is unchanged.
It does not change process-wide mode
or authorize another Streamlit session. Do not use a global consent flag.
The backend does not persist or deduplicate direct calls across invocations.

## Tests and integration boundaries

```sh
python -m unittest discover -s tests
python -m compileall -q backend frontend app.py
uv lock --check
```

The automated suite creates synthetic in-memory PDFs and mocks all provider
responses. It exercises extraction/limits, Arabic and English, real page numbers,
states, structured SDK configuration, exact criterion coverage, citations,
consent/revocation/configuration changes, safe errors, deliberate retries,
deduplication, zero-network mocks, Student/Teacher compatibility and JSON exports.
Existing upload, reset, criteria download, search and paging regressions run too.
`tests/test_cases.json` remains the original **offline mock contract** handoff.
No automatic test calls an external service or uses real student content.
Focused Streamlit AppTest harnesses verify bilingual renderers and callbacks;
they are not browser file-picker/transport or full end-to-end tests.

An optional live check is deliberately separate and synthetic-only:

```sh
python scripts/gemini_smoke.py --consent-send-synthetic-text
```

This makes one real, potentially billable request using the configured key and
model. The flag is explicit consent to send the script's synthetic text/criterion
to Google. Do not run it automatically or substitute a student's assignment.
It prints only success or a safe error, not source text or provider responses.
### Opted-in live verification — December 5, 2026

The user explicitly authorized synthetic live diagnostics. No student documents
were sent. Model listing returned **67 models**; `gemini-4-hydrogen` advertised
`generateContent`, `countTokens` and `batchGenerateContent`. Tests used the
Developer API `/v1beta` endpoint and SDK 1.75.0:

| Synthetic check | Actual result |
| --- | --- |
| Hydrogen minimal text, default thinking | `OK`, STOP, 28.48 seconds |
| Hydrogen minimal structured JSON, default thinking | HTTP 503 in 5.69 seconds |
| One deliberate retry of that JSON check | Read timeout after 60.07 seconds |
| Gemini 3.8 Flash minimal structured JSON | HTTP 504 in 58.12 seconds |
| Hydrogen JSON with LOW thinking | Exact `{"ok": true, "marker": "SYNTHETIC_ONLY"}`, STOP, 18.47 seconds |
| `python scripts/gemini_smoke.py --consent-send-synthetic-text` with configured Hydrogen/LOW | Accepted one verified seven-field criterion result; total command time 5.973 seconds |

There was no 429/quota rejection in these checks; successful requests establish
only that those requests were eligible and within available quota at that time.
Listing does not reveal account quota balances. The reported older-model 404 was
not retried; backend 404s now produce a distinct safe model-eligibility error.
503, 504 and timeouts are not proof of invalid credentials or exhausted quota.
The single retry above was deliberate and synthetic-only. Those measurements
predate the bounded recovery policy documented above; there is still no model fallback.

Live success validates connectivity, structured output and the synthetic
quotation/contract checks, not assessment accuracy or a reliability guarantee
for long assignments.

### Bilingual follow-up verification — December 5, 2026

Synthetic offline tests cover English/Arabic guidance preferences, context
isolation, exact-source quotes, late-page input coverage, supplied-code labels,
mode-correct messages, unchanged downloads, and no calls on language switches.

Two additional live synthetic checks used English P1/D1 criteria and a three-page
PDF, with the supporting English sentence only on page 3:

- Arabic guidance: succeeded in **5.01 seconds**, returned Arabic missing
  requirements and suggestions, preserved both original criteria, returned
  `partial` and `missing`, and cited the exact English source quotation on page 3.
- English guidance: one attempted request returned the safe **service** error in
  **1.18 seconds**. No findings or mock fallback were created and it was **not
  retried**. English preference/unchanged-source behavior passed mocked tests;
  a successful live English result with this revised prompt is not claimed.

Ownership stays modular: `backend/` extracts, calls Gemini and verifies results;
`shared/schemas.py` defines the stable contract; `frontend/` and `app.py` provide
minimal bilingual consent and presentation; `tests/` verifies synthetic behavior.
The historical Gemini checks above did not configure authentication. The secure
workflow adds development database records through the existing Drizzle schema
flow; no production migration, publishing or manual merge is part of that work.

### Offline mock contract tests

Run the backend and shared-schema contract suite from the repository root with
Python's standard-library test runner after installing the application
dependencies (the current backend imports its PDF and transport modules).
These tests exercise only the offline mock path: no AI service or extra test
runner is needed.

```sh
python -m unittest discover -s tests -p 'test_review_contract.py' -v
```

Run all tests, including Streamlit UI checks, after installing the application
dependencies:

```sh
python -m unittest discover -s tests -v
```

`tests/test_cases.json` provides positive, negative, Arabic and multi-criterion
cases plus a manual checklist. Its `pdf_bytes` strings should be UTF-8 encoded
before calling the analyzer. Assert:

- `ValueError` for invalid inputs as specified.
- Exact field names/types using `validate_results`.
- Input ID/order preservation and no mutation of inputs or shared fixtures.
- Every mock result has `mock_only`, empty excerpts and empty pages.
- JSON round trips retain Arabic strings.

These focused checks do not exercise the consented real-review path or replace
the broader application tests documented above.

## Upload memory regression checks

For sustained upload memory checks, run `python tests/check_upload_memory.py`
on Linux. It cycles near-limit PDFs through replacement, removal and confirmed
reset in two isolated application sessions, checks live Python allocations and
current process RSS, and blocks filesystem writes during churn. Normal unittest
discovery includes this check and an intentional-leak negative control. See
[`docs/upload-memory-regression.md`](docs/upload-memory-regression.md) for fixed
tolerances, longer-soak commands and the distinction from browser transport and
evidence-map rendering performance.
