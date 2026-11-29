"""API contract: auth, analyses CRUD, validation and ownership scoping."""

from __future__ import annotations

from app import auth, config, repository

DOCUMENT = (
    "The migration ran on Tuesday after two rehearsals and a long review. "
    "Our team reviewed the release notes in the morning and decided which "
    "changes would ship. Nobody expected the schema work to take a full week, "
    "but every change needed a backfill that ran overnight and reported its "
    "progress to the on-call engineer. We kept the old service running while "
    "the new one warmed its cache, which meant two deployments in a single "
    "week and a lot of careful checking between them. The rollback plan "
    "stayed unused, and everybody counted that as a quiet success. Two "
    "engineers wrote the runbook and the rotation read it twice before the "
    "change window opened."
)


def demo_login(client):
    return client.post(
        "/api/auth/login",
        json={"username": "cenius@cenius.ai", "password": "cenius"},
    )


def test_health_reports_ok_and_database_path(client):
    response = client.get("/api/health")
    body = response.json()

    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["service"] == "readscore"
    assert body["database"].endswith(".db")


def test_root_serves_the_sign_in_page_when_signed_out(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Sign in to score your prose" in response.text
    assert "Demo: " in response.text


def test_index_and_home_aliases_serve_the_front_door(client):
    for path in ("/index.html", "/home"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 200, path
        assert response.headers["content-type"].startswith("text/html")
        assert "Readscore" in response.text


def test_root_hands_a_signed_in_visitor_the_workspace(client):
    demo_login(client)
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/app"


def test_login_page_renders_the_demo_hint(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Demo: " in response.text
    assert "cenius@cenius.ai" in response.text
    assert 'name="username"' in response.text
    assert 'type="password"' in response.text


def test_login_rejects_a_bad_password_with_one_message(client):
    response = client.post(
        "/login", data={"username": "cenius", "password": "nope"}, follow_redirects=False
    )
    assert response.status_code == 200
    assert response.text.count("Incorrect username or password") == 1
    assert config.SESSION_COOKIE_NAME not in response.cookies


def test_html_login_sets_a_hardened_cookie_and_redirects(client):
    response = client.post(
        "/login",
        data={"username": "cenius@cenius.ai", "password": "cenius"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/app"
    cookie_header = response.headers["set-cookie"]
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header


def test_workspace_is_gated_on_the_session_cookie(client):
    response = client.get("/app", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"].startswith("/login")


def test_session_endpoint_requires_auth(client):
    assert client.get("/api/auth/session").status_code == 401


def test_login_then_session_returns_the_user(client):
    login = demo_login(client)
    assert login.status_code == 200
    body = login.json()
    assert body["user"]["username"] == "cenius"
    assert body["user"]["email"] == "cenius@cenius.ai"
    assert body["token"]

    session = client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json()["user"]["display_name"] == "Readscore Demo"


def test_login_response_never_contains_the_password(client):
    response = demo_login(client)
    assert "cenius" != response.json()["token"]
    assert "password" not in response.text.lower()


def test_bearer_token_authenticates_api_calls(client):
    token = demo_login(client).json()["token"]
    client.cookies.clear()

    response = client.get(
        "/api/analyses", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200


def test_samples_are_public(client):
    response = client.get("/api/samples")
    body = response.json()

    assert response.status_code == 200
    assert len(body["samples"]) == 3
    assert body["samples"][0]["title"] == "Privacy policy"
    assert len(body["samples"][0]["text"]) > 400


def test_creating_an_analysis_requires_auth(client):
    response = client.post("/api/analyses", json={"text": DOCUMENT})
    assert response.status_code == 401
    assert "analyses" not in response.text


def test_create_list_read_delete_round_trip(auth_client):
    created = auth_client.post("/api/analyses", json={"text": DOCUMENT})
    assert created.status_code == 201, created.text
    analysis = created.json()

    assert analysis["id"] > 0
    assert analysis["word_count"] >= 40
    assert analysis["scores"]["flesch_reading_ease"] is not None
    assert analysis["scores"]["flesch_kincaid_grade"] is not None
    assert analysis["scores"]["gunning_fog"] is not None
    assert analysis["sentences"]
    assert analysis["created_at"]

    listing = auth_client.get("/api/analyses").json()["analyses"]
    assert listing[0]["id"] == analysis["id"]
    assert listing[0]["word_count"] == analysis["word_count"]

    detail = auth_client.get(f"/api/analyses/{analysis['id']}")
    assert detail.status_code == 200
    assert detail.json()["title"] == analysis["title"]

    deleted = auth_client.delete(f"/api/analyses/{analysis['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == analysis["id"]
    assert auth_client.get(f"/api/analyses/{analysis['id']}").status_code == 404


def test_short_text_is_rejected_with_a_400(auth_client):
    response = auth_client.post("/api/analyses", json={"text": "Too short to score."})
    assert response.status_code == 400
    assert "at least 40 words" in response.json()["detail"]


def test_over_long_text_is_rejected_with_a_400(auth_client):
    response = auth_client.post("/api/analyses", json={"text": "word " * 5000})
    assert response.status_code == 400
    assert "20,000 characters" in response.json()["detail"]


def test_analyses_cannot_be_read_across_accounts(auth_client):
    created = auth_client.post("/api/analyses", json={"text": DOCUMENT}).json()

    other = repository.upsert_user(
        "second-user", "second@example.com", "Second User", "second-pass"
    )
    token = auth.create_session(int(other["id"]))
    auth_client.cookies.clear()
    headers = {"Authorization": f"Bearer {token}"}

    assert auth_client.get(f"/api/analyses/{created['id']}", headers=headers).status_code == 404
    assert auth_client.delete(f"/api/analyses/{created['id']}", headers=headers).status_code == 404
    listing = auth_client.get("/api/analyses", headers=headers).json()["analyses"]
    assert listing == []


def test_unknown_analysis_returns_404(auth_client):
    assert auth_client.get("/api/analyses/999999").status_code == 404


def test_logout_revokes_the_session(auth_client):
    assert auth_client.post("/api/auth/logout").status_code == 200
    assert auth_client.get("/api/analyses").status_code == 401


def test_analysis_titles_are_derived_from_the_text(auth_client):
    created = auth_client.post("/api/analyses", json={"text": DOCUMENT}).json()
    assert created["title"].startswith("The migration ran on Tuesday")

    titled = auth_client.post(
        "/api/analyses", json={"text": DOCUMENT, "title": "Postmortem"}
    ).json()
    assert titled["title"] == "Postmortem"


def test_security_headers_are_present(client):
    for path in ("/login", "/api/health"):
        response = client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert "default-src 'self'" in response.headers["content-security-policy"]
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_health_page_never_leaks_a_traceback(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert "Traceback" not in response.text
