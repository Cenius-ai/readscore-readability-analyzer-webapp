"""The human-facing session routes: sign in, sign out and the root redirect.

The Gradio workspace at ``/app`` is gated on the same HttpOnly session cookie,
so a signed-out visitor never sees the analyser and a page reload keeps the
session alive.
"""

from __future__ import annotations

import threading
import time

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app import __version__, auth, config, repository
from app.api import clear_session_cookie, set_session_cookie
from app.seed import DEMO_EMAIL, DEMO_PASSWORD, DEMO_USERNAME

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))

LOGIN_ERROR = "Incorrect username or password"


class LoginRateLimiter:
    """Small sliding-window limiter: per client address and per username."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        hits = [stamp for stamp in self._hits.get(key, []) if now - stamp < self.window]
        self._hits[key] = hits
        return hits

    def blocked_for(self, keys: list[str]) -> int:
        """Return seconds until the caller may retry, or 0 when allowed."""
        now = time.monotonic()
        with self._lock:
            for key in keys:
                if len(self._recent(key, now)) >= self.limit:
                    oldest = self._hits[key][0]
                    return max(1, int(self.window - (now - oldest)) + 1)
        return 0

    def record(self, keys: list[str]) -> None:
        now = time.monotonic()
        with self._lock:
            for key in keys:
                self._recent(key, now)
                self._hits[key].append(now)


login_limiter = LoginRateLimiter(
    limit=config.LOGIN_RATE_LIMIT_ATTEMPTS,
    window_seconds=config.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _safe_next(raw: str | None) -> str:
    """Only allow same-site relative redirects after a successful sign in."""
    candidate = (raw or "").strip()
    if candidate.startswith("/") and not candidate.startswith("//"):
        return candidate
    return config.GRADIO_MOUNT_PATH


def render_login(
    request: Request,
    error: str | None = None,
    username: str = "",
    status_code: int = 200,
) -> Response:
    context = {
        "error": error,
        "username": username,
        "next_path": _safe_next(request.query_params.get("next")),
        "demo_email": DEMO_EMAIL,
        "demo_username": DEMO_USERNAME,
        "demo_password": DEMO_PASSWORD,
        "version": __version__,
    }
    return templates.TemplateResponse(
        request, "login.html", context, status_code=status_code
    )


@router.get("/")
def root(request: Request) -> Response:
    """The front door.

    A signed-in visitor continues into the workspace; everyone else gets the
    real sign-in page straight away (HTTP 200, text/html) so the product is
    never represented by a bodiless redirect.
    """
    if auth.resolve_session(request.cookies.get(config.SESSION_COOKIE_NAME)):
        return RedirectResponse(config.GRADIO_MOUNT_PATH, status_code=303)
    return render_login(request)


@router.get("/index.html", include_in_schema=False)
def index_alias(request: Request) -> Response:
    return root(request)


@router.get("/home", include_in_schema=False)
def home_alias(request: Request) -> Response:
    return root(request)


@router.get("/login")
def login_page(request: Request) -> Response:
    if auth.resolve_session(request.cookies.get(config.SESSION_COOKIE_NAME)):
        return RedirectResponse(config.GRADIO_MOUNT_PATH, status_code=303)
    return render_login(request)


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(default=""),
    password: str = Form(default=""),
    next_path: str = Form(default="", alias="next"),
) -> Response:
    keys = [f"ip:{_client_ip(request)}", f"user:{username.strip().lower()}"]
    wait = login_limiter.blocked_for(keys)
    if wait:
        return render_login(
            request,
            error=f"Too many sign-in attempts. Try again in {wait} seconds.",
            username=username,
            status_code=429,
        )

    user = repository.find_user(username)
    if user is None or not auth.verify_password(
        password, user["password_hash"], user["salt"]
    ):
        login_limiter.record(keys)
        return render_login(request, error=LOGIN_ERROR, username=username)

    token = auth.create_session(int(user["id"]))
    response = RedirectResponse(_safe_next(next_path), status_code=303)
    set_session_cookie(response, token)
    return response


@router.get("/logout")
@router.post("/logout")
def logout(request: Request) -> Response:
    auth.revoke_session(request.cookies.get(config.SESSION_COOKIE_NAME))
    response = RedirectResponse("/login", status_code=303)
    clear_session_cookie(response)
    return response


@router.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "database": str(config.DATABASE_PATH)})
