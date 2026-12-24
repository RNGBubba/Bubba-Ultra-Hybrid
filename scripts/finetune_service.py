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
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402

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
        self.local_command = cfg.get("local_trainer_command")
        # Folders are created on first save or run so reading options leaves no files behind.
        self._procs = {}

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

    def options(self):
        sysinfo = {"gpu": gpu_status(), "ram": ram_status()}
        local_ok = bool(self.local_command)
        return {
            "ok": True, "time": now_iso(),
            "system": sysinfo,
            "platform": {"os": os.name, "sys_platform": sys.platform, "drives": browse_drives()},
            "models": self.list_models(), "models_dir": str(self.models_dir),
            "datasets": self.list_datasets(), "datasets_dir": str(self.datasets_dir),
            "runs_dir": str(self.runs_dir),
            "engines": [
                {"id": "dry_run", "name": "Dry run", "available": True, "uses_ram": False,
                 "note": "Loads no model. Writes progress and text checkpoints so you can check the whole flow."},
                {"id": "local", "name": "Local trainer", "available": local_ok, "uses_ram": True,
                 "note": ("Runs the trainer command from config/finetune.json. Needs the GPU." if local_ok
                          else "Not set up yet: add local_trainer_command in config/finetune.json. Needs the GPU.")},
            ],
            "context": {"min": self.context_min, "max": self.context_max,
                        "presets": self.context_presets, "default": self.default_context},
            "ram_budget": {"default_pct": self.ram_default_pct, "max_pct": self.ram_max_pct},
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
        name = body.get("model") or body.get("model_name") or ""
        size = None
        if isinstance(name, str) and name.strip():
            try:
                _, size = self.resolve_model(name)
            except ValueError:
                size = body.get("model_bytes") if isinstance(body.get("model_bytes"), (int, float)) else None
        elif isinstance(body.get("model_bytes"), (int, float)):
            size = int(body["model_bytes"])
        ctx = body.get("context", self.default_context)
        try:
            ctx = int(ctx)
        except Exception:
            raise ValueError("context must be a whole number of tokens")
        if not (self.context_min <= ctx <= self.context_max):
            raise ValueError(f"context must be between {self.context_min} (4k) and {self.context_max} (256k) tokens")
        gpu = gpu_status()
        settings = settings_defaults(size, ctx, gpu)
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
        return {"ok": True, "model": str(name), "model_bytes": size, "context": ctx,
                "settings": settings, "gpu": gpu, "ram": ram_status(), "notes": notes}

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

    def _validate_settings(self, raw, target_default=True):
        raw = raw if isinstance(raw, dict) else {}
        out = {}
        def as_int(key, default, lo, hi):
            val = raw.get(key, default)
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
        lr = raw.get("learning_rate", 0.0002)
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
        proc = subprocess.Popen([sys.executable, "-B", str(worker), "--run-dir", str(run_dir)], **kwargs)
        log.close()
        self._procs[run["run_id"]] = proc
        return proc

    def _update_run(self, run_dir, run):
        run["updated"] = now_iso()
        atomic_json(run_dir / RUN_FILE, run)

    def start_run(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        engine = str(body.get("engine") or "dry_run").strip().lower()
        if engine not in ("dry_run", "local"):
            raise ValueError("engine must be dry_run or local")
        if engine == "local" and not self.local_command:
            raise ValueError("Local trainer is not set up. Add local_trainer_command to config/finetune.json. Use the dry run now, or set the command when a trainer is installed.")
        model_path, model_bytes = self.resolve_model(body.get("model"))
        dataset_path = self.resolve_dataset(body.get("dataset"))
        summary = dataset_summary(dataset_path)
        try:
            context = int(body.get("context", self.default_context))
        except Exception:
            raise ValueError("context must be a whole number of tokens")
        if not (self.context_min <= context <= self.context_max):
            raise ValueError(f"context must be between {self.context_min} (4k) and {self.context_max} (256k) tokens")
        settings = self._validate_settings(body.get("settings"))
        name = body.get("name")
        if not isinstance(name, str) or not name.strip():
            name = Path(str(body.get("model"))).stem + " on " + summary["name"]
        name = name.strip()[:120]
        output_root = self._resolve_output(body.get("output_dir"))
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        run_id = self._new_run_id()
        run_dir = self.runs_dir / run_id
        run_dir.mkdir(parents=True)
        checkpoints_dir = (output_root / run_id / "checkpoints") if output_root else (run_dir / "checkpoints")
        checkpoints_dir.mkdir(parents=True, exist_ok=True)
        run = {
            "format": "bubba-finetune-run-v1",
            "run_id": run_id, "name": name, "created": now_iso(), "updated": now_iso(),
            "engine": engine, "dry_run": engine == "dry_run",
            "model": {"path": str(model_path), "name": model_path.name, "bytes": model_bytes},
            "dataset": {k: summary[k] for k in ("name", "path", "bytes", "format", "examples_count",
                                                 "characters", "estimated_tokens", "modified")},
            "context": context, "settings": settings, "target_steps": settings["target_steps"],
            "output_root": str(output_root) if output_root else None,
            "checkpoints_dir": str(checkpoints_dir),
            "state": "running", "current_session": 1, "worker_pid": None,
            "sessions": [{"session": 1, "started": now_iso(), "start_step": 0,
                          "target_steps": settings["target_steps"], "state": "running"}],
            "trainer_command": self.local_command if engine == "local" else None,
            "note": ("Dry run: no model load, no GPU work, text checkpoints only."
                     if engine == "dry_run" else "Local trainer command from config/finetune.json."),
        }
        atomic_json(run_dir / "dataset_plan.json", {
            "format": "bubba-finetune-dataset-plan-v1", "dataset": summary,
            "context": context,
            "estimated_chunks_per_epoch": max(1, (summary["estimated_tokens"] + context - 1) // context),
            "note": "Plan made at run start. Estimated tokens use about 4 characters per token.",
        })
        atomic_json(run_dir / "progress.json", {
            "state": "running", "step": 0, "target_steps": settings["target_steps"],
            "percent": 0.0, "loss": None, "elapsed_s": 0.0, "session": 1,
            "updated": now_iso(), "message": "Starting step 1", "last_checkpoint": None,
        })
        with open(run_dir / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"event": "run_created", "time": now_iso(), "run_id": run_id,
                                "engine": engine}, ensure_ascii=False) + "\n")
        proc = self._spawn(run_dir, run)
        run["worker_pid"] = proc.pid
        self._update_run(run_dir, run)
        return {"ok": True, "run": self._build_view(run_dir, run)}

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

    def _build_view(self, run_dir, run):
        progress = read_json(run_dir / "progress.json", {}) or {}
        view = dict(run)
        state = progress.get("state") or run.get("state") or "stopped"
        view["state"] = state
        view["progress"] = progress
        view["checkpoints"] = self._checkpoint_list(run)
        view["checkpoint_count"] = len(view["checkpoints"])
        view["run_dir"] = str(run_dir)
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
        return run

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
        # Last resort: terminate the worker so no process is left behind.
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
        elif pid and pid_alive(pid):
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"],
                                   capture_output=True, timeout=8)
                else:
                    os.kill(int(pid), 15)
            except Exception:
                pass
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
        if run.get("engine") == "local" and not self.local_command:
            raise ValueError("Local trainer is not set up in config/finetune.json")
        try:
            (run_dir / "control.json").unlink()
        except Exception:
            pass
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
        proc = self._spawn(run_dir, run)
        run["worker_pid"] = proc.pid
        self._update_run(run_dir, run)
        return {"ok": True, "run": self._build_view(run_dir, run)}

    def _kill_pid(self, pid):
        try:
            pid = int(pid)
        except Exception:
            return
        if pid <= 0 or not pid_alive(pid):
            return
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
                self.control(run_id, "stop", wait_s=3.0)
                stopped.append(run_id)
            except Exception:
                try:
                    proc = self._procs.pop(run_id, None)
                    if proc is not None and proc.poll() is None:
                        proc.terminate()
                except Exception:
                    pass
                if pid_before and pid_alive(pid_before):
                    self._kill_pid(pid_before)
                    stopped.append(run_id)
        return stopped
