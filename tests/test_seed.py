"""Seeding: demo account, demo analyses, idempotency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app import auth, db, repository, seed


def test_seed_creates_the_demo_account_with_a_hashed_password(seeded):
    user = repository.find_user("cenius@cenius.ai")

    assert user is not None
    assert user["username"] == "cenius"
    assert user["password_hash"] != "cenius"
    assert auth.verify_password("cenius", user["password_hash"], user["salt"])


def test_seed_stores_no_plaintext_password(seeded, db_path):
    raw = db_path.read_bytes()
    assert b'"password": "cenius"' not in raw
    user = repository.find_user("cenius")
    assert user["password_hash"].encode() in raw


def test_seed_creates_five_scored_analyses(seeded):
    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))

    assert len(rows) == 5
    for row in rows:
        assert row["title"]
        assert row["word_count"] >= 40
        assert row["sentence_count"] >= 1
        assert row["flesch_reading_ease"] is not None
        assert row["flesch_kincaid_grade"] is not None
        assert row["gunning_fog"] is not None
        assert row["smog"] is not None


def test_seeded_analyses_carry_sentence_detail(seeded):
    user = repository.find_user("cenius")
    row = repository.list_analyses(int(user["id"]))[0]
    detail = repository.analysis_to_dict(repository.get_analysis(int(user["id"]), row["id"]))

    assert detail["sentences"]
    assert {"text", "words", "grade", "band"} <= set(detail["sentences"][0])


def test_seed_is_idempotent(seeded):
    user = repository.find_user("cenius")
    before = repository.list_analyses(int(user["id"]))
    reports = [seed.seed() for _ in range(3)]
    after = repository.list_analyses(int(user["id"]))

    assert [row["id"] for row in before] == [row["id"] for row in after]
    assert all(report["created_analyses"] == 0 for report in reports)


def test_seed_repairs_a_drifted_demo_password(db_path):
    db.init_db()
    user = repository.upsert_user("cenius", "cenius@cenius.ai", "Demo", "different")
    assert auth.verify_password("cenius", user["password_hash"], user["salt"]) is False

    seed.seed()

    repaired = repository.find_user("cenius")
    assert auth.verify_password("cenius", repaired["password_hash"], repaired["salt"])


def test_seed_reports_what_it_did(seeded):
    assert seeded["username"] == "cenius"
    assert seeded["created_analyses"] == 5
    assert seeded["total_analyses"] == 5
    assert seeded["database"].endswith(".db")


def test_concurrent_seeding_creates_exactly_one_demo_account(db_path):
    """Both app listeners run the startup hook at once; the seed must not race."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        reports = list(pool.map(lambda _: seed.seed(), range(4)))

    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))
    assert len(rows) == 5
    with db.connection() as conn:
        users = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
    assert users == 1
    assert sum(report["created_analyses"] for report in reports) == 5
