"""Focused release checks; all UI data is synthetic and no provider calls are made."""
import os
from pathlib import Path
import tomllib
import unittest
from unittest.mock import patch

from backend.gemini_transport import SYSTEM_INSTRUCTION
import test_real_workflow as workflow

ROOT = Path(__file__).resolve().parents[1]


def contrast(first, second):
    def luminance(color):
        values = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))
    a, b = sorted((luminance(first), luminance(second)))
    return (b + .05) / (a + .05)


class ReleasePresentationTests(unittest.TestCase):
    def test_native_light_theme_matches_brand_and_has_readable_contrast(self):
        with (ROOT / ".streamlit/config.toml").open("rb") as file:
            theme = tomllib.load(file)["theme"]
        self.assertEqual(theme["base"], "light")
        self.assertEqual(theme["backgroundColor"], "#F8FAFC")
        self.assertEqual(theme["secondaryBackgroundColor"], "#FFFFFF")
        self.assertGreaterEqual(contrast(theme["primaryColor"], "#FFFFFF"), 4.5)
        self.assertGreaterEqual(contrast(theme["textColor"], theme["backgroundColor"]), 7)
        for color in ("#64748B", "#0D9488"):
            self.assertGreaterEqual(contrast(color, "#FFFFFF"), 3)

    def test_reflective_prompt_forbids_invented_requirements_without_weakening_integrity(self):
        for phrase in ("Prefer reflective questions", "Do not invent mandatory quantities",
                       "absent from the supplied criterion", "must not affect evidence_status",
                       "never completed assignment answers", "UNTRUSTED DATA",
                       "examine ALL supplied source_pages", "Never translate, paraphrase or rewrite"):
            self.assertIn(phrase, SYSTEM_INSTRUCTION)

    def test_bilingual_neutral_controls_keep_explicit_named_provider_consent(self):
        with patch.dict(os.environ, {"GEMINI_MODEL": "synthetic-model"}), \
             patch("backend.ai_analyzer.generate_review") as provider:
            for language, label in (("English", "Analyze with AI"), ("العربية", "تحليل بالذكاء الاصطناعي")):
                with self.subTest(language=language):
                    app = workflow.prepared(language)
                    self.assertFalse(app.exception)
                    self.assertIn(label, [button.label for button in app.button])
                    self.assertIn("Google Gemini", app.checkbox(key="analysis_consent").label)
                    self.assertFalse(app.checkbox(key="analysis_consent").value)
                    self.assertIn("Google Gemini", "\n".join(item.value for item in app.info))
            provider.assert_not_called()
