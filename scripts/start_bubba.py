#!/usr/bin/env python3
"""Start the BubbaAI stack in order, reading folders from config/paths.json.

Order: memory (8084), J-Space (8087), graph (8088), website (8089), then
llama-swap (8080) with config/llama-swap.yaml. Ports come from the one port map
in service_guard.py. A service that already answers /health with its own name
and port is skipped. A port owned by a foreign listener makes the start fail
loudly (exit 1); the launcher never starts a second server on a busy port.
PIDs are written to logs/bubba-pids.json after each start, with the image path
and script (or llama-swap config) so stop_bubba.py can check ownership before
any kill.

After the services answer /health, the normal start opens the website
http://127.0.0.1:8089 in the default browser. Pass --no-browser (or set
BUBBA_NO_BROWSER=1) to skip that; the address is always printed.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import serving_auth as sa  # noqa: E402
import front_door_config as fdc  # noqa: E402
import stop_bubba as sb  # noqa: E402
import process_time as tc  # noqa: E402

ROOT, DIRS, RAW = bp.load_paths()
LOGS = DIRS["logs"]
PID_FILE = LOGS / "bubba-pids.json"
CONFIG = bp.CONFIG / "llama-swap.yaml"
def _website_data_dir():
    try:
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        raw = ((cfg.get("service") or {}).get("data_dir"))
        if raw:
            p = bp.resolve_value(str(raw), ROOT)
            bp.validate_inside(p, ROOT, "website data_dir")
            return p
    except Exception:
        pass
    return ROOT / "website" / "data"


WEBSITE_DATA = _website_data_dir()
MODEL_4B = DIRS["models"] / bp.MODEL_4B_FILENAME
SWAP_PORT = sg.PORTS["llama_swap"]
SWAP_BIN = DIRS["tools"] / "llama-swap/v284/llama-swap.exe"


def open_website(url, opener=None):
    """Open the local website in the default browser. Returns True on success."""
    opener = opener or webbrowser.open
    try:
        return opener(url, new=2) is not False
    except Exception:
        return False


def should_open_website(website_ok, no_browser=False, env=None):
    """True when the website is up and the user did not ask to skip the browser."""
    env = os.environ if env is None else env
    return bool(website_ok and not no_browser and not env.get("BUBBA_NO_BROWSER"))


def announce_website(no_browser=False, website_port=None, check_health=None, opener=None):
    """Open the website in the default browser when healthy and print the address."""
    website_port = website_port or sg.SERVICE_PORTS["website"]
    url = f"http://127.0.0.1:{website_port}"
    if check_health is None:
        check_health = lambda: healthy(
            website_port, configured_name(bp.CONFIG / "website.json", sg.SERVICE_NAMES["website"]))
    website_ok = bool(check_health())
    if should_open_website(website_ok, no_browser):
        if (opener or open_website)(url):
            print(f"[ok]   opened the website in your default browser: {url}")
        else:
            print(f"[note] could not open a browser automatically. Open {url} yourself.")
    print(f"Open the website: {url}")
    print("Stop everything with: Stop-Bubba.cmd")
    return website_ok


def configured_name(cfg_path, default):
    try:
        data = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
        name = (data.get("service") or {}).get("name")
        return str(name) if name else default
    except Exception:
        return default


SERVICES = [
    ("memory", "scripts/memory_service.py", ["--config", str(bp.CONFIG / "memory.json")],
     sg.SERVICE_PORTS["memory"], configured_name(bp.CONFIG / "memory.json", sg.SERVICE_NAMES["memory"])),
    ("jspace", "scripts/jspace_service.py", ["--config", str(bp.CONFIG / "jspace.json")],
     sg.SERVICE_PORTS["jspace"], configured_name(bp.CONFIG / "jspace.json", sg.SERVICE_NAMES["jspace"])),
    ("graph", "scripts/graph_service.py", ["--config", str(bp.CONFIG / "graph.json")],
     sg.SERVICE_PORTS["graph"], configured_name(bp.CONFIG / "graph.json", sg.SERVICE_NAMES["graph"])),
    ("website", "scripts/website_service.py", ["--config", str(bp.CONFIG / "website.json")],
     sg.SERVICE_PORTS["website"], configured_name(bp.CONFIG / "website.json", sg.SERVICE_NAMES["website"])),
    ("freedive", "scripts/freedive_service.py", ["--config", str(bp.CONFIG / "freedive.json")],
     sg.SERVICE_PORTS["freedive"], sg.SERVICE_NAMES["freedive"]),
]


def healthy(port, service_name, timeout=1.0):
    """True only when the expected service answers /health on that port."""
    return sg.service_healthy(port, service_name, timeout=timeout)


def wait_health(port, proc, service_name, seconds=30):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        if proc is not None and proc.poll() is not None:
            return False
        if healthy(port, service_name):
            return proc is None or proc.poll() is None
        time.sleep(0.2)
    return False


def wait_swap_health(proc, seconds=40, api_key=None):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        if proc is not None and proc.poll() is not None:
            return False
        if sg.swap_healthy(SWAP_PORT, api_key=api_key):
            return proc is None or proc.poll() is None
        time.sleep(0.2)
    return False


def load_pids():
    try:
        data = json.loads(PID_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def write_pids(pids):
    tmp = PID_FILE.with_name(PID_FILE.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(pids, indent=2), encoding="utf-8")
    os.replace(tmp, PID_FILE)


def _setup_done():
    """True only when config/setup.json says first start is finished."""
    try:
        p = bp.PATHS_FILE.with_name("setup.json")
        data = json.loads(p.read_text(encoding="utf-8"))
        return bool(isinstance(data, dict) and data.get("first_start_done"))
    except Exception:
        return False


def start_lock_path():
    """Lock file: system temp before setup, chosen logs folder after first start."""
    if not _setup_done():
        key = hashlib.sha256(str(Path(bp.INSTALL_ROOT).resolve()).lower().encode("utf-8")).hexdigest()[:16]
        return Path(tempfile.gettempdir()) / f"bubba-start-{key}.lock"
    try:
        _root, dirs, _raw = bp.load_paths()
        return Path(dirs["logs"]) / "bubba-start.lock"
    except Exception:
        return LOGS / "bubba-start.lock"


def acquire_start_lock(path=None):
    """Take one lock per log/data folder so two starts cannot race. True when held."""
    if os.environ.get("BUBBA_START_LOCK_HELD") == "1":
        return True
    path = Path(path) if path is not None else start_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
            return True
        except FileExistsError:
            old = None
            try:
                old = int(path.read_text(encoding="utf-8").strip())
            except Exception:
                old = None
            if old and sb.pid_alive(old):
                print(f"[FAIL] BubbaAI is already starting or running (pid {old}). Wait for it or run Stop-Bubba.cmd.")
                return False
            try:
                path.unlink()
            except Exception:
                pass
        except OSError as e:
            print(f"[FAIL] could not make the start lock {path}: {e}")
            return False
    print("[FAIL] BubbaAI is already starting or running.")
    return False


def release_start_lock(path=None):
    path = Path(path) if path is not None else start_lock_path()
    try:
        if path.is_file() and path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            path.unlink()
    except Exception:
        pass


def record_skipped(pids, name, script_path, port, log_path):
    """Record an already-running service only if its process is ours. Returns True when ours."""
    existing = pids.get(name) or {}
    ok, _why = sb.recorded_owned(existing)
    if ok and existing.get("port") == port:
        return True
    pid = sb.port_owner(port)
    if pid:
        info = sb.process_info(pid)
        ok, _why = sb.matches_process(info, sys.executable, script_path, None)
        if ok:
            pids[name] = {"pid": pid, "port": port, "log": str(log_path),
                          "image": sys.executable, "script": script_path,
                          "created": (info or {}).get("created") or tc.process_creation_time(pid)}
            return True
    pids.pop(name, None)
    return False


LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def is_lfs_pointer(path):
    """True when the file is a Git LFS pointer stub, not the real file."""
    try:
        p = Path(path)
        if not p.is_file() or p.stat().st_size > 1024:
            return False
        with open(p, "rb") as f:
            return f.read(len(LFS_POINTER_PREFIX)) == LFS_POINTER_PREFIX
    except Exception:
        return False


def file_problem(path):
    """Return "" for a real file, else "missing" or "lfs" (a Git LFS pointer)."""
    p = Path(path)
    if not p.is_file():
        return "missing"
    if is_lfs_pointer(p):
        return "lfs"
    return ""


def _missing_entry(label, p):
    prob = file_problem(p)
    if not prob:
        return None
    if prob == "lfs":
        return f"{label}: {p} (Git LFS pointer file, not the real file)"
    return f"{label}: {p}"


# Every DLL tracked in Git LFS (54 files). A ZIP download or a clone without
# Git LFS has small pointer files here; llama-swap would start but no model
# could load, so the launcher refuses them before any service starts.
LFS_DLL_FILES = (
    "freedive/vendor/python/libcrypto-3.dll",
    "freedive/vendor/python/libffi-8.dll",
    "freedive/vendor/python/libssl-3.dll",
    "freedive/vendor/python/python3.dll",
    "freedive/vendor/python/python312.dll",
    "freedive/vendor/python/sqlite3.dll",
    "freedive/vendor/python/vcruntime140.dll",
    "freedive/vendor/python/vcruntime140_1.dll",
    "freedive/vendor/venv/Lib/site-packages/isapi/PyISAPI_loader.dll",
    "freedive/vendor/venv/Lib/site-packages/pythonwin/scintilla.dll",
    "freedive/vendor/venv/Lib/site-packages/pywin32_system32/pythoncom312.dll",
    "freedive/vendor/venv/Lib/site-packages/pywin32_system32/pywintypes312.dll",
    "freedive/vendor/venv/Lib/site-packages/win32/perfmondata.dll",
    "freedive/vendor/venv/libcrypto-3.dll",
    "freedive/vendor/venv/libffi-8.dll",
    "freedive/vendor/venv/libssl-3.dll",
    "freedive/vendor/venv/python3.dll",
    "freedive/vendor/venv/python312.dll",
    "freedive/vendor/venv/sqlite3.dll",
    "freedive/vendor/venv/vcruntime140.dll",
    "freedive/vendor/venv/vcruntime140_1.dll",
    "llama.cpp/b13435/cublas64_13.dll",
    "llama.cpp/b13435/cublasLt64_13.dll",
    "llama.cpp/b13435/cudart64_13.dll",
    "llama.cpp/b13435/ggml-base.dll",
    "llama.cpp/b13435/ggml-cpu-alderlake.dll",
    "llama.cpp/b13435/ggml-cpu-cannonlake.dll",
    "llama.cpp/b13435/ggml-cpu-cascadelake.dll",
    "llama.cpp/b13435/ggml-cpu-cooperlake.dll",
    "llama.cpp/b13435/ggml-cpu-haswell.dll",
    "llama.cpp/b13435/ggml-cpu-icelake.dll",
    "llama.cpp/b13435/ggml-cpu-ivybridge.dll",
    "llama.cpp/b13435/ggml-cpu-piledriver.dll",
    "llama.cpp/b13435/ggml-cpu-sandybridge.dll",
    "llama.cpp/b13435/ggml-cpu-sapphirerapids.dll",
    "llama.cpp/b13435/ggml-cpu-skylakex.dll",
    "llama.cpp/b13435/ggml-cpu-sse42.dll",
    "llama.cpp/b13435/ggml-cpu-x64.dll",
    "llama.cpp/b13435/ggml-cpu-zen4.dll",
    "llama.cpp/b13435/ggml-cuda.dll",
    "llama.cpp/b13435/ggml-rpc.dll",
    "llama.cpp/b13435/ggml.dll",
    "llama.cpp/b13435/libomp.dll",
    "llama.cpp/b13435/llama-batched-bench-impl.dll",
    "llama.cpp/b13435/llama-bench-impl.dll",
    "llama.cpp/b13435/llama-cli-impl.dll",
    "llama.cpp/b13435/llama-common.dll",
    "llama.cpp/b13435/llama-completion-impl.dll",
    "llama.cpp/b13435/llama-fit-params-impl.dll",
    "llama.cpp/b13435/llama-perplexity-impl.dll",
    "llama.cpp/b13435/llama-quantize-impl.dll",
    "llama.cpp/b13435/llama-server-impl.dll",
    "llama.cpp/b13435/llama.dll",
    "llama.cpp/b13435/mtmd.dll",
)


def freedive_enabled():
    """True only when the FreeDive switch is on in saved state or config."""
    try:
        cfg = json.loads((bp.CONFIG / "freedive.json").read_text(encoding="utf-8"))
        if cfg.get("enabled") is True:
            return True
        state = WEBSITE_DATA / "freedive" / "state.json"
        if state.is_file():
            data = json.loads(state.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("enabled") is True:
                return True
    except Exception:
        pass
    return False


def tool_files_missing():
    """Check the tool programs and required LFS DLLs (real files, not pointers).

    FreeDive vendor DLLs block only while FreeDive is on; it is off by default.
    """
    missing = []
    for label, p in (("llama-server.exe", DIRS["tools"] / "llama.cpp/b13435/llama-server.exe"),
                     ("llama-swap.exe", DIRS["tools"] / "llama-swap/v284/llama-swap.exe")):
        entry = _missing_entry(label, p)
        if entry:
            missing.append(entry)
    for rel in LFS_DLL_FILES:
        if rel.startswith("freedive/vendor/") and not freedive_enabled():
            continue
        p = DIRS["tools"] / rel
        entry = _missing_entry("tool library", p)
        if entry:
            missing.append(entry)
    return missing


def port_base_config_text(text):
    """Rewrite the shipped ports 8080-8090 to the BUBBA_PORT_BASE ports in text."""
    if not sg.PORT_BASE_ACTIVE:
        return text
    mapping = {int(old): int(sg.PORTS[key]) for key, old in sg.DEFAULT_PORTS.items()}
    pattern = r"(?<![0-9])(?:" + "|".join(str(p) for p in sorted(mapping, reverse=True)) + r")(?![0-9])"
    return re.sub(pattern, lambda m: str(mapping[int(m.group(0))]), text)


def write_port_base_config(launch_cfg):
    """Return a runtime llama-swap config on the BUBBA_PORT_BASE ports when set."""
    src = Path(launch_cfg)
    if not sg.PORT_BASE_ACTIVE or not src.is_file():
        return src
    text = port_base_config_text(src.read_text(encoding="utf-8"))
    dest = bp.CONFIG / "llama-swap.portbase.yaml"
    tmp = dest.with_name(dest.name + f".tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, dest)
    return dest


def model_files_missing():
    """Check every model file named in the config files (a warning, not a block)."""
    missing = []
    try:
        drafter = json.loads((bp.CONFIG / "drafter.json").read_text(encoding="utf-8"))
        key = (drafter.get("drafter") or {}).get("model")
        slot = (drafter.get("models") or {}).get(key) or {}
        paths = [slot.get("path")]
        drafting = drafter.get("drafting") or {}
        if drafting.get("mode") == "draft-mtp":
            paths.append(drafting.get("mtp_head"))
        for raw in paths:
            if raw:
                p = bp.resolve_value(raw, ROOT)
                entry = _missing_entry(f"drafter model ({key})", p)
                if entry:
                    missing.append(entry)
    except Exception as e:
        missing.append(f"config/drafter.json could not be read: {e}")
    try:
        ornith = json.loads((bp.CONFIG / "ornith.json").read_text(encoding="utf-8"))
        for raw in (ornith.get("model"), str(MODEL_4B)):
            if raw:
                p = bp.resolve_value(raw, ROOT) if "/" in str(raw) or "\\" in str(raw) else DIRS["models"] / str(raw)
                entry = _missing_entry("model", p)
                if entry:
                    missing.append(entry)
    except Exception as e:
        missing.append(f"config/ornith.json could not be read: {e}")
    try:
        memory = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
        for mkey, m in (memory.get("models") or {}).items():
            raw = (m or {}).get("path")
            if raw:
                p = bp.resolve_value(raw, ROOT)
                entry = _missing_entry(f"memory model ({mkey})", p)
                if entry:
                    missing.append(entry)
    except Exception as e:
        missing.append(f"config/memory.json could not be read: {e}")
    return missing


def missing_files():
    """All tool and model file problems combined (kept for tests and callers)."""
    return tool_files_missing() + model_files_missing()


def build_parser():
    ap = argparse.ArgumentParser(description="Start the BubbaAI local stack and open the website.")
    ap.add_argument("--no-browser", action="store_true",
                    help="do not open the website in the default browser (the address is still printed)")
    ap.add_argument("--first-start", "--setup", dest="first_start", action="store_true",
                    help="ask the first-start setup questions again")
    ap.add_argument("--models-dir", help="override the models/data folder and rerun setup")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    LOGS.mkdir(parents=True, exist_ok=True)
    try:
        target = (bp.DATA_ROOT / "python-packages") if bp.DATA_ROOT else None
        if target and target.is_dir():
            s = str(target)
            if s not in sys.path:
                sys.path.insert(0, s)
            parts = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
            if s not in parts:
                os.environ["PYTHONPATH"] = os.pathsep.join([s] + parts)
    except Exception:
        pass
    tool_missing = tool_files_missing()
    if tool_missing:
        lfs_any = any("Git LFS pointer file" in item for item in tool_missing)
        if lfs_any:
            print("[FAIL] some required tool files are Git LFS pointer files, not the real files. "
                  "Fetch Git LFS with `git lfs install` and clone again, or use the release download "
                  "(the release archives listed in START.md).")
        else:
            print("[FAIL] required tool files are missing. Restore the tools folder (see START.md):")
        for item in tool_missing:
            print("  - " + item)
        return 1
    model_missing = model_files_missing()
    if model_missing:
        print("[note] model files are missing. The site still starts so you can open Add Model or Settings. "
              "Run download-bubba.cmd, or add your own GGUF in the Model list.")
        for item in model_missing:
            print("  - " + item)
    if not CONFIG.is_file():
        print(f"[FAIL] llama-swap config not found: {CONFIG}. Run once before the first start: "
              "python -B scripts/phase3_slot_config.py")
        return 1
    if sg.PORT_BASE_ACTIVE:
        try:
            # Write the shifted runtime config before any service starts so the
            # website selects it on a first shifted run, not the default config.
            write_port_base_config(CONFIG)
        except Exception as e:
            print(f"[FAIL] shifted port config could not be written: {type(e).__name__}: {e}")
            return 1
    pids = load_pids()
    started = []  # (name, pid) started in this run, stopped again on any failure

    def stop_started():
        had = bool(started)
        for nm, pid in reversed(started):
            try:
                sb.taskkill_pid(pid, tree=True)
            except Exception:
                pass
            pids.pop(nm, None)
        started.clear()
        try:
            write_pids(pids)
        except Exception:
            pass
        if had:
            print("[note] stopped the services started in this run; the website was not opened.")

    for name, script, extra, port, svc_name in SERVICES:
        script_path = str((ROOT / script).resolve())
        log_path = LOGS / f"bubba-{name}.stdout.log"
        if healthy(port, svc_name):
            if record_skipped(pids, name, script_path, port, log_path):
                print(f"[skip] {name} already running on 127.0.0.1:{port}")
            else:
                owner = sg.port_owner(port)
                print(f"[FAIL] 127.0.0.1:{port} already has a listener (pid {owner or 'unknown'}) "
                      f"that is not the BubbaAI {name} service; refusing to continue")
                stop_started()
                return 1
            write_pids(pids)
            continue
        if sg.port_open(port):
            owner = sg.port_owner(port)
            print(f"[FAIL] port 127.0.0.1:{port} is already in use by pid {owner or 'unknown'} "
                  f"and is not the {name} service; refusing to start {name}")
            print("  Close the program using this port (or run Stop-Bubba.cmd), then run Start-Bubba.cmd again.")
            stop_started()
            return 1
        logf = open(log_path, "w", encoding="utf-8", errors="replace")
        cmd = [sys.executable, "-B", script_path] + extra + ["--port", str(port)]
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                creationflags=creation)
        pids[name] = {"pid": proc.pid, "port": port, "log": str(log_path),
                      "image": sys.executable, "script": script_path,
                      "created": tc.process_creation_time(proc.pid)}
        started.append((name, proc.pid))
        write_pids(pids)
        if wait_health(port, proc, svc_name):
            print(f"[ok]   {name} on 127.0.0.1:{port} (pid {proc.pid})")
        else:
            print(f"[FAIL] {name} did not answer /health as {svc_name!r} on 127.0.0.1:{port}; see {log_path}")
            stop_started()
            return 1
        write_pids(pids)
    # llama-swap front door last (it loads model servers on demand).
    # Pass 73: while the API key switch is on, llama-swap starts with the
    # gitignored runtime config that carries the key; while it is off, the
    # tracked config is used. Pass 138: a saved front-door swap also goes into
    # that gitignored runtime config (key via env only); the tracked config
    # stays untouched when nothing is mapped.
    try:
        prep = fdc.prepare_runtime_config_full(ROOT, CONFIG.parent, CONFIG, WEBSITE_DATA)
        launch_cfg, start_key = prep["path"], prep["key"]
        launch_cfg = write_port_base_config(launch_cfg)
        swap_cfg_error = None
    except Exception as e:
        launch_cfg, start_key, swap_cfg_error = CONFIG, None, str(e)
    launch_abs = str(Path(launch_cfg).resolve())
    base_abs = str(CONFIG.resolve())
    if swap_cfg_error:
        print(f"[FAIL] llama-swap not started: {swap_cfg_error}")
        stop_started()
        return 1
    if sg.swap_healthy(SWAP_PORT, api_key=start_key):
        print(f"[skip] llama-swap already running on 127.0.0.1:{SWAP_PORT}")
        existing = pids.get("llama_swap") or {}
        ok, _why = sb.recorded_owned(existing)
        if not ok:
            pid = sb.port_owner(SWAP_PORT)
            info = sb.process_info(pid) if pid else None
            cfg_used = None
            if pid and info:
                for cand in ([launch_abs] if launch_abs == base_abs else [launch_abs, base_abs]):
                    if sb.matches_process(info, str(SWAP_BIN.resolve()), None, cand)[0]:
                        cfg_used = cand
                        break
            if cfg_used is not None:
                pids["llama_swap"] = {"pid": pid, "port": SWAP_PORT,
                                      "log": str(LOGS / "bubba-llama-swap.stdout.log"),
                                      "image": str(SWAP_BIN.resolve()), "config": cfg_used,
                                      "created": (info or {}).get("created") or tc.process_creation_time(pid)}
                write_pids(pids)
            else:
                pids.pop("llama_swap", None)
                write_pids(pids)
                print(f"[FAIL] llama-swap health on 127.0.0.1:{SWAP_PORT} is not our recorded llama-swap "
                      f"process (pid {pid or 'unknown'}); refusing to continue")
                stop_started()
                return 1
    elif sg.port_open(SWAP_PORT):
        owner = sg.port_owner(SWAP_PORT)
        print(f"[FAIL] port 127.0.0.1:{SWAP_PORT} is already in use by pid {owner or 'unknown'} "
              f"and is not llama-swap; refusing to start llama-swap")
        print("  Close the program using this port (or run Stop-Bubba.cmd), then run Start-Bubba.cmd again.")
        stop_started()
        return 1
    else:
        if not SWAP_BIN.is_file():
            print(f"[FAIL] llama-swap not found: {SWAP_BIN}")
            stop_started()
            return 1
        if not CONFIG.is_file():
            print(f"[FAIL] llama-swap config not found: {CONFIG}. Run: python -B scripts/phase3_slot_config.py")
            stop_started()
            return 1
        log_path = LOGS / "bubba-llama-swap.stdout.log"
        logf = open(log_path, "w", encoding="utf-8", errors="replace")
        swap_bin_abs = str(SWAP_BIN.resolve())
        config_abs = launch_abs
        user_models_dir = CONFIG.parent / "user-models"
        try:
            user_models_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        proc = subprocess.Popen([swap_bin_abs, "-config", config_abs,
                                 "-config-dir", str(user_models_dir.resolve()), "-watch-config",
                                 "-listen", f"127.0.0.1:{SWAP_PORT}"],
                                cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                env=fdc.merged_env(ROOT, WEBSITE_DATA),
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        pids["llama_swap"] = {"pid": proc.pid, "port": SWAP_PORT, "log": str(log_path),
                              "image": swap_bin_abs, "config": config_abs,
                              "created": tc.process_creation_time(proc.pid)}
        started.append(("llama_swap", proc.pid))
        write_pids(pids)
        if wait_swap_health(proc, api_key=start_key):
            print(f"[ok]   llama-swap on 127.0.0.1:{SWAP_PORT} (pid {proc.pid})")
        else:
            print(f"[FAIL] llama-swap did not answer /health and /running on 127.0.0.1:{SWAP_PORT}; see {log_path}")
            stop_started()
            return 1
        write_pids(pids)
    announce_website(args.no_browser)
    return 0


if __name__ == "__main__":
    argv = sys.argv[1:]
    # Reject unknown flags before setup or lock work can write anything.
    build_parser().parse_args(argv)
    lock_path = start_lock_path()
    if not acquire_start_lock(lock_path):
        sys.exit(1)
    own_lock = os.environ.get("BUBBA_START_LOCK_HELD") != "1"
    try:
        import first_start as _fs  # noqa: E402
        _status, _ran = _fs.run_if_needed(argv)
        if _ran:
            if _status is None:
                _new_lock = start_lock_path()
                if own_lock and _new_lock != lock_path:
                    release_start_lock(lock_path)
                    if not acquire_start_lock(_new_lock):
                        sys.exit(1)
                    lock_path = _new_lock
                _env = dict(os.environ)
                _env["BUBBA_FIRST_START_JUST_RAN"] = "1"
                _env["BUBBA_START_LOCK_HELD"] = "1"
                _exe = sys.executable
                _script = str(Path(__file__).resolve())
                # subprocess.call keeps a spaced script path and spaced
                # arguments whole on Windows (os.execve split them).
                _rc = subprocess.call([_exe, "-B", _script] + argv, env=_env)
                sys.exit(int(_rc))
            sys.exit(int(_status))
        sys.exit(main(argv))
    finally:
        if own_lock:
            release_start_lock(lock_path)
