# BTEC Compass — Team Zenith

Python/Streamlit foundation for bilingual assignment-review support. Tagline: Know your progress before you submit.

## BTEC Compass foundation

- Run `python artifacts/btec-compass/run.py`; the launcher prepares supported native OIDC settings before starting Streamlit.
- The registered `artifacts/btec-compass: web` workflow launches the same root app through its Python launcher.
- `README.md` documents the shared seven-field JSON contract and Frontend, Backend and Testing ownership.
- Use `backend.ai_analyzer.analyze_assignment(pdf_bytes, criteria)` as the sole analysis interface.
- Offline mock by default; real AI is permitted only in an explicit input-bound consent scope. The active provider is Replit-managed OpenAI; legacy Gemini remains explicitly selectable, never an automatic fallback. Never silently fall back to mock after real errors.
- No official criteria, assignment answers or grades. See README for AI configuration, limits and privacy.
- The owner approved Streamlit native Google OIDC plus existing development PostgreSQL. No React/auth bridge or custom passwords.
- Arabic RTL and English are supported. Uploaded PDFs and full text remain session-local. Explicit save persists immutable seven-field review snapshots, never PDFs or filenames.
- All new accounts are students. Teacher roles and student–teacher links are operator-only; see `docs/security-workflow.md`.
- Keep identity anchored to provider-verified issuer/subject and live DB roles/revocable sessions, not user-selected role or session state.
- The generated `.streamlit/oidc.generated.toml` contains secrets: ignored, 0600, startup-generated only. Never commit it.
- Existing pnpm/API scaffolding below is not used by the Streamlit app.

## Run & Operate

- `pnpm --filter @workspace/api-server run dev` — run the API server (port 5000)
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from the OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- Required env: `DATABASE_URL` — Postgres connection string

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9
- API: Express 5
- DB: PostgreSQL + Drizzle ORM
- Validation: Zod (`zod/v4`), `drizzle-zod`
- API codegen: Orval (from OpenAPI spec)
- Build: esbuild (CJS bundle)

## Where things live

_Populate as you build — short repo map plus pointers to the source-of-truth file for DB schema, API contracts, theme files, etc._

## Architecture decisions

_Populate as you build — non-obvious choices a reader couldn't infer from the code (3-5 bullets)._

## Product

_Describe the high-level user-facing capabilities of this app once they exist._

## User preferences

_Populate as you build — explicit user instructions worth remembering across sessions._

## Gotchas

_Populate as you build — sharp edges, "always run X before Y" rules._

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
