"""ASGI entrypoint for `uvicorn main:app --host 0.0.0.0 --port 8000`.

`python3 app.py` is the primary entrypoint (Gradio's port, 7860); this module
exposes the same FastAPI application so the plain uvicorn command works too.
"""

from app.main import app

__all__ = ["app"]
