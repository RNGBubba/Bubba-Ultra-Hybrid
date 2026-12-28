#!/usr/bin/env python3
"""Pass 134 banned public-text scan.

Scans every tracked text file, vendor folders included, and fails when a banned
public product name appears outside an explicit licence-notice allowlist.

Rules:
  * Case-sensitive word-boundary brand names in every tracked text file.
  * Case-insensitive brand names in public text files (.md, .txt, .json, .yaml,
    .yml, .cmd, .sh, .env.example, dist-info METADATA).
  * The owner's real first name is checked by SHA-256 word hash, never written
    here in plain text.
  * Licence notice files are allowlisted. Their kept lines are reported with the
    reason "licence notice".

Light only: reads tracked files; no network, GPU, model or service launch.
Writes logs/pass134-banned-names-scan.txt.
"""
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT = LOGS / "pass134-banned-names-scan.txt"
OWNER_NAME_SHA256 = "628612b803c647a7de70f0306c6bbc489d8b75e6ffef150b70a1553a5a7abbeb"

BRAND_CS = re.compile(r"\b(Claude|Codex|ChatGPT|Anthropic|OpenAI|Grok|VS Code|VSCode)\b")
BRAND_CI = re.compile(r"(?<![A-Za-z0-9_])(Claude|Codex|ChatGPT|Anthropic|OpenAI|Grok)(?![A-Za-z0-9_])", re.I)
LICENCE_ALLOW = re.compile(
    r"(^|/)(THIRD-PARTY-NOTICES\.md|LICENSE[^/]*|LICENCE[^/]*|NOTICE[^/]*|COPYING[^/]*)$"
    r"|(^|/)LICENSES/|(^|/)licenses/",
    re.I,
)
PUBLIC_TEXT = re.compile(r"\.(md|txt|json|yaml|yml|cmd|sh)$|(^|/)\.env|METADATA$", re.I)
SKIP_NAMES = {"RECORD"}


def tracked_files():
    out = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f]


def read_text(path):
    try:
        raw = (ROOT / path).read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:8000]:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("latin-1")
        except UnicodeDecodeError:
            return None


def main():
    t0 = time.time()
    files = tracked_files()
    problems = []
    licence_lines = []
    scanned = 0
    for rel in files:
        if Path(rel).name in SKIP_NAMES:
            continue
        txt = read_text(rel)
        if txt is None:
            continue
        scanned += 1
        is_licence = bool(LICENCE_ALLOW.search(rel))
        is_public = bool(PUBLIC_TEXT.search(rel))
        for n, line in enumerate(txt.splitlines(), 1):
            if is_licence:
                if BRAND_CS.search(line) or BRAND_CI.search(line):
                    licence_lines.append((rel, n, line.strip()[:160]))
                continue
            hit = BRAND_CS.search(line) or (BRAND_CI.search(line) if is_public else None)
            if hit:
                problems.append((rel, n, hit.group(0), line.strip()[:160]))
            for word in re.findall(r"[A-Za-z']+", line):
                if hashlib.sha256(word.lower().encode()).hexdigest() == OWNER_NAME_SHA256:
                    problems.append((rel, n, "owner-name", line.strip()[:100]))
    lines = []
    lines.append(f"Pass 134 banned-name scan  {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"tracked files: {len(files)}  scanned text files: {scanned}")
    lines.append(f"licence notice files allowlisted with brand names: {len({r for r, _, _ in licence_lines})} files, {len(licence_lines)} lines")
    for rel, n, line in licence_lines:
        lines.append(f"  KEPT (licence notice) {rel}:{n}: {line}")
    if problems:
        lines.append(f"FAIL: {len(problems)} hit(s)")
        for rel, n, token, line in problems:
            lines.append(f"  {rel}:{n} [{token}] {line}")
    else:
        lines.append("PASS: no banned public-text names and no owner-name hash hit outside licence notices")
    text = "\n".join(lines) + "\n"
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text)
    print(f"checks: {1 if not problems else 0}/1  elapsed {time.time() - t0:.1f}s")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
