"""BTEC Compass entry point. Run with: streamlit run app.py."""
from pathlib import Path

import streamlit as st

from frontend import home, student, teacher, history, dashboards, progress, criteria_guide
from frontend.components import text
from frontend.components import refresh_analysis_config, retain_inputs
from frontend.account import error_message, logout, sign_in
from backend import identity
from backend.workflow_db import WorkflowError

st.set_page_config(page_title="BTEC Compass | Team Zenith", layout="wide")
refresh_analysis_config()

access, user, access_error = None, None, None
logged_in = bool(getattr(st.user, "is_logged_in", False))
if logged_in:
    try:
        access, user = identity.current_access()
    except WorkflowError as exc:
        access_error = error_message(exc)
        # Preserve the revocable capability while discarding private contents.
        token = st.session_state.get("_app_session")
        binding = st.session_state.get("_identity_binding")
        identity.clear_account_state()
        if token:
            st.session_state["_app_session"] = token
            st.session_state["_identity_binding"] = binding
elif "_app_session" in st.session_state or "_identity_binding" in st.session_state:
    identity.clear_account_state()

with st.sidebar:
    st.title("BTEC Compass")
    st.caption("Team Zenith")
    languages = ["English", "العربية"]
    language = st.selectbox("Language / اللغة", languages,
                           index=languages.index(st.session_state.get("language", "English")))
    st.session_state["language"] = language
    pages = ["home"]
    if user:
        pages += (["student_dashboard", "student", "history", "progress", "criteria_guide"]
                  if user["role"] == "student" else ["teacher_dashboard", "teacher"])
        st.caption(text("Account ID", "معرّف الحساب"))
        st.code(str(user["id"]), language=None)
        st.caption(text("Student", "الطالب") if user["role"] == "student" else text("Teacher", "المعلم"))
        if st.button(text("Sign out of all app sessions", "الخروج من جميع جلسات التطبيق")):
            logout(access)
    elif not logged_in:
        sign_in()
    else:
        st.error(access_error)
        if st.button(text("Sign out", "تسجيل الخروج")):
            token = st.session_state.get("_app_session")
            binding = st.session_state.get("_identity_binding")
            if token and binding:
                logout(identity.Access(identity.Identity(*binding, 0), token))
            else:
                try:
                    identity.revoke_native()
                    identity.clear_account_state()
                    st.logout()
                except WorkflowError as exc:
                    st.error(error_message(exc))
    labels = {"home": text("Home", "الرئيسية"), "student": text("Student", "الطالب"),
              "history": text("My history", "سجلي"), "teacher": text("Teacher", "المعلم"),
              "student_dashboard": text("Student Dashboard", "لوحة الطالب"),
              "teacher_dashboard": text("Teacher Dashboard", "لوحة المعلم"),
              "progress": text("Progress Tracking", "تتبع التقدم"),
              "criteria_guide": text("Understand Your Criteria", "افهم معاييرك")}
    role = user["role"] if user else None
    if (st.session_state.get("compass_nav_role") != role
            or st.session_state.get("compass_navigation") not in pages):
        st.session_state["compass_navigation"] = (
            "student_dashboard" if role == "student" else
            "teacher_dashboard" if role == "teacher" else "home")
        st.session_state["compass_nav_role"] = role
    page = st.radio(
        text("Navigation", "التنقل"),
        pages, format_func=labels.__getitem__, key="compass_navigation",
    )
    st.caption(text("Offline mock or consented AI review", "تجربة دون اتصال أو مراجعة بالذكاء الاصطناعي بموافقة"))
    st.caption(text(
        "Private by default. Sharing and returning feedback require explicit actions.",
        "الخصوصية افتراضياً. تتطلب المشاركة وإعادة الملاحظات إجراءً صريحاً.",
    ))

# Direction-only CSS is necessary for Arabic support; all visuals stay native.
direction = "rtl" if language == "العربية" else "ltr"
css = (Path(__file__).parent / "frontend" / "styles.css").read_text()
st.markdown(f"<style>{css.replace('__DIRECTION__', direction)}</style>", unsafe_allow_html=True)
# Retain widget-backed work only on routes where its uploader is NOT rendered.
# Reassigning an uploader's key on its own route is forbidden by Streamlit.
# Account revocation/identity-switch cleanup has already run above.
if page != "student":
    retain_inputs()
{"home": home.render, "student": student.render, "teacher": teacher.render,
 "history": history.render, "student_dashboard": dashboards.render_student,
 "teacher_dashboard": dashboards.render_teacher, "progress": progress.render,
 "criteria_guide": criteria_guide.render}[page]()
st.divider()
st.caption(text(
    "BTEC Compass · Developed by Team Zenith · Review support, not an official assessment.",
    "BTEC Compass · تطوير Team Zenith · أداة مساعدة للمراجعة وليست تقييماً رسمياً.",
))
