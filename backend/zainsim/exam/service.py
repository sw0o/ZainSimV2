"""Attempt lifecycle: start, navigate, autosave, events, pause, expiry, finalisation."""
from __future__ import annotations

import hashlib
import random
import secrets
import threading
import time

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config
from ..grading.grade import PRACTICAL, grade, is_complete, is_empty, lab_evidence
from ..labs.provider import PROVIDERS, SIM
from . import generator as gen
from ..netsim.show import fingerprint
from ..models import (Answer, AnswerRevision, Attempt, AttemptQuestion, AttemptSession, ConfidenceRecord, InteractionEvent, LabDefinition,
                      LabEvent, LabInstance, Question, QuestionScore, QuestionSkill, QuestionVersion, Retest, Trial, TrialQuestion, User)

LOCK = threading.RLock()
OPEN = ("active", "paused")
CLIENT_EVENTS = {"heartbeat", "blur", "focus", "first_interaction"}


def now() -> float:
    return time.time()


# ------------------------------------------------------------------ events
def record(db: Session, at: Attempt, aq: AttemptQuestion | None, type_: str, payload=None, client_id=None, t=None) -> InteractionEvent:
    at.event_seq += 1
    e = InteractionEvent(attempt_id=at.id, attempt_question_id=aq.id if aq else None, seq=at.event_seq, type=type_, at=t or now(),
                         active_ms=aq.active_ms if aq else 0, client_id=client_id, payload=payload or {})
    db.add(e)
    return e


# ------------------------------------------------------------------ lifecycle
def start_trial(db: Session, user: User, trial: Trial, mode: str, nav: str) -> Attempt:
    with LOCK:
        if db.scalar(select(Attempt).where(Attempt.user_id == user.id, Attempt.trial_id == trial.id, Attempt.status.in_(OPEN))):
            raise HTTPException(409, "You already have an open attempt on this trial. Resume or submit it first.")
        if not db.scalar(select(TrialQuestion).where(TrialQuestion.trial_id == trial.id)):
            raise HTTPException(409, "This trial has no validated questions yet.")
        rng = random.Random(secrets.randbits(64))
        vers = gen.arrange(gen.trial_form(db, user, trial, rng), rng)
        exp = gen.exposure(db, user)
        seen = db.scalar(select(func.count()).select_from(Attempt).where(Attempt.user_id == user.id, Attempt.trial_id == trial.id)) > 0 \
            or any(exp[v.question_id] for v in vers)
        if nav == "cert" and mode != "exam":
            raise HTTPException(422, "The certification simulation always runs under Exam Mode rules.")
        return _create(db, user, vers, kind="trial", mode=mode, nav=nav if mode == "exam" else "free", duration=trial.duration_s,
                       title=f"{trial.title}", trial_id=trial.id, repeat=seen)


def start_mixed(db: Session, user: User, mode: str, nav: str) -> Attempt:
    """A generated exam of at least 120 tasks from the whole bank, different on every attempt."""
    with LOCK:
        if db.scalar(select(Attempt).where(Attempt.user_id == user.id, Attempt.kind == "mixed", Attempt.status.in_(OPEN))):
            raise HTTPException(409, "You already have an open mixed exam. Resume or submit it first.")
        rng = random.Random(secrets.randbits(64))
        vers = gen.mixed_form(db, user, rng)
        if len(vers) < gen.MIN_TASKS:
            raise HTTPException(409, f"The bank has only {len(vers)} usable tasks; a mixed exam needs {gen.MIN_TASKS}.")
        seen = gen.exposure(db, user)
        return _create(db, user, gen.arrange(vers, rng), kind="mixed", mode=mode, nav=nav if mode == "exam" else "free", duration=config.TRIAL_SECONDS,
                       title="Mixed exam", repeat=any(seen[v.question_id] for v in vers))


def _active(db, question_id) -> QuestionVersion:
    return db.scalar(select(QuestionVersion).where(QuestionVersion.question_id == question_id, QuestionVersion.active.is_(True)))


def _create(db, user, vers, *, kind, mode, nav, duration, title, trial_id=None, repeat=False) -> Attempt:
    t = now()
    at = Attempt(user_id=user.id, trial_id=trial_id, kind=kind, mode=mode, nav_policy=nav, seed=secrets.token_hex(8), status="active",
                 started_at=t, deadline_at=t + duration if mode == "exam" else None, duration_s=duration, title=title, repeat_exposure=repeat)
    db.add(at)
    db.flush()
    for i, v in enumerate(vers, 1):
        db.add(AttemptQuestion(attempt_id=at.id, question_version_id=v.id, position=i))
    db.add(AttemptSession(attempt_id=at.id, started_at=t))
    record(db, at, None, "attempt_started", {"mode": mode, "nav_policy": nav})
    db.commit()
    db.refresh(at)
    return at


def start_retest(db: Session, user: User, skills: list[str], size: int, source_attempt_id: int | None) -> Attempt:
    with LOCK:
        seen = set(db.scalars(select(QuestionVersion.question_id).join(AttemptQuestion, AttemptQuestion.question_version_id == QuestionVersion.id)
                              .join(Attempt, Attempt.id == AttemptQuestion.attempt_id).where(Attempt.user_id == user.id)).all())
        rng = random.Random(secrets.randbits(64))
        rows = db.execute(select(QuestionVersion, Question, QuestionSkill.skill_code).join(Question, Question.id == QuestionVersion.question_id)
                          .join(QuestionSkill, QuestionSkill.question_version_id == QuestionVersion.id)
                          .where(QuestionVersion.active.is_(True), QuestionSkill.skill_code.in_(skills))).all()
        fresh, repeat = {}, {}
        for v, q, sk in rows:
            if q.pool == "retest" and q.id not in seen:
                fresh.setdefault(sk, {})[q.id] = v
            elif q.id in seen:
                repeat.setdefault(sk, {})[q.id] = v
        chosen: dict[int, QuestionVersion] = {}
        for pool in (fresh, repeat):
            lists = {s: rng.sample(sorted(p.items()), len(p)) for s, p in pool.items()}
            while len(chosen) < size and any(lists.values()):
                for s in skills:
                    while lists.get(s):
                        qid, v = lists[s].pop()
                        if qid not in chosen:
                            chosen[qid] = v
                            break
                    if len(chosen) >= size:
                        break
        if not chosen:
            raise HTTPException(409, "No retest material is available for these skills. Attempt a trial first.")
        vers = list(chosen.values())
        at = _create(db, user, vers, kind="retest", mode="try", nav="free", duration=sum(v.est_seconds for v in vers),
                     title="Targeted retest", repeat=any(q in seen for q in chosen))
        db.add(Retest(user_id=user.id, attempt_id=at.id, source_attempt_id=source_attempt_id, skills=skills, created_at=now()))
        db.commit()
        return at


def get_attempt(db: Session, user: User, attempt_id: int) -> Attempt:
    at = db.get(Attempt, attempt_id)
    if not at or at.user_id != user.id:
        raise HTTPException(404, "Attempt not found.")
    expire_if_due(db, at)
    return at


def expire_if_due(db: Session, at: Attempt):
    if at.mode == "exam" and at.status == "active" and now() >= at.deadline_at:
        with LOCK:
            db.refresh(at)
            if at.status == "active":
                finalize(db, at, expired=True)


def sweep(db: Session):
    for at in db.scalars(select(Attempt).where(Attempt.status == "active", Attempt.mode == "exam", Attempt.deadline_at <= now())).all():
        expire_if_due(db, at)


def require_open(at: Attempt, allow_paused=False):
    if at.status == "paused" and not allow_paused:
        raise HTTPException(409, "This attempt is paused. Resume it first.")
    if at.status not in OPEN:
        raise HTTPException(409, "This attempt is closed. Historical results cannot be changed.")


def session_seconds(db: Session, at: Attempt) -> float:
    tot = 0.0
    for s in db.scalars(select(AttemptSession).where(AttemptSession.attempt_id == at.id)).all():
        tot += (s.ended_at or at.submitted_at or now()) - s.started_at
    return tot


def pause(db: Session, at: Attempt):
    with LOCK:
        require_open(at)
        if at.mode == "exam":
            raise HTTPException(409, "Exam Mode cannot be paused.")
        t = now()
        for s in db.scalars(select(AttemptSession).where(AttemptSession.attempt_id == at.id, AttemptSession.ended_at.is_(None))).all():
            s.ended_at = t
        at.status = "paused"
        record(db, at, None, "paused")
        db.commit()


def resume(db: Session, at: Attempt):
    with LOCK:
        if at.status == "active":
            return
        require_open(at, allow_paused=True)
        at.status = "active"
        db.add(AttemptSession(attempt_id=at.id, started_at=now()))
        record(db, at, None, "resumed")
        db.commit()


# ------------------------------------------------------------------ questions
def item(db: Session, at: Attempt, pos: int) -> AttemptQuestion:
    aq = db.scalar(select(AttemptQuestion).where(AttemptQuestion.attempt_id == at.id, AttemptQuestion.position == pos))
    if not aq:
        raise HTTPException(404, "Question not found.")
    return aq


def open_question(db: Session, at: Attempt, pos: int) -> AttemptQuestion:
    with LOCK:
        require_open(at)
        aq = item(db, at, pos)
        if at.nav_policy == "forward":
            if pos < at.current_pos:
                raise HTTPException(409, "Forward-only navigation: earlier questions are closed.")
            if pos > at.current_pos + 1:
                raise HTTPException(409, "Forward-only navigation: questions open in order.")
            if pos == at.current_pos + 1:
                prev = item(db, at, at.current_pos)
                prev.locked = True
                record(db, at, prev, "answer_submitted")
        if at.current_pos != pos or aq.visits == 0:
            aq.visits += 1
            if aq.first_open_at is None:
                aq.first_open_at = now()
            record(db, at, aq, "opened" if aq.visits == 1 else "revisited")
        at.current_pos = pos
        db.commit()
        return aq


def _key(seed, qid, x):
    return hashlib.sha256(f"{seed}|{qid}|{x}".encode()).hexdigest()


def public_view(at: Attempt, v: QuestionVersion, code: str) -> dict:
    """Public body with per-attempt deterministic ordering. Never includes the key."""
    b = dict(v.public["body"])
    if "options" in b:
        b["options"] = sorted(b["options"], key=lambda o: _key(at.seed, code, o["id"]))
    if v.type == "dnd":
        b["items"] = sorted(b["items"], key=lambda o: _key(at.seed, code, o["id"]))
        if b["mode"] == "match":
            b["targets"] = sorted(b["targets"], key=lambda o: _key(at.seed, code, "t" + o["id"]))
    if v.type == "dropdown":
        b["blanks"] = {k: sorted(o, key=lambda x: _key(at.seed, code, k + x)) for k, o in b["blanks"].items()}
    if "causes" in b:
        b["causes"] = sorted(b["causes"], key=lambda o: _key(at.seed, code, o["id"]))
    return {"code": code, "type": v.type, "difficulty": v.difficulty, "domain": v.domain, "stem": v.public["stem"],
            "exhibits": v.public["exhibits"], "body": b, "objective": v.public["objective"], "official": v.public["official"]}


def answer_of(db: Session, aq: AttemptQuestion) -> Answer | None:
    return db.scalar(select(Answer).where(Answer.attempt_question_id == aq.id))


def _clean(v: QuestionVersion, value: dict | None) -> dict | None:
    """Validate an answer against the question's public structure."""
    if value is None:
        return None
    b = v.public["body"]
    bad = HTTPException(422, "Answer does not match the question format.")
    if "options" in b:
        ids = {o["id"] for o in b["options"]}
        sel = value.get("selected", [])
        if not isinstance(sel, list) or not set(sel) <= ids or len(set(sel)) != len(sel) or len(sel) > b["select"]:
            raise bad
        return {"selected": sel}
    if v.type == "dnd":
        ids = {i["id"] for i in b["items"]}
        if b["mode"] == "order":
            o = value.get("order", [])
            if not set(o) <= ids or len(set(o)) != len(o):
                raise bad
            return {"order": o}
        m = value.get("map", {})
        tg = {t["id"] for t in b["targets"]}
        if not set(m) <= ids or not set(m.values()) <= tg:
            raise bad
        if b["mode"] in ("match", "label") and len(set(m.values())) != len(m):
            raise bad
        return {"map": m}
    if v.type == "dropdown":
        bl = value.get("blanks", {})
        if any(k not in b["blanks"] or (x and x not in b["blanks"][k]) for k, x in bl.items()):
            raise bad
        return {"blanks": {k: x for k, x in bl.items() if x}}
    if v.type == "troubleshoot":
        if value.get("cause") and value["cause"] not in {c["id"] for c in b["causes"]}:
            raise bad
        return {"cause": value.get("cause"), "explanation": str(value.get("explanation") or "")[:4000]}
    if v.type == "lab":
        fids = {f["id"] for f in b["doc_fields"]}
        return {"doc": {k: str(x)[:200] for k, x in (value.get("doc") or {}).items() if k in fids}}
    return {"notes": str(value.get("notes") or "")[:4000]}


def save_answer(db: Session, at: Attempt, pos: int, value: dict | None, client_id: str) -> dict:
    with LOCK:
        require_open(at)
        aq = item(db, at, pos)
        if at.nav_policy == "forward" and pos != at.current_pos:
            raise HTTPException(409, "Forward-only navigation: this question is closed.")
        if aq.locked:
            raise HTTPException(409, "This answer is locked.")
        v = aq.version
        value = _clean(v, value)
        ans = answer_of(db, aq)
        dup = db.scalar(select(AnswerRevision).where(AnswerRevision.attempt_question_id == aq.id, AnswerRevision.client_id == client_id))
        if dup or (ans and ans.value == value):
            return {"rev": ans.rev if ans else 0, "duplicate": True}
        t = now()
        if ans is None:
            ans = Answer(attempt_question_id=aq.id, value=None, rev=0, updated_at=t)
            db.add(ans)
        was_empty, empty = is_empty(ans.value), is_empty(value)
        complete = is_complete(v.type, v.public, value)
        ans.value, ans.rev, ans.updated_at = value, ans.rev + 1, t
        db.add(AnswerRevision(attempt_question_id=aq.id, rev=ans.rev, value=value, complete=complete, at=t, client_id=client_id))
        if aq.first_interaction_at is None:
            aq.first_interaction_at = t
        first = aq.first_answer_at is None
        typ = "answer_cleared" if empty else "first_answer" if first else "answer_changed"
        if not empty and first:
            aq.first_answer_at, aq.first_answer_active_ms = t, aq.active_ms
        elif not was_empty or not first:
            aq.changes += 1
        aq.final_answer_at = None if empty else t
        record(db, at, aq, typ, {"value": value, "complete": complete}, client_id)
        db.commit()
        return {"rev": ans.rev, "duplicate": False}


def set_state(db: Session, at: Attempt, pos: int, flagged=None, not_sure=None, confidence=None):
    with LOCK:
        require_open(at)
        aq = item(db, at, pos)
        if at.nav_policy == "forward" and pos != at.current_pos:
            raise HTTPException(409, "Forward-only navigation: this question is closed.")
        if flagged is not None and flagged != aq.flagged:
            aq.flagged = flagged
            record(db, at, aq, "flagged" if flagged else "unflagged")
        if not_sure is not None and not_sure != aq.not_sure:
            aq.not_sure = not_sure
            record(db, at, aq, "marked_not_sure" if not_sure else "unmarked_not_sure")
        if confidence is not None and confidence != aq.confidence:
            aq.confidence = confidence
            db.add(ConfidenceRecord(attempt_question_id=aq.id, value=confidence, at=now()))
            record(db, at, aq, "confidence_submitted", {"value": confidence})
        db.commit()


def client_events(db: Session, at: Attempt, events: list[dict]) -> int:
    """Batch of client telemetry. Each carries a unique id; duplicates are ignored."""
    with LOCK:
        require_open(at)
        n = 0
        ids = [e["id"] for e in events]
        done = set(db.scalars(select(InteractionEvent.client_id).where(InteractionEvent.attempt_id == at.id, InteractionEvent.client_id.in_(ids))).all())
        budget = session_seconds(db, at) * 1000 - (db.scalar(select(func.sum(AttemptQuestion.active_ms)).where(AttemptQuestion.attempt_id == at.id)) or 0)
        for e in sorted(events, key=lambda e: e.get("n", 0)):
            if e["id"] in done or e["type"] not in CLIENT_EVENTS:
                continue
            done.add(e["id"])
            aq = item(db, at, e["pos"]) if e.get("pos") else None
            if e["type"] == "heartbeat" and aq:
                # Active time is client-measured but can never exceed real session time.
                d = int(max(0, min(e.get("active_ms", 0), 60000, budget)))
                aq.active_ms += d
                budget -= d
            elif e["type"] == "first_interaction" and aq and aq.first_interaction_at is None:
                aq.first_interaction_at = now()
            record(db, at, aq, e["type"], {"active_ms": e.get("active_ms", 0)} if e["type"] == "heartbeat" else {}, e["id"])
            n += 1
        db.commit()
        return n


def hint(db: Session, at: Attempt, pos: int) -> str:
    with LOCK:
        require_open(at)
        if at.mode == "exam":
            raise HTTPException(403, "Hints are not available in Exam Mode.")
        aq = item(db, at, pos)
        if not aq.hint_used:
            aq.hint_used, at.assisted = True, True
            record(db, at, aq, "hint_accessed")
            db.commit()
        return aq.version.key["hint"]


def check(db: Session, at: Attempt, pos: int) -> dict:
    with LOCK:
        require_open(at)
        if at.mode == "exam":
            raise HTTPException(403, "Answer checking is not available in Exam Mode.")
        aq = item(db, at, pos)
        aq.checked, at.assisted = True, True
        res = grade_item(db, aq)
        if aq.version.type in PRACTICAL:
            record(db, at, aq, "lab_checked", {"score": res["score"]})
            db.commit()
            return {"score": res["score"], "correct": res["correct"], "detail": res["detail"], "evidence": res["evidence"], "locked": False}
        ans = answer_of(db, aq)
        if is_empty(ans.value if ans else None):
            raise HTTPException(409, "Answer the question before checking it.")
        aq.locked = True
        record(db, at, aq, "answer_submitted", {"checked": True})
        db.commit()
        k = aq.version.key
        return {"score": res["score"], "correct": res["correct"], "detail": res["detail"], "locked": True, "key": key_view(aq.version), "explanation": k["explanation"], "pages": k["pages"]}


def key_view(v: QuestionVersion) -> dict:
    return {k: v.key[k] for k in ("correct", "map", "order", "blanks", "cause", "doc", "reference", "verify", "cause_text") if k in v.key}


# ------------------------------------------------------------------ labs
def lab_instance(db: Session, at: Attempt, aq: AttemptQuestion, create=True) -> LabInstance | None:
    li = db.scalar(select(LabInstance).where(LabInstance.attempt_question_id == aq.id))
    if li is None and create:
        d = db.scalar(select(LabDefinition).where(LabDefinition.question_version_id == aq.question_version_id))
        if not d:
            raise HTTPException(409, "This question has no lab.")
        li = LabInstance(attempt_question_id=aq.id, user_id=at.user_id, definition_id=d.id, provider=d.provider,
                         authentic=PROVIDERS[d.provider].capability().authentic, created_at=now())
        db.add(li)
        db.flush()
        record(db, at, aq, "lab_opened", {"provider": d.provider})
        db.commit()
    return li


def lab_key(li: LabInstance) -> str:
    return f"lab{li.id}.{li.epoch}"


def lab_ensure(db: Session, li: LabInstance) -> str:
    k = lab_key(li)
    if not SIM.exists(k):
        d = db.get(LabDefinition, li.definition_id)
        hist = db.execute(select(LabEvent.device, LabEvent.line).where(LabEvent.instance_id == li.id, LabEvent.epoch == li.epoch, LabEvent.type == "command")
                          .order_by(LabEvent.id)).all()
        SIM.create(k, d.topology, [(a, b) for a, b in hist])
    return k


def lab_exec(db: Session, li: LabInstance, device: str, line: str, at: Attempt | None = None, aq: AttemptQuestion | None = None) -> dict:
    with LOCK:
        k = lab_ensure(db, li)
        net = SIM.net(k)
        if device not in net.devices:
            raise HTTPException(404, "Unknown device.")
        line = line[:500]
        net.ensure()
        before = fingerprint(net.devices[device])
        out = SIM.execute(k, device, line)
        changed = fingerprint(net.devices[device]) != before
        if line.strip():
            db.add(LabEvent(instance_id=li.id, epoch=li.epoch, type="command", device=device, line=line, output=out["output"][:20000], changed=changed, at=now()))
            if at is not None:
                if aq.first_interaction_at is None:
                    aq.first_interaction_at = now()
                if changed and aq.first_answer_at is None:
                    aq.first_answer_at, aq.first_answer_active_ms = now(), aq.active_ms
                if changed:
                    aq.final_answer_at = now()
                record(db, at, aq, "cli_command", {"device": device, "line": line})
        db.commit()
        net.ensure()
        return {**out, "changed": changed, "links": SIM.links(k)}


def lab_reset(db: Session, li: LabInstance):
    with LOCK:
        SIM.destroy(lab_key(li))
        li.epoch += 1
        db.add(LabEvent(instance_id=li.id, epoch=li.epoch, type="reset", at=now()))
        db.commit()


def lab_log(db: Session, li: LabInstance) -> list[dict]:
    rows = db.scalars(select(LabEvent).where(LabEvent.instance_id == li.id, LabEvent.epoch == li.epoch, LabEvent.type == "command").order_by(LabEvent.id)).all()
    return [{"device": e.device, "line": e.line, "output": e.output or "", "changed": e.changed, "at": e.at} for e in rows]


# ------------------------------------------------------------------ grading
def grade_item(db: Session, aq: AttemptQuestion) -> dict:
    v = aq.version
    ans = answer_of(db, aq)
    value = ans.value if ans else None
    ev = None
    if v.type in PRACTICAL:
        li = db.scalar(select(LabInstance).where(LabInstance.attempt_question_id == aq.id))
        if li:
            k = lab_ensure(db, li)
            ev = lab_evidence(v.type, v.key, SIM.validate(k, v.key["checks"]), lab_log(db, li), value)
            ev["provider"], ev["authentic"] = li.provider, li.authentic
            ev["state"] = SIM.capture(k)
        else:
            ev = lab_evidence(v.type, v.key, [{"id": c["id"], "desc": c["desc"], "weight": c.get("weight", 1), "group": c.get("group", "functionality"),
                                               "preserve": c.get("preserve", False), "passed": False, "evidence": "lab not opened"} for c in v.key["checks"]], [], value)
    r = grade(v.type, v.public, v.key, value, ev)
    r["evidence"] = ev
    return r


def finalize(db: Session, at: Attempt, expired=False):
    """Grade and close. After this, the attempt and everything under it is read-only."""
    from ..analytics.engine import snapshot
    with LOCK:
        if at.status not in OPEN:
            return
        t = min(now(), at.deadline_at) if at.deadline_at else now()
        items = db.scalars(select(AttemptQuestion).where(AttemptQuestion.attempt_id == at.id).order_by(AttemptQuestion.position)).all()
        for aq in items:
            r = grade_item(db, aq)
            first = None
            if aq.version.type not in PRACTICAL:
                rev = db.scalar(select(AnswerRevision).where(AnswerRevision.attempt_question_id == aq.id, AnswerRevision.complete.is_(True)).order_by(AnswerRevision.rev))
                if rev:
                    first = grade(aq.version.type, aq.version.public, aq.version.key, rev.value)["correct"]
            if r["evidence"]:
                li = db.scalar(select(LabInstance).where(LabInstance.attempt_question_id == aq.id))
                if li:
                    li.evidence, li.status = r["evidence"], "closed"
                    SIM.destroy(lab_key(li))
            db.add(QuestionScore(attempt_question_id=aq.id, scoring_version=config.SCORING_VERSION, score=r["score"], correct=r["correct"], answered=r["answered"],
                                 first_correct=first, detail={**r["detail"], "errors": r["errors"], "evidence": {k: v for k, v in (r["evidence"] or {}).items() if k != "state"}}))
            if r["answered"] and not aq.locked:
                record(db, at, aq, "answer_submitted", {"auto": expired}, t=t)
            elif not r["answered"] and expired:
                record(db, at, aq, "timeout", t=t)
            aq.locked = True
        for s in db.scalars(select(AttemptSession).where(AttemptSession.attempt_id == at.id, AttemptSession.ended_at.is_(None))).all():
            s.ended_at = t
        at.status, at.submitted_at = "expired" if expired else "submitted", t
        record(db, at, None, "expired" if expired else "submitted", t=t)
        db.flush()
        snapshot(db, at)
        db.commit()
