#!/bin/bash
# Builds dist/ZainSim.app and dist/ZainSim-<version>.dmg on a Mac.
# Usage (from anywhere):  bash desktop/build-mac.sh
# Needs Python 3.11+ and Node.js 20+ (Install-ZainSim.command already installs both).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PY=""; for c in python3.13 python3.12 python3.11 python3; do command -v "$c" >/dev/null && "$c" -c "import sys; sys.exit(sys.version_info < (3, 11))" && { PY="$(command -v "$c")"; break; }; done
[ -n "$PY" ] || { echo "Python 3.11+ not found. Run Install-ZainSim.command first."; exit 1; }
command -v npm >/dev/null || { echo "Node.js not found. Run Install-ZainSim.command first."; exit 1; }

echo "== Building the interface"
(cd frontend && npm ci --silent --no-audit --no-fund && npm run -s build >/dev/null)

echo "== Preparing the build environment (.venv-desktop)"
[ -x .venv-desktop/bin/python ] || "$PY" -m venv .venv-desktop
.venv-desktop/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt -r desktop/requirements-desktop.txt

echo "== Packaging ZainSim.app"
rm -rf build/ZainSim dist/ZainSim dist/ZainSim.app
.venv-desktop/bin/pyinstaller --noconfirm --log-level WARN desktop/zainsim.spec
# Ad-hoc signature so Apple Silicon runs it; not an Apple Developer ID signature.
codesign --force --deep --sign - dist/ZainSim.app

VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' backend/zainsim/config.py)"
DMG="dist/ZainSim-$VERSION-$(uname -m).dmg"
echo "== Creating $DMG"
STAGE="$(mktemp -d)"; cp -R dist/ZainSim.app "$STAGE/"; ln -s /Applications "$STAGE/Applications"
rm -f "$DMG"; hdiutil create -quiet -volname "ZainSim" -srcfolder "$STAGE" -ov -format UDZO "$DMG"; rm -rf "$STAGE"
echo "Done: $DMG"
echo "Open it and drag ZainSim into Applications."
