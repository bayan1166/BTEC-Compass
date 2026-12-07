# Repeated PDF upload memory regression

Run from the repository root on Linux, with the project's Python dependencies:

```sh
# Default: three warm-up + eight measured cycles, two live sessions.
python tests/check_upload_memory.py
# Longer soak; budgets do not increase with cycle count.
python tests/check_upload_memory.py --cycles 32
# Included in normal unittest discovery, with an intentional-leak control.
python -m unittest discover -s tests -p test_upload_memory.py -v
python -m unittest discover -s tests
```

The standalone check prints a JSON report to stdout and exits nonzero on failure.
Do not run with `python -O`: assertions are required and the CLI rejects it.
No extra profiling dependency, PDF fixture files or generated report files are
needed. `/proc/self/statm` must be available; unsupported systems fail explicitly
rather than silently omitting process-memory checks.

## What runs

The check exercises the real `frontend.student.render`, uploader widgets and
`frontend.components` invalidation/reset callbacks in Streamlit AppTest. Two
independent session-state instances remain live in the **same process** throughout.
The script uses the existing `tests/ui_harness.py` renderer identity context to
exercise the now-protected Student page without an account or database writes.
This is test-only isolation, not authentication verification or an application
authentication bypass. It stays in offline mock mode throughout.
Every cycle performs, for each session:

1. Upload a newly allocated PDF and generate a one-criterion review.
2. Replace it with another newly allocated PDF, check invalidation and preserved
   criteria, then generate a new review.
3. Remove it, check invalidation and preserved criteria.
4. Upload a third PDF, generate a review, and confirm the two-step session reset.

When the first session removes or resets its upload, the second must still retain
its selected file and review. Reset must rotate the uploader key, clear criteria
and review state, and remove the old key. Subsequent cycles use the new uploader.
There are six uploads per cycle: the default runs 66 near-limit uploads including
warm-up, and a 12-measured-cycle run performs 90.

Each PDF has a valid one-page object tree and xref table, with a unique padded
comment. Sizes alternate between 10,485,759 and 10,485,760 bytes (one byte below
and exactly at the configured limit). A unit test opens both fixtures with
PyMuPDF and verifies they were not repaired. Bytes are constructed afresh for each
upload; reusing a single large object could hide retention.

The analyzer is replaced with a deterministic function returning a small valid
review. It checks the PDF argument size, but never stores its arguments or calls
an external service. The real small-review renderer still runs, but this check
does **not** benchmark evidence-map rendering, text extraction or AI resource use.
Using a plain replacement function avoids mock call histories retaining PDFs.

## Measurements and fixed tolerances

Every invocation uses a fresh subprocess in unittest discovery, so previous tests
cannot pollute its measurements. Three full warm-up cycles precede the baseline.
The last warm-up cycle supplies a separate baseline for each phase:
replacement (two active PDFs), removal (neither active), and reset (neither active).
Each measured cycle records those same phases after garbage collection:

| Signal | Maximum growth above that phase's baseline | Last-three minus first-three median |
| --- | ---: | ---: |
| Live Python allocations (`tracemalloc`, one frame) | 4 MiB | 2 MiB |
| Current process RSS (`/proc/self/statm`) | 48 MiB | 32 MiB |

Both assertions apply independently to every phase. These are **fixed byte
budgets**, not percentages or allowances per cycle. Longer soaks therefore cannot
legitimize a steadily growing leak. RSS is current resident memory, not
`ru_maxrss`, whose monotonic peak would conflate temporary copies with retention.

The Python budget is smaller than one discarded PDF and allows modest framework
metadata/thread allocation noise. RSS is coarser: CPython/libc may retain freed
arenas and the uploader/test runner can briefly copy several 10 MiB buffers.
Observed replacement-phase RSS varied by approximately 30 MiB even while live
Python allocations stayed flat. The 48 MiB growth and 32 MiB drift limits allow
that bounded allocator plateau without requiring allocator-specific trimming.
Removal/reset have the same fixed limits; their observed growth was much lower.
Do not widen budgets simply to make a failing run pass: inspect the per-phase
JSON samples, Python/Streamlit versions and any retained references first.

Weak references separately verify that discarded `UploadedFile` objects become
collectible at each phase. Streamlit retains the prior widget value for one
rerun in its old session state, so removal allows **one ordinary idle rerun**
before this assertion. Replacement already has the review-generation rerun;
reset removes the prior key explicitly. The harness does not clear framework
internals, force-close uploads, trim the allocator or clear caches to pass.

A representative Linux / Streamlit 1.68.0 run with 12 measured cycles:

| Phase | Maximum Python growth | Maximum RSS growth | Python median drift | RSS median drift |
| --- | ---: | ---: | ---: | ---: |
| Replacement | 28,092 B | 31,551,488 B | 22,763 B | 40,960 B |
| Removal | 28,525 B | 204,800 B | 22,402 B | 49,152 B |
| Reset | 27,587 B | 16,384 B | 22,620 B | 65,536 B |

This is regression evidence for the tested duration and workload, not a proof of
zero leaks or a server-wide concurrency quota.

## Failure controls and disk safety

```sh
# Deliberately retain a fresh raw PDF after every cycle: this MUST fail.
python tests/check_upload_memory.py --inject-leak
```

The intentional leak retains bytes, not `UploadedFile` instances. It therefore
proves the memory assertions detect retention that weak-reference checks alone
would miss. Unittest discovery requires this subprocess to fail specifically on
the Python retained-growth assertion. Additional unit checks verify the RSS
growth assertion, the slow-drift assertion and the write guard.

A Python audit hook blocks **all write-capable file opens** during warm-up and
measured cycles, including `open`, `io.open` and `os.open` from script threads.
It records attempts before raising, so an application swallowing the error still
fails the check. No assignment bytes are written to disk, and test fixtures remain
in memory. AppTest creates temporary Python harness scripts *before* the guard is
enabled; bytecode writes are disabled. The final report goes to stdout only.
The guard is an application regression tripwire, not an operating-system sandbox:
it does not intercept arbitrary native-library filesystem calls.

## Scope limitations

AppTest exercises real widget state/callbacks but not browser transport. Its
upload manager is recreated on each rerun, and its internal test-session ID is
shared by convention; the two AppTest instances isolate **application session
state**, not production HTTP upload-manager namespaces. This check must not be
used to claim that a persistent production upload manager releases disconnected
browser uploads or that browser-side blobs are collected. Real server transport,
disconnect cleanup, failed analyzer retries and high-concurrency capacity are
separate resource workloads.
