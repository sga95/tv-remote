@echo off
rem SGA SecRemote for an LG TV. Double-click to start it; close this window to stop it.
rem It runs  setup.py --lg  (docs/lg-webos.md, section 4.5) with the Python of the .venv folder, made here the first time.
rem It installs nothing, starts nothing at logon, and needs no administrator rights.
cd /d "%~dp0"
title SGA SecRemote (LG) - close this window to stop the remote
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" (
  echo Python 3 was not found. Install it from python.org, then double-click this file again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -u setup.py --lg
echo.
".venv\Scripts\python.exe" -u setup.py --lg-stop
pause
