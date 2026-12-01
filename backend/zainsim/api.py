from __future__ import annotations

import asyncio
import csv
import io
import json
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from . import backup as bk
from . import config
from .analytics import engine as an
from .auth import service as auth
from .auth.service import current_user
from .content.taxonomy import DOMAINS
from .db import get_db
from .exam import generator as gen
from .exam import service as ex
from .labs.provider import SIM, capabilities, replay_prompts
from .models import (AnswerRevision, Attempt, AttemptQuestion, AttemptScore, BenchmarkResult, InteractionEvent, LabDefinition, LabInstance, Question, QuestionScore,
                     QuestionVersion, Retest, SkillDiagnostic, Trial, TrialQuestion, User)

r = APIRouter(prefix="/api")
DB = Depends(get_db)
ME = Depends(current_user)


def user_out(u: User):
    return {"id": u.id, "username": u.username, "display_name": u.display_name}


# ---------------------------------------------------------------- system
@r.get("/health")
def health(db: Session = DB):
    n = db.scalar(select(func.count()).select_from(QuestionVersion).where(QuestionVersion.active.is_(True)))
    return {"app": "ZainSim", "status": "ok", "version": config.VERSION, "scoring_version": config.SCORING_VERSION, "active_questions": n}


@r.get("/system/status")
def status(db: Session = DB, u: User = ME):
    f = config.BANK / "validation.json"
    rep = json.loads(f.read_text()) if f.exists() else None
    return {"version": config.VERSION, "scoring_version": config.SCORING_VERSION, "validation": rep, "labs": capabilities()}


@r.get("/system/backup")
def backup(u: User = ME):
    try:
        bk.live_path()
    except bk.BackupError as e:
        raise HTTPException(409, str(e))
    tmp = Path(tempfile.mkstemp(suffix=".db")[1])
    bk.snapshot(tmp)  # A downloaded copy never carries live sign-in tokens.
    return FileResponse(tmp, filename=time.strftime("zainsim-backup-%Y%m%d-%H%M%S.db"), background=BackgroundTask(tmp.unlink))


@r.get("/system/backups")
def backups(u: User = ME):
    """Safety copies kept on this Mac (pre-restore and pre-install)."""
    return {"folder": str(bk.backups_dir()), "files": bk.list_backups()}


async def _upload(request: Request) -> Path:
    n = int(request.headers.get("content-length") or 0)
    if n > bk.MAX_BYTES:
        raise HTTPException(413, "The file is larger than 512 MB.")
    tmp = Path(tempfile.mkstemp(suffix=".db")[1])
    size = 0
    with tmp.open("wb") as f:
        async for chunk in request.stream():
            size += len(chunk)
            if size > bk.MAX_BYTES:
                f.close()
                tmp.unlink(missing_ok=True)
                raise HTTPException(413, "The file is larger than 512 MB.")
            f.write(chunk)
    if not size:
        tmp.unlink(missing_ok=True)
        raise HTTPException(400, "No file was sent.")
    return tmp


@r.post("/system/restore/check")
async def restore_check(request: Request, u: User = ME):
    """Inspect an uploaded backup without changing anything."""
    tmp = await _upload(request)
    try:
        return await asyncio.to_thread(bk.inspect, tmp)
    except bk.BackupError as e:
        raise HTTPException(422, str(e))
    finally:
        tmp.unlink(missing_ok=True)


@r.post("/system/restore")
async def restore(request: Request, resp: Response, u: User = ME):
    """Replace the whole database with an uploaded backup. Everyone is signed out."""
    if request.headers.get("x-zainsim-confirm") != "restore":
        raise HTTPException(400, "Restore must be confirmed.")
    tmp = await _upload(request)
    try:
        info = await asyncio.to_thread(bk.restore, tmp)
    except bk.BackupError as e:
        raise HTTPException(422, str(e))
    finally:
        tmp.unlink(missing_ok=True)
    resp.delete_cookie(config.COOKIE, path="/")
    return info


# ---------------------------------------------------------------- auth
@r.post("/auth/register", status_code=201)
def register(b: auth.Register, resp: Response, db: Session = DB):
    return user_out(auth.register(db, b, resp))


@r.post("/auth/login")
def login(b: auth.Login, resp: Response, db: Session = DB):
    return user_out(auth.login(db, b, resp))


@r.post("/auth/logout", status_code=204)
def logout(resp: Response, db: Session = DB, zainsim_session: str | None = Cookie(None)):
    auth.logout(db, zainsim_session, resp)


@r.get("/auth/me")
def me(u: User = ME):
    return user_out(u)


# ---------------------------------------------------------------- assessments
def attempt_out(db: Session, a: Attempt) -> dict:
    sc = db.scalar(select(AttemptScore).where(AttemptScore.attempt_id == a.id, AttemptScore.scoring_version == config.SCORING_VERSION))
    ok, why = an.independent_attempt(a)
    n = db.scalar(select(func.count()).select_from(AttemptQuestion).where(AttemptQuestion.attempt_id == a.id))
    return {"id": a.id, "trial_id": a.trial_id, "kind": a.kind, "mode": a.mode, "nav_policy": a.nav_policy, "status": a.status, "title": a.title, "started_at": a.started_at, "submitted_at": a.submitted_at,
            "deadline_at": a.deadline_at, "duration_s": a.duration_s, "assisted": a.assisted, "repeat_exposure": a.repeat_exposure, "independent": ok, "independence_reason": why, "n": n,
            "technical": sc.technical if sc else None, "practical": sc.practical if sc else None, "completion": sc.detail["completion"] if sc else None,
            "active_seconds": sc.detail["active_seconds"] if sc else None, "current_pos": a.current_pos}


@r.get("/assessments")
def assessments(db: Session = DB, u: User = ME):
    out = []
    for t in db.scalars(select(Trial).order_by(Trial.number)).all():
        qs = db.execute(select(QuestionVersion.type, QuestionVersion.difficulty).join(TrialQuestion, TrialQuestion.question_id == QuestionVersion.question_id)
                        .where(TrialQuestion.trial_id == t.id, QuestionVersion.active.is_(True))).all()
        ats = db.scalars(select(Attempt).where(Attempt.user_id == u.id, Attempt.trial_id == t.id).order_by(Attempt.started_at.desc())).all()
        for a in ats:
            ex.expire_if_due(db, a)
        types, diffs = {}, {}
        for ty, d in qs:
            types[ty] = types.get(ty, 0) + 1
            diffs[d] = diffs.get(d, 0) + 1
        outs = [attempt_out(db, a) for a in ats]
        best = max((a["technical"] for a in outs if a["technical"] is not None), default=None)
        out.append({"id": t.id, "number": t.number, "title": t.title, "duration_s": t.duration_s, "questions": len(qs), "target": 120, "types": types, "difficulty": diffs, "attempts": outs, "best": best,
                    "open": next((a for a in outs if a["status"] in ex.OPEN), None)})
    return {"title": "Assessment 1", "scope": "Jeremy's IT Lab CCNA 200-301 Notes, pages 1-204", "trials": out,
            "retests": [attempt_out(db, a) for a in db.scalars(select(Attempt).where(Attempt.user_id == u.id, Attempt.kind == "retest").order_by(Attempt.started_at.desc())).all()],
            "mixed": mixed_out(db, u)}


def mixed_out(db: Session, u: User) -> dict:
    ats = db.scalars(select(Attempt).where(Attempt.user_id == u.id, Attempt.kind == "mixed").order_by(Attempt.started_at.desc())).all()
    for a in ats:
        ex.expire_if_due(db, a)
    outs = [attempt_out(db, a) for a in ats]
    bank = Counter(t for t, in db.execute(select(QuestionVersion.type).join(Question, Question.id == QuestionVersion.question_id)
                                          .where(QuestionVersion.active.is_(True), Question.pool.in_(("trial", "retest", "extra")))).all())
    return {"questions": gen.MIN_TASKS, "duration_s": config.TRIAL_SECONDS, "types": dict(gen.blueprint(db)), "bank": dict(bank), "attempts": outs,
            "open": next((a for a in outs if a["status"] in ex.OPEN), None)}


class Start(BaseModel):
    trial_id: int
    mode: Literal["try", "exam"]
    # "cert" is the certification simulation: Exam Mode rules plus mark-for-review, an end-of-exam review screen and a scaled score report.
    nav_policy: Literal["free", "forward", "cert"] = "free"


@r.post("/attempts", status_code=201)
def start(b: Start, db: Session = DB, u: User = ME):
    t = db.get(Trial, b.trial_id)
    if not t:
        raise HTTPException(404, "Trial not found.")
    return attempt_out(db, ex.start_trial(db, u, t, b.mode, b.nav_policy))


class MixedIn(BaseModel):
    mode: Literal["try", "exam"]
    nav_policy: Literal["free", "forward"] = "free"


@r.post("/mixed", status_code=201)
def mixed(b: MixedIn, db: Session = DB, u: User = ME):
    return attempt_out(db, ex.start_mixed(db, u, b.mode, b.nav_policy))


class RetestIn(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=20)
    size: int = Field(12, ge=1, le=40)
    source_attempt_id: int | None = None


@r.post("/retests", status_code=201)
def retest(b: RetestIn, db: Session = DB, u: User = ME):
    if b.source_attempt_id is not None:
        ex.get_attempt(db, u, b.source_attempt_id)
    return attempt_out(db, ex.start_retest(db, u, b.skills, b.size, b.source_attempt_id))


@r.get("/attempts/{aid}")
def attempt(aid: int, db: Session = DB, u: User = ME):
    a = ex.get_attempt(db, u, aid)
    items = []
    for aq in db.scalars(select(AttemptQuestion).where(AttemptQuestion.attempt_id == a.id).order_by(AttemptQuestion.position)).all():
        ans = ex.answer_of(db, aq)
        li = db.scalar(select(LabInstance.id).where(LabInstance.attempt_question_id == aq.id)) if aq.version.type in ex.PRACTICAL else None
        done = ex.is_complete(aq.version.type, aq.version.public, ans.value if ans else None) if aq.version.type not in ex.PRACTICAL else aq.first_answer_at is not None
        items.append({"pos": aq.position, "type": aq.version.type, "answered": not ex.is_empty(ans.value) if ans else bool(li and aq.first_answer_at), "complete": done, "flagged": aq.flagged, "not_sure": aq.not_sure,
                      "visited": aq.visits > 0, "locked": aq.locked})
    return {**attempt_out(db, a), "items": items, "server_now": time.time(), "session_seconds": ex.session_seconds(db, a)}


@r.get("/attempts/{aid}/clock")
def clock(aid: int, db: Session = DB, u: User = ME):
    a = ex.get_attempt(db, u, aid)
    return {"server_now": time.time(), "deadline_at": a.deadline_at, "status": a.status, "session_seconds": ex.session_seconds(db, a)}


@r.post("/attempts/{aid}/pause")
def pause(aid: int, db: Session = DB, u: User = ME):
    ex.pause(db, ex.get_attempt(db, u, aid))
    return {"ok": True}


@r.post("/attempts/{aid}/resume")
def resume(aid: int, db: Session = DB, u: User = ME):
    ex.resume(db, ex.get_attempt(db, u, aid))
    return {"ok": True}


@r.post("/attempts/{aid}/submit")
def submit(aid: int, db: Session = DB, u: User = ME):
    a = ex.get_attempt(db, u, aid)
    ex.require_open(a, allow_paused=True)
    ex.finalize(db, a)
    return attempt_out(db, a)


@r.post("/attempts/{aid}/q/{pos}/open")
def open_q(aid: int, pos: int, db: Session = DB, u: User = ME):
    a = ex.get_attempt(db, u, aid)
    aq = ex.open_question(db, a, pos)
    v = aq.version
    ans = ex.answer_of(db, aq)
    out = {"pos": pos, "question": ex.public_view(a, v, v.question.code), "answer": ans.value if ans else None, "flagged": aq.flagged, "not_sure": aq.not_sure, "confidence": aq.confidence,
           "locked": aq.locked, "hint_used": aq.hint_used, "checked": aq.checked, "active_ms": aq.active_ms}
    if a.mode == "try" and aq.hint_used:
        out["hint"] = v.key["hint"]
    if a.mode == "try" and aq.checked and aq.locked:
        res = ex.grade_item(db, aq)
        out["feedback"] = {"score": res["score"], "correct": res["correct"], "detail": res["detail"], "locked": True, "key": ex.key_view(v), "explanation": v.key["explanation"], "pages": v.key["pages"]}
    return out


class AnswerIn(BaseModel):
    value: dict[str, Any] | None
    client_id: str = Field(min_length=8, max_length=64)


@r.put("/attempts/{aid}/q/{pos}/answer")
def answer(aid: int, pos: int, b: AnswerIn, db: Session = DB, u: User = ME):
    return ex.save_answer(db, ex.get_attempt(db, u, aid), pos, b.value, b.client_id)


class StateIn(BaseModel):
    flagged: bool | None = None
    not_sure: bool | None = None
    confidence: int | None = Field(None, ge=1, le=5)


@r.post("/attempts/{aid}/q/{pos}/state")
def state(aid: int, pos: int, b: StateIn, db: Session = DB, u: User = ME):
    ex.set_state(db, ex.get_attempt(db, u, aid), pos, b.flagged, b.not_sure, b.confidence)
    return {"ok": True}


class Ev(BaseModel):
    id: str = Field(min_length=8, max_length=64)
    type: str
    pos: int | None = None
    n: int = 0
    active_ms: int = 0


class Evs(BaseModel):
    events: list[Ev] = Field(max_length=100)


@r.post("/attempts/{aid}/events")
def events(aid: int, b: Evs, db: Session = DB, u: User = ME):
    return {"accepted": ex.client_events(db, ex.get_attempt(db, u, aid), [e.model_dump() for e in b.events])}


@r.post("/attempts/{aid}/q/{pos}/hint")
def hint(aid: int, pos: int, db: Session = DB, u: User = ME):
    return {"hint": ex.hint(db, ex.get_attempt(db, u, aid), pos)}


@r.post("/attempts/{aid}/q/{pos}/check")
def check(aid: int, pos: int, db: Session = DB, u: User = ME):
    return ex.check(db, ex.get_attempt(db, u, aid), pos)


# ---------------------------------------------------------------- labs
def lab_view(db: Session, li: LabInstance):
    k = ex.lab_ensure(db, li)
    net = SIM.net(k)
    net.ensure()
    return {"id": li.id, "provider": li.provider, "authentic": li.authentic, "epoch": li.epoch, "links": SIM.links(k),
            "devices": [{"name": n, "kind": d.kind, "prompt": SIM.prompt(k, n)} for n, d in net.devices.items()],
            "history": _history(db, li)}


def _history(db: Session, li: LabInstance) -> list[dict]:
    log = ex.lab_log(db, li)
    prompts = replay_prompts(db.get(LabDefinition, li.definition_id).topology, [(e["device"], e["line"]) for e in log])
    return [{"device": e["device"], "line": e["line"], "output": e["output"], "prompt": p} for e, p in zip(log, prompts)][-400:]


class Exec(BaseModel):
    device: str
    line: str = Field(max_length=500)


def _aq_lab(aid, pos, db, u, must_open=True):
    a = ex.get_attempt(db, u, aid)
    if must_open:
        ex.require_open(a)
    aq = ex.item(db, a, pos)
    if a.nav_policy == "forward" and pos != a.current_pos:
        raise HTTPException(409, "Forward-only navigation: this question is closed.")
    with ex.LOCK:
        return a, aq, ex.lab_instance(db, a, aq)


@r.post("/attempts/{aid}/q/{pos}/lab")
def lab(aid: int, pos: int, db: Session = DB, u: User = ME):
    return lab_view(db, _aq_lab(aid, pos, db, u)[2])


@r.post("/attempts/{aid}/q/{pos}/lab/exec")
def lab_exec(aid: int, pos: int, b: Exec, db: Session = DB, u: User = ME):
    a, aq, li = _aq_lab(aid, pos, db, u)
    return ex.lab_exec(db, li, b.device, b.line, a, aq)


@r.post("/attempts/{aid}/q/{pos}/lab/assist")
def lab_assist(aid: int, pos: int, b: Exec, db: Session = DB, u: User = ME):
    _, _, li = _aq_lab(aid, pos, db, u)
    return _assist(db, li, b)


def _assist(db, li, b):
    k = ex.lab_ensure(db, li)
    if b.device not in SIM.net(k).devices:
        raise HTTPException(404, "Unknown device.")
    return {"help": SIM.help(k, b.device, b.line[:-1])} if b.line.endswith("?") else {"line": SIM.complete(k, b.device, b.line)}


@r.post("/attempts/{aid}/q/{pos}/lab/reset")
def lab_reset(aid: int, pos: int, db: Session = DB, u: User = ME):
    a, aq, li = _aq_lab(aid, pos, db, u)
    with ex.LOCK:
        ex.lab_reset(db, li)
        ex.record(db, a, aq, "lab_reset")
        db.commit()
    return lab_view(db, li)


def _sandbox(db, u) -> LabInstance:
    with ex.LOCK:
        d = db.scalar(select(LabDefinition).where(LabDefinition.code == "sandbox"))
        li = db.scalar(select(LabInstance).where(LabInstance.user_id == u.id, LabInstance.definition_id == d.id))
        if not li:
            li = LabInstance(user_id=u.id, definition_id=d.id, provider="zainsim", authentic=False, created_at=time.time())
            db.add(li)
            db.commit()
        return li


@r.get("/labs/capabilities")
def caps(u: User = ME):
    return capabilities()


@r.post("/sandbox")
def sandbox(db: Session = DB, u: User = ME):
    li = _sandbox(db, u)
    t = db.get(LabDefinition, li.definition_id).topology
    return {**lab_view(db, li), "topology": t}


@r.post("/sandbox/exec")
def sandbox_exec(b: Exec, db: Session = DB, u: User = ME):
    return ex.lab_exec(db, _sandbox(db, u), b.device, b.line)


@r.post("/sandbox/assist")
def sandbox_assist(b: Exec, db: Session = DB, u: User = ME):
    return _assist(db, _sandbox(db, u), b)


@r.post("/sandbox/reset")
def sandbox_reset(db: Session = DB, u: User = ME):
    li = _sandbox(db, u)
    ex.lab_reset(db, li)
    return {**lab_view(db, li), "topology": db.get(LabDefinition, li.definition_id).topology}


# ---------------------------------------------------------------- results and review
def closed(db, u, aid) -> Attempt:
    a = ex.get_attempt(db, u, aid)
    if a.status in ex.OPEN:
        raise HTTPException(409, "Results are available after the attempt is submitted.")
    return a


@r.get("/attempts/{aid}/results")
def results(aid: int, db: Session = DB, u: User = ME):
    a = closed(db, u, aid)
    sc = db.scalar(select(AttemptScore).where(AttemptScore.attempt_id == aid, AttemptScore.scoring_version == config.SCORING_VERSION))
    b = {x.category: x.result for x in db.scalars(select(BenchmarkResult).where(BenchmarkResult.attempt_id == aid)).all()}
    rows = an.rows_for(db, [aid])
    return {"attempt": attempt_out(db, a), "analysis": sc.detail, "scoring_version": sc.scoring_version, "benchmarks": b,
            "skills_at_submission": [d.detail for d in db.scalars(select(SkillDiagnostic).where(SkillDiagnostic.attempt_id == aid)).all()],
            "skills_this_attempt": an.skills_single(rows),
            "questions": [{k: x[k] for k in ("pos", "code", "type", "difficulty", "domain", "skills", "score", "correct", "answered", "first_correct", "confidence", "not_sure", "flagged", "changes", "visits", "active_ms", "est_seconds", "assisted")} for x in rows]}


@r.get("/attempts/{aid}/review/{pos}")
def review(aid: int, pos: int, db: Session = DB, u: User = ME):
    a = closed(db, u, aid)
    aq = ex.item(db, a, pos)
    v = aq.version
    sc = db.scalar(select(QuestionScore).where(QuestionScore.attempt_question_id == aq.id, QuestionScore.scoring_version == config.SCORING_VERSION))
    ans = ex.answer_of(db, aq)
    evs = db.scalars(select(InteractionEvent).where(InteractionEvent.attempt_question_id == aq.id, InteractionEvent.type.not_in(("heartbeat",))).order_by(InteractionEvent.seq)).all()
    revs = db.scalars(select(AnswerRevision).where(AnswerRevision.attempt_question_id == aq.id).order_by(AnswerRevision.rev)).all()
    li = db.scalar(select(LabInstance).where(LabInstance.attempt_question_id == aq.id))
    return {"pos": pos, "n": db.scalar(select(func.count()).select_from(AttemptQuestion).where(AttemptQuestion.attempt_id == aid)), "question": ex.public_view(a, v, v.question.code), "skills": v.public["skills"], "answer": ans.value if ans else None,
            "revisions": [{"rev": x.rev, "value": x.value, "at": x.at} for x in revs], "key": ex.key_view(v), "explanation": v.key["explanation"], "pages": v.key["pages"], "score": sc.score, "correct": sc.correct, "answered": sc.answered,
            "first_correct": sc.first_correct, "errors": [an.MISCONCEPTIONS.get(e, e) for e in sc.detail.get("errors", [])], "detail": sc.detail,
            "timing": {"active_ms": aq.active_ms, "est_seconds": v.est_seconds, "visits": aq.visits, "changes": aq.changes, "first_open_at": aq.first_open_at, "first_answer_at": aq.first_answer_at,
                       "first_answer_active_ms": aq.first_answer_active_ms, "final_answer_at": aq.final_answer_at, "confidence": aq.confidence, "flagged": aq.flagged, "not_sure": aq.not_sure, "assisted": aq.hint_used or aq.checked},
            "events": [{"seq": e.seq, "type": e.type, "at": e.at, "active_ms": e.active_ms, "payload": e.payload} for e in evs],
            "lab": {"provider": li.provider, "authentic": li.authentic, "evidence": li.evidence, "log": ex.lab_log(db, li)} if li else None, "verification": v.verification}


@r.get("/attempts/{aid}/export.{fmt}")
def export(aid: int, fmt: Literal["json", "csv"], db: Session = DB, u: User = ME):
    a = closed(db, u, aid)
    res = results(aid, db, u)
    if fmt == "csv":
        f = io.StringIO()
        w = csv.writer(f)
        cols = list(res["questions"][0])
        w.writerow(cols)
        for q in res["questions"]:
            w.writerow([" ".join(q[c]) if isinstance(q[c], list) else q[c] for c in cols])
        return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="zainsim-attempt-{aid}.csv"'})
    ev = db.scalars(select(InteractionEvent).where(InteractionEvent.attempt_id == aid).order_by(InteractionEvent.seq)).all()
    res["events"] = [{"seq": e.seq, "type": e.type, "at": e.at, "attempt_question_id": e.attempt_question_id, "payload": e.payload} for e in ev]
    return Response(json.dumps(res, indent=1), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="zainsim-attempt-{aid}.json"'})


# ---------------------------------------------------------------- analytics
@r.get("/analytics/skills")
def skill_list(db: Session = DB, u: User = ME):
    return {"skills": an.skills(db, u.id), "domains": DOMAINS}


@r.get("/analytics/benchmarks")
def benchmarks(db: Session = DB, u: User = ME):
    ats = [a for a in an.closed_attempts(db, u.id) if a.kind == "trial"]
    latest = None
    if ats:
        b = db.scalar(select(BenchmarkResult).where(BenchmarkResult.attempt_id == ats[-1].id, BenchmarkResult.category == "absolute"))
        latest = {"attempt": attempt_out(db, ats[-1]), "absolute": b.result}
    return {"latest": latest, "personal": an.personal(db, u.id), "cross_trial": an.cross_trial(db, u.id)}


@r.get("/dashboard")
def dashboard(db: Session = DB, u: User = ME):
    ats = db.scalars(select(Attempt).where(Attempt.user_id == u.id).order_by(Attempt.started_at.desc())).all()
    for a in ats:
        ex.expire_if_due(db, a)
    outs = [attempt_out(db, a) for a in ats]
    sk = an.skills(db, u.id)
    seen = [s for s in sk if s["observations"] >= an.MIN_OBS]
    weak = sorted([s for s in seen if s["adjusted"] < an.MASTERED], key=lambda s: s["adjusted"])[:6]
    doms = []
    for d, nm in DOMAINS.items():
        ss = [s for s in sk if s["domain"] == d and s["observations"]]
        n = sum(s["observations"] for s in ss)
        doms.append({"domain": d, "name": nm, "n": n, "mastery": round(100 * sum(s["adjusted"] * s["observations"] for s in ss) / n, 1) if n else None})
    study = sum(ms or 0 for ms in db.scalars(select(func.sum(AttemptQuestion.active_ms)).join(Attempt, Attempt.id == AttemptQuestion.attempt_id).where(Attempt.user_id == u.id)).all()) / 1000
    bank = db.scalar(select(func.count()).select_from(QuestionVersion).join(Question, Question.id == QuestionVersion.question_id).where(QuestionVersion.active.is_(True), Question.pool == "trial"))
    by_code = sum(v["method"] != "author-reviewed" for v in db.scalars(select(QuestionVersion.verification).join(Question, Question.id == QuestionVersion.question_id).where(QuestionVersion.active.is_(True), Question.pool == "trial")))
    lab = {}
    for s in sk:
        for x in s["labels"]:
            lab[x] = lab.get(x, 0) + 1
    return {"open": [a for a in outs if a["status"] in ex.OPEN], "history": [a for a in outs if a["status"] not in ex.OPEN][:20], "study_seconds": round(study), "weak": weak, "domains": doms, "labels": lab,
            "bank": {"tasks": bank, "target": 360, "by_code": by_code}, "cross_trial": an.cross_trial(db, u.id)}
