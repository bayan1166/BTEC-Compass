"""Generate supported Streamlit auth settings at startup; never log secrets."""
import json
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit
from urllib.request import urlopen

DISCOVERY = "https://accounts.google.com/.well-known/openid-configuration"
ISSUER = "https://accounts.google.com"
FIELDS = ("OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "AUTH_COOKIE_SECRET", "OIDC_REDIRECT_URI")


def settings():
    values = {k: os.environ.get(k, "").strip() for k in FIELDS}
    if not all(values.values()):
        raise ValueError("Google sign-in configuration is incomplete.")
    uri = urlsplit(values["OIDC_REDIRECT_URI"])
    if (uri.scheme != "https" or not uri.hostname or uri.username or uri.password
            or uri.port or uri.path != "/oauth2callback" or uri.query or uri.fragment
            or not values["OIDC_CLIENT_ID"].endswith(".apps.googleusercontent.com")
            or len(values["AUTH_COOKIE_SECRET"]) < 43
            or os.environ.get("OIDC_DISCOVERY_URL", DISCOVERY) != DISCOVERY):
        raise ValueError("Google sign-in configuration is invalid.")
    return {
        "redirect_uri": values["OIDC_REDIRECT_URI"],
        "cookie_secret": values["AUTH_COOKIE_SECRET"],
        "client_id": values["OIDC_CLIENT_ID"],
        "client_secret": values["OIDC_CLIENT_SECRET"],
        "server_metadata_url": DISCOVERY,
    }


def ready():
    try:
        settings()
        return True
    except ValueError:
        return False


def prepare(root: Path):
    """Dedicated, ignored 0600 file. Unconfigured startup removes stale settings."""
    path = root / ".streamlit" / "oidc.generated.toml"
    path.parent.mkdir(mode=0o700, exist_ok=True)
    try:
        auth = settings()
    except ValueError:
        path.unlink(missing_ok=True)
        os.environ["STREAMLIT_SECRETS_FILES"] = str(path)
        return False
    # O_NOFOLLOW prevents writing through a local symlink; replace atomically.
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as file:
        os.fchmod(file.fileno(), stat.S_IRUSR | stat.S_IWUSR)
        file.write("[auth]\n")
        for key, value in auth.items():
            file.write(f"{key} = {json.dumps(value)}\n")
        # No tokens exposed, no refresh tokens, no unnecessary profile/name scope.
        file.write('client_kwargs = { scope = "openid email", prompt = "select_account" }\n')
    temporary.replace(path)
    # Streamlit's CLI uses Click's multiple-value env parser, NOT JSON.
    os.environ["STREAMLIT_SECRETS_FILES"] = str(path)
    return True


def check_discovery():
    """Public metadata only; no credentials or billable generation request."""
    with urlopen(DISCOVERY, timeout=10) as response:
        doc = json.load(response)
    if doc.get("issuer") != ISSUER or not all(
        urlsplit(doc.get(k, "")).scheme == "https"
        for k in ("authorization_endpoint", "token_endpoint", "jwks_uri")
    ):
        raise ValueError("Unexpected discovery document.")
    return True
