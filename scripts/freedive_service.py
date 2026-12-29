#!/usr/bin/env python3
"""BubbaAI FreeDive bridge service: loopback-only HTTP service for the helper.

Runs on a guarded loopback port from config/freedive.json portCandidates
(8090, 8091 or 8092; never the fixed stack ports 8080 and 8084 to 8089).
Every route except GET /health needs the per-run token from
data/freedive/service-token.txt in the X-Bubba-Token header. The token is
never logged or written to the page.

Routes:
  GET  /health
  GET  /tools
  POST /tools/freedive_screenshot
  POST /tools/freedive_click
  POST /tools/freedive_type
  POST /tools/freedive_key
  POST /tools/freedive_open
  POST /tools/freedive_stop
  POST /admin/shutdown

The helper process starts lazily on the first tool call and stops after idle
seconds, on Stop (release keys and mouse first, then confirm, then end the
process), and on shutdown. If the vendored runtime is missing or the helper is
offline, every tool returns the plain error "FreeDive is off: ...".
"""
import argparse
import base64
import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import service_guard as sg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
_FREEDIVE_OWN_PORTS = {sg.DEFAULT_PORTS["freedive"], sg.PORTS["freedive"]}
FORBIDDEN_PORTS = frozenset((set(sg.DEFAULT_PORTS.values()) | set(sg.PORTS.values())) - _FREEDIVE_OWN_PORTS)
TOKEN_HEADER = "X-Bubba-Token"

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "freedive_screenshot",
        "description": "Take one picture of the screen on this PC with FreeDive and return its id, size and bytes. Safe; no approval needed.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "freedive_click",
        "description": "Move the real mouse and click at screenshot coordinates x, y. Needs approval and whole-screen consent.",
        "parameters": {"type": "object", "properties": {
            "x": {"type": "integer"}, "y": {"type": "integer"},
            "button": {"type": "string", "enum": ["left", "right", "middle"]},
            "count": {"type": "integer", "enum": [1, 2]}},
            "required": ["x", "y"], "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "freedive_type",
        "description": "Type text with the real keyboard on this PC. Needs approval and whole-screen consent.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}},
                       "required": ["text"], "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "freedive_key",
        "description": "Press one key or key combo such as enter, escape or ctrl+s on this PC. Needs approval and whole-screen consent.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}},
                       "required": ["name"], "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "freedive_open",
        "description": "Open an app, folder or link on this PC. Needs approval and whole-screen consent; protected places are refused.",
        "parameters": {"type": "object", "properties": {"target": {"type": "string"}},
                       "required": ["target"], "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "freedive_stop",
        "description": "Stop FreeDive now. Releases held keys and mouse buttons first, then confirms stopped. Safe; no approval needed.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
]
TOOL_NAMES = tuple(t["function"]["name"] for t in TOOL_SCHEMAS)


def _rel(value):
    p = Path(str(value))
    return p if p.is_absolute() else (ROOT / p)


def load_config(path):
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("freedive config must be a JSON object")
    return data, p


def deny_text(deny_path, text, extra_path=None):
    """Return True when the text names a protected drive or folder from a deny list."""
    s = str(text or "")
    low = s.lower()
    import re
    for path in (deny_path, extra_path):
        if not path:
            continue
        try:
            p = Path(path)
            if not p.is_file():
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for d in data.get("drives") or []:
            d = str(d).strip()
            if d and re.search(r"(?i)(?<![a-z0-9])" + re.escape(d) + r"(?=[\\/\s]|$)", s):
                return True
        for name in data.get("folders") or []:
            if str(name).strip() and str(name).lower() in low:
                return True
        for item in data.get("paths") or []:
            if str(item).strip() and str(item).lower() in low:
                return True
    return False


class FreediveService:
    def __init__(self, config_path, port=None, helper_script=None, python_exe=None, root=None):
        self.config, self.config_path = load_config(config_path)
        self.root = Path(root) if root is not None else ROOT
        self.install_home = self._rel(self.config.get("installHome") or "tools/freedive")
        self.data_dir = self._rel(self.config.get("dataDir") or "data/freedive")
        self.home_dir = self._rel(self.config.get("homeDir") or "data/freedive/home")
        self.cache_dir = self._rel(self.config.get("cacheDir") or "data/freedive/cache")
        self.temp_dir = self._rel(self.config.get("tempDir") or "data/freedive/tmp")
        self.models_dir = self._rel(self.config.get("modelsDir") or "data/freedive/models")
        self.shots_dir = self._rel(self.config.get("shotsDir") or "data/freedive/shots")
        self._runtime_cache = None
        self.deny_file = self._rel(self.config.get("denyListFile") or "config/computer-scope.json")
        self.extra_deny_file = self._rel("private/computer-scope.json")
        self.python_exe = Path(python_exe) if python_exe else self._rel(self.config.get("pythonExe") or "tools/freedive/vendor/python/python.exe")
        self.helper_script = Path(helper_script) if helper_script else self._rel(self.config.get("helperScript") or "scripts/freedive_helper.py")
        self.idle_stop_s = float(self.config.get("idleStopS", 120))
        self.helper_timeout_s = float(self.config.get("helperTimeoutS", 15))
        self.call_timeout_s = float(self.config.get("callTimeoutS", 12))
        self.max_shot_bytes = int(self.config.get("maxShotBytes", 400000))
        self.max_edge = int(self.config.get("screenshotMaxEdge", 1280))
        self.max_type_chars = int(self.config.get("maxTypeChars", 4000))
        for d in (self.data_dir, self.home_dir, self.cache_dir, self.temp_dir, self.models_dir, self.shots_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.token = secrets.token_urlsafe(24)
        self.token_file = self.data_dir / "service-token.txt"
        self.port_file = self.data_dir / "service-port.txt"
        self.token_file.write_text(self.token, encoding="utf-8")
        self.port = None
        self.proc = None
        self._io_lock = threading.Lock()
        self._reader = None
        self._lines = queue.Queue()
        self._last_used = 0.0
        self._stop_evt = threading.Event()
        self.request_count = 0
        self.started = time.strftime("%Y-%m-%d %H:%M:%S")

    # ---------- helper process ----------
    def _rel(self, value):
        p = Path(os.path.expandvars(str(value)))
        if p.is_absolute():
            return p
        return self.root / p

    def browser_path(self):
        """Return the resolved browser path: browserPath first, then browserCandidates."""
        configured = str(self.config.get("browserPath") or "").strip()
        if configured:
            p = self._rel(configured)
            return str(p) if p.is_file() else None
        for cand in self.config.get("browserCandidates") or []:
            p = self._rel(str(cand))
            if p.is_file():
                return str(p)
        return None

    def runtime_ready(self):
        """True only when the environment imports FreeDive's modules and the browser path resolves."""
        now = time.time()
        if self._runtime_cache and now - self._runtime_cache[0] < 3.0:
            return self._runtime_cache[1]
        ok = False
        try:
            files_ok = (self.python_exe.is_file() and self.helper_script.is_file()
                        and self.install_home.is_dir() and bool(self.browser_path()))
            if files_ok:
                probe = ("import os, sys; "
                         "sys.path.insert(0, os.environ.get('FREEDIVE_SRC_DIR', '')); "
                         "from freedive.clock import SessionClock; "
                         "from freedive.commands import parse_line; "
                         "from freedive.act.backend import live_backend; "
                         "from freedive.act.executor import Executor; "
                         "from freedive.capture.backends import make_backend; "
                         "from freedive.capture.displays import pick_display; "
                         "from freedive.capture.gate import encode_jpeg; "
                         "print('FREEDIVE_IMPORTS_OK')")
                proc = subprocess.run(
                    [str(self.python_exe), "-B", "-c", probe],
                    capture_output=True, text=True, timeout=15, cwd=str(self.root),
                    env=self._env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                ok = proc.returncode == 0 and "FREEDIVE_IMPORTS_OK" in (proc.stdout or "")
        except Exception:
            ok = False
        self._runtime_cache = (now, ok)
        return ok

    def _env(self):
        env = dict(os.environ)
        env.update({
            "FREEDIVE_HOME": str(self.home_dir),
            "FREEDIVE_CACHE_DIR": str(self.cache_dir),
            "FREEDIVE_TMP_DIR": str(self.temp_dir),
            "FREEDIVE_DATA_DIR": str(self.data_dir),
            "FREEDIVE_MODELS_DIR": str(self.models_dir),
            "FREEDIVE_SHOTS_DIR": str(self.shots_dir),
            "FREEDIVE_DENY_FILE": str(self.deny_file),
            "FREEDIVE_DENY_EXTRA_FILE": str(self.extra_deny_file),
            "FREEDIVE_SRC_DIR": str(self.install_home / "src"),
            "FREEDIVE_BROWSER_PATH": str(self.config.get("browserPath") or ""),
            "FREEDIVE_BROWSER_CANDIDATES": json.dumps([str(self._rel(str(c))) for c in (self.config.get("browserCandidates") or [])]),
            "FREEDIVE_SHIELD": "1",
            "HOME": str(self.home_dir),
            "USERPROFILE": str(self.home_dir),
            "APPDATA": str(self.home_dir),
            "LOCALAPPDATA": str(self.cache_dir),
            "XDG_CACHE_HOME": str(self.cache_dir),
            "XDG_CONFIG_HOME": str(self.home_dir),
            "TMP": str(self.temp_dir),
            "TEMP": str(self.temp_dir),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        src = self.install_home / "src"
        old = env.get("PYTHONPATH") or ""
        env["PYTHONPATH"] = str(src) + (os.pathsep + old if old else "")
        return env

    def _start_helper(self):
        if self.proc is not None and self.proc.poll() is None:
            return True
        if not self.python_exe.is_file():
            raise RuntimeError(f"FreeDive is off: the vendored runtime is not installed at {self.python_exe}")
        if not self.helper_script.is_file():
            raise RuntimeError(f"FreeDive is off: the helper script is missing at {self.helper_script}")
        if not self.install_home.is_dir():
            raise RuntimeError(f"FreeDive is off: the vendored FreeDive copy is missing at {self.install_home}")
        self.proc = subprocess.Popen(
            [str(self.python_exe), "-B", str(self.helper_script)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", cwd=str(self.root), env=self._env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._reader = threading.Thread(target=self._read_stdout, args=(self.proc,), daemon=True)
        self._reader.start()
        self._last_used = time.time()
        return True

    def _read_stdout(self, proc):
        try:
            for line in proc.stdout:
                self._lines.put(line)
        except Exception:
            pass
        finally:
            self._lines.put(None)

    def _kill_helper(self):
        p = self.proc
        self.proc = None
        if p is None:
            return
        try:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except Exception:
                    p.kill()
        except Exception:
            pass
        try:
            if p.stdin:
                p.stdin.close()
        except Exception:
            pass

    def _call_helper(self, req, timeout=None):
        timeout = float(timeout or self.helper_timeout_s)
        with self._io_lock:
            try:
                self._start_helper()
            except RuntimeError as exc:
                return {"ok": False, "error": str(exc)}
            while not self._lines.empty():
                try:
                    self._lines.get_nowait()
                except Exception:
                    break
            p = self.proc
            if p is None or p.poll() is not None:
                return {"ok": False, "error": "FreeDive is off: the helper stopped before the call."}
            try:
                p.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
                p.stdin.flush()
            except Exception as exc:
                self._kill_helper()
                return {"ok": False, "error": f"FreeDive is off: the helper could not be reached ({type(exc).__name__})."}
            try:
                line = self._lines.get(timeout=min(timeout, self.call_timeout_s))
            except queue.Empty:
                self._kill_helper()
                return {"ok": False, "error": "FreeDive is off: the helper did not answer in time, so it was stopped."}
            if line is None:
                self._kill_helper()
                return {"ok": False, "error": "FreeDive is off: the helper exited."}
            self._last_used = time.time()
            try:
                out = json.loads(line)
                return out if isinstance(out, dict) else {"ok": False, "error": "FreeDive is off: helper reply was not JSON."}
            except Exception:
                return {"ok": False, "error": "FreeDive is off: helper reply was not JSON."}

    def stop_helper(self):
        """Release held input first, confirm, then end the helper process."""
        released = []
        confirmed = False
        if self.proc is not None and self.proc.poll() is None:
            reply = self._call_helper({"op": "stop"}, timeout=5)
            released = list(reply.get("released") or [])
            confirmed = bool(reply.get("confirmed"))
            if not reply.get("ok"):
                return {"ok": False, "stopped": False, "confirmed": False, "released": released,
                        "error": reply.get("error") or "FreeDive stop failed: held input was not released."}
        self._kill_helper()
        return {"ok": True, "stopped": True, "confirmed": confirmed, "released": [r for r in released if r],
                "message": "FreeDive stopped." + (f" Released: {', '.join(r for r in released if r)}." if released else "")}

    def current_window(self):
        """Return the focused window title, process, path, PID and elevation. No input and no picture."""
        reply = self._call_helper({"op": "window"})
        if not reply.get("ok"):
            return {"ok": False, "window": "", "error": reply.get("error") or "FreeDive is off: the helper did not answer."}
        out = {"ok": True, "window": str(reply.get("window") or "")}
        for key in ("process", "pid", "exe_path", "elevated"):
            if key in reply:
                out[key] = reply.get(key)
        return out

    def _idle_loop(self):
        while not self._stop_evt.wait(1.0):
            if self.proc is not None and self.proc.poll() is None and self.idle_stop_s > 0:
                if time.time() - self._last_used > self.idle_stop_s:
                    try:
                        self.stop_helper()
                    except Exception:
                        pass

    # ---------- tool calls ----------
    def _validate(self, name, args):
        if not isinstance(args, dict):
            raise ValueError("tool arguments must be a JSON object")
        if name == "freedive_screenshot":
            return {"op": "shot", "max_edge": self.max_edge}
        if name == "freedive_click":
            try:
                x = int(args.get("x"))
                y = int(args.get("y"))
            except Exception:
                raise ValueError("click needs whole-number x and y")
            if x < 0 or y < 0:
                raise ValueError("click coordinates must be zero or more")
            button = str(args.get("button") or "left").lower()
            if button not in ("left", "right", "middle"):
                raise ValueError("button must be left, right or middle")
            count = int(args.get("count") or 1)
            if count not in (1, 2):
                raise ValueError("count must be 1 or 2")
            return {"op": "click", "x": x, "y": y, "button": button, "count": count}
        if name == "freedive_type":
            text = args.get("text")
            if not isinstance(text, str) or not text:
                raise ValueError("type needs text")
            if len(text) > self.max_type_chars:
                raise ValueError(f"text is too long (max {self.max_type_chars} chars)")
            return {"op": "type", "text": text}
        if name == "freedive_key":
            key = args.get("name") if args.get("name") is not None else args.get("keys")
            key = str(key or "").strip()
            if not key or len(key) > 40:
                raise ValueError("key needs one key name such as enter or ctrl+s")
            return {"op": "key", "name": key}
        if name == "freedive_open":
            target = str(args.get("target") or args.get("app") or args.get("url") or "").strip()
            if not target or len(target) > 500:
                raise ValueError("open needs an app, folder or link")
            return {"op": "open", "target": target}
        if name == "freedive_stop":
            return {"op": "stop"}
        raise ValueError(f"unknown tool {name}")

    def call_tool(self, name, args):
        if name not in TOOL_NAMES:
            raise ValueError(f"unknown tool {name}")
        if name == "freedive_stop":
            return self.stop_helper()
        req = self._validate(name, args)
        blob = " ".join(str(v) for v in req.values() if isinstance(v, (str, int)))
        if deny_text(self.deny_file, blob, self.extra_deny_file):
            return {"ok": False, "error": "blocked by the deny list: the request names a protected place."}
        reply = self._call_helper(req)
        if not reply.get("ok"):
            return {"ok": False, "error": reply.get("error") or "FreeDive is off: the helper did not answer."}
        if name == "freedive_screenshot":
            try:
                raw = base64.b64decode(reply.get("jpeg_b64") or "", validate=False)
            except Exception:
                return {"ok": False, "error": "FreeDive returned a picture that could not be read."}
            if not raw:
                return {"ok": False, "error": "FreeDive returned an empty picture."}
            if len(raw) > self.max_shot_bytes:
                return {"ok": False, "error": f"screenshot is too large ({len(raw)} bytes, max {self.max_shot_bytes})."}
            shot_id = uuid.uuid4().hex[:20]
            path = self.shots_dir / f"{shot_id}.jpg"
            path.write_bytes(raw)
            return {"ok": True, "shot_id": shot_id, "width": reply.get("width"), "height": reply.get("height"),
                    "bytes": len(raw), "url": f"/api/freedive/shot?id={shot_id}",
                    "note": "Screenshot saved on this PC; view it in the reply."}
        out = dict(reply)
        out["ok"] = True
        out["tool"] = name
        return out

    def health(self):
        ready = self.runtime_ready()
        return {"status": "ok", "service": "bubba-freedive", "version": "pass104b",
                "host": "127.0.0.1", "port": self.port, "data_dir": str(self.data_dir),
                "runtime_ready": ready, "browser_path": self.browser_path(),
                "started": self.started, "request_count": self.request_count}

    def shutdown(self):
        self._stop_evt.set()
        try:
            self.stop_helper()
        except Exception:
            pass
        for f in (self.token_file, self.port_file):
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass


def pick_port(candidates, override=None):
    if override is not None:
        port = int(override)
        if port in FORBIDDEN_PORTS:
            raise SystemExit(f"[FAIL] port {port} is a fixed BubbaAI stack port; pick another loopback port")
        return port
    clean = []
    for c in candidates or []:
        try:
            port = int(c)
        except Exception:
            continue
        if port in FORBIDDEN_PORTS or not (1 <= port <= 65535):
            continue
        clean.append(port)
    for port in clean:
        if not sg.port_open(port):
            return port
    raise SystemExit(f"[FAIL] no free FreeDive port in {clean}; close the listener or change portCandidates")


def make_handler(svc):
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        server_version = "BubbaFreedive/1.0"
        timeout = 30

        def setup(self):
            super().setup()
            self._request_deadline = time.monotonic() + float(self.timeout or 30)
            sg.install_deadline_reader(self)

        def log_message(self, fmt, *args):
            return

        def _host_ok(self):
            return sg.host_allowed(self.headers.get("Host"), svc.port)

        def _send_json(self, status, obj, close=False):
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if close:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(raw)
            try:
                self.wfile.flush()
            except Exception:
                pass

        def _token_ok(self):
            got = str(self.headers.get(TOKEN_HEADER) or "")
            return bool(got) and secrets.compare_digest(got, svc.token)

        def do_GET(self):
            try:
                if not self._host_ok():
                    self._send_json(403, {"ok": False, "error": "local host only (127.0.0.1)"})
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), svc.port, allowed_ports=(8089, svc.port)):
                    self._send_json(403, {"ok": False, "error": "cross-origin GET blocked"})
                    return
                path = self.path.split("?", 1)[0]
                if path == "/health":
                    self._send_json(200, svc.health())
                    return
                if not self._token_ok():
                    self._send_json(401, {"ok": False, "error": "missing or wrong service token"})
                    return
                svc.request_count += 1
                if path == "/tools":
                    self._send_json(200, {"ok": True, "tools": TOOL_SCHEMAS, "tool_names": list(TOOL_NAMES)})
                elif path == "/window":
                    self._send_json(200, svc.current_window())
                elif path in ("/docs", "/api"):
                    self._send_json(200, {"service": "bubba-freedive", "port": svc.port,
                                          "routes": ["/health", "/tools", "/tools/<name>", "/window", "/admin/shutdown"]})
                else:
                    self._send_json(404, {"ok": False, "error": "not found"})
            except BrokenPipeError:
                pass
            except Exception as e:
                try:
                    self._send_json(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
                except Exception:
                    pass

        def do_POST(self):
            try:
                if not self._host_ok():
                    sg.drain_body(self)
                    self._send_json(403, {"ok": False, "error": "local host only (127.0.0.1)"}, close=True)
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), svc.port, allowed_ports=(8089, svc.port)):
                    sg.drain_body(self)
                    self._send_json(403, {"ok": False, "error": "cross-origin POST blocked"}, close=True)
                    return
                if not sg.content_type_is_json(self.headers.get("Content-Type")):
                    sg.drain_body(self)
                    self._send_json(415, {"ok": False, "error": "POST requests must use Content-Type: application/json"}, close=True)
                    return
                if not self._token_ok():
                    sg.drain_body(self)
                    self._send_json(401, {"ok": False, "error": "missing or wrong service token"}, close=True)
                    return
                body = sg.read_json_object(self)
                path = self.path.split("?", 1)[0]
                svc.request_count += 1
                if path == "/admin/shutdown":
                    self._send_json(200, {"ok": True, "service": "bubba-freedive", "shutting_down": True})
                    threading.Thread(target=_shutdown_soon, args=(self.server, svc), daemon=True).start()
                    return
                if path.startswith("/tools/"):
                    name = path[len("/tools/"):].strip("/")
                    if name not in TOOL_NAMES:
                        self._send_json(404, {"ok": False, "error": f"unknown tool {name}"})
                        return
                    try:
                        res = svc.call_tool(name, body)
                    except ValueError as e:
                        self._send_json(400, {"ok": False, "error": str(e)})
                        return
                    self._send_json(200, res)
                    return
                self._send_json(404, {"ok": False, "error": "not found"})
            except sg.BodyTooLarge as e:
                self._send_json(413, {"ok": False, "error": str(e)}, close=True)
            except BrokenPipeError:
                pass
            except ValueError as e:
                self._send_json(400, {"ok": False, "error": str(e)})
            except Exception as e:
                try:
                    self._send_json(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
                except Exception:
                    pass

    return Handler


def _shutdown_soon(server, svc):
    try:
        svc.shutdown()
    except Exception:
        pass
    try:
        server.shutdown()
    except Exception:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="BubbaAI FreeDive bridge service (loopback only).")
    ap.add_argument("--config", required=True)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--helper-script", default=None)
    ap.add_argument("--python-exe", default=None)
    args = ap.parse_args(argv)
    svc = FreediveService(args.config, port=args.port, helper_script=args.helper_script, python_exe=args.python_exe)
    port = pick_port(svc.config.get("portCandidates"), override=args.port)
    svc.port = port
    svc.port_file.write_text(str(port), encoding="utf-8")
    server = sg.LocalHTTPServer(("127.0.0.1", port), make_handler(svc))
    threading.Thread(target=svc._idle_loop, daemon=True).start()
    print(json.dumps({"ok": True, "service": "bubba-freedive", "port": port, "host": "127.0.0.1",
                      "data_dir": str(svc.data_dir), "runtime_ready": svc.runtime_ready()}), flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        svc.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
