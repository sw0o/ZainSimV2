"""Normalised persistence model. JSON columns hold immutable documents (question
bodies, evidence); anything queried or aggregated has its own column."""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

PK = lambda: mapped_column(Integer, primary_key=True)
FK = lambda t, **k: mapped_column(ForeignKey(t, ondelete=k.pop("ondelete", "CASCADE")), index=True, **k)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = PK()
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[float] = mapped_column(Float)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[float] = mapped_column(Float, default=0)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[int] = PK()
    user_id: Mapped[int] = FK("users.id")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[float] = mapped_column(Float)
    expires_at: Mapped[float] = mapped_column(Float)


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[int] = PK()
    code: Mapped[str] = mapped_column(String(32), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    scope: Mapped[str] = mapped_column(Text)


class Trial(Base):
    __tablename__ = "trials"
    id: Mapped[int] = PK()
    assessment_id: Mapped[int] = FK("assessments.id")
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(100))
    duration_s: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint("assessment_id", "number"),)


class Skill(Base):
    __tablename__ = "skills"
    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    domain: Mapped[str] = mapped_column(String(48), index=True)
    pages: Mapped[str] = mapped_column(String(40))
    objective: Mapped[str] = mapped_column(String(40))
    official: Mapped[bool] = mapped_column(Boolean)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = PK()
    code: Mapped[str] = mapped_column(String(24), unique=True)
    pool: Mapped[str] = mapped_column(String(16))  # trial | retest
    versions: Mapped[list["QuestionVersion"]] = relationship(back_populates="question")


class QuestionVersion(Base):
    __tablename__ = "question_versions"
    id: Mapped[int] = PK()
    question_id: Mapped[int] = FK("questions.id")
    version: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64))
    type: Mapped[str] = mapped_column(String(16), index=True)
    difficulty: Mapped[str] = mapped_column(String(8))
    domain: Mapped[str] = mapped_column(String(48))
    est_seconds: Mapped[int] = mapped_column(Integer)
    public: Mapped[dict] = mapped_column(JSON)
    key: Mapped[dict] = mapped_column(JSON)  # server-side only
    verification: Mapped[dict] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    question: Mapped[Question] = relationship(back_populates="versions")
    __table_args__ = (UniqueConstraint("question_id", "version"),)


class QuestionSkill(Base):
    __tablename__ = "question_skills"
    id: Mapped[int] = PK()
    question_version_id: Mapped[int] = FK("question_versions.id")
    skill_code: Mapped[str] = FK("skills.code")


class TrialQuestion(Base):
    __tablename__ = "trial_questions"
    id: Mapped[int] = PK()
    trial_id: Mapped[int] = FK("trials.id")
    question_id: Mapped[int] = FK("questions.id")
    position: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint("trial_id", "position"),)


class LabDefinition(Base):
    __tablename__ = "lab_definitions"
    id: Mapped[int] = PK()
    question_version_id: Mapped[int | None] = mapped_column(ForeignKey("question_versions.id", ondelete="CASCADE"), index=True, unique=True)
    code: Mapped[str] = mapped_column(String(48))
    provider: Mapped[str] = mapped_column(String(16))
    topology: Mapped[dict] = mapped_column(JSON)


class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = PK()
    user_id: Mapped[int] = FK("users.id")
    trial_id: Mapped[int | None] = FK("trials.id", nullable=True)
    kind: Mapped[str] = mapped_column(String(12))  # trial | retest
    mode: Mapped[str] = mapped_column(String(8))  # try | exam
    nav_policy: Mapped[str] = mapped_column(String(12))  # free | forward | cert
    seed: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(12), index=True)  # active | paused | submitted | expired
    started_at: Mapped[float] = mapped_column(Float)
    deadline_at: Mapped[float | None] = mapped_column(Float)
    submitted_at: Mapped[float | None] = mapped_column(Float)
    duration_s: Mapped[int] = mapped_column(Integer)
    current_pos: Mapped[int] = mapped_column(Integer, default=1)
    assisted: Mapped[bool] = mapped_column(Boolean, default=False)
    repeat_exposure: Mapped[bool] = mapped_column(Boolean, default=False)
    event_seq: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(120))
    items: Mapped[list["AttemptQuestion"]] = relationship(order_by="AttemptQuestion.position", back_populates="attempt")


class AttemptSession(Base):
    """One uninterrupted working session; pause closes it, resume opens another."""
    __tablename__ = "attempt_sessions"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    started_at: Mapped[float] = mapped_column(Float)
    ended_at: Mapped[float | None] = mapped_column(Float)


class AttemptQuestion(Base):
    __tablename__ = "attempt_questions"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    question_version_id: Mapped[int] = FK("question_versions.id", ondelete="RESTRICT")
    position: Mapped[int] = mapped_column(Integer)
    visits: Mapped[int] = mapped_column(Integer, default=0)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    not_sure: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence: Mapped[int | None] = mapped_column(Integer)
    hint_used: Mapped[bool] = mapped_column(Boolean, default=False)
    checked: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    active_ms: Mapped[int] = mapped_column(Integer, default=0)
    first_open_at: Mapped[float | None] = mapped_column(Float)
    first_interaction_at: Mapped[float | None] = mapped_column(Float)
    first_answer_at: Mapped[float | None] = mapped_column(Float)
    first_answer_active_ms: Mapped[int | None] = mapped_column(Integer)
    final_answer_at: Mapped[float | None] = mapped_column(Float)
    changes: Mapped[int] = mapped_column(Integer, default=0)
    attempt: Mapped[Attempt] = relationship(back_populates="items")
    version: Mapped[QuestionVersion] = relationship()
    __table_args__ = (UniqueConstraint("attempt_id", "position"),)


class Answer(Base):
    __tablename__ = "answers"
    id: Mapped[int] = PK()
    attempt_question_id: Mapped[int] = FK("attempt_questions.id", unique=True)
    value: Mapped[dict | None] = mapped_column(JSON)
    rev: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[float] = mapped_column(Float)


class AnswerRevision(Base):
    __tablename__ = "answer_revisions"
    id: Mapped[int] = PK()
    attempt_question_id: Mapped[int] = FK("attempt_questions.id")
    rev: Mapped[int] = mapped_column(Integer)
    value: Mapped[dict | None] = mapped_column(JSON)
    complete: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[float] = mapped_column(Float)
    client_id: Mapped[str] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("attempt_question_id", "client_id"),)


class InteractionEvent(Base):
    __tablename__ = "interaction_events"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    attempt_question_id: Mapped[int | None] = FK("attempt_questions.id", nullable=True)
    seq: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(24), index=True)
    at: Mapped[float] = mapped_column(Float)  # server clock
    active_ms: Mapped[int] = mapped_column(Integer, default=0)
    client_id: Mapped[str | None] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (UniqueConstraint("attempt_id", "client_id"), UniqueConstraint("attempt_id", "seq"))


class ConfidenceRecord(Base):
    __tablename__ = "confidence_records"
    id: Mapped[int] = PK()
    attempt_question_id: Mapped[int] = FK("attempt_questions.id")
    value: Mapped[int] = mapped_column(Integer)
    at: Mapped[float] = mapped_column(Float)


class QuestionScore(Base):
    __tablename__ = "question_scores"
    id: Mapped[int] = PK()
    attempt_question_id: Mapped[int] = FK("attempt_questions.id")
    scoring_version: Mapped[str] = mapped_column(String(16))
    score: Mapped[float] = mapped_column(Float)
    correct: Mapped[bool] = mapped_column(Boolean)
    answered: Mapped[bool] = mapped_column(Boolean)
    first_correct: Mapped[bool | None] = mapped_column(Boolean)
    detail: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (UniqueConstraint("attempt_question_id", "scoring_version"),)


class AttemptScore(Base):
    __tablename__ = "attempt_scores"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    scoring_version: Mapped[str] = mapped_column(String(16))
    technical: Mapped[float] = mapped_column(Float)
    practical: Mapped[float | None] = mapped_column(Float)
    detail: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[float] = mapped_column(Float)
    __table_args__ = (UniqueConstraint("attempt_id", "scoring_version"),)


class BenchmarkResult(Base):
    __tablename__ = "benchmark_results"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    category: Mapped[str] = mapped_column(String(16))
    scoring_version: Mapped[str] = mapped_column(String(16))
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[float] = mapped_column(Float)


class SkillDiagnostic(Base):
    """Snapshot of skill evidence taken when an attempt is finalised."""
    __tablename__ = "skill_diagnostics"
    id: Mapped[int] = PK()
    attempt_id: Mapped[int] = FK("attempts.id")
    skill_code: Mapped[str] = FK("skills.code")
    label: Mapped[str] = mapped_column(String(32))
    accuracy: Mapped[float | None] = mapped_column(Float)
    observations: Mapped[int] = mapped_column(Integer)
    detail: Mapped[dict] = mapped_column(JSON)


class LabInstance(Base):
    __tablename__ = "lab_instances"
    id: Mapped[int] = PK()
    attempt_question_id: Mapped[int | None] = FK("attempt_questions.id", nullable=True)
    user_id: Mapped[int] = FK("users.id")
    definition_id: Mapped[int] = FK("lab_definitions.id")
    provider: Mapped[str] = mapped_column(String(16))
    authentic: Mapped[bool] = mapped_column(Boolean, default=False)
    epoch: Mapped[int] = mapped_column(Integer, default=0)  # incremented by reset
    status: Mapped[str] = mapped_column(String(12), default="active")
    created_at: Mapped[float] = mapped_column(Float)
    evidence: Mapped[dict | None] = mapped_column(JSON)


class LabEvent(Base):
    __tablename__ = "lab_events"
    id: Mapped[int] = PK()
    instance_id: Mapped[int] = FK("lab_instances.id")
    epoch: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(12))  # command | reset | check
    device: Mapped[str | None] = mapped_column(String(32))
    line: Mapped[str | None] = mapped_column(Text)
    output: Mapped[str | None] = mapped_column(Text)
    changed: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[float] = mapped_column(Float)


class Retest(Base):
    __tablename__ = "retests"
    id: Mapped[int] = PK()
    user_id: Mapped[int] = FK("users.id")
    attempt_id: Mapped[int] = FK("attempts.id")
    source_attempt_id: Mapped[int | None] = FK("attempts.id", nullable=True)
    skills: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[float] = mapped_column(Float)


Index("ix_aq_attempt_pos", AttemptQuestion.attempt_id, AttemptQuestion.position)
