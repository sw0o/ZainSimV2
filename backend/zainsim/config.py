from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("ZAINSIM_DATA", ROOT / "data"))
DB_URL = os.environ.get("ZAINSIM_DB", f"sqlite:///{DATA / 'zainsim.db'}")
BANK = Path(os.environ.get("ZAINSIM_BANK", ROOT / "content" / "bank"))
DIST = ROOT / "frontend" / "dist"
VERSION = "1.0.0"
SCORING_VERSION = "1.0.0"
TRIAL_SECONDS = 240 * 60
SESSION_DAYS = 30
COOKIE = "zainsim_session"
# Test-only hook: lets the automated suite shorten exam duration. Never set by the launch scripts.
TEST_MODE = os.environ.get("ZAINSIM_TEST") == "1"
