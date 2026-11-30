"""Exam form generation: at least 120 mixed tasks per exam, different on every attempt.

Two kinds of form:
- Trial form: the trial's own 120 tasks keep the blueprint. Tasks the user has already seen are
  swapped for unseen tasks of the same type that test the same skill (retest items for single
  choice, simulator-verified extra tasks for config, troubleshoot and lab). Unseen trial tasks
  stay, so a first exposure is still the published parallel form, only in a new order.
- Mixed exam: 120 tasks drawn from the whole bank with the trial blueprint, unseen first,
  spread over all skills, with few tasks from one generated family.

Every form is then ordered per attempt: practical tasks are spread through the exam and
neighbouring tasks avoid the same domain where possible.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Attempt, AttemptQuestion, Question, QuestionVersion, Trial, TrialQuestion, User

MIN_TASKS = 120
PRACTICAL = ("config", "troubleshoot", "lab")
FAMILY_CAP = 1
# Where substitutes for a seen trial task may come from, by task type. Other trials' tasks are
# never used as substitutes, so a trial the user has not started stays unseen.
SUBSTITUTE_POOLS = {"single": ("retest",), "config": ("extra",), "troubleshoot": ("extra",), "lab": ("extra",)}


def exposure(db: Session, user: User) -> Counter:
    """How many attempts of this user contained each question (by question id)."""
    rows = db.execute(select(QuestionVersion.question_id).join(AttemptQuestion, AttemptQuestion.question_version_id == QuestionVersion.id)
                      .join(Attempt, Attempt.id == AttemptQuestion.attempt_id).where(Attempt.user_id == user.id)).all()
    return Counter(r[0] for r in rows)


def _family(v: QuestionVersion) -> str | None:
    return (v.verification or {}).get("family")


def _skills(v: QuestionVersion) -> set[str]:
    return set(v.public.get("skills") or [])


def _bank(db: Session, pools) -> list[tuple[QuestionVersion, Question]]:
    return db.execute(select(QuestionVersion, Question).join(Question, Question.id == QuestionVersion.question_id)
                      .where(QuestionVersion.active.is_(True), Question.pool.in_(pools))).all()


class _Picker:
    """Shared state while filling a form: no duplicates, few tasks per family."""

    def __init__(self, seen: Counter, rng: random.Random):
        self.seen, self.rng = seen, rng
        self.used: set[int] = set()
        self.families: Counter = Counter()

    def ok(self, v: QuestionVersion) -> bool:
        f = _family(v)
        return v.question_id not in self.used and (f is None or self.families[f] < FAMILY_CAP)

    def take(self, v: QuestionVersion) -> QuestionVersion:
        self.used.add(v.question_id)
        if _family(v):
            self.families[_family(v)] += 1
        return v

    def best(self, cands: list[QuestionVersion], tier) -> QuestionVersion | None:
        """Least-seen first, then by the given tier (lower is better), random among equals."""
        cands = [c for c in cands if self.ok(c)]
        if not cands:
            return None
        self.rng.shuffle(cands)
        return min(cands, key=lambda c: (self.seen[c.question_id], tier(c)))


def trial_form(db: Session, user: User, trial: Trial, rng: random.Random) -> list[QuestionVersion]:
    seen = exposure(db, user)
    p = _Picker(seen, rng)
    tqs = db.scalars(select(TrialQuestion).where(TrialQuestion.trial_id == trial.id).order_by(TrialQuestion.position)).all()
    own = [db.scalar(select(QuestionVersion).where(QuestionVersion.question_id == tq.question_id, QuestionVersion.active.is_(True))) for tq in tqs]
    for v in own:  # unseen own tasks are reserved first so substitutes never crowd them out
        if not seen[v.question_id]:
            p.take(v)
    subs: dict[str, list[QuestionVersion]] = defaultdict(list)
    for v, q in _bank(db, sorted({x for ps in SUBSTITUTE_POOLS.values() for x in ps})):
        if q.pool in SUBSTITUTE_POOLS.get(v.type, ()):
            subs[v.type].append(v)
    out = []
    for v in own:
        if not seen[v.question_id]:
            out.append(v)
            continue
        sk = _skills(v)

        def tier(c, v=v, sk=sk):
            return (0 if _skills(c) & sk else 1 if c.domain == v.domain else 2, c.difficulty != v.difficulty)
        # The original competes as a candidate too; it only wins if every substitute was seen as often.
        cands = [c for c in subs[v.type] if c.domain == v.domain or _skills(c) & sk or v.type in PRACTICAL]
        pick = p.best(cands + [v], lambda c: (0, 0, 1) if c is v else (*tier(c), 0))
        out.append(p.take(pick or v))
    return out


def blueprint(db: Session) -> Counter:
    """Task types of one trial form, the shape every mixed exam copies."""
    t = db.scalar(select(Trial).order_by(Trial.number))
    if not t:
        return Counter()
    rows = db.execute(select(QuestionVersion.type).join(TrialQuestion, TrialQuestion.question_id == QuestionVersion.question_id)
                      .where(TrialQuestion.trial_id == t.id, QuestionVersion.active.is_(True))).all()
    return Counter(r[0] for r in rows)


def mixed_form(db: Session, user: User, rng: random.Random, size: int = MIN_TASKS) -> list[QuestionVersion]:
    seen = exposure(db, user)
    p = _Picker(seen, rng)
    bp = blueprint(db)
    total = sum(bp.values()) or 1
    want = {t: max(1, round(n * size / total)) for t, n in bp.items()}
    while sum(want.values()) < size:  # rounding never leaves the exam under the minimum
        want[max(bp, key=lambda t: bp[t])] += 1
    by_type: dict[str, list[QuestionVersion]] = defaultdict(list)
    pool_of: dict[int, str] = {}
    for v, q in _bank(db, ("trial", "retest", "extra")):
        by_type[v.type].append(v)
        pool_of[v.question_id] = q.pool
    skill_count: Counter = Counter()
    out = []
    for typ in sorted(want, key=lambda t: len(by_type[t])):  # scarce types first
        for _ in range(want[typ]):
            # Unseen tasks first; among them, prefer tasks outside the trial forms (so trials stay
            # unseen), then the least covered skills in this exam.
            pick = p.best(by_type[typ], lambda c: (pool_of[c.question_id] == "trial", min((skill_count[s] for s in _skills(c)), default=0)))
            if pick is None:
                break
            p.take(pick)
            skill_count.update(_skills(pick))
            out.append(pick)
    return out


def arrange(vers: list[QuestionVersion], rng: random.Random) -> list[QuestionVersion]:
    """Per-attempt order: practical tasks spread evenly with jitter, few same-domain neighbours."""
    prac = [v for v in vers if v.type in PRACTICAL]
    rest = [v for v in vers if v.type not in PRACTICAL]
    rng.shuffle(prac)
    rng.shuffle(rest)
    # Break up runs of the same domain among the non-practical tasks.
    for i in range(1, len(rest)):
        if rest[i].domain == rest[i - 1].domain:
            for j in range(i + 1, len(rest)):
                if rest[j].domain != rest[i - 1].domain and (j + 1 >= len(rest) or rest[i].domain != rest[j + 1].domain):
                    rest[i], rest[j] = rest[j], rest[i]
                    break
    n = len(vers)
    slots = set()
    if prac:
        gap = n / len(prac)
        for k in range(len(prac)):
            s = int(gap * k + rng.uniform(0.2, 0.8) * gap)
            while s in slots or s >= n:
                s = (s + 1) % n
            slots.add(s)
    out, pi, ri = [], iter(prac), iter(rest)
    for i in range(n):
        out.append(next(pi) if i in slots else next(ri))
    return out
