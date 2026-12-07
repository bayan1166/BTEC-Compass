"""Fresh-process upload churn check; see docs/upload-memory-regression.md."""
from __future__ import annotations

import argparse
import gc
import json
import os
from pathlib import Path
from statistics import median
import sys
import tracemalloc
import weakref
from unittest.mock import patch

# AppTest writes its harness script before the write guard is enabled. Neither
# application code nor this check needs to write assignment bytes to disk.
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit
from streamlit.testing.v1 import AppTest

from frontend.student import PDF_UPLOAD_LIMIT_BYTES

MIB = 1024 * 1024
WARMUP_CYCLES = 3
DEFAULT_CYCLES = 8
TRACE_BUDGET = 4 * MIB
TRACE_DRIFT_BUDGET = 2 * MIB
RSS_BUDGET = 48 * MIB
RSS_DRIFT_BUDGET = 32 * MIB
APP = """
import streamlit as st
from frontend.student import render
from ui_harness import renderer_identity
st.session_state["language"] = "English"
with renderer_identity():
    render()
"""


def near_limit_pdf(serial: int) -> bytes:
    """A valid one-page PDF, padded with a unique comment, entirely in RAM."""
    content = b"BT /F1 10 Tf 10 50 Td (Synthetic readable upload memory test.) Tj ET\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 100] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    # Reserve enough room for objects/xref; alternate exactly-at-limit and
    # one-byte-below-limit payloads. No shared large fixture hides retention.
    target = PDF_UPLOAD_LIMIT_BYTES - serial % 2
    data = bytearray(b"%PDF-1.4\n%" + f"upload-{serial:08d}:".encode())
    data.extend(b"x" * (target - 1024 - len(data)))
    data.extend(b"\n")
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(data)
    count = len(objects) + 1
    data.extend(f"xref\n0 {count}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(
        f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    # Whitespace after EOF is legal and leaves xref offsets unchanged.
    data.extend(b"\n" * (target - len(data)))
    assert len(data) == target
    return bytes(data)


class WriteGuard:
    """Audit hooks cover builtins.open, io.open and os.open, including threads."""

    def __init__(self):
        self.active = False
        self.attempts: list[str] = []

    def audit(self, event, args):
        if self.active and event == "open":
            path, mode, flags = args
            if (
                isinstance(mode, str) and any(char in mode for char in "wax+")
            ) or (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
                self.attempts.append(str(path))
                raise AssertionError(f"Filesystem write during upload churn: {path}")


def current_rss() -> int:
    """Current resident pages on Linux, not the monotonic ru_maxrss high-water."""
    return int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")


def sample() -> dict[str, int]:
    gc.collect()
    return {"traced": tracemalloc.get_traced_memory()[0], "rss": current_rss()}


def check_growth(baseline: dict, samples: list[dict]) -> dict:
    """Fixed budgets: increasing cycle count never increases the allowed leak."""
    result = {}
    for metric, budget, drift_budget in (
        ("traced", TRACE_BUDGET, TRACE_DRIFT_BUDGET),
        ("rss", RSS_BUDGET, RSS_DRIFT_BUDGET),
    ):
        values = [point[metric] for point in samples]
        growth = max(values) - baseline[metric]
        drift = median(values[-3:]) - median(values[:3])
        result[metric] = {
            "baseline_bytes": baseline[metric],
            "max_growth_bytes": growth,
            "late_minus_early_median_bytes": drift,
            "growth_budget_bytes": budget,
            "drift_budget_bytes": drift_budget,
        }
        assert growth <= budget, f"{metric} retained growth exceeds budget: {result[metric]}"
        assert drift <= drift_budget, f"{metric} sustained drift exceeds budget: {result[metric]}"
    return result


def mock_analyzer(pdf_bytes, criteria):
    """Exercise review state, not AI/network/PDF extraction/render performance."""
    assert PDF_UPLOAD_LIMIT_BYTES - 1 <= len(pdf_bytes) <= PDF_UPLOAD_LIMIT_BYTES
    return [
        {
            **criterion,
            "evidence_status": "mock_only",
            "evidence_excerpts": [],
            "page_references": [],
            "missing_requirements": ["Not assessed."],
            "improvement_suggestions": ["Compare with the supplied brief."],
        }
        for criterion in criteria
    ]


def healthy(app):
    assert not app.exception, [item.message for item in app.exception]
    assert not app.error, [item.value for item in app.error]


def upload_key(app) -> str:
    return app.get("file_uploader")[0].key


def selected(app):
    return app.session_state[upload_key(app)]


def generate(app):
    next(button for button in app.button if button.proto.type == "primary").click().run()
    healthy(app)
    assert len(app.session_state["review_results"]) == 1


def attach(app, serial: int, discarded: list):
    previous = selected(app)
    if previous is not None:
        discarded.append(weakref.ref(previous))
    del previous
    app.get("file_uploader")[0].set_value(
        (f"assignment-{serial}.pdf", near_limit_pdf(serial), "application/pdf")
    ).run()
    healthy(app)
    assert selected(app).size == PDF_UPLOAD_LIMIT_BYTES - serial % 2
    assert "review_results" not in app.session_state
    assert "review_input" not in app.session_state


def assert_released(refs: list):
    gc.collect()
    assert all(ref() is None for ref in refs), "Discarded UploadedFile still retained"
    refs.clear()


def cycle(apps: list, number: int):
    discarded = []
    points = {}
    for index, app in enumerate(apps):
        app.text_area(key="criteria_input").set_value(f"Session {index} criterion").run()
        attach(app, number * 10 + index, discarded)
        generate(app)
    # Replacement must release the original, invalidate its review and preserve
    # criteria. Do not retain widget trees, bytes or mock call histories here.
    for index, app in enumerate(apps):
        attach(app, number * 10 + index + 2, discarded)
        assert app.text_area(key="criteria_input").value == f"Session {index} criterion"
        generate(app)
    assert_released(discarded)
    points["replacement"] = sample()
    for index, app in enumerate(apps):
        discarded.append(weakref.ref(selected(app)))
        app.get("file_uploader")[0].clear().run()
        healthy(app)
        assert selected(app) is None
        assert "review_results" not in app.session_state
        assert "review_input" not in app.session_state
        assert app.text_area(key="criteria_input").value == f"Session {index} criterion"
        if index == 0:
            assert selected(apps[1]) is not None
            assert "review_results" in apps[1].session_state
        # Streamlit keeps the previous widget value in _old_state for one
        # rerun. Allow that bounded lifecycle, without clearing internals.
        app.run()
        healthy(app)
    assert_released(discarded)
    points["removal"] = sample()
    for index, app in enumerate(apps):
        attach(app, number * 10 + index + 4, discarded)
        generate(app)
    peer_id = selected(apps[1]).file_id
    for index, app in enumerate(apps):
        old_key = upload_key(app)
        discarded.append(weakref.ref(selected(app)))
        app.button(key="request_session_reset").click().run()
        app.button(key="confirm_session_reset").click().run()
        healthy(app)
        assert old_key not in app.session_state
        assert upload_key(app) != old_key
        assert selected(app) is None
        assert app.text_area(key="criteria_input").value == ""
        for key in ("review_results", "review_input", "session_reset_pending"):
            assert key not in app.session_state
        if index == 0:
            assert selected(apps[1]).file_id == peer_id
            assert apps[1].text_area(key="criteria_input").value == "Session 1 criterion"
            assert "review_results" in apps[1].session_state
    assert_released(discarded)
    points["reset"] = sample()
    return points


def run(cycles: int, inject_leak: bool = False) -> dict:
    assert cycles >= DEFAULT_CYCLES, f"Use at least {DEFAULT_CYCLES} measured cycles"
    guard = WriteGuard()
    sys.addaudithook(guard.audit)
    tracemalloc.start(1)
    # Create harness scripts before blocking writes. Independent session state,
    # same process; AppTest uses a fresh upload manager on each rerun.
    apps = [AppTest.from_string(APP, default_timeout=30).run() for _ in range(2)]
    leaked_bytes = []
    try:
        with patch("frontend.student.analyze_assignment", new=mock_analyzer):
            guard.active = True
            for number in range(WARMUP_CYCLES):
                baseline = cycle(apps, number)
            samples = {phase: [] for phase in baseline}
            for number in range(WARMUP_CYCLES, WARMUP_CYCLES + cycles):
                points = cycle(apps, number)
                if inject_leak:
                    # Negative control: keep raw bytes, not UploadedFile objects,
                    # so only the allocation/memory assertions can catch it.
                    leaked_bytes.append(near_limit_pdf(number))
                    points["reset"] = sample()
                for phase in samples:
                    samples[phase].append(points[phase])
            assert not guard.attempts, f"Write attempts were swallowed: {guard.attempts}"
            measurements = {
                phase: check_growth(baseline[phase], values)
                for phase, values in samples.items()
            }
            return {
                "streamlit": streamlit.__version__,
                "sessions": len(apps),
                "warmup_cycles": WARMUP_CYCLES,
                "measured_cycles": cycles,
                "uploads_per_cycle": 6,
                "pdf_size_bytes": [PDF_UPLOAD_LIMIT_BYTES - 1, PDF_UPLOAD_LIMIT_BYTES],
                "write_attempts": guard.attempts,
                "measurements": measurements,
                "samples": samples,
            }
    finally:
        guard.active = False
        tracemalloc.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=DEFAULT_CYCLES)
    parser.add_argument("--inject-leak", action="store_true", help="Negative control; must fail")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions are required; do not use python -O")
    print(json.dumps(run(args.cycles, args.inject_leak), indent=2))
