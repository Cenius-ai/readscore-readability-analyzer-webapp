"""Every SQL statement in Readscore lives here.

Each query that touches an analysis is scoped by ``user_id`` in the WHERE clause
itself, so a request can never read or delete another account's record by
guessing an id - it simply gets nothing back.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from app import auth, db
from app.readability import AnalysisResult

ANALYSIS_COLUMNS = (
    "id, user_id, title, text, word_count, sentence_count, avg_sentence_length,"
    " flesch_reading_ease, flesch_kincaid_grade, gunning_fog, smog,"
    " sentences_json, created_at"
)


# --------------------------------------------------------------------------- #
# Users
# --------------------------------------------------------------------------- #
def find_user(identifier: str) -> sqlite3.Row | None:
    """Look a user up by username or email, case-insensitively."""
    cleaned = (identifier or "").strip()
    if not cleaned:
        return None
    with db.connection() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
            (cleaned, cleaned),
        ).fetchone()


def get_user(user_id: int) -> sqlite3.Row | None:
    with db.connection() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def upsert_user(
    username: str, email: str, display_name: str, password: str
) -> sqlite3.Row:
    """Create the user if it is missing; always hash through the real flow."""
    existing = find_user(username) or find_user(email)
    if existing is not None:
        return existing
    password_hash, salt = auth.hash_password(password)
    try:
        with db.connection() as conn:
            conn.execute(
                "INSERT INTO users (username, email, display_name, password_hash, salt,"
                " created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    username,
                    email,
                    display_name,
                    password_hash,
                    salt,
                    auth.iso(auth.utc_now()),
                ),
            )
    except sqlite3.IntegrityError:
        # Another worker created the same account between the lookup and the
        # insert; the unique constraint wins and we simply reuse that row.
        existing = find_user(username) or find_user(email)
        if existing is None:
            raise
        return existing
    created = find_user(username)
    if created is None:  # pragma: no cover - only reachable on a write failure
        raise RuntimeError("user row disappeared immediately after insert")
    return created


# --------------------------------------------------------------------------- #
# Analyses
# --------------------------------------------------------------------------- #
def save_analysis(
    user_id: int, result: AnalysisResult, created_at: datetime | None = None
) -> int:
    """Persist one finished analysis and return its id."""
    timestamp = auth.iso(created_at or auth.utc_now())
    scores = result.scores
    with db.connection() as conn:
        cursor = conn.execute(
            "INSERT INTO analyses (user_id, title, text, word_count, sentence_count,"
            " avg_sentence_length, flesch_reading_ease, flesch_kincaid_grade,"
            " gunning_fog, smog, sentences_json, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id,
                result.title,
                result.text,
                result.word_count,
                result.sentence_count,
                result.avg_sentence_length,
                scores.get("flesch_reading_ease"),
                scores.get("flesch_kincaid_grade"),
                scores.get("gunning_fog"),
                scores.get("smog"),
                json.dumps(result.sentences),
                timestamp,
            ),
        )
        return int(cursor.lastrowid)


def list_analyses(user_id: int, limit: int = 50) -> list[sqlite3.Row]:
    with db.connection() as conn:
        return list(
            conn.execute(
                "SELECT id, title, word_count, sentence_count, flesch_reading_ease,"
                " flesch_kincaid_grade, gunning_fog, smog, created_at FROM analyses"
                " WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        )


def get_analysis(user_id: int, analysis_id: int) -> sqlite3.Row | None:
    with db.connection() as conn:
        return conn.execute(
            f"SELECT {ANALYSIS_COLUMNS} FROM analyses WHERE id = ? AND user_id = ?",
            (int(analysis_id), user_id),
        ).fetchone()


def latest_analysis(user_id: int) -> sqlite3.Row | None:
    with db.connection() as conn:
        return conn.execute(
            f"SELECT {ANALYSIS_COLUMNS} FROM analyses WHERE user_id = ?"
            " ORDER BY created_at DESC, id DESC LIMIT 1",
            (user_id,),
        ).fetchone()


def delete_analysis(user_id: int, analysis_id: int) -> bool:
    with db.connection() as conn:
        cursor = conn.execute(
            "DELETE FROM analyses WHERE id = ? AND user_id = ?",
            (int(analysis_id), user_id),
        )
        return cursor.rowcount > 0


def count_analyses(user_id: int) -> int:
    with db.connection() as conn:
        row = conn.execute(
            "SELECT count(*) AS total FROM analyses WHERE user_id = ?", (user_id,)
        ).fetchone()
    return int(row["total"]) if row else 0


def analysis_to_dict(row: sqlite3.Row) -> dict:
    """Shape a row for the JSON API and the UI renderers."""
    sentences = json.loads(row["sentences_json"] or "[]")
    return {
        "id": row["id"],
        "title": row["title"],
        "text": row["text"],
        "word_count": row["word_count"],
        "sentence_count": row["sentence_count"],
        "avg_sentence_length": row["avg_sentence_length"],
        "scores": {
            "flesch_reading_ease": row["flesch_reading_ease"],
            "flesch_kincaid_grade": row["flesch_kincaid_grade"],
            "gunning_fog": row["gunning_fog"],
            "smog": row["smog"],
        },
        "sentences": sentences,
        "created_at": row["created_at"],
    }
