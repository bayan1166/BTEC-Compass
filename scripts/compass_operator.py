"""Trusted-shell-only account administration. Never imported by the web UI."""
import argparse
import os
from pathlib import Path
import sys
import time
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.oidc_config import ISSUER, ready
from backend.workflow_db import transaction, WorkflowError


def apply(conn, action, account, other=None):
    """Operator authority comes from shell/database access, never a web role."""
    ids = sorted({str(UUID(account))} | ({str(UUID(other))} if other else set()))
    rows = conn.execute("SELECT * FROM compass_profiles WHERE id=ANY(%s::uuid[]) ORDER BY id FOR UPDATE",
                        (ids,)).fetchall()
    users = {str(r["id"]): r for r in rows}
    if any(value not in users for value in ids):
        raise ValueError("Accounts must have signed in successfully first.")
    user = users[str(UUID(account))]
    if action in ("link", "unlink"):
        teacher = users[str(UUID(other))]
        if user["role"] != "student" or teacher["role"] != "teacher" or user["id"] == teacher["id"]:
            raise ValueError("An existing student and teacher are required, in that order.")
        if user["disabled"] or teacher["disabled"]:
            raise ValueError("Disabled accounts cannot be linked.")
        if action == "link":
            conn.execute("""
                INSERT INTO compass_links(student_id,teacher_id) VALUES (%s,%s)
                ON CONFLICT (student_id,teacher_id) DO UPDATE
                SET active=true,updated_at=now() WHERE NOT compass_links.active
            """, (user["id"], teacher["id"]))
        else:
            conn.execute("""
                UPDATE compass_links SET active=false,generation=generation+1,updated_at=now()
                WHERE student_id=%s AND teacher_id=%s AND active
            """, (user["id"], teacher["id"]))
        return
    role = "teacher" if action == "grant-teacher" else "student"
    disabled = action == "disable"
    if action in ("grant-teacher", "revoke-teacher"):
        if user["role"] == role:
            return
        conn.execute("UPDATE compass_profiles SET role=%s WHERE id=%s", (role, user["id"]))
    elif action in ("disable", "enable"):
        if user["disabled"] == disabled:
            return
        conn.execute("UPDATE compass_profiles SET disabled=%s WHERE id=%s", (disabled, user["id"]))
    else:
        raise ValueError("Unknown operator action.")
    # Role changes/disable invalidate all old links and signed login cookies.
    conn.execute("""
        UPDATE compass_links SET active=false,generation=generation+1,updated_at=now()
        WHERE (student_id=%s OR teacher_id=%s) AND active
    """, (user["id"], user["id"]))
    conn.execute("UPDATE compass_profiles SET valid_after=greatest(valid_after,%s) WHERE id=%s",
                 (int(time.time()), user["id"]))
    conn.execute("UPDATE compass_sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL",
                 (user["id"],))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True, choices=["development"])
    parser.add_argument("action", choices=["resolve", "grant-teacher", "revoke-teacher",
                                         "link", "unlink", "disable", "enable"])
    parser.add_argument("account", help="Verified provider subject for resolve; otherwise Compass account UUID")
    parser.add_argument("other", nargs="?", help="Teacher UUID for link/unlink")
    parser.add_argument("--issuer", default=ISSUER, choices=[ISSUER])
    parser.add_argument("--confirm", help="Exact confirmation printed by the dry run")
    args = parser.parse_args()
    if os.environ.get("REPLIT_DEPLOYMENT") == "1" or not ready():
        parser.error("Requires configured Google identities in the development workspace; never run in a deployment.")
    try:
        with transaction() as conn:
            if args.action == "resolve":
                row = conn.execute("""
                    SELECT id,role,disabled,created_at FROM compass_profiles WHERE issuer=%s AND subject=%s
                """, (args.issuer, args.account)).fetchone()
                print(dict(row) if row else "No verified account found. Sign in first.")
                return
            account = str(UUID(args.account))
            other = str(UUID(args.other)) if args.other else None
            if (args.action in ("link", "unlink")) != bool(other):
                parser.error("Only link/unlink require a second account.")
            confirmation = f"development {args.action} {account}" + (f" {other}" if other else "")
            if args.confirm != confirmation:
                print("No change made. Confirm the selected environment and accounts with:")
                print(f'--confirm "{confirmation}"')
                return
            apply(conn, args.action, account, other)
        print("Confirmed development operation completed.")
    except (ValueError, WorkflowError):
        parser.exit(1, "Operation failed safely. Check configuration, exact verified accounts and database access.\n")


if __name__ == "__main__":
    main()
