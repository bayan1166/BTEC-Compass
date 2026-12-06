"""Offline, file-backed QA fixtures with a deliberately mocked provider."""
import hashlib
import json
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import patch

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.errors import ReviewError
from backend.pdf_parser import parse_pdf
from shared.schemas import validate_results
from backend.evidence_mapper import map_evidence


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "data" / "synthetic_qa_cases.json").read_text(encoding="utf-8"))


class SyntheticQAFixtureTests(unittest.TestCase):
    def test_manifest_and_fixture_hashes(self):
        self.assertIn("SYNTHETIC DEVELOPER QA DATA ONLY", MANIFEST["notice"])
        self.assertEqual(
            {case["scenario"] for case in MANIFEST["cases"]},
            {
                "complete", "partial", "missing", "irrelevant",
                "prompt_injection", "invalid_empty", "invalid_corrupted",
            },
        )
        for case in MANIFEST["cases"]:
            with self.subTest(case=case["id"]):
                content = (ROOT / "tests" / case["fixture"]).read_bytes()
                self.assertEqual(hashlib.sha256(content).hexdigest(), case["sha256"])

    def test_valid_assignment_fixtures_with_mocked_responses(self):
        valid_cases = [case for case in MANIFEST["cases"] if "expected_result" in case]
        self.assertEqual(len(valid_cases), 6)
        for case in valid_cases:
            with self.subTest(case=case["id"]):
                pdf_bytes = (ROOT / "tests" / case["fixture"]).read_bytes()
                criteria = [case["criterion"]]
                pages = parse_pdf(pdf_bytes)
                self.assertEqual(len(pages), case["page_count"])
                self.assertEqual([page["page_number"] for page in pages],
                                 list(range(1, case["page_count"] + 1)))

                expected = case["expected_result"]
                validate_results([expected])
                self.assertEqual(expected["criterion_id"], case["criterion"]["criterion_id"])
                self.assertEqual(len(expected["evidence_excerpts"]),
                                 len(expected["page_references"]))
                for excerpt, page_number in zip(
                    expected["evidence_excerpts"], expected["page_references"]
                ):
                    self.assertIn(excerpt, pages[page_number - 1]["text"])
                self.assertEqual(map_evidence(pages, criteria, [expected]), [expected])

                with patch.dict(os.environ, {"GEMINI_MODEL": "synthetic-model"}), \
                     patch("backend.ai_analyzer.generate_review",
                           return_value=[expected]) as mocked_provider, \
                     patch.object(socket.socket, "connect",
                                  side_effect=AssertionError("network access forbidden")), \
                     patch("socket.create_connection",
                           side_effect=AssertionError("network access forbidden")):
                    with real_analysis(
                        pdf_bytes, criteria, consent=True,
                        guidance_language=case["language"],
                    ):
                        results = analyze_assignment(pdf_bytes, criteria)
                    self.assertEqual(results, [expected])
                    mocked_provider.assert_called_once()
                    request = json.loads(mocked_provider.call_args.args[0])
                    self.assertEqual(request["criteria"], criteria)
                    self.assertEqual(request["source_pages"], pages)
                    self.assertEqual(request["preferred_guidance_language"], case["language"])

    def test_empty_and_corrupted_file_expectations_are_safe(self):
        invalid_cases = [
            case for case in MANIFEST["cases"] if "expected_error" in case
        ]
        self.assertEqual(len(invalid_cases), 2)
        for case in invalid_cases:
            with self.subTest(case=case["id"]):
                content = (ROOT / "tests" / case["fixture"]).read_bytes()
                expected = case["expected_error"]
                with self.assertRaises(ReviewError) as caught:
                    parse_pdf(content)
                self.assertEqual(caught.exception.code, expected["code"])
                self.assertEqual(caught.exception.english, expected["english"])
                self.assertEqual(caught.exception.arabic, expected["arabic"])
                self.assertNotIn("Traceback", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
