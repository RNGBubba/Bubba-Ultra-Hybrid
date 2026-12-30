#!/usr/bin/env python3
"""Guided first-start setup for BubbaAI.

A new copy with no completed setup marker gets plain questions before the
stack starts: where to keep models and data, whether to install missing
requirements, whether to download the model files with the download scripts,
and the few other items needed before the first start. Every answer is saved
in config/setup.json after each step, so a stopped or restarted run continues
from where it stopped instead of asking again. Later runs go straight to the
normal start when config/setup.json says first_start_done is true.

The chosen folder becomes paths.json data_root. All writable folders (models,
logs, data, memory, jspace, graph, backups, temp) are made inside it, and the
config files are updated to point there. The shipped program folders (tools,
website, vault) stay where they were shipped. Nothing is deleted. An existing
config file is backed up before it changes, and only after the user says yes.
"""
import argparse
import importlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402

SETUP_VERSION = 1
SETUP_FILE_NAME = "setup.json"
GIB = 1024 ** 3
MODEL_SPACE_NOTE_GIB = 16
CONFIG_FILES = ("paths.json", "drafter.json", "ornith.json", "memory.json",
                "jspace.json", "graph.json", "website.json", "freedive.json",
                "finetune.json")

# Test seams: tests can replace these without touching the real console.
ECHO_OUTPUT = True
PROMPTS = []
INPUT_LINES = None
RUN_COMMAND = subprocess.run


def say(text=""):
    if ECHO_OUTPUT:
        print(text, flush=True)


def reset_io(lines=None, echo=False):
    """Replace console input for tests. Returns the old values."""
    global INPUT_LINES, ECHO_OUTPUT, PROMPTS
    old = (INPUT_LINES, ECHO_OUTPUT, list(PROMPTS))
    INPUT_LINES = list(lines) if lines is not None else None
    ECHO_OUTPUT = echo
    PROMPTS = []
    return old


def restore_io(old):
    global INPUT_LINES, ECHO_OUTPUT, PROMPTS
    if isinstance(old, tuple):
        INPUT_LINES, ECHO_OUTPUT, PROMPTS = old
    else:
        INPUT_LINES, ECHO_OUTPUT, PROMPTS = old[0], old[1], list(old[2])


def read_line(prompt=""):
    """Read one line from the test queue or the real console."""
    PROMPTS.append(prompt)
    if ECHO_OUTPUT:
        sys.stdout.write(prompt)
        sys.stdout.flush()
    if INPUT_LINES is not None:
        if not INPUT_LINES:
            if ECHO_OUTPUT:
                sys.stdout.write("\n")
            return None
        line = INPUT_LINES.pop(0)
        if ECHO_OUTPUT:
            sys.stdout.write(str(line) + "\n")
            sys.stdout.flush()
        return str(line)
    line = sys.stdin.readline()
    if line == "":
        return None
    return line.rstrip("\r\n")


def ask_text(prompt, default=""):
    line = read_line(prompt)
    if line is None or str(line).strip() == "":
        return default
    return str(line).strip()


def ask_yes_no(prompt, default=True):
    suffix = "[Y/n]" if default else "[y/N]"
    while True:
        line = read_line(f"{prompt} {suffix} ")
        if line is None or str(line).strip() == "":
            return default
        low = str(line).strip().lower()
        if low in ("y", "yes"):
            return True
        if low in ("n", "no"):
            return False
        say("Please type y or n, or press Enter for the default.")


def _as_posix(path):
    return str(Path(path)).replace("\\", "/")


def _atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_json(path, data):
    _atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def load_state(setup_file):
    try:
        data = json.loads(Path(setup_file).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"version": SETUP_VERSION, "first_start_done": False, "data_root": "",
            "answers": {}, "completed": [], "step": "folder"}


def save_state(setup_file, state):
    write_json(setup_file, state)


def parse_setup_flags(argv):
    """Pull setup-only flags out of a start script argument list."""
    force = False
    models_dir = None
    rest = []
    i = 0
    argv = list(argv or [])
    while i < len(argv):
        a = argv[i]
        if a in ("--first-start", "--setup"):
            force = True
        elif a == "--models-dir":
            if i + 1 >= len(argv):
                raise SystemExit("--models-dir needs a folder path after it")
            models_dir = argv[i + 1]
            i += 1
        elif a.startswith("--models-dir="):
            models_dir = a.split("=", 1)[1]
        else:
            rest.append(a)
        i += 1
    return {"force": force, "models_dir": models_dir, "rest": rest}


def setup_paths(install_root=None, paths_file=None):
    root = Path(install_root or bp.INSTALL_ROOT).resolve()
    if paths_file is None:
        paths_file = os.environ.get("BUBBA_PATHS") or (root / "config" / "paths.json")
    paths_file = Path(paths_file)
    return root, paths_file, paths_file.with_name(SETUP_FILE_NAME)


def existing_folder(paths_file, install_root):
    """Return the folder already named in paths.json when it exists."""
    try:
        raw = json.loads(Path(paths_file).read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(raw, dict):
        return None
    value = raw.get("data_root")
    if not value:
        return None
    p = Path(str(value))
    if not p.is_absolute():
        p = Path(install_root) / p
    return p.resolve() if p.is_dir() else None


def normalize_folder(value, install_root):
    """Turn an answer into a local absolute folder path, or raise SetupError."""
    text = str(value or "").strip().strip('"')
    if not text:
        raise SetupError("Please give a folder path.")
    text = os.path.expanduser(os.path.expandvars(text))
    if bp.is_unc_path(text):
        raise SetupError("Network folders are not supported. Pick a local folder on any drive.")
    p = Path(text)
    if not p.is_absolute():
        p = (Path(install_root) / p).resolve()
    if p.exists() and not p.is_dir():
        raise SetupError(f"That path is a file, not a folder: {p}")
    resolved = p.resolve()
    if resolved.parent == resolved:
        raise SetupError("Pick a folder inside a drive, not the drive root itself.")
    try:
        home = Path.home().resolve()
    except Exception:
        home = None
    if home is not None and resolved == home:
        raise SetupError("Pick a folder inside your user folder, not the user folder itself.")
    if os.name == "nt":
        low = os.path.normcase(str(resolved))
        drive = os.path.splitdrive(low)[0]
        if low in (drive + "\\", drive):
            raise SetupError("Pick a folder inside a drive, not the drive root itself.")
        blocked = [os.path.normcase(str(Path(drive + "\\" + name).resolve()))
                   for name in ("Windows", "Program Files", "Program Files (x86)", "ProgramData")]
        blocked += [os.path.normcase(str(Path(drive + "\\Users").resolve()))]
        if home is not None:
            blocked.append(os.path.normcase(str(home)))
        for b in blocked:
            if low == b or (low.startswith(b + "\\") and b != os.path.normcase(str(home))
                            and not b.endswith(os.path.normcase("\\users"))):
                raise SetupError(f"That is a system or user-profile folder, not a data folder: {resolved}")
        if home is not None and low == os.path.normcase(str(home)):
            raise SetupError("Pick a folder inside your user folder, not the user folder itself.")
    return p


class SetupError(Exception):
    pass


class SetupStop(Exception):
    """Raised when setup saved progress and must stop before the stack start."""

    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Requirements
# ---------------------------------------------------------------------------

def requirement_packages(install_root):
    """Read package names from requirements.txt (the one requirements list)."""
    path = Path(install_root) / "requirements.txt"
    names = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return names
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        if " @ " in line:
            name = line.split(" @ ", 1)[0]
        else:
            m = re.match(r"^([A-Za-z0-9_.-]+)", line)
            name = m.group(1) if m else ""
        name = name.split("[", 1)[0].strip()
        if name:
            names.append(name)
    return names


def _dist_installed(name, target_dir=None):
    want = re.sub(r"[-_.]+", "-", name).lower()
    try:
        if target_dir and Path(target_dir).is_dir():
            for dist in importlib.metadata.distributions(path=[str(target_dir)]):
                dname = dist.metadata.get("Name") if dist.metadata else None
                if dname and re.sub(r"[-_.]+", "-", dname).lower() == want:
                    return True
        dist = importlib.metadata.distribution(name)
        if dist is not None:
            return True
    except Exception:
        pass
    return False


def _tools_missing(install_root):
    """Return missing tool file lines for the selected install folder."""
    try:
        main_mod = sys.modules.get("__main__")
        if (main_mod is not None and Path(getattr(main_mod, "__file__", "")).resolve()
                == Path(__file__).resolve().parent.joinpath("start_bubba.py").resolve()
                and hasattr(main_mod, "tool_files_missing")):
            return list(main_mod.tool_files_missing())
    except Exception:
        pass
    try:
        import start_bubba as sb  # noqa: E402
        return list(sb.tool_files_missing())
    except Exception as e:
        return [f"tool check could not run: {e}"]


def check_requirements(install_root, data_root=None):
    """Return a list of requirement rows for the first start."""
    rows = []
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    rows.append({"id": "python", "label": "Python 3.12 or newer", "ok": sys.version_info >= (3, 12),
                 "detail": f"found Python {ver}", "auto": False,
                 "hint": "Install Python 3.12 or newer and tick Add python.exe to PATH."})
    curl = shutil.which("curl") or shutil.which("curl.exe")
    rows.append({"id": "curl", "label": "curl (used by the model download script)", "ok": bool(curl),
                 "detail": f"found {curl}" if curl else "not found on PATH", "auto": False,
                 "hint": "Install curl, or use another computer to fetch the model files."})
    missing_tools = _tools_missing(install_root)
    rows.append({"id": "tools", "label": "Bundled tool files (llama-server, llama-swap and DLLs)",
                 "ok": not missing_tools,
                 "detail": "all present" if not missing_tools else
                           f"{len(missing_tools)} missing, first: {missing_tools[0]}",
                 "auto": False,
                 "hint": "Restore the tools folder (Git LFS pull or the release archives named in START.md)."})
    smi = shutil.which("nvidia-smi") or shutil.which("nvidia-smi.exe")
    gpu_ok = False
    gpu_detail = "nvidia-smi not found on PATH"
    if smi:
        try:
            proc = subprocess.run([smi, "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                  capture_output=True, text=True, timeout=8)
            if proc.returncode == 0 and (proc.stdout or "").strip():
                gpu_ok = True
                gpu_detail = (proc.stdout or "").strip().splitlines()[0]
            else:
                gpu_detail = "nvidia-smi found but did not answer"
        except Exception as e:
            gpu_detail = f"nvidia-smi check failed: {type(e).__name__}"
    rows.append({"id": "gpu", "label": "NVIDIA GPU and driver (needed to load models)",
                 "ok": gpu_ok, "detail": gpu_detail, "auto": False,
                 "hint": "Install the current NVIDIA driver for your card. The site can still start without it."})
    target = (Path(data_root) / "python-packages") if data_root else None
    pkgs = requirement_packages(install_root)
    missing_pkgs = [p for p in pkgs if not _dist_installed(p, target)]
    rows.append({"id": "packages", "label": "Python packages for the Fine-tuner and benchmarks",
                 "ok": not missing_pkgs,
                 "detail": "all installed" if not missing_pkgs else
                           f"{len(missing_pkgs)} missing: {', '.join(missing_pkgs)}",
                 "auto": bool(missing_pkgs), "packages": missing_pkgs,
                 "hint": "Run: python -m pip install -r requirements.txt"})
    return rows


def print_requirements(rows):
    say("Checking this PC for the things BubbaAI needs:")
    for row in rows:
        mark = "[ok]     " if row["ok"] else "[missing]"
        say(f"  {mark} {row['label']}: {row['detail']}")
        if not row["ok"] and not row.get("auto"):
            say(f"           {row.get('hint', '') or 'Please install this yourself.'}")


def ensure_package_path(data_root):
    target = Path(data_root) / "python-packages"
    if not target.is_dir():
        return None
    s = str(target)
    if s not in sys.path:
        sys.path.insert(0, s)
    old = os.environ.get("PYTHONPATH", "")
    parts = [p for p in old.split(os.pathsep) if p]
    if s not in parts:
        os.environ["PYTHONPATH"] = os.pathsep.join([s] + parts)
    return target


def install_requirements(install_root, data_root, missing_packages, runner=None):
    """Install missing packages into <data_root>/python-packages with pip.

    Returns {"status": "ok"|"restart"|"failed"|"no_packages", "tail": text}.
    """
    if not missing_packages:
        return {"status": "no_packages", "tail": ""}
    runner = runner or RUN_COMMAND
    req = Path(install_root) / "requirements.txt"
    if not req.is_file():
        return {"status": "failed", "tail": f"requirements file not found: {req}"}
    target = Path(data_root) / "python-packages"
    target.mkdir(parents=True, exist_ok=True)
    logs = Path(data_root) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / "setup-requirements-install.log"
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
           "--target", str(target), "-r", str(req)]
    say("Installing missing Python packages into: " + str(target))
    say("  " + " ".join(cmd))
    try:
        proc = runner(cmd, capture_output=True, text=True, timeout=3600)
        rc = proc.returncode
        out = (proc.stdout or "") + (proc.stderr or "")
    except Exception as e:
        rc = 1
        out = f"pip could not run: {type(e).__name__}: {e}"
    with open(log_path, "a", encoding="utf-8", errors="replace") as f:
        f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} rc={rc} ===\n")
        f.write(out[-8000:] + "\n")
    tail = "\n".join(out.strip().splitlines()[-8:])
    if out.strip() and rc == 0:
        say(tail)
    if rc in (3010, 1641) or re.search(r"restart (?:is )?(?:required|your computer)", out, re.I):
        return {"status": "restart", "tail": tail}
    if rc != 0:
        return {"status": "failed", "tail": tail}
    ensure_package_path(data_root)
    return {"status": "ok", "tail": tail}


# ---------------------------------------------------------------------------
# Other setup questions
# ---------------------------------------------------------------------------

def free_space(path):
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free
    except Exception:
        return 0


def ports_in_use():
    import service_guard as sg  # noqa: E402
    busy = []
    for port in sorted(sg.PORTS.values()):
        if sg.port_open(port):
            busy.append((port, sg.port_owner(port)))
    return busy


def call_download_script(install_root, target, launcher=None):
    """Call the existing download script; it stays the one place with download logic."""
    root = Path(install_root)
    launcher = launcher if launcher is not None else os.environ.get("BUBBA_LAUNCHER", "")
    use_sh = (launcher == "sh") or (os.name != "nt")
    if use_sh:
        script = root / "download-bubba.sh"
        if not script.is_file():
            say(f"[FAIL] download script not found: {script}")
            return 1
        bash = shutil.which("bash") or "bash"
        cmd = [bash, str(script), str(target)]
        env = dict(os.environ)
        env.setdefault("BUBBA_LAUNCHER", "sh")
        shown = " ".join(cmd)
    else:
        script = root / "download-bubba.cmd"
        if not script.is_file():
            say(f"[FAIL] download script not found: {script}")
            return 1
        # cmd /c splits a list of arguments at spaces, so pass one quoted line.
        cmd = f'cmd /c ""{script}" "{target}""'
        env = None
        shown = cmd
    say("Calling the download script: " + shown)
    try:
        proc = subprocess.run(cmd, cwd=str(root), env=env)
        return int(proc.returncode)
    except Exception as e:
        say(f"[FAIL] could not run the download script: {type(e).__name__}: {e}")
        return 1


# ---------------------------------------------------------------------------
# Config update and folders
# ---------------------------------------------------------------------------

def _map_model_path(value, models_dir, old_models_dir=None):
    if not isinstance(value, str):
        return value
    low = value.replace("\\", "/")
    if low == "models":
        return _as_posix(models_dir)
    if low.startswith("models/"):
        return _as_posix(Path(models_dir) / low[len("models/"):])
    if old_models_dir:
        old_low = _as_posix(Path(old_models_dir).resolve()).rstrip("/").lower() + "/"
        if low.lower().startswith(old_low):
            return _as_posix(Path(models_dir) / low[len(old_low):])
    return value


def _load_cfg(config_dir, name):
    path = Path(config_dir) / name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _write_cfg(config_dir, name, data):
    write_json(Path(config_dir) / name, data)


def update_configs(install_root, config_dir, data_root, answers=None, backup=True):
    """Create folders inside data_root and write absolute paths into configs."""
    install_root = Path(install_root).resolve()
    config_dir = Path(config_dir)
    home = Path(data_root).resolve()
    answers = answers or {}
    models_dir = home / "models"
    dirs = [home, models_dir, home / "logs", home / "data", home / "data" / "website",
            home / "data" / "website" / "finetune" / "runs",
            home / "data" / "website" / "finetune" / "datasets",
            home / "data" / "freedive", home / "data" / "freedive" / "home",
            home / "data" / "freedive" / "cache", home / "data" / "freedive" / "tmp",
            home / "data" / "freedive" / "models", home / "data" / "freedive" / "shots",
            home / "memory", home / "jspace", home / "graph", home / "backups",
            home / "backups" / "config-history", home / "temp"]
    if answers.get("fine_tune_setup"):
        hf = answers.get("hf_base_folder")
        ds = answers.get("datasets_folder")
        if hf:
            dirs.append(Path(hf))
        if ds:
            dirs.append(Path(ds))
    for d in dirs:
        p = Path(d)
        if p.exists() and not p.is_dir():
            raise SetupError(f"Needed a folder but found a file: {p}")
        p.mkdir(parents=True, exist_ok=True)

    targets = [config_dir / n for n in CONFIG_FILES] + [config_dir / "llama-swap.yaml"]
    backup_dir = None
    if backup:
        existing = [p for p in targets if p.is_file()]
        if existing:
            stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
            backup_dir = home / "backups" / f"setup-config-{stamp}"
            backup_dir.mkdir(parents=True, exist_ok=True)
            for p in existing:
                shutil.copy2(p, backup_dir / p.name)

    raw_paths = _load_cfg(config_dir, "paths.json") or {}
    old_models_dir = None
    old_models = raw_paths.get("models")
    if old_models:
        old_p = Path(str(old_models))
        if not old_p.is_absolute():
            old_p = install_root / old_p
        old_models_dir = old_p.resolve()
    comment = raw_paths.get("_comment") or (
        "Single source of every BubbaAI folder. root is the install folder; "
        "data_root is the folder chosen at first start; folder keys point inside it.")
    paths_data = {
        "_comment": comment,
        "root": ".",
        "data_root": _as_posix(home),
        "models": _as_posix(models_dir),
        "tools": raw_paths.get("tools") or "tools",
        "data": _as_posix(home / "data"),
        "memory": _as_posix(home / "memory"),
        "jspace": _as_posix(home / "jspace"),
        "graph": _as_posix(home / "graph"),
        "logs": _as_posix(home / "logs"),
        "backups": _as_posix(home / "backups"),
        "vault": raw_paths.get("vault") or "vault",
        "website": raw_paths.get("website") or "website",
        "temp": _as_posix(home / "temp"),
    }
    _write_cfg(config_dir, "paths.json", paths_data)

    drafter = _load_cfg(config_dir, "drafter.json")
    if drafter:
        for slot in (drafter.get("models") or {}).values():
            if isinstance(slot, dict) and "path" in slot:
                slot["path"] = _map_model_path(slot["path"], models_dir, old_models_dir)
        drafting = drafter.get("drafting")
        if isinstance(drafting, dict) and drafting.get("mtp_head"):
            drafting["mtp_head"] = _map_model_path(drafting["mtp_head"], models_dir, old_models_dir)
        _write_cfg(config_dir, "drafter.json", drafter)

    ornith = _load_cfg(config_dir, "ornith.json")
    if ornith:
        if ornith.get("model"):
            ornith["model"] = _map_model_path(ornith["model"], models_dir, old_models_dir)
        if ornith.get("lora"):
            ornith["lora"] = _map_model_path(ornith["lora"], models_dir, old_models_dir)
        _write_cfg(config_dir, "ornith.json", ornith)

    memory = _load_cfg(config_dir, "memory.json")
    if memory and isinstance(memory.get("service"), dict):
        svc = memory["service"]
        svc["data_dir"] = _as_posix(home / "memory")
        svc["database"] = _as_posix(home / "memory" / "memory.db")
        svc["log_file"] = _as_posix(home / "logs" / "phase5-memory-service.log")
        svc["request_log"] = _as_posix(home / "logs" / "phase5-memory-requests.jsonl")
        for model in (memory.get("models") or {}).values():
            if isinstance(model, dict) and model.get("path"):
                model["path"] = _map_model_path(model["path"], models_dir, old_models_dir)
        _write_cfg(config_dir, "memory.json", memory)

    jspace = _load_cfg(config_dir, "jspace.json")
    if jspace and isinstance(jspace.get("service"), dict):
        svc = jspace["service"]
        svc["data_dir"] = _as_posix(home / "jspace")
        svc["log_file"] = _as_posix(home / "logs" / "phase6-jspace-service.log")
        svc["request_log"] = _as_posix(home / "logs" / "phase6-jspace-requests.jsonl")
        _write_cfg(config_dir, "jspace.json", jspace)

    graph = _load_cfg(config_dir, "graph.json")
    if graph and isinstance(graph.get("service"), dict):
        svc = graph["service"]
        svc["data_dir"] = _as_posix(home / "graph")
        svc["database"] = _as_posix(home / "graph" / "graph.db")
        svc["log_file"] = _as_posix(home / "logs" / "phase7-graph-service.log")
        svc["request_log"] = _as_posix(home / "logs" / "phase7-graph-requests.jsonl")
        _write_cfg(config_dir, "graph.json", graph)

    website = _load_cfg(config_dir, "website.json")
    if website and isinstance(website.get("service"), dict):
        svc = website["service"]
        svc["data_dir"] = _as_posix(home / "data" / "website")
        svc["log_file"] = _as_posix(home / "logs" / "phase8-website-service.log")
        svc["request_log"] = _as_posix(home / "logs" / "phase8-website-requests.jsonl")
        _write_cfg(config_dir, "website.json", website)

    freedive = _load_cfg(config_dir, "freedive.json")
    if freedive:
        fd = home / "data" / "freedive"
        freedive["dataDir"] = _as_posix(fd)
        freedive["homeDir"] = _as_posix(fd / "home")
        freedive["cacheDir"] = _as_posix(fd / "cache")
        freedive["tempDir"] = _as_posix(fd / "tmp")
        freedive["modelsDir"] = _as_posix(fd / "models")
        freedive["shotsDir"] = _as_posix(fd / "shots")
        _write_cfg(config_dir, "freedive.json", freedive)

    finetune = _load_cfg(config_dir, "finetune.json")
    if finetune:
        finetune["models_dir"] = _as_posix(models_dir)
        ds = answers.get("datasets_folder")
        if ds:
            finetune["datasets_subdir"] = _as_posix(Path(ds).resolve())
        hf = answers.get("hf_base_folder") if answers.get("fine_tune_setup") else None
        if hf:
            hf_root = Path(hf).resolve()
            hf_root.mkdir(parents=True, exist_ok=True)
            finetune["hf_base_root"] = _as_posix(hf_root)
            targets = finetune.get("targets")
            if isinstance(targets, dict):
                for tcfg in targets.values():
                    if not isinstance(tcfg, dict):
                        continue
                    rel = str(tcfg.get("base_hf") or "").strip()
                    if not rel:
                        continue
                    rel_p = Path(rel)
                    if rel_p.is_absolute():
                        sub = rel_p.name
                    elif rel_p.parts[:2] == ("training", "base") and len(rel_p.parts) > 2:
                        sub = Path(*rel_p.parts[2:])
                    else:
                        sub = rel_p
                    dest = hf_root / sub
                    dest.mkdir(parents=True, exist_ok=True)
                    tcfg["base_hf"] = _as_posix(dest)
        _write_cfg(config_dir, "finetune.json", finetune)

    gen_note = ""
    gen_ok = False
    gen_pending = False
    gen = install_root / "scripts" / "phase3_slot_config.py"
    if gen.is_file():
        try:
            proc = subprocess.run([sys.executable, "-B", str(gen)], cwd=str(install_root),
                                  capture_output=True, text=True, timeout=180)
            out = ((proc.stdout or "") + (proc.stderr or "")).strip()
            if proc.returncode == 0:
                gen_note = "llama-swap.yaml updated for the chosen folder."
                gen_ok = True
            elif not any(models_dir.glob("*.gguf")):
                gen_note = ("Model files are not in the models folder yet, so llama-swap.yaml was "
                            "left as shipped. Run the download script later, then Start again; "
                            "the config will be updated on that start.")
                gen_pending = True
            else:
                raise SetupError("phase3_slot_config.py failed after setup: " + out[-1200:])
        except SetupError:
            raise
        except Exception as e:
            gen_note = f"could not run phase3_slot_config.py: {type(e).__name__}: {e}"
    return {"backup_dir": str(backup_dir) if backup_dir else "", "generator_note": gen_note,
            "generator_ok": gen_ok, "generator_pending": gen_pending}


# ---------------------------------------------------------------------------
# Main guided run
# ---------------------------------------------------------------------------

def folder_gitignore_warning(home, install_root):
    """Warn when a chosen folder inside the project is not covered by .gitignore."""
    try:
        root = Path(install_root).resolve()
        target = Path(home).resolve()
        if not bp.is_inside(target, root):
            return ""
        rel = target.relative_to(root).as_posix().strip("/")
        if not rel or rel == ".":
            return ""
        ignore_file = root / ".gitignore"
        if not ignore_file.is_file():
            return ""
        parts = [p.lower() for p in rel.split("/") if p]
        rel_low = "/".join(parts)
        for raw in ignore_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("!") or line.startswith("\\"):
                continue
            if any(ch in line for ch in "*?["):
                continue
            anchored = line.startswith("/")
            pat = line.lstrip("/").rstrip("/").lower()
            if not pat:
                continue
            if "/" in pat:
                if rel_low == pat or rel_low.startswith(pat + "/"):
                    return ""
            elif anchored:
                if parts and parts[0] == pat:
                    return ""
            elif pat in parts:
                return ""
        return (f"The chosen folder is inside the project folder and is not ignored by .gitignore. "
                f"Its data files can show as untracked in git. Pick a folder outside the project folder, "
                f"or add {rel}/ to .git/info/exclude.")
    except Exception:
        return ""


def _print_folder_summary(home, install_root=None):
    say(f"Folder chosen: {home}")
    say("  Every writable BubbaAI folder goes inside it: models, logs, data, memory, jspace, graph, backups and temp.")
    say("  The shipped tools, website and vault folders stay where they were shipped.")
    warning = folder_gitignore_warning(home, install_root or Path(__file__).resolve().parent.parent)
    if warning:
        say("  [note] " + warning)


def python_install_supported():
    """True on Python 3.12 to 3.14, where the pinned requirements can install."""
    return (3, 12) <= tuple(sys.version_info[:2]) < (3, 15)


def run_setup(install_root=None, paths_file=None, setup_file=None, force=False,
              override_models=None, launcher=None):
    """Run or resume first-start setup. Returns 'start' or an exit code int."""
    install_root, default_paths, default_setup = setup_paths(install_root, paths_file)
    paths_file = Path(paths_file) if paths_file else default_paths
    setup_file = Path(setup_file) if setup_file else (paths_file.with_name(SETUP_FILE_NAME))
    config_dir = paths_file.parent

    state = load_state(setup_file)
    if force:
        # Explicit rerun: keep no old completion flags, but do not touch files yet.
        if state.get("first_start_done"):
            state = {"version": SETUP_VERSION, "first_start_done": False, "data_root": "",
                     "answers": {}, "completed": [], "step": "folder"}
    state.setdefault("answers", {})
    state.setdefault("completed", [])
    state["version"] = SETUP_VERSION

    say("")
    say("BubbaAI first start setup")
    say("=========================")
    if state.get("completed"):
        say("Continuing the saved setup where it stopped.")

    # 1. Folder
    home = None
    if "folder" in state["completed"] and state.get("data_root") and Path(state["data_root"]).is_dir():
        home = Path(state["data_root"]).resolve()
        _print_folder_summary(home, install_root)
    else:
        existing = existing_folder(paths_file, install_root)
        chosen = None
        if override_models:
            try:
                chosen = normalize_folder(override_models, install_root)
            except SetupError as e:
                say(f"[FAIL] {e}")
                return 1
            say(f"Using the folder from --models-dir: {chosen}")
        elif existing is not None and not force:
            chosen = existing
            say(f"Found a folder already set in config and it exists: {chosen}")
            say("Skipping the folder question. Use --first-start or --models-dir to change it.")
        else:
            default = existing if existing is not None else (install_root / "model")
            while True:
                answer = ask_text("Where should BubbaAI keep its model and data folders? "
                                  f"Enter = {default}: ", default=str(default))
                try:
                    chosen = normalize_folder(answer, install_root)
                    break
                except SetupError as e:
                    say(f"  {e} Please try again.")
            if chosen is None:
                return 1
        try:
            if chosen.exists() and not chosen.is_dir():
                raise SetupError(f"That path is a file, not a folder: {chosen}")
            chosen.mkdir(parents=True, exist_ok=True)
        except SetupError as e:
            say(f"[FAIL] {e}")
            return 1
        except OSError as e:
            say(f"[FAIL] could not make the folder {chosen}: {e}")
            return 1
        home = chosen
        state["data_root"] = _as_posix(home)
        state["answers"]["folder"] = _as_posix(home)
        if "folder" not in state["completed"]:
            state["completed"].append("folder")
        state["step"] = "requirements"
        save_state(setup_file, state)
        _print_folder_summary(home, install_root)

    # 2. Requirements
    if "requirements" not in state["completed"]:
        rows = check_requirements(install_root, home)
        print_requirements(rows)
        missing = [r for r in rows if not r["ok"]]
        if missing:
            choice = state["answers"].get("requirements_choice")
            if choice == "install":
                say("Continuing the saved choice: install the missing requirements now.")
                install_now = True
            else:
                py_supported = python_install_supported()
                auto_pkgs_now = []
                for r in missing:
                    if r.get("auto"):
                        auto_pkgs_now.extend(r.get("packages") or [])
                if not auto_pkgs_now:
                    install_now = False
                elif not py_supported:
                    ver_now = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
                    say(f"The optional Python packages are pinned for Python 3.12 to 3.14. "
                        f"This PC has Python {ver_now}, so the automatic install is off; install them "
                        f"later with Python 3.12 to 3.14: python -m pip install -r requirements.txt")
                    install_now = False
                else:
                    install_now = ask_yes_no(
                        "Do you want to download and install the missing requirements now "
                        "(the optional Python packages for the Fine-tuner and benchmarks), "
                        "or leave them for you to install later? (y = install now, n = leave to me)",
                        bool(py_supported))
                state["answers"]["requirements_choice"] = "install" if install_now else "leave"
                state["step"] = "requirements"
                save_state(setup_file, state)
            if install_now:
                auto_rows = [r for r in missing if r.get("auto")]
                manual_rows = [r for r in missing if not r.get("auto")]
                auto_pkgs = []
                for r in auto_rows:
                    auto_pkgs.extend(r.get("packages") or [])
                state["pending_install"] = True
                state["step"] = "requirements_install"
                save_state(setup_file, state)
                result = install_requirements(install_root, home, auto_pkgs)
                if result["status"] == "restart":
                    save_state(setup_file, state)
                    say("The install needs a computer restart before it can finish.")
                    say("Your answers are saved. Start BubbaAI again after the restart to continue setup.")
                    return 0
                if result["status"] == "ok":
                    say("Requirement install finished.")
                elif result["status"] == "failed":
                    ver_now = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
                    say("The automatic requirement install did not finish. These packages are optional: "
                        "they are only for the Fine-tuner and public benchmarks, and BubbaAI chat and "
                        "the local services work without them. They are pinned for Python 3.12 to 3.14 "
                        "and need internet access. The full pip output is in the setup log under logs.")
                    say(f"  This PC has Python {ver_now}. To install them later, use Python 3.12 to 3.14 "
                        "and run: python -m pip install -r requirements.txt")
                state.pop("pending_install", None)
                save_state(setup_file, state)
                rows = check_requirements(install_root, home)
                missing_pkgs = [p for p in requirement_packages(install_root)
                                if not _dist_installed(p, home / "python-packages")]
                if missing_pkgs:
                    say("Still missing Python packages: " + ", ".join(missing_pkgs))
                if manual_rows:
                    say("These still need you to install them:")
                    for r in manual_rows:
                        say(f"  - {r['label']}: {r.get('hint', '') or 'Please install this yourself.'}")
                save_state(setup_file, state)
            else:
                say("Left for you to install:")
                for r in missing:
                    say(f"  - {r['label']}: {r.get('hint', '') or 'Please install this yourself.'}")
        else:
            say("All required items were found.")
        if "requirements" not in state["completed"]:
            state["completed"].append("requirements")
        state["step"] = "models"
        save_state(setup_file, state)

    # 3. Models download
    if "models" not in state["completed"]:
        free = free_space(home)
        say(f"Free space at {home}: {free:,} bytes ({free / GIB:.2f} GB).")
        if free < MODEL_SPACE_NOTE_GIB * GIB:
            say(f"  That is below {MODEL_SPACE_NOTE_GIB} GB. The model files are about 12.71 GB; "
                "you can clear space or pick another folder with --models-dir. "
                "The download script stops with a plain message if space is too low.")
        choice = state["answers"].get("download_models")
        if choice is None:
            yes = ask_yes_no(
                f"Download the BubbaAI model files (about 12.71 GB) into {home / 'models'} now "
                "using the download script?", True)
            choice = "yes" if yes else "no"
            state["answers"]["download_models"] = choice
            state["step"] = "models"
            save_state(setup_file, state)
        if choice == "yes":
            models_dir = home / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            rc = call_download_script(install_root, models_dir, launcher=launcher)
            if rc != 0:
                say(f"The download script failed with exit code {rc}.")
                say("Your answers are saved. Run Start again to retry from the download step.")
                return 1
            say("Model download finished.")
        else:
            target = home / "models"
            say("Model download skipped. Run one of these later, then Start again:")
            say(f'  download-bubba.cmd "{target}"')
            say(f'  bash download-bubba.sh "{target.as_posix()}"')
        if "models" not in state["completed"]:
            state["completed"].append("models")
        state["step"] = "extras"
        save_state(setup_file, state)

    # 4. Other items before first start
    if "extras" not in state["completed"]:
        ft = state["answers"].get("fine_tune_setup")
        if ft is None:
            ft = ask_yes_no("Will you use the Fine-tuner with real training? It needs Hugging Face "
                            "base files and a datasets folder. Choose n if you only want to chat.", False)
            state["answers"]["fine_tune_setup"] = bool(ft)
            save_state(setup_file, state)
        if ft:
            hf_default = home / "training" / "base"
            ds_default = home / "data" / "website" / "finetune" / "datasets"
            if not state["answers"].get("hf_base_folder"):
                while True:
                    answer = ask_text(f"Hugging Face base files folder? Enter = {hf_default}: ",
                                      default=str(hf_default))
                    try:
                        state["answers"]["hf_base_folder"] = _as_posix(
                            normalize_folder(answer, install_root))
                        break
                    except SetupError as e:
                        say(f"  {e} Please try again.")
                save_state(setup_file, state)
            if not state["answers"].get("datasets_folder"):
                while True:
                    answer = ask_text(f"Fine-tuner datasets folder? Enter = {ds_default}: ",
                                      default=str(ds_default))
                    try:
                        state["answers"]["datasets_folder"] = _as_posix(
                            normalize_folder(answer, install_root))
                        break
                    except SetupError as e:
                        say(f"  {e} Please try again.")
                save_state(setup_file, state)
        while True:
            busy = ports_in_use()
            if not busy:
                say("Port check OK: the BubbaAI port set is free.")
                break
            for port, pid in busy:
                who = f"pid {pid}" if pid else "another program"
                say(f"Port {port} is already in use by {who}.")
            answer = ask_text("Close that program, then press Enter to check the ports again. "
                              "Type q to quit: ", default="")
            if str(answer).strip().lower() in ("q", "quit"):
                state["step"] = "extras"
                save_state(setup_file, state)
                say("Setup paused. Your answers are saved; run Start again to continue.")
                return 0
        if "extras" not in state["completed"]:
            state["completed"].append("extras")
        state["step"] = "apply"
        save_state(setup_file, state)

    # 5. Apply config and folders
    if "apply" not in state["completed"]:
        if not state["answers"].get("confirm_config"):
            existing_cfg = [n for n in list(CONFIG_FILES) + ["llama-swap.yaml"] if (config_dir / n).is_file()]
            if existing_cfg:
                say("Setup will update these config files: " + ", ".join(existing_cfg))
                say("A copy of each existing config file is kept first in the chosen folder under backups.")
                if not ask_yes_no("Write these answers into the config files?", True):
                    say("Setup stopped. Existing config files were not changed.")
                    return 0
            state["answers"]["confirm_config"] = True
            save_state(setup_file, state)
        try:
            info = update_configs(install_root, config_dir, home, state["answers"], backup=True)
        except SetupError as e:
            say(f"[FAIL] {e}")
            say("Your answers are saved. Fix the problem above and run Start again.")
            return 1
        except OSError as e:
            say(f"[FAIL] could not write the config or make a folder: {e}")
            return 1
        if info.get("backup_dir"):
            say("Kept a backup of the old config files in: " + info["backup_dir"])
        if info.get("generator_note"):
            say(info["generator_note"])
        if info.get("generator_pending"):
            state["pending_generator"] = True
        elif info.get("generator_ok"):
            state.pop("pending_generator", None)
        state["first_start_done"] = True
        state["step"] = "done"
        if "apply" not in state["completed"]:
            state["completed"].append("apply")
        state.pop("pending_install", None)
        save_state(setup_file, state)
        say("Setup complete. Config saved in " + _as_posix(paths_file) + ".")
        say("Starting BubbaAI now...")
    return "start"


def _finish_pending_generator(root, setup_file, state):
    """Run the model config generator once the models arrive after a skipped download."""
    data_root = state.get("data_root")
    gen = Path(root) / "scripts" / "phase3_slot_config.py"
    if not data_root or not gen.is_file():
        return False
    models_dir = Path(data_root) / "models"
    if not any(models_dir.glob("*.gguf")):
        return False
    try:
        proc = subprocess.run([sys.executable, "-B", str(gen)], cwd=str(root),
                              capture_output=True, text=True, timeout=180)
    except Exception as e:
        say(f"[note] could not update llama-swap.yaml yet: {type(e).__name__}: {e}")
        return False
    if proc.returncode != 0:
        out = ((proc.stdout or "") + (proc.stderr or "")).strip()
        say("[note] model files were found, but llama-swap.yaml was not updated yet: " + out[-500:])
        return False
    state.pop("pending_generator", None)
    save_state(setup_file, state)
    say("Model files found in " + _as_posix(models_dir) + "; llama-swap.yaml updated for the chosen folder.")
    return True


def run_if_needed(argv=None, install_root=None, paths_file=None):
    """Entry used by start_bubba.py. Returns (status, ran_setup)."""
    if os.environ.get("BUBBA_FIRST_START_JUST_RAN"):
        return None, False
    flags = parse_setup_flags(argv or [])
    root, pfile, sfile = setup_paths(install_root, paths_file)
    state = load_state(sfile)
    force = bool(flags["force"] or flags["models_dir"])
    if state.get("first_start_done") and not force:
        if state.get("pending_generator"):
            _finish_pending_generator(root, sfile, state)
        return None, False
    status = run_setup(root, pfile, sfile, force=force,
                       override_models=flags["models_dir"])
    if status == "start":
        return None, True
    return status, True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the BubbaAI first-start setup questions.")
    ap.add_argument("--first-start", "--setup", action="store_true", help="ask the setup questions again")
    ap.add_argument("--models-dir", help="folder for all BubbaAI data folders (models, logs, data)")
    args = ap.parse_args(argv)
    import start_bubba as _stb  # noqa: E402
    lock_path = _stb.start_lock_path()
    if not _stb.acquire_start_lock(lock_path):
        return 1
    try:
        status, ran = run_if_needed([a for a in (argv or []) if a], install_root=None)
    finally:
        _stb.release_start_lock(lock_path)
    if status is None:
        return 0
    return int(status)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
