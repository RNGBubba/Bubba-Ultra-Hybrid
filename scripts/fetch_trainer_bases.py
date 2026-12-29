#!/usr/bin/env python3
"""Fetch the recorded safetensors bases for the sidecar trainer parts.

Reads the base folder and the source page from `config/finetune.json` targets,
asks the Hugging Face API for the current revision and file list of each repo,
downloads every file into `training/base/<name>/` with resume (a `.part` file
with an HTTP Range request), verifies every file size and SHA-256 (against the
API LFS hash when the repo gives one), and writes:

  training/base/<name>/manifest.json    per-base manifest (name, repo, revision,
                                        files, sizes, hashes)
  logs/base-manifests/<name>.json       copy of each manifest
  logs/trainer-bases-download.log       plain text hash log (one line per file)

`--check-only` verifies the files already on disk against a saved manifest and
downloads nothing. Light: stdlib only, no torch, no GPU, no model load, no
conversion. The owner runs it; nothing downloads by itself.
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGETS = ["embedder_06b", "reranker_06b", "drafter_08b"]
API = "https://huggingface.co/api/models/{repo}?blobs=true"
FILE_URL = "https://huggingface.co/{repo}/resolve/{rev}/{path}"
UA = {"User-Agent": "bubba-trainer-bases/1"}
CHUNK = 1024 * 1024


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


class Log:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, line):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        text = f"[{stamp}] {line}"
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(text + "\n")
        print(text, flush=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def fetch_json(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def repo_of(base_url):
    text = str(base_url or "").strip().rstrip("/")
    prefix = "https://huggingface.co/"
    if not text.startswith(prefix):
        return ""
    parts = text[len(prefix):].split("/")
    if len(parts) < 2:
        return ""
    return parts[0] + "/" + parts[1]


def download_one(repo, revision, rel, dest, expected_size, log, expected_sha=None):
    url = FILE_URL.format(repo=repo, rev=revision, path=rel)
    part = str(dest) + ".part"
    if os.path.isfile(dest) and os.path.getsize(dest) == expected_size:
        if not expected_sha:
            return "kept"
        if sha256_file(dest) == expected_sha:
            return "kept"
        log.write(f"  existing file {rel} matches size but not sha256; removing and downloading again")
        try:
            os.remove(dest)
        except OSError as e:
            raise RuntimeError(f"existing file {rel} has a bad hash and could not be removed: {e}")
    existing = os.path.getsize(part) if os.path.isfile(part) else 0
    if existing > expected_size:
        os.remove(part)
        existing = 0
    headers = dict(UA)
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
    req = urllib.request.Request(url, headers=headers)
    mode = "ab" if existing > 0 else "wb"
    already = 0
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status = getattr(resp, "status", 200)
            if existing > 0 and status == 200:
                mode = "wb"  # server ignored the Range request; start clean
                existing = 0
            elif existing > 0 and status == 206:
                already = existing
            with open(part, mode) as f:
                while True:
                    block = resp.read(CHUNK)
                    if not block:
                        break
                    f.write(block)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {rel}: {e.reason}")
    except Exception as e:
        raise RuntimeError(f"download error for {rel}: {type(e).__name__}: {e}")
    size = os.path.getsize(part)
    if size != expected_size:
        raise RuntimeError(f"size mismatch for {rel}: got {size} bytes, expected {expected_size} (part kept for resume)")
    if expected_sha:
        got_sha = sha256_file(part)
        if got_sha != expected_sha:
            try:
                os.remove(part)
            except OSError:
                pass
            raise RuntimeError(f"sha256 mismatch for {rel}: got {got_sha}, expected {expected_sha}; bad file removed")
    os.replace(part, dest)
    return "resumed" if already else "downloaded"


def check_target(cfg, target_id, root, check_only, log):
    targets = cfg.get("targets") if isinstance(cfg.get("targets"), dict) else {}
    tcfg = targets.get(target_id)
    if not isinstance(tcfg, dict):
        raise RuntimeError(f"target {target_id} is not in config/finetune.json targets")
    repo = repo_of(tcfg.get("base_url"))
    if not repo:
        raise RuntimeError(f"target {target_id}: no Hugging Face repo in base_url {tcfg.get('base_url')!r}")
    base_rel = str(tcfg.get("base_hf") or "").strip()
    if not base_rel:
        raise RuntimeError(f"target {target_id}: no base_hf folder in config/finetune.json")
    base_dir = Path(base_rel)
    if not base_dir.is_absolute():
        hf_root = str(cfg.get("hf_base_root") or "").strip()
        if hf_root:
            hr = Path(hf_root)
            if not hr.is_absolute():
                hr = Path(root) / hr
            base_dir = hr / base_dir
        else:
            base_dir = Path(root) / base_dir
    base_dir = base_dir.resolve()
    log.write(f"target {target_id}: repo={repo} dir={base_dir}")
    if check_only:
        manifest = read_json(base_dir / "manifest.json")
        if not isinstance(manifest, dict):
            raise RuntimeError(f"target {target_id}: no manifest.json in {base_dir}")
        files = manifest.get("files") or []
        missing, bad = [], []
        for item in files:
            p = base_dir / item["name"]
            if not p.is_file():
                missing.append(item["name"])
                continue
            if p.stat().st_size != int(item["bytes"]):
                bad.append(f"{item['name']} size")
                continue
            if item.get("sha256") and sha256_file(p) != item["sha256"]:
                bad.append(f"{item['name']} sha256")
        ok = bool(files) and not missing and not bad
        log.write(f"target {target_id}: check {'PASS' if ok else 'FAIL'} files={len(files)} missing={missing} bad={bad}")
        return {"ok": ok, "manifest": manifest, "missing": missing, "bad": bad}

    base_dir.mkdir(parents=True, exist_ok=True)
    meta = fetch_json(API.format(repo=repo))
    revision = str(meta.get("sha") or "").strip()
    siblings = meta.get("siblings") or []
    if not revision or not siblings:
        raise RuntimeError(f"target {target_id}: Hugging Face API returned no revision or files for {repo}")
    log.write(f"target {target_id}: revision={revision} files={len(siblings)}")
    records, all_sizes, all_hashes = [], True, True
    for entry in siblings:
        rel_name = str(entry.get("rfilename") or "").strip()
        if not rel_name or ".." in rel_name.split("/") or rel_name.startswith("/"):
            raise RuntimeError(f"target {target_id}: unsafe file name {rel_name!r}")
        expected_size = int(entry.get("size") or -1)
        expected_sha = (entry.get("lfs") or {}).get("sha256")
        if expected_size < 0:
            raise RuntimeError(f"target {target_id}: no size for {rel_name}")
        dest = base_dir / rel_name
        dest.parent.mkdir(parents=True, exist_ok=True)
        before = time.perf_counter()
        action = download_one(repo, revision, rel_name, str(dest), expected_size, log, expected_sha=expected_sha)
        got_size = dest.stat().st_size
        got_sha = sha256_file(dest)
        size_ok = got_size == expected_size
        sha_ok = (got_sha == expected_sha) if expected_sha else None
        all_sizes = all_sizes and size_ok
        if sha_ok is False:
            all_hashes = False
        records.append({"name": rel_name, "bytes": got_size, "expected_bytes": expected_size,
                        "sha256": got_sha, "expected_sha256": expected_sha,
                        "size_match": size_ok, "sha_match": sha_ok})
        log.write(f"  file {rel_name} bytes={got_size} expected={expected_size} size_ok={size_ok} "
                  f"action={action} sha256={got_sha} expected_sha256={expected_sha or '-'} "
                  f"sha_ok={sha_ok} sec={round(time.perf_counter() - before, 1)}")
        if not size_ok or sha_ok is False:
            raise RuntimeError(f"target {target_id}: verification failed for {rel_name}")
    manifest = {"format": "bubba-base-manifest-v1", "target": target_id, "name": base_dir.name,
                "repo": repo, "revision": revision,
                "source_url": f"https://huggingface.co/{repo}",
                "local_dir": str(base_dir), "checked": now_iso(),
                "total_bytes": sum(r["bytes"] for r in records),
                "all_sizes_match": all_sizes, "all_lfs_hashes_match": all_hashes,
                "files": records}
    atomic_json(base_dir / "manifest.json", manifest)
    copy_dir = Path(root) / "logs" / "base-manifests"
    copy_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(copy_dir / f"{base_dir.name}.json", manifest)
    log.write(f"target {target_id}: manifest written; total_bytes={manifest['total_bytes']} "
              f"all_sizes_match={all_sizes} all_lfs_hashes_match={all_hashes}")
    return {"ok": True, "manifest": manifest, "missing": [], "bad": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fetch and verify the recorded trainer base weights (stdlib only)")
    ap.add_argument("--targets", nargs="+", default=DEFAULT_TARGETS,
                    help="target ids from config/finetune.json (default: the three small bases)")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--log", default=str(ROOT / "logs" / "trainer-bases-download.log"))
    ap.add_argument("--check-only", action="store_true", help="verify files on disk against manifest; no network, no download")
    args = ap.parse_args(argv)
    root = Path(args.root)
    cfg = read_json(root / "config" / "finetune.json", {}) or {}
    log = Log(args.log)
    log.write(f"=== trainer bases {'check' if args.check_only else 'download'} targets={','.join(args.targets)} ===")
    results, failed = {}, []
    for target_id in args.targets:
        try:
            res = check_target(cfg, target_id, root, args.check_only, log)
            manifest = res.get("manifest") or {}
            results[target_id] = {"ok": res["ok"], "repo": manifest.get("repo"),
                                  "revision": manifest.get("revision"),
                                  "local_dir": manifest.get("local_dir"),
                                  "total_bytes": manifest.get("total_bytes"),
                                  "missing": res.get("missing"), "bad": res.get("bad")}
            if not res["ok"]:
                failed.append(target_id)
        except Exception as e:
            log.write(f"target {target_id}: FAILED - {type(e).__name__}: {e}")
            results[target_id] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            failed.append(target_id)
    summary = {"time": now_iso(), "check_only": bool(args.check_only), "results": results,
               "failed": failed, "ok": not failed}
    if args.check_only:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    log.write(f"=== done ok={not failed} failed={failed} ===")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
