"""Scoring engine. Specification: SCORING_SPECIFICATION.md. Bump SCORING_VERSION on any change."""
from __future__ import annotations

CATEGORY_WEIGHT = {"knowledge": 0.45, "configuration": 0.15, "troubleshooting": 0.20, "labs": 0.20}
DIFFICULTY = {"easy": 1.00, "medium": 1.25, "hard": 1.50}
CATEGORY = {"single": "knowledge", "multi": "knowledge", "dnd": "knowledge", "dropdown": "knowledge", "exhibit": "knowledge",
            "config": "configuration", "troubleshoot": "troubleshooting", "lab": "labs"}
PRACTICAL = ("configuration", "troubleshooting", "labs")


def weighted(items) -> float | None:
    """items: iterable of (difficulty, score in 0..1)."""
    n = d = 0.0
    for diff, s in items:
        w = DIFFICULTY[diff]
        n += w * s
        d += w
    return n / d if d else None


def score_attempt(rows: list[dict]) -> dict:
    """rows: type, difficulty, score. Difficulty is applied once, inside each category;
    category weights are applied once, across categories. Absent categories are renormalised."""
    cats = {}
    for c in CATEGORY_WEIGHT:
        v = weighted((r["difficulty"], r["score"]) for r in rows if CATEGORY[r["type"]] == c)
        if v is not None:
            cats[c] = v
    tw = sum(CATEGORY_WEIGHT[c] for c in cats)
    tech = sum(CATEGORY_WEIGHT[c] * v for c, v in cats.items()) / tw if tw else 0.0
    pr = {c: v for c, v in cats.items() if c in PRACTICAL}
    pw = sum(CATEGORY_WEIGHT[c] for c in pr)
    prac = sum(CATEGORY_WEIGHT[c] * v for c, v in pr.items()) / pw if pw else None
    return {"technical": round(100 * tech, 2), "practical": None if prac is None else round(100 * prac, 2),
            "categories": {c: round(100 * v, 2) for c, v in cats.items()}}


def efficiency(rows: list[dict]) -> dict:
    """Expected time over actual active time for answered items. Reported separately; never affects scores."""
    r = [x for x in rows if x["answered"] and x["active_ms"] > 0]
    if not r:
        return {"ratio": None, "answered": 0}
    return {"ratio": round(sum(x["est_seconds"] for x in r) / (sum(x["active_ms"] for x in r) / 1000), 3), "answered": len(r)}
