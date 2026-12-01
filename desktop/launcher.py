"""ZainSim desktop launcher.

Starts the ZainSim server on a free local port and shows the interface in a native
window (WebKit on macOS, Edge WebView2 on Windows). Closing the window stops the
server. No Terminal and no .command files are needed.

Data lives in the user's application folder, not inside the app, so updating or
reinstalling the app never touches it:
  macOS    ~/Library/Application Support/ZainSim
  Windows  %APPDATA%\\ZainSim
  Linux    ~/.local/share/ZainSim
On the first start, an existing database from ~/Desktop/ZainSim/data is copied
(never moved) so accounts and history carry over from the script version.

Run from a source checkout:  python desktop/launcher.py   (needs the frontend built)
Flags: --browser opens the default browser instead of a window; --port N fixes the port.
"""
from __future__ import annotations

import argparse
import logging
import os
import shutil
import socket
import sqlite3
import sys
import threading
import time
import urllib.request
from pathlib import Path

APP = "ZainSim"
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


def data_dir() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP


def carry_over_old_data(target: Path) -> None:
    """Copy the database of the .command-script version on first start, if there is one."""
    if (target / "zainsim.db").exists():
        return
    old = Path.home() / "Desktop" / "ZainSim" / "data" / "zainsim.db"
    if not old.is_file():
        return
    # sqlite backup gives a consistent copy even if the old server is still running.
    src = sqlite3.connect(f"file:{old}?mode=ro", uri=True)
    dst = sqlite3.connect(target / "zainsim.db")
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    logging.info("copied existing data from %s", old)


def free_port(preferred: int | None) -> int:
    for p in ([preferred] if preferred else []) + [3000, 0]:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("no free port")


def wait_healthy(url: str, timeout: float = 30) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=2) as r:
                if b'"app":"ZainSim"' in r.read():
                    return True
        except OSError:
            pass
        time.sleep(0.2)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(prog=APP)
    ap.add_argument("--browser", action="store_true", help="open the default browser instead of a window")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--smoke", action="store_true", help="start, check that the interface is served, then exit (used by the build)")
    args, _ = ap.parse_known_args()

    data = Path(os.environ.get("ZAINSIM_DATA") or data_dir())
    data.mkdir(parents=True, exist_ok=True)
    os.environ["ZAINSIM_DATA"] = str(data)
    logging.basicConfig(filename=data / "zainsim.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.info("starting %s, data in %s", APP, data)
    carry_over_old_data(data)

    # Imported only after ZAINSIM_DATA is set: config reads it at import time.
    import uvicorn
    from zainsim import manage

    if (data / "zainsim.db").exists():
        backups = data / "backups"
        backups.mkdir(exist_ok=True)
        shutil.copy2(data / "zainsim.db", backups / "last-start.db")
    manage.migrate()
    manage.seed_bank()

    port = free_port(args.port)
    url = f"http://localhost:{port}"
    from zainsim.main import app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, log_config=None))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    if not wait_healthy(f"http://127.0.0.1:{port}"):
        logging.error("server did not become healthy")
        return 1
    logging.info("serving at %s", url)
    if args.smoke:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            ok = b'<div id="root">' in r.read()
        logging.info("smoke test %s", "passed" if ok else "FAILED: interface not served")
        server.should_exit = True
        t.join(5)
        return 0 if ok else 1

    window = not args.browser
    if window:
        try:
            import webview
        except Exception:
            logging.exception("native window unavailable, falling back to the browser")
            window = False
    if window:
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window(APP, url, width=1440, height=900, min_size=(1024, 680))
        webview.start(private_mode=False, storage_path=str(data / "webview"))  # keeps the sign-in cookie between starts
    else:
        import webbrowser
        webbrowser.open(url)
        print(f"{APP} is running at {url}. Press Ctrl+C to stop.")
        try:
            while t.is_alive():
                t.join(1)
        except KeyboardInterrupt:
            pass
    server.should_exit = True
    t.join(5)
    logging.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
