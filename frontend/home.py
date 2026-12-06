"""Homepage owned by the Frontend teammate."""
from html import escape

import streamlit as st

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
        "BTEC Compass is a bilingual workspace where learners privately prepare evidence reviews "
        "against the criteria their teacher supplied, then choose which saved reviews to share "
        "with their linked teachers for separate written feedback.",
        "BTEC Compass مساحة عمل ثنائية اللغة يحضّر فيها المتعلمون مراجعات الأدلة بخصوصية "
        "وفق المعايير التي زودهم بها المعلم، ثم يختارون المراجعات المحفوظة التي يشاركونها "
        "مع معلميهم المرتبطين للحصول على ملاحظات مكتوبة منفصلة.",
    ))
    badge = escape(text("Private by default · Shared by choice", "خاص افتراضياً · مشاركة باختيارك"))
    go = escape(text("Sign in with Google from the sidebar to open your dashboard",
                     "سجّل الدخول عبر Google من الشريط الجانبي لفتح لوحتك"))
    _html(
        f'<section class="compass-hero" aria-labelledby="compass-title">'
        f'<div class="compass-hero-brand">{logo_svg(72)}<div>'
        f'<p class="compass-eyebrow">{eyebrow}</p>'
        f'<h1 id="compass-title">BTEC Compass</h1></div></div>'
        f'<p class="compass-tagline">{title}</p>'
        f'<p class="compass-copy">{lead}</p>'
        f'<div class="compass-hero-row"><span class="compass-badge">{badge}</span>'
        f'<span class="compass-hero-hint">{go}</span></div>'
        f'</section>'
    )
    st.caption(text(
        "To begin, use Sign in in the sidebar. After signing in, your dashboard and role-appropriate "
        "pages appear in the sidebar navigation.",
        "للبدء، استخدم «تسجيل الدخول» في الشريط الجانبي. بعد تسجيل الدخول تظهر لوحتك "
        "والصفحات المناسبة لدورك في قائمة التنقل الجانبية.",
    ))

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
            "evidence format both learners and teachers read. Learners stay in control of what is shared.",
            "قائمة تحقق مرتبة من المعايير التي زودك بها المعلم، وتنسيق أدلة موحد يقرؤه "
            "المتعلم والمعلم. ويبقى المتعلم متحكماً فيما يشاركه.",
        ))

    st.markdown(f"### {text('How it works', 'كيف يعمل')}")
    flow = [
        ("01", text("Sign in", "تسجيل الدخول"),
         text("Use Google hosted sign-in from the sidebar.", "استخدم تسجيل الدخول المستضاف من Google عبر الشريط الجانبي.")),
        ("02", text("Prepare", "التحضير"),
         text("Select your PDF, paste your teacher's criteria and choose mock or consented Gemini review.",
              "اختر ملف PDF وألصق معايير معلمك واختر التجربة أو مراجعة Gemini بموافقة.")),
        ("03", text("Save", "الحفظ"),
         text("Save the review privately, as a separate choice from Gemini consent.",
              "احفظ المراجعة بخصوصية، كخيار منفصل عن الموافقة على Gemini.")),
        ("04", text("Share", "المشاركة"),
         text("Share selected saved reviews with a linked teacher and read their feedback.",
              "شارك مراجعات محفوظة مختارة مع معلم مرتبط واقرأ ملاحظاته.")),
    ]
    _html('<ol class="compass-flow">' + "".join(
        f'<li><span class="n">{n}</span><strong>{escape(h)}</strong><p>{escape(b)}</p></li>'
        for n, h, b in flow) + "</ol>")

    st.markdown(f"### {text('Two roles, one format', 'دوران بتنسيق واحد')}")
    left, right = st.columns(2, gap="medium")
    with left:
        _card("school", text("Learner workspace", "مساحة المتعلم"),
              text("Prepare and keep your own evidence reviews privately.",
                   "حضّر مراجعات أدلتك واحتفظ بها بخصوصية."),
              [text("Saving a review is separate from consenting to Gemini analysis.",
                    "حفظ المراجعة منفصل عن الموافقة على تحليل Gemini."),
               text("Nothing is visible to a teacher until you explicitly share a saved review.",
                    "لا يظهر شيء للمعلم حتى تشارك مراجعة محفوظة صراحةً.")])
    with right:
        _card("co_present", text("Teacher workspace", "مساحة المعلم"),
              text("Read reviews that linked learners have chosen to share.",
                   "اطّلع على المراجعات التي اختار المتعلمون المرتبطون مشاركتها."),
              [text("Teacher links are set up by the operator, not by learners or teachers.",
                    "يُنشئ مشغّل المنصة روابط المعلمين، لا المتعلمون ولا المعلمون."),
               text("Teachers return separate written feedback, never grades.",
                    "يقدّم المعلمون ملاحظات مكتوبة منفصلة، ولا يضعون درجات أبداً.")])
    st.caption(text("On a narrow screen, open the sidebar from the arrow in the top corner.",
                    "على الشاشات الضيقة، افتح الشريط الجانبي من السهم في الزاوية العلوية."))

    st.markdown(f"### {text('Privacy and security', 'الخصوصية والأمان')}")
    a, b, c = st.columns(3, gap="medium")
    facts = [
        (a, "lock", text("What is stored", "ما الذي يُحفظ"),
         text("Uploaded PDFs and full extracted text are not stored. A saved review keeps the criteria and "
              "evidence map, including short quotations, which a teacher sees only after you share.",
              "لا تُحفظ ملفات PDF المرفوعة ولا النص المستخرج كاملاً. تحتفظ المراجعة المحفوظة بالمعايير "
              "وخريطة الأدلة بما فيها اقتباسات قصيرة، ولا يراها المعلم إلا بعد مشاركتك.")),
        (b, "verified_user", text("Google hosted sign-in", "تسجيل دخول مستضاف من Google"),
         text("Accounts use Google's hosted sign-in; BTEC Compass never sees your password. "
              "Your role decides which pages you can open.",
              "تستخدم الحسابات تسجيل الدخول المستضاف من Google، ولا يطّلع BTEC Compass على كلمة مرورك. "
              "ويحدد دورك الصفحات التي يمكنك فتحها.")),
        (c, "translate", text("English and Arabic", "العربية والإنجليزية"),
         text("Switch language from the sidebar; layout direction follows automatically.",
              "بدّل اللغة من الشريط الجانبي وسيتبعها اتجاه الصفحة تلقائياً.")),
    ]
    for col, icon, head, body in facts:
        with col, st.container(border=True, key=f"compass-card-{icon}"):
            st.markdown(f"**:material/{icon}: {head}**")
            st.caption(body)

    st.info(text(
        "AI review results and teacher feedback are kept as separate records. Feedback never edits or "
        "replaces the saved AI review, and a saved review is not changed after it is shared.",
        "تُحفظ نتائج مراجعة الذكاء الاصطناعي وملاحظات المعلم كسجلين منفصلين. لا تعدّل الملاحظات "
        "مراجعة الذكاء الاصطناعي المحفوظة ولا تستبدلها، ولا تتغير المراجعة المحفوظة بعد مشاركتها.",
    ), icon=":material/shield:")

    st.warning(
        text(
            "**Limitations.** This is review support, not official assessment. Gemini can make mistakes, and "
            "extracted text and criteria are sent to Gemini only with your consent. Text-only PDFs are supported "
            "in real mode; scans and graphics are not. No grades are produced, no assignment answers are written, "
            "and no official BTEC criteria are bundled.",
            "**القيود.** هذه أداة مساعدة للمراجعة وليست تقييماً رسمياً. قد يخطئ Gemini، ولا يُرسل النص "
            "المستخرج والمعايير إليه إلا بموافقتك. يدعم الوضع الحقيقي PDF النصي فقط لا المسح الضوئي "
            "والرسومات. لا تُنتج درجات ولا تُكتب إجابات للواجبات ولا تتضمن معايير BTEC رسمية.",
        ),
        icon=":material/info:",
    )
