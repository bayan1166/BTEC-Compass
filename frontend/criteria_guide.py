"""Protected, static command-word guide. Learning support only: no grading, no
assignment answers, no network calls, no persistence. Checklist ticks live in
this browser session only and are never sent, saved or tied to evidence."""
import streamlit as st

from backend import identity
from backend.command_words import load_guide
from frontend.account import protected
from frontend.components import empty_state, literal, page_header, text
from frontend.navigation import navigate

SELECT_KEY = "guide_word"


def _lang() -> str:
    return "ar" if st.session_state.get("language") == "العربية" else "en"


def _check_key(word_id: str, index: int) -> str:
    return f"guide_check_{word_id}_{index}"


def _retain_ticks(guide: list[dict]) -> None:
    """Keep ticks of words not currently rendered alive across reruns."""
    for entry in guide:
        for index in range(max(len(entry["checklist"]["en"]), len(entry["checklist"]["ar"]))):
            key = _check_key(entry["id"], index)
            if key in st.session_state:
                st.session_state[key] = st.session_state[key]


def _clear_ticks(word_id: str, count: int) -> None:
    """Callback: runs before checkboxes render; touches only this word's ticks."""
    for index in range(count):
        st.session_state[_check_key(word_id, index)] = False


def _disclaimers() -> None:
    st.warning(text(
        "General learning guidance only — not official Pearson definitions, criteria or assessment rules. "
        "Your teacher's brief, context and academic judgment are authoritative. Nothing here is a grade, "
        "a prediction or proof that work is complete, and it never provides assignment answers.",
        "إرشادات تعليمية عامة فقط — ليست تعريفات أو معايير أو قواعد تقييم رسمية من Pearson. "
        "موجز معلمك وسياقه وحكمه الأكاديمي هي المرجع. لا شيء هنا درجة أو توقع أو دليل على اكتمال العمل، "
        "ولا يقدّم إجابات للواجب.",
    ), icon=":material/school:")


@protected("student")
def render():
    identity.current_access("student")
    page_header(text("PRIVATE / LEARNING GUIDE", "خاص / دليل تعليمي"),
                text("Understand Your Criteria", "افهم معاييرك"),
                text("Learn what common command words ask for, then review your own evidence independently.",
                     "تعرّف على ما تطلبه كلمات الأوامر الشائعة، ثم راجع أدلتك بنفسك باستقلالية."), "school")
    back, new = st.columns(2)
    with back:
        st.button(text("Back to Student Dashboard", "العودة إلى لوحة الطالب"), key="guide_nav_dashboard",
                  icon=":material/dashboard:", use_container_width=True,
                  on_click=navigate, args=("student_dashboard",))
    with new:
        st.button(text("New Review", "مراجعة جديدة"), key="guide_nav_review",
                  icon=":material/add:", use_container_width=True, on_click=navigate, args=("student",))
    _disclaimers()

    try:
        guide = load_guide()
    except (OSError, ValueError, KeyError, TypeError):
        guide = []
    if not guide:
        empty_state(text("Guide unavailable", "الدليل غير متاح"),
                    text("The command-word guide could not be loaded. Refresh the page or ask the operator.",
                         "تعذّر تحميل دليل كلمات الأوامر. حدّث الصفحة أو تواصل مع المشغّل."))
        return
    _retain_ticks(guide)
    lang = _lang()
    by_id = {entry["id"]: entry for entry in guide}
    ids = list(by_id)
    if st.session_state.get(SELECT_KEY) not in by_id:
        st.session_state[SELECT_KEY] = ids[0]

    word_id = st.selectbox(
        text("Choose a command word", "اختر كلمة أمر"), ids, key=SELECT_KEY,
        format_func=lambda i: f"{by_id[i]['name']['en']} / {by_id[i]['name']['ar']}",
        help=text("Pick the verb used in your teacher's criterion. Switching keeps your ticks for this session.",
                  "اختر الفعل المستخدم في معيار معلمك. التبديل يحتفظ بعلاماتك لهذه الجلسة."),
    )
    entry = by_id[word_id]

    with st.container(border=True, key="compass-card-guide-meaning"):
        st.subheader(entry["name"][lang], icon=":material/menu_book:")
        st.markdown("##### " + text("What it usually asks for", "ما تطلبه عادةً"))
        literal(entry["definition"][lang])
        st.markdown("##### " + text("Reasoning and evidence to show", "الاستدلال والأدلة المطلوب إظهارها"))
        literal(entry["evidence"][lang])

    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True, key="compass-card-guide-example"):
            st.markdown("##### " + text("Fictional example", "مثال خيالي"))
            st.caption(text(
                "Invented for illustration. Unrelated to your assignment or work — do not copy it.",
                "مُختلق للتوضيح فقط. لا علاقة له بواجبك أو عملك — لا تنسخه.",
            ))
            literal(entry["example"][lang])
    with right:
        with st.container(border=True, key="compass-card-guide-contrast"):
            st.markdown("##### " + text("Not to be confused with", "لا تخلط بينها وبين"))
            literal(entry["contrast"][lang])

    with st.container(border=True, key="compass-card-guide-checklist"):
        st.markdown("##### " + text("Self-review checklist", "قائمة المراجعة الذاتية"))
        st.caption(text(
            "Private reflection for this session only. Ticks are not sent, saved, graded or linked to any "
            "evidence status.",
            "تأمل خاص لهذه الجلسة فقط. لا تُرسل العلامات ولا تُحفظ ولا تُقيَّم ولا ترتبط بأي حالة أدلة.",
        ))
        items = entry["checklist"][lang]
        for index, item in enumerate(items):
            st.checkbox(item, key=_check_key(word_id, index))
        st.button(text("Clear ticks for this word", "مسح علامات هذه الكلمة"),
                  key=f"guide_clear_{word_id}", icon=":material/backspace:",
                  on_click=_clear_ticks,
                  args=(word_id, max(len(entry["checklist"]["en"]), len(entry["checklist"]["ar"]))))

    with st.container(border=True, key="compass-card-guide-questions"):
        st.markdown("##### " + text("Questions to ask yourself", "أسئلة تطرحها على نفسك"))
        st.caption(text("Think about these privately; there is nothing to type or submit.",
                        "فكّر فيها بنفسك؛ لا يوجد ما تكتبه أو ترسله."))
        for question in entry["questions"][lang]:
            literal(question)

    st.caption(text(
        "If the brief or your teacher explains a command word differently, follow your teacher.",
        "إذا شرح الموجز أو معلمك كلمة الأمر بشكل مختلف، فاتبع معلمك.",
    ))
