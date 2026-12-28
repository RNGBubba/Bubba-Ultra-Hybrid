#!/usr/bin/env python3
"""Pass 138 front-door swap test: generated config, real front door, cards, sidecars.

Uses fakes only for model traffic, plus one short run of the real llama-swap.exe
with a fake endpoint and no model load and no GPU work. Temp files stay under the
repo tmp folder.

Checks:
  1. Generated config: local GGUF and endpoint entries under app model ids; the
     tracked config stays byte-for-byte unchanged; the endpoint key is never in
     YAML and comes in through an environment variable; real llama-swap -validate
     passes with the env and reports the missing env plainly without it.
  2. Endpoint bridge and real llama-swap v284: outside client gets the swapped
     model under the app id, upstream gets the endpoint key and model id, SSE
     streams, -watch-config reloads only after a real config change, and a dead
     endpoint gives a plain 502 while the rest keeps working.
  3. WebsiteService swap routes: one map for the Models cards and Settings >
     Models; reload on a same-file change; restart only when the file path or a
     used endpoint key changes; no reload when nothing changed; missing local
     file refused and reported; dead endpoint reported; tools flag and warnings.
  4. Sidecars with any model: memory, J-Space and graph tool loops on an
     endpoint mapped to app ids in chat and coding; tools-off model sends no
     tools and shows the plain notice; agent chat carries the same notice; card
     Swap/Swap back dialog markers.
"""
import http.client
import http.server
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import front_door_config as fdc  # noqa: E402
import model_sources as ms  # noqa: E402
import service_guard as sg  # noqa: E402
import serving_auth as sa  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass138-front-door-swap.txt"
OUT_JSON = LOGS / "pass138-front-door-swap.json"
TEST_DIR = bp.TEMP / f"_front_door_swap_test_{os.getpid()}"
EXE = ROOT / "tools" / "llama-swap" / "v284" / "llama-swap.exe"
BRIDGE = ROOT / "scripts" / "endpoint_bridge.py"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("could not pick a free test port")


def http_req(method, url, body=None, headers=None, timeout=20):
    u = urllib.parse.urlsplit(url)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    hd = dict(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = bytes(body)
        else:
            data = json.dumps(body).encode("utf-8")
            hd.setdefault("Content-Type", "application/json")
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    try:
        conn.request(method, path, body=data, headers=hd)
        r = conn.getresponse()
        raw = r.read()
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        return r.status, hdrs, raw
    finally:
        conn.close()


def parse_body(raw):
    try:
        return json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return raw.decode("utf-8", errors="replace")


def wait_url(url, timeout=10.0, want=200):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            st, _h, _raw = http_req("GET", url, timeout=1.5)
            if st == want:
                return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:800]}", flush=True)
    return bool(cond)


def kill_tree(pid):
    if not pid:
        return
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        except Exception:
            pass
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass


def pack_string(s):
    b = s.encode("utf-8")
    return struct.pack("<Q", len(b)) + b


def make_gguf(path, arch="qwen3", ctx=32768, blocks=24, heads=16, heads_kv=8, emb=2048, ftype=15):
    """Write a tiny synthetic GGUF header (no tensor data) for the fake add-model test."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kv = [
        ("general.architecture", 8, arch),
        ("general.name", 8, path.stem),
        ("general.file_type", 4, ftype),
        (f"{arch}.context_length", 4, ctx),
        (f"{arch}.block_count", 4, blocks),
        (f"{arch}.attention.head_count", 4, heads),
        (f"{arch}.attention.head_count_kv", 4, heads_kv),
        (f"{arch}.embedding_length", 4, emb),
    ]
    raw = bytearray(b"GGUF" + struct.pack("<I", 3) + struct.pack("<Q", 0) + struct.pack("<Q", len(kv)))
    for key, vtype, val in kv:
        raw += pack_string(key) + struct.pack("<I", vtype)
        if vtype == 8:
            raw += pack_string(str(val))
        else:
            raw += struct.pack("<I", int(val))
    path.write_bytes(bytes(raw))
    return path


# ---------------- fake HTTP servers ----------------

class FakeSwap(http.server.BaseHTTPRequestHandler):
    """Fake llama-swap front door for WebsiteService tests (no model load)."""
    running = []
    models = [{"id": "bubba-4b", "capabilities": {"function_calling": True}},
              {"id": "bubba-9b", "capabilities": {"function_calling": True}}]
    calls = []
    unload_calls = 0

    def log_message(self, *args):
        return

    def _send(self, code, obj, ctype="application/json"):
        raw = obj.encode("utf-8") if isinstance(obj, str) else json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, "OK", "text/plain")
        elif path == "/running":
            self._send(200, {"running": [{"model": m, "state": "ready"} for m in type(self).running]})
        elif path == "/v1/models":
            self._send(200, {"object": "list", "data": type(self).models})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        type(self).calls.append({"path": path, "body": body})
        if path == "/api/models/unload":
            type(self).unload_calls += 1
            type(self).running = []
            self._send(200, {"ok": True, "unloaded": True})
            return
        if path == "/v1/chat/completions":
            self._send(200, {"id": "swap-1", "object": "chat.completion",
                             "choices": [{"index": 0, "message": {"role": "assistant",
                                                                  "content": "Swap front-door reply."},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7}})
            return
        self._send(404, {"error": "not found"})


class FakeEndpoint(http.server.BaseHTTPRequestHandler):
    """Fake chat-completions endpoint: models list, auth check, tool call once, then answer."""
    key = "sk-ep-secret-1380"
    models = ["remote-a", "remote-b"]
    calls = []
    mode = "reply"  # reply | tool_once

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def _auth_ok(self):
        if not type(self).key:
            return True
        return (self.headers.get("Authorization") or "") == "Bearer " + type(self).key

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/v1/models", "/models"):
            if not self._auth_ok():
                self._send(401, {"error": {"message": "bad key"}})
                return
            self._send(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in type(self).models]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        auth = self.headers.get("Authorization") or ""
        type(self).calls.append({"path": path, "auth": auth, "body": body,
                                 "has_auth": bool(auth)})
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        if not self._auth_ok():
            self._send(401, {"error": {"message": "bad key"}})
            return
        msgs = body.get("messages") or []
        tools = body.get("tools") or []
        tool_msgs = [m for m in msgs if isinstance(m, dict) and m.get("role") == "tool"]
        if type(self).mode == "tool_once" and tools and not tool_msgs:
            names = []
            for t in tools:
                fn = t.get("function") if isinstance(t, dict) else None
                if isinstance(fn, dict) and fn.get("name"):
                    names.append(fn["name"])
            name = "memory_search" if "memory_search" in names else (names[0] if names else "")
            args = {"query": "lunch room"} if name == "memory_search" else {}
            msg = {"role": "assistant", "content": "",
                   "tool_calls": [{"id": "call_1", "type": "function",
                                   "function": {"name": name, "arguments": json.dumps(args)}}]}
            finish = "tool_calls"
        else:
            text = "Endpoint reply."
            if tool_msgs:
                text = "Endpoint tool reply: " + str(tool_msgs[-1].get("content"))[:200]
            msg = {"role": "assistant", "content": text}
            finish = "stop"
        self._send(200, {"id": "ep-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                         "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9}})


class FakeTool(http.server.BaseHTTPRequestHandler):
    """Fake tool service (memory/J-Space/graph all point here in the test)."""
    calls = []
    schemas = [{"type": "function", "function": {
        "name": "memory_search", "description": "Search memory",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}}}}]

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {"ok": True})
        elif path == "/tools":
            self._send(200, {"ok": True, "tools": type(self).schemas})
        else:
            self._send(404, {"ok": False})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8", errors="replace") if n else ""
        type(self).calls.append({"path": self.path.split("?")[0], "body": raw[:300]})
        self._send(200, {"ok": True, "results": [{"text": "The lunch room is on floor 2."}]})


class LiveUpstream(http.server.BaseHTTPRequestHandler):
    """Fake endpoint behind the real llama-swap and the real bridge script."""
    key = "sk-live-bridge-5566"
    models = ["remote-a", "remote-b"]
    calls = []

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/v1/models", "/models"):
            if (self.headers.get("Authorization") or "") != "Bearer " + type(self).key:
                self._send(401, {"error": {"message": "bad key"}})
                return
            self._send(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in type(self).models]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        auth = self.headers.get("Authorization") or ""
        type(self).calls.append({"path": path, "auth": auth, "body": body,
                                 "xkey": self.headers.get("x-api-key") or ""})
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        if auth != "Bearer " + type(self).key:
            self._send(401, {"error": {"message": "bad key"}})
            return
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for piece in ("Live ", "stream ", "reply"):
                chunk = {"id": "ls1", "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return
        self._send(200, {"id": "live-1", "object": "chat.completion",
                         "choices": [{"index": 0,
                                      "message": {"role": "assistant",
                                                  "content": "Live endpoint reply for " + str(body.get("model"))},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 4, "completion_tokens": 4, "total_tokens": 8}})


class FakeFrontDoor:
    """Test seam standing in for FrontDoor: records reload/restart without processes."""
    def __init__(self, config_path, runtime_path):
        self.config_path = Path(config_path)
        self.runtime_path = Path(runtime_path)
        self.running = False
        self.recorded_config = None
        self.stop_calls = 0
        self.start_calls = 0
        self.stop_ok = True
        self.start_ok = True

    def status(self):
        if self.running:
            return {"owned": True, "state": "running", "answering": True, "port": 18080,
                    "recorded_pid": 4242}
        return {"owned": False, "state": "stopped", "answering": False, "port": 18080,
                "recorded_pid": None}

    def _recorded(self):
        if not self.running:
            return {}
        return {"pid": 4242, "config": str(self.recorded_config or "")}

    def stop(self):
        self.stop_calls += 1
        if not self.stop_ok:
            return {"ok": False, "error": "stop refused by the test"}
        was = self.running
        self.running = False
        return {"ok": True, "stopped": was, "already_stopped": not was}

    def start(self):
        self.start_calls += 1
        if not self.start_ok:
            return {"ok": False, "error": "start refused by the test"}
        self.running = True
        self.recorded_config = str(self.runtime_path if self.runtime_path.exists() else self.config_path)
        return {"ok": True, "started": True, "already_running": False, "pid": 4243}


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=30):
        hd = {"Host": f"127.0.0.1:{self.port}"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hd["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        conn.request(method, path, body=data, headers=hd)
        r = conn.getresponse()
        raw = r.read()
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        conn.close()
        return r.status, parse_body(raw), hdrs

    def post(self, path, body):
        return self.req("POST", path, body)[:2]


def main():
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    live_proc = None
    bridge_proc = None
    live_up = None
    lines = []
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 138 front door swap test started {res['started']} ===")
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)

        # =====================================================================
        # 1. Real llama-swap v284 + endpoint_bridge.py + fake upstream
        # =====================================================================
        live_port = pick_port()
        live_up = sg.LocalHTTPServer(("127.0.0.1", live_port), LiveUpstream)
        threading.Thread(target=live_up.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        lcfg = TEST_DIR / "live" / "config"
        ldata = TEST_DIR / "live" / "data"
        (lcfg / "user-models").mkdir(parents=True, exist_ok=True)
        (ldata / "model-sources").mkdir(parents=True, exist_ok=True)
        (ldata / "endpoints").mkdir(parents=True, exist_ok=True)
        lfd_cfg = lcfg / "llama-swap.yaml"
        lfd_cfg.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        base_before = lfd_cfg.read_text(encoding="utf-8")
        lgg = TEST_DIR / "live" / "tiny-live.gguf"
        lgg.write_bytes(b"GGUF\x03\x00\x00\x00")
        lreg = {"version": 1, "used_ids": {"user-tiny-live-00000001": str(lgg).lower()},
                "models": {"user-tiny-live-00000001": {
                    "id": "user-tiny-live-00000001", "name": "Live Tiny Local", "path": str(lgg),
                    "context": 8192, "tools": False, "quant": "Q4_K_M", "size_bytes": 4096,
                    "params": 100, "mmproj": None}}}
        (ldata / "model-sources" / "registry.json").write_text(json.dumps(lreg), encoding="utf-8")
        ms.save_endpoints(ldata / "endpoints", [{
            "id": "ep-live", "name": "Live Endpoint", "base_url": f"http://127.0.0.1:{live_port}/v1",
            "models": ["remote-a", "remote-b"], "model_id": "remote-a",
            "updated": "2026-12-28", "status": "reachable", "tools": "yes", "tools_manual": True,
            "key": LiveUpstream.key}])
        lmap = {"version": 1, "map": {
            "bubba-4b": {"kind": "endpoint", "endpoint_id": "ep-live", "model": "remote-a"},
            "bubba-9b": {"kind": "local", "model": "user-tiny-live-00000001"}}}
        (ldata / "model-sources" / "model-map.json").write_text(json.dumps(lmap), encoding="utf-8")
        lprep = fdc.prepare_runtime_config_full(ROOT, lcfg, lfd_cfg, ldata)
        lrt = Path(lprep["path"])
        ltxt = lrt.read_text(encoding="utf-8")
        env_name = fdc.endpoint_env_name("ep-live")
        log(f"live generated config: {lrt.name} overrides={[o['app_id'] for o in lprep['overrides']]}")
        ck(checks, "generated_config_written_tracked_untouched_key_env_only",
           lrt == sa.runtime_path(lcfg) and lprep["generated"] is True
           # Pass 140: 2 user mappings plus 4 generated mode entries (bubba-a..d).
           and len([o for o in lprep["overrides"] if o.get("kind") in ("endpoint", "local")]) == 2
           and len([o for o in lprep["overrides"] if o.get("kind") == "mode"]) == 4
           and lprep["problems"] == []
           and lfd_cfg.read_text(encoding="utf-8") == base_before
           and LiveUpstream.key not in ltxt
           and f'"BUBBA_ENDPOINT_KEY=${{env.{env_name}}}"' in ltxt
           and env_name in lprep["env"] and lprep["env"][env_name] == LiveUpstream.key,
           {"path": str(lrt), "overrides": lprep["overrides"], "problems": lprep["problems"]})
        ck(checks, "generated_config_endpoint_entry",
           # Pass 140: the entry uses the target id and keeps bubba-4b as an alias.
           '\n  "remote-a":' in ltxt and '\n  "bubba-4b":' not in ltxt
           and '    aliases:\n      - "bubba-4b"' in ltxt
           and 'name: "Live Endpoint / remote-a"' in ltxt
           and "endpoint_bridge.py" in ltxt and f"--base \"http://127.0.0.1:{live_port}/v1\"" in ltxt
           and 'useModelName: "remote-a"' in ltxt and "checkEndpoint: /health" in ltxt
           and "proxy: http://127.0.0.1:${PORT}" in ltxt
           and "disableAuto: true" in ltxt and "tools: true" in ltxt,
           {"has_bridge": "endpoint_bridge.py" in ltxt, "has_alias": '- "bubba-4b"' in ltxt})
        ck(checks, "generated_config_local_entry",
           # Pass 140: the entry uses the scanned name id and keeps bubba-9b as an alias.
           '\n  "live-tiny-local":' in ltxt and '\n  "bubba-9b":' not in ltxt
           and '    aliases:\n      - "bubba-9b"' in ltxt
           and 'name: "Live Tiny Local"' in ltxt
           and "--model \"" + lgg.resolve().as_posix() + "\"" in ltxt
           and '--alias "live-tiny-local"' in ltxt and "--ctx-size 8192" in ltxt
           and "tools: false" in ltxt
           and 'name: "Bubba 9B (Mode B, coding short)"' not in ltxt,
           {"alias_ok": '--alias "live-tiny-local"' in ltxt, "has_slot_alias": '- "bubba-9b"' in ltxt})
        ck(checks, "generated_config_keeps_other_shipped_models",
           '"bubba-4b-coding":' in ltxt and 'name: "Bubba 4B (Mode B, coding, plain)"' in ltxt
           and '"bubba-9b-long":' in ltxt and "routing:" in ltxt
           and "logLevel: info" in ltxt,
           {})

        # Real llama-swap -validate with and without the endpoint key env.
        ldenv = fdc.merged_env(ROOT, ldata)
        vr = subprocess.run([str(EXE), "-validate", "-config", str(lrt)], cwd=str(ROOT),
                            capture_output=True, text=True, env=ldenv, timeout=30)
        noenv = {k: v for k, v in os.environ.items() if not k.startswith(fdc.ENV_PREFIX)}
        vr2 = subprocess.run([str(EXE), "-validate", "-config", str(lrt)], cwd=str(ROOT),
                             capture_output=True, text=True, env=noenv, timeout=30)
        ck(checks, "real_llama_swap_validate_with_and_without_env",
           vr.returncode == 0 and "valid" in (vr.stdout + vr.stderr).lower()
           and vr2.returncode != 0 and env_name in (vr2.stdout + vr2.stderr)
           and LiveUpstream.key not in (vr.stdout + vr.stderr),
           {"rc": vr.returncode, "rc2": vr2.returncode, "out2": (vr2.stdout + vr2.stderr)[:200]})

        # No mapping and no key: pass 140 still generates the runtime file for the mode ids
        # (bubba-a..d), and the tracked config stays untouched.
        empty_data = TEST_DIR / "live" / "empty-data"
        empty_data.mkdir(parents=True, exist_ok=True)
        lprep_empty = fdc.prepare_runtime_config_full(ROOT, lcfg, lfd_cfg, empty_data)
        empty_txt = Path(lprep_empty["path"]).read_text(encoding="utf-8")
        ck(checks, "no_mapping_generates_runtime_for_modes_and_keeps_tracked",
           Path(lprep_empty["path"]) == lrt and lprep_empty["generated"] is True
           and lrt.exists() and all(o.get("kind") == "mode" for o in lprep_empty["overrides"])
           and '\n  "bubba-a":' in empty_txt and '\n  "bubba-d":' in empty_txt
           and lfd_cfg.read_text(encoding="utf-8") == base_before
           and fdc.launch_config_path_now(ROOT, lcfg, lfd_cfg, empty_data) == lrt,
           {"path": str(lprep_empty["path"]), "exists": lrt.exists()})
        # Restore the mapped runtime config for the real run.
        lprep = fdc.prepare_runtime_config_full(ROOT, lcfg, lfd_cfg, ldata)
        lrt = Path(lprep["path"])
        mtime1 = lrt.stat().st_mtime_ns
        fdc.prepare_runtime_config_full(ROOT, lcfg, lfd_cfg, ldata)
        ck(checks, "unchanged_map_does_not_rewrite_runtime_file",
           lrt.stat().st_mtime_ns == mtime1, {"mtime": mtime1})

        # Live llama-swap with -watch-config and the env keys.
        sw_port = pick_port()
        sw_base = f"http://127.0.0.1:{sw_port}"
        sw_log = TEST_DIR / "live" / "llama-swap.log"
        logf = open(sw_log, "w", encoding="utf-8", errors="replace")
        live_proc = subprocess.Popen(
            [str(EXE), "-config", str(lrt), "-watch-config", "-listen", f"127.0.0.1:{sw_port}"],
            cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, env=ldenv,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        logf.close()
        healthy = wait_url(sw_base + "/health", timeout=15)
        log(f"live llama-swap on {sw_base} healthy={healthy}")
        ck(checks, "real_llama_swap_starts_with_generated_config", healthy, {"log": str(sw_log)})

        st_m, _h, raw_m = http_req("GET", sw_base + "/v1/models", timeout=10)
        models_body = parse_body(raw_m)
        by_id = {m.get("id"): m for m in (models_body.get("data") or [])} if isinstance(models_body, dict) else {}
        ck(checks, "real_models_list_shows_swapped_names_and_tools",
           # Pass 140: target ids plus slot aliases plus the four mode ids.
           st_m == 200 and len(by_id) == 13
           and by_id.get("remote-a", {}).get("name") == "Live Endpoint / remote-a"
           and (by_id.get("remote-a", {}).get("capabilities") or {}).get("function_calling") is True
           and by_id.get("bubba-4b", {}).get("name") == "Live Endpoint / remote-a"
           and (by_id.get("bubba-4b", {}).get("meta") or {}).get("llamaswap", {}).get("modelID") == "remote-a"
           and (by_id.get("bubba-4b", {}).get("capabilities") or {}).get("function_calling") is True
           and by_id.get("live-tiny-local", {}).get("name") == "Live Tiny Local"
           and (by_id.get("live-tiny-local", {}).get("capabilities") or {}).get("function_calling") in (None, False)
           and by_id.get("bubba-9b", {}).get("name") == "Live Tiny Local"
           and (by_id.get("bubba-9b", {}).get("meta") or {}).get("llamaswap", {}).get("modelID") == "live-tiny-local"
           and (by_id.get("bubba-9b", {}).get("capabilities") or {}).get("function_calling") in (None, False)
           and by_id.get("bubba-4b-coding", {}).get("name") == "Bubba 4B (Mode B, coding, plain)"
           and all(m in by_id for m in ("bubba-a", "bubba-b", "bubba-c", "bubba-d")),
           {"ids": list(by_id), "remote": by_id.get("remote-a"), "b4": by_id.get("bubba-4b"),
            "b9": by_id.get("bubba-9b")})

        LiveUpstream.calls = []
        st_c, _h, raw_c = http_req("POST", sw_base + "/v1/chat/completions",
                                   {"model": "bubba-4b", "messages": [{"role": "user", "content": "hi"}]},
                                   timeout=30)
        cbody = parse_body(raw_c)
        live_call = LiveUpstream.calls[-1] if LiveUpstream.calls else {}
        log(f"live chat status={st_c} upstream_auth={'Bearer' if live_call.get('auth','').startswith('Bearer') else 'none'}")
        ck(checks, "real_front_door_serves_swapped_endpoint_under_app_id",
           st_c == 200 and isinstance(cbody, dict)
           and "Live endpoint reply for remote-a" in json.dumps(cbody)
           and live_call.get("path") == "/v1/chat/completions"
           and live_call.get("auth") == "Bearer " + LiveUpstream.key
           and live_call.get("xkey") == LiveUpstream.key
           and (live_call.get("body") or {}).get("model") == "remote-a",
           {"status": st_c, "body": raw_c[:250], "call": live_call})

        st_s, hd_s, raw_s = http_req("POST", sw_base + "/v1/chat/completions",
                                     {"model": "bubba-4b", "stream": True,
                                      "messages": [{"role": "user", "content": "hi stream"}]},
                                     timeout=30)
        sse_text = raw_s.decode("utf-8", errors="replace")
        ck(checks, "real_front_door_streams_sse_through_bridge",
           st_s == 200 and "text/event-stream" in (hd_s.get("content-type") or "")
           and "Live " in sse_text and "stream " in sse_text and "[DONE]" in sse_text
           and (LiveUpstream.calls[-1].get("body") or {}).get("stream") is True,
           {"status": st_s, "type": hd_s.get("content-type"), "sse": sse_text[:240]})

        # -watch-config reload: add a mapping and wait for /v1/models to pick it up.
        lmap["map"]["bubba-4b-coding"] = {"kind": "endpoint", "endpoint_id": "ep-live", "model": "remote-b"}
        (ldata / "model-sources" / "model-map.json").write_text(json.dumps(lmap), encoding="utf-8")
        lprep2 = fdc.prepare_runtime_config_full(ROOT, lcfg, lfd_cfg, ldata)
        reloaded = False
        t0 = time.time()
        while time.time() - t0 < 9:
            st_r, _h, raw_r = http_req("GET", sw_base + "/v1/models", timeout=5)
            if st_r == 200:
                rb = parse_body(raw_r)
                rid = {m.get("id"): m for m in (rb.get("data") or [])} if isinstance(rb, dict) else {}
                if rid.get("bubba-4b-coding", {}).get("name") == "Live Endpoint / remote-b":
                    reloaded = True
                    break
            time.sleep(0.4)
        log(f"watch-config reload seen={reloaded} in {round(time.time() - t0, 1)}s")
        ck(checks, "real_llama_swap_reloads_after_real_mapping_change",
           reloaded and lprep2["generated"] is True
           and lfd_cfg.read_text(encoding="utf-8") == base_before
           and LiveUpstream.key not in lrt.read_text(encoding="utf-8"),
           {"reloaded": reloaded})

        # Dead endpoint: stop the fake upstream, then ask the front door again.
        live_up.shutdown()
        live_up.server_close()
        live_up = None
        time.sleep(0.4)
        st_d, _h, raw_d = http_req("POST", sw_base + "/v1/chat/completions",
                                   {"model": "bubba-4b", "messages": [{"role": "user", "content": "down?"}]},
                                   timeout=30)
        dtext = raw_d.decode("utf-8", errors="replace")
        st_m2, _h, raw_m2 = http_req("GET", sw_base + "/v1/models", timeout=8)
        log(f"dead endpoint status={st_d} body={dtext[:160]!r}")
        ck(checks, "real_front_door_dead_endpoint_plain_error_rest_still_works",
           st_d in (500, 502, 503) and "did not answer" in dtext.lower()
           and LiveUpstream.key not in dtext
           and st_m2 == 200 and "bubba-4b" in raw_m2.decode("utf-8", errors="replace")
           and "bubba-9b-long" in raw_m2.decode("utf-8", errors="replace"),
           {"status": st_d, "body": dtext[:300]})
        sw_logtxt = sw_log.read_text(encoding="utf-8", errors="replace") if sw_log.is_file() else ""
        ck(checks, "real_llama_swap_info_log_has_no_key",
           LiveUpstream.key not in sw_logtxt, {"log_bytes": len(sw_logtxt)})

        kill_tree(live_proc.pid)
        try:
            live_proc.wait(timeout=5)
        except Exception:
            pass
        live_proc = None

        # Direct bridge check: dead upstream gives a plain 502, never the key.
        dead_port = pick_port()
        bp_port = pick_port()
        benv = dict(os.environ)
        benv["BUBBA_ENDPOINT_KEY"] = "sk-dont-leak-0001"
        bridge_proc = subprocess.Popen(
            [sys.executable, "-B", str(BRIDGE), "--port", str(bp_port),
             "--base", f"http://127.0.0.1:{dead_port}/v1"],
            cwd=str(ROOT), env=benv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        bh = wait_url(f"http://127.0.0.1:{bp_port}/health", timeout=8)
        st_b, _h, raw_b = http_req("POST", f"http://127.0.0.1:{bp_port}/v1/chat/completions",
                                   {"model": "x", "messages": []}, timeout=15)
        btext = raw_b.decode("utf-8", errors="replace")
        ck(checks, "bridge_health_and_dead_upstream_plain_502_no_key",
           bh and st_b == 502 and "did not answer" in btext.lower()
           and "sk-dont-leak-0001" not in btext,
           {"health": bh, "status": st_b, "body": btext[:240]})
        kill_tree(bridge_proc.pid)
        try:
            bridge_proc.wait(timeout=5)
        except Exception:
            pass
        bridge_proc = None

        # =====================================================================
        # 2. WebsiteService swap routes, generated config, reload/restart rules
        # =====================================================================
        swap_port = pick_port()
        FakeSwap.running = []
        FakeSwap.calls = []
        FakeSwap.unload_calls = 0
        swap_srv = sg.LocalHTTPServer(("127.0.0.1", swap_port), FakeSwap)
        threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        swap_base = f"http://127.0.0.1:{swap_port}"

        ep_port = pick_port()
        FakeEndpoint.key = "sk-ep-secret-1380"
        FakeEndpoint.mode = "reply"
        FakeEndpoint.calls = []
        ep_srv = sg.LocalHTTPServer(("127.0.0.1", ep_port), FakeEndpoint)
        threading.Thread(target=ep_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        ep_url = f"http://127.0.0.1:{ep_port}/v1"

        tool_port = pick_port()
        FakeTool.calls = []
        tool_srv = sg.LocalHTTPServer(("127.0.0.1", tool_port), FakeTool)
        threading.Thread(target=tool_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        tool_url = f"http://127.0.0.1:{tool_port}"

        site_port = pick_port()
        site_dir = TEST_DIR / "site"
        site_data = site_dir / "data"
        site_data.mkdir(parents=True, exist_ok=True)
        fd_dir = site_dir / "config"
        fd_dir.mkdir(parents=True, exist_ok=True)
        site_fd_cfg = fd_dir / "llama-swap.yaml"
        site_fd_cfg.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"),
                               encoding="utf-8")
        site_base_before = site_fd_cfg.read_text(encoding="utf-8")
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = site_port
        site_cfg = site_dir / "website.json"
        site_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(site_cfg, port=site_port, data_dir=site_data,
                                 log_file=site_dir / "site.log", request_log=site_dir / "requests.jsonl",
                                 pid_file=site_dir / "pids.json", children_file=site_dir / "children.json",
                                 site_kill_log=site_dir / "kill.log", swap_config=site_fd_cfg)
        svc.upstreams["llama_swap"] = swap_base
        svc.model_sources.swap_base = swap_base
        svc.model_sources._free_gpu_mib = 8192
        svc.upstreams["memory"] = tool_url
        svc.upstreams["jspace"] = tool_url
        svc.upstreams["graph"] = tool_url
        runtime_path = sa.runtime_path(fd_dir)
        fake_fd = FakeFrontDoor(site_fd_cfg, runtime_path)
        svc.front_door = fake_fd
        server = sg.LocalHTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(site_port)
        log(f"test site on 127.0.0.1:{site_port}")

        st_h, html, _hh = c.req("GET", "/")
        st_a, app_js, _ha = c.req("GET", "/app.js")
        st_css, css_text, _hc = c.req("GET", "/styles.css")
        ck(checks, "card_swap_and_dialog_markers",
           st_h == 200 and st_a == 200 and st_css == 200
           and all(x in html for x in ('id="models-grid"', 'id="models-swap-note"', 'id="swap-dialog"',
                                       'id="swap-title"', 'id="swap-target"', 'id="swap-save"',
                                       'id="swap-back"', 'id="swap-cancel"', 'id="ep-tools"'))
           and all(x in app_js for x in ("openSwapDialog", "closeSwapDialog", "swapApply", "bindSwapDialog",
                                         "/api/model-sources/map/clear", "map_details", "front_door_action",
                                         "'aria-label': 'Swap ' + id", "Swap back", "swapOptionLabel",
                                         "Swap back to shipped"))
           and "Applies on the next message" not in app_js
           and "rows.push({ role: 'assistant', name: a.name, content: res.tools_banner" in app_js
           and all(x in css_text for x in (".model-actions", ".model-swap-warning", ".model-tools-note",
                                           ".swap-dialog", ".map-warning")),
           {"html": st_h, "js": st_a, "css": st_css})

        # Save endpoints: normal tools-yes endpoint and a tools-no endpoint.
        st_e1, e1 = c.post("/api/endpoints", {
            "name": "Swap Endpoint", "base_url": ep_url, "key": FakeEndpoint.key,
            "models": ["remote-a", "remote-b"], "model_id": "remote-a",
            "tools": "yes", "tools_manual": True})
        el_ep = (e1.get("endpoint") or {}).get("id") or ""
        st_e2, e2 = c.post("/api/endpoints", {
            "name": "No Tools Endpoint", "base_url": ep_url, "key": FakeEndpoint.key,
            "models": ["remote-b"], "model_id": "remote-b",
            "tools": "no", "tools_manual": True})
        no_ep = (e2.get("endpoint") or {}).get("id") or ""
        ck(checks, "endpoints_saved_with_tools_flag",
           st_e1 == 200 and st_e2 == 200 and bool(el_ep) and bool(no_ep)
           and (e2.get("endpoint") or {}).get("tools") == "no"
           and (e2.get("endpoint") or {}).get("tools_manual") is True,
           {"one": el_ep, "no": no_ep})

        # Add two local GGUF models (one tools=no, one tools=yes) through the real route.
        gg_one = TEST_DIR / "site models" / "Tiny Swap Local.gguf"
        make_gguf(gg_one)
        gg_two = TEST_DIR / "site models" / "Tiny Swap Two.gguf"
        make_gguf(gg_two, ctx=16384)
        FakeSwap.running = []
        st_l1, l1 = c.post("/api/model-sources/local", {"path": str(gg_one), "name": "Tiny Swap Local", "tools": False})
        local_one = l1.get("added_id") or ""
        st_l2, l2 = c.post("/api/model-sources/local", {"path": str(gg_two), "name": "Tiny Swap Two", "tools": True})
        local_two = l2.get("added_id") or ""
        ck(checks, "local_models_added_for_swaps",
           st_l1 == 200 and st_l2 == 200 and local_one.startswith("user-") and local_two.startswith("user-")
           and (svc.config_path.parent / "user-models" / f"{local_one}.yaml").is_file()
           or (fd_dir / "user-models" / f"{local_one}.yaml").is_file(),
           {"one": local_one, "two": local_two, "status": [st_l1, st_l2]})

        # A. serving stopped: map bubba-4b to local model one -> generated config for next start.
        st_m, m1 = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "local", "model": local_one})
        act = m1.get("front_door_action") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        det = (m1.get("map_details") or {}).get("bubba-4b") or {}
        ck(checks, "map_local_when_stopped_generates_config_for_next_start",
           st_m == 200 and act.get("changed") is True and act.get("mode") == "next_start"
           and act.get("restarted") is False and "when serving starts" in (act.get("notice") or "")
           and fake_fd.stop_calls == 0 and fake_fd.start_calls == 0
           and runtime_path.is_file() and site_fd_cfg.read_text(encoding="utf-8") == site_base_before
           and "--model \"" + gg_one.resolve().as_posix() + "\"" in rt_txt
           and '--alias "tiny-swap-local"' in rt_txt
           and '\n  "tiny-swap-local":' in rt_txt and '\n  "bubba-4b":' not in rt_txt
           and '    aliases:\n      - "bubba-4b"' in rt_txt
           and det.get("kind") == "local" and det.get("name") == "Tiny Swap Local"
           and det.get("tools") == "no" and "cannot call tools" in (det.get("tools_note") or "").lower()
           and det.get("warning") is None,
           {"status": st_m, "action": act, "detail": det,
            "runtime": rt_txt[:300] if rt_txt else ""})

        # One source of truth: GET /api/model-sources shows the same map and details.
        st_g, gstate, _hg = c.req("GET", "/api/model-sources")
        ck(checks, "one_map_for_cards_and_settings",
           st_g == 200 and (gstate.get("map") or {}).get("bubba-4b", {}).get("kind") == "local"
           and (gstate.get("map_details") or {}).get("bubba-4b", {}).get("name") == "Tiny Swap Local"
           and (gstate.get("front_door") or {}).get("generated") is True
           and (gstate.get("front_door") or {}).get("mapped_count") == 1
           and any(p.get("kind") == "local" and p.get("tools") == "no" for p in (gstate.get("pairs") or []))
           and any(p.get("kind") == "endpoint" and p.get("tools") == "yes" for p in (gstate.get("pairs") or [])),
           {"map": gstate.get("map"), "fd": gstate.get("front_door")})

        # B/C. Serving running with the same runtime config file: real change reloads, no-op does not.
        fake_fd.running = True
        fake_fd.recorded_config = str(runtime_path)
        rt_mtime = runtime_path.stat().st_mtime_ns
        st_same, same = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "local", "model": local_one})
        act_same = same.get("front_door_action") or {}
        ck(checks, "same_mapping_does_not_reload_or_restart",
           st_same == 200 and act_same.get("changed") is False and act_same.get("mode") == "none"
           and "Nothing changed" in (act_same.get("notice") or "")
           and fake_fd.stop_calls == 0 and fake_fd.start_calls == 0
           and runtime_path.stat().st_mtime_ns == rt_mtime,
           {"action": act_same})
        _s2, _h2, raw_same = c.req("GET", "/api/model-sources")
        # Map bubba-9b to the second local model: same file, same env -> reload only.
        st_rel, rel = c.post("/api/model-sources/map", {"app_id": "bubba-9b", "kind": "local", "model": local_two})
        act_rel = rel.get("front_door_action") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8")
        ck(checks, "map_change_same_file_reloads_without_restart",
           st_rel == 200 and act_rel.get("changed") is True and act_rel.get("mode") == "reload"
           and act_rel.get("reloaded") is True and act_rel.get("restarted") is False
           and fake_fd.stop_calls == 0 and fake_fd.start_calls == 0
           and "reloads" in (act_rel.get("notice") or "")
           and "--model \"" + gg_two.resolve().as_posix() + "\"" in rt_txt
           and '--alias "tiny-swap-two"' in rt_txt
           and '    aliases:\n      - "bubba-9b"' in rt_txt,
           {"action": act_rel})

        # D. Map bubba-9b to the keyed endpoint: a new endpoint key env var is needed -> restart.
        st_d, md = c.post("/api/model-sources/map",
                          {"app_id": "bubba-9b", "kind": "endpoint", "endpoint_id": el_ep, "model": "remote-a"})
        act_d = md.get("front_door_action") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8")
        det9 = (md.get("map_details") or {}).get("bubba-9b") or {}
        ck(checks, "map_endpoint_with_key_restarts_and_probes_reachable",
           st_d == 200 and act_d.get("changed") is True and act_d.get("mode") == "restart"
           and act_d.get("restarted") is True and fake_fd.stop_calls == 1 and fake_fd.start_calls == 1
           and fake_fd.running is True and fake_fd.recorded_config == str(runtime_path)
           and md.get("map_warning") is None and det9.get("kind") == "endpoint"
           and det9.get("name") == "Swap Endpoint / remote-a" and det9.get("status") == "reachable"
           and det9.get("tools") == "yes" and det9.get("warning") is None
           and 'name: "Swap Endpoint / remote-a"' in rt_txt
           and 'useModelName: "remote-a"' in rt_txt
           and f'"BUBBA_ENDPOINT_KEY=${{env.{fdc.endpoint_env_name(el_ep)}}}"' in rt_txt
           and FakeEndpoint.key not in rt_txt,
           {"status": st_d, "action": act_d, "warning": md.get("map_warning"), "detail": det9})

        # E. Same endpoint map again: nothing changed, no reload/restart.
        st_e, me = c.post("/api/model-sources/map",
                          {"app_id": "bubba-9b", "kind": "endpoint", "endpoint_id": el_ep, "model": "remote-a"})
        act_e = me.get("front_door_action") or {}
        ck(checks, "same_endpoint_map_no_reload",
           st_e == 200 and act_e.get("changed") is False and act_e.get("mode") == "none"
           and fake_fd.stop_calls == 1 and fake_fd.start_calls == 1,
           {"action": act_e})

        # F. Rotate the endpoint key: key in env changes -> restart (YAML text is the same).
        new_secret = "sk-ep-rotated-4242"
        FakeEndpoint.key = new_secret
        rt_before_key = runtime_path.read_text(encoding="utf-8")
        st_k, mk = c.post("/api/endpoints", {
            "id": el_ep, "name": "Swap Endpoint", "base_url": ep_url, "key": new_secret,
            "models": ["remote-a", "remote-b"], "model_id": "remote-a",
            "tools": "yes", "tools_manual": True})
        act_k = mk.get("front_door_action") or {}
        rt_after_key = runtime_path.read_text(encoding="utf-8")
        ck(checks, "endpoint_key_change_restarts_serving_without_key_in_yaml",
           st_k == 200 and act_k.get("changed") is True and act_k.get("mode") == "restart"
           and act_k.get("restarted") is True and fake_fd.stop_calls == 2 and fake_fd.start_calls == 2
           and rt_before_key == rt_after_key and new_secret not in rt_after_key
           and "restarted" in (act_k.get("notice") or ""),
           {"action": act_k, "same_yaml": rt_before_key == rt_after_key})
        # Keep the second endpoint's saved key in step with the fake endpoint after rotation.
        st_e2b, e2b = c.post("/api/endpoints", {
            "id": no_ep, "name": "No Tools Endpoint", "base_url": ep_url, "key": new_secret,
            "models": ["remote-b"], "model_id": "remote-b", "tools": "no", "tools_manual": True})
        if st_e2b != 200:
            log(f"warn: could not refresh second endpoint key: {st_e2b} {e2b}")

        # G. Put bubba-9b back to shipped while bubba-4b stays local: endpoint env goes away -> restart.
        st_cl9, cl9 = c.post("/api/model-sources/map/clear", {"app_id": "bubba-9b"})
        act_cl9 = cl9.get("front_door_action") or {}
        ck(checks, "clear_endpoint_map_restarts_when_env_changes",
           st_cl9 == 200 and act_cl9.get("changed") is True and act_cl9.get("restarted") is True
           and fake_fd.stop_calls == 3 and fake_fd.start_calls == 3
           and (cl9.get("map") or {}).get("bubba-9b") is None
           and '"bubba-9b":' in runtime_path.read_text(encoding="utf-8")
           and 'name: "Bubba 9B (Mode B, coding short)"' in runtime_path.read_text(encoding="utf-8"),
           {"action": act_cl9})

        # H. Clear the last mapping: pass 140 keeps the runtime file for the mode ids and reloads it;
        # the tracked config still stays untouched.
        st_cl4, cl4 = c.post("/api/model-sources/map/clear", {"app_id": "bubba-4b"})
        act_cl4 = cl4.get("front_door_action") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        ck(checks, "clear_last_map_keeps_runtime_for_modes_and_reloads",
           st_cl4 == 200 and act_cl4.get("changed") is True and act_cl4.get("mode") == "reload"
           and act_cl4.get("restarted") is False and act_cl4.get("reloaded") is True
           and fake_fd.stop_calls == 3 and fake_fd.start_calls == 3
           and runtime_path.is_file() and fake_fd.recorded_config == str(runtime_path)
           and site_fd_cfg.read_text(encoding="utf-8") == site_base_before
           and '\n  "bubba-4b":' in rt_txt and '"tiny-swap-local"' not in rt_txt
           and all(o.get("kind") == "mode" for o in (act_cl4.get("overrides") or []))
           and fdc.launch_config_path_now(ROOT, fd_dir, site_fd_cfg, site_data) == runtime_path,
           {"action": act_cl4, "runtime": runtime_path.exists(), "stops": fake_fd.stop_calls})

        # 3. Missing local file: refused on save, reported on state, skipped in generated config.
        st_i, mi = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "local", "model": local_one})
        act_i = mi.get("front_door_action") or {}
        ck(checks, "remap_local_after_clear_reloads_runtime_file",
           st_i == 200 and act_i.get("mode") == "reload" and act_i.get("reloaded") is True
           and fake_fd.stop_calls == 3 and runtime_path.is_file()
           and '\n  "tiny-swap-local":' in runtime_path.read_text(encoding="utf-8"),
           {"action": act_i, "stops": fake_fd.stop_calls})
        gg_one.unlink()
        st_g2, g2, _hg2 = c.req("GET", "/api/model-sources")
        det_missing = (g2.get("map_details") or {}).get("bubba-4b") or {}
        probs = (g2.get("front_door") or {}).get("problems") or []
        ck(checks, "missing_local_file_reported_plain_in_state",
           st_g2 == 200 and det_missing.get("ok") is False
           and "was not found" in (det_missing.get("warning") or "")
           and any(p.get("app_id") == "bubba-4b" and "was not found" in (p.get("error") or "") for p in probs),
           {"detail": det_missing, "problems": probs})
        st_bad, bad = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "local", "model": local_one})
        ck(checks, "missing_local_file_map_save_refused_plain",
           st_bad == 400 and "not found" in json.dumps(bad).lower()
           and "model file" in (bad.get("error") or "").lower(),
           {"status": st_bad, "body": bad})
        # Map bubba-9b to the endpoint while bubba-4b is broken: runtime keeps shipped bubba-4b,
        # notice reports the problem plainly, and other models still work.
        st_j, mj = c.post("/api/model-sources/map",
                          {"app_id": "bubba-9b", "kind": "endpoint", "endpoint_id": el_ep, "model": "remote-a"})
        act_j = mj.get("front_door_action") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8")
        ck(checks, "broken_mapping_skipped_shipped_kept_and_notice_plain",
           st_j == 200 and act_j.get("changed") is True
           and "was not found" in (act_j.get("notice") or "")
           and any(p.get("app_id") == "bubba-4b" for p in (act_j.get("problems") or []))
           and 'name: "Bubba 4B (Mode A)"' in rt_txt
           and gg_one.resolve().as_posix() not in rt_txt
           and 'name: "Swap Endpoint / remote-a"' in rt_txt,
           {"action": act_j, "problems": act_j.get("problems")})
        # Clearing the broken mapping changes no generated text -> no reload or restart.
        stops_before = fake_fd.stop_calls
        st_k2, mk2 = c.post("/api/model-sources/map/clear", {"app_id": "bubba-4b"})
        act_k2 = mk2.get("front_door_action") or {}
        ck(checks, "clearing_broken_mapping_with_no_config_change_does_not_reload",
           st_k2 == 200 and act_k2.get("changed") is False and act_k2.get("mode") == "none"
           and fake_fd.stop_calls == stops_before
           and "bubba-4b" not in (mk2.get("map_details") or {})
           and (mk2.get("front_door") or {}).get("problems") == [],
           {"action": act_k2})

        # 4. Dead endpoint reported plainly and still generated as a proxy (no silent shipped model).
        dead_port = pick_port()
        st_de, de = c.post("/api/endpoints", {
            "name": "Dead Endpoint", "base_url": f"http://127.0.0.1:{dead_port}/v1",
            "key": "sk-dead-endpoint-9999", "models": ["remote-z"], "model_id": "remote-z"})
        dead_ep = (de.get("endpoint") or {}).get("id") or ""
        st_md, md_dead = c.post("/api/model-sources/map", {
            "app_id": "bubba-4b", "kind": "endpoint", "endpoint_id": dead_ep, "model": "remote-z"})
        act_dead = md_dead.get("front_door_action") or {}
        det_dead = (md_dead.get("map_details") or {}).get("bubba-4b") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        ck(checks, "dead_endpoint_reported_plain_and_kept_as_proxy",
           st_md == 200 and "did not answer" in (md_dead.get("map_warning") or "").lower()
           and "did not answer" in (act_dead.get("notice") or "").lower()
           and det_dead.get("kind") == "endpoint" and det_dead.get("ok") is False
           and "did not answer" in (det_dead.get("warning") or "").lower()
           and det_dead.get("status") == "unreachable"
           and 'name: "Dead Endpoint / remote-z"' in rt_txt
           and f"http://127.0.0.1:{dead_port}/v1" in rt_txt,
           {"status": st_md, "warning": md_dead.get("map_warning"), "detail": det_dead})
        c.post("/api/model-sources/map/clear", {"app_id": "bubba-4b"})

        # 5. Tools-no endpoint details: map it to bubba-9b and check the flag and plain notice.
        st_tn, mtn = c.post("/api/model-sources/map", {
            "app_id": "bubba-9b", "kind": "endpoint", "endpoint_id": no_ep, "model": "remote-b"})
        det_tn = (mtn.get("map_details") or {}).get("bubba-9b") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        ck(checks, "endpoint_tools_no_flag_and_plain_note",
           st_tn == 200 and det_tn.get("tools") == "no" and det_tn.get("tools_label") == "Tools: no"
           and "cannot call tools" in (det_tn.get("tools_note") or "").lower()
           and "tools: false" in rt_txt,
           {"detail": det_tn})

        # =====================================================================
        # 3. Sidecars with any model: chat and coding with endpoint/local mappings
        # =====================================================================
        # Reset maps to a clean state: bubba-4b -> tools-yes endpoint, bubba-9b -> local tools-no.
        c.post("/api/model-sources/map/clear", {"app_id": "bubba-9b"})
        c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "endpoint", "endpoint_id": el_ep, "model": "remote-a"})
        c.post("/api/model-sources/map", {"app_id": "bubba-9b", "kind": "local", "model": local_one})
        # (bubba-9b local file is missing; map save is refused, so seed it through the store to test
        # the local tools flag on the resolver path with a real file.)
        gg_one.write_bytes(b"GGUF\x03\x00\x00\x00")
        reg_path = site_data / "model-sources" / "registry.json"
        reg_now = json.loads(reg_path.read_text(encoding="utf-8"))
        reg_now["models"][local_one]["path"] = str(gg_one)
        reg_path.write_text(json.dumps(reg_now, indent=2), encoding="utf-8")
        st_reset, reset = c.post("/api/model-sources/map", {"app_id": "bubba-9b", "kind": "local", "model": local_one})
        log(f"sidecar maps ready: {st_reset}")

        # Chat with an endpoint mapped to bubba-4b: memory tool loop.
        FakeEndpoint.calls = []
        FakeTool.calls = []
        FakeEndpoint.mode = "tool_once"
        st_ch, rep = c.post("/api/chat", {"message": "Where is the lunch room?", "model": "bubba-4b",
                                          "tool": "memory", "reasoning": "low"})
        ep_calls = list(FakeEndpoint.calls)
        tool_calls = list(FakeTool.calls)
        ck(checks, "chat_endpoint_mapped_memory_tool_loop",
           st_ch == 200 and rep.get("model_source") == "endpoint" and rep.get("model") == "remote-a"
           and "memory_search" in (rep.get("tools_attached") or [])
           and "Endpoint tool reply" in (rep.get("reply") or "")
           and any(x["path"] == "/tools/memory_search" for x in tool_calls)
           and len(ep_calls) == 2 and (ep_calls[0].get("body") or {}).get("tools")
           and any(isinstance(m, dict) and m.get("role") == "tool"
                   for m in ((ep_calls[-1].get("body") or {}).get("messages") or []))
           and not rep.get("tools_banner"),
           {"status": st_ch, "reply": (rep.get("reply") or "")[:160], "error": rep.get("error"),
            "tools": rep.get("tools_attached"), "calls": len(ep_calls), "tool_calls": tool_calls})

        # J-Space and graph tool choices on the same endpoint-mapped model.
        jg_ok = True
        jg_detail = {}
        for tkey in ("jspace", "graph"):
            FakeEndpoint.calls = []
            FakeEndpoint.mode = "tool_once"
            st_x, rep_x = c.post("/api/chat", {"message": "Use " + tkey + " please.", "model": "bubba-4b",
                                               "tool": tkey, "reasoning": "low"})
            ok_x = (st_x == 200 and rep_x.get("tool_service") == tkey
                    and "Endpoint tool reply" in (rep_x.get("reply") or ""))
            jg_detail[tkey] = {"status": st_x, "service": rep_x.get("tool_service"),
                               "reply": (rep_x.get("reply") or "")[:80]}
            jg_ok = jg_ok and ok_x
        ck(checks, "chat_endpoint_mapped_jspace_and_graph_tools", jg_ok, jg_detail)
        FakeEndpoint.mode = "reply"

        # Chat with local GGUF flagged tools=no mapped to bubba-9b: no tools sent, plain banner.
        FakeSwap.calls = []
        st_ln, rep_ln = c.post("/api/chat", {"message": "Use memory.", "model": "bubba-9b",
                                             "tool": "memory", "reasoning": "low"})
        swap_call = FakeSwap.calls[-1] if FakeSwap.calls else {}
        sup_ln = svc._model_tool_support({"kind": "local", "model": local_one})
        ck(checks, "chat_local_mapped_tools_no_sends_no_tools_and_banner",
           st_ln == 200 and sup_ln.get("can_use_tools") is False
           and "cannot call tools" in (rep_ln.get("tools_banner") or "").lower()
           and not (swap_call.get("body") or {}).get("tools") and swap_call.get("path") == "/v1/chat/completions",
           {"status": st_ln, "support": sup_ln, "banner": rep_ln.get("tools_banner"),
            "call": swap_call.get("path"), "error": rep_ln.get("error")})

        # Coding chat with an endpoint mapped to bubba-4b-coding: file tools plus memory service.
        c.post("/api/model-sources/map", {"app_id": "bubba-4b-coding", "kind": "endpoint",
                                          "endpoint_id": el_ep, "model": "remote-a"})
        proj_root = TEST_DIR / "projects"
        proj_root.mkdir(parents=True, exist_ok=True)
        st_p, created = c.post("/api/coding/projects/create", {"parent": str(proj_root), "name": "swap-demo"})
        pid = (created.get("project") or {}).get("id") or ""
        (proj_root / "swap-demo").mkdir(parents=True, exist_ok=True)
        (proj_root / "swap-demo" / "notes.txt").write_text("hello\n", encoding="utf-8")
        FakeEndpoint.calls = []
        FakeTool.calls = []
        FakeEndpoint.mode = "tool_once"
        st_cd, rep_cd = c.post("/api/coding/chat", {
            "project_id": pid, "message": "Use memory and check notes.", "model": "bubba-4b-coding",
            "tool": "memory", "acceptance": "auto", "reasoning": "low"})
        ep_cd = list(FakeEndpoint.calls)
        ck(checks, "coding_chat_endpoint_mapped_tools_work",
           st_p == 200 and bool(pid) and st_cd == 200 and rep_cd.get("model_source") == "endpoint"
           and rep_cd.get("model") == "remote-a"
           and "memory_search" in (rep_cd.get("tools_attached") or [])
           and "Endpoint tool reply" in (rep_cd.get("reply") or "")
           and any(x["path"] == "/tools/memory_search" for x in FakeTool.calls)
           and len(ep_cd) >= 2 and (ep_cd[0].get("body") or {}).get("tools"),
           {"status": st_cd, "pid": pid, "reply": (rep_cd.get("reply") or "")[:160],
            "tools_attached": rep_cd.get("tools_attached"), "error": rep_cd.get("error"),
            "tool_calls": list(FakeTool.calls)})

        # Coding chat with a tools-no endpoint mapped to bubba-4b-coding: no tools sent, banner.
        c.post("/api/model-sources/map", {"app_id": "bubba-4b-coding", "kind": "endpoint",
                                          "endpoint_id": no_ep, "model": "remote-b"})
        FakeEndpoint.calls = []
        FakeEndpoint.mode = "reply"
        st_cn, rep_cn = c.post("/api/coding/chat", {
            "project_id": pid, "message": "Just say hello.", "model": "bubba-4b-coding",
            "tool": "memory", "acceptance": "auto", "reasoning": "low"})
        ep_cn = FakeEndpoint.calls[-1] if FakeEndpoint.calls else {}
        ck(checks, "coding_chat_tools_no_endpoint_sends_no_tools_and_banner",
           st_cn == 200 and "cannot call tools" in (rep_cn.get("tools_banner") or "").lower()
           and not (ep_cn.get("body") or {}).get("tools")
           and (ep_cn.get("body") or {}).get("model") == "remote-b",
           {"status": st_cn, "banner": rep_cn.get("tools_banner"), "error": rep_cn.get("error")})

        # Agent Hub chat path carries the same tools banner (agent fallback uses the chosen model).
        c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "endpoint",
                                          "endpoint_id": no_ep, "model": "remote-b"})
        FakeEndpoint.calls = []
        st_ag, rep_ag = c.post("/api/agents/chat", {
            "agent_id": "brain", "model": "bubba-4b", "message": "Hello agent.", "tool": "memory", "reasoning": "low"})
        ep_ag = FakeEndpoint.calls[-1] if FakeEndpoint.calls else {}
        ck(checks, "agent_chat_tools_no_endpoint_banner_and_no_tools",
           st_ag == 200 and "cannot call tools" in (rep_ag.get("tools_banner") or "").lower()
           and not (ep_ag.get("body") or {}).get("tools"),
           {"status": st_ag, "banner": rep_ag.get("tools_banner"), "error": rep_ag.get("error")})

        # Final repo safety: tracked llama-swap config was never touched by any test.
        ck(checks, "tracked_and_site_configs_unchanged_at_end",
           (ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8") == base_before
           and site_fd_cfg.read_text(encoding="utf-8") == site_base_before,
           {})
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        checks["test_harness_completed_without_exception"] = False
        log("EXCEPTION: " + tb)
        res["error"] = f"{type(e).__name__}: {e}"
    finally:
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        for name in ("live_proc", "bridge_proc"):
            p = locals().get(name)
            if p is not None:
                try:
                    kill_tree(p.pid)
                    p.wait(timeout=5)
                except Exception:
                    pass
        if live_up is not None:
            try:
                live_up.shutdown()
                live_up.server_close()
            except Exception:
                pass

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res["passed"] = passed
    res["total"] = total
    res["result"] = "PASS" if passed == total and total > 0 and "error" not in res else "FAIL"
    res["finished"] = now()
    lines.append(f"checks passed {passed}/{total}")
    lines.append(f"FRONT DOOR SWAP RESULT: {res['result']}")
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except Exception as e:
        print("warn: could not write logs:", e)
    print("\n".join(lines[-3:]))
    return 0 if res["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
