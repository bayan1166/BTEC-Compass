"""BTEC Compass entry point. Run with: streamlit run app.py."""
from pathlib import Path

import streamlit as st

from frontend import home, student, teacher
from frontend.components import text
from frontend.components import refresh_analysis_config

st.set_page_config(page_title="BTEC Compass | Team Zenith", layout="wide")
refresh_analysis_config()

with st.sidebar:
    st.title("BTEC Compass")
    st.caption("Team Zenith")
    language = st.selectbox("Language / اللغة", ["English", "العربية"])
    st.session_state["language"] = language
    page = st.radio(
        text("Navigation", "التنقل"),
        ["home", "student", "teacher"],
        format_func=lambda value: {
            "home": text("Home", "الرئيسية"),
            "student": text("Student", "الطالب"),
            "teacher": text("Teacher", "المعلم"),
        }[value],
    )
    st.info(text("Offline mock or consented Gemini review", "تجربة دون اتصال أو مراجعة Gemini بموافقة"))
    st.caption(text(
        "No accounts. Student and Teacher are views, not access roles.",
        "لا توجد حسابات. الطالب والمعلم واجهتان وليستا صلاحيات وصول.",
    ))

# Direction-only CSS is necessary for Arabic support; all visuals stay native.
direction = "rtl" if language == "العربية" else "ltr"
css = (Path(__file__).parent / "frontend" / "styles.css").read_text()
st.markdown(f"<style>{css.replace('__DIRECTION__', direction)}</style>", unsafe_allow_html=True)
{"home": home.render, "student": student.render, "teacher": teacher.render}[page]()
st.divider()
st.caption(text(
    "BTEC Compass · Developed by Team Zenith · Review support, not an official assessment.",
    "BTEC Compass · تطوير Team Zenith · أداة مساعدة للمراجعة وليست تقييماً رسمياً.",
))
