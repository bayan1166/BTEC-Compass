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
