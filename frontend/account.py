"""Native sign-in and fail-closed protected page boundary."""
from functools import wraps

import streamlit as st

from backend import identity
from backend.oidc_config import ready
from backend.workflow_db import WorkflowError, transaction
from frontend.components import text


def error_message(exc):
    messages = {
        "conflict": ("This record changed or the retry differs. Refresh and review it before trying again.",
                     "تغير السجل أو اختلفت إعادة المحاولة. حدّث الصفحة وراجعه قبل المحاولة مجدداً."),
        "invalid": ("Check the entered title, feedback and confirmation.",
                    "تحقق من العنوان والملاحظات والتأكيد."),
        "unavailable": ("Private records are temporarily unavailable. No public fallback is allowed. Retry later.",
                        "السجلات الخاصة غير متاحة مؤقتاً. لا يُسمح بوصول عام بديل. حاول لاحقاً."),
    }
    return text(*messages.get(str(exc), (
        "Access ended or is not permitted. Sign out and sign in again, or ask the operator about your access.",
        "انتهى الوصول أو غير مسموح به. سجّل الخروج ثم ادخل مجدداً، أو تواصل مع المشغّل بشأن صلاحياتك.",
    )))


def protected(role):
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            try:
                identity.current_access(role)
                return function(*args, **kwargs)
            except WorkflowError as exc:
                # Clear all account-bound state even for a database outage.
                # Keep the session handle so a revoked session cannot auto-renew.
                token = st.session_state.get("_app_session")
                binding = st.session_state.get("_identity_binding")
                identity.clear_account_state()
                if token:
                    st.session_state["_app_session"] = token
                    st.session_state["_identity_binding"] = binding
                st.error(error_message(exc))
        return wrapped
    return decorate


def checked_bytes(access, body):
    """Authorize deferred ephemeral downloads too, not just persisted exports."""
    with transaction() as conn:
        identity.guard(conn, access)
    return body


def sign_in():
    st.caption(text("Use Google hosted sign-in in a top-level browser tab, not the embedded preview.",
                    "استخدم تسجيل دخول Google في علامة تبويب مستقلة، وليس داخل المعاينة المضمّنة."))
    if not ready():
        st.warning(text("Sign-in is unavailable until the operator finishes Google OAuth configuration.",
                        "تسجيل الدخول غير متاح حتى يُكمل المشغّل إعداد Google OAuth."))
    if st.button(text("Sign in with Google", "تسجيل الدخول باستخدام Google"),
                 key="google_signin", disabled=not ready(), type="primary"):
        st.login()


def logout(access):
    """Do not claim other-tab revocation succeeded if the database is down."""
    try:
        identity.revoke(access)
    except WorkflowError:
        st.error(text("Could not revoke other sessions. Retry sign-out when the database is available.",
                      "تعذر إبطال الجلسات الأخرى. أعد تسجيل الخروج عندما تتاح قاعدة البيانات."))
        return
    identity.clear_account_state()
    st.logout()
