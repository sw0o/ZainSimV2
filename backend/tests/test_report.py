"""Study report: content, security headers and access rules."""
from conftest import key_of, make_client, opn, put, right_value, solve, start


def finished(user, db, wrong_at=(2, 3)):
    a = start(user, 1, "exam")
    solve(user, db, a, [p for p in range(1, 13) if p not in wrong_at])
    for p in wrong_at:
        v = key_of(db, opn(user, a, p)["question"]["code"])
        if v.type in ("single", "multi", "exhibit"):
            bad = [o["id"] for o in v.public["body"]["options"] if o["id"] not in v.key["correct"]]
            put(user, a, p, {"selected": bad[:len(v.key["correct"])]})
    assert user.post(f"/api/attempts/{a}/submit").status_code == 200
    return a


def test_report_matches_results(user, db):
    a = finished(user, db)
    res = user.get(f"/api/attempts/{a}/results").json()
    d = user.get(f"/api/attempts/{a}/report.json").json()
    s = d["summary"]
    assert s["technical"] == res["analysis"]["technical"] and s["fully_correct"] == res["analysis"]["fully_correct"]
    wrong = [q["pos"] for q in res["questions"] if not q["correct"]]
    assert d["missed_n"] == len(wrong) and [m["pos"] for m in d["missed"]] == wrong
    assert all(m["explanation"] and m["pages"] for m in d["missed"])
    assert d["report_id"].startswith("ZS-") and d["report_id"] == user.get(f"/api/attempts/{a}/report.json").json()["report_id"]
    assert sum(t["n"] for t in d["by_type"]) == res["analysis"]["n"]
    assert user.get(f"/api/attempts/{a}/report.json?missed=false").json()["missed"] == []


def test_missed_option_question_shows_both_answers(user, db):
    a = finished(user, db, wrong_at=(1, 2, 3, 4, 5))
    d = user.get(f"/api/attempts/{a}/report.json").json()
    opt = [m for m in d["missed"] if m["answer"]["kind"] == "options" and m["answered"]]
    assert opt, "expected at least one answered option question"
    for m in opt:
        o = m["answer"]["options"]
        assert any(x["right"] for x in o) and any(x["mine"] and not x["right"] for x in o)


def test_report_html_is_self_contained_and_escaped(user, db):
    a = finished(user, db)
    r = user.get(f"/api/attempts/{a}/report.html")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "default-src 'none'" in r.headers["content-security-policy"]
    h = r.text
    assert "Study Report" in h and "Missed questions" in h and "Skill-by-skill breakdown" in h and "Save as PDF" in h
    assert "http://" not in h and "https://" not in h and "<link" not in h and "src=" not in h
    assert "<script>alert" not in h
    dl = user.get(f"/api/attempts/{a}/report.html?download=true")
    assert "attachment" in dl.headers["content-disposition"]


def test_report_escapes_display_name(db):
    import uuid
    c = make_client()
    assert c.post("/api/auth/register", json={"username": f"x{uuid.uuid4().hex[:8]}", "display_name": "<script>alert(1)</script>", "password": "correct horse 1"}).status_code == 201
    a = start(c, 2, "try")
    c.post(f"/api/attempts/{a}/submit")
    h = c.get(f"/api/attempts/{a}/report.html").text
    assert "<script>alert(1)</script>" not in h and "&lt;script&gt;alert(1)&lt;/script&gt;" in h


def test_report_needs_closed_own_attempt(user, db):
    a = start(user, 1, "try")
    assert user.get(f"/api/attempts/{a}/report.html").status_code == 409
    user.post(f"/api/attempts/{a}/submit")
    assert user.get(f"/api/attempts/{a}/report.html").status_code == 200
    assert make_client().get(f"/api/attempts/{a}/report.html").status_code == 401
    import uuid
    other = make_client()
    other.post("/api/auth/register", json={"username": f"o{uuid.uuid4().hex[:8]}", "display_name": "Other", "password": "correct horse 1"})
    assert other.get(f"/api/attempts/{a}/report.html").status_code in (403, 404)


def test_retest_report(user, db):
    r = user.post("/api/retests", json={"skills": ["ospf.cost"], "size": 3}).json()
    solve(user, db, r["id"], range(1, 2))
    user.post(f"/api/attempts/{r['id']}/submit")
    h = user.get(f"/api/attempts/{r['id']}/report.html")
    assert h.status_code == 200 and "Targeted retest" in h.text
