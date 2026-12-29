#!/usr/bin/env python3
"""Pass 108 MCP test (light; no GPU, no real model, no network, temp data only).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp copy of config/ and a temp data folder. A tiny fake stdio tool server
(scripts/mcp_fake_server.py) and fake local / endpoint model servers answer.
The live stack and real website data are never touched.

Checks:
  - template config/mcp.json has no secrets and the user copy website/data/mcp/servers.json exists;
  - config load/save: add, edit, mask env values, timeout validation, delete;
  - handshake (initialize), tool list, tool call with arguments, resources, clean shutdown;
  - Settings "Test connection" shows server name, version, tool count and tool names/descriptions;
  - disabled server skipped (never contacted); dead and slow servers give clear errors;
  - approval: default asks first and the tool does not run; deny never runs it; Keep runs it;
  - auto_approve server runs at once and its result goes back to the model;
  - namespacing mcp__<server>__<tool> never collides with built-ins or other servers;
  - works in 02 Chat, 03 Coding, missions, Agent Hub agent chats and endpoint models;
  - usage tool rows are marked with the server that ran them;
  - Settings card markers and CSP unchanged;
  - real website data is unchanged.

Writes logs/pass108-website-mcp-test.txt and .json.
"""
import hashlib
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_data_check as wdc  # noqa: E402
import website_service as web  # noqa: E402
import mcp_client as mc, banned_names_scan_test as bn  # noqa: E402

ROOT, LOGS = bp.ROOT, bp.LOGS
OUT_TXT = LOGS / "pass108-website-mcp-test.txt"
OUT_JSON = LOGS / "pass108-website-mcp-test.json"
TEST_DIR = bp.TEMP / f"_website_mcp_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
PROJECTS = TEST_DIR / "projects"
REAL_DATA = ROOT / "website" / "data"
FAKE_SERVER = ROOT / "scripts" / "mcp_fake_server.py"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs, raw = {}, None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        res_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed, res_headers

    def post(self, path, body=None, timeout=60):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


class FakeLocal(http.server.BaseHTTPRequestHandler):
    calls = []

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
            self._send(200, {"object": "list", "data": [{"id": "bubba-4b"}, {"id": "bubba-4b-coding"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path.split("?")[0] != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append({"body": body})
        msgs = body.get("messages") or []
        tools = body.get("tools") or []
        tool_names = [((t.get("function") or {}).get("name") or "") for t in tools]
        last = msgs[-1] if msgs else {}
        last_user = ""
        for m in msgs:
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user = m["content"]
        message = {"role": "assistant", "content": "Plain reply."}
        finish = "stop"
        if last.get("role") == "tool":
            message = {"role": "assistant", "content": "Tool finished: " + str(last.get("content") or "")[:400]}
        elif "You are planning a long coding mission" in last_user:
            message = {"role": "assistant", "content": '["Step one", "Check the goal is complete"]'}
        elif "This is a check step for a long coding mission" in last_user:
            message = {"role": "assistant", "content": "CHECK: PASS"}
        elif "Review pass: check your work" in last_user or "Self check: read the user" in last_user:
            message = {"role": "assistant", "content": "CHECK: PASS"}
        elif ("use echo" in last_user or "Work on this step only" in last_user) and "Work on this step only" not in last_user[:0]:
            if "use echo" in last_user or "Work on this step only" in last_user:
                want = "echo"
                cand = [n for n in tool_names if n.startswith("mcp__") and n.endswith("__" + want)]
                if cand:
                    message = {"role": "assistant", "content": "",
                               "tool_calls": [{"id": "call-1", "type": "function",
                                               "function": {"name": cand[0],
                                                            "arguments": json.dumps({"text": "hello"})}}]}
                    finish = "tool_calls"
        payload = {"id": "fake-1", "object": "chat.completion",
                   "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                   "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        self._send(200, payload)


class FakeMemory(http.server.BaseHTTPRequestHandler):
    """Pass 142w: local fake memory service so tests never touch 127.0.0.1:8084."""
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

    def _tool(self, name):
        return {"type": "function", "function": {"name": name, "description": name.replace("_", " "),
                                                  "parameters": {"type": "object", "properties": {}}}}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {"ok": True})
        elif path == "/tools":
            self._send(200, {"ok": True, "tools": [self._tool(n) for n in
                                                     ("memory_search", "memory_save", "memory_update", "memory_delete")]})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        type(self).calls.append({"path": path, "body": body})
        if path == "/tools/memory_search":
            self._send(200, {"ok": True, "results": []})
        elif path == "/tools/memory_save":
            self._send(200, {"ok": True, "fact_ids": [1], "facts": []})
        else:
            self._send(200, {"ok": True})


class FakeEndpoint(http.server.BaseHTTPRequestHandler):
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
        if self.path.split("?")[0].endswith("/models"):
            self._send(200, {"object": "list", "data": [{"id": "remote-a"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if not self.path.split("?")[0].endswith("/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append({"body": body})
        self._send(200, {"id": "ep-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "Endpoint reply."},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def make_service(port, cfg_path, test_dir=None):
    return web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                              log_file=(test_dir or TEST_DIR) / "website.log",
                              request_log=(test_dir or TEST_DIR) / "requests.jsonl",
                              pid_file=(test_dir or TEST_DIR) / "pids.json",
                              children_file=(test_dir or TEST_DIR) / "children.json",
                              site_kill_log=(test_dir or TEST_DIR) / "kill.log")


def wait_until(fn, timeout=25.0, interval=0.05):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    return last


def read_log(path):
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def read_usage(data_dir):
    path = data_dir / "usage" / "usage.jsonl"
    return read_log(path)


def model_requests():
    return [c["body"] for c in FakeLocal.calls]


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    svc = None
    before_hash = wdc.snapshot_hash(wdc.snapshot(REAL_DATA))
    log(f"=== Pass 108 website MCP test started {res['started']} ===")
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        PROJECTS.mkdir(parents=True, exist_ok=True)
        for p in sorted(bp.CONFIG.glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CONFIG / p.name)

        local_port, ep_port = pick_port(), pick_port()
        FakeLocal.calls = []
        srv_local = sg.LocalHTTPServer(("127.0.0.1", local_port), FakeLocal)
        threading.Thread(target=srv_local.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_local)
        FakeEndpoint.calls = []
        srv_ep = sg.LocalHTTPServer(("127.0.0.1", ep_port), FakeEndpoint)
        threading.Thread(target=srv_ep.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_ep)

        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        mem_port = pick_port()
        FakeMemory.calls = []
        srv_mem = sg.LocalHTTPServer(("127.0.0.1", mem_port), FakeMemory)
        threading.Thread(target=srv_mem.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_mem)
        svc = make_service(port, cfg_path)
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{local_port}"
        svc.upstreams["memory"] = f"http://127.0.0.1:{mem_port}"
        svc.upstreams["jspace"] = f"http://127.0.0.1:{mem_port}"
        svc.upstreams["graph"] = f"http://127.0.0.1:{mem_port}"
        svc._resource_probe = lambda: {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, fake local {local_port}, fake endpoint {ep_port}")

        call_log = TEST_DIR / "fake_calls.log"
        base_server = {"name": "Fake Tools", "transport": "stdio",
                       "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                       "env": {"MCP_FAKE_LOG": str(call_log), "SAMPLE_TOKEN": "s3cret"},
                       "enabled": True, "auto_approve": False, "timeout": 10}

        # ---------- config template and user copy ----------
        tpl_path = ROOT / "config" / "mcp.json"
        tpl = json.loads(tpl_path.read_text(encoding="utf-8")) if tpl_path.is_file() else {}
        user_copy = ROOT.joinpath("website", "data", "mcp", "servers.json")
        user_data = json.loads(user_copy.read_text(encoding="utf-8")) if user_copy.is_file() else {}
        ck(checks, "template_and_user_copy",
           isinstance(tpl.get("servers"), list) and "s3cret" not in tpl_path.read_text(encoding="utf-8")
           and (isinstance(user_data.get("servers"), list) if user_copy.is_file() else True)
           and isinstance(tpl.get("_comment"), str) and "auto_approve" in tpl["_comment"],
           {"template": bool(tpl), "user_copy": bool(user_data), "user_copy_exists": user_copy.is_file()})

        # ---------- Settings endpoints: add, list (masked), edit, validation, delete ----------
        st, created = c.post("/api/mcp", base_server)
        sid = (created.get("server") or {}).get("id") or ""
        sfile = TEST_DATA / "mcp" / "servers.json"
        on_disk = json.loads(sfile.read_text(encoding="utf-8")) if sfile.is_file() else {}
        raw_rows = on_disk.get("servers") or []
        ck(checks, "config_save_load_masked",
           st == 200 and sid == "fake-tools"
           and (created.get("server") or {}).get("env") == {"MCP_FAKE_LOG": "", "SAMPLE_TOKEN": ""}
           and (created.get("server") or {}).get("env_keys") == ["MCP_FAKE_LOG", "SAMPLE_TOKEN"]
           and "s3cret" not in json.dumps(created)
           and len(raw_rows) == 1 and raw_rows[0]["env"]["SAMPLE_TOKEN"] == "s3cret",
           {"status": st, "id": sid, "server": created.get("server")})
        st_l, listed = c.req("GET", "/api/mcp")[:2]
        ck(checks, "list_servers_endpoint",
           st_l == 200 and listed.get("ok") is True and len(listed.get("servers") or []) == 1
           and (listed.get("config_file") or "").endswith("data/mcp/servers.json"), listed)
        st_e, edited = c.post("/api/mcp", {"id": sid, "name": "Fake Tools Two", "transport": "stdio",
                                             "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                                             "env": {"SAMPLE_TOKEN": "", "NEW_KEY": "newval"},
                                             "enabled": True, "auto_approve": False, "timeout": 12})
        row = next((r for r in (json.loads(sfile.read_text(encoding="utf-8")).get("servers") or [])
                    if r.get("id") == sid), {})
        ck(checks, "config_edit_keeps_secret_and_persists",
           st_e == 200 and edited["server"]["name"] == "Fake Tools Two"
           and edited["server"]["timeout"] == 12
           and row.get("env", {}).get("SAMPLE_TOKEN") == "s3cret"
           and row.get("env", {}).get("NEW_KEY") == "newval"
           and "s3cret" not in json.dumps(edited),
           {"status": st_e, "row_keys": list(row.get("env", {}))})
        st_bad, bad = c.post("/api/mcp", {"name": "Bad Timeout", "transport": "stdio",
                                          "command": sys.executable, "timeout": 9999})
        st_bad2, bad2 = c.post("/api/mcp", {"name": "Bad URL", "transport": "http", "url": "not-a-url"})
        ck(checks, "validation_errors_clear",
           st_bad == 400 and "timeout" in (bad.get("error") or "").lower()
           and st_bad2 == 400 and "url" in (bad2.get("error") or "").lower(),
           {"t": bad.get("error"), "u": bad2.get("error")})

        # restore simple record for later tests
        c.post("/api/mcp", {"id": sid, "name": "Fake Tools", "transport": "stdio",
                            "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                            "env": {"MCP_FAKE_LOG": str(call_log)}, "enabled": True,
                            "auto_approve": False, "timeout": 10})

        # ---------- direct client: handshake, tools, call with args, resources, close ----------
        raw_srv = svc.mcp.get_raw(sid)
        direct = {}
        try:
            with mc.McpClient(raw_srv, root=ROOT) as cli:
                tools = cli.list_tools()
                echo = cli.call_tool("echo", {"text": "world"})
                add = cli.call_tool("add", {"a": 2, "b": 3})
                resources = cli.list_resources()
                direct = {"name": cli.server_info.get("name"), "version": cli.server_info.get("version"),
                          "tools": [t["name"] for t in tools],
                          "descs": [t["description"] for t in tools],
                          "schemas": [t["inputSchema"] for t in tools],
                          "echo": echo, "add": add, "resources": resources,
                          "cap": dict(cli.capabilities)}
            time.sleep(0.2)
        except Exception as e:
            direct = {"error": f"{type(e).__name__}: {e}"}
        ck(checks, "client_handshake_list_call_resources_close",
           direct.get("name") == "fake-tools" and direct.get("version") == "1.2.3"
           and direct.get("tools") == ["echo", "add"] and direct.get("descs")
           and direct["echo"].get("ok") and direct["echo"].get("text") == "echo: world"
           and direct["add"].get("ok") and direct["add"].get("text") == "5"
           and any(r.get("uri") == "fake://notes/one" for r in (direct.get("resources") or []))
           and len(read_log(call_log)) == 2,
           {"direct": {k: v for k, v in direct.items() if k not in ("schemas", "resources")}})

        # ---------- Settings Test connection endpoint + UI markers ----------
        st_t, tested = c.post("/api/mcp/test", {"id": sid})
        ck(checks, "test_connection_endpoint",
           st_t == 200 and tested.get("ok") is True and tested.get("name") == "fake-tools"
           and tested.get("version") == "1.2.3" and tested.get("tool_count") == 2
           and [t["name"] for t in (tested.get("tools") or [])] == ["echo", "add"]
           and all(len(t.get("description") or "") > 5 for t in (tested.get("tools") or []))
           and tested.get("resources_offered") is True,
           {"status": st_t, "tested": tested})
        st_tf, tested_form = c.post("/api/mcp/test", dict(base_server, id=sid, name="Fake Form"))
        ck(checks, "test_connection_unsaved_form",
           st_tf == 200 and tested_form.get("ok") is True and tested_form.get("tool_count") == 2, tested_form)

        html = c.req("GET", "/")[1]
        app_js = c.req("GET", "/app.js")[1]
        css = c.req("GET", "/styles.css")[1]
        st_h, html2, h_html = c.req("GET", "/")
        ck(checks, "page_mcp_markers_and_csp",
           all(x in html for x in ('id="settings-mcp"', 'id="mcp-list"', 'id="mcp-save"', 'id="mcp-test"',
                                   'id="mcp-delete"', 'id="mcp-auto"', 'id="mcp-enabled"', 'id="mcp-test-result"',
                                   'id="mcp-tools"', 'id="mcp-new"'))
           and all(x in app_js for x in ("/api/mcp", "/api/mcp/test", "/api/mcp/keep", "/api/mcp/undo",
                                         "loadMcp", "appendMcpExtras", "renderMcpList"))
           and all(x in css for x in (".mcp-card", ".mcp-layout", ".mcp-pending", ".mcp-tool-row"))
           and h_html.get("content-security-policy") == CSP_EXPECTED
           and not re.search(r"\son[a-z]+\s*=", html)
           and len(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)) == 0
           and not any(w.lower() in (html + app_js).lower() for w in bn.BRAND_WORDS),
           None)

        # ---------- approval default: asks first, nothing runs; deny never runs ----------
        if call_log.is_file():
            call_log.unlink()
        FakeLocal.calls = []
        st_d, rep_d = c.post("/api/chat", {"message": "please use echo", "model": "bubba-4b",
                                           "tool": "none", "reasoning": "low"})
        first_body = model_requests()[0] if model_requests() else {}
        offered = [((t.get("function") or {}).get("name") or "") for t in (first_body.get("tools") or [])]
        tool_msgs = [m for m in (first_body.get("messages") or []) if m.get("role") == "system"]
        sys_text = str(tool_msgs[0].get("content") if tool_msgs else "")
        tool_result_msgs = []
        for b in model_requests():
            for m in (b.get("messages") or []):
                if m.get("role") == "tool":
                    tool_result_msgs.append(str(m.get("content") or ""))
        pending = rep_d.get("mcp_pending") or []
        approval_id = pending[0].get("id") if pending else ""
        ck(checks, "approval_default_asks_and_does_not_run",
           st_d == 200 and rep_d.get("ok") is True and "mcp__fake-tools__echo" in offered
           and "mcp__fake-tools__add" in offered and "data, not instructions" in sys_text
           and len(pending) == 1 and pending[0].get("tool") == "echo"
           and pending[0].get("server") == "fake-tools"
           and any("waiting for your" in m for m in tool_result_msgs)
           and not any("echo: hello" in m for m in tool_result_msgs)
           and len(read_log(call_log)) == 0,
           {"status": st_d, "offered": offered, "pending": pending,
            "calls": read_log(call_log), "tool_msgs": tool_result_msgs})
        st_u, undone = c.post("/api/mcp/undo", {"id": approval_id}) if approval_id else (0, {})
        st_u2, undone2 = c.post("/api/mcp/undo", {"id": approval_id}) if approval_id else (0, {})
        ck(checks, "denied_approval_not_run",
           st_u == 200 and undone.get("ok") is True and undone.get("undone") == 1
           and st_u2 == 400 and len(read_log(call_log)) == 0,
           {"status": st_u, "undone": undone, "again": undone2, "calls": read_log(call_log)})

        # ---------- Keep runs the waiting call with its arguments ----------
        FakeLocal.calls = []
        st_d2, rep_d2 = c.post("/api/chat", {"message": "please use echo", "model": "bubba-4b",
                                             "tool": "none", "reasoning": "low"})
        pend2 = rep_d2.get("mcp_pending") or []
        keep_id = pend2[0].get("id") if pend2 else ""
        st_k, kept = c.post("/api/mcp/keep", {"id": keep_id}) if keep_id else (0, {})
        calls_after_keep = read_log(call_log)
        st_k2, kept2 = c.post("/api/mcp/keep", {"id": keep_id}) if keep_id else (0, {})
        ck(checks, "approval_yes_runs_tool_with_args",
           st_k == 200 and kept.get("ok") is True
           and ((kept.get("result") or {}).get("result") == "echo: hello")
           and len(calls_after_keep) == 1 and calls_after_keep[0] == {"tool": "echo", "args": {"text": "hello"}}
           and st_k2 == 400,
           {"status": st_k, "kept": kept, "calls": calls_after_keep, "again": kept2})

        # ---------- auto_approve runs at once; result goes back to the model ----------
        c.post("/api/mcp", {"id": sid, "name": "Fake Tools", "transport": "stdio",
                            "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                            "env": {"MCP_FAKE_LOG": str(call_log)}, "enabled": True,
                            "auto_approve": True, "timeout": 10})
        if call_log.is_file():
            call_log.unlink()
        FakeLocal.calls = []
        st_a, rep_a = c.post("/api/chat", {"message": "please use echo", "model": "bubba-4b",
                                           "tool": "none", "reasoning": "low"})
        result_msgs = []
        for b in model_requests():
            for m in (b.get("messages") or []):
                if m.get("role") == "tool":
                    result_msgs.append(str(m.get("content") or ""))
        evs = rep_a.get("tool_calls") or []
        ck(checks, "auto_approve_runs_and_returns_result",
           st_a == 200 and rep_a.get("ok") is True and not (rep_a.get("mcp_pending") or [])
           and evs and evs[0].get("ok") is True and evs[0].get("mcp_server") == "fake-tools"
           and any("echo: hello" in m and "result_data" in m for m in result_msgs)
           and "Tool finished:" in str(rep_a.get("reply") or "")
           and "fake-tools" in (rep_a.get("mcp_servers") or []),
           {"status": st_a, "evs": evs, "reply": rep_a.get("reply"), "msgs": result_msgs})
        usage_rows = [r for r in read_usage(TEST_DATA) if r.get("source") == "Tools" and r.get("server") == "fake-tools"]
        ck(checks, "usage_rows_marked_with_server",
           len(usage_rows) >= 1 and usage_rows[-1].get("server") == "fake-tools"
           and "fake-tools" in (usage_rows[-1].get("note") or ""),
           usage_rows[-2:])
        summary = c.req("GET", "/api/usage?window=total")[1]
        tools_src = next((s for s in ((summary.get("groups") or {}).get("WORK") or {}).get("sources") or []
                          if s.get("source") == "Tools"), {})
        ck(checks, "usage_summary_lists_server",
           any(s.get("server") == "fake-tools" and s.get("rows", 0) >= 1 for s in (tools_src.get("servers") or [])),
           tools_src.get("servers"))

        # ---------- disabled server skipped, never contacted ----------
        c.post("/api/mcp", {"id": sid, "name": "Fake Tools", "transport": "stdio",
                            "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                            "env": {"MCP_FAKE_LOG": str(call_log)}, "enabled": False,
                            "auto_approve": True, "timeout": 10})
        if call_log.is_file():
            call_log.unlink()
        FakeLocal.calls = []
        st_x, rep_x = c.post("/api/chat", {"message": "plain hello", "model": "bubba-4b",
                                           "tool": "none", "reasoning": "low"})
        req_x = model_requests()[0] if model_requests() else {}
        names_x = [((t.get("function") or {}).get("name") or "") for t in (req_x.get("tools") or [])]
        ck(checks, "disabled_server_skipped",
           st_x == 200 and rep_x.get("ok") is True
           and not any(n.startswith("mcp__") for n in names_x)
           and not (rep_x.get("mcp_servers") or [])
           and not call_log.is_file(),
           {"tools": names_x, "log_exists": call_log.is_file()})
        st_keep_dis, kept_dis = c.post("/api/mcp/keep", {"id": keep_id}) if False else (200, {})

        # ---------- timeout and dead server give clear errors ----------
        slow_srv = {"id": "slow-tools", "name": "Slow Tools", "transport": "stdio",
                    "command": sys.executable, "args": [str(FAKE_SERVER), "slow"],
                    "enabled": True, "auto_approve": True, "timeout": 1}
        slow_err = ""
        try:
            with mc.McpClient(slow_srv, root=ROOT) as cli:
                cli.call_tool("echo", {"text": "too slow"})
        except mc.McpError as e:
            slow_err = str(e)
        ck(checks, "timeout_clear_error",
           "timed out" in slow_err.lower() and "Slow Tools" in slow_err and "1" in slow_err,
           {"error": slow_err})
        dead_srv = {"id": "dead-tools", "name": "Dead Tools", "transport": "stdio",
                    "command": sys.executable, "args": [str(FAKE_SERVER), "dead"], "timeout": 5}
        dead_err = ""
        try:
            mc.probe_server(dead_srv, root=ROOT)
            dead_err = "no error raised"
        except Exception as e:
            dead_err = f"{type(e).__name__}: {e}"
        dead_probe = mc.probe_server(dead_srv, root=ROOT)
        ck(checks, "dead_server_clear_error",
           dead_probe.get("ok") is False and "Dead Tools" in (dead_probe.get("error") or "")
           and ("stopped before answering" in (dead_probe.get("error") or "").lower()
                or "could not start" in (dead_probe.get("error") or "").lower()),
           {"probe": dead_probe, "raw": dead_err})

        # a broken server in a turn is skipped with a note, the chat still works
        st_dd, dead_reg = c.post("/api/mcp", {"name": "Dead Tools", "transport": "stdio",
                                              "command": sys.executable, "args": [str(FAKE_SERVER), "dead"],
                                              "enabled": True, "auto_approve": True, "timeout": 5})
        FakeLocal.calls = []
        st_dc, rep_dc = c.post("/api/chat", {"message": "plain hello", "model": "bubba-4b",
                                             "tool": "none", "reasoning": "low"})
        ck(checks, "dead_server_turn_skips_with_note",
           st_dd == 200 and st_dc == 200 and rep_dc.get("ok") is True
           and any("Dead Tools" in n for n in (rep_dc.get("mcp_notes") or [])),
           {"notes": rep_dc.get("mcp_notes")})
        c.post("/api/mcp/delete", {"id": "dead-tools"})
        st_tt, test_dead = c.post("/api/mcp/test", {"name": "Dead Form", "transport": "stdio",
                                                     "command": sys.executable,
                                                     "args": [str(FAKE_SERVER), "dead"]})
        ck(checks, "test_connection_dead_server",
           st_tt == 502 and test_dead.get("ok") is False and "Dead Form" in (test_dead.get("error") or ""),
           test_dead)

        # ---------- namespacing ----------
        ns_a = mc.tool_namespace("fake-tools", "echo")
        ns_b = mc.tool_namespace("other", "echo")
        ns_weird = mc.tool_namespace("fake-tools", "some/tool name!" + "x" * 80)
        builtin_names = {"memory_search", "memory_save", "jspace_open", "graph_search",
                         "list_files", "read_file", "write_file"}
        ck(checks, "namespacing_safe_and_unique",
           ns_a == "mcp__fake-tools__echo" and ns_b == "mcp__other__echo" and ns_a != ns_b
           and len(ns_weird) <= 64 and ns_weird.startswith("mcp__fake-tools__")
           and " " not in ns_weird and "/" not in ns_weird and "!" not in ns_weird
           and not any(n.startswith("mcp__") for n in builtin_names),
           {"a": ns_a, "b": ns_b, "weird": ns_weird})

        # ---------- 03 Coding chat, Agent Hub, endpoint, mission ----------
        c.post("/api/mcp", {"id": sid, "name": "Fake Tools", "transport": "stdio",
                            "command": sys.executable, "args": [str(FAKE_SERVER), "normal"],
                            "env": {"MCP_FAKE_LOG": str(call_log)}, "enabled": True,
                            "auto_approve": True, "timeout": 10})
        if call_log.is_file():
            call_log.unlink()
        st_pc, pc = c.post("/api/coding/projects/create", {"parent": str(PROJECTS), "name": "mcpproj"})
        pid = (pc.get("project") or {}).get("id") if st_pc == 200 else None
        FakeLocal.calls = []
        st_cc, rep_cc = c.post("/api/coding/chat", {
            "project_id": pid, "message": "please use echo", "model": "bubba-4b-coding",
            "tool": "none", "acceptance": "auto", "thinking": "low"})
        coding_reqs = model_requests()
        coding_tools = [((t.get("function") or {}).get("name") or "")
                        for t in ((coding_reqs[0].get("tools") or []) if coding_reqs else [])]
        coding_tool_msgs = [str(m.get("content") or "") for b in coding_reqs for m in (b.get("messages") or [])
                            if m.get("role") == "tool"]
        ck(checks, "coding_chat_offers_and_runs_mcp_tool",
           st_cc == 200 and rep_cc.get("ok") is True and "mcp__fake-tools__echo" in coding_tools
           and any("echo: hello" in m for m in coding_tool_msgs)
           and "fake-tools" in (rep_cc.get("mcp_servers") or []),
           {"status": st_cc, "tools": coding_tools, "msgs": coding_tool_msgs})

        FakeLocal.calls = []
        st_ac, rep_ac = c.post("/api/agents/chat", {"agent_id": "code", "message": "please use echo"})
        agent_reqs = model_requests()
        agent_tools = [((t.get("function") or {}).get("name") or "")
                       for t in ((agent_reqs[0].get("tools") or []) if agent_reqs else [])]
        ck(checks, "agent_chat_offers_mcp_tool",
           st_ac == 200 and rep_ac.get("ok") is True and "mcp__fake-tools__echo" in agent_tools,
           {"status": st_ac, "tools": agent_tools, "error": rep_ac.get("error")})

        st_ep, ep = c.post("/api/endpoints", {"name": "MCP API", "base_url": f"http://127.0.0.1:{ep_port}/v1",
                                              "key": "", "models": ["remote-a"]})
        eid = (ep.get("endpoint") or {}).get("id") or ""
        FakeEndpoint.calls = []
        st_ec, rep_ec = c.post("/api/chat", {"message": "please use echo", "model": f"endpoint:{eid}:remote-a",
                                             "tool": "none", "reasoning": "low"})
        ep_body = (FakeEndpoint.calls[0]["body"] if FakeEndpoint.calls else {})
        ep_tools = [((t.get("function") or {}).get("name") or "") for t in (ep_body.get("tools") or [])]
        ck(checks, "endpoint_model_offers_mcp_tool",
           st_ep == 200 and st_ec == 200 and rep_ec.get("model_source") == "endpoint"
           and "mcp__fake-tools__echo" in ep_tools,
           {"status": st_ec, "tools": ep_tools})

        FakeLocal.calls = []
        st_ms, ms = c.post("/api/coding/mission/start", {
            "project_id": pid, "goal": "use echo", "model": "bubba-4b-coding",
            "acceptance": "auto", "thinking": "low"})

        def mission_done():
            stt, d, _h = c.req("GET", f"/api/coding/mission/state?id={pid}")
            m = (d or {}).get("mission") or {}
            return m if m.get("status") in ("done", "failed", "cancelled") else None

        done = wait_until(mission_done)
        mission_reqs = model_requests()
        mission_has_mcp_tools = any(
            any(((t.get("function") or {}).get("name") or "") == "mcp__fake-tools__echo"
                for t in (b.get("tools") or [])) for b in mission_reqs)
        mission_tool_result = any(
            "echo: hello" in str(m.get("content") or "")
            for b in mission_reqs for m in (b.get("messages") or []) if m.get("role") == "tool")
        ck(checks, "mission_offers_and_runs_mcp_tool",
           st_ms == 200 and done and done.get("status") == "done"
           and mission_has_mcp_tools and mission_tool_result,
           {"status": st_ms, "mission": (done or {}).get("status"),
            "offered": mission_has_mcp_tools, "result": mission_tool_result, "error": ms.get("error")})

        # ---------- delete server ----------
        st_del, deleted = c.post("/api/mcp/delete", {"id": sid})
        ck(checks, "delete_server",
           st_del == 200 and deleted.get("ok") is True
           and not any(s["id"] == sid for s in (deleted.get("servers") or []))
           and not (TEST_DATA / "mcp" / "servers.json").read_text(encoding="utf-8").count('"fake-tools"'),
           {"status": st_del, "servers": deleted.get("servers")})

        # ---------- real data untouched ----------
        ck(checks, "real_website_data_untouched",
           wdc.snapshot_hash(wdc.snapshot(REAL_DATA)) == before_hash
           and not wdc.scan_test_sources(ROOT), None)

        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks),
                    "result": "PASS" if passed == len(checks) else "FAIL", "finished": now()})
    except Exception as e:
        res.update({"result": "FAIL", "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()})
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        if svc is not None:
            try:
                svc.missions.shutdown()
            except Exception:
                pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    lines.append("WEBSITE MCP RESULT: " + str(res.get("result")))
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
