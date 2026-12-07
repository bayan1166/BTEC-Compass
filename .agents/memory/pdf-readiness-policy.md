---
name: PDF readiness policy
description: Why locally readable PDFs must still not be treated as assessed submissions.
---

Keep PDF readability validation separate from evidence assessment. Reject
automatically repaired and encrypted documents rather than silently recovering
or unlocking them; direct users to re-export their original document.

**Why:** The requested damaged-file capability prepares for later real analysis,
but does not authorize AI calls or evidence decisions. Quietly accepting repaired
input could hide missing content and make a later review appear more complete
than its source supports.

**How to apply:** In offline mode preserve mock-only results; the separate real
integration must retain its explicit input-bound consent requirement. Readability means the document has extractable text,
not that every page has text or that the document has passed a security scan.
