---
name: Publishing installation order
description: Automatic hosting installs run before artifact builds in the mixed Python/pnpm workspace.
---

Keep production dependency installation explicit and locked. Do not assume an
artifact's uv build or the hosting automatic-install flag prevents an earlier
root `requirements.txt` pip installer. Keep an optional portable pip list outside
the root when uv is the authoritative manager. Build and run must select the
same writable, project-local environment. Keep that built environment available
for inclusion in the runtime image when startup uses `--no-sync`; do not add a
blanket deployment exclusion for it.

**Why:** Actual publishing logs confirmed that a build containing the disabled
hosting-install flag still invoked pip against immutable Nix Python before uv.
A warm development sync did not reveal it. A full Node workspace install also
fetched unused frontend tooling that the package firewall rejected; the serving
dependency closure did not need it. Bypassing Nix or the firewall is not a fix.
After the pip entry point was removed, a remote build passed installation and
both builds but failed startup health. A blanket runtime-environment exclusion
was found and its removal approved. Runtime logs were empty, so exclusion was
identified as a packaging risk, not a proven cause of that remote failure.

**How to apply:** Preserve the explicit uv environment and frozen production
service filter. Reintroducing a root pip manifest requires checking the early
automatic installer again. Verify fresh installs and the actual production
launcher, not only warm synchronization. A local startup probe does not validate
the final image's file filtering. Only a new owner-initiated remote attempt can
establish successful production startup. If publishing gains a new Node service,
extend the install filter to its dependency closure.
