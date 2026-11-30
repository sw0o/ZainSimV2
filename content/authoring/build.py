"""Build and validate the question bank: python content/authoring/build.py"""
from __future__ import annotations

import hashlib
import importlib
import ipaddress
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import dsl  # noqa: E402
from zainsim.grading.grade import grade, lab_evidence  # noqa: E402
from zainsim.labs.checks import run_checks  # noqa: E402
from zainsim.netsim.cli import Session  # noqa: E402
from zainsim.netsim.engine import Network  # noqa: E402
from zainsim.netsim.show import fingerprint  # noqa: E402

MODULES = ["t1_choice", "t1_tasks", "t1_labs", "t2_choice", "t2_tasks", "t2_labs", "t3_choice", "t3_tasks", "t3_labs", "retest", "extra_lab"]
TYPES = {"single": 52, "multi": 15, "dnd": 12, "dropdown": 9, "exhibit": 14, "config": 8, "troubleshoot": 7, "lab": 3}
DIFFS = {"easy": 18, "medium": 30, "hard": 72}
BANNED = re.compile(r"ipv6|\bnat\b|\bacl\b|access-list|\bdhcp\b|\bcdp\b|\blldp\b|snmp|\bqos\b|wireless|\bwlan\b|port[- ]security|syslog", re.I)


def play(net, script):
    log = []
    sess = {}
    for dev, lines in script:
        s = sess.setdefault(dev, Session(net, dev))
        if s.mode != "pc":
            s.mode = "priv"
            if lines and lines[0].split()[0] not in ("show", "ping", "traceroute", "copy", "write", "clear"):
                s.execute("configure terminal")
        for ln in lines:
            net.advance(60)  # the author waits for protocol timers (STP 30-50 s) before each step
            net.ensure()
            before = fingerprint(net.devices[dev])
            out = s.execute(ln)
            if out.startswith("%") and not re.match(r"%(LINK|Warning)|% (Access VLAN|OSPF: (Ref|Reload))", out) or "rejected" in out:
                raise AssertionError(f"{dev}: {ln!r} -> {out}")
            log.append({"device": dev, "line": ln, "output": out, "changed": fingerprint(net.devices[dev]) != before})
            net.ensure()
    return log


def check_lab(q, errs):
    k = q["key"]
    tag = f"{q['id']} {q['type']}"
    n0 = Network.build(k["topology"])
    init = run_checks(n0, k["checks"])
    for r in init:
        if r["preserve"] and not r["passed"]:
            errs.append(f"{tag}: preserve check {r['id']} fails initially: {r['evidence']}")
    ev0 = lab_evidence(q["type"], k, init, [], None)
    s0 = grade(q["type"], {"body": q["body"]}, k, None, ev0)["score"]
    if s0 > 0.34:
        errs.append(f"{tag}: initial state already scores {s0}")
    for name, script in [("reference", k["reference"])] + [(f"alternate{i}", a) for i, a in enumerate(k["alternates"])]:
        n = Network.build(k["topology"])
        try:
            log = play(n, script)
        except AssertionError as e:
            errs.append(f"{tag} {name}: {e}")
            continue
        res = run_checks(n, k["checks"])
        for r in res:
            if not r["passed"]:
                errs.append(f"{tag} {name}: check {r['id']} fails: {r['evidence']}")
        val = {"cause": k.get("cause"), "doc": {i: a[0] for i, a in k.get("doc", {}).items()}}
        g = grade(q["type"], {"body": q["body"]}, k, val, lab_evidence(q["type"], k, res, log, val))
        if name == "reference" and not g["correct"]:
            errs.append(f"{tag} reference scores {g['score']}: {g['detail']} {lab_evidence(q['type'], k, res, log, val).get('verify')}")
    # every goal check must be earnable only by work: none may already pass unless marked preserve
    for r in init:
        if r["passed"] and not r["preserve"]:
            errs.append(f"{tag}: goal check {r['id']} already passes initially ({r['evidence']})")
    # dropping the whole configuration of any single device must cost marks
    if len(k["reference"]) > 1:
        for dev in {d for d, _ in k["reference"] if not re.match(r"show|ping|trace", (_ or ["x"])[0])}:
            n = Network.build(k["topology"])
            try:
                play(n, [x for x in k["reference"] if x[0] != dev])
            except AssertionError:
                continue
            if all(r["passed"] for r in run_checks(n, k["checks"])):
                errs.append(f"{tag}: configuration on {dev} is not graded")


def words(t):
    return set(re.findall(r"[a-z0-9./]+", t.lower()))


def main():
    errs, warn = [], []
    for m in MODULES:
        try:
            importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
            warn.append(f"module {m} not written yet")
    out, per = {}, {}
    allq = []
    for t in ("1", "2", "3", "R", "X"):
        qs = dsl.BANK[t]
        for i, q in enumerate(qs):
            q["id"] = f"{'X' if t == 'X' else 'T' + t}-{q['type'][:2].upper()}{sum(1 for x in qs[:i] if x['type'] == q['type']) + 1:03d}" if t != "R" else f"R-{i + 1:03d}"
        allq += [(t, q) for q in qs]
    for t, q in allq:
        blob = " ".join([q["stem"], q["explanation"], json.dumps(q["body"])] + [e.get("text", "") for e in q["exhibits"]])
        if BANNED.search(blob):
            errs.append(f"{q['id']}: out-of-scope term {BANNED.search(blob).group(0)!r}")
        for a, b in q["pages"]:
            if not 3 <= a <= b <= 204:
                errs.append(f"{q['id']}: page range {a}-{b} outside 3-204")
        if len(q["explanation"]) < 30:
            errs.append(f"{q['id']}: explanation too short")
        if "options" in q["body"]:
            lens = [len(o["text"]) for o in q["body"]["options"]]
            cor = [len(o["text"]) for o in q["body"]["options"] if o["id"] in q["key"]["correct"]]
            if q["body"]["select"] == 1 and cor[0] > 2.2 * (sum(lens) / len(lens)) and cor[0] > 60:
                warn.append(f"{q['id']}: correct option is conspicuously long")
            if re.search(r"all of the above|none of the above", blob, re.I):
                errs.append(f"{q['id']}: 'all/none of the above'")
            if q["type"] == "multi" and not re.search(r"\b(two|three|four)\b", q["stem"], re.I):
                errs.append(f"{q['id']}: stem must state how many to select")
        if q["type"] in ("config", "troubleshoot", "lab"):
            check_lab(q, errs)
        # grader round trip: the key must grade as fully correct, an empty answer as zero
        if q["type"] not in ("config", "troubleshoot", "lab"):
            k = q["key"]
            val = {"selected": k["correct"]} if "correct" in k else {"map": k["map"]} if "map" in k else {"order": k["order"]} if "order" in k else {"blanks": k["blanks"]}
            if not grade(q["type"], {"body": q["body"]}, k, val)["correct"] or grade(q["type"], {"body": q["body"]}, k, None)["score"] != 0:
                errs.append(f"{q['id']}: grader round trip failed")
    # uniqueness: no two tasks may share stem, exhibits, options and topology
    seen = {}
    for t, q in allq:
        sig = hashlib.sha256(json.dumps([q["stem"], q["exhibits"], q["body"], q["key"].get("topology")], sort_keys=True).encode()).hexdigest()
        if sig in seen:
            errs.append(f"{q['id']} duplicates {seen[sig]}")
        seen[sig] = q["id"]
    kn = [q for _, q in allq if q["type"] in ("single", "multi", "exhibit")]
    ws = [words(a["stem"] + " " + " ".join(o["text"] for o in a["body"]["options"]) + " ".join(e.get("text", "") for e in a["exhibits"])) for a in kn]
    for i, a in enumerate(kn):
        wa = ws[i]
        for b, wb in zip(kn[i + 1:], ws[i + 1:]):
            fa = a["verification"].get("family")
            if fa and fa == b["verification"].get("family"):
                continue  # generated variants of one template; exams limit how many appear together
            if len(wa & wb) / len(wa | wb) > 0.9:
                warn.append(f"{a['id']} and {b['id']} share over 90% vocabulary")
    blue = {}
    for t in ("1", "2", "3"):
        qs = dsl.BANK[t]
        ty, df = Counter(q["type"] for q in qs), Counter(q["difficulty"] for q in qs)
        if dict(ty) != TYPES:
            errs.append(f"trial {t} types {dict(ty)}")
        if dict(df) != DIFFS:
            errs.append(f"trial {t} difficulty {dict(df)}")
        blue[t] = Counter(q["domain"] for q in qs)
        # the 29 scope topics must each be covered
    if len({tuple(sorted(b.items())) for b in blue.values()}) > 1:
        errs.append(f"domain mix differs: { {t: dict(b) for t, b in blue.items()} }")
    for t in ("1", "2", "3"):
        missing = set(dsl.S) - {s for q in dsl.BANK[t] for s in q["skills"]}
        if missing:
            warn.append(f"trial {t}: skills without items {sorted(missing)}")
    bank = dsl.ROOT / "content" / "bank"
    for t in ("1", "2", "3"):
        qs = dsl.BANK[t]
        rng = random.Random(f"zainsim-trial-{t}")
        segs = [[], [], [], []]
        k = rng.randrange(4)
        for ty in TYPES:
            for d in DIFFS:
                cell = [q for q in qs if q["type"] == ty and q["difficulty"] == d]
                rng.shuffle(cell)
                for q in cell:
                    segs[k % 4].append(q)
                    k += 1
        ordered = []
        for s in segs:
            rng.shuffle(s)
            ordered += s
        (bank / f"trial{t}.json").write_text(json.dumps(ordered, indent=1))
    (bank / "extra.json").write_text(json.dumps(dsl.BANK["X"], indent=1))
    (bank / "retest.json").write_text(json.dumps(dsl.BANK["R"], indent=1))
    meth = Counter(q["verification"]["method"] for t, q in allq if t in "123")
    rep = {"trial_tasks": sum(len(dsl.BANK[t]) for t in "123"), "retest_items": len(dsl.BANK["R"]), "extra_tasks": len(dsl.BANK["X"]), "extra_types": dict(Counter(q["type"] for q in dsl.BANK["X"])), "extra_by_method": dict(Counter(q["verification"]["method"] for q in dsl.BANK["X"])), "per_trial": {t: len(dsl.BANK[t]) for t in "123"}, "by_method": dict(meth), "errors": errs, "warnings": warn,
           "method_notes": {"oracle": "Answer recomputed by independent code", "simulator": "Exhibit or task generated and graded in the ZainSim simulator", "author-reviewed": "Conceptual item reviewed by its author only; no second human expert has reviewed it"}}
    (bank / "validation.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("trial_tasks", "retest_items", "extra_tasks", "extra_types", "extra_by_method", "by_method")}))
    for w in warn:
        print("WARN", w)
    for e in errs:
        print("ERR ", e)
    print(len(errs), "errors", len(warn), "warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
