"""Results, diagnostics, segments and benchmarks. All thresholds are named constants
so every label and verdict can be traced to a rule."""
from __future__ import annotations

import statistics
import time
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..content.taxonomy import DOMAINS, MISCONCEPTIONS, S
from ..grading.scoring import CATEGORY, PRACTICAL, efficiency, score_attempt, weighted
from ..models import (Attempt, AttemptQuestion, AttemptScore, BenchmarkResult, Question, QuestionScore, QuestionSkill, QuestionVersion, SkillDiagnostic)

MIN_OBS = 3
MIN_DOMAIN = 4
MASTERED = 0.85
GAP = 0.60
SOLID = 0.70
SLOW = 1.75
HIGH_CONF = 4
TARGET = {"technical": 85, "practical": 80, "hard": 75, "domain": 75, "completion": 95}
CLOSED = ("submitted", "expired")


def rows_for(db: Session, attempt_ids: list[int]) -> list[dict]:
    if not attempt_ids:
        return []
    q = (select(AttemptQuestion, QuestionVersion, Question, QuestionScore, Attempt)
         .join(QuestionVersion, QuestionVersion.id == AttemptQuestion.question_version_id).join(Question, Question.id == QuestionVersion.question_id)
         .join(QuestionScore, QuestionScore.attempt_question_id == AttemptQuestion.id).join(Attempt, Attempt.id == AttemptQuestion.attempt_id)
         .where(Attempt.id.in_(attempt_ids), QuestionScore.scoring_version == config.SCORING_VERSION).order_by(Attempt.submitted_at, AttemptQuestion.position))
    out = []
    for aq, v, qn, sc, at in db.execute(q).all():
        out.append({"attempt_id": at.id, "pos": aq.position, "code": qn.code, "qid": qn.id, "type": v.type, "category": CATEGORY[v.type], "difficulty": v.difficulty,
                    "domain": v.domain, "skills": v.public["skills"], "score": sc.score, "correct": sc.correct, "answered": sc.answered, "first_correct": sc.first_correct,
                    "errors": sc.detail.get("errors", []), "confidence": aq.confidence, "not_sure": aq.not_sure, "flagged": aq.flagged, "changes": aq.changes,
                    "visits": aq.visits, "active_ms": aq.active_ms, "est_seconds": v.est_seconds, "final_answer_at": aq.final_answer_at, "first_answer_at": aq.first_answer_at,
                    "assisted": aq.hint_used or aq.checked, "submitted_at": at.submitted_at, "started_at": at.started_at, "pages": v.key["pages"]})
    return out


def closed_attempts(db: Session, user_id: int) -> list[Attempt]:
    return list(db.scalars(select(Attempt).where(Attempt.user_id == user_id, Attempt.status.in_(CLOSED)).order_by(Attempt.submitted_at)).all())


def independent_rows(rows: list[dict], exposures: dict[int, int] | None = None) -> list[dict]:
    """First exposure of each question, answered, without hint or check. An unanswered item
    is not evidence about knowledge (it still scores zero in the attempt)."""
    seen, out = set(), []
    for r in rows:
        if r["qid"] in seen:
            continue
        seen.add(r["qid"])
        if not r["assisted"] and r["answered"]:
            out.append(r)
    return out


# ------------------------------------------------------------------ skills
def skill_report(code: str, rows: list[dict], all_rows: list[dict]) -> dict:
    """rows: independent observations (chronological); all_rows: every observation."""
    name, pages, obj, official = S[code]
    n = len(rows)
    acc = sum(r["score"] for r in rows) / n if n else None
    adj = weighted((r["difficulty"], r["score"]) for r in rows)
    theory = [r for r in rows if r["category"] == "knowledge"]
    trouble = [r for r in rows if r["category"] == "troubleshooting"]
    build = [r for r in rows if r["category"] in ("configuration", "labs")]
    mean = lambda rs: sum(r["score"] for r in rs) / len(rs) if rs else None
    timed = [r for r in rows if r["active_ms"] > 0 and r["answered"]]
    med = statistics.median(r["active_ms"] / 1000 for r in timed) if timed else None
    pace = statistics.median(r["active_ms"] / 1000 / r["est_seconds"] for r in timed) if timed else None
    conf = [r for r in rows if r["confidence"]]
    hi_wrong = [r for r in conf if r["confidence"] >= HIGH_CONF and not r["correct"]]
    wrong = [r for r in rows if not r["correct"]]
    pats = Counter(e for r in wrong for e in set(r["errors"]))
    half = n // 2
    trend = (mean(rows[half:]) - mean(rows[:half])) if n >= 4 else None
    labels, why = [], []
    th, tr, bd = mean(theory), mean(trouble), mean(build)

    def add(label, reason):
        labels.append(label)
        why.append({"label": label, "reason": reason})
    if n < MIN_OBS:
        add("Insufficient Evidence", f"{n} independent observation{'s' if n != 1 else ''}; at least {MIN_OBS} are required.")
    else:
        recent = mean(rows[-3:])
        if adj >= MASTERED and recent >= 0.8:
            add("Mastered", f"Difficulty-adjusted performance {adj:.0%} (threshold {MASTERED:.0%}) over {n} observations; last three average {recent:.0%}.")
        if th is not None and len(theory) >= 2 and th < GAP:
            add("Conceptual Gap", f"Knowledge and analysis items average {th:.0%} over {len(theory)} (threshold {GAP:.0%}).")
        if bd is not None and bd < GAP and (th is None or th >= SOLID):
            add("Application Gap", f"Configuration and lab tasks average {bd:.0%} over {len(build)} while knowledge items average {'n/a' if th is None else f'{th:.0%}'}.")
        if tr is not None and tr < GAP and (th is None or th >= GAP):
            add("Troubleshooting Gap", f"Troubleshooting tasks average {tr:.0%} over {len(trouble)}.")
        if pace is not None and pace > SLOW and adj >= SOLID:
            add("Speed Issue", f"Median active time is {pace:.1f}x the expected time (threshold {SLOW}x). Scores are not reduced for time.")
        if len(hi_wrong) >= 2:
            add("High-Confidence Error", f"{len(hi_wrong)} incorrect answers were given confidence {HIGH_CONF} or 5.")
        if trend is not None and trend >= 0.25 and adj < MASTERED:
            add("Needs Retest", f"Later observations average {trend:.0%} points above earlier ones, so the current level is uncertain.")
        if not any(x in labels for x in ("Mastered", "Conceptual Gap", "Application Gap", "Troubleshooting Gap")):
            labels.insert(0, "Developing")
            why.insert(0, {"label": "Developing", "reason": f"Difficulty-adjusted performance {adj:.0%} over {n} observations is below the mastery rule and above the gap rules."})
    observed, inferred = [], []
    if n:
        observed.append(f"Across {n} independent observation{'s' if n != 1 else ''}, {len(wrong)} {'was' if len(wrong) == 1 else 'were'} not fully correct.")
    if conf:
        observed.append(f"Mean confidence {statistics.mean(r['confidence'] for r in conf):.1f}/5 against {sum(r['correct'] for r in conf) / len(conf):.0%} fully correct, on {len(conf)} rated items.")
    for p, c in pats.most_common(3):
        if c >= 2:
            inferred.append(f"{c} of {len(wrong)} errors are consistent with {MISCONCEPTIONS.get(p, p)}. This is inferred from the options chosen.")
    advice = None
    if n and adj is not None and adj < MASTERED:
        advice = f"Review Jeremy pages {pages} and complete {3 if n >= MIN_OBS else MIN_OBS - n} new diagnostic item{'s' if (3 if n >= MIN_OBS else MIN_OBS - n) != 1 else ''}."
    by_attempt = defaultdict(list)
    for r in all_rows:
        by_attempt[r["attempt_id"]].append(r["score"])
    return {"code": code, "name": name, "domain": code.split(".")[0], "domain_name": DOMAINS[code.split(".")[0]], "pages": pages, "objective": obj, "official": official,
            "observations": n, "excluded": len(all_rows) - n, "accuracy": acc, "adjusted": adj, "theory": th, "practical": mean(build + trouble), "theory_n": len(theory), "practical_n": len(build + trouble),
            "median_seconds": med, "pace": pace, "mean_confidence": statistics.mean(r["confidence"] for r in conf) if conf else None, "confident_wrong": len(hi_wrong),
            "patterns": [{"tag": p, "text": MISCONCEPTIONS.get(p, p), "count": c} for p, c in pats.most_common(5)], "trend": trend, "labels": labels, "why": why,
            "observed": observed, "inferred": inferred, "advice": advice, "by_attempt": [{"attempt_id": a, "score": sum(v) / len(v), "n": len(v)} for a, v in by_attempt.items()]}


def skills(db: Session, user_id: int, upto: Attempt | None = None) -> list[dict]:
    ats = closed_attempts(db, user_id)
    if upto is not None:
        ats = [a for a in ats if a.submitted_at <= upto.submitted_at or a.id == upto.id]
        if upto.id not in {a.id for a in ats}:
            ats.append(upto)
    rows = rows_for(db, [a.id for a in ats])
    ind = independent_rows(rows)
    by, ball = defaultdict(list), defaultdict(list)
    for r in ind:
        for s in r["skills"]:
            by[s].append(r)
    for r in rows:
        for s in r["skills"]:
            ball[s].append(r)
    return [skill_report(c, by[c], ball[c]) for c in S]


def skills_single(rows: list[dict]) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        for s in r["skills"]:
            by[s].append(r)
    return [skill_report(c, [r for r in by[c] if not r["assisted"] and r["answered"]], by[c]) for c in S if by[c]]


# ------------------------------------------------------------------ analysis of one attempt
def pct(rs, k="score"):
    return round(100 * sum(r[k] for r in rs) / len(rs), 2) if rs else None


def segments(rows: list[dict]) -> list[dict]:
    """Four equal blocks. 'expected' is what the candidate's own performance on the same
    (category, difficulty) cells in the OTHER blocks predicts for this block's item mix."""
    n = len(rows)
    size = max(1, -(-n // 4))
    out = []
    for i in range(0, n, size):
        seg, rest = rows[i:i + size], rows[:i] + rows[i + size:]
        cell = defaultdict(list)
        for r in rest:
            cell[(r["category"], r["difficulty"])].append(r["score"])
            cell[(r["category"], "*")].append(r["score"])
            cell["*"].append(r["score"])
        exp = [statistics.mean(cell.get((r["category"], r["difficulty"])) or cell.get((r["category"], "*")) or cell.get("*") or [r["score"]]) for r in seg]
        timed = [r["active_ms"] / 1000 / r["est_seconds"] for r in seg if r["active_ms"] and r["answered"]]
        a, e = 100 * statistics.mean(r["score"] for r in seg), 100 * statistics.mean(exp)
        out.append({"from": seg[0]["pos"], "to": seg[-1]["pos"], "score": round(a, 1), "expected": round(e, 1), "delta": round(a - e, 1), "answered": sum(r["answered"] for r in seg), "n": len(seg),
                    "pace": round(statistics.median(timed), 2) if timed else None})
    for k, s in enumerate(out):
        if s["answered"] < 0.8 * s["n"]:
            s["note"] = "Too many unanswered items for a fair comparison."
        elif s["delta"] <= -10 and k >= 2:
            s["note"] = "Below what the task mix predicts. Consistent with fatigue or time pressure, but this does not prove the cause."
        elif s["delta"] <= -10:
            s["note"] = "Below what the task mix predicts. Timing makes fatigue an unlikely explanation."
        else:
            s["note"] = "In line with the task mix."
    return out


def calibration(rows):
    out = []
    for c in range(1, 6):
        rs = [r for r in rows if r["confidence"] == c]
        out.append({"confidence": c, "n": len(rs), "accuracy": pct(rs)})
    return out


def analyse(at: Attempt, rows: list[dict]) -> dict:
    ans = [r for r in rows if r["answered"]]
    hard = [r for r in rows if r["difficulty"] == "hard"]
    ch = [r for r in rows if r["first_correct"] is not None]
    w2r = sum(1 for r in ch if r["changes"] and not r["first_correct"] and r["correct"])
    r2w = sum(1 for r in ch if r["changes"] and r["first_correct"] and not r["correct"])
    w2w = sum(1 for r in ch if r["changes"] and not r["first_correct"] and not r["correct"])
    end = at.submitted_at
    pressure = None
    if at.mode == "exam" and at.deadline_at:
        cut = at.deadline_at - 0.25 * at.duration_s
        late = [r for r in rows if r["final_answer_at"] and r["final_answer_at"] >= cut]
        early = [r for r in rows if r["final_answer_at"] and r["final_answer_at"] < cut]
        cell = defaultdict(list)
        for r in early:
            cell[(r["category"], r["difficulty"])].append(r["score"])
        cmp_ = [(r["score"], statistics.mean(cell[(r["category"], r["difficulty"])])) for r in late if cell[(r["category"], r["difficulty"])]]
        pressure = {"late_n": len(late), "late": pct(late), "early_n": len(early), "early": pct(early),
                    "expected_late": round(100 * statistics.mean(x[1] for x in cmp_), 1) if len(cmp_) >= 5 else None,
                    "note": "Late means the final answer was given in the last quarter of the exam clock. Expected uses early items of the same type and difficulty."}
    dom = []
    for d, nm in DOMAINS.items():
        rs = [r for r in rows if r["domain"] == d]
        if rs:
            dom.append({"domain": d, "name": nm, "n": len(rs), "mastery": round(100 * weighted((r["difficulty"], r["score"]) for r in rs), 1), "enough": len(rs) >= MIN_DOMAIN})
    group = lambda k: {v: {"n": len(rs), "score": pct(rs)} for v in dict.fromkeys(r[k] for r in rows) for rs in [[r for r in rows if r[k] == v]]}
    return {**score_attempt(rows), "completion": round(100 * len(ans) / len(rows), 2) if rows else 0, "n": len(rows), "answered": len(ans), "fully_correct": sum(r["correct"] for r in rows),
            "hard_accuracy": pct(hard), "first_accuracy": pct(ch, "first_correct"), "final_accuracy": pct(ch, "correct"), "first_n": len(ch),
            "changes": {"items_changed": sum(1 for r in rows if r["changes"]), "wrong_to_right": w2r, "right_to_wrong": r2w, "wrong_to_wrong": w2w},
            "domains": dom, "by_type": group("type"), "by_difficulty": group("difficulty"), "by_category": group("category"), "efficiency": efficiency(rows),
            "active_seconds": round(sum(r["active_ms"] for r in rows) / 1000), "elapsed_seconds": round((end or time.time()) - at.started_at), "segments": segments(rows) if len(rows) >= 40 else [],
            "calibration": calibration(rows), "pressure": pressure, "flagged": sum(r["flagged"] for r in rows), "not_sure": sum(r["not_sure"] for r in rows)}


# ------------------------------------------------------------------ benchmarks
def absolute(an: dict) -> dict:
    def crit(k, name, v, t):
        return {"id": k, "name": name, "value": v, "target": t, "status": "insufficient" if v is None else "pass" if v >= t else "fail"}
    c = [crit("technical", "Technical Score", an["technical"], TARGET["technical"]), crit("practical", "Practical Score", an["practical"], TARGET["practical"]),
         crit("hard", "Hard Question Accuracy", an["hard_accuracy"], TARGET["hard"])]
    weak = [d for d in an["domains"] if d["enough"] and d["mastery"] < TARGET["domain"]]
    enough = [d for d in an["domains"] if d["enough"]]
    c.append({"id": "domain", "name": "Major Domain Mastery", "value": min((d["mastery"] for d in enough), default=None), "target": TARGET["domain"],
              "status": "insufficient" if not enough else "fail" if weak else "pass",
              "note": f"Lowest domain shown. {len(enough) - len(weak)} of {len(enough)} domains with at least {MIN_DOMAIN} items meet the target.", "failing": [d["name"] for d in weak]})
    c.append(crit("completion", "Completion Rate", an["completion"], TARGET["completion"]))
    return {"criteria": c, "passed": all(x["status"] == "pass" for x in c), "disclaimer": "Internal ZainSim standard. Not a Cisco passing threshold."}


def independent_attempt(at: Attempt) -> tuple[bool, str]:
    if at.kind != "trial":
        return False, "Mixed exam (not a fixed trial form)" if at.kind == "mixed" else "Retest session"
    if at.assisted:
        return False, "Hints or answer checking were used"
    if at.repeat_exposure:
        return False, "Questions had been seen in an earlier attempt"
    return True, "First unassisted exposure"


def _summary(db, at):
    sc = db.scalar(select(AttemptScore).where(AttemptScore.attempt_id == at.id, AttemptScore.scoring_version == config.SCORING_VERSION))
    return sc.detail if sc else None


def personal(db: Session, user_id: int) -> dict:
    ats = [a for a in closed_attempts(db, user_id) if a.kind == "trial"]
    pts, qerr = [], Counter()
    for a in ats:
        d = _summary(db, a)
        ok, why = independent_attempt(a)
        if not d:
            continue
        cal = [c for c in d["calibration"] if c["n"]]
        gap = sum(c["n"] * ((c["confidence"] - 1) * 25 - c["accuracy"]) for c in cal) / sum(c["n"] for c in cal) if cal else None
        pts.append({"attempt_id": a.id, "trial_id": a.trial_id, "title": a.title, "mode": a.mode, "submitted_at": a.submitted_at, "independent": ok, "why": why, "technical": d["technical"], "practical": d["practical"],
                    "hard": d["hard_accuracy"], "completion": d["completion"], "efficiency": d["efficiency"]["ratio"], "overconfidence": None if gap is None else round(gap, 1)})
    ind = [p for p in pts if p["independent"]]
    rows = independent_rows(rows_for(db, [p["attempt_id"] for p in ind]))
    per = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for s in r["skills"]:
            per[s][r["attempt_id"]].append(r["score"])
        for e in set(r["errors"]):
            qerr[(e, r["attempt_id"])] += 1
    changes = []
    if len(ind) >= 2:
        a, b = ind[0]["attempt_id"], ind[-1]["attempt_id"]
        for s, m in per.items():
            if len(m.get(a, [])) >= 2 and len(m.get(b, [])) >= 2:
                changes.append({"skill": s, "name": S[s][0], "from": round(100 * statistics.mean(m[a]), 1), "to": round(100 * statistics.mean(m[b]), 1)})
        changes.sort(key=lambda x: x["to"] - x["from"])
    rep = defaultdict(set)
    for (e, a), _ in qerr.items():
        rep[e].add(a)
    repeated = [{"tag": e, "text": MISCONCEPTIONS.get(e, e), "attempts": len(v)} for e, v in rep.items() if len(v) >= 2]
    ts = [p["technical"] for p in ind]
    return {"points": pts, "progress": round(ts[-1] - ts[0], 2) if len(ts) >= 2 else None, "consistency": round(statistics.pstdev(ts), 2) if len(ts) >= 2 else None, "skill_changes": changes, "repeated_errors": repeated,
            "note": "Only first, unassisted exposures to different trials count as independent. Repeat attempts are listed but not compared."}


def cross_trial(db: Session, user_id: int) -> dict:
    ats = [a for a in closed_attempts(db, user_id) if independent_attempt(a)[0]]
    res = []
    for a in ats:
        d = _summary(db, a)
        if d:
            ab = absolute(d)
            st = {c["id"]: c["status"] for c in ab["criteria"]}
            res.append({"attempt_id": a.id, "trial_id": a.trial_id, "title": a.title, "technical": d["technical"], "practical": d["practical"], "criteria": st,
                        "qualifies": st["technical"] == "pass" and st["practical"] == "pass" and st["domain"] == "pass"})
    q = [r for r in res if r["qualifies"]]
    latest = bool(res) and res[-1]["qualifies"]
    ok = len({r["trial_id"] for r in q}) >= 2 and latest
    reasons = []
    if len({r["trial_id"] for r in q}) < 2:
        reasons.append(f"{len({r['trial_id'] for r in q})} of 2 required independent trials meet the technical (85%), practical (80%) and domain (75%) thresholds.")
    if res and not latest:
        reasons.append("The latest independent attempt does not qualify.")
    if not res:
        reasons.append("No independent trial has been completed yet.")
    return {"validated": ok, "attempts": res, "reasons": reasons, "rule": "Two different trials, first unassisted exposure, each meeting technical, practical and domain thresholds, including the latest independent attempt."}


# ------------------------------------------------------------------ snapshot at finalisation
def snapshot(db: Session, at: Attempt):
    rows = rows_for(db, [at.id])
    an = analyse(at, rows)
    t = time.time()
    db.add(AttemptScore(attempt_id=at.id, scoring_version=config.SCORING_VERSION, technical=an["technical"], practical=an["practical"], detail=an, created_at=t))
    db.flush()
    db.add(BenchmarkResult(attempt_id=at.id, category="absolute", scoring_version=config.SCORING_VERSION, result=absolute(an), created_at=t))
    if at.kind == "trial":
        db.add(BenchmarkResult(attempt_id=at.id, category="personal", scoring_version=config.SCORING_VERSION, result=personal(db, at.user_id), created_at=t))
        db.add(BenchmarkResult(attempt_id=at.id, category="cross_trial", scoring_version=config.SCORING_VERSION, result=cross_trial(db, at.user_id), created_at=t))
    touched = {s for r in rows for s in r["skills"]}
    for rep in skills(db, at.user_id, upto=at):
        if rep["code"] in touched:
            db.add(SkillDiagnostic(attempt_id=at.id, skill_code=rep["code"], label=rep["labels"][0], accuracy=rep["accuracy"], observations=rep["observations"], detail=rep))
