"""Run the resource check in a clean process, unaffected by other AppTest tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from check_upload_memory import (
    MIB, WriteGuard, check_growth, near_limit_pdf, PDF_UPLOAD_LIMIT_BYTES,
)


ROOT = Path(__file__).resolve().parents[1]


class UploadMemoryTests(unittest.TestCase):
    def test_fixture_is_a_real_pdf_with_unique_near_limit_bytes(self):
        import pymupdf

        first = near_limit_pdf(0)
        second = near_limit_pdf(1)
        self.assertEqual(len(first), PDF_UPLOAD_LIMIT_BYTES)
        self.assertEqual(len(second), PDF_UPLOAD_LIMIT_BYTES - 1)
        self.assertNotEqual(first[:100], second[:100])
        for data in (first, second):
            with pymupdf.open(stream=data, filetype="pdf") as document:
                self.assertEqual(document.page_count, 1)
                self.assertFalse(document.is_repaired)

    def test_write_guard_blocks_write_modes_and_os_open_flags(self):
        guard = WriteGuard()
        guard.active = True
        for mode, flags in (("wb", 0), ("a", 0), ("r+", 0), (None, os.O_WRONLY)):
            with self.subTest(mode=mode, flags=flags):
                with self.assertRaisesRegex(AssertionError, "Filesystem write"):
                    guard.audit("open", ("not-created.pdf", mode, flags))
        guard.audit("open", ("read-only.pdf", "rb", os.O_RDONLY))
        self.assertEqual(len(guard.attempts), 4)

    def test_fixed_budgets_reject_rss_growth_and_slow_python_drift(self):
        with self.assertRaisesRegex(AssertionError, "rss retained growth"):
            check_growth(
                {"traced": 0, "rss": 0},
                [{"traced": 0, "rss": 49 * MIB}] * 8,
            )
        with self.assertRaisesRegex(AssertionError, "traced sustained drift"):
            check_growth(
                {"traced": 0, "rss": 0},
                [{"traced": 0, "rss": 0}] * 4
                + [{"traced": 3 * MIB, "rss": 0}] * 4,
            )

    def test_sustained_upload_churn_stays_bounded(self):
        process = subprocess.run(
            [sys.executable, str(ROOT / "tests/check_upload_memory.py")],
            cwd=ROOT, capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        report = json.loads(process.stdout)
        self.assertEqual(report["sessions"], 2)
        self.assertGreaterEqual(report["measured_cycles"], 8)
        self.assertEqual(report["write_attempts"], [])

    def test_memory_check_rejects_retained_raw_upload_bytes(self):
        process = subprocess.run(
            [sys.executable, str(ROOT / "tests/check_upload_memory.py"), "--inject-leak"],
            cwd=ROOT, capture_output=True, text=True, timeout=180,
        )
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("traced retained growth exceeds budget", process.stderr)


if __name__ == "__main__":
    unittest.main()
