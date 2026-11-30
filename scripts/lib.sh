# Shared helpers. Sourced by the .command files; every path is relative to the project.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN="$ROOT/.run"; PIDFILE="$RUN/zainsim.pid"; LOG="$RUN/zainsim.log"; PORT="${ZAINSIM_PORT:-3000}"; URL="http://localhost:$PORT"
PY="$ROOT/.venv/bin/python"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
say() { printf '\033[1m%s\033[0m\n' "$*"; }
ok() { printf '  \033[32mOK\033[0m    %s\n' "$*"; }
bad() { printf '  \033[31mFAIL\033[0m  %s\n' "$*"; }
healthy() { curl -fsS --max-time 2 "http://127.0.0.1:$PORT/api/health" 2>/dev/null | grep -q '"app":"ZainSim"'; }
# A PID is ours only if it is alive and its command line is this project's server.
owned_pid() { [ -f "$PIDFILE" ] || return 1; local p; p="$(cat "$PIDFILE")"; [ -n "$p" ] && ps -p "$p" -o command= 2>/dev/null | grep -q "zainsim.main:app" && ps -p "$p" -o command= | grep -Fq "$ROOT" && echo "$p"; }
find_python() { for v in 3.13 3.12 3.11; do for d in /opt/homebrew/bin /usr/local/bin; do [ -x "$d/python$v" ] && { echo "$d/python$v"; return 0; }; done; done; return 1; }
