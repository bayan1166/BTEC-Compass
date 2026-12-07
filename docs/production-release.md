# Production release — BTEC Compass by Team Zenith

## Status and boundary

The first owner-initiated publish assigned
`https://btec-compass-foundation.replit.app`, but its package-install stage failed;
there is no successful production build yet. The failed build logs confirm that
Publish copied development data to production before installation failed.
Read-only inspection found the existing profiles, link, reviews, submission and
feedback in production. Do not overwrite these records when retrying.

The latest failed remote attempt still ran pip despite the hosting-only
automatic-install flag. That flag alone was not effective for this installer.
The optional pip list has now moved, unchanged, from root `requirements.txt` to
`requirements/portable.txt` to remove the conflicting legacy installer input.
The root pre-build still installs the registered API dependency closure with
frozen pnpm. Python build and run now explicitly select the same project-local
uv environment. No dependency versions, application code, credentials or database
schema were changed. The next remote attempt confirmed automatic installation
now uses uv and both builds complete, but failed the startup health check.
Failed-revision runtime log queries returned no entries, so the exact startup
error remains unconfirmed.

Do not reuse a task preview URL for production. Do not assume development
profiles, roles, links, reviews or feedback automatically become production data.
Inspect the actual production database after publishing.

## Verified application configuration

The registered service is `artifacts/btec-compass: web`, preview path `/`.
Its manifest is `artifacts/btec-compass/.replit-artifact/artifact.toml`.

| Setting | Value |
|---|---|
| Production build, repository root | `uv sync --frozen` |
| Root pre-build, repository root | `pnpm --filter @workspace/api-server... install --frozen-lockfile` |
| Production start, repository root | `uv run --frozen --no-sync python artifacts/btec-compass/run.py` |
| Production build and run environment | `UV_PROJECT_ENVIRONMENT=.pythonlibs`, scoped to both production commands |
| Development start, artifact directory | `python run.py` |
| Listen address | `0.0.0.0` |
| Port | Runtime `PORT`; current artifact port `19395` |
| Startup probe | `/_stcore/health` |
| PDF fonts | Bundled `assets/fonts/DejaVuSans.ttf` and `DejaVuSans-Bold.ttf`, with licence |
| Schema source | Six modules exported by `lib/db/src/schema/index.ts` |

The launcher changes to the repository root, generates ignored 0600 OIDC settings
from the environment, and runs Streamlit. No tables or accounts are created by
startup. The generated authentication file is excluded from deployment uploads.
The `.pythonlibs` environment must remain eligible for inclusion in the published
image: the production launcher uses `--no-sync` and requires its installed
dependencies. The blanket `.replitignore` exclusion was removed with owner
approval. Secret-file and generated-output exclusions remain unchanged. This
corrects a packaging risk; remote startup must still be confirmed by Republish.
The command supports a runtime-assigned port; do not hardcode a public port or
change the existing root callback routing.

The unused API scaffold has its own production build, which was also checked.
The design sandbox has no production service. Neither is needed for Streamlit
authentication or analysis; do not introduce a new API/auth bridge.

## Environment checklist — names, never credential values

In **Publishing → Adjust settings**, verify the environment that will actually
run the published app. Never copy secrets into code, README, logs or chat.

- Existing secret `GEMINI_API_KEY`.
- Existing secret `OIDC_CLIENT_SECRET`.
- Existing secret `AUTH_COOKIE_SECRET` (at least 43 characters).
- Managed production `DATABASE_URL`, supplied by Replit. **Do not paste the
  development connection string into publishing settings.**
- Non-secret `OIDC_CLIENT_ID`: same approved Google Web client.
- Non-secret `OIDC_REDIRECT_URI`: the actual production origin plus
  `/oauth2callback`, exactly.
- `OIDC_DISCOVERY_URL=https://accounts.google.com/.well-known/openid-configuration`.
- Current verified model `GEMINI_MODEL=gemini-4-hydrogen`,
  `GEMINI_THINKING_LEVEL=LOW`, `BTEC_TIMEOUT_MS=120000`.

`SESSION_SECRET` is not a substitute for Streamlit's `AUTH_COOKIE_SECRET`.
Do not regenerate any existing credentials. Recheck model/quota availability
in the selected API project; availability and latency are provider-dependent.

### Keep development and production callbacks separate

Development's current authorized callback must remain:

```text
https://ed39596e-74b1-4476-bffa-84e0211ab6aa-00-2atbb1kt73edz.pike.replit.dev/oauth2callback
```

The assigned production callback is now:

```text
https://btec-compass-foundation.replit.app/oauth2callback
```

The inspected shared environment still contains the development callback; verify
the production-only publishing override before inviting users.
Google Cloud → Google Auth Platform → Clients → the approved **Web application**
client → **Authorized redirect URIs** → add that exact production callback.
Retain the working development callback. Save Google Cloud changes.

Configure the same production callback in the **production** application
environment, not by changing development's value. If the environment editor
reports a conflict with the shared `OIDC_REDIRECT_URI`, first record its current
non-secret value, then scope that unchanged value to **development** and the new
callback to **production**, removing only the conflicting shared definition.
Complete both entries before restarting development. Do not change client
credentials or unrelated shared settings. Verify the effective published callback
and keep the preview callback unchanged.

If Publishing does not show a final address until the first publish, perform a
fail-closed landing-page bootstrap: configure **production-only**
`OIDC_REDIRECT_URI` as empty, verify it does not inherit development's value,
and publish the homepage with sign-in intentionally unavailable. After obtaining
the real address, register its callback, set the production value, and republish.
Do not invite students or teachers until sign-in on the final production origin
works. Never bootstrap by pointing production sign-in at development.

## Exact owner-operated publishing sequence

1. Open **Publishing → Adjust settings**. Keep this as a server application, not
   a static site. Confirm the BTEC Compass production commands and startup probe
   above; do not replace them with `streamlit run app.py` that omits OIDC setup.
2. Review compute before spending or publishing. The current project target is
   **Autoscale** and has not been changed. Streamlit relies on long-lived
   WebSockets and process-local uploads/consent. For a predictable judged demo,
   use a single serving instance; consider **Reserved VM** for an always-on,
   single-process deployment. Selecting a different target/capacity is an owner
   decision, not something this release preparation applied. Multi-instance
   session affinity and browser reconnect behaviour have not been proven.
3. Select the final hostname and visibility. For an externally accessible
   hackathon demo, use the visibility appropriate to your judges; application
   Google sign-in still protects private routes. Choose geography before the
   first publish if the account offers it; that choice is permanent.
4. Review the production secrets/non-secret settings above. Resolve the
   production callback using the final hostname, or the fail-closed bootstrap.
5. In the Publish database review, select the managed production database.
   Replit compares development and production schemas and applies the reviewed
   schema during Publish, after the build. All six Compass tables must be
   present. There is no custom production migration/startup seeding command.
6. **Do not select “overwrite data.”** Do not import development student content,
   reset tables, change table ownership, or approve a destructive drop/rename.
   No schema change was made in this release. Stop if the migration review
   proposes unexpected destructive operations; inspect before approving.
7. Only the owner clicks **Publish**. Watch build/startup logs. Confirm
   `/_stcore/health` and the **rendered homepage**, then open the final address in
   a top-level browser tab for Google sign-in. An HTTP 200 alone is insufficient.
8. Inspect the production database and collect confirmed **production account
   UUIDs** after successful sign-in. Use the separate
   [production operator procedure](production-operator.md) for any missing
   teacher grant/link; do not assume the development operator command can run.
9. Use only synthetic documents for the production demo: verify AI consent,
   local preview, both-language downloads, private save/history, explicit share,
   teacher private draft/return and dashboard/progress paths. Confirm records
   survive an owner-controlled restart. Do not delete the existing demo reviews.

### Schema safety

Schema migration belongs to Replit Publish. Never run `scripts/post-merge.sh`,
`drizzle-kit push`, `push-force`, SQL DDL or an ad-hoc migration script against
production; never add them to build/start commands. Keep object ownership as
managed by Replit. Data authorization in the operator procedure is a distinct,
explicit owner action, not a schema migration.

## Known limits for the submission

- Not an official BTEC assessment or criteria library; teachers supply criteria.
- No grades, pass predictions, assignment answers or automatic academic decisions.
- Text-only supported PDFs; no OCR, scans, images or vector graphics.
- Arabic extraction/reading order depends on the source PDF's text/font mappings.
- AI can omit or misinterpret evidence; citation matching does not prove reasoning.
- One overall 120-second provider deadline; bounded retries only under the
  existing safe retry policy. Temporary quota/service errors remain possible.
- Unsaved uploads/preview/consent are session-local and may be lost on restart
  or reconnect; private saved reviews persist in PostgreSQL.
- Current automated and team manual checks do not establish production capacity,
  cross-replica affinity, universal mobile/browser compatibility or accessibility
  certification. Production sign-in/migration remain owner-operated gates.

Sources consulted:
[Publishing](https://docs.replit.com/features/publishing/overview),
[production schema review](https://docs.replit.com/features/data-and-storage/publish-database-changes),
[working with data](https://docs.replit.com/features/data-and-storage/work-with-your-data),
[secrets](https://docs.replit.com/core-concepts/project-editor/app-setup/secrets).

## Package-install repair verification

The failed publish ran automatic `pip install -r requirements.txt` before the
artifact uv command and hit Nix's `externally-managed-environment` protection.
No package version conflict was reported. Do not use `--break-system-packages`.
The subsequent remote attempt used the previous fix commit but still invoked
pip before either custom build. The hosting flag therefore did not stop this
legacy path. The optional pip dependency list is preserved byte-for-byte at
`requirements/portable.txt`; the root file is intentionally absent. The runtime
dependencies remain authoritative in unchanged `pyproject.toml` and `uv.lock`.
The existing Nix `sitecustomize` imports pip internals when pip is invoked; it
does not do so for the uv-managed Python launcher. No Nix files were edited.
Before this repair, no project-configured `PIP_TARGET`, `PIP_PREFIX`, `PIP_USER`,
`PIP_CONFIG_FILE`, `PYTHONHOME`, `PYTHONPATH`, `VIRTUAL_ENV` or uv environment
override was found.
No `replit.nix` or legacy project pip hook was found.

A clean all-workspace Node install additionally hit HTTP 403 from the package
firewall for dev-only `vite@7.3.7`. The production-filtered dependency closure
installed successfully (137 packages, three workspace projects), without
fetching that unused frontend package or weakening the firewall.

Earlier clean package checks, still valid for the unchanged dependency versions:

- Fresh uncached, hash-checked install of all 56 locked Python runtime packages.
- All 35 application modules imported with that fresh target and without the
  development site-packages on the import path.
- English and Arabic in-memory PDF rendering passed with bundled fonts.
- Fresh project wheel build passed with build isolation and no cached backend.
- Filtered clean pnpm install, registered API build, and store-prune step passed.
- Existing development `uv sync --frozen` passed without dependency changes.
- All **213 tests passed in 95.103 seconds**, none removed or skipped.

Follow-up verification of the explicit uv environment and production command:

- A new clean application directory had no Python environment before the build.
- The configured production build, with `--no-cache` added for verification,
  created `.pythonlibs` and installed **57 packages**, including the project.
- The launched interpreter's prefix matched that clean directory's `.pythonlibs`;
  all six checked dependency modules came from that environment.
- All **35 application modules** imported; English and Arabic PDFs rendered.
- The exact configured production command started on a temporary runtime port,
  returned **200 / `ok`** at `/_stcore/health`, and served Streamlit HTML at `/`.
- Native authentication preparation produced a **0600** generated configuration;
  the temporary server was stopped and its generated secret file removed.
- All existing **213 tests passed in 96.170 seconds**, none skipped, using that
  fresh uv-managed environment.
- The existing development workflow restarted successfully and its health
  endpoint returned **200 / `ok`**.
- Read-only before/after fingerprints of profiles, relationships, saved reviews,
  submissions and feedback matched in both databases.

These are clean-directory checks on the configured Python 3.13.11/Nix workspace,
not a claim that Replit's remote publishing image has already passed. A new
owner-initiated Republish must confirm the remote build and production startup.

### Runtime packaging follow-up

The owner approved removing only the `.pythonlibs` exclusion and its adjacent
comment from `.replitignore`. All secret-file exclusions remain intact.
The frozen uv check verified 57 installed packages, all 35 application modules
imported from the project environment, and the unchanged exact production
launcher returned **200 / `ok`** at its health endpoint and served Streamlit HTML.
The temporary probe was stopped and the existing development workflow restarted
successfully. Application code, dependency versions, authentication settings,
database configuration and the 213-test suite were unchanged. The full suite was
not rerun for this ignore-file-only correction; its last run is recorded above.
The remote startup failure remains unconfirmed until the owner republishes.
