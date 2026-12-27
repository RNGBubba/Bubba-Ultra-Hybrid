#!/usr/bin/env python3
"""Pass 99 coding chat, file tools and change log test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder, a fake memory service on another temp port and a fake
llama-swap model server on another temp port. The live services on 8080, 8084,
8087, 8088 and 8089 are never called. Test projects are created under
website/data/coding/test-projects and deleted at the end.

Checks:
  - file tool loop: create_folder, write_file, edit_file, read_file, list_files;
    change records with before/after snapshots, added/removed counts, tool and turn log;
  - path escape refused by the file tools (outside file unchanged);
  - pass 99b: no snapshot cap (a large write stores whole before/after text),
    paged read_file with offset and limit, file_info and search_in_file tools;
  - edit_file 0-match and 2-match refusals with plain sentences;
  - change list and get endpoints (newest first, diff text, pending count);
  - Undo restores the before text, Undo on a created file deletes it, Undo of a folder removes it;
  - Undo refuses after an outside edit, and after Keep (snapshot dropped);
  - Keep marks it kept and drops the snapshots;
  - No tools sends no file tools and no tools key in the model request;
  - Auto model rule picks the coding role for project work;
  - votes carry the coding marker and show in the project chat history;
  - coding chat history saved under website/data/coding/chat/<project>.jsonl and restored;
  - context caps: open file 12,000 chars, selection 4,000 chars, BUBBA.md 4,000 chars;
  - page markers, no inline script or handlers, CSP intact, data folder never served.

Writes logs/pass99-coding-chat-test.txt and logs/pass99-coding-chat-test.json.
"""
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
import coding_workspace as cw  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass100b-coding-chat-test.txt"
OUT_JSON = LOGS / "pass100b-coding-chat-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_coding_chat_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
OUTSIDE_DIR = TEST_DIR / "outside"
TEST_PROJECTS = bp.WEBSITE / "data" / "coding" / "test-projects"
PARENT = TEST_PROJECTS / RUN_ID
CSP_EXPECTED = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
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

    def req(self, method, path, body=None, timeout=60, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = dict(headers or {})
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


class FakeMemory(http.server.BaseHTTPRequestHandler):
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
        if self.path.split("?")[0] == "/tools":
            self._send(200, {"ok": True, "tools": [
                {"type": "function", "function": {"name": "memory_search", "description": "search memory",
                                                  "parameters": {"type": "object", "properties": {}}}}]})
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
            self._send(200, {"ok": True, "results": [{"fact_id": 7, "text": "the lunch room is on floor 2",
                                                        "rank": 1, "rerank_score": 0.9}]})
        elif path == "/tools/memory_save":
            self._send(200, {"ok": True, "fact_ids": [101]})
        else:
            self._send(404, {"ok": False, "error": "not found"})


class FakeGraph(http.server.BaseHTTPRequestHandler):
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
        if self.path.split("?")[0] == "/tools":
            self._send(200, {"ok": True, "tools": [
                {"type": "function", "function": {"name": "graph_search", "description": "search graph",
                                                  "parameters": {"type": "object", "properties": {}}}}]})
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
        if path == "/tools/graph_search":
            self._send(200, {"ok": True, "notes": [{"id": "n1", "title": "Note one", "distance": 0}],
                             "paths": [], "context": "linked note text"})
        else:
            self._send(404, {"ok": False, "error": "not found"})


class FakeModel(http.server.BaseHTTPRequestHandler):
    script = []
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
            self._send(200, {"object": "list", "data": [{"id": "bubba-4b-coding"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append({"path": path, "body": body})
        step = type(self).script.pop(0) if type(self).script else {"content": "(no scripted reply)"}
        if step.get("status"):
            self._send(int(step["status"]), {"error": step.get("error") or "fake model error"})
            return
        message = {"role": "assistant", "content": step.get("content") or ""}
        if step.get("tool_calls"):
            message["tool_calls"] = [
                {"id": f"call_{i}", "type": "function",
                 "function": {"name": tc["name"], "arguments": json.dumps(tc.get("args") or {})}}
                for i, tc in enumerate(step["tool_calls"])]
        self._send(200, {
            "id": "fake-1", "object": "chat.completion",
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if step.get("tool_calls") else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            "timings": {"cache_n": 0, "prompt_n": 10, "predicted_n": 5},
        })


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:500]}", flush=True)
    return bool(cond)


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    fake_server = None
    graph_server = None
    model_server = None
    log = lambda s: (lines.append(str(s)), print(s, flush=True))

    log(f"=== Pass 100b coding chat test started {res['started']} ===")
    try:
        for stale in (TEST_DIR, PARENT):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        OUTSIDE_DIR.mkdir(parents=True, exist_ok=True)
        (OUTSIDE_DIR / "secret.txt").write_text("outside secret\n", encoding="utf-8")
        PARENT.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)

        # Fake memory service.
        fake_port = pick_port()
        FakeMemory.calls = []
        fake_server = sg.LocalHTTPServer(("127.0.0.1", fake_port), FakeMemory)
        threading.Thread(target=fake_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        FakeGraph.calls = []
        graph_port = pick_port()
        graph_server = sg.LocalHTTPServer(("127.0.0.1", graph_port), FakeGraph)
        threading.Thread(target=graph_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        # Fake llama-swap model server.
        model_port = pick_port()
        FakeModel.script = []
        FakeModel.calls = []
        model_server = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=model_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["memory"] = f"http://127.0.0.1:{fake_port}"
        svc.upstreams["graph"] = f"http://127.0.0.1:{graph_port}"
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        res["port"] = port
        res["fake_model_port"] = model_port
        res["fake_memory_port"] = fake_port
        log(f"temp site port {port}, fake model port {model_port}, fake memory port {fake_port}")

        # ---------- site markers ----------
        st_html, html, h_html = c.req("GET", "/")
        coding_at = html.find('<section id="coding"')
        coding_end = html.find("</section>", coding_at)
        coding_html = html[coding_at:coding_end] if coding_at >= 0 else ""
        ck(checks, "page_markers_coding_chat", st_html == 200 and all(x in coding_html for x in (
            'id="cw-chat"', 'id="cw-chat-model"', 'id="cw-chat-tool"', 'id="cw-chat-messages"',
            'id="cw-chat-input"', 'id="cw-chat-send"', 'id="cw-chat-stop"', 'id="cw-chat-new"',
            'id="cw-chat-chip"', 'id="cw-chat-chip-drop"', 'id="cw-chat-details-btn"',
            'id="cw-chat-context-details"', 'id="cw-chat-resizer"', 'id="cw-tool-changes"',
            'id="cw-changes-pane"', 'id="cw-changes-list"', 'id="cw-changes-badge"',
            'id="cw-diff"', 'id="cw-diff-body"', 'id="cw-diff-close"',
            '<option value="auto">Auto</option>',
            'id="cw-chat-form"', 'id="cw-cmd-menu"', 'id="cw-cmd-edit"', 'id="cw-cmd-edit-toggle"',
            '<option value="all">All · memory + J-Space + graph + files</option>')))
        ck(checks, "no_inline_handlers_in_html",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower())
        inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)
        ck(checks, "no_inline_script_blocks", len(inline_scripts) == 0, {"inline": inline_scripts[:3]})
        ck(checks, "csp_header_intact", h_html.get("content-security-policy") == CSP_EXPECTED)
        st_app, app_js, h_app = c.req("GET", "/app.js")
        st_css, css_text, _h = c.req("GET", "/styles.css")
        ck(checks, "app_js_chat_markers", st_app == 200 and all(x in app_js for x in (
            "/api/coding/chat", "/api/coding/changes", "cwSendCodingChat", "cwOpenDiff", "cwRenderChanges",
            "cwLoadCodingChat", "wireReplyFoot", "appendAssistantMessage")))
        ck(checks, "css_has_chat_and_diff_rules", st_css == 200 and all(x in css_text for x in (
            ".cw-chat ", ".cw-chat-messages", ".cw-changes-list", ".cw-diff ", ".cw-diff-add", ".cw-diff-del")))
        ck(checks, "app_js_csp_header", h_app.get("content-security-policy") == CSP_EXPECTED)
        st_data, _d, _h = c.req("GET", "/data/coding/projects.json")
        ck(checks, "data_folder_not_served", st_data == 404)
        st_docs, docs, _h = c.req("GET", "/docs")
        want_routes = ("/api/coding/chat", "/api/coding/chat/history", "/api/coding/changes",
                       "/api/coding/changes/get", "/api/coding/changes/keep", "/api/coding/changes/undo")
        ck(checks, "docs_lists_new_routes", st_docs == 200 and all(x in (docs.get("endpoints") or []) for x in want_routes))

        # ---------- project ----------
        st, created = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "beta"})
        pid = (created.get("project") or {}).get("id") or ""
        proj_dir = PARENT / "beta"
        ck(checks, "project_created", st == 200 and bool(pid) and proj_dir.is_dir(), created)
        (proj_dir / "src").mkdir(exist_ok=True)
        (proj_dir / "src" / "app.py").write_text("print('hi')\n", encoding="utf-8")
        (proj_dir / "notes.txt").write_text("a\na\n", encoding="utf-8")

        # ---------- file tool loop: create_folder, write, edit, read, list ----------
        FakeModel.calls = []
        FakeModel.script = [
            {"tool_calls": [
                {"name": "create_folder", "args": {"path": "assets"}},
                {"name": "write_file", "args": {"path": "assets/hello.txt", "content": "hello\nworld\n"}},
            ]},
            {"tool_calls": [
                {"name": "edit_file", "args": {"path": "assets/hello.txt", "old_text": "world", "new_text": "there"}},
                {"name": "read_file", "args": {"path": "assets/hello.txt"}},
                {"name": "list_files", "args": {}},
            ]},
            {"content": "Done. I created assets/hello.txt and changed world to there."},
        ]
        payload = {
            "project_id": pid, "message": "Create assets/hello.txt and fix it.", "model": "bubba-4b-coding",
            "tool": "auto", "acceptance": "auto", "open_file": "src/app.py", "selection": {"startLine": 1, "endLine": 1},
            "history": [{"role": "user", "content": "earlier question"},
                        {"role": "assistant", "content": "earlier answer"}],
        }
        st, rep = c.post("/api/coding/chat", payload)
        tools_called = [e["name"] for e in (rep.get("tool_calls") or [])]
        ck(checks, "tool_loop_reply", st == 200 and rep.get("ok") is True
           and "assets/hello.txt" in (rep.get("reply") or "")
           and rep.get("round_count") == 3
           and tools_called == ["create_folder", "write_file", "edit_file", "read_file", "list_files"],
           {"status": st, "reply": rep.get("reply"), "tools": tools_called, "rounds": rep.get("round_count")})
        ck(checks, "tool_loop_files_written",
           (proj_dir / "assets" / "hello.txt").read_text(encoding="utf-8") == "hello\nthere\n"
           and (proj_dir / "assets").is_dir())
        read_ev = next((e for e in (rep.get("tool_calls") or []) if e["name"] == "read_file"), {})
        list_ev = next((e for e in (rep.get("tool_calls") or []) if e["name"] == "list_files"), {})
        ck(checks, "read_and_list_tool_results",
           '"content": "hello\\nthere"' in (read_ev.get("response_preview") or "")
           and "Returned lines 1-2 of 2" in (read_ev.get("response_preview") or "")
           and "src/app.py" in (list_ev.get("response_preview") or "")
           and "assets/hello.txt" in (list_ev.get("response_preview") or ""),
           {"read": read_ev.get("response_preview"), "list": list_ev.get("response_preview")})
        ck(checks, "model_saw_system_and_history",
           any(m.get("role") == "system" and "Open file: src/app.py" in (m.get("content") or "")
               for m in FakeModel.calls[0]["body"]["messages"])
           and any(m.get("role") == "user" and m.get("content") == "earlier question"
                   for m in FakeModel.calls[0]["body"]["messages"] if isinstance(m.get("content"), str)))
        ck(checks, "file_tools_attached_once",
           rep.get("file_tools_attached") == list(cw.FILE_TOOL_NAMES)
           and rep.get("tool_service") == "memory+graph"
           and FakeModel.calls[0]["body"].get("tools") is not None
           and len([t for t in FakeModel.calls[0]["body"]["tools"]
                    if t["function"]["name"] in cw.FILE_TOOL_NAMES]) == len(cw.FILE_TOOL_NAMES)
           and "memory_search" in (rep.get("tools_attached") or [])
           and all(n in (rep.get("file_tools_attached") or []) for n in ("file_info", "search_in_file")),
           {"tool_service": rep.get("tool_service"), "attached": rep.get("tools_attached")})
        ev_write = next((e for e in rep.get("tool_calls") or [] if e["name"] == "write_file"), {})
        ev_edit = next((e for e in rep.get("tool_calls") or [] if e["name"] == "edit_file"), {})
        ck(checks, "turn_log_has_tool_path_sizes_result",
           ev_write.get("path") == "assets/hello.txt" and ev_write.get("bytes_after") == 12
           and ev_write.get("bytes_before") == 0 and ev_write.get("ok") is True
           and ev_write.get("change_id") and ev_edit.get("path") == "assets/hello.txt"
           and ev_edit.get("bytes_after") == 12 and ev_edit.get("ok") is True,
           {"write": ev_write, "edit": ev_edit})
        ck(checks, "reply_has_changes_list", len(rep.get("changes") or []) == 3,
           [c_.get("tool") for c_ in rep.get("changes") or []])
        chat_id_1 = rep.get("chat_id") or ""
        msg_id_1 = rep.get("message_id") or ""
        ck(checks, "reply_meta_model_and_context",
           rep.get("model") == "bubba-4b-coding"
           and (rep.get("context") or {}).get("open_file") == "src/app.py"
           and "print('hi')" in ((rep.get("context") or {}).get("open_file_text") or "")
           and "print('hi')" in (((rep.get("context") or {}).get("selection") or {}).get("text") or "")
           and "BUBBA.md" in ((rep.get("context") or {}).get("memory", {}).get("path") or ""),
           rep.get("context"))

        # History file saved and restored.
        chat_file = TEST_DATA / "coding" / "chat" / f"{pid}.jsonl"
        ck(checks, "chat_history_file_saved", chat_file.is_file()
           and chat_file.read_text(encoding="utf-8").count('"type": "message"') == 2)
        st_h, hist, _h = c.req("GET", f"/api/coding/chat/history?id={pid}")
        ck(checks, "chat_history_restored_newest",
           st_h == 200 and hist.get("chat_id") == chat_id_1 and len(hist.get("messages") or []) == 2
           and hist["messages"][0]["role"] == "user" and hist["messages"][1]["role"] == "assistant"
           and hist["messages"][1]["reply"].startswith("Done.")
           and len(hist["messages"][1].get("changes") or []) == 3
           and hist["messages"][1]["context"]["open_file"] == "src/app.py",
           {"status": st_h, "messages": len(hist.get("messages") or [])})
        st_hb, hist_bad, _h = c.req("GET", "/api/coding/chat/history?id=no-such-id")
        ck(checks, "chat_history_bad_project_400", st_hb == 400, hist_bad)

        # ---------- change list and get ----------
        st_l, list1, _h = c.req("GET", f"/api/coding/changes?id={pid}")
        changes = list1.get("changes") or []
        ck(checks, "changes_list_newest_first",
           st_l == 200 and len(changes) == 3 and list1.get("pending") == 3
           and [ch["tool"] for ch in changes] == ["edit_file", "write_file", "create_folder"]
           and all(ch["state"] == "pending" and ch["project_id"] == pid and ch["chat_id"] == chat_id_1
                   and ch["message_id"] == msg_id_1 for ch in changes),
           {"tools": [ch.get("tool") for ch in changes], "pending": list1.get("pending")})
        ch_edit = changes[0]
        ch_write = changes[1]
        ch_folder = changes[2]
        ck(checks, "change_fields_and_counts",
           ch_edit["path"] == "assets/hello.txt" and ch_edit["kind"] == "modified"
           and ch_edit["added"] == 1 and ch_edit["removed"] == 1
           and ch_write["path"] == "assets/hello.txt" and ch_write["kind"] == "created"
           and ch_write["added"] == 2 and ch_write["removed"] == 0
           and ch_folder["path"] == "assets" and ch_folder["kind"] == "created",
           {"edit": ch_edit, "write": ch_write, "folder": ch_folder})
        change_dir = TEST_DATA / "coding" / "changes" / pid
        snap_before = change_dir / f"{ch_edit['id']}.before"
        snap_after = change_dir / f"{ch_edit['id']}.after"
        ck(checks, "change_snapshots_stored",
           change_dir.is_dir() and snap_before.read_text(encoding="utf-8") == "hello\nworld\n"
           and snap_after.read_text(encoding="utf-8") == "hello\nthere\n")
        st_g, got, _h = c.req("GET", f"/api/coding/changes/get?id={pid}&change_id={ch_edit['id']}")
        ck(checks, "change_get_has_diff_text",
           st_g == 200 and got.get("before") == "hello\nworld\n" and got.get("after") == "hello\nthere\n"
           and got.get("state") == "pending")
        st_g2, got2, _h = c.req("GET", f"/api/coding/changes/get?id={pid}&change_id=no-such-change")
        ck(checks, "change_get_missing_400", st_g2 == 400)

        # ---------- Undo the edit restores the before text ----------
        st_u1, undo1 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_edit["id"]})
        rows_after_u1 = c.req("GET", f"/api/coding/changes?id={pid}")[1].get("changes") or []
        ck(checks, "undo_restores_before_text",
           st_u1 == 200 and undo1.get("undone") == 1
           and (proj_dir / "assets" / "hello.txt").read_text(encoding="utf-8") == "hello\nworld\n"
           and any(r["id"] == ch_edit["id"] and r["state"] == "undone" for r in rows_after_u1),
           {"status": st_u1, "body": undo1})
        undo_entry = undo1.get("undo_entry") or {}
        ck(checks, "undo_adds_own_entry",
           undo_entry.get("tool") == "undo" and undo_entry.get("isUndo") is True
           and undo_entry.get("undoes") == ch_edit["id"] and undo_entry.get("state") == "undone"
           and undo_entry.get("path") == "assets/hello.txt"
           and undo_entry.get("added") == 1 and undo_entry.get("removed") == 1
           and any(r["id"] == undo_entry.get("id") and r["tool"] == "undo" for r in rows_after_u1),
           undo_entry)
        st_u1b, undo1b = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_edit["id"]})
        ck(checks, "undo_twice_refused", st_u1b == 400 and "already undone" in (undo1b.get("error") or ""),
           undo1b)

        # ---------- Undo on a created file deletes it, then the folder ----------
        st_u2, undo2 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_write["id"]})
        ck(checks, "undo_created_file_deletes",
           st_u2 == 200 and not (proj_dir / "assets" / "hello.txt").exists(),
           {"status": st_u2, "body": undo2})
        st_u3, undo3 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_folder["id"]})
        ck(checks, "undo_created_folder_removes",
           st_u3 == 200 and not (proj_dir / "assets").exists(), {"status": st_u3, "body": undo3})

        # ---------- Undo refuses after an outside edit ----------
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "src/app.py", "content": "print('model')\n"}}]},
            {"content": "Changed src/app.py."},
        ]
        st, rep2 = c.post("/api/coding/chat", {"project_id": pid, "message": "Change app.py", "model": "bubba-4b-coding",
                                               "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        ch_app = (rep2.get("changes") or [{}])[0]
        ck(checks, "write_modified_existing_file", st == 200 and ch_app.get("kind") == "modified"
           and ch_app.get("added") == 1 and ch_app.get("removed") == 1, ch_app)
        (proj_dir / "src" / "app.py").write_text("print('owner edit')\n", encoding="utf-8")
        st_u4, undo4 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_app["id"]})
        ck(checks, "undo_refuses_after_outside_edit",
           st_u4 == 400 and "changed on disk since the model wrote it" in (undo4.get("error") or "")
           and (proj_dir / "src" / "app.py").read_text(encoding="utf-8") == "print('owner edit')\n",
           {"status": st_u4, "error": undo4.get("error")})

        # ---------- Keep drops the snapshot and blocks Undo ----------
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "keep.txt", "content": "keep me\n"}}]},
            {"content": "Made keep.txt."},
        ]
        st, rep3 = c.post("/api/coding/chat", {"project_id": pid, "message": "Make keep.txt", "model": "bubba-4b-coding",
                                               "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        ch_keep = (rep3.get("changes") or [{}])[0]
        k_before = change_dir / f"{ch_keep['id']}.before"
        k_after = change_dir / f"{ch_keep['id']}.after"
        st_k, kept = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ch_keep["id"]})
        kept_rec = next((r for r in kept.get("changes") or [] if r["id"] == ch_keep["id"]), {})
        ck(checks, "keep_marks_kept_and_drops_snapshot",
           st_k == 200 and kept.get("kept") == 1 and kept_rec.get("state") == "kept"
           and kept_rec.get("snapshots") is False and not k_before.exists() and not k_after.exists(),
           {"status": st_k, "rec": kept_rec})
        st_g3, got3, _h = c.req("GET", f"/api/coding/changes/get?id={pid}&change_id={ch_keep['id']}")
        ck(checks, "kept_change_get_says_snapshot_dropped",
           st_g3 == 200 and got3.get("before") == "" and got3.get("after") == ""
           and "dropped" in (got3.get("note") or "").lower(), got3)
        st_u5, undo5 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_keep["id"]})
        ck(checks, "undo_after_keep_refused",
           st_u5 == 400 and "kept" in (undo5.get("error") or "").lower(), undo5)
        # Pass 102: a second Keep on one change is refused with a plain sentence.
        st_k2, keep2 = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ch_keep["id"]})
        ck(checks, "keep_twice_refused",
           st_k2 == 400 and "not kept again" in (keep2.get("error") or ""), keep2)

        # Pass 102: Keep refuses after an outside edit, and when a file appeared at a new path.
        (proj_dir / "keepedit.txt").write_text("old text\n", encoding="utf-8")
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "keepedit.txt", "content": "model text\n"}},
                            {"name": "write_file", "args": {"path": "keepnew.txt", "content": "new\n"}}]},
            {"content": "Pending keeps."},
        ]
        st, rep_ke = c.post("/api/coding/chat", {"project_id": pid, "message": "Pending keeps",
                                                 "model": "bubba-4b-coding", "tool": "auto",
                                                 "acceptance": "ask", "thinking": "medium"})
        ke_ch = rep_ke.get("changes") or []
        ke_edit = next((x for x in ke_ch if x.get("path") == "keepedit.txt"), {})
        ke_new = next((x for x in ke_ch if x.get("path") == "keepnew.txt"), {})
        (proj_dir / "keepedit.txt").write_text("outside edit\n", encoding="utf-8")
        (proj_dir / "keepnew.txt").write_text("appeared\n", encoding="utf-8")
        st_ke1, keep_e1 = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ke_edit.get("id")})
        st_ke2, keep_e2 = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ke_new.get("id")})
        ck(checks, "keep_refused_after_outside_edit",
           st_ke1 == 400 and "changed on disk since the model asked" in (keep_e1.get("error") or "")
           and (proj_dir / "keepedit.txt").read_text(encoding="utf-8") == "outside edit\n"
           and st_ke2 == 400 and "a file now exists" in (keep_e2.get("error") or "")
           and (proj_dir / "keepnew.txt").read_text(encoding="utf-8") == "appeared\n",
           {"edit": keep_e1.get("error"), "new": keep_e2.get("error")})

        # ---------- Keep all / Undo all for one message ----------
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "multi/a.txt", "content": "one\n"}},
                            {"name": "write_file", "args": {"path": "multi/b.txt", "content": "two\n"}}]},
            {"content": "Made two files."},
        ]
        st, rep4 = c.post("/api/coding/chat", {"project_id": pid, "message": "Make two files", "model": "bubba-4b-coding",
                                               "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        msg_multi = rep4.get("message_id")
        st_ka, keep_all = c.post("/api/coding/changes/keep", {"id": pid, "message_id": msg_multi})
        ck(checks, "keep_all_for_one_message",
           st_ka == 200 and keep_all.get("kept") == 2
           and (proj_dir / "multi" / "a.txt").is_file() and (proj_dir / "multi" / "b.txt").is_file())
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "multi/c.txt", "content": "three\n"}},
                            {"name": "write_file", "args": {"path": "multi/d.txt", "content": "four\n"}}]},
            {"content": "Made two more files."},
        ]
        st, rep5 = c.post("/api/coding/chat", {"project_id": pid, "message": "Make two more", "model": "bubba-4b-coding",
                                               "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        msg_multi2 = rep5.get("message_id")
        st_ua, undo_all = c.post("/api/coding/changes/undo", {"id": pid, "message_id": msg_multi2})
        ck(checks, "undo_all_for_one_message",
           st_ua == 200 and undo_all.get("undone") == 2
           and not (proj_dir / "multi" / "c.txt").exists() and not (proj_dir / "multi" / "d.txt").exists()
           and (proj_dir / "multi" / "a.txt").is_file(),
           {"status": st_ua, "body": undo_all})

        # ---------- path escape refused ----------
        before_outside = (OUTSIDE_DIR / "secret.txt").read_text(encoding="utf-8")
        FakeModel.script = [
            {"tool_calls": [
                {"name": "read_file", "args": {"path": "../outside/secret.txt"}},
                {"name": "write_file", "args": {"path": "..\\outside\\secret.txt", "content": "changed\n"}},
                {"name": "create_folder", "args": {"path": "../outside/newdir"}},
                {"name": "write_file", "args": {"path": "C:/Windows/x.txt", "content": "x"}},
            ]},
            {"content": "I could not escape the project."},
        ]
        st, rep_esc = c.post("/api/coding/chat", {"project_id": pid, "message": "Try to escape", "model": "bubba-4b-coding",
                                                  "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        esc_events = rep_esc.get("tool_calls") or []
        esc_errs = [e.get("error") or "" for e in esc_events]
        ck(checks, "path_escape_refused_by_tools",
           st == 200 and len(esc_events) == 4 and all(e.get("ok") is False for e in esc_events)
           and "must not contain .." in esc_errs[0] and "must not contain .." in esc_errs[1]
           and "must not contain .." in esc_errs[2] and "absolute path" in esc_errs[3]
           and (OUTSIDE_DIR / "secret.txt").read_text(encoding="utf-8") == before_outside
           and not (OUTSIDE_DIR / "newdir").exists(),
           {"errors": esc_errs})
        ck(checks, "refused_tool_calls_noted_in_reply",
           any("must not contain .." in n for n in (rep_esc.get("notices") or [])))

        # ---------- pass 99b: no snapshot cap; large write stores whole snapshots ----------
        big_text = "x" * 600_000
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "big.txt", "content": big_text}}]},
            {"content": "Wrote a large file."},
        ]
        st, rep_cap = c.post("/api/coding/chat", {"project_id": pid, "message": "Make a big file",
                                                  "model": "bubba-4b-coding", "tool": "auto", "acceptance": "auto", "chat_id": chat_id_1})
        cap_ev = (rep_cap.get("tool_calls") or [{}])[0]
        big_written = proj_dir / "big.txt"
        st_bg, got_big, _h = c.req("GET", f"/api/coding/changes/get?id={pid}&change_id={cap_ev.get('change_id')}")
        ck(checks, "large_write_snapshot_stored_whole",
           st == 200 and cap_ev.get("ok") is True and cap_ev.get("bytes_after") == 600_000
           and big_written.is_file() and big_written.stat().st_size == 600_000
           and st_bg == 200 and len(got_big.get("after") or "") == 600_000
           and got_big.get("before") == "" and got_big.get("afterSize") == 600_000,
           {"event": cap_ev, "after_len": len(got_big.get("after") or "")})
        ck(checks, "snapshot_cap_removed", cw.CHANGE_SNAPSHOT_MAX_BYTES == 0)
        big_written.unlink(missing_ok=True)

        # ---------- paged read_file, file_info and search_in_file in the tool loop ----------
        FakeModel.script = [
            {"tool_calls": [
                {"name": "file_info", "args": {"path": "notes.txt"}},
                {"name": "search_in_file", "args": {"path": "notes.txt", "pattern": "a"}},
                {"name": "read_file", "args": {"path": "notes.txt", "offset": 2, "limit": 1}},
            ]},
            {"content": "Read one page."},
        ]
        st, rep_page = c.post("/api/coding/chat", {"project_id": pid, "message": "Read a page",
                                                   "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_id_1})
        p_ev = rep_page.get("tool_calls") or []
        p_prev = [e.get("response_preview") or "" for e in p_ev]
        ck(checks, "paged_read_and_new_tools_in_loop",
           st == 200 and len(p_ev) == 3 and all(e.get("ok") is True for e in p_ev)
           and '"lines": 2' in p_prev[0] and '"count": 2' in p_prev[1]
           and "Returned lines 2-2 of 2" in p_prev[2] and '"content": "a"' in p_prev[2],
           {"previews": [x[:200] for x in p_prev]})

        # ---------- edit_file 0-match and 2-match refusals ----------
        FakeModel.script = [
            {"tool_calls": [
                {"name": "edit_file", "args": {"path": "notes.txt", "old_text": "missing line", "new_text": "x"}},
                {"name": "edit_file", "args": {"path": "notes.txt", "old_text": "a", "new_text": "b"}},
            ]},
            {"content": "Neither edit matched exactly once."},
        ]
        st, rep_edit = c.post("/api/coding/chat", {"project_id": pid, "message": "Edit notes badly",
                                                   "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_id_1})
        e0, e2 = (rep_edit.get("tool_calls") or [{}, {}])[:2]
        ck(checks, "edit_file_zero_match_refused",
           e0.get("ok") is False and "was not found" in (e0.get("error") or "").lower()
           and "read the file again" in (e0.get("error") or "").lower(), e0)
        ck(checks, "edit_file_two_match_refused",
           e2.get("ok") is False and "appears 2 times" in (e2.get("error") or "")
           and "matches exactly once" in (e2.get("error") or "")
           and (proj_dir / "notes.txt").read_text(encoding="utf-8") == "a\na\n", e2)

        # ---------- No tools sends no file tools ----------
        FakeModel.calls = []
        FakeModel.script = [{"content": "Plain answer, no tools."}]
        st, rep_none = c.post("/api/coding/chat", {"project_id": pid, "message": "Just talk",
                                                   "model": "bubba-4b-coding", "tool": "none", "chat_id": chat_id_1})
        ck(checks, "no_tools_sends_no_file_tools",
           st == 200 and rep_none.get("tools_attached") == [] and rep_none.get("file_tools_attached") == []
           and len(FakeModel.calls) == 1 and "tools" not in FakeModel.calls[0]["body"]
           and rep_none.get("reply") == "Plain answer, no tools.")
        # No tools also means a scripted tool call cannot write.
        FakeModel.script = [{"content": "Still plain."}]
        st, rep_none2 = c.post("/api/coding/chat", {"project_id": pid, "message": "Write something",
                                                    "model": "bubba-4b-coding", "tool": "none", "chat_id": chat_id_1})
        ck(checks, "no_tools_means_no_writes", st == 200 and rep_none2.get("changes") == []
           and not (proj_dir / "untouched.txt").exists())

        # ---------- Auto model rule for coding ----------
        FakeModel.calls = []
        FakeModel.script = [{"content": "Auto coding answer."}]
        st, rep_auto = c.post("/api/coding/chat", {"project_id": pid, "message": "Explain this project",
                                                   "model": "auto", "tool": "none", "chat_id": chat_id_1})
        ck(checks, "auto_picks_coding_role_for_project_work",
           st == 200 and rep_auto.get("route_role") == "coding"
           and rep_auto.get("model") == "bubba-4b-coding"
           and "coding model" in (rep_auto.get("route_reason") or "")
           and "coding chat" in (rep_auto.get("route_reason") or "")
           and FakeModel.calls and FakeModel.calls[0]["body"].get("model") == "bubba-4b-coding",
           {"model": rep_auto.get("model"), "role": rep_auto.get("route_role"),
            "reason": rep_auto.get("route_reason")})
        ck(checks, "bad_model_refused",
           c.post("/api/coding/chat", {"project_id": pid, "message": "x", "model": "nope", "tool": "none"})[0] == 400)

        # ---------- memory service tool alongside file tools ----------
        FakeMemory.calls = []
        FakeModel.calls = []
        FakeModel.script = [
            {"tool_calls": [{"name": "memory_search", "args": {"query": "lunch"}}]},
            {"content": "The lunch room is on floor 2."},
        ]
        st, rep_mem = c.post("/api/coding/chat", {"project_id": pid, "message": "Where is the lunch room?",
                                                  "model": "bubba-4b-coding", "tool": "memory", "chat_id": chat_id_1})
        ck(checks, "one_service_tool_and_file_tools",
           st == 200 and rep_mem.get("tool_service") == "memory"
           and "memory_search" in (rep_mem.get("tools_attached") or [])
           and all(n in (rep_mem.get("tools_attached") or []) for n in cw.FILE_TOOL_NAMES)
           and len((rep_mem.get("reply_details") or {}).get("memory", {}).get("items") or []) == 1
           and any(x["path"] == "/tools/memory_search" for x in FakeMemory.calls),
           {"status": st, "tools": rep_mem.get("tools_attached"), "error": rep_mem.get("error")})

        # ---------- votes carry the coding marker ----------
        out_mid = rep.get("message_id")
        st_v, vote = c.post("/api/chat/vote", {"tab": "coding", "project_id": pid, "chat_id": chat_id_1,
                                               "message_id": out_mid, "value": "bad", "reason": "wrong tool",
                                               "comment": "wrote the wrong path"})
        vrow = vote.get("vote") or {}
        ck(checks, "vote_carries_coding_marker",
           st_v == 200 and vrow.get("tab") == "coding" and vrow.get("coding") is True
           and vrow.get("project_id") == pid and vrow.get("value") == "bad"
           and vrow.get("reason") == "wrong tool"
           and vrow.get("prompt_snapshot") == "Create assets/hello.txt and fix it."
           and "assets/hello.txt" in (vrow.get("response_snapshot") or "")
           and (vote.get("summary") or {}).get("tab") == "coding"
           and (vote.get("summary") or {}).get("bad") >= 1,
           {"status": st_v, "vote": vrow})
        st_v2, vote2 = c.post("/api/chat/vote", {"tab": "coding", "project_id": pid, "chat_id": chat_id_1,
                                                 "message_id": out_mid, "value": "good"})
        ck(checks, "vote_replaced_keeps_audit",
           st_v2 == 200 and (vote2.get("vote") or {}).get("value") == "good"
           and (vote2.get("vote") or {}).get("replaces") == vrow.get("vote_id"))
        st_v3, vote3 = c.post("/api/chat/vote", {"tab": "bogus", "chat_id": chat_id_1, "message_id": out_mid,
                                                 "value": "good"})
        st_v4, vote4 = c.post("/api/chat/vote", {"tab": "coding", "chat_id": chat_id_1, "message_id": out_mid,
                                                 "value": "good"})
        ck(checks, "vote_bad_tab_and_missing_project_400", st_v3 == 400 and st_v4 == 400)
        st_h, hist_v, _h = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={chat_id_1}")
        ck(checks, "history_has_active_vote",
           st_h == 200 and ((hist_v.get("votes") or {}).get(out_mid) or {}).get("value") == "good",
           hist_v.get("votes"))
        # Plain chat tab rows stay separate.
        st_v5, vote5 = c.post("/api/chat/vote", {"chat_id": "chat-other", "message_id": "m-other",
                                                 "value": "good"})
        ck(checks, "chat_votes_still_work",
           st_v5 == 200 and (vote5.get("vote") or {}).get("tab") == "chat"
           and (vote5.get("summary") or {}).get("tab") == "chat")

        # ---------- context caps and Details ----------
        long_open = "open line 0123456789\n" * 1000
        (proj_dir / "bigopen.txt").write_text(long_open, encoding="utf-8")
        (proj_dir / "BUBBA.md").write_text("memory line abcdefghij\n" * 1000, encoding="utf-8")
        long_sel = "selected " + ("z" * 5000)
        FakeModel.calls = []
        FakeModel.script = [{"content": "Saw the capped context."}]
        st, rep_ctx = c.post("/api/coding/chat", {
            "project_id": pid, "message": "What is in the open file?", "model": "bubba-4b-coding", "tool": "none",
            "chat_id": chat_id_1, "open_file": "bigopen.txt",
            "selection": {"startLine": 1, "endLine": 3, "text": long_sel}})
        ctx = rep_ctx.get("context") or {}
        sys_msg = next((m.get("content") or "" for m in FakeModel.calls[0]["body"]["messages"]
                        if m.get("role") == "system"), "")
        ck(checks, "context_caps_open_file",
           st == 200 and ctx.get("open_file_chars") == cw.CONTEXT_OPEN_FILE_MAX_CHARS == 12000
           and ctx.get("open_file_truncated") is True
           and len(ctx.get("open_file_text") or "") == 12000
           and "(first 12000 characters)" in sys_msg
           and ctx.get("caps", {}).get("open_file") == 12000, {"ctx": {k: ctx.get(k) for k in ("open_file_chars", "open_file_truncated")}})
        sel_ctx = ctx.get("selection") or {}
        ck(checks, "context_caps_selection",
           sel_ctx.get("chars") == cw.CONTEXT_SELECTION_MAX_CHARS == 4000
           and sel_ctx.get("truncated") is True and len(sel_ctx.get("text") or "") == 4000
           and "Selected text lines 1-3" in sys_msg and "(first 4000 characters)" in sys_msg)
        mem_ctx = ctx.get("memory") or {}
        ck(checks, "context_caps_memory",
           mem_ctx.get("chars") == cw.CONTEXT_MEMORY_MAX_CHARS == 4000
           and mem_ctx.get("truncated") is True and len(mem_ctx.get("text") or "") == 4000
           and "Project memory (BUBBA.md)" in sys_msg and ctx.get("caps", {}).get("memory") == 4000)
        ck(checks, "context_sent_in_prompt",
           "open line 0123456789" in sys_msg and "memory line abcdefghij" in sys_msg
           and "selected zzz" in sys_msg)
        # Selection read from the open file when no text is sent.
        FakeModel.script = [{"content": "ok"}]
        st, rep_ctx2 = c.post("/api/coding/chat", {
            "project_id": pid, "message": "Use lines 2 to 3", "model": "bubba-4b-coding", "tool": "none",
            "chat_id": chat_id_1, "open_file": "src/app.py", "selection": {"startLine": 1, "endLine": 1}})
        ck(checks, "selection_read_from_open_file",
           st == 200 and ((rep_ctx2.get("context") or {}).get("selection") or {}).get("text") == "print('owner edit')")

        # ---------- new chat keeps the old chat saved ----------
        FakeModel.script = [{"content": "A new chat answer."}]
        st, rep_new = c.post("/api/coding/chat", {"project_id": pid, "message": "Fresh topic",
                                                  "model": "bubba-4b-coding", "tool": "none"})
        chat_id_2 = rep_new.get("chat_id") or ""
        st_h1, hist_first, _h = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={chat_id_1}")
        st_h2, hist_newest, _h = c.req("GET", f"/api/coding/chat/history?id={pid}")
        ck(checks, "new_chat_saved_and_newest_restored",
           st == 200 and chat_id_2 and chat_id_2 != chat_id_1
           and hist_newest.get("chat_id") == chat_id_2 and len(hist_newest.get("messages") or []) == 2
           and hist_newest["messages"][0]["content"] == "Fresh topic"
           and hist_first.get("chat_id") == chat_id_1 and len(hist_first.get("messages") or []) >= 2,
           {"chat1": chat_id_1, "chat2": chat_id_2})

        # ================= pass 100a: approval mode and thinking mode =================
        st_app2, app_js2, _h2 = c.req("GET", "/app.js")
        st_css2, css2, _h3 = c.req("GET", "/styles.css")
        ck(checks, "page_markers_modes", st_html == 200 and all(x in coding_html for x in (
            'id="cw-chat-acceptance"', 'id="cw-chat-thinking"', 'id="cw-chat-mode-badge"',
            '<option value="ask" selected>User approval needed every time</option>',
            '<option value="ask_once">User approval needed once per action type</option>',
            '<option value="auto">Autonomous mode (auto approval)</option>',
            '<option value="auto" selected>Auto · uses the model\'s default</option>',
            'id="cw-chat-token-limit"', 'id="cw-orchestrate"',
            'id="cw-agent-run"', 'id="cw-limit-pause"')))
        ck(checks, "app_js_mode_markers", st_app2 == 200 and all(x in app_js2 for x in (
            "cwUpdateModeBadge", "cw-chat-acceptance", "cw-chat-thinking", "thinking_mode", "pending approval"))
           and st_css2 == 200 and ".cw-chat-mode-badge" in css2)
        ck(checks, "config_defaults_for_chat", cw.DEFAULT_ACCEPTANCE_MODE == "ask"
           and cw.DEFAULT_THINKING_MODE == "medium" and cw.ACCEPTANCE_MODES == ("ask", "ask_once", "auto"))
        # Pass 100b markers on the coding chat page, script and docs.
        ck(checks, "page_markers_mission_panel", st_html == 200 and all(x in coding_html for x in (
            'id="cw-mission"', 'id="cw-mission-goal"', 'id="cw-mission-start"', 'id="cw-mission-pause"',
            'id="cw-mission-stop"', 'id="cw-mission-resume"', 'id="cw-mission-clear"',
            'id="cw-mission-status"', 'id="cw-mission-steps"', 'id="cw-mission-meta"')))
        ck(checks, "app_js_mission_markers", st_app2 == 200 and all(x in app_js2 for x in (
            "cwLoadMission", "cwRenderMission", "cwMissionAction", "/api/coding/mission/state",
            "mission/start", "mission/pause", "mission/stop", "mission/resume", "mission/clear")))
        st_docs2, docs2, _hd = c.req("GET", "/docs")
        mission_routes = ("/api/coding/mission/state", "/api/coding/mission/start", "/api/coding/mission/pause",
                          "/api/coding/mission/stop", "/api/coding/mission/resume", "/api/coding/mission/clear")
        ck(checks, "docs_lists_mission_routes",
           st_docs2 == 200 and all(x in (docs2.get("endpoints") or []) for x in mission_routes))
        expected_tiers = {"low": (2, 512, 4), "medium": (4, 1024, 8), "high": (6, 1536, 12),
                          "ultra": (10, 2048, 16), "bubba": (16, 4096, 20)}
        ck(checks, "tier_start_values_in_config",
           set(cw.THINKING_TIERS) == set(expected_tiers)
           and all(cw.THINKING_TIERS[k]["rounds"] == r and cw.THINKING_TIERS[k]["maxTokens"] == t
                   and cw.THINKING_TIERS[k]["historyMessages"] == h
                   for k, (r, t, h) in expected_tiers.items()))
        # Pass 102: pin the tier memory and graph widths to fixed numbers (no self-reference).
        expected_widths = {"low": (3, 2, 1), "medium": (5, 3, 1), "high": (8, 4, 2),
                           "ultra": (10, 5, 2), "bubba": (12, 5, 3)}
        ck(checks, "tier_widths_in_config",
           all(cw.THINKING_TIERS[k]["memoryWidth"] == mw and cw.THINKING_TIERS[k]["graphWidth"] == gw
               and cw.THINKING_TIERS[k]["graphHops"] == gh
               for k, (mw, gw, gh) in expected_widths.items()),
           {k: (cw.THINKING_TIERS[k]["memoryWidth"], cw.THINKING_TIERS[k]["graphWidth"],
                cw.THINKING_TIERS[k]["graphHops"]) for k in expected_widths})

        FakeModel.calls = []
        FakeModel.script = [{"content": "Hello there."}]
        st, rep_def = c.post("/api/coding/chat", {"project_id": pid, "message": "Just say hello",
                                                  "model": "bubba-4b-coding", "tool": "none"})
        ck(checks, "new_chat_uses_config_defaults", st == 200 and rep_def.get("acceptance") == "ask"
           and rep_def.get("thinking_mode") == "medium" and rep_def.get("thinking_requested") == "medium"
           and rep_def.get("thinking_fallback") is False,
           {"acceptance": rep_def.get("acceptance"), "thinking": rep_def.get("thinking_mode")})

        # ---------- ask mode: every action waits as pending, nothing touches disk ----------
        FakeModel.script = [
            {"tool_calls": [{"name": "create_folder", "args": {"path": "gate"}},
                            {"name": "write_file", "args": {"path": "gate/ask.txt", "content": "ask body\n"}}]},
            {"content": "Waiting for your approval."},
        ]
        st, rep_ask = c.post("/api/coding/chat", {"project_id": pid, "message": "Make gate/ask.txt",
                                                  "model": "bubba-4b-coding", "tool": "auto",
                                                  "acceptance": "ask", "thinking": "medium"})
        chat_ask = rep_ask.get("chat_id") or ""
        ask_ch = rep_ask.get("changes") or []
        ask_folder = next((x for x in ask_ch if x.get("action") == "make_folder"), {})
        ask_write = next((x for x in ask_ch if x.get("action") == "create"), {})
        ck(checks, "ask_pending_not_on_disk",
           st == 200 and rep_ask.get("acceptance") == "ask" and len(ask_ch) == 2
           and all(x.get("applied") is False and x.get("state") == "pending" for x in ask_ch)
           and not (proj_dir / "gate").exists() and not (proj_dir / "gate" / "ask.txt").exists()
           and all(e.get("ok") is True for e in (rep_ask.get("tool_calls") or [])),
           {"changes": ask_ch, "folder_exists": (proj_dir / "gate").exists()})
        st_ag, got_ask, _h = c.req("GET", f"/api/coding/changes/get?id={pid}&change_id={ask_write.get('id')}")
        ck(checks, "ask_pending_has_diff",
           st_ag == 200 and got_ask.get("before") == "" and got_ask.get("after") == "ask body\n"
           and got_ask.get("applied") is False, got_ask)
        st_kw, keep_w = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ask_write.get("id")})
        kw_rec = next((r for r in (keep_w.get("changes") or []) if r["id"] == ask_write.get("id")), {})
        st_kf, keep_f = c.post("/api/coding/changes/keep", {"id": pid, "change_id": ask_folder.get("id")})
        ck(checks, "ask_keep_applies_to_disk",
           st_kw == 200 and st_kf == 200 and kw_rec.get("state") == "kept" and kw_rec.get("applied") is True
           and (proj_dir / "gate" / "ask.txt").read_text(encoding="utf-8") == "ask body\n"
           and (proj_dir / "gate").is_dir(),
           {"keep": keep_w.get("kept"), "rec": kw_rec})
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "gate/reject.txt", "content": "no\n"}}]},
            {"content": "Waiting again."},
        ]
        st, rep_rej = c.post("/api/coding/chat", {"project_id": pid, "message": "Make gate/reject.txt",
                                                  "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_ask})
        rej_ch = (rep_rej.get("changes") or [{}])[0]
        st_ru, undo_rej = c.post("/api/coding/changes/undo", {"id": pid, "change_id": rej_ch.get("id")})
        rej_undo_entry = undo_rej.get("undo_entry") or {}
        ck(checks, "ask_saved_and_reject_changes_nothing",
           st == 200 and rep_rej.get("acceptance") == "ask" and rep_rej.get("thinking_mode") == "medium"
           and rej_ch.get("applied") is False and st_ru == 200 and undo_rej.get("undone") == 1
           and not (proj_dir / "gate" / "reject.txt").exists()
           and rej_undo_entry.get("tool") == "undo" and rej_undo_entry.get("undoes") == rej_ch.get("id"),
           {"status": st_ru, "change": rej_ch, "undo": undo_rej.get("undone")})
        # Pass 102: a rejected pending change drops its snapshots and adds no empty undo snapshots.
        rej_snaps_gone = (not (change_dir / f"{rej_ch.get('id')}.before").exists()
                          and not (change_dir / f"{rej_ch.get('id')}.after").exists()
                          and not (change_dir / f"{rej_undo_entry.get('id')}.before").exists()
                          and not (change_dir / f"{rej_undo_entry.get('id')}.after").exists())
        ck(checks, "rejected_change_drops_snapshots",
           rej_snaps_gone and rej_undo_entry.get("snapshots") is False,
           {"undo_entry": rej_undo_entry, "gone": rej_snaps_gone})
        st_ru2, undo_rej2 = c.post("/api/coding/changes/undo", {"id": pid, "change_id": rej_ch.get("id")})
        ck(checks, "reject_twice_refused",
           st_ru2 == 400 and "already undone" in (undo_rej2.get("error") or ""), undo_rej2)
        (proj_dir / "gate" / "move.txt").write_text("move me\n", encoding="utf-8")
        FakeModel.script = [
            {"tool_calls": [{"name": "rename_file", "args": {"path": "gate/move.txt", "new_path": "gate/moved.txt"}},
                            {"name": "delete_file", "args": {"path": "gate/ask.txt"}}]},
            {"content": "Waiting to move and delete."},
        ]
        st, rep_rd = c.post("/api/coding/chat", {"project_id": pid, "message": "Move and delete",
                                                  "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_ask})
        rd_ch = rep_rd.get("changes") or []
        ck(checks, "ask_rename_delete_pending_not_applied",
           st == 200 and len(rd_ch) == 2 and all(x.get("applied") is False for x in rd_ch)
           and (proj_dir / "gate" / "move.txt").is_file() and not (proj_dir / "gate" / "moved.txt").exists()
           and (proj_dir / "gate" / "ask.txt").is_file()
           and [x.get("action") for x in rd_ch] == ["rename", "delete"], rd_ch)

        # ---------- ask-once mode: first action of a kind asks, later ones of that kind apply ----------
        FakeModel.script = [
            {"tool_calls": [{"name": "create_folder", "args": {"path": "once"}},
                            {"name": "write_file", "args": {"path": "once/a.txt", "content": "one\n"}}]},
            {"content": "First ones wait."},
        ]
        st, rep_once = c.post("/api/coding/chat", {"project_id": pid, "message": "Start once",
                                                   "model": "bubba-4b-coding", "tool": "auto",
                                                   "acceptance": "ask_once", "thinking": "high"})
        chat_once = rep_once.get("chat_id") or ""
        once_ch = rep_once.get("changes") or []
        once_folder = next((x for x in once_ch if x.get("action") == "make_folder"), {})
        once_write = next((x for x in once_ch if x.get("action") == "create"), {})
        ck(checks, "ask_once_first_of_kind_waits",
           st == 200 and rep_once.get("acceptance") == "ask_once" and rep_once.get("thinking_mode") == "high"
           and len(once_ch) == 2 and all(x.get("applied") is False for x in once_ch)
           and not (proj_dir / "once").exists(), once_ch)
        c.post("/api/coding/changes/keep", {"id": pid, "change_id": once_folder.get("id")})
        c.post("/api/coding/changes/keep", {"id": pid, "change_id": once_write.get("id")})
        ck(checks, "ask_once_keep_applies",
           (proj_dir / "once" / "a.txt").read_text(encoding="utf-8") == "one\n")
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "once/b.txt", "content": "two\n"}},
                            {"name": "write_file", "args": {"path": "once/a.txt", "content": "changed\n"}},
                            {"name": "create_folder", "args": {"path": "once/sub"}}]},
            {"content": "Later same kinds apply."},
        ]
        st, rep_once2 = c.post("/api/coding/chat", {"project_id": pid, "message": "More once work",
                                                    "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_once})
        oc2 = rep_once2.get("changes") or []
        rec_b = next((x for x in oc2 if x.get("path") == "once/b.txt"), {})
        rec_a = next((x for x in oc2 if x.get("path") == "once/a.txt"), {})
        rec_sub = next((x for x in oc2 if x.get("path") == "once/sub"), {})
        ck(checks, "ask_once_same_kind_applies_straight_away",
           st == 200 and rep_once2.get("acceptance") == "ask_once" and rep_once2.get("thinking_mode") == "high"
           and rec_b.get("applied") is True and rec_b.get("state") == "pending"
           and (proj_dir / "once" / "b.txt").read_text(encoding="utf-8") == "two\n"
           and rec_sub.get("applied") is True and (proj_dir / "once" / "sub").is_dir(),
           {"b": rec_b, "sub": rec_sub})
        ck(checks, "ask_once_new_kind_asks_again",
           rec_a.get("action") == "write" and rec_a.get("applied") is False and rec_a.get("state") == "pending"
           and (proj_dir / "once" / "a.txt").read_text(encoding="utf-8") == "one\n", rec_a)
        st_ka2, keep_a = c.post("/api/coding/changes/keep", {"id": pid, "change_id": rec_a.get("id")})
        ck(checks, "ask_once_keep_new_kind_applies",
           st_ka2 == 200 and (proj_dir / "once" / "a.txt").read_text(encoding="utf-8") == "changed\n")
        FakeModel.script = [
            {"tool_calls": [{"name": "edit_file", "args": {"path": "once/a.txt", "old_text": "changed",
                                                                "new_text": "again"}}]},
            {"content": "Write kind now applies."},
        ]
        st, rep_once3 = c.post("/api/coding/chat", {"project_id": pid, "message": "Edit a.txt again",
                                                    "model": "bubba-4b-coding", "tool": "auto", "chat_id": chat_once})
        oc3 = (rep_once3.get("changes") or [{}])[0]
        ck(checks, "ask_once_kind_after_keep_applies",
           st == 200 and oc3.get("applied") is True and oc3.get("action") == "write"
           and (proj_dir / "once" / "a.txt").read_text(encoding="utf-8") == "again\n", oc3)
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "once/other.txt", "content": "x\n"}}]},
            {"content": "New chat waits again."},
        ]
        st, rep_scope = c.post("/api/coding/chat", {"project_id": pid, "message": "Other chat write",
                                                    "model": "bubba-4b-coding", "tool": "auto",
                                                    "acceptance": "ask_once", "thinking": "medium"})
        scope_ch = (rep_scope.get("changes") or [{}])[0]
        ck(checks, "ask_once_approval_is_chat_scoped",
           st == 200 and rep_scope.get("acceptance") == "ask_once"
           and rep_scope.get("chat_id") != chat_once
           and scope_ch.get("action") == "create" and scope_ch.get("applied") is False
           and scope_ch.get("state") == "pending"
           and not (proj_dir / "once" / "other.txt").exists(), scope_ch)

        # ---------- auto mode: rename and delete apply at once and Undo restores them ----------
        (proj_dir / "auto").mkdir(exist_ok=True)
        (proj_dir / "auto" / "del.txt").write_text("delete me\n", encoding="utf-8")
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "auto/one.txt", "content": "alpha\n"}},
                            {"name": "rename_file", "args": {"path": "auto/one.txt", "new_path": "auto/two.txt"}},
                            {"name": "delete_file", "args": {"path": "auto/del.txt"}}]},
            {"content": "Applied all three."},
        ]
        st, rep_auto2 = c.post("/api/coding/chat", {"project_id": pid, "message": "Auto rename and delete",
                                                    "model": "bubba-4b-coding", "tool": "auto", "acceptance": "auto"})
        auto_ch = rep_auto2.get("changes") or []
        ch_create = next((x for x in auto_ch if x.get("action") == "create"), {})
        ch_rename = next((x for x in auto_ch if x.get("action") == "rename"), {})
        ch_delete = next((x for x in auto_ch if x.get("action") == "delete"), {})
        ck(checks, "auto_mode_rename_delete_applied",
           st == 200 and rep_auto2.get("acceptance") == "auto" and len(auto_ch) == 3
           and all(x.get("applied") is True and x.get("state") == "pending" for x in auto_ch)
           and ch_create.get("applied") is True and ch_rename.get("path") == "auto/two.txt"
           and ch_rename.get("oldPath") == "auto/one.txt" and ch_delete.get("kind") == "deleted"
           and not (proj_dir / "auto" / "one.txt").exists() and (proj_dir / "auto" / "two.txt").is_file()
           and not (proj_dir / "auto" / "del.txt").exists(),
           {"changes": auto_ch})
        st_ur, undo_r = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_rename.get("id")})
        undo_rename_ok = ((proj_dir / "auto" / "one.txt").is_file() and not (proj_dir / "auto" / "two.txt").exists()
                          and (proj_dir / "auto" / "one.txt").read_text(encoding="utf-8") == "alpha\n")
        st_ud, undo_d = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_delete.get("id")})
        st_uc, undo_c = c.post("/api/coding/changes/undo", {"id": pid, "change_id": ch_create.get("id")})
        ck(checks, "auto_mode_undo_rename_and_delete",
           st_ur == 200 and st_ud == 200 and st_uc == 200 and undo_rename_ok
           and (proj_dir / "auto" / "del.txt").read_text(encoding="utf-8") == "delete me\n"
           and not (proj_dir / "auto" / "one.txt").exists()
           and not (proj_dir / "auto" / "two.txt").exists(),
           {"rename": st_ur, "delete": st_ud, "create": st_uc, "rename_restored": undo_rename_ok})

        # ---------- chat settings saved; bad mode values refused ----------
        st_hs, hist_ask, _h = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={chat_ask}")
        st_ho, hist_once, _h = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={chat_once}")
        ck(checks, "settings_saved_with_chat",
           st_hs == 200 and hist_ask.get("acceptance") == "ask" and hist_ask.get("thinking") == "medium"
           and st_ho == 200 and hist_once.get("acceptance") == "ask_once"
           and hist_once.get("thinking") == "high"
           and (hist_once.get("defaults") or {}).get("acceptance") == "ask"
           and '"type": "settings"' in chat_file.read_text(encoding="utf-8")
           and any(m.get("thinking_mode") == "high" for m in (hist_once.get("messages") or [])
                   if m.get("role") == "assistant"),
           {"ask": hist_ask.get("acceptance"), "once": hist_once.get("acceptance")})
        st_b1, bad1 = c.post("/api/coding/chat", {"project_id": pid, "message": "x", "model": "bubba-4b-coding",
                                                   "tool": "none", "acceptance": "sometimes"})
        st_b2, bad2 = c.post("/api/coding/chat", {"project_id": pid, "message": "x", "model": "bubba-4b-coding",
                                                   "tool": "none", "thinking": "extreme"})
        ck(checks, "bad_acceptance_and_thinking_refused",
           st_b1 == 400 and "acceptance" in (bad1.get("error") or "")
           and st_b2 == 400 and "thinking" in (bad2.get("error") or "")
           and all(x in (bad2.get("error") or "") for x in ("low", "medium", "high", "ultra", "bubba")),
           {"acc": bad1.get("error"), "thinking": bad2.get("error")})

        # ---------- thinking tiers: rounds, tokens, history and checks ----------
        orig_ports = svc.own_stack_ports
        budget_results = {}
        for key, (rounds, toks, hist_n) in expected_tiers.items():
            svc.own_stack_ports = {model_port} if key == "bubba" else orig_ports
            tier = cw.thinking_tier(key)
            hist_in = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"h{i}"} for i in range(24)]
            FakeModel.calls = []
            FakeModel.script = [{"tool_calls": [{"name": "list_files", "args": {}}]} for _ in range(rounds)]
            check_kind = "review_pass" if tier.get("reviewPass") else ("self_check" if tier.get("selfCheck") else None)
            if check_kind:
                FakeModel.script.append({"content": f"{key} checked reply"})
            st, rep_t = c.post("/api/coding/chat", {"project_id": pid, "message": f"Budget {key}",
                                                    "model": "bubba-4b-coding", "tool": "auto",
                                                    "thinking": key, "acceptance": "auto", "history": hist_in})
            payloads = [x["body"] for x in FakeModel.calls]
            first_msgs = payloads[0].get("messages") or [] if payloads else []
            hist_seen = [m.get("content") for m in first_msgs[1:-1]]
            n_calls = rounds + (1 if check_kind else 0)
            budget_results[key] = {"calls": len(payloads), "round_count": rep_t.get("round_count"),
                                   "hist": len(hist_seen), "mode": rep_t.get("thinking_mode")}
            want_mode = "ultra" if key == "bubba" else key
            ck(checks, f"tier_{key}_budget",
               st == 200 and len(payloads) == n_calls and rep_t.get("thinking_mode") == want_mode
               and rep_t.get("thinking_requested") == key and rep_t.get("reasoning_true_top") == "ultra"
               and (key != "bubba" or (len(rep_t.get("reasoning_extras") or []) >= 4
                                       and "Model true top reasoning level: ultra" in (rep_t.get("reasoning_note") or "")))
               and rep_t.get("thinking_budget", {}).get("rounds") == rounds
               and rep_t.get("thinking_budget", {}).get("maxTokens") == toks
               and all(p.get("max_tokens") == toks for p in payloads[:rounds])
               and rep_t.get("max_tokens") == toks and rep_t.get("max_tool_rounds") == rounds
               and rep_t.get("round_count") == rounds and rep_t.get("max_rounds_reached") is True
               and len(hist_seen) == hist_n and hist_seen == [f"h{i}" for i in range(24 - hist_n, 24)],
               budget_results[key])
            if key == "ultra":
                ck(checks, "ultra_self_check_runs",
                   (rep_t.get("self_check") or {}).get("ran") is True
                   and (rep_t.get("self_check") or {}).get("kind") == "self_check"
                   and (rep_t.get("self_check") or {}).get("used") is True
                   and rep_t.get("reply") == "ultra checked reply"
                   and (payloads[-1].get("tools") is None)
                   and "Self check" in (payloads[-1]["messages"][-1].get("content") or ""),
                   rep_t.get("self_check"))
            if key == "bubba":
                ck(checks, "bubba_review_pass_runs",
                   rep_t.get("review_pass") is True
                   and (rep_t.get("self_check") or {}).get("kind") == "review_pass"
                   and rep_t.get("reply") == "bubba checked reply"
                   and "Review pass" in (payloads[-1]["messages"][-1].get("content") or ""),
                   rep_t.get("self_check"))

        # ---------- Bubba falls back to Ultra on a non-stack endpoint ----------
        svc.own_stack_ports = orig_ports
        FakeModel.calls = []
        FakeModel.script = ([{"tool_calls": [{"name": "list_files", "args": {}}]} for _ in range(10)]
                            + [{"content": "Ultra checked reply."}])
        st, rep_fb = c.post("/api/coding/chat", {"project_id": pid, "message": "Fallback test",
                                                  "model": "bubba-4b-coding", "tool": "auto",
                                                  "thinking": "bubba", "acceptance": "auto"})
        fb_note = rep_fb.get("thinking_note") or ""
        ck(checks, "bubba_falls_back_to_ultra",
           st == 200 and rep_fb.get("thinking_requested") == "bubba" and rep_fb.get("thinking_mode") == "ultra"
           and rep_fb.get("thinking_fallback") is False and len(FakeModel.calls) == 12
           and (rep_fb.get("thinking_budget") or {}).get("rounds") == 16
           and (rep_fb.get("thinking_budget") or {}).get("maxTokens") == 4096,
           {"mode": rep_fb.get("thinking_mode"), "calls": len(FakeModel.calls)})
        ck(checks, "bubba_fallback_note_plain_words",
           "Bubba" in fb_note and "ultra" in fb_note and "Model true top reasoning level: ultra" in fb_note
           and "Bubba extras ran on top" in fb_note and int(rep_fb.get("thinking_budget", {}).get("maxTokens", 0)) == 4096,
           fb_note)

        # ---------- memory stays on in every tier, with that tier's search width ----------
        mem_widths = {}
        for key in expected_tiers:
            svc.own_stack_ports = {model_port}
            tier = cw.thinking_tier(key)
            FakeMemory.calls = []
            FakeGraph.calls = []
            FakeModel.calls = []
            FakeModel.script = [{"tool_calls": [{"name": "memory_search", "args": {"query": "lunch"}}]},
                                {"content": "Memory answer."}]
            if tier.get("selfCheck") or tier.get("reviewPass"):
                FakeModel.script.append({"content": "Checked memory answer."})
            st, rep_m = c.post("/api/coding/chat", {"project_id": pid, "message": "Where is the lunch room?",
                                                    "model": "bubba-4b-coding", "tool": "memory",
                                                    "thinking": key, "acceptance": "auto"})
            mcall = next((x["body"] for x in FakeMemory.calls if x["path"] == "/tools/memory_search"), {})
            mem_widths[key] = {"k": mcall.get("k"), "candidate_k": mcall.get("candidate_k")}
            ck(checks, f"memory_on_tier_{key}",
               st == 200 and "memory_search" in (rep_m.get("tools_attached") or [])
               and bool(mcall) and mcall.get("k") == tier["memoryWidth"]
               and mcall.get("candidate_k") == min(50, tier["memoryWidth"] * 2)
               and rep_m.get("thinking_mode") == ("ultra" if key == "bubba" else key)
               and rep_m.get("thinking_requested") == key
               and len(((rep_m.get("reply_details") or {}).get("memory") or {}).get("items") or []) == 1,
               {"widths": mem_widths[key], "tools": rep_m.get("tools_attached")})

        # ---------- Ultra and Bubba turn on memory and graph search together ----------
        ul_t = cw.thinking_tier("ultra")
        FakeMemory.calls = []
        FakeGraph.calls = []
        FakeModel.calls = []
        FakeModel.script = [
            {"tool_calls": [{"name": "memory_search", "args": {"query": "lunch"}},
                            {"name": "graph_search", "args": {"query": "note"}}]},
            {"content": "Both searched."},
            {"content": "Both checked."},
        ]
        st, rep_uag = c.post("/api/coding/chat", {"project_id": pid, "message": "Search memory and graph",
                                                  "model": "bubba-4b-coding", "tool": "auto",
                                                  "thinking": "ultra", "acceptance": "auto"})
        gcall_u = next((x["body"] for x in FakeGraph.calls if x["path"] == "/tools/graph_search"), {})
        mcall_u = next((x["body"] for x in FakeMemory.calls if x["path"] == "/tools/memory_search"), {})
        ck(checks, "ultra_memory_and_graph_tools",
           st == 200 and rep_uag.get("tool_service") == "memory+graph"
           and "memory_search" in (rep_uag.get("tools_attached") or [])
           and "graph_search" in (rep_uag.get("tools_attached") or [])
           and mcall_u.get("k") == ul_t["memoryWidth"] and gcall_u.get("k") == ul_t["graphWidth"]
           and gcall_u.get("hops") == ul_t["graphHops"],
           {"tools": rep_uag.get("tools_attached"), "g": gcall_u, "m": mcall_u})
        b_t = cw.thinking_tier("bubba")
        FakeMemory.calls = []
        FakeGraph.calls = []
        FakeModel.calls = []
        FakeModel.script = [
            {"tool_calls": [{"name": "memory_search", "args": {"query": "lunch"}},
                            {"name": "graph_search", "args": {"query": "note"}}]},
            {"content": "Bubba searched both."},
            {"content": "Bubba review done."},
        ]
        st, rep_bag = c.post("/api/coding/chat", {"project_id": pid, "message": "Deep search",
                                                  "model": "bubba-4b-coding", "tool": "auto",
                                                  "thinking": "bubba", "acceptance": "auto"})
        gcall_b = next((x["body"] for x in FakeGraph.calls if x["path"] == "/tools/graph_search"), {})
        mcall_b = next((x["body"] for x in FakeMemory.calls if x["path"] == "/tools/memory_search"), {})
        ck(checks, "bubba_widest_memory_and_graph",
           st == 200 and rep_bag.get("thinking_requested") == "bubba"
           and rep_bag.get("thinking_mode") == "ultra"
           and rep_bag.get("reasoning_true_top") == "ultra"
           and len(rep_bag.get("reasoning_extras") or []) >= 4
           and rep_bag.get("tool_service") == "memory+graph"
           and mcall_b.get("k") == b_t["memoryWidth"]
           and gcall_b.get("k") == b_t["graphWidth"] and gcall_b.get("hops") == b_t["graphHops"]
           and b_t["memoryWidth"] > ul_t["memoryWidth"] and b_t["graphHops"] > ul_t["graphHops"]
           and rep_bag.get("reply") == "Bubba review done."
           and (rep_bag.get("self_check") or {}).get("kind") == "review_pass",
           {"m": mcall_b, "g": gcall_b, "reply": rep_bag.get("reply")})
        svc.own_stack_ports = orig_ports

        # ---------- pass 103b: coding history list, actions, picks and delete ----------
        FakeModel.calls = []
        FakeModel.script = [{"content": "History probe reply."}]
        st_hp, rep_hp = c.post("/api/coding/chat", {"project_id": pid, "message": "history list probe",
                                                    "model": "bubba-4b-coding", "tool": "none",
                                                    "thinking": "low", "acceptance": "auto", "history": []})
        h_cid = rep_hp.get("chat_id") or ""
        st_hl, hl, _h = c.req("GET", f"/api/coding/chats?id={pid}&limit=100")
        hl_rows = hl.get("chats") or []
        hl_row = next((x for x in hl_rows if x.get("chat_id") == h_cid), {})
        ck(checks, "history_list_has_saved_chat_and_picks",
           st_hp == 200 and bool(h_cid) and st_hl == 200 and hl.get("total") >= 2
           and hl_rows and any(x.get("chat_id") == h_cid for x in hl_rows)
           and hl_row.get("project_id") == pid
           and (hl_row.get("prefs") or {}).get("model") == "bubba-4b-coding"
           and (hl_row.get("prefs") or {}).get("reasoning") == "low"
           and (hl_row.get("prefs") or {}).get("tool") == "none",
           {"status": st_hp, "total": hl.get("total"), "row": hl_row})
        st_hpin, _hp = c.post("/api/chat/action", {"tab": "coding", "project_id": pid,
                                                  "chat_id": h_cid, "action": "pin"})
        hl_pin = c.req("GET", f"/api/coding/chats?id={pid}&limit=100")[1].get("chats") or []
        st_harch, _ha = c.post("/api/chat/action", {"tab": "coding", "project_id": pid,
                                                   "chat_id": h_cid, "action": "archive"})
        hl_no = c.req("GET", f"/api/coding/chats?id={pid}&limit=100")[1].get("chats") or []
        hl_arch = c.req("GET", f"/api/coding/chats?id={pid}&limit=100&archived=1")[1].get("chats") or []
        h_hi = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={h_cid}")[1]
        ck(checks, "history_pin_archive_and_history_kept",
           st_hpin == 200 and hl_pin and hl_pin[0].get("chat_id") == h_cid and hl_pin[0].get("pinned") is True
           and st_harch == 200 and not any(x.get("chat_id") == h_cid for x in hl_no)
           and any(x.get("chat_id") == h_cid for x in hl_arch)
           and len(h_hi.get("messages") or []) == 2,
           {"pin_first": hl_pin[0].get("chat_id") if hl_pin else None,
            "arch": [x.get("chat_id") for x in hl_arch], "msgs": len(h_hi.get("messages") or [])})
        st_hun, _hu = c.post("/api/chat/action", {"tab": "coding", "project_id": pid,
                                                  "chat_id": h_cid, "action": "unarchive"})
        st_hrn, hrn = c.post("/api/chat/rename", {"tab": "coding", "project_id": pid,
                                                  "chat_id": h_cid, "title": "History renamed"})
        hl_back = c.req("GET", f"/api/coding/chats?id={pid}&limit=100")[1].get("chats") or []
        ck(checks, "history_restore_and_rename",
           st_hun == 200 and st_hrn == 200 and hrn.get("title") == "History renamed"
           and any(x.get("chat_id") == h_cid and x.get("title") == "History renamed" for x in hl_back),
           {"cr": hrn})
        st_hd1, hd1 = c.post("/api/chat/delete", {"tab": "coding", "project_id": pid,
                                                  "chat_id": h_cid, "confirm": "delete"})
        st_hd2, _hd2 = c.post("/api/chat/delete", {"tab": "coding", "project_id": pid,
                                                   "chat_id": h_cid, "confirm": "DELETE"})
        h_hi2 = c.req("GET", f"/api/coding/chat/history?id={pid}&chat_id={h_cid}")[1]
        hl_gone = c.req("GET", f"/api/coding/chats?id={pid}&limit=100")[1].get("chats") or []
        ck(checks, "history_delete_refused_without_DELETE_and_erases",
           st_hd1 == 400 and "DELETE" in (hd1.get("error") or "") and st_hd2 == 200
           and len(h_hi2.get("messages") or []) == 0
           and not any(x.get("chat_id") == h_cid for x in hl_gone),
           {"bad": hd1, "status": st_hd2, "left": len(h_hi2.get("messages") or [])})

        # ---------- state remembers chat width ----------
        st_sw, st_w = c.post("/api/coding/state", {"id": pid, "chatWidth": 9999})
        st_sg, st_g, _h = c.req("GET", f"/api/coding/state?id={pid}")
        ck(checks, "state_chat_width_clamped",
           st_sw == 200 and st_g.get("chatWidth") == 640, st_g.get("chatWidth"))
        c.post("/api/coding/state", {"id": pid, "chatWidth": 50})
        ck(checks, "state_chat_width_min",
           c.req("GET", f"/api/coding/state?id={pid}")[1].get("chatWidth") == 280)

        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"CODING CHAT RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("CODING CHAT ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in (server, fake_server, graph_server, model_server):
            try:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
            except Exception:
                pass
        for folder in (PARENT, TEST_DIR):
            try:
                if folder.exists():
                    shutil.rmtree(folder, ignore_errors=True)
            except Exception:
                pass
        for folder in (TEST_PROJECTS, TEST_PROJECTS.parent):
            try:
                if folder.is_dir() and not any(folder.iterdir()):
                    folder.rmdir()
            except Exception:
                pass
        res["finished"] = now()
        res["pass"] = bool(res.get("checks")) and not res.get("error") and all(
            v is True for v in (res.get("checks") or {}).values())
        if not res["pass"] and not res.get("traceback"):
            res["failure_summary"] = sg.check_failure_summary(res)
        failed = not res.get("pass")
        res["exit_code"] = 0 if res.get("pass") else 1
        text = "\n".join(lines) + "\n"
        for path, body in ((OUT_TXT, text), (OUT_JSON, json.dumps(res, indent=2, ensure_ascii=False))):
            copy = sg.write_log(path, body, failed=failed)
            if copy:
                log("FAILED_RUN_LOG: " + str(copy))
        passed = sum(1 for v in (res.get("checks") or {}).values() if v is True)
        total = len(res.get("checks") or {})
        log(f"checks passed {passed}/{total}")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
