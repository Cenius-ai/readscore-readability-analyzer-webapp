"""Password hashing and server-side sessions.

Passwords are stored as PBKDF2-HMAC-SHA256 with a per-user random salt.  Session
tokens are random 256-bit values; only an HMAC of the token is written to the
database, so a leaked database does not hand out live sessions.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from app import config, db

PBKDF2_ITERATIONS = 210_000
HASH_ALGORITHM = "sha256"
MIN_PASSWORD_LENGTH = 4

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.@-]{3,64}$")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    """Fixed-width UTC ISO-8601 so string comparison orders correctly."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")


def parse_timestamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S+00:00").replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #
def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Return ``(password_hash, salt_hex)`` for a plaintext password."""
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM, password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return digest.hex(), salt.hex()


def verify_password(password: str, password_hash: str, salt_hex: str) -> bool:
    """Constant-time verification of a plaintext password against a stored hash."""
    try:
        salt = bytes.fromhex(salt_hex)
    except (TypeError, ValueError):
        return False
    digest = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM, password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return hmac.compare_digest(digest.hex(), password_hash)


# --------------------------------------------------------------------------- #
# Sessions
# --------------------------------------------------------------------------- #
def _token_digest(token: str) -> str:
    return hmac.new(
        config.SESSION_SECRET.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def create_session(user_id: int) -> str:
    """Create a session row and return the raw token for the cookie."""
    token = secrets.token_urlsafe(32)
    issued = utc_now()
    expires = issued + timedelta(hours=config.SESSION_TTL_HOURS)
    with db.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (iso(issued),))
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?)",
            (_token_digest(token), user_id, iso(issued), iso(expires)),
        )
    return token


def resolve_session(token: str | None) -> sqlite3.Row | None:
    """Return the user row for a live session token, or ``None``."""
    if not token:
        return None
    with db.connection() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id"
            " WHERE s.token_hash = ? AND s.expires_at > ?",
            (_token_digest(token), iso(utc_now())),
        ).fetchone()
    return row


def revoke_session(token: str | None) -> None:
    if not token:
        return
    with db.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_digest(token),))


def revoke_all_sessions(user_id: int) -> None:
    with db.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
