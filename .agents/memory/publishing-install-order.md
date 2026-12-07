---
name: Publishing installation order
description: Automatic hosting installs run before artifact builds in the mixed Python/pnpm workspace.
---

Keep production dependency installation explicit and locked. Do not assume an
artifact's uv build prevents an earlier automatic hosting pip install. Do not
install editor-only frontend tooling as part of the production service graph.

**Why:** The hosting installer attempted pip against immutable Nix Python before
uv could run. A full Node workspace install also fetched unused frontend tooling
that the package firewall rejected; the actual serving dependency closure did not
need that tooling. Bypassing Nix or the package firewall is not an acceptable fix.

**How to apply:** Preserve the hosting-only automatic-install setting and the
frozen production service filter when editing publishing configuration. Verify
fresh installs, not only warm environment synchronization. If publishing gains a
new Node service, extend the install filter to its required dependency closure.
