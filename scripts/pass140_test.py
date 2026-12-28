#!/usr/bin/env python3
"""Pass 140 test: exposed model ids follow the target, serving fold, Bubba Mode ids.

No model load and no GPU work. Uses fakes, temp stores, real llama-swap -validate
and one short real llama-swap run with a fake chat-completions compatible endpoint.

Covers:
  1. Target name to id rule (lowercase, simple characters, spaces to dash, None when unclear).
  2. Swapped slot publishes the target id with the slot name as alias; both ids list in
     /v1/models and both answer to the same target (real llama-swap + fake endpoint);
     swapping back restores the slot name; fallback keeps the slot name and says so.
  3. Bubba Modes A-D as pointable ids (bubba-a..bubba-d) with each mode's model and
     context; a mode that is off or has no model is not listed and the reason is one line.
  4. One store for mode model and context, shared by Settings > Modes, 03 Models,
     the serving section and Chat/Coding mode rows; mode changes rewrite the config.
  5. Serving section fold starts closed, state saved and survives a new service instance.
  6. UI markers and the real headless browser report/screenshots from qa_140_browser.py.

Writes logs/pass140-test.txt and logs/pass140-test.json.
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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import front_door_config as fdc  # noqa: E402
import model_limits as mlm  # noqa: E402
import model_sources as msrc  # noqa: E402
import serving_auth as sa  # noqa: E402
import website_service as web  # noqa: E402

LOGS = bp.LOGS
OUT_TXT = LOGS / "pass140-test.txt"
OUT_JSON = LOGS / "pass140-test.json"
BROWSER_JSON = LOGS / "pass140-browser.json"
TEST_DIR = bp.TEMP / f"_pass140_{os.getpid()}"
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
    raise RuntimeError("no free test port")


def http_req(method, url, body=None, headers=None, timeout=20):
    u = urllib.parse.urlsplit(url)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    hd = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hd.setdefault("Content-Type", "application/json")
    path = (u.path or "/") + (("?" + u.query) if u.query else "")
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


def wait_url(url, timeout=12.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            st, _h, _r = http_req("GET", url, timeout=1.5)
            if st == 200:
                return True
        except Exception:
            pass
        time.sleep(0.15)
    return False


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False, default=str)[:700]}", flush=True)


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
        conn.close()
        return r.status, parse_body(raw)

    def post(self, path, body):
        return self.req("POST", path, body)


class FakeEndpoint(http.server.BaseHTTPRequestHandler):
    """Fake chat-completions compatible endpoint for live llama-swap alias + service routes."""
    key = "sk-pass140-fake"
    models = ["deepseek-v4", "remote-b"]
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

    def _auth_ok(self):
        if not type(self).key:
            return True
        return (self.headers.get("Authorization") or "") == "Bearer " + type(self).key

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {"ok": True})
        elif path in ("/v1/models", "/models"):
            if not self._auth_ok():
                self._send(401, {"error": "bad key"})
                return
            self._send(200, {"object": "list",
                             "data": [{"id": m, "object": "model"} for m in type(self).models]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        type(self).calls.append({"path": path, "model": body.get("model"),
                                 "auth": self.headers.get("Authorization") or ""})
        if path == "/health":
            self._send(200, {"ok": True})
            return
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        if not self._auth_ok():
            self._send(401, {"error": "bad key"})
            return
        self._send(200, {"id": "ep140", "object": "chat.completion",
                         "choices": [{"index": 0, "message": {"role": "assistant",
                                                              "content": "Fake endpoint reply for " + str(body.get("model"))},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 4, "completion_tokens": 4, "total_tokens": 8}})


class FakeSwap(http.server.BaseHTTPRequestHandler):
    """Fake llama-swap status for WebsiteService route tests (online, no models loaded)."""
    models = [
        {"id": "deepseek-v4", "name": "DeepSeek / deepseek-v4",
         "meta": {"llamaswap": {"aliases": ["bubba-4b"], "type": "model"}},
         "status": {"value": "unloaded"}},
        {"id": "bubba-4b", "name": "DeepSeek / deepseek-v4",
         "meta": {"llamaswap": {"modelID": "deepseek-v4", "type": "alias"}},
         "status": {"value": "unloaded"}},
        {"id": "bubba-9b", "name": "Bubba 9B", "status": {"value": "unloaded"}},
        {"id": "bubba-9b-long", "name": "Bubba 9B long", "status": {"value": "unloaded"}},
        {"id": "bubba-a", "name": "Bubba Mode A (Quick) - bubba-9b", "status": {"value": "unloaded"}},
        {"id": "bubba-b", "name": "Bubba Mode B (Standard) - bubba-4b-coding", "status": {"value": "unloaded"}},
    ]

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
            self._send(200, {"running": []})
        elif path == "/v1/models":
            self._send(200, {"object": "list", "data": type(self).models})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        self._send(404, {"error": "not found"})


class FakeFrontDoor:
    def __init__(self, config_path, runtime_path):
        self.config_path = Path(config_path)
        self.runtime_path = Path(runtime_path)
        self.port = 18080
        self.running = False
        self.recorded_config = None
        self.stop_calls = 0
        self.start_calls = 0

    def status(self):
        if self.running:
            return {"owned": True, "state": "running", "answering": True, "port": 18080,
                    "recorded_pid": 4242, "endpoint": "http://127.0.0.1:18080/v1"}
        return {"owned": False, "state": "stopped", "answering": False, "port": 18080,
                "recorded_pid": None, "endpoint": "http://127.0.0.1:18080/v1"}

    def _recorded(self):
        if not self.running:
            return {}
        return {"pid": 4242, "config": str(self.recorded_config or "")}

    def stop(self):
        self.stop_calls += 1
        was = self.running
        self.running = False
        return {"ok": True, "stopped": was, "already_stopped": not was}

    def start(self):
        self.start_calls += 1
        self.running = True
        self.recorded_config = str(self.runtime_path if self.runtime_path.exists() else self.config_path)
        return {"ok": True, "started": True, "already_running": False, "pid": 4243}


def prep_base(tmp_sub):
    root = TEST_DIR / tmp_sub
    cfg = root / "config"
    data = root / "data"
    (data / "model-sources").mkdir(parents=True, exist_ok=True)
    (data / "endpoints").mkdir(parents=True, exist_ok=True)
    cfg.mkdir(parents=True, exist_ok=True)
    base = cfg / "llama-swap.yaml"
    base.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return root, cfg, data, base


def main():
    lines = []
    checks = {}

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    res = {"started": now(), "checks": checks}
    log(f"=== Pass 140 test started {res['started']} ===")
    servers = []
    live_proc = None
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)

        # ---------- 1. Name to id rule ----------
        cases = {
            "DeepSeek V4": "deepseek-v4",
            "  My Model.V2 ": "my-model.v2",
            "Qwen3.5-4B_Q4_K_M": "qwen3.5-4b_q4_k_m",
            "a/b:c": "abc",
            "***": None,
            "": None,
            "DeepSeek": "deepseek",
        }
        got = {k: fdc.target_model_id(k) for k in cases}
        ck(checks, "target_id_rule_lowercase_simple_chars_spaces_to_dash",
           got == cases, got)

        # ---------- 2. Real llama-swap: swap follows target, alias answers, swap back ----------
        ep_port = pick_port()
        FakeEndpoint.key = "sk-pass140-fake"
        FakeEndpoint.models = ["deepseek-v4", "remote-b"]
        FakeEndpoint.calls = []
        ep_srv = http.server.HTTPServer(("127.0.0.1", ep_port), FakeEndpoint)
        ep_srv.daemon_threads = True
        threading.Thread(target=ep_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(ep_srv)

        lroot, lcfg, ldata, lbase = prep_base("live")
        msrc.save_endpoints(ldata / "endpoints", [{
            "id": "ep-ds", "name": "DeepSeek", "base_url": f"http://127.0.0.1:{ep_port}/v1",
            "models": ["deepseek-v4"], "model_id": "deepseek-v4", "updated": "2026-12-28",
            "status": "reachable", "tools": "yes", "tools_manual": True, "key": FakeEndpoint.key}])
        lmap = {"version": 1, "map": {"bubba-4b": {"kind": "endpoint", "endpoint_id": "ep-ds",
                                                    "model": "deepseek-v4"}}}
        (ldata / "model-sources" / "model-map.json").write_text(json.dumps(lmap), encoding="utf-8")
        lprep = fdc.prepare_runtime_config_full(ROOT, lcfg, lbase, ldata)
        lrt = Path(lprep["path"])
        ltxt = lrt.read_text(encoding="utf-8")
        ovr = {o["app_id"]: o for o in lprep["overrides"]}
        ck(checks, "swapped_slot_publishes_target_id_with_slot_alias",
           ovr.get("bubba-4b", {}).get("id") == "deepseek-v4"
           and ovr.get("bubba-4b", {}).get("exposed_id") == "deepseek-v4"
           and ovr.get("bubba-4b", {}).get("alias") == "bubba-4b"
           and ovr.get("bubba-4b", {}).get("id_note") == ""
           and '\n  "deepseek-v4":' in ltxt
           and '\n  "bubba-4b":' not in ltxt
           and "    aliases:\n      - \"bubba-4b\"" in ltxt
           and "includeAliasesInList: true" in ltxt
           and 'useModelName: "deepseek-v4"' in ltxt
           and FakeEndpoint.key not in ltxt
           and '            - "deepseek-v4"' in ltxt,
           {"ovr": ovr.get("bubba-4b"), "has_old": '\n  "bubba-4b":' in ltxt})
        env = fdc.merged_env(ROOT, ldata)
        vr = subprocess.run([str(EXE), "-validate", "-config", str(lrt)], cwd=str(ROOT),
                            capture_output=True, text=True, env=env, timeout=30)
        ck(checks, "generated_swap_config_real_llama_swap_validate",
           vr.returncode == 0 and "valid" in (vr.stdout + vr.stderr).lower(),
           {"rc": vr.returncode, "out": (vr.stdout + vr.stderr)[:300]})

        sw_port = pick_port()
        sw_base = f"http://127.0.0.1:{sw_port}"
        sw_log = lroot / "llama-swap.log"
        logf = open(sw_log, "w", encoding="utf-8", errors="replace")
        live_proc = subprocess.Popen(
            [str(EXE), "-config", str(lrt), "-watch-config", "-listen", f"127.0.0.1:{sw_port}"],
            cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        logf.close()
        healthy = wait_url(sw_base + "/health", timeout=15)
        st_m, _h, raw_m = http_req("GET", sw_base + "/v1/models", timeout=10)
        mb = parse_body(raw_m)
        mids = {m.get("id"): m for m in (mb.get("data") or [])} if isinstance(mb, dict) else {}
        ck(checks, "both_ids_show_in_v1_models_with_real_llama_swap",
           healthy and st_m == 200 and "deepseek-v4" in mids and "bubba-4b" in mids
           and (mids["deepseek-v4"].get("meta") or {}).get("llamaswap", {}).get("type") == "model"
           and (mids["bubba-4b"].get("meta") or {}).get("llamaswap", {}).get("modelID") == "deepseek-v4"
           and "bubba-a" in mids and "bubba-b" in mids,
           {"healthy": healthy, "ids": list(mids)})
        FakeEndpoint.calls = []
        results = {}
        for mid in ("deepseek-v4", "bubba-4b"):
            st_c, _h, raw_c = http_req("POST", sw_base + "/v1/chat/completions",
                                       {"model": mid, "messages": [{"role": "user", "content": "hi"}]},
                                       timeout=25)
            results[mid] = (st_c, parse_body(raw_c))
        up_models = [c.get("model") for c in FakeEndpoint.calls if c.get("path") == "/v1/chat/completions"]
        ck(checks, "both_ids_answer_same_target_fake_compatible_server",
           results.get("deepseek-v4", (0, {}))[0] == 200
           and results.get("bubba-4b", (0, {}))[0] == 200
           and "Fake endpoint reply for deepseek-v4" in json.dumps(results.get("deepseek-v4", (0, {}))[1])
           and "Fake endpoint reply for deepseek-v4" in json.dumps(results.get("bubba-4b", (0, {}))[1])
           and up_models == ["deepseek-v4", "deepseek-v4"]
           and all(c.get("auth") == "Bearer " + FakeEndpoint.key for c in FakeEndpoint.calls
                   if c.get("path") == "/v1/chat/completions"),
           {"results": results, "upstream_models": up_models})

        # Swap back while serving runs: watch-config reload restores bubba-4b.
        (ldata / "model-sources" / "model-map.json").write_text(
            json.dumps({"version": 1, "map": {}}), encoding="utf-8")
        lprep_back = fdc.prepare_runtime_config_full(ROOT, lcfg, lbase, ldata)
        ltxt_back = lrt.read_text(encoding="utf-8")
        restored = False
        t0 = time.time()
        while time.time() - t0 < 12:
            try:
                st_r, _h, raw_r = http_req("GET", sw_base + "/v1/models", timeout=5)
                rb = parse_body(raw_r)
                rid = {m.get("id"): m for m in (rb.get("data") or [])} if isinstance(rb, dict) else {}
                if ("deepseek-v4" not in rid and "bubba-4b" in rid
                        and (rid["bubba-4b"].get("meta") or {}).get("llamaswap", {}).get("type") == "model"):
                    restored = True
                    break
            except Exception:
                pass
            time.sleep(0.4)
        vb = subprocess.run([str(EXE), "-validate", "-config", str(lrt)], cwd=str(ROOT),
                            capture_output=True, text=True, env=env, timeout=30)
        back_aliases = [o for o in lprep_back["overrides"] if o.get("alias")]
        back_swaps = [o for o in lprep_back["overrides"] if o.get("kind") in ("local", "endpoint")]
        ck(checks, "swap_back_restores_bubba_4b",
           back_aliases == [] and back_swaps == [] and restored
           and '\n  "bubba-4b":' in ltxt_back
           and "aliases:" not in ltxt_back
           and "includeAliasesInList" not in ltxt_back
           and vb.returncode == 0,
           {"restored": restored, "swaps": back_swaps, "aliases": back_aliases, "rc": vb.returncode})
        kill_tree(live_proc.pid)
        try:
            live_proc.wait(timeout=5)
        except Exception:
            pass
        live_proc = None

        # ---------- 3. Name fallback and local target name ----------
        froot, fcfg, fdata, fbase = prep_base("fallback")
        msrc.save_endpoints(fdata / "endpoints", [{
            "id": "ep-odd", "name": "Odd Endpoint", "base_url": "http://127.0.0.1:19998/v1",
            "models": ["***"], "model_id": "***", "updated": "2026-12-28",
            "status": "untested", "tools": "unknown"}])
        (fdata / "model-sources" / "model-map.json").write_text(json.dumps({
            "version": 1, "map": {"bubba-4b": {"kind": "endpoint", "endpoint_id": "ep-odd",
                                                "model": "***"}}}), encoding="utf-8")
        fprev = fdc.build_preview(ROOT, fbase, fdata, auth_dir=fcfg)
        fovr = {o["app_id"]: o for o in fprev["overrides"]}
        fsum = fdc.front_door_summary(ROOT, fcfg, fbase, fdata)
        fprep = fdc.prepare_runtime_config_full(ROOT, fcfg, fbase, fdata)
        fvr = subprocess.run([str(EXE), "-validate", "-config", str(fprep["path"])], cwd=str(ROOT),
                             capture_output=True, text=True, timeout=30)
        ck(checks, "unclear_target_name_keeps_slot_name_and_says_so",
           fovr.get("bubba-4b", {}).get("id") == "bubba-4b"
           and fovr.get("bubba-4b", {}).get("exposed_id") == "bubba-4b"
           and fovr.get("bubba-4b", {}).get("alias") is None
           and "no clear name" in (fovr.get("bubba-4b", {}).get("id_note") or "")
           and '\n  "bubba-4b":' in fprev["text"]
           and "aliases:" not in fprev["text"]
           and "includeAliasesInList" not in fprev["text"]
           and any("no clear name" in (o.get("id_note") or "") for o in (fsum.get("overrides") or []))
           and fvr.returncode == 0,
           {"ovr": fovr.get("bubba-4b"), "rc": fvr.returncode, "out": (fvr.stdout + fvr.stderr)[:200]})

        # Local GGUF swap takes its name from the scanned model name.
        lroot2, lcfg2, ldata2, lbase2 = prep_base("localname")
        gg = lroot2 / "DeepSeek V4 Local.gguf"
        gg.write_bytes(b"GGUF\x03\x00\x00\x00")
        (ldata2 / "model-sources" / "registry.json").write_text(json.dumps({
            "version": 1, "models": {"user-ds-1": {
                "id": "user-ds-1", "name": "DeepSeek V4 Local", "path": str(gg), "context": 8192,
                "tools": True, "size_bytes": gg.stat().st_size}}}), encoding="utf-8")
        (ldata2 / "model-sources" / "model-map.json").write_text(json.dumps({
            "version": 1, "map": {"bubba-9b": {"kind": "local", "model": "user-ds-1"}}}), encoding="utf-8")
        lprev2 = fdc.build_preview(ROOT, lbase2, ldata2, auth_dir=lcfg2)
        l2ovr = {o["app_id"]: o for o in lprev2["overrides"]}
        l2prep = fdc.prepare_runtime_config_full(ROOT, lcfg2, lbase2, ldata2)
        l2vr = subprocess.run([str(EXE), "-validate", "-config", str(l2prep["path"])], cwd=str(ROOT),
                              capture_output=True, text=True, timeout=30)
        ck(checks, "local_swap_uses_scanned_name_id_and_slot_alias",
           l2ovr.get("bubba-9b", {}).get("id") == "deepseek-v4-local"
           and l2ovr.get("bubba-9b", {}).get("alias") == "bubba-9b"
           and '\n  "deepseek-v4-local":' in lprev2["text"]
           and "    aliases:\n      - \"bubba-9b\"" in lprev2["text"]
           and '--alias "deepseek-v4-local"' in lprev2["text"]
           and l2vr.returncode == 0,
           {"ovr": l2ovr.get("bubba-9b"), "rc": l2vr.returncode})

        # ---------- 4. WebsiteService routes: modes, one store, fold prefs, map details ----------
        site_port = pick_port()
        swap_port = pick_port()
        FakeSwap.models = [
            {"id": "deepseek-v4", "name": "DeepSeek / deepseek-v4",
             "meta": {"llamaswap": {"aliases": ["bubba-4b"], "type": "model"}},
             "status": {"value": "unloaded"}},
            {"id": "bubba-4b", "name": "DeepSeek / deepseek-v4",
             "meta": {"llamaswap": {"modelID": "deepseek-v4", "type": "alias"}},
             "status": {"value": "unloaded"}},
            {"id": "bubba-9b", "name": "Bubba 9B", "status": {"value": "unloaded"}},
            {"id": "bubba-9b-long", "name": "Bubba 9B long", "status": {"value": "unloaded"}},
            {"id": "bubba-a", "name": "Bubba Mode A (Quick) - bubba-9b", "status": {"value": "unloaded"}},
        ]
        swap_srv = http.server.HTTPServer(("127.0.0.1", swap_port), FakeSwap)
        swap_srv.daemon_threads = True
        threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(swap_srv)
        swap_base = f"http://127.0.0.1:{swap_port}"

        sroot, scfg, sdata, sbase = prep_base("site")
        wcfg = json.loads((ROOT / "config" / "website.json").read_text(encoding="utf-8"))
        wcfg["service"]["port"] = site_port
        site_cfg_path = sroot / "website.json"
        site_cfg_path.write_text(json.dumps(wcfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(site_cfg_path, port=site_port, data_dir=sdata,
                                 log_file=sroot / "site.log", request_log=sroot / "requests.jsonl",
                                 pid_file=sroot / "pids.json", children_file=sroot / "children.json",
                                 site_kill_log=sroot / "kill.log", swap_config=sbase)
        svc.upstreams["llama_swap"] = swap_base
        svc.model_sources.swap_base = swap_base
        svc.model_sources._free_gpu_mib = 8192
        runtime_path = sa.runtime_path(scfg)
        fake_fd = FakeFrontDoor(sbase, runtime_path)
        svc.front_door = fake_fd
        site_srv = http.server.HTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_srv.daemon_threads = True
        threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(site_srv)
        time.sleep(0.15)
        c = Client(site_port)

        # Save a normal endpoint and one with an unclear model id for the card note.
        st_e, e1 = c.post("/api/endpoints", {
            "name": "DeepSeek", "base_url": f"http://127.0.0.1:{ep_port}/v1", "key": FakeEndpoint.key,
            "models": ["deepseek-v4"], "model_id": "deepseek-v4",
            "tools": "yes", "tools_manual": True})
        ds_ep = (e1.get("endpoint") or {}).get("id") or ""
        st_e2, e2 = c.post("/api/endpoints", {
            "name": "Odd", "base_url": f"http://127.0.0.1:{ep_port}/v1", "key": FakeEndpoint.key,
            "models": ["***"], "model_id": "***", "tools": "no", "tools_manual": True})
        odd_ep = (e2.get("endpoint") or {}).get("id") or ""
        ck(checks, "endpoints_saved_for_pass140", st_e == 200 and st_e2 == 200 and bool(ds_ep) and bool(odd_ep),
           {"st": [st_e, st_e2]})

        # Fallback detail on the 03 Models card data (id_note kept with slot id).
        st_f, fb = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "endpoint",
                                                       "endpoint_id": odd_ep, "model": "***"})
        dets = (fb.get("map_details") or {}).get("bubba-4b") or {}
        ck(checks, "map_details_fallback_card_note_for_unclear_name",
           st_f == 200 and dets.get("exposed_id") == "bubba-4b" and dets.get("alias") is None
           and "no clear name" in (dets.get("id_note") or ""),
           {"status": st_f, "detail": dets})

        # Map bubba-4b to DeepSeek V4 endpoint -> exposed id deepseek-v4, alias bubba-4b.
        st_m, mm = c.post("/api/model-sources/map", {"app_id": "bubba-4b", "kind": "endpoint",
                                                       "endpoint_id": ds_ep, "model": "deepseek-v4"})
        dets = (mm.get("map_details") or {}).get("bubba-4b") or {}
        st_g, gs = c.req("GET", "/api/model-sources")
        gdet = (gs.get("map_details") or {}).get("bubba-4b") or {}
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        ck(checks, "map_details_and_state_show_exposed_id_and_alias",
           st_m == 200 and dets.get("exposed_id") == "deepseek-v4"
           and dets.get("alias") == "bubba-4b" and dets.get("id_note") == ""
           and st_g == 200 and gdet.get("exposed_id") == "deepseek-v4"
           and gdet.get("alias") == "bubba-4b"
           and '\n  "deepseek-v4":' in rt_txt and '\n  "bubba-4b":' not in rt_txt
           and "includeAliasesInList: true" in rt_txt,
           {"detail": dets, "get_detail": gdet})

        # One store for mode model and context, through the API.
        st_s1, ms1 = c.post("/api/model-modes/save", {"modes": {
            "A": {"model": "bubba-9b", "context": 65536},
            "B": {"model": "bubba-4b-coding", "context": 16384},
            "C": {"model": "off"},
            "D": {"model": "missing-model"}}})
        st_c, cl = c.req("GET", "/api/context-limits")
        st_md, md = c.req("GET", "/api/modes")
        mode_store = sdata / "model-sources" / "mode-models.json"
        stored = json.loads(mode_store.read_text(encoding="utf-8")) if mode_store.is_file() else {}
        store_files = [p.name for p in (sdata / "model-sources").glob("*.json")]
        ck(checks, "one_store_for_mode_model_and_context",
           st_s1 == 200 and st_c == 200 and st_md == 200
           and mode_store.is_file()
           and stored.get("modes", {}).get("A") == {"model": "bubba-9b", "context": 65536}
           and stored.get("modes", {}).get("B") == {"model": "bubba-4b-coding", "context": 16384}
           and stored.get("modes", {}).get("C") == {"model": "off"}
           and stored.get("modes", {}).get("D") == {"model": "missing-model"}
           and {m["id"]: m for m in (cl.get("modes") or [])}.get("A", {}).get("model") == "bubba-9b"
           and {m["id"]: m for m in (cl.get("modes") or [])}.get("A", {}).get("context_limit") == 65536
           and {m["id"]: m for m in (md.get("modes") or [])}.get("B", {}).get("context_limit") == 16384
           and "mode-models.json" in store_files
           and "mode-overrides.json" not in store_files,
           {"status": [st_s1, st_c, st_md], "stored": stored, "store_files": store_files})

        st_fd, fd = c.req("GET", "/api/llama-swap/status")
        front = fd.get("front_door") or {}
        svc_modes = {m["id"]: m for m in (front.get("modes") or [])}
        served_ids = [s.get("id") for s in (front.get("served_ids") or [])]
        rt_txt = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        ck(checks, "every_set_mode_id_exposed_with_model_and_context",
           st_fd == 200 and svc_modes.get("bubba-a", {}).get("listed") is True
           and svc_modes.get("bubba-a", {}).get("model") == "bubba-9b"
           and svc_modes.get("bubba-a", {}).get("context") == 65536
           and svc_modes.get("bubba-b", {}).get("listed") is True
           and svc_modes.get("bubba-b", {}).get("model") == "bubba-4b-coding"
           and svc_modes.get("bubba-b", {}).get("context") == 16384
           and "bubba-a" in served_ids and "bubba-b" in served_ids
           and "bubba-a" in (front.get("model_ids") or [])
           and '\n  "bubba-a":' in rt_txt and '\n  "bubba-b":' in rt_txt
           and "--ctx-size 65536" in rt_txt and "--ctx-size 16384" in rt_txt
           and '--alias "bubba-a"' in rt_txt and '--alias "bubba-b"' in rt_txt,
           {"modes": front.get("modes"), "served_ids": served_ids, "model_ids": front.get("model_ids")})
        ck(checks, "mode_off_or_empty_not_listed_and_reason_one_line",
           svc_modes.get("bubba-c", {}).get("listed") is False
           and svc_modes.get("bubba-d", {}).get("listed") is False
           and "Mode C (Deep) is off" in (svc_modes.get("bubba-c", {}).get("reason") or "")
           and "Mode D (Max) has no available model" in (svc_modes.get("bubba-d", {}).get("reason") or "")
           and "bubba-c" not in served_ids and "bubba-d" not in served_ids
           and '\n  "bubba-c":' not in rt_txt and '\n  "bubba-d":' not in rt_txt
           and "Mode C (Deep) is off" in (front.get("mode_note") or "")
           and "Mode D (Max) has no available model" in (front.get("mode_note") or ""),
           {"modes": front.get("modes"), "mode_note": front.get("mode_note")})
        mvr = subprocess.run([str(EXE), "-validate", "-config", str(runtime_path)], cwd=str(ROOT),
                             capture_output=True, text=True, env=fdc.merged_env(ROOT, sdata), timeout=30)
        ck(checks, "generated_mode_config_real_llama_swap_validate",
           mvr.returncode == 0 and "valid" in (mvr.stdout + mvr.stderr).lower(),
           {"rc": mvr.returncode, "out": (mvr.stdout + mvr.stderr)[:300]})

        # Save a new model and context for Mode A: the exposed id follows the store.
        st_s2, ms2 = c.post("/api/model-modes/save", {"modes": {
            "A": {"model": "bubba-4b-256k", "context": 32768}}})
        rt_txt2 = runtime_path.read_text(encoding="utf-8") if runtime_path.is_file() else ""
        st_c2, cl2 = c.req("GET", "/api/context-limits")
        st_fd2, fd2 = c.req("GET", "/api/llama-swap/status")
        front2 = fd2.get("front_door") or {}
        modes2 = {m["id"]: m for m in (front2.get("modes") or [])}
        seg_a = rt_txt2[rt_txt2.find('  "bubba-a":'):rt_txt2.find('  "bubba-b":')] if '  "bubba-a":' in rt_txt2 else ""
        ck(checks, "mode_id_follows_saved_model_and_context",
           st_s2 == 200 and st_c2 == 200 and st_fd2 == 200
           and {m["id"]: m for m in (cl2.get("modes") or [])}.get("A", {}).get("model") == "bubba-4b-256k"
           and {m["id"]: m for m in (cl2.get("modes") or [])}.get("A", {}).get("context_limit") == 32768
           and modes2.get("bubba-a", {}).get("model") == "bubba-4b-256k"
           and modes2.get("bubba-a", {}).get("context") == 32768
           and "--ctx-size 32768" in seg_a and "--alias \"bubba-a\"" in seg_a
           and "models/Qwen3.5-4B-Q4_K_M.gguf" in seg_a
           and "262144" not in seg_a
           and (ms2.get("front_door_action") or {}).get("changed") is True
           and (ms1.get("front_door_action") or {}).get("changed") is True,
           {"a": modes2.get("bubba-a"), "seg": seg_a[:300], "action": ms2.get("front_door_action")})

        # ---------- 5. Serving fold state saved and survives a new service instance ----------
        st_p0, p0 = c.req("GET", "/api/serving/prefs")
        st_ps, ps = c.post("/api/serving/prefs", {"advanced_open": True})
        st_p1, p1 = c.req("GET", "/api/serving/prefs")
        st_pb, pb = c.post("/api/serving/prefs", {"advanced_open": "yes"})
        svc2 = web.WebsiteService(site_cfg_path, port=site_port, data_dir=sdata)
        p2 = svc2.serving_prefs_get()
        st_ps2, ps2 = c.post("/api/serving/prefs", {"advanced_open": False})
        st_p3, p3 = c.req("GET", "/api/serving/prefs")
        ck(checks, "serving_fold_state_default_closed_saved_survives_restart",
           st_p0 == 200 and p0 == {"ok": True, "advanced_open": False}
           and st_ps == 200 and ps.get("advanced_open") is True
           and st_p1 == 200 and p1.get("advanced_open") is True
           and st_pb == 400 and pb.get("ok") is False
           and p2.get("advanced_open") is True
           and st_ps2 == 200 and ps2.get("advanced_open") is False
           and st_p3 == 200 and p3.get("advanced_open") is False,
           {"p0": p0, "p1": p1, "p2": p2, "p3": p3, "bad": [st_pb, pb]})

        # ---------- 6. UI markers ----------
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        svc_src = (ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")
        adv_at = html.find('<details id="fd-advanced"')
        adv_tag = html[adv_at:html.find(">", adv_at) + 1] if adv_at >= 0 else ""
        adv_end = html.find("</details>", adv_at) if adv_at >= 0 else -1
        adv_block = html[adv_at:adv_end] if adv_end > adv_at else ""
        ck(checks, "serving_fold_html_closed_default_with_advanced_block_inside",
           adv_at >= 0 and " open" not in adv_tag
           and "<summary>Advanced serving settings</summary>" in adv_block
           and all(x in adv_block for x in ('id="fd-endpoint"', 'id="fd-context-list"',
                                             'id="key-switch"', 'id="key-field"')),
           {"tag": adv_tag, "len": len(adv_block)})
        ck(checks, "serving_visible_state_ids_alias_start_stop_outside_fold",
           all(x in html[:adv_at] + html[adv_end:] for x in ('id="fd-state-line"', 'id="fd-model-ids"',
                                                             'id="fd-modes-list"', 'id="fd-mode-note"',
                                                             'id="fd-start"', 'id="fd-stop"'))
           and html.find('id="fd-model-ids"') < adv_at
           and html.find('id="fd-state-line"') < adv_at,
           {})
        ck(checks, "mode_editors_mounted_settings_models_serving_chat_coding",
           all(x in html for x in ('id="page-modes"', 'id="mode-model-list"', 'id="mode-model-note"',
                                   'id="models-modes-list"', 'id="models-modes-note"',
                                   'id="fd-modes-list"', 'id="chat-mode-edit-list"',
                                   'id="cw-mode-edit-list"', 'data-page-section="Modes"'))
           and all(x in app_js for x in ("renderModeEditorMount", "['mode-model-list', 'mode-model-note']",
                                         "['models-modes-list', 'models-modes-note']",
                                         "['fd-modes-list', '']", "['chat-mode-edit-list', '']",
                                         "['cw-mode-edit-list', '']", "/api/model-modes/save")),
           {})
        ck(checks, "ui_shows_id_alias_and_serving_prefs_wiring",
           all(x in app_js for x in ("/api/serving/prefs", "advanced_open: !!adv.open",
                                     "exposedId", "'alias: ' + id", "exposed_id", "detail.id_note",
                                     "alias ' + row.alias", "fd-state-line", "/api/model-modes/save"))
           and all(x in css for x in (".serving-advanced", ".front-door-state-line", ".mode-edit",
                                      ".model-alias", ".models-modes"))
           and all(x in svc_src for x in ('path == "/api/serving/prefs"', "def serving_prefs_get",
                                          "def serving_prefs_save", "served_ids", "mode_note")),
           {})

        # ---------- 7. Real headless browser report from qa_140_browser.py ----------
        bjar = {}
        if BROWSER_JSON.is_file():
            try:
                bjar = json.loads(BROWSER_JSON.read_text(encoding="utf-8"))
            except Exception:
                bjar = {}
        bc = bjar.get("serving_closed") or {}
        bo = bjar.get("serving_open") or {}
        bm = bjar.get("models") or {}
        shots = [bjar.get("serving_closed_shot"), bjar.get("serving_open_shot"), bjar.get("models_shot")]
        ck(checks, "browser_serving_closed_fold_hides_top_and_shows_state_ids_alias",
           bjar.get("ok") is True and bc.get("advOpen") is False and bc.get("endpointVisible") is False
           and bc.get("keyVisible") is False and bc.get("stateVisible") is True
           and "State: running" in (bc.get("stateText") or "")
           and "Model:" in (bc.get("stateText") or "") and "Context:" in (bc.get("stateText") or "")
           and bc.get("hasExposed") is True and bc.get("hasAlias") is True
           and bool(bc.get("stopVisible") or bc.get("startVisible"))
           and "Mode C (Deep) is off" in (bc.get("modeNote") or ""),
           {"closed": bc})
        ck(checks, "browser_serving_open_fold_saves_state_and_shows_advanced",
           bo.get("advOpen") is True and bo.get("endpointVisible") is True
           and bo.get("keyVisible") is True
           and (bo.get("savedPrefs") or {}).get("advanced_open") is True,
           {"open": bo})
        ck(checks, "browser_models_card_shows_exposed_id_and_alias",
           (bm.get("swap") or {}).get("id") == "deepseek-v4"
           and "alias: bubba-4b" in ((bm.get("swap") or {}).get("alias") or "")
           and len(bm.get("modeRows") or []) >= 4
           and any("bubba-a" in r for r in (bm.get("modeRows") or [])),
           {"models": bm})
        ck(checks, "browser_screenshots_saved_and_console_clean",
           len(shots) == 3 and all(s and Path(s).is_file() and Path(s).stat().st_size > 1000 for s in shots)
           and bjar.get("console_errors") == [] and not bjar.get("error"),
           {"shots": shots, "errs": bjar.get("console_errors"), "error": bjar.get("error")})

    except Exception as e:
        import traceback
        traceback.print_exc()
        res["error"] = f"{type(e).__name__}: {e}"
        checks["no_unexpected_error"] = False
    finally:
        if live_proc is not None:
            kill_tree(live_proc.pid)
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        try:
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        except Exception:
            pass
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res.update({"ended": now(), "passed": passed, "total": total})
    summary = f"pass140_test: {passed}/{total} checks passed"
    log(summary)
    res["summary"] = summary
    res["lines"] = lines
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if passed == total and total else 1


if __name__ == "__main__":
    sys.exit(main())
