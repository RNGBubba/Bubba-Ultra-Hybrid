@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  echo See START.md for the plain steps.
  call :maybe_pause
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer was not found or does not run. Install Python 3.12 or newer and tick "Add python.exe to PATH".
  echo See START.md for the plain steps.
  call :maybe_pause
  exit /b 1
)
python -B scripts\start_bubba.py %*
if errorlevel 1 (
  echo One or more services did not start. Read the messages above and the logs folder.
  call :maybe_pause
  exit /b 1
)
call :maybe_pause
exit /b 0

:maybe_pause
rem Pause only when double-clicked from Explorer so the result stays readable.
rem Explorer starts scripts as: cmd.exe /c ""path\script.cmd" ". A terminal run has no /c ".
set "CL=!cmdcmdline!"
if not "!CL:/c ""=!"=="!CL!" pause
exit /b 0
