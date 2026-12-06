"""Identity is read ONLY from Streamlit's provider-verified st.user.

Every protected operation checks live profiles and revocable sessions in its
transaction. Session state contains only a random session capability, not a role.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import os
import secrets
import time

from backend.oidc_config import ISSUER
from backend.workflow_db import WorkflowError, transaction


@dataclass(frozen=True)
class Identity:
    issuer: str
    subject: str
    issued_at: int
    expires_at: int


@dataclass(frozen=True)
class Access:
    identity: Identity
    token: str


def verified_identity():
    import streamlit as st
    from backend.oidc_config import ready
    if not ready() or not getattr(st.user, "is_logged_in", False):
        raise WorkflowError("signin")
    return claims_identity(dict(st.user))


def claims_identity(claims, *, allow_expired_for_logout=False):
    """Called only on native verified claims, not browser/query/session input."""
    now = int(time.time())
    issuer = claims.get("iss")
    sub = claims.get("sub")
    iat, exp = claims.get("iat"), claims.get("exp")
    if (issuer not in (ISSUER, "accounts.google.com")
            or not isinstance(sub, str) or not sub or len(sub) > 255
            or claims.get("aud") != os.environ.get("OIDC_CLIENT_ID")
            or type(iat) is not int or type(exp) is not int
            or iat > now + 30 or (exp <= now and not allow_expired_for_logout) or iat >= exp
            or claims.get("email_verified") is not True):
        raise WorkflowError("signin")
    return Identity(ISSUER, sub, iat, exp)


def digest(token):
    return sha256(token.encode()).hexdigest()


def guard(conn, access, role=None):
    """Locks serialize protected actions with logout and operator revocation."""
    if not isinstance(access, Access) or access.identity.expires_at <= time.time():
        raise WorkflowError("signin")
    identity = access.identity
    user = conn.execute("""
        SELECT p.* FROM compass_profiles p
        JOIN compass_sessions s ON s.user_id=p.id
        WHERE p.issuer=%s AND p.subject=%s AND s.token_hash=%s
          AND NOT p.disabled AND s.revoked_at IS NULL
          AND s.expires_at > now() AND s.issued_at=%s AND p.valid_after < %s
        FOR SHARE OF p, s
    """, (identity.issuer, identity.subject, digest(access.token),
          identity.issued_at, identity.issued_at)).fetchone()
    if not user or (role and user["role"] != role):
        raise WorkflowError("denied")
    return user


def establish(identity, existing=None):
    """No first-user admin; old signed cookies cannot re-mint revoked sessions."""
    if existing:
        access = Access(identity, existing)
        with transaction() as conn:
            user = guard(conn, access)
        return access, user
    if identity.expires_at <= time.time():
        raise WorkflowError("signin")
    with transaction() as conn:
        conn.execute("""
            INSERT INTO compass_profiles(issuer,subject) VALUES (%s,%s)
            ON CONFLICT (issuer,subject) DO NOTHING
        """, (identity.issuer, identity.subject))
        user = conn.execute("""
            SELECT * FROM compass_profiles WHERE issuer=%s AND subject=%s FOR UPDATE
        """, (identity.issuer, identity.subject)).fetchone()
        if user["disabled"] or user["valid_after"] >= identity.issued_at:
            raise WorkflowError("signin")
        token = secrets.token_urlsafe(32)
        conn.execute("""
            INSERT INTO compass_sessions(token_hash,user_id,issued_at,expires_at)
            VALUES (%s,%s,%s,%s)
        """, (digest(token), user["id"], identity.issued_at,
              datetime.fromtimestamp(min(identity.expires_at, time.time() + 3600), timezone.utc)))
    return Access(identity, token), user


def revoke(access):
    """Account-wide revocation also prevents still-open tabs minting new sessions."""
    with transaction() as conn:
        # Acquire the profile's exclusive lock FIRST, unlike a read then upgrade.
        user = conn.execute("""
            SELECT p.id FROM compass_profiles p
            JOIN compass_sessions s ON s.user_id=p.id
            WHERE p.issuer=%s AND p.subject=%s AND s.token_hash=%s
            FOR UPDATE OF p
        """, (access.identity.issuer, access.identity.subject, digest(access.token))).fetchone()
        if not user:
            raise WorkflowError("denied")
        _revoke_profile(conn, user["id"])


def _revoke_profile(conn, user_id):
    conn.execute("""
        UPDATE compass_profiles SET valid_after=greatest(valid_after,%s) WHERE id=%s
    """, (int(time.time()), user_id))
    conn.execute("UPDATE compass_sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL",
                 (user_id,))


def revoke_native():
    """A fresh/expired native tab may lack an app handle. Revoke before logout.

    Expiry is relaxed ONLY to remove access, never to read or write reviews.
    A database outage must not turn this into cookie-only logout while other tabs
    still hold application sessions.
    """
    import streamlit as st
    from backend.oidc_config import ready
    if not ready() or not getattr(st.user, "is_logged_in", False):
        raise WorkflowError("signin")
    native = claims_identity(dict(st.user), allow_expired_for_logout=True)
    with transaction() as conn:
        user = conn.execute("""
            SELECT id FROM compass_profiles WHERE issuer=%s AND subject=%s FOR UPDATE
        """, (native.issuer, native.subject)).fetchone()
        if user:
            _revoke_profile(conn, user["id"])


def clear_account_state():
    import streamlit as st
    language = st.session_state.get("language", "English")
    # Includes uploads, widget keys, consent, selected IDs and all review content.
    for key in list(st.session_state):
        del st.session_state[key]
    st.session_state["language"] = language


def current_access(role=None):
    """Safe at the start of every protected render and again before analysis."""
    import streamlit as st
    identity = verified_identity()
    prior = st.session_state.get("_identity_binding")
    binding = (identity.issuer, identity.subject, identity.issued_at)
    if prior is not None and prior != binding:
        clear_account_state()
    access, user = establish(identity, st.session_state.get("_app_session"))
    st.session_state["_identity_binding"] = binding
    st.session_state["_app_session"] = access.token
    with transaction() as conn:
        user = guard(conn, access, role)
    return access, user
