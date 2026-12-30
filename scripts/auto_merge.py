#!/usr/bin/env python3
"""Auto-merge, snapshots and rollback for the Fine-tuner (pass 57).

When a real training run completes and auto-merge is on, the service runs the
target's export chain (pass 56 tools: convert_hf_to_gguf.py, convert_lora_to_gguf.py,
llama-quantize.exe) and swaps the result into the one active file for that part:

  1. verify the produced GGUF (size, GGUF magic, gguf-dump header read)
  2. snapshot the current active file and the config lines it replaces into
     backups/auto-merge/<target>/<snapshot-id>/ (never touches backups/main)
  3. copy the new file under a temp name, then swap the name in one os.replace
  4. update the config the site uses and regenerate llama-swap.yaml

A failed or stopped run and a dry run never auto-export. A failed export leaves
the old model untouched and marks the run "trained, export failed".

No torch import, no model load, no server start in this module.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_REL = Path("backups") / "auto-merge"
MAX_BACKUPS_BYTES = 400 * 1024 ** 3  # same 400 GB cap as scripts/backup.py
KEEP_SNAPSHOTS_PER_TARGET = 5

# One active model file per part. Config entries are (config file, dotted key).
TARGET_SPECS = {
    "main_4b": {
        "active": "models/Qwen3.5-4B-Q4_K_M.gguf", "kind": "chat",
        "config": [], "auto": "merge -> convert --no-mtp -> Q4_K_M -> swap into the active 4B chat file.",
        "owner": "Nothing more to press; the new file is used at the next model load. Evaluate it first."},
    "drafter_08b": {
        "active": "models/Qwen3.5-0.8B-Q4_K_M.gguf", "kind": "chat",
        "config": [], "auto": "merge -> convert --no-mtp -> Q4_K_M -> swap into the active 0.8B slot file.",
        "owner": "Evaluate the slot model; the swap stays until you roll back."},
    "drafter_2b": {
        "active": "models/Qwen3.5-2B-Q4_K_M.gguf", "kind": "chat",
        "config": [], "auto": "merge -> convert --no-mtp -> Q4_K_M -> swap into the active 2B slot file.",
        "owner": "Evaluate the slot model; the swap stays until you roll back."},
    "embedder_06b": {
        "active": "models/Qwen3-Embedding-0.6B-Q8_0.gguf", "kind": "embedder",
        "config": [("config/memory.json", "models.embed.path")],
        "auto": "merge -> convert f16 -> Q8_0 -> swap into the active embedder file and set models.embed.path.",
        "owner": ("Press 'Switch memory embedder' after the export: it backs up memory.db, swaps the embed path, "
                  "stops only the memory service, re-embeds every chunk (scripts/reembed_memory.py), starts the "
                  "memory service again and waits for its port, then runs the recall check (scripts/recall_check.py). "
                  "Any failure rolls everything back and keeps rows saved during the switch. Stop llama-swap and "
                  "other GPU jobs first; do not save new memories while the switch runs.")},
    "reranker_06b": {
        "active": "models/qwen3-reranker-0.6b-q8_0.gguf", "kind": "reranker",
        "config": [("config/memory.json", "models.rerank.path")],
        "auto": "merge (Qwen3-Reranker folder) -> convert f16 -> Q8_0 -> verify cls.output -> swap and set models.rerank.path.",
        "owner": "No re-embed. The new file takes effect at the next memory server start."},
    "mtp_4b": {
        "active": "models/mtp-Qwen3.5-4B-Q4_0.gguf", "kind": "mtp",
        "config": [("config/drafter.json", "drafting.mtp_head")],
        "auto": "patch 15 mtp.* tensors -> convert --mtp -> Q4_0 -> swap into the active MTP head and set drafting.mtp_head.",
        "owner": "Run the draft-acceptance check before you keep the new head; roll back if it is worse."},
    "vision_4b": {
        "active": "models/mmproj-Qwen3.5-4B-Q8_0.gguf", "kind": "mmproj",
        "config": [],
        "auto": "patch 6 merger.* tensors -> convert --mmproj f16 -> Q8_0 (or f16) -> swap into the active projector file.",
        "owner": "No live entry passes --mmproj; the new projector takes effect at the next server start. Ask one image question."},
    "sidecar_9b": {
        "active": "models/Ornith-1.5-9B-lora.gguf", "kind": "lora",
        "config": [("config/ornith.json", "lora")],
        "auto": ("convert_lora_to_gguf.py on the adapter -> swap into the active Ornith LoRA adapter file and set "
                 "the Ornith lora key (llama-server --lora). No merge on this PC."),
        "owner": "The sharded merge stays a manual option. Check Mode B/C memory and the Code benchmark; roll back if worse."},
}


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_bytes(d):
    total = 0
    for p in Path(d).rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def dotted_get(obj, key):
    cur = obj
    for part in str(key).split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def dotted_set(obj, key, value):
    parts = str(key).split(".")
    cur = obj
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value


def resolve(root, rel):
    p = Path(rel)
    return p if p.is_absolute() else (Path(root) / p)


def spec_for(target):
    return dict(TARGET_SPECS.get(target) or {
        "active": "", "kind": "unknown", "config": [],
        "auto": "No auto-merge rule for this target.", "owner": "Run the export by hand."})


def snapshots_root(root):
    return Path(root) / SNAPSHOT_REL


def list_snapshots(root, target=None):
    base = snapshots_root(root)
    out = []
    if not base.is_dir():
        return out
    targets = [target] if target else sorted(p.name for p in base.iterdir() if p.is_dir())
    for tid in targets:
        tdir = base / tid
        if not tdir.is_dir():
            continue
        for d in sorted(tdir.iterdir(), key=lambda x: x.name, reverse=True):
            if not d.is_dir():
                continue
            st = read_json(d / "state.json", {}) or {}
            if not st:
                continue
            out.append({
                "snapshot_id": st.get("snapshot_id") or d.name, "target": tid,
                "kind": st.get("kind") or "", "created": st.get("created"),
                "run_id": st.get("run_id"), "folder": str(d),
                "previously_present": bool(st.get("previously_present")),
                "previous_bytes": st.get("previous_bytes"), "new_bytes": st.get("new_bytes"),
                "previous_sha256": st.get("previous_sha256"), "new_sha256": st.get("new_sha256"),
                "active_rel": st.get("active_rel"), "config": st.get("config") or [],
                "verified": st.get("verified") or [], "note": st.get("note") or "",
                "rolled_back_at": st.get("rolled_back_at"),
            })
    return out


def active_base_hf(root, target):
    """Merged HF folder the next run for this target must train from, if an active merge exists."""
    amap = read_json(snapshots_root(root) / "active.json", {}) or {}
    entry = amap.get(target) if isinstance(amap, dict) else None
    if not isinstance(entry, dict):
        return None
    merged = entry.get("merged_base_hf")
    if not merged:
        return None
    p = Path(str(merged))
    if p.is_dir() and (p / "config.json").is_file() and any(p.glob("*.safetensors")):
        return str(p)
    return None


def _valid_merged_base_dir(merged_base_dir):
    """Return (ok, reason) for the merged HF folder that the next run trains from."""
    if not merged_base_dir or not str(merged_base_dir).strip():
        return False, "the exporter returned no merged HF folder (merged_dir is empty)"
    q = Path(str(merged_base_dir))
    if not q.is_dir():
        return False, f"the merged HF folder does not exist: {q}"
    if not (q / "config.json").is_file():
        return False, f"the merged HF folder has no config.json: {q}"
    if not any(q.glob("*.safetensors")):
        return False, f"the merged HF folder has no *.safetensors file: {q}"
    return True, ""


def create_pre_merge_snapshot(root, target, run_id="", note="", errors=None):
    """Copy the active model file and config lines BEFORE the exporter merges/trains, so a backup
    exists before the merge. Returns the snapshot folder (state.json written) or None.

    The 400 GB cap is checked BEFORE the copy (old auto-merge snapshots are rotated first).
    On failure None is returned and the reason is appended to errors when given."""
    root = Path(root)
    sp = spec_for(target)
    if not sp.get("active"):
        if errors is not None:
            errors.append(f"no active file rule for target {target}")
        return None
    active = resolve(root, sp["active"])
    prev_present = active.is_file()
    prev_sha = None
    old_bytes = active.stat().st_size if prev_present else 0
    backups_dir = root / "backups"
    total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
    if total + old_bytes > MAX_BACKUPS_BYTES:
        rotate_snapshots(root, target=target, family="model", keep=KEEP_SNAPSHOTS_PER_TARGET,
                         max_bytes=MAX_BACKUPS_BYTES, reserve_bytes=old_bytes)
        total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
    if total + old_bytes > MAX_BACKUPS_BYTES:
        if errors is not None:
            errors.append(f"snapshot would take backups over the 400 GB cap ({total + old_bytes} bytes)")
        return None
    cfg_changes = []
    for rel, key in sp.get("config") or []:
        cpath = resolve(root, rel)
        data = read_json(cpath, {}) or {}
        old = dotted_get(data, key)
        existed = True
        cur = data
        for part in str(key).split("."):
            if not isinstance(cur, dict) or part not in cur:
                existed = False
                break
            cur = cur[part]
        cfg_changes.append({"file": rel, "key": key, "old": old, "new": sp["active"], "existed": existed})
    base_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + (str(run_id)[-6:] or "manual") + "-premerge"
    snap_dir = snapshots_root(root) / target / base_id
    n = 1
    while snap_dir.exists():
        n += 1
        snap_dir = snapshots_root(root) / target / f"{base_id}-{n}"
    try:
        snap_dir.mkdir(parents=True, exist_ok=False)
        (snap_dir / "previous").mkdir(parents=True, exist_ok=True)
        (snap_dir / "config").mkdir(parents=True, exist_ok=True)
        if prev_present:
            shutil.copy2(active, snap_dir / "previous" / active.name)
            prev_sha = sha256_file(snap_dir / "previous" / active.name)
            if prev_sha != sha256_file(active):
                shutil.rmtree(snap_dir, ignore_errors=True)
                if errors is not None:
                    errors.append("pre-merge snapshot copy check failed (SHA-256 mismatch)")
                return None
        for c in cfg_changes:
            cpath = resolve(root, c["file"])
            if cpath.is_file():
                shutil.copy2(cpath, snap_dir / "config" / c["file"].replace("/", "__"))
    except OSError as e:
        shutil.rmtree(snap_dir, ignore_errors=True)
        if errors is not None:
            errors.append(f"could not write the pre-merge snapshot: {type(e).__name__}: {e}")
        return None
    state = {
        "format": "bubba-auto-merge-snapshot-v1", "snapshot_id": snap_dir.name, "target": target,
        "kind": sp.get("kind"), "created": now_iso(), "run_id": run_id or "",
        "active_rel": sp["active"], "active_path": str(active),
        "previously_present": prev_present, "previous_bytes": old_bytes,
        "previous_sha256": prev_sha, "previous_file": ("previous/" + active.name) if prev_present else "",
        "new_bytes": None, "new_sha256": None, "pre_merge": True,
        "verified": [], "config": cfg_changes, "note": note or sp.get("owner", ""),
        "rolled_back_at": None,
    }
    atomic_json(snap_dir / "state.json", state)
    return snap_dir


def models_state(root, cfg=None):
    """Current merged file per target plus snapshot history (no file hashing here)."""
    root = Path(root)
    specs = {}
    cfg = cfg if isinstance(cfg, dict) else {}
    for tid, sp in TARGET_SPECS.items():
        active = resolve(root, sp["active"])
        item = {
            "id": tid, "title": ((cfg.get("targets") or {}).get(tid) or {}).get("title") or tid,
            "kind": sp.get("kind"), "active_rel": sp.get("active") or "",
            "active_path": str(active), "active_present": active.is_file(),
            "active_bytes": active.stat().st_size if active.is_file() else None,
            "auto": sp.get("auto") or "", "owner": sp.get("owner") or "",
            "needs_embedder_switch": sp.get("kind") == "embedder",
            "takes_effect_next_start": sp.get("kind") in ("reranker", "mmproj", "lora"),
            "snapshots": list_snapshots(root, tid),
        }
        specs[tid] = item
    pending = None
    for f in snapshots_root(root).glob("*/memory-switch-*.json") if snapshots_root(root).is_dir() else []:
        pj = read_json(f, {}) or {}
        if pj.get("pending") and pj.get("target") == "embedder_06b":
            pending = pj
    return {"ok": True, "time": now_iso(), "targets": specs, "pending_embedder_switch": pending,
            "auto_merge": bool(cfg.get("auto_merge", True)),
            "snapshot_root": str(snapshots_root(root)),
            "rule": ("One active file per part. Each swap snapshots the old file and the config lines into "
                     "backups/auto-merge; backups/main is never deleted; total backups stay under 400 GB.")}


def verify_gguf(path, dump_exe=None, run_dump=True):
    """Check size, GGUF magic and (when available) the gguf-dump header read. Loads no model."""
    path = Path(path)
    checks = []
    if not path.is_file():
        return {"ok": False, "checks": ["file exists"], "error": f"file is missing: {path}"}
    size = path.stat().st_size
    checks.append(f"size={size}")
    if size < 24:
        return {"ok": False, "checks": checks, "error": f"file is too small to be a GGUF: {size} bytes"}
    with open(path, "rb") as f:
        magic = f.read(4)
        f.read(4)
        version = int.from_bytes(f.read(4), "little")
    if magic != b"GGUF":
        return {"ok": False, "checks": checks + ["GGUF magic"], "error": "file header is not GGUF magic"}
    checks.append(f"magic=GGUF version={version}")
    if run_dump and dump_exe and Path(dump_exe).is_file():
        try:
            proc = subprocess.run([str(dump_exe), "--no-tensors", str(path)], capture_output=True, text=True,
                                  timeout=60)
        except Exception as e:
            return {"ok": False, "checks": checks + ["gguf-dump"], "error": f"gguf-dump failed: {e}"}
        text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if proc.returncode != 0:
            return {"ok": False, "checks": checks + ["gguf-dump"],
                    "error": f"gguf-dump header read failed (exit {proc.returncode}): {text.strip()[-300:]}"}
        meta = ""
        m = re.search(r"(\d+)\s+tensors?", text, re.I)
        if m:
            meta = m.group(0)
        checks.append("gguf-dump header read ok" + (f" ({meta})" if meta else ""))
    return {"ok": True, "checks": checks, "error": None}


def _find_dump_exe(root):
    for py in (Path(sys.executable),):
        cand = py.parent / "gguf-dump.exe"
        if cand.is_file():
            return cand
    cand = Path(root) / "tools" / "llama.cpp" / "b13435" / "gguf-dump.exe"
    return cand if cand.is_file() else None


def _snapshot_family(d):
    """model = model swap snapshot (state.json); db = embedder switch snapshot (memory-switch.json)."""
    if (d / "memory-switch.json").is_file():
        return "db"
    if (d / "state.json").is_file():
        return "model"
    return None


def list_rotation_candidates(root, target=None):
    base = snapshots_root(root)
    out = []
    if not base.is_dir():
        return out
    for tdir in sorted(p for p in base.iterdir() if p.is_dir()):
        if target and tdir.name != target:
            continue
        for d in sorted((p for p in tdir.iterdir() if p.is_dir()), key=lambda x: x.name):
            fam = _snapshot_family(d)
            if fam:
                out.append({"target": tdir.name, "family": fam, "name": d.name, "path": d})
    return out


def rotate_snapshots(root, target=None, family=None, keep=KEEP_SNAPSHOTS_PER_TARGET, dry_run=False,
                     max_bytes=None, reserve_bytes=0, protect_paths=None):
    """Rotate auto-merge snapshots: keep the newest `keep` per target and family.

    Same rule as scripts/backup.py: one main backup is never deleted, 5 rotating slots
    stay, and total backups stay under 400 GB. Only folders under
    backups/auto-merge/<target>/ that hold a snapshot are ever candidates;
    backups/main and backups/slotN are never touched. Prints each snapshot it deletes
    (or would delete on a dry run). With max_bytes set, the oldest remaining snapshots
    are dropped until the total plus reserve_bytes fits under the cap.

    protect_paths: snapshot folders that must survive (for example the snapshot made by
    the swap that just finished, because rollback needs it). They are never dropped,
    even when the cap is tight.
    """
    root = Path(root)
    protected = {Path(p).resolve() for p in (protect_paths or [])}

    def is_protected(c):
        return c["path"].resolve() in protected

    cands = list_rotation_candidates(root, target)
    if family:
        cands = [c for c in cands if c["family"] == family]
    groups = {}
    for c in cands:
        groups.setdefault((c["target"], c["family"]), []).append(c)
    drop = []
    for key in sorted(groups):
        items = sorted(groups[key], key=lambda x: x["name"], reverse=True)
        drop.extend(items[keep:])
    drop = [c for c in drop if not is_protected(c)]
    if max_bytes is not None:
        backups_dir = root / "backups"
        total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
        sizes = {c["path"]: dir_bytes(c["path"]) for c in drop}
        est = total - sum(sizes.values())
        if est + reserve_bytes > max_bytes:
            drop_paths = {c["path"] for c in drop}
            left = sorted((c for c in cands if c["path"] not in drop_paths and not is_protected(c)),
                          key=lambda x: x["name"])
            for c in left:
                if est + reserve_bytes <= max_bytes:
                    break
                drop.append(c)
                est -= dir_bytes(c["path"])
    drop = [c for c in drop if not is_protected(c)]
    drop_paths = {c["path"] for c in drop}
    deleted, would = [], []
    for c in sorted(drop, key=lambda x: x["name"]):
        rel = c["path"].relative_to(root).as_posix()
        if dry_run:
            print(f"[rotate dry-run] would delete {rel}", flush=True)
            would.append(rel)
        else:
            shutil.rmtree(c["path"], ignore_errors=True)
            print(f"[rotate] deleted old snapshot {rel}", flush=True)
            deleted.append(rel)
    return {"ok": True, "dry_run": bool(dry_run), "keep": keep, "deleted": deleted,
            "would_delete": would, "kept": len([c for c in cands if c["path"] not in drop_paths]),
            "candidates": len(cands), "protected": [c["path"].relative_to(root).as_posix()
                                                    for c in cands if is_protected(c)]}


def _prune_snapshots(root, target, keep=KEEP_SNAPSHOTS_PER_TARGET):
    res = rotate_snapshots(root, target=target, family="model", keep=keep)
    return [Path(p).name for p in res["deleted"]]


def snapshot_and_swap(root, target, produced, run_id="", note="", extra_state=None, produced_is_final_rel=False,
                      pre_snapshot_dir=None, merged_base_dir=None, require_merged_base=False):
    """Verify produced, snapshot old active + config lines, swap in one step, apply config.

    When pre_snapshot_dir is given (created before the merge by create_pre_merge_snapshot),
    that snapshot is reused and its copy of the old file is checked before the swap.
    merged_base_dir is the merged HF folder the next run must train from: a non-empty but
    invalid folder is refused, and when require_merged_base is true a missing folder is
    refused too, before the active model file is touched.
    Returns (ok, record). On any failure the old file and config stay as they were.
    """
    root = Path(root)
    sp = spec_for(target)
    if not sp.get("active"):
        return False, {"ok": False, "error": f"no active file rule for target {target}"}
    if merged_base_dir:
        mb_ok, mb_why = _valid_merged_base_dir(merged_base_dir)
        if not mb_ok:
            return False, {"ok": False, "stage": "merged_base", "error": mb_why +
                           "; the active model file was not switched"}
    elif require_merged_base:
        return False, {"ok": False, "stage": "merged_base",
                       "error": "no merged HF folder was given; the active model file was not switched"}
    active = resolve(root, sp["active"])
    produced = Path(produced)
    ver = verify_gguf(produced, dump_exe=_find_dump_exe(root), run_dump=not produced_is_final_rel)
    if not ver["ok"]:
        return False, {"ok": False, "error": "GGUF verify failed: " + ver["error"], "verified": ver["checks"],
                       "stage": "verify"}
    # Config old values before the swap.
    cfg_changes = []
    for rel, key in sp.get("config") or []:
        cpath = resolve(root, rel)
        data = read_json(cpath, {}) or {}
        old = dotted_get(data, key)
        existed = True
        cur = data
        for part in str(key).split("."):
            if not isinstance(cur, dict) or part not in cur:
                existed = False
                break
            cur = cur[part]
        # The active file is fixed per part, so the config key always points at it.
        cfg_changes.append({"file": rel, "key": key, "old": old, "new": sp["active"], "existed": existed})
    new_bytes = produced.stat().st_size
    new_sha = sha256_file(produced)
    if pre_snapshot_dir is not None and Path(pre_snapshot_dir).is_dir() and (Path(pre_snapshot_dir) / "state.json").is_file():
        snap_dir = Path(pre_snapshot_dir)
        state = read_json(snap_dir / "state.json", {}) or {}
        snap_id = state.get("snapshot_id") or snap_dir.name
        prev_present = bool(state.get("previously_present"))
        prev_sha = state.get("previous_sha256")
        old_bytes = int(state.get("previous_bytes") or 0)
        if prev_present:
            prev_file = snap_dir / (state.get("previous_file") or "")
            if not prev_file.is_file() or sha256_file(prev_file) != prev_sha:
                return False, {"ok": False, "error": "pre-merge snapshot copy check failed; old model untouched",
                               "stage": "snapshot"}
        state.update({"new_bytes": new_bytes, "new_sha256": new_sha, "verified": ver["checks"],
                      "config": cfg_changes, "note": note or sp.get("owner", ""), "pre_merge": False})
    else:
        snap_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + (str(run_id)[-6:] or "manual")
        snap_dir = snapshots_root(root) / target / snap_id
        base_id = snap_id
        n_same = 1
        while snap_dir.exists():
            # Two snapshots in the same second for the same run id must not collide.
            n_same += 1
            snap_id = f"{base_id}-{n_same}"
            snap_dir = snapshots_root(root) / target / snap_id
        backups_dir = root / "backups"
        old_bytes = active.stat().st_size if active.is_file() else 0
        total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
        if total + old_bytes + new_bytes > MAX_BACKUPS_BYTES:
            # Free space by rotating old auto-merge snapshots (never backups/main or slot folders).
            rotate_snapshots(root, keep=KEEP_SNAPSHOTS_PER_TARGET, max_bytes=MAX_BACKUPS_BYTES,
                             reserve_bytes=old_bytes + new_bytes)
            total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
        if total + old_bytes + new_bytes > MAX_BACKUPS_BYTES:
            return False, {"ok": False, "error": (f"snapshot would take backups over the 400 GB cap "
                                                   f"({total + old_bytes + new_bytes} bytes)")}
        snap_dir.mkdir(parents=True, exist_ok=False)
        (snap_dir / "previous").mkdir(parents=True, exist_ok=True)
        (snap_dir / "config").mkdir(parents=True, exist_ok=True)
        prev_present = active.is_file()
        prev_sha = None
        if prev_present:
            shutil.copy2(active, snap_dir / "previous" / active.name)
            prev_sha = sha256_file(snap_dir / "previous" / active.name)
            if prev_sha != sha256_file(active):
                shutil.rmtree(snap_dir, ignore_errors=True)
                return False, {"ok": False, "error": "snapshot copy check failed; old model untouched"}
        for c in cfg_changes:
            cpath = resolve(root, c["file"])
            if cpath.is_file():
                flat = c["file"].replace("/", "__")
                shutil.copy2(cpath, snap_dir / "config" / flat)
        state = {
            "format": "bubba-auto-merge-snapshot-v1", "snapshot_id": snap_id, "target": target,
            "kind": sp.get("kind"), "created": now_iso(), "run_id": run_id or "",
            "active_rel": sp["active"], "active_path": str(active),
            "previously_present": prev_present, "previous_bytes": old_bytes,
            "previous_sha256": prev_sha, "previous_file": ("previous/" + active.name) if prev_present else "",
            "new_bytes": new_bytes, "new_sha256": new_sha,
            "verified": ver["checks"], "config": cfg_changes, "note": note or sp.get("owner", ""),
            "rolled_back_at": None,
        }
    if merged_base_dir:
        state["merged_base_hf"] = str(merged_base_dir)
    if extra_state:
        state.update(extra_state)
    atomic_json(snap_dir / "state.json", state)

    # Copy to a temp name beside the active file, verify, then swap the name in one step.
    active.parent.mkdir(parents=True, exist_ok=True)
    for stale in active.parent.glob(active.name + ".auto-new-*.tmp"):
        try:
            stale.unlink()
        except OSError:
            pass
    tmp = active.parent / (active.name + f".auto-new-{snap_id}.tmp")
    try:
        shutil.copy2(produced, tmp)
        if sha256_file(tmp) != state["new_sha256"]:
            raise RuntimeError("copied temp file hash does not match the produced file")
        os.replace(tmp, active)
    except Exception as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        state["failed_at"] = str(e)
        atomic_json(snap_dir / "state.json", state)
        return False, {"ok": False, "error": f"swap failed: {type(e).__name__}: {e}",
                       "verified": ver["checks"], "snapshot_id": snap_id, "stage": "swap"}

    # Apply the config changes; on failure restore the old file from the snapshot.
    try:
        for c in cfg_changes:
            cpath = resolve(root, c["file"])
            data = read_json(cpath, {}) or {}
            dotted_set(data, c["key"], c["new"])
            atomic_json(cpath, data)
    except Exception as e:
        try:
            if prev_present:
                shutil.copy2(snap_dir / "previous" / active.name, active)
            else:
                active.unlink(missing_ok=True)
        except Exception:
            pass
        state["failed_at"] = str(e)
        atomic_json(snap_dir / "state.json", state)
        return False, {"ok": False, "error": f"config update failed: {type(e).__name__}: {e}",
                       "verified": ver["checks"], "snapshot_id": snap_id, "stage": "config"}

    state["swapped_at"] = now_iso()
    atomic_json(snap_dir / "state.json", state)
    # Active-model registry for lineage (next run for this part trains from the merged file).
    active_map_path = snapshots_root(root) / "active.json"
    active_map = read_json(active_map_path, {}) or {}
    prev_entry = active_map.get(target) if isinstance(active_map.get(target), dict) else {}
    previous_base = prev_entry.get("merged_base_hf") or None
    state["previous_base_hf"] = previous_base
    atomic_json(snap_dir / "state.json", state)
    active_map[target] = {"active_rel": sp["active"], "snapshot_id": snap_id, "run_id": run_id or "",
                          "updated": now_iso(), "sha256": state["new_sha256"], "bytes": new_bytes,
                          "merged_base_hf": state.get("merged_base_hf"),
                          "previous_base_hf": previous_base}
    atomic_json(active_map_path, active_map)
    # Rotation must never delete the snapshot this swap just made: rollback needs it.
    rot = rotate_snapshots(root, target=target, family="model", keep=KEEP_SNAPSHOTS_PER_TARGET,
                           max_bytes=MAX_BACKUPS_BYTES, protect_paths=[snap_dir])
    removed = [Path(p).name for p in rot["deleted"]]
    return True, {"ok": True, "target": target, "snapshot_id": snap_id, "active_path": str(active),
                  "active_rel": sp["active"], "verified": ver["checks"], "config": cfg_changes,
                  "pruned_old_snapshots": removed, "pruned_deleted": rot["deleted"],
                  "note": sp.get("owner", ""), "error": None,
                  "merged_base_hf": state.get("merged_base_hf"), "previous_base_hf": previous_base}


def rollback(root, target, snapshot_id=None, regenerate=True):
    """Put the previous file and config lines from one snapshot back (same way: temp + one step)."""
    root = Path(root)
    snaps = [s for s in list_snapshots(root, target)]
    if not snaps:
        return {"ok": False, "error": f"no snapshots exist for {target}"}
    if snapshot_id:
        chosen = next((s for s in snaps if s["snapshot_id"] == snapshot_id), None)
        if not chosen:
            return {"ok": False, "error": f"snapshot not found for {target}: {snapshot_id}"}
    else:
        chosen = snaps[0]
    snap_dir = Path(chosen["folder"])
    state = read_json(snap_dir / "state.json", {}) or {}
    active = resolve(root, state.get("active_rel") or chosen.get("active_rel") or "")
    if not str(active):
        return {"ok": False, "error": "snapshot has no active file path"}
    prev_file = snap_dir / (state.get("previous_file") or "")
    if state.get("previously_present") and not prev_file.is_file():
        return {"ok": False, "error": f"previous file in snapshot is missing: {prev_file}"}
    if not state.get("previously_present"):
        # The old state had no active file. A rollback would have to delete the current active file;
        # do not claim success or leave the new file silently in place as if it were restored.
        left_present = active.is_file()
        left_bytes = active.stat().st_size if left_present else 0
        return {"ok": False, "target": target, "snapshot_id": chosen["snapshot_id"], "restored_file": False,
                "left_active_path": str(active), "left_active_present": left_present,
                "left_active_bytes": left_bytes, "configs": state.get("config") or [],
                "error": (f"Rollback failed for {target}: snapshot {chosen['snapshot_id']} was made when no active file "
                          f"existed, so a rollback would have to delete the current active file. Nothing was changed: "
                          f"{active.name} ({left_bytes} bytes) is still the active file at {active}, and the config lines "
                          "are unchanged. Replace it by hand or roll back to a later snapshot that has a previous file.")}
    # Save the current config lines once more so a rollback is not destructive.
    rb_cfg = snap_dir / "rollback-config"
    rb_cfg.mkdir(parents=True, exist_ok=True)
    for c in state.get("config") or []:
        cpath = resolve(root, c["file"])
        if cpath.is_file():
            shutil.copy2(cpath, rb_cfg / c["file"].replace("/", "__"))
    restored_file = False
    try:
        if state.get("previously_present"):
            for stale in active.parent.glob(active.name + ".rollback-*.tmp"):
                try:
                    stale.unlink()
                except OSError:
                    pass
            tmp = active.parent / (active.name + f".rollback-{os.getpid()}.tmp")
            shutil.copy2(prev_file, tmp)
            if sha256_file(tmp) != state.get("previous_sha256"):
                tmp.unlink(missing_ok=True)
                return {"ok": False, "error": "rollback copy check failed; active file untouched"}
            os.replace(tmp, active)
            restored_file = True
        for c in state.get("config") or []:
            cpath = resolve(root, c["file"])
            data = read_json(cpath, {}) or {}
            if c.get("existed") is False:
                parts = str(c["key"]).split(".")
                cur = data
                for part in parts[:-1]:
                    cur = cur.get(part) if isinstance(cur, dict) else None
                if isinstance(cur, dict):
                    cur.pop(parts[-1], None)
            else:
                dotted_set(data, c["key"], c.get("old"))
            atomic_json(cpath, data)
    except Exception as e:
        return {"ok": False, "error": f"rollback failed: {type(e).__name__}: {e}"}
    state["rolled_back_at"] = now_iso()
    state["rollback_file_restored"] = restored_file
    atomic_json(snap_dir / "state.json", state)
    active_map_path = snapshots_root(root) / "active.json"
    amap = read_json(active_map_path, {}) or {}
    amap[target] = {"active_rel": state.get("active_rel"), "snapshot_id": None, "run_id": "",
                    "updated": now_iso(), "rolled_back_from": chosen["snapshot_id"],
                    "merged_base_hf": state.get("previous_base_hf"), "previous_base_hf": None}
    atomic_json(active_map_path, amap)
    regen = regenerate_llama_swap(root) if regenerate else {"ok": True, "skipped": True}
    regen_ok = bool(regen.get("ok", True))
    return {"ok": regen_ok, "target": target, "snapshot_id": chosen["snapshot_id"],
            "restored_file": restored_file, "configs": state.get("config") or [], "regenerate": regen,
            "restored_base_hf": state.get("previous_base_hf"), "restored_merged_base_hf": state.get("merged_base_hf"),
            "error": None if regen_ok else ("file and configs restored, but llama-swap.yaml was not regenerated: "
                                            + str(regen.get("error")))}


def regenerate_llama_swap(root):
    root = Path(root)
    script = root / "scripts" / "phase3_slot_config.py"
    import command_paths as cp
    py = Path(cp.resolve_training_python(root))
    if not script.is_file():
        return {"ok": True, "skipped": True, "reason": "phase3_slot_config.py not in this root"}
    try:
        proc = subprocess.run([str(py), "-B", str(script)], capture_output=True, text=True, cwd=str(root),
                              timeout=120)
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": proc.returncode == 0, "returncode": proc.returncode,
            "error": None if proc.returncode == 0 else ((proc.stderr or proc.stdout or "")[-400:])}


def default_exporter(root, run_dir):
    """Run the real pass 56 export chain for one finished run; returns the produced file path."""
    root = Path(root)
    run_dir = Path(run_dir)
    run = read_json(run_dir / "run.json", {}) or {}
    target = str(run.get("target") or "main_4b")
    cfg = read_json(root / "config" / "finetune.json", {}) or {}
    import command_paths as cp
    py = Path(cp.resolve_training_python(root, cfg))
    etype = str(((cfg.get("targets") or {}).get(target) or {}).get("export", {}).get("type") or "")
    if etype == "chat_gguf":
        script = root / "scripts" / "export_finetune_model.py"
        wrapper = root / "scripts" / "export_trainer_target.py"
        if wrapper.is_file():
            pr = subprocess.run([str(py), "-B", str(wrapper), "--run-dir", str(run_dir), "--plan-only"],
                                capture_output=True, text=True, cwd=str(root), timeout=120)
            plan = {}
            try:
                plan = (json.loads(pr.stdout) or {}).get("plan") or {}
            except Exception:
                plan = {}
        else:
            plan = {}
        name = (Path(str(plan.get("files_planned", [{}])[-1].get("path") or "model"))).stem
        name = name.replace("-Q4_K_M", "").replace("-Q8_0", "")
        mdir = str(cfg.get("models_dir") or "models")
        mpath = Path(mdir)
        if not mpath.is_absolute():
            mpath = root / mpath
        cmd = [str(py), "-B", str(script), "--base", str(run.get("base_hf") or ""),
               "--adapter", str(Path(str(run.get("checkpoints_dir") or "")) / "adapter_final"),
               "--name", name, "--quant", "Q4_K_M",
               "--models-dir", str(mpath),
               "--converter-dir", str(root / "training" / "llama.cpp"),
               "--quantize-exe", str(root / "tools" / "llama.cpp" / "b13435" / "llama-quantize.exe"),
               "--python", str(py)]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(root), timeout=6 * 3600)
        tail = (proc.stdout or "")[-8000:]
        if proc.returncode != 0:
            return {"ok": False, "error": (proc.stderr or proc.stdout or "export failed").strip()[-600:]}
        m = re.search(r'"copied_to":\s*"((?:[^"\\]|\\.)*)"', tail)
        if not m:
            return {"ok": False, "error": "export finished but copied_to was not found in the output"}
        copied = m.group(1).encode("utf-8").decode("unicode_escape").replace("\\\\", "\\")
        mm = re.search(r'"merged_dir":\s*"((?:[^"\\]|\\.)*)"', tail)
        merged = mm.group(1).encode("utf-8").decode("unicode_escape").replace("\\\\", "\\") if mm else ""
        return {"ok": True, "produced": copied, "cleanup": copied, "merged_dir": merged}
    script = root / "scripts" / "export_trainer_target.py"
    proc = subprocess.run([str(py), "-B", str(script), "--run-dir", str(run_dir)], capture_output=True,
                          text=True, cwd=str(root), timeout=6 * 3600)
    rec = read_json(run_dir / "export_record.json", {}) or {}
    if proc.returncode != 0 or not rec.get("ok") or not rec.get("copied_to"):
        msg = rec.get("message") or (proc.stderr or proc.stdout or "export failed").strip()[-600:]
        return {"ok": False, "error": str(msg)[-600:]}
    plan = rec.get("plan") if isinstance(rec.get("plan"), dict) else {}
    merged = plan.get("merged_dir") or plan.get("output") or ""
    if not merged:
        for st in plan.get("steps") or []:
            if isinstance(st, dict) and st.get("kind") == "merge" and st.get("output"):
                merged = st["output"]
                break
    return {"ok": True, "produced": rec["copied_to"], "cleanup": rec["copied_to"], "merged_dir": merged}


def auto_export(root, run_dir, cfg=None, exporter=None, regenerate=True, require_merged_base=None):
    """Auto-export one completed local run, swap the active model, snapshot the old one.

    A pre-merge snapshot failure stops the export before the exporter runs. For every
    target that merges weights, the exporter must return a valid merged HF folder
    (config.json and *.safetensors); otherwise the active file is not switched. The
    lora target (sidecar_9b) keeps the base folder unchanged and is exempt unless
    require_merged_base is passed explicitly.
    Returns a record dict; writes run.json fields auto_export and state on failure.
    """
    root = Path(root)
    run_dir = Path(run_dir)
    cfg = cfg if isinstance(cfg, dict) else (read_json(root / "config" / "finetune.json", {}) or {})
    run = read_json(run_dir / "run.json", {}) or {}
    target = str(run.get("target") or "main_4b")
    sp = spec_for(target)

    def fail(msg, stage="export"):
        rec = {"status": "failed", "stage": stage, "error": str(msg)[-800:], "time": now_iso(),
               "target": target, "snapshot_id": None}
        run["auto_export"] = rec
        run["state"] = "export_failed"
        run["export_error"] = rec["error"]
        run["updated"] = now_iso()
        atomic_json(run_dir / "run.json", run)
        return rec

    if run.get("engine") == "dry_run" or run.get("dry_run"):
        return {"status": "skipped", "reason": "dry run never auto-exports", "time": now_iso(), "target": target}
    if run.get("state") != "completed":
        return {"status": "skipped", "reason": f"run state is {run.get('state')}; only a completed run auto-exports",
                "time": now_iso(), "target": target}
    adapter = Path(str(run.get("checkpoints_dir") or "")) / "adapter_final"
    weight = "projector.safetensors" if target == "vision_4b" else ("mtp_head.safetensors" if target == "mtp_4b" else "adapter_model.safetensors")
    if not ((adapter / "adapter_config.json").is_file() or (adapter / weight).is_file()):
        return fail(f"trained weights are missing: {adapter / weight}", "adapter")
    if not bool(run.get("auto_merge", cfg.get("auto_merge", True))):
        return {"status": "skipped", "reason": "auto-merge is off", "time": now_iso(), "target": target}
    run["auto_export"] = {"status": "running", "time": now_iso(), "target": target}
    atomic_json(run_dir / "run.json", run)
    must_merge = (sp.get("kind") != "lora") if require_merged_base is None else bool(require_merged_base)
    # Snapshot the active model BEFORE the exporter merges/trains, so a backup exists before the merge.
    # If the backup cannot be made, the exporter does not run at all.
    snap_errors = []
    pre_snap = create_pre_merge_snapshot(root, target, run_id=str(run.get("run_id") or run_dir.name),
                                         note=sp.get("owner", ""), errors=snap_errors)
    if pre_snap is None:
        return fail("pre-merge backup snapshot failed (" + ("; ".join(snap_errors) or "copy check failed")
                    + "), so the exporter did not run and the old model is untouched.", "snapshot")
    exp = exporter or (lambda rd: default_exporter(root, rd))
    try:
        res = exp(run_dir)
    except Exception as e:
        if pre_snap is not None:
            shutil.rmtree(pre_snap, ignore_errors=True)
        return fail(f"{type(e).__name__}: {e}", "export")
    if not isinstance(res, dict) or not res.get("ok") or not res.get("produced"):
        if pre_snap is not None:
            shutil.rmtree(pre_snap, ignore_errors=True)
        return fail((res or {}).get("error") if isinstance(res, dict) else "exporter failed", "export")
    produced = Path(str(res["produced"]))
    merged_dir = str(res.get("merged_dir") or "").strip()
    if must_merge:
        mb_ok, mb_why = _valid_merged_base_dir(merged_dir)
        if not mb_ok:
            if pre_snap is not None and Path(pre_snap).is_dir():
                shutil.rmtree(pre_snap, ignore_errors=True)
            return fail("exporter finished but " + mb_why + ". The switch was refused: the active model file was not "
                        "swapped and the base pointer was not changed, so the next run cannot silently train from the "
                        "configured base.", "merged_base")
    ok, sw = snapshot_and_swap(root, target, produced, run_id=str(run.get("run_id") or run_dir.name),
                               note=sp.get("owner", ""), extra_state={"auto_merge": True},
                               pre_snapshot_dir=pre_snap, merged_base_dir=(merged_dir or None),
                               require_merged_base=must_merge)
    if not ok:
        if pre_snap is not None and Path(pre_snap).is_dir():
            st = read_json(Path(pre_snap) / "state.json", {}) or {}
            if not st.get("swapped_at"):
                shutil.rmtree(pre_snap, ignore_errors=True)
        return fail(sw.get("error") or "swap failed", sw.get("stage") or "swap")
    cleanup = res.get("cleanup")
    if cleanup:
        cp = Path(str(cleanup))
        if cp.is_file() and cp.resolve() != Path(sw["active_path"]).resolve():
            try:
                cp.unlink()
            except OSError:
                pass
    regen = regenerate_llama_swap(root) if regenerate else {"ok": True, "skipped": True}
    rec = {"status": "done", "time": now_iso(), "target": target, "snapshot_id": sw["snapshot_id"],
           "active_rel": sw["active_rel"], "active_path": sw["active_path"], "verified": sw["verified"],
           "note": sw["note"], "config": sw["config"], "regenerate": regen,
           "merged_dir": sw.get("merged_base_hf") or merged_dir,
           "merged_base_hf": sw.get("merged_base_hf") or merged_dir or None,
           "merged_base_note": (None if must_merge else "LoRA adapter only; the base folder is unchanged"),
           "previous_base_hf": sw.get("previous_base_hf"),
           "next_run_base_hf": sw.get("merged_base_hf") or merged_dir or run.get("base_hf"),
           "owner_action": sp.get("owner", ""), "error": None}
    run["auto_export"] = rec
    run["state"] = "completed"
    run.pop("export_error", None)
    run["updated"] = now_iso()
    atomic_json(run_dir / "run.json", run)
    return rec


# ---------- embedder switch (gated, backup first, rollback on failed recall) ----------

def _http_json(url, body, timeout=600):
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception as e:
        raise RuntimeError(f"{url}: {e}")


def backup_memory_db(root, snapshot_dir):
    """Consistent SQLite backup of memory/memory.db into snapshot_dir; returns info or raises."""
    root = Path(root)
    db = root / "memory" / "memory.db"
    if not db.is_file():
        raise RuntimeError(f"memory database is missing: {db}")
    snapshot_dir = Path(snapshot_dir)
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    dest = snapshot_dir / "memory.db"
    src = sqlite3.connect(str(db), timeout=30)
    try:
        dst = sqlite3.connect(str(dest))
        try:
            src.backup(dst)
            ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
            facts = dst.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
            chunks = dst.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        finally:
            dst.close()
    finally:
        src.close()
    if str(ok).lower() != "ok":
        raise RuntimeError(f"memory.db backup integrity check failed: {ok}")
    return {"backup_path": str(dest), "backup_sha256": sha256_file(dest), "bytes": dest.stat().st_size,
            "facts": facts, "chunks": chunks, "created": now_iso()}


def format_command(cmd, values):
    """Expand {db}, {backup}, {model}, {snapshot} placeholders in a configured command."""
    parts = [str(x) for x in cmd] if isinstance(cmd, list) else str(cmd).split()
    out = []
    for token in parts:
        for key, val in values.items():
            token = token.replace("{" + key + "}", str(val))
        out.append(token)
    return out


def chunk_manifest(db_path):
    """Cheap per-row fingerprints of chunks: id, sha256(text), vector size (pass 62).

    One row is read at a time; each vector is parsed and dropped at once.
    """
    conn = sqlite3.connect(f"file:{Path(db_path)}?mode=ro", uri=True, timeout=30)
    try:
        out = []
        for cid, text, emb in conn.execute("SELECT id, text, embedding FROM chunks ORDER BY id"):
            t = "" if text is None else str(text)
            size = None
            if emb is not None and emb != "":
                try:
                    v = json.loads(emb)
                    size = len(v) if isinstance(v, list) else None
                except Exception:
                    size = None
            out.append({"id": cid, "text_sha256": hashlib.sha256(t.encode("utf-8")).hexdigest(),
                        "vector_size": size})
        return out
    finally:
        conn.close()


def restore_db_safely(root, snap_dir, backup_path, backup_sha256):
    """Roll back memory.db without losing rows saved during the switch (pass 62).

    Two proven paths on SQLite with WAL:
    - No chunk row was added, changed or deleted since the backup: replace the live
      database with the verified backup copy (pass 61 behaviour), so the file is
      byte-identical to the backup.
    - Any row was added, changed or deleted: restore the old vectors row by row
      inside one BEGIN IMMEDIATE transaction. Rows added or changed during the
      switch are never dropped and are handed back with their id and text.
    Returns (True, summary) or (False, {"error": ...}); never deletes rows.
    """
    root = Path(root)
    live = root / "memory" / "memory.db"
    manifest = read_json(Path(snap_dir) / "memory-manifest.json", None)
    if not isinstance(manifest, list):
        return False, {"error": "memory-manifest.json is missing from the snapshot; live database left unchanged"}
    want = {m["id"]: m for m in manifest}
    current = chunk_manifest(live) if live.is_file() else []
    cur_by_id = {m["id"]: m for m in current}
    added_ids = [cid for cid in cur_by_id if cid not in want]
    changed_ids = [cid for cid in cur_by_id
                   if cid in want and cur_by_id[cid]["text_sha256"] != want[cid]["text_sha256"]]
    missing_ids = [cid for cid in want if cid not in cur_by_id]
    if not added_ids and not changed_ids and not missing_ids:
        # Nothing new can be lost: use the byte-identical backup copy (verified hash).
        for suf in ("", "-wal", "-shm"):
            p = Path(str(live) + suf)
            if p.exists():
                p.unlink()
        shutil.copy2(Path(backup_path), live)
        if sha256_file(live) != backup_sha256:
            raise RuntimeError("restored memory.db hash does not match the backup")
        return True, {"mode": "backup_copy", "restored": len(want), "updated": len(want),
                      "added_kept": [], "changed_kept": [], "missing": 0, "kept_count": 0}
    old = {}
    conn = sqlite3.connect(f"file:{Path(backup_path)}?mode=ro", uri=True, timeout=30)
    try:
        for cid, emb, dim in conn.execute("SELECT id, embedding, dim FROM chunks"):
            old[cid] = (emb, dim)
    finally:
        conn.close()
    added_kept, changed_kept = [], []
    updated = 0
    conn = sqlite3.connect(str(live), timeout=60, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        live_rows = {}
        for cid, text, emb, dim in conn.execute("SELECT id, text, embedding, dim FROM chunks"):
            live_rows[cid] = (text, emb, dim)
        writes = []
        for cid, (text, emb, dim) in live_rows.items():
            t = "" if text is None else str(text)
            if cid not in want:
                added_kept.append({"id": cid, "text": t[:500]})
                continue
            th = hashlib.sha256(t.encode("utf-8")).hexdigest()
            if th != want[cid]["text_sha256"]:
                changed_kept.append({"id": cid, "text": t[:500]})
                continue
            old_row = old.get(cid)
            if old_row is None:
                continue
            if emb != old_row[0] or dim != old_row[1]:
                writes.append((old_row[0], old_row[1], cid))
        for new_emb, new_dim, cid in writes:
            conn.execute("UPDATE chunks SET embedding=?, dim=? WHERE id=?", (new_emb, new_dim, cid))
            updated += 1
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()
    return True, {"mode": "row_update", "restored": len(want) - len(changed_ids) - len(missing_ids),
                  "updated": updated, "added_kept": added_kept, "changed_kept": changed_kept,
                  "missing": len(missing_ids), "kept_count": len(added_kept) + len(changed_kept)}


def kept_rows_message(summary):
    kept = (summary.get("added_kept") or []) + (summary.get("changed_kept") or [])
    if not kept:
        return ""
    parts = [f"id={r['id']} text={str(r.get('text') or '')[:160]!r}" for r in kept]
    return (f"; kept {len(kept)} row(s) saved during the switch (not dropped): " + "; ".join(parts)
            + ". Their vectors may use the new embedder; check or re-embed them with the old embedder.")


def http_answers(port, host="127.0.0.1", timeout=1.5):
    """True when GET /health on the port answers 200."""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def port_listening(port, host="127.0.0.1", timeout=1.0):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def wait_port_closed(port, timeout, poll=0.25):
    end = time.time() + max(0.0, float(timeout))
    while True:
        if not port_listening(port):
            return True
        if time.time() >= end:
            return False
        time.sleep(poll)


def wait_port_answers(port, timeout, poll=0.25):
    end = time.time() + max(0.0, float(timeout))
    while True:
        if http_answers(port):
            return True
        if time.time() >= end:
            return False
        time.sleep(poll)


def _memory_port(root):
    cfg = read_json(Path(root) / "config" / "memory.json", {}) or {}
    return int(((cfg.get("service") or {}).get("port")) or 8084)


def _write_memory_pid(root, entry=None):
    p = Path(root) / "logs" / "bubba-pids.json"
    data = read_json(p, {}) or {}
    if not isinstance(data, dict):
        data = {}
    if entry is None:
        data.pop("memory", None)
    else:
        data["memory"] = entry
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def memory_service_stop(root, port=None):
    """Stop only the Bubba memory service (verified process), not the site or llama-swap."""
    root = Path(root)
    import stop_bubba as sb
    port = int(port or _memory_port(root))
    pids = read_json(root / "logs" / "bubba-pids.json", {}) or {}
    entry = pids.get("memory") if isinstance(pids, dict) else None
    if not sb.port_open(port):
        if entry:
            _write_memory_pid(root, None)
        return {"ok": True, "already_stopped": True, "port": port}
    if isinstance(entry, dict) and entry.get("pid"):
        # Graceful POST /admin/shutdown first; verified taskkill only if the port stays open.
        status = sb.request_service_shutdown("memory", port, entry, log=lambda m: None)
        if sb.wait_ports_closed([port], seconds=20.0):
            _write_memory_pid(root, None)
            return {"ok": True, "stopped": True, "how": "shutdown_post", "http": status, "port": port}
        info = sb.process_info(entry["pid"])
        ok, why = sb.matches_process(info, entry.get("image"), entry.get("script"), entry.get("config"),
                                     created=entry.get("created"))
        if not ok:
            return {"ok": False, "port": port,
                    "error": f"recorded memory service pid {entry['pid']} did not match ({why}); not killed"}
        sb.taskkill_pid(entry["pid"], tree=True)
        if sb.wait_ports_closed([port, 8085, 8086], seconds=15.0):
            _write_memory_pid(root, None)
            return {"ok": True, "stopped": True, "how": "taskkill", "port": port}
        return {"ok": False, "port": port,
                "error": f"memory service pid {entry['pid']} was killed but port {port} is still open"}
    # No recorded pid: verify the listener itself is our memory_service.py before killing it.
    owner = sb.port_owner(port)
    info = sb.process_info(owner) if owner else None
    script = str((root / "scripts" / "memory_service.py").resolve())
    ok = bool(info and not info.get("error") and script.lower() in (info.get("cmd") or "").lower()
              and "python" in (info.get("name") or "").lower())
    if not ok:
        return {"ok": False, "port": port, "owner": owner,
                "error": f"port {port} is open but its owner is not a verified memory_service.py process; stopped nothing"}
    sb.taskkill_pid(owner, tree=True)
    if sb.wait_ports_closed([port, 8085, 8086], seconds=15.0):
        return {"ok": True, "stopped": True, "how": "verified_taskkill", "port": port}
    return {"ok": False, "port": port, "error": f"port {port} is still open after stopping pid {owner}"}


def memory_service_start(root, port=None):
    """Start only the Bubba memory service (detached), record its pid for Stop-Bubba."""
    root = Path(root)
    port = int(port or _memory_port(root))
    if port_listening(port):
        if http_answers(port):
            return {"ok": True, "already_running": True, "port": port}
        return {"ok": False, "port": port,
                "error": f"port {port} is already in use by something that does not answer /health; not started"}
    script = (root / "scripts" / "memory_service.py").resolve()
    cfgp = (root / "config" / "memory.json").resolve()
    if not script.is_file() or not cfgp.is_file():
        return {"ok": False, "error": f"memory service files are missing: {script} / {cfgp}"}
    import command_paths as cp
    py = Path(cp.resolve_training_python(root))
    log_path = root / "logs" / "bubba-memory.stdout.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logf = open(log_path, "a", encoding="utf-8", errors="replace")
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen([str(py), "-B", str(script), "--config", str(cfgp)], cwd=str(root),
                                stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    finally:
        logf.close()
    import process_time as tc
    _write_memory_pid(root, {"pid": proc.pid, "port": port, "log": str(log_path),
                             "image": str(py), "script": str(script), "config": str(cfgp),
                             "created": tc.process_creation_time(proc.pid)})
    return {"ok": True, "started": True, "pid": proc.pid, "port": port}


def switch_embedder(root, cfg=None, reembed_fn=None, recall_fn=None, regenerate=True):
    """Owner-gated embedder switch (pass 58; service restart and row-safe rollback in pass 62).

    Order:
      1. verify the new embedder file, back up memory.db and write per-row fingerprints
      2. set models.embed.path to the new file
      3. stop only the memory service and wait for its port to close
      4. re-embed every chunk (reembed_memory.py on a free port)
      5. start the memory service again and wait until the port answers /health
      6. run the recall check against the restarted service

    Any failure rolls back: embed path, memory.db (row-safe; rows saved during the
    switch are never dropped and are handed back with their text) and the memory
    service (started again only if it was running before the switch).
    """
    root = Path(root)
    cfg = cfg if isinstance(cfg, dict) else (read_json(root / "config" / "finetune.json", {}) or {})
    sp = spec_for("embedder_06b")
    new_path = resolve(root, sp["active"])
    if not new_path.is_file():
        return {"ok": False, "error": f"no active embedder file: {new_path}", "rolled_back": False}
    ver = verify_gguf(new_path, dump_exe=_find_dump_exe(root), run_dump=True)
    if not ver["ok"]:
        return {"ok": False, "error": "embedder file check failed: " + ver["error"], "rolled_back": False}
    mem_cfg_path = resolve(root, "config/memory.json")
    mem_cfg = read_json(mem_cfg_path, {}) or {}
    old_embed = dotted_get(mem_cfg, "models.embed.path")
    live_db = root / "memory" / "memory.db"
    base_id = "db-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    snap_id = base_id
    snap_dir = snapshots_root(root) / "embedder_06b" / snap_id
    n_same = 1
    while snap_dir.exists():
        n_same += 1
        snap_id = f"{base_id}-{n_same}"
        snap_dir = snapshots_root(root) / "embedder_06b" / snap_id
    backups_dir = root / "backups"
    db_bytes = live_db.stat().st_size if live_db.is_file() else 0
    total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
    if total + db_bytes > MAX_BACKUPS_BYTES:
        rotate_snapshots(root, target="embedder_06b", keep=KEEP_SNAPSHOTS_PER_TARGET,
                         max_bytes=MAX_BACKUPS_BYTES, reserve_bytes=db_bytes)
        total = dir_bytes(backups_dir) if backups_dir.is_dir() else 0
    if total + db_bytes > MAX_BACKUPS_BYTES:
        return {"ok": False, "rolled_back": False, "backup_done": False,
                "error": f"memory.db backup would take backups over the 400 GB cap ({total + db_bytes} bytes)"}
    # Step 1: backup first. Nothing changes if this fails.
    try:
        db = backup_memory_db(root, snap_dir)
    except Exception as e:
        shutil.rmtree(snap_dir, ignore_errors=True)
        return {"ok": False, "error": f"memory.db backup failed, nothing changed: {e}", "rolled_back": False,
                "backup_done": False}
    try:
        manifest = chunk_manifest(db["backup_path"])
        atomic_json(snap_dir / "memory-manifest.json", manifest)
    except Exception as e:
        shutil.rmtree(snap_dir, ignore_errors=True)
        return {"ok": False, "error": f"memory.db row fingerprints failed, nothing changed: {e}",
                "rolled_back": False, "backup_done": False}
    svc_port = int(cfg.get("memory_service_port") or _memory_port(root))
    stop_cmd = cfg.get("memory_service_stop_command")
    start_cmd = cfg.get("memory_service_start_command")
    svc_configured = bool(stop_cmd and start_cmd)
    was_running = http_answers(svc_port) if svc_configured else False
    stop_timeout = float(cfg.get("memory_service_stop_timeout_s") or 60)
    start_timeout = float(cfg.get("memory_service_start_timeout_s") or 180)
    service = {"configured": svc_configured, "port": svc_port, "was_running": was_running,
               "stopped": False, "started": False}
    state = {
        "format": "bubba-memory-switch-v1", "snapshot_id": snap_id, "target": "embedder_06b",
        "created": now_iso(), "pending": True, "kind": "embedder_switch", "db_backup": db,
        "rows_at_backup": len(manifest), "manifest": "memory-manifest.json",
        "old_embed_path": old_embed, "new_embed_path": sp["active"],
        "active_rel": sp["active"], "service": service,
        "config": [{"file": "config/memory.json", "key": "models.embed.path",
                    "old": old_embed, "new": sp["active"]}],
        "rolled_back": False,
    }
    atomic_json(snap_dir / "memory-switch.json", state)
    # A new snapshot was made: rotate old embedder db- snapshots now (newest 5 stay, backups/main never touched).
    try:
        rot = rotate_snapshots(root, target="embedder_06b", family="db", keep=KEEP_SNAPSHOTS_PER_TARGET,
                               max_bytes=MAX_BACKUPS_BYTES)
        if rot.get("deleted"):
            state["rotated_out"] = rot["deleted"]
            atomic_json(snap_dir / "memory-switch.json", state)
    except Exception as e:
        state["rotation_note"] = f"rotation failed: {e}"

    def run_service_cmd(label, cmd, timeout=180):
        import command_paths as cp
        parts = format_command(cp.resolve_command(root, cmd, cfg), {"snapshot": snap_dir, "model": new_path, "db": live_db,
                                     "backup": db["backup_path"]})
        try:
            proc = subprocess.run(parts, capture_output=True, text=True, cwd=str(root), timeout=timeout)
        except Exception as e:
            raise RuntimeError(f"{label} command failed: {type(e).__name__}: {e}")
        tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-400:]
        if proc.returncode != 0:
            raise RuntimeError(f"{label} command exit {proc.returncode}: {tail}")
        return proc

    def restore_service():
        """Put the memory service back to its state before the switch (running or stopped)."""
        if not svc_configured:
            return {"ok": True, "skipped": True,
                    "reason": "memory service stop/start commands are not configured"}
        try:
            if not was_running:
                if port_listening(svc_port):
                    run_service_cmd("memory service stop", stop_cmd)
                    if not wait_port_closed(svc_port, stop_timeout):
                        return {"ok": False,
                                "error": f"port {svc_port} is still open after the rollback stop"}
                return {"ok": True, "left_stopped": True}
            if http_answers(svc_port):
                return {"ok": True, "already_running": True}
            if port_listening(svc_port):
                run_service_cmd("memory service stop", stop_cmd)
                if not wait_port_closed(svc_port, stop_timeout):
                    return {"ok": False, "error": f"port {svc_port} is still open after the rollback stop"}
            run_service_cmd("memory service start", start_cmd)
            if not wait_port_answers(svc_port, start_timeout):
                return {"ok": False, "error": (f"memory service did not answer /health on port {svc_port} "
                                               f"within {start_timeout:g}s after rollback start")}
            return {"ok": True, "started": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def undo(reason, stage, restore_db=True):
        info = {"db_restored": False, "kept_rows": [], "db_restore": None}
        try:
            if restore_db:
                ok_r, summary = restore_db_safely(root, snap_dir, db["backup_path"], db["backup_sha256"])
                info["db_restore"] = summary
                if ok_r:
                    info["db_restored"] = True
                    info["kept_rows"] = (summary.get("added_kept") or []) + (summary.get("changed_kept") or [])
                else:
                    state["rollback_error"] = "row-safe restore failed: " + str(summary.get("error"))
            cfg_now = read_json(mem_cfg_path, {}) or {}
            dotted_set(cfg_now, "models.embed.path", old_embed)
            atomic_json(mem_cfg_path, cfg_now)
        except Exception as e:
            state["rollback_error"] = f"{type(e).__name__}: {e}"
        svc_res = restore_service()
        info["service_restore"] = svc_res
        if not svc_res.get("ok"):
            state["service_restore_error"] = svc_res.get("error")
        full_reason = reason + kept_rows_message(info["db_restore"] or {})
        state.update({"pending": False, "rolled_back": True, "rolled_back_at": now_iso(),
                      "rollback_stage": stage, "error": full_reason, "db_restored": info["db_restored"],
                      "kept_rows": info["kept_rows"], "db_restore": info["db_restore"],
                      "service_restore": svc_res})
        atomic_json(snap_dir / "memory-switch.json", state)
        if regenerate:
            regenerate_llama_swap(root)
        return {"ok": False, "error": full_reason, "rolled_back": True, "stage": stage,
                "snapshot_id": snap_id, "backup": db, "embed_path": old_embed,
                "db_restored": info["db_restored"], "kept_rows": info["kept_rows"],
                "db_restore": info["db_restore"], "service_restore": svc_res}

    # Step 2: set the embedder path (snapshot of the old config file is kept in the snapshot).
    (snap_dir / "config").mkdir(parents=True, exist_ok=True)
    if mem_cfg_path.is_file():
        shutil.copy2(mem_cfg_path, snap_dir / "config" / "config__memory.json")
    dotted_set(mem_cfg, "models.embed.path", sp["active"])
    atomic_json(mem_cfg_path, mem_cfg)

    # Step 3: stop only the memory service (it reads config/memory.json only at start).
    if svc_configured:
        try:
            run_service_cmd("memory service stop", stop_cmd)
            if not wait_port_closed(svc_port, stop_timeout):
                raise RuntimeError(f"memory service did not stop: port {svc_port} is still open after {stop_timeout:g}s")
            service["stopped"] = True
            state["service"] = service
            atomic_json(snap_dir / "memory-switch.json", state)
        except Exception as e:
            return undo(f"stop memory service failed: {e}", "service_stop", restore_db=False)

    # Step 4: re-embed all chunks.
    reembed_committed = False
    try:
        if reembed_fn is None:
            cmd = cfg.get("embedder_reembed_command")
            if not cmd:
                raise RuntimeError("memory re-embed command is not configured (add embedder_reembed_command "
                                   "to config/finetune.json)")
            import command_paths as cp
            parts = format_command(cp.resolve_command(root, cmd, cfg), {"db": live_db,
                                         "backup": db["backup_path"], "model": new_path, "snapshot": snap_dir})
            proc = subprocess.run(parts, capture_output=True, text=True, cwd=str(root), timeout=6 * 3600)
            if proc.returncode != 0:
                tail = None
                try:
                    tail = json.loads((proc.stdout or "").strip().splitlines()[-1])
                except Exception:
                    tail = None
                if isinstance(tail, dict) and tail.get("committed") is True:
                    reembed_committed = True
                raise RuntimeError(f"re-embed command exit {proc.returncode}: "
                                   f"{(proc.stderr or proc.stdout or '').strip()[-400:]}")
            rr = json.loads((proc.stdout or "").strip().splitlines()[-1])
        else:
            rr = reembed_fn(root, snap_dir, db)
    except Exception as e:
        return undo(f"re-embed failed: {e}", "reembed", restore_db=reembed_committed)
    if not isinstance(rr, dict) or not rr.get("ok", False):
        return undo(f"re-embed failed: {(rr or {}).get('error') if isinstance(rr, dict) else 'bad result'}",
                    "reembed", restore_db=bool(isinstance(rr, dict) and rr.get("committed") is True))
    if rr.get("dim") not in (None, 1024) or int(rr.get("dim") or 1024) != 1024:
        return undo(f"re-embed changed the vector size: dim={rr.get('dim')} (must stay 1024)", "reembed")
    if rr.get("rows") is not None and int(rr.get("rows")) != int(db["chunks"]):
        return undo(f"re-embed row count mismatch: {rr.get('rows')} rows for {db['chunks']} chunks", "reembed")

    # Step 5: start the memory service again and wait until its port answers /health.
    if svc_configured:
        try:
            if port_listening(svc_port):
                raise RuntimeError(f"port {svc_port} is still in use before the memory service start")
            run_service_cmd("memory service start", start_cmd)
            if not wait_port_answers(svc_port, start_timeout):
                raise RuntimeError(f"memory service did not answer /health on port {svc_port} within {start_timeout:g}s after start")
            service["started"] = True
            state["service"] = service
            atomic_json(snap_dir / "memory-switch.json", state)
        except Exception as e:
            return undo(f"memory service start failed: {e}", "service_start", restore_db=True)

    # Step 6: recall check (now against the restarted service in the new embedder). A failed check rolls back.
    try:
        if recall_fn is None:
            cmd = cfg.get("embedder_recall_command")
            if not cmd:
                raise RuntimeError("recall check command is not configured (add embedder_recall_command "
                                   "to config/finetune.json)")
            import command_paths as cp
            parts = format_command(cp.resolve_command(root, cmd, cfg), {"db": live_db,
                                         "backup": db["backup_path"], "model": new_path, "snapshot": snap_dir})
            proc = subprocess.run(parts, capture_output=True, text=True, cwd=str(root), timeout=3600)
            if proc.returncode != 0:
                raise RuntimeError(f"recall command exit {proc.returncode}: "
                                   f"{(proc.stderr or proc.stdout or '').strip()[-400:]}")
            rc = json.loads((proc.stdout or "").strip().splitlines()[-1])
        else:
            rc = recall_fn(root, snap_dir, db)
    except Exception as e:
        return undo(f"recall check failed: {e}", "recall")
    if not isinstance(rc, dict) or not rc.get("ok", False):
        return undo(f"recall check failed: {(rc or {}).get('error') if isinstance(rc, dict) else 'bad result'}", "recall")
    state.update({"pending": False, "done_at": now_iso(), "reembed": rr, "recall": rc,
                  "service": service})
    atomic_json(snap_dir / "memory-switch.json", state)
    if regenerate:
        regenerate_llama_swap(root)
    return {"ok": True, "snapshot_id": snap_id, "backup": db, "embed_path": sp["active"],
            "reembed": rr, "recall": rc, "rolled_back": False, "error": None,
            "service": service, "rotated_out": state.get("rotated_out", [])}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Auto-merge helpers: snapshot rotation dry-run and memory service stop/start.")
    ap.add_argument("--rotate-dry-run", action="store_true",
                    help="show which old snapshots rotation would delete; deletes nothing")
    ap.add_argument("--memory-service-stop", action="store_true", help="stop only the Bubba memory service")
    ap.add_argument("--memory-service-start", action="store_true", help="start only the Bubba memory service")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--port", type=int, default=None)
    args = ap.parse_args(argv)
    if args.rotate_dry_run:
        res = rotate_snapshots(args.root, dry_run=True)
        print(json.dumps(res, indent=2))
        return 0
    if args.memory_service_stop:
        res = memory_service_stop(args.root, args.port)
        print(json.dumps(res))
        return 0 if res.get("ok") else 1
    if args.memory_service_start:
        res = memory_service_start(args.root, args.port)
        print(json.dumps(res))
        return 0 if res.get("ok") else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
