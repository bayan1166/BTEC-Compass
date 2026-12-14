# BTEC Compass

**Know your progress before you submit.** — Developed by **Team Zenith**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-btec--compass--foundation.replit.app-0f766e?style=flat-square)](https://btec-compass-foundation.replit.app)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-1e3a5f?style=flat-square)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.68%2B-0f766e?style=flat-square)](https://streamlit.io/)
[![Automated Tests](https://img.shields.io/badge/Tests-231%20Passed-15803d?style=flat-square)](#testing--quality-assurance)

BTEC Compass is a bilingual (English and Arabic RTL) educational web application built to help BTEC learners understand assessment criteria and review their own assignment drafts for supporting evidence before submission, while enabling teachers to review explicitly shared evidence maps and return separate written feedback.

> **Academic Integrity Guardrail:** BTEC Compass provides formative evidence-review support only. It does **not** supply official Pearson BTEC criteria, generate assignment answers, rewrite student paragraphs, or award grades. Teacher judgement remains authoritative.

---

## Live Demo

- **Published Application:** [https://btec-compass-foundation.replit.app](https://btec-compass-foundation.replit.app)

---

## Project Overview

Students often submit BTEC coursework without a clear view of which parts of their draft actually support each teacher-supplied assessment criterion. Built for **Hackathon Challenge #1** (understanding criteria and independent pre-submission review), BTEC Compass gives students a structured, private workspace to check their own work against the criteria their teacher provided—and gives teachers a clean, auditable view of shared evidence maps without replacing human assessment.

---

## Key Features

- **Bilingual English & Arabic (RTL) Experience:** Full English and Arabic interface with RTL layout support, direction-aware text rendering, and language-controlled AI guidance without machine-translating original criteria or source quotations.
- **Offline Mock & Consented AI Evidence Review:** Runs in an offline mock mode by default (zero network requests). Real AI review requires explicit, input-bound user consent that automatically revokes whenever the PDF, criteria, mode, or configuration changes.
- **Strict Verbatim Citation Verification:** Every AI finding is validated against the actual extracted PDF text and one-based page numbers using a strict seven-field JSON contract. Fabricated quotes, invalid pages, malformed JSON, or duplicate keys reject the entire review—never silently falling back to mock data.
- **Local PDF Text Preview Before Consent:** Students can inspect the complete extracted text and page numbers locally in session memory before deciding whether to consent to external AI processing.
- **BTEC Command Words Learning Guide:** Built-in bilingual guide covering 10 common command words (*Describe, Identify, Explain, Compare, Analyse/Analyze, Justify, Discuss, Demonstrate, Assess, Evaluate*) with reflective questions, contrasts, local criterion word-matching, and session-only self-review checklists.
- **Protected Student & Teacher Dashboards:** Google OIDC sign-in with role-based access (`student` and operator-authorized `teacher`), private saved review history, conservative comparable-revision progress tracking, explicit student-initiated sharing, and private teacher drafts with a separate return-feedback action.
- **Downloadable Bilingual PDF & JSON Reports:** Generates formatted English and Arabic PDF evidence reports in memory using bundled DejaVu Sans fonts for proper Arabic shaping, alongside unchanged machine-readable JSON exports. Returned teacher feedback is excluded from PDFs by default unless explicitly opted in.
- **Hardened PDF & Memory Safety:** In-memory PyMuPDF parsing with a 10 MB upload cap, strict rejection of damaged, encrypted, image-only/scanned, or over-limit PDFs, and verified bounded upload memory across repeated file replacements and session resets.

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| **Language & Runtime** | Python 3.13 |
| **Web UI & Native Auth** | Streamlit (`streamlit[auth] >= 1.68`) with Google OpenID Connect (OIDC) |
| **Active AI Provider** | OpenAI Python SDK (`openai >= 3.65,<4`) via Replit AI Integrations (`gpt-6-luna`) |
| **Legacy Optional AI Provider** | Google Gen AI SDK (`google-genai >= 1.75,<2`) — inactive when OpenAI is selected |
| **PDF Parsing & Report Generation** | PyMuPDF (`pymupdf >= 1.24,<2`) with bundled DejaVu Sans fonts (`assets/fonts/`) |
| **Database & Connection Pooling** | PostgreSQL with `psycopg[binary,pool] >= 3.2,<4` (pre-checkout connection health checks) |
| **HTTP Transport** | `httpx >= 0.28.1,<1` |
| **Dependency Management** | `uv` (`pyproject.toml` + `uv.lock`) and portable list (`requirements/portable.txt`) |

---

## Architecture

BTEC Compass uses a modular separation of concerns designed for independent Frontend, Backend, and Testing & QA development around a single stable contract (`analyze_assignment(pdf_bytes, criteria)`).

```text
btec-compass/
├── app.py                          # Streamlit entry point, navigation, and session lifecycle
├── artifacts/btec-compass/run.py   # Launcher: prepares 0600 OIDC config, then starts Streamlit
├── backend/
│   ├── ai_analyzer.py              # Sole public analysis boundary + input-bound consent scope
│   ├── openai_transport.py         # Active Replit-managed OpenAI transport (strict JSON schema)
│   ├── gemini_transport.py         # Legacy Gemini transport + shared prompt/schema/budget rules
│   ├── evidence_mapper.py          # Verbatim citation & one-based page verification
│   ├── pdf_parser.py               # Bounded in-memory PDF validation & text extraction
│   ├── pdf_report.py               # Bilingual PDF report generation (PyMuPDF Story + DejaVu)
│   ├── pdf_layout.py               # RTL/LTR report layout and pagination helpers
│   ├── report_exports.py           # Fresh-snapshot authorized PDF export checks
│   ├── command_words.py            # Local bilingual command-word matching and validation
│   ├── dashboard.py                # Guarded read-only Student & Teacher dashboard queries
│   ├── evidence_progress.py        # Pure comparable-revision count & delta rules
│   ├── identity.py                 # Live DB role checks & revocable sessions
│   ├── oidc_config.py              # Startup generation of ignored 0600 OIDC secrets file
│   ├── workflow_db.py              # PostgreSQL pool with pre-checkout health verification
│   ├── reviews.py / feedback.py    # Immutable review snapshots, sharing, and teacher feedback
│   ├── safe_diagnostics.py         # Allow-listed failure codes (no raw exceptions or content)
│   ├── config.py / errors.py       # Bounded environment config & bilingual safe error messages
│   └── analysis_runtime.py         # Per-session in-flight mutex, cooldowns, and stage hooks
├── frontend/
│   ├── home.py                     # Public landing page
│   ├── student.py                  # Protected Student workspace, consent, and analysis flow
│   ├── teacher.py                  # Protected Teacher inbox and feedback editor
│   ├── dashboards.py / progress.py # Student & Teacher dashboards and revision comparison
│   ├── history.py                  # Private saved review history and sharing controls
│   ├── criteria_guide.py           # Understand Your Criteria interactive learning page
│   ├── pdf_preview.py              # Local extracted-text preview before AI consent
│   ├── pdf_download.py             # Bilingual PDF report options and deferred download
│   ├── components.py / styles.css  # Shared bilingual UI components and navy/teal light theme
│   └── account.py / navigation.py  # Fail-closed auth decorator and navigation helpers
├── shared/
│   └── schemas.py                  # Stable seven-field JSON schema validator (Contract v1)
├── data/
│   ├── criteria.json               # Example local criteria structure (not official BTEC)
│   ├── mock_results.json           # Canonical offline mock fixture
│   ├── command_words.json          # Bilingual command-words learning content
│   └── synthetic_qa_cases.json     # Synthetic QA fixture metadata
├── assets/fonts/                   # Bundled DejaVu Sans regular/bold fonts & license
├── scripts/                        # Operator CLI for authorized teacher roles/links & smoke test
├── docs/                           # Security workflow, production release, and verification docs
└── tests/                          # 231 automated unit, contract, UI, security, and memory tests
```

### Shared Seven-Field Review Contract (v1)

Every review result—mock, AI-generated, saved, or exported—conforms strictly to seven fields validated by `shared/schemas.py`:

| Field | Type | Description |
| --- | --- | --- |
| `criterion_id` | `string` | Caller-supplied local criterion identifier (preserved verbatim) |
| `criterion_description` | `string` | Teacher-supplied criterion text (preserved verbatim, never translated) |
| `evidence_status` | `string` | `evidence_found`, `partial`, `missing`, `not_reviewed`, or `mock_only` (never a grade) |
| `evidence_excerpts` | `string[]` | Exact verbatim quotations verified against extracted source pages |
| `page_references` | `integer[]` | Matching one-based PDF page numbers (positional with `evidence_excerpts`) |
| `missing_requirements` | `string[]` | Unmet requirements or explanation of why assessment was not possible |
| `improvement_suggestions` | `string[]` | Reflective learning guidance—never completed answers or replacement text |

---

## OpenAI Integration & Replit-Managed AI Dependency

### Active Configuration

BTEC Compass uses **OpenAI (`gpt-6-luna`)** as its active AI provider (`BTEC_AI_PROVIDER=openai`, `OPENAI_MODEL=gpt-6-luna`), invoked through `backend/openai_transport.py`:

- **Strict Structured Output:** Uses OpenAI Chat Completions with `response_format` (`json_schema`, `strict: true`) wrapped in an internal root object that is unwrapped and validated against the unchanged seven-field schema and verbatim citation checker.
- **Privacy & Control:** Sends only extracted page text, one-based page numbers, and supplied criteria after explicit user consent. Original PDF bytes, filenames, and images are never uploaded. Requests set `store=False` (note: institutional permission and provider API data-use terms still apply).
- **Bounded Reliability:** SDK auto-retries are disabled (`max_retries=0`). The application performs at most 3 attempts within the configured total deadline, retrying only pre-send connection failures or explicit `429`/`503` rejections. Ambiguous timeouts and unverifiable responses are never automatically replayed, and errors never fall back to mock results.

### Replit-Managed AI vs. Running Locally

On **Replit**, BTEC Compass uses **Replit AI Integrations** (`AI_INTEGRATIONS_OPENAI_BASE_URL` and `AI_INTEGRATIONS_OPENAI_API_KEY`). Replit automatically provisions and injects these credentials as Secrets and bills token usage to existing Replit credits—no personal OpenAI API key is required.

When **running locally outside Replit**, Replit's managed AI proxy is not present. You have three options:

1. **Offline Mock Mode (Zero external keys required):** Leave AI credentials unset and use the built-in offline mock workflow to test PDF validation, local text preview, command-words guide, and UI flows.
2. **Direct OpenAI / OpenAI-Compatible Endpoint:** Set `BTEC_AI_PROVIDER=openai`, `OPENAI_MODEL=gpt-6-luna` (or another structured-output-capable OpenAI model), `AI_INTEGRATIONS_OPENAI_BASE_URL=https://api.openai.com/v1`, and `AI_INTEGRATIONS_OPENAI_API_KEY=<your-openai-api-key>` in your local `.env`.
3. **Legacy Google Gemini Mode (Optional):** Set `BTEC_AI_PROVIDER=gemini`, `GEMINI_API_KEY=<your-gemini-key>`, `GEMINI_MODEL=gemini-4-hydrogen`, and `GEMINI_THINKING_LEVEL=LOW`.

---

## Installation & Local Setup

### Prerequisites

- **Python 3.13** (matches the workspace lockfile)
- **`uv`** (recommended) or **`pip`**
- **PostgreSQL** (required for authenticated Student/Teacher workspaces, saved reviews, sharing, and teacher feedback)
- **Google Cloud OAuth 2.0 Web Client** (required for Google OIDC sign-in; `backend/oidc_config.py` enforces an `https://.../oauth2callback` redirect URI for security)

### 1. Clone and Install Dependencies

Using `uv` (recommended, matches Replit production builds):

```bash
git clone <your-repository-url>
cd <repository-directory>
uv sync --frozen
```

Or using `pip` outside Replit:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements/portable.txt
```

> *Note:* `requirements/portable.txt` is intentionally kept outside the repository root so Replit's publishing pipeline uses `uv` and `uv.lock` as the single authoritative Python installer.

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and populate your local values (never commit `.env`):

```bash
cp .env.example .env
```

Load your environment variables (for example via `set -a; source .env; set +a`), ensure your PostgreSQL database schema is initialized (see [`docs/security-workflow.md`](docs/security-workflow.md)), and launch the application:

### 3. Run the Application

```bash
python artifacts/btec-compass/run.py
```

By default, the launcher prepares `.streamlit/oidc.generated.toml` (permissions `0600`, git-ignored) and starts Streamlit on port `8000` (or `PORT` if set).

---

## Testing & Quality Assurance

BTEC Compass includes a comprehensive automated suite of **231 passing tests** (`0` failures, `0` errors, `0` skipped) built on Python's standard-library `unittest` and Streamlit's `AppTest` harness. All automated tests use synthetic in-memory PDFs and mocked provider responses—no external API calls or real student data are used during testing.

### Run the Full Test Suite (231 Tests)

```bash
BTEC_AI_PROVIDER=gemini python -m unittest discover -s tests -v
```

*(Setting `BTEC_AI_PROVIDER=gemini` in the command runs legacy Gemini transport regression checks alongside the explicit managed-OpenAI test suite in `tests/test_managed_openai.py`, which explicitly selects `openai`.)*

### Run Focused Suites

```bash
# Managed OpenAI transport, bilingual consent disclosure, and DB pool health checks
PYTHONPATH=tests:. python -m unittest test_managed_openai -v

# Shared seven-field offline contract tests
python -m unittest discover -s tests -p 'test_review_contract.py' -v

# Sustained PDF upload memory regression check (Linux)
python tests/check_upload_memory.py

# Syntax & lockfile verification
python -m compileall -q backend frontend shared app.py
uv lock --check
```

### What the 231 Tests Cover

- Seven-field JSON schema enforcement and verbatim citation/page verification (English & Arabic)
- Managed OpenAI structured-output requests, strict schema wrapping, duplicate JSON key rejection, cooldown handling, and live authorization guards
- Bilingual English/Arabic consent disclosures, automatic consent revocation on input/config change, and no-mock-fallback error handling
- PDF parsing edge cases (empty, corrupt, encrypted, image/scanned, over-limit, blank pages, and local text preview)
- Bilingual PDF report rendering, Arabic shaping, deferred fresh-snapshot authorization, and optional teacher-feedback inclusion
- Student & Teacher dashboards, conservative revision-comparison eligibility, private history, sharing, and operator-controlled role isolation
- Privacy-safe allow-listed diagnostics and bounded upload memory under repeated churn

---

## Security, Privacy & Documentation

- **No Secrets in Code:** All API keys, OAuth client secrets, cookie secrets, and database URLs are injected via environment variables/Secrets. `.streamlit/oidc.generated.toml` is generated at runtime with `0600` permissions and excluded from Git.
- **No Stored PDFs or Student Records in Repo:** Uploaded PDFs and extracted text stay in session memory only. Saved reviews persist only the minimal seven-field snapshot and metadata in PostgreSQL.
- **Additional Technical Documentation:**
  - [`docs/security-workflow.md`](docs/security-workflow.md) — Authentication, permission matrix, and database schema
  - [`docs/production-release.md`](docs/production-release.md) — Production publishing, OAuth callbacks, and deployment checklist
  - [`docs/production-operator.md`](docs/production-operator.md) — Trusted operator procedure for teacher authorization and linking
  - [`docs/release-readiness.md`](docs/release-readiness.md) — Release verification record
  - [`docs/upload-memory-regression.md`](docs/upload-memory-regression.md) — Upload memory bounds and soak testing

---

## Team Credits

Developed by **Team Zenith** for **BTEC Compass** (*Know your progress before you submit*):

- **Frontend Track:** Bilingual English/Arabic RTL Streamlit experience, Student & Teacher workspaces, dashboards, progress visualization, command-words guide, and local PDF preview/report UI.
- **Backend Track:** Modular PDF parser, Replit-managed OpenAI evidence engine, verbatim citation verification, bilingual PDF report renderer, Google OIDC authentication, and PostgreSQL workflow services.
- **Testing & QA Track:** 231 automated contract, reliability, security, bilingual UI, PDF rendering, and upload-memory regression tests.

- **Meet Team Zenit:**
  
    -Bayan Marashdeh
  
    -Marah Al-Kilani
  
    -Tamerhena Abu-Ghazleh
