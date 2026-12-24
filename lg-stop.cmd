@echo off
rem SGA SecRemote for an LG TV. Double-click to stop it and to check that nothing of it still runs on this computer.
rem It runs  setup.py --lg-stop : keys and secrets are kept. To delete those too:  setup.py --lg-off
cd /d "%~dp0"
title SGA SecRemote (LG) - stop and check
if not exist ".venv\Scripts\python.exe" (
  echo The remote was never set up in this folder: nothing to stop.
  pause
  exit /b 0
)
".venv\Scripts\python.exe" -u setup.py --lg-stop
pause
