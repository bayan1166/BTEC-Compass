# Secure review workflow

## Configuration and cost boundary

The owner approved **native Streamlit Google OIDC + existing development
PostgreSQL**. There is no React/auth bridge, custom password, administrator
dashboard, or first-user administrator. The unused API scaffold stays unused.

1. In the [Google OAuth console](https://console.cloud.google.com/auth/overview),
   select an owner-approved development project. Check your organization's
   third-party sign-in policy, account eligibility, OAuth quota and current terms.
   **Do not enable billing or a paid identity plan. Stop if the console requires
   a paid service.** This integration requests only `openid email`, not Google
   Drive, Gmail, offline access, refresh tokens, or profile names.
2. Configure branding/consent with BTEC Compass and the correct owner contact.
   Use an appropriate External testing audience or your approved organization's
   Internal audience. Do not choose Personal-only mode for a multi-user demo.
   Arrange synthetic accounts for two students and two teachers. Google documents
   a 100-test-user limit for testing apps but exempts basic OpenID/email/profile
   sign-in from several testing restrictions; **the Google test-user list is not
   this application's authorization boundary**. Workspace/Advanced Protection
   restrictions can still prevent sign-in.
3. Create an **OAuth Web application** client. Register the exact current HTTPS
   preview origin followed by `/oauth2callback`. No wildcard, port, trailing slash
   or different origin is interchangeable. Use a top-level tab. The launcher
   preserves the artifact's existing root routing; Streamlit handles the callback,
   state, nonce, signature and audience validation through Authlib.
4. Set non-secret `OIDC_CLIENT_ID` and `OIDC_REDIRECT_URI`. Optional
   `OIDC_DISCOVERY_URL` must equal
   `https://accounts.google.com/.well-known/openid-configuration`.
   Store `OIDC_CLIENT_SECRET` and a cryptographically random `AUTH_COOKIE_SECRET`
   (at least 32 random bytes, encoded to at least 43 characters) in **Replit
   Secrets**, never chat or source control. Use a secure random generator or
   password manager. `SESSION_SECRET` is not reused.
5. Start/restart **artifacts/btec-compass: web**. For local startup use
   `python artifacts/btec-compass/run.py`, not a direct `streamlit run`: the
   launcher bridges environment settings to Streamlit's supported auth settings
   before importing its server. The generated `.streamlit/oidc.generated.toml`
   is access-restricted (0600), ignored by Git/deployment packaging, contains
   configuration secrets only, and is removed on unconfigured startup. Do not
   commit or copy that file. Configuration errors keep sign-in unavailable.

No service billing was activated by this implementation. Development PostgreSQL
was already available. Gemini, production compute/storage/database or future
identity-provider choices can incur charges and require separate authorization.
There is **no production callback configured by this work**; do not repurpose a
development callback or publish as a setup workaround.

References checked: [Streamlit authentication](https://docs.streamlit.io/develop/concepts/connections/authentication),
[Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect),
[Google audience limits](https://support.google.com/cloud/answer/15549945),
[Google OAuth policies](https://developers.google.com/identity/protocols/oauth2/policies).
The owner's organization-specific policy/console quota cannot be verified without
their configuration.

## Database and operator setup

`lib/db/src/schema/` is the schema source of truth. Apply development schema with
`pnpm --filter @workspace/db run push`. The post-merge script uses that same
development flow. There is no startup DDL, Python migration, trigger or production
migration command. The application pool stores connections only, never user data.

All new verified accounts are students. After signing in, each person can give
the operator their Compass account UUID shown in the sidebar. An operator who
already knows a provider's exact subject may resolve that **existing verified**
account:

```sh
python scripts/compass_operator.py --environment development resolve GOOGLE_SUBJECT
python scripts/compass_operator.py --environment development grant-teacher ACCOUNT_UUID
python scripts/compass_operator.py --environment development link STUDENT_UUID TEACHER_UUID
python scripts/compass_operator.py --environment development unlink STUDENT_UUID TEACHER_UUID
python scripts/compass_operator.py --environment development revoke-teacher TEACHER_UUID
python scripts/compass_operator.py --environment development disable ACCOUNT_UUID
python scripts/compass_operator.py --environment development enable ACCOUNT_UUID
```

Writes without `--confirm` only print the required exact confirmation. Verify the
environment and UUIDs, then repeat with that confirmation. Commands are available
only from a trusted development shell with database access and configured Google
identities; never expose this module through the web app. There is no public
directory, identity lookup by email, or operator web role. Production operations
are deliberately not provided in this development-only tool.

Role/disabled-state changes revoke sessions and active links. Users must sign in
again **after** the operation's second. Unlinking is idempotent; re-linking does
not restore any old submissions. The student must explicitly share again.
Operator/database credentials are trusted infrastructure, not an application role.

## Permission matrix

All protected service methods check current database role, disabled state,
session expiry/revocation and identity binding within their transaction.
Unpredictable IDs are not considered authorization.

| Action | Student owner | Other student | Linked teacher | Unlinked/revoked teacher |
| --- | --- | --- | --- | --- |
| Analyze / save private snapshot | Yes | Own work only | No | No |
| List private history / export / delete | Own only | No | No | No |
| List authorized teachers | Own active links only | Own links only | No | No |
| Share saved snapshot | Own review + active teachers only | No | No | No |
| List/read/export shared AI content | Own saved review | No | Explicit share + current link | No |
| Read/write private feedback draft | No | No | Own shared submission only | No |
| Explicitly return feedback | No | No | Own shared submission only | No |
| Read returned feedback | Own review, active link/share only | No | Own shared submission | No |
| Grant roles / edit links | No | No | No | No |

The home and branded sign-in entry are public. Forged query parameters, selected
record IDs, claimed role fields or session-state role values cannot grant access.
No provider tokens are exposed or persisted by application records. The identity
key is verified issuer + subject, never mutable email/name.

## Privacy, retries and deletion

Only an explicit save persists the original seven-field review snapshot plus
assignment title, review mode, guidance language, owner and workflow timestamps.
There is no assignment filename, PDF, full extracted text or account email/name
in the database. Quotes **are document content**; the save and share disclosures
say so. Saving is separate from Gemini consent. AI review content is never
updated by feedback or later analysis. JSON exports retain all seven original
fields, without added role/mode/feedback fields. Mock records remain labeled mock.

Per-analysis save keys make save retries idempotent. A reused key with different
content fails rather than overwriting. A review has at most one submission per
teacher per active link generation. Drafts and returned feedback are separate
columns; a new draft never changes what the student last received. Version checks
reject stale concurrent edits; operation keys make exact feedback retries safe.

Students retain reviews until confirmed deletion. Deletion uses one transaction
and foreign-key cascades to remove submissions and feedback; subsequent teacher
reads/exports/writes fail. Already downloaded copies and provider-managed backup
history are outside application deletion. This is not an institutional record
system or a legal retention guarantee.

Logout clears transient widgets, uploads, analysis, consent, selection and
account-bound state. It invalidates **all** this account's app sessions and rejects
old native identity cookies, including tabs that have not yet created an app
session. Other tabs fail on their next protected action; already rendered content
cannot be recalled from a browser. A fresh Google login is required. Identity
changes also clear transient state. Database errors fail closed; if revocation
cannot be recorded, the UI explicitly asks the user to retry sign-out and does
not claim other tabs were revoked. Google itself remains signed in after app
logout (Google advertises no RP logout endpoint).

App sessions last at most one hour and never exceed the provider-claim expiry.
Provider account changes are not live-introspected: Google token expiry and
operator-controlled disabling are the enforced local boundary. Deferred export
callbacks recheck permissions, ownership/link state and session validity at
generation time rather than preparing files on page render. Once an export has
been generated/transferred, its downloaded copy cannot be revoked.

Reset session remains an explicitly confirmed transient-input reset, not logout
or deletion of persistent history. Switching language does not translate stored
review content or call Gemini.

## Verification

### Recorded automated and startup check results (2026-12-05)

- **Passed:** `python -m unittest discover -s tests -v` — 80 tests, zero
  failures/errors/skips in the configured development environment. This includes
  bilingual dashboard save/share/draft/return/delete controls with synthetic
  verified-identity injection and the real PostgreSQL services, plus simultaneous
  save/share/stale-feedback races.
- **Passed:** `pnpm run typecheck` and `git diff --check`.
- **Passed:** Google's public discovery document (issuer and HTTPS endpoints),
  HTTP 200 through the shared preview proxy, public-page screenshot and
  English/Arabic public navigation with no exceptions.
- **Passed:** workflow restart with no application errors in the fresh logs.

These automated results were recorded before the guided manual acceptance below.
They were not rerun solely for this documentation update; no application code was
changed during the manual sequence. Automated model calls remain synthetic and
are distinct from the team's consented real Gemini test.

### Team-reported live acceptance (2026-12-05)

The team performed the following checks in top-level browser tabs and reported
each result through the guided acceptance questions. These are **user-reported
live results**, not an agent-controlled browser run or an independent inspection
of provider/network traces. A and C are separate students; B is the linked teacher.
Only synthetic assignment data was used.

- **Passed, team-reported:** real Google sign-in returned to the student dashboard
  with the default student role; all three accounts could sign in.
- **Passed, team-reported:** the trusted operator promoted B using the existing
  development-only command and explicit confirmation. B's fresh login showed
  Teacher; A and C remained Students.
- **Passed, team-reported:** the operator linked A to B. B subsequently appeared
  in A's authorized-teacher selector; C remained unlinked.
- **Passed, team-reported:** A completed the real Gemini review and separate
  private-save step using the synthetic PDF and two practice criteria. The saved
  review reopened in history with Gemini mode and its UTC timestamp.
- **Passed, team-reported:** B could not see the review before explicit sharing.
  Sharing exposed one matching Pending submission; repeating the share did not
  create a duplicate or change the saved AI evidence.
- **Passed, team-reported:** B saved and reloaded a private feedback draft. A
  could not see its text, and the submission remained Pending.
- **Passed, team-reported:** B explicitly returned replacement synthetic feedback.
  A received matching returned text with Reviewed status and a UTC timestamp.
  AI findings remained unchanged and separate from teacher feedback.
- **Passed, team-reported:** normal-screen isolation checks showed A and C only
  their own histories. C's separate offline mock control was correctly labelled;
  C could not see A's review/feedback or select B as a teacher. B could see A's
  explicit share but not C's unshared control.
- **Passed, team-reported:** signing A out in one tab blocked a fresh protected
  action in A's other open tab. B and C retained their own authorized access.
  Previously rendered browser content was not treated as a new protected read.
- **Passed, team-reported:** after fresh A/B sign-ins and refreshes, saved review
  content, role/link/share state and returned feedback remained, without recreated
  records. A's upload, entered criteria, unsaved analysis and prior consent were
  cleared. C's control remained separate.

The synthetic PDF is available at
`test-materials/secure-workflow/synthetic-assignment-a.pdf`. It contains invented
practice content, not an official assessment or personal student information.
The agent did not make a real Gemini request on the team's behalf. No Gemini
model/thinking configuration, analysis schema, frontend design or role/link
implementation was changed during these checks. No additional tasks, merge or
publication were performed.

Run:

```sh
python -m unittest discover -s tests -v
pnpm run typecheck
```

`tests/test_secure_workflow.py` creates/removes only synthetic development
principals and checks two students, linked/unlinked teachers, ownership and
forged IDs, default roles, share/save retries, immutable snapshots, draft privacy,
returned feedback, stale feedback versions, link and role/disabled revocation,
other-tab logout/stale-cookie rejection, session expiry, cascading deletion,
pagination and persistence from a fresh Python process.

Analysis/consent/schema/renderer/bilingual regressions use isolated test-only
identity mocks where needed. They are not provider-login tests and there is no
test bypass in application code. The former unauthenticated Teacher/session
fixture tests now use a test-only shared-renderer harness, not the real inbox.

### Limits and checks not manually performed

- The live group used two students and one teacher, not a second unlinked teacher.
  Linked/unlinked teacher access and forged IDs were covered by automated service
  checks; normal-screen isolation alone does not establish resistance to crafted
  requests.
- Manual provider-negative cases (missing/replayed state, stale callback and
  manipulated nonce/signature) were not exercised. Successful sign-in does not
  independently verify those rejection paths; native Streamlit/Authlib remains
  responsible for provider validation.
- Live deletion, role/link revocation, automatic expiry, stale-feedback conflicts
  and save/feedback retry races were not exercised by the team. These are covered
  by the automated checks described above; only share retry was manually checked.
- The final manual persistence check covered refresh and new authenticated
  sessions, not a live server restart or backup recovery. Automated persistence
  was also checked from a fresh Python process.
- Manual database-outage recovery and a full English/Arabic live acceptance sweep
  were not performed. Existing bilingual automated checks and public-page checks
  must not be described as a full bilingual multi-account browser pass.
- Production authentication, production migration, publishing and billing
  activation were outside this development verification.

No failure was reported in the guided manual sequence. Unperformed checks are
not passing live results. Missing configuration in future environments must be
reported as blocked/skipped, never as a passing end-to-end result.
