"""Password hashing and the server-side session store."""

from __future__ import annotations

import sqlite3

from app import auth, db, repository


def test_hash_and_verify_round_trip():
    password_hash, salt = auth.hash_password("cenius")
    assert password_hash != "cenius"
    assert len(salt) == 32
    assert auth.verify_password("cenius", password_hash, salt) is True
    assert auth.verify_password("Cenius", password_hash, salt) is False


def test_each_hash_uses_a_fresh_salt():
    first_hash, first_salt = auth.hash_password("same-password")
    second_hash, second_salt = auth.hash_password("same-password")
    assert first_salt != second_salt
    assert first_hash != second_hash


def test_verify_rejects_malformed_salt():
    assert auth.verify_password("cenius", "abc", "not-hex") is False


def test_session_lifecycle(db_path):
    db.init_db()
    user = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")

    token = auth.create_session(int(user["id"]))
    resolved = auth.resolve_session(token)
    assert resolved is not None
    assert resolved["username"] == "cenius"

    # Only a digest of the token is stored.
    with db.connection() as conn:
        stored = conn.execute("SELECT token_hash FROM sessions").fetchall()
    assert len(stored) == 1
    assert stored[0]["token_hash"] != token

    auth.revoke_session(token)
    assert auth.resolve_session(token) is None


def test_unknown_and_empty_tokens_resolve_to_none(db_path):
    db.init_db()
    assert auth.resolve_session(None) is None
    assert auth.resolve_session("") is None
    assert auth.resolve_session("not-a-real-token") is None


def test_expired_sessions_are_rejected(db_path):
    db.init_db()
    user = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    token = auth.create_session(int(user["id"]))
    with db.connection() as conn:
        conn.execute("UPDATE sessions SET expires_at = ?", ("2000-01-01T00:00:00+00:00",))
    assert auth.resolve_session(token) is None


def test_login_lookup_accepts_username_or_email(db_path):
    db.init_db()
    repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")

    assert repository.find_user("cenius")["email"] == "cenius@cenius.ai"
    assert repository.find_user("cenius@cenius.ai")["username"] == "cenius"
    assert repository.find_user("CENIUS")["username"] == "cenius"
    assert repository.find_user("nobody") is None


def test_upsert_user_is_idempotent(db_path):
    db.init_db()
    first = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    second = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    assert first["id"] == second["id"]
    with db.connection() as conn:
        total = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
    assert total == 1


def test_password_is_never_stored_in_plain_text(db_path):
    db.init_db()
    repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    with db.connection() as conn:
        row = conn.execute("SELECT password_hash, salt FROM users").fetchone()
    assert "cenius" not in row["password_hash"]
    assert auth.verify_password("cenius", row["password_hash"], row["salt"])


def test_repository_scopes_analyses_by_owner(db_path):
    db.init_db()
    owner = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    other = repository.upsert_user("someone", "someone@example.com", "Other", "secret")

    from app import readability

    result = readability.analyze_text(
        "We shipped the migration on Tuesday after two rehearsals and a long review. "
        "The rollback plan stayed unused, which everybody counted as a quiet success. "
        "Two engineers wrote the runbook, and the on-call rotation read it twice."
    )
    analysis_id = repository.save_analysis(int(owner["id"]), result)

    assert repository.get_analysis(int(owner["id"]), analysis_id) is not None
    assert repository.get_analysis(int(other["id"]), analysis_id) is None
    assert repository.delete_analysis(int(other["id"]), analysis_id) is False
    assert repository.count_analyses(int(owner["id"])) == 1


def test_database_created_on_first_use(db_path):
    assert not db_path.exists()
    db.init_db()
    assert db_path.exists()
    with db.connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    assert {"users", "analyses", "sessions"} <= tables


def test_foreign_keys_cascade_from_users(db_path):
    db.init_db()
    user = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "cenius")
    with db.connection() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        remaining = conn.execute("SELECT count(*) AS n FROM sessions").fetchone()["n"]
    assert remaining == 0
    try:
        with db.connection() as conn:
            conn.execute(
                "INSERT INTO analyses (user_id, title, text, word_count, sentence_count,"
                " avg_sentence_length, sentences_json, created_at)"
                " VALUES (9999, 'x', 'x', 1, 1, 1.0, '[]', '2026-01-01T00:00:00+00:00')"
            )
    except sqlite3.IntegrityError:
        pass
    else:  # pragma: no cover - the FK must reject this insert
        raise AssertionError("foreign key enforcement is off")
