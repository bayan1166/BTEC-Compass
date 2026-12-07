"""Read-only dashboard presentation helpers. Untrusted text always goes through literal()."""
from datetime import timezone

import streamlit as st

from frontend.components import text, tonal_summary_card

STATES = ("evidence_found", "partial", "missing", "not_reviewed")
TONES = {"evidence_found": "found", "partial": "partial", "missing": "missing", "not_reviewed": "neutral"}


def state_label(state: str) -> str:
    return {
        "evidence_found": text("Evidence Found", "وُجدت أدلة"),
        "partial": text("Partial Evidence", "أدلة جزئية"),
        "missing": text("Missing Evidence", "أدلة مفقودة"),
        "not_reviewed": text("Unable to Assess", "تعذّر التقييم"),
    }[state]


def utc(value) -> str:
    if value is None:
        return "—"
    if getattr(value, "tzinfo", None) is not None:
        value = value.astimezone(timezone.utc)
    iso = value.isoformat() if hasattr(value, "isoformat") else str(value)
    return iso + " UTC"


def mode_label(mode: str) -> str:
    return (text("Offline mock · not assessed", "تجريبي دون اتصال · لم يُقيَّم") if mode == "mock"
            else text("AI review · guidance, not a grade", "مراجعة بالذكاء الاصطناعي · إرشادات وليست درجة"))


def language_label(code) -> str:
    return {"en": "English", "ar": "العربية"}.get(code, text("Not recorded", "غير مسجّلة"))


def count_cards(summary: dict) -> None:
    """Four evidence-state counts; mock reviews are explicitly unassessed."""
    counts = summary.get("counts", {})
    mock = summary.get("mode") == "mock"
    cols = st.columns(4, gap="small")
    for col, state in zip(cols, STATES):
        with col:
            if mock and state != "not_reviewed":
                tonal_summary_card(state_label(state), "—",
                                   text("Mock · not assessed", "تجريبي · لم يُقيَّم"), TONES[state])
            else:
                detail = (text("Includes mock placeholders · unassessed", "يشمل بيانات تجريبية · لم يُقيَّم")
                          if mock else text("Count reported by saved review", "عدد وفق المراجعة المحفوظة"))
                tonal_summary_card(state_label(state), str(int(counts.get(state, 0))), detail, TONES[state])
    if mock:
        st.caption(text("Mock reviews read no PDF text. Their criteria are unassessed, never findings.",
                        "المراجعات التجريبية لا تقرأ نص PDF. معاييرها غير مُقيَّمة وليست نتائج."))


def count_chart(counts: dict, key: str) -> None:
    """Lightweight zero-baseline integer count bar chart; no percentages, no network."""
    labels = [state_label(s) for s in STATES]
    values = [int(counts.get(s, 0)) for s in STATES]
    if not any(values):
        st.caption(text("No counts to chart.", "لا توجد أعداد للرسم."))
        return
    st.bar_chart({text("Criteria count", "عدد المعايير"): dict(zip(labels, values))},
                 horizontal=True, height=200, color="#0D9488",
                 alt=text("Saved review criterion counts by evidence state.",
                          "أعداد معايير المراجعة المحفوظة حسب حالة الأدلة."))
    st.caption(text("Criterion counts only, starting at zero. Not grades or percentages.",
                    "أعداد المعايير فقط بدءاً من الصفر. ليست درجات أو نسباً."))


def count_line(counts: dict, mock: bool = False) -> str:
    parts = []
    for s in STATES:
        value = "—" if mock and s != "not_reviewed" else str(int(counts.get(s, 0)))
        parts.append(f"{state_label(s)}: {value}")
    return " · ".join(parts)


def load_error(exc) -> None:
    from frontend.account import error_message
    st.error(error_message(exc))
