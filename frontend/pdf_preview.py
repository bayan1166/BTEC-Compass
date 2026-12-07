"""Optional bounded local extraction; never invoke analysis or persist source text."""
import streamlit as st

from backend import identity
from backend.errors import ReviewError
from backend.pdf_parser import parse_pdf
from frontend.components import clear_pdf_preview, literal, text


def render_pdf_preview(pdf_bytes: bytes | None, context: tuple, *, available: bool) -> None:
    """Called inside the protected Student screen, before its consent checkbox.

    Recheck live authorization rather than trusting session state or a selected
    role. A completed parse is checked again before source text enters state.
    """
    identity.current_access("student")
    if st.session_state.get("pdf_text_preview_context") != context or not available:
        clear_pdf_preview()
    st.subheader(text("Optional / Preview extracted text", "اختياري / معاينة النص المستخرج"))
    st.caption(text(
        "Extract locally before deciding whether to consent to AI review. Nothing leaves this session "
        "or saved to disk. All extracted text and original page numbers are shown, including blank "
        "pages. Check for personal information and Arabic/font reading-order errors. "
        "The same PDF size, page and extraction limits apply; unsupported PDFs are not partially previewed.",
        "استخرج النص محلياً قبل اتخاذ قرار الموافقة على مراجعة الذكاء الاصطناعي. لا يغادر شيء هذه الجلسة "
        "ولا يُحفظ على القرص. يُعرض النص المستخرج كاملاً بأرقام الصفحات الأصلية، بما فيها الصفحات الفارغة. "
        "تحقق من المعلومات الشخصية وأخطاء ترتيب قراءة العربية والخطوط. "
        "تنطبق حدود حجم PDF والصفحات والاستخراج نفسها؛ لا تُعرض معاينة جزئية لملف غير مدعوم.",
    ))
    if st.button(
        text("Preview PDF text locally", "معاينة نص PDF محلياً"),
        key="preview_pdf_text", disabled=not available,
    ):
        clear_pdf_preview()
        try:
            pages = parse_pdf(pdf_bytes)
            identity.current_access("student")
            st.session_state["pdf_text_preview"] = pages
            st.session_state["pdf_text_preview_context"] = context
        except ReviewError as exc:
            st.error(text(exc.english, exc.arabic))
    pages = st.session_state.get("pdf_text_preview")
    if pages is not None:
        st.info(text(
            "Local preview — no external request was made. Previewing does not grant consent.",
            "معاينة محلية — لم يُرسل أي طلب خارجي. عرض المعاينة لا يمنح الموافقة.",
        ))
        for page in pages:
            number = page["page_number"]
            with st.expander(text(f"PDF page {number}", f"صفحة PDF {number}"), expanded=True):
                if page["text"]:
                    # Escaped, direction-aware and whitespace-preserving; no truncation or Markdown.
                    literal(page["text"])
                else:
                    st.caption(text("No readable text on this page.", "لا يوجد نص مقروء في هذه الصفحة."))
