#!/usr/bin/env python3
"""Shared helpers for Phase 5 (memory service, build b13435, paths from config/paths.json)."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import phase3_common as c  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = c.ROOT
LOGS = c.LOGS
CONFIGS = c.CONFIGS
MODELS = c.MODELS
MEMORY_DIR = bp.MEMORY
MEMORY_JSON = CONFIGS / "memory.json"
EMBED_MODEL = MODELS / "Qwen3-Embedding-0.6B-Q8_0.gguf"
RERANK_MODEL = MODELS / "qwen3-reranker-0.6b-q8_0.gguf"
SERVICE_HOST = "127.0.0.1"
SERVICE_PORT = sg.PORTS["memory"]
EMBED_PORT = sg.PORTS["memory_embed"]
RERANK_PORT = sg.PORTS["memory_rerank"]
SERVICE_URL = f"http://{SERVICE_HOST}:{SERVICE_PORT}"

HOST = c.HOST
SERVER_BIN = c.SERVER_BIN
Tee = c.Tee
now = c.now
gpu_mem = c.gpu_mem
ram_status = c.ram_status
http_request = c.http_request
write_json = c.write_json
kill_all = c.kill_all
llama_server_count = c.llama_server_count
swap_count = c.swap_count
tail = c.tail


def stop_pid(pid, timeout=8):
    """Stop one llama-server process by PID (does not touch other processes)."""
    try:
        subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    except Exception:
        pass
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        try:
            out = subprocess.check_output(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                text=True, stderr=subprocess.STDOUT, timeout=10)
            if str(pid) not in out:
                return True
        except Exception:
            return True
        time.sleep(0.2)
    return False


class LlamaProc:
    """One directly started llama-server process (embed or rerank)."""

    def __init__(self, name, model, port, flags, log_path, alias, timeout=180):
        self.name = name
        self.model = Path(model)
        self.port = int(port)
        self.flags = list(flags)
        self.log_path = Path(log_path)
        self.alias = alias
        self.timeout = timeout
        self.proc = None
        self.logf = None
        self.load_s = None
        self.gpu_before = None
        self.ram_before = None
        self.base = f"http://{HOST}:{self.port}"

    def start(self):
        self.gpu_before = gpu_mem()
        self.ram_before = ram_status()
        self.logf = open(self.log_path, "w", encoding="utf-8", errors="replace")
        args = [str(SERVER_BIN), "--host", HOST, "--port", str(self.port),
                "--model", str(self.model), "--alias", self.alias] + self.flags
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        t0 = time.perf_counter()
        self.proc = subprocess.Popen(args, cwd=str(ROOT), stdout=self.logf,
                                     stderr=subprocess.STDOUT, creationflags=creation)
        deadline = t0 + self.timeout
        while time.perf_counter() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"{self.name} exited code={self.proc.returncode}: {tail(self.log_path, 12)}")
            st, _b, _e = http_request("GET", self.base + "/health", timeout=1.5)
            if st == 200:
                self.load_s = round(time.perf_counter() - t0, 3)
                return self
            time.sleep(0.05)
        raise RuntimeError(f"{self.name} health timeout: {tail(self.log_path, 12)}")

    def info(self):
        return {"name": self.name, "port": self.port, "alias": self.alias,
                "load_to_health_s": self.load_s, "gpu_before": self.gpu_before,
                "ram_before": self.ram_before, "gpu_after_load": gpu_mem(),
                "ram_after_load": ram_status(), "log": str(self.log_path),
                "flags": self.flags}

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=5)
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
        time.sleep(0.5)
        return stop_pid(self.proc.pid) if self.proc is not None else True


def python_exe():
    return sys.executable


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default
