"""Escaped HTML for local MuPDF Story layout; no external assets or scripts."""
from datetime import timezone
from html import escape
import re
import unicodedata

from backend.command_words import detect_command_words, load_guide
from backend.evidence_progress import evidence_counts

CSS = """
@font-face { font-family: Compass; src: url(DejaVuSans.ttf); }
@font-face { font-family: Compass; src: url(DejaVuSans-Bold.ttf); font-weight: bold; }
body { margin: 0; font-family: Compass; font-size: 11pt; line-height: 1.5; color: #17243b; }
h1 { font-size: 23pt; color: #102239; margin: 0 0 12pt; }
h2 { font-size: 16pt; color: #087e78; margin: 18pt 0 8pt; page-break-after: avoid; }
h3 { font-size: 13pt; color: #102239; margin: 16pt 0 6pt; page-break-after: avoid; }
h4 { font-size: 11pt; color: #087e78; margin: 10pt 0 4pt; page-break-after: avoid; }
p, .copy { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.title { font-size: 16pt; font-weight: bold; color: #102239; }
.notice { background: #edf8f6; border-left: 3pt solid #0d9488; }
.muted { font-size: 9pt; color: #526176; }
.quote { background: #f1f5f9; border-left: 2pt solid #0d9488; }
.learning { background: #edf8f6; }
.id { font-size: 9pt; color: #526176; direction: ltr; text-align: left; }
.rtl { direction: rtl; text-align: left; }
.ltr { direction: ltr; text-align: left; }
.date_ar { direction: ltr; text-align: right; }
.date_en { direction: ltr; text-align: left; }
.footer { margin: 0; text-align: center; font-size: 9pt; color: #526176; }
.arabic_notice { border-left: 0; border-right: 3pt solid #0d9488; }
.arabic_quote { border-left: 0; border-right: 2pt solid #0d9488; }
table { width: 100%; border-collapse: collapse; margin: 8pt 0; }
td { width: 25%; padding: 7pt; border: 1pt solid #d6e4e8; vertical-align: top; }
.count { font-size: 20pt; font-weight: bold; color: #087e78; }
"""


def translated(language, en, ar):
    return ar if language == "ar" else en


def stamp(value, language):
    if value is None:
        return translated(language, "Not recorded", "غير مسجّل")
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def copy(value, language, css="copy"):
    """Literal source text, with direction chosen from its first strong character."""
    direction = "rtl" if language == "ar" else "ltr"
    for character in value:
        bidi = unicodedata.bidirectional(character)
        if bidi in ("R", "AL", "L"):
            direction = "ltr" if bidi == "L" else "rtl"
            break
    if direction == "rtl" and css in ("notice", "quote"):
        css += " arabic_" + css
    # Story can overflow DIV blocks without requesting another page, and
    # ignores some inline styles. Paragraphs and stylesheet classes are required.
    # MuPDF mirrors physical left/right under direction:rtl. The .rtl class
    # therefore combines a true RTL base direction with logical-left alignment.
    return (f'<p class="{css} {direction}">'
            # MuPDF does not honor overflow-wrap:anywhere for long tokens.
            # Invisible break opportunities preserve visible text, never truncate it.
            + escape(re.sub(r"(\S{24})(?=\S)", r"\1" + "\u200b", value)).replace("\n", "<br>")
            + "</p>")


def report_html(payload, title, reviewed_at, mode, guidance_language, language, feedback, date_kind):
    t = lambda en, ar: translated(language, en, ar)
    heading = lambda level, en, ar: (
        f'<h{level} class="{"rtl" if language == "ar" else "ltr"}">'
        f'{escape(t(en, ar))}</h{level}>')
    counts = evidence_counts(payload)
    labels = {
        "evidence_found": t("Evidence Found", "وُجدت أدلة"),
        "partial": t("Partial Evidence", "أدلة جزئية"),
        "missing": t("Missing Evidence", "أدلة مفقودة"),
        "not_reviewed": t("Unable to Assess", "تعذّر التقييم"),
    }
    direction = "rtl" if language == "ar" else "ltr"
    html = ['<html><body>',
            heading(1, "Evidence review report", "تقرير مراجعة الأدلة"), copy(title, language, "title")]
    date_label = (t("Review date (saved snapshot)", "تاريخ المراجعة (النسخة المحفوظة)")
                  if date_kind == "saved" else t("Review date", "تاريخ المراجعة"))
    html.append(copy(date_label, language, "muted"))
    html.append(f'<p class="muted date_{language}">{escape(stamp(reviewed_at, language))}</p>')
    html.append(copy(t("Mode: ", "الوضع: ") + (
        t("Offline mock — unassessed", "تجريبي دون اتصال — غير مُقيَّم") if mode == "mock" else
        t("Gemini evidence guidance — not a grade", "إرشادات أدلة من Gemini — ليست درجة")), language))
    html.append(copy(t("Original guidance language: ", "لغة الإرشادات الأصلية: ")
                     + ("العربية" if guidance_language == "ar" else "English"), language, "muted"))
    html.append(copy(t(
        "Educational guidance only — not an official assessment, achievement decision or grade. "
        "Your teacher's brief and academic judgment are authoritative. Text matches do not prove "
        "that evidence satisfies a criterion. This report cannot recheck source PDFs, which are not stored.",
        "إرشادات تعليمية فقط — ليست تقييماً رسمياً أو قرار تحقق أو درجة. "
        "موجز معلمك وحكمه الأكاديمي هما المرجع. تطابق النص لا يثبت استيفاء المعيار. "
        "لا يعيد التقرير فحص ملفات PDF الأصلية لأنها غير مخزّنة."), language, "notice"))
    html += [heading(2, "Evidence summary", "ملخص الأدلة"), "<table><tr>"]
    entries = list(labels.items())
    for state, label in reversed(entries) if language == "ar" else entries:
        html.append(f'<td class="{direction}">{escape(label)}<p class="count {direction}">'
                    f'{counts[state]}</p></td>')
    html += ["</tr></table>", copy(t(
        "Counts only, not achievement percentages or predictions. Mock entries count as unassessed.",
        "أعداد فقط وليست نسب تحقق أو توقعات. تُحتسب البنود التجريبية كغير مُقيَّمة."), language, "muted")]
    try:
        guide = {word["id"]: word for word in load_guide()}
    except (OSError, ValueError):
        guide = {}
    for number, row in enumerate(payload, 1):
        html += [heading(3, f"Criterion {number}", f"المعيار {number}"),
                 copy(row["criterion_id"], "en", "id"),
                 copy(row["criterion_description"], language),
                 copy(t("Evidence status: ", "حالة الأدلة: ")
                      + labels["not_reviewed" if row["evidence_status"] == "mock_only"
                               else row["evidence_status"]], language),
                 heading(4, "Verified text quotations" if mode == "real" else "Mock entries — not verified",
                         "اقتباسات متحقق من تطابق نصها" if mode == "real" else "بنود تجريبية — غير متحققة")]
        if row["evidence_excerpts"]:
            for quote in row["evidence_excerpts"]:
                html.append(copy(quote, language, "quote"))
        else:
            html.append(copy(t("No quotations recorded.", "لا توجد اقتباسات مسجّلة."), language))
        html.append(copy(t("Original PDF page references: ", "مراجع صفحات PDF الأصلية: ")
                         + (", ".join(str(p) for p in row["page_references"])
                            or t("None recorded", "لا توجد مراجع مسجّلة")), language))
        html.append(heading(4, "AI guidance — separate from teacher feedback" if mode == "real"
                            else "Mock guidance — unassessed",
                            "إرشادات AI — منفصلة عن ملاحظات المعلم" if mode == "real"
                            else "إرشادات تجريبية — غير مُقيَّمة"))
        for field, en, ar in (("missing_requirements", "Missing requirements", "المتطلبات الناقصة"),
                              ("improvement_suggestions", "Improvement suggestions", "اقتراحات التحسين")):
            html.append(copy(t(en, ar), language))
            for value in row[field]:
                html.append(copy(value, language))
            if not row[field]:
                html.append(copy(t("None recorded; not an assessment decision.",
                                   "لا توجد بنود مسجّلة؛ وليس ذلك قرار تقييم."), language, "muted"))
        html.append(heading(4, "General learning guidance — not official Pearson rules",
                            "إرشادات تعلم عامة — ليست قواعد Pearson الرسمية"))
        detection = detect_command_words(row["criterion_description"]) if guide else {"matches": []}
        if detection.get("status") in ("multiple", "ambiguous"):
            html.append(copy(t("Possible meanings only; confirm the intended command words with your teacher.",
                               "معانٍ محتملة فقط؛ أكّد كلمات التوجيه المقصودة مع معلمك."), language))
        if not detection["matches"]:
            html.append(copy(
                t("Use the full teacher's brief; no supported word was identified safely.",
                  "استخدم موجز المعلم كاملاً؛ لم تُحدّد كلمة مدعومة بأمان.") if guide else
                t("The general word guide is unavailable. Consult your teacher's brief.",
                  "دليل الكلمات العام غير متاح. راجع موجز معلمك."), language, "muted"))
        for identifier in detection["matches"]:
            word = guide[identifier]
            html.append(copy(word["name"]["en"] + " / " + word["name"]["ar"], language))
            html.append(copy(word["definition"][language], language, "learning"))
            html.append(copy(word["evidence"][language], language))
            for question in word["questions"][language]:
                html.append(copy(question, language))
            html.append(copy(word["contrast"][language], language, "muted"))
    html.append(heading(2, "Returned teacher feedback — separate from AI",
                        "ملاحظات المعلم المُعادة — منفصلة عن AI"))
    if not feedback:
        html.append(copy(t("No returned feedback was selected or authorized for this report.",
                           "لم تُختر أو تُصرّح ملاحظات مُعادة لهذا التقرير."), language))
    for index, entry in enumerate(feedback, 1):
        html.append(copy(t(f"Returned feedback {index}", f"الملاحظات المُعادة {index}"), language))
        html.append(f'<p class="muted date_{language}">{escape(stamp(entry["returned_at"], language))}</p>')
        html.append(copy(entry["text"], language, "quote"))
    html.append(copy(t(
        "Private teacher drafts, account identifiers, original files and learning-checklist ticks "
        "are excluded. Downloaded copies cannot be recalled; check their content before sharing.",
        "تُستبعد مسودات المعلمين الخاصة ومعرّفات الحسابات والملفات الأصلية وعلامات قوائم التعلم. "
        "لا يمكن استرجاع النسخ المُنزّلة؛ تحقق من المحتوى قبل مشاركته."), language, "muted"))
    html.append(copy(t("End of report", "نهاية التقرير"), language, "muted"))
    html.append("</body></html>")
    return "".join(html)
