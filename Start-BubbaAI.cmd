@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  echo See START.md for the plain steps.
  pause
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer is needed. Your Python is older. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  echo See START.md for the plain steps.
  pause
  exit /b 1
)
python -B scripts\start_bubba.py %*
if errorlevel 1 (
  echo One or more services did not start. Read the messages above and the logs folder.
  pause
  exit /b 1
)
exit /b 0
