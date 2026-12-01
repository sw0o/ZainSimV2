# Builds dist\ZainSim\ZainSim.exe and, if Inno Setup 6 is installed, the installer
# dist\ZainSim-Setup-<version>.exe.  Usage in PowerShell from the repository:
#   powershell -ExecutionPolicy Bypass -File desktop\build-windows.ps1
# Needs Python 3.11+ (python.org, "Add to PATH") and Node.js 20+.
# Inno Setup: https://jrsoftware.org/isinfo.php  (or: winget install JRSoftware.InnoSetup)
$ErrorActionPreference = "Stop"
function Check { if ($LASTEXITCODE -ne 0) { throw "Step failed (exit $LASTEXITCODE)" } }
Set-Location (Join-Path $PSScriptRoot "..")

Write-Host "== Building the interface"
Push-Location frontend; npm ci --silent --no-audit --no-fund; Check; npm run -s build; Check; Pop-Location

Write-Host "== Preparing the build environment (.venv-desktop)"
if (-not (Test-Path .venv-desktop\Scripts\python.exe)) { python -m venv .venv-desktop; Check }
.venv-desktop\Scripts\python -m pip install -q --disable-pip-version-check -r backend\requirements.txt -r desktop\requirements-desktop.txt; Check

Write-Host "== Packaging ZainSim"
if (Test-Path dist\ZainSim) { Remove-Item -Recurse -Force dist\ZainSim }
.venv-desktop\Scripts\pyinstaller --noconfirm --log-level WARN desktop\zainsim.spec; Check

$version = (Select-String -Path backend\zainsim\config.py -Pattern '^VERSION = "(.*)"').Matches[0].Groups[1].Value
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
  Write-Host "== Creating the installer"
  & $iscc /Q "/DAppVersion=$version" desktop\zainsim.iss; Check
  Write-Host "Done: dist\ZainSim-Setup-$version.exe"
} else {
  Write-Host "Inno Setup not found, so no installer was made. The app itself is in dist\ZainSim\ZainSim.exe"
}
