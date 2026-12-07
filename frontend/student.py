"""Session-local inputs, explicit offline/real modes, and content-bound consent."""
from hashlib import sha256
from datetime import datetime, timezone
from contextlib import nullcontext
from math import ceil
import os
import streamlit as st

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.errors import ReviewError
from backend import identity
from backend.workflow_db import WorkflowError
from backend.analysis_runtime import AnalysisGate, extraction_scope, observe_analysis
from frontend.analysis_status import check_active, observer
from frontend.account import checked_bytes, protected
from frontend.pdf_preview import render_pdf_preview
from frontend.command_help import render_input_help
from backend.pdf_parser import PdfValidationError, parse_pdf
from frontend.components import (
    assignment_upload_key, clear_review, empty_state, literal, page_header, readiness,
    render_results, session_reset_controls, stepper, text, valid_results,
    invalidate_analysis, refresh_analysis_config,
)

# Streamlit's uploader measures MB as 1024 * 1024 bytes. Keep this small for
# session-local mock reviews; the shared analyzer contract remains unchanged.
PDF_UPLOAD_LIMIT_MB = 10
PDF_UPLOAD_LIMIT_BYTES = PDF_UPLOAD_LIMIT_MB * 1024 * 1024


def pdf_error_message(error: PdfValidationError) -> str:
    """Translate stable parser outcomes; never show raw exceptions or file text."""
    return text(error.english, error.arabic)


@protected("student")
@extraction_scope(enabled=lambda: st.session_state.get("analysis_mode") == "real")
def render() -> None:
    access, _ = identity.current_access("student")
    refresh_analysis_config()
    guidance_language = "ar" if st.session_state.get("language") == "العربية" else "en"
    gate = st.session_state.get("_analysis_gate")
    if gate is None:
        gate = AnalysisGate()
        st.session_state["_analysis_gate"] = gate
    if gate.completed and not gate.locked():
        # A cancelled script can release its mutex before a state write succeeds.
        st.session_state.pop("analysis_pending", None)
    page_header(
        text("PREPARE / STUDENT", "الإعداد / الطالب"),
        text("Student workspace", "مساحة الطالب"),
        text("Your assignment. Your criteria. A clearer review workflow.",
             "واجبك ومعاييرك، ضمن خطوات أوضح للمراجعة."),
        "school",
    )
    session_reset_controls()
    _step_slot = st.empty()
    mode_labels = {
        "mock": text("Offline mock (no network)", "تجريبي دون اتصال"),
        "real": text("AI evidence review", "مراجعة الأدلة بالذكاء الاصطناعي"),
    }
    mode = st.radio(text("Analysis mode", "وضع التحليل"), ["mock", "real"],
                    format_func=mode_labels.__getitem__, key="analysis_mode",
                    on_change=invalidate_analysis, horizontal=True)
    is_real = mode == "real"
    managed = os.environ.get("BTEC_AI_PROVIDER", "gemini").strip().lower() == "openai"
    provider = "OpenAI via Replit AI Integrations" if managed else "Google Gemini"
    provider_ar = "OpenAI عبر تكامل Replit للذكاء الاصطناعي" if managed else "Google Gemini"
    processor = "Replit and OpenAI" if managed else "Google"
    processor_ar = "Replit وOpenAI" if managed else "Google"
    terms = "https://openai.com/policies/business-terms/" if managed else "https://ai.google.dev/gemini-api/terms"
    st.info(text(
        "Real mode sends all extracted assignment text, actual page numbers and your supplied criteria "
        f"(including local IDs) to {provider} only after your consent and a click on Analyze. "
        f"The PDF file, filename and images are not sent. {processor} process this data under their API terms; "
        "check your institution's rules and the processors' data-use/retention terms first. Do not send confidential "
        "student information. Results can be wrong; this is learning guidance, not official grading. "
        "Scans, images and vector graphics are unsupported; export a fully text-based PDF.",
        "يرسل الوضع الحقيقي جميع نصوص الواجب المستخرجة وأرقام الصفحات الفعلية والمعايير المقدمة "
        f"(بما فيها المعرفات المحلية) إلى {provider_ar} بعد موافقتك والضغط على التحليل فقط. "
        f"لا يُرسل ملف PDF أو اسمه أو الصور. تعالج {processor_ar} البيانات وفق شروط API؛ "
        "تحقق أولاً من قواعد مؤسستك وشروط استخدام البيانات والاحتفاظ بها لدى الجهات المعالجة. "
        "لا ترسل معلومات طلاب سرية. قد تخطئ النتائج؛ هذه إرشادات تعلم وليست درجات رسمية. "
        "المسح الضوئي والصور والرسومات المتجهة غير مدعومة؛ صدّر PDF نصياً بالكامل.",
    ) if is_real else text(
        "Mock review mode: PDF structure and extractable text are checked locally. No evidence is assessed, "
        "and nothing is saved to disk or sent to an external service. Files stay in this session's memory.",
        "وضع المراجعة التجريبية: تُفحص بنية PDF وقابلية استخراج النص محلياً. لا تُقيَّم أدلة، "
        "ولا يُحفظ شيء على القرص أو يُرسل لخدمة خارجية. تبقى الملفات في ذاكرة هذه الجلسة.",
    ), icon=":material/privacy_tip:")
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True, key="compass-card-upload"):
            st.subheader(text("01 / Select your PDF", "01 / اختر ملف PDF"), icon=":material/upload_file:")
            uploaded = st.file_uploader(
                text("Assignment PDF", "ملف الواجب PDF"), type=["pdf"],
                key=assignment_upload_key(), on_change=invalidate_analysis,
                max_upload_size=PDF_UPLOAD_LIMIT_MB,
            )
            st.caption(text(
                f"PDF limit: {PDF_UPLOAD_LIMIT_MB} MB per file (10,485,760 bytes), including the limit. "
                "If a file is too large, remove it if shown, compress it or re-export a smaller PDF, "
                "then select it again. Your entered criteria stay here. Encrypted, damaged and textless PDFs are rejected.",
                f"الحد الأقصى لملف PDF: ‏{PDF_UPLOAD_LIMIT_MB} ميغابايت (10,485,760 بايت)، ويُقبل الحجم المساوي للحد. "
                "إذا كان الملف كبيراً جداً، فأزله إن ظهر، واضغطه أو أعد تصديره بحجم أصغر، "
                "ثم اختره مجدداً. تبقى معاييرك المُدخلة هنا. تُرفض الملفات المشفّرة والتالفة والخالية من النص.",
            ))
            st.caption(text(
                "Both modes validate the complete PDF locally. This check does not assess evidence or grant consent.",
                "يتحقق الوضعان من ملف PDF الكامل محلياً. لا يقيّم هذا الفحص الأدلة ولا يمنح الموافقة.",
            ))
            pdf_bytes = None
            pdf_error = None
            if uploaded is not None:
                try:
                    # Check metadata before materializing bytes, including for
                    # an oversized upload retained from an older session.
                    if uploaded.size > PDF_UPLOAD_LIMIT_BYTES:
                        pdf_error = text(
                            f"This PDF exceeds the {PDF_UPLOAD_LIMIT_MB} MB limit. Remove it, compress it "
                            "or re-export a smaller PDF, then select it again. Your entered criteria stay here.",
                            f"يتجاوز ملف PDF الحد الأقصى البالغ {PDF_UPLOAD_LIMIT_MB} ميغابايت. أزله واضغطه "
                            "أو أعد تصديره بحجم أصغر، ثم اختره مجدداً. تبقى معاييرك المُدخلة هنا.",
                        )
                    else:
                        pdf_bytes = uploaded.getvalue()
                        parse_pdf(pdf_bytes)
                except PdfValidationError as exc:
                    pdf_error = pdf_error_message(exc)
                except ReviewError as exc:
                    pdf_error = text(exc.english, exc.arabic)
                except Exception:
                    pdf_error = text("The file could not be read. Remove it and select it again.",
                                     "تعذرت قراءة الملف. أزله واختره مجدداً.")
                st.caption(text("Selected file", "الملف المختار"))
                literal(uploaded.name)
                st.caption(text("Size: ", "الحجم: ") + f"{uploaded.size:,} "
                           + text("bytes · local PDF validation", "بايت · تحقق محلي من PDF"))
                if pdf_error:
                    st.error(pdf_error, icon=":material/error:")
                else:
                    st.success(text("Readable PDF accepted · evidence not assessed",
                                    "قُبل ملف PDF قابل للقراءة · لم تُقيَّم الأدلة"), icon=":material/check_circle:")
            else:
                st.caption(text("Choose a PDF from your device to begin.",
                                "اختر ملف PDF من جهازك للبدء."))
    with right:
        with st.container(border=True, key="compass-card-criteria"):
            st.subheader(text("02 / Add your criteria", "02 / أضف معاييرك"), icon=":material/checklist:")
            raw_criteria = st.text_area(
                text("Assessment criteria — one description per line", "معايير التقييم — وصف واحد في كل سطر"),
                value=st.session_state.get("criteria_input", ""),
                key="criteria_input", on_change=invalidate_analysis,
                placeholder=text("Paste criteria supplied by your teacher. No official criteria are preloaded.",
                                 "ألصق المعايير التي زودك بها المعلم. لا توجد معايير رسمية محمّلة مسبقاً."),
                height=180, max_chars=20000,
            )
            # Ignore blank lines without rewriting the user's criterion text.
            descriptions = [line for line in raw_criteria.splitlines() if line.strip()]
            st.caption(text(
                "Local IDs USER-001, USER-002… follow your input order; they are not official BTEC codes.",
                "المعرفات المحلية USER-001 وUSER-002… تتبع ترتيب الإدخال؛ وليست رموز BTEC رسمية.",
            ))
            if descriptions:
                st.caption(text(f"{len(descriptions)} criteria ready", f"{len(descriptions)} معايير جاهزة"))
                st.download_button(
                    text("Download entered criteria (.txt)", "تنزيل المعايير المُدخلة (.txt)"),
                    data=lambda: checked_bytes(access, raw_criteria.encode("utf-8")),
                    file_name="btec-compass-criteria.txt",
                    mime="text/plain; charset=utf-8",
                    key="student_criteria_download",
                    on_click="ignore",
                    icon=":material/download:",
                )
                st.caption(text(
                    "Optional: save a plain-text copy before resetting. The file keeps your original "
                    "text and line order. Downloaded files remain on your device after Reset session; "
                    "delete them from your device yourself if needed.",
                    "اختياري: احفظ نسخة نصية قبل إعادة الضبط. يحتفظ الملف بالنص الأصلي وترتيب الأسطر. "
                    "تبقى الملفات المُنزَّلة على جهازك بعد إعادة ضبط الجلسة؛ احذفها من جهازك بنفسك عند الحاجة.",
                ))
                with st.expander(text("Preview ordered checklist", "معاينة القائمة المرتبة")):
                    for index, description in enumerate(descriptions, 1):
                        st.code(f"USER-{index:03d}", language=None)
                        literal(description)
            else:
                st.caption(text("Enter at least one non-blank line from your teacher's brief.",
                                "أدخل سطراً غير فارغ على الأقل من موجز المعلم."))
            render_input_help(descriptions)

    current_input = (
        uploaded.file_id if uploaded is not None else None, raw_criteria, mode,
        sha256(pdf_bytes).hexdigest() if pdf_bytes else None,
        st.session_state["analysis_config"],
    )
    if st.session_state.get("consent_context") != current_input:
        invalidate_analysis()
        st.session_state["consent_context"] = current_input
    consent = False
    if is_real:
        st.caption(text(
            "Temporary connection failures or service rejections may trigger up to two automatic retries "
            "within the same time limit. Uncertain requests are not resent automatically. "
            "Your inputs stay here if you need to retry.",
            "قد تُعاد المحاولة تلقائياً مرتين كحد أقصى عند تعذر الاتصال أو الرفض المؤقت ضمن المهلة نفسها. "
            "لا تُعاد الطلبات ذات النتيجة غير المعروفة تلقائياً. تبقى مدخلاتك هنا إذا احتجت إلى إعادة المحاولة.",
        ))
        render_pdf_preview(
            pdf_bytes, current_input,
            available=uploaded is not None and pdf_error is None,
        )
        st.caption(text(
            f"Provider API terms: {terms} . "
            "Consent applies only to the current PDF, criteria and configuration; changing them revokes it.",
            f"شروط API لمزود الخدمة: {terms} . "
            "تنطبق الموافقة على PDF والمعايير والإعدادات الحالية فقط؛ تغييرها يلغي الموافقة.",
        ))
        consent = st.checkbox(text(
            f"I consent to send this assignment's extracted text, page numbers and criteria to {provider}.",
            f"أوافق على إرسال نص هذا الواجب المستخرج وأرقام صفحاته ومعاييره إلى {provider_ar}.",
        ), key="analysis_consent", on_change=clear_review)
    pdf_ready = uploaded is not None and pdf_error is None
    ready_count = int(pdf_ready) + int(bool(descriptions))
    st.subheader(text("03 / Review evidence with AI", "03 / راجع الأدلة بالذكاء الاصطناعي") if is_real else
                 text("03 / Prepare a mock review", "03 / جهّز مراجعة تجريبية"),
                 icon=":material/science:")
    st.progress(ready_count / 2, text=text(
        f"Input preparation: {ready_count} of 2 ready — not evidence coverage",
        f"إعداد المدخلات: {ready_count} من 2 جاهز — ليست تغطية الأدلة",
    ))
    r1, r2 = st.columns(2, gap="small")
    with r1:
        readiness(text("PDF", "ملف PDF"), pdf_ready,
                  text("Ready", "جاهز") if pdf_ready else text("Select a valid PDF", "اختر ملف PDF صالحاً"))
    with r2:
        readiness(text("Criteria", "المعايير"), bool(descriptions),
                  text(f"{len(descriptions)} ready", f"{len(descriptions)} جاهزة") if descriptions
                  else text("Add teacher-supplied criteria", "أضف المعايير التي زودك بها المعلم"))
    language_changed = (
        is_real and "review_results" in st.session_state
        and st.session_state.get("review_guidance_language") != guidance_language
    )
    analyze_label = (text("Analyze again for English guidance", "حلّل مجدداً للحصول على إرشادات عربية")
                     if language_changed else text("Analyze with AI", "تحليل بالذكاء الاصطناعي"))
    wait = ceil(gate.wait_seconds()) if is_real else 0
    if wait:
        st.info(text(
            f"The AI service requested a pause. Wait at least {wait} seconds; your inputs and consent remain.",
            f"طلبت خدمة الذكاء الاصطناعي الانتظار. انتظر {wait} ثانية على الأقل؛ تبقى مدخلاتك وموافقتك.",
        ))
        st.button(text("Check retry availability", "التحقق من إمكانية إعادة المحاولة"),
                  key="analysis_retry_check")
    if st.button(analyze_label if is_real else
                 text("Generate mock review", "إنشاء مراجعة تجريبية"),
                  type="primary", icon=":material/science:", use_container_width=True,
                  disabled=is_real and (gate.locked() or bool(wait))):
        if uploaded is None:
            st.error(text("Select a PDF first.", "اختر ملف PDF أولاً."), icon=":material/error:")
        elif pdf_error:
            st.error(pdf_error, icon=":material/error:")
        elif not descriptions:
            st.error(text("Enter at least one criterion.", "أدخل معياراً واحداً على الأقل."),
                     icon=":material/error:")
        elif is_real and not consent:
            st.error(text("Give explicit consent before real analysis. Or choose Offline mock.",
                          "امنح موافقة صريحة قبل التحليل الحقيقي، أو اختر الوضع التجريبي دون اتصال."))
        elif (st.session_state.get("review_input") == current_input
              and "review_results" in st.session_state and not language_changed):
            st.info(text("Showing the existing review; no repeat request was sent.",
                         "تُعرض المراجعة الحالية؛ لم يُرسل طلب مكرر."))
        elif is_real and (gate.locked() or st.session_state.get("analysis_pending") == current_input):
            st.warning(text(
                "An earlier request is running or was interrupted. No duplicate was sent. "
                "Please wait. A completed recoverable failure allows a deliberate retry with the same inputs.",
                "هناك طلب سابق قيد التنفيذ أو تمت مقاطعته. لم يُرسل طلب مكرر. "
                "يرجى الانتظار. بعد انتهاء الطلب بخطأ قابل للمعالجة، يمكنك إعادة المحاولة بالمدخلات نفسها.",
            ))
        else:
            identity.current_access("student")
            criteria = [
                {"criterion_id": f"USER-{index:03d}", "criterion_description": description}
                for index, description in enumerate(descriptions, start=1)
            ]
            owns_request = False
            status = None
            try:
                if is_real:
                    gate.acquire()
                    owns_request = True
                clear_review()
                if is_real:
                    st.session_state["analysis_pending"] = current_input
                    status = st.status(text("Checking local PDF preparation…", "جارٍ فحص إعداد PDF محلياً…"),
                                       expanded=True)
                with (nullcontext() if is_real else
                      st.spinner(text("Preparing the mock review…", "جارٍ إعداد المراجعة التجريبية…"))):
                    if is_real:
                        with observe_analysis(observer(status, current_input)), \
                             real_analysis(pdf_bytes, criteria, consent=consent,
                                           guidance_language=guidance_language):
                            results = analyze_assignment(pdf_bytes, criteria)
                        check_active(current_input)
                    else:
                        results = analyze_assignment(pdf_bytes, criteria)
                    identity.current_access("student")
                    if valid_results(results):
                        st.session_state["review_results"] = results
                        st.session_state["review_input"] = current_input
                        st.session_state["review_mode"] = mode
                        st.session_state["review_created_at"] = datetime.now(timezone.utc)
                        if is_real:
                            st.session_state["review_guidance_language"] = guidance_language
                        if status is not None:
                            status.update(label=text("Review validated locally.", "اكتمل التحقق المحلي من المراجعة."),
                                          state="complete")
                    elif status is not None:
                        status.update(label=text("Response validation failed.", "فشل التحقق من الرد."),
                                      state="error")
            except ReviewError as exc:
                if status is not None:
                    status.update(label=text("Analysis stopped — inputs preserved.",
                                             "توقف التحليل — تم الاحتفاظ بالمدخلات."), state="error")
                st.error(text(exc.english, exc.arabic), icon=":material/error:")
                wait = getattr(exc, "retry_after_seconds", None)
                if wait is not None:
                    gate.defer(wait)
                    st.caption(text(f"Wait at least {ceil(wait)} seconds before retrying.",
                                    f"انتظر {ceil(wait)} ثانية على الأقل قبل إعادة المحاولة."))
            except WorkflowError:
                raise
            except Exception:
                if status is not None:
                    status.update(label=text("Analysis stopped — inputs preserved.",
                                             "توقف التحليل — تم الاحتفاظ بالمدخلات."), state="error")
                st.error(text(
                    "The review could not be prepared. No substitute results were created. Your inputs are still here. "
                    "Try again; if this continues, ask the developer to check the analyzer and fixture.",
                    "تعذر إعداد المراجعة. لم تُنشأ نتائج بديلة. مدخلاتك لا تزال هنا. "
                    "أعد المحاولة؛ إذا استمرت المشكلة، اطلب من المطور فحص المحلل والنموذج.",
                ), icon=":material/error:")
            finally:
                if owns_request:
                    try:
                        st.session_state.pop("analysis_pending", None)
                    finally:
                        gate.release()
    has_review = "review_results" in st.session_state
    states = ["done" if pdf_ready else "current", "done" if descriptions else "todo",
              "done" if has_review else ("current" if ready_count == 2 else "todo"),
              "done" if has_review else "todo"]
    if pdf_ready and not descriptions:
        states[1] = "current"
    with _step_slot.container():
        stepper(list(zip([text("Upload", "الرفع"), text("Criteria", "المعايير"),
                          text("Analyze", "التحليل"), text("Results", "النتائج")], states)))
    if has_review:
        st.success(text(
            "AI evidence review ready. Verify the findings with your teacher; no grades have been awarded.",
            "مراجعة الأدلة بالذكاء الاصطناعي جاهزة. تحقق من النتائج مع معلمك؛ لم تُمنح أي درجات.",
        ) if is_real else text(
            "Mock review ready. The workflow is complete; the assignment's evidence is still not assessed.",
            "المراجعة التجريبية جاهزة. اكتمل سير العمل؛ ولم تُقيَّم أدلة الواجب بعد.",
        ), icon=":material/check_circle:")
        import json
        snapshot = json.dumps(st.session_state["review_results"], ensure_ascii=False, indent=2).encode()
        render_results(st.session_state["review_results"], "student_download",
                       st.session_state.get("review_guidance_language"),
                       export_data=lambda: checked_bytes(access, snapshot))
        from frontend.pdf_download import render_current_pdf
        render_current_pdf(
            access, st.session_state["review_results"], mode=st.session_state["review_mode"],
            guidance_language=st.session_state.get("review_guidance_language"),
            reviewed_at=st.session_state.get("review_created_at"),
        )
        from frontend.history import save_current
        save_current()
    else:
        empty_state(text("No review yet", "لا توجد مراجعة بعد"),
                    text("Your Smart Evidence Map will appear here.", "ستظهر خريطة الأدلة الذكية هنا."))
        st.caption(text(
            "No current review. Prepare both inputs, then choose an explicit analysis mode. "
            "Changing either input clears only the unsaved review, not saved or shared history.",
            "لا توجد مراجعة حالية. جهّز المدخلين ثم اختر وضع تحليل صريحاً. "
            "تغيير أي مدخل يمسح المراجعة غير المحفوظة فقط، ولا يغير السجل المحفوظ أو المشترك.",
        ))
