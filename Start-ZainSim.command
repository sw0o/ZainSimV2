#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"; source scripts/lib.sh
mkdir -p "$RUN"
[ -x "$PY" ] && [ -f frontend/dist/index.html ] || { say "First run: installing"; ./Install-ZainSim.command; }
if healthy; then ok "ZainSim is already running at $URL"; [ "${ZAINSIM_NO_OPEN:-}" = 1 ] || open "$URL"; exit 0; fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then bad "Port $PORT is used by another program:"; lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | sed 's/^/    /'; exit 1; fi
(cd backend && PYTHONPATH=. "$PY" -m zainsim.manage init >/dev/null)
say "Starting ZainSim"
cd backend
PYTHONPATH="$ROOT/backend" nohup "$PY" -m uvicorn zainsim.main:app --host 127.0.0.1 --port "$PORT" --no-access-log --app-dir "$ROOT/backend" >>"$LOG" 2>&1 &
echo $! > "$PIDFILE"; disown
for _ in $(seq 1 60); do healthy && break; sleep 0.25; done
healthy || { bad "The server did not become healthy. Last log lines:"; tail -20 "$LOG"; exit 1; }
curl -fsS --max-time 3 "http://127.0.0.1:$PORT/" | grep -q '<div id="root">' && ok "Interface is being served" || { bad "The interface is not being served. Run Install-ZainSim.command."; exit 1; }
ok "ZainSim is running at $URL"
[ "${ZAINSIM_NO_OPEN:-}" = 1 ] || open "$URL"
echo "  You can close this window. Use Stop-ZainSim.command to stop."
