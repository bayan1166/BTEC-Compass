"""Protected read-only progress tracking with conservative, confirmed comparisons."""
import streamlit as st

from backend import dashboard, identity
from frontend.account import protected
from frontend.components import empty_state, literal, page_header, text
from frontend.dashboard_components import (STATES, count_cards, count_line, language_label, mode_label,
                                           state_label, utc)
from frontend.navigation import navigate


def _reason(reason: str) -> str:
    return {
        "same_review": text("Choose two different reviews.", "اختر مراجعتين مختلفتين."),
        "different_assignment": text("The titles differ, so these are not treated as the same assignment.",
                                     "العنوانان مختلفان، لذا لا تُعاملان كالواجب نفسه."),
        "different_criteria": text("The criteria differ (IDs or descriptions), so counts are not comparable.",
                                   "المعايير مختلفة (المعرفات أو الأوصاف)، لذا الأعداد غير قابلة للمقارنة."),
        "mock_review": text("A mock review is unassessed and cannot be compared.",
                            "المراجعة التجريبية غير مُقيَّمة ولا يمكن مقارنتها."),
        "different_guidance_language": text("The AI guidance languages differ.", "لغتا إرشادات الذكاء الاصطناعي مختلفتان."),
        "confirmation_required": text("Confirm these are revisions of the same assignment to compare.",
                                      "أكّد أنهما نسختان من الواجب نفسه للمقارنة."),
        "comparable": text("Comparable.", "قابلتان للمقارنة."),
    }.get(reason, text("Not comparable.", "غير قابلتين للمقارنة."))


def _side(label: str, s: dict) -> None:
    st.markdown("##### " + label)
    literal(s["title"])
    st.caption(utc(s["created_at"]) + " · " + mode_label(s["mode"]) + " · "
               + text("Guidance: ", "الإرشادات: ") + language_label(s.get("guidance_language")))
    st.caption(text("Criteria key · ", "مفتاح المعايير · ") + str(s.get("criteria_key", "")))


@protected("student")
def render():
    access, _ = identity.current_access("student")
    page_header(text("PRIVATE / PROGRESS", "خاص / التقدم"), text("Progress tracking", "تتبع التقدم"),
                text("Evidence-state counts over time. Not grades, scores or predictions.",
                     "أعداد حالات الأدلة عبر الزمن. ليست درجات أو نقاطاً أو توقعات."), "timeline")
    page = st.session_state.get("progress_page", 1)
    data = dashboard.student_progress(access, page)
    total = data["total"]
    if total == 0:
        st.session_state["progress_page"] = 1
        empty_state(text("No saved reviews yet", "لا توجد مراجعات محفوظة بعد"),
                    text("Save a review first. Progress only lists reviews you explicitly saved.",
                         "احفظ مراجعة أولاً. يعرض التقدم فقط المراجعات المحفوظة صراحةً."))
        st.button(text("New Review", "مراجعة جديدة"), key="prog_new", on_click=navigate, args=("student",))
        return
    pages = max(1, (total + 19) // 20)
    if page > pages:
        st.session_state["progress_page"] = pages
        st.rerun()
    a, b = st.columns(2)
    if a.button(text("Previous", "السابق"), key="prog_prev", disabled=page <= 1):
        st.session_state["progress_page"] = page - 1
        st.rerun()
    if b.button(text("Next", "التالي"), key="prog_next", disabled=page >= pages):
        st.session_state["progress_page"] = page + 1
        st.rerun()
    st.caption(text(f"Page {page} of {pages} · {total} saved · oldest first · UTC timestamps",
                    f"الصفحة {page} من {pages} · {total} محفوظة · الأقدم أولاً · الأوقات بتوقيت UTC"))
    st.subheader(text("Chronological reviews", "المراجعات بالترتيب الزمني"))
    st.caption(text("Each row stands alone. Different assignments are never linked into a trend.",
                    "كل صف مستقل. لا تُربط الواجبات المختلفة في اتجاه عام."))
    for row in data["reviews"]:
        with st.container(border=True):
            literal(row["title"])
            st.caption(utc(row["created_at"]) + " · " + mode_label(row["mode"]) + " · "
                       + text("Guidance: ", "الإرشادات: ") + language_label(row.get("guidance_language")))
            st.caption(count_line(row["counts"], row["mode"] == "mock"))
            st.caption(text("Criteria set · ", "مجموعة المعايير · ") + row["criteria_key"][:12])
            st.button(text("Open in history", "فتح في السجل"), key=f"prog_open_{row['id']}",
                      on_click=navigate, args=("history",), kwargs={"review_id": row["id"]})

    st.divider()
    st.subheader(text("Compare two reviews", "قارن بين مراجعتين"))
    options = {str(o["id"]): o for o in data["options"]}
    if len(options) < 2:
        st.info(text("At least two saved reviews are needed to compare.", "تحتاج إلى مراجعتين محفوظتين على الأقل للمقارنة."))
        return
    st.caption(text("A matching title alone does not prove the same assignment. Comparison also needs identical "
                    "criteria, real (non-mock) reviews, the same guidance language and your confirmation.",
                    "تطابق العنوان وحده لا يثبت أنه الواجب نفسه. تتطلب المقارنة أيضاً معايير متطابقة ومراجعات حقيقية "
                    "(غير تجريبية) ولغة إرشادات واحدة وتأكيدك."))
    ids = list(options)

    # Distinguish separate snapshots even when titles AND timestamps coincide.
    labels = {
        value: f'{index} · {o["title"]} · {utc(o["created_at"])} · '
        + (text("mock", "تجريبي") if o["mode"] == "mock" else text("AI review", "مراجعة بالذكاء الاصطناعي"))
        for index, (value, o) in enumerate(options.items(), 1)
    }
    left, right = st.columns(2)
    first = left.selectbox(text("Earlier review", "المراجعة الأقدم"), ids, index=0,
                           format_func=labels.__getitem__, key="prog_a")
    second = right.selectbox(text("Later review", "المراجعة الأحدث"), ids, index=len(ids) - 1,
                             format_func=labels.__getitem__, key="prog_b")
    pair = (first, second)
    if st.session_state.get("progress_comparison_pair") != pair:
        st.session_state.pop("prog_same", None)
        st.session_state["progress_comparison_pair"] = pair
    same = st.checkbox(text("I confirm these are revisions of the same assignment.",
                            "أؤكد أن هاتين نسختان من الواجب نفسه."), key="prog_same")
    result = dashboard.compare_reviews(access, first, second, same_assignment=same)
    before, after = result["before"], result["after"]
    l, r = st.columns(2)
    with l:
        _side(text("Before", "قبل"), before)
    with r:
        _side(text("After", "بعد"), after)
    if not result["comparable"]:
        st.warning(_reason(result["reason"]))
        st.caption(text("No change is shown for incomparable reviews.", "لا يُعرض أي تغيير للمراجعات غير القابلة للمقارنة."))
        return
    st.success(text("Comparable revisions of the same confirmed assignment.",
                    "نسختان قابلتان للمقارنة من الواجب نفسه المؤكَّد."))
    count_cards(after)
    rows = []
    for s in STATES:
        b_, a_ = int(before["counts"].get(s, 0)), int(after["counts"].get(s, 0))
        delta = int(result["changes"].get(s, a_ - b_))
        rows.append({text("Evidence state", "حالة الأدلة"): state_label(s), text("Before", "قبل"): b_,
                     text("After", "بعد"): a_, text("Change", "التغيير"): f"{delta:+d}"})
    st.dataframe(rows, hide_index=True, use_container_width=True)
    st.bar_chart({text("Before", "قبل"): {state_label(s): int(before["counts"].get(s, 0)) for s in STATES},
                  text("After", "بعد"): {state_label(s): int(after["counts"].get(s, 0)) for s in STATES}},
                 stack=False, horizontal=True, height=240, color=["#64748B", "#0D9488"])
    st.caption(text("Counts of criteria per state, zero baseline. AI guidance may be wrong; a teacher must verify. "
                    "Changes are not grades or predictions.",
                    "أعداد المعايير لكل حالة بدءاً من الصفر. قد تخطئ إرشادات الذكاء الاصطناعي؛ يجب أن يتحقق المعلم. "
                    "التغييرات ليست درجات أو توقعات."))
