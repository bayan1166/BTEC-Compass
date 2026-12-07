"""Honest bilingual pipeline stages and live consent checks, not fake progress."""
import streamlit as st

from backend import identity
from backend.config import configuration_identity
from backend.errors import failure
from frontend.components import text


def check_active(context):
    identity.current_access("student")
    if (st.session_state.get("consent_context") != context
            or st.session_state.get("analysis_consent") is not True
            or configuration_identity() != context[-1]):
        raise failure("consent")


def observer(status, context):
    def update(name, **metrics):
        if name in ("request", "retry"):
            check_active(context)
        labels = {
            "extracted": text("PDF text extracted and checked locally.",
                              "اكتمل استخراج نص PDF وفحصه محلياً."),
            "prepared": text("Complete criteria and source pages prepared.",
                             "اكتمل إعداد المعايير وصفحات المصدر كاملةً."),
            "request": text(
                f"Waiting for Gemini — attempt {metrics.get('attempt', 1)}. Completion time varies.",
                f"بانتظار Gemini — المحاولة {metrics.get('attempt', 1)}. تختلف مدة الاستجابة.",
            ),
            "provider": text("Gemini responded. Checking the returned evidence…",
                             "وصل رد Gemini. جارٍ التحقق من الأدلة المُعادة…"),
            "decoded": text("Response JSON decoded; checking criteria and citations.",
                            "اكتملت قراءة JSON؛ جارٍ فحص المعايير والاستشهادات."),
            "validated": text("Criterion mapping and quotations passed local validation.",
                              "اجتاز ربط المعايير والاقتباسات التحقق المحلي."),
            "retry": text(
                f"Temporary rejection or connection failure. Waiting {metrics.get('delay', 0):.1f}s "
                "before a bounded automatic retry.",
                f"رفض مؤقت أو تعذر الاتصال. انتظار {metrics.get('delay', 0):.1f} ثانية "
                "قبل إعادة محاولة تلقائية محدودة.",
            ),
        }
        if name in labels:
            status.update(label=labels[name])
            status.write(labels[name])
    return update
