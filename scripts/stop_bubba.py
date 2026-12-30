#!/usr/bin/env python3
"""Stop the BubbaAI stack, only for processes recorded by start_bubba.py.

Every kill is checked first: the exact PID must be alive, the running process
image path must match the recorded image path, and for a service the recorded
script (or llama-swap config) must be in the process command line. If any check
fails, the script refuses to kill that process and says why.

It asks a Python service to shut down through /admin/shutdown (JSON POST)
only after the recorded PID, image and script matter match and the port owner
is the recorded PID; otherwise it refuses and sends nothing. Then it stops
recorded PIDs that are still alive, stops recorded memory child PIDs on
8085/8086, and stops the saved llama-swap PID with its child tree. It never
kills by image name. Returns 1 if any stack port stays open.
"""
import csv
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import trainer_common as tc  # noqa: E402

ROOT, DIRS, RAW = bp.load_paths()
PID_FILE = DIRS["logs"] / "bubba-pids.json"
CHILDREN_FILE = DIRS["logs"] / "memory-children.json"
PORTS = [("website", sg.PORTS["website"]), ("graph", sg.PORTS["graph"]),
         ("jspace", sg.PORTS["jspace"]), ("memory", sg.PORTS["memory"]),
         ("freedive", sg.PORTS["freedive"]),
         ("llama-swap", sg.PORTS["llama_swap"]), ("memory-embed", sg.PORTS["memory_embed"]),
         ("memory-rerank", sg.PORTS["memory_rerank"]),
         ("model-4b", sg.PORTS["model_4b"]), ("slot", sg.PORTS["slot"]),
         ("ornith", sg.PORTS["ornith"])]
SERVICE_PORTS = [sg.PORTS["website"], sg.PORTS["graph"], sg.PORTS["jspace"], sg.PORTS["memory"],
                 sg.PORTS["freedive"]]
CHILD_PORTS = [sg.PORTS["memory_embed"], sg.PORTS["memory_rerank"]]
MODEL_PORTS = [sg.PORTS["model_4b"], sg.PORTS["slot"], sg.PORTS["ornith"]]
ALL_PORTS = [sg.PORTS["llama_swap"]] + SERVICE_PORTS + CHILD_PORTS + MODEL_PORTS


def port_open(port):
    # Fix pass 12: 1.5 s connect probe (was 0.4 s), so a loaded machine does not
    # make a live service look closed before the ownership check and shutdown POST.
    return sg.port_open(port, timeout=1.5)


def post_shutdown(port, headers=None):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/admin/shutdown",
                                 data=b"{}", headers=hdrs,
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except Exception:
        return None


def pid_alive(pid):
    """True only when the exact PID column matches in tasklist output."""
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
            text=True, stderr=subprocess.STDOUT, timeout=10)
    except Exception:
        return False
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            parts = next(csv.reader([line]))
        except Exception:
            continue
        if len(parts) >= 2 and parts[1].strip() == str(int(pid)):
            return True
    return False


def process_info(pid):
    """Return {'pid','name','exe','cmd'} for a live PID, None if gone, {'error':...} on failure."""
    pid = int(pid)
    script = (
        f"$p = Get-CimInstance Win32_Process -Filter \"ProcessId={pid}\" -ErrorAction SilentlyContinue; "
        "if ($null -ne $p) { Write-Output ('NAME=' + $p.Name); "
        "Write-Output ('EXE=' + $p.ExecutablePath); Write-Output ('CMD=' + $p.CommandLine) }"
    )
    # Fix pass 12: timeout 45 s (was 20 s) and one bounded retry on a timeout or
    # PowerShell failure. The round-12 load seen worst case was 1.23 s per call
    # under an 18-process two-copy run, so 45 s leaves about 36x margin (and two
    # tries about 73x) against a loaded helper, and a missing process still
    # returns None on the first try without a retry.
    last_error = "powershell failed"
    for _attempt in range(2):
        try:
            out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", script],
                                 capture_output=True, text=True, timeout=45)
        except Exception as e:
            last_error = f"{type(e).__name__}: {e}"
            continue
        if out.returncode != 0:
            last_error = (out.stderr or out.stdout or "powershell failed").strip()[:200]
            continue
        info = {"pid": pid, "name": "", "exe": "", "cmd": ""}
        for line in out.stdout.splitlines():
            if line.startswith("NAME="):
                info["name"] = line[5:].strip()
            elif line.startswith("EXE="):
                info["exe"] = line[4:].strip()
            elif line.startswith("CMD="):
                info["cmd"] = line[4:].strip()
        if not info["name"] and not info["exe"]:
            return None
        info["created"] = tc.process_creation_time(pid)
        return info
    return {"error": last_error}


def _norm(value):
    return os.path.normcase(os.path.normpath(str(value))).replace("/", "\\") if value else ""


def _contains_path(text, path):
    if not text or not path:
        return False
    hay = _norm(text)
    needle = _norm(path)
    return needle in hay


def matches_process(info, image=None, script=None, config=None, created=None):
    """Check image path, optional script/config, and process start time."""
    if not info or info.get("error"):
        return False, "process info unavailable"
    exe = info.get("exe") or ""
    if not image:
        return False, "no recorded image path"
    rec = _norm(image)
    if _norm(exe) != rec:
        return False, f"image is {exe!r}, recorded {image!r}"
    if script and not _contains_path(info.get("cmd"), script):
        return False, f"command line does not contain script {script}"
    if config and not _contains_path(info.get("cmd"), config):
        return False, f"command line does not contain config {config}"
    if created:
        got_created = str(info.get("created") or "")
        if not got_created:
            return False, "process creation time unavailable"
        if got_created != str(created):
            return False, f"process creation time is {got_created!r}, recorded {created!r}"
    return True, "ok"


def recorded_owned(entry):
    """True when a recorded PID entry matches a live process with the same image."""
    if not isinstance(entry, dict) or not entry.get("pid"):
        return False, "no recorded pid"
    info = process_info(entry["pid"])
    if info is None:
        return False, "process is gone"
    if "error" in info:
        return False, info["error"]
    return matches_process(info, entry.get("image"), entry.get("script"), entry.get("config"),
                          created=entry.get("created"))


def port_owner(port):
    """Return the listening PID on <port> from netstat, or None (state word not used)."""
    return sg.port_owner(port)


def python_process_lines(timeout=30):
    """Return python process lines 'pid | command line' from Win32_Process (CIM)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' } | "
          "ForEach-Object { $_.ProcessId.ToString() + ' | ' + $_.CommandLine }")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, timeout=timeout)
    out = []
    for ln in (r.stdout or "").splitlines():
        ln = ln.strip()
        if ln and " | " in ln:
            out.append(ln)
    return out


def other_python_processes(timeout=30):
    """Python process lines except this process and its parent (os.getppid()).

    Clean-stop helpers call this so a helper started by a Python parent does not
    count its own parent as another running job.
    """
    skip = {str(os.getpid()), str(os.getppid())}
    return [ln for ln in python_process_lines(timeout=timeout)
            if ln.split(" | ", 1)[0].strip() not in skip]


def service_shutdown_allowed(entry, port):
    """True only when the recorded process is ours and any listener on the port is that PID."""
    ok, why = recorded_owned(entry)
    if not ok:
        return False, why
    pid = int(entry["pid"])
    if not port_open(port):
        return True, "port is closed"
    owner = None
    for _attempt in range(2):
        owner = port_owner(port)
        if owner is not None:
            break
        if not port_open(port):
            return True, "port is closed"
    if owner is None:
        return False, f"port {port} is open but its owner could not be verified"
    if owner != pid:
        return False, f"port {port} is owned by pid {owner}, not recorded pid {pid}"
    return True, "ok"


def request_service_shutdown(name, port, entry, log=print):
    """POST /admin/shutdown only for a verified recorded service; refuse otherwise."""
    if not isinstance(entry, dict) or not entry.get("pid"):
        if port_open(port): log(f"[refuse] {name} on 127.0.0.1:{port} has no recorded pid; not stopped")
        else: log(f"[skip] {name} on 127.0.0.1:{port} is not running (no recorded pid); skipped")
        return None
    ok, why = service_shutdown_allowed(entry, port)
    if not ok:
        if port_open(port): log(f"[refuse] {name} on 127.0.0.1:{port}: {why}; not stopped")
        else: log(f"[skip] {name} on 127.0.0.1:{port} already stopped ({why}); skipped")
        return None
    if not port_open(port):
        # Fix pass 13 (round-12 N6): a closed port after the ownership check is
        # logged, not skipped silently (pass 129: [skip <reason>] for FreeDive too).
        log(f"[skip] {name} on 127.0.0.1:{port} closed before the shutdown POST; skipped")
        return None
    headers = None
    if name == "freedive":
        try:
            tok = (DIRS["data"] / "freedive" / "service-token.txt").read_text(encoding="utf-8").strip()
            headers = {"X-Bubba-Token": tok} if tok else None
        except Exception:
            headers = None
    status = post_shutdown(port, headers=headers) if headers else post_shutdown(port)
    log(f"[ok] {name} shutdown HTTP 200" if status == 200 else f"[fail] {name} shutdown HTTP {status if status is not None else 'failed'}")
    return status


def taskkill_pid(pid, tree=False):
    args = ["taskkill", "/F", "/PID", str(int(pid))]
    if tree:
        args.insert(2, "/T")
    return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def kill_and_verify(pid, tree=False, timeout=6.0):
    """Kill one recorded PID and verify it is gone. True only when the PID left."""
    try:
        taskkill_pid(pid, tree=tree)
    except Exception:
        pass
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        if not pid_alive(pid):
            return True
        time.sleep(0.15)
    return not pid_alive(pid)


def wait_ports_closed(ports, seconds=8.0, timeout=None):
    """Wait until every port is closed. timeout sets the connect probe wait:
    None keeps the 1.5 s Stop-Bubba probe; short-lived callers (Kill website,
    FrontDoor stop) pass 0.25 s so closed ports do not cost 1.5 s each."""
    probe = (lambda p: port_open(p)) if timeout is None else (lambda p: sg.port_open(p, timeout=timeout))
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        if not any(probe(p) for p in ports):
            return True
        time.sleep(0.25)
    return not any(probe(p) for p in ports)


def load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_children(data, path=None):
    path = Path(path) if path is not None else CHILDREN_FILE
    try:
        tmp = path.with_name(path.name + ".tmp-" + str(os.getpid()))
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass


def stop_memory_children(log=print, children_file=None):
    """Stop only recorded, owned memory worker (llama-server) child processes.

    Returns a structured result (pass 68): stopped, refused and pruned lists so
    the Kill website report can name each child and each refusal. The log lines
    and ownership checks are the same as before. children_file is a test seam;
    production uses CHILDREN_FILE.
    """
    path = Path(children_file) if children_file is not None else CHILDREN_FILE
    children = load_json(path)
    result = {"stopped": [], "refused": [], "pruned": [], "failed": []}
    changed = False
    for key, ent in list(children.items()):
        if not isinstance(ent, dict):
            children.pop(key, None)
            changed = True
            result["pruned"].append(str(key))
            continue
        pid = ent.get("pid") or key
        port = ent.get("port")
        try:
            pid_int = int(pid)
        except Exception:
            children.pop(key, None)
            changed = True
            result["pruned"].append(str(key))
            continue
        listening = bool(port and port_open(port))
        if not listening and not pid_alive(pid_int):
            children.pop(key, None)
            changed = True
            result["pruned"].append(str(pid_int))
            continue
        info = process_info(pid_int)
        if info is None:
            children.pop(key, None)
            changed = True
            result["pruned"].append(str(pid_int))
            continue
        if "error" in info:
            log(f"[refuse] memory child pid {pid_int}: {info['error']}")
            result["refused"].append({"pid": pid_int, "port": port, "why": f"process info unavailable: {info['error']}"})
            continue
        rec_created = ent.get("created")
        if rec_created and str(info.get("created") or "") != str(rec_created):
            log(f"[refuse] pid {pid_int} on port {port} creation time is {info.get('created')!r}, "
                f"recorded {rec_created!r}; not killed")
            result["refused"].append({"pid": pid_int, "port": port,
                                      "why": "process creation time does not match the recorded child; not killed"})
            continue
        name = (info.get("name") or "").lower()
        model = ent.get("model") or ""
        ok_model = _contains_path(info.get("cmd"), model) if model else False
        expected_exe = _norm(bp.TOOLS / "llama.cpp" / "b13435" / "llama-server.exe")
        ok_image = bool(info.get("exe")) and _norm(info.get("exe")) == expected_exe
        owner = port_owner(port) if listening else pid_int
        ok_port = (not listening) or owner == pid_int
        if name != "llama-server.exe" or not ok_image or not ok_model or not ok_port:
            log(f"[refuse] pid {pid_int} on port {port} is {info.get('name')!r} at {info.get('exe')!r} and not the recorded "
                f"memory child (image path match={ok_image}, model match={ok_model}, port owner match={ok_port}); not killed")
            result["refused"].append({"pid": pid_int, "port": port,
                                      "why": (f"not the recorded memory child (image path match={ok_image}, "
                                              f"model match={ok_model}, port owner match={ok_port}); not killed")})
            continue
        if not kill_and_verify(pid_int):
            log(f"[fail] memory child pid {pid_int} on port {port} is still alive after taskkill; record kept")
            result["failed"].append({"pid": pid_int, "port": port, "why": "taskkill failed or the process is still alive"})
            continue
        children.pop(key, None)
        changed = True
        log(f"[stop] memory child pid {pid_int} on port {port} was still alive; stopped")
        result["stopped"].append({"pid": pid_int, "port": port})
    if changed:
        _save_children(children, path)
    return result


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _website_data_dirs():
    out = []
    try:
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        raw = ((cfg.get("service") or {}).get("data_dir"))
        if raw:
            p = bp.resolve_value(str(raw), ROOT)
            out.append(p)
    except Exception:
        pass
    for p in (DIRS["data"] / "website", ROOT / "website" / "data"):
        p = Path(p)
        if p not in out:
            out.append(p)
    return out


def stop_saved_finetune_workers(log=print):
    """Stop fine-tune workers recorded in saved runs after image and --run-dir checks."""
    result = {"stopped": [], "failed": [], "refused": []}
    seen = set()
    for data_dir in _website_data_dirs():
        runs_dir = data_dir / "finetune" / "runs"
        if not runs_dir.is_dir():
            continue
        for d in sorted(runs_dir.iterdir(), key=lambda x: x.name):
            if not d.is_dir():
                continue
            run_dir = d.resolve()
            if str(run_dir).lower() in seen:
                continue
            seen.add(str(run_dir).lower())
            run = load_json(run_dir / "run.json")
            if not run or run.get("state") != "running":
                continue
            pid = run.get("worker_pid")
            try:
                pid_int = int(pid)
            except Exception:
                continue
            info = process_info(pid_int)
            if info is None:
                continue
            if "error" in info:
                log(f"[refuse] fine-tune worker pid {pid_int}: {info['error']}")
                result["refused"].append({"name": "finetune_worker", "pid": pid_int, "why": info["error"]})
                continue
            owned, why_own = tc.worker_owned_by_run(pid_int, run_dir, sys.executable, info,
                                                    created=run.get("worker_created"))
            if not owned:
                log(f"[refuse] pid {pid_int} is not the recorded fine-tune worker for {run_dir.name}: {why_own}; not killed")
                result["refused"].append({"name": "finetune_worker", "pid": pid_int,
                                          "why": f"ownership check failed: {why_own}"})
                continue
            if not kill_and_verify(pid_int, tree=True):
                log(f"[fail] fine-tune worker pid {pid_int} is still alive after taskkill; record kept")
                result["failed"].append({"name": "finetune_worker", "pid": pid_int,
                                         "why": "taskkill failed or the process is still alive"})
                continue
            try:
                progress = load_json(run_dir / "progress.json")
                progress["state"] = "stopped"
                progress["message"] = "Stopped by Stop-Bubba."
                progress["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                atomic_json(run_dir / "progress.json", progress)
                run["state"] = "stopped"
                if run.get("sessions"):
                    run["sessions"][-1]["state"] = "stopped"
                    run["sessions"][-1]["finished"] = progress["updated"]
                run["updated"] = progress["updated"]
                atomic_json(run_dir / "run.json", run)
            except Exception as e:
                log(f"[note] fine-tune worker stopped but run record update failed: {type(e).__name__}: {e}")
            log(f"[stop] fine-tune worker pid {pid_int} for run {run_dir.name} and its child tree stopped")
            result["stopped"].append({"name": "finetune_worker", "run_id": run_dir.name, "pid": pid_int})
    return result


def stop_recorded_processes(log=print):
    """Stop only processes recorded in logs/bubba-pids.json and memory-children.json.

    Every shutdown POST and kill goes through the recorded PID, image and
    script/config checks. Never kills by image name. Returns a summary dict.
    """
    pids = load_json(PID_FILE)
    summary = {"pid_file": str(PID_FILE), "had_pid_file": PID_FILE.exists(),
               "shutdown": [], "stopped": [], "refused": [], "children": [],
               "failed": [], "finetune_stopped": []}
    if not PID_FILE.exists():
        log("[note] no pid file found; no recorded processes to stop")

    def service_port(name, entry):
        try:
            if isinstance(entry, dict) and entry.get("port"):
                return int(entry["port"])
        except Exception:
            pass
        return int(sg.SERVICE_PORTS.get(name, 0))

    rec_ports = []
    for name in ("website", "graph", "jspace", "memory", "freedive"):
        entry = pids.get(name)
        if not isinstance(entry, dict):
            entry = {}
        port = service_port(name, entry)
        if entry.get("pid"):
            rec_ports.append(port)
        status = request_service_shutdown(name, port, entry, log=log)
        summary["shutdown"].append({"name": name, "port": port, "status": status})
    # Give the website time to cancel a running benchmark, stop its fine-tune
    # worker(s) and save a stopped record before any force kill. The fine-tune
    # shutdown waits up to 35 seconds for a trainer save, so wait longer here.
    wait_ports_closed(rec_ports or SERVICE_PORTS, seconds=40.0)
    for name in ("website", "graph", "jspace", "memory", "freedive"):
        info = pids.get(name)
        if not isinstance(info, dict):
            info = {}
        pid = info.get("pid")
        if not pid:
            continue
        pinfo = process_info(pid)
        if pinfo is None:
            continue
        ok, why = matches_process(pinfo, info.get("image"), info.get("script"), info.get("config"),
                                  created=info.get("created"))
        if not ok:
            log(f"[refuse] {name} pid {pid} was not started by this launcher ({why}); not killed")
            summary["refused"].append({"name": name, "pid": pid, "why": why})
            continue
        if not kill_and_verify(pid, tree=True):
            log(f"[fail] {name} pid {pid} is still alive after taskkill; record kept")
            summary["failed"].append({"name": name, "pid": pid, "why": "taskkill failed or the process is still alive"})
            continue
        log(f"[stop] {name} pid {pid} was still alive; stopped with its child tree")
        summary["stopped"].append({"name": name, "pid": pid})
    # Stop saved fine-tune workers directly (checks image and --run-dir first).
    ft_res = stop_saved_finetune_workers(log=log)
    summary["finetune_stopped"] = ft_res.get("stopped") or []
    summary["failed"].extend(ft_res.get("failed") or [])
    # A refused saved worker still has a running run record, so Stop must fail
    # and keep its PID file instead of reporting success.
    summary["failed"].extend(ft_res.get("refused") or [])
    # Memory child ports can stay open if the memory service was force-killed.
    child_res = stop_memory_children(log=log) or {}
    summary["failed"].extend(child_res.get("failed") or [])
    summary["children"] = list(load_json(CHILDREN_FILE).keys())
    swap = pids.get("llama_swap")
    if not isinstance(swap, dict):
        swap = {}
    pid = swap.get("pid")
    if pid:
        pinfo = process_info(pid)
        if pinfo is not None:
            ok, why = matches_process(pinfo, swap.get("image"), swap.get("script"), swap.get("config"),
                                      created=swap.get("created"))
            if not ok:
                log(f"[refuse] llama-swap pid {pid} was not started by this launcher ({why}); not killed")
                summary["refused"].append({"name": "llama_swap", "pid": pid, "why": why})
            elif not kill_and_verify(pid, tree=True):
                log(f"[fail] llama-swap pid {pid} is still alive after taskkill; record kept")
                summary["failed"].append({"name": "llama_swap", "pid": pid, "why": "taskkill failed or the process is still alive"})
            else:
                log(f"[stop] llama-swap pid {pid} and its child tree stopped")
                summary["stopped"].append({"name": "llama_swap", "pid": pid})
    wait_ports_closed(rec_ports + [sg.PORTS["memory_embed"], sg.PORTS["memory_rerank"]], seconds=12.0)
    return summary


def main():
    summary = stop_recorded_processes(log=print)
    wait_ports_closed(ALL_PORTS, seconds=8.0)
    still = []
    for name, port in PORTS:
        if port_open(port):
            owner = port_owner(port)
            still.append(f"{name}:{port}" + (f" (pid {owner})" if owner else ""))
    if still or summary.get("failed"):
        if still:
            print("[FAIL] these stack ports are still open: " + ", ".join(still))
            print("They were not started by this pid file or did not close; stop the owning process yourself.")
        if summary.get("failed"):
            print("[FAIL] some recorded processes were not stopped; their records were kept in " + str(PID_FILE))
        return 1
    try:
        PID_FILE.unlink()
    except Exception:
        pass
    ports_used = ", ".join(str(p) for p in sorted(set(ALL_PORTS)))
    print(f"Stop verified: ports {ports_used} are closed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
