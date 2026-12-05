---
name: Gemini generation eligibility
description: Distinguish model listing from successful structured generation and account for reasoning latency.
---

Model listing/authentication is not sufficient evidence that a model can perform
the application's generation request. Check supported methods, then a small
synthetic text request and structured JSON using the same endpoint/configuration
as the application before selecting a model.

**Why:** A listed model could fail generation, and Hydrogen's default HIGH thinking
produced transient structured-output failures/timeouts while LOW succeeded.
Provider guidance recommends LOW for structured extraction. This is evidence for
the latency setting, not proof that reasoning level caused every transient error.

**How to apply:** Keep the selected model explicit in configuration. Reverify
text/JSON eligibility when changing it, never silently substitute models for
student content, and do not infer a quota problem solely from 503/504 or timeout
errors. Use synthetic-only checks with explicit user authorization.
