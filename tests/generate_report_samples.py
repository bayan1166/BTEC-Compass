"""Generate fictional, ignored PDF/PNG samples for manual visual inspection."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf

from backend.pdf_report import generate_pdf
from report_fixtures import DATE, sample


def main():
    output = Path("generated-artifacts/pdf-reports")
    output.mkdir(parents=True, exist_ok=True)
    for name, language, count in (("english", "en", 2), ("arabic", "ar", 2), ("long", "en", 8)):
        rows = sample(language, count)
        if name == "long":
            rows[1]["evidence_excerpts"] = [
                "Fictional long quotation for layout inspection only. " * 180 + "END_OF_LONG_QUOTATION"
            ]
            rows[3]["criterion_description"] = "LONG_UNBROKEN_TOKEN_" + "W" * 800
        title = ("عيّنة بصرية خيالية — ليست مراجعة حقيقية" if language == "ar"
                 else "Fictional visual sample — not a real review")
        note = ("ملاحظة معلم خيالية لاختبار الفصل البصري؛ ليست ملاحظة عن طالب حقيقي."
                if language == "ar" else
                "Fictional returned teacher feedback for layout testing; no real student or teacher data.")
        data = generate_pdf(rows, title=title, reviewed_at=DATE, mode="real",
                            language=language, guidance_language=language,
                            feedback=[{"text": note, "returned_at": DATE}])
        (output / f"{name}.pdf").write_bytes(data)
        with pymupdf.open(stream=data, filetype="pdf") as document:
            selected = {0, len(document)-1}
            if name == "long":
                selected.add(len(document)//2)
            for index in sorted(selected):
                document[index].get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3)).save(
                    output / f"{name}-page-{index+1}.png")
            print(f"{name}: {len(document)} pages, {len(data)} bytes; rendered {len(selected)} inspection images")


if __name__ == "__main__":
    main()
