"""Failure metadata must never disclose credentials or student content."""
from types import SimpleNamespace
import os
import unittest
from unittest.mock import AsyncMock, patch

from backend.safe_diagnostics import database_failure, provider_failure
from backend.config import ReviewConfig
from backend.gemini_transport import generate_review
from backend.workflow_db import WorkflowError


class SafeDiagnosticsTests(unittest.TestCase):
    def test_database_guard_failure_is_not_misreported_as_a_provider_failure(self):
        original = WorkflowError("unavailable")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-real-key"}):
            with patch("backend.gemini_transport._generate",
                       new=AsyncMock(side_effect=original)):
                with patch("backend.gemini_transport.provider_failure") as diagnostic:
                    with self.assertRaises(WorkflowError) as caught:
                        generate_review("synthetic diagnostic only", ReviewConfig(model="synthetic-model"))
        self.assertIs(caught.exception, original)
        diagnostic.assert_not_called()

    def test_provider_records_only_allowlisted_metadata(self):
        exc = SimpleNamespace(
            code=400, response_json={"error": {
                "status": "INVALID_ARGUMENT",
                "message": "private-student-content secret-key-value",
                "details": [{"reason": "API_KEY_INVALID", "metadata": {
                    "secret": "secret-key-value",
                }}],
            }},
        )
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            provider_failure(exc)
        output = "\n".join(captured.output)
        self.assertIn("http_status=400", output)
        self.assertIn("reason=API_KEY_INVALID", output)
        self.assertNotIn("private-student-content", output)
        self.assertNotIn("secret-key-value", output)

    def test_transient_provider_status_is_preserved(self):
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            provider_failure(SimpleNamespace(code=503, response_json={
                "error": {"status": "UNAVAILABLE"},
            }))
        self.assertIn("http_status=503 provider_status=UNAVAILABLE", captured.output[0])

    def test_unknown_provider_fields_cannot_be_logged(self):
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            provider_failure(SimpleNamespace(
                code="secret-key-value",
                response_json={"error": {"status": "private-student-content",
                                          "details": [{"reason": ["private-student-content"]}]}},
            ))
        self.assertIn("http_status=None provider_status=UNSPECIFIED reason=UNSPECIFIED",
                      captured.output[0])

    def test_database_records_sqlstate_not_exception_text(self):
        class UndefinedTable(Exception):
            sqlstate = "42P01"
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            database_failure(UndefinedTable("postgresql://secret-key-value private-student-content"),
                             configured=True)
        output = captured.output[0]
        self.assertIn("configured=True sqlstate=42P01 category=UndefinedTable", output)
        self.assertNotIn("secret-key-value", output)
        self.assertNotIn("private-student-content", output)

    def test_missing_database_url_is_reported_without_a_value(self):
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            database_failure(configured=False)
        self.assertIn("configured=False", captured.output[0])

    def test_connection_failure_is_classified_without_disclosing_details(self):
        class OperationalError(Exception):
            sqlstate = None
        with self.assertLogs("btec.diagnostics", "WARNING") as captured:
            database_failure(OperationalError(
                "password authentication failed postgresql://secret-key-value private-student-content"),
                configured=True)
        output = captured.output[0]
        self.assertIn("reason=AUTHENTICATION_FAILED", output)
        self.assertNotIn("secret-key-value", output)
        self.assertNotIn("private-student-content", output)


if __name__ == "__main__":
    unittest.main()
