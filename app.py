"""Readscore entrypoint.

    python3 app.py          # 0.0.0.0:7860 (or $PORT)

Serves the Gradio workspace at /app, the sign-in page at /login and the JSON
API under /api from a single uvicorn process.
"""

from __future__ import annotations

import logging
import sys
import threading

import uvicorn

from app import config
from app.main import create_app

logger = logging.getLogger("readscore")

app = create_app()


def _start_secondary_listener(asgi_app, port: int) -> None:
    """Best effort: also answer on the stock FastAPI port.

    The documented uvicorn command uses 8000, this entrypoint defaults to 7860
    (Gradio's port).  Serving both keeps either start command interchangeable
    without changing the primary bind.
    """

    def run() -> None:
        try:
            uvicorn.run(asgi_app, host="0.0.0.0", port=port, log_level="warning")
        except (OSError, SystemExit):
            logger.warning("Secondary listener on port %s unavailable", port)

    thread = threading.Thread(target=run, name="readscore-secondary", daemon=True)
    thread.start()


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    port = config.server_port()
    print(f"Readscore listening on http://0.0.0.0:{port}", flush=True)

    extra = config.EXTRA_PORT.strip()
    if extra.isdigit() and int(extra) != port:
        _start_secondary_listener(app, int(extra))
        print(f"Readscore also answering on http://0.0.0.0:{extra}", flush=True)

    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
