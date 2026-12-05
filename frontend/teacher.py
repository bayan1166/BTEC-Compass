"""Teacher view; deliberately no authentication or cross-user data access."""
import json
from pathlib import Path

import streamlit as st

from frontend.components import render_results, text

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def render() -> None:
    st.title(text("Teacher evidence review", "مراجعة الأدلة للمعلم"))
    st.info(text(
        "This view is not access-controlled. It can only show the mock review from "
        "this browser session or the developer fixture—not another student's work.",
        "هذه الواجهة ليست محمية بصلاحيات وصول. تعرض المراجعة التجريبية من جلسة "
        "المتصفح الحالية أو نموذج المطور فقط، وليس عمل طالب آخر.",
    ))
    source = st.radio(
        text("Review source", "مصدر المراجعة"),
        ["session", "fixture"],
        format_func=lambda value: text("Current session", "الجلسة الحالية")
        if value == "session" else text("Developer mock fixture", "نموذج المطور التجريبي"),
    )
    if source == "session":
        results = st.session_state.get("review_results")
        if not results:
            st.info(text(
                "No review yet. Create one in Student, or select the developer mock fixture.",
                "لا توجد مراجعة بعد. أنشئ واحدة في واجهة الطالب أو اختر نموذج المطور.",
            ))
            return
    else:
        st.caption(text(
            "Developer fixture only. Its description is not an official assessment criterion.",
            "نموذج للمطور فقط. الوصف ليس معيار تقييم رسمياً.",
        ))
        results = json.loads((DATA_DIR / "mock_results.json").read_text(encoding="utf-8"))
    render_results(results, "teacher_download")
