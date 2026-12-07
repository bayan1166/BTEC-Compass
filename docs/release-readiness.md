# Final release verification — BTEC Compass by Team Zenith

Date: 2026-12-07. Scope: focused release preparation, not feature development.
Release checkpoint: `btec-compass-release-ready-2026-12-07` (created after verification).

## Independently executed checks

| Check | Actual result |
|---|---|
| Full suite: `python -m unittest discover -s tests -v` | **213 passed in 98.581 seconds; 0 failures, 0 errors, 0 skipped** |
| Existing coverage | All 210 existing tests retained; three focused release tests added |
| Dependency/build command | `uv sync --frozen`: checked 57 packages, no dependency changes |
| Other registered production build | Unused API scaffold build succeeded; its server was not started |
| Modular imports | All 19 backend, 15 frontend and one shared module imported successfully |
| Controlled stop/start | Existing `artifacts/btec-compass: web` stopped, then restarted successfully |
| Listen address/port | Workflow confirmed `0.0.0.0:19395` |
| Public preview health | `/_stcore/health` returned HTTP 200 with `ok` |
| Actual rendered page | Public homepage rendered at 1440×1000 and 402×874, not just a health endpoint |
| Fresh public-origin browser | Exact Main preview URL loaded successfully; English → Arabic switch worked, main content computed RTL, no connection overlay |
| PDF font assets | Both bundled DejaVu font files and licence present |
| OIDC | Existing settings validate; `.replit` and generated OIDC configuration hashes unchanged; generated file mode 0600 |
| Secrets | Required development secret availability checked by name/existence only; values not displayed |
| Database | Read-only connection succeeded; all six complete table fingerprints unchanged after regression checks and restart |
| Manifest | Production startup probe added using validated artifact configuration |
| Diff hygiene | `git diff --check` passed |

The full suite first caught one literal privacy-disclosure wording change. The
original disclosure was restored, not the test weakened; the subsequent full
213-test run above passed. Only the existing bilingual stage-label assertion was
updated to match the requested neutral UI wording. No test was deleted or skipped.
Fixed PDF/upload-memory test budgets were not changed.

Full test output and browser screenshots are generated, ignored files:
`generated-artifacts/release-tests.log`,
`generated-artifacts/release-home-desktop.jpg`,
`generated-artifacts/release-home-mobile.jpg`.
They are not uploaded as part of the application.

### One bounded live AI check

The one requested synthetic check used a one-page synthetic PDF and one invented
practice criterion, not an official BTEC criterion or a student's document.

- Existing model: `gemini-4-hydrogen`; thinking: `LOW`; deadline: 120000 ms.
- **Succeeded in 4.5641 seconds, one provider attempt**, one validated result.
- Seven-field mapping/citation validation completed; no model, retry, timeout,
  duplicate guard, schema or transport behaviour changed.
- Only metadata was saved in [release-ai-check.json](release-ai-check.json).
  No source text, provider key or generated guidance is logged there.
- This proves one successful request, not a latency guarantee or a guarantee of
  educational correctness. Teacher verification remains essential.

### Data preservation

The complete row-content fingerprints and counts matched before and after:

| Table | Preserved rows |
|---|---:|
| Profiles | 2 |
| Sessions | 17 |
| Student–teacher links | 1 |
| Private saved reviews | 2 |
| Explicit submissions/shares | 1 |
| Teacher feedback | 1 |

No database schema, roles, links, credentials, review content or feedback was
modified by release preparation. Synthetic regression fixtures cleaned up.

## Acceptance reported by the team

The team explicitly confirmed these manual checks before this release pass:

- Student and Teacher signed-in workflows.
- Real AI review with English and Arabic guidance.
- English/Arabic PDF reports and JSON downloads.
- Private review save and retrieval from history.
- Authorized sharing; private Teacher drafts and explicit return.
- Optional inclusion of returned feedback in a PDF.
- Dashboard counters and progress comparison between two revisions.
- Database persistence after restart.
- Chrome mobile viewport simulation.

These are **team-reported results**, not a claim that this release pass repeated
every signed-in browser journey. This pass independently captured the public
English homepage at desktop/mobile sizes and used a fresh browser on the exact
public Main origin to verify English-to-Arabic switching and main-content RTL.
Protected dashboard/chart/history/
teacher views have automated renderer/service coverage, but were not independently
retested in an authenticated browser. No authentication bypass was introduced.

The existing embedded Preview console continued to report host-config/health
reconnection errors after restart. These were **not reproduced in the fresh
public-origin browser**: both resources returned 200 in its resource timings,
the full homepage rendered, and no connection overlay appeared. Direct public
requests also returned HTTP 200, with valid host-config JSON. This points to the
older embedded client, but its exact cause was not established and it is not
claimed repaired. The fresh-browser console listener was limited, so this is not
a claim of exhaustive console-error capture. Open the current Main URL in a fresh
top-level tab if the old embedded view remains disconnected. No CORS, OAuth,
cookie or authorization restriction was weakened.

Arabic main-content direction was verified as RTL. Streamlit's document-level
`html lang` remains `en` and the sidebar remains on the left; document-level
language accessibility was not changed or certified in this release.

## Exact change scope

### Application and presentation

- `.streamlit/config.toml`: native light theme so charts/tables/widgets agree
  with the existing CSS palette; no auth/server configuration added.
- `frontend/styles.css`: explicit checkbox label and dropdown placeholder contrast.
- `app.py`: quieter neutral sidebar guidance, no navigation/auth changes.
- `frontend/student.py`: neutral AI mode/action labels; shorter retry explanation.
- `frontend/analysis_status.py`: neutral bilingual stage messages only.
- `frontend/components.py`: shorter essential result disclaimer/download caption.
- `frontend/dashboard_components.py`: neutral saved-review mode label.
- `frontend/history.py`: neutral review mode label; privacy disclosure retained.
- `frontend/progress.py`: neutral bilingual selector label; darker Before series
  with distinct existing teal After series. Comparison logic unchanged.
- `frontend/home.py`: neutral AI wording; informational rather than yellow
  limitations panel. Branding/layout retained.
- `frontend/pdf_preview.py`: neutral local-preview wording, no extraction changes.
- `frontend/pdf_download.py`: neutral local-generation caption, no PDF logic changes.
- `backend/gemini_transport.py`: five prompt lines preferring reflective questions
  and forbidding invented mandatory quantities/requirements. No transport edits.
- `artifacts/btec-compass/.replit-artifact/artifact.toml`: accurate product
  description and production `/_stcore/health` probe; commands/ports unchanged.

### Tests and release documentation

- `tests/test_analysis_reliability.py`: neutral bilingual stage-label expectation.
- `tests/test_release_presentation.py`: three new tests for light-theme contrast,
  prompt safeguards, and bilingual neutral controls with explicit named consent.
- `README.md`: current capabilities, Challenge #1, frozen uv setup and release links.
- `docs/production-release.md`: publishing commands, secrets by name, callback/
  environment separation, managed schema review and limitations.
- `docs/production-operator.md`: trusted-owner production grant/link procedure
  with verified UUIDs, explicit confirmation and rollback-by-default.
- `docs/release-ai-check.json`: single synthetic live-check metadata.
- `docs/release-readiness.md`: this verification record.
- `.agents/memory/MEMORY.md` and
  `.agents/memory/production-account-boundary.md`: durable environment-isolation
  reminder, without account identifiers or credentials.

Dependencies/lockfile, shared schema, identity checks, role protections, Google
credentials/callback, PDF parser/report engine, database schema, relationship and
feedback logic were not changed. No old task merge or rollback was performed.

## Owner-operated production gates still open

1. **Not published.** There is no actual production hostname/callback yet.
2. Choose serving capacity appropriate to Streamlit's process-local session state;
   current Autoscale target has not been changed or load-tested.
3. Verify production secrets, add the real production Google callback, and keep
   the development callback unchanged.
4. Review/apply the managed production schema through Publish, without overwriting
   data. Production connectivity/schema have not been tested because no deployment
   exists.
5. Inspect actual production accounts/links; obtain explicit approval for any
   production teacher authorization using confirmed production UUIDs. The
   production operator SQL is prepared for owner review, not executed or certified
   against a production database.
6. Complete one synthetic production acceptance pass on the actual published
   origin. Public-homepage screenshots and local tests are not substitutes.
7. The older embedded Preview may need reopening; fresh public-origin rendering
   passed. Investigate further if a fresh top-level view also fails.

Use [the publishing checklist](production-release.md) in order. No application was
published, no production authorization performed, and no credentials regenerated.
