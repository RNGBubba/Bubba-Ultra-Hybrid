#!/usr/bin/env bash
# Offline FreeDive runtime install (Git Bash / POSIX). No internet, no profile writes.
# Usage: bash install-offline.sh [target folder]   (default: this folder/venv)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$HERE/venv}"
TARGET="${TARGET%/}"
export TMP="$HERE/tmp"
export TEMP="$HERE/tmp"
export PIP_CACHE_DIR="$HERE/pip-cache"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_NO_INDEX=1
mkdir -p "$TMP" "$PIP_CACHE_DIR"

PY="${FREEDIVE_INSTALL_PYTHON:-python}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "[FAIL] Python 3.11+ with pip is needed on PATH to unpack the vendored wheels."
  exit 1
fi

rm -rf "$TARGET"
mkdir -p "$TARGET"
cp -r "$HERE/python/." "$TARGET/"
mkdir -p "$TARGET/Lib/site-packages"
printf 'python312.zip\r\n.\r\nLib\\site-packages\r\n..\\..\\src\r\n#import site\r\n' > "$TARGET/python312._pth"

"$PY" -m pip install --no-index --find-links "$HERE/wheels" --only-binary=:all: \
  --python-version 3.12 --platform win_amd64 --implementation cp \
  --target "$TARGET/Lib/site-packages" --upgrade -r "$HERE/requirements-freedive.txt"

"$TARGET/python.exe" -B -c "import sys; print(sys.version); import PIL, mss, pydantic, httpx, websockets, msgpack, anyio, uvicorn; print('FREEDIVE_RUNTIME_OK')"
target_json="${TARGET//\\//}"
printf '{"status":"ready","python":"3.12.10","target":"%s"}\n' "$target_json" > "$TARGET/runtime-ready.json"
echo "[OK] FreeDive offline runtime installed at $TARGET"
