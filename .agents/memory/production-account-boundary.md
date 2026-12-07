---
name: Production account authorization
description: Keep production demo authorization separate from development identities and tooling.
---

Treat production profile UUIDs and teacher relationships as environment-specific.
Do not assume development accounts, roles, reviews or links transfer on publishing.
Teacher promotion and linking require explicit owner approval and confirmed
identities from the actual production application. Never enable public
self-promotion or remove development-only operator guards to set up a demo.

**Why:** The release requires secure owner-controlled production authorization
without exposing student records or confusing development and production accounts.

**How to apply:** Before production account setup, inspect the actual production
records and follow the trusted operator procedure in `docs/production-operator.md`.
Keep schema migration in the managed Publish review, separate from account changes.

Before a production AI or account test, verify the OAuth request's callback and
the final post-login hostname, not just the URL initially opened.

**Why:** A published homepage initiated Google login with a development callback.
This made apparent production quota failures ambiguous even after the owner
replaced the production Gemini key; the login targeted another environment.

**How to apply:** Keep production callback configuration separate from the working
development callback. Verify Google registration and a fresh login after an
owner-initiated republish before attributing AI failures to production credentials.
