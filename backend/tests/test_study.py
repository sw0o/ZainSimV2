"""Study plan: spaced-review schedule, review sessions, activity streak, report and exports."""
import time
from datetime import datetime

from conftest import key_of, opn, put, right_value, start
from zainsim.models import Attempt, AttemptQuestion
from zainsim.study import engine as st

DAY = st.DAY


def row(qid, t, correct, assisted=False, pos=1):
    return {"qid": qid, "code": f"Q{qid}", "type": "single", "domain": "fund", "skills": ["fund.osi"], "pages": [[10, 14]],
            "submitted_at": t, "pos": pos, "correct": correct, "assisted": assisted}


def test_schedule_leitner_rules():
    t0 = 1_000_000.0
    deck = st.schedule([row(1, t0, True), row(2, t0, False)])
    assert 1 not in deck, "a question answered correctly the first time never enters the deck"
    assert deck[2]["box"] == 0 and deck[2]["due_at"] == t0
    deck = st.schedule([row(2, t0, False), row(2, t0 + DAY, True), row(2, t0 + 2 * DAY, True)])
    assert deck[2]["box"] == 2 and deck[2]["due_at"] == t0 + 2 * DAY + st.INTERVALS_DAYS[2] * DAY
    deck = st.schedule([row(2, t0, False), row(2, t0 + DAY, True), row(2, t0 + 2 * DAY, False)])
    assert deck[2]["box"] == 0 and deck[2]["lapses"] == 1
    deck = st.schedule([row(2, t0, False), row(2, t0 + DAY, True, assisted=True)])
    assert deck[2]["box"] == 0, "an assisted correct answer does not promote"
    rows = [row(2, t0, False)] + [row(2, t0 + i * DAY, True) for i in range(1, st.RETIRED + 1)]
    assert st.schedule(rows)[2]["due_at"] is None, "a correct answer in the last box retires the question"


def _answer_first(c, db, a, n, right):
    """Answer the first n non-practical tasks (forms are shuffled per attempt, so positions vary)."""
    done = 0
    for p in range(1, 121):
        if done == n:
            break
        q = opn(c, a, p)
        v = key_of(db, q["question"]["code"])
        if v.type in ("config", "troubleshoot", "lab"):
            continue
        done += 1
        val = right_value(v)
        if not right:
            val = {"selected": []} if "selected" in val else None
        if val is not None:
            assert put(c, a, p, val).status_code == 200


def test_review_session_promotes_missed_questions(user, db):
    a = start(user, 1, "try")
    user.post(f"/api/attempts/{a}/submit")
    d = user.get("/api/study/deck").json()
    assert d["tracked"] >= 100 and len(d["due"]) == d["tracked"] and d["boxes"][0]["n"] == d["tracked"]
    assert d["forecast"][0]["n"] == d["tracked"]
    r = user.post("/api/study/review", json={"size": 5})
    assert r.status_code == 201, r.text
    rv = r.json()
    assert rv["title"] == "Spaced review" and rv["n"] == 5 and not rv["independent"]
    assert user.post("/api/study/review", json={"size": 5}).status_code == 409, "only one open review at a time"
    codes = [opn(user, rv["id"], p)["question"]["code"] for p in range(1, 6)]
    assert codes == [q["code"] for q in d["due"][:5]]
    for p in range(1, 6):
        v = key_of(db, codes[p - 1])
        if v.type not in ("config", "troubleshoot", "lab"):
            assert put(user, rv["id"], p, right_value(v)).status_code == 200
    user.post(f"/api/attempts/{rv['id']}/submit")
    d2 = user.get("/api/study/deck").json()
    promoted = [q for q in d2["scheduled"] if q["code"] in codes]
    assert promoted and all(q["box"] == 1 for q in promoted)
    assert len(d2["due"]) == d["tracked"] - len(promoted)


def test_review_with_nothing_due(user):
    assert user.get("/api/study/deck").json()["tracked"] == 0
    assert user.post("/api/study/review", json={"size": 5}).status_code == 409


def test_activity_streak(user, db):
    a = start(user, 1, "try")
    _answer_first(user, db, a, 3, True)
    act = user.get("/api/study/activity?goal=2").json()
    assert act["today"]["answered"] >= 2 and act["today"]["goal_met"]
    assert act["streak"]["current"] == 1 and act["streak"]["alive_today"]
    # move the answers to the two previous days: the streak runs 1 (today) + 2 (backdated)
    aqs = db.query(AttemptQuestion).join(Attempt).filter(Attempt.id == a, AttemptQuestion.first_answer_at.isnot(None)).all()
    for i, aq in enumerate(aqs[:2], 1):
        aq.first_answer_at = time.time() - i * DAY
    db.commit()
    act = user.get("/api/study/activity").json()
    assert act["streak"]["current"] == 3 and act["streak"]["best"] == 3
    assert act["days"][-1]["date"] == datetime.now().date().isoformat()
    assert datetime.fromisoformat(act["days"][0]["date"]).weekday() == 6, "heatmap weeks start on Sunday"


def test_report_and_exports(user):
    a = start(user, 2, "exam")
    user.post(f"/api/attempts/{a}/submit")
    rep = user.get("/api/study/report").json()
    assert rep["attempts"][0]["id"] == a and rep["deck"]["due"] > 0 and len(rep["domains"]) and rep["skills"]
    for name in ("attempts", "skills", "review"):
        r = user.get(f"/api/study/export/{name}.csv")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
        assert len(r.text.strip().splitlines()) >= 2, name
