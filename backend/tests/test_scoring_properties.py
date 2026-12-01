"""Randomised invariants for the scoring, grading and mastery rules. Seeds are fixed so a
failure reproduces; each case prints its seed."""
import random

import pytest
from zainsim.analytics import engine as an
from zainsim.grading.grade import LAB_RUBRIC, TS_RUBRIC, grade, is_complete, is_empty
from zainsim.grading.scoring import CATEGORY, DIFFICULTY, efficiency, score_attempt, weighted

TYPES = list(CATEGORY)
SEEDS = range(40)


def rand_rows(rng, n=None):
    return [{"type": rng.choice(TYPES), "difficulty": rng.choice(list(DIFFICULTY)), "score": rng.choice([0, 0.25, 0.5, 1, rng.random()])}
            for _ in range(n or rng.randint(1, 60))]


@pytest.mark.parametrize("seed", SEEDS)
def test_score_attempt_bounds_order_and_scale(seed):
    rng = random.Random(seed)
    rows = rand_rows(rng)
    s = score_attempt(rows)
    assert 0 <= s["technical"] <= 100
    assert s["practical"] is None or 0 <= s["practical"] <= 100
    assert all(0 <= v <= 100 for v in s["categories"].values())
    shuffled = rows[:]
    rng.shuffle(shuffled)
    assert score_attempt(shuffled) == s, "order of items must not matter"
    assert score_attempt(rows * 3) == s, "repeating the same mix must not change the result"
    has_practical = any(CATEGORY[r["type"]] != "knowledge" for r in rows)
    assert (s["practical"] is not None) == has_practical


@pytest.mark.parametrize("seed", SEEDS)
def test_improving_one_item_never_lowers_the_score(seed):
    rng = random.Random(seed)
    rows = rand_rows(rng)
    i = rng.randrange(len(rows))
    better = [dict(r) for r in rows]
    better[i]["score"] = 1.0
    a, b = score_attempt(rows), score_attempt(better)
    assert b["technical"] >= a["technical"] - 1e-9
    assert all(b["categories"][c] >= a["categories"][c] - 1e-9 for c in a["categories"])


def test_all_correct_and_all_wrong_extremes():
    rows = [{"type": t, "difficulty": d, "score": 1} for t in TYPES for d in DIFFICULTY]
    assert score_attempt(rows)["technical"] == 100 and score_attempt(rows)["practical"] == 100
    zero = [dict(r, score=0) for r in rows]
    assert score_attempt(zero)["technical"] == 0 and score_attempt(zero)["practical"] == 0
    assert score_attempt([]) == {"technical": 0.0, "practical": None, "categories": {}}


@pytest.mark.parametrize("seed", SEEDS)
def test_weighted_mean_stays_between_min_and_max(seed):
    rng = random.Random(seed)
    items = [(rng.choice(list(DIFFICULTY)), rng.random()) for _ in range(rng.randint(1, 30))]
    v = weighted(items)
    assert min(s for _, s in items) - 1e-12 <= v <= max(s for _, s in items) + 1e-12
    assert weighted([]) is None


def test_hard_items_weigh_more_than_easy():
    assert weighted([("hard", 1), ("easy", 0)]) > 0.5 > weighted([("hard", 0), ("easy", 1)])


def test_efficiency_ignores_unanswered_and_untimed():
    base = [{"answered": True, "active_ms": 20_000, "est_seconds": 10}]
    noise = [{"answered": False, "active_ms": 99_000, "est_seconds": 10}, {"answered": True, "active_ms": 0, "est_seconds": 10}]
    assert efficiency(base) == efficiency(base + noise) == {"ratio": 0.5, "answered": 1}
    assert efficiency(noise) == {"ratio": None, "answered": 0}


# ---------------------------------------------------------------- objective grading
OPTS = list("abcdef")


@pytest.mark.parametrize("seed", SEEDS)
def test_multi_select_partial_credit_rules(seed):
    rng = random.Random(seed)
    k = rng.randint(2, 4)
    correct = rng.sample(OPTS, k)
    pub = {"body": {"options": [{"id": o} for o in OPTS], "select": k}}
    key = {"correct": correct, "misconceptions": {}}
    sel = rng.sample(OPTS, rng.randint(0, len(OPTS)))
    g = grade("multi", pub, key, {"selected": sel})
    assert 0 <= g["score"] <= 1
    assert g["correct"] == (set(sel) == set(correct))
    assert grade("multi", pub, key, {"selected": OPTS})["score"] < 1, "selecting everything must not earn full credit"
    wrong = [o for o in OPTS if o not in correct]
    assert grade("multi", pub, key, {"selected": wrong[:1]})["score"] == 0


def test_single_select_is_all_or_nothing():
    pub = {"body": {"options": [{"id": o} for o in "abcd"], "select": 1}}
    key = {"correct": ["b"], "misconceptions": {"c": "tag"}}
    assert grade("single", pub, key, {"selected": ["b"]})["score"] == 1
    g = grade("single", pub, key, {"selected": ["c"]})
    assert g["score"] == 0 and g["errors"] == ["tag"]


@pytest.mark.parametrize("seed", SEEDS)
def test_order_and_match_partial_credit(seed):
    rng = random.Random(seed)
    items = [f"i{n}" for n in range(rng.randint(2, 7))]
    order = items[:]
    rng.shuffle(order)
    pub = {"body": {"mode": "order", "items": items}}
    g = grade("dnd", pub, {"order": items}, {"order": order})
    assert g["score"] == pytest.approx(sum(a == b for a, b in zip(order, items)) / len(items), abs=1e-6)
    assert grade("dnd", pub, {"order": items}, {"order": items + ["extra"]})["score"] == 1
    targets = {i: rng.choice("XYZ") for i in items}
    mpub = {"body": {"mode": "match", "items": items}}
    guess = {i: rng.choice("XYZ") for i in items}
    g = grade("dnd", mpub, {"map": targets}, {"map": guess})
    assert g["score"] == pytest.approx(sum(guess[i] == targets[i] for i in items) / len(items), abs=1e-6)


def test_dropdown_ignores_case_and_spacing():
    pub = {"body": {"blanks": {"b1": ["x"], "b2": ["y"]}}}
    key = {"blanks": {"b1": "show ip route", "b2": "10"}}
    assert grade("dropdown", pub, key, {"blanks": {"b1": "  SHOW  ip Route ", "b2": "10"}})["score"] == 1
    assert grade("dropdown", pub, key, {"blanks": {"b1": "show ip route"}})["score"] == 0.5
    assert not is_complete("dropdown", pub, {"blanks": {"b1": "x", "b2": ""}})


# ---------------------------------------------------------------- practical rubrics
@pytest.mark.parametrize("qtype,rubric", [("troubleshoot", TS_RUBRIC), ("lab", LAB_RUBRIC), ("config", {"configuration": 1.0})])
def test_practical_score_is_the_rubric_weighted_sum(qtype, rubric):
    rng = random.Random(qtype)
    key = {"cause": "c1"}
    for _ in range(20):
        parts = {k: rng.random() for k in rubric}
        g = grade(qtype, {"body": {}}, key, {}, {"parts": parts, "changes": 1})
        assert g["score"] == pytest.approx(sum(w * parts[k] for k, w in rubric.items()), abs=1e-6)
    assert grade(qtype, {"body": {}}, key, {}, None)["score"] == 0
    assert grade(qtype, {"body": {}}, key, {}, {"parts": dict.fromkeys(rubric, 1.0), "changes": 1})["correct"]


def test_is_empty():
    assert is_empty(None) and is_empty({}) and is_empty({"selected": [], "map": {}})
    assert not is_empty({"selected": ["a"]})


# ---------------------------------------------------------------- mastery labels
def obs(score, category="knowledge", difficulty="medium", **k):
    r = {"type": {"knowledge": "single", "configuration": "config", "troubleshooting": "troubleshoot", "labs": "lab"}[category],
         "category": category, "difficulty": difficulty, "score": score, "correct": score >= 0.9995, "answered": True, "errors": [],
         "confidence": None, "active_ms": 10_000, "est_seconds": 10, "attempt_id": 1, "qid": 1, "assisted": False}
    r.update(k)
    return r


SKILL = next(iter(an.S))


def labels(rows):
    return an.skill_report(SKILL, rows, rows)["labels"]


def test_mastery_needs_enough_evidence():
    assert labels([obs(1)] * (an.MIN_OBS - 1)) == ["Insufficient Evidence"]
    assert "Mastered" in labels([obs(1)] * an.MIN_OBS)


def test_mastery_needs_a_strong_recent_run():
    early_good_late_bad = [obs(1)] * 10 + [obs(0.5)] * 3
    assert "Mastered" not in labels(early_good_late_bad)


@pytest.mark.parametrize("seed", SEEDS)
def test_labels_are_consistent(seed):
    rng = random.Random(seed)
    rows = [obs(rng.choice([0, 0.5, 1]), rng.choice(["knowledge", "configuration", "troubleshooting", "labs"]), rng.choice(list(DIFFICULTY)),
                confidence=rng.choice([None, 1, 3, 5])) for _ in range(rng.randint(0, 20))]
    rep = an.skill_report(SKILL, rows, rows)
    lab = rep["labels"]
    assert lab and [w["label"] for w in rep["why"]] == lab, "every label carries a reason"
    if len(rows) < an.MIN_OBS:
        assert lab == ["Insufficient Evidence"]
    else:
        assert "Insufficient Evidence" not in lab
        assert not ({"Mastered", "Developing"} <= set(lab))
        if "Mastered" in lab:
            assert rep["adjusted"] >= an.MASTERED
        if "Conceptual Gap" in lab:
            assert rep["theory"] < an.GAP
    if rows:
        assert 0 <= rep["accuracy"] <= 1 and 0 <= rep["adjusted"] <= 1
    assert (rep["advice"] is None) == (not rows or rep["adjusted"] >= an.MASTERED)


def test_independent_rows_keep_first_unassisted_exposure_only():
    rows = [obs(1, qid=1), obs(0, qid=1), obs(1, qid=2, assisted=True), obs(1, qid=3, answered=False), obs(0.5, qid=4)]
    assert [r["qid"] for r in an.independent_rows(rows)] == [1, 4]
