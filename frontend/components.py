"""Shared bilingual components. No backend logic belongs here."""
import json

import streamlit as st

from shared.schemas import validate_results


def text(english: str, arabic: str) -> str:
    return arabic if st.session_state.get("language") == "العربية" else english


def mock_notice() -> None:
    st.warning(text(
        "MOCK RESULTS — No PDF text has been read or assessed. These placeholders "
        "demonstrate the interface only. They are not evidence findings or grades.",
        "نتائج تجريبية — لم يُقرأ نص ملف PDF ولم يُقيَّم. هذه بيانات توضيحية "
        "للواجهة فقط، وليست نتائج فحص للأدلة أو درجات.",
    ))


def render_results(results: list[dict], download_key: str) -> None:
    validate_results(results)
    mock_notice()
    for result in results:
        with st.expander(
            f"{result['criterion_id']} · {result['criterion_description']}",
            expanded=True,
        ):
            st.caption(text("Evidence status: Mock only", "حالة الأدلة: تجريبية فقط"))
            st.markdown(f"**{text('Evidence excerpts', 'مقتطفات الأدلة')}**")
            st.write(text("None — PDF not analyzed.", "لا توجد — لم يُحلَّل الملف."))
            st.markdown(f"**{text('Page references', 'مراجع الصفحات')}**")
            st.write(text("None — no pages reviewed.", "لا توجد — لم تُراجع الصفحات."))
            st.markdown(f"**{text('Missing requirements', 'المتطلبات الناقصة')}**")
            st.write(text(result["missing_requirements"][0],
                          "لم تُحدَّد المتطلبات الناقصة؛ لم يُراجع الواجب."))
            st.markdown(f"**{text('Improvement suggestions', 'اقتراحات التحسين')}**")
            st.write(text(result["improvement_suggestions"][0],
                          "راجع المعيار الذي أدخلته يدوياً واربطه بأدلة ذات صلة من عملك."))
    st.download_button(
        text("Download mock JSON", "تنزيل JSON التجريبي"),
        json.dumps(results, ensure_ascii=False, indent=2),
        file_name="btec-compass-mock-results.json",
        mime="application/json",
        key=download_key,
    )
