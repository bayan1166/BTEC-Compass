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

## Replay safety

Do not automatically resend ambiguous read/write timeouts or successful but
unverifiable responses. Only explicit provider rejections and pre-send connection
failures qualify for bounded recovery. Keep the model explicit; never silently
switch it to improve latency.

**Why:** Local timeout/cancellation does not establish that Google stopped or
never processed a generation. Blind replay can duplicate processing and usage.

**How to apply:** Bound the complete transport and recovery waits together,
respect provider cooldowns for automatic and manual retries, and retain a
session-local in-flight guard independently of consent/widget callbacks.

## Error provenance

Do not treat a generic AI service message as proof that Google was contacted.
Live authorization checks can fail before transmission or during a retry.
Preserve those failures as authorization/database errors, not provider errors.

**Why:** A synthetic pre-provider database failure reproduced the production's
generic AI service message, while the authenticated production workspace was
also unable to load private records. Guessing a model or credential fix would
have targeted the wrong layer.

**How to apply:** Establish the authenticated environment and database access
first. Use allow-listed diagnostic codes, never raw exceptions or payloads,
to distinguish local guard failures from actual provider responses.
