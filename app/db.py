"""SQLite plumbing for Readscore.

One file, created on first use, no migration tooling: ``init_db`` is idempotent
and runs on the normal boot path.  Connections are short lived and safe to use
from the Gradio worker threads (``check_same_thread=False``).
"""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,
    display_name  TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analyses (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id              INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title                TEXT NOT NULL,
    text                 TEXT NOT NULL,
    word_count           INTEGER NOT NULL,
    sentence_count       INTEGER NOT NULL,
    avg_sentence_length  REAL NOT NULL,
    flesch_reading_ease  REAL,
    flesch_kincaid_grade REAL,
    gunning_fog          REAL,
    smog                 REAL,
    sentences_json       TEXT NOT NULL,
    created_at           TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_analyses_user_created
    ON analyses (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_sessions_user ON sessions (user_id);
"""

_init_lock = threading.Lock()
_initialised = False


def connect() -> sqlite3.Connection:
    """Open a connection to the SQLite file, creating its directory if needed."""
    config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        str(config.DATABASE_PATH), timeout=15, check_same_thread=False
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Transactional connection: commit on success, roll back on failure."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(force: bool = False) -> None:
    """Create the schema.  Cheap, idempotent, safe to call on every boot."""
    global _initialised
    with _init_lock:
        if _initialised and not force:
            return
        with connection() as conn:
            conn.executescript(SCHEMA)
        _initialised = True


def reset_cache() -> None:
    """Forget that the schema was created (used by tests that move the DB)."""
    global _initialised
    with _init_lock:
        _initialised = False
