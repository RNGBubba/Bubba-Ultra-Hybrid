#!/usr/bin/env bash
# Stop BubbaAI from Git Bash on Windows. Stop needs Windows process tools
# (taskkill, tasklist, PowerShell), so other systems stop with a plain message.
set -u
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*) ;;
  *)
    echo "Stop needs Windows 10 or 11. On Windows use Stop-Bubba.cmd (or Git Bash)."
    echo "See START.md for the plain steps."
    exit 1
    ;;
esac
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1
PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >/dev/null 2>&1; then
      PY="$cand"
      break
    fi
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.12 or newer was not found. Install Python 3.12 or newer, then run Stop-Bubba.sh again."
  echo "See START.md for the plain steps."
  exit 1
fi
"$PY" -B scripts/stop_bubba.py "$@"
rc=$?
if [ $rc -ne 0 ]; then
  echo "Stop FAILED: one or more stack ports are still open. See the FAIL lines above."
  exit $rc
fi
exit 0
