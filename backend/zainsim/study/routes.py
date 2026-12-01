"""HTTP routes for the study plan: review deck, activity, and the full progress report."""
from __future__ import annotations

import csv
import io
import time

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..analytics import engine as an
from ..api import DB, ME, attempt_out, dashboard, user_out
from ..content.taxonomy import DOMAINS
from ..exam import service as ex
from ..models import Attempt, QuestionVersion, User
from . import engine as st

r = APIRouter(prefix="/api/study")
GOAL = Query(st.DEFAULT_GOAL, ge=1, le=500)


@r.get("/deck")
def deck(db: Session = DB, u: User = ME):
    return st.deck(db, u.id)


@r.get("/activity")
def activity(goal: int = GOAL, db: Session = DB, u: User = ME):
    return st.activity(db, u.id, goal=goal)


class ReviewIn(BaseModel):
    size: int = Field(20, ge=1, le=40)


@r.post("/review", status_code=201)
def review(b: ReviewIn, db: Session = DB, u: User = ME):
    if db.scalar(select(Attempt).where(Attempt.user_id == u.id, Attempt.title == "Spaced review", Attempt.status.in_(ex.OPEN))):
        raise HTTPException(409, "You already have an open spaced review. Resume or submit it first.")
    d = st.deck(db, u.id)
    if not d["due"]:
        raise HTTPException(409, "Nothing is due for review right now.")
    vers = []
    for q in d["due"][:b.size]:
        v = db.scalar(select(QuestionVersion).where(QuestionVersion.question_id == q["qid"], QuestionVersion.active.is_(True)))
        if v:
            vers.append(v)
    if not vers:
        raise HTTPException(409, "The due questions are no longer in the active bank.")
    with ex.LOCK:
        at = ex._create(db, u, vers, kind="retest", mode="try", nav="free", duration=sum(v.est_seconds for v in vers), title="Spaced review", repeat=True)
    return attempt_out(db, at)


@r.get("/report")
def report(goal: int = GOAL, db: Session = DB, u: User = ME):
    dash = dashboard(db, u)
    ats = an.closed_attempts(db, u.id)
    d = st.deck(db, u.id)
    return {"user": user_out(u), "generated_at": time.time(), "version": config.VERSION, "scoring_version": config.SCORING_VERSION,
            "attempts": [attempt_out(db, a) for a in ats], "personal": an.personal(db, u.id), "cross_trial": dash["cross_trial"],
            "domains": dash["domains"], "weak": dash["weak"], "study_seconds": dash["study_seconds"], "labels": dash["labels"],
            "skills": [{k: s[k] for k in ("code", "name", "domain", "pages", "labels", "observations", "adjusted")} | {"accuracy": s.get("accuracy")} for s in an.skills(db, u.id)],
            "deck": {k: d[k] for k in ("tracked", "retired", "boxes", "forecast", "next_due_at")} | {"due": len(d["due"]), "scheduled": len(d["scheduled"])},
            "activity": {k: v for k, v in st.activity(db, u.id, goal=goal).items() if k != "days"}}


def _csv(name: str, header: list[str], rows: list[list]) -> Response:
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(rows)
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@r.get("/export/attempts.csv")
def export_attempts(db: Session = DB, u: User = ME):
    cols = ["id", "title", "kind", "mode", "status", "started_at", "submitted_at", "technical", "practical", "completion", "active_seconds", "n", "independent", "independence_reason"]
    out = []
    for a in an.closed_attempts(db, u.id):
        o = attempt_out(db, a)
        o["started_at"], o["submitted_at"] = _iso(o["started_at"]), _iso(o["submitted_at"])
        out.append([o[c] for c in cols])
    return _csv("zainsim-attempts.csv", cols, out)


@r.get("/export/skills.csv")
def export_skills(db: Session = DB, u: User = ME):
    cols = ["code", "name", "domain", "pages", "observations", "adjusted_mastery", "labels"]
    rows = [[s["code"], s["name"], DOMAINS.get(s["domain"], s["domain"]), s["pages"], s["observations"], round(100 * s["adjusted"], 1) if s["observations"] else "",
             "; ".join(s["labels"])] for s in an.skills(db, u.id)]
    return _csv("zainsim-skills.csv", cols, rows)


@r.get("/export/review.csv")
def export_review(db: Session = DB, u: User = ME):
    d = st.deck(db, u.id)
    cols = ["code", "type", "domain", "skills", "status", "box", "next_due", "lapses", "reviews", "pages"]
    rows = [[q["code"], q["type"], DOMAINS.get(q["domain"], q["domain"]), "; ".join(q["skill_names"]), q["status"], q["box"], _iso(q["due_at"]), q["lapses"], q["reviews"],
             ", ".join(f"{a}-{b}" if a != b else f"{a}" for a, b in q["pages"])] for q in d["due"] + d["scheduled"]]
    return _csv("zainsim-review-deck.csv", cols, rows)


def _iso(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else ""
