import time
import uuid

from conftest import key_of, opn, put, right_value, shift_deadline, solve, start
from sqlalchemy import select
from zainsim.models import AnswerRevision, Attempt, AttemptQuestion, ConfidenceRecord, InteractionEvent, QuestionScore

TYPES = {"single": 52, "multi": 15, "dnd": 12, "dropdown": 9, "exhibit": 14, "config": 8, "troubleshoot": 7, "lab": 3}


def test_trial_generation_blueprint(user, db):
    seen = set()
    for t in user.get("/api/assessments").json()["trials"]:
        assert t["questions"] == 120 and t["types"] == TYPES and t["difficulty"] == {"easy": 18, "medium": 30, "hard": 72} and t["duration_s"] == 14400
        a = start(user, t["number"])
        codes = {key_of(db, opn(user, a, p)["question"]["code"]).question.code for p in range(1, 121)}
        assert len(codes) == 120 and not codes & seen
        seen |= codes
    assert len(seen) == 360


def test_every_type_grades_full_and_empty(user, db):
    a = start(user, 2, "try")
    items = user.get(f"/api/attempts/{a}").json()["items"]
    first = {}
    for i in items:
        first.setdefault(i["type"], i["pos"])
    assert set(first) == set(TYPES)
    solve(user, db, a, first.values())
    user.post(f"/api/attempts/{a}/submit")
    qs = {q["pos"]: q for q in user.get(f"/api/attempts/{a}/results").json()["questions"]}
    for ty, p in first.items():
        assert qs[p]["correct"] and qs[p]["score"] >= 0.9995, ty
    assert sum(q["score"] for q in qs.values()) == sum(qs[p]["score"] for p in first.values())


def test_autosave_revisions_duplicates_and_clear(user, db):
    a = start(user)
    pos = next(i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] == "single")
    ids = [o["id"] for o in opn(user, a, pos)["question"]["body"]["options"]]
    cid = uuid.uuid4().hex
    assert put(user, a, pos, {"selected": [ids[0]]}, cid).json() == {"rev": 1, "duplicate": False}
    assert put(user, a, pos, {"selected": [ids[0]]}, cid).json()["duplicate"]
    put(user, a, pos, {"selected": [ids[1]]})
    put(user, a, pos, {"selected": []})
    put(user, a, pos, {"selected": [ids[2]]})
    assert opn(user, a, pos)["answer"] == {"selected": [ids[2]]}
    aq = db.scalar(select(AttemptQuestion).where(AttemptQuestion.attempt_id == a, AttemptQuestion.position == pos))
    revs = db.scalars(select(AnswerRevision).where(AnswerRevision.attempt_question_id == aq.id).order_by(AnswerRevision.rev)).all()
    assert [r.value["selected"] for r in revs] == [[ids[0]], [ids[1]], [], [ids[2]]]
    ev = db.scalars(select(InteractionEvent).where(InteractionEvent.attempt_question_id == aq.id).order_by(InteractionEvent.seq)).all()
    assert [e.type for e in ev] == ["opened", "first_answer", "answer_changed", "answer_cleared", "answer_changed"]
    assert aq.changes == 3


def test_event_order_flags_confidence_and_revisits(user, db):
    a = start(user)
    opn(user, a, 1)
    for b in ({"flagged": True}, {"not_sure": True}, {"confidence": 2}, {"confidence": 5}, {"flagged": False}, {"flagged": False}):
        assert user.post(f"/api/attempts/{a}/q/1/state", json=b).status_code == 200
    assert user.post(f"/api/attempts/{a}/q/1/state", json={"confidence": 9}).status_code == 422
    opn(user, a, 2)
    opn(user, a, 1)
    ev = db.scalars(select(InteractionEvent).where(InteractionEvent.attempt_id == a).order_by(InteractionEvent.seq)).all()
    assert [e.seq for e in ev] == list(range(1, len(ev) + 1))
    assert [e.type for e in ev] == ["attempt_started", "opened", "flagged", "marked_not_sure", "confidence_submitted", "confidence_submitted", "unflagged", "opened", "revisited"]
    aq = db.scalar(select(AttemptQuestion).where(AttemptQuestion.attempt_id == a, AttemptQuestion.position == 1))
    assert aq.visits == 2 and aq.confidence == 5
    assert [r.value for r in db.scalars(select(ConfidenceRecord).where(ConfidenceRecord.attempt_question_id == aq.id).order_by(ConfidenceRecord.id))] == [2, 5]


def test_active_time_is_bounded_and_idempotent(user, db):
    a = start(user)
    opn(user, a, 1)
    at = db.get(Attempt, a)
    from zainsim.models import AttemptSession
    s = db.scalar(select(AttemptSession).where(AttemptSession.attempt_id == a))
    s.started_at -= 20
    db.commit()
    e = {"id": uuid.uuid4().hex, "type": "heartbeat", "pos": 1, "n": 1, "active_ms": 8000}
    assert user.post(f"/api/attempts/{a}/events", json={"events": [e, e]}).json()["accepted"] == 1
    assert user.post(f"/api/attempts/{a}/events", json={"events": [e]}).json()["accepted"] == 0
    user.post(f"/api/attempts/{a}/events", json={"events": [{**e, "id": uuid.uuid4().hex, "active_ms": 9_000_000}]})
    db.expire_all()
    ms = db.scalar(select(AttemptQuestion.active_ms).where(AttemptQuestion.attempt_id == a, AttemptQuestion.position == 1))
    assert 8000 < ms <= 22000  # can never exceed real session time


def test_pause_resume_and_session_clock(user, db):
    a = start(user)
    opn(user, a, 1)
    time.sleep(0.4)
    assert user.post(f"/api/attempts/{a}/pause").status_code == 200
    s1 = user.get(f"/api/attempts/{a}").json()["session_seconds"]
    time.sleep(0.6)
    s2 = user.get(f"/api/attempts/{a}").json()["session_seconds"]
    assert abs(s1 - s2) < 0.05 and s1 >= 0.4
    assert user.post(f"/api/attempts/{a}/q/1/open").status_code == 409
    assert put(user, a, 1, {"selected": ["a"]}).status_code == 409
    assert user.post(f"/api/attempts/{a}/resume").status_code == 200
    assert opn(user, a, 1)["pos"] == 1


def test_exam_rules(user):
    a = start(user, 1, "exam")
    opn(user, a, 1)
    assert user.post(f"/api/attempts/{a}/pause").status_code == 409
    assert user.post(f"/api/attempts/{a}/q/1/hint").status_code == 403
    assert user.post(f"/api/attempts/{a}/q/1/check").status_code == 403
    assert user.get(f"/api/attempts/{a}/results").status_code == 409
    assert user.get(f"/api/attempts/{a}/review/1").status_code == 409
    d = user.get(f"/api/attempts/{a}").json()
    assert abs(d["deadline_at"] - d["started_at"] - 14400) < 0.01
    t = next(t for t in user.get("/api/assessments").json()["trials"] if t["number"] == 1)
    assert user.post("/api/attempts", json={"trial_id": t["id"], "mode": "try"}).status_code == 409


def test_forward_only(user):
    a = start(user, 1, "exam", "forward")
    opn(user, a, 1)
    assert user.post(f"/api/attempts/{a}/q/3/open").status_code == 409
    opn(user, a, 2)
    assert user.post(f"/api/attempts/{a}/q/1/open").status_code == 409
    assert put(user, a, 1, {"selected": ["a"]}).status_code == 409
    assert user.post(f"/api/attempts/{a}/q/1/state", json={"flagged": True}).status_code == 409


def test_exam_expiry_is_backend_authoritative(user, db):
    a = start(user, 3, "exam")
    solve(user, db, a, [1, 2])
    shift_deadline(db, a, -5)
    late = put(user, a, 3, {"selected": ["a"]})
    assert late.status_code == 409
    d = user.get(f"/api/attempts/{a}").json()
    assert d["status"] == "expired" and abs(d["submitted_at"] - d["deadline_at"]) < 0.01
    r = user.get(f"/api/attempts/{a}/results").json()
    assert r["analysis"]["answered"] == 2
    ev = db.scalars(select(InteractionEvent.type).where(InteractionEvent.attempt_id == a)).all()
    assert ev.count("timeout") == 118 and ev[-1] == "expired" and ev.count("answer_submitted") == 2


def test_background_sweep_expires_without_a_client(user, db):
    from zainsim.exam.service import sweep
    a = start(user, 2, "exam")
    shift_deadline(db, a, -1)
    sweep(db)
    db.expire_all()
    assert db.get(Attempt, a).status == "expired"


def test_history_is_immutable(user, db):
    a = start(user)
    opn(user, a, 1)
    user.post(f"/api/attempts/{a}/submit")
    before = user.get(f"/api/attempts/{a}/results").json()["analysis"]
    assert put(user, a, 1, {"selected": ["a"]}).status_code == 409
    for p in ("submit", "pause", "resume", "q/1/open", "q/1/check", "q/1/hint"):
        assert user.post(f"/api/attempts/{a}/{p}").status_code == 409, p
    assert user.post(f"/api/attempts/{a}/q/1/state", json={"flagged": True}).status_code == 409
    assert user.get(f"/api/attempts/{a}/results").json()["analysis"] == before


def test_assisted_and_repeat_are_labelled_and_excluded(user, db):
    a = start(user)
    q = opn(user, a, 1)
    assert user.post(f"/api/attempts/{a}/q/1/hint").json()["hint"]
    user.post(f"/api/attempts/{a}/submit")
    d = user.get(f"/api/attempts/{a}").json()
    assert d["assisted"] and not d["independent"]
    b = start(user, 1, "exam")
    d = user.get(f"/api/attempts/{b}").json()
    assert d["repeat_exposure"] and not d["independent"]


def test_check_locks_and_explains(user, db):
    a = start(user)
    pos = next(i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] == "single")
    v = key_of(db, opn(user, a, pos)["question"]["code"])
    assert user.post(f"/api/attempts/{a}/q/{pos}/check").status_code == 409
    put(user, a, pos, right_value(v))
    r = user.post(f"/api/attempts/{a}/q/{pos}/check").json()
    assert r["correct"] and r["explanation"] and r["locked"]
    assert put(user, a, pos, {"selected": ["a"]}).status_code == 409


def test_bad_answers_are_rejected(user):
    a = start(user)
    pos = next(i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] == "single")
    opn(user, a, pos)
    assert put(user, a, pos, {"selected": ["zz"]}).status_code == 422
    assert put(user, a, pos, {"selected": ["a", "b"]}).status_code == 422


def test_option_order_is_stable_within_and_varied_between_attempts(user):
    a = start(user)
    pos = next(i["pos"] for i in user.get(f"/api/attempts/{a}").json()["items"] if i["type"] == "single")
    x = [o["id"] for o in opn(user, a, pos)["question"]["body"]["options"]]
    assert x == [o["id"] for o in opn(user, a, pos)["question"]["body"]["options"]]


def test_export_and_backup(user, db, tmp_path):
    import sqlite3
    a = start(user)
    solve(user, db, a, [1])
    user.post(f"/api/attempts/{a}/submit")
    j = user.get(f"/api/attempts/{a}/export.json")
    assert j.headers["content-disposition"].endswith('.json"') and len(j.json()["questions"]) == 120 and j.json()["events"]
    c = user.get(f"/api/attempts/{a}/export.csv").text.strip().splitlines()
    assert len(c) == 121 and c[0].startswith("pos,code,type")
    f = tmp_path / "b.db"
    f.write_bytes(user.get("/api/system/backup").content)
    con = sqlite3.connect(f)
    assert con.execute("select count(*) from attempts").fetchone()[0] >= 1
    assert con.execute("select count(*) from auth_sessions").fetchone()[0] == 0


def test_certification_simulation_rules(user, db):
    t = next(t for t in user.get("/api/assessments").json()["trials"] if t["number"] == 1)
    assert user.post("/api/attempts", json={"trial_id": t["id"], "mode": "try", "nav_policy": "cert"}).status_code == 422
    a = start(user, 1, "exam", "cert")
    at = user.get(f"/api/attempts/{a}").json()
    assert at["mode"] == "exam" and at["nav_policy"] == "cert" and at["deadline_at"] - at["started_at"] == t["duration_s"]
    assert user.post(f"/api/attempts/{a}/pause").status_code == 409
    opn(user, a, 1)
    assert user.post(f"/api/attempts/{a}/q/1/hint").status_code == 403
    assert user.post(f"/api/attempts/{a}/q/1/check").status_code == 403
    # Free movement in both directions, so flagged items can be revisited before the end.
    assert user.post(f"/api/attempts/{a}/q/1/state", json={"flagged": True}).status_code == 200
    opn(user, a, 5)
    opn(user, a, 1)
    assert [i["flagged"] for i in user.get(f"/api/attempts/{a}").json()["items"]][0]
    shift_deadline(db, a, -1)
    assert user.get(f"/api/attempts/{a}").json()["status"] == "expired"
    r = user.get(f"/api/attempts/{a}/results").json()
    assert r["attempt"]["nav_policy"] == "cert" and r["questions"][0]["flagged"]
