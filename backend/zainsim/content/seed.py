"""Load the validated question bank into the database. Idempotent: a changed question
becomes a new version; versions used by historical attempts are never altered."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config
from ..models import (Assessment, LabDefinition, Question, QuestionSkill, QuestionVersion, Skill, Trial, TrialQuestion)
from .taxonomy import S

SANDBOX = {
    "devices": {
        "R1": {"kind": "router", "interfaces": ["g0/0", "g0/1", "g0/2"], "x": 420, "y": 40},
        "R2": {"kind": "router", "interfaces": ["g0/0", "g0/1", "g0/2"], "x": 700, "y": 40},
        "SW1": {"kind": "l3switch", "interfaces": ["g0/0", "g0/1", "g0/2", "g0/3", "g1/0", "g1/1"], "x": 300, "y": 220},
        "SW2": {"kind": "l3switch", "interfaces": ["g0/0", "g0/1", "g0/2", "g0/3", "g1/0", "g1/1"], "x": 600, "y": 220},
        "SW3": {"kind": "switch", "interfaces": ["g0/0", "g0/1", "g0/2", "g0/3"], "x": 450, "y": 380},
        "PC1": {"kind": "pc", "interfaces": ["e0"], "x": 160, "y": 380}, "PC2": {"kind": "pc", "interfaces": ["e0"], "x": 760, "y": 380},
        "PC3": {"kind": "pc", "interfaces": ["e0"], "x": 360, "y": 520}, "PC4": {"kind": "pc", "interfaces": ["e0"], "x": 560, "y": 520}},
    "links": [["R1", "g0/0", "R2", "g0/0"], ["R1", "g0/1", "SW1", "g0/0"], ["R2", "g0/1", "SW2", "g0/0"], ["SW1", "g0/1", "SW2", "g0/1"],
              ["SW1", "g0/2", "SW2", "g0/2"], ["SW1", "g0/3", "SW3", "g0/0"], ["SW2", "g0/3", "SW3", "g0/1"], ["SW1", "g1/0", "PC1", "e0"],
              ["SW2", "g1/0", "PC2", "e0"], ["SW3", "g0/2", "PC3", "e0"], ["SW3", "g0/3", "PC4", "e0"]]}


def digest(q: dict) -> str:
    return hashlib.sha256(json.dumps({k: q[k] for k in q if k != "position"}, sort_keys=True).encode()).hexdigest()


def seed(db: Session) -> dict:
    for code, (name, pages, obj, off) in S.items():
        row = db.get(Skill, code) or Skill(code=code)
        row.name, row.domain, row.pages, row.objective, row.official = name, code.split(".")[0], pages, obj, off
        db.add(row)
    a = db.scalar(select(Assessment).where(Assessment.code == "A1"))
    if not a:
        a = Assessment(code="A1", title="Assessment 1: Foundations through Transport",
                       scope="Jeremy's IT Lab CCNA 200-301 Notes, pages 1-204 (ends before IPv6)")
        db.add(a)
        db.flush()
    counts = {}
    for n in (1, 2, 3):
        t = db.scalar(select(Trial).where(Trial.assessment_id == a.id, Trial.number == n))
        if not t:
            t = Trial(assessment_id=a.id, number=n, title=f"Trial {n}", duration_s=config.TRIAL_SECONDS)
            db.add(t)
            db.flush()
        f = config.BANK / f"trial{n}.json"
        qs = json.loads(f.read_text()) if f.exists() else []
        db.query(TrialQuestion).filter(TrialQuestion.trial_id == t.id).delete()
        db.flush()
        for pos, q in enumerate(qs, 1):
            ver = _upsert(db, q, "trial")
            db.add(TrialQuestion(trial_id=t.id, question_id=ver.question_id, position=pos))
        counts[n] = len(qs)
    f = config.BANK / "retest.json"
    rs = json.loads(f.read_text()) if f.exists() else []
    for q in rs:
        _upsert(db, q, "retest")
    counts["retest"] = len(rs)
    # Simulator-verified practical tasks. Not part of any trial form; used by the exam generator
    # as unseen substitutes on repeat attempts and in mixed exams.
    f = config.BANK / "extra.json"
    xs = json.loads(f.read_text()) if f.exists() else []
    for q in xs:
        _upsert(db, q, "extra")
    counts["extra"] = len(xs)
    if not db.scalar(select(LabDefinition).where(LabDefinition.code == "sandbox")):
        db.add(LabDefinition(code="sandbox", provider="zainsim", topology=SANDBOX))
    db.commit()
    return counts


def _upsert(db: Session, q: dict, pool: str) -> QuestionVersion:
    row = db.scalar(select(Question).where(Question.code == q["id"]))
    if not row:
        row = Question(code=q["id"], pool=pool)
        db.add(row)
        db.flush()
    h = digest(q)
    cur = db.scalar(select(QuestionVersion).where(QuestionVersion.question_id == row.id, QuestionVersion.active.is_(True)))
    if cur and cur.content_hash == h:
        return cur
    if cur:
        cur.active = False
    n = (db.scalar(select(func.max(QuestionVersion.version)).where(QuestionVersion.question_id == row.id)) or 0) + 1
    ver = QuestionVersion(
        question_id=row.id, version=n, content_hash=h, type=q["type"], difficulty=q["difficulty"], domain=q["domain"], est_seconds=q["est_seconds"],
        public={k: q[k] for k in ("stem", "exhibits", "body", "skills", "objective", "official")},
        key={**q["key"], "explanation": q["explanation"], "hint": q["hint"], "pages": q["pages"]}, verification=q["verification"], active=True)
    db.add(ver)
    db.flush()
    for s in q["skills"]:
        db.add(QuestionSkill(question_version_id=ver.id, skill_code=s))
    if q["type"] in ("config", "troubleshoot", "lab"):
        db.add(LabDefinition(code=f"{q['id']}v{n}", question_version_id=ver.id, provider="zainsim", topology=q["key"]["topology"]))
    db.flush()
    return ver
