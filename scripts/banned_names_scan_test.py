#!/usr/bin/env python3
"""Pass 134b banned-name scan (tracked text, tracked file and folder names).

The banned public product names are built at run time from pieces so this
scanner never contains a banned literal itself. The scan is deliberately broad:

  * case-insensitive, anywhere in a line: inside identifiers, env vars, dotted
    names, hyphen and underscore forms, URLs and file paths;
  * every tracked text file, vendor folders included;
  * every tracked file name and folder name;
  * the owner's real first name, checked by SHA-256 word hash (never written in
    plain text), with camelCase and separator splitting on lines and paths;
  * the PC's machine name, joined from short pieces at run time (never written
    in plain text), checked case-insensitively on lines and tracked paths.

Only an explicit, short, line-level allowlist may pass: three licence notice
lines that legally must name a copyright party. Each entry matches the SHA-256
hash of the whole trimmed line, so any edit fails until someone deliberately
re-allowlists it.

Light only: reads tracked files; no network, GPU, model or service launch.
Writes logs/pass134b-banned-names-scan.txt.
"""
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT = LOGS / "pass134b-banned-names-scan.txt"
OWNER_NAME_SHA256 = "628612b803c647a7de70f0306c6bbc489d8b75e6ffef150b70a1553a5a7abbeb"

# Product names are joined from short pieces at run time (no banned literal here).
_NAME_PARTS = (
    ("Cl", "aude"),
    ("Chat", "GPT"),
    ("Anthro", "pic"),
    ("Open", "AI"),
    ("Gr", "ok"),
    ("Co", "dex"),
    ("VS", "Code"),
    ("VS", " Code"),
)
BRAND_WORDS = ["".join(p) for p in _NAME_PARTS]
BRAND_RE = re.compile(
    "|".join(re.escape(w) for w in sorted(BRAND_WORDS, key=len, reverse=True)),
    re.I,
)
# Machine name is joined from short pieces at run time (no plain literal here).
_MACHINE_PARTS = ("DESK", "TOP-LBVV", "UTU")
MACHINE_NAME = "".join(_MACHINE_PARTS)
MACHINE_RE = re.compile(re.escape(MACHINE_NAME), re.I)

# Explicit line-level allowlist: (relative path, 1-based line, sha256 of the
# whole trimmed line, reason). A line passes only when its full trimmed text matches.
ALLOWED_LINES = {
    # Licence notices: the copyright party must be named.
    ("THIRD-PARTY-NOTICES.md", 51): (
        "f2bfb4a4da4585fcb3f3db80379b5f349c653061beb97fa74a7ffd393bb63075",
        "licence notice: required copyright party"),
    ("THIRD-PARTY-NOTICES.md", 252): (
        "d8b423a91a4777657119dee922a1703abd6e9c3554e9d27441a865b19f934c43",
        "licence notice: required copyright party"),
    (
        "tools/freedive/vendor/venv/Lib/site-packages/mcp-1.30.0.dist-info/licenses/LICENSE",
        3,
    ): (
        "0d242cb4fdafcf610e2545ebac1d2d96eb6841f5ac697207040b413773401c3f",
        "licence notice: required copyright party"),
}


def tracked_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout
        return [f for f in out.splitlines() if f]
    except Exception:
        skip = {".git", "logs", "tmp", "backups", "models", "memory", "graph", "jspace"}
        out = []
        for p in ROOT.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT)
            if any(part in skip for part in rel.parts) or rel.as_posix().startswith("website/data/"):
                continue
            out.append(rel.as_posix())
        return sorted(out)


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


def name_words(text):
    """Split identifiers/paths on separators and camelCase, lowercased."""
    out = []
    for chunk in re.split(r"[^A-Za-z]+", text):
        if not chunk:
            continue
        for piece in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[A-Za-z]+", chunk):
            low = piece.lower()
            if low:
                out.append(low)
    return out


def owner_hit(text):
    for word in name_words(text):
        if hashlib.sha256(word.encode("utf-8")).hexdigest() == OWNER_NAME_SHA256:
            return True
    return False


def scan_text(rel, txt):
    """Return (problems, kept_lines) for one tracked text file."""
    problems = []
    kept = []
    for n, line in enumerate(txt.splitlines(), 1):
        hit = BRAND_RE.search(line)
        if hit:
            key = (rel, n)
            allow = ALLOWED_LINES.get(key)
            if allow and hashlib.sha256(line.strip().encode("utf-8")).hexdigest() == allow[0]:
                kept.append((rel, n, allow[1], line.strip()[:160]))
            else:
                problems.append((rel, n, hit.group(0), line.strip()[:160]))
        if owner_hit(line):
            problems.append((rel, n, "owner-name", line.strip()[:100]))
        if MACHINE_RE.search(line):
            problems.append((rel, n, "machine-name", line.strip()[:100]))
    return problems, kept


def scan_path(rel):
    problems = []
    hit = BRAND_RE.search(rel)
    if hit:
        problems.append((rel, 0, hit.group(0), "tracked path name"))
    if owner_hit(rel):
        problems.append((rel, 0, "owner-name", "tracked path name"))
    if MACHINE_RE.search(rel):
        problems.append((rel, 0, "machine-name", "tracked path name"))
    return problems


def selftest():
    probe = BRAND_WORDS[0]
    cases = [
        "plain " + probe,
        "xx" + probe.upper() + "_API_KEY",
        "model/" + probe.lower() + "-haiku",
        "https://api." + probe.lower() + ".example/v1",
        "MixedCase" + probe.capitalize() + "Thing",
    ]
    for c in cases:
        if not BRAND_RE.search(c):
            return False, c
    if not scan_path("src/" + probe.lower() + "_helper.py"):
        return False, "path probe"
    machine_cases = ["host " + MACHINE_NAME, "prefix" + MACHINE_NAME.upper() + "_end"]
    for c in machine_cases:
        if not MACHINE_RE.search(c):
            return False, "machine probe"
    p_txt, _ = scan_text("probe.txt", "name " + MACHINE_NAME + "\n")
    if not any(t == "machine-name" for _, _, t, _ in p_txt):
        return False, "machine text probe"
    if not any(t == "machine-name" for _, _, t, _ in scan_path("src/" + MACHINE_NAME.lower() + "/x.py")):
        return False, "machine path probe"
    return True, "ok"


def main():
    t0 = time.time()
    files = tracked_files()
    problems = []
    kept_lines = []
    scanned = 0
    paths_checked = 0
    for rel in files:
        problems.extend(scan_path(rel))
        paths_checked += 1
        txt = read_text(rel)
        if txt is None:
            continue
        scanned += 1
        p, k = scan_text(rel, txt)
        problems.extend(p)
        kept_lines.extend(k)
    st_ok, st_detail = selftest()
    lines = []
    lines.append(f"Pass 134b banned-name scan  {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"tracked files: {len(files)}  scanned text files: {scanned}  path names checked: {paths_checked}")
    lines.append(f"allowlisted exact lines: {len(kept_lines)} line(s) in {len({r for r, _, _, _ in kept_lines})} file(s)")
    for rel, n, reason, line in kept_lines:
        lines.append(f"  KEPT ({reason}) {rel}:{n}: {line}")
    lines.append(f"self-test (case, identifier, path, machine-name probes): {'PASS' if st_ok else 'FAIL ' + st_detail}")
    if problems:
        lines.append(f"FAIL: {len(problems)} hit(s)")
        for rel, n, token, line in problems:
            where = f"{rel}:{n}" if n else rel
            lines.append(f"  {where} [{token}] {line}")
    else:
        lines.append("PASS: no banned names or machine name in tracked text and file/folder names, and no owner-name hash hit outside the licence allowlist")
    text = "\n".join(lines) + "\n"
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text)
    ok = st_ok and not problems
    print(f"checks: {1 if ok else 0}/1  elapsed {time.time() - t0:.1f}s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
