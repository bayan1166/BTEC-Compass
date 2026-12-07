"""Offline mock contract checks using the standard-library test runner.

Install application dependencies first; backend imports include real-mode modules,
but these checks never authorize or invoke real analysis.

Run from the repository root:
    python -m unittest discover -s tests -p 'test_review_contract.py' -v
"""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from backend.ai_analyzer import analyze_assignment
from backend.pdf_parser import PdfValidationError
from pdf_fixtures import valid_pdf
from shared.schemas import RESULT_FIELDS, STATUSES, validate_criteria, validate_results


ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "tests/test_cases.json"
FIXTURE_PATH = ROOT / "data/mock_results.json"
PDF = valid_pdf()  # Mock analysis now requires a genuinely readable PDF too.
FIELDS = {
    "criterion_id", "criterion_description", "evidence_status",
    "evidence_excerpts", "page_references", "missing_requirements",
    "improvement_suggestions",
}
LIST_FIELDS = (
    "evidence_excerpts", "page_references",
    "missing_requirements", "improvement_suggestions",
)


def criteria():
    return [
        {"criterion_id": "TEST-002", "criterion_description": "  Keep this text.  "},
        {"criterion_id": "TEST-001", "criterion_description": "وصف عربي لاختبار الواجهة فقط."},
    ]


class ReviewContractTests(unittest.TestCase):
    def setUp(self):
        # Never write either fixture, even when a check fails.
        self.fixture_bytes = FIXTURE_PATH.read_bytes()
        self.case_bytes = CASES_PATH.read_bytes()
        self.addCleanup(self.assertEqual, self.fixture_bytes, FIXTURE_PATH.read_bytes())
        self.addCleanup(self.assertEqual, self.case_bytes, CASES_PATH.read_bytes())
        self.template = json.loads(self.fixture_bytes)[0]

    def assert_mock_contract(self, results, supplied):
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), len(supplied))
        self.assertIsNone(validate_results(results))
        for result, criterion in zip(results, supplied):
            self.assertEqual(set(result), FIELDS)
            self.assertEqual(result["criterion_id"], criterion["criterion_id"])
            self.assertEqual(result["criterion_description"], criterion["criterion_description"])
            self.assertIsInstance(result["criterion_id"], str)
            self.assertIsInstance(result["criterion_description"], str)
            self.assertEqual(result["evidence_status"], "mock_only")
            self.assertEqual(result["evidence_excerpts"], [])
            self.assertEqual(result["page_references"], [])
            for field in LIST_FIELDS:
                self.assertIsInstance(result[field], list)
                self.assertEqual(result[field], self.template[field])
            for field in ("missing_requirements", "improvement_suggestions"):
                self.assertTrue(all(isinstance(value, str) for value in result[field]))

    def test_all_json_cases(self):
        cases = json.loads(self.case_bytes)["cases"]
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(case=case["id"]):
                inputs = deepcopy(case["input"])
                original = deepcopy(inputs)
                if "pdf_fixture" in inputs:
                    self.assertEqual(inputs["pdf_fixture"], "valid")
                    pdf = valid_pdf()
                else:
                    pdf = inputs["pdf_bytes"].encode("utf-8")
                if "expected_error" in case:
                    self.assertEqual(case["expected_error"], "ValueError")
                    with self.assertRaises(ValueError):
                        analyze_assignment(pdf, inputs["criteria"])
                else:
                    results = analyze_assignment(pdf, inputs["criteria"])
                    self.assert_mock_contract(results, inputs["criteria"])
                    for key, value in case["expected"].items():
                        if key == "result_count":
                            self.assertEqual(len(results), value)
                        else:
                            for result in results:
                                self.assertEqual(result[key], value)
                self.assertEqual(inputs, original)

    def test_literal_contract_fields_and_reserved_statuses(self):
        self.assertEqual(RESULT_FIELDS, FIELDS)
        self.assertEqual(STATUSES, {
            "mock_only", "not_reviewed", "evidence_found", "partial", "missing",
        })
        self.assertIsNone(validate_results(json.loads(self.fixture_bytes)))
        for status in STATUSES:
            with self.subTest(status=status):
                result = deepcopy(self.template)
                result["evidence_status"] = status
                self.assertIsNone(validate_results([result]))

    def test_ids_descriptions_and_order_are_preserved_verbatim(self):
        supplied = criteria()
        original = deepcopy(supplied)
        self.assertIsNone(validate_criteria(supplied))
        self.assert_mock_contract(analyze_assignment(PDF, supplied), supplied)
        self.assertEqual(supplied, original)

    def test_arabic_json_round_trip(self):
        supplied = criteria()
        results = analyze_assignment(PDF, supplied)
        for ensure_ascii in (True, False):
            with self.subTest(ensure_ascii=ensure_ascii):
                encoded = json.dumps(results, ensure_ascii=ensure_ascii).encode("utf-8")
                restored = json.loads(encoded.decode("utf-8"))
                self.assertEqual(restored, results)
                self.assert_mock_contract(restored, supplied)
        self.assertIn(supplied[1]["criterion_description"],
                      json.dumps(results, ensure_ascii=False))

    def test_result_objects_and_nested_lists_are_independent(self):
        supplied = criteria()
        original = deepcopy(supplied)
        first = analyze_assignment(PDF, supplied)
        second = analyze_assignment(PDF, supplied)
        baseline = deepcopy(second)
        for index, result in enumerate(first):
            self.assertIsNot(result, supplied[index])
            self.assertIsNot(result, second[index])
            for field in LIST_FIELDS:
                self.assertIsNot(result[field], first[1 - index][field])
                self.assertIsNot(result[field], second[index][field])
        first[0]["criterion_id"] = "CHANGED"
        for field in LIST_FIELDS:
            first[0][field].append(99 if field == "page_references" else "changed")
        self.assertEqual(first[1], baseline[1])
        self.assertEqual(second, baseline)
        self.assertEqual(supplied, original)
        supplied[1]["criterion_description"] = "Input changed later"
        self.assertEqual(first[1], baseline[1])
        self.assertEqual(analyze_assignment(PDF, original), baseline)

    def test_invalid_pdf_inputs(self):
        for value in (None, "", "%PDF-1.4", bytearray(PDF), 42, [], b"", b" \n", b"plain text"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    analyze_assignment(value, criteria())

    def test_header_only_mock_is_rejected_even_with_leading_whitespace(self):
        for prefix in (b"", b" \n\t"):
            with self.subTest(prefix=prefix), self.assertRaises(PdfValidationError) as error:
                analyze_assignment(prefix + b"%PDF-1.4\nplaceholder", criteria())
            self.assertEqual(error.exception.code, "corrupt")

    def test_invalid_criteria_for_both_entry_points(self):
        valid = criteria()[0]
        invalid = [None, {}, (), "criteria", [], [None], ["criterion"], [{}],
                   [{"criterion_id": "ID"}], [{"criterion_description": "text"}],
                   [dict(valid, extra="not allowed")], [valid, deepcopy(valid)]]
        for field in ("criterion_id", "criterion_description"):
            for value in ("", " \t\n", None, 1, True, [], {}):
                invalid.append([dict(valid, **{field: value})])
        for value in invalid:
            for entry in ("validator", "analyzer"):
                with self.subTest(entry=entry, value=value):
                    before = deepcopy(value)
                    with self.assertRaises(ValueError):
                        if entry == "validator":
                            validate_criteria(value)
                        else:
                            analyze_assignment(PDF, value)
                    self.assertEqual(value, before)

    def test_invalid_result_containers_and_fields(self):
        for value in (None, {}, (), "results", [], [None], ["result"], [{}]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_results(value)
        for field in FIELDS:
            with self.subTest(missing=field):
                result = deepcopy(self.template)
                del result[field]
                with self.assertRaises(ValueError):
                    validate_results([result])
        for extra in ("grade", "answer", "unexpected"):
            with self.subTest(extra=extra):
                with self.assertRaises(ValueError):
                    validate_results([dict(self.template, **{extra: "not allowed"})])

    def test_invalid_result_criteria_and_duplicate_ids(self):
        for field in ("criterion_id", "criterion_description"):
            for value in ("", " \n", None, 5, True, [], {}):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        validate_results([dict(self.template, **{field: value})])
        with self.assertRaises(ValueError):
            validate_results([deepcopy(self.template), deepcopy(self.template)])

    def test_invalid_status_values(self):
        for status in ("", "pass", "MOCK_ONLY", None, 1, True, [], {}):
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    validate_results([dict(self.template, evidence_status=status)])

    def test_string_list_fields_reject_wrong_containers_and_elements(self):
        for field in ("evidence_excerpts", "missing_requirements", "improvement_suggestions"):
            for value in (None, "text", (), {}, 1, [1], [True], [None], [[]], ["ok", {}]):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        validate_results([dict(self.template, **{field: value})])

    def test_page_references_require_positive_non_boolean_integers(self):
        for value in (None, "1", (), {}, 1, [0], [-1], [1.0], ["1"], [True],
                      [False], [None], [[]], [1, 0]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_results([dict(self.template, page_references=value)])
        for value in ([], [1], [3, 1, 3]):
            with self.subTest(valid=value):
                result = dict(self.template, page_references=value)
                before = deepcopy(result)
                self.assertIsNone(validate_results([result]))
                self.assertEqual(result, before)

    def test_validators_do_not_mutate_valid_data(self):
        supplied = criteria()
        results = analyze_assignment(PDF, supplied)
        before = deepcopy((supplied, results))
        validate_criteria(supplied)
        validate_results(results)
        self.assertEqual((supplied, results), before)


if __name__ == "__main__":
    unittest.main()
