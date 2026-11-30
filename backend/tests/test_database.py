import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect, select
from zainsim import config
from zainsim.content.seed import seed
from zainsim.db import Base
from zainsim.models import Question, QuestionVersion


def test_migrations_create_every_model_table_and_column(tmp_path):
    env = {**os.environ, "ZAINSIM_DATA": str(tmp_path), "ZAINSIM_DB": f"sqlite:///{tmp_path}/m.db"}
    for _ in range(2):  # idempotent
        subprocess.run([sys.executable, "-m", "zainsim.manage", "migrate"], check=True, env=env, cwd=config.ROOT / "backend", capture_output=True)
    ins = inspect(create_engine(env["ZAINSIM_DB"]))
    for t in Base.metadata.tables.values():
        assert {c.name for c in t.columns} == {c["name"] for c in ins.get_columns(t.name)}, t.name
    from alembic import command
    from alembic.config import Config
    c = Config()
    c.set_main_option("script_location", str(config.ROOT / "backend" / "migrations"))
    command.check(c)


def test_reseed_is_idempotent_and_versions_changes(db):
    n = db.query(QuestionVersion).count()
    seed(db)
    assert db.query(QuestionVersion).count() == n
    q = db.scalar(select(Question).where(Question.code == "R-001"))
    v = db.scalar(select(QuestionVersion).where(QuestionVersion.question_id == q.id, QuestionVersion.active.is_(True)))
    v.content_hash = "changed"
    db.commit()
    seed(db)
    vs = db.scalars(select(QuestionVersion).where(QuestionVersion.question_id == q.id).order_by(QuestionVersion.version)).all()
    assert [x.active for x in vs] == [False, True] and vs[1].version == 2


def test_content_build_is_clean_and_reproducible():
    """Rebuilds the bank from source: every oracle, simulator and lab check runs again."""
    before = {f.name: f.read_bytes() for f in config.BANK.glob("*.json")}
    r = subprocess.run([sys.executable, str(config.ROOT / "content" / "authoring" / "build.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]
    assert before == {f.name: f.read_bytes() for f in config.BANK.glob("*.json")}
