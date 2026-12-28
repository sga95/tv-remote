@echo off
rem SGA SecRemote for an LG TV. Double-click to start it; close this window to stop it.
rem It runs  setup.py --lg  (docs/lg-webos.md, section 4.5) with the Python of the .venv folder, made here the first time.
rem Python is the only program it needs. If it is missing, it asks before installing it with winget, the installer of Windows.
rem It starts nothing at logon and needs no administrator rights.
cd /d "%~dp0"
title SGA SecRemote (LG) - close this window to stop the remote
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" goto nopython
".venv\Scripts\python.exe" -u setup.py --lg
echo.
".venv\Scripts\python.exe" -u setup.py --lg-stop
pause
exit /b 0

:nopython
echo Python 3 was not found. It is the only program this remote needs on your computer.
where winget >nul 2>nul || goto byhand
echo Press a key to install it now with winget, the installer that comes with Windows. Or close this window.
pause >nul
winget install --exact --id Python.Python.3.13 --silent --accept-package-agreements --accept-source-agreements
echo.
echo Now close this window and double-click lg-start.cmd again, so that Windows finds Python.
pause
exit /b 1

:byhand
echo Install it from python.org (tick "Add python.exe to PATH"), then double-click this file again.
pause
exit /b 1
