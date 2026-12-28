@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer is needed. Your Python is older. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -B scripts\stop_bubba.py
if errorlevel 1 (
  echo Stop FAILED: one or more stack ports are still open. See the FAIL lines above.
  pause
  exit /b 1
)
pause
exit /b 0
