"""Idempotent demo data.

``python3 -m app.seed`` creates the schema, the demo account and a handful of
finished analyses so every screen renders real content the first time the app
opens.  Running it twice changes nothing.  It never starts the web server.
"""

from __future__ import annotations

import sys
import threading
from datetime import timedelta

from app import auth, config, db, readability, repository
from app.samples import SAMPLES

DEMO_USERNAME = "cenius"
DEMO_EMAIL = "cenius@cenius.ai"
DEMO_PASSWORD = "cenius"
DEMO_DISPLAY_NAME = "Readscore Demo"

#: Two extra documents so the history list has a realistic spread of scores
#: beyond the three one-click samples.
EXTRA_DOCUMENTS: tuple[tuple[str, str, int], ...] = (  # (title, text, hours ago)
    (
        "Support reply: billing question",
        "Thanks for getting in touch about the duplicate charge on your invoice. I have "
        "checked the payment history on your account and I can see two authorisations on "
        "the same card, four minutes apart. The second one was a retry that our payment "
        "provider issued after a timeout, and it never settled, so it will drop off your "
        "statement within five working days. I have also refunded the settled charge, "
        "which usually appears within three to five working days depending on your bank. "
        "If the second authorisation is still visible after a week, reply to this message "
        "with the date it appeared and I will raise it with the provider directly. You do "
        "not need to send card details; everything I need is already on the account.",
        30,
    ),
    (
        "Quickstart: installing the CLI",
        "Install the command line tool from your package manager, then run the setup "
        "command once. The setup command writes a configuration file to your home "
        "directory and asks for an API token, which you can create in the dashboard. "
        "After that, running deploy from any project directory uploads the build, waits "
        "for the health check, and prints the live URL. If the health check fails, the "
        "command keeps the previous version running and shows the last fifty lines of the "
        "server log. Pass the verbose flag when you need the full request trace, and pass "
        "the dry run flag when you only want to see which files would be uploaded.",
        52,
    ),
)


def ensure_demo_user():
    """Create the demo account, or repair its password if it drifted."""
    user = repository.upsert_user(
        DEMO_USERNAME, DEMO_EMAIL, DEMO_DISPLAY_NAME, DEMO_PASSWORD
    )
    if not auth.verify_password(DEMO_PASSWORD, user["password_hash"], user["salt"]):
        password_hash, salt = auth.hash_password(DEMO_PASSWORD)
        with db.connection() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                (password_hash, salt, user["id"]),
            )
        user = repository.get_user(user["id"])
    return user


def _existing_titles(user_id: int) -> set[str]:
    return {row["title"] for row in repository.list_analyses(user_id, limit=200)}


def seed_demo_analyses(user_id: int) -> int:
    """Insert any missing demo analyses.  Returns how many were created."""
    titles = _existing_titles(user_id)
    now = auth.utc_now()
    created = 0

    documents: list[tuple[str, str, int]] = [
        (sample.title, sample.text, 6 + index * 27) for index, sample in enumerate(SAMPLES)
    ]
    documents += [(title, text, days_ago) for title, text, days_ago in EXTRA_DOCUMENTS]

    for title, text, hours_ago in documents:
        if title in titles:
            continue
        result = readability.analyze_text(text, title=title)
        if not result.ok:  # pragma: no cover - bundled text is always valid
            raise RuntimeError(f"bundled sample {title!r} failed validation: {result.error}")
        repository.save_analysis(
            user_id, result, created_at=now - timedelta(hours=hours_ago)
        )
        created += 1
    return created


#: Both listeners of the app (7860 and the optional 8000) run the startup hook
#: in this same process, so seeding is serialised.
_seed_lock = threading.Lock()


def seed() -> dict:
    """Create the schema, demo user and demo analyses.  Safe to re-run."""
    with _seed_lock:
        db.init_db()
        user = ensure_demo_user()
        created = seed_demo_analyses(int(user["id"]))
        total = repository.count_analyses(int(user["id"]))
        return {
            "database": str(config.DATABASE_PATH),
            "username": user["username"],
            "created_analyses": created,
            "total_analyses": total,
        }


def main() -> int:
    summary = seed()
    print("Readscore seed complete")
    print(f"  database        : {summary['database']}")
    print(f"  demo user       : {summary['username']} ({DEMO_EMAIL})")
    print(f"  analyses added  : {summary['created_analyses']}")
    print(f"  analyses total  : {summary['total_analyses']}")
    print(f"  demo account    : {DEMO_EMAIL} (credentials are on the sign-in page)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
