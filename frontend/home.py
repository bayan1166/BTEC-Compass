"""Homepage owned by the Frontend teammate."""
import streamlit as st

from frontend.components import text


def render() -> None:
    st.title("BTEC Compass")
    st.subheader(text(
        "Know your progress before you submit.",
        "اعرف مستوى تقدمك قبل التسليم.",
    ))
    st.write(text(
        "A collaborative assignment-review foundation by Team Zenith. "
        "Students can prepare a criteria checklist; teachers can inspect the same mock evidence format.",
        "أساس لتطبيق تعاوني لمراجعة الواجبات من Team Zenith. "
        "يمكن للطلاب إعداد قائمة بالمعايير وللمعلمين استعراض نموذج الأدلة التجريبي نفسه.",
    ))
    left, right = st.columns(2)
    with left:
        st.subheader(text("For students", "للطلاب"))
        st.write(text(
            "Open Student, select a PDF, and enter criteria supplied by your teacher. "
            "Generate a clearly labeled mock review to explore the workflow.",
            "افتح واجهة الطالب، واختر ملف PDF، وأدخل المعايير التي زودك بها المعلم. "
            "أنشئ مراجعة تجريبية واضحة التسمية لاستكشاف سير العمل.",
        ))
    with right:
        st.subheader(text("For teachers", "للمعلمين"))
        st.write(text(
            "Open Teacher to inspect the mock review created in this browser session, "
            "or load the developer fixture. There is no cross-user submission system yet.",
            "افتح واجهة المعلم لاستعراض المراجعة التجريبية في جلسة المتصفح الحالية، "
            "أو حمّل نموذج المطور. لا يوجد نظام لتبادل التسليمات بين المستخدمين بعد.",
        ))
    st.info(text(
        "This is an initial foundation, not a full application. PDF extraction and Gemini "
        "analysis are not connected. No official BTEC criteria are bundled.",
        "هذه نسخة تأسيسية وليست التطبيق الكامل. استخراج النص وتحليل Gemini غير موصولين. "
        "لا تتضمن النسخة معايير BTEC رسمية.",
    ))
    st.caption(text(
        "No assignment answers, final grades, or automated assessment decisions are generated. "
        "Uploaded files are not saved to disk by this app.",
        "لا تُنشأ إجابات للواجبات أو درجات نهائية أو قرارات تقييم آلية. "
        "لا يحفظ هذا التطبيق الملفات المرفوعة على القرص.",
    ))
