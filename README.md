# BTEC Compass

**Know your progress before you submit.**  
Developed by **Team Zenith**.

An initial Python/Streamlit foundation to help BTEC students prepare assignment
reviews against teacher-supplied criteria and help teachers review supporting
evidence. **This is not the full application.**

## Run

Requires Python 3.11 or later.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8000
```

On Replit, use the configured **artifacts/btec-compass: web** run workflow and
open **BTEC Compass** in Preview. `artifacts/btec-compass/run.py` launches the
root Streamlit app through the registered web service. The automatically
generated React source in that folder is unused; no React frontend runs.
The JavaScript workspace scaffold is not needed to run Python locally.
`requirements.txt` is the portable dependency
list; `pyproject.toml` and `uv.lock` support this environment's package manager.

## Included and deliberately excluded

- English and Arabic UI, with RTL for Arabic; native Streamlit visual components.
- Home, Student and Teacher navigation. These are **views, not security roles**.
- Placeholder in-memory PDF upload and teacher-supplied criteria, one per line.
- Clearly labeled mock review and a JSON download.
- Teacher can inspect the current browser session or a developer mock fixture.
- No AI integration or network analysis calls. Gemini integration is future work.
- No authentication, complex database, final grades, generated answers, official
  criteria library, real text extraction, or real evidence decisions.
- PyMuPDF is installed for future extraction; its boundary explicitly raises
  `NotImplementedError`. The mock analyzer never calls it.

## Project structure and ownership

```text
app.py                       Frontend: entry point and navigation
frontend/
    home.py                  Frontend: homepage
    student.py               Frontend: PDF and criteria inputs
    teacher.py               Frontend: evidence-review view
    components.py            Frontend: bilingual shared result components
    styles.css               Frontend: direction-only RTL support
backend/
    pdf_parser.py            Backend: future PyMuPDF extraction boundary
    ai_analyzer.py           Backend: public analyzer, currently mock-only
    evidence_mapper.py       Backend: future mapping boundary
shared/
    schemas.py               Shared: typed contract and runtime validation
data/
    criteria.json            Shared: intentionally empty criteria collection
    mock_results.json        Shared: canonical mock result fixture
tests/
    test_cases.json          Testing: input/output cases and manual checks
README.md                    Shared: integration agreement
requirements.txt             Shared: Python dependencies
```

Package `__init__.py` files are included to make module imports explicit.

## Contract v1 — integration agreement

Every caller uses:

```python
from backend.ai_analyzer import analyze_assignment

results = analyze_assignment(
    pdf_bytes=b"%PDF-1.4\nplaceholder",
    criteria=[{
        "criterion_id": "USER-001",
        "criterion_description": "Description supplied by the teacher",
    }],
)
```

This header-only example is **not a real PDF**. Initial validation checks bytes
and the PDF header only, not whether the document can be parsed.

Input criteria are a non-empty list of objects with exactly two non-blank string
fields: `criterion_id` and `criterion_description`. IDs must be unique. UI IDs
such as `USER-001` are local identifiers, **not official BTEC codes**. Integrating
callers may supply their own IDs.

The response is a JSON-compatible **list of result objects**, one per input
criterion, preserving IDs, descriptions and order. Each object has exactly:

| Field | Type | Meaning |
| --- | --- | --- |
| `criterion_id` | string | Caller-supplied unique ID |
| `criterion_description` | string | Caller-supplied criterion text |
| `evidence_status` | string enum | Evidence-review state; never a grade |
| `evidence_excerpts` | string[] | Verbatim source excerpts when available |
| `page_references` | integer[] | One-based PDF page numbers when available |
| `missing_requirements` | string[] | Review observations, not assignment answers |
| `improvement_suggestions` | string[] | Review guidance, not completed answers |

The enum reserves `mock_only`, `not_reviewed`, `evidence_found`, `partial`,
and `missing`. **Only `mock_only` is emitted now.** A future
`evidence_found` value must not be treated as a pass, grade or official decision.
Empty lists mean no extracted observations; do not fabricate page references or
excerpts. Future integrations must preserve these field names and types.

The backend loads `data/mock_results.json` as the canonical template, copies
it independently for each input criterion, and validates the result with
`shared.schemas.validate_results`. The frontend consumes that exact return
value. The Teacher fixture preview uses the same file and validator; there is
no separate frontend-only response format.

Machine field names, enum values, and mock fixture guidance stay in English;
the UI translates the fixed mock guidance into Arabic. User-supplied criteria
are preserved verbatim. A future real analyzer will require a deliberate
localization policy rather than replacing arbitrary backend text in the UI.
`render_results` currently renders **mock results only**; extend it before
connecting any real evidence statuses.

## Three teammates working independently

1. **Frontend teammate** owns `app.py` and `frontend/`. Build navigation,
   accessibility, bilingual content and result rendering using the existing
   analyzer interface. Do not implement alternative mock responses.
2. **Backend teammate** owns `backend/`. Implement extraction, mapping and later
   Gemini behind `analyze_assignment(pdf_bytes, criteria)`, preserving contract
   v1. Keep the UI runnable in explicit mock mode until a deliberate integration
   switch is agreed. Do not add credentials or real AI calls to this foundation.
3. **Testing teammate** owns `tests/`. Turn the supplied JSON cases into
   automated checks; add PDF fixtures, parser error cases and localization
   checks. Header-only fixtures test the mock contract, not PyMuPDF parsing.

These are ownership boundaries, not tasks automatically started by the app.
Use separate branches for the three workstreams. Coordinate changes to
`shared/`, `data/`, `requirements.txt` and `README.md` before merging; agree on
contract changes together. Prefer additive internal changes behind the same
interface. Any incompatible contract change requires updating fixtures,
validation, UI and tests together. Each teammate can import the shared types
without importing Streamlit.

### Testing handoff

`tests/test_cases.json` provides positive, negative, Arabic and multi-criterion
cases plus a manual checklist. Its `pdf_bytes` strings should be UTF-8 encoded
before calling the analyzer. Assert:

- `ValueError` for invalid inputs as specified.
- Exact field names/types using `validate_results`.
- Input ID/order preservation and no mutation of inputs or shared fixtures.
- Every mock result has `mock_only`, empty excerpts and empty pages.
- JSON round trips retain Arabic strings.

No full end-to-end suite is claimed in this foundation.

## Initial data and privacy

`data/criteria.json` is an empty initial JSON collection: no official BTEC
criteria are invented or bundled. The developer fixture is a contract
placeholder, not an assessment criterion. The UI accepts teacher-provided text.
Both files are local initial data storage, not a database.

Uploads, entered criteria and results stay in Streamlit session memory. This app
does not save assignments to disk or send them to third parties. Results can be
downloaded explicitly. Browser sessions do not share submissions; refreshing or
disconnecting can lose work. Changing an input removes its previous review.
Do not use the unauthenticated demo for confidential student records.

### PDF upload limit / الحد الأقصى لرفع PDF

Student accepts a single PDF up to **10 MB (10,485,760 bytes), inclusive**.
`frontend/student.py` sets the uploader's supported `max_upload_size` option
instead of using Streamlit's default large-upload limit. Streamlit 1.68 or later
is required for the supported uploader API used here. A defensive size check
also rejects oversized session uploads **before** calling `getvalue()` or the
shared analyzer. This is a per-file cap, not a server-wide memory quota.
Uploads remain in memory; no disk storage or external services are added.
The analyzer still receives `analyze_assignment(pdf_bytes, criteria)` unchanged,
and mock mode still checks only the PDF header, not document contents.

If a PDF is too large, remove it if shown, compress it or re-export a smaller PDF,
then select it again. Entered criteria are retained, so retrying does not require
resetting the session. The same limit and recovery instructions appear in both
English and Arabic beside the uploader, including when Streamlit rejects a file
before Python receives it.

تقبل واجهة الطالب ملف PDF واحداً بحجم **10 ميغابايت (10,485,760 بايت) أو أقل**.
إذا تجاوز الملف الحد، فأزله إن ظهر، واضغطه أو أعد تصديره بحجم أصغر، ثم اختره مجدداً.
تبقى المعايير المُدخلة محفوظة في الجلسة ولا يلزم إعادة ضبطها للمحاولة من جديد.
تبقى الملفات في ذاكرة الجلسة فقط؛ لا تُحفظ على القرص ولا تُرسل إلى خدمة خارجية.
لا يتغير عقد المحلل المشترك، ويظل الوضع التجريبي مقتصراً على فحص ترويس PDF.

Run `python -m unittest discover -s tests` for the upload boundary, bilingual
recovery, retry and existing session regressions. Upload tests use in-memory
`UploadedFile` objects and inspect the real uploader's configured limit;
Streamlit AppTest exercises uploader state changes but not the browser's file
picker or transport.
