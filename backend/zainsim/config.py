from __future__ import annotations

import os
import sys
from pathlib import Path

# In the packaged desktop app (PyInstaller), bundled files live under sys._MEIPASS
# with the same layout as the repository: backend/migrations, content/bank, frontend/dist.
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
DATA = Path(os.environ.get("ZAINSIM_DATA", ROOT / "data"))
DB_URL = os.environ.get("ZAINSIM_DB", f"sqlite:///{DATA / 'zainsim.db'}")
BANK = Path(os.environ.get("ZAINSIM_BANK", ROOT / "content" / "bank"))
DIST = ROOT / "frontend" / "dist"
VERSION = "1.0.1"
SCORING_VERSION = "1.0.0"
TRIAL_SECONDS = 240 * 60
# Simulated lab seconds per real second. 1 in the app; browser tests raise it so a
# fast scripted candidate sees STP/OSPF converge without waiting in real time.
SIM_SPEED = float(os.environ.get("ZAINSIM_SIM_SPEED", "1"))
SESSION_DAYS = 30
COOKIE = "zainsim_session"
