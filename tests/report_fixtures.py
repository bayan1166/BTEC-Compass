"""Entirely fictional report inputs; never load real assignments or accounts."""
from datetime import datetime, timezone
import unicodedata

DATE = datetime(2026, 12, 7, 9, 30, tzinfo=timezone.utc)


def sample(language="en", count=4):
    states = ("evidence_found", "partial", "missing", "not_reviewed")
    rows = []
    for i in range(count):
        state = states[i % 4]
        rows.append({
            "criterion_id": f"SYNTHETIC-{i+1:03}",
            "criterion_description": (
                "اشرح كيفية تسجيل الرياح في متحف الطائرات الورقية الخيالي."
                if language == "ar" else
                "Explain how a fictional kite museum records wind conditions."
            ),
            "evidence_status": state,
            "evidence_excerpts": [(
                "هذه عيّنة خيالية لاختبار التقرير فقط؛ سجّل المتحف سرعة الرياح وملاحظة تجريبية."
                if language == "ar" else
                "Fictional test quotation only: the museum log records wind speed and an observation."
            )] if state in ("evidence_found", "partial") else [],
            "page_references": [17 + i] if state in ("evidence_found", "partial") else [],
            "missing_requirements": [(
                "راجع مع المعلم مدى كفاية الربط بين الفكرة والدليل."
                if language == "ar" else
                "Check with your teacher whether the link between the idea and evidence is sufficient."
            )] if state != "evidence_found" else [],
            "improvement_suggestions": [(
                "اسأل نفسك: هل يستطيع القارئ تتبّع الدليل إلى الصفحة الأصلية؟"
                if language == "ar" else
                "Ask yourself whether a reader can trace the evidence to its original page."
            )],
        })
    return rows


def extracted(document):
    return unicodedata.normalize("NFKC", "\n".join(p.get_text() for p in document)).replace("\u200b", "")
