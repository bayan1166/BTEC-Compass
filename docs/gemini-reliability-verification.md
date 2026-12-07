# Gemini release reliability — 2026-12-07

## Findings

The configured model remains `gemini-4-hydrogen`, thinking `LOW`, through the
existing Google Developer API and credential. No model, credential, SDK version,
output-token budget, instructions, citation rules or seven-field schema changed.

Synthetic measurements identified substantial provider latency variation and
explicit HTTP 503 unavailability. Local extraction took 2–4.5 ms, complete prompt
serialization/budget checks under 0.1 ms, and accepted response JSON/citation
validation under 1 ms. Complete requests were only 3,241–3,586 UTF-8 bytes,
including instructions/schema, well below the 120,000-byte input limit.

Previously there were no automatic retries, separate phase limits, overall
transport deadline, or visible completed-operation stages. An in-flight marker
alone could be removed by a consent/input callback. Local PDF extraction was
repeated within a render. Historical student requests did not have stage timing,
so these findings do not establish the cause of every earlier timeout.
No 429 was observed in the live checks; rate/quota behavior is tested offline.

## Narrow changes

- Keep SDK retries disabled; implement at most three application attempts for
  explicit 429/503 rejection or pre-send connection/pool failures.
- Exponential waits of 1 then 2 seconds plus 0–0.5 seconds jitter, never less than
  Retry-After (seconds or HTTP date) or Google RetryInfo. A hint exceeding the
  remaining budget fails safely instead of sleeping beyond the deadline.
- Do not retry known daily/zero quota, permanent failures, ambiguous read/write
  failures, 500/502/504 responses, malformed JSON, truncation or citation failures.
- Main's overall deadline is now 120 seconds, previously 90. All requests,
  recovery waits and body reads share it. Connect/write caps are 10 seconds,
  pool 5 seconds, read 90 seconds or the remaining budget, whichever is shorter.
  The async SDK uses an explicit HTTPX client so hidden aiohttp retries cannot
  multiply the application policy. Local cancellation is awaited, not detached.
- A session-local mutex prevents overlapping network analysis even if widget
  callbacks clear the old marker. Cooldown state survives consent toggles/reset.
  Authorization and exact input/configuration consent are rechecked before every
  attempt and before accepting findings.
- Real-mode extraction is reused only within one render, keyed to content and
  configuration; returned pages are copied and the context cache explicitly
  cleared. No cross-session/global source cache or source persistence was added.
  Offline mock allocation behavior is unchanged.
- Bilingual status text follows completed extraction, prompt preparation, provider
  response, JSON decoding and full evidence validation. Waiting/retry messages
  make no completion-time promises or fabricated percentage claims.
- Recoverable errors preserve the upload, criteria and consent. Analyze can be
  deliberately retried after completion/cooldown. Input/config changes still
  revoke consent and clear preview/results.

## Live checks

Only synthetic documents were sent; no student document or response body is
included in the reports. Each batch ran three checks sequentially.

Initial diagnostic batch with the 90-second overall limit:

| Synthetic check | Total seconds | Attempts | Result |
| --- | ---: | ---: | --- |
| One page, English guidance | 90.7498 | 1 | Deadline; no ambiguous automatic replay |
| Three pages, English guidance | 62.2125 | 1 | Accepted and fully validated |
| Two pages, Arabic guidance | 5.9915 | 1 | Accepted and fully validated |

Final release batch with the 120-second overall limit:

| Synthetic check | Extraction ms | Prompt ms | Total seconds | Attempts | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| One page, English guidance | 4.480 | 0.065 | 59.3886 | 1 | Success |
| Three pages, English guidance | 3.364 | 0.045 | 15.1947 | 3 | Two 503s recovered automatically |
| Two pages, Arabic guidance | 2.009 | 0.044 | 11.1802 | 3 | Two 503s recovered automatically |

Final successful provider round trips were 58.673, 3.963 and 3.809 seconds;
thinking-token counts were 320, 472 and 392. The observations do not isolate
provider queueing from inference/network time or prove thinking caused latency.
Final JSON-plus-citation validation took 0.684, 0.149 and 0.123 ms respectively.

Final batch: **3/3 accepted reviews**, seven outbound attempts (three successful
responses and four explicit 503s). Including diagnostics: six logical checks,
ten attempts, five accepted reviews, four 503s, one ambiguous deadline. The
deadline increase alone is not proven to cause the final successes; automatic
503 recovery is directly demonstrated.

Full metadata: [initial batch](gemini-latency-checks.json) and
[final batch](gemini-release-checks.json). To intentionally repeat three
potentially billable checks:

```bash
python tests/check_gemini_latency.py --live --output /tmp/synthetic-checks.json
```

## Regression and preservation results

`python -m unittest discover -s tests -v`:
**210 tests passed in 228.075 seconds**, no skipped tests. This retains the
previous 194 tests and adds 16 recovery/isolation/stage tests. Existing transport
assertions were reconciled with explicit application retries while retaining the
single-SDK-attempt and permanent/ambiguous-no-replay assertions.

An earlier pass caught RSS drift during upload churn. Restricting reuse to real
mode and explicitly clearing its context preserved offline allocation behavior;
the unchanged memory checks, negative leak control and fixed tolerances pass.
A separate eight-cycle fresh-process memory run also passed.

After restarting the existing `artifacts/btec-compass: web` workflow:

- Streamlit started on `0.0.0.0:19395`; actual homepage rendered in Preview.
- Public `/`, `/_stcore/health`, `/_stcore/host-config` returned 200.
- Generated OAuth configuration was byte-for-byte unchanged; callback remains
  `https://ed39596e-74b1-4476-bffa-84e0211ab6aa-00-2atbb1kt73edz.pike.replit.dev/oauth2callback`.
- All six workflow-table row counts and complete record fingerprints matched
  the pre-test read-only baseline. No migration/reset was run.
- Dependency lockfile and shared schema were byte-for-byte unchanged.

Changed files:

- `.replit` (only `BTEC_TIMEOUT_MS`)
- `backend/analysis_runtime.py`
- `backend/ai_analyzer.py`
- `backend/errors.py`
- `backend/gemini_transport.py`
- `backend/pdf_parser.py`
- `frontend/analysis_status.py`
- `frontend/student.py`
- `tests/test_gemini_transport.py`
- `tests/test_analysis_reliability.py`
- `tests/check_gemini_latency.py`
- `README.md`
- `docs/gemini-latency-checks.json`
- `docs/gemini-release-checks.json`
- `docs/gemini-reliability-verification.md`
- `.agents/memory/MEMORY.md`
- `.agents/memory/gemini-eligibility.md`

## Remaining limitations

Provider latency remains variable; a 90-second read or 120-second overall
timeout can still occur. Closing the local request cannot guarantee cancellation
at Google, so ambiguous failures require deliberate manual retry. Larger real
assignments were not sent for verification. Signed-in stage behavior was checked
with authorized synthetic AppTest harnesses, not a real Google-account browser
session. Google OAuth settings and all current features were preserved; no
additional tasks, changes to existing records, merges, rollback or publication occurred.
