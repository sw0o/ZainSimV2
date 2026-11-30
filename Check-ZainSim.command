#!/bin/bash
cd "$(dirname "$0")"; source scripts/lib.sh
F=0; t() { if eval "$2" >/dev/null 2>&1; then ok "$1"; else bad "$1"; [ -n "${3:-}" ] && echo "        $3"; F=1; fi; }
say "ZainSim check"
echo "  macOS $(sw_vers -productVersion), $(uname -m), $(( $(sysctl -n hw.memsize) / 1073741824 )) GB memory, $(df -h "$ROOT" | awk 'NR==2{print $4}') free"
t "Python 3.11 or newer in the project environment" '"$PY" -c "import sys; assert sys.version_info >= (3,11)"' "Run Install-ZainSim.command"
t "Python packages" '"$PY" -c "import fastapi, sqlalchemy, alembic, argon2, uvicorn"' "Run Install-ZainSim.command"
t "Node.js 20 or newer" '[ "$(node -p "process.versions.node.split(\".\")[0]")" -ge 20 ]' "Needed only to rebuild the interface"
t "Interface is built" '[ -f frontend/dist/index.html ]' "Run Install-ZainSim.command"
t "Database exists and is intact" '"$PY" -c "import sqlite3; assert sqlite3.connect(\"data/zainsim.db\").execute(\"pragma integrity_check\").fetchone()[0]==\"ok\""' "Run Install-ZainSim.command"
t "Question bank has 360 trial tasks and no validation errors" '"$PY" -c "import json; v=json.load(open(\"content/bank/validation.json\")); assert v[\"trial_tasks\"]==360 and not v[\"errors\"]"' "Run: .venv/bin/python content/authoring/build.py"
if healthy; then ok "Server is healthy at $URL"; else echo "  --    Server is not running (start it with Start-ZainSim.command)"; lsof -nP -iTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | sed 's/^/        /'; fi
[ $F = 0 ] && say "All checks passed." || say "Some checks failed."
exit $F
