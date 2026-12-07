"""Bounded environment configuration; never expose credential values."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os

from backend.errors import failure


@dataclass(frozen=True)
class ReviewConfig:
    model: str = ""
    max_pdf_bytes: int = 10 * 1024 * 1024
    max_pages: int = 50
    max_input_bytes: int = 120_000
    max_output_tokens: int = 8192
    timeout_ms: int = 60_000
    thinking_level: str = ""
    provider: str = "gemini"


def load_config(*, require_model: bool = False) -> ReviewConfig:
    try:
        defaults = ReviewConfig()
        values = {name: int(os.environ.get("BTEC_" + name.upper(), getattr(defaults, name)))
                  for name in ("max_pdf_bytes", "max_pages", "max_input_bytes",
                               "max_output_tokens", "timeout_ms")}
        if any(value < 1 for value in values.values()):
            raise ValueError()
        # Administrative limits cannot accidentally create unbounded requests.
        ceilings = dict(max_pdf_bytes=20 * 1024 * 1024, max_pages=200,
                        max_input_bytes=500_000, max_output_tokens=32768, timeout_ms=120_000)
        if any(values[key] > ceiling for key, ceiling in ceilings.items()):
            raise ValueError()
        provider = os.environ.get("BTEC_AI_PROVIDER", "gemini").strip().lower()
        if provider not in {"gemini", "openai"}:
            raise ValueError()
        model_variable = "OPENAI_MODEL" if provider == "openai" else "GEMINI_MODEL"
        model = os.environ.get(model_variable, "gpt-6-luna" if provider == "openai" else defaults.model).strip()
        if ((not model and (require_model or model_variable in os.environ))
                or len(model) > 120 or any(c.isspace() for c in model)):
            raise ValueError()
        thinking = os.environ.get("GEMINI_THINKING_LEVEL", "").strip().upper()
        if thinking not in {"", "LOW", "MEDIUM", "HIGH", "XHIGH"}:
            raise ValueError()
        return ReviewConfig(model=model, thinking_level=thinking, provider=provider, **values)
    except (TypeError, ValueError):
        raise failure("config") from None


def configuration_identity() -> str:
    """Opaque session invalidation token, including key rotation, not a shared cache."""
    names = ["GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_THINKING_LEVEL",
             "BTEC_AI_PROVIDER", "OPENAI_MODEL", "AI_INTEGRATIONS_OPENAI_BASE_URL",
             "AI_INTEGRATIONS_OPENAI_API_KEY"] + [
        "BTEC_" + name.upper() for name in ReviewConfig.__dataclass_fields__
        if name not in {"model", "thinking_level"}
    ]
    return sha256(json.dumps([os.environ.get(n, "") for n in names]).encode()).hexdigest()
