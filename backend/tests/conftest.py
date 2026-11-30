import os
import tempfile
import time
import uuid

_d = tempfile.mkdtemp(prefix="zainsim-test-")
os.environ["ZAINSIM_DATA"] = _d
os.environ["ZAINSIM_DB"] = f"sqlite:///{_d}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from zainsim import manage  # noqa: E402
from zainsim.db import SessionLocal  # noqa: E402
from zainsim.main import app  # noqa: E402

H = {"X-ZainSim": "1"}


@pytest.fixture(scope="session", autouse=True)
def database():
    manage.migrate()
    manage.seed_bank()


@pytest.fixture(autouse=True)
def patient_candidate(monkeypatch):
    """Protocol timers run on real time in the app. Tests play a candidate who waits
    a minute between commands, so STP listening/learning has finished when they verify."""
    from zainsim.labs.provider import SIM
    t = [0.0]

    def clock():
        t[0] += 60
        return t[0]
    monkeypatch.setattr(SIM, "clock", clock)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def make_client():
    return TestClient(app, headers=H, base_url="http://localhost")


@pytest.fixture
def user():
    c = make_client()
    r = c.post("/api/auth/register", json={"username": f"u{uuid.uuid4().hex[:10]}", "display_name": "Test", "password": "correct horse 1"})
    assert r.status_code == 201, r.text
    return c


def start(c, number=1, mode="try", nav="free"):
    t = next(t for t in c.get("/api/assessments").json()["trials"] if t["number"] == number)
    r = c.post("/api/attempts", json={"trial_id": t["id"], "mode": mode, "nav_policy": nav})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def put(c, a, pos, value, cid=None):
    return c.put(f"/api/attempts/{a}/q/{pos}/answer", json={"value": value, "client_id": cid or uuid.uuid4().hex})


def opn(c, a, pos):
    r = c.post(f"/api/attempts/{a}/q/{pos}/open")
    assert r.status_code == 200, r.text
    return r.json()


def key_of(db, code):
    from sqlalchemy import select
    from zainsim.models import Question, QuestionVersion
    return db.scalar(select(QuestionVersion).join(Question).where(Question.code == code, QuestionVersion.active.is_(True)))


def right_value(v):
    k = v.key
    if "correct" in k:
        return {"selected": k["correct"]}
    if "map" in k:
        return {"map": k["map"]}
    if "order" in k:
        return {"order": k["order"]}
    if "blanks" in k:
        return {"blanks": k["blanks"]}
    if v.type == "troubleshoot":
        return {"cause": k["cause"], "explanation": "x"}
    if v.type == "lab":
        return {"doc": {i: a[0] for i, a in k["doc"].items()}}
    return None


def play(c, a, pos, v):
    import re
    base = f"/api/attempts/{a}/q/{pos}/lab"
    assert c.post(base).status_code == 200
    kinds = {n: d["kind"] for n, d in v.key["topology"]["devices"].items()}
    for dev, lines in v.key["reference"]:
        pre = []
        if kinds[dev] != "pc":
            pre = ["end", "enable"]
            if not re.match(r"show|ping|trace|clear|copy", lines[0]):
                pre.append("configure terminal")
        for ln in pre + lines:
            r = c.post(base + "/exec", json={"device": dev, "line": ln})
            assert r.status_code == 200, r.text


def solve(c, db, a, positions):
    for p in positions:
        q = opn(c, a, p)
        v = key_of(db, q["question"]["code"])
        if v.type in ("config", "troubleshoot", "lab"):
            play(c, a, p, v)
        val = right_value(v)
        if val:
            r = put(c, a, p, val)
            assert r.status_code == 200, r.text


def shift_deadline(db, a, seconds):
    from zainsim.models import Attempt
    at = db.get(Attempt, a)
    at.deadline_at = time.time() + seconds
    db.commit()
