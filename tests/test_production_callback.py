"""Production callback isolation checks; no network, database or real credentials."""
import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from backend.oidc_config import prepare


ROOT = Path(__file__).resolve().parents[1]
CALLBACK = "https://btec-compass-foundation.replit.app/oauth2callback"


class ProductionCallbackTests(unittest.TestCase):
    def production_environment(self):
        manifest = ROOT / "artifacts/btec-compass/.replit-artifact/artifact.toml"
        config = tomllib.loads(manifest.read_text())
        return config["services"][0]["production"]["run"]["env"]

    def test_callback_is_scoped_to_production(self):
        environment = self.production_environment()
        self.assertEqual(environment["OIDC_REDIRECT_URI"], CALLBACK)
        shared = tomllib.loads((ROOT / ".replit").read_text())["userenv"]["shared"]
        development = shared["OIDC_REDIRECT_URI"]
        self.assertNotEqual(development, CALLBACK)
        self.assertTrue(development.endswith(".replit.dev/oauth2callback"))
        for inherited in ("GEMINI_API_KEY", "GEMINI_MODEL", "DATABASE_URL",
                          "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "AUTH_COOKIE_SECRET"):
            self.assertNotIn(inherited, environment)

    def test_launcher_override_reaches_generated_auth_configuration(self):
        # Synthetic values only. Never overwrite the running development auth file.
        environment = {
            "OIDC_CLIENT_ID": "synthetic.apps.googleusercontent.com",
            "OIDC_CLIENT_SECRET": "synthetic-not-a-real-secret",
            "AUTH_COOKIE_SECRET": "s" * 64,
            **self.production_environment(),
        }
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, environment, clear=True):
                self.assertTrue(prepare(Path(directory)))
                generated = Path(directory) / ".streamlit/oidc.generated.toml"
                auth = tomllib.loads(generated.read_text())["auth"]
                self.assertEqual(auth["redirect_uri"], CALLBACK)
                self.assertEqual(generated.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
