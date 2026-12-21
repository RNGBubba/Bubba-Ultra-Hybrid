#!/usr/bin/env bash
# Phase 1 download script (new build). Downloads engine, llama-swap and the 6 model files to E:.
# Every file is checked by size and SHA-256 before it is moved into place.
set -u
cd /e/Bubba
DL=tmp/downloads
mkdir -p "$DL" models tools logs
ACT=logs/phase1-sha256-actual.txt
: > "$ACT"

fetch() {
  name="$1"; url="$2"; dest="$3"; want_size="$4"; want_sha="$5"
  part="$dest.part"
  if [ -f "$dest" ]; then
    got=$(stat -c %s "$dest"); sha=$(sha256sum "$dest" | cut -d' ' -f1)
    if [ "$got" = "$want_size" ] && [ "$sha" = "$want_sha" ]; then
      echo "=== $(date '+%F %T') SKIP $name (already verified)"; return 0
    fi
    echo "=== $(date '+%F %T') existing $name mismatch; re-download"
    rm -f "$dest"
  fi
  echo "=== $(date '+%F %T') START $name want=$want_size bytes"
  curl -L --fail --retry 5 --retry-delay 3 -C - -sS \
    -w "curl: http=%{http_code} bytes=%{size_download} speed_Bps=%{speed_download} time_s=%{time_total}\n" \
    -o "$part" "$url"
  rc=$?
  if [ $rc -ne 0 ]; then echo "=== FAIL curl $name rc=$rc"; exit 1; fi
  got=$(stat -c %s "$part")
  sha=$(sha256sum "$part" | cut -d' ' -f1)
  echo "sha256 $sha  $name" >> "$ACT"
  echo "=== $(date '+%F %T') GOT $name bytes=$got sha256=$sha"
  if [ "$got" != "$want_size" ]; then echo "=== FAIL size $name want=$want_size got=$got"; exit 1; fi
  if [ "$sha" != "$want_sha" ]; then echo "=== FAIL sha256 $name got=$sha want=$want_sha"; exit 1; fi
  mv "$part" "$dest"
  echo "=== $(date '+%F %T') DONE $name"
  df -h /e | tail -1
}

GH=https://github.com/ggml-org/llama.cpp/releases/download/b13435
SW=https://github.com/mostlygeek/llama-swap/releases/download/v284

echo "### $(date '+%F %T') phase 1 downloads start"
df -h /e /f

fetch "llama-b13435-bin-win-cuda-13.5-x64.zip" "$GH/llama-b13435-bin-win-cuda-13.5-x64.zip" "$DL/llama-b13435-bin-win-cuda-13.5-x64.zip" 230106910 87fbc108d57e6aad439463efa6d1753702eae45fecbca133616247e5b6737dde
fetch "cudart-llama-bin-win-cuda-13.5-x64.zip" "$GH/cudart-llama-bin-win-cuda-13.5-x64.zip" "$DL/cudart-llama-bin-win-cuda-13.5-x64.zip" 426314199 c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba
fetch "llama-swap_284_windows_amd64.zip" "$SW/llama-swap_284_windows_amd64.zip" "$DL/llama-swap_284_windows_amd64.zip" 24999209 8f9c9ce6a1890f8f9d5d60a313d7f97002a9fd17f2e63c998235dcc5ce2a5d4c

fetch "Qwen3.5-0.8B-Q4_K_M.gguf" "https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/main/Qwen3.5-0.8B-Q4_K_M.gguf" "models/Qwen3.5-0.8B-Q4_K_M.gguf" 532517120 bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517
fetch "Qwen3-Embedding-0.6B-Q8_0.gguf" "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf" "models/Qwen3-Embedding-0.6B-Q8_0.gguf" 639150592 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439
fetch "qwen3-reranker-0.6b-q8_0.gguf" "https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF/resolve/main/qwen3-reranker-0.6b-q8_0.gguf" "models/qwen3-reranker-0.6b-q8_0.gguf" 639153184 22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48
fetch "Qwen3.5-2B-Q4_K_M.gguf" "https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/main/Qwen3.5-2B-Q4_K_M.gguf" "models/Qwen3.5-2B-Q4_K_M.gguf" 1280835840 aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223
fetch "Qwen3.5-4B-Q4_K_M.gguf" "https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF/resolve/main/Qwen3.5-4B-Q4_K_M.gguf" "models/Qwen3.5-4B-Q4_K_M.gguf" 3032091584 217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14
fetch "Ornith-1.5-9B-Q4_K_M.gguf" "https://huggingface.co/ornith-ai/Ornith-1.5-9B-GGUF/resolve/main/Ornith-1.5-9B-Q4_K_M.gguf" "models/Ornith-1.5-9B-Q4_K_M.gguf" 5780090816 70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6

echo "### $(date '+%F %T') phase 1 downloads DONE"
df -h /e /f
ls -l models
