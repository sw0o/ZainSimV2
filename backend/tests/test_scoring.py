import pytest
from zainsim.analytics import engine as an
from zainsim.grading.grade import LAB_RUBRIC, TS_RUBRIC, grade, lab_evidence
from zainsim.grading.scoring import efficiency, score_attempt, weighted
from zainsim.labs.checks import score_checks


def row(**k):
    d = dict(type="single", category="knowledge", difficulty="medium", score=1.0, correct=True, answered=True, errors=[], confidence=None, active_ms=10000, est_seconds=10, skills=["stp.designated"], attempt_id=1, qid=1, assisted=False, pos=1, domain="stp")
    d.update(k)
    if "correct" not in k:
        d["correct"] = d["score"] == 1.0
    return d


def test_weights_sum_to_one():
    from zainsim.grading.scoring import CATEGORY_WEIGHT
    assert sum(CATEGORY_WEIGHT.values()) == pytest.approx(1) and sum(TS_RUBRIC.values()) == pytest.approx(1) and sum(LAB_RUBRIC.values()) == pytest.approx(1)


def test_technical_and_practical_hand_calculated():
    rows = [row(type="single", difficulty="easy", score=1), row(type="multi", difficulty="hard", score=0), row(type="config", difficulty="hard", score=0.5), row(type="troubleshoot", difficulty="hard", score=1), row(type="lab", difficulty="hard", score=0.25)]
    s = score_attempt(rows)
    # knowledge = 1.00 / 2.50 = 0.4
    assert s["categories"]["knowledge"] == 40
    assert s["technical"] == pytest.approx(100 * (0.45 * 0.4 + 0.15 * 0.5 + 0.20 * 1 + 0.20 * 0.25))
    assert s["practical"] == pytest.approx(100 * (0.15 * 0.5 + 0.20 * 1 + 0.20 * 0.25) / 0.55, abs=0.01)


def test_difficulty_counts_once_and_item_count_does_not_shift_categories():
    a = score_attempt([row(difficulty="hard", score=1)] * 50 + [row(type="lab", difficulty="hard", score=0)])
    b = score_attempt([row(difficulty="hard", score=1)] * 2 + [row(type="lab", difficulty="hard", score=0)])
    assert a == b
    assert weighted([("hard", 1), ("hard", 1)]) == 1


def test_time_never_changes_the_score():
    assert score_attempt([row(active_ms=1)]) == score_attempt([row(active_ms=10**8)])
    assert efficiency([row(active_ms=20000, est_seconds=10)])["ratio"] == 0.5


def test_absent_categories_are_renormalised():
    s = score_attempt([row(score=1)])
    assert s["technical"] == 100 and s["practical"] is None


PUB = {"body": {"options": [{"id": x} for x in "abcde"], "select": 2}}


@pytest.mark.parametrize("sel,exp", [("ab", 1), ("a", 0.5), ("ac", 0), ("cd", 0), ("", 0)])
def test_multi_partial_credit(sel, exp):
    assert grade("multi", PUB, {"correct": ["a", "b"], "misconceptions": {}}, {"selected": list(sel)})["score"] == exp


def test_dnd_order_dropdown_partial():
    k = {"map": {"1": "x", "2": "y", "3": "x", "4": "y"}}
    assert grade("dnd", {"body": {"mode": "classify"}}, k, {"map": {"1": "x", "2": "x", "3": "x"}})["score"] == 0.5
    assert grade("dnd", {"body": {"mode": "order"}}, {"order": ["a", "b", "c", "d"]}, {"order": ["a", "c", "b", "d"]})["score"] == 0.5
    assert grade("dropdown", {"body": {}}, {"blanks": {"p": "4096", "q": "x"}, "misconceptions": {"p=1": "highest-wins"}}, {"blanks": {"p": "1", "q": "X"}}) == {"score": 0.5, "correct": False, "answered": True, "errors": ["highest-wins"], "detail": {"right": ["q"]}}


def chk(id, passed, **k):
    return {"id": id, "desc": id, "weight": 1, "group": "functionality", "preserve": False, "passed": passed, "evidence": "", **k}


def test_preserve_checks_cost_but_never_earn():
    assert score_checks([chk("g", False), chk("k", True, preserve=True)]) == 0
    assert score_checks([chk("g", True), chk("k", False, preserve=True)]) == 0
    assert score_checks([chk("g", True), chk("h", False, weight=3)]) == 0.25


def test_troubleshoot_rubric_and_verification_timing():
    key = {"cause": "a", "verify": [{"desc": "v", "device": ["R1"], "cmd": "^show", "out": None}]}
    log = [{"device": "R1", "line": "show ip route", "output": "x", "changed": False}, {"device": "R1", "line": "no shut", "output": "", "changed": True}]
    ev = lab_evidence("troubleshoot", key, [chk("g", True)], log, {"cause": "a"})
    assert grade("troubleshoot", PUB, key, {"cause": "a"}, ev)["score"] == pytest.approx(0.80)  # verified before the change only
    ev = lab_evidence("troubleshoot", key, [chk("g", True)], log + [log[0]], {"cause": "b"})
    assert grade("troubleshoot", PUB, key, {"cause": "b"}, ev)["score"] == pytest.approx(0.65)
    ev = lab_evidence("troubleshoot", key, [chk("g", False)], log + [log[0]], {"cause": "a"})
    assert grade("troubleshoot", PUB, key, {"cause": "a"}, ev)["score"] == pytest.approx(0.35)  # no repair, no verification credit


def test_lab_rubric():
    key = {"verify": [{"desc": "v", "cmd": "^show", "out": None}], "doc": {"d": ["SW1"], "e": ["1"]}}
    log = [{"device": "R1", "line": "x", "output": "", "changed": True}, {"device": "R1", "line": "show run", "output": "ok", "changed": False}]
    ev = lab_evidence("lab", key, [chk("a", True), chk("b", False), chk("c", True, group="config")], log, {"doc": {"d": " sw1 ", "e": "2"}})
    assert grade("lab", PUB, key, {"doc": {}}, ev)["score"] == pytest.approx(0.6 * 0.5 + 0.2 + 0.1 + 0.1 * 0.5)


# ---------------------------------------------------------------- diagnostics
def rep(rows):
    return an.skill_report("stp.designated", rows, rows)


def test_insufficient_evidence():
    assert rep([row()] * 2)["labels"] == ["Insufficient Evidence"]


def test_spec_example_report():
    rows = [row(qid=i, score=0.0 if i < 5 else 1.0, errors=["bid-before-cost"] if i < 4 else [], difficulty="hard") for i in range(8)]
    r = rep(rows)
    assert "Conceptual Gap" in r["labels"]
    assert r["observed"][0] == "Across 8 independent observations, 5 were not fully correct."
    assert r["inferred"][0].startswith("4 of 5 errors are consistent with comparing Bridge ID before root path cost")
    assert "Jeremy pages 115-119" in r["advice"] and "3 new diagnostic items" in r["advice"]


def test_labels():
    assert rep([row(qid=i) for i in range(4)])["labels"] == ["Mastered"]
    assert "Speed Issue" in rep([row(qid=i, active_ms=30000) for i in range(4)])["labels"]
    assert "High-Confidence Error" in rep([row(qid=i, score=0.0, confidence=5) for i in range(3)])["labels"]
    th = [row(qid=i) for i in range(3)]
    assert "Application Gap" in rep(th + [row(qid=9, type="config", category="configuration", score=0.2)])["labels"]
    assert "Troubleshooting Gap" in rep(th + [row(qid=9, type="troubleshoot", category="troubleshooting", score=0.2)])["labels"]
    assert "Needs Retest" in rep([row(qid=1, score=0.0), row(qid=2, score=0.0), row(qid=3), row(qid=4)])["labels"]
    for r in (rep([row(qid=i, score=0.7) for i in range(4)]),):
        assert r["labels"] == ["Developing"] and r["why"]


def test_independent_rows_drop_repeats_and_assisted():
    rows = [row(qid=1, score=0.0), row(qid=1, score=1.0, attempt_id=2), row(qid=2, assisted=True), row(qid=2, attempt_id=2), row(qid=3, answered=False, score=0.0)]
    assert [(r["qid"], r["attempt_id"]) for r in an.independent_rows(rows)] == [(1, 1)]


def test_segments_adjust_for_mix():
    rows = []
    for p in range(1, 121):
        hard = p > 90
        rows.append(row(pos=p, difficulty="hard" if hard or p % 5 == 0 else "easy", score=0.4 if hard or p % 5 == 0 else 1.0))
    s = an.segments(rows)
    assert len(s) == 4 and s[3]["score"] == 40 and abs(s[3]["delta"]) < 1  # lower raw score fully explained by difficulty
    for r in rows[90:]:
        r["score"] = 0.0
    s = an.segments(rows)
    assert s[3]["delta"] <= -10 and "does not prove" in s[3]["note"]


# ---------------------------------------------------------------- benchmarks
def analysis(**k):
    return {"technical": 90, "practical": 85, "hard_accuracy": 80, "completion": 100, "domains": [{"name": "STP", "mastery": 80, "enough": True}, {"name": "L4", "mastery": 10, "enough": False}], **k}


def test_absolute_benchmark():
    assert an.absolute(analysis())["passed"]
    assert not an.absolute(analysis(technical=84.99))["passed"]
    b = an.absolute(analysis(domains=[{"name": "STP", "mastery": 60, "enough": True}]))
    assert next(c for c in b["criteria"] if c["id"] == "domain")["failing"] == ["STP"]
    assert an.absolute(analysis(practical=None))["criteria"][1]["status"] == "insufficient"
