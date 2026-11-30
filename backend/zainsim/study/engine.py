"""Study features derived from the attempt history: a spaced-review deck of missed
questions, daily activity with a streak, and a full progress report.

Nothing here has its own table. Every value is recomputed from closed attempts, so it
stays correct after a restore from backup and cannot drift from the scored record."""
from __future__ import annotations

import time
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analytics import engine as an
from ..content.taxonomy import S
from ..models import Attempt, AttemptQuestion

DAY = 86400
# Leitner boxes. A missed question enters box 0 (due at once). Each later correct,
# unassisted answer moves it one box up; a miss sends it back to box 0. A correct answer
# in the last box retires the question from the deck.
INTERVALS_DAYS = [0, 1, 3, 7, 16, 35]
RETIRED = len(INTERVALS_DAYS)
HEATMAP_DAYS = 7 * 18
DEFAULT_GOAL = 20


# ------------------------------------------------------------------ spaced review
def schedule(rows: list[dict]) -> dict[int, dict]:
    """Leitner state per question id from graded rows in submission order.

    Only questions that were missed at least once enter the deck. An unanswered item
    counts as missed. A correct answer given with a hint or a lab check keeps the box
    but still sets the next due date, because it shows recall was not independent."""
    deck: dict[int, dict] = {}
    for r in sorted(rows, key=lambda x: (x["submitted_at"] or 0, x["pos"])):
        t, missed, q = r["submitted_at"] or 0, not r["correct"], deck.get(r["qid"])
        if q is None:
            if not missed:
                continue
            q = deck[r["qid"]] = {"qid": r["qid"], "code": r["code"], "type": r["type"], "domain": r["domain"], "skills": r["skills"], "pages": r["pages"],
                                  "box": 0, "lapses": 0, "reviews": 0, "first_missed_at": t}
        elif missed:
            q["box"], q["lapses"] = 0, q["lapses"] + 1
        elif not r["assisted"]:
            q["box"] = min(RETIRED, q["box"] + 1)
        q["reviews"] += 1
        q["last_at"], q["last_correct"] = t, not missed
        q["due_at"] = None if q["box"] >= RETIRED else t + INTERVALS_DAYS[q["box"]] * DAY
    return deck


def deck(db: Session, user_id: int, now: float | None = None) -> dict:
    now = now or time.time()
    rows = an.rows_for(db, [a.id for a in an.closed_attempts(db, user_id)])
    items = list(schedule(rows).values())
    for q in items:
        q["status"] = "retired" if q["due_at"] is None else "due" if q["due_at"] <= now else "scheduled"
        q["skill_names"] = [S[s][0] for s in q["skills"] if s in S]
    active = [q for q in items if q["status"] != "retired"]
    due = sorted([q for q in active if q["status"] == "due"], key=lambda q: (q["due_at"], -q["lapses"]))
    later = sorted([q for q in active if q["status"] == "scheduled"], key=lambda q: q["due_at"])
    today = _day(now)
    forecast = []
    for i in range(7):
        d = today + timedelta(days=i)
        forecast.append({"date": d.isoformat(), "n": sum(1 for q in active if (_day(q["due_at"]) <= d if i == 0 else _day(q["due_at"]) == d))})
    boxes = [{"box": b, "interval_days": INTERVALS_DAYS[b], "n": sum(1 for q in active if q["box"] == b)} for b in range(RETIRED)]
    return {"due": due, "scheduled": later, "retired": sum(1 for q in items if q["status"] == "retired"), "tracked": len(items), "boxes": boxes,
            "forecast": forecast, "next_due_at": later[0]["due_at"] if later else None, "intervals_days": INTERVALS_DAYS}


# ------------------------------------------------------------------ activity and streak
def _day(t: float) -> date:
    return datetime.fromtimestamp(t).date()  # the server runs on the learner's machine, so local time is their time


def activity(db: Session, user_id: int, now: float | None = None, goal: int = DEFAULT_GOAL) -> dict:
    """Per-day study activity. A question counts on the day it was first answered; active
    time counts on the day the question was first opened. A study day is a day with at
    least one answered question."""
    now = now or time.time()
    q = (select(AttemptQuestion.first_open_at, AttemptQuestion.first_answer_at, AttemptQuestion.active_ms)
         .join(Attempt, Attempt.id == AttemptQuestion.attempt_id).where(Attempt.user_id == user_id))
    answered, seconds = defaultdict(int), defaultdict(float)
    for opened, ans, ms in db.execute(q).all():
        if ans:
            answered[_day(ans)] += 1
        if opened and ms:
            seconds[_day(opened)] += ms / 1000
    today = _day(now)
    study = {d for d, n in answered.items() if n > 0}
    # The streak stays alive through today until the day is over: count back from today
    # if today already has work, otherwise from yesterday.
    cur, d = 0, today if today in study else today - timedelta(days=1)
    while d in study:
        cur, d = cur + 1, d - timedelta(days=1)
    best, run, prev = 0, 0, None
    for d in sorted(study):
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best, prev = max(best, run), d
    start = today - timedelta(days=HEATMAP_DAYS - 1)
    start -= timedelta(days=(start.weekday() + 1) % 7)  # weeks start on Sunday
    days = []
    d = start
    while d <= today:
        days.append({"date": d.isoformat(), "answered": answered.get(d, 0), "seconds": round(seconds.get(d, 0))})
        d += timedelta(days=1)
    week = [today - timedelta(days=i) for i in range(7)]
    return {"today": {"date": today.isoformat(), "answered": answered.get(today, 0), "seconds": round(seconds.get(today, 0)), "goal": goal,
                      "goal_met": answered.get(today, 0) >= goal},
            "streak": {"current": cur, "best": best, "alive_today": today in study, "study_days": len(study)},
            "week": {"answered": sum(answered.get(x, 0) for x in week), "seconds": round(sum(seconds.get(x, 0) for x in week)),
                     "goal_days": sum(1 for x in week if answered.get(x, 0) >= goal)},
            "days": days}
