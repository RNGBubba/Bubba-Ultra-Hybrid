#!/usr/bin/env bash
# Phase 1 engine check: start llama-server directly (Bubba 4B Q4_K_M, 127.0.0.1:8081, CUDA),
# check health / netstat / VRAM / model list, then stop it and check VRAM and port are released.
# One model load. Writes logs/phase1-engine-check.txt and logs/phase1-engine-check-server.log.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODELS_DIR="$(python -B "$ROOT/scripts/bubba_paths.py" models)"
BIN="$(python -B "$ROOT/scripts/bubba_paths.py" tools)/llama.cpp/b13435/llama-server.exe"
SRVLOG=logs/phase1-engine-check-server.log
OUT=logs/phase1-engine-check.txt
PORT=8081
{
  echo "=== $(date '+%F %T') direct engine check: llama-server 4B, 127.0.0.1:$PORT, -lv 4 ==="
  "$BIN" --host 127.0.0.1 --port $PORT --model "$MODELS_DIR/Qwen3.5-4B-Q4_K_M.gguf" --alias bubba-4b --ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja > "$SRVLOG" 2>&1 &
  pid=$!
  code=000
  for i in $(seq 1 60); do
    code=$(curl -s -m 2 -o "tmp/health-8081.txt" -w "%{http_code}" "http://127.0.0.1:$PORT/health" 2>/dev/null)
    [ "$code" = "200" ] && break
    sleep 1
  done
  echo "health HTTP $code body=$(cat tmp/health-8081.txt 2>/dev/null)"
  echo "-- netstat 8081 LISTENING --"
  netstat -ano 2>/dev/null | grep -E ":${PORT}\b.*LISTENING" | head -2
  echo "-- VRAM while loaded --"
  nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv
  echo "-- /v1/models (first 700 chars) --"
  curl -s -m 10 "http://127.0.0.1:$PORT/v1/models" | head -c 700; echo
  echo "-- server log key lines ($SRVLOG) --"
  grep -m1 -E "build 13435" "$SRVLOG" | cut -c1-170
  grep -m1 -E "CUDA0.*RTX 3060" "$SRVLOG" | cut -c1-170
  grep -m1 -E "loading model" "$SRVLOG" | cut -c1-170
  grep -m1 -E "model loaded" "$SRVLOG" | cut -c1-170
  grep -m1 -E "listening on" "$SRVLOG" | cut -c1-170
  echo "-- stop: kill the server process (a server does not exit by itself, so it has no natural exit code) --"
  kill "$pid" 2>/dev/null
  sleep 3
  if MSYS2_ARG_CONV_EXCL='*' tasklist /FI "IMAGENAME eq llama-server.exe" 2>/dev/null | grep -qi "llama-server.exe"; then
    echo "still running -> taskkill /F"
    MSYS2_ARG_CONV_EXCL='*' taskkill /IM llama-server.exe /F >/dev/null 2>&1
    sleep 2
  fi
  echo "llama-server running after stop: $(MSYS2_ARG_CONV_EXCL='*' tasklist /FI "IMAGENAME eq llama-server.exe" 2>/dev/null | grep -ci 'llama-server.exe')"
  echo "-- netstat 8081 after stop --"
  netstat -ano 2>/dev/null | grep -E ":${PORT}\b.*LISTENING" | head -2
  echo "(no LISTENING line above = port closed)"
  echo "-- VRAM after stop --"
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv
  echo "=== done ==="
} 2>&1 | tee "$OUT"
