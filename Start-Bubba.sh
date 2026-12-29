#!/usr/bin/env bash
# Same start script as Start-BubbaAI.sh (kept for the older name in START.md).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$SCRIPT_DIR/Start-BubbaAI.sh" "$@"
