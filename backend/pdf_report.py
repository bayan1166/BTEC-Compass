"""In-memory Unicode/RTL PDF rendering with bundled MuPDF shaping and fonts."""
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import unicodedata

import pymupdf

from backend.pdf_layout import CSS, report_html, translated
from backend.pdf_runtime import serialized_pdf
from shared.schemas import validate_results

MAX_REPORT_BYTES = 3_000_000
MAX_HTML_BYTES = 5_000_000
MAX_REPORT_PAGES = 250
FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "fonts"


class ReportError(Exception):
    """Safe public error; never attach source text or lower-level details."""


@serialized_pdf
def generate_pdf(payload, *, title, reviewed_at, mode, guidance_language="en",
                 language="en", feedback=None, date_kind="saved"):
    feedback = [] if feedback is None else feedback
    try:
        validate_results(payload)
        if (language not in ("en", "ar") or guidance_language not in ("en", "ar")
                or mode not in ("mock", "real") or date_kind not in ("saved", "current")
                or not isinstance(title, str) or not 1 <= len(title.strip()) <= 200
                or (reviewed_at is not None and
                    (not isinstance(reviewed_at, datetime) or reviewed_at.tzinfo is None))
                or not isinstance(feedback, list)
                or any(not isinstance(f, dict) or set(f) != {"text", "returned_at"}
                       or not isinstance(f["text"], str) or not f["text"].strip()
                       or not isinstance(f["returned_at"], datetime) or f["returned_at"].tzinfo is None
                       for f in feedback)
                or (mode == "mock") != all(r["evidence_status"] == "mock_only" for r in payload)
                or (mode == "real" and any(r["evidence_status"] == "mock_only" for r in payload))):
            raise ValueError()
        size = len(json.dumps([payload, title, [f["text"] for f in feedback]],
                              ensure_ascii=False).encode())
        if size > MAX_REPORT_BYTES:
            raise ReportError("Report is too large. Use the complete JSON export instead.")
        markup = report_html(payload, title, reviewed_at, mode, guidance_language,
                             language, feedback, date_kind)
        if len(markup.encode()) > MAX_HTML_BYTES:
            raise ReportError("Report is too large. Use the complete JSON export instead.")
        buffer = BytesIO()
        # Explicit bundled fonts avoid corrupt Arabic ToUnicode mappings in
        # MuPDF's implicit fallback fonts. No OS fonts or downloads are needed.
        fonts = pymupdf.Archive(str(FONT_PATH))
        story = pymupdf.Story(markup, user_css=CSS, archive=fonts)
        writer = pymupdf.DocumentWriter(buffer)
        try:
            for _ in range(MAX_REPORT_PAGES):
                more, filled = story.place(
                    pymupdf.Rect(42, 68, 553, 782),
                    flags=pymupdf.mupdf.FZ_PLACE_STORY_FLAG_NO_OVERFLOW,
                )
                if more == pymupdf.mupdf.FZ_PLACE_STORY_RETURN_OVERFLOW_WIDTH:
                    raise ReportError("Text cannot fit safely. Use the complete JSON export instead.")
                device = writer.begin_page(pymupdf.Rect(0, 0, 595, 842))
                story.draw(device)
                writer.end_page()
                if more == pymupdf.mupdf.FZ_PLACE_STORY_RETURN_ALL_FITTED:
                    break
            else:
                raise ReportError("Report exceeds the page limit. Use the complete JSON export instead.")
        finally:
            writer.close()
        with pymupdf.open(stream=buffer.getvalue(), filetype="pdf") as document:
            for number, page in enumerate(document, 1):
                page.draw_circle((45, 30), 12, color=(.05, .58, .53), fill=(.06, .13, .22))
                shape = page.new_shape()
                shape.draw_polyline([(45, 20), (40, 34), (50, 34), (45, 20)])
                shape.finish(color=(.18, .83, .75), fill=(.18, .83, .75))
                shape.commit()
                page.insert_text((66, 29), "BTEC Compass", fontsize=14, fontname="hebo", color=(.06, .13, .22))
                page.insert_text((66, 43), "Team Zenith", fontsize=9, color=(.05, .49, .46))
                page.draw_line((42, 54), (553, 54), color=(.05, .58, .53), width=1)
                page.draw_line((42, 793), (553, 793), color=(.78, .84, .87), width=.5)
                footer = translated(language, f"Page {number} of {len(document)}",
                                    f"الصفحة {number} من {len(document)}")
                page.insert_htmlbox(pymupdf.Rect(42, 798, 553, 828),
                                    f'<p class="footer {"rtl" if language == "ar" else "ltr"}">{footer}</p>',
                                    css=CSS, archive=fonts)
            # Fail closed if a future layout/font change silently clips the tail.
            text = unicodedata.normalize("NFKC", "".join(p.get_text() for p in document))
            compact = "".join(text.replace("\u200b", "").split())
            end = translated(language, "Endofreport", "نهايةالتقرير")
            if end not in compact:
                raise ReportError("Incomplete PDF layout. Use the complete JSON export instead.")
            document.set_metadata({"title": "BTEC Compass evidence review", "author": "Team Zenith",
                                   "creator": "BTEC Compass", "subject": "Educational guidance, not a grade"})
            document.subset_fonts()
            return document.tobytes(garbage=4, deflate=True)
    except ReportError:
        raise
    except Exception:
        raise ReportError("PDF report could not be generated. Use the JSON export or retry.") from None
