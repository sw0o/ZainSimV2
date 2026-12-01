"""Collect everything the study report shows into one plain dict.

The report reuses the results and review endpoints, so it always agrees with
what the app shows on screen. Nothing here writes to the database.
"""
from __future__ import annotations

import hashlib
import time

from sqlalchemy.orm import Session

from ..content.taxonomy import DOMAINS, S
from ..models import User

TYPE = {"single": "Single answer", "multi": "Multiple answer", "dnd": "Drag and drop", "dropdown": "Dropdown", "exhibit": "Exhibit analysis",
        "config": "Configuration", "troubleshoot": "Troubleshooting", "lab": "Full lab"}
CATEGORY = {"knowledge": "Knowledge and analysis", "configuration": "Configuration", "troubleshooting": "Troubleshooting", "labs": "Full labs"}
PRACTICAL = ("config", "troubleshoot", "lab")
STRONG, DEVELOPING = 0.85, 0.60


def report_id(a: dict, n: dict) -> str:
    raw = f"{a['id']}|{a['submitted_at']}|{n['technical']}|{n['practical']}|{n['fully_correct']}"
    h = hashlib.sha256(raw.encode()).hexdigest()[:12].upper()
    return f"ZS-{h[:4]}-{h[4:8]}-{h[8:]}"


def band(v: float | None) -> str:
    if v is None:
        return "none"
    return "strong" if v >= STRONG else "developing" if v >= DEVELOPING else "focus"


def pages(p: list) -> str:
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in p)


def _answer_parts(q: dict, ans: dict | None, key: dict) -> dict:
    """Describe the learner's answer and the key in a type-aware way."""
    b = q["body"]
    name = lambda arr, i: next((x["text"] for x in arr if x["id"] == i), i)  # noqa: E731
    if "options" in b:
        mine = set((ans or {}).get("selected") or [])
        right = set(key.get("correct") or [])
        return {"kind": "options", "options": [{"label": chr(65 + i), "text": o["text"], "mine": o["id"] in mine, "right": o["id"] in right}
                                                 for i, o in enumerate(b["options"])], "answered": bool(mine)}
    if q["type"] == "dnd" and b.get("mode") == "order":
        mine = (ans or {}).get("order") or []
        return {"kind": "order", "right": [name(b["items"], i) for i in key.get("order", [])], "mine": [name(b["items"], i) for i in mine], "answered": bool(mine)}
    if q["type"] == "dnd":
        mine = (ans or {}).get("map") or {}
        rows = [{"item": name(b["items"], i), "right": name(b["targets"], t), "mine": name(b["targets"], mine[i]) if i in mine else None, "ok": mine.get(i) == t}
                for i, t in key.get("map", {}).items()]
        return {"kind": "pairs", "rows": rows, "answered": bool(mine)}
    if q["type"] == "dropdown":
        mine = (ans or {}).get("blanks") or {}
        rows = [{"item": k, "right": v, "mine": mine.get(k), "ok": mine.get(k) == v} for k, v in key.get("blanks", {}).items()]
        return {"kind": "blanks", "template": b.get("template", ""), "rows": rows, "answered": bool(mine)}
    out: dict = {"kind": "practical", "answered": ans is not None}
    if q["type"] == "troubleshoot" and "causes" in b:
        mine = (ans or {}).get("cause")
        out["cause"] = {"right": name(b["causes"], key.get("cause")), "mine": name(b["causes"], mine) if mine else None, "ok": mine == key.get("cause")}
    if b.get("doc_fields"):
        mine = (ans or {}).get("doc") or {}
        out["doc"] = [{"item": f["label"], "right": " / ".join(key.get("doc", {}).get(f["id"], [])), "mine": mine.get(f["id"]),
                       "ok": str(mine.get(f["id"], "")).strip().lower() in [str(x).lower() for x in key.get("doc", {}).get(f["id"], [])]} for f in b["doc_fields"]]
    if b.get("objectives"):
        out["objectives"] = b["objectives"]
    return out


def _missed(rv: dict) -> dict:
    q = rv["question"]
    checks = (rv.get("detail") or {}).get("evidence", {}).get("checks", []) if q["type"] in PRACTICAL else []
    parts = (rv.get("detail") or {}).get("parts") or {}
    reference = rv["key"].get("reference") if q["type"] in PRACTICAL else None
    return {"pos": rv["pos"], "type": q["type"], "type_name": TYPE.get(q["type"], q["type"]), "difficulty": q["difficulty"], "domain": DOMAINS.get(q["domain"], q["domain"]),
            "skills": [S[s][0] if s in S else s for s in rv["skills"]], "stem": q["stem"], "exhibits": q.get("exhibits") or [], "score": rv["score"],
            "answered": rv["answered"], "answer": _answer_parts(q, rv["answer"], rv["key"]), "explanation": rv["explanation"], "pages": pages(rv["pages"]),
            "errors": rv["errors"], "checks": [{"desc": c["desc"], "passed": c["passed"]} for c in checks], "parts": parts,
            "reference": reference, "active_s": round((rv["timing"]["active_ms"] or 0) / 1000), "est_s": rv["timing"]["est_seconds"]}


def build(db: Session, u: User, aid: int, include_missed: bool = True) -> dict:
    from .. import api  # late import: api imports the models and services this module does not need at import time

    res = api.results(aid, db, u)
    a, n, bm = res["attempt"], res["analysis"], res["benchmarks"]
    qs = res["questions"]

    skills = []
    for s in res["skills_this_attempt"]:
        if not s["observations"]:
            continue
        skills.append({"code": s["code"], "name": s["name"], "domain": s["domain"], "domain_name": s["domain_name"], "n": s["observations"],
                       "accuracy": s["accuracy"], "adjusted": s["adjusted"], "band": band(s["adjusted"]), "pages": s["pages"], "advice": s["advice"],
                       "inferred": s["inferred"]})
    by_domain: dict[str, list] = {}
    for s in skills:
        by_domain.setdefault(s["domain"], []).append(s)
    domains = []
    for d in n["domains"]:
        if not d["n"]:
            continue
        domains.append({**d, "band": band(d["mastery"] / 100 if d["mastery"] is not None else None), "skills": sorted(by_domain.get(d["domain"], []), key=lambda s: s["name"])})

    focus = sorted([s for s in skills if s["adjusted"] is not None and s["adjusted"] < STRONG], key=lambda s: (s["adjusted"], -s["n"]))
    strengths = sorted([s for s in skills if s["adjusted"] is not None and s["adjusted"] >= STRONG], key=lambda s: (-s["n"], -s["adjusted"]))

    wrong = [q for q in qs if not q["correct"]]
    missed = [_missed(api.review(aid, q["pos"], db, u)) for q in wrong] if include_missed else []

    by_type: dict[str, dict] = {}
    for q in qs:
        t = by_type.setdefault(q["type"], {"type": q["type"], "name": TYPE.get(q["type"], q["type"]), "n": 0, "correct": 0, "score": 0.0})
        t["n"] += 1
        t["correct"] += bool(q["correct"])
        t["score"] += q["score"]
    for t in by_type.values():
        t["score"] = round(100 * t["score"] / t["n"], 1)

    return {
        "generated_at": time.time(),
        "report_id": report_id(a, n),
        "candidate": u.display_name,
        "attempt": a,
        "scoring_version": res["scoring_version"],
        "summary": {"technical": n["technical"], "practical": n["practical"], "completion": n["completion"], "n": n["n"], "answered": n["answered"],
                    "fully_correct": n["fully_correct"], "hard_accuracy": n["hard_accuracy"], "first_accuracy": n.get("first_accuracy"),
                    "final_accuracy": n.get("final_accuracy"), "active_seconds": n["active_seconds"], "elapsed_seconds": n["elapsed_seconds"],
                    "limit_seconds": a.get("duration_s"), "efficiency": (n.get("efficiency") or {}).get("ratio"), "changes": n.get("changes") or {},
                    "flagged": n.get("flagged"), "not_sure": n.get("not_sure")},
        "categories": [{"id": c, "name": CATEGORY[c], "n": n["by_category"][c]["n"], "score": n["categories"].get(c)} for c in CATEGORY if c in n.get("by_category", {})],
        "by_type": sorted(by_type.values(), key=lambda t: list(TYPE).index(t["type"]) if t["type"] in TYPE else 99),
        "benchmark": bm.get("absolute"),
        "domains": domains,
        "focus": focus[:8],
        "strengths": strengths[:6],
        "missed": missed,
        "missed_n": len(wrong),
        "partial_n": sum(1 for q in wrong if q["score"] > 0),
    }
