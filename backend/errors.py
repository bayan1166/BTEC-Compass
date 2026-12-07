"""Public failures contain only fixed, bilingual, actionable messages."""
import os


class ReviewError(ValueError):
    def __init__(self, code: str, english: str, arabic: str):
        self.code = code
        self.english = english
        self.arabic = arabic
        super().__init__(english)


def failure(code: str) -> ReviewError:
    messages = {
        "empty": ("This file is empty. Select a non-empty PDF.",
                  "هذا الملف فارغ. اختر ملف PDF غير فارغ."),
        "not_pdf": ("No PDF header found. Export your document as PDF and select it again.",
                    "لم يُعثر على ترويس PDF. صدّر المستند بصيغة PDF واختره مجدداً."),
        "corrupt": (
            "This PDF is damaged or incomplete. Open the original document, export a new PDF, "
            "then select it again. Your entered criteria stay here.",
            "ملف PDF تالف أو غير مكتمل. افتح المستند الأصلي وصدّر ملف PDF جديداً، "
            "ثم اختره مجدداً. تبقى معاييرك المُدخلة هنا.",
        ),
        "unreadable": (
            "No readable text could be extracted from this PDF. For scanned or image-only pages, "
            "run OCR on your device, or export a text-based PDF from the original document, "
            "then select it again. OCR is not provided here. Your entered criteria stay here.",
            "تعذر استخراج نص مقروء من ملف PDF. للصفحات الممسوحة ضوئياً أو المصورة فقط، "
            "استخدم التعرف الضوئي على الحروف (OCR) على جهازك، أو صدّر ملف PDF نصياً من المستند "
            "الأصلي، ثم اختره مجدداً. لا تتوفر خدمة OCR هنا. تبقى معاييرك المُدخلة هنا.",
        ),
        "pdf": ("This PDF is empty, invalid, damaged or unreadable. Re-export a text PDF and retry.",
                "ملف PDF فارغ أو غير صالح أو تالف أو غير قابل للقراءة. أعد تصديره كنص PDF وحاول مجدداً."),
        "encrypted": (
            "This PDF is encrypted or password-protected. If you have permission, "
            "export an unprotected copy from the original document, then select it again. "
            "Do not share your password. Your entered criteria stay here.",
            "ملف PDF مشفّر أو محمي بكلمة مرور. إذا كان لديك إذن، صدّر نسخة غير محمية "
            "من المستند الأصلي، ثم اخترها مجدداً. لا تشارك كلمة المرور. تبقى معاييرك المُدخلة هنا.",
        ),
        "scanned": ("Some content cannot be read as text (images, scans or unreadable characters). Export a fully text-based PDF; no review was sent.",
                    "يتعذر قراءة بعض المحتوى كنص (صور أو مسح ضوئي أو أحرف غير مقروءة). صدّر PDF نصياً بالكامل؛ لم تُرسل مراجعة."),
        "limit": ("The complete PDF or criteria exceed a configured size, page or input limit. Use a smaller complete submission or ask the administrator to adjust limits. Nothing was truncated or sent.",
                  "يتجاوز ملف PDF الكامل أو المعايير حد الحجم أو الصفحات أو المدخلات. استخدم تسليماً كاملاً أصغر أو اطلب تعديل الحدود. لم يُقتطع أو يُرسل شيء."),
        "config": ("Review configuration is missing or invalid. Ask the administrator to set GEMINI_MODEL to a verified available model and check thinking settings and limits.",
                   "إعدادات المراجعة مفقودة أو غير صالحة. اطلب من المسؤول ضبط GEMINI_MODEL على نموذج متاح تم التحقق منه وفحص إعدادات التفكير والحدود."),
        "model": ("The configured Gemini model is unavailable for this API project or method. Ask the administrator to list models supporting generateContent and verify GEMINI_MODEL.",
                  "نموذج Gemini المحدد غير متاح لهذا المشروع أو لطريقة الطلب. اطلب من المسؤول استعراض النماذج الداعمة لـ generateContent والتحقق من GEMINI_MODEL."),
        "credentials": ("Gemini is not available with the current credentials. Ask the administrator to configure GEMINI_API_KEY in Replit Secrets and check API access.",
                        "Gemini غير متاح ببيانات الاعتماد الحالية. اطلب من المسؤول إعداد GEMINI_API_KEY في Replit Secrets والتحقق من الوصول."),
        "consent": ("Explicit consent for these exact inputs is required before sending text to Gemini.",
                    "تلزم موافقة صريحة لهذه المدخلات نفسها قبل إرسال النص إلى Gemini."),
        "response": ("Gemini returned an incomplete or unverifiable review. No findings were accepted. Retry or review the work manually.",
                     "أعاد Gemini مراجعة غير مكتملة أو غير قابلة للتحقق. لم تُقبل أي نتائج. أعد المحاولة أو راجع العمل يدوياً."),
        "timeout": ("Gemini reached a bounded timeout. No review was accepted and an ambiguous request was not automatically resent. Your inputs and consent remain. Retry deliberately; the earlier request may still have been processed.",
                    "وصل Gemini إلى مهلة محدودة. لم تُقبل مراجعة ولم يُعَد إرسال طلب ذي نتيجة غير معروفة تلقائياً. تبقى مدخلاتك وموافقتك. أعد المحاولة عمداً؛ ربما عولج الطلب السابق."),
        "rate": ("Gemini's request limit was reached. Automatic recovery is exhausted or unavailable. Your inputs and consent remain. Wait before retrying and ask the administrator to check quota.",
                 "تم بلوغ حد طلبات Gemini. انتهت المحاولات التلقائية أو تعذرت. تبقى مدخلاتك وموافقتك. انتظر قبل المحاولة واطلب من المسؤول التحقق من الحصة."),
        "busy": ("An analysis is already running in this session. No duplicate was sent. Please wait.",
                 "هناك تحليل قيد التنفيذ في هذه الجلسة. لم يُرسل طلب مكرر. يرجى الانتظار."),
        "service": ("Gemini could not complete the request. Check service/model availability and retry later. No mock review was substituted.",
                    "تعذر على Gemini إكمال الطلب. تحقق من توفر الخدمة والنموذج وحاول لاحقاً. لم تُستبدل النتائج بمراجعة تجريبية."),
    }
    selected = messages[code]
    if os.environ.get("BTEC_AI_PROVIDER", "gemini").strip().lower() == "openai":
        selected = tuple(message.replace("GEMINI_MODEL", "OPENAI_MODEL")
                         .replace("GEMINI_API_KEY", "AI_INTEGRATIONS_OPENAI_API_KEY")
                         .replace("Gemini", "OpenAI").replace("generateContent", "structured JSON")
                         for message in selected)
        if code == "credentials":
            selected = (
                "Managed OpenAI access is unavailable. Ask the operator to check Replit AI Integrations provisioning, access and credits.",
                "الوصول إلى OpenAI المُدار غير متاح. اطلب من المسؤول التحقق من إعداد تكامل Replit وصلاحيات الوصول والرصيد.",
            )
    return ReviewError(code, *selected)
