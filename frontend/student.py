"""Session-local student preparation; analysis remains the shared mock analyzer."""
import streamlit as st

from backend.ai_analyzer import analyze_assignment
from frontend.components import (
    assignment_upload_key, clear_review, empty_state, literal, page_header, readiness,
    render_results, session_reset_controls, stepper, text, valid_results,
)

# Streamlit's uploader measures MB as 1024 * 1024 bytes. Keep this small for
# session-local mock reviews; the shared analyzer contract remains unchanged.
PDF_UPLOAD_LIMIT_MB = 10
PDF_UPLOAD_LIMIT_BYTES = PDF_UPLOAD_LIMIT_MB * 1024 * 1024


def render() -> None:
    page_header(
        text("PREPARE / STUDENT", "الإعداد / الطالب"),
        text("Student workspace", "مساحة الطالب"),
        text("Your assignment. Your criteria. A clearer review workflow.",
             "واجبك ومعاييرك، ضمن خطوات أوضح للمراجعة."),
        "school",
    )
    session_reset_controls()
    _step_slot = st.empty()
    st.info(text(
        "Mock mode: only the PDF header is checked. No text is extracted, no evidence is assessed, "
        "and nothing is saved to disk or sent to an external service. Files stay in this session's memory.",
        "وضع تجريبي: يُفحص ترويس ملف PDF فقط. لا يُستخرج نص ولا تُقيَّم أدلة، "
        "ولا يُحفظ شيء على القرص أو يُرسل لخدمة خارجية. تبقى الملفات في ذاكرة هذه الجلسة.",
    ), icon=":material/privacy_tip:")
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True, key="compass-card-upload"):
            st.subheader(text("01 / Select your PDF", "01 / اختر ملف PDF"), icon=":material/upload_file:")
            uploaded = st.file_uploader(
                text("Assignment PDF", "ملف الواجب PDF"), type=["pdf"],
                key=assignment_upload_key(), on_change=clear_review,
                max_upload_size=PDF_UPLOAD_LIMIT_MB,
            )
            st.caption(text(
                f"PDF limit: {PDF_UPLOAD_LIMIT_MB} MB per file (10,485,760 bytes), including the limit. "
                "If a file is too large, remove it if shown, compress it or re-export a smaller PDF, "
                "then select it again. Your entered criteria stay here. Only the PDF header is checked.",
                f"الحد الأقصى لملف PDF: ‏{PDF_UPLOAD_LIMIT_MB} ميغابايت (10,485,760 بايت)، ويُقبل الحجم المساوي للحد. "
                "إذا كان الملف كبيراً جداً، فأزله إن ظهر، واضغطه أو أعد تصديره بحجم أصغر، "
                "ثم اختره مجدداً. تبقى معاييرك المُدخلة هنا. يُفحص ترويس PDF فقط.",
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
                        if not pdf_bytes:
                            pdf_error = text("This file is empty. Select a non-empty PDF.",
                                             "هذا الملف فارغ. اختر ملف PDF غير فارغ.")
                        elif not pdf_bytes.lstrip().startswith(b"%PDF-"):
                            pdf_error = text("No PDF header found. Export your document as PDF and select it again.",
                                             "لم يُعثر على ترويس PDF. صدّر المستند بصيغة PDF واختره مجدداً.")
                except Exception:
                    pdf_error = text("The file could not be read. Remove it and select it again.",
                                     "تعذرت قراءة الملف. أزله واختره مجدداً.")
                st.caption(text("Selected file", "الملف المختار"))
                literal(uploaded.name)
                st.caption(text("Size: ", "الحجم: ") + f"{uploaded.size:,} "
                           + text("bytes · PDF header check only", "بايت · فحص الترويس فقط"))
                if pdf_error:
                    st.error(pdf_error, icon=":material/error:")
                else:
                    st.success(text("PDF header accepted · contents not assessed",
                                    "قُبل ترويس PDF · لم يُقيَّم المحتوى"), icon=":material/check_circle:")
            else:
                st.caption(text("Choose a PDF from your device to begin.",
                                "اختر ملف PDF من جهازك للبدء."))
    with right:
        with st.container(border=True, key="compass-card-criteria"):
            st.subheader(text("02 / Add your criteria", "02 / أضف معاييرك"), icon=":material/checklist:")
            raw_criteria = st.text_area(
                text("Assessment criteria — one description per line", "معايير التقييم — وصف واحد في كل سطر"),
                value=st.session_state.get("criteria_input", ""),
                key="criteria_input", on_change=clear_review,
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
                    data=raw_criteria.encode("utf-8"),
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
    current_input = (uploaded.file_id if uploaded is not None else None, raw_criteria)
    if st.session_state.get("review_input") != current_input:
        clear_review()
    pdf_ready = uploaded is not None and pdf_error is None
    ready_count = int(pdf_ready) + int(bool(descriptions))
    st.subheader(text("03 / Prepare a mock review", "03 / جهّز مراجعة تجريبية"),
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
    if st.button(text("Generate mock review", "إنشاء مراجعة تجريبية"),
                 type="primary", icon=":material/science:", use_container_width=True):
        if uploaded is None:
            st.error(text("Select a PDF first.", "اختر ملف PDF أولاً."), icon=":material/error:")
        elif pdf_error:
            st.error(pdf_error, icon=":material/error:")
        elif not descriptions:
            st.error(text("Enter at least one criterion.", "أدخل معياراً واحداً على الأقل."),
                     icon=":material/error:")
        else:
            clear_review()
            criteria = [
                {"criterion_id": f"USER-{index:03d}", "criterion_description": description}
                for index, description in enumerate(descriptions, start=1)
            ]
            try:
                with st.spinner(text("Preparing the mock review…", "جارٍ إعداد المراجعة التجريبية…")):
                    results = analyze_assignment(pdf_bytes, criteria)
                    if valid_results(results):
                        st.session_state["review_results"] = results
                        st.session_state["review_input"] = current_input
            except Exception:
                st.error(text(
                    "The mock review could not be prepared. Your inputs are still here. "
                    "Try again; if this continues, ask the developer to check the analyzer and fixture.",
                    "تعذر إعداد المراجعة التجريبية. مدخلاتك لا تزال هنا. "
                    "أعد المحاولة؛ إذا استمرت المشكلة، اطلب من المطور فحص المحلل والنموذج.",
                ), icon=":material/error:")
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
            "Mock review ready. The workflow is complete; the assignment's evidence is still not assessed.",
            "المراجعة التجريبية جاهزة. اكتمل سير العمل؛ ولم تُقيَّم أدلة الواجب بعد.",
        ), icon=":material/check_circle:")
        render_results(st.session_state["review_results"], "student_download")
    else:
        empty_state(text("No review yet", "لا توجد مراجعة بعد"),
                    text("Your Smart Evidence Map will appear here.", "ستظهر خريطة الأدلة الذكية هنا."))
        st.caption(text(
            "No current review. Prepare both inputs, then generate a mock review. "
            "Changing either input removes the previous review from Student and Teacher.",
            "لا توجد مراجعة حالية. جهّز المدخلين ثم أنشئ مراجعة تجريبية. "
            "تغيير أي مدخل يزيل المراجعة السابقة من واجهتي الطالب والمعلم.",
        ))
