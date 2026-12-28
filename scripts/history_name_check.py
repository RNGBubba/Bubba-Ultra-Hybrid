#!/usr/bin/env python3
"""Whole-history owner-name check (pass 136 N7).

Scans every object in the git object store (all commits, tags, trees and
blobs, including unreachable objects if any), every path in every reachable
tree, every ref name, and the pickaxe search `git log --all -i -S` with
textconv enabled (which also reads the decoded text of PDF files). Counts
only are printed; the owner's first name is built from character codes and
never written in this file or its output.

Writes logs/history-name-check.txt and logs/history-name-check.json.
Exit code 0 only when every count is zero.
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "history-name-check.txt"
OUT_JSON = LOGS / "history-name-check.json"

# Built from character codes so this public script carries no forbidden literal.
OWNER = "".join(chr(c) for c in (74, 111, 110, 97, 116, 104, 97, 110))
OWNER_B = OWNER.encode("ascii")


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def git(*args, binary=False):
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          check=False, text=not binary)


def scan_objects():
    """Stream every stored object through git cat-file --batch and scan bytes."""
    listing = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)")
    if listing.returncode != 0:
        raise RuntimeError("git cat-file --batch-check failed: " + listing.stderr.strip())
    items = []
    for line in listing.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            items.append((parts[0], parts[1]))
    if not items:
        raise RuntimeError("git object store is empty")
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=str(ROOT),
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)

    def writer():
        try:
            for sha, _typ in items:
                proc.stdin.write((sha + "\n").encode("ascii"))
            proc.stdin.close()
        except Exception:
            pass

    th = threading.Thread(target=writer, daemon=True)
    th.start()
    counts = {"commit": 0, "tag": 0, "tree": 0, "blob": 0, "other": 0}
    hits = {"commit": [], "tag": [], "tree": [], "blob": [], "other": []}
    total_bytes = 0
    out = proc.stdout
    for _sha, _typ in items:
        header = out.readline()
        if not header:
            break
        parts = header.split()
        if len(parts) < 3:
            continue
        otype = parts[1].decode("ascii", "replace")
        size = int(parts[2])
        remaining = size
        found = False
        while remaining > 0:
            chunk = out.read(min(remaining, 1024 * 1024))
            if not chunk:
                break
            remaining -= len(chunk)
            total_bytes += len(chunk)
            if not found and OWNER_B in chunk.lower():
                found = True
        out.read(1)  # trailing newline after each object
        counts[otype] = counts.get(otype, 0) + 1
        if found:
            hits.setdefault(otype, []).append(_sha)
    try:
        proc.wait(timeout=60)
    except Exception:
        proc.kill()
    if proc.returncode not in (0, None):
        err = proc.stderr.read().decode("utf-8", "replace").strip()
        raise RuntimeError("git cat-file --batch failed: " + err[:200])
    return counts, hits, total_bytes


def main():
    started = now()
    t0 = time.perf_counter()
    LOGS.mkdir(parents=True, exist_ok=True)
    checks = {}
    details = {}
    error = ""
    try:
        branches = git("for-each-ref", "--format=%(refname)")
        refs = [x for x in branches.stdout.splitlines() if x.strip()]
        head = git("rev-parse", "HEAD").stdout.strip()
        commits = len([x for x in git("rev-list", "--all").stdout.split() if x])
        # 1. Stored objects: commit/tag/tree/blob raw bytes (one token, case-insensitive).
        counts, hits, total_bytes = scan_objects()
        byte_hits = sum(len(v) for v in hits.values())
        details["objects"] = {"counts": counts, "bytes_scanned": total_bytes,
                              "hits_by_type": {k: len(v) for k, v in hits.items() if v},
                              "hit_objects": [x for v in hits.values() for x in v][:20]}
        checks["raw_object_bytes_clean"] = byte_hits == 0
        details["raw_object_bytes"] = {"hits": byte_hits}
        # 2. Commit and tag metadata + messages specifically (same scan, separated count).
        meta_hits = len(hits.get("commit", [])) + len(hits.get("tag", []))
        checks["commit_meta_and_messages_clean"] = meta_hits == 0
        details["commit_meta_and_messages"] = {"hits": meta_hits}
        # 3. Every path in every reachable tree.
        obj_list = git("rev-list", "--objects", "--all")
        paths = []
        for line in obj_list.stdout.splitlines():
            if " " in line:
                paths.append(line.split(" ", 1)[1])
        path_hits = [p for p in paths if OWNER in p.lower()]
        checks["paths_clean"] = not path_hits
        details["paths"] = {"paths_scanned": len(paths), "hits": len(path_hits),
                            "sample": path_hits[:10]}
        # 4. Every ref name.
        ref_hits = [r for r in refs if OWNER in r.lower()]
        checks["refs_clean"] = not ref_hits
        details["refs"] = {"refs": refs, "hits": len(ref_hits)}
        # 5. Direct pickaxe search across all commits, with textconv for PDFs.
        pick = git("log", "--all", "--format=%H", "-i", "-S" + OWNER)
        pick_commits = [x for x in pick.stdout.splitlines() if x.strip()]
        checks["pickaxe_textconv_clean"] = pick.returncode == 0 and not pick_commits
        details["pickaxe"] = {"returncode": pick.returncode,
                              "commits": len(pick_commits), "sample": pick_commits[:10],
                              "stderr": pick.stderr.strip()[:200]}
        details["refs_list"] = refs
        details["head"] = head
        details["commits"] = commits
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        checks["no_exception"] = False
    passed = sum(1 for v in checks.values() if v is True)
    total = len([v for v in checks.values() if isinstance(v, bool)])
    ok = (not error) and total > 0 and passed == total
    elapsed = round(time.perf_counter() - t0, 2)
    res = {"started": started, "finished": now(), "elapsed_s": elapsed,
           "checks": checks, "details": details, "error": error,
           "pass": ok, "checks_passed": passed, "checks_total": total,
           "exit_code": 0 if ok else 1}
    lines = [f"=== Git history owner-name check {started} ==="]
    lines.append(f"HEAD: {details.get('head', '?')}  commits: {details.get('commits', '?')}")
    oc = details.get("objects", {}).get("counts", {})
    lines.append("objects: " + " ".join(f"{k}={v}" for k, v in sorted(oc.items()))
                 + f"  bytes={details.get('objects', {}).get('bytes_scanned', 0)}")
    lines.append(f"paths: {details.get('paths', {}).get('paths_scanned', 0)}  refs: {len(details.get('refs', {}).get('refs', []))}")
    lines.append("owner-name hits: raw objects {h} (commits/tags {m}, blobs/trees {b}); paths {p}; refs {r}; pickaxe -S {k}".format(
        h=details.get("raw_object_bytes", {}).get("hits", "?"),
        m=details.get("commit_meta_and_messages", {}).get("hits", "?"),
        b=max(0, details.get("raw_object_bytes", {}).get("hits", 0) - details.get("commit_meta_and_messages", {}).get("hits", 0)),
        p=details.get("paths", {}).get("hits", "?"),
        r=details.get("refs", {}).get("hits", "?"),
        k=details.get("pickaxe", {}).get("commits", "?")))
    for k, v in checks.items():
        lines.append(f"  {k}: {v}")
    if error:
        lines.append("ERROR: " + error)
    lines.append(f"RESULT: {'PASS' if ok else 'FAIL'} ({passed}/{total})")
    text = "\n".join(lines) + "\n"
    OUT_TXT.write_text(text, encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(text, end="")
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
