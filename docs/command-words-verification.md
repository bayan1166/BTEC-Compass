# Understand Your Criteria — verification

Verification run: 2026-12-06 UTC. Checkpoint date: 2026-12-07 (Asia/Amman).
Foundation: Main checkpoint `3ff3be4`.

## Implemented

- Protected bilingual Student guide for Describe, Identify, Explain, Compare,
  Analyse/Analyze, Justify, Discuss, Demonstrate, Assess and Evaluate.
- General explanations, reasoning/evidence to consider, fictional practice
  prompts, reflective questions, contrasts and session-only interactive ticks.
- Student Dashboard link and sidebar route; optional local help beside the
  Student criteria input and within each evidence-map criterion's details.
- Exact original teacher text and seven-field exports are preserved.
- Unknown, multiple and ambiguous terms are labeled safely. Shared translations,
  negation and meta-language do not silently select a single interpretation.
- No official Pearson criteria, grades, predictions, assignment answers, AI
  requests, database schema changes or persistent learning-reflection records.
- Selected-word clearing leaves reviews/consent untouched. Confirmed session
  reset and account-state clearing remove learning reflections.

## Actual verification

Command: `python -m unittest discover -s tests -v`

**138 tests passed in 147.795 seconds: all 117 unchanged existing tests plus 21
new tests. Zero failures, errors or skips.**

`tests/test_command_words.py` contains:

- 10 content/detection tests: complete bilingual catalog, fictional examples,
  independent data loads, invalid content, English/Arabic aliases, ambiguity,
  unknown/oversized input, whole words, negation and no-provider behavior.
- 9 rendering/interaction tests: all ten words in both languages, checklist
  switching/clearing/isolation, reset cleanup, local-only rendering, unavailable
  content, verbatim input/export preservation and actual root navigation.
- 2 permission tests using synthetic identities against development PostgreSQL:
  teacher/signed-out denial and account-switch cleanup. No real Google identity
  was impersonated; synthetic accounts and their records were removed.

Additional checks passed:

- Identical counts and aggregate content fingerprints for all six existing
  workflow tables before and after the tests.
- OAuth generated settings and `.replit` environment configuration remained
  byte-for-byte unchanged, including after the existing workflow restart.
- Python compilation, `uv lock --check`, `uv pip check` and `git diff --check`.
- Current Main public `/`, `/_stcore/health` and `/_stcore/host-config` returned
  HTTP 200. A desktop screenshot successfully rendered the public homepage.

The protected guide's interactions were verified with Streamlit AppTest;
permissions were separately exercised against the development database. A real
signed-in browser walkthrough and mobile visual review were not performed.
No live Gemini request was needed or made for this feature.

No additional project tasks, merges, credentials changes or publications.
