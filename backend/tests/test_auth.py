import pytest

from datalab import auth
from datalab.api import main
from datalab.core.db import session

EMAIL, PASSWORD = "tester@example.com", "correct horse battery"


@pytest.fixture
def account(client):
    auth._failures.clear()
    with session() as db:
        auth.set_password(db, EMAIL, PASSWORD)
    yield
    client.cookies.clear()
    with session() as db:
        auth.remove(db, EMAIL)


def sign_in(client, password=PASSWORD, email=EMAIL):
    return client.post("/api/auth", json={"email": email, "password": password})


def test_open_until_an_account_exists(client):
    assert client.get("/api/datasets").status_code == 200
    assert client.get("/api/auth").json() == {"enabled": False, "email": None}
    assert sign_in(client).status_code == 400


def test_everything_private_needs_a_session(client, account):
    for path, methods in main.app.openapi()["paths"].items():
        for method in methods:
            if (method.upper(), path) not in main.PUBLIC:
                url = path.replace("{camera}", "x")
                for name in ("dataset_id", "episode_id", "job_id", "run_id", "eval_id", "request_id", "contributor_id"):
                    url = url.replace(f"{{{name}}}", "1")
                assert client.request(method.upper(), url).status_code == 401, (method, path)


def test_sign_in_and_out(client, account):
    assert sign_in(client, "wrong password").status_code == 401
    r = sign_in(client, email=" Tester@Example.com ")
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=lax" in r.headers["set-cookie"].lower()
    assert client.get("/api/datasets").status_code == 200
    assert client.get("/api/auth").json()["email"] == EMAIL
    token = client.cookies[auth.COOKIE]
    client.delete("/api/auth")
    client.cookies.set(auth.COOKIE, token)  # a copied cookie is useless after signing out
    assert client.get("/api/datasets").status_code == 401


def test_password_reset_ends_sessions_and_guessing_is_limited(client, account):
    sign_in(client)
    with session() as db:
        auth.set_password(db, EMAIL, PASSWORD + "2")
    assert client.get("/api/datasets").status_code == 401
    for _ in range(auth.MAX_FAILURES):
        assert sign_in(client).json()["detail"] == "Wrong email or password"
    assert "Too many" in sign_in(client, PASSWORD + "2").json()["detail"]


def test_visitors_can_send_a_request_but_not_read_them(client, account):
    body = {"name": "Ada", "email": "ada@lab.example", "message": "Inserting screws fails"}
    assert client.post("/api/requests", json=body).status_code == 201
    assert client.post("/api/requests", json=body | {"email": "nope"}).status_code == 422
    assert client.get("/api/requests").status_code == 401
    sign_in(client)
    (row,) = client.get("/api/requests").json()
    assert row["message"] == "Inserting screws fails"
    assert client.delete(f"/api/requests/{row['id']}").status_code == 204


def test_requests_are_rate_limited(client, monkeypatch):
    monkeypatch.setattr(main, "_request_times", [])
    monkeypatch.setattr(main, "MAX_REQUESTS_PER_HOUR", 2)
    body = {"name": "A", "email": "a@b.co", "message": "x"}
    assert [client.post("/api/requests", json=body).status_code for _ in range(3)] == [201, 201, 429]
