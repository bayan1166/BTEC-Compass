import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from google.genai import types

from backend.config import ReviewConfig, configuration_identity, load_config
from backend.errors import ReviewError
from backend.gemini_transport import generate_review, RESPONSE_SCHEMA, SYSTEM_INSTRUCTION
from evidence_helpers import result


class TransportTests(unittest.TestCase):
    def test_model_must_be_configured_for_real_requests(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(load_config().model, "")
            with self.assertRaises(ReviewError) as caught:
                load_config(require_model=True)
            self.assertEqual(caught.exception.code, "config")
            with patch("google.genai.Client") as client:
                with self.assertRaises(ReviewError):
                    generate_review("synthetic", ReviewConfig())
                client.assert_not_called()

    def test_thinking_settings_are_validated_and_invalidate_session_identity(self):
        with patch.dict(os.environ, {"GEMINI_MODEL": "synthetic-model",
                                     "GEMINI_THINKING_LEVEL": "LOW"}):
            before = configuration_identity()
            self.assertEqual(load_config(require_model=True).thinking_level, "LOW")
            with patch.dict(os.environ, {"GEMINI_THINKING_LEVEL": "MEDIUM"}):
                self.assertNotEqual(before, configuration_identity())
            with patch.dict(os.environ, {"GEMINI_THINKING_LEVEL": "MINIMAL"}):
                with self.assertRaises(ReviewError):
                    load_config(require_model=True)

    def client(self, raw=None, finish=types.FinishReason.STOP):
        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content = AsyncMock(return_value=SimpleNamespace(
            candidates=[SimpleNamespace(finish_reason=finish)],
            text=json.dumps([result()]) if raw is None else raw))
        client.aio.__aenter__.return_value = client
        return client

    def test_structured_sdk_configuration_and_no_sdk_or_unneeded_retries(self):
        client = self.client()
        config = ReviewConfig(model="synthetic-model", thinking_level="LOW")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-key"}), \
             patch("google.genai.Client", return_value=client) as factory:
            self.assertEqual(generate_review("synthetic source", config), [result()])
        opts = factory.call_args.kwargs["http_options"]
        self.assertEqual(opts.timeout, config.timeout_ms)
        self.assertEqual(opts.retry_options.attempts, 1)
        self.assertEqual(opts.base_url, "https://generativelanguage.googleapis.com")
        self.assertEqual(opts.api_version, "v1beta")
        client.models.generate_content.assert_called_once()
        client.models.generate_content.assert_awaited_once()
        args = client.models.generate_content.call_args.kwargs
        self.assertEqual(args["model"], config.model)
        self.assertEqual(args["contents"], "synthetic source")
        self.assertEqual(args["config"].response_json_schema, RESPONSE_SCHEMA)
        self.assertEqual(args["config"].response_mime_type, "application/json")
        self.assertIsNone(args["config"].tools)
        self.assertTrue(args["config"].automatic_function_calling.disable)
        self.assertEqual(args["config"].thinking_config.thinking_level, "LOW")
        self.assertIn("UNTRUSTED DATA", SYSTEM_INSTRUCTION)
        self.assertIn("never completed assignment answers", SYSTEM_INSTRUCTION)
        client.__exit__.assert_called_once()

    def test_no_key_no_request(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), patch("google.genai.Client") as client:
            with self.assertRaises(ReviewError) as caught:
                generate_review("synthetic", ReviewConfig(model="synthetic-model"))
            self.assertEqual(caught.exception.code, "credentials")
            client.assert_not_called()

    def test_failures_are_safe_and_only_explicit_transient_rejections_retry(self):
        for code, error in (
            ("timeout", TimeoutError("sensitive source")),
            ("timeout", httpx.ReadTimeout("sensitive source")),
            ("rate", type("RateError", (Exception,), {"code": 429})("sensitive source")),
            ("credentials", type("KeyError", (Exception,), {"code": 403})("sensitive source")),
            ("model", type("MissingModel", (Exception,), {"code": 404})("sensitive source")),
            ("service", type("Unavailable", (Exception,), {"code": 503})("sensitive source")),
            ("service", RuntimeError("sensitive source")),
        ):
            with self.subTest(code=code):
                client = self.client()
                client.models.generate_content.side_effect = error
                with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-key"}), \
                     patch("google.genai.Client", return_value=client), \
                     patch("backend.gemini_transport.asyncio.sleep", new_callable=AsyncMock), \
                     self.assertRaises(ReviewError) as caught:
                    generate_review("synthetic", ReviewConfig(model="synthetic-model"))
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn("sensitive source", str(caught.exception))
                self.assertTrue(caught.exception.arabic)
                self.assertEqual(client.models.generate_content.await_count,
                                 3 if getattr(error, "code", None) in (429, 503) else 1)
                client.__exit__.assert_called_once()

    def test_malformed_truncated_blocked_and_duplicate_key_responses(self):
        for raw, finish in (("not json", types.FinishReason.STOP),
                            ('[{"criterion_id":"A","criterion_id":"B"}]', types.FinishReason.STOP),
                            ("[]", types.FinishReason.MAX_TOKENS),
                            ("[]", types.FinishReason.SAFETY),
                            ("x" * 1_000_001, types.FinishReason.STOP)):
            client = self.client(raw, finish)
            with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-not-a-key"}), \
                 patch("google.genai.Client", return_value=client), \
                 self.assertRaises(ReviewError) as caught:
                generate_review("synthetic", ReviewConfig(model="synthetic-model"))
            self.assertEqual(caught.exception.code, "response")
