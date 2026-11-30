#!/bin/bash
# Idempotent: safe to run again. Never deletes data/.
set -euo pipefail
cd "$(dirname "$0")"; source scripts/lib.sh
say "ZainSim installer"
BREW="$(command -v brew || true)"
P="$(find_python || true)"
if [ -z "$P" ]; then
  [ -n "$BREW" ] || { bad "Python 3.11+ was not found and Homebrew is not installed. Install Python from https://www.python.org/downloads/ and run this again."; exit 1; }
  say "Installing Python 3.13 with Homebrew"; brew install python@3.13; P="$(find_python)"
fi
ok "Python: $($P --version)"
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 20 ]; then
  [ -n "$BREW" ] || { bad "Node.js 20+ is required. Install it from https://nodejs.org and run this again."; exit 1; }
  say "Installing Node.js with Homebrew"; brew install node
fi
ok "Node.js: $(node --version)"
if [ -x .venv/bin/python ] && ! .venv/bin/python -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then say "Replacing an unusable virtual environment"; rm -rf .venv; fi
[ -x .venv/bin/python ] || "$P" -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt; ok "Python packages"
(cd frontend && npm ci --silent --no-audit --no-fund); ok "Frontend packages"
(cd frontend && npm run -s build >/dev/null); ok "Frontend built"
if [ -f data/zainsim.db ]; then
  mkdir -p data/backups; B="data/backups/pre-install-$(date +%Y%m%d-%H%M%S).db"
  .venv/bin/python - "$B" <<'PYEOF'
import sqlite3, sys
s = sqlite3.connect("data/zainsim.db"); d = sqlite3.connect(sys.argv[1]); s.backup(d); d.close(); s.close()
PYEOF
  ok "Existing database backed up to $B"
fi
(cd backend && PYTHONPATH=. ../.venv/bin/python -m zainsim.manage init) | sed 's/^/  /'; ok "Database migrated and question bank loaded"
chmod +x ./*.command
say "Done. Open Start-ZainSim.command to launch."
