#!/usr/bin/env python3
"""Shared helpers for Phase 8 (website service, build b13435, paths from config/paths.json)."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import phase7_common as p7  # noqa: E402
import phase3_common as c  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = c.ROOT
LOGS = c.LOGS
CONFIGS = c.CONFIGS
WEBSITE_DIR = bp.WEBSITE
WEBSITE_DATA = WEBSITE_DIR / "data"
WEBSITE_JSON = CONFIGS / "website.json"
SERVICE_HOST = "127.0.0.1"
SERVICE_PORT = sg.PORTS["website"]
SERVICE_URL = f"http://{SERVICE_HOST}:{SERVICE_PORT}"
GRAPH_URL = p7.SERVICE_URL
JSPACE_URL = p7.JSPACE_URL
MEMORY_URL = p7.MEMORY_URL
EXPECTED_GRAPH_PATH = "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9"

HOST = c.HOST
FRONT = c.FRONT
gpu_mem = c.gpu_mem
ram_status = c.ram_status
http_request = c.http_request
write_json = c.write_json
now = c.now
Tee = c.Tee
Sampler = p7.Sampler
snapshot = p7.snapshot
svc_call = p7.svc_call
get_tools = p7.get_tools
run_tool_chat = p7.run_tool_chat


def website_service(log_name="phase8-website.stdout.log", config=None, url=None):
    return p7.LocalService("scripts/website_service.py", url or SERVICE_URL, log_name, config=config)


def graph_service(log_name="phase8-graph.stdout.log", config=None):
    return p7.graph_service(log_name, config=config)


def jspace_service(log_name="phase8-jspace.stdout.log"):
    return p7.jspace_service(log_name)


def memory_service(config, log_name="phase8-memory.stdout.log"):
    return p7.memory_service(config, log_name)


def get_json(url, timeout=30):
    st, body, el = http_request("GET", url, timeout=timeout)
    return {"status": st, "body": body, "elapsed_s": el}


def post_json(url, body, timeout=300):
    st, resp, el = http_request("POST", url, body, timeout=timeout)
    return {"status": st, "body": resp, "elapsed_s": el}


def gpu_compute_apps():
    """Return the nvidia-smi compute-app lines (Windows shows many desktop apps here)."""
    import subprocess
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
            text=True, stderr=subprocess.STDOUT, timeout=5).strip()
        return [ln.strip() for ln in out.splitlines() if ln.strip()]
    except Exception as e:
        return [f"error: {type(e).__name__}: {e}"]


def python_gpu_apps(apps):
    return [ln for ln in (apps or []) if "python" in ln.lower()]


def website_files():
    files = []
    if WEBSITE_DIR.exists():
        for p in sorted(WEBSITE_DIR.rglob("*")):
            if p.is_file():
                files.append({"path": str(p), "bytes": p.stat().st_size})
    return files


def external_refs(text):
    """Return matches of external URLs / protocol-relative links / CDN hints."""
    import re
    hits = []
    for pat in (r"https?://", r"//cdn", r"cdn\.", r"@import\s+url\("):
        hits += [m.group(0) for m in re.finditer(pat, text, flags=re.I)]
    return hits


def stop_everything(website=None, graph=None, jspace=None, memory_shutdown=True):
    out = {}
    for name, svc in (("website_stop", website), ("graph_stop", graph), ("jspace_stop", jspace)):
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
