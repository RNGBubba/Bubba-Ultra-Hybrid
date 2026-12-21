#!/usr/bin/env bash
# Phase 1 GGUF load smoke checks: one model at a time, on CUDA, port 8085 (temporary check port).
# Proves each downloaded GGUF loads with build b13435 (pre-flight #24737 load check). Not a speed test.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODELS_DIR="$(python -B "$ROOT/scripts/bubba_paths.py" models)"
BIN="$(python -B "$ROOT/scripts/bubba_paths.py" tools)/llama.cpp/b13435/llama-server.exe"
PORT=8085
OUT=logs/phase1-load-checks.txt
: > "$OUT"

check_one() {
  name="$1"; model="$2"; shift 2
  log="logs/phase1-load-$name.log"
  echo "=== $(date '+%F %T') $name : $model | extra: $*" | tee -a "$OUT"
  "$BIN" --host 127.0.0.1 --port $PORT --model "$MODELS_DIR/$model" --ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja "$@" > "$log" 2>&1 &
  pid=$!
  code=000
  for i in $(seq 1 90); do
    code=$(curl -s -m 2 -o "tmp/health-$name.txt" -w "%{http_code}" "http://127.0.0.1:$PORT/health" 2>/dev/null)
    [ "$code" = "200" ] && break
    sleep 1
  done
  echo "health HTTP $code body=$(cat "tmp/health-$name.txt" 2>/dev/null)" | tee -a "$OUT"
  echo "vram_used_MiB=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader)" | tee -a "$OUT"
  echo "log_counts: build13435=$(grep -c 'build 13435' "$log") cuda0=$(grep -c 'CUDA0' "$log") loaded=$(grep -c 'model loaded' "$log") listening=$(grep -c 'listening on' "$log") error=$(grep -c -i -E 'error|failed' "$log")" | tee -a "$OUT"
  grep -m1 -E "build 13435" "$log" | cut -c1-160 | tee -a "$OUT"
  grep -m1 -E "CUDA0.*RTX 3060" "$log" | cut -c1-160 | tee -a "$OUT"
  grep -m1 -E "loading model '" "$log" | cut -c1-160 | tee -a "$OUT"
  grep -m1 -E "model loaded|listening on" "$log" | cut -c1-160 | tee -a "$OUT"
  grep -m1 -E "listening on" "$log" | cut -c1-160 | tee -a "$OUT"
  kill "$pid" 2>/dev/null
  sleep 2
  if MSYS2_ARG_CONV_EXCL='*' tasklist /FI "IMAGENAME eq llama-server.exe" 2>/dev/null | grep -qi "llama-server.exe"; then
    echo "process still listed; taskkill /F" | tee -a "$OUT"
    MSYS2_ARG_CONV_EXCL='*' taskkill /IM llama-server.exe /F >/dev/null 2>&1
    sleep 2
  fi
  echo "vram_after_MiB=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader) llama_server_running=$(MSYS2_ARG_CONV_EXCL='*' tasklist /FI "IMAGENAME eq llama-server.exe" 2>/dev/null | grep -ci 'llama-server.exe')" | tee -a "$OUT"
}

check_one 0.8b Qwen3.5-0.8B-Q4_K_M.gguf --alias smoke-0.8b
check_one 2b Qwen3.5-2B-Q4_K_M.gguf --alias smoke-2b
check_one ornith Ornith-1.5-9B-Q4_K_M.gguf --alias smoke-ornith
check_one embed Qwen3-Embedding-0.6B-Q8_0.gguf --embedding
check_one rerank qwen3-reranker-0.6b-q8_0.gguf --rerank

echo "### $(date '+%F %T') load checks DONE" | tee -a "$OUT"
