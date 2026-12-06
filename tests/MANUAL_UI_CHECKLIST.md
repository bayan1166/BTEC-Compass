# BTEC Compass manual UI checklist

Use synthetic assignments and criteria only. Do not upload real student work.
Leave every status unmarked until a person runs the check and records the result.

For each check, record: **Status:** ☐ Not run ☐ Pass ☐ Fail ☐ Blocked  
**Observed result / issue reference:** ______________________________________

## Navigation and dashboards

- [ ] Home, Student, and Teacher navigation opens the expected view.
- [ ] Student dashboard shows the selected review mode and current input state.
- [ ] Teacher dashboard is empty before a Student review in the current session.
- [ ] Teacher view clearly distinguishes a developer mock fixture from a review.
- [ ] Changing views does not unexpectedly reset inputs, results, or consent.

## Uploads and criteria entry

- [ ] Student accepts a synthetic PDF and displays its filename and size safely.
- [ ] Empty, non-PDF, damaged, encrypted, and oversized upload states are understandable.
- [ ] Replacing or removing an upload clears stale findings.
- [ ] Criteria can be entered, edited, and validated without losing unrelated input.
- [ ] Editing criteria clears stale findings and revokes any prior real-review consent.
- [ ] Upload and criteria limits explain how to recover without truncating content.

## Results and Smart Evidence Map

- [ ] Mock and real-review results are labeled accurately and remain distinguishable.
- [ ] Evidence excerpts, one-based page references, missing requirements, and guidance render.
- [ ] Smart Evidence Map opens, filters, pages, and preserves citation/page pairings.
- [ ] Search and pagination do not alter the full ordered JSON download.
- [ ] Empty-result, no-match, and unavailable-to-assess states are clear.
- [ ] Downloads preserve the seven-field review contract and do not add UI-only fields.

## English, Arabic, and right-to-left layout

- [ ] Navigation, dashboards, forms, errors, and results are usable in English.
- [ ] Navigation, dashboards, forms, errors, and results are usable in Arabic.
- [ ] Arabic interface content and inputs use right-to-left layout where appropriate.
- [ ] Source excerpts remain in their original language and are not silently translated.
- [ ] JSON/download content remains readable and correctly ordered.
- [ ] Switching language preserves existing results and does not send another request.

## Mobile layout and interaction

- [ ] At a narrow mobile viewport, navigation and primary actions remain reachable.
- [ ] Upload, criteria entry, results, and evidence-map controls fit without horizontal clipping.
- [ ] Tables/cards, page references, and long Arabic/English text remain readable.
- [ ] Keyboard focus and touch targets remain usable on a small screen.

## Loading, errors, and academic integrity

- [ ] Loading state prevents duplicate submissions and communicates that work is ongoing.
- [ ] Timeout, provider, invalid-file, and invalid-response states are safe and actionable.
- [ ] A failed real request does not silently display mock results as AI findings.
- [ ] Real mode requires a visible disclosure and explicit consent before any request.
- [ ] Consent is revoked when inputs or relevant configuration change.
- [ ] The app does not award grades, write assignment answers, or claim official assessment.
- [ ] Prompt-like text inside a synthetic assignment is treated as untrusted content.
- [ ] No real student details, API keys, or other secrets appear in screenshots or reports.

## Run record

- Tester: ______________________________  Date: ___________________________
- App/build version: ____________________  Browser/device: _________________
- Viewport: ____________________________  Language(s): ____________________
- Synthetic fixture(s): ___________________________________________________
- Overall outcome and issue references: ___________________________________
