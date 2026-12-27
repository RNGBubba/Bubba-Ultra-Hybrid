@echo off
rem Offline FreeDive runtime install for Windows. No internet. No writes to the user profile.
rem Usage: install-offline.cmd [target folder]   (default: this folder\venv)
setlocal
set "HERE=%~dp0"
if "%HERE:~-1%"=="\" set "HERE=%HERE:~0,-1%"
set "TARGET=%~1"
if "%TARGET%"=="" set "TARGET=%HERE%\venv"
set "TMP=%HERE%\tmp"
set "TEMP=%HERE%\tmp"
set "PIP_CACHE_DIR=%HERE%\pip-cache"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
if not exist "%HERE%\tmp" mkdir "%HERE%\tmp"
if not exist "%HERE%\pip-cache" mkdir "%HERE%\pip-cache"

set "PY=python"
where python >nul 2>nul
if errorlevel 1 (
  echo [FAIL] Python 3.11+ with pip is needed on PATH to unpack the vendored wheels.
  exit /b 1
)

if exist "%TARGET%" rmdir /s /q "%TARGET%"
mkdir "%TARGET%"
xcopy /e /i /q /y "%HERE%\python" "%TARGET%" >nul
if errorlevel 1 (
  echo [FAIL] could not copy the vendored embeddable Python.
  exit /b 1
)
mkdir "%TARGET%\Lib\site-packages" >nul 2>nul
(
  echo python312.zip
  echo .
  echo Lib\site-packages
  echo ..\..\src
  echo #import site
) > "%TARGET%\python312._pth"

%PY% -m pip install --no-index --find-links "%HERE%\wheels" --only-binary=:all: --python-version 3.12 --platform win_amd64 --implementation cp --target "%TARGET%\Lib\site-packages" --upgrade -r "%HERE%\requirements-freedive.txt"
if errorlevel 1 (
  echo [FAIL] offline wheel install failed.
  exit /b 1
)

"%TARGET%\python.exe" -B -c "import sys; print(sys.version); import PIL, mss, pydantic, httpx, websockets, msgpack, anyio, uvicorn; print('FREEDIVE_RUNTIME_OK')"
if errorlevel 1 (
  echo [FAIL] the installed runtime did not import its pinned libraries.
  exit /b 1
)
echo {"status":"ready","python":"3.12.10","target":"%TARGET:\=\/%"} > "%TARGET%\runtime-ready.json"
echo [OK] FreeDive offline runtime installed at %TARGET%
endlocal
