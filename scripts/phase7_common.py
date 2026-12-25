#!/usr/bin/env python3
"""Shared helpers for Phase 7 (graph service, build b13435, paths from config/paths.json)."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import phase6_common as p6  # noqa: E402
import phase3_common as c  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = c.ROOT
LOGS = c.LOGS
CONFIGS = c.CONFIGS
GRAPH_DIR = bp.GRAPH
GRAPH_JSON = CONFIGS / "graph.json"
MEMORY_JSON = CONFIGS / "memory.json"
JSPACE_JSON = CONFIGS / "jspace.json"
JSPACE_DIR = bp.JSPACE
SERVICE_HOST = "127.0.0.1"
SERVICE_PORT = sg.PORTS["graph"]
SERVICE_URL = f"http://{SERVICE_HOST}:{SERVICE_PORT}"
MEMORY_URL = f"http://127.0.0.1:{sg.PORTS['memory']}"
JSPACE_URL = f"http://127.0.0.1:{sg.PORTS['jspace']}"
GRAPH_TOOL_PATHS = {
    "graph_add_note": "/tools/graph_add_note",
    "graph_add_link": "/tools/graph_add_link",
    "graph_search": "/tools/graph_search",
    "graph_get": "/tools/graph_get",
    "graph_update_note": "/tools/graph_update_note",
    "graph_update_link": "/tools/graph_update_link",
    "graph_delete_note": "/tools/graph_delete_note",
    "graph_delete_link": "/tools/graph_delete_link",
}
MEMORY_TOOL_PATHS = p6.MEMORY_TOOL_PATHS
JSPACE_TOOL_PATHS = p6.JSPACE_TOOL_PATHS

HOST = c.HOST
SERVER_BIN = c.SERVER_BIN
FRONT = c.FRONT
gpu_mem = c.gpu_mem
ram_status = c.ram_status
http_request = c.http_request
write_json = c.write_json
now = c.now
Tee = c.Tee
Sampler = p6.Sampler
svc_call = p6.svc_call
get_tools = p6.get_tools
run_tool_chat = p6.run_tool_chat
llm_turn = p6.llm_turn


class LocalService:
    """Start/stop a Python tool service and wait for /health."""

    def __init__(self, script, url, log_name, config=None):
        self.script = ROOT / script
        self.url = url
        self.log_name = log_name
        self.config = Path(config) if config else None
        self.proc = None
        self.logf = None

    def start(self, timeout=30):
        self.logf = open(LOGS / self.log_name, "w", encoding="utf-8")
        cmd = [sys.executable, "-B", str(self.script)]
        if self.config:
            cmd += ["--config", str(self.config)]
        self.proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=self.logf, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            st, body, _e = http_request("GET", self.url + "/health", timeout=1.5)
            if st == 200:
                return {"start_s": round(time.perf_counter() - t0, 3), "health": body,
                        "gpu": gpu_mem(), "ram": ram_status()}
            if self.proc.poll() is not None:
                raise RuntimeError(f"{self.script.name} exited code={self.proc.returncode}: "
                                   + "\n".join(c.tail(LOGS / self.log_name, 15)))
            time.sleep(0.05)
        raise RuntimeError(f"{self.script.name} health timeout: "
                           + "\n".join(c.tail(LOGS / self.log_name, 15)))

    def stop(self):
        st, body, _e = http_request("POST", self.url + "/admin/shutdown", {}, timeout=10)
        exit_code = None
        if self.proc is not None:
            try:
                self.proc.wait(timeout=15)
                exit_code = self.proc.returncode
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
            self.logf = None
        time.sleep(0.4)
        return {"shutdown_status": st, "exit_code": exit_code, "body": body,
                "gpu": gpu_mem(), "ram": ram_status()}


def graph_service(log_name="phase7-graph.stdout.log", config=None):
    return LocalService("scripts/graph_service.py", SERVICE_URL, log_name, config=config)


def jspace_service(log_name="phase7-jspace.stdout.log"):
    return LocalService("scripts/jspace_service.py", JSPACE_URL, log_name)


def memory_service(config, log_name="phase7-memory.stdout.log"):
    return LocalService("scripts/memory_service.py", MEMORY_URL, log_name, config=config)


def snapshot(running=None):
    return {"time": now(), "gpu": gpu_mem(), "ram": ram_status(),
            "running": running if running is not None
            else [r.get("model") for r in (c.swap_running() or [])],
            "llama_server": c.llama_server_count(), "llama_swap": c.swap_count()}


def run_router(tag, extra_args, timeout=120):
    cmd = [sys.executable, "-B", str(ROOT / "scripts/router.py"), "--tag", tag] + extra_args
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
    try:
        parsed = json.loads(r.stdout)
    except Exception:
        parsed = {"raw_stdout": r.stdout[:1200], "stderr": r.stderr[:500]}
    return {"exit": r.returncode, "cmd": cmd, "parsed": parsed}


def stop_everything(graph=None, jspace=None, memory_shutdown=True):
    out = {}
    for name, svc in (("graph_stop", graph), ("jspace_stop", jspace)):
        if svc is not None:
            try:
                out[name] = svc.stop()
            except Exception as e:
                out[name + "_error"] = f"{type(e).__name__}: {e}"
    if memory_shutdown:
        try:
            st, body, _e = http_request("POST", MEMORY_URL + "/admin/shutdown", {}, timeout=10)
            if st == 200:
                time.sleep(0.5)
            out["memory_shutdown"] = {"status": st, "body": body}
        except Exception as e:
            out["memory_shutdown_error"] = f"{type(e).__name__}: {e}"
    try:
        out["swap_unload"] = c.unload_all() if c.health_ok(sg.PORTS["llama_swap"], 0.5) else None
    except Exception as e:
        out["swap_unload_error"] = f"{type(e).__name__}: {e}"
    c.kill_all()
    time.sleep(1.0)
    out["final"] = {"gpu": gpu_mem(), "ram": ram_status(),
                    "llama_server": c.llama_server_count(), "llama_swap": c.swap_count()}
    return out
