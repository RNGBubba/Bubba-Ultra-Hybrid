#!/usr/bin/env python3
"""Pass 131c Stop-through-tool cancel test (fakes only; no GPU, no real model).

Proves blocker B1:
  - a file write tool that already started stops between chunks and never swaps the file;
  - a pre-set cancel token turns a write tool away before any side effect;
  - an end-to-end chat turn whose tool call is in flight when Stop is pressed keeps the
    turn stopped, drops the late tool result, and never asks the model for a follow-up.

Writes logs/pass131c-stop-tool-cancel-test.txt and .json. Temp files live under tmp/.
"""
import http.client
import http.server
import json
import os
import shutil
import select
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import coding_workspace as cw  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass131c-stop-tool-cancel-test.txt"
OUT_JSON = LOGS / "pass131c-stop-tool-cancel-test.json"
TEST_DIR = bp.TEMP / f"_stop_tool_cancel_test_{os.getpid()}"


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
    raise RuntimeError("no free test port")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)
    return bool(cond)


class CountCancel:
    """Returns False for the first set_after calls, then True (simulated Stop between chunks)."""

    def __init__(self, set_after):
        self.n = 0
        self.set_after = set_after

    def is_set(self):
        self.n += 1
        return self.n > self.set_after


class PreCancel:
    def is_set(self):
        return True


class FakeSwap(http.server.BaseHTTPRequestHandler):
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
        if path == "/health":
            self._send(200, "OK")
        elif path == "/running":
            self._send(200, {"running": []})
        elif path == "/v1/models":
            self._send(200, {"object": "list", "data": [{"id": "bubba-4b",
                                                         "capabilities": {"function_calling": True}}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        if path == "/api/models/unload":
            self._send(200, {"ok": True, "unloaded": True})
            return
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append(body)
        msgs = body.get("messages") or []
        has_tool_result = any(m.get("role") == "tool" for m in msgs)
        if body.get("tools") and not has_tool_result:
            msg = {"role": "assistant", "content": "",
                   "tool_calls": [{"id": "call_mem_1", "type": "function",
                                   "function": {"name": "memory_search",
                                                "arguments": json.dumps({"query": "slow lookup"})}}]}
            finish = "tool_calls"
        else:
            msg = {"role": "assistant", "content": "Done after the tool."}
            finish = "stop"
        self._send(200, {"id": "s1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                         "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}})


class FakeTool(http.server.BaseHTTPRequestHandler):
    started = threading.Event()
    release = threading.Event()
    client_closed = threading.Event()
    hits = []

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
                {"type": "function", "function": {
                    "name": "memory_search", "description": "Search memory",
                    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}}}}]})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        type(self).hits.append({"path": self.path, "body": body})
        type(self).started.set()
        # Watch the peer socket while the reply is held. A real Stop shuts down
        # and closes the client connection, so the server sees EOF at once. The
        # old code returned early and left this socket open until the timeout.
        deadline = time.time() + 8
        while time.time() < deadline and not type(self).release.is_set():
            try:
                ready, _, _ = select.select([self.connection], [], [], 0.05)
                if ready:
                    if self.connection.recv(1, socket.MSG_PEEK) == b"":
                        type(self).client_closed.set()
                        break
            except Exception:
                type(self).client_closed.set()
                break
        self._send(200, {"ok": True, "results": [{"text": "late result"}]})


class Client:
    def __init__(self, port):
        self.port = port

    def post(self, path, body, timeout=30):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        raw = json.dumps(body).encode("utf-8")
        conn.request("POST", path, body=raw, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    servers = []
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 131c stop tool cancel test started {res['started']} ===")
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)

        # ---------- 1. File write tool stopped between chunks ----------
        ws = cw.CodingWorkspace(ROOT, TEST_DIR / "data", lambda: "http://127.0.0.1:1", log=lambda m: None)
        proj = ws.create_project({"name": "cancel-proj", "parent": str(TEST_DIR)})["project"]
        pid = proj["id"]
        target = Path(proj["path"]) / "guarded.txt"
        target.write_text("OLD CONTENT\n", encoding="utf-8")
        big = ("A" * (1 << 20)) + ("B" * (1 << 20)) + ("C" * 100)
        cancel_mid = CountCancel(4)  # calls 1-4 pass (write starts), call 5 stops before the swap
        mid = ws.run_file_tool(pid, "write_file", {"path": "guarded.txt", "content": big},
                               cancel=cancel_mid, acceptance="auto")
        after_mid = target.read_text(encoding="utf-8")
        tmps = list(Path(proj["path"]).glob("*.bubba-tmp-*"))
        ck(checks, "file_write_stopped_mid_write_leaves_old_file",
           isinstance(mid, dict) and mid.get("ok") is False and mid.get("stopped") is True
           and cancel_mid.n >= 5 and after_mid == "OLD CONTENT\n" and not tmps,
           {"result": mid, "calls": cancel_mid.n, "after": after_mid[:40], "tmps": [str(t) for t in tmps]})
        # Pre-set cancel: tool never touches the file or creates a new one.
        pre = ws.run_file_tool(pid, "write_file", {"path": "brand-new.txt", "content": "x"},
                               cancel=PreCancel(), acceptance="auto")
        ck(checks, "file_write_pre_cancelled_no_side_effect",
           isinstance(pre, dict) and pre.get("ok") is False and pre.get("stopped") is True
           and not (Path(proj["path"]) / "brand-new.txt").exists()
           and target.read_text(encoding="utf-8") == "OLD CONTENT\n",
           {"result": pre, "exists": (Path(proj["path"]) / "brand-new.txt").exists()})

        # ---------- 2. End-to-end: Stop while a tool call is in flight ----------
        swap_port = pick_port()
        FakeSwap.calls = []
        swap_srv = sg.LocalHTTPServer(("127.0.0.1", swap_port), FakeSwap)
        swap_srv.daemon_threads = True
        threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(swap_srv)
        swap_base = f"http://127.0.0.1:{swap_port}"

        tool_port = pick_port()
        FakeTool.started.clear()
        FakeTool.release.clear()
        FakeTool.hits = []
        tool_srv = sg.LocalHTTPServer(("127.0.0.1", tool_port), FakeTool)
        tool_srv.daemon_threads = True
        threading.Thread(target=tool_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(tool_srv)

        site_port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = site_port
        site_cfg = TEST_DIR / "website.json"
        site_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        site_data = TEST_DIR / "site-data"
        site_data.mkdir(parents=True, exist_ok=True)
        svc = web.WebsiteService(site_cfg, port=site_port, data_dir=site_data,
                                 log_file=TEST_DIR / "site.log",
                                 request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json",
                                 children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["llama_swap"] = swap_base
        svc.upstreams["memory"] = f"http://127.0.0.1:{tool_port}"
        for key in ("jspace", "graph"):
            svc.upstreams[key] = "http://127.0.0.1:1"
        svc.model_sources.swap_base = swap_base
        svc.model_sources._free_gpu_mib = 8192
        svc.chat_models = ["bubba-4b"]
        site_srv = sg.LocalHTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_srv.daemon_threads = True
        threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(site_srv)
        time.sleep(0.1)
        c = Client(site_port)

        # Pass 134/134b: a direct slow tool-server call is cut at once when cancel is set,
        # and the worker connection is really closed (the server sees EOF before release).
        FakeTool.started.clear()
        FakeTool.release.clear()
        FakeTool.client_closed.clear()
        cancel_ev = threading.Event()
        direct_box = {}

        def run_direct():
            t0 = time.perf_counter()
            direct_box["res"] = web.http_json("POST", f"http://127.0.0.1:{tool_port}/tools/memory_search",
                                              {"query": "slow"}, timeout=8, cancel=cancel_ev)
            direct_box["elapsed"] = time.perf_counter() - t0

        tdirect = threading.Thread(target=run_direct, daemon=True)
        tdirect.start()
        direct_started = FakeTool.started.wait(4)
        time.sleep(0.15)
        cancel_ev.set()
        tdirect.join(3)
        socket_closed = FakeTool.client_closed.wait(1.5)
        FakeTool.release.set()
        ck(checks, "slow_tool_http_cut_on_cancel_before_timeout",
           direct_started is True and not tdirect.is_alive()
           and (direct_box.get("res") or {}).get("cancelled") is True
           and direct_box.get("elapsed", 99) < 2.5,
           {"started": direct_started, "alive": tdirect.is_alive(), "res": direct_box.get("res"),
            "elapsed": direct_box.get("elapsed")})
        ck(checks, "slow_tool_http_worker_socket_closed_on_cancel",
           direct_started is True and socket_closed is True,
           {"started": direct_started, "socket_closed": socket_closed,
            "worker_alive": tdirect.is_alive()})
        time.sleep(0.1)
        FakeTool.started.clear()
        FakeTool.release.clear()
        FakeTool.hits = []

        turn_id = "turn-tool-stop"
        chat_box = {}

        def run_chat():
            try:
                chat_box["status"], chat_box["res"] = c.post(
                    "/api/chat", {"message": "Search memory for me please.", "model": "bubba-4b",
                                  "tool": "memory", "reasoning": "auto", "turn_id": turn_id})
            except Exception as e:
                chat_box["error"] = f"{type(e).__name__}: {e}"

        tchat = threading.Thread(target=run_chat, daemon=True)
        tchat.start()
        tool_started = FakeTool.started.wait(6)

        def release_later():
            time.sleep(6)
            FakeTool.release.set()

        threading.Thread(target=release_later, daemon=True).start()
        t0_stop = time.perf_counter()
        st_stop, stop_res = c.post("/api/chat/stop", {"turn_id": turn_id}, timeout=15)
        stop_elapsed = time.perf_counter() - t0_stop
        tchat.join(8)
        chat_res = chat_box.get("res") or {}
        ck(checks, "stop_waits_for_running_tool_turn_to_end",
           tool_started is True and st_stop == 200 and stop_res.get("stopped") is True
           and stop_res.get("ended") is True and not tchat.is_alive()
           and stop_elapsed < 3.0,
           {"tool_started": tool_started, "stop_status": st_stop, "stop": stop_res,
            "stop_elapsed": stop_elapsed, "box_error": chat_box.get("error")})
        ck(checks, "stop_mid_tool_drops_result_and_stops_turn",
           chat_box.get("status") == 200 and chat_res.get("ok") is True
           and chat_res.get("stopped") is True
           and "Stopped by you" in (chat_res.get("stopped_marker") or "")
           and chat_res.get("tool_calls") == [] and chat_res.get("tool_call_count") == 0
           and len(FakeTool.hits) == 1
           and len(FakeSwap.calls) == 1,
           {"status": chat_box.get("status"), "stopped": chat_res.get("stopped"),
            "tool_calls": chat_res.get("tool_calls"), "tool_call_count": chat_res.get("tool_call_count"),
            "tool_hits": len(FakeTool.hits), "model_calls": len(FakeSwap.calls),
            "error": chat_res.get("error") or chat_box.get("error")})

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
        log(f"checks passed {res['passed']}/{res['total']}")
        log(f"STOP TOOL CANCEL RESULT: {res['result']}")
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        FakeTool.release.set()
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    res["checks"] = checks
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
