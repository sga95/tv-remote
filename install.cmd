@echo off
rem SGA SecRemote: install on this Windows computer. Double-click this file in the unzipped folder.
rem What it does, in this order, and nothing else:
rem   1. Installs what is missing with winget, the installer that comes with Windows: Python (python.org),
rem      Android platform-tools (adb, by Google) and Git for Windows (it brings openssl). Then it asks you
rem      to run it again, so that Windows finds the new programs.
rem   2. Runs the guided setup: python setup.py --install (it finds the TV and makes the certificate).
rem   3. Registers the task "TV Remote", which starts the remote at every sign-in to Windows, without
rem      administrator rights, and starts it now.
rem   4. Shows the QR code for the phone: python setup.py --pair
rem It can be run again at any time: it keeps the secrets, the pairing and the TV, and shows a new QR code.
rem Remove the start at sign-in: Unregister-ScheduledTask -TaskName 'TV Remote' -Confirm:$false (PowerShell).
setlocal
cd /d "%~dp0"
title SGA SecRemote: install
echo SGA SecRemote: install on this computer
echo.

echo 1. Programs it needs
set "MISSING="
call :findpy
if not defined PY set "MISSING=%MISSING% Python.Python.3.13"
set "ADB="
where adb >nul 2>nul && set "ADB=1"
if exist "%USERPROFILE%\platform-tools\adb.exe" set "ADB=1"
if not defined ADB set "MISSING=%MISSING% Google.PlatformTools"
set "SSL="
where openssl >nul 2>nul && set "SSL=1"
if exist "%ProgramFiles%\Git\usr\bin\openssl.exe" set "SSL=1"
if not defined SSL set "MISSING=%MISSING% Git.Git"
if defined MISSING goto install
echo    Python, adb and openssl are here.
echo.

echo 2. Guided setup
schtasks /End /TN "TV Remote" >nul 2>nul
"%PY%" setup.py --install
if errorlevel 1 goto failed
echo.

echo 3. Start by itself at every sign-in: the task "TV Remote", no administrator rights
set "PYW=%PY:python.exe=pythonw.exe%"
if not exist "%PYW%" set "PYW=%PY%"
set "TVR_PYW=%PYW%"
set "TVR_DIR=%CD%"
powershell -NoProfile -Command "$a = New-ScheduledTaskAction -Execute $env:TVR_PYW -Argument 'remote_fast.py' -WorkingDirectory $env:TVR_DIR; $t = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $s = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable; Register-ScheduledTask -TaskName 'TV Remote' -Action $a -Trigger $t -Settings $s -Force | Out-Null; Start-ScheduledTask -TaskName 'TV Remote'"
if errorlevel 1 goto failed
echo    Registered and started. If Windows asks whether Python may use the network,
echo    tick Private networks and choose Allow: without it the phone cannot reach the remote.
timeout /t 3 /nobreak >nul
echo.

echo 4. Your phone
"%PY%" setup.py --pair
echo.
echo Done. The remote starts by itself when you sign in to Windows: keep this computer on while you use it.
echo Another phone, or the code was too late: double-click install.cmd again.
echo Something does not work: open docs\troubleshooting.md, "When something does not work".
goto end

:install
echo    Missing:%MISSING%
where winget >nul 2>nul || goto nowinget
echo    They are installed now with winget. Windows may ask for permission: answer Yes.
for %%p in (%MISSING%) do (
  echo    installing %%p
  winget install --exact --id %%p --silent --accept-package-agreements --accept-source-agreements
)
echo.
echo    Close this window and double-click install.cmd again, so that Windows finds the new programs.
goto end

:nowinget
echo    winget is not on this computer. Install "App Installer" from the Microsoft Store,
echo    or install the programs by hand as in docs\install.md, Step 2. Then run install.cmd again.
goto end

:failed
echo.
echo The install stopped: read the lines above, fix the first problem and double-click install.cmd again.
echo To see everything that is wrong: open a PowerShell window in this folder and run: python setup.py --check
goto end

rem Python, but never the Microsoft Store shortcut that only opens the Store: the path must be a real file.
:findpy
set "PY="
for /f "delims=" %%i in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if exist "%PY%" exit /b 0
set "PY="
for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%i"
if defined PY if not exist "%PY%" set "PY="
exit /b 0

:end
echo.
pause
