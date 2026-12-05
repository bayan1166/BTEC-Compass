"""Student input flow: call the shared analyzer rather than inventing results."""
import streamlit as st

from backend.ai_analyzer import analyze_assignment
from frontend.components import render_results, text


def render() -> None:
    st.title(text("Student workspace", "مساحة الطالب"))
    st.write(text(
        "Prepare your review using criteria from your assignment brief.",
        "جهّز مراجعتك باستخدام المعايير الموجودة في موجز واجبك.",
    ))
    st.info(text(
        "PDF upload is a placeholder: the file stays in memory and its contents are not analyzed.",
        "رفع PDF تجريبي: يبقى الملف في الذاكرة ولا يُحلَّل محتواه.",
    ))
    uploaded = st.file_uploader(
        text("Assignment PDF", "ملف الواجب PDF"), type=["pdf"], key="assignment_pdf"
    )
    raw_criteria = st.text_area(
        text("Assessment criteria — one description per line", "معايير التقييم — وصف واحد في كل سطر"),
        key="criteria_input",
        placeholder=text(
            "Paste criteria supplied by your teacher. No official criteria are preloaded.",
            "ألصق المعايير التي زودك بها المعلم. لا توجد معايير رسمية محمّلة مسبقاً.",
        ),
        height=180,
        max_chars=20000,
    )
    descriptions = [line.strip() for line in raw_criteria.splitlines() if line.strip()]
    # Discard the previous review immediately if its inputs have changed.
    current_input = (uploaded.file_id if uploaded is not None else None, raw_criteria)
    if st.session_state.get("review_input") != current_input:
        st.session_state.pop("review_results", None)
        st.session_state.pop("review_input", None)
    st.caption(text(
        "Local IDs USER-001, USER-002… are interface identifiers, not official BTEC codes.",
        "المعرفات USER-001 وUSER-002… محلية للواجهة وليست رموز BTEC رسمية.",
    ))
    if st.button(text("Generate mock review", "إنشاء مراجعة تجريبية"), type="primary"):
        if uploaded is None:
            st.error(text("Select a PDF first.", "اختر ملف PDF أولاً."))
        elif not descriptions:
            st.error(text("Enter at least one criterion.", "أدخل معياراً واحداً على الأقل."))
        else:
            criteria = [
                {"criterion_id": f"USER-{index:03d}", "criterion_description": description}
                for index, description in enumerate(descriptions, start=1)
            ]
            try:
                st.session_state["review_results"] = analyze_assignment(uploaded.getvalue(), criteria)
                st.session_state["review_input"] = current_input
            except ValueError as error:
                st.error(text("Unable to prepare mock review: ", "تعذر إعداد المراجعة التجريبية: ") + str(error))
    if st.session_state.get("review_results"):
        render_results(st.session_state["review_results"], "student_download")
