"""Whole-system checks through the HTTP API."""
from conftest import key_of, opn, put, right_value, solve, start


def test_perfect_trials_validate_across_trials(user, db):
    for n in (1, 2):
        a = start(user, n, "exam")
        solve(user, db, a, range(1, 121))
        assert user.post(f"/api/attempts/{a}/submit").status_code == 200
        r = user.get(f"/api/attempts/{a}/results").json()
        bad = [(q["code"], q["score"]) for q in r["questions"] if not q["correct"]]
        assert not bad, bad
        assert r["analysis"]["technical"] == 100 and r["analysis"]["practical"] == 100 and r["benchmarks"]["absolute"]["passed"]
        assert len(r["analysis"]["segments"]) == 4
    b = user.get("/api/analytics/benchmarks").json()
    assert b["cross_trial"]["validated"] and b["personal"]["progress"] == 0
    s = user.get("/api/analytics/skills").json()["skills"]
    assert any("Mastered" in x["labels"] for x in s) and all(x["why"] for x in s)
    # a repeated perfect attempt must not count as new independent evidence
    obs = {x["code"]: x["observations"] for x in s}
    # (Repeat forms swap seen tasks for unseen ones; only the tasks seen before are solved here.)
    a = start(user, 1, "exam")
    old = [i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] not in ("single", "config", "troubleshoot", "lab")][:5]
    solve(user, db, a, old)
    user.post(f"/api/attempts/{a}/submit")
    assert {x["code"]: x["observations"] for x in user.get("/api/analytics/skills").json()["skills"]} == obs
    assert user.get("/api/analytics/benchmarks").json()["cross_trial"]["validated"]


def test_trial3_is_solvable(user, db):
    a = start(user, 3, "exam", "forward")
    solve(user, db, a, range(1, 121))
    user.post(f"/api/attempts/{a}/submit")
    r = user.get(f"/api/attempts/{a}/results").json()
    assert not [(q["code"], q["score"]) for q in r["questions"] if not q["correct"]]


def test_empty_attempt_scores_zero(user):
    a = start(user, 1, "exam")
    user.post(f"/api/attempts/{a}/submit")
    r = user.get(f"/api/attempts/{a}/results").json()
    assert r["analysis"]["technical"] == 0 and r["analysis"]["completion"] == 0 and not r["benchmarks"]["absolute"]["passed"]


def test_retest_uses_fresh_items_first(user, db):
    r = user.post("/api/retests", json={"skills": ["stp.designated", "sub.vlsm", "ospf.cost"], "size": 9})
    assert r.status_code == 201, r.text
    a = r.json()["id"]
    codes = [opn(user, a, p)["question"]["code"] for p in range(1, r.json()["n"] + 1)]
    assert len(codes) == 9 and all(c.startswith("R-") for c in codes)
    solve(user, db, a, range(1, 10))
    user.post(f"/api/attempts/{a}/submit")
    d = user.get(f"/api/attempts/{a}").json()
    assert d["technical"] == 100 and d["practical"] is None and not d["independent"]
    r2 = user.post("/api/retests", json={"skills": ["ospf.cost"], "size": 3}).json()
    assert not set(opn(user, r2["id"], p)["question"]["code"] for p in range(1, r2["n"] + 1)) & set(codes)


def test_review_timeline_and_errors(user, db):
    a = start(user)
    for p in range(1, 121):
        v = key_of(db, opn(user, a, p)["question"]["code"])
        if v.type == "single" and v.key["misconceptions"]:
            wrong = next(iter(v.key["misconceptions"]))
            put(user, a, p, {"selected": [wrong]})
            put(user, a, p, right_value(v))
            put(user, a, p, {"selected": [wrong]})
            break
    user.post(f"/api/attempts/{a}/submit")
    r = user.get(f"/api/attempts/{a}/review/{p}").json()
    assert not r["correct"] and r["errors"] and r["timing"]["changes"] == 2 and r["first_correct"] is False
    assert [e["type"] for e in r["events"]] == ["opened", "first_answer", "answer_changed", "answer_changed", "answer_submitted"]
    assert r["pages"] and r["explanation"] and r["key"]["correct"] == v.key["correct"]
