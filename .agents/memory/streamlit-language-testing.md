---
name: Streamlit bilingual testing
description: Avoid false failures when AppTest evaluates language-dependent widget formatters.
---

Test bilingual presentation through a focused renderer harness with the language
set inside the test script. Treat full-app AppTest language-switch failures
carefully when existing radio widgets format their options using session state.

**Why:** AppTest can evaluate these formatters outside the running script context,
where the active language is unavailable. This can produce an option lookup error
such as an English label not being in an Arabic option list, without an exception
in the app itself.

**How to apply:** Use focused renderer checks for translated controls, filtering,
and reset behavior. Do not change working navigation merely to satisfy a test
runner's out-of-context formatter evaluation.

Freeze translated option labels inside the script context when a focused harness
needs to exercise those widgets. AppTest also lacks a native file-upload control;
an injected real in-memory UploadedFile checks application state handling, not
browser upload transport.
