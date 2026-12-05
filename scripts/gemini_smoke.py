"""Opt-in, synthetic-only live check. Never imported or run by the test suite."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.errors import ReviewError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consent-send-synthetic-text", action="store_true",
                        help="Consent to send the fixed synthetic example to Google Gemini; may incur charges.")
    args = parser.parse_args()
    if not args.consent_send_synthetic_text:
        parser.error("No request sent. Explicit synthetic-text consent flag is required.")
    criteria = [{"criterion_id": "SYNTHETIC-001",
                 "criterion_description": "Identify how the example checks the quality of evidence."}]
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((40, 60), "This synthetic example checks evidence by comparing two independent sources.")
        data = document.tobytes()
    try:
        with real_analysis(data, criteria, consent=True):
            results = analyze_assignment(data, criteria)
    except ReviewError as error:
        print(f"Live synthetic check failed ({error.code}): {error.english}")
        return 1
    print(f"Live synthetic check accepted {len(results)} verified criterion result(s). Not an assessment accuracy test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
