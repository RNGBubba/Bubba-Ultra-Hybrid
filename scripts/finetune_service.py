#!/usr/bin/env python3
"""Fine-tuner service for the BubbaAI local website.

Responsibilities:
  - detect GPU and RAM on Windows and Linux (nvidia-smi, ctypes or /proc/meminfo)
  - scan base model files (.gguf) and saved datasets; load a dataset from text
  - validate settings against the model and the 4k..256k context range
  - create runs on disk under the website data folder (never overwrite a run)
  - start, pause, stop and resume a worker process (scripts/finetune_worker.py)
  - list saved runs, progress and checkpoints for the Fine-tuner tab

The built-in dry-run engine writes real run records, progress, events and text
checkpoints without loading any model or touching the GPU. A local engine can
be configured in config/finetune.json for a real trainer and GPU.
"""
import ctypes
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import auto_merge as am  # noqa: E402
import trainer_common as tc  # noqa: E402

CONTEXT_MIN = 4096
CONTEXT_MAX = 262144
DATASET_SUFFIXES = (".txt", ".md", ".jsonl", ".json")
MAX_DATASET_BYTES = 50 * 1024 * 1024
RUN_ID_RE = re.compile(r"^ft-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
RUN_FILE = "run.json"


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def browse_drives():
    """Existing local drive roots for a folder picker. Works on Windows and Linux."""
    if os.name == "nt":
        return [f"{letter}:/" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if Path(letter + ":/").exists()]
    roots = ["/"]
    for extra in ("/mnt", "/media", "/home"):
        try:
            if Path(extra).is_dir() and extra not in roots:
                roots.append(extra)
        except Exception:
            pass
    return roots


def ram_status():
    """Total, available and used system RAM in GB. Windows and Linux."""
    gb = 1024 ** 3
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            ms = MEMORYSTATUSEX()
            ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            total, avail = ms.ullTotalPhys, ms.ullAvailPhys
            source = "windows"
        elif Path("/proc/meminfo").is_file():
            info = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    parts = v.strip().split()
                    if parts and parts[0].isdigit():
                        info[k.strip()] = int(parts[0]) * 1024
            total = info.get("MemTotal", 0)
            avail = info.get("MemAvailable", info.get("MemFree", 0))
            source = "proc_meminfo"
        else:
            page = os.sysconf("SC_PAGE_SIZE")
            total = page * os.sysconf("SC_PHYS_PAGES")
            try:
                avail = page * os.sysconf("SC_AVPHYS_PAGES")
            except Exception:
                avail = 0
            source = "sysconf"
        if total <= 0:
            raise RuntimeError("RAM size reported as 0")
        return {"ok": True, "total_gb": round(total / gb, 2), "avail_gb": round(avail / gb, 2),
                "used_gb": round((total - avail) / gb, 2), "source": source, "error": None}
    except Exception as e:
        return {"ok": False, "total_gb": None, "avail_gb": None, "used_gb": None,
                "source": None, "error": f"{type(e).__name__}: {e}"}


def gpu_status(timeout=4):
    """Read GPU name, memory and use from nvidia-smi. Read-only; loads no model."""
    out = {"ok": False, "name": None, "used_mib": None, "total_mib": None,
           "free_mib": None, "util_pct": None, "error": None}
    exe = shutil.which("nvidia-smi")
    if not exe:
        out["error"] = "nvidia-smi not found"
        return out
    try:
        raw = subprocess.check_output(
            [exe, "--query-gpu=name,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.STDOUT, timeout=timeout).strip().splitlines()[0]
        parts = [p.strip() for p in raw.split(",")]
        out.update({"ok": True, "name": parts[0], "used_mib": int(float(parts[1])),
                    "total_mib": int(float(parts[2])), "free_mib": int(float(parts[2])) - int(float(parts[1])),
                    "util_pct": int(float(parts[3])) if len(parts) > 3 else None})
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes.wintypes as wt
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return False
        try:
            code = wt.DWORD()
            if ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
                return code.value == 259  # STILL_ACTIVE
            return False
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def load_dataset_text(path):
    """Parse a dataset file into examples (strings). Supports txt/md, jsonl, json."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"dataset is not UTF-8 text: {p}")
    suffix = p.suffix.lower()
    examples = []
    if suffix in (".jsonl",):
        for i, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception as e:
                raise ValueError(f"dataset line {i} is not valid JSON: {e}")
            examples.append(_example_text(item, f"line {i}"))
    elif suffix == ".json":
        try:
            data = json.loads(text)
        except Exception as e:
            raise ValueError(f"dataset is not valid JSON: {e}")
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict) and isinstance(data.get("examples"), list):
            items = data["examples"]
        elif isinstance(data, dict) and isinstance(data.get("data"), list):
            items = data["data"]
        elif isinstance(data, dict):
            items = [data]
        else:
            items = [data]
        for i, item in enumerate(items, 1):
            examples.append(_example_text(item, f"item {i}"))
    else:
        blocks = re.split(r"\n\s*\n", text)
        if len(blocks) <= 1:
            blocks = text.splitlines()
        examples = [b.strip() for b in blocks if b and b.strip()]
    examples = [e.strip() for e in examples if isinstance(e, str) and e.strip()]
    if not examples:
        raise ValueError("dataset has no text examples")
    return examples


def _example_text(item, where):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for key in ("text", "content", "document", "input"):
            if isinstance(item.get(key), str) and item.get(key).strip():
                if key == "input" and isinstance(item.get("output"), str):
                    return item["input"].strip() + "\n" + item["output"].strip()
                return item[key]
        if isinstance(item.get("prompt"), str):
            out = item["prompt"].strip()
            for key in ("completion", "response", "output", "answer"):
                if isinstance(item.get(key), str) and item[key].strip():
                    out += "\n" + item[key].strip()
                    break
            if out:
                return out
    raise ValueError(f"dataset {where} has no text or prompt field")


def dataset_summary(path, examples=None):
    p = Path(path)
    data = p.read_bytes() if p.is_file() else b""
    if examples is None:
        examples = load_dataset_text(p)
    chars = sum(len(x) for x in examples)
    return {
        "name": p.name, "path": str(p), "bytes": len(data), "format": p.suffix.lower().lstrip("."),
        "examples_count": len(examples), "characters": chars,
        "estimated_tokens": int(chars / 4) + len(examples) * 4,
        "preview": examples[:3], "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
    }


def settings_defaults(model_bytes=None, context=CONTEXT_MIN, gpu=None):
    size_gb = (model_bytes or 0) / (1024 ** 3)
    if size_gb >= 8:
        rank, lr, steps, every = 32, 0.0001, 160, 20
    elif size_gb >= 4:
        rank, lr, steps, every = 24, 0.00015, 120, 20
    else:
        rank, lr, steps, every = 16, 0.0002, 80, 10
    free_mib = (gpu or {}).get("free_mib") if isinstance(gpu, dict) else None
    need_ram = bool(free_mib is not None and model_bytes and model_bytes > free_mib * 1024 * 1024)
    return {
        "context": int(context),
        "lora_rank": rank,
        "learning_rate": lr,
        "batch_size": 1,
        "grad_accum": 8,
        "target_steps": steps,
        "checkpoint_every": every,
        "seed": 42,
        "ram_budget_pct": 60,
        "needs_ram": need_ram,
    }


class FinetuneService:
    """Stores trainer runs, datasets and worker processes for one website service."""

    def __init__(self, root, data_dir, config_path=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.config_path = Path(config_path) if config_path else (self.root / "config" / "finetune.json")
        cfg = read_json(self.config_path, {}) or {}
        if not isinstance(cfg, dict):
            cfg = {}
        self.runs_dir = self.data_dir / str(cfg.get("runs_subdir") or "finetune/runs")
        self.datasets_dir = self.data_dir / str(cfg.get("datasets_subdir") or "finetune/datasets")
        self.comparisons_dir = self.data_dir / "finetune" / "comparisons"
        models_value = cfg.get("models_dir") or "models"
        mp = Path(str(models_value))
        self.models_dir = mp if mp.is_absolute() else (self.root / mp)
        try:
            cfg_min = int(cfg.get("context_min") or CONTEXT_MIN)
            cfg_max = int(cfg.get("context_max") or CONTEXT_MAX)
        except Exception:
            cfg_min, cfg_max = CONTEXT_MIN, CONTEXT_MAX
        self.context_min = max(CONTEXT_MIN, min(CONTEXT_MAX, cfg_min))
        self.context_max = max(CONTEXT_MIN, min(CONTEXT_MAX, cfg_max))
        if self.context_min > self.context_max:
            self.context_min, self.context_max = CONTEXT_MIN, CONTEXT_MAX
        presets = cfg.get("context_presets") or [4096, 8192, 16384, 32768, 65536, 131072, 262144]
        self.context_presets = sorted({int(x) for x in presets if self.context_min <= int(x) <= self.context_max})
        self.default_context = int(cfg.get("default_context") or CONTEXT_MIN)
        if not (self.context_min <= self.default_context <= self.context_max):
            self.default_context = self.context_min
        self.ram_default_pct = int(cfg.get("ram_budget_default_pct") or 60)
        self.ram_max_pct = min(60, int(cfg.get("ram_budget_max_pct") or 60))
        self.ram_default_pct = min(self.ram_default_pct, self.ram_max_pct)
        self.step_delay_ms = int(cfg.get("dry_run_step_delay_ms") or 45)
        self.max_dataset_bytes = int(cfg.get("max_dataset_bytes") or MAX_DATASET_BYTES)
        import command_paths as cp
        self.cfg = cfg
        self.training_python = cp.resolve_training_python(self.root, cfg)
        self.local_command = cp.resolve_command(self.root, cfg.get("local_trainer_command"), cfg)
        targets_cfg = cfg.get("targets")
        self.targets_cfg = targets_cfg if isinstance(targets_cfg, dict) else {}
        cmds = cfg.get("target_trainer_commands")
        self.target_commands = ({k: cp.resolve_command(self.root, v, cfg)
                                 for k, v in cmds.items()} if isinstance(cmds, dict) else {})
        self.default_target = str(cfg.get("default_target") or "main_4b")
        if self.targets_cfg and self.default_target not in self.targets_cfg:
            self.default_target = next(iter(self.targets_cfg))
        # Folders are created on first save or run so reading options leaves no files behind.
        self._procs = {}
        self.auto_exporter = None  # tests may inject a fake exporter; None uses the real pass 56 chain
        self.auto_export_threads = {}
        self._auto_export_lock = threading.Lock()  # one start decision per completed run
        self._export_lock = threading.Lock()  # one export, switch or rollback at a time

    # ---------- options and system ----------

    def list_models(self):
        found = []
        if self.models_dir.is_dir():
            try:
                for p in sorted(self.models_dir.rglob("*.gguf"), key=lambda x: str(x).lower()):
                    if p.is_file():
                        rel = p.relative_to(self.root).as_posix() if bp.is_inside(p, self.root) else str(p)
                        found.append({"name": p.name, "path": str(p), "shown": rel,
                                      "bytes": p.stat().st_size, "source": "models folder"})
                        if len(found) >= 200:
                            break
            except Exception:
                pass
        return found

    def list_datasets(self):
        found = []
        if self.datasets_dir.is_dir():
            for p in sorted(self.datasets_dir.iterdir(), key=lambda x: x.name.lower()):
                if p.is_file() and p.suffix.lower() in DATASET_SUFFIXES:
                    try:
                        found.append({"name": p.name, "path": str(p), "bytes": p.stat().st_size,
                                      "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
                    except OSError:
                        pass
        return found

    # ---------- targets (one entry per trainable part) ----------

    def _base_folder(self, tcfg):
        rel = str((tcfg or {}).get("base_hf") or "").strip()
        if not rel or bp.is_unc_path(rel):
            return None
        # Pass 142w: one base-path rule shared with the fetcher and first start.
        return tc.resolve_hf_base(self.root, self.cfg, rel)

    def _base_status(self, tcfg):
        """Check the recorded base folder under training/base without loading anything."""
        expected = int((tcfg or {}).get("base_download_bytes") or 0)
        p = self._base_folder(tcfg)
        if p is None or not p.is_dir():
            return {"path": str(p) if p else "", "present": False, "bytes": 0,
                    "expected_bytes": expected, "status": "folder missing"}
        weights = 0
        try:
            for f in p.iterdir():
                if f.is_file() and f.suffix.lower() == ".safetensors":
                    weights += f.stat().st_size
        except OSError:
            pass
        if not (p / "config.json").is_file():
            status, present = "config.json missing", False
        elif weights <= 0:
            status, present = "no safetensors files", False
        elif expected > 0 and weights < int(expected * 0.98):
            status, present = "weights incomplete", False
        else:
            status, present = "present", True
        return {"path": str(p), "present": present, "bytes": weights,
                "expected_bytes": expected, "status": status}

    def _target_context(self, tcfg):
        if not tcfg or tcfg.get("use_global_context"):
            return self.context_min, self.context_max, self.default_context
        try:
            lo = int(tcfg.get("context_min") or 128)
            hi = int(tcfg.get("context_max") or 2048)
        except Exception:
            lo, hi = 128, 2048
        if lo > hi:
            lo, hi = hi, lo
        try:
            default = int(tcfg.get("default_context") or lo)
        except Exception:
            default = lo
        if not (lo <= default <= hi):
            default = lo
        return lo, hi, default

    def resolve_target(self, value):
        if not self.targets_cfg:
            tid = str(value).strip() if value not in (None, "") else "main_4b"
            if tid != "main_4b":
                raise ValueError("only main_4b is set up in this config (no targets map)")
            return "main_4b", {}
        tid = str(value).strip() if value not in (None, "") else self.default_target
        if tid not in self.targets_cfg or not isinstance(self.targets_cfg[tid], dict):
            raise ValueError(f"unknown target: {tid}. Choose one of: {', '.join(self.targets_cfg)}")
        return tid, self.targets_cfg[tid]

    def _training_package_dirs(self):
        """Package folders the worker can see: training Python, <data_root>/python-packages, repo folder."""
        cmd = self.local_command
        py = cmd[0] if isinstance(cmd, list) and cmd else (str(cmd).split()[0].strip('"') if isinstance(cmd, str) and cmd.strip() else "")
        p = Path(str(py)) if py else Path(self.training_python)
        if not p.is_absolute():
            if "/" not in str(py) and "\\" not in str(py):
                found = shutil.which(str(py))
                if found:
                    p = Path(found)
                else:
                    p = self.root / p
            else:
                p = self.root / p
        dirs = []
        if p.name.lower().startswith("python"):
            cands = [p.parent.parent / "Lib" / "site-packages", p.parent / "Lib" / "site-packages"]
            for base in (p.parent.parent, p.parent):
                lib = base / "lib"
                if lib.is_dir():
                    cands.extend(sorted(lib.glob("python*/site-packages")))
                    cands.append(lib / "site-packages")
            for sp in cands:
                if sp.is_dir() and sp not in dirs:
                    dirs.append(sp)
        extra = [self.root / "python-packages"]
        try:
            raw = json.loads((self.root / "config" / "paths.json").read_text(encoding="utf-8"))
            dr = raw.get("data_root") if isinstance(raw, dict) else None
            if dr:
                dp = Path(str(dr))
                if not dp.is_absolute():
                    dp = self.root / dp
                extra.append(dp / "python-packages")
        except Exception:
            pass
        try:
            if bp.DATA_ROOT:
                extra.append(Path(bp.DATA_ROOT) / "python-packages")
        except Exception:
            pass
        for d in extra:
            if d is not None and d.is_dir() and d not in dirs:
                dirs.append(d)
        return dirs

    def _local_engine_blockers(self):
        """Plain reasons the local trainer engine cannot start yet (no imports, no GPU)."""
        if not self.local_command:
            return ["local_trainer_command is not set in config/finetune.json"]
        out = []
        cmd = self.local_command if isinstance(self.local_command, list) else []
        py_raw = str(cmd[0]) if cmd else str(self.training_python or "")
        py_path = Path(py_raw) if py_raw else None
        if py_path is not None and not py_path.is_absolute():
            if "/" not in py_raw and "\\" not in py_raw:
                found = shutil.which(py_raw)
                py_path = Path(found) if found else None
            else:
                py_path = self.root / py_path
        if not py_raw or not _python_file_ok(py_path):
            out.append(f"training Python was not found or does not run: {py_raw or 'not set'}")
        dirs = self._training_package_dirs()
        missing = []
        for mod in ("torch", "transformers", "peft", "bitsandbytes"):
            if not _package_ok(dirs, mod):
                missing.append(mod)
        if missing:
            out.append("training packages are missing: " + ", ".join(missing))
        if self.targets_cfg:
            bases = [self._base_status(t) for t in self.targets_cfg.values() if isinstance(t, dict)]
            if not any(b.get("present") for b in bases):
                out.append("no target base weights are downloaded yet")
        else:
            base = self._base_status({})
            if not base.get("present"):
                out.append("no target base folder is configured")
        return out

    def _require_local_engine_ready(self):
        blockers = self._local_engine_blockers()
        if blockers:
            raise ValueError("Local trainer is not ready: " + "; ".join(blockers)
                             + ". Use the dry run now, or fix these first.")

    def _target_blockers(self, tcfg):
        """Plain reasons a target cannot run yet, from its `requires` list (files only, no import)."""
        out = []
        dirs = self._training_package_dirs()
        for req in (tcfg.get("requires") or []):
            mod = req.get("module") if isinstance(req, dict) else str(req)
            label = (req.get("label") if isinstance(req, dict) else mod) or mod
            if not mod:
                continue
            found = any((d / mod).exists() or (d / (mod + ".py")).exists() for d in dirs)
            if not found:
                out.append(f"{label} is not installed in the training Python")
        return out

    def list_targets(self):
        out = []
        for tid, tcfg in self.targets_cfg.items():
            if not isinstance(tcfg, dict):
                continue
            base = self._base_status(tcfg)
            ctx_min, ctx_max, ctx_default = self._target_context(tcfg)
            command = self.target_commands.get(tid)
            trainer_ready = bool(command) or (tid == "main_4b" and bool(self.local_command))
            placeholder = "not built" in str(tcfg.get("trainer") or "").lower()
            blockers = self._target_blockers(tcfg)
            if placeholder:
                status, local_ready = "trainer not built yet (advanced placeholder)", False
            elif not base["present"]:
                status, local_ready = "weights not downloaded yet", False
            elif blockers:
                status, local_ready = "; ".join(blockers), False
            elif not trainer_ready:
                status, local_ready = "ready for dry run only (no trainer command set)", False
            else:
                status, local_ready = "ready", True
            dry_ready = not blockers
            download_bytes = int(tcfg.get("base_download_bytes") or 0)
            out.append({
                "id": tid, "title": tcfg.get("title") or tid, "kind": tcfg.get("kind") or "causal_lm",
                "base_hf": base["path"], "base_present": base["present"], "base_status": base["status"],
                "base_bytes": base["bytes"], "base_expected_bytes": base["expected_bytes"],
                "base_download_bytes": download_bytes,
                "base_download_gb": round(download_bytes / (1024 ** 3), 2),
                "missing_bytes": max(0, download_bytes - base["bytes"]),
                "base_url": tcfg.get("base_url") or "",
                "method": tcfg.get("method") or "", "method_note": tcfg.get("method_note") or "",
                "runs_on_pc": bool(tcfg.get("runs_on_pc", True)),
                "runs_on_pc_note": tcfg.get("runs_on_pc_note") or "",
                "advanced": bool(tcfg.get("advanced")), "optional": bool(tcfg.get("optional")),
                "dataset_format": tcfg.get("dataset_format") or "text",
                "dataset_hint": tcfg.get("dataset_hint") or "",
                "context_min": ctx_min, "context_max": ctx_max, "default_context": ctx_default,
                "trainer": tcfg.get("trainer") or "", "trainer_ready": trainer_ready,
                "blockers": blockers, "can_start": dry_ready, "can_start_dry_run": dry_ready,
                "can_start_local": bool(local_ready), "status": status,
                "export": dict(tcfg.get("export") or {}),
                "defaults": dict(tcfg.get("defaults") or {}),
            })
        return out

    def effective_base_hf(self, target_id, tcfg=None):
        """Base HF folder for the next run: the merged auto-merge base when one is active, else the config base."""
        tcfg = tcfg if isinstance(tcfg, dict) else (self.targets_cfg.get(target_id) or {})
        configured = self._base_folder(tcfg)
        configured_s = str(configured) if configured else ""
        active = am.active_base_hf(self.root, target_id)
        if active:
            p = Path(active)
            try:
                if p.is_dir() and (p / "config.json").is_file() and any(p.glob("*.safetensors")):
                    return str(p), configured_s, "merged base from the last auto-merge"
            except OSError:
                pass
        return configured_s, configured_s, "configured base"

    def step_time_summary(self):
        """Measured step time from real non-dry runs only; otherwise say plainly none was measured."""
        by_target = {}
        runs = []
        if self.runs_dir.is_dir():
            for d in sorted(self.runs_dir.iterdir(), key=lambda x: x.name, reverse=True):
                if not d.is_dir() or not RUN_ID_RE.match(d.name):
                    continue
                run = read_json(d / RUN_FILE, {}) or {}
                if run.get("engine") == "dry_run" or run.get("dry_run"):
                    continue
                prog = read_json(d / "progress.json", {}) or {}
                sec = prog.get("avg_step_time_s")
                if sec is None:
                    sec = prog.get("last_step_time_s")
                try:
                    sec = float(sec) if sec is not None else None
                except Exception:
                    sec = None
                if sec is None or sec <= 0:
                    continue
                item = {"run_id": d.name, "target": run.get("target") or "main_4b",
                        "seconds_per_step": round(sec, 3), "measured_steps": prog.get("measured_steps"),
                        "session": prog.get("session")}
                runs.append(item)
                by_target.setdefault(item["target"], item)
        if runs:
            latest = runs[0]
            return {"measured": True, "seconds_per_step": latest["seconds_per_step"],
                    "run_id": latest["run_id"], "target": latest["target"], "by_target": by_target,
                    "note": ("Measured on this GPU from a real local run (elapsed step time). Step time and measured steps "
                             "cover only the latest session of that run.")}
        return {"measured": False, "seconds_per_step": None, "run_id": None, "target": None,
                "by_target": {},
                "note": "No step time was measured yet on this GPU. No total time is shown or estimated."}

    def options(self):
        sysinfo = {"gpu": gpu_status(), "ram": ram_status()}
        local_blockers = self._local_engine_blockers()
        local_ok = not local_blockers
        import trainer_data as _td
        return {
            "targets": self.list_targets(),
            "default_target": self.default_target if self.targets_cfg else "main_4b",
            "ok": True, "time": now_iso(),
            "system": sysinfo,
            "platform": {"os": os.name, "sys_platform": sys.platform, "drives": browse_drives()},
            "models": self.list_models(), "models_dir": str(self.models_dir),
            "datasets": self.list_datasets(), "datasets_dir": str(self.datasets_dir),
            "runs_dir": str(self.runs_dir), "leak_guard": _td.benchmark_data_status(_td.benchmark_data_dir(self.root)),
            "engines": [
                {"id": "dry_run", "name": "Dry run", "available": True, "uses_ram": False,
                 "note": "Loads no model, needs no GPU and no base weights or .gguf file. Writes progress and text checkpoints so you can check the whole flow."},
                {"id": "local", "name": "Local trainer", "available": local_ok, "uses_ram": True,
                 "blockers": local_blockers,
                 "note": ("Runs the trainer command from config/finetune.json. Needs the GPU." if local_ok
                          else ("Not set up yet: add local_trainer_command in config/finetune.json. Needs the GPU."
                                if not self.local_command
                                else "Local trainer is not ready: " + "; ".join(local_blockers) + ". Use the dry run now."))},
            ],
            "context": {"min": self.context_min, "max": self.context_max,
                        "presets": self.context_presets, "default": self.default_context},
            "ram_budget": {"default_pct": self.ram_default_pct, "max_pct": self.ram_max_pct},
            "auto_merge": self.auto_merge_on(),
            "step_time": self.step_time_summary(),
            "plan": (read_json(self.config_path, {}) or {}).get("six_set_plan") or {},
            "models_state": self.models_state(),
            "default_output_dir": str(self.data_dir),
            "settings_defaults": settings_defaults(4 * 1024 ** 3, self.default_context, sysinfo["gpu"]),
            "notes": [
                "Context can be 4k to 256k (4096 to 262144 tokens).",
                "RAM budget is offered only for the local trainer when the model does not fit free GPU memory; default and top value is 60%.",
                "Pick any local folder on any drive for checkpoints. Run records stay in the website data folder.",
            ],
        }

    def resolve_model(self, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("model is required (a .gguf file path or a file from the models folder)")
        raw = value.strip().strip('"')
        if bp.is_unc_path(raw):
            raise ValueError("network paths (UNC) are not allowed; pick a local .gguf file")
        p = Path(raw).expanduser()
        if not p.is_absolute():
            cand = self.root / p
            if not cand.is_file():
                cand2 = self.models_dir / p
                if cand2.is_file():
                    cand = cand2
            p = cand
        if not p.exists() or not p.is_file():
            raise ValueError(f"model file does not exist: {p}")
        if p.suffix.lower() != ".gguf":
            raise ValueError("base model must be a .gguf file (llama.cpp format)")
        return p.resolve(), p.stat().st_size

    def resolve_dataset(self, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("dataset is required (pick a saved dataset or give a local text/JSONL/JSON file)")
        raw = value.strip().strip('"')
        if bp.is_unc_path(raw):
            raise ValueError("network paths (UNC) are not allowed; pick a local dataset file")
        p = Path(raw).expanduser()
        if not p.is_absolute():
            cand = self.datasets_dir / p
            if cand.is_file():
                p = cand
            else:
                cand = self.root / p
                if cand.is_file():
                    p = cand
                else:
                    p = self.datasets_dir / p
        if not p.exists() or not p.is_file():
            raise ValueError(f"dataset file does not exist: {p}")
        if p.suffix.lower() not in DATASET_SUFFIXES:
            raise ValueError("dataset must be a .txt, .md, .jsonl or .json file")
        if p.stat().st_size > self.max_dataset_bytes:
            raise ValueError(f"dataset is larger than {self.max_dataset_bytes // (1024 * 1024)} MB")
        return p.resolve()

    def suggest(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        target_id, tcfg = self.resolve_target(body.get("target"))
        is_main = target_id == "main_4b"
        name = body.get("model") or body.get("model_name") or ""
        size = None
        if is_main:
            if isinstance(name, str) and name.strip():
                try:
                    _, size = self.resolve_model(name)
                except ValueError:
                    size = body.get("model_bytes") if isinstance(body.get("model_bytes"), (int, float)) else None
            elif isinstance(body.get("model_bytes"), (int, float)):
                size = int(body["model_bytes"])
        else:
            size = int(tcfg.get("base_download_bytes") or 0) or None
        lo, hi, default_ctx = self._target_context(tcfg) if not is_main else (self.context_min, self.context_max, self.default_context)
        ctx = body.get("context", default_ctx)
        try:
            ctx = int(ctx)
        except Exception:
            raise ValueError("context must be a whole number of tokens")
        if is_main:
            if not (self.context_min <= ctx <= self.context_max):
                raise ValueError(f"context must be between {self.context_min} (4k) and {self.context_max} (256k) tokens")
        elif not (lo <= ctx <= hi):
            raise ValueError(f"context for {tcfg.get('title') or target_id} must be between {lo} and {hi} tokens")
        gpu = gpu_status()
        settings = settings_defaults(size, ctx, gpu)
        if not is_main:
            d = dict(tcfg.get("defaults") or {})
            for key, fallback in (("lora_rank", settings["lora_rank"]), ("learning_rate", settings["learning_rate"]),
                                  ("batch_size", settings["batch_size"]), ("grad_accum", settings["grad_accum"]),
                                  ("target_steps", settings["target_steps"]),
                                  ("checkpoint_every", settings["checkpoint_every"])):
                if key in d:
                    settings[key] = d[key]
        notes = []
        if ctx >= 65536:
            notes.append("Large contexts need more GPU key/value memory; lower the context if the GPU is short on free memory.")
        if settings["needs_ram"]:
            notes.append("The model file is larger than free GPU memory. The local trainer needs system RAM (CPU offload); the RAM slider caps it at 60%.")
        else:
            notes.append("The model fits the free GPU memory reading. No RAM budget is needed.")
        if gpu.get("ok"):
            notes.append(f"GPU: {gpu.get('name')} with {gpu.get('free_mib')} MiB free of {gpu.get('total_mib')} MiB.")
        else:
            notes.append("No GPU reading (nvidia-smi not available). Real training needs a GPU; dry run works without one.")
        return {"ok": True, "target": target_id, "target_title": tcfg.get("title") if tcfg else None,
                "model": str(name), "model_bytes": size, "context": ctx,
                "settings": settings, "gpu": gpu, "ram": ram_status(), "notes": notes}

    def _benchmark_guard_for_datasets(self):
        """Build the public benchmark guard for website datasets. Fails closed with a plain ValueError."""
        import trainer_data as td
        bench = td.benchmark_data_dir(self.root)
        try:
            return td, td.build_benchmark_guard(bench)
        except ValueError as e:
            raise ValueError("The public benchmark leakage guard could not run, so the dataset was not accepted: "
                             + str(e))

    def _check_dataset_guard(self, rows, where="dataset", saved=False):
        """Refuse rows that match a public benchmark prompt or answer (and refuse if the guard cannot run)."""
        try:
            td, guard = self._benchmark_guard_for_datasets()
        except ValueError as e:
            tail = " The dataset was not saved." if saved else " The run was not started."
            raise ValueError(str(e) + tail)
        hits = td.scan_rows_for_benchmark_overlap(rows, guard=guard)
        if hits:
            first = hits[0]
            what = f"row {first['row']} matches {first['benchmark']} ({first['field']})"
            if saved:
                raise ValueError(f"This dataset has {len(hits)} row(s) that match a public benchmark prompt or answer "
                                 f"({what}). Public benchmark text must not be used for training. The dataset was not saved.")
            raise ValueError(f"This dataset has {len(hits)} row(s) that match a public benchmark prompt or answer "
                             f"({what}). Public benchmark text must not be used for training. Remove those rows and try again. "
                             "The run was not started.")
        return {"checked": True, "rows": len(rows), "hits": 0,
                "prompts_total": guard.get("prompts_total"), "answers_total": guard.get("answers_total"),
                "version": guard.get("version")}

    def save_dataset(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        content = body.get("content")
        name = body.get("name")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content is required (non-empty text)")
        if len(content.encode("utf-8")) > min(self.max_dataset_bytes, 4 * 1024 * 1024):
            raise ValueError("pasted dataset text is too large (max 4 MB here; use a file path for big datasets)")
        if not isinstance(name, str) or not name.strip():
            name = "dataset-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".txt"
        name = name.strip()
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,80}$", name) or ".." in name:
            raise ValueError("dataset name may use letters, numbers, space, dot, dash and underscore only")
        suffix = Path(name).suffix.lower()
        if suffix not in DATASET_SUFFIXES:
            name += ".txt"
        self.datasets_dir.mkdir(parents=True, exist_ok=True)
        target = self.datasets_dir / name
        # Never overwrite an existing saved dataset: add -2, -3, ...
        stem, ext = target.stem, target.suffix
        n = 2
        while target.exists():
            target = self.datasets_dir / f"{stem}-{n}{ext}"
            n += 1
        # Validate the content on a temp file with the same suffix before the
        # real name appears, so a bad pasted JSONL/JSON file leaves nothing on disk.
        tmp = self.datasets_dir / (f".tmp_{os.getpid()}_" + target.name)
        try:
            tmp.write_text(content, encoding="utf-8")
            examples = load_dataset_text(tmp)
            guard_rows = list(examples)
            if target.suffix.lower() in (".txt", ".md"):
                # Plain text is split into blocks on blank lines; scan the full text too so a benchmark
                # prompt that spans two blocks is still caught as one prompt.
                guard_rows.append(content)
            self._check_dataset_guard(guard_rows, where="saved dataset", saved=True)
            os.replace(tmp, target)
        except Exception:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
        summary = dataset_summary(target, examples=examples)
        return {"ok": True, "dataset": summary, "datasets": self.list_datasets(),
                "note": "Dataset saved. Pick it in the dataset list to use it in a run."}

    # ---------- runs ----------

    def _run_dir(self, run_id):
        if not isinstance(run_id, str) or not RUN_ID_RE.match(run_id):
            raise ValueError("run id is not valid")
        d = (self.runs_dir / run_id).resolve()
        try:
            d.relative_to(self.runs_dir.resolve())
        except Exception:
            raise ValueError("run id is not valid")
        if not d.is_dir():
            raise FileNotFoundError(f"run not found: {run_id}")
        return d

    def _validate_settings(self, raw, target_default=True, defaults=None):
        raw = raw if isinstance(raw, dict) else {}
        defaults = defaults if isinstance(defaults, dict) else {}
        out = {}
        def as_int(key, default, lo, hi):
            val = raw.get(key, defaults.get(key, default))
            try:
                if isinstance(val, bool):
                    raise ValueError
                ival = int(val)
                if isinstance(val, float) and not float(val).is_integer():
                    raise ValueError
            except Exception:
                raise ValueError(f"{key} must be a whole number between {lo} and {hi}")
            if not (lo <= ival <= hi):
                raise ValueError(f"{key} must be between {lo} and {hi}, got {ival}")
            return ival
        out["lora_rank"] = as_int("lora_rank", 16, 4, 256)
        lr = raw.get("learning_rate", defaults.get("learning_rate", 0.0002))
        try:
            if isinstance(lr, bool):
                raise ValueError
            lr = float(lr)
        except Exception:
            raise ValueError("learning_rate must be a number between 0.000001 and 0.01")
        if not (0.000001 <= lr <= 0.01):
            raise ValueError("learning_rate must be between 0.000001 and 0.01")
        out["learning_rate"] = lr
        out["batch_size"] = as_int("batch_size", 1, 1, 32)
        out["grad_accum"] = as_int("grad_accum", 8, 1, 64)
        out["target_steps"] = as_int("target_steps", 120, 1, 100000)
        out["checkpoint_every"] = as_int("checkpoint_every", 20, 1, 10000)
        if out["checkpoint_every"] > out["target_steps"]:
            out["checkpoint_every"] = out["target_steps"]
        out["seed"] = as_int("seed", 42, 0, 2147483647)
        ram_pct = raw.get("ram_budget_pct", self.ram_default_pct)
        try:
            if isinstance(ram_pct, bool):
                raise ValueError
            ram_pct = float(ram_pct)
            if not float(ram_pct).is_integer():
                raise ValueError
            ram_pct = int(ram_pct)
        except Exception:
            raise ValueError(f"ram_budget_pct must be a whole number up to {self.ram_max_pct}")
        if ram_pct < 10 or ram_pct > self.ram_max_pct:
            raise ValueError(f"ram_budget_pct must be between 10 and {self.ram_max_pct}; the top value is 60%")
        out["ram_budget_pct"] = ram_pct
        delay = raw.get("dry_run_step_delay_ms", self.step_delay_ms)
        try:
            delay = int(delay)
        except Exception:
            raise ValueError("dry_run_step_delay_ms must be a whole number")
        out["dry_run_step_delay_ms"] = max(0, min(1000, delay))
        return out

    def _resolve_output(self, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if not isinstance(value, str):
            raise ValueError("output_dir must be a folder path")
        raw = value.strip().strip('"')
        if bp.is_unc_path(raw):
            raise ValueError("network paths (UNC) are not allowed; pick a local folder")
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = self.root / p
        p = p.resolve()
        if p.exists() and not p.is_dir():
            raise ValueError(f"output_dir is not a folder: {p}")
        if not p.exists():
            if not p.parent.exists() or not p.parent.is_dir():
                raise ValueError(f"output_dir does not exist: {p}")
            if not os.access(str(p.parent), os.W_OK):
                raise ValueError(f"output_dir parent is not writable: {p.parent}")
            p.mkdir(parents=True, exist_ok=True)
        if not os.access(str(p), os.W_OK):
            raise ValueError(f"output_dir is not writable: {p}")
        return p

    def _new_run_id(self):
        for _ in range(20):
            rid = "ft-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
            if not (self.runs_dir / rid).exists():
                return rid
        raise RuntimeError("could not make a unique run id")

    def _spawn(self, run_dir, run):
        worker = Path(__file__).resolve().with_name("finetune_worker.py")
        log = open(run_dir / f"worker-session-{run['current_session']}.log", "ab")
        kwargs = {"cwd": str(self.root), "stdout": log, "stderr": subprocess.STDOUT}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.Popen([sys.executable, "-B", str(worker), "--run-dir", str(run_dir)], **kwargs)
        except Exception:
            log.close()
            raise
        log.close()
        self._procs[run["run_id"]] = proc
        return proc

    def _update_run(self, run_dir, run):
        run["updated"] = now_iso()
        atomic_json(run_dir / RUN_FILE, run)

    def _prepare_target_dataset(self, dataset_path, fmt, target_title):
        """Validate a dataset for one target format. Returns (summary, trainer_texts or None)."""
        if fmt == "text":
            return dataset_summary(dataset_path), None
        if fmt == "triples":
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import trainer_common as tc
            try:
                rows = tc.load_triples(dataset_path)
            except ValueError as e:
                raise ValueError(f"{target_title} dataset: {e}")
            s = dataset_summary(dataset_path, examples=[r["query"] for r in rows])
            s["format"] = "triples"
            s["triple_groups"] = len(rows)
            s["positive_pairs"] = sum(len(r["positives"]) for r in rows)
            s["negatives"] = sum(len(r["negatives"]) for r in rows)
            return s, None
        if fmt == "image":
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import trainer_data as td
            try:
                rows = td.load_image_rows(dataset_path)
            except ValueError as e:
                raise ValueError(f"{target_title} dataset: {e}")
            s = dataset_summary(dataset_path, examples=[r["prompt"] for r in rows])
            s["format"] = "image"
            s["image_rows"] = len(rows)
            return s, None
        if fmt == "classification":
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import trainer_data as td
            try:
                rows = td.load_classification_rows(dataset_path)
            except ValueError as e:
                raise ValueError(f"{target_title} dataset: {e}")
            texts = [td.format_classification_example(t, l) for t, l in rows]
            s = dataset_summary(dataset_path, examples=[t for t, l in rows])
            s["format"] = "classification"
            s["classification_rows"] = len(rows)
            counts = {}
            for _t, label in rows:
                counts[label] = counts.get(label, 0) + 1
            s["label_counts"] = counts
            return s, texts
        raise ValueError(f"{target_title}: dataset format '{fmt}' is not supported yet (placeholder target)")

    @staticmethod
    def _split_row_for_file(r):
        """One row in the trainer's on-disk shape; triples always use the singular positive key."""
        if isinstance(r, str):
            return {"text": r}
        if isinstance(r, dict) and "query" in r and ("positives" in r or "positive" in r):
            pos = r.get("positive")
            if pos is None:
                plist = r.get("positives") or []
                pos = plist[0] if plist else ""
            if isinstance(pos, list):
                pos = pos[0] if pos else ""
            return {"query": r["query"], "positive": pos, "negatives": list(r.get("negatives") or [])}
        return r

    def _write_split(self, run_dir, fmt, rows, seed):
        """Write the held-out split made before training (train and eval files plus split.json)."""
        rows = list(rows or [])
        if len(rows) < 2:
            train_path = run_dir / "train_split.jsonl"
            eval_path = run_dir / "heldout.jsonl"

            def dump_small(rows_in, path):
                lines = [self._split_row_for_file(r) for r in rows_in]
                path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + ("\n" if lines else ""),
                                encoding="utf-8")
            dump_small(rows, train_path)
            dump_small([], eval_path)
            # A tiny triple set must still write a train file the trainer can load.
            small_ok = True
            if fmt == "triples" and rows:
                try:
                    tc.load_triples(train_path)
                except ValueError as e:
                    small_ok = False
                    raise ValueError(f"tiny triple dataset wrote an unreadable train split: {e}")
            split = {"format": "bubba-heldout-split-v1", "status": "too_small", "dataset_format": fmt,
                     "seed": int(seed), "rows_total": len(rows), "train_rows": len(rows), "eval_rows": 0,
                     "overlap_row_ids": 0, "overlap_content_sha256": 0,
                     "train_path": str(train_path), "eval_path": "",
                     "note": "Too few rows for a held-out split (need at least 2). No held-out loss is possible."
                             + (" The train split is clean and loadable." if small_ok else ""),
                     "created": now_iso()}
            atomic_json(run_dir / "split.json", split)
            return split
        train_rows, eval_rows, meta = tc.make_heldout_split(rows, seed=seed, holdout_fraction=0.1)
        evidence = tc.verify_split_no_overlap(train_rows, eval_rows, meta.get("train_row_ids"), meta.get("eval_row_ids"))

        def dump(rows_in, path):
            lines = [self._split_row_for_file(r) for r in rows_in]
            path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n", encoding="utf-8")
            return len(lines)

        train_path = run_dir / "train_split.jsonl"
        eval_path = run_dir / "heldout.jsonl"
        dump(train_rows, train_path)
        dump(eval_rows, eval_path)
        split = dict(meta)
        split.update({"format": "bubba-heldout-split-v1", "dataset_format": fmt, "train_path": str(train_path),
                      "eval_path": str(eval_path), "train_file_bytes": train_path.stat().st_size,
                      "eval_file_bytes": eval_path.stat().st_size,
                      "checked_again": evidence, "created": now_iso()})
        atomic_json(run_dir / "split.json", split)
        return split

    def start_run(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        engine = str(body.get("engine") or "dry_run").strip().lower()
        if engine not in ("dry_run", "local"):
            raise ValueError("engine must be dry_run or local")
        target_id, tcfg = self.resolve_target(body.get("target"))
        is_main = target_id == "main_4b"
        target_title = str(tcfg.get("title") or "Main model (Bubba 4B)")
        early_blockers = self._target_blockers(tcfg) if tcfg else []
        if early_blockers:
            raise ValueError(f"{target_title} cannot start yet: " + "; ".join(early_blockers) + ".")
        target_command = None if is_main else self.target_commands.get(target_id)
        if is_main:
            if engine == "local" and not self.local_command:
                raise ValueError("Local trainer is not set up. Add local_trainer_command to config/finetune.json. Use the dry run now, or set the command when a trainer is installed.")
        elif engine == "local" and not target_command:
            if "not built" in str(tcfg.get("trainer") or ""):
                why = f"the trainer for this target is a placeholder ({tcfg.get('trainer')})"
            else:
                why = "no trainer command is set for this target in config/finetune.json target_trainer_commands"
            raise ValueError(f"Local trainer for {target_title} is not set up: {why}. Use the dry run now, or add the command when the trainer is installed.")
        trainer_texts = None
        fmt = "text"
        source_rows = None

        def dry_label():
            raw = str(body.get("model") or "").strip().strip('"')
            if raw:
                p = Path(raw).expanduser()
                if not p.is_absolute():
                    p = self.root / p
                try:
                    size = p.stat().st_size if p.is_file() else 0
                except OSError:
                    size = 0
                return p, size
            return Path(f"{target_title} (dry run, no model)"), 0

        if is_main:
            if engine == "local":
                model_path, model_bytes = self.resolve_model(body.get("model"))
                base = self._base_status(tcfg) if tcfg else self._base_status({})
                if not base["present"]:
                    if tcfg:
                        gb = round(int(tcfg.get("base_download_bytes") or 0) / (1024 ** 3), 2)
                        raise ValueError(f"{target_title}: weights not downloaded yet. Base folder {base['path']} is {base['status']}. "
                                         f"Download {gb} GB from {tcfg.get('base_url') or 'Hugging Face'} into {tcfg.get('base_hf')} first.")
                    raise ValueError("Local trainer needs a base folder in config/finetune.json (target main_4b) before a local run.")
                self._require_local_engine_ready()
            else:
                model_path, model_bytes = dry_label()
            dataset_path = self.resolve_dataset(body.get("dataset"))
            source_rows = load_dataset_text(dataset_path)
            summary = dataset_summary(dataset_path, examples=source_rows)
        else:
            if engine == "local":
                base = self._base_status(tcfg)
                if not base["present"]:
                    gb = round(int(tcfg.get("base_download_bytes") or 0) / (1024 ** 3), 2)
                    raise ValueError(f"{target_title}: weights not downloaded yet. Base folder {base['path']} is {base['status']}. "
                                     f"Download {gb} GB from {tcfg.get('base_url') or 'Hugging Face'} into {tcfg.get('base_hf')} first.")
                blockers = self._target_blockers(tcfg)
                if blockers:
                    raise ValueError(f"{target_title} cannot start yet: " + "; ".join(blockers) + ".")
                self._require_local_engine_ready()
                model_path = Path(base["path"])
                model_bytes = base["bytes"]
            else:
                model_path, model_bytes = dry_label()
            dataset_path = self.resolve_dataset(body.get("dataset"))
            fmt = str(tcfg.get("dataset_format") or "text")
            summary, trainer_texts = self._prepare_target_dataset(dataset_path, fmt, target_title)
        if source_rows is None:
            if fmt == "text":
                source_rows = load_dataset_text(dataset_path)
            elif fmt == "classification":
                source_rows = list(trainer_texts or [])
            elif fmt == "triples":
                source_rows = tc.load_triples(dataset_path)
            elif fmt == "image":
                import trainer_data as td
                source_rows = td.load_image_rows(dataset_path)
        # Fail closed: every dataset (saved, pasted or picked by path) passes the public benchmark guard.
        guard_rows = list(source_rows) if not isinstance(source_rows, str) else [source_rows]
        if fmt == "text" and dataset_path.suffix.lower() in (".txt", ".md"):
            try:
                guard_rows = guard_rows + [dataset_path.read_text(encoding="utf-8", errors="replace")]
            except OSError:
                pass
        guard_check = self._check_dataset_guard(guard_rows, where="dataset")
        try:
            default_ctx = self.default_context if is_main else self._target_context(tcfg)[2]
            context = int(body.get("context", default_ctx))
        except Exception:
            raise ValueError("context must be a whole number of tokens")
        if is_main:
            if not (self.context_min <= context <= self.context_max):
                raise ValueError(f"context must be between {self.context_min} (4k) and {self.context_max} (256k) tokens")
        else:
            lo, hi, _d = self._target_context(tcfg)
            if not (lo <= context <= hi):
                raise ValueError(f"context for {target_title} must be between {lo} and {hi} tokens")
        settings = self._validate_settings(body.get("settings"), defaults=(None if is_main else tcfg.get("defaults")))
        name = body.get("name")
        if not isinstance(name, str) or not name.strip():
            label = Path(str(body.get("model"))).stem if body.get("model") else model_path.name
            name = label + " on " + summary["name"]
        name = name.strip()[:120]
        output_root = self._resolve_output(body.get("output_dir"))
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        run_id = self._new_run_id()
        run_dir = self.runs_dir / run_id
        run_dir.mkdir(parents=True)
        checkpoints_dir = (output_root / run_id / "checkpoints") if output_root else (run_dir / "checkpoints")
        checkpoints_dir.mkdir(parents=True, exist_ok=True)
        dataset_rec = {k: summary[k] for k in ("name", "path", "bytes", "format", "examples_count",
                                               "characters", "estimated_tokens", "modified")}
        for extra_key in ("triple_groups", "positive_pairs", "negatives", "classification_rows", "label_counts", "image_rows"):
            if extra_key in summary:
                dataset_rec[extra_key] = summary[extra_key]
        split = self._write_split(run_dir, fmt, source_rows, settings["seed"])
        dataset_rec["source_path"] = str(dataset_path)
        dataset_rec["benchmark_guard"] = guard_check
        dataset_rec["trainer_path"] = split["train_path"]
        dataset_rec["heldout_path"] = split.get("eval_path") or ""
        dataset_rec["train_rows"] = split["train_rows"]
        dataset_rec["heldout_rows"] = split["eval_rows"]
        trainer_command = None
        if engine == "local":
            trainer_command = self.local_command if is_main else target_command
        export_plan = dict(tcfg.get("export") or {})
        base_effective, base_configured, base_source = self.effective_base_hf(target_id, tcfg) if tcfg else ("", "", "no target config")
        run = {
            "format": "bubba-finetune-run-v1",
            "run_id": run_id, "name": name, "created": now_iso(), "updated": now_iso(),
            "engine": engine, "dry_run": engine == "dry_run",
            "target": target_id, "target_title": target_title,
            "base_hf": base_effective or None, "base_configured_hf": base_configured or None,
            "base_source": base_source,
            "heldout": {"format": "bubba-heldout-split-v1", "seed": settings["seed"],
                        "train_rows": split["train_rows"], "eval_rows": split["eval_rows"],
                        "train_path": split["train_path"], "eval_path": split.get("eval_path") or "",
                        "status": split.get("status") or "ready",
                        "overlap_row_ids": 0, "overlap_content_sha256": 0,
                        "source": "split made before training; row id and content hash checked again at eval time"},
            "eval_protocol": {"rows": split["eval_rows"], "scorer": "mean token cross-entropy loss on held-out rows (same loss as training)",
                             "context": context, "seed": settings["seed"], "settings": dict(settings)},
            "heldout_eval_path": str(run_dir / "heldout_eval.json"),
            "method": str(tcfg.get("method") or ("qlora" if is_main else "")),
            "dataset_format": fmt, "export_plan": export_plan,
            "model": {"path": str(model_path), "name": model_path.name, "bytes": model_bytes},
            "dataset": dataset_rec,
            "context": context, "settings": settings, "target_steps": settings["target_steps"],
            "output_root": str(output_root) if output_root else None,
            "checkpoints_dir": str(checkpoints_dir),
            "state": "running", "current_session": 1, "worker_pid": None,
            "sessions": [{"session": 1, "started": now_iso(), "start_step": 0,
                          "target_steps": settings["target_steps"], "state": "running"}],
            "trainer_command": trainer_command,
            "auto_merge": (bool(body["auto_merge"]) if isinstance(body.get("auto_merge"), bool) else self.auto_merge_on())
                          and engine != "dry_run",
            "note": ("Dry run: no model load, no GPU work, text checkpoints only."
                     if engine == "dry_run" else "Local trainer command from config/finetune.json."),
        }
        plan_extra = {k: summary[k] for k in ("triple_groups", "positive_pairs", "negatives",
                                              "classification_rows", "label_counts", "image_rows") if k in summary}
        atomic_json(run_dir / "dataset_plan.json", {
            "format": "bubba-finetune-dataset-plan-v1", "target": target_id, "target_title": target_title,
            "dataset_format": fmt, "dataset": summary,
            "context": context,
            "estimated_chunks_per_epoch": max(1, (summary["estimated_tokens"] + context - 1) // context),
            **plan_extra,
            "note": "Plan made at run start. Estimated tokens use about 4 characters per token.",
        })
        atomic_json(run_dir / "export_plan.json", {
            "format": "bubba-export-plan-v1", "run_id": run_id, "target": target_id,
            "target_title": target_title, "export": export_plan, "base": run["base_hf"],
            "created": now_iso(),
            "note": "Plan made at run start. Press Export after the run completes to make the files.",
        })
        atomic_json(run_dir / "progress.json", {
            "state": "running", "step": 0, "target_steps": settings["target_steps"],
            "percent": 0.0, "loss": None, "elapsed_s": 0.0, "session": 1,
            "updated": now_iso(), "message": "Starting step 1", "last_checkpoint": None,
        })
        with open(run_dir / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"event": "run_created", "time": now_iso(), "run_id": run_id,
                                "engine": engine, "target": target_id}, ensure_ascii=False) + "\n")
        atomic_json(run_dir / RUN_FILE, run)
        try:
            proc = self._spawn(run_dir, run)
        except Exception as e:
            run["state"] = "failed"
            run["error"] = f"The worker could not start: {type(e).__name__}: {e}"
            run["finished"] = now_iso()
            self._update_run(run_dir, run)
            raise RuntimeError(run["error"]) from e
        run["worker_pid"] = proc.pid
        run["worker_created"] = tc.process_creation_time(proc.pid)
        self._update_run(run_dir, run)
        return {"ok": True, "run": self._build_view(run_dir, run)}

    def export_run(self, run_id, body=None):
        """Write the export plan (plan_only) or run the export for a finished run.

        Never starts training or a model load; the owner calls this from the tab.
        """
        body = body if isinstance(body, dict) else {}
        plan_only = bool(body.get("plan_only"))
        run_dir = self._run_dir(run_id)
        run = read_json(run_dir / RUN_FILE)
        if not isinstance(run, dict):
            raise FileNotFoundError(f"run record is missing: {run_id}")
        run = self._sync_state(run_dir, run)
        state = run.get("state")
        if not plan_only and state != "completed":
            raise ValueError(f"run is {state}; export needs a completed run with adapter_final. "
                             f"Resume the run to its target steps first, or request a plan only.")
        script = Path(__file__).resolve().with_name("export_trainer_target.py")
        cmd = [sys.executable, "-B", str(script), "--run-dir", str(run_dir)]
        if plan_only:
            cmd.append("--plan-only")
        if isinstance(body.get("name"), str) and body["name"].strip():
            cmd += ["--name", body["name"].strip()[:80]]
        try:
            with self._export_lock:
                proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(self.root), timeout=1800)
        except subprocess.TimeoutExpired:
            raise ValueError("Export timed out after 1800 s. The converter was stopped and the export lock is free; check the export plan and try again.")
        out = (proc.stdout or "").strip()
        parsed = None
        if out.startswith("{"):
            try:
                parsed = json.loads(out)
            except Exception:
                parsed = None
        if not plan_only:
            atomic_json(run_dir / "export_last.json", {
                "time": now_iso(), "returncode": proc.returncode, "command": cmd,
                "output_tail": out[-4000:], "stderr_tail": (proc.stderr or "")[-2000:]})
        plan = read_json(run_dir / "export_plan.json", {}) or {}
        msg = None
        if proc.returncode != 0:
            if isinstance(parsed, dict):
                msg = parsed.get("message") or parsed.get("plan", {}).get("note")
            msg = msg or (proc.stderr or out or "export failed").strip()[-600:]
        return {"ok": proc.returncode == 0, "plan_only": plan_only, "returncode": proc.returncode,
                "plan": plan, "result": parsed, "error": msg, "run": self._build_view(run_dir, run)}

    def _checkpoint_list(self, run):
        cdir = Path(run.get("checkpoints_dir") or "")
        out = []
        if cdir.is_dir():
            for p in sorted(cdir.iterdir(), key=lambda x: x.name.lower()):
                if p.is_file() and not p.name.startswith("."):
                    step = None
                    m = re.search(r"_(\d{5})(?:_\d+)?\.", p.name)
                    if m:
                        step = int(m.group(1))
                    try:
                        out.append({"name": p.name, "bytes": p.stat().st_size, "step": step,
                                    "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
                    except OSError:
                        pass
        return out

    def _heldout_problem(self, run, split, he):
        """Return None when the held-out record can be trusted as measured, else a plain reason."""
        if not isinstance(he, dict) or not he:
            return "the held-out record is empty or not a JSON object"
        if he.get("format") != "bubba-heldout-eval-v1":
            return f"held-out record format is {he.get('format')!r}, expected 'bubba-heldout-eval-v1'"
        if he.get("target") and str(he.get("target")) != str(run.get("target") or "main_4b"):
            return f"held-out record is for target {he.get('target')}, not {run.get('target')}"
        if he.get("run_id") and str(he.get("run_id")) != str(run.get("run_id") or ""):
            return f"held-out record is for run {he.get('run_id')}, not {run.get('run_id')}"
        for key in ("before_loss", "after_loss"):
            val = he.get(key)
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)) or float(val) < 0:
                return f"{key} is not a valid measured number"
        dc = he.get("disjoint_check")
        if not isinstance(dc, dict) or dc.get("ok") is not True:
            return "the held-out disjoint check did not pass (disjoint_check.ok is not true)"
        for k in ("overlap_row_ids", "overlap_content_sha256"):
            if dc.get(k) not in (None, 0):
                return f"the held-out disjoint check reports {k} = {dc.get(k)}"
        ndc = dc.get("near_duplicate_check")
        if isinstance(ndc, dict) and ndc.get("cross_pairs") not in (None, 0):
            return f"the held-out disjoint check reports {ndc.get('cross_pairs')} near-duplicate pairs across train and held-out"
        if split.get("overlap_row_ids") not in (None, 0) or split.get("overlap_content_sha256") not in (None, 0):
            return "split.json reports overlapping train and held-out rows"
        sndc = split.get("near_duplicate_check")
        if isinstance(sndc, dict) and sndc.get("cross_pairs") not in (None, 0):
            return "split.json reports near-duplicate rows across train and held-out"
        rows = he.get("rows")
        if rows is None:
            return "the held-out record has no row count"
        try:
            rows = int(rows)
            eval_rows = int(split.get("eval_rows"))
        except Exception:
            return "the held-out record or split has no whole-number row count"
        if rows != eval_rows:
            return f"the held-out record says {rows} rows but the split has {eval_rows} held-out rows"
        hs = he.get("settings")
        if not isinstance(hs, dict) or not hs:
            return "the held-out record has no settings"
        rs = run.get("settings") if isinstance(run.get("settings"), dict) else {}
        for hk, rk in (("seed", "seed"), ("steps", "target_steps"), ("lr", "learning_rate"),
                       ("batch", "batch_size"), ("grad_accum", "grad_accum"), ("rank", "lora_rank")):
            if hk in hs and rk in rs and rs[rk] is not None:
                try:
                    same = abs(float(hs[hk]) - float(rs[rk])) <= 1e-12
                except Exception:
                    same = str(hs[hk]) == str(rs[rk])
                if not same:
                    return f"held-out record setting {hk}={hs[hk]!r} does not match the run setting {rk}={rs[rk]!r}"
        if not isinstance(he.get("scorer"), str) or not he.get("scorer").strip():
            return "the held-out record names no scorer"
        return None

    def _eval_view(self, run_dir, run, split, he):
        dry = run.get("engine") == "dry_run" or bool(run.get("dry_run"))
        if not isinstance(split, dict) or not split:
            return {"status": "none",
                    "note": ("No held-out split exists for this run (it started before held-out evaluation was added). "
                             "No held-out loss is invented or shown.")}
        if split.get("status") == "too_small":
            return {"status": "too_small", "split_rows": split.get("rows_total"),
                    "note": split.get("note") or "Too few rows for a held-out split; no held-out loss is possible."}
        base = {"split_rows": split.get("rows_total"), "train_rows": split.get("train_rows"),
                "eval_rows": split.get("eval_rows"), "seed": split.get("seed"),
                "overlap_row_ids": split.get("overlap_row_ids"),
                "overlap_content_sha256": split.get("overlap_content_sha256")}
        if dry:
            return {**base, "status": "dry_run",
                    "note": ("Dry run: no model was loaded, so no held-out loss was measured. "
                             "The dry-run loss is sample data only, not a measurement.")}
        if isinstance(he, dict) and he:
            problem = self._heldout_problem(run, split, he)
            if problem:
                return {**base, "status": "not_measured", "record_error": problem,
                        "note": ("The held-out record is not accepted as measured: " + problem +
                                 ". No held-out loss is shown.")}
            before = float(he["before_loss"])
            after = float(he["after_loss"])
            labels = he.get("labels") if isinstance(he.get("labels"), dict) else {}
            resumed = he.get("before_kind") == "resumed_checkpoint" or bool(he.get("before_resumed"))
            before_label = he.get("before_label") or labels.get("before_loss") or (
                "Resumed checkpoint before this session (held-out loss; not the base model)" if resumed
                else "Base model before training (held-out loss)")
            after_label = he.get("after_label") or labels.get("after_loss") or (
                "After this session, merged weights (held-out loss; training started from the resumed checkpoint)" if resumed
                else "After training, merged weights (held-out loss; before GGUF quantization)")
            note = ("Held-out loss measured on rows the model did not train on. " +
                    ("Before loss was measured on the resumed checkpoint before this session, not on the base model. "
                     if resumed else "Base loss was measured before training. ") +
                    "After loss was measured with the trained weights applied (the merged weights before GGUF "
                    "quantization). Same rows, scorer and settings.")
            return {**base, "status": "measured",
                    "before_loss": before, "after_loss": after, "gain": round(before - after, 4),
                    "train_loss": he.get("train_loss"), "tokens": he.get("tokens"),
                    "rows": he.get("rows"), "scorer": he.get("scorer"),
                    "settings": he.get("settings") or run.get("settings"),
                    "disjoint_check": he.get("disjoint_check"),
                    "before_kind": "resumed_checkpoint" if resumed else "base",
                    "before_session": he.get("before_session"), "before_step": he.get("before_step"),
                    "before_label": before_label, "after_label": after_label,
                    "same_rows_scorer_settings": True,
                    "labels": he.get("labels"), "measured_at": he.get("updated"),
                    "note": note}
        return {**base, "status": "not_measured",
                "note": ("This run has a held-out split, but the trainer did not record a held-out loss. "
                         "Only the training loss is available; no held-out number is shown.")}

    def _record_comparison(self, run_dir, run):
        """Store the before/after loss for this run side by side (this run id only, validated record only)."""
        run_dir = Path(run_dir)
        split = read_json(run_dir / "split.json")
        he = read_json(run_dir / "heldout_eval.json")
        if not isinstance(split, dict) or not isinstance(he, dict):
            return None
        if split.get("status") == "too_small":
            return None
        ev = self._eval_view(run_dir, run, split, he)
        if ev.get("status") != "measured":
            return None
        target = str(run.get("target") or "main_4b")
        run_id = str(run.get("run_id") or run_dir.name)
        resumed = ev.get("before_kind") == "resumed_checkpoint"
        doc = {
            "format": "bubba-before-after-v1", "target": target, "target_title": run.get("target_title"),
            "run_id": run_id, "created": now_iso(), "scope": "this run only",
            "before_kind": ev.get("before_kind"), "before_session": ev.get("before_session"),
            "before_step": ev.get("before_step"),
            "stages": [
                {"stage": "before_resume_checkpoint" if resumed else "before_training_base",
                 "loss": float(he["before_loss"]), "label": ev.get("before_label")},
                {"stage": "after_training_merged_weights", "loss": float(he["after_loss"]),
                 "label": ev.get("after_label")},
            ],
            "gain": round(float(he["before_loss"]) - float(he["after_loss"]), 4),
            "train_loss": {"value": he.get("train_loss"),
                           "label": "Training loss (last step, training split only; not held-out)"},
            "protocol": {"rows": ev.get("rows"), "tokens": he.get("tokens"),
                         "scorer": he.get("scorer"), "settings": he.get("settings") or run.get("settings"),
                         "context": run.get("context"), "split_sha256": am.sha256_file(run_dir / "split.json"),
                         "disjoint_check": he.get("disjoint_check"),
                         "same_rows_scorer_settings": bool(ev.get("same_rows_scorer_settings"))},
            "source_files": {"split": str(run_dir / "split.json"), "eval": str(run_dir / "heldout_eval.json")},
        }
        out = self.comparisons_dir / target / f"{run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_json(out, doc)
        return doc

    def _comparisons_for(self, target):
        out = []
        d = self.comparisons_dir / target
        if d.is_dir():
            for p in sorted(d.glob("*.json"), key=lambda x: x.name, reverse=True):
                item = read_json(p)
                if isinstance(item, dict):
                    out.append(item)
        return out

    def _build_view(self, run_dir, run):
        progress = read_json(run_dir / "progress.json", {}) or {}
        view = dict(run)
        state = progress.get("state") or run.get("state") or "stopped"
        view["state"] = state
        view["progress"] = progress; _sync_view_sessions(view, state, progress)
        view["checkpoints"] = self._checkpoint_list(run)
        view["checkpoint_count"] = len(view["checkpoints"])
        view["run_dir"] = str(run_dir)
        split = read_json(run_dir / "split.json")
        he = read_json(run_dir / "heldout_eval.json")
        view["heldout"] = ({"train_rows": split.get("train_rows"), "eval_rows": split.get("eval_rows"),
                            "seed": split.get("seed"), "train_path": split.get("train_path"),
                            "eval_path": split.get("eval_path"),
                            "overlap_row_ids": split.get("overlap_row_ids"),
                            "overlap_content_sha256": split.get("overlap_content_sha256")}
                           if isinstance(split, dict) else run.get("heldout"))
        view["eval"] = self._eval_view(run_dir, run, split, he)
        # Only this run's own comparison: another run's or a dry run's before/after is never attached here.
        _target = str(run.get("target") or "main_4b")
        _run_id = str(run.get("run_id") or run_dir.name)
        view["compare_before_after"] = [c for c in self._comparisons_for(_target)
                                        if str(c.get("run_id") or "") == _run_id][:1]
        view["events_tail"] = self._events_tail(run_dir)
        return view

    def _events_tail(self, run_dir, limit=20):
        p = run_dir / "events.jsonl"
        if not p.is_file():
            return []
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]
        except Exception:
            return []
        out = []
        for line in lines:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
        return out

    def _sync_state(self, run_dir, run):
        progress = read_json(run_dir / "progress.json", {}) or {}
        pstate = progress.get("state")
        if run.get("state") == "running" and pstate not in ("running", None):
            run["state"] = pstate
            if run.get("sessions"):
                run["sessions"][-1]["state"] = pstate
                run["sessions"][-1]["finished"] = progress.get("updated") or now_iso()
            self._update_run(run_dir, run)
        elif run.get("state") == "running" and pstate == "running":
            pid = run.get("worker_pid")
            if pid and not pid_alive(pid):
                # Worker vanished without a final state: keep the last progress and mark stopped.
                progress["state"] = "stopped"
                progress["message"] = "Worker process ended before it wrote a final state."
                progress["updated"] = now_iso()
                atomic_json(run_dir / "progress.json", progress)
                run["state"] = "stopped"
                if run.get("sessions"):
                    run["sessions"][-1]["state"] = "stopped"
                self._update_run(run_dir, run)
        elif run.get("state") not in ("running", "completed") and pstate == "running":
            # Pass 142w: repair progress that still says running while run.json is not running.
            progress["state"] = run.get("state") or "stopped"
            progress["message"] = "Run record is not running; stale progress state repaired."
            progress["updated"] = now_iso()
            atomic_json(run_dir / "progress.json", progress)
        if run.get("state") == "completed":
            try:
                self._record_comparison(run_dir, run)
                self._maybe_auto_export(run_dir, run)
            except Exception as e:
                # Pass 142w: do not hide a failed comparison or auto-export; save the error on the run.
                msg = f"{type(e).__name__}: {e}"
                run["comparison_error"] = msg
                auto = run.get("auto_export") if isinstance(run.get("auto_export"), dict) else {}
                if auto.get("status") == "running":
                    run["auto_export"] = dict(auto, status="failed", stage="error", time=now_iso(), error=msg)
                self._update_run(run_dir, run)
        return run

    # ---------- auto-merge, snapshots and rollback (pass 57) ----------

    def auto_merge_on(self):
        """Current value of the auto-merge switch in config/finetune.json (default on)."""
        cfg = read_json(self.config_path, {}) or {}
        return bool(cfg.get("auto_merge", True))

    def set_auto_merge(self, body):
        val = body.get("auto_merge") if isinstance(body, dict) else None
        if not isinstance(val, bool):
            raise ValueError("auto_merge must be true or false")
        cfg = read_json(self.config_path, {}) or {}
        cfg["auto_merge"] = val
        atomic_json(self.config_path, cfg)
        return {"ok": True, "auto_merge": val}

    def _maybe_auto_export(self, run_dir, run):
        """Start the auto-export once for a completed local run when the switch is on."""
        run_dir = Path(run_dir)
        with self._auto_export_lock:
            disk = read_json(run_dir / RUN_FILE, {}) or {}
            if not isinstance(disk, dict) or not disk:
                return
            run = disk
            run_id = run.get("run_id") or run_dir.name
            if run.get("state") != "completed" or run.get("engine") == "dry_run" or run.get("dry_run"):
                return
            auto = run.get("auto_export") if isinstance(run.get("auto_export"), dict) else {}
            if auto:
                if auto.get("status") == "running":
                    t = self.auto_export_threads.get(run_id)
                    if t is not None and t.is_alive():
                        return
                    # No live exporter thread (for example after a restart): never leave the run "running".
                    rec = {"status": "failed", "stage": "interrupted", "target": run.get("target"),
                           "time": now_iso(), "snapshot_id": None,
                           "error": ("auto-export was interrupted before it finished; the active model was not "
                                     "changed. Press Export model files or roll back, then start a new run.")}
                    run["auto_export"] = rec
                    run["state"] = "export_failed"
                    run["export_error"] = rec["error"]
                    self._update_run(run_dir, run)
                return
            if not run.get("auto_merge", self.auto_merge_on()):
                return
            adapter = Path(str(run.get("checkpoints_dir") or "")) / "adapter_final"
            weight = ("projector.safetensors" if run.get("target") == "vision_4b"
                      else ("mtp_head.safetensors" if run.get("target") == "mtp_4b" else "adapter_model.safetensors"))
            if not (adapter / weight).is_file():
                return
            run["auto_export"] = {"status": "running", "time": now_iso(), "target": run.get("target")}
            self._update_run(run_dir, run)
            t = threading.Thread(target=self.run_auto_export, args=(run_id,), daemon=True, name=f"autoexport-{run_id}")
            self.auto_export_threads[run_id] = t
            t.start()

    def run_auto_export(self, run_id, exporter=None):
        """Run the auto-export chain now (blocking) and record the result in run.json."""
        run_dir = self._run_dir(run_id)
        cfg = read_json(self.config_path, {}) or {}
        export_fn = exporter or self.auto_exporter
        regen = not bool(cfg.get("auto_export_no_regenerate"))
        with self._export_lock:
            if export_fn is not None:
                rec = am.auto_export(self.root, run_dir, cfg, exporter=export_fn, regenerate=regen)
            else:
                rec = am.auto_export(self.root, run_dir, cfg, regenerate=regen)
        run = read_json(run_dir / RUN_FILE, {}) or {}
        run["auto_export"] = rec
        if rec.get("status") == "done":
            run["state"] = "completed"
            run.pop("export_error", None)
        elif rec.get("status") == "failed":
            run["state"] = "export_failed"
            run["export_error"] = rec.get("error")
        self._update_run(run_dir, run)
        return rec

    def export_status(self, run):
        auto = run.get("auto_export") if isinstance(run.get("auto_export"), dict) else {}
        if run.get("state") == "export_failed" or auto.get("status") == "failed":
            return {"status": "failed", "label": "Trained, export failed",
                    "error": run.get("export_error") or auto.get("error")}
        if run.get("comparison_error") and not run.get("export_error"):
            return {"status": "failed", "label": "Comparison or auto-export failed",
                    "error": run.get("comparison_error")}
        if auto.get("status") == "running":
            return {"status": "running", "label": "Trained, auto-merge running", "error": None}
        if auto.get("status") == "done":
            return {"status": "done", "label": "Merged and active", "error": None}
        return {"status": "none", "label": "", "error": None}

    def models_state(self):
        cfg = read_json(self.config_path, {}) or {}
        st = am.models_state(self.root, cfg)
        st["auto_merge"] = self.auto_merge_on()
        st["step_time"] = self.step_time_summary()
        for tid, item in (st.get("targets") or {}).items():
            eff, configured, source = self.effective_base_hf(tid, (cfg.get("targets") or {}).get(tid) or {})
            item["next_run_base_hf"] = eff or None
            item["configured_base_hf"] = configured or None
            item["base_source"] = source
            item["comparisons"] = self._comparisons_for(tid)
            item["latest_comparison"] = item["comparisons"][0] if item["comparisons"] else None
        return st

    def rollback_model(self, body):
        if not isinstance(body, dict) or not str(body.get("target") or "").strip():
            raise ValueError("target is required")
        target = str(body["target"]).strip()
        if target not in am.TARGET_SPECS:
            raise ValueError(f"unknown target: {target}")
        cfg = read_json(self.config_path, {}) or {}
        with self._export_lock:
            return am.rollback(self.root, target, snapshot_id=(str(body.get("snapshot_id")).strip() or None
                                                               if body.get("snapshot_id") else None),
                               regenerate=not bool(cfg.get("auto_export_no_regenerate")))

    def switch_embedder(self, body=None):
        cfg = read_json(self.config_path, {}) or {}
        with self._export_lock:
            return am.switch_embedder(self.root, cfg, regenerate=not bool(cfg.get("auto_export_no_regenerate")))

    def get_run(self, run_id):
        run_dir = self._run_dir(run_id)
        run = read_json(run_dir / RUN_FILE)
        if not isinstance(run, dict):
            raise FileNotFoundError(f"run record is missing: {run_id}")
        run = self._sync_state(run_dir, run)
        return {"ok": True, "run": self._build_view(run_dir, run)}

    def list_runs(self):
        runs = []
        if self.runs_dir.is_dir():
            for d in sorted(self.runs_dir.iterdir(), key=lambda x: x.name, reverse=True):
                if not d.is_dir() or not RUN_ID_RE.match(d.name):
                    continue
                run = read_json(d / RUN_FILE)
                if not isinstance(run, dict):
                    continue
                try:
                    run = self._sync_state(d, run)
                except Exception:
                    pass
                view = self._build_view(d, run)
                view.pop("events_tail", None)
                runs.append(view)
        return {"ok": True, "runs_dir": str(self.runs_dir), "count": len(runs), "runs": runs,
                "note": "Every run is a folder on disk. New runs get a new id; old runs are never overwritten."}

    def control(self, run_id, action, wait_s=10.0):
        if action not in ("pause", "stop"):
            raise ValueError("action must be pause or stop")
        run_dir = self._run_dir(run_id)
        run = read_json(run_dir / RUN_FILE)
        if not isinstance(run, dict):
            raise FileNotFoundError(f"run record is missing: {run_id}")
        run = self._sync_state(run_dir, run)
        if run.get("state") != "running":
            raise ValueError(f"run is {run.get('state')}, not running; nothing to {action}")
        atomic_json(run_dir / "control.json", {"action": "pause" if action == "pause" else "stop",
                                               "time": now_iso(), "by": "website"})
        want = "paused" if action == "pause" else "stopped"
        t0 = time.perf_counter()
        proc = self._procs.get(run_id)
        pid = run.get("worker_pid")
        while time.perf_counter() - t0 < wait_s:
            progress = read_json(run_dir / "progress.json", {}) or {}
            if progress.get("state") == want:
                run["state"] = want
                if run.get("sessions"):
                    run["sessions"][-1]["state"] = want
                    run["sessions"][-1]["finished"] = progress.get("updated") or now_iso()
                self._update_run(run_dir, run)
                if proc is not None:
                    try:
                        proc.wait(timeout=2)
                    except Exception:
                        pass
                    self._procs.pop(run_id, None)
                return {"ok": True, "action": action, "run": self._build_view(run_dir, run)}
            time.sleep(0.05)
        # Last resort: tree-kill the worker so its trainer child is not left behind.
        if proc is not None and proc.poll() is None:
            if os.name == "nt":
                try:
                    subprocess.run(["taskkill", "/PID", str(int(proc.pid)), "/T", "/F"],
                                   capture_output=True, timeout=8)
                except Exception:
                    pass
                try:
                    proc.wait(timeout=5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            else:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
        elif pid and pid_alive(pid):
            self._kill_pid(pid, run_dir=run_dir)
        self._procs.pop(run_id, None)
        progress = read_json(run_dir / "progress.json", {}) or {}
        if progress.get("state") not in ("paused", "stopped", "completed", "failed"):
            progress["state"] = want
            progress["message"] = ("Stopped by website after worker timeout." if want == "stopped"
                                   else "Paused by website after worker timeout.")
            progress["updated"] = now_iso()
            atomic_json(run_dir / "progress.json", progress)
        run["state"] = progress.get("state") or want
        if run.get("sessions"):
            run["sessions"][-1]["state"] = run["state"]
            run["sessions"][-1]["finished"] = progress.get("updated") or now_iso()
        self._update_run(run_dir, run)
        try:
            (run_dir / "control.json").unlink()
        except Exception:
            pass
        return {"ok": progress.get("state") == want, "action": action, "run": self._build_view(run_dir, run),
                "warning": "Worker did not answer the control file in time and was terminated."}

    def resume(self, run_id, body=None):
        body = body if isinstance(body, dict) else {}
        run_dir = self._run_dir(run_id)
        run = read_json(run_dir / RUN_FILE)
        if not isinstance(run, dict):
            raise FileNotFoundError(f"run record is missing: {run_id}")
        run = self._sync_state(run_dir, run)
        state = run.get("state")
        if state == "running":
            raise ValueError("run is already running")
        if state == "completed":
            raise ValueError("run is already completed; start a new run to train more")
        progress = read_json(run_dir / "progress.json", {}) or {}
        step = int(progress.get("step") or 0)
        old_target = int(run.get("target_steps") or step or 1)
        target = old_target
        if body.get("target_steps") is not None:
            try:
                target = int(body["target_steps"])
            except Exception:
                raise ValueError("target_steps must be a whole number")
            if not (1 <= target <= 100000):
                raise ValueError("target_steps must be between 1 and 100000")
            if target <= step:
                raise ValueError(f"target_steps must be greater than the saved step {step}")
        if run.get("engine") == "local" and not (run.get("trainer_command") or self.local_command):
            raise ValueError("Local trainer is not set up in config/finetune.json")
        try:
            (run_dir / "control.json").unlink()
        except Exception:
            pass
        # Pass 142w: save the old records so a failed spawn restores them.
        prev_run = json.loads(json.dumps(run))
        prev_progress_raw = ((run_dir / "progress.json").read_text(encoding="utf-8")
                             if (run_dir / "progress.json").is_file() else None)
        session = int(run.get("current_session") or len(run.get("sessions") or [])) + 1
        run["current_session"] = session
        run["target_steps"] = target
        if body.get("name"):
            run["name"] = str(body["name"]).strip()[:120]
        run["sessions"] = list(run.get("sessions") or []) + [{
            "session": session, "started": now_iso(), "start_step": step,
            "target_steps": target, "state": "running"}]
        run["state"] = "running"
        atomic_json(run_dir / "progress.json", {
            "state": "running", "step": step, "target_steps": target,
            "percent": round(100.0 * step / max(1, target), 1),
            "loss": progress.get("loss"), "elapsed_s": progress.get("elapsed_s") or 0.0,
            "session": session, "updated": now_iso(),
            "message": f"Resuming at step {step + 1}", "last_checkpoint": progress.get("last_checkpoint"),
        })
        with open(run_dir / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"event": "resume_requested", "time": now_iso(), "session": session,
                                "start_step": step, "target_steps": target}, ensure_ascii=False) + "\n")
        self._update_run(run_dir, run)
        try:
            proc = self._spawn(run_dir, run)
        except Exception as e:
            # Pass 142w: a failed spawn restores the previous run and progress files.
            atomic_json(run_dir / RUN_FILE, prev_run)
            if prev_progress_raw is not None:
                (run_dir / "progress.json").write_text(prev_progress_raw, encoding="utf-8")
            else:
                try:
                    (run_dir / "progress.json").unlink()
                except Exception:
                    pass
            with open(run_dir / "events.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"event": "resume_failed", "time": now_iso(),
                                    "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False) + "\n")
            raise ValueError(f"Could not start the trainer worker: {type(e).__name__}: {e}") from e
        run["worker_pid"] = proc.pid
        run["worker_created"] = tc.process_creation_time(proc.pid)
        self._update_run(run_dir, run)
        return {"ok": True, "run": self._build_view(run_dir, run)}

    def _kill_pid(self, pid, run_dir=None):
        try:
            pid = int(pid)
        except Exception:
            return False
        if pid <= 0 or not pid_alive(pid):
            return False
        if run_dir is not None:
            # Pass 142w: one worker-stop ownership check shared with Stop-Bubba.
            try:
                import stop_bubba as sb
                saved = read_json(Path(run_dir) / RUN_FILE, {}) or {}
                owned, why_own = tc.worker_owned_by_run(pid, run_dir, sys.executable, sb.process_info(pid),
                                                        created=saved.get("worker_created"))
            except Exception as e:
                owned, why_own = False, f"ownership check failed: {e}"
            if not owned:
                print(f"refuse worker kill pid={pid}: {why_own}", flush=True)
                return False
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=8)
            else:
                os.kill(pid, 15)
                time.sleep(0.3)
                if pid_alive(pid):
                    os.kill(pid, 9)
        except Exception:
            pass
        return not pid_alive(pid)

    def shutdown(self):
        """Stop active workers so no child process is left when the site stops.

        Scans saved runs too, so a worker that outlived an earlier website
        process (not in this instance's process table) is stopped as well.
        """
        stopped = []
        run_ids = list(self._procs.keys())
        if self.runs_dir.is_dir():
            for d in sorted(self.runs_dir.iterdir(), key=lambda x: x.name):
                if d.is_dir() and RUN_ID_RE.match(d.name) and d.name not in run_ids:
                    run = read_json(d / RUN_FILE)
                    if isinstance(run, dict) and run.get("state") == "running":
                        run_ids.append(d.name)
        for run_id in run_ids:
            run_dir = self.runs_dir / run_id
            run_before = read_json(run_dir / RUN_FILE, {}) or {}
            pid_before = run_before.get("worker_pid")
            try:
                self.control(run_id, "stop", wait_s=35.0)
                stopped.append(run_id)
            except Exception:
                try:
                    proc = self._procs.pop(run_id, None)
                    if proc is not None and proc.poll() is None:
                        proc.terminate()
                except Exception:
                    pass
                if pid_before and pid_alive(pid_before):
                    if self._kill_pid(pid_before, run_dir=run_dir):
                        stopped.append(run_id)
        return stopped


def _python_file_ok(path):
    """True when the training Python exists and looks runnable (small file check, no run)."""
    try:
        if path is None or not path.is_file() or path.stat().st_size <= 0:
            return False
        if path.suffix.lower() == ".exe":
            with open(path, "rb") as f:
                return f.read(2) == b"MZ"
        return os.access(path, os.X_OK)
    except OSError:
        return False


def _package_ok(dirs, mod):
    """True when a non-empty package folder or module file sits in a package folder."""
    for d in dirs or []:
        pkg = d / mod
        init = pkg / "__init__.py"
        top = d / (mod + ".py")
        try:
            if pkg.is_dir() and init.is_file() and init.stat().st_size > 0:
                return True
            if top.is_file() and top.stat().st_size > 0:
                return True
        except OSError:
            pass
    return False


def _sync_view_sessions(view, state, progress):
    """Keep a view's last session state consistent when a read races a worker update."""
    sessions = view.get("sessions") or []
    if not sessions or not state or state == "running":
        return
    if sessions[-1].get("state") != state:
        view["sessions"] = [dict(s) for s in sessions]
        view["sessions"][-1]["state"] = state
        view["sessions"][-1]["finished"] = (progress or {}).get("updated") or now_iso()
