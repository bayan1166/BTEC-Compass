"""Optional local learning context beside unchanged teacher-supplied criteria."""
import streamlit as st

from backend.command_words import detect_command_words, load_guide
from frontend.components import literal, text


def _body(description):
    st.caption(text(
        "Local word matching only. General learning guidance, not official Pearson rules. "
        "Your teacher's brief and academic judgment are authoritative; no grade or answer is generated.",
        "مطابقة كلمات محلية فقط. إرشادات تعلم عامة وليست قواعد Pearson الرسمية. "
        "موجز معلمك وحكمه الأكاديمي هما المرجع؛ لا تُولّد درجات أو إجابات.",
    ))
    try:
        detection = detect_command_words(description)
        catalog = {word["id"]: word for word in load_guide()}
    except (OSError, ValueError, KeyError, TypeError):
        st.warning(text("Learning guidance is unavailable. Continue using your teacher's brief.",
                        "إرشادات التعلم غير متاحة. واصل بالاستناد إلى موجز معلمك."))
        return
    if detection["status"] == "unknown":
        st.info(text(
            "No supported command word was identified safely. Do not guess the requirement; "
            "read the full criterion and ask your teacher.",
            "لم تُحدّد كلمة توجيه مدعومة بأمان. لا تخمّن المطلوب؛ اقرأ المعيار كاملاً واسأل معلمك.",
        ))
        return
    if detection["status"] in ("multiple", "ambiguous"):
        st.warning(text(
            "Several meanings or command words may apply, or the context may change the instruction. "
            "These are possible matches, not a decision. Confirm the intended meaning with your teacher.",
            "قد تنطبق معانٍ أو كلمات توجيه متعددة، أو قد يغيّر السياق التعليمات. "
            "هذه مطابقات محتملة وليست قراراً. أكّد المعنى المقصود مع معلمك.",
        ))
    st.caption(text("Possible command-word matches", "مطابقات محتملة لكلمات التوجيه"))
    language = "ar" if st.session_state.get("language") == "العربية" else "en"
    for identifier in detection["matches"]:
        word = catalog[identifier]
        st.markdown("##### " + word["name"]["en"] + " / " + word["name"]["ar"])
        literal(word["definition"][language])
        st.caption(text("Reasoning or evidence to consider", "تفكير أو أدلة للنظر فيها"))
        literal(word["evidence"][language])
        st.caption(text("Ask yourself", "اسأل نفسك"))
        for question in word["questions"][language]:
            literal(question)
        st.caption(text("Distinguish similar words", "ميّز الكلمات المتشابهة"))
        literal(word["contrast"][language])


def render_criterion_help(description):
    """No widgets, payload edits, calls to an analyzer, or teacher-text caching."""
    with st.popover(text("Command-word learning help", "مساعدة لفهم كلمات التوجيه"),
                    icon=":material/school:"):
        _body(description)


def render_input_help(descriptions):
    if not descriptions:
        return
    with st.popover(text("Explore command words in your criteria", "افهم كلمات التوجيه في معاييرك"),
                    icon=":material/school:"):
        options = list(range(len(descriptions)))
        key = "criteria_learning_selection"
        if st.session_state.get(key, 0) not in options:
            st.session_state.pop(key, None)
        labels = {index: text(f"Criterion {index+1}", f"المعيار {index+1}") for index in options}
        selected = st.selectbox(text("Criterion to explore", "المعيار الذي تريد فهمه"), options,
                                format_func=labels.__getitem__, key=key)
        st.caption(text("Original teacher-supplied text (unchanged)", "نص المعلم الأصلي (دون تغيير)"))
        literal(descriptions[selected])
        _body(descriptions[selected])
