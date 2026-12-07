# Trusted production teacher and relationship setup

This is a **human infrastructure-operator procedure**, not an app endpoint or an
automatic migration. Nothing in this document has been executed against
production. The existing `scripts/compass_operator.py` remains deliberately
**development-only**; do not remove its guard or point development at production.

## Preconditions and explicit authorization

1. Publish and verify production Google sign-in and the six Compass tables first.
2. In a top-level tab on the production origin, each intended account signs in
   normally. Unknown users become Students; there is no first-user administrator.
3. The owner verifies the intended student's and teacher's identities through a
   trusted channel and records both exact **production** sidebar account UUIDs.
   A display name, email claim from another person, or a development UUID is not
   sufficient. Never insert profiles or guess OAuth subject identifiers.
4. Open Replit's **Database → Production Database → My Data → SQL console** as
   the trusted project owner. Confirm **Production**, not Development, is selected.
   Inspect only the two confirmed profiles and the corresponding link. Stop if
   either is absent, disabled, not Google-verified, or is the wrong account.
5. Obtain explicit owner approval for teacher promotion and the exact link.
   Promotion invalidates that teacher's existing login sessions and active links.
   No review, submission or feedback row is deleted. New sharing is still a
   separate Student action. Do not copy private drafts or reviews for a demo.

Read-only inspection, substituting only the two confirmed UUIDs:

```sql
SELECT id, issuer, role, disabled, created_at
FROM compass_profiles
WHERE id IN ('CONFIRMED_PRODUCTION_STUDENT_UUID'::uuid,
             'CONFIRMED_PRODUCTION_TEACHER_UUID'::uuid)
ORDER BY id;

SELECT student_id, teacher_id, active, generation
FROM compass_links
WHERE student_id = 'CONFIRMED_PRODUCTION_STUDENT_UUID'::uuid
  AND teacher_id = 'CONFIRMED_PRODUCTION_TEACHER_UUID'::uuid;
```

## Reviewed, atomic data operation

**Default is ROLLBACK (dry run).** Replace the three placeholders below only with
the verified UUIDs and the exact confirmation
`production grant-teacher-and-link STUDENT_UUID TEACHER_UUID`.
Invalid UUIDs/confirmation/accounts fail closed. First run the entire block with
`ROLLBACK`. Review the two resulting roles and link. Only after explicit approval,
rerun the same confirmed operation with the final `ROLLBACK` changed to `COMMIT`.
Do not leave a transaction open or split the block between SQL sessions.

This temporary `DO` block installs no functions, triggers, policies or admin APIs,
changes no schema/ownership, and mirrors the existing operator's revocation rules.

```sql
BEGIN;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '3s';

DO $operator$
DECLARE
    s uuid := 'CONFIRMED_PRODUCTION_STUDENT_UUID';
    t uuid := 'CONFIRMED_PRODUCTION_TEACHER_UUID';
    confirmation text := 'EXACT_PRODUCTION_CONFIRMATION';
    student compass_profiles%ROWTYPE;
    teacher compass_profiles%ROWTYPE;
BEGIN
    IF s = t OR confirmation IS DISTINCT FROM
       format('production grant-teacher-and-link %s %s', s, t) THEN
        RAISE EXCEPTION 'Exact distinct accounts and operator confirmation required';
    END IF;

    PERFORM id FROM compass_profiles
    WHERE id IN (s, t) ORDER BY id FOR UPDATE;
    SELECT * INTO student FROM compass_profiles WHERE id = s;
    SELECT * INTO teacher FROM compass_profiles WHERE id = t;

    IF student.id IS NULL OR teacher.id IS NULL
       OR student.disabled OR teacher.disabled
       OR student.role <> 'student'
       OR teacher.role NOT IN ('student', 'teacher')
       OR student.issuer <> 'https://accounts.google.com'
       OR teacher.issuer <> 'https://accounts.google.com' THEN
        RAISE EXCEPTION 'Existing enabled verified Student and intended teacher required';
    END IF;

    IF teacher.role <> 'teacher' THEN
        UPDATE compass_profiles
        SET role = 'teacher',
            valid_after = greatest(valid_after, floor(extract(epoch FROM clock_timestamp()))::bigint)
        WHERE id = t;
        UPDATE compass_sessions SET revoked_at = now()
        WHERE user_id = t AND revoked_at IS NULL;
        UPDATE compass_links
        SET active = false, generation = generation + 1, updated_at = now()
        WHERE (student_id = t OR teacher_id = t) AND active;
    END IF;

    INSERT INTO compass_links(student_id, teacher_id) VALUES (s, t)
    ON CONFLICT (student_id, teacher_id) DO UPDATE
    SET active = true, updated_at = now() WHERE NOT compass_links.active;

    RAISE NOTICE 'Confirmed teacher grant and link validated; no review was shared';
END
$operator$;

-- Inspect before committing. This displays no assignment text or private feedback.
SELECT id, role, disabled FROM compass_profiles
WHERE id IN ('CONFIRMED_PRODUCTION_STUDENT_UUID'::uuid,
             'CONFIRMED_PRODUCTION_TEACHER_UUID'::uuid) ORDER BY id;
SELECT student_id, teacher_id, active, generation FROM compass_links
WHERE student_id = 'CONFIRMED_PRODUCTION_STUDENT_UUID'::uuid
  AND teacher_id = 'CONFIRMED_PRODUCTION_TEACHER_UUID'::uuid;

ROLLBACK;
```

## Acceptance after an approved commit

- Verify Student remained Student, Teacher is enabled Teacher, and the exact
  relationship is active. Record the owner-approved action without credentials,
  provider subjects, assignment text or feedback content.
- Teacher signs out and signs in again through Google to replace revoked sessions.
- Student refreshes and sees the authorized teacher as an option.
- Confirm Teacher sees **no unshared private review**. Student explicitly shares
  the intended synthetic review; Teacher sees only that authorized submission.
- Draft feedback stays private until Teacher explicitly returns it.
- Existing record counts should not decrease. Do not delete demo reviews.
- If anything fails, stop and inspect the exact production context. Do not grant
  broad roles, bypass guards, copy development data or expose a public admin tool.

The SQL has been prepared for owner review; its production execution is **not**
part of the automated release verification. Production is not yet published.
