"""python -m zainsim.manage {migrate|seed|init|check}"""
from __future__ import annotations

import sys

from alembic import command
from alembic.config import Config

from . import config


def migrate():
    c = Config()
    c.set_main_option("script_location", str(config.ROOT / "backend" / "migrations"))
    command.upgrade(c, "head")


def seed_bank():
    from .content.seed import seed
    from .db import SessionLocal
    with SessionLocal() as db:
        print("Question bank:", seed(db))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "init"
    if a in ("migrate", "init"):
        migrate()
    if a in ("seed", "init"):
        seed_bank()
