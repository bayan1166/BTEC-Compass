"""Student-only persisted history, disclosure, explicit sharing and deletion."""
from uuid import uuid4

import streamlit as st

from backend import identity, reviews
from backend.workflow_db import WorkflowError
from frontend.account import error_message, protected
from frontend.components import literal, page_header, render_results, text

DISCLOSURE_EN = (
    "Saving persists criterion text, evidence quotations, page references, missing requirements, "
    "improvement guidance, assignment title and workflow metadata in your private history until you delete it. "
    "Quotations are document content. Linked teachers see a saved review only after you explicitly share it. "
    "Original PDFs, filenames and full extracted text are never stored. Saving is separate from Gemini or OpenAI analysis consent. "
    "AI guidance is an immutable snapshot, not teacher feedback or a grade."
)
DISCLOSURE_AR = (
    "يحفظ هذا الإجراء نص المعايير واقتباسات الأدلة ومراجع الصفحات والمتطلبات الناقصة وإرشادات التحسين "
    "وعنوان الواجب وبيانات سير العمل في سجلك الخاص حتى تحذفه. الاقتباسات محتوى من المستند. "
    "لا يرى المعلمون المرتبطون المراجعة إلا بعد مشاركتها صراحةً. لا يُخزّن PDF الأصلي أو اسم الملف "
    "أو النص المستخرج كاملاً. الحفظ مستقل عن موافقة Gemini أو OpenAI للتحليل. إرشادات الذكاء الاصطناعي لقطة ثابتة "
    "وليست ملاحظات المعلم أو درجة."
)


def save_current():
    access, _ = identity.current_access("student")
    st.subheader(text("Save privately", "حفظ خاص"))
    st.info(text(DISCLOSURE_EN, DISCLOSURE_AR))
    # Key is generated per analysis, not per click, to survive ambiguous retries.
    if "_save_key" not in st.session_state:
        st.session_state["_save_key"] = str(uuid4())
    with st.form("save_review"):
        title = st.text_input(text("Assignment title", "عنوان الواجب"), max_chars=200)
        disclosed = st.checkbox(text("I understand and choose to save this review.",
                                     "أفهم وأختار حفظ هذه المراجعة."))
        clicked = st.form_submit_button(text("Save review privately", "حفظ المراجعة بشكل خاص"))
    if clicked:
        try:
            row = reviews.save(
                access, title, st.session_state["review_results"],
                st.session_state["review_mode"],
                st.session_state.get("review_guidance_language", "en"),
                st.session_state["_save_key"], disclosed=disclosed)
            st.success(text("Saved privately. Open My history to share or delete it.",
                            "حُفظت بشكل خاص. افتح سجلي للمشاركة أو الحذف."))
            st.caption(str(row["id"]))
        except (ValueError, WorkflowError) as exc:
            st.error(error_message(exc))


def pagination(namespace, rows):
    key = f"{namespace}_page"
    page = st.session_state.get(key, 1)
    a, b = st.columns(2)
    if a.button(text("Previous", "السابق"), key=f"{key}_prev", disabled=page <= 1):
        st.session_state[key] = page - 1
        st.rerun()
    if b.button(text("Next", "التالي"), key=f"{key}_next", disabled=len(rows) <= 20):
        st.session_state[key] = page + 1
        st.rerun()
    st.caption(text(f"Page {page} · UTC timestamps", f"الصفحة {page} · الأوقات بتوقيت UTC"))
    return rows[:20]


@protected("student")
def render():
    access, _ = identity.current_access("student")
    target = st.session_state.pop("dashboard_history_target", None)
    if target:
        from backend.dashboard import review_history_page
        st.session_state["history_page"] = review_history_page(access, target)
    page_header(text("PRIVATE / HISTORY", "خاص / السجل"), text("My history", "سجلي"),
                text("Saved reviews stay unchanged when analysis inputs change.",
                     "لا تتغير المراجعات المحفوظة عند تغيير مدخلات التحليل."), "history")
    rows = reviews.history(access, st.session_state.get("history_page", 1))
    visible = pagination("history", rows)
    if not visible:
        st.info(text("No saved reviews on this page. Prepare and explicitly save a review in Student.",
                     "لا توجد مراجعات محفوظة في هذه الصفحة. جهّز مراجعة واحفظها صراحةً في مساحة الطالب."))
        return
    options = {str(r["id"]): r for r in visible}
    selected = st.selectbox(text("Saved review", "المراجعة المحفوظة"), list(options),
                            index=list(options).index(target) if target in options else 0,
                            format_func=lambda value: f'{options[value]["title"]} · {options[value]["created_at"].isoformat()}')
    row = reviews.read(access, selected)
    literal(row["title"])
    st.caption(text("Saved · ", "حُفظت · ") + row["created_at"].isoformat() + " UTC")
    st.caption(text("Mode: ", "الوضع: ") + (
        text("Offline mock · not assessed", "تجريبي دون اتصال · لم يُقيَّم")
        if row["mode"] == "mock" else text("AI review · guidance, not a grade", "مراجعة بالذكاء الاصطناعي · إرشادات وليست درجة")))
    render_results(row["payload"], f"history_{selected}", row["guidance_language"],
                   export_data=lambda: reviews.export(access, selected))
    from frontend.pdf_download import render_saved_pdf
    render_saved_pdf(access, selected, role="student")
    st.subheader(text("Share with linked teachers", "مشاركة مع المعلمين المرتبطين"))
    linked = [str(t["id"]) for t in reviews.teachers(access)]
    st.caption(text("Teacher account IDs are provided by your operator. No public account directory is available.",
                    "يزودك المشغّل بمعرفات حسابات المعلمين. لا يوجد دليل حسابات عام."))
    chosen = st.multiselect(text("Authorized teachers", "المعلمون المصرح لهم"), linked,
                            key=f"share_teachers_{selected}")
    st.warning(text("Sharing reveals this saved review, including quotations from your document, to each selected teacher.",
                    "تكشف المشاركة هذه المراجعة المحفوظة، بما فيها اقتباسات المستند، لكل معلم تختاره."))
    if st.button(text("Share chosen review", "مشاركة المراجعة المختارة"), disabled=not chosen):
        reviews.share(access, selected, chosen)
        st.success(text("Shared. Repeating this action does not duplicate submissions.",
                        "تمت المشاركة. تكرار الإجراء لا يكرر التسليمات."))
    st.subheader(text("Teacher feedback", "ملاحظات المعلم"))
    feedback = reviews.returned_feedback(access, selected)
    if not feedback:
        st.caption(text("Not shared with any currently linked teacher.", "لم تُشارك مع أي معلم مرتبط حالياً."))
    for item in feedback:
        st.caption(text("Teacher account · ", "حساب المعلم · ") + str(item["teacher_id"]))
        st.caption(text("Shared · ", "تمت المشاركة · ") + item["shared_at"].isoformat() + " UTC")
        if item["returned_at"]:
            st.write(text("Reviewed · returned feedback", "تمت المراجعة · ملاحظات مُعادة"))
            st.caption(item["returned_at"].isoformat() + " UTC")
            literal(item["returned_text"])
        else:
            st.write(text("Pending · no returned feedback yet", "قيد الانتظار · لم تُعَد ملاحظات بعد"))
    st.divider()
    st.warning(text(
        "Delete this saved review permanently? Related submissions and all teacher feedback are removed together "
        "and teacher access ends. Downloaded copies and provider-managed backup history are outside application deletion. "
        "No institutional or legal retention guarantee is made. Reset session does not delete saved history.",
        "هل تريد حذف المراجعة المحفوظة نهائياً؟ تُحذف التسليمات وملاحظات المعلمين المرتبطة معاً وينتهي وصول المعلم. "
        "النسخ المُنزَّلة وسجل النسخ الاحتياطية لدى المزوّد خارج نطاق حذف التطبيق. "
        "لا نقدم ضمان احتفاظ مؤسسي أو قانوني. إعادة ضبط الجلسة لا تحذف السجل المحفوظ.",
    ))
    confirmed = st.checkbox(text("I confirm permanent deletion.", "أؤكد الحذف النهائي."), key=f"delete_{selected}")
    if st.button(text("Delete saved review", "حذف المراجعة المحفوظة"), disabled=not confirmed):
        reviews.delete(access, selected, confirmed=confirmed)
        # Remove selected content and download closures on the next render.
        st.session_state["history_page"] = 1
        st.rerun()
