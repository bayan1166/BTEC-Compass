"""Stateless managed OpenAI transport; the public seven-field contract is unchanged."""
import asyncio
import json
import os
from time import monotonic, perf_counter

import httpx
from openai import AsyncOpenAI

from backend.analysis_runtime import stage
from backend.errors import ReviewError, failure
from backend.gemini_transport import RESPONSE_SCHEMA, SYSTEM_INSTRUCTION, request_budget, retry_after
from backend.safe_diagnostics import provider_failure
from backend.workflow_db import WorkflowError

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {"results": RESPONSE_SCHEMA}, "required": ["results"],
}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError()
        result[key] = value
    return result


def generate_review(contents, config):
    key = os.environ.get("AI_INTEGRATIONS_OPENAI_API_KEY", "").strip()
    base_url = os.environ.get("AI_INTEGRATIONS_OPENAI_BASE_URL", "").strip()
    if not key or not base_url:
        raise failure("credentials")
    if not config.model:
        raise failure("config")
    # Include the OpenAI-required root-object wrapper in the complete input budget.
    wrapper_bytes = len(json.dumps(SCHEMA).encode()) - len(json.dumps(RESPONSE_SCHEMA).encode())
    if request_budget(contents) + wrapper_bytes > config.max_input_bytes:
        raise failure("limit")
    try:
        response = asyncio.run(_generate(contents, config, key, base_url))
        if len(response.choices) != 1 or response.choices[0].finish_reason != "stop":
            raise failure("response")
        message = response.choices[0].message
        raw = message.content
        if getattr(message, "refusal", None) or not isinstance(raw, str) or len(raw.encode()) > 1_000_000:
            raise failure("response")
        started = perf_counter()
        try:
            decoded = json.loads(raw, object_pairs_hook=_unique)
        except (ValueError, TypeError, RecursionError):
            raise failure("response") from None
        if not isinstance(decoded, dict) or set(decoded) != {"results"}:
            raise failure("response")
        stage("decoded", seconds=perf_counter() - started)
        return decoded["results"]
    except (ReviewError, WorkflowError):
        raise
    except Exception as exc:
        provider_failure(exc, provider="openai")
        code = getattr(exc, "status_code", None)
        cause = exc.__cause__
        safe = ("credentials" if code in (401, 402, 403) else
                "model" if code == 404 else "rate" if code == 429 else
                "timeout" if isinstance(exc, (TimeoutError, httpx.TimeoutException))
                or isinstance(cause, httpx.TimeoutException) or code in (408, 504) else "service")
        error = failure(safe)
        error.retry_after_seconds = retry_after(exc)
        raise error from None


async def _generate(contents, config, key, base_url):
    total = config.timeout_ms / 1000
    deadline = monotonic() + total

    async def timeouts(request):
        remaining = max(0.001, deadline - monotonic())
        request.extensions["timeout"] = dict(
            connect=min(10.0, remaining), read=min(90.0, remaining),
            write=min(10.0, remaining), pool=min(5.0, remaining),
        )

    async with asyncio.timeout(total):
        async with httpx.AsyncClient(event_hooks={"request": [timeouts]}) as transport:
            async with AsyncOpenAI(api_key=key, base_url=base_url, max_retries=0,
                                   http_client=transport) as client:
                for attempt in range(1, 4):
                    # Existing observer rechecks live authorization before every request.
                    stage("request", attempt=attempt)
                    started = perf_counter()
                    try:
                        response = await client.chat.completions.create(
                            model=config.model, store=False, reasoning_effort="none",
                            max_completion_tokens=config.max_output_tokens,
                            response_format={"type": "json_schema", "json_schema": {
                                "name": "evidence_review", "strict": True, "schema": SCHEMA,
                            }},
                            messages=[
                                {"role": "system", "content": SYSTEM_INSTRUCTION},
                                {"role": "user", "content": contents},
                            ],
                        )
                        usage = response.usage
                        metrics = {}
                        for label, field in (("input_tokens", "prompt_tokens"),
                                             ("output_tokens", "completion_tokens")):
                            value = getattr(usage, field, None)
                            if isinstance(value, int):
                                metrics[label] = value
                        stage("provider", seconds=perf_counter() - started, attempt=attempt, **metrics)
                        return response
                    except (ReviewError, WorkflowError):
                        raise
                    except Exception as exc:
                        code = getattr(exc, "status_code", None)
                        stage("provider_error", seconds=perf_counter() - started,
                              attempt=attempt, status=code if isinstance(code, int) else None)
                        pre_send = isinstance(exc.__cause__, (httpx.ConnectError, httpx.ConnectTimeout,
                                                              httpx.PoolTimeout))
                        if attempt == 3 or not (pre_send or code in (429, 503)):
                            raise
                        delay = max(retry_after(exc) or 0.0, float(2 ** (attempt - 1)))
                        if delay + min(5.0, total / 3) >= deadline - monotonic():
                            raise
                        stage("retry", attempt=attempt + 1, delay=delay)
                        await asyncio.sleep(delay)
