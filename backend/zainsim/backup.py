"""Backup and restore of the local SQLite database.

A backup is a plain SQLite file made with SQLite's online backup API, so it is a
consistent copy even while the app is running. Sign-in sessions are removed from
every copy. Restoring replaces the whole database (every account on this Mac),
so a safety copy of the current database is always written first to
data/backups/pre-restore-*.db.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from . import config
from .db import Base

MAX_BYTES = 512 * 1024 * 1024
HEADER = b"SQLite format 3\x00"


class BackupError(ValueError):
    pass


def live_path() -> Path:
    if not config.DB_URL.startswith("sqlite:///"):
        raise BackupError("Backup and restore are available for SQLite only.")
    return Path(config.DB_URL.removeprefix("sqlite:///"))


def backups_dir() -> Path:
    d = config.DATA / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def snapshot(dest: Path) -> Path:
    """Write a consistent copy of the live database to dest, without sign-in sessions."""
    src = sqlite3.connect(live_path())
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
        dst.execute("DELETE FROM auth_sessions")
        dst.commit()
    finally:
        dst.close()
        src.close()
    return dest


def _revision(con: sqlite3.Connection) -> str | None:
    try:
        row = con.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError:
        return None
    return row[0] if row else None


def inspect(path: Path) -> dict:
    """Check that path is a ZainSim database this version can restore. Returns a summary."""
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise BackupError("The file is larger than 512 MB.")
    with path.open("rb") as f:
        if f.read(16) != HEADER:
            raise BackupError("This is not a ZainSim backup (not an SQLite database).")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        try:
            ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.DatabaseError as e:
            raise BackupError(f"The backup file is damaged: {e}.") from e
        if ok != "ok":
            raise BackupError("The backup file failed the SQLite integrity check.")
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = sorted(set(Base.metadata.tables) - tables)
        if missing:
            raise BackupError("This is not a ZainSim backup. Missing tables: " + ", ".join(missing[:5]) + ".")
        rev = _revision(con)
        live = sqlite3.connect(live_path())
        try:
            cur = _revision(live)
        finally:
            live.close()
        if rev != cur:
            raise BackupError(f"The backup was made with database version {rev or 'unknown'}; this ZainSim uses {cur}. Restore it with the matching ZainSim version.")
        n = lambda t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]  # noqa: E731
        users = [r[0] for r in con.execute("SELECT username FROM users ORDER BY id")]
        return {"bytes": size, "schema": rev, "users": users, "attempts": n("attempts"),
                "finished": con.execute("SELECT count(*) FROM attempts WHERE status IN ('submitted', 'expired')").fetchone()[0],
                "retests": n("retests"), "lab_instances": n("lab_instances")}
    finally:
        con.close()


def restore(src: Path) -> dict:
    """Replace the live database with src. Writes a safety copy first. Returns the summary and safety path."""
    from .db import engine
    from .exam.service import LOCK
    from .labs.provider import SIM

    info = inspect(src)
    with LOCK:
        safety = snapshot(backups_dir() / time.strftime("pre-restore-%Y%m%d-%H%M%S.db"))
        engine.dispose()
        s = sqlite3.connect(src)
        d = sqlite3.connect(live_path(), timeout=30)
        try:
            s.backup(d)
            d.execute("DELETE FROM auth_sessions")
            d.commit()
        finally:
            d.close()
            s.close()
        engine.dispose()
        # Labs are rebuilt from the restored command history on next use.
        SIM._labs.clear()
    return {**info, "safety_copy": safety.name}


def list_backups() -> list[dict]:
    d = backups_dir()
    return [{"name": f.name, "bytes": f.stat().st_size, "modified": int(f.stat().st_mtime)}
            for f in sorted(d.glob("*.db"), key=lambda f: f.stat().st_mtime, reverse=True)]
