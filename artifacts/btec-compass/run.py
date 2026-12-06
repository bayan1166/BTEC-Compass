"""Launch the root Streamlit app through the registered web service."""
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
os.chdir(root)
sys.path.insert(0, str(root))
from backend.oidc_config import prepare

prepare(root)
# Import only after supported secrets-file configuration has been bridged.
from streamlit.web import cli
sys.argv = [
    "streamlit", "run", str(root / "app.py"),
    "--server.address", "0.0.0.0",
    "--server.port", os.environ.get("PORT", "8000"),
    "--server.headless", "true",
    "--browser.gatherUsageStats", "false",
]
raise SystemExit(cli.main())
