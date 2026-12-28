#!/usr/bin/env python3
"""Pass 105 token counter and usage test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder, fake memory/graph tool services, a fake llama-swap model
server and a fake chat-completions compatible endpoint. The live stack is never called.
Temp files live under tmp/ and are removed at the end.

Checks:
  - rows are written for chat, coding chat, a tool call, an agent, a real mission
    run and a benchmark dry run; an estimated row (no usage in the model reply)
    carries the estimate note and reported=false;
  - WORK and SEPARATE never mix; a wrong group is refused;
  - each dropdown window (1 Day, 7 Days, 14 Days, 30 Days, Total) returns the
    right rows by timestamp; the default window is 1d;
  - the usage response carries disk, backups and RAM storage beside the tables;
  - endpoint API keys are never written to the usage file, website log or request log;
  - page markers for the Usage card and the dropdown order.

Writes logs/pass105-website-usage-test.txt and .json.
"""
import datetime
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
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import memory_service as mem  # noqa: E402
import service_guard as sg  # noqa: E402
import token_counter as tc  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass105-website-usage-test.txt"
OUT_JSON = LOGS / "pass105-website-usage-test.json"
TEST_DIR = bp.TEMP / f"_website_usage_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_PROJECTS = TEST_DIR / "projects"
PARENT = TEST_PROJECTS / f"usage-{os.getpid()}"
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
    raise RuntimeError("could not pick a free test port outside 8080-8089")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
        raw = None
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


class FakeTools(http.server.BaseHTTPRequestHandler):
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
        if self.path.split("?")[0] == "/tools":
            self._send(200, {"ok": True, "tools": [
                {"type": "function", "function": {"name": "memory_search", "description": "memory",
                                                  "parameters": {"type": "object", "properties": {}}}}]})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        self._send(200, {"ok": True, "results": [{"fact_id": 1, "text": "the lunch room is on floor 2", "rank": 1}]})


class FakeModel(http.server.BaseHTTPRequestHandler):
    script = []
    calls = []
    plan = "1. Write the hello file"
    no_usage = False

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
        type(self).calls.append(body)
        msgs = body.get("messages") or []
        last_user = ""
        for m in msgs:
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user = m["content"]
        if "You are planning a long coding mission" in last_user:
            step = {"content": type(self).plan}
        elif "This is a check step for a long coding mission" in last_user:
            step = {"content": "CHECK: PASS"}
        elif type(self).script:
            step = type(self).script.pop(0)
        else:
            step = {"content": "Short reply."}
        if isinstance(step, str):
            step = {"content": step}
        message = {"role": "assistant", "content": step.get("content") or ""}
        if step.get("tool_calls"):
            message["tool_calls"] = [
                {"id": f"call_{i}", "type": "function",
                 "function": {"name": t["name"], "arguments": json.dumps(t.get("args") or {})}}
                for i, t in enumerate(step["tool_calls"])]
        out = {"id": "fake-1", "object": "chat.completion",
               "choices": [{"index": 0, "message": message,
                            "finish_reason": "tool_calls" if step.get("tool_calls") else "stop"}]}
        if not type(self).no_usage:
            out["usage"] = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        self._send(200, out)


class FakeOpenAI(http.server.BaseHTTPRequestHandler):
    key = "sk-usage-secret-4321"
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
        type(self).calls.append({"auth": self.headers.get("Authorization") or "", "body": body})
        self._send(200, {
            "id": "fake-oai", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Endpoint reply."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 6, "total_tokens": 26}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def wait_until(fn, timeout=15.0, interval=0.05):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(interval)
    return False


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    log(f"=== Pass 105 website usage test started {res['started']} ===")
    try:
        for stale in (TEST_DIR, PARENT):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        PARENT.mkdir(parents=True, exist_ok=True)

        tool_port = pick_port()
        srv_tools = sg.LocalHTTPServer(("127.0.0.1", tool_port), FakeTools)
        threading.Thread(target=srv_tools.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_tools)
        model_port = pick_port()
        srv_model = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=srv_model.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_model)
        oai_port = pick_port()
        srv_oai = sg.LocalHTTPServer(("127.0.0.1", oai_port), FakeOpenAI)
        threading.Thread(target=srv_oai.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_oai)

        port = pick_port()
        web_cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
        for key in ("memory", "jspace", "graph"):
            svc.upstreams[key] = f"http://127.0.0.1:{tool_port}"
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, fake model {model_port}, tools {tool_port}, endpoint {oai_port}")

        # ---------- page and static markers ----------
        st_html, html, h_html = c.req("GET", "/")
        st_app, app_js, _h = c.req("GET", "/app.js")
        ck(checks, "page_loaded_csp", st_html == 200 and st_app == 200
           and h_html.get("content-security-policy") == CSP_EXPECTED)
        window_opts = re.findall(r'<option value="([^"]+)"[^>]*>([^<]+)</option>', html)
        usage_opts = [(v, t.strip()) for v, t in window_opts if v in ("1d", "7d", "14d", "30d", "total")]
        ck(checks, "usage_dropdown_order",
           usage_opts == [("1d", "1 Day"), ("7d", "7 Days"), ("14d", "14 Days"),
                          ("30d", "30 Days"), ("total", "Total")]
           and '<option value="1d" selected>1 Day</option>' in html,
           usage_opts)
        ck(checks, "page_usage_markers",
           all(x in html for x in ('id="settings"', 'id="usage-window"', 'id="usage-tables"',
                                   'id="usage-storage"', 'id="usage-note"', 'id="tab-settings"',
                                   'id="settings-usage"', 'id="usage-estimate-note"'))
           and "estimated" in html.lower())
        ck(checks, "app_js_usage_markers",
           all(x in app_js for x in ("/api/usage", "loadUsage", "renderUsage", "usage-window",
                                     "estimated", "WORK", "SEPARATE")))
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower()
           and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html))

        # ---------- chat row (real usage reported) ----------
        st_c, chat = c.post("/api/chat", {"message": "Hello there", "model": "bubba-4b",
                                          "reasoning": "low", "tool": "none"})
        ck(checks, "chat_call_ok", st_c == 200 and chat.get("ok") is True, chat.get("error"))
        rows_after_chat = svc.usage_counter.rows()
        chat_rows = [r for r in rows_after_chat if r["source"] == "Chat"]
        ck(checks, "token_row_chat",
           len(chat_rows) == 1 and chat_rows[0]["group"] == "WORK"
           and chat_rows[0]["reported"] is True and chat_rows[0]["total_tokens"] == 15
           and chat_rows[0]["prompt_tokens"] == 10 and chat_rows[0]["completion_tokens"] == 5
           and chat_rows[0]["model"] == "bubba-4b" and chat_rows[0]["elapsed_s"] >= 0,
           chat_rows[:1])

        # ---------- estimated source (no usage block in the model reply) ----------
        FakeModel.no_usage = True
        FakeModel.script = [{"content": "Answer without usage numbers."}]
        st_e, est = c.post("/api/chat", {"message": "Count this without model usage " * 5,
                                         "model": "bubba-4b", "reasoning": "low", "tool": "none"})
        FakeModel.no_usage = False
        rows = svc.usage_counter.rows()
        est_rows = [r for r in rows if r["source"] == "Chat" and not r["reported"]]
        ck(checks, "token_row_estimated_marked",
           st_e == 200 and len(est_rows) == 1 and est_rows[0]["total_tokens"] > 0
           and "characters divided by four" in est_rows[0]["note"],
           est_rows[:1])
        ck(checks, "estimated_prompt_is_chars_over_four",
           len(est_rows) == 1 and est_rows[0]["prompt_tokens"] > 0
           and est_rows[0]["completion_tokens"] == tc.estimate_chars("Answer without usage numbers."),
           est_rows[:1])

        # ---------- tool call row (estimated Tools) ----------
        FakeModel.script = [
            {"content": "", "tool_calls": [{"name": "memory_search", "args": {"query": "lunch room"}}]},
            {"content": "The lunch room is on floor 2."}
        ]
        st_t, tool_res = c.post("/api/chat", {"message": "Where is the lunch room?", "model": "bubba-4b",
                                              "reasoning": "low", "tool": "memory"})
        tool_rows = [r for r in svc.usage_counter.rows() if r["source"] == "Tools"]
        ck(checks, "token_row_tool_call",
           st_t == 200 and tool_res.get("tool_call_count", 0) >= 1 and len(tool_rows) >= 1
           and tool_rows[0]["group"] == "WORK" and tool_rows[0]["reported"] is False
           and "characters divided by four" in tool_rows[0]["note"] and tool_rows[0]["total_tokens"] > 0,
           {"status": st_t, "rows": tool_rows[:1]})

        # ---------- coding chat row ----------
        st_pc, pc = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "Usage Demo"})
        pid = (pc.get("project") or {}).get("id") if isinstance(pc, dict) else None
        FakeModel.script = [{"content": "Coding reply."}]
        st_cc, cc = c.post("/api/coding/chat", {"project_id": pid, "message": "Explain this project.",
                                                "model": "bubba-4b-coding", "reasoning": "low",
                                                "acceptance": "auto", "tool": "none"})
        coding_rows = [r for r in svc.usage_counter.rows() if r["source"] == "Coding"]
        ck(checks, "token_row_coding",
           st_pc == 200 and st_cc == 200 and len(coding_rows) == 1
           and coding_rows[0]["group"] == "WORK" and coding_rows[0]["reported"] is True
           and coding_rows[0]["total_tokens"] == 15, {"status": st_cc, "rows": coding_rows[:1]})

        # ---------- agent row ----------
        FakeModel.script = [{"content": "Agent reply."}]
        st_ac, ares = c.post("/api/agents/chat", {"agent_id": "brain", "message": "Plan this."})
        agent_rows = [r for r in svc.usage_counter.rows() if r["source"] == "Agents"]
        ck(checks, "token_row_agent",
           st_ac == 200 and len(agent_rows) == 1 and agent_rows[0]["group"] == "WORK"
           and agent_rows[0]["agent"] == "Brain" and agent_rows[0]["total_tokens"] == 15,
           {"status": st_ac, "rows": agent_rows[:1]})

        # ---------- real mission run row ----------
        st_ms, mstart = c.post("/api/coding/mission/start", {
            "project_id": pid, "goal": "Write the hello file", "model": "bubba-4b-coding",
            "acceptance": "auto", "thinking": "low"})

        def mission_done():
            st, data, _h = c.req("GET", f"/api/coding/mission/state?id={pid}")
            m = (data or {}).get("mission") or {}
            return m.get("status") in ("done", "failed", "stopped")
        finished = wait_until(mission_done, timeout=15.0)
        st_mstate, mdata, _h = c.req("GET", f"/api/coding/mission/state?id={pid}")
        mrec = (mdata or {}).get("mission") or {}
        mission_rows = [r for r in svc.usage_counter.rows() if r["source"] == "Missions"]
        ck(checks, "token_row_mission",
           st_ms == 200 and finished and mrec.get("status") == "done" and len(mission_rows) >= 1
           and all(r["group"] == "WORK" for r in mission_rows),
           {"status": mrec.get("status"), "rows": len(mission_rows), "start": mstart if st_ms != 200 else None})

        # ---------- benchmark dry run row (SEPARATE) ----------
        st_bm, bm = c.post("/api/benchmarks/run", {"model": "bubba-4b", "dry_run": True,
                                                   "tests": ["long_read_4k"]})
        bench_rows = [r for r in svc.usage_counter.rows() if r["source"] == "Benchmarks"]
        ck(checks, "token_row_benchmark",
           st_bm == 200 and bm.get("ok") is True and len(bench_rows) == 1
           and bench_rows[0]["group"] == "SEPARATE" and bench_rows[0]["reported"] is False
           and "characters divided by four" in bench_rows[0]["note"],
           {"status": st_bm, "ok": bm.get("ok"), "error": bm.get("error"), "rows": bench_rows[:1]})
        # Judge and Fine-Tuning rows belong to SEPARATE and never mix with WORK.
        svc.usage_counter.record("Judge", model="bubba-4b", prompt_tokens=30, completion_tokens=10,
                                 reported=False, note="estimated for test")
        svc.usage_counter.record("Fine-Tuning", model="bubba-4b", prompt_tokens=40, completion_tokens=0,
                                 reported=False, note="estimated for test")
        wrong_refused = False
        try:
            svc.usage_counter.record("Chat", group="SEPARATE", prompt_tokens=1)
        except ValueError:
            wrong_refused = True
        ck(checks, "wrong_group_refused", wrong_refused)

        # ---------- groups never mix ----------
        st_u, usage, _h = c.req("GET", "/api/usage")
        groups = usage.get("groups") or {}
        work_sources = [s["source"] for s in (groups.get("WORK") or {}).get("sources", [])]
        sep_sources = [s["source"] for s in (groups.get("SEPARATE") or {}).get("sources", [])]
        ck(checks, "groups_never_mix",
           st_u == 200 and work_sources == ["Chat", "Agents", "Sub-agents", "Coding", "Tools", "Missions", "Browser"]
           and sep_sources == ["Benchmarks", "Judge", "Fine-Tuning"]
           and usage.get("window") == "1d"
           and all((r["group"] == "WORK") == (r["source"] in work_sources)
                   for r in svc.usage_counter.rows()),
           {"work": work_sources, "separate": sep_sources, "window": usage.get("window")})
        work_total = (groups.get("WORK") or {}).get("total_tokens", 0)
        sep_total = (groups.get("SEPARATE") or {}).get("total_tokens", 0)
        ck(checks, "usage_groups_have_expected_rows",
           work_total > 0 and sep_total > 0
           and any(s["source"] == "Benchmarks" and s["rows"] == 1 for s in groups["SEPARATE"]["sources"])
           and any(s["source"] == "Judge" and s["rows"] == 1 for s in groups["SEPARATE"]["sources"])
           and any(s["source"] == "Fine-Tuning" and s["rows"] == 1 for s in groups["SEPARATE"]["sources"]),
           {"work_total": work_total, "sep_total": sep_total})
        storage = usage.get("storage") or {}
        ck(checks, "usage_storage_beside_tables",
           isinstance(storage.get("disk"), dict) and isinstance(storage.get("backups"), dict)
           and isinstance(storage.get("ram"), dict),
           {k: list(v.keys()) if isinstance(v, dict) else v for k, v in storage.items()})

        # ---------- storage breakdown under each source ----------
        chat_src = next(s for s in groups["WORK"]["sources"] if s["source"] == "Chat")
        ck(checks, "usage_model_and_agent_breakdown",
           any(m["model"] == "bubba-4b" for m in chat_src.get("models", []))
           and len(chat_src.get("models", [])) >= 1
           and chat_src.get("estimated_rows", 0) >= 1,
           chat_src)

        # ---------- dropdown window filtering ----------
        # Add one marker row per age window directly with timestamps.
        counter = svc.usage_counter
        base_now = datetime.datetime.now().astimezone()
        marks = [("2d", 2), ("10d", 10), ("20d", 20), ("40d", 40)]
        for label, days in marks:
            counter.record("Chat", model="window-" + label, prompt_tokens=1, completion_tokens=0,
                           reported=True, ts=(base_now - datetime.timedelta(days=days)).isoformat(timespec="seconds"))
        windows = {}
        for win in ("1d", "7d", "14d", "30d", "total"):
            st_w, data_w, _h = c.req("GET", f"/api/usage?window={win}")
            models = []
            for s in (data_w.get("groups") or {}).get("WORK", {}).get("sources", []):
                if s["source"] == "Chat":
                    models = [m["model"] for m in s.get("models", [])]
            windows[win] = {"status": st_w, "labels": data_w.get("window_label"),
                            "models": models, "window": data_w.get("window")}
        def has(win, name):
            return any(m == name for m in windows[win]["models"])
        ck(checks, "window_1d_excludes_older",
           has("1d", "bubba-4b") and not has("1d", "window-2d") and not has("1d", "window-10d")
           and windows["1d"]["labels"] == "1 Day", windows["1d"])
        ck(checks, "window_7d_takes_2d_only",
           has("7d", "window-2d") and not has("7d", "window-10d") and windows["7d"]["labels"] == "7 Days",
           windows["7d"])
        ck(checks, "window_14d_takes_2d_and_10d",
           has("14d", "window-2d") and has("14d", "window-10d") and not has("14d", "window-20d")
           and windows["14d"]["labels"] == "14 Days", windows["14d"])
        ck(checks, "window_30d_takes_up_to_20d",
           has("30d", "window-20d") and not has("30d", "window-40d")
           and windows["30d"]["labels"] == "30 Days", windows["30d"])
        ck(checks, "window_total_takes_all",
           all(has("total", f"window-{d}d") for d in (2, 10, 20, 40))
           and windows["total"]["labels"] == "Total", windows["total"])
        st_bad, bad_w, _h = c.req("GET", "/api/usage?window=999d")
        ck(checks, "bad_window_refused", st_bad == 400 and "window must be one of" in (bad_w.get("error") or ""), bad_w)
        labels = [w.get("label") for w in (usage.get("windows") or [])]
        ck(checks, "windows_list_order",
           labels == ["1 Day", "7 Days", "14 Days", "30 Days", "Total"], labels)

        # ---------- keys never written to a log ----------
        epi = svc.save_endpoint({"name": "Key Box", "base_url": f"http://127.0.0.1:{oai_port}/v1",
                                 "key": FakeOpenAI.key, "models": ["remote-a"]})
        ep_id = (epi.get("endpoint") or {}).get("id")
        st_ec, ec = c.post("/api/chat", {"message": "Endpoint hello", "model": f"endpoint:{ep_id}:remote-a",
                                         "reasoning": "low", "tool": "none"})
        ep_rows = [r for r in svc.usage_counter.rows() if r["model"] == "remote-a"]
        leaked = []
        for p in (svc.usage_counter.file, TEST_DIR / "website.log", TEST_DIR / "requests.jsonl"):
            if p.is_file() and FakeOpenAI.key in p.read_text(encoding="utf-8", errors="replace"):
                leaked.append(str(p))
        ck(checks, "endpoint_call_recorded_and_key_not_logged",
           st_ec == 200 and ec.get("ok") is True and len(ep_rows) == 1 and not leaked,
           {"status": st_ec, "rows": len(ep_rows), "leaked": leaked})

        # ---------- memory service embed and rerank report through the same counter ----------
        mem_counter = tc.TokenCounter(TEST_DATA / "usage-mem")
        fake_mem = types.SimpleNamespace(usage_counter=mem_counter,
                                         log=lambda *_a, **_k: None)
        mem.MemoryManager._report_memory_usage(fake_mem, "Bubba Embed 0.6B", "some text",
                                               {"prompt_tokens": 7, "total_tokens": 7}, 0.02)
        mem.MemoryManager._report_memory_usage(fake_mem, "Bubba Rerank 0.6B", "q and docs", {}, 0.01)
        mem_rows = mem_counter.rows()
        ck(checks, "memory_embed_rerank_report_to_tools",
           len(mem_rows) == 2 and all(r["source"] == "Tools" and r["group"] == "WORK"
                                      and r["agent"] == "memory service" for r in mem_rows)
           and mem_rows[0]["model"] == "Bubba Embed 0.6B" and mem_rows[0]["reported"] is True
           and mem_rows[0]["total_tokens"] == 7
           and mem_rows[1]["model"] == "Bubba Rerank 0.6B" and mem_rows[1]["reported"] is False
           and "characters divided by four" in mem_rows[1]["note"], mem_rows)

        passed = sum(1 for v in checks.values() if v)
        total = len(checks)
        res["passed"] = passed
        res["total"] = total
        res["result"] = "PASS" if passed == total else "FAIL"
        res["finished"] = now()
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        log("ERROR: " + res["error"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
        shutil.rmtree(PARENT, ignore_errors=True)
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE USAGE RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
