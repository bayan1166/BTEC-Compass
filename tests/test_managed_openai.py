"""No-network coverage of managed OpenAI and pre-transaction pool health checks."""
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx
from openai import AsyncOpenAI as SDKClient

from backend.analysis_runtime import observe_analysis
from backend.config import ReviewConfig, configuration_identity, load_config
from backend.errors import ReviewError
from backend.gemini_transport import generate_review
from backend.openai_transport import SCHEMA
from backend import workflow_db


ROW = {
    "criterion_id": "DEMO1", "criterion_description": "Synthetic criterion.",
    "evidence_status": "not_reviewed", "evidence_excerpts": [], "page_references": [],
    "missing_requirements": ["Synthetic test."],
    "improvement_suggestions": ["Check your own evidence."],
}


class ManagedOpenAITests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "BTEC_AI_PROVIDER": "openai", "OPENAI_MODEL": "gpt-6-luna",
            "AI_INTEGRATIONS_OPENAI_API_KEY": "synthetic-only",
            "AI_INTEGRATIONS_OPENAI_BASE_URL": "https://synthetic.invalid/v1",
        })
        env.start()
        self.addCleanup(env.stop)
        self.requests = []

    def invoke(self, raw=None, status=200, finish="stop", observer=None):
        raw = json.dumps({"results": [ROW]}) if raw is None else raw

        def handler(request):
            self.requests.append(json.loads(request.content))
            if status != 200:
                return httpx.Response(status, json={"error": {"message": "private text"}},
                                      headers={"Retry-After": "120"})
            return httpx.Response(200, json={
                "id": "synthetic", "object": "chat.completion", "created": 0,
                "model": "gpt-6-luna",
                "choices": [{"index": 0, "finish_reason": finish,
                             "message": {"role": "assistant", "content": raw}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
            })

        def client(**kwargs):
            self.assertEqual(kwargs["max_retries"], 0)
            kwargs["http_client"] = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            return SDKClient(**kwargs)

        with patch("backend.openai_transport.AsyncOpenAI", side_effect=client), \
                observe_analysis(observer or (lambda *args, **kwargs: None)):
            return generate_review("synthetic data", load_config(require_model=True))

    def test_structured_request_and_unchanged_seven_fields(self):
        self.assertEqual(self.invoke(), [ROW])
        request = self.requests[0]
        self.assertEqual(request["model"], "gpt-6-luna")
        self.assertFalse(request["store"])
        self.assertEqual(request["max_completion_tokens"], 8192)
        self.assertNotIn("temperature", request)
        self.assertTrue(request["response_format"]["json_schema"]["strict"])
        self.assertEqual(request["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual(set(ROW), set(SCHEMA["properties"]["results"]["items"]["required"]))

    def test_config_and_consent_identity_bind_managed_provider(self):
        self.assertEqual(load_config().provider, "openai")
        old = configuration_identity()
        with patch.dict(os.environ, {"OPENAI_MODEL": "other-explicit-model"}):
            self.assertNotEqual(old, configuration_identity())
        with patch.dict(os.environ, {"AI_INTEGRATIONS_OPENAI_BASE_URL": "https://other.invalid/v1"}):
            self.assertNotEqual(old, configuration_identity())

    def test_duplicate_json_is_not_accepted(self):
        with self.assertRaises(ReviewError) as result:
            self.invoke('{"results":[],"results":[]}')
        self.assertEqual(result.exception.code, "response")
        self.assertEqual(len(self.requests), 1)

    def test_truncated_output_not_replayed(self):
        with self.assertRaises(ReviewError) as result:
            self.invoke(finish="length")
        self.assertEqual(result.exception.code, "response")
        self.assertEqual(len(self.requests), 1)

    def test_long_cooldown_not_retried(self):
        with self.assertRaises(ReviewError) as result:
            self.invoke(status=429)
        self.assertEqual(result.exception.code, "rate")
        self.assertEqual(len(self.requests), 1)

    def test_missing_managed_configuration_never_uses_personal_or_gemini_key(self):
        with patch.dict(os.environ, {"AI_INTEGRATIONS_OPENAI_BASE_URL": ""}), \
                self.assertRaises(ReviewError) as result:
            self.invoke()
        self.assertEqual(result.exception.code, "credentials")
        self.assertFalse(self.requests)

    def test_live_guard_failure_preserved_before_transmission(self):
        def guard(name, **metrics):
            if name == "request":
                raise workflow_db.WorkflowError("unavailable")
        with self.assertRaises(workflow_db.WorkflowError):
            self.invoke(observer=guard)
        self.assertFalse(self.requests)

    def test_database_health_check_enabled_without_transaction_replay(self):
        workflow_db.pool.cache_clear()
        self.addCleanup(workflow_db.pool.cache_clear)
        callback = workflow_db.ConnectionPool.check_connection
        with patch.dict(os.environ, {"DATABASE_URL": "synthetic-only"}), \
                patch.object(workflow_db, "ConnectionPool") as factory, \
                patch.object(workflow_db.atexit, "register"):
            factory.check_connection = callback
            workflow_db.pool()
        self.assertIs(factory.call_args.kwargs["check"], callback)
        self.assertEqual(factory.call_args.kwargs["timeout"], 5)

    def test_bilingual_managed_disclosure_and_explicit_consent(self):
        from evidence_helpers import result
        from test_real_workflow import prepared, generate, UI_CRITERION
        for language in ("English", "العربية"):
            with self.subTest(language=language), \
                    patch("backend.ai_analyzer.generate_review", return_value=[result(UI_CRITERION)]) as provider:
                app = prepared(language)
                self.assertFalse(app.exception)
                disclosure = "\n".join(item.value for item in app.info)
                self.assertIn("OpenAI", disclosure)
                self.assertIn("Replit", disclosure)
                self.assertNotIn("Google Gemini", disclosure)
                self.assertFalse(app.checkbox(key="analysis_consent").value)
                generate(app)
                provider.assert_not_called()
                app.checkbox(key="analysis_consent").check().run()
                generate(app)
                provider.assert_called_once()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["review_results"], [result(UI_CRITERION)])
                with patch.dict(os.environ, {"OPENAI_MODEL": "changed-explicit-model"}):
                    app.run()
                self.assertFalse(app.checkbox(key="analysis_consent").value)
                self.assertNotIn("review_results", app.session_state)


if __name__ == "__main__":
    unittest.main()
