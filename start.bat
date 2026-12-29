@echo off
setlocal
cd /d "%~dp0"
title ConnectFlow
if exist ".venv\Scripts\python.exe" goto ready
echo Setting up a private Python environment for ConnectFlow...
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3 -m venv .venv
if errorlevel 1 goto usepython
goto ready
:usepython
python -m venv .venv
if errorlevel 1 goto missing
:ready
".venv\Scripts\python.exe" -c "import app" >nul 2>nul
if not errorlevel 1 goto start
echo Installing packages. Internet is needed for this first run.
".venv\Scripts\python.exe" -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
:start
echo Keep this window open. Visit http://127.0.0.1:8765 after startup.
".venv\Scripts\python.exe" run.py %1
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install Python 3.12 from python.org, then reopen start.bat.
:failed
echo Setup or startup failed. See README.md for troubleshooting.
pause
exit /b 1
