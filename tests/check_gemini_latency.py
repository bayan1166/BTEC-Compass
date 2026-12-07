"""Explicit opt-in: three sequential synthetic-only checks; metadata output only."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.analysis_runtime import extraction_scope, observe_analysis
from backend.config import load_config
from backend.errors import ReviewError


def synthetic_pdf(pages):
    with pymupdf.open() as document:
        for text in pages:
            document.new_page().insert_text((72, 72), text)
        return document.tobytes()


def run():
    config = load_config(require_model=True)
    cases = [
        ("one-page-English", "en",
         ["Two practice readings are recorded.\nThe readings are compared to identify differences."],
         ["Explain how the practice readings are compared."]),
        ("three-page-English", "en",
         ["Two practice readings are recorded.",
          "The readings are compared to identify differences.",
          "When readings differ, a third reading checks consistency."],
         ["Explain how practice readings are recorded and compared.",
          "Describe the check used when practice readings differ.",
          "Explain how confidential records are protected."]),
        ("two-page-Arabic-guidance", "ar",
         ["Two practice readings are recorded.",
          "The readings are compared. A third reading checks differences."],
         ["اشرح كيفية تسجيل القراءات التدريبية ومقارنتها.",
          "وضّح كيفية التحقق عند اختلاف القراءات التدريبية."]),
    ]
    report = {"model": config.model, "thinking": config.thinking_level,
              "overall_timeout_ms": config.timeout_ms, "checks": []}
    for name, language, pages, descriptions in cases:
        data = synthetic_pdf(pages)
        criteria = [{"criterion_id": f"SYNTH-{i}", "criterion_description": description}
                    for i, description in enumerate(descriptions, 1)]
        events = []
        started = perf_counter()
        record = {"check": name, "pdf_bytes": len(data), "pages": len(pages),
                  "criteria": len(criteria)}
        try:
            with extraction_scope(), observe_analysis(lambda stage, **m: events.append(dict(stage=stage, **m))), \
                 real_analysis(data, criteria, consent=True, guidance_language=language):
                results = analyze_assignment(data, criteria)
            record.update(success=True, validated_rows=len(results))
        except ReviewError as exc:
            record.update(success=False, error=exc.code)
        record.update(total_seconds=round(perf_counter() - started, 4),
                      attempts=sum(event["stage"] == "request" for event in events),
                      events=events)
        report["checks"].append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(check["success"] for check in report["checks"]) else 1)
