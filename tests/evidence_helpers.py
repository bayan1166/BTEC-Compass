"""Small synthetic-only fixtures, generated in memory; no external requests."""
import pymupdf

CRITERIA = [
    {"criterion_id": "LOCAL-2", "criterion_description": "Explain the process."},
    {"criterion_id": "أ-١", "criterion_description": "فسّر الأدلة."},
]


def pdf(*texts, encrypted=False, graphic=False, image=False):
    with pymupdf.open() as document:
        for text in texts:
            page = document.new_page()
            if text:
                # Story's bundled Noto fonts support Arabic without OS font dependencies.
                page.insert_htmlbox(pymupdf.Rect(40, 40, 550, 800),
                                    "<div>" + text + "</div>")
            if graphic:
                page.draw_rect(pymupdf.Rect(10, 10, 30, 30))
            if image:
                pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2, 2), False)
                pixmap.clear_with(255)
                page.insert_image(pymupdf.Rect(10, 10, 30, 30), pixmap=pixmap)
        kwargs = dict(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="test", user_pw="test") if encrypted else {}
        return document.tobytes(**kwargs)


def result(criterion=None, state="evidence_found", quotes=None, pages=None):
    return {
        **(criterion or CRITERIA[0]),
        "evidence_status": state,
        "evidence_excerpts": ["A process uses evidence."] if quotes is None and state in {"evidence_found", "partial"} else (quotes or []),
        "page_references": [1] if pages is None and state in {"evidence_found", "partial"} else (pages or []),
        "missing_requirements": [] if state == "evidence_found" else ["Check the required explanation."],
        "improvement_suggestions": ["Compare the explanation with your teacher's brief."],
    }
