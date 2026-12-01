import sqlite3
import uuid

from conftest import make_client, solve, start

C = {"X-ZainSim-Confirm": "restore"}


def _backup(c, tmp_path, name="b.db"):
    f = tmp_path / name
    f.write_bytes(c.get("/api/system/backup").content)
    return f


def test_restore_round_trip(user, db, tmp_path):
    a = start(user)
    solve(user, db, a, [1])
    assert user.post(f"/api/attempts/{a}/submit").status_code == 200
    me = user.get("/api/auth/me").json()["username"]
    f = _backup(user, tmp_path)

    # Work done after the backup disappears on restore.
    later = make_client()
    name = f"later{uuid.uuid4().hex[:8]}"
    assert later.post("/api/auth/register", json={"username": name, "display_name": "L", "password": "correct horse 1"}).status_code == 201

    chk = user.post("/api/system/restore/check", content=f.read_bytes())
    assert chk.status_code == 200, chk.text
    assert me in chk.json()["users"] and name not in chk.json()["users"] and chk.json()["finished"] >= 1

    r = user.post("/api/system/restore", content=f.read_bytes(), headers=C)
    assert r.status_code == 200, r.text
    assert r.json()["safety_copy"].startswith("pre-restore-")
    # Everyone is signed out, the old account still works, the later one is gone.
    assert user.get("/api/auth/me").status_code == 401
    assert later.get("/api/auth/me").status_code == 401
    c = make_client()
    assert c.post("/api/auth/login", json={"username": me, "password": "correct horse 1"}).status_code == 200
    assert c.get(f"/api/attempts/{a}/results").status_code == 200
    assert make_client().post("/api/auth/login", json={"username": name, "password": "correct horse 1"}).status_code == 401
    # The safety copy holds the database as it was just before the restore.
    files = c.get("/api/system/backups").json()["files"]
    assert any(x["name"] == r.json()["safety_copy"] for x in files)


def test_restore_rejects_bad_files(user, tmp_path):
    assert user.post("/api/system/restore/check", content=b"hello world, not a database").status_code == 422
    assert user.post("/api/system/restore/check", content=b"").status_code == 400
    other = tmp_path / "other.db"
    con = sqlite3.connect(other)
    con.execute("create table t (x)")
    con.commit()
    con.close()
    r = user.post("/api/system/restore/check", content=other.read_bytes())
    assert r.status_code == 422 and "Missing tables" in r.json()["detail"]
    f = _backup(user, tmp_path)
    con = sqlite3.connect(f)
    con.execute("update alembic_version set version_num = 'future'")
    con.commit()
    con.close()
    r = user.post("/api/system/restore/check", content=f.read_bytes())
    assert r.status_code == 422 and "database version" in r.json()["detail"]
    # A bad file never reaches the live database: the user stays signed in.
    assert user.post("/api/system/restore", content=b"nope", headers=C).status_code == 422
    assert user.get("/api/auth/me").status_code == 200


def test_restore_needs_confirmation_and_sign_in(user, tmp_path):
    f = _backup(user, tmp_path)
    assert user.post("/api/system/restore", content=f.read_bytes()).status_code == 400
    assert make_client().post("/api/system/restore", content=f.read_bytes(), headers=C).status_code == 401
    assert user.get("/api/auth/me").status_code == 200
