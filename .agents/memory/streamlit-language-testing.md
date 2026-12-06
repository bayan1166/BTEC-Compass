---
name: Streamlit bilingual testing
description: Avoid false failures when AppTest evaluates language-dependent widget formatters.
---

A brief screenshot can capture Streamlit's initial loading skeleton even when the
running app and browser navigation work normally.

**Why:** Read-only browser verification resolved the skeleton and rendered Home
and Student after snapshot captures had shown only the loading state.

**How to apply:** Do not change startup code based on an early screenshot alone.
Check workflow/health first and, when Preview readiness is in question, allow a
browser to settle and verify actual page content and navigation.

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
needs to exercise those widgets.

Streamlit 1.68 AppTest supports file-uploader `set_value()` and `clear()`. It
copies existing UploadedFile bytes via `getvalue()` while registering uploads.
Do not interpret those harness reads as application reads.

**Why:** Earlier AppTest versions lacked upload controls; relying on that
assumption now misses callback coverage, while counting all `getvalue()` calls
can falsely report that the page read a rejected upload.

**How to apply:** Use uploader state changes for callbacks and retries. To prove
that page validation avoids reading rejected files, inject an in-memory upload
at the uploader return boundary. Neither approach tests browser upload transport.

Zero-network AppTest checks should block socket connections, not construction of
every socket.

**Why:** AppTest's asyncio event loop creates a local socketpair before the app
script runs. Blocking socket construction fails the harness without exercising
the application.

**How to apply:** Block connection operations and mock the provider boundary in
UI tests. A direct synchronous backend check can prohibit socket construction.

Retain uploader-backed widget state only on routes that do not render that
uploader. Streamlit 1.68 forbids assigning an uploader's session-state key on the
same run in which the uploader is instantiated.

**Why:** A global navigation-retention hook can preserve data on overview pages
yet break the upload page itself, even when it assigns an existing value to itself.

**How to apply:** Exercise a round trip from the actual app router into an overview
and back to the uploader, not only isolated renderer harnesses.

Stage all Streamlit form field changes and submit before calling AppTest.run().

**Why:** In Streamlit 1.68, running the script between editing a form control and
submitting it can discard pending form changes. This caused false empty-title,
unchecked-disclosure and empty-feedback failures in otherwise functional forms.

**How to apply:** Chain/set all form values, click the submit control, then run
once. Do not model each keystroke in a form as a separate script rerun.
