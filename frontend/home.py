"""Homepage owned by the Frontend teammate."""
from html import escape
import json

import streamlit as st
import streamlit.components.v1 as components

from frontend.components import logo_svg, retain_inputs, text


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _card(icon: str, title: str, body: str, steps: list[str]) -> None:
    with st.container(border=True, key=f"compass-card-{icon}"):
        st.markdown(f"#### :material/{icon}: {title}")
        st.markdown(body)
        items = "".join(f"<li>{escape(step)}</li>" for step in steps)
        _html(f'<ol class="compass-list">{items}</ol>')


def render() -> None:
    retain_inputs()
    eyebrow = escape(text("Team Zenith · Review preparation", "Team Zenith · تحضير المراجعة"))
    title = escape(text("Know your progress before you submit.", "اعرف مستوى تقدمك قبل التسليم."))
    lead = escape(text(
        "BTEC Compass is a bilingual workspace where students organise the criteria their "
        "teacher supplied, and teachers inspect offline mock or consented Gemini evidence reviews.",
        "BTEC Compass مساحة عمل ثنائية اللغة ينظم فيها الطلاب المعايير التي زودهم بها المعلم، "
        "ويستعرض فيها المعلمون مراجعات تجريبية دون اتصال أو مراجعات أدلة عبر Gemini بموافقة.",
    ))
    mock = escape(text("Offline mock + optional Gemini review", "تجربة دون اتصال + مراجعة Gemini اختيارية"))
    go = escape(text("Open Student or Teacher from the sidebar navigation",
                     "افتح «الطالب» أو «المعلم» من قائمة التنقل الجانبية"))
    _html(
        f'<section class="compass-hero" aria-labelledby="compass-title">'
        f'<div class="compass-hero-brand">{logo_svg(72)}<div>'
        f'<p class="compass-eyebrow">{eyebrow}</p>'
        f'<h1 id="compass-title">BTEC Compass</h1></div></div>'
        f'<p class="compass-tagline">{title}</p>'
        f'<p class="compass-copy">{lead}</p>'
        f'<div class="compass-hero-row"><span class="compass-badge">{mock}</span>'
        f'<span class="compass-hero-hint">{go}</span></div>'
        f'</section>'
    )

    _nav_buttons()

    p, s = st.columns(2, gap="medium")
    with p, st.container(border=True, key="compass-card-problem"):
        st.markdown(f"#### :material/help: {text('The problem', 'المشكلة')}")
        st.markdown(text(
            "Students often submit without knowing which of their teacher's criteria their work "
            "actually addresses, and checklists get lost across documents.",
            "كثيراً ما يسلّم الطلاب دون معرفة أي معايير المعلم يعالجها عملهم فعلاً، "
            "وتضيع قوائم التحقق بين المستندات.",
        ))
    with s, st.container(border=True, key="compass-card-approach"):
        st.markdown(f"#### :material/explore: {text('Our approach', 'الحل المقترح')}")
        st.markdown(text(
            "One ordered checklist built from criteria your teacher supplied, and one shared "
            "evidence format both students and teachers read. Choose offline mock or consented AI review.",
            "قائمة تحقق مرتبة من المعايير التي زودك بها المعلم، وتنسيق أدلة موحد يقرؤه "
            "الطالب والمعلم. اختر التجربة دون اتصال أو مراجعة الذكاء الاصطناعي بموافقة.",
        ))

    st.markdown(f"### {text('How it works', 'كيف يعمل')}")
    flow = [
        ("01", text("Upload", "الرفع"), text("Select your assignment PDF.", "اختر ملف PDF للواجب.")),
        ("02", text("Criteria", "المعايير"), text("Paste your teacher's criteria.", "ألصق معايير معلمك.")),
        ("03", text("Analyze", "التحليل"), text("Choose mock or consented Gemini review.", "اختر تجربة أو مراجعة Gemini بموافقة.")),
        ("04", text("Review", "المراجعة"), text("Read the evidence map and export JSON.", "اقرأ خريطة الأدلة وصدّر JSON.")),
    ]
    _html('<ol class="compass-flow">' + "".join(
        f'<li><span class="n">{n}</span><strong>{escape(h)}</strong><p>{escape(b)}</p></li>'
        for n, h, b in flow) + "</ol>")

    st.markdown(f"### {text('Two workflows, one format', 'مساران بتنسيق واحد')}")
    left, right = st.columns(2, gap="medium")
    with left:
        _card("school", text("Student workspace", "مساحة الطالب"),
              text("Prepare a checklist from criteria your teacher gave you.",
                   "جهّز قائمة تحقق من المعايير التي زودك بها المعلم."),
              [text("Select your PDF and enter the supplied criteria.", "اختر ملف PDF وأدخل المعايير المقدمة."),
                text("Choose offline mock or explicitly consent to Gemini.", "اختر التجربة دون اتصال أو وافق صراحةً على Gemini.")])
        st.caption(text("Sidebar → Navigation → Student", "الشريط الجانبي ← التنقل ← الطالب"))
    with right:
        _card("co_present", text("Teacher workspace", "مساحة المعلم"),
               text("Inspect the evidence review produced in this browser session.",
                    "استعرض مراجعة الأدلة الناتجة في جلسة المتصفح الحالية."),
               [text("Open this session's review or load the developer mock fixture.", "افتح مراجعة الجلسة أو حمّل نموذج المطور التجريبي."),
               text("There is no cross-user submission system yet.", "لا يوجد نظام لتبادل التسليمات بين المستخدمين بعد.")])
        st.caption(text("Sidebar → Navigation → Teacher", "الشريط الجانبي ← التنقل ← المعلم"))
    st.caption(text("On a narrow screen, open the sidebar from the arrow in the top corner.",
                    "على الشاشات الضيقة، افتح الشريط الجانبي من السهم في الزاوية العلوية."))

    st.markdown(f"### {text('Before you start', 'قبل أن تبدأ')}")
    a, b, c = st.columns(3, gap="medium")
    facts = [
        (a, "lock", text("Session-only privacy", "خصوصية على مستوى الجلسة"),
          text("Uploads are not saved to disk. Real mode sends extracted text and criteria to Gemini only with consent.",
               "لا تُحفظ الملفات على القرص. يرسل الوضع الحقيقي النص المستخرج والمعايير إلى Gemini بموافقة فقط.")),
        (b, "person_off", text("No accounts", "بلا حسابات"),
         text("There is no sign-in. Student and Teacher are views, not access roles.",
              "لا يوجد تسجيل دخول. الطالب والمعلم واجهتان وليستا صلاحيات وصول.")),
        (c, "translate", text("English and Arabic", "العربية والإنجليزية"),
         text("Switch language from the sidebar; layout direction follows automatically.",
              "بدّل اللغة من الشريط الجانبي وسيتبعها اتجاه الصفحة تلقائياً.")),
    ]
    for col, icon, head, body in facts:
        with col, st.container(border=True, key=f"compass-card-{icon}"):
            st.markdown(f"**:material/{icon}: {head}**")
            st.caption(body)

    st.warning(
        text(
            "**Limitations.** This is review support, not official assessment. Gemini can make mistakes. "
            "Text-only PDFs are supported in real mode; scans and graphics are not. No grades are produced, "
            "no assignment answers are written, and no official BTEC criteria are bundled.",
            "**القيود.** هذه أداة مساعدة للمراجعة وليست تقييماً رسمياً. قد يخطئ Gemini. "
            "يدعم الوضع الحقيقي PDF النصي فقط لا المسح الضوئي والرسومات. لا تُنتج درجات "
            "ولا تُكتب إجابات للواجبات ولا تتضمن معايير BTEC رسمية.",
        ),
        icon=":material/info:",
    )


def _nav_buttons() -> None:
    """Delegates to the existing sidebar radio by clicking its visible label; no new routing."""
    student = text("Student", "الطالب")
    teacher = text("Teacher", "المعلم")
    rtl = st.session_state.get("language") == "العربية"
    labels = {
        "s": escape(text("Open Student workspace", "افتح مساحة الطالب")),
        "t": escape(text("Open Teacher workspace", "افتح مساحة المعلم")),
    }
    arrow = "&larr;" if rtl else "&rarr;"
    fail = json.dumps(text("Navigation shortcut unavailable. Use Sidebar → Navigation instead.",
                           "اختصار التنقل غير متاح. استخدم الشريط الجانبي ← التنقل."))
    markup = f"""<!doctype html><html dir="{'rtl' if rtl else 'ltr'}"><head><style>
body{{margin:0;direction:{'rtl' if rtl else 'ltr'};text-align:start;font-family:"Tajawal","Cairo","Segoe UI","Noto Sans Arabic","Noto Sans",Tahoma,system-ui,sans-serif;background:transparent}}
.r{{display:flex;flex-wrap:wrap;gap:12px;padding:4px 2px}}
button{{flex:1 1 220px;min-height:48px;border-radius:12px;font-size:16px;font-weight:600;font-family:inherit;cursor:pointer;
padding:10px 18px;transition:background-color .15s,border-color .15s}}
.p{{background:#0F766E;color:#FFFFFF;border:1px solid #0F766E}}.p:hover{{background:#115E59}}
.s{{background:#FFFFFF;color:#0F172A;border:1px solid #64748B}}.s:hover{{border-color:#0D9488;background:#F0FDFA}}
button:focus-visible{{outline:3px solid #0D9488;outline-offset:2px}}
#m{{color:#9A3412;font-size:14px;margin:6px 2px 0;min-height:1em}}
</style></head><body><div class="r">
<button class="p" type="button" data-target="{escape(student, quote=True)}">{labels["s"]} {arrow}</button>
<button class="s" type="button" data-target="{escape(teacher, quote=True)}">{labels["t"]} {arrow}</button>
</div><p id="m" role="status" aria-live="polite"></p><script>
const FAIL={fail};
document.querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{{
 try{{const d=window.parent.document;
  const opts=d.querySelectorAll('[data-testid="stSidebar"] [data-testid="stRadioOption"], [data-testid="stSidebar"] label');
  for(const o of opts){{if(o.textContent.trim()===b.dataset.target){{
    const l=o.closest("label")||o;l.click();return;}}}}
  throw new Error("nf");
 }}catch(e){{document.getElementById("m").textContent=FAIL;}}
}}));
</script></body></html>"""
    if hasattr(st, "iframe"):
        st.iframe(markup, height="content",
                  alt=text("Workspace navigation shortcuts", "اختصارات التنقل إلى مساحات العمل"))
    else:
        components.html(markup, height=160)
