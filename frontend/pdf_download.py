"""Explicit report options and deferred, authorized in-memory downloads."""
from copy import deepcopy

import streamlit as st

from backend.pdf_report import ReportError
from backend.report_exports import current_report, saved_report
from backend.workflow_db import WorkflowError
from frontend.components import text


def _open(key):
    st.session_state[key + "_open"] = True


def _options(key, *, saved):
    # Keep the existing JSON download directly available. PDF layout runs only
    # after an explicit download request, never while rendering results/reruns.
    st.button(text("Download PDF Report", "تنزيل تقرير PDF"), key=key + "_options",
              icon=":material/picture_as_pdf:", on_click=_open, args=(key,))
    if not st.session_state.get(key + "_open"):
        return None
    st.caption(text(
        "Generated locally in memory; no external request. The PDF contains all criteria, regardless of "
        "search/paging. Check quotations and personal information before sharing. "
        "Limits: 250 pages and 3 MB of report text; use JSON for larger reports.",
        "يُولّد محلياً في الذاكرة دون طلب خارجي. يشمل PDF كل المعايير بغض النظر عن البحث أو الصفحة. "
        "تحقق من الاقتباسات والمعلومات الشخصية قبل المشاركة. "
        "الحدود: 250 صفحة و3 ميغابايت لنص التقرير؛ استخدم JSON للتقارير الأكبر.",
    ))
    labels = {"en": "English", "ar": "العربية"}
    language = st.selectbox(text("PDF report language", "لغة تقرير PDF"), ["en", "ar"],
                            index=1 if st.session_state.get("language") == "العربية" else 0,
                            format_func=labels.__getitem__, key=key + "_language")
    include = False
    if saved:
        include = st.checkbox(text(
            "Include authorized returned teacher feedback (never private drafts).",
            "تضمين ملاحظات المعلم المُعادة والمصرّح بها (دون المسودات الخاصة).",
        ), key=key + "_feedback")
    return language, include


def _safe_download(function):
    # Freeze translated errors in the script context, not a later download thread.
    failed = text("PDF could not be generated. Retry or use the JSON export.",
                  "تعذّر إنشاء PDF. أعد المحاولة أو استخدم تنزيل JSON.")
    denied = text("Report access ended or changed. Refresh and sign in again if needed.",
                  "انتهى أو تغير الوصول إلى التقرير. حدّث الصفحة وسجّل الدخول مجدداً عند الحاجة.")
    def download():
        try:
            return function()
        except ReportError:
            raise RuntimeError(failed) from None
        except WorkflowError:
            raise RuntimeError(denied) from None
    return download


def render_current_pdf(access, payload, *, mode, guidance_language, reviewed_at):
    key = "pdf_current"
    options = _options(key, saved=False)
    if options is None:
        return
    language, _ = options
    title = st.text_input(text("Assignment title for this PDF", "عنوان الواجب لهذا التقرير"),
                          max_chars=200, key=key + "_title")
    if not title.strip():
        st.caption(text("Enter an assignment title to enable the PDF download.",
                        "أدخل عنوان الواجب لتفعيل تنزيل PDF."))
    snapshot = deepcopy(payload)
    data = _safe_download(lambda: current_report(
        access, snapshot, title=title, reviewed_at=reviewed_at, mode=mode,
        guidance_language=guidance_language or "en", language=language))
    st.download_button(text("Download PDF Report (.pdf)", "تنزيل تقرير PDF (.pdf)"),
                       data=data if title.strip() else b"", disabled=not title.strip(),
                       file_name="btec-compass-evidence-review.pdf", mime="application/pdf",
                       key=key + "_download", on_click="ignore")


def render_saved_pdf(access, identifier, *, role):
    key = f"pdf_{role}_{identifier}"
    options = _options(key, saved=True)
    if options is None:
        return
    language, include = options
    st.download_button(text("Download PDF Report (.pdf)", "تنزيل تقرير PDF (.pdf)"),
                       data=_safe_download(lambda: saved_report(
                           access, identifier, role=role, language=language, include_feedback=include)),
                       file_name="btec-compass-evidence-review.pdf", mime="application/pdf",
                       key=key + "_download", on_click="ignore")
