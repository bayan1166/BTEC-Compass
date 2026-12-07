"""Synthetic-only recovery, cancellation, consent, isolation and stage checks."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
import os
from time import perf_counter
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import httpx
import pymupdf

from backend.ai_analyzer import analyze_assignment, real_analysis
from backend.analysis_runtime import AnalysisGate, extraction_scope, observe_analysis, stage
from backend.config import ReviewConfig
from backend.errors import ReviewError, failure
from backend.gemini_transport import generate_review, retry_after
from backend.pdf_parser import parse_pdf
from evidence_helpers import pdf, result
import test_gemini_transport
from test_real_workflow import prepared, UI_CRITERION
from test_pdf_upload_limit import generate


def rejected(code, wait=None, details=None):
    error = Exception("private source must never be displayed")
    error.code = code
    error.response = SimpleNamespace(headers=httpx.Headers(
        {} if wait is None else {"Retry-After": str(wait)}))
    error.response_json = {"error": {"details": details or []}}
    return error


def sdk_client(**kwargs):
    return test_gemini_transport.TransportTests().client(**kwargs)


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {
            "GEMINI_API_KEY": "synthetic-not-a-key", "GEMINI_MODEL": "synthetic-model",
        })
        environment.start()
        self.addCleanup(environment.stop)

    def invoke(self, client, config=None):
        with patch("google.genai.Client", return_value=client), \
             patch("backend.gemini_transport.asyncio.sleep", new_callable=AsyncMock) as sleep, \
             patch("backend.gemini_transport.random.uniform", return_value=0.25):
            output = generate_review("synthetic only", config or ReviewConfig(model="synthetic-model"))
        return output, sleep

    def test_connect_failure_recovers_without_sdk_retries(self):
        client = sdk_client()
        response = client.models.generate_content.return_value
        client.models.generate_content.side_effect = [httpx.ConnectTimeout("private"), response]
        output, sleep = self.invoke(client)
        self.assertEqual(output, [result()])
        self.assertEqual(client.models.generate_content.await_count, 2)
        sleep.assert_awaited_once_with(1.25)
        client.aio.__aexit__.assert_awaited_once()

    def test_explicit_rejections_recover_and_respect_retry_after(self):
        for code in (429, 503):
            with self.subTest(code=code):
                client = sdk_client()
                client.models.generate_content.side_effect = [
                    rejected(code, 8), client.models.generate_content.return_value]
                output, sleep = self.invoke(client)
                self.assertEqual(output, [result()])
                sleep.assert_awaited_once_with(8.0)
                self.assertEqual(client.models.generate_content.await_count, 2)

    def test_retry_after_http_date_and_rpc_retry_info(self):
        date = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=30), usegmt=True)
        self.assertGreater(retry_after(rejected(503, date)), 28)
        self.assertEqual(retry_after(rejected(429, details=[
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7.5s"}])), 7.5)
        self.assertIsNone(retry_after(rejected(503, "not a date")))

    def test_large_provider_wait_is_not_shortened_to_fit_deadline(self):
        client = sdk_client()
        client.models.generate_content.side_effect = rejected(429, 120)
        with patch("google.genai.Client", return_value=client), \
             patch("backend.gemini_transport.asyncio.sleep", new_callable=AsyncMock) as sleep, \
             self.assertRaises(ReviewError) as caught:
            generate_review("synthetic", ReviewConfig(model="synthetic-model", timeout_ms=1000))
        self.assertEqual(caught.exception.code, "rate")
        self.assertEqual(caught.exception.retry_after_seconds, 120)
        sleep.assert_not_awaited()
        client.models.generate_content.assert_awaited_once()

    def test_permanent_or_ambiguous_failures_are_never_resent(self):
        errors = [rejected(c) for c in (400, 401, 403, 404, 408, 500, 502, 504)]
        errors += [httpx.ReadTimeout("private"), httpx.WriteTimeout("private"),
                   httpx.ReadError("private"),
                   rejected(429, details=[{"violations": [{"quotaId": "RequestsPerDay"}]}]),
                   rejected(429, details=[{"violations": [{"quotaValue": "0"}]}])]
        for error in errors:
            with self.subTest(error=type(error).__name__, status=getattr(error, "code", None)):
                client = sdk_client()
                client.models.generate_content.side_effect = error
                with self.assertRaises(ReviewError) as caught:
                    self.invoke(client)
                self.assertNotIn("private", str(caught.exception))
                client.models.generate_content.assert_awaited_once()

    def test_transient_exhaustion_has_three_attempts_and_exponential_jitter(self):
        client = sdk_client()
        client.models.generate_content.side_effect = rejected(503)
        with patch("google.genai.Client", return_value=client), \
             patch("backend.gemini_transport.asyncio.sleep", new_callable=AsyncMock) as sleep, \
             patch("backend.gemini_transport.random.uniform", return_value=0.25), \
             self.assertRaises(ReviewError):
            generate_review("synthetic", ReviewConfig(model="synthetic-model"))
        self.assertEqual(client.models.generate_content.await_count, 3)
        self.assertEqual([call.args[0] for call in sleep.await_args_list], [1.25, 2.25])

    def test_overall_deadline_cancels_in_flight_work_without_detached_request(self):
        cancelled = []
        async def stalled(**kwargs):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(True)
        client = sdk_client()
        client.models.generate_content.side_effect = stalled
        started = perf_counter()
        with patch("google.genai.Client", return_value=client), self.assertRaises(ReviewError) as caught:
            generate_review("synthetic", ReviewConfig(model="synthetic-model", timeout_ms=30))
        self.assertEqual(caught.exception.code, "timeout")
        self.assertLess(perf_counter() - started, 2)
        self.assertEqual(cancelled, [True])
        client.models.generate_content.assert_awaited_once()
        client.aio.__aexit__.assert_awaited_once()
        client.__exit__.assert_called_once()

    def test_revocation_during_backoff_stops_before_another_request(self):
        client = sdk_client()
        client.models.generate_content.side_effect = rejected(503)
        def revoke(name, **metrics):
            if name == "retry":
                raise failure("consent")
        with observe_analysis(revoke), self.assertRaises(ReviewError) as caught:
            self.invoke(client)
        self.assertEqual(caught.exception.code, "consent")
        client.models.generate_content.assert_awaited_once()

    def test_stages_measure_real_operations_without_source_or_secret_content(self):
        events = []
        client = sdk_client(raw=json.dumps([result(UI_CRITERION)]))
        data = pdf("A process uses evidence.")
        with extraction_scope(), observe_analysis(lambda name, **m: events.append((name, m))), \
             patch("google.genai.Client", return_value=client), \
             real_analysis(data, [UI_CRITERION], consent=True):
            rows = analyze_assignment(data, [UI_CRITERION])
        self.assertEqual(rows, [result(UI_CRITERION)])
        self.assertEqual([name for name, _ in events],
                         ["extracted", "prepared", "request", "provider", "decoded", "validated"])
        self.assertNotIn("A process uses evidence", json.dumps(events))
        self.assertNotIn("synthetic-not-a-key", json.dumps(events))
        for _, metrics in events:
            if "seconds" in metrics:
                self.assertGreaterEqual(metrics["seconds"], 0)

    def test_extraction_reuse_is_mutation_safe_and_does_not_cross_scope_or_config(self):
        data = pdf("First source.", "Second page.")
        with patch("backend.pdf_parser.pymupdf.open", wraps=pymupdf.open) as opened:
            with extraction_scope():
                first = parse_pdf(data)
                first[0]["text"] = "tampered"
                self.assertEqual(parse_pdf(data)[0]["text"].strip(), "First source.")
                self.assertEqual(opened.call_count, 1)
                with patch.dict(os.environ, {"BTEC_MAX_PAGES": "1"}), self.assertRaises(ReviewError):
                    parse_pdf(data)
            with extraction_scope():
                parse_pdf(data)
            self.assertEqual(opened.call_count, 3)

    def test_context_observers_and_session_gates_are_isolated(self):
        events = []
        with observe_analysis(lambda name, **m: events.append(name)):
            with observe_analysis(lambda name, **m: None):
                stage("private-other-scope")
            stage("own-scope")
        stage("outside")
        self.assertEqual(events, ["own-scope"])
        first, second = AnalysisGate(), AnalysisGate()
        first.acquire()
        with self.assertRaises(ReviewError):
            first.acquire()
        second.acquire()  # Another session is not blocked.
        second.release()
        first.release()
        self.assertTrue(first.completed)
        self.assertFalse(first.locked())

    def test_provider_cooldown_is_enforced_for_manual_retry_and_is_session_local(self):
        first, second = AnalysisGate(), AnalysisGate()
        with patch("backend.analysis_runtime.monotonic", return_value=100):
            first.defer(8)
            with self.assertRaises(ReviewError) as caught:
                first.acquire()
            self.assertEqual(caught.exception.retry_after_seconds, 8)
            second.acquire()
            second.release()
        with patch("backend.analysis_runtime.monotonic", return_value=109):
            first.acquire()
            first.release()

    def test_live_binding_rechecked_after_provider_config_change(self):
        data = pdf("A process uses evidence.")
        def changed(*args):
            os.environ["GEMINI_MODEL"] = "different-synthetic-model"
            return [result(UI_CRITERION)]
        with patch("backend.ai_analyzer.generate_review", side_effect=changed), \
             real_analysis(data, [UI_CRITERION], consent=True), self.assertRaises(ReviewError) as caught:
            analyze_assignment(data, [UI_CRITERION])
        self.assertEqual(caught.exception.code, "consent")

    def test_running_gate_survives_consent_toggle_and_blocks_duplicate_submission(self):
        app = prepared()
        gate = app.session_state["_analysis_gate"]
        gate.acquire()
        try:
            app.checkbox(key="analysis_consent").check().run()
            with patch("backend.ai_analyzer.generate_review") as provider:
                self.assertTrue(next(b for b in app.button if b.proto.type == "primary").disabled)
                app.run()
                provider.assert_not_called()
            app.checkbox(key="analysis_consent").uncheck().run()
            self.assertTrue(gate.locked())
            app.checkbox(key="analysis_consent").check().run()
            with patch("backend.ai_analyzer.generate_review") as provider:
                self.assertTrue(next(b for b in app.button if b.proto.type == "primary").disabled)
                app.run()
                provider.assert_not_called()
        finally:
            gate.release()
        app.run()  # The ended request enables a deliberate retry, not an automatic send.
        with patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
            generate(app)
        provider.assert_called_once()
        self.assertIn("review_results", app.session_state)

    def test_rate_cooldown_keeps_inputs_and_cannot_be_bypassed_by_consent_toggle(self):
        app = prepared()
        app.checkbox(key="analysis_consent").check().run()
        error = failure("rate")
        error.retry_after_seconds = 30
        with patch("backend.ai_analyzer.generate_review", side_effect=error):
            generate(app)
        self.assertTrue(app.checkbox(key="analysis_consent").value)
        self.assertGreater(app.session_state["_analysis_gate"].wait_seconds(), 25)
        app.checkbox(key="analysis_consent").uncheck().run()
        app.checkbox(key="analysis_consent").check().run()
        self.assertTrue(next(b for b in app.button if b.proto.type == "primary").disabled)
        self.assertEqual(app.text_area(key="criteria_input").value, UI_CRITERION["criterion_description"])

    def test_recoverable_failure_keeps_inputs_consent_and_allows_manual_retry(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                app = prepared(language)
                app.checkbox(key="analysis_consent").check().run()
                original = app.session_state["consent_context"]
                with patch("backend.ai_analyzer.generate_review", side_effect=failure("timeout")):
                    generate(app)
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["consent_context"], original)
                self.assertTrue(app.checkbox(key="analysis_consent").value)
                self.assertEqual(app.text_area(key="criteria_input").value, UI_CRITERION["criterion_description"])
                self.assertFalse(app.session_state["_analysis_gate"].locked())
                self.assertNotIn("review_results", app.session_state)
                def recovered(*args):
                    stage("request", attempt=1)
                    stage("provider", seconds=0.1, attempt=1)
                    return [result(UI_CRITERION)]
                with patch("backend.ai_analyzer.generate_review", side_effect=recovered):
                    generate(app)
                self.assertFalse(app.exception)
                self.assertIn("review_results", app.session_state)
                rendered = "\n".join(m.value for m in app.markdown)
                self.assertIn("Waiting for AI review" if language == "English" else "بانتظار مراجعة الذكاء الاصطناعي", rendered)
