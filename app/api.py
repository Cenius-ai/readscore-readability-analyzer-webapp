"""The JSON API mounted at ``/api``.

The API and the Gradio workspace call exactly the same functions, so the
documented contract and the UI can never drift apart.  Every analysis route is
scoped to the signed-in user; unauthenticated calls get a 401 and nothing else.
"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app import __version__, auth, config, readability, repository, samples

router = APIRouter(prefix="/api", tags=["readscore"])


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #
class Credentials(BaseModel):
    model_config = {"extra": "ignore"}

    username: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=200)


class AnalysisRequest(BaseModel):
    model_config = {"extra": "ignore"}

    # A hard abuse ceiling; the friendly 20,000-character rule lives in the
    # readability engine so the message is identical here and in the UI.
    text: str = Field(default="", max_length=config.MAX_CHARS * 2)
    title: str | None = Field(default=None, max_length=120)


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    display_name: str


class LoginOut(BaseModel):
    token: str
    user: UserOut


def _user_payload(user: sqlite3.Row) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "display_name": user["display_name"],
    }


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=token,
        max_age=config.SESSION_TTL_HOURS * 3600,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(config.SESSION_COOKIE_NAME, path="/")


# --------------------------------------------------------------------------- #
# Dependencies
# --------------------------------------------------------------------------- #
def session_token(request: Request) -> str | None:
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    if token:
        return token
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def session_user(request: Request) -> sqlite3.Row | None:
    return auth.resolve_session(session_token(request))


def require_user(user: sqlite3.Row | None = Depends(session_user)) -> sqlite3.Row:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not signed in"
        )
    return user


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "readscore",
        "version": __version__,
        "database": str(config.DATABASE_PATH),
    }


@router.post("/auth/login", response_model=LoginOut)
def login(credentials: Credentials, response: Response) -> dict:
    user = repository.find_user(credentials.username)
    if user is None or not auth.verify_password(
        credentials.password, user["password_hash"], user["salt"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    token = auth.create_session(int(user["id"]))
    set_session_cookie(response, token)
    return {"token": token, "user": _user_payload(user)}


@router.post("/auth/logout")
def logout(request: Request, response: Response) -> dict:
    auth.revoke_session(session_token(request))
    clear_session_cookie(response)
    return {"ok": True}


@router.get("/auth/session")
def read_session(user: sqlite3.Row | None = Depends(session_user)) -> dict:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not signed in"
        )
    return {"user": _user_payload(user)}


@router.get("/samples")
def list_samples() -> dict:
    return {"samples": samples.as_dicts()}


@router.post("/analyses", status_code=status.HTTP_201_CREATED)
def create_analysis(
    payload: AnalysisRequest, user: sqlite3.Row = Depends(require_user)
) -> dict:
    result = readability.analyze_text(payload.text, title=payload.title)
    if not result.ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result.error)
    analysis_id = repository.save_analysis(int(user["id"]), result)
    row = repository.get_analysis(int(user["id"]), analysis_id)
    if row is None:  # pragma: no cover - guards a failed write
        raise HTTPException(status_code=500, detail="Could not save that analysis")
    return repository.analysis_to_dict(row)


@router.get("/analyses")
def list_analyses(user: sqlite3.Row = Depends(require_user)) -> dict:
    rows = repository.list_analyses(int(user["id"]))
    return {
        "analyses": [
            {
                "id": row["id"],
                "title": row["title"],
                "word_count": row["word_count"],
                "sentence_count": row["sentence_count"],
                "flesch_reading_ease": row["flesch_reading_ease"],
                "flesch_kincaid_grade": row["flesch_kincaid_grade"],
                "gunning_fog": row["gunning_fog"],
                "smog": row["smog"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    }


@router.get("/analyses/{analysis_id}")
def get_analysis(
    analysis_id: int, user: sqlite3.Row = Depends(require_user)
) -> dict:
    row = repository.get_analysis(int(user["id"]), analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return repository.analysis_to_dict(row)


@router.delete("/analyses/{analysis_id}")
def delete_analysis(
    analysis_id: int, user: sqlite3.Row = Depends(require_user)
) -> dict:
    if not repository.delete_analysis(int(user["id"]), analysis_id):
        raise HTTPException(status_code=404, detail="Analysis not found")
    return {"deleted": analysis_id}
