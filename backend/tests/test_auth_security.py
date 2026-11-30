from conftest import H, make_client
from fastapi.testclient import TestClient
from zainsim.main import app
from zainsim.models import User


def test_register_login_logout_and_persistence(db):
    c = make_client()
    assert c.get("/api/auth/me").status_code == 401
    assert c.post("/api/auth/register", json={"username": "Persist", "display_name": "P", "password": "a long password"}).status_code == 201
    assert c.get("/api/auth/me").json()["username"] == "persist"
    c2 = make_client()
    assert c2.post("/api/auth/login", json={"username": "persist", "password": "wrong password"}).status_code == 401
    assert c2.post("/api/auth/login", json={"username": "PERSIST", "password": "a long password"}).status_code == 200
    assert c2.get("/api/auth/me").status_code == 200
    c2.post("/api/auth/logout")
    assert c2.get("/api/auth/me").status_code == 401
    assert c.get("/api/auth/me").status_code == 200  # other session unaffected
    h = db.query(User).filter_by(username="persist").one().password_hash
    assert h.startswith("$argon2id$") and "a long password" not in h


def test_validation_duplicate_and_lockout():
    c = make_client()
    assert c.post("/api/auth/register", json={"username": "ab", "display_name": "x", "password": "a long password"}).status_code == 422
    assert c.post("/api/auth/register", json={"username": "shortpw", "display_name": "x", "password": "short"}).status_code == 422
    body = {"username": "dupe", "display_name": "x", "password": "a long password"}
    assert c.post("/api/auth/register", json=body).status_code == 201
    assert c.post("/api/auth/register", json=body).status_code == 409
    for _ in range(8):
        c.post("/api/auth/login", json={"username": "dupe", "password": "nope nope nope"})
    assert c.post("/api/auth/login", json={"username": "dupe", "password": "a long password"}).status_code == 429


def test_header_and_host_guards(user):
    bare = TestClient(app, base_url="http://localhost")
    assert bare.post("/api/auth/login", json={"username": "a", "password": "b"}).status_code == 403
    assert TestClient(app, headers=H, base_url="http://evil.example").get("/api/health").status_code == 400


def test_users_cannot_see_each_other(user):
    from conftest import start
    a = start(user)
    other = make_client()
    other.post("/api/auth/register", json={"username": "stranger", "display_name": "S", "password": "a long password"})
    for m, p in (("get", f"/api/attempts/{a}"), ("post", f"/api/attempts/{a}/q/1/open"), ("post", f"/api/attempts/{a}/submit")):
        assert getattr(other, m)(p).status_code == 404


def test_answer_keys_never_leave_the_server(user):
    """Every task of every trial, opened in Exam Mode, must not expose its key."""
    from conftest import opn, start
    for n in (1, 2, 3):
        a = start(user, n, "exam")
        for p in range(1, 121):
            r = user.post(f"/api/attempts/{a}/q/{p}/open").text
            for word in ('"correct"', '"key"', '"misconceptions"', '"explanation"', '"reference"', '"checks"', '"cause_text"', '"hint"', '"accepted"', '"config":'):
                assert word not in r, (p, word)
