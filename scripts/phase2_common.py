#!/usr/bin/env python3
"""Shared helpers for the Phase 2 tests (llama.cpp b13435, RTX 3060, paths from config/paths.json)."""
import base64
import ctypes
import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
import service_guard as sg
ROOT = bp.ROOT
BIN = ROOT / "tools/llama.cpp/b13435/llama-server.exe"
MODELS = ROOT / "models"
MODEL_4B = MODELS / "Qwen3.5-4B-Q4_K_M.gguf"
MMPROJ_4B = MODELS / "mmproj-Qwen3.5-4B-Q8_0.gguf"
MTP_4B = MODELS / "mtp-Qwen3.5-4B-Q4_0.gguf"
LOGS = ROOT / "logs"
TMP = ROOT / "tmp"
HOST = "127.0.0.1"
PORT = sg.PORTS["model_4b"]
BASE_URL = f"http://{HOST}:{PORT}"

for d in (LOGS, TMP):
    d.mkdir(parents=True, exist_ok=True)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.stdout = sys.stdout

    def log(self, s=""):
        line = str(s)
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def gpu_mem():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.STDOUT, timeout=15,
        ).strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        return {"used_mib": int(float(parts[0])), "total_mib": int(float(parts[1])),
                "util_pct": int(float(parts[2])) if len(parts) > 2 else None}
    except Exception as e:
        return {"error": str(e)}


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def ram_status():
    try:
        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        gb = 1024 ** 3
        return {"total_gb": round(ms.ullTotalPhys / gb, 2),
                "avail_gb": round(ms.ullAvailPhys / gb, 2),
                "used_gb": round((ms.ullTotalPhys - ms.ullAvailPhys) / gb, 2)}
    except Exception as e:
        return {"error": str(e)}


def llama_process_count():
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/FO", "CSV", "/NH"],
            text=True, stderr=subprocess.STDOUT, timeout=15,
        )
        return sum(1 for line in out.splitlines() if "llama-server.exe" in line.lower())
    except Exception:
        return -1


def stop_all_llama():
    """Stop only llama-server PIDs recorded by the Bubba launcher or memory service.

    Never kills by image name: a llama-server started outside Bubba stays alive.
    Returns True when no llama-server.exe process remains.
    """
    try:
        import stop_bubba as sb
        sb.stop_recorded_processes(log=lambda *_args, **_kwargs: None)
    except Exception:
        pass
    for _ in range(20):
        if llama_process_count() <= 0:
            return True
        time.sleep(0.5)
    return False


def request_json(method, path, body=None, timeout=600):
    url = BASE_URL + path
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status = r.status
            raw = r.read()
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read()
    elapsed = time.perf_counter() - t0
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return status, parsed, elapsed


def get_health(timeout=5):
    try:
        status, parsed, elapsed = request_json("GET", "/health", timeout=timeout)
        return status, parsed
    except Exception as e:
        return None, str(e)


HIGHLIGHT_RE = re.compile(
    r"(build 13435|CUDA0|loading model|model loaded|listening on|KV cache|"
    r"model buffer|compute buffer|RS buffer|loaded multimodal|MTP|mtp|draft|"
    r"speculative|n_ctx|offload|error|failed|failed to|warning|warn|"
    r"prompt cache|flash_attn|flash attention|tensor.*mtp|nextn)",
    re.IGNORECASE,
)


def log_highlights(path, max_lines=60):
    out = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.rstrip("\r\n")
                if HIGHLIGHT_RE.search(s):
                    out.append(s[:300])
                    if len(out) >= max_lines:
                        break
    except Exception as e:
        out.append(f"<log read error: {e}>")
    return out


def tail(path, n=40):
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        return lines[-n:]
    except Exception as e:
        return [f"<tail error: {e}>"]


class Server:
    def __init__(self, name, ctx_size, extra_args=None, mmproj=None, port=PORT,
                 log_path=None, timeout=300, alias="bubba-4b"):
        self.name = name
        self.ctx_size = ctx_size
        self.extra_args = list(extra_args or [])
        self.mmproj = mmproj
        self.port = port
        self.log_path = Path(log_path) if log_path else LOGS / f"phase2-server-{name}.log"
        self.timeout = timeout
        self.alias = alias
        self.proc = None
        self.logf = None
        self.gpu_before = None
        self.ram_before = None

    def start(self):
        stop_all_llama()
        time.sleep(1)
        self.gpu_before = gpu_mem()
        self.ram_before = ram_status()
        args = [
            str(BIN), "--host", HOST, "--port", str(self.port),
            "--model", str(MODEL_4B), "--alias", self.alias,
            "--ctx-size", str(self.ctx_size), "--n-gpu-layers", "99",
            "-lv", "4", "--jinja",
        ]
        if self.mmproj:
            args += ["--mmproj", str(self.mmproj)]
        args += self.extra_args
        self.logf = open(self.log_path, "w", encoding="utf-8", errors="replace")
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(
            args, cwd=str(ROOT), stdout=self.logf, stderr=subprocess.STDOUT,
            creationflags=creation,
        )
        t0 = time.perf_counter()
        deadline = t0 + self.timeout
        last_health = None
        while time.perf_counter() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"server {self.name} exited early code={self.proc.returncode}; "
                    f"tail={tail(self.log_path, 15)}"
                )
            code, body = get_health(timeout=3)
            last_health = (code, body)
            if code == 200:
                break
            time.sleep(1)
        else:
            raise RuntimeError(
                f"server {self.name} health timeout ({self.ctx_size} ctx); "
                f"last_health={last_health}; tail={tail(self.log_path, 15)}"
            )
        self.start_seconds = time.perf_counter() - t0
        return self

    def info(self):
        return {
            "name": self.name,
            "ctx_size": self.ctx_size,
            "extra_args": self.extra_args,
            "mmproj": str(self.mmproj) if self.mmproj else None,
            "health": get_health(),
            "load_seconds_to_health": round(getattr(self, "start_seconds", 0.0), 2),
            "gpu_before": self.gpu_before,
            "gpu_after_load": gpu_mem(),
            "ram_before": self.ram_before,
            "ram_after_load": ram_status(),
            "highlights": log_highlights(self.log_path),
            "server_log": str(self.log_path),
        }

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass
            try:
                self.proc.wait(timeout=8)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
                try:
                    self.proc.wait(timeout=5)
                except Exception:
                    pass
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
            self.logf = None
        stop_all_llama()
        time.sleep(2)
        return {"gpu_after_stop": gpu_mem(), "ram_after_stop": ram_status(),
                "llama_server_processes": llama_process_count()}

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()
        return False


def make_png(path, width=384, height=384):
    """Draw a white image with one red square in the center. Pure stdlib PNG."""
    x0, y0, x1, y1 = 112, 112, 272, 272
    rows = []
    for y in range(height):
        row = bytearray()
        row.append(0)  # filter type None
        for x in range(width):
            if x0 <= x < x1 and y0 <= y < y1:
                row += bytes((220, 30, 30))
            else:
                row += bytes((255, 255, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(typ, data):
        return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xffffffff)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)
    return path


def write_json(path, obj):
    p = Path(path)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
