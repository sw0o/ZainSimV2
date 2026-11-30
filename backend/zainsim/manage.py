"""python -m zainsim.manage {migrate|seed|init|backup [file]|restore <file>}"""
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


def backup_to(path: str | None):
    import time
    from pathlib import Path
    from . import backup as bk
    dest = Path(path) if path else bk.backups_dir() / time.strftime("zainsim-backup-%Y%m%d-%H%M%S.db")
    print("Backup written:", bk.snapshot(dest))


def restore_from(path: str):
    from pathlib import Path
    from . import backup as bk
    info = bk.restore(Path(path))
    print(f"Restored {info['attempts']} attempts for {', '.join(info['users']) or 'no accounts'}. Previous database saved as data/backups/{info['safety_copy']}.")


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "init"
    if a == "backup":
        backup_to(sys.argv[2] if len(sys.argv) > 2 else None)
    if a == "restore":
        if len(sys.argv) < 3:
            sys.exit("Usage: python -m zainsim.manage restore <backup.db>")
        restore_from(sys.argv[2])
    if a in ("migrate", "init"):
        migrate()
    if a in ("seed", "init"):
        seed_bank()
