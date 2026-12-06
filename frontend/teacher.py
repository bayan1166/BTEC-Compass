"""Protected teacher inbox; AI snapshots and written feedback stay separate."""
from uuid import uuid4

import streamlit as st

from backend import feedback, identity
from backend.workflow_db import WorkflowError
from frontend.account import error_message, protected
from frontend.components import literal, page_header, render_results, text
from frontend.history import pagination


@protected("teacher")
def render():
    access, _ = identity.current_access("teacher")
    if st.session_state.pop("_feedback_success", False):
        st.success(text("Feedback saved. Only explicitly returned feedback is visible to the student.",
                        "حُفظت الملاحظات. لا يرى الطالب إلا الملاحظات المُعادة صراحةً."))
    page_header(text("PROTECTED / TEACHER", "محمي / المعلم"),
                text("Teacher evidence review", "مراجعة الأدلة للمعلم"),
                text("Only explicit shares from currently linked students appear here.",
                     "تظهر هنا فقط المشاركات الصريحة من الطلاب المرتبطين حالياً."), "fact_check")
    rows = feedback.inbox(access, st.session_state.get("inbox_page", 1))
    visible = pagination("inbox", rows)
    if not visible:
        st.info(text("No shared submissions on this page.", "لا توجد تسليمات مشتركة في هذه الصفحة."))
        return
    options = {str(r["id"]): r for r in visible}
    target = st.session_state.pop("dashboard_submission_target", None)
    selected = st.selectbox(text("Shared submission", "التسليم المشترك"), list(options),
                             index=list(options).index(target) if target in options else 0,
                            format_func=lambda value: options[value]["title"])
    row = feedback.read(access, selected)
    literal(row["title"])
    st.caption(text("Student account · ", "حساب الطالب · ") + str(row["student_id"]))
    st.caption(text("Shared · ", "تمت المشاركة · ") + row["shared_at"].isoformat() + " UTC")
    st.write(text("Reviewed", "تمت المراجعة") if row["returned_at"] else text("Pending", "قيد الانتظار"))
    if row["returned_at"]:
        st.caption(text("Returned · ", "أُعيدت · ") + row["returned_at"].isoformat() + " UTC")
    render_results(row["payload"], f"teacher_{selected}", row["guidance_language"],
                   export_data=lambda: feedback.export(access, selected))
    from frontend.pdf_download import render_saved_pdf
    render_saved_pdf(access, selected, role="teacher")
    st.subheader(text("Separate teacher feedback", "ملاحظات مستقلة للمعلم"))
    st.info(text("AI guidance above is immutable and is not a grade. Drafts are private to you. "
                 "Only Return feedback sends the written feedback to this student.",
                 "إرشادات الذكاء الاصطناعي أعلاه ثابتة وليست درجة. المسودات خاصة بك. "
                 "فقط إجراء إعادة الملاحظات يتيحها لهذا الطالب."))
    # Version is captured when editor opens; unrelated reruns never silently
    # refresh the optimistic token underneath an unsaved edit from another tab.
    context = f"feedback_{selected}"
    if context + "_version" not in st.session_state:
        st.session_state[context + "_version"] = row["version"]
        st.session_state[context + "_body"] = row["draft_text"] or ""
        st.session_state[context + "_op"] = str(uuid4())
    if st.button(text("Reload saved feedback", "إعادة تحميل الملاحظات المحفوظة")):
        for suffix in ("_version", "_body", "_op"):
            st.session_state.pop(context + suffix, None)
        st.rerun()
    with st.form(context + "_form"):
        body = st.text_area(text("Feedback text", "نص الملاحظات"), key=context + "_body", max_chars=20000)
        draft = st.form_submit_button(text("Save private draft", "حفظ مسودة خاصة"))
        returned = st.form_submit_button(text("Return feedback to student", "إعادة الملاحظات للطالب"))
    if draft or returned:
        try:
            result = feedback.write(access, selected, body, st.session_state[context + "_version"],
                                    st.session_state[context + "_op"], return_to_student=returned)
            st.session_state[context + "_version"] = result["version"]
            st.session_state[context + "_op"] = str(uuid4())
            st.session_state["_feedback_success"] = True
            st.rerun()
        except WorkflowError as exc:
            st.error(error_message(exc))
    if row["returned_text"]:
        st.caption(text("Last returned feedback", "آخر ملاحظات مُعادة"))
        literal(row["returned_text"])
