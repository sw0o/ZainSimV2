# PyInstaller recipe for the ZainSim desktop app. Run from the repository root:
#   pyinstaller --noconfirm desktop/zainsim.spec
# Needs frontend/dist (npm run build) first. Output: dist/ZainSim (folder) and,
# on macOS, dist/ZainSim.app. desktop/build-mac.sh and build-windows.ps1 wrap this.
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
if not (ROOT / "frontend" / "dist" / "index.html").exists():
    raise SystemExit("frontend/dist is missing: run 'npm ci && npm run build' in frontend/ first")
VERSION = (ROOT / "backend" / "zainsim" / "config.py").read_text().split('VERSION = "')[1].split('"')[0]
ASSETS = ROOT / "desktop" / "assets"
ICON = ASSETS / ("icon.icns" if sys.platform == "darwin" else "icon.ico")

datas = [
    (str(ROOT / "frontend" / "dist"), "frontend/dist"),
    (str(ROOT / "content" / "bank"), "content/bank"),
    (str(ROOT / "backend" / "migrations"), "backend/migrations"),
]
hidden = (collect_submodules("zainsim") + collect_submodules("uvicorn") + collect_submodules("alembic")
          + ["argon2", "_cffi_backend", "sqlalchemy.dialects.sqlite"])

a = Analysis([str(ROOT / "desktop" / "launcher.py")], pathex=[str(ROOT / "backend")], datas=datas,
             hiddenimports=hidden, excludes=["tkinter", "pytest"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ZainSim", console=False, icon=str(ICON),
          argv_emulation=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ZainSim", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(coll, name="ZainSim.app", icon=str(ICON), bundle_identifier="com.zainsim.app",
                 info_plist={"CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION,
                             "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "11.0",
                             "NSHumanReadableCopyright": "ZainSim, local CCNA assessment simulator"})
