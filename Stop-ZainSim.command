#!/bin/bash
# Stops only the server that this project started.
cd "$(dirname "$0")"; source scripts/lib.sh
if p="$(owned_pid)"; then
  kill "$p"; for _ in $(seq 1 40); do kill -0 "$p" 2>/dev/null || break; sleep 0.1; done
  kill -0 "$p" 2>/dev/null && kill -9 "$p"
  rm -f "$PIDFILE"; ok "ZainSim stopped"
else rm -f "$PIDFILE"; say "ZainSim is not running (nothing was stopped)."; fi
