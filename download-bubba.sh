#!/usr/bin/env bash
# BubbaAI model downloader for Linux and macOS (bash + curl).
#
# Downloads the 8 model files (12,707,151,680 bytes) into one folder.
#   - Default folder: models/ next to this script. Give a folder as the first argument.
#   - Checks free disk space first and stops with a clear message if it is too low.
#   - Resumes a partial download in <name>.part with curl -C -.
#   - Skips a file that is already complete and matches its SHA-256.
#   - Verifies size and SHA-256 after each download.
#   - Prints a final table (OK / FAILED / SKIPPED), exits nonzero if anything failed.
#
# Usage:
#   bash download-bubba.sh [TARGET_FOLDER] [--dry-run]
#
#   --dry-run  Check free space and existing files only. No network, no changes.
#              Existing complete files show SKIPPED; files to fetch show PENDING.
#
# Terms (see vault/90 Reference/Words List.md): SHA-256 is a fingerprint of a file;
# a partial file is a file that stopped before the end; free space is disk space
# not used yet. Needs bash, curl, and either sha256sum or shasum (both are standard on Linux and macOS).
# Run this from a terminal so the final table and RESULT line stay visible.

set -u

# ============================================================================
# FILE SOURCES - the only place to edit if the host changes.
# Each URL is one model file on Hugging Face (resolve/main path).
# Change a URL here if a file moves; keep the name, size and SHA-256 below.
# All 8 files have a public home in the four Bubba Family repos on Hugging Face
# (checked 2026-12-30). Upstream repos: see MODEL-LICENCES.md.
# ============================================================================
URL_QWEN35_4B="https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/Qwen3.5-4B-Q4_K_M.gguf"
URL_MTP_QWEN35_4B="https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/mtp-Qwen3.5-4B-Q4_0.gguf"
URL_QWEN35_08B="https://huggingface.co/MrBubbaJ/Bubba-Drafters/resolve/main/Qwen3.5-0.8B-Q4_K_M.gguf"
URL_QWEN35_2B="https://huggingface.co/MrBubbaJ/Bubba-Drafters/resolve/main/Qwen3.5-2B-Q4_K_M.gguf"
URL_ORNITH_9B="https://huggingface.co/MrBubbaJ/Bubba-9B/resolve/main/Ornith-1.5-9B-Q4_K_M.gguf"
URL_EMBED_06B="https://huggingface.co/MrBubbaJ/Bubba-Memory/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf"
URL_RERANK_06B="https://huggingface.co/MrBubbaJ/Bubba-Memory/resolve/main/qwen3-reranker-0.6b-q8_0.gguf"
URL_MMPROJ_4B="https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/mmproj-Qwen3.5-4B-Q8_0.gguf"

# ============================================================================
# MODEL LIST - one entry per file: name|bytes|sha256|url
# Sizes and SHA-256 values match START.md section 4 and the files in models/.
# ============================================================================
FILES=(
  "Qwen3.5-4B-Q4_K_M.gguf|3032091584|217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14|$URL_QWEN35_4B"
  "mtp-Qwen3.5-4B-Q4_0.gguf|436417984|ed8be990c89a87df4bfa09201707802fb0a59308ce10cda664a820ee352e71df|$URL_MTP_QWEN35_4B"
  "Qwen3.5-0.8B-Q4_K_M.gguf|532517120|bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517|$URL_QWEN35_08B"
  "Qwen3.5-2B-Q4_K_M.gguf|1280835840|aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223|$URL_QWEN35_2B"
  "Ornith-1.5-9B-Q4_K_M.gguf|5780090816|70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6|$URL_ORNITH_9B"
  "Qwen3-Embedding-0.6B-Q8_0.gguf|639150592|06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439|$URL_EMBED_06B"
  "qwen3-reranker-0.6b-q8_0.gguf|639153184|22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48|$URL_RERANK_06B"
  "mmproj-Qwen3.5-4B-Q8_0.gguf|366894560|5a5ba634d46f9888599963bfc52194eadf099e1efdbee46d71957d911cf62654|$URL_MMPROJ_4B"
)

usage() {
  cat <<'EOF'
Usage: bash download-bubba.sh [TARGET_FOLDER] [--dry-run]

  TARGET_FOLDER  Where to put the 8 model files. Default: models/ next to this script.
  --dry-run      Check free disk space and existing files only. No network, no changes.
  --help         Show this help.

The script resumes <file>.part, skips complete files whose SHA-256 matches,
verifies every download, prints an OK / FAILED / SKIPPED table, and exits
nonzero if any file failed. If the host moves, edit the URL block at the top.
EOF
}

file_size() {
  if stat -c %s "$1" >/dev/null 2>&1; then
    stat -c %s "$1"
  else
    stat -f %z "$1"
  fi
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}' | tr 'A-F' 'a-f'
  else
    shasum -a 256 "$1" | awk '{print $1}' | tr 'A-F' 'a-f'
  fi
}

free_bytes() {
  df -Pk "$1" 2>/dev/null | awk 'NR==2 { printf "%.0f\n", $4 * 1024 }'
}

is_number() {
  case "$1" in
    ''|*[!0-9]*) return 1 ;;
    *) return 0 ;;
  esac
}

TARGET=""
DRYRUN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRYRUN=1 ;;
    --help|-h) usage; exit 0 ;;
    -*) echo "ERROR: unknown option: $1 (use --help for usage)"; exit 2 ;;
    *)
      if [ -n "$TARGET" ]; then
        echo "ERROR: too many folders given (give one target folder only)"
        exit 2
      fi
      TARGET="$1"
      ;;
  esac
  shift
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -z "$TARGET" ]; then
  TARGET="$SCRIPT_DIR/models"
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "ERROR: curl is not installed or not in PATH. Install curl and run again."
  exit 1
fi
if ! command -v sha256sum >/dev/null 2>&1 && ! command -v shasum >/dev/null 2>&1; then
  echo "ERROR: neither sha256sum nor shasum is available to check SHA-256."
  exit 1
fi

mkdir -p "$TARGET" 2>/dev/null
if [ ! -d "$TARGET" ]; then
  echo "ERROR: target folder does not exist and could not be created: $TARGET"
  exit 1
fi
TARGET="$(cd "$TARGET" && pwd)"

# ---------------------------------------------------------------------------
# Step 1: free disk space check (before any download).
# A file with the expected final size counts as 0 bytes for now; its SHA-256
# is checked in step 2. A .part file counts only for the bytes still missing.
# ---------------------------------------------------------------------------
NEED_BYTES=0
for entry in "${FILES[@]}"; do
  IFS='|' read -r name size sha url <<< "$entry"
  dest="$TARGET/$name"
  part="$dest.part"
  if [ -f "$dest" ] && [ "$(file_size "$dest")" = "$size" ]; then
    continue
  fi
  if [ ! -f "$dest" ] && [ -f "$part" ]; then
    psize=$(file_size "$part")
    if is_number "$psize" && [ "$psize" -lt "$size" ]; then
      NEED_BYTES=$((NEED_BYTES + size - psize))
      continue
    fi
  fi
  NEED_BYTES=$((NEED_BYTES + size))
done

FREE_BYTES=$(free_bytes "$TARGET")
if ! is_number "$FREE_BYTES"; then
  echo "ERROR: could not read free disk space for: $TARGET"
  exit 1
fi
echo "Target folder: $TARGET"
echo "Free space: $FREE_BYTES bytes"
echo "Space needed: $NEED_BYTES bytes"
if [ "$FREE_BYTES" -lt "$NEED_BYTES" ]; then
  echo "ERROR: not enough free disk space in $TARGET: need $NEED_BYTES bytes, free $FREE_BYTES bytes."
  echo "Free some space or choose another target folder, then run this script again."
  exit 1
fi
if [ "$DRYRUN" -eq 1 ]; then
  echo "Dry run: no files will be downloaded."
fi

# ---------------------------------------------------------------------------
# Step 2: check, download or skip each file.
# ---------------------------------------------------------------------------
STATUSES=()
TOTAL_BYTES=0
VERIFIED_BYTES=0
FAILED_COUNT=0

for entry in "${FILES[@]}"; do
  IFS='|' read -r name size sha url <<< "$entry"
  TOTAL_BYTES=$((TOTAL_BYTES + size))
  dest="$TARGET/$name"
  part="$dest.part"
  resume_from=0

  # Existing final file: skip if complete and SHA-256 matches.
  if [ -f "$dest" ]; then
    got_size=$(file_size "$dest")
    if [ "$got_size" = "$size" ]; then
      got_sha=$(sha256_of "$dest")
      if [ "$got_sha" = "$sha" ]; then
        echo "[$name] already complete and SHA-256 matches; skip"
        STATUSES+=("SKIPPED")
        VERIFIED_BYTES=$((VERIFIED_BYTES + size))
        continue
      fi
      echo "[$name] existing file has wrong SHA-256; needs download again"
    else
      echo "[$name] existing file has wrong size; needs download again"
    fi
    if [ "$DRYRUN" -eq 1 ]; then
      echo "[$name] dry run: would download $size bytes from $url"
      STATUSES+=("PENDING")
      continue
    fi
    if ! rm -f "$dest"; then
      echo "[$name] FAILED: cannot remove invalid file"
      STATUSES+=("FAILED")
      FAILED_COUNT=$((FAILED_COUNT + 1))
      continue
    fi
  fi

  # Existing partial file: finish by moving it into place if it is already
  # complete, start over if it is too large, otherwise resume from its size.
  if [ -f "$part" ]; then
    psize=$(file_size "$part")
    if [ "$psize" = "$size" ]; then
      psha=$(sha256_of "$part")
      if [ "$psha" = "$sha" ]; then
        if [ "$DRYRUN" -eq 1 ]; then
          echo "[$name] dry run: complete .part file matches SHA-256; would move it into place"
          STATUSES+=("PENDING")
          continue
        fi
        if mv "$part" "$dest"; then
          echo "[$name] complete .part file verified; moved into place"
          STATUSES+=("OK")
          VERIFIED_BYTES=$((VERIFIED_BYTES + size))
          continue
        fi
        echo "[$name] FAILED: cannot move $part into place"
        STATUSES+=("FAILED")
        FAILED_COUNT=$((FAILED_COUNT + 1))
        continue
      fi
      echo "[$name] .part file has full size but wrong SHA-256; starting again"
      if [ "$DRYRUN" -eq 0 ]; then rm -f "$part"; fi
    elif [ "$psize" -gt "$size" ]; then
      echo "[$name] .part file is larger than expected; starting again"
      if [ "$DRYRUN" -eq 0 ]; then rm -f "$part"; fi
    else
      resume_from="$psize"
    fi
  fi

  if [ "$DRYRUN" -eq 1 ]; then
    if [ "$resume_from" -gt 0 ]; then
      echo "[$name] dry run: would resume at $resume_from of $size bytes from $url"
    else
      echo "[$name] dry run: would download $size bytes from $url"
    fi
    STATUSES+=("PENDING")
    continue
  fi

  # Check free space again for this file (covers a removed bad final file).
  remaining=$((size - resume_from))
  free_now=$(free_bytes "$TARGET")
  if ! is_number "$free_now" || [ "$free_now" -lt "$remaining" ]; then
    echo "[$name] FAILED: not enough free disk space for this file: need $remaining bytes, free ${free_now:-unknown} bytes"
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi

  if [ "$resume_from" -gt 0 ]; then
    echo "[$name] resuming download at $resume_from of $size bytes from $url"
  else
    echo "[$name] downloading $size bytes from $url"
  fi
  if ! curl -L --fail --retry 5 --retry-delay 3 -C - -sS -o "$part" "$url"; then
    echo "[$name] FAILED: curl could not download $url"
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi

  if [ ! -f "$part" ]; then
    echo "[$name] FAILED: downloaded file is missing: $part"
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi
  got_size=$(file_size "$part")
  if [ "$got_size" != "$size" ]; then
    echo "[$name] FAILED: size is $got_size bytes, want $size bytes"
    if is_number "$got_size" && [ "$got_size" -gt "$size" ]; then rm -f "$part"; fi
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi
  got_sha=$(sha256_of "$part")
  if [ "$got_sha" != "$sha" ]; then
    echo "[$name] FAILED: SHA-256 is $got_sha, want $sha"
    rm -f "$part"
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi
  if ! mv "$part" "$dest"; then
    echo "[$name] FAILED: cannot move downloaded file into place"
    STATUSES+=("FAILED")
    FAILED_COUNT=$((FAILED_COUNT + 1))
    continue
  fi
  echo "[$name] OK: size and SHA-256 match"
  STATUSES+=("OK")
  VERIFIED_BYTES=$((VERIFIED_BYTES + size))
done

# ---------------------------------------------------------------------------
# Step 3: final table and exit code.
# ---------------------------------------------------------------------------
echo
printf "  %-36s %-8s %s\n" "FILE" "STATUS" "BYTES"
for i in "${!FILES[@]}"; do
  IFS='|' read -r name size sha url <<< "${FILES[$i]}"
  printf "  %-36s %-8s %s\n" "$name" "${STATUSES[$i]}" "$size"
done
echo
echo "Total bytes: $TOTAL_BYTES"
echo "Verified bytes (OK + SKIPPED): $VERIFIED_BYTES"
if [ "$FAILED_COUNT" -gt 0 ]; then
  echo "RESULT: FAIL ($FAILED_COUNT file(s) failed)"
  exit 1
fi
if [ "$DRYRUN" -eq 0 ]; then
  SRC_LICENSES="$SCRIPT_DIR/LICENSES/models"
  SRC_NOTICE="$SCRIPT_DIR/NOTICE"
  if [ -d "$SRC_LICENSES" ] && [ -f "$SRC_NOTICE" ]; then
    mkdir -p "$TARGET/LICENSES/models" 2>/dev/null
    copy_ok=0
    for f in "$SRC_LICENSES"/*; do
      [ -f "$f" ] || continue
      if ! cp -f "$f" "$TARGET/LICENSES/models/" 2>/dev/null; then copy_ok=1; fi
    done
    if ! cp -f "$SRC_NOTICE" "$TARGET/NOTICE" 2>/dev/null; then copy_ok=1; fi
    if [ "$copy_ok" -eq 0 ]; then
      echo "Licence bundle copied into $TARGET (LICENSES/models and NOTICE)."
    else
      echo "[note] could not copy the licence bundle into $TARGET. Copy NOTICE and LICENSES/models from $SCRIPT_DIR yourself."
    fi
  else
    echo "[note] licence bundle not found beside the script (NOTICE and LICENSES/models). Copy them from the project folder yourself."
  fi
fi
echo "RESULT: PASS"
exit 0
