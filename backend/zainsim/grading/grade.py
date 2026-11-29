"""Deterministic graders. Pure functions: (type, key, answer, lab evidence) -> result."""
from __future__ import annotations

import re

TS_RUBRIC = {"cause": 0.35, "repair": 0.45, "verification": 0.20}
LAB_RUBRIC = {"functionality": 0.60, "configuration": 0.20, "verification": 0.10, "documentation": 0.10}
PRACTICAL = ("config", "troubleshoot", "lab")


def norm(v) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip().lower()


def is_complete(qtype: str, public: dict, value: dict | None) -> bool:
    if not value:
        return False
    b = public["body"]
    if "options" in b:
        return len(value.get("selected", [])) == b["select"]
    if qtype == "dnd":
        if b["mode"] == "order":
            return len(value.get("order", [])) == len(b["items"])
        return len(value.get("map", {})) == len(b["items"])
    if qtype == "dropdown":
        return all(value.get("blanks", {}).get(k) for k in b["blanks"])
    if qtype == "troubleshoot":
        return bool(value.get("cause"))
    if qtype == "lab":
        return all(norm(value.get("doc", {}).get(f["id"])) for f in b["doc_fields"])
    return True


def is_empty(value: dict | None) -> bool:
    if not value:
        return True
    return not any(v for v in value.values())


def _verify(items, log):
    """Verification evidence must come after the last configuration change."""
    last = max([i for i, e in enumerate(log) if e.get("changed")], default=-1)
    after = log[last + 1:] if last >= 0 else []
    out = []
    for v in items:
        hit = next((e for e in after if (not v.get("device") or e["device"] in v["device"])
                    and re.search(v["cmd"], e["line"], re.I) and not e["output"].startswith("%")
                    and (not v.get("out") or re.search(v["out"], e["output"], re.I | re.S))), None)
        out.append({"desc": v["desc"], "passed": hit is not None, "evidence": f"{hit['device']}: {hit['line']}" if hit else "no matching command after the last change"})
    return out


def _frac(rs):
    return sum(r["passed"] for r in rs) / len(rs) if rs else 0.0


def lab_evidence(qtype: str, key: dict, checks: list[dict], log: list[dict], value: dict | None) -> dict:
    from ..labs.checks import score_checks
    value = value or {}
    ev = {"checks": checks, "commands": len(log), "changes": sum(bool(e.get("changed")) for e in log)}
    if qtype == "config":
        ev["parts"] = {"configuration": score_checks(checks)}
    elif qtype == "troubleshoot":
        rep = score_checks(checks)
        ver = _verify(key["verify"], log)
        ev["verify"] = ver
        ev["parts"] = {"cause": 1.0 if value.get("cause") == key["cause"] else 0.0, "repair": rep,
                       "verification": _frac(ver) if rep > 0 else 0.0}
    else:
        keep = [c for c in checks if c["preserve"]]
        fn = score_checks([c for c in checks if c["group"] == "functionality" and not c["preserve"]] + keep)
        cf = score_checks([c for c in checks if c["group"] == "config"])
        ver = _verify(key["verify"], log)
        doc = [{"id": f, "passed": norm(value.get("doc", {}).get(f)) in [norm(a) for a in acc]} for f, acc in key["doc"].items()]
        ev["verify"], ev["doc"] = ver, doc
        ev["parts"] = {"functionality": fn, "configuration": cf, "verification": _frac(ver) if fn > 0 else 0.0,
                       "documentation": _frac(doc) if fn > 0 else 0.0}
    return ev


def grade(qtype: str, public: dict, key: dict, value: dict | None, evidence: dict | None = None) -> dict:
    value = value or {}
    errs: list[str] = []
    detail: dict = {}
    b = public["body"]
    if qtype in PRACTICAL:
        parts = (evidence or {}).get("parts", {})
        rub = {"config": {"configuration": 1.0}, "troubleshoot": TS_RUBRIC, "lab": LAB_RUBRIC}[qtype]
        score = sum(w * parts.get(k, 0.0) for k, w in rub.items())
        answered = bool((evidence or {}).get("changes")) or not is_empty(value)
        detail = {"parts": parts, "rubric": rub}
        if qtype == "troubleshoot" and value.get("cause") and value["cause"] != key["cause"]:
            m = key.get("misconceptions", {}).get(value["cause"])
            if m:
                errs.append(m)
    elif "options" in b:
        sel, cor = set(value.get("selected", [])), set(key["correct"])
        answered = bool(sel)
        if b["select"] == 1:
            score = 1.0 if sel == cor else 0.0
        else:
            score = max(0.0, (len(sel & cor) - len(sel - cor)) / len(cor))
        errs = [key["misconceptions"][o] for o in sorted(sel - cor) if o in key.get("misconceptions", {})]
        detail = {"selected": sorted(sel), "correct": sorted(cor)}
    elif qtype == "dnd" and b["mode"] == "order":
        o = value.get("order", [])
        answered = bool(o)
        ok = [i for i, x in enumerate(o) if i < len(key["order"]) and key["order"][i] == x]
        score = len(ok) / len(key["order"])
        detail = {"right": [o[i] for i in ok]}
    elif qtype == "dnd":
        m = value.get("map", {})
        answered = bool(m)
        ok = [k for k, v in key["map"].items() if m.get(k) == v]
        score = len(ok) / len(key["map"])
        detail = {"right": ok}
    else:
        bl = value.get("blanks", {})
        answered = any(bl.values())
        ok = [k for k, v in key["blanks"].items() if norm(bl.get(k)) == norm(v)]
        score = len(ok) / len(key["blanks"])
        detail = {"right": ok}
        errs = [key["misconceptions"][f"{k}={bl[k]}"] for k in key["blanks"] if bl.get(k) and f"{k}={bl[k]}" in key.get("misconceptions", {})]
    return {"score": round(score, 6), "correct": score >= 0.9995, "answered": answered, "errors": errs, "detail": detail}
