---
name: Managed AI budget boundary
description: Owner authorization and spending constraints for replacing the original Gemini provider.
---

Use Replit-managed OpenAI within the existing plan and credits. The owner explicitly
authorized this provider replacement, but not credit purchases, automatic recharge,
additional paid-service activation or new external provider billing.

**Why:** Production Gemini failures blocked the release; the requested replacement
must use existing Replit billing rather than require personal provider credentials
or a separate payment arrangement.

**How to apply:** Check managed integration access before implementation or paid
tests. Stop and report account-verification, entitlement or credit blockers rather
than upgrading or requesting an unapproved provider key. Report development and
production verification separately; working development AI does not establish
production database access or authenticated end-to-end success.
