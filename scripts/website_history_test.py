#!/usr/bin/env python3
"""Pass 103b history lists, row actions, search and per-chat picks test.

Light test: real website handler in-process on a free temp port outside 8080-8089
with a temp data folder and fake memory / graph / J-Space / model servers.
Live services are never called. All temp files live under tmp/ or a temp project
folder under tmp/ and are removed at the end.

Checks:
  - grouping and order (Pinned, Today, Yesterday, Previous 7 days, Older) in Node
    and server order pinned first then newest;
  - paging at 50 with Show older for 02 Chat and 03 Coding;
  - rename save on the server, empty rename refused, client inline Enter/Esc markers;
  - pin moves a chat to the top and unpin moves it back;
  - archive hides a chat, keeps its messages, archived view lists it and restore brings it back;
  - delete refuses without DELETE and erases chat file, votes, change log, memory rows
    and mission records with DELETE;
  - search finds a match in the other tab (projects included) and returns a jump id;
  - per-chat composer picks (model, reasoning, tool, project) restore after reload and
    the last picks are remembered as the new-chat default;
  - a chat with a running turn cannot be deleted;
  - page and script markers: history lists, "..." menu, delete dialog, Ctrl+K/Ctrl+N,
    two-level coding list, no inline script or handler, data folder never served.

Writes logs/pass103b-website-history-test.txt and .json.
"""
import datetime
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
SITE = bp.WEBSITE
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass103b-website-history-test.txt"
OUT_JSON = LOGS / "pass103b-website-history-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_website_history_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_PROJECTS = TEST_DIR / "test-projects"
PARENT = TEST_PROJECTS / RUN_ID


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


def iso_at(delta_days=0, delta_min=0):
    d = datetime.datetime.now() - datetime.timedelta(days=delta_days, minutes=delta_min)
    return d.strftime("%Y-%m-%dT%H:%M:%S")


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


class FakeMemory(http.server.BaseHTTPRequestHandler):
    sessions = {}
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
            tools = []
            for name in ("memory_search", "memory_save", "memory_delete_session"):
                tools.append({"type": "function",
                              "function": {"name": name, "description": "memory tool " + name,
                                           "parameters": {"type": "object", "properties": {}}}})
            self._send(200, {"ok": True, "tools": tools})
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
            self._send(200, {"ok": True, "results": [{"fact_id": 1, "text": "saved fact", "rank": 1,
                                                       "score": 0.9}]})
        elif path == "/tools/memory_save":
            session = str(body.get("session") or "default")
            facts = body.get("facts") if isinstance(body.get("facts"), list) else [body.get("text") or ""]
            type(self).sessions.setdefault(session, []).extend([str(x) for x in facts])
            self._send(200, {"ok": True, "fact_ids": [1], "facts": [], "session": session})
        elif path == "/tools/memory_delete_session":
            session = str(body.get("session") or "")
            rows = type(self).sessions.pop(session, [])
            self._send(200, {"ok": True, "deleted": True, "session": session,
                             "facts_deleted": len(rows), "chunks_deleted": len(rows)})
        else:
            self._send(404, {"ok": False, "error": "not found"})


class FakeService(http.server.BaseHTTPRequestHandler):
    role = "graph"
    tool_name = "graph_search"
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
                {"type": "function", "function": {"name": self.tool_name,
                                                  "description": self.role + " tool",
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
        type(self).calls.append({"role": self.role, "path": path, "body": body})
        if path == "/tools/" + self.tool_name:
            if self.role == "graph":
                self._send(200, {"ok": True, "notes": [], "paths": [], "context": ""})
            else:
                self._send(200, {"ok": True, "results": []})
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
            self._send(200, {"object": "list", "data": [{"id": "bubba-4b"}, {"id": "bubba-4b-coding"}]})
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
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)
    return bool(cond)


def write_chat_file(folder, filename, recs):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    with open(path, "w", encoding="utf-8") as f:
        for rec in recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return path


def chat_records(cid, text, reply, when, mid_prefix=None):
    pre = mid_prefix or cid
    return [
        {"type": "message", "role": "user", "chat_id": cid, "message_id": f"u-{pre}",
         "created": when, "content": text, "model_requested": "auto", "tool_requested": "auto"},
        {"type": "message", "role": "assistant", "chat_id": cid, "message_id": f"m-{pre}",
         "created": when, "reply": reply, "model": "bubba-4b", "model_requested": "auto"},
    ]


def run_node_grouping_harness(app_js_path, tmp_dir):
    node = shutil.which("node")
    if not node:
        return None, "node not found"
    harness = tmp_dir / "group_harness.js"
    harness.write_text(r'''
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('function histGroupChats');
const b = src.indexOf('function histTimeText');
if (a < 0 || b < 0 || b <= a) { console.error('histGroupChats helpers missing'); process.exit(2); }
const ctx = { Date: Date };
vm.createContext(ctx);
vm.runInContext(src.slice(a, b), ctx);
function iso(d) {
  const p = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}
const now = new Date();
// Clock-safe at any hour: same local calendar day, never a wall-clock subtraction that can cross midnight.
const dayAt = (daysBack, hour) => new Date(now.getFullYear(), now.getMonth(), now.getDate() - daysBack, hour, 0, 0);
const today = new Date(now.getTime());
const yesterday = dayAt(1, 12);
const week = dayAt(3, 12);
const older = dayAt(30, 12);
const chats = [
  {chat_id:'pinned-old', pinned:true, updated: iso(older)},
  {chat_id:'today', pinned:false, updated: iso(today)},
  {chat_id:'yesterday', pinned:false, updated: iso(yesterday)},
  {chat_id:'week', pinned:false, updated: iso(week)},
  {chat_id:'older', pinned:false, updated: iso(older)}
];
const buckets = ctx.histGroupChats(chats);
const keys = Object.keys(buckets);
const out = {};
out.keys_order = keys.join(',') === 'Pinned,Today,Yesterday,Previous 7 days,Older';
out.pinned_first = buckets['Pinned'].length === 1 && buckets['Pinned'][0].chat_id === 'pinned-old';
out.today = buckets['Today'].map(c => c.chat_id).join(',') === 'today';
out.yesterday = buckets['Yesterday'].map(c => c.chat_id).join(',') === 'yesterday';
out.week = buckets['Previous 7 days'].map(c => c.chat_id).join(',') === 'week';
out.older = buckets['Older'].map(c => c.chat_id).join(',') === 'older';
out.pinned_not_duplicated = !buckets['Older'].some(c => c.chat_id === 'pinned-old');
console.log(JSON.stringify(out));
''', encoding="utf-8")
    proc = subprocess.run([node, str(harness), str(app_js_path)], capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        return None, proc.stderr[-400:]
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1]), ""
    except Exception as e:
        return None, str(e)


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    servers = []
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    server = None

    log(f"=== Pass 103b website history test started {res['started']} ===")
    try:
        for stale in (TEST_DIR, PARENT):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        PARENT.mkdir(parents=True, exist_ok=True)
        FakeMemory.sessions = {}
        FakeMemory.calls = []
        FakeModel.script = []
        FakeModel.calls = []

        # Static page and script markers.
        html = (SITE / "index.html").read_text(encoding="utf-8")
        app_js = (SITE / "app.js").read_text(encoding="utf-8")
        css = (SITE / "styles.css").read_text(encoding="utf-8")
        low_html = html.lower()
        ck(checks, "page_history_markers",
           all(x in html for x in ('id="chat-hist"', 'id="chat-hist-new"', 'id="chat-hist-search"',
                                   'id="chat-hist-list"', 'id="chat-hist-more"', 'id="chat-hist-arch-toggle"',
                                   'id="cw-hist"', 'id="cw-hist-projects"', 'id="cw-hist-search"',
                                   'id="cw-hist-list"', 'id="cw-hist-more"', 'id="cw-hist-arch-toggle"',
                                   'id="hist-delete-dialog"', 'id="hist-delete-input"', 'id="hist-delete-ok"',
                                   'Search all chats', 'Show older', 'Type DELETE to confirm')))
        ck(checks, "app_js_history_markers",
           all(x in app_js for x in ("histGroupChats", "Pinned", "Today", "Yesterday", "Previous 7 days",
                                     "Older", "histStartRename", "histAction", "openHistDelete",
                                     "confirmHistDelete", "histSearch", "histJumpToResult", "jumpToMessage",
                                     "data-message-id", "/api/chat/list", "/api/chat/action",
                                     "/api/chat/delete", "/api/chat/delete-info", "/api/chat/search",
                                     "/api/chat/prefs", "/api/coding/chats", "loadChatHist", "loadCwHist",
                                     "histGlobalKeys", "savePrefs", "renderCwHistProjects")))
        ck(checks, "inline_rename_enter_escape_markers",
           "ev.key === 'Enter'" in app_js and "ev.key === 'Escape'" in app_js
           and "finish(true)" in app_js and "finish(false)" in app_js)
        ck(checks, "keyboard_ctrl_k_ctrl_n_markers",
           "k === 'k'" in app_js and "k === 'n'" in app_js
           and "chat-hist-search" in app_js and "cw-hist-search" in app_js
           and "cwNewCodingChat()" in app_js and "startNewChat()" in app_js)
        ck(checks, "css_history_rules",
           ".hist-panel" in css and ".hist-row" in css and ".hist-menu" in css
           and ".hist-hit" in css and ".hist-delete-report" in css)
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in low_html
           and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html))

        # Fake services.
        mem_port = pick_port()
        mem_srv = sg.LocalHTTPServer(("127.0.0.1", mem_port), FakeMemory)
        threading.Thread(target=mem_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(mem_srv)
        ports = {"memory": mem_port}
        for role, tool in (("graph", "graph_search"), ("jspace", "jspace_search")):
            handler = type("H_" + role, (FakeService,), {"role": role, "tool_name": tool, "calls": []})
            port = pick_port()
            srv = sg.LocalHTTPServer(("127.0.0.1", port), handler)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
            servers.append(srv)
            ports[role] = port
        model_port = pick_port()
        model_srv = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=model_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(model_srv)

        port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        def make_service():
            svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                     log_file=TEST_DIR / "website.log",
                                     request_log=TEST_DIR / "requests.jsonl",
                                     pid_file=TEST_DIR / "pids.json",
                                     children_file=TEST_DIR / "children.json",
                                     site_kill_log=TEST_DIR / "kill.log")
            svc.upstreams["memory"] = f"http://127.0.0.1:{ports['memory']}"
            svc.upstreams["graph"] = f"http://127.0.0.1:{ports['graph']}"
            svc.upstreams["jspace"] = f"http://127.0.0.1:{ports['jspace']}"
            svc.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
            return svc

        svc = make_service()
        live_svc = svc
        handler = type("SiteH", (web.make_handler(svc),), {})
        server = sg.LocalHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        c = Client(port)
        log(f"temp site port {port}, fake model {model_port}, fake memory {ports['memory']}")

        # ---------- grouping logic in Node ----------
        node_res, node_err = run_node_grouping_harness(SITE / "app.js", TEST_DIR)
        res["node"] = node_res
        expected = ["keys_order", "pinned_first", "today", "yesterday", "week", "older",
                    "pinned_not_duplicated"]
        ck(checks, "node_grouping_order",
           isinstance(node_res, dict) and all(node_res.get(k) is True for k in expected),
           {"err": node_err, "got": node_res})
        for k in expected:
            ck(checks, "grouping_" + k, isinstance(node_res, dict) and node_res.get(k) is True,
               {"err": node_err, "got": node_res})

        # ---------- seed 55 saved 02 chats for paging and order ----------
        chat_dir = TEST_DATA / "chat"
        seeded = []
        pin_cid = "chat-seed-54"
        for i in range(55):
            cid = f"chat-seed-{i:02d}"
            if i < 20:
                when = iso_at(delta_days=0, delta_min=i)
            elif i < 35:
                when = iso_at(delta_days=1, delta_min=i - 20)
            elif i < 45:
                when = iso_at(delta_days=3, delta_min=i - 35)
            else:
                when = iso_at(delta_days=30, delta_min=i - 45)
            recs = chat_records(cid, f"Seed chat number {i}", f"Seed reply number {i}", when)
            if cid == pin_cid:
                recs.append({"type": "pinned", "created": when})
            write_chat_file(chat_dir, f"{cid}.jsonl", recs)
            seeded.append(cid)
        st, page1, _h = c.req("GET", "/api/chat/list?limit=50&offset=0")
        chats1 = page1.get("chats") or []
        ck(checks, "chat_page_first_50",
           st == 200 and len(chats1) == 50 and page1.get("total") == 55
           and page1.get("has_more") is True and page1.get("next_offset") == 50,
           {"status": st, "len": len(chats1), "total": page1.get("total"), "has_more": page1.get("has_more")})
        ck(checks, "chat_pinned_first",
           chats1 and chats1[0].get("chat_id") == pin_cid and chats1[0].get("pinned") is True,
           {"first": chats1[0].get("chat_id") if chats1 else None})
        non_pinned = [x for x in chats1 if not x.get("pinned")]
        ck(checks, "chat_order_newest_first",
           all(non_pinned[i].get("updated") >= non_pinned[i + 1].get("updated")
               for i in range(len(non_pinned) - 1)),
           [x.get("updated") for x in non_pinned[:5]])
        st2, page2, _h = c.req("GET", "/api/chat/list?limit=50&offset=50")
        chats2 = page2.get("chats") or []
        combined = [x.get("chat_id") for x in chats1 + chats2]
        ck(checks, "chat_page_show_older_rest",
           st2 == 200 and len(chats2) == 5 and page2.get("has_more") is False
           and page2.get("total") == 55 and len(set(combined)) == 55,
           {"len2": len(chats2), "has_more": page2.get("has_more"), "unique": len(set(combined))})

        # ---------- rename save and client cancel markers ----------
        st_rn, rn = c.post("/api/chat/rename", {"tab": "chat", "chat_id": pin_cid, "title": "Renamed chat"})
        hist_rn = c.req("GET", f"/api/chat/history?chat_id={pin_cid}")[1]
        st_rn_bad, rn_bad = c.post("/api/chat/rename", {"tab": "chat", "chat_id": pin_cid, "title": "   "})
        hist_after_bad = c.req("GET", f"/api/chat/history?chat_id={pin_cid}")[1]
        ck(checks, "rename_saved_and_empty_refused",
           st_rn == 200 and rn.get("title") == "Renamed chat"
           and hist_rn.get("title") == "Renamed chat"
           and st_rn_bad == 400 and hist_after_bad.get("title") == "Renamed chat",
           {"status": st_rn, "title": hist_rn.get("title"), "bad": st_rn_bad})
        ck(checks, "rename_cancel_is_client_side_no_request",
           "finish(false)" in app_js and "histReload(tab)" in app_js
           and "ev.key === 'Escape'" in app_js)

        # ---------- pin moves to top, unpin moves back ----------
        oldest_np = min((x for x in chats1 + chats2 if not x.get("pinned")),
                        key=lambda x: x.get("updated"))
        old_cid = oldest_np["chat_id"]
        st_p, _r = c.post("/api/chat/action", {"tab": "chat", "chat_id": old_cid, "action": "pin"})
        top = c.req("GET", "/api/chat/list?limit=50&offset=0")[1].get("chats") or []
        st_u, _r = c.post("/api/chat/action", {"tab": "chat", "chat_id": old_cid, "action": "unpin"})
        top2 = c.req("GET", "/api/chat/list?limit=100&offset=0")[1].get("chats") or []
        ck(checks, "pin_moves_chat_to_top",
           st_p == 200 and top and top[0].get("chat_id") == old_cid and top[0].get("pinned") is True,
           {"first": top[0].get("chat_id") if top else None, "wanted": old_cid})
        ck(checks, "unpin_moves_chat_back",
           st_u == 200 and top2 and top2[0].get("chat_id") != old_cid
           and next((x for x in top2 if x.get("chat_id") == old_cid), {}).get("pinned") is False,
           {"first": top2[0].get("chat_id") if top2 else None})

        # ---------- archive hides, keeps messages, archived view restores ----------
        arch_cid = "chat-seed-00"
        before_hist = c.req("GET", f"/api/chat/history?chat_id={arch_cid}")[1]
        msgs_before = len(before_hist.get("messages") or [])
        st_ar, _r = c.post("/api/chat/action", {"tab": "chat", "chat_id": arch_cid, "action": "archive"})
        ids_now = [x["chat_id"] for x in (c.req("GET", "/api/chat/list?limit=100")[1].get("chats") or [])]
        arch_view = c.req("GET", "/api/chat/list?limit=100&archived=1")[1].get("chats") or []
        hist_arch = c.req("GET", f"/api/chat/history?chat_id={arch_cid}")[1]
        ck(checks, "archive_hides_from_list_keeps_messages",
           st_ar == 200 and arch_cid not in ids_now
           and any(x.get("chat_id") == arch_cid for x in arch_view)
           and len(hist_arch.get("messages") or []) == msgs_before and msgs_before == 2,
           {"hidden": arch_cid not in ids_now, "archived": len(arch_view),
            "messages": len(hist_arch.get("messages") or [])})
        st_un, _r = c.post("/api/chat/action", {"tab": "chat", "chat_id": arch_cid, "action": "unarchive"})
        ids_back = [x["chat_id"] for x in (c.req("GET", "/api/chat/list?limit=100")[1].get("chats") or [])]
        hist_back = c.req("GET", f"/api/chat/history?chat_id={arch_cid}")[1]
        ck(checks, "restore_brings_chat_back_with_messages",
           st_un == 200 and arch_cid in ids_back
           and len(hist_back.get("messages") or []) == msgs_before
           and not any(x.get("chat_id") == arch_cid
                       for x in (c.req("GET", "/api/chat/list?limit=100&archived=1")[1].get("chats") or [])),
           {"back": arch_cid in ids_back, "messages": len(hist_back.get("messages") or [])})

        # ---------- delete refuse without DELETE and erase with DELETE (02 Chat) ----------
        del_cid = "chat-delete-me"
        del_recs = chat_records(del_cid, "Delete this chat alpha", "Answer alpha", iso_at(delta_min=1),
                                mid_prefix="del")
        write_chat_file(chat_dir, f"{del_cid}.jsonl", del_recs)
        FakeMemory.sessions[f"chat:{del_cid}"] = ["memory row one", "memory row two"]
        st_v, _v = c.post("/api/chat/vote", {"tab": "chat", "chat_id": del_cid,
                                            "message_id": "m-del", "value": "good"})
        st_di, del_info, _h = c.req("GET", f"/api/chat/delete-info?tab=chat&chat_id={del_cid}")
        st_ref1, ref1 = c.post("/api/chat/delete", {"tab": "chat", "chat_id": del_cid, "confirm": "delete"})
        st_ref2, ref2 = c.post("/api/chat/delete", {"tab": "chat", "chat_id": del_cid})
        still_there = (chat_dir / f"{del_cid}.jsonl").is_file()
        st_del, del_res = c.post("/api/chat/delete", {"tab": "chat", "chat_id": del_cid, "confirm": "DELETE"})
        votes_after = (TEST_DATA / "votes" / "votes.jsonl").read_text(encoding="utf-8") \
            if (TEST_DATA / "votes" / "votes.jsonl").is_file() else ""
        ck(checks, "delete_refused_without_DELETE",
           st_ref1 == 400 and "DELETE" in (ref1.get("error") or "")
           and st_ref2 == 400 and still_there
           and st_di == 200 and del_info.get("votes") == 1 and del_info.get("messages") == 2
           and f"chat:{del_cid}" in (del_info.get("memory_sessions") or []),
           {"ref1": ref1, "ref2": ref2, "info": del_info})
        ck(checks, "delete_erases_file_votes_memory",
           st_del == 200 and not (chat_dir / f"{del_cid}.jsonl").exists()
           and del_cid not in votes_after
           and f"chat:{del_cid}" not in FakeMemory.sessions
           and (del_res.get("erased") or {}).get("votes") == 1
           and ((del_res.get("erased") or {}).get("memory") or [{}])[0].get("ok") is True,
           {"status": st_del, "res": del_res, "memory_left": list(FakeMemory.sessions.keys())})

        # ---------- 03 Coding: project, two-level list, paging, actions ----------
        st_pc1, proj1 = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "histone"})
        pid1 = (proj1.get("project") or {}).get("id") or ""
        st_pc2, proj2 = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "histtwo"})
        pid2 = (proj2.get("project") or {}).get("id") or ""
        ck(checks, "coding_projects_created", st_pc1 == 200 and st_pc2 == 200 and bool(pid1) and bool(pid2),
           {"p1": pid1, "p2": pid2})
        coding_chat_dir = TEST_DATA / "coding" / "chat"
        p2_recs = []
        p2_pin = "cchat-54"
        for i in range(55):
            cid = f"cchat-{i:02d}"
            when = iso_at(delta_days=0 if i < 20 else 2, delta_min=i)
            p2_recs.extend(chat_records(cid, f"Coding seed chat {i}", f"Coding reply {i}", when))
            if cid == p2_pin:
                p2_recs.append({"type": "pinned", "created": when, "chat_id": cid})
        write_chat_file(coding_chat_dir, f"{pid2}.jsonl", p2_recs)
        st_cl1, cl1, _h = c.req("GET", f"/api/coding/chats?id={pid2}&limit=50&offset=0")
        cl1_rows = cl1.get("chats") or []
        st_cl2, cl2, _h = c.req("GET", f"/api/coding/chats?id={pid2}&limit=50&offset=50")
        cl2_rows = cl2.get("chats") or []
        ck(checks, "coding_page_first_50_pinned_first",
           st_cl1 == 200 and len(cl1_rows) == 50 and cl1.get("total") == 55
           and cl1.get("has_more") is True and cl1_rows
           and cl1_rows[0].get("chat_id") == p2_pin and cl1_rows[0].get("pinned") is True
           and cl1_rows[0].get("project_id") == pid2,
           {"len": len(cl1_rows), "total": cl1.get("total"),
            "first": cl1_rows[0].get("chat_id") if cl1_rows else None})
        ck(checks, "coding_page_show_older_rest",
           st_cl2 == 200 and len(cl2_rows) == 5 and cl2.get("has_more") is False
           and len(set([x["chat_id"] for x in cl1_rows + cl2_rows])) == 55,
           {"len2": len(cl2_rows), "has_more": cl2.get("has_more")})
        # coding rename, pin, archive, restore
        c_hit = "cchat-00"
        c.post("/api/chat/action", {"tab": "coding", "project_id": pid2, "chat_id": p2_pin,
                                    "action": "unpin"})
        st_cr, cr = c.post("/api/chat/rename", {"tab": "coding", "project_id": pid2, "chat_id": c_hit,
                                               "title": "Coding renamed"})
        st_ca, _a = c.post("/api/chat/action", {"tab": "coding", "project_id": pid2, "chat_id": "cchat-01",
                                               "action": "archive"})
        st_cp, _p = c.post("/api/chat/action", {"tab": "coding", "project_id": pid2, "chat_id": "cchat-02",
                                               "action": "pin"})
        cl_now = c.req("GET", f"/api/coding/chats?id={pid2}&limit=100")[1].get("chats") or []
        cl_arch = c.req("GET", f"/api/coding/chats?id={pid2}&limit=100&archived=1")[1].get("chats") or []
        st_cu, _u = c.post("/api/chat/action", {"tab": "coding", "project_id": pid2, "chat_id": "cchat-01",
                                               "action": "unarchive"})
        cl_back = c.req("GET", f"/api/coding/chats?id={pid2}&limit=100")[1].get("chats") or []
        ck(checks, "coding_rename_pin_archive_restore",
           st_cr == 200 and cr.get("title") == "Coding renamed"
           and any(x.get("chat_id") == c_hit and x.get("title") == "Coding renamed" for x in cl_now)
           and a_ok(cl_now, cl_arch, cl_back, st_cp),
           {"cr": cr, "arch_ids": [x.get("chat_id") for x in cl_arch]})

        # ---------- 03 Coding: search across tabs, picks, delete with changes/memory/missions ----------
        FakeMemory.calls = []
        FakeModel.script = [
            {"tool_calls": [{"name": "write_file", "args": {"path": "note.txt", "content": "hello from model\n"}}]},
            {"content": "Wrote the note for the wombat trail."},
        ]
        st_cc, rep_cc = c.post("/api/coding/chat", {
            "project_id": pid1, "message": "Please handle the wombat trail file",
            "model": "bubba-4b-coding", "tool": "auto", "thinking": "high",
            "acceptance": "auto", "history": []})
        cid_del = rep_cc.get("chat_id") or ""
        mid_del = rep_cc.get("message_id") or ""
        changes_before = (c.req("GET", f"/api/coding/changes?id={pid1}")[1].get("changes") or [])
        my_changes = [x for x in changes_before if x.get("chat_id") == cid_del]
        ck(checks, "coding_chat_and_change_saved",
           st_cc == 200 and bool(cid_del) and len(my_changes) >= 1 and my_changes[0].get("path") == "note.txt",
           {"status": st_cc, "chat": cid_del, "changes": len(my_changes)})
        st_cv, _cv = c.post("/api/chat/vote", {"tab": "coding", "project_id": pid1, "chat_id": cid_del,
                                              "message_id": mid_del, "value": "good"})
        mem_session = f"project:{pid1}:chat:{cid_del}"
        FakeMemory.sessions[mem_session] = ["coding memory row"]
        (TEST_DATA / "coding" / "missions" / pid1).mkdir(parents=True, exist_ok=True)
        mission_rec = {"id": "m-drop", "project_id": pid1, "chat_id": cid_del, "status": "done",
                       "goal": "g", "plan": [], "created": iso_at(), "updated": iso_at()}
        mission_path = TEST_DATA / "coding" / "missions" / pid1 / "m-drop.json"
        mission_events = TEST_DATA / "coding" / "missions" / pid1 / "m-drop.events.jsonl"
        mission_cp = TEST_DATA / "coding" / "missions" / pid1 / "m-drop.checkpoint.json"
        mission_path.write_text(json.dumps(mission_rec), encoding="utf-8")
        mission_events.write_text("{\"event\":\"created\"}\n", encoding="utf-8")
        mission_cp.write_text("{}", encoding="utf-8")
        FakeMemory.calls = []
        st_cdi, cdi, _h = c.req("GET", f"/api/chat/delete-info?tab=coding&chat_id={cid_del}&project_id={pid1}")
        ck(checks, "coding_delete_info_reports_all",
           st_cdi == 200 and cdi.get("messages") == 2 and cdi.get("votes") == 1
           and cdi.get("changes") == len(my_changes) and cdi.get("missions") == 1
           and mem_session in (cdi.get("memory_sessions") or []),
           cdi)
        st_cdel, cdel = c.post("/api/chat/delete", {"tab": "coding", "project_id": pid1,
                                                   "chat_id": cid_del, "confirm": "DELETE"})
        st_ch_after, ch_after, _h = c.req("GET", f"/api/coding/chat/history?id={pid1}&chat_id={cid_del}")
        changes_after = (c.req("GET", f"/api/coding/changes?id={pid1}")[1].get("changes") or [])
        votes_after2 = (TEST_DATA / "votes" / "votes.jsonl").read_text(encoding="utf-8") \
            if (TEST_DATA / "votes" / "votes.jsonl").is_file() else ""
        del_calls = [x for x in FakeMemory.calls if x.get("path") == "/tools/memory_delete_session"]
        ck(checks, "coding_delete_erases_file_votes_changes_memory_missions",
           st_cdel == 200 and not (coding_chat_dir / f"{pid1}.jsonl").exists()
           and len(ch_after.get("messages") or []) == 0
           and not any(x.get("chat_id") == cid_del for x in changes_after)
           and cid_del not in votes_after2
           and mem_session not in FakeMemory.sessions
           and any((x.get("body") or {}).get("session") == mem_session for x in del_calls)
           and not mission_path.exists() and not mission_events.exists() and not mission_cp.exists(),
           {"status": st_cdel, "res": cdel, "changes_left": len(changes_after),
            "mem_calls": del_calls, "mission_exists": mission_path.exists()})

        # Search across tabs including an archived 02 chat.
        seed_search_word = "quokka"
        write_chat_file(chat_dir, "chat-search-one.jsonl", chat_records(
            "chat-search-one", "Tell me about the rare QUOKKA today", "No animal in this reply",
            iso_at(delta_min=2), mid_prefix="srch"))
        write_chat_file(chat_dir, "chat-search-arch.jsonl", chat_records(
            "chat-search-arch", "Archived narwhal note", "Reply about nothing",
            iso_at(delta_min=2), mid_prefix="srcharch"))
        c.post("/api/chat/action", {"tab": "chat", "chat_id": "chat-search-arch", "action": "archive"})
        write_chat_file(coding_chat_dir, f"{pid1}.jsonl", chat_records(
            "cchat-search", "Find the Wombat trail in this project", "Wombat reply with a marker",
            iso_at(delta_min=1), mid_prefix="csrch"))
        st_s1, sr1, _h = c.req("GET", f"/api/chat/search?q={seed_search_word.upper()}")
        rs1 = sr1.get("results") or []
        st_s2, sr2, _h = c.req("GET", "/api/chat/search?q=wombat")
        rs2 = sr2.get("results") or []
        st_s3, sr3, _h = c.req("GET", "/api/chat/search?q=narwhal")
        rs3 = sr3.get("results") or []
        st_sbad, sbad, _h = c.req("GET", "/api/chat/search?q=q")
        chat_hit = next((x for x in rs1 if x.get("tab") == "chat" and x.get("chat_id") == "chat-search-one"), None)
        coding_hit = next((x for x in rs2 if x.get("tab") == "coding" and x.get("chat_id") == "cchat-search"), None)
        ck(checks, "search_finds_match_in_both_tabs_case_insensitive",
           st_s1 == 200 and chat_hit is not None
           and "QUOKKA" in (chat_hit.get("excerpt") or "")
           and chat_hit.get("message_id") == "u-srch"
           and st_s2 == 200 and coding_hit is not None and coding_hit.get("project_id") == pid1
           and "wombat" in (coding_hit.get("excerpt") or "").lower()
           and coding_hit.get("message_id") == "u-csrch",
           {"s1": sr1.get("total"), "s2": [x.get("chat_id") for x in rs2], "coding": coding_hit})
        ck(checks, "search_includes_archived_and_needs_two_chars",
           st_s3 == 200 and any(x.get("chat_id") == "chat-search-arch" for x in rs3)
           and st_sbad == 400 and "2 characters" in (sbad.get("error") or ""),
           {"arch": [x.get("chat_id") for x in rs3], "bad": sbad})
        # Jump ids exist in the saved chat history.
        hist_j1 = c.req("GET", "/api/chat/history?chat_id=chat-search-one")[1]
        hist_j2 = c.req("GET", f"/api/coding/chat/history?id={pid1}&chat_id=cchat-search")[1]
        ck(checks, "search_jump_message_id_present_in_history",
           any(m.get("message_id") == "u-srch" for m in (hist_j1.get("messages") or []))
           and any(m.get("message_id") == "cchat-search" or m.get("message_id") == "u-csrch"
                   for m in (hist_j2.get("messages") or [])),
           {"h1": [m.get("message_id") for m in (hist_j1.get("messages") or [])]})

        # ---------- per-chat composer picks restored after reload ----------
        FakeModel.script = [{"content": "Picks answer one."}]
        st_p1, rp1 = c.post("/api/chat", {"message": "Picks chat one", "model": "bubba-4b",
                                          "reasoning": "high", "tool": "memory",
                                          "project_id": pid1, "history": []})
        cid_p1 = rp1.get("chat_id") or ""
        FakeModel.script = [{"content": "Picks answer two."}]
        st_p2, rp2 = c.post("/api/chat", {"message": "Picks chat two", "model": "auto",
                                          "reasoning": "low", "tool": "none", "history": []})
        cid_p2 = rp2.get("chat_id") or ""
        hp1 = c.req("GET", f"/api/chat/history?chat_id={cid_p1}")[1]
        hp2 = c.req("GET", f"/api/chat/history?chat_id={cid_p2}")[1]
        dp = c.req("GET", "/api/chat/prefs?tab=chat")[1]
        ck(checks, "chat_picks_saved_per_chat",
           st_p1 == 200 and st_p2 == 200
           and (hp1.get("prefs") or {}).get("model") == "bubba-4b"
           and (hp1.get("prefs") or {}).get("reasoning") == "high"
           and (hp1.get("prefs") or {}).get("tool") == "memory"
           and (hp1.get("prefs") or {}).get("project_id") == pid1
           and (hp2.get("prefs") or {}).get("model") == "auto"
           and (hp2.get("prefs") or {}).get("reasoning") == "low"
           and (hp2.get("prefs") or {}).get("tool") == "none",
           {"p1": hp1.get("prefs"), "p2": hp2.get("prefs")})
        ck(checks, "last_picks_are_new_chat_default",
           (dp.get("defaults") or {}).get("model") == "auto"
           and (dp.get("defaults") or {}).get("reasoning") == "low"
           and (dp.get("defaults") or {}).get("tool") == "none",
           dp)
        st_q, qp = c.post("/api/chat/prefs", {"tab": "chat", "model": "bubba-9b",
                                             "reasoning": "ultra", "tool": "all",
                                             "project_id": pid1})
        dq = c.req("GET", "/api/chat/prefs?tab=chat")[1].get("defaults") or {}
        ck(checks, "default_picks_update_without_chat_id",
           st_q == 200 and qp.get("chat_id") is None and dq.get("model") == "bubba-9b"
           and dq.get("reasoning") == "ultra" and dq.get("tool") == "all",
           {"dq": dq, "qp": qp})
        # Fresh service instance (page reload / server restart) reads the same picks.
        svc2 = make_service()
        hp1b = svc2.get_chat(cid_p1)
        hp2b = svc2.get_chat(cid_p2)
        dpb = svc2.get_chat_prefs("chat")
        ck(checks, "chat_picks_restored_after_reload",
           (hp1b.get("prefs") or {}).get("reasoning") == "high"
           and (hp1b.get("prefs") or {}).get("project_id") == pid1
           and (hp2b.get("prefs") or {}).get("tool") == "none"
           and (dpb.get("defaults") or {}).get("model") == "bubba-9b",
           {"p1": hp1b.get("prefs"), "defaults": dpb.get("defaults")})
        # coding picks
        FakeModel.script = [{"content": "Coding picks answer."}]
        st_cpks, rcp = c.post("/api/coding/chat", {
            "project_id": pid1, "message": "Remember coding picks", "model": "bubba-4b-coding",
            "tool": "memory", "thinking": "ultra", "acceptance": "ask_once", "history": []})
        cid_cp = rcp.get("chat_id") or ""
        hcp = c.req("GET", f"/api/coding/chat/history?id={pid1}&chat_id={cid_cp}")[1]
        cdp = c.req("GET", "/api/chat/prefs?tab=coding")[1].get("defaults") or {}
        svc3 = make_service()
        hcp2 = svc3.get_coding_chat(pid1, cid_cp)
        ckp = svc3.get_chat_prefs("coding").get("defaults") or {}
        ck(checks, "coding_picks_saved_and_restored_after_reload",
           st_cpks == 200 and (hcp.get("prefs") or {}).get("model") == "bubba-4b-coding"
           and (hcp.get("prefs") or {}).get("reasoning") == "ultra"
           and (hcp.get("prefs") or {}).get("tool") == "memory"
           and (hcp.get("prefs") or {}).get("acceptance") == "ask_once"
           and cdp.get("reasoning") == "ultra" and cdp.get("acceptance") == "ask_once"
           and (hcp2.get("prefs") or {}).get("reasoning") == "ultra"
           and ckp.get("model") == "bubba-4b-coding",
           {"prefs": hcp.get("prefs"), "defaults": cdp, "reload": hcp2.get("prefs")})

        # ---------- running chat cannot be deleted ----------
        run_cid = "chat-running"
        write_chat_file(chat_dir, f"{run_cid}.jsonl", chat_records(
            run_cid, "Running turn", "Still working", iso_at(delta_min=1), mid_prefix="run"))
        turn_key = live_svc._turn_key("chat", None, run_cid)
        live_svc._begin_turn(turn_key)
        st_di2, dinfo, _h = c.req("GET", f"/api/chat/delete-info?tab=chat&chat_id={run_cid}")
        st_run, run_res = c.post("/api/chat/delete", {"tab": "chat", "chat_id": run_cid, "confirm": "DELETE"})
        live_svc._end_turn(turn_key)
        file_still = (chat_dir / f"{run_cid}.jsonl").is_file()
        st_after, after_res = c.post("/api/chat/delete", {"tab": "chat", "chat_id": run_cid, "confirm": "DELETE"})
        ck(checks, "running_chat_delete_refused_until_turn_ends",
           st_di2 == 200 and dinfo.get("running") is True
           and st_run == 400 and "running" in (run_res.get("error") or "").lower() and file_still
           and st_after == 200 and not (chat_dir / f"{run_cid}.jsonl").exists(),
           {"info": dinfo, "run": run_res, "after": st_after, "after_res": after_res})
        # running coding chat guard
        cid_run_c = "cchat-running"
        write_chat_file(coding_chat_dir, f"{pid1}.jsonl", chat_records(
            cid_run_c, "Coding running turn", "Still working", iso_at(delta_min=1), mid_prefix="crun"))
        ckey = live_svc._turn_key("coding", pid1, cid_run_c)
        live_svc._begin_turn(ckey)
        st_crun, crun = c.post("/api/chat/delete", {"tab": "coding", "project_id": pid1,
                                                   "chat_id": cid_run_c, "confirm": "DELETE"})
        live_svc._end_turn(ckey)
        ck(checks, "running_coding_chat_delete_refused",
           st_crun == 400 and "running" in (crun.get("error") or "").lower(),
           crun)

        # data folder never served
        ck(checks, "data_chat_never_served",
           c.req("GET", "/data/chat/chat-search-one.jsonl")[0] == 404
           and c.req("GET", "/data/chat/defaults.json")[0] == 404
           and c.req("GET", "/data/coding/chat/defaults.json")[0] == 404)

        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"WEBSITE HISTORY RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("WEBSITE HISTORY ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in ([server] if server is not None else []) + servers:
            try:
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
        failed = not res["pass"]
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


def a_ok(cl_now, cl_arch, cl_back, st_cp):
    return (st_cp == 200
            and any(x.get("chat_id") == "cchat-01" for x in cl_arch)
            and not any(x.get("chat_id") == "cchat-01" for x in cl_now)
            and any(x.get("chat_id") == "cchat-01" for x in cl_back)
            and cl_now and cl_now[0].get("chat_id") == "cchat-02")


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
