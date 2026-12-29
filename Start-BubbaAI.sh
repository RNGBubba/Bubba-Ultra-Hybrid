#!/usr/bin/env bash
# Start BubbaAI from Git Bash on Windows. BubbaAI start needs Windows 10 or 11;
# other systems stop with a plain message. The first run asks a few plain setup
# questions, then starts the stack. Later runs go straight to the start.
set -u
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*) ;;
  *)
    echo "BubbaAI start needs Windows 10 or 11. On Windows use Start-BubbaAI.cmd (or Git Bash)."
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
  echo "Python 3.12 or newer was not found. Install Python 3.12 or newer, then run Start-BubbaAI.sh again."
  echo "See START.md for the plain steps."
  exit 1
fi
export BUBBA_LAUNCHER=sh
"$PY" -B scripts/start_bubba.py "$@"
rc=$?
if [ $rc -ne 0 ]; then
  echo "One or more services did not start. Read the messages above and the logs folder."
  exit $rc
fi
exit 0
