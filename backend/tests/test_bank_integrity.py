"""Static checks on the committed question bank (content/bank/*.json), including the
extra pool that the app does not load yet. Practical tasks are replayed in the simulator
by content/authoring/build.py, which CI runs separately; here we check structure and
every objective answer key against the real grader."""
import json
from collections import Counter

import pytest
from zainsim import config
from zainsim.content.taxonomy import DOMAINS, S
from zainsim.grading.grade import grade, is_complete
from zainsim.grading.scoring import CATEGORY, DIFFICULTY

FILES = ["trial1", "trial2", "trial3", "retest", "extra"]
BANK = {f: json.loads((config.BANK / f"{f}.json").read_text()) for f in FILES if (config.BANK / f"{f}.json").exists()}
ALL = [(f, q) for f, qs in BANK.items() for q in qs]
OBJECTIVE = [(f, q) for f, q in ALL if CATEGORY.get(q["type"]) == "knowledge"]


def right_value(q):
    k = q["key"]
    for field, name in (("correct", "selected"), ("map", "map"), ("order", "order"), ("blanks", "blanks")):
        if field in k:
            return {name: k[field]}
    raise AssertionError(f"{q['id']}: objective key without an answer")


def ids(items):
    return [f"{f}:{q['id']}" for f, q in items]


def test_bank_files_present():
    assert {"trial1", "trial2", "trial3", "retest"} <= set(BANK)
    assert all(len(BANK[f"trial{n}"]) == 120 for n in (1, 2, 3))


def test_ids_unique_across_bank():
    dup = [k for k, c in Counter(q["id"] for _, q in ALL).items() if c > 1]
    assert not dup, dup


@pytest.mark.parametrize(("f", "q"), ALL, ids=ids(ALL))
def test_item_metadata(f, q):
    assert q["type"] in CATEGORY
    assert q["difficulty"] in DIFFICULTY
    assert q["est_seconds"] > 0, "pace and efficiency divide by est_seconds"
    assert q["skills"] and all(s in S for s in q["skills"]), q["skills"]
    assert q["domain"] in DOMAINS
    assert q["stem"].strip()
    assert q["key"].get("pages") or q.get("pages"), "every item cites Jeremy pages"


@pytest.mark.parametrize(("f", "q"), OBJECTIVE, ids=ids(OBJECTIVE))
def test_objective_key_scores_full_and_empty_scores_zero(f, q):
    pub = {"body": q["body"]}
    v = right_value(q)
    assert is_complete(q["type"], pub, v)
    g = grade(q["type"], pub, q["key"], v)
    assert g["correct"] and g["score"] == 1 and g["answered"]
    e = grade(q["type"], pub, q["key"], {})
    assert e["score"] == 0 and not e["answered"]


@pytest.mark.parametrize(("f", "q"), [x for x in OBJECTIVE if "options" in x[1]["body"]], ids=ids([x for x in OBJECTIVE if "options" in x[1]["body"]]))
def test_option_keys_are_consistent(f, q):
    b, k = q["body"], q["key"]
    opts = [o["id"] for o in b["options"]]
    assert len(set(opts)) == len(opts)
    assert set(k["correct"]) <= set(opts) and len(k["correct"]) == b["select"]
    assert set(k.get("misconceptions", {})) <= set(opts) - set(k["correct"]), "a misconception must belong to a wrong option"
