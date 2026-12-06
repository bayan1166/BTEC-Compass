---
name: Streamlit native authentication verification
description: Native auth startup and testing caveats for the Streamlit CLI.
---

Verify the actual Streamlit launcher, not only the generated auth TOML.

**Why:** Streamlit 1.68's CLI parses multiple-value environment options through
Click, not as JSON arrays. A syntactically valid generated TOML can therefore be
ignored if its file-selection setting is encoded incorrectly. With no loaded
auth settings, native user information may omit the logged-in attribute entirely,
not simply return false.

**How to apply:** Include unconfigured startup as a fail-closed public-page test.
Check running-server logs after auth configuration changes. Real provider redirect,
cookie and nonce acceptance must still be verified in a top-level browser tab;
synthetic identity/service tests do not establish that the OIDC integration works.
