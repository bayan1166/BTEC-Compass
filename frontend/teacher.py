"""Teacher is an unauthenticated view, not a cross-user submission system."""
import json
from pathlib import Path

import streamlit as st

from frontend.components import (
    empty_state, page_header, render_results, retain_inputs, session_reset_controls, text,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def render() -> None:
    retain_inputs()
    page_header(
        text("INSPECT / TEACHER", "الاستعراض / المعلم"),
        text("Teacher evidence review", "مراجعة الأدلة للمعلم"),
        text("One shared evidence format. Always check the review source.",
             "تنسيق موحد للأدلة. تحقق دائماً من مصدر المراجعة."),
        "fact_check",
    )
    session_reset_controls()
    st.info(text(
        "This view is not access-controlled. Student and Teacher are views, not protected roles. "
        "Only this browser session's review or a developer mock fixture is available—not another student's work.",
        "هذه الواجهة غير محمية بصلاحيات وصول. الطالب والمعلم واجهتان وليستا دورين محميين. "
        "المتاح هو مراجعة هذه الجلسة أو نموذج المطور التجريبي فقط، وليس عمل طالب آخر.",
    ), icon=":material/lock_open:")
    source = st.radio(
        text("Review source", "مصدر المراجعة"),
        ["session", "fixture"],
        format_func=lambda value: text("Current session", "الجلسة الحالية")
        if value == "session" else text("Developer mock fixture", "نموذج المطور التجريبي"),
        horizontal=True, key="teacher_source",
    )
    if source == "session":
        st.subheader(text("Source / Current browser session", "المصدر / جلسة المتصفح الحالية"),
                     icon=":material/devices:")
        st.caption(text(
            "Created in Student in this session. No named student, account or submission history is attached.",
            "أُنشئت في واجهة الطالب بهذه الجلسة. لا ترتبط باسم طالب أو حساب أو سجل تسليمات.",
        ))
        if "review_results" not in st.session_state:
            with st.container(border=True):
                empty_state(text("No session review yet", "لا توجد مراجعة للجلسة بعد"),
                            text("Nothing has been generated in Student during this session.",
                                 "لم يُنشأ شيء في واجهة الطالب خلال هذه الجلسة."))
                st.write(text(
                    "Use Student in the sidebar to select a PDF, add teacher-supplied criteria and choose offline mock or consented Gemini review. "
                    "Or select Developer mock fixture above to inspect the format without an upload.",
                    "اختر الطالب لتحديد PDF وإضافة معايير المعلم واختيار التجربة دون اتصال أو مراجعة Gemini بموافقة. "
                    "أو اختر نموذج المطور أعلاه لاستعراض التنسيق دون رفع ملف.",
                ))
                st.caption(text("On a narrow screen, open the sidebar from the top corner.",
                                "على الشاشات الضيقة، افتح الشريط الجانبي من الزاوية العلوية."))
            return
        results = st.session_state["review_results"]
    else:
        st.subheader(text("Source / Developer fixture", "المصدر / نموذج المطور"),
                     icon=":material/code:")
        st.caption(text(
            "Static demonstration, not a submission. Its description is not an official criterion. "
            "Viewing this fixture never replaces the student's session review.",
            "عرض توضيحي ثابت وليس تسليماً. وصفه ليس معياراً رسمياً. "
            "استعراض هذا النموذج لا يستبدل مراجعة الطالب في الجلسة.",
        ))
        try:
            with st.spinner(text("Loading developer fixture…", "جارٍ تحميل نموذج المطور…")):
                results = json.loads((DATA_DIR / "mock_results.json").read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            st.error(text(
                "The developer fixture could not be loaded. Switch to Current session, or ask the developer "
                "to restore valid UTF-8 JSON in data/mock_results.json, then retry.",
                "تعذر تحميل نموذج المطور. اختر الجلسة الحالية، أو اطلب من المطور "
                "استعادة JSON صالح بترميز UTF-8 في data/mock_results.json ثم أعد المحاولة.",
            ), icon=":material/error:")
            st.button(text("Retry fixture", "إعادة محاولة النموذج"), key="retry_fixture")
            return
    render_results(results, "teacher_download",
                   st.session_state.get("review_guidance_language") if source == "session" else None)
