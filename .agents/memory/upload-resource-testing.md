---
name: Streamlit upload resource testing
description: Lifecycle grace periods and boundaries of AppTest memory checks.
---

Allow one normal rerun after removing an upload before asserting that its object
is collectible. Keep process-memory assertions separate from weak references:
a leak can retain raw bytes without retaining UploadedFile.

**Why:** Streamlit intentionally keeps the prior widget value for one rerun.
AppTest also recreates its upload manager on every run, so isolated AppTest state
does not establish cleanup in a persistent production upload manager.

**How to apply:** Measure equivalent lifecycle phases after warm-up and document
the harness boundary; do not clear framework internals to force collection.
