"""Measure renderer work, not browser paint: python tests/benchmark_evidence_map.py."""
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def large_review(size: int) -> list[dict]:
    return [
        {
            "criterion_id": f"USER-{index:04d}",
            "criterion_description": f"Criterion {index}: تحليل الأدلة and supporting explanation.",
            "evidence_status": "mock_only",
            "evidence_excerpts": [f"Literal supporting excerpt {index}."] * 3,
            "page_references": [index],
            "missing_requirements": ["Not reviewed; requirements have not been determined."],
            "improvement_suggestions": ["Manually compare your evidence with the supplied brief."],
        }
        for index in range(1, size + 1)
    ]


def measure(size: int, repeats: int = 3) -> dict:
    script = f"""
import streamlit as st
from frontend.components import render_results
st.session_state["language"] = "English"
render_results({large_review(size)!r}, "benchmark_download")
"""
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception, app.exception
    times = []
    for _ in range(repeats):
        start = perf_counter()
        app.run()
        times.append(perf_counter() - start)
        assert not app.exception, app.exception
    return {
        "criteria": size,
        "median_rerun_seconds": round(median(times), 4),
        "detail_expanders": len(app.expander),
        "overview_rows": sum(m.value.count("<tr><td>") for m in app.tabs[0].markdown),
        "markdown_bytes": sum(len(m.value.encode("utf-8")) for m in app.markdown),
    }


if __name__ == "__main__":
    print(json.dumps([measure(size) for size in (300, 600, 900)], indent=2))
