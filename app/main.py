"""The FastAPI application: JSON API, sign-in routes and the Gradio workspace.

Everything runs in one process: ``create_app`` wires the API router, the HTML
session routes, the static assets and finally mounts the Gradio Blocks UI at
``/app`` behind the session cookie.
"""

from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager

import gradio as gr
from fastapi import FastAPI, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles

from app import __version__, api, auth, config, db, seed, web

logger = logging.getLogger("readscore")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    # Gradio ships inline bootstrap script/style; both are first-party code only.
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "media-src 'self' data: blob:; "
        "connect-src 'self' ws: wss:; "
        "worker-src 'self' blob:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    ),
}


#: Gradio's stock page preconnects to Google Fonts and pulls iframe-resizer from
#: a CDN.  This app is offline-first, so those tags are stripped before the page
#: reaches the browser - nothing else about the response changes.
REMOTE_ASSET_TAG = re.compile(
    r'<link\b[^>]*href="https?://[^"]*"[^>]*>|<script\b[^>]*src="https?://[^"]*"[^>]*>\s*</script>',
    re.IGNORECASE,
)

MANIFEST = {
    "name": "Readscore Readability Analyzer",
    "short_name": "Readscore",
    "description": "Score English prose with Flesch, Flesch-Kincaid, Gunning Fog and SMOG.",
    "start_url": config.GRADIO_MOUNT_PATH,
    "display": "standalone",
    "background_color": "#f5fbff",
    "theme_color": "#f5fbff",
    "icons": [
        {"src": "/assets/favicon.svg", "sizes": "any", "type": "image/svg+xml"}
    ],
}


TITLE_TAG = "<title>Readscore - Readability Analyzer</title>"

HEAD_INJECTION = (
    TITLE_TAG
    + '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml" />'
    + '<link rel="preload" href="/assets/fonts/inter.woff2" as="font"'
    ' type="font/woff2" crossorigin="anonymous" />'
    + '<link rel="preload" href="/assets/fonts/schibsted-grotesk.woff2" as="font"'
    ' type="font/woff2" crossorigin="anonymous" />'
    + '<meta name="theme-color" content="#f5fbff" />'
)


def strip_remote_assets(markup: str) -> str:
    """Drop offline-hostile tags and make sure the page is titled."""
    cleaned = REMOTE_ASSET_TAG.sub("", markup)
    if "<title>" not in cleaned:
        cleaned = re.sub(r"<head>", "<head>" + HEAD_INJECTION, cleaned, count=1)
    return cleaned


def _apply_security_headers(response):
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


def create_app(*, with_ui: bool = True) -> FastAPI:
    """Build the ASGI app.  ``with_ui=False`` is used by the test suite."""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_db()
        summary = seed.seed()
        logger.info(
            "Readscore ready - database=%s demo_user=%s analyses=%s",
            summary["database"],
            summary["username"],
            summary["total_analyses"],
        )
        yield

    application = FastAPI(
        title="Readscore Readability Analyzer",
        description=(
            "Scores English prose with textstat: Flesch Reading Ease, "
            "Flesch-Kincaid Grade, Gunning Fog and SMOG, with sentence-level "
            "difficulty highlighting and long-sentence suggestions."
        ),
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    @application.middleware("http")
    async def secure_requests(request: Request, call_next):
        path = request.url.path
        workspace_paths = {config.GRADIO_MOUNT_PATH, config.GRADIO_MOUNT_PATH + "/"}
        if path in workspace_paths:
            signed_in = auth.resolve_session(
                request.cookies.get(config.SESSION_COOKIE_NAME)
            )
            if signed_in is None:
                return _apply_security_headers(
                    RedirectResponse(f"/login?next={path}", status_code=307)
                )
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if content_type.startswith("text/html") and hasattr(response, "body_iterator"):
            body = b"".join([chunk async for chunk in response.body_iterator])
            cleaned = strip_remote_assets(body.decode("utf-8", errors="replace"))
            response = Response(
                content=cleaned,
                status_code=response.status_code,
                media_type="text/html",
            )
        return _apply_security_headers(response)

    @application.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s", request.url.path)
        return JSONResponse(
            {"detail": "Something went wrong on our side. Please try again."},
            status_code=500,
        )

    application.mount(
        "/assets",
        StaticFiles(directory=str(config.ASSETS_DIR)),
        name="assets",
    )

    @application.get("/manifest.json", include_in_schema=False)
    def manifest() -> JSONResponse:
        return JSONResponse(MANIFEST, media_type="application/manifest+json")

    @application.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(
            config.ASSETS_DIR / "favicon.svg", media_type="image/svg+xml"
        )

    application.include_router(api.router)
    application.include_router(web.router)

    if with_ui:
        # imported late: Gradio is slow to load
        from app.ui.layout import build_ui
        from app.ui.theme import build_theme, head_html, load_css

        gr.mount_gradio_app(
            application,
            build_ui(),
            path=config.GRADIO_MOUNT_PATH,
            theme=build_theme(),
            css=load_css(),
            head=head_html(),
            show_error=True,
        )

    return application


app = create_app()
