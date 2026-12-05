# Evidence map rendering measurements

The overview and criterion details now share a page of at most 25 criteria.
Search runs against the entire validated review before that page is selected.
Original positions and input order are retained. Summaries and the seven-field
JSON download use the complete validated payload, never a page or search subset.

Previous/next buttons and a direct page-number input appear only when there is
more than one page of matches. Changing the search or review returns to page 1;
switching display language retains the page. Navigation counts explicitly state
that they are not evidence coverage or assessment results.

## Measurement method

Run from the repository root:

```sh
python tests/benchmark_evidence_map.py
python -m unittest discover -s tests
```

The benchmark constructs reviews of 300, 600 and 900 criteria, with bilingual
descriptions, three excerpts, page references and guidance on each criterion.
Streamlit AppTest runs the real `render_results` function, with one warm-up
followed by three timed reruns per size. Times below are medians measured in the
same development environment before and after paging. These are server-side
renderer/AppTest times, **not browser paint times**; timings depend on machine
load. Markup bytes count all emitted Markdown/HTML, excluding the JSON download.
The full JSON is still serialized and the full payload validated on each rerun.

| Criteria | Before (s) | After (s) | Detail panels before → after | Overview rows before → after | Markup bytes before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 300 | 0.3515 | 0.0619 | 300 → 25 | 300 → 25 | 332,224 → 28,806 |
| 600 | 0.7205 | 0.0806 | 600 → 25 | 600 → 25 | 663,724 → 28,806 |
| 900 | 1.0833 | 0.1037 | 900 → 25 | 900 → 25 | 995,224 → 28,806 |

At 900 criteria this run reduced median rerun time by about 90% and emitted
markup by about 97%. The deterministic improvement is the bounded number of
rows and detail panels, regardless of total criteria count. A single criterion
with unusually large text or many entries is not bounded by this change.

Focused regression tests cover both languages, page boundaries, direct jumps,
shared tab slices, full-review search, sparse original indices, search reset,
empty matches, replacement/shrinking reviews, language changes, unsorted input,
whole-payload summary counts and suppression, complete downloads and invalid
payload rejection.
