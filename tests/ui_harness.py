"""Only for isolated existing analysis/renderer tests, not auth verification.

The real protected dashboards and service authorization are exercised separately
in test_secure_workflow. No test mode or bypass is present in application code.
"""
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def renderer_identity():
    with patch("backend.identity.current_access", return_value=(None, {"role": "student"})), \
         patch("frontend.student.checked_bytes", side_effect=lambda access, body: body), \
         patch("frontend.history.save_current"):
        yield
