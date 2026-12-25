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
import hashlib
import json
import os
import re
import shutil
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
                  "re-embeds every chunk (scripts/reembed_memory.py), runs the recall check "
                  "(scripts/recall_check.py) and rolls everything back on any failure. Stop the server and other "
                  "GPU jobs first; the backup lands in backups/auto-merge/embedder_06b/db-<stamp>/memory.db.")},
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


def _prune_snapshots(root, target, keep=KEEP_SNAPSHOTS_PER_TARGET):
    base = snapshots_root(root) / target
    if not base.is_dir():
        return []
    dirs = sorted([d for d in base.iterdir() if d.is_dir() and (d / "state.json").is_file()],
                  key=lambda x: x.name, reverse=True)
    removed = []
    for d in dirs[keep:]:
        # Never touch backups/main: only folders under backups/auto-merge/<target>.
        shutil.rmtree(d, ignore_errors=True)
        removed.append(d.name)
    return removed


def snapshot_and_swap(root, target, produced, run_id="", note="", extra_state=None, produced_is_final_rel=False):
    """Verify produced, snapshot old active + config lines, swap in one step, apply config.

    Returns (ok, record). On any failure the old file and config stay as they were.
    """
    root = Path(root)
    sp = spec_for(target)
    if not sp.get("active"):
        return False, {"ok": False, "error": f"no active file rule for target {target}"}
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
    new_bytes = produced.stat().st_size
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
        "new_bytes": new_bytes, "new_sha256": sha256_file(produced),
        "verified": ver["checks"], "config": cfg_changes, "note": note or sp.get("owner", ""),
        "rolled_back_at": None,
    }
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
    active_map[target] = {"active_rel": sp["active"], "snapshot_id": snap_id, "run_id": run_id or "",
                          "updated": now_iso(), "sha256": state["new_sha256"], "bytes": new_bytes}
    atomic_json(active_map_path, active_map)
    removed = _prune_snapshots(root, target)
    return True, {"ok": True, "target": target, "snapshot_id": snap_id, "active_path": str(active),
                  "active_rel": sp["active"], "verified": ver["checks"], "config": cfg_changes,
                  "pruned_old_snapshots": removed, "note": sp.get("owner", ""), "error": None}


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
                    "updated": now_iso(), "rolled_back_from": chosen["snapshot_id"]}
    atomic_json(active_map_path, amap)
    regen = regenerate_llama_swap(root) if regenerate else {"ok": True, "skipped": True}
    regen_ok = bool(regen.get("ok", True))
    return {"ok": regen_ok, "target": target, "snapshot_id": chosen["snapshot_id"],
            "restored_file": restored_file, "configs": state.get("config") or [], "regenerate": regen,
            "error": None if regen_ok else ("file and configs restored, but llama-swap.yaml was not regenerated: "
                                            + str(regen.get("error")))}


def regenerate_llama_swap(root):
    root = Path(root)
    script = root / "scripts" / "phase3_slot_config.py"
    py = Path(sys.executable)
    if (root / "config" / "finetune.json").is_file():
        cmd0 = (read_json(root / "config" / "finetune.json", {}) or {}).get("local_trainer_command")
        if isinstance(cmd0, list) and cmd0:
            py = Path(str(cmd0[0]))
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
    py = Path(sys.executable)
    cmd0 = cfg.get("local_trainer_command")
    if isinstance(cmd0, list) and cmd0:
        py = Path(str(cmd0[0]))
    elif isinstance(cmd0, str) and cmd0.strip():
        py = Path(cmd0.strip().split()[0].strip('"'))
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
        cmd = [str(py), "-B", str(script), "--base", str(run.get("base_hf") or ""),
               "--adapter", str(Path(str(run.get("checkpoints_dir") or "")) / "adapter_final"),
               "--name", name, "--quant", "Q4_K_M",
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
        return {"ok": True, "produced": copied, "cleanup": copied}
    script = root / "scripts" / "export_trainer_target.py"
    proc = subprocess.run([str(py), "-B", str(script), "--run-dir", str(run_dir)], capture_output=True,
                          text=True, cwd=str(root), timeout=6 * 3600)
    rec = read_json(run_dir / "export_record.json", {}) or {}
    if proc.returncode != 0 or not rec.get("ok") or not rec.get("copied_to"):
        msg = rec.get("message") or (proc.stderr or proc.stdout or "export failed").strip()[-600:]
        return {"ok": False, "error": str(msg)[-600:]}
    return {"ok": True, "produced": rec["copied_to"], "cleanup": rec["copied_to"]}


def auto_export(root, run_dir, cfg=None, exporter=None, regenerate=True):
    """Auto-export one completed local run, swap the active model, snapshot the old one.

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
    exp = exporter or (lambda rd: default_exporter(root, rd))
    try:
        res = exp(run_dir)
    except Exception as e:
        return fail(f"{type(e).__name__}: {e}", "export")
    if not isinstance(res, dict) or not res.get("ok") or not res.get("produced"):
        return fail((res or {}).get("error") if isinstance(res, dict) else "exporter failed", "export")
    produced = Path(str(res["produced"]))
    ok, sw = snapshot_and_swap(root, target, produced, run_id=str(run.get("run_id") or run_dir.name),
                               note=sp.get("owner", ""), extra_state={"auto_merge": True})
    if not ok:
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


def switch_embedder(root, cfg=None, reembed_fn=None, recall_fn=None, regenerate=True):
    """Owner-gated embedder switch: backup memory.db first, set embed path, re-embed, recall check.

    A missing backup or a failed re-embed/recall check restores the old memory.db and embed path.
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
    snap_id = "db-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    snap_dir = snapshots_root(root) / "embedder_06b" / snap_id
    # Step 1: backup first. Nothing changes if this fails.
    try:
        db = backup_memory_db(root, snap_dir)
    except Exception as e:
        shutil.rmtree(snap_dir, ignore_errors=True)
        return {"ok": False, "error": f"memory.db backup failed, nothing changed: {e}", "rolled_back": False,
                "backup_done": False}
    state = {
        "format": "bubba-memory-switch-v1", "snapshot_id": snap_id, "target": "embedder_06b",
        "created": now_iso(), "pending": True, "kind": "embedder_switch", "db_backup": db,
        "old_embed_path": old_embed, "new_embed_path": sp["active"],
        "active_rel": sp["active"], "config": [{"file": "config/memory.json", "key": "models.embed.path",
                                                "old": old_embed, "new": sp["active"]}],
        "rolled_back": False,
    }
    atomic_json(snap_dir / "memory-switch.json", state)
    # Step 2: set the embedder path (snapshot of the old config file is kept in the snapshot).
    (snap_dir / "config").mkdir(parents=True, exist_ok=True)
    if mem_cfg_path.is_file():
        shutil.copy2(mem_cfg_path, snap_dir / "config" / "config__memory.json")
    dotted_set(mem_cfg, "models.embed.path", sp["active"])
    atomic_json(mem_cfg_path, mem_cfg)

    def undo(reason, stage, restore_db=True):
        # Roll back the embed path. memory.db is restored only when the re-embed committed new vectors
        # (restore_db True); a re-embed that failed before its transaction leaves the live database -
        # including any row written since the backup and its -wal file - untouched.
        try:
            live = root / "memory" / "memory.db"
            if restore_db:
                for suf in ("", "-wal", "-shm"):
                    p = Path(str(live) + suf)
                    if p.exists():
                        p.unlink()
                shutil.copy2(Path(db["backup_path"]), live)
                if sha256_file(live) != db["backup_sha256"]:
                    raise RuntimeError("restored memory.db hash does not match the backup")
            state["db_restored"] = bool(restore_db)
            cfg_now = read_json(mem_cfg_path, {}) or {}
            dotted_set(cfg_now, "models.embed.path", old_embed)
            atomic_json(mem_cfg_path, cfg_now)
        except Exception as e:
            state["rollback_error"] = str(e)
        state.update({"pending": False, "rolled_back": True, "rolled_back_at": now_iso(),
                      "rollback_stage": stage, "error": reason})
        atomic_json(snap_dir / "memory-switch.json", state)
        if regenerate:
            regenerate_llama_swap(root)
        return {"ok": False, "error": reason, "rolled_back": True, "stage": stage,
                "snapshot_id": snap_id, "backup": db, "embed_path": old_embed}

    # Step 3: re-embed all chunks.
    reembed_committed = False
    try:
        if reembed_fn is None:
            cmd = cfg.get("embedder_reembed_command")
            if not cmd:
                raise RuntimeError("memory re-embed command is not configured (add embedder_reembed_command "
                                   "to config/finetune.json)")
            parts = format_command(cmd, {"db": root / "memory" / "memory.db",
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

    # Step 4: recall check. A failed recall check rolls back.
    try:
        if recall_fn is None:
            cmd = cfg.get("embedder_recall_command")
            if not cmd:
                raise RuntimeError("recall check command is not configured (add embedder_recall_command "
                                   "to config/finetune.json)")
            parts = format_command(cmd, {"db": root / "memory" / "memory.db",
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
    state.update({"pending": False, "done_at": now_iso(), "reembed": rr, "recall": rc})
    atomic_json(snap_dir / "memory-switch.json", state)
    if regenerate:
        regenerate_llama_swap(root)
    return {"ok": True, "snapshot_id": snap_id, "backup": db, "embed_path": sp["active"],
            "reembed": rr, "recall": rc, "rolled_back": False, "error": None}
