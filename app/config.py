"""Environment-driven configuration.

Every value has a working development default so a fresh clone boots with no
``.env`` file at all.  Values that are security shaped (the session secret)
carry a clearly-labelled development fallback instead of crashing at import.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
TEMPLATES_DIR = BASE_DIR / "templates"

#: Where the SQLite file lives.  Relative to the project root by default.
DATABASE_PATH = Path(os.getenv("READSCORE_DB_PATH", str(BASE_DIR / "readscore.db")))

#: Secret used to derive the stored hash of a session token.  The literal is a
#: development fallback only - set SESSION_SECRET in production.
SESSION_SECRET = os.getenv("SESSION_SECRET", "cenius-dev-4f8a1c6d92b7e350")
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "readscore_session")
SESSION_TTL_HOURS = 12

#: Only sent over TLS when the deployment terminates HTTPS.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"}

#: Gradio is served from this mount point; "/" redirects here once signed in.
GRADIO_MOUNT_PATH = "/app"

MIN_WORDS = 40
MAX_CHARS = 20_000
DEFAULT_LONG_SENTENCE_WORDS = 20
LONG_SENTENCE_MIN = 10
LONG_SENTENCE_MAX = 45

#: The Gradio runner probes 7860; PORT always wins when the platform sets one.
DEFAULT_PORT = 7860
#: A second, best-effort listener so the documented uvicorn command and this
#: entrypoint are interchangeable.  Set READSCORE_EXTRA_PORT="" to disable.
EXTRA_PORT = os.getenv("READSCORE_EXTRA_PORT", "8000")

LOGIN_RATE_LIMIT_ATTEMPTS = 8
LOGIN_RATE_LIMIT_WINDOW_SECONDS = 60


def _port_from_env(name: str, default: int) -> int:
    """Parse a port from the environment, falling back on anything odd."""
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if 0 < value < 65_536 else default


def server_port() -> int:
    return _port_from_env("PORT", DEFAULT_PORT)
