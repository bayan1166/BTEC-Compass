---
name: Local PDF rendering constraints
description: Non-obvious MuPDF Story font, bidi and pagination constraints observed during PDF report work.
---

Use explicitly supplied offline Arabic-capable fonts rather than MuPDF's implicit
Arabic fallback when faithful text/searchability matters.

**Why:** Implicit fallback produced corrupted Arabic Unicode mappings despite
apparently shaped glyphs. Turning off subsetting did not repair those mappings;
explicit fonts did.

**How to apply:** Retest extracted Arabic as well as rendered pages before
changing font embedding, fallback or subsetting choices.

For MuPDF Story reports, use paragraph blocks and stylesheet classes; verify
complete output rather than trusting the layout's “finished” return value.

**Why:** DIVs and padded paragraph boxes could overflow the page while reporting
completion, silently losing the rest of a short report. Inline alignment styles
were unreliable. In RTL base direction, MuPDF mirrored physical left/right
alignment; fixing only alignment still misplaced mixed Arabic/Latin phrases.
Nonzero outer paragraph margins also clipped a short RTL report's closing text;
the native no-width-overflow flag did not prevent that height overflow.

**How to apply:** Test short and long reports, terminal content, mixed-script
phrases and visual RTL placement after layout changes. Do not reintroduce padded
text boxes or rely solely on page count/text presence in the first page.
