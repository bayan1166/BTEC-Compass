"""Protected read-only overview dashboards for students and teachers."""
import streamlit as st

from backend import dashboard, identity
from frontend.account import protected
from frontend.components import empty_state, literal, page_header, summary_card, text
from frontend.dashboard_components import count_cards, count_chart, count_line, mode_label, utc
from frontend.navigation import navigate


def _quick_nav(items, prefix):
    cols = st.columns(len(items))
    for col, (label, page, icon) in zip(cols, items):
        with col:
            st.button(label, key=f"{prefix}_{page}", icon=icon, use_container_width=True,
                      on_click=navigate, args=(page,))


@protected("student")
def render_student():
    access, _ = identity.current_access("student")
    page_header(text("PRIVATE / OVERVIEW", "خاص / نظرة عامة"),
                text("My evidence overview", "نظرة عامة على أدلتي"),
                text("Understand your saved evidence reviews before submission. Guidance only, not grades.",
                     "افهم مراجعات الأدلة المحفوظة قبل التسليم. إرشادات فقط وليست درجات."), "dashboard")
    data = dashboard.student_overview(access)
    _quick_nav([(text("New Review", "مراجعة جديدة"), "student", ":material/add:"),
                (text("Review History", "سجل المراجعات"), "history", ":material/history:"),
                (text("Progress Tracking", "تتبع التقدم"), "progress", ":material/timeline:")], "sdash")
    st.button(text("Understand Your Criteria", "افهم معاييرك"), key="sdash_criteria_guide",
              icon=":material/school:", type="primary", use_container_width=True,
              on_click=navigate, args=("criteria_guide",))
    a, b, c = st.columns(3, gap="small")
    with a:
        summary_card(text("Saved reviews", "المراجعات المحفوظة"), str(data["total_saved"]),
                     text("Private until you share", "خاصة حتى تشاركها"))
    with b:
        summary_card(text("Shared reviews", "المراجعات المشتركة"), str(data["shared_reviews"]),
                     text("With currently linked teachers", "مع معلمين مرتبطين حالياً"))
    with c:
        summary_card(text("Returned feedback", "الملاحظات المُعادة"), str(data["received_feedback"]),
                     text("Written by teachers, separate from AI", "يكتبها المعلمون، منفصلة عن الذكاء الاصطناعي"))
    recent = data["recent_reviews"]
    if not recent:
        empty_state(text("No saved reviews yet", "لا توجد مراجعات محفوظة بعد"),
                    text("Prepare a review in New Review and explicitly save it to see it here.",
                         "جهّز مراجعة في مراجعة جديدة واحفظها صراحةً لتظهر هنا."))
        return
    latest = recent[0]
    st.subheader(text("Latest evidence summary", "ملخص أحدث الأدلة"))
    literal(latest["title"])
    st.caption(text("Saved · ", "حُفظت · ") + utc(latest["created_at"]) + " · " + mode_label(latest["mode"]))
    count_cards(latest)
    count_chart(latest["counts"], "sdash_latest_chart")
    st.subheader(text("Recent reviews", "أحدث المراجعات"))
    for row in recent:
        with st.container(border=True):
            literal(row["title"])
            st.caption(utc(row["created_at"]) + " · " + mode_label(row["mode"]))
            st.caption(count_line(row["counts"], row["mode"] == "mock"))
            st.button(text("Open in history", "فتح في السجل"), key=f"sdash_open_{row['id']}",
                      on_click=navigate, args=("history",), kwargs={"review_id": row["id"]})
    st.subheader(text("Recent teacher feedback", "أحدث ملاحظات المعلمين"))
    if not data["recent_feedback"]:
        st.caption(text("No returned feedback yet. Sharing is always your explicit choice.",
                        "لا توجد ملاحظات مُعادة بعد. المشاركة دائماً اختيارك الصريح."))
    for item in data["recent_feedback"]:
        with st.container(border=True):
            literal(item["title"])
            st.caption(text("Teacher account · ", "حساب المعلم · ") + str(item["teacher_id"])
                       + " · " + text("Returned · ", "أُعيدت · ") + utc(item["returned_at"]))
            literal(item["returned_text"])
            st.button(text("Open review", "فتح المراجعة"), key=f"sdash_fb_{item['review_id']}_{item['teacher_id']}",
                      on_click=navigate, args=("history",), kwargs={"review_id": item["review_id"]})


@protected("teacher")
def render_teacher():
    access, _ = identity.current_access("teacher")
    page_header(text("PROTECTED / OVERVIEW", "محمي / نظرة عامة"),
                text("Teacher overview", "نظرة عامة للمعلم"),
                text("Counts cover only explicit shares from currently linked students.",
                     "تشمل الأعداد فقط المشاركات الصريحة من الطلاب المرتبطين حالياً."), "dashboard")
    data = dashboard.teacher_overview(access)
    st.button(text("Open Teacher Inbox", "فتح صندوق المعلم"), key="tdash_inbox", type="primary",
              icon=":material/inbox:", on_click=navigate, args=("teacher",))
    a, b, c = st.columns(3, gap="small")
    with a:
        summary_card(text("Authorized submissions", "التسليمات المصرح بها"), str(data["authorized_submissions"]),
                     text("Currently shared with you", "مشتركة معك حالياً"))
    with b:
        summary_card(text("Pending feedback", "ملاحظات قيد الانتظار"), str(data["pending_feedback"]),
                     text("Not yet returned", "لم تُعَد بعد"))
    with c:
        summary_card(text("Returned feedback", "ملاحظات مُعادة"), str(data["returned_feedback"]),
                     text("Visible to the student", "مرئية للطالب"))
    st.subheader(text("Recent submissions", "أحدث التسليمات"))
    if not data["recent_submissions"]:
        empty_state(text("No shared submissions", "لا توجد تسليمات مشتركة"),
                    text("Students must explicitly share a saved review with you.",
                         "يجب أن يشارك الطلاب مراجعة محفوظة معك صراحةً."))
        return
    for row in data["recent_submissions"]:
        with st.container(border=True):
            literal(row["title"])
            status = (text("Returned · ", "أُعيدت · ") + utc(row["returned_at"]) if row["returned_at"]
                      else text("Pending", "قيد الانتظار"))
            st.caption(text("Student account · ", "حساب الطالب · ") + str(row["student_id"]) + " · "
                       + text("Shared · ", "تمت المشاركة · ") + utc(row["shared_at"]))
            st.caption(status + " · " + mode_label(row["mode"]))
            st.button(text("Open feedback editor", "فتح محرر الملاحظات"), key=f"tdash_open_{row['id']}",
                      on_click=navigate, args=("teacher",), kwargs={"submission_id": row["id"]})
