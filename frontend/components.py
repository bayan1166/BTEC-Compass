"""Shared presentation only; the seven-field review payload is never transformed."""
from html import escape
from hashlib import sha256
import json
import re

import streamlit as st

from shared.schemas import validate_results

UNASSESSED = {"mock_only", "not_reviewed"}
EVIDENCE_PAGE_SIZE = 25


def text(english: str, arabic: str) -> str:
    return arabic if st.session_state.get("language") == "العربية" else english


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def logo_svg(size: int = 56, title: str = "BTEC Compass") -> str:
    return (
        f'<svg class="compass-logo" width="{size}" height="{size}" viewBox="0 0 64 64" role="img" '
        f'aria-label="{escape(title)}" xmlns="http://www.w3.org/2000/svg"><title>{escape(title)}</title>'
        '<circle cx="32" cy="32" r="29" fill="#0F172A" stroke="#0D9488" stroke-width="3"/>'
        '<circle cx="32" cy="32" r="21" fill="none" stroke="#334155" stroke-width="1.5" stroke-dasharray="2 4"/>'
        '<path d="M32 6v6M32 52v6M6 32h6M52 32h6" stroke="#5EEAD4" stroke-width="2.5" stroke-linecap="round"/>'
        '<path d="M32 14 39 32H25Z" fill="#2DD4BF"/><path d="M32 50 25 32h14Z" fill="#F8FAFC"/>'
        '<circle cx="32" cy="32" r="3.5" fill="#0F172A" stroke="#F8FAFC" stroke-width="1.5"/></svg>'
    )


def page_header(eyebrow: str, title: str, description: str, icon: str) -> None:
    _html(
        '<header class="compass-pagehead">' + logo_svg(44)
        + f'<div><p class="compass-kicker">{escape(eyebrow)}</p>'
        f'<h1 class="compass-pagetitle">{escape(title)}</h1>'
        f'<p class="compass-pagelead">{escape(description)}</p></div></header>'
    )


def stepper(states: list[tuple[str, str]]) -> None:
    """states: (label, 'done'|'current'|'todo')."""
    words = {"done": text("Complete", "مكتمل"), "current": text("Current", "الحالي"),
             "todo": text("Pending", "قيد الانتظار")}
    items = "".join(
        f'<li class="compass-step is-{state}" {"aria-current=step" if state == "current" else ""}>'
        f'<span class="compass-step-num" aria-hidden="true">{"&#10003;" if state == "done" else i}</span>'
        f'<span><strong>{escape(label)}</strong><small>{escape(words[state])}</small></span></li>'
        for i, (label, state) in enumerate(states, 1)
    )
    _html(f'<nav aria-label="{escape(text("Progress", "التقدم"))}"><ol class="compass-stepper">{items}</ol></nav>')


def readiness(label: str, ok: bool, detail: str) -> None:
    cls = "ok" if ok else "wait"
    mark = "&#10003;" if ok else "&#9675;"
    _html(f'<div class="compass-ready is-{cls}"><span aria-hidden="true">{mark}</span>'
          f'<div><strong>{escape(label)}</strong><p>{escape(detail)}</p></div></div>')


def empty_state(title: str, body: str) -> None:
    _html(f'<div class="compass-empty" role="status">{logo_svg(40, "")}'
          f'<strong>{escape(title)}</strong><p>{escape(body)}</p></div>')


def summary_card(label: str, value: str, detail: str) -> None:
    tonal_summary_card(label, value, detail, "neutral")


def tonal_summary_card(label: str, value: str, detail: str, tone: str) -> None:
    _html(
        f'<section class="compass-summary tone-{tone}"><div class="compass-summary-label">{escape(label)}</div>'
        f'<strong>{escape(str(value))}</strong><p>{escape(detail)}</p></section>'
    )


def literal(value: str) -> None:
    """Display untrusted source text verbatim, including Markdown and mixed scripts."""
    _html(f'<div class="compass-copy" dir="auto">{escape(value)}</div>')


def clear_review() -> None:
    """Widget callback: invalidate before any screen can read the old review."""
    st.session_state.pop("review_results", None)
    st.session_state.pop("review_input", None)
    st.session_state.pop("analysis_pending", None)
    st.session_state.pop("review_guidance_language", None)
    st.session_state.pop("review_mode", None)
    st.session_state.pop("_save_key", None)
    st.session_state.pop("review_created_at", None)
    for key in list(st.session_state):
        if key.startswith("pdf_current_"):
            st.session_state.pop(key, None)


def clear_pdf_preview() -> None:
    """Release extracted source text from this session; never persist it."""
    st.session_state.pop("pdf_text_preview", None)
    st.session_state.pop("pdf_text_preview_context", None)


def invalidate_analysis() -> None:
    """Input/mode/config changes revoke consent before its widget is rendered."""
    clear_review()
    clear_pdf_preview()
    st.session_state.pop("analysis_consent", None)
    st.session_state.pop("consent_context", None)


def refresh_analysis_config() -> None:
    from backend.config import configuration_identity
    identity = configuration_identity()
    if st.session_state.get("analysis_config") != identity:
        invalidate_analysis()
        st.session_state["analysis_config"] = identity


def assignment_upload_key() -> str:
    """A fresh widget identity prevents a cleared upload from reappearing."""
    generation = st.session_state.get("session_reset_generation", 0)
    return f"assignment_pdf_{generation}" if generation else "assignment_pdf"


def _request_reset() -> None:
    st.session_state["session_reset_pending"] = True


def _cancel_reset() -> None:
    st.session_state.pop("session_reset_pending", None)


def reset_session() -> None:
    """Confirmation callback: clear only this session's work, before rendering."""
    st.session_state.pop(assignment_upload_key(), None)
    st.session_state.pop("criteria_input", None)
    invalidate_analysis()
    st.session_state.pop("analysis_mode", None)
    for key in list(st.session_state):
        if key.startswith("guide_check_") or key in ("guide_word", "criteria_learning_selection"):
            st.session_state.pop(key, None)
    # File uploader values cannot be assigned through session_state. Rotate its
    # key instead so Streamlit cannot restore the previous widget's upload.
    st.session_state["session_reset_generation"] = (
        st.session_state.get("session_reset_generation", 0) + 1
    )
    _cancel_reset()
    st.session_state["session_reset_done"] = True


def session_reset_controls() -> None:
    """The same two-step, session-local reset in Student and Teacher."""
    if st.session_state.pop("session_reset_done", False):
        st.success(text(
            "Session reset. The uploaded PDF, entered criteria and generated session review have been cleared.",
            "أُعيد ضبط الجلسة. أُزيل ملف PDF المرفوع والمعايير المُدخلة والمراجعة المُنشأة في الجلسة.",
        ))
    if st.session_state.get("session_reset_pending"):
        st.warning(text(
            "Reset this session? This removes the uploaded in-memory PDF, entered criteria and generated "
            "session review. This cannot be undone. "
            "Saved history and shared reviews are not changed. Only this browser session is affected—not other "
            "sessions, server-wide data or files already downloaded. This is not sign-out or secure deletion.",
            "هل تريد إعادة ضبط هذه الجلسة؟ سيُزال ملف PDF المرفوع في الذاكرة والمعايير المُدخلة "
            "والمراجعة المُنشأة في الجلسة. لا يمكن التراجع عن ذلك. "
            "لن يتغير السجل المحفوظ أو المراجعات المشتركة. تتأثر جلسة المتصفح هذه فقط، وليس الجلسات الأخرى أو بيانات الخادم "
            "بأكملها أو الملفات المنزّلة سابقاً. هذا ليس تسجيل خروج أو حذفاً آمناً.",
        ))
        confirm, cancel = st.columns(2)
        with confirm:
            st.button(text("Confirm reset session", "تأكيد إعادة ضبط الجلسة"),
                      key="confirm_session_reset", on_click=reset_session)
        with cancel:
            st.button(text("Cancel", "إلغاء"), key="cancel_session_reset", on_click=_cancel_reset)
    else:
        st.button(text("Reset session", "إعادة ضبط الجلسة"), key="request_session_reset",
                  icon=":material/restart_alt:", on_click=_request_reset)


def retain_inputs() -> None:
    """Keep session widgets alive while their Student screen is not rendered."""
    refresh_analysis_config()
    for key in (assignment_upload_key(), "criteria_input", "analysis_mode", "analysis_consent"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


def valid_results(results: list[dict]) -> bool:
    try:
        validate_results(results)
    except (ValueError, TypeError, KeyError):
        st.error(text(
            "This review has an invalid format and cannot be displayed or downloaded. "
            "Generate a new review in Student. For a fixture, restore data/mock_results.json and retry.",
            "تنسيق هذه المراجعة غير صالح ولا يمكن عرضه أو تنزيله. "
            "أنشئ مراجعة جديدة في واجهة الطالب. للنموذج، استعد ملف data/mock_results.json وأعد المحاولة.",
        ), icon=":material/error:")
        return False
    return True


def status_label(status: str) -> str:
    return {
        "mock_only": text("Mock only · not assessed", "تجريبي فقط · لم يُقيَّم"),
        "not_reviewed": text("Unable to assess", "تعذّر التقييم"),
        "evidence_found": text("Evidence found", "وُجدت أدلة"),
        "partial": text("Partial evidence", "أدلة جزئية"),
        "missing": text("Evidence missing", "أدلة مفقودة"),
    }[status]


STATUS_TONE = {"evidence_found": "found", "partial": "partial", "missing": "missing",
               "mock_only": "neutral", "not_reviewed": "neutral"}


def status_pill(status: str) -> str:
    return (f'<span class="compass-pill tone-{STATUS_TONE[status]}">'
            f'<span class="dot" aria-hidden="true"></span>{escape(status_label(status))}</span>')


def mock_notice() -> None:
    st.warning(text(
        "MOCK RESULTS — No PDF text has been read or assessed. These placeholders "
        "demonstrate the interface only. They are not evidence findings or grades.",
        "نتائج تجريبية — لم يُقرأ نص ملف PDF ولم يُقيَّم. هذه بيانات توضيحية "
        "للواجهة فقط، وليست نتائج فحص للأدلة أو درجات.",
    ), icon=":material/science:")


def guidance(value: str) -> str:
    """Translate only known fixture sentences, never arbitrary source content."""
    translations = {
        "Missing requirements have not been determined; the assignment has not been reviewed.":
            "لم تُحدَّد المتطلبات الناقصة؛ لم يُراجع الواجب.",
        "Manually review the supplied criterion and link it to relevant evidence from your own work.":
            "راجع المعيار المُدخل يدوياً واربطه بأدلة ذات صلة من عملك.",
    }
    return text(value, translations.get(value, value))


def render_list(title: str, values: list[str], empty: str) -> None:
    render_entries(title, values, empty, translate=True)


def render_entries(title: str, values: list[str], empty: str, translate: bool) -> None:
    st.markdown(f"##### {title}")
    if not values:
        st.caption(empty)
    for value in values:
        literal(guidance(value) if translate else value)


def search_field_labels() -> dict[str, str]:
    return {
        "criterion_id": text("Local ID", "المعرّف المحلي"),
        "criterion_description": text("Description", "الوصف"),
        "evidence_excerpts": text("Evidence excerpts", "مقتطفات الأدلة"),
        "page_references": text("Page references", "مراجع الصفحات"),
        "missing_requirements": text("Missing requirements", "المتطلبات الناقصة"),
        "improvement_suggestions": text("Improvement suggestions", "اقتراحات التحسين"),
    }


def matching_fields(result: dict, query: str, include_review_notes: bool = False) -> list[str]:
    """Return matching field names once each; search raw values, not translated labels."""
    needle = query.strip().casefold()
    if not needle:
        return []
    fields = ["criterion_id", "criterion_description"]
    if include_review_notes:
        fields += ["evidence_excerpts", "page_references",
                   "missing_requirements", "improvement_suggestions"]
    matches = []
    for field in fields:
        value = result[field]
        entries = value if isinstance(value, list) else [value]
        if any(needle in str(entry).casefold() for entry in entries):
            matches.append(field)
    return matches


def matching_criteria(
    results: list[dict], query: str, include_review_notes: bool = False,
) -> list[tuple[int, dict]]:
    """Match literal substrings without changing source text, order or numbering."""
    needle = query.strip().casefold()
    return [
        (index, result)
        for index, result in enumerate(results, 1)
        if not needle or matching_fields(result, query, include_review_notes)
    ]


def reset_criterion_search(key: str) -> None:
    """Clear the search widget before Streamlit renders it again."""
    st.session_state[key] = ""


def no_matching_criteria() -> None:
    empty_state(
        text("No matching criteria", "لا توجد معايير مطابقة"),
        text("Try another query, enable evidence and review-note search, or use Reset search to show all criteria.",
             "جرّب عبارة أخرى، أو فعّل البحث في الأدلة وملاحظات المراجعة، أو استخدم إعادة ضبط البحث لعرض جميع المعايير."),
    )


def change_evidence_page(key: str, offset: int) -> None:
    """Button callback runs before the shared page widget is instantiated."""
    st.session_state[key] += offset


def evidence_page(
    matches: list[tuple[int, dict]], query: str, payload_json: str, namespace: str,
    include_review_notes: bool = False,
) -> tuple[list[tuple[int, dict]], int, int]:
    """Bound both tabs identically, retaining original indices and object references."""
    page_key = f"{namespace}_evidence_page"
    context_key = f"{page_key}_context"
    context = (query.strip().casefold(), include_review_notes,
               sha256(payload_json.encode("utf-8")).hexdigest())
    page_count = max(1, (len(matches) + EVIDENCE_PAGE_SIZE - 1) // EVIDENCE_PAGE_SIZE)
    if st.session_state.get(context_key) != context:
        st.session_state[context_key] = context
        st.session_state[page_key] = 1
    st.session_state[page_key] = max(1, min(st.session_state.get(page_key, 1), page_count))
    if page_count > 1:
        previous, selector, following = st.columns([1, 2, 1])
        with previous:
            st.button(
                text("Previous page", "الصفحة السابقة"),
                key=f"{page_key}_previous",
                disabled=st.session_state[page_key] == 1,
                on_click=change_evidence_page, args=(page_key, -1),
            )
        with selector:
            st.number_input(
                text("Evidence map page", "صفحة خريطة الأدلة"),
                min_value=1, max_value=page_count, step=1, key=page_key,
                help=text(
                    "Navigation only. Both tabs show the same page of up to 25 criteria. "
                    "Search covers the entire review, not just this page.",
                    "للتنقل فقط. تعرض علامتا التبويب الصفحة نفسها بحد أقصى 25 معياراً. "
                    "يشمل البحث المراجعة كاملة وليس هذه الصفحة فقط.",
                ),
            )
        with following:
            st.button(
                text("Next page", "الصفحة التالية"),
                key=f"{page_key}_next",
                disabled=st.session_state[page_key] == page_count,
                on_click=change_evidence_page, args=(page_key, 1),
            )
    page = st.session_state[page_key]
    start = (page - 1) * EVIDENCE_PAGE_SIZE
    return matches[start:start + EVIDENCE_PAGE_SIZE], page, page_count


def criterion_display_label(result: dict) -> str:
    """Surface supplied P/M/D codes, retaining internal identity and source text."""
    codes = list(dict.fromkeys(re.findall(
        r"(?<!\w)[PMD][1-9]\d*(?!\w)", result["criterion_description"], flags=re.IGNORECASE,
    )))
    return " / ".join(codes) + " · " + result["criterion_id"] if codes else result["criterion_id"]


def render_results(
    results: list[dict], download_key: str, guidance_language: str | None = None,
    *, export_data=None,
) -> None:
    if not valid_results(results):
        return
    payload_json = json.dumps(results, ensure_ascii=False, indent=2)
    st.divider()
    st.subheader(text("Smart Evidence Map", "خريطة الأدلة الذكية"), icon=":material/account_tree:")
    is_mock = any(result["evidence_status"] == "mock_only" for result in results)
    if is_mock:
        mock_notice()
    else:
        st.warning(text(
            "AI EVIDENCE REVIEW — Gemini suggestions, not official assessment or grades. "
            "Quotations were checked against extracted page text, not for substantive correctness. "
            "A teacher must verify all findings. Original criteria and quotations remain unchanged.",
            "مراجعة أدلة بالذكاء الاصطناعي — اقتراحات Gemini وليست تقييماً رسمياً أو درجات. "
            "تم التحقق من مطابقة الاقتباسات لنص الصفحات المستخرج لا من صحة الاستنتاجات. "
            "يجب على المعلم التحقق من جميع النتائج. تبقى المعايير الأصلية والاقتباسات دون تغيير.",
        ))
        labels = {"en": "English", "ar": "العربية"}
        language_label = labels.get(guidance_language, text("Not recorded", "غير مسجّلة"))
        st.caption(text("AI guidance language: ", "لغة إرشادات الذكاء الاصطناعي: ") + language_label)
        selected = "ar" if st.session_state.get("language") == "العربية" else "en"
        if guidance_language != selected:
            st.info(text(
                "Existing guidance keeps its recorded language. Switching the interface language sends no "
                "request and does not translate results. In Student, explicitly analyze again for English guidance.",
                "تحتفظ الإرشادات الحالية بلغتها المسجّلة. تغيير لغة الواجهة لا يرسل طلباً ولا يترجم النتائج. "
                "في واجهة الطالب، اطلب التحليل مجدداً صراحةً للحصول على إرشادات عربية.",
            ))
    counts: dict[str, int] = {}
    for result in results:
        counts[result["evidence_status"]] = counts.get(result["evidence_status"], 0) + 1
    unable = sum(counts.get(s, 0) for s in UNASSESSED)
    hidden = is_mock
    na = text("Not assessed", "لم يُقيَّم")
    na_detail = text("No review has been performed", "لم تُجرَ أي مراجعة")

    def assessed(key: str) -> str:
        return "—" if hidden else str(counts.get(key, 0))

    cards = [
        (text("Total criteria", "إجمالي المعايير"), str(len(results)),
         text("In supplied order", "حسب ترتيب الإدخال"), "navy"),
        (text("Evidence found", "وُجدت أدلة"), assessed("evidence_found"),
         na_detail if hidden else text("Reported by payload", "وفق بيانات المراجعة"), "found"),
        (text("Partial evidence", "أدلة جزئية"), assessed("partial"),
         na_detail if hidden else text("Reported by payload", "وفق بيانات المراجعة"), "partial"),
        (text("Missing evidence", "أدلة مفقودة"), assessed("missing"),
         na_detail if hidden else text("Reported by payload", "وفق بيانات المراجعة"), "missing"),
        (text("Unable to assess", "تعذّر التقييم"), str(unable),
         (text("Mock only · not assessed", "تجريبي فقط · لم يُقيَّم") if is_mock else
          text("Could not assess reliably", "تعذرت المراجعة الموثوقة")), "neutral"),
    ]
    cols = st.columns(5, gap="small")
    for col, (label, value, detail, tone) in zip(cols, cards):
        with col:
            tonal_summary_card(label, value, detail, tone)
    if hidden:
        st.caption(text(f"“—” means {na.lower()}: placeholders are never counted as findings.",
                        f"«—» تعني {na}: لا تُحسب البيانات التجريبية كنتائج."))
    st.caption(text(
        "Evidence states are review guidance only, never grades. Unable to assess is not missing evidence.",
        "حالات الأدلة إرشادات للمراجعة فقط وليست درجات. تعذّر التقييم لا يعني غياب الأدلة.",
    ))
    search_key = f"{download_key}_criterion_search"
    include_review_notes = st.checkbox(
        text("Also search evidence and review notes", "ابحث أيضاً في الأدلة وملاحظات المراجعة"),
        value=False,
        key=f"{search_key}_include_review_notes",
        help=text(
            "Includes evidence excerpts, page references, missing requirements and improvement suggestions. "
            "Searches original supplied text, not translated display text.",
            "يشمل مقتطفات الأدلة ومراجع الصفحات والمتطلبات الناقصة واقتراحات التحسين. "
            "يبحث في النص الأصلي المُدخل، وليس في ترجمات العرض.",
        ),
    )
    query = st.text_input(
        text("Search criteria, evidence and review notes", "ابحث في المعايير والأدلة وملاحظات المراجعة")
        if include_review_notes else
        text("Search criteria by description or local ID", "ابحث في المعايير حسب الوصف أو المعرّف المحلي"),
        key=search_key,
        help=text(
            "Matches text in either language, ignoring letter case. Press Enter to apply. "
            "Both tabs use this search; summaries and JSON downloads always include all criteria.",
            "يطابق النص بأي من اللغتين دون تمييز حالة الأحرف. اضغط Enter للتطبيق. "
            "يُطبَّق البحث على علامتي التبويب؛ وتشمل الملخصات وتنزيلات JSON جميع المعايير دائماً.",
        ),
    )
    st.button(
        text("Reset search", "إعادة ضبط البحث"),
        key=f"{search_key}_reset",
        on_click=reset_criterion_search,
        args=(search_key,),
        disabled=not query,
    )
    matches = matching_criteria(results, query, include_review_notes)
    visible_results, page, page_count = evidence_page(
        matches, query, payload_json, download_key, include_review_notes,
    )
    field_labels = search_field_labels()
    matched_label = text("Matched fields", "الحقول المطابقة")

    def match_summary(result: dict) -> str:
        return " · ".join(field_labels[field] for field in matching_fields(result, query, include_review_notes))
    navigation_count = text(
        f"Navigation only: {len(visible_results)} of {len(results)} criteria shown. "
        "Search matches are not evidence coverage or assessment results.",
        f"للتنقل فقط: عرض {len(visible_results)} من {len(results)} من المعايير. "
        "مطابقات البحث ليست تغطية للأدلة أو نتائج تقييم.",
    )
    if page_count > 1:
        start = (page - 1) * EVIDENCE_PAGE_SIZE + 1
        end = start + len(visible_results) - 1
        navigation_count += text(
            f" Page {page} of {page_count} · Match positions {start}–{end} of {len(matches)}. "
            "Original criterion numbers are retained.",
            f" الصفحة {page} من {page_count} · مواضع المطابقات {start}–{end} من {len(matches)}. "
            "تبقى أرقام المعايير الأصلية كما هي.",
        )
    _html(f'<p role="status" aria-live="polite" aria-atomic="true">{escape(navigation_count)}</p>')
    overview, details = st.tabs([
        text("Overview", "نظرة عامة"), text("Criterion details", "تفاصيل المعايير"),
    ])
    with overview:
        headers = [text("Criterion", "المعيار"), text("Description", "الوصف"),
                   text("Supplied evidence status", "حالة الأدلة المُدخلة")]
        if query.strip():
            headers.append(matched_label)
        rows = "".join(
            '<tr><td><bdi class="compass-id" dir="ltr">' + escape(criterion_display_label(r))
            + '</bdi></td><td dir="auto">' + escape(r["criterion_description"]) + "</td><td>"
            + status_pill(r["evidence_status"]) + "</td>"
            + (f'<td dir="auto">{escape(match_summary(r))}</td>' if query.strip() else "")
            + "</tr>"
            for _, r in visible_results
        )
        if visible_results:
            _html('<div class="compass-table-scroll" tabindex="0" role="region" aria-label="'
                  + escape(text("Criteria overview", "نظرة عامة على المعايير")) + '"><table class="compass-table">'
                  "<thead><tr>" + "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
                  + "</tr></thead><tbody>" + rows + "</tbody></table></div>")
        else:
            no_matching_criteria()
    with details:
        st.caption(text("Expand a criterion to inspect every supplied entry.",
                        "وسّع معياراً لاستعراض جميع البنود المُدخلة."))
        if not visible_results:
            no_matching_criteria()
        for index, result in visible_results:
            # Isolate local IDs from the surrounding Arabic expander label.
            title = text(f"Criterion {index}", f"المعيار {index}") + " · \u2066" + criterion_display_label(result) + "\u2069"
            with st.expander(title, expanded=len(visible_results) == 1, icon=":material/rule:"):
                _html(f'<div class="compass-detail-head"><bdi class="compass-id" dir="ltr">'
                      f'{escape(criterion_display_label(result))}</bdi>{status_pill(result["evidence_status"])}</div>')
                if query.strip():
                    st.caption(f"{matched_label}: {match_summary(result)}")
                st.caption(text("Original criterion (verbatim)", "المعيار الأصلي (دون تغيير)"))
                literal(result["criterion_description"])
                from frontend.command_help import render_criterion_help
                render_criterion_help(result["criterion_description"])
                if not is_mock and result["evidence_excerpts"]:
                    st.caption(text(
                        "Excerpt 1 matches page reference 1, and so on; repeated pages are intentional.",
                        "المقتطف الأول يقابل مرجع الصفحة الأول وهكذا؛ تكرار الصفحات مقصود.",
                    ))
                render_entries(text("Evidence excerpts", "مقتطفات الأدلة"), result["evidence_excerpts"],
                             (text("No excerpts supplied. The PDF has not been read in mock mode.",
                                   "لا توجد مقتطفات مُدخلة. لم يُقرأ ملف PDF في الوضع التجريبي.") if is_mock else
                              text("No verified evidence excerpts were returned for this criterion.",
                                   "لم تُرجع مقتطفات أدلة متحققة لهذا المعيار.")),
                            translate=False)
                st.markdown("##### " + text("Page references", "مراجع الصفحات"))
                if result["page_references"]:
                    st.code(", ".join(str(p) for p in result["page_references"]), language=None)
                else:
                    st.caption(text("No page references supplied; no pages assessed in mock mode.",
                                     "لا توجد مراجع صفحات؛ لم تُقيَّم أي صفحات في الوضع التجريبي.") if is_mock else
                               text("No verified page citations for this criterion.",
                                    "لا توجد استشهادات صفحات متحققة لهذا المعيار."))
                render_entries(text("Missing requirements", "المتطلبات الناقصة"),
                               result["missing_requirements"],
                               text("None reported. This is not an official assessment decision.",
                                    "لم يُبلغ عن بنود ناقصة. هذا ليس قرار تقييم رسمياً."), translate=is_mock)
                render_entries(text("Improvement suggestions", "اقتراحات التحسين"),
                               result["improvement_suggestions"],
                               text("No suggestions supplied. Review your teacher's brief manually.",
                                    "لا توجد اقتراحات مُدخلة. راجع موجز المعلم يدوياً."), translate=is_mock)
    st.download_button(
        text("Download mock JSON", "تنزيل JSON التجريبي") if is_mock else
        text("Download AI review JSON (not grades)", "تنزيل مراجعة AI بصيغة JSON (ليست درجات)"),
        export_data if export_data is not None else payload_json,
        file_name="btec-compass-mock-results.json" if is_mock else "btec-compass-ai-evidence-review.json",
        mime="application/json",
        key=download_key,
        icon=":material/download:",
    )
    st.caption(text(
        "Downloads contain all criteria in the original seven-field payload, regardless of search or page. "
        "Display translations do not change the JSON.",
        "يتضمن التنزيل جميع المعايير بالبيانات الأصلية ذات الحقول السبعة بغض النظر عن البحث أو الصفحة. "
        "ترجمات العرض لا تغيّر JSON.",
    ))
