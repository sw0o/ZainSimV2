"""Exam generation: at least 120 mixed tasks, different on every attempt."""
from collections import Counter

from conftest import start
from sqlalchemy import select
from zainsim.exam import generator as gen
from zainsim.models import AttemptQuestion, QuestionVersion

PRACTICAL = {"config", "troubleshoot", "lab"}


def form(db, a):
    return [v for v in db.scalars(select(QuestionVersion).join(AttemptQuestion, AttemptQuestion.question_version_id == QuestionVersion.id)
                                   .where(AttemptQuestion.attempt_id == a).order_by(AttemptQuestion.position)).all()]


def mixed(c, mode="try"):
    r = c.post("/api/mixed", json={"mode": mode})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_extra_pool_is_loaded(db):
    from zainsim.models import Question
    assert db.scalar(select(Question).where(Question.pool == "extra")) is not None


def test_repeat_trial_order_and_tasks_differ(user, db):
    a = start(user, 1)
    user.post(f"/api/attempts/{a}/submit")
    b = start(user, 1)
    fa, fb = form(db, a), form(db, b)
    assert len(fa) >= 120 and len(fb) >= 120
    assert [v.type for v in fa] != [v.type for v in fb] or [v.id for v in fa] != [v.id for v in fb]
    assert Counter(v.type for v in fa) == Counter(v.type for v in fb)  # blueprint kept
    ids_a = {v.question_id for v in fa}
    swapped = [v for v in fb if v.question_id not in ids_a]
    assert len(swapped) >= 52  # every single-choice and practical slot had an unseen substitute
    assert {v.type for v in swapped} <= {"single"} | PRACTICAL
    assert len({v.question_id for v in fb}) == len(fb)


def test_first_trial_form_is_reordered_but_same_tasks(db):
    import random
    from zainsim.models import Trial, User
    u, t = db.scalar(select(User)), db.scalar(select(Trial).order_by(Trial.number))
    seen = gen.exposure(db, u)
    one = [v.question_id for v in gen.arrange(gen.trial_form(db, u, t, random.Random(1)), random.Random(1))]
    two = [v.question_id for v in gen.arrange(gen.trial_form(db, u, t, random.Random(2)), random.Random(2))]
    assert len(one) == 120 and one != two
    if not any(seen[q] for q in one):
        assert set(one) == set(two)


def test_mixed_exam_blueprint_variety_and_spread(user, db):
    a = mixed(user)
    fa = form(db, a)
    assert len(fa) >= 120 and len({v.question_id for v in fa}) == len(fa)
    types = Counter(v.type for v in fa)
    assert set(types) == {"single", "multi", "dnd", "dropdown", "exhibit", "config", "troubleshoot", "lab"}
    assert types["single"] + types["multi"] + types["dnd"] + types["dropdown"] + types["exhibit"] >= 100
    fams = Counter((v.verification or {}).get("family") for v in fa)
    fams.pop(None, None)
    assert all(n <= gen.FAMILY_CAP for n in fams.values())
    pos = [i for i, v in enumerate(fa) if v.type in PRACTICAL]
    assert max(b - a for a, b in zip(pos, pos[1:])) <= 20  # practical tasks spread through the exam
    assert user.post("/api/mixed", json={"mode": "try"}).status_code == 409  # one open mixed exam
    user.post(f"/api/attempts/{a}/submit")
    b = mixed(user)
    fb = form(db, b)
    overlap = {v.question_id for v in fa} & {v.question_id for v in fb}
    assert len(overlap) < 40  # unseen tasks first
    d = user.get(f"/api/attempts/{b}").json()
    assert d["kind"] == "mixed" and not d["independent"]
    assert user.get("/api/assessments").json()["mixed"]["attempts"]


def test_arrange_limits_same_domain_neighbours(user, db):
    a = mixed(user)
    fa = form(db, a)
    same = sum(x.domain == y.domain for x, y in zip(fa, fa[1:]))
    assert same <= 12
