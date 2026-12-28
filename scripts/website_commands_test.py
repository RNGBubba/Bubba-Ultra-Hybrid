#!/usr/bin/env python3
"""Pass 103a composer, slash commands and endpoints test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder, fake memory / graph / J-Space services, a fake llama-swap
model server and a fake chat-completions compatible endpoint server. Live services are never
called. All temp files live under tmp/ and are
removed at the end.

Checks:
  - Quick Prompts is gone from the page, styles and script;
  - slash command     menu core in Node (open on "/", filter, arrows, Enter run/fill,
    Tab complete, Esc close, no match falls through to a plain message, argument fill,
    leading only, mid-message never runs);
  - command files: eight built-ins with real work, built-in delete refused, custom
    command saved as markdown, reloaded by a fresh service and by hand-dropped file, deleted;
  - Tools All and new Auto: Auto always memory + graph, J-Space joins for earlier steps
    or "last time"; All attaches memory + J-Space + graph; reply shows tools attached;
  - 02 Chat reasoning tiers (Low to Ultra): reply fields and model request budget;
  - project picker link: chat links to a project (file tools, BUBBA.md, memory namespace
    project:<id>, change log, approval mode) and the link saves and reopens;
  - endpoints: fetch GET /v1/models list, save with key masked (never shown back, never
    logged), edit keeps key, model list grouped values, fake chat-completions compatible call from
    02 Chat and coding chat, reasoning Low/Ultra applied, Bubba falls back to Ultra with
    a plain note unless the endpoint is our own front door on loopback, remove endpoint;
  - composer row markers in the page for both tabs and the endpoint form on 04 Models.

Writes logs/pass103a-website-commands-test.txt and .json.
"""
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
import coding_workspace as cw  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass103a-website-commands-test.txt"
OUT_JSON = LOGS / "pass103a-website-commands-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_website_commands_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_PROJECTS = TEST_DIR / "test-projects"
PARENT = TEST_PROJECTS / RUN_ID
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
BUILTINS = ["new", "model", "plan", "review", "clear", "compact", "rename", "help"]
QUICK_MARKERS = ("prompt-chip", "quick-prompts", "chat-prompts", "quick prompts", "quick prompt", "chat-side")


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


class FakeService(http.server.BaseHTTPRequestHandler):
    role = "memory"
    tool_name = "memory_search"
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
                {"type": "function", "function": {"name": self.tool_name, "description": self.role + " tool",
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
            if self.role == "memory":
                self._send(200, {"ok": True, "results": [{"fact_id": 7, "text": "the lunch room is on floor 2",
                                                           "rank": 1, "rerank_score": 0.9}]})
            elif self.role == "graph":
                self._send(200, {"ok": True, "notes": [{"id": "n1", "title": "Note one", "distance": 0}],
                                 "paths": [], "context": "linked note text"})
            else:
                self._send(200, {"ok": True, "results": [{"id": "s1", "text": "saved earlier step"}]})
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


class FakeCloudA(http.server.BaseHTTPRequestHandler):
    key = "sk-test-secret-9988"
    calls = []
    models = ["remote-a", "remote-b"]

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
            self._send(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in self.models]})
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
        type(self).calls.append({"path": path, "auth": auth, "body": body})
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        if type(self).key and auth != "Bearer " + type(self).key:
            self._send(401, {"error": "bad key"})
            return
        self._send(200, {
            "id": "remote-1", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Remote hello from the endpoint."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 8, "completion_tokens": 6, "total_tokens": 14},
        })


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)
    return bool(cond)


def run_node_commands_harness(app_js_path, tmp_dir, log):
    """Run the command core block from app.js in Node and return a result dict."""
    node = shutil.which("node")
    if not node:
        return None, "node not found"
    harness = tmp_dir / "cmd_harness.js"
    harness.write_text(r'''
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('/* COMMANDS-CORE-START */'), b = src.indexOf('/* COMMANDS-CORE-END */');
if (a < 0 || b < 0) { console.error('markers missing'); process.exit(2); }
const block = src.slice(a, b);
const ctx = {};
vm.createContext(ctx);
vm.runInContext(block, ctx);
const list = [
  {name:'new', kind:'action', hint:'New chat', instructions:'Start a new chat.'},
  {name:'model', kind:'action', hint:'Pick model', instructions:'Pick a model.'},
  {name:'plan', kind:'prompt', hint:'Plan a task', instructions:'Make a short step-by-step plan.'},
  {name:'review', kind:'prompt', hint:'Review work', instructions:'Review the work for faults.'},
  {name:'clear', kind:'action', hint:'Clear chat', instructions:'Clear the chat.'},
  {name:'compact', kind:'prompt', hint:'Compact chat', instructions:'Summarise the chat so far.'},
  {name:'rename', kind:'action', hint:'Rename chat', instructions:'Rename the chat.'},
  {name:'help', kind:'action', hint:'Show commands', instructions:'List commands.'},
  {name:'tidy', kind:'prompt', hint:'Tidy notes', instructions:'Tidy the notes.', custom:true}
];
const out = {};
out.menu_open_root = ctx.cmdMenuQuery('/') === '';
out.menu_open_partial = ctx.cmdMenuQuery('/pl') === 'pl';
out.menu_closed_plain = ctx.cmdMenuQuery('hello') === null;
out.menu_closed_with_space = ctx.cmdMenuQuery('/plan my task') === null;
out.menu_closed_mid_message = ctx.cmdMenuQuery('hello /new') === null;
out.filter_empty_all = ctx.cmdFilter(list, '').length === 9;
out.filter_plan = ctx.cmdFilter(list, 'pl').map(x => x.name).join(',') === 'plan';
out.filter_no_match = ctx.cmdFilter(list, 'zzz').length === 0;
out.filter_prefix_first = ctx.cmdFilter(list, 're').map(x => x.name)[0] === 'rename';
out.filter_custom = ctx.cmdFilter(list, 'tid').map(x => x.name).join(',') === 'tidy';
let r = ctx.cmdKeyResult('ArrowDown', {value:'/', commands:list, active:0});
out.arrow_down = r.handled && r.active === 1;
r = ctx.cmdKeyResult('ArrowUp', {value:'/', commands:list, active:0});
out.arrow_up_wraps = r.handled && r.active === 8;
r = ctx.cmdKeyResult('Enter', {value:'/new', commands:list, active:ctx.cmdFilter(list, 'new').findIndex(x => x.name === 'new')});
out.enter_runs_action = r.handled && r.run && r.run.name === 'new';
r = ctx.cmdKeyResult('Enter', {value:'/pl', commands:list, active:0});
out.enter_fills_prompt = r.handled && r.fill === 'Make a short step-by-step plan.';
const leadArgs = ctx.cmdLeading('/plan ship the site');
const planCmd = list.find(x => x.name === 'plan');
out.enter_fill_with_args = leadArgs && leadArgs.name === 'plan' && ctx.cmdFillText(planCmd, leadArgs.args) === ('Make a short step-by-step plan.' + String.fromCharCode(10, 10) + 'ship the site');
r = ctx.cmdKeyResult('Tab', {value:'/re', commands:list, active:0});
out.tab_completes = r.handled && r.complete === '/rename ';
r = ctx.cmdKeyResult('Escape', {value:'/pl', commands:list, active:0});
out.escape_closes = r.handled && r.close === true;
r = ctx.cmdKeyResult('Enter', {value:'/zzz', commands:list, active:-1});
out.no_match_enter_no_run = !r.handled && !r.run && !r.fill && !r.complete && !r.skill;
let lead = ctx.cmdLeading('/plan ship it');
out.leading_name_args = lead && lead.name === 'plan' && lead.args === 'ship it';
out.leading_mid_message_null = ctx.cmdLeading('please /new') === null;
out.fill_args = ctx.cmdFillText(list[2], 'ship it') === 'Make a short step-by-step plan.\n\nship it';
out.fill_no_args = ctx.cmdFillText(list[2], '') === 'Make a short step-by-step plan.';
const builtinNames = ['new','model','plan','review','clear','compact','rename','help'];
const mixCase = s => s.split('').map((ch, i) => i % 2 ? ch.toUpperCase() : ch).join('');
const caseForms = n => ['/' + n, '/' + n.toUpperCase(), '/' + mixCase(n)];
out.leading_case_all_without_args = builtinNames.every(n => caseForms(n).every(t => {
  const h = ctx.cmdLeadingMatch(list, t);
  return !!(h && h.name === n && h.args === '' && h.cmd && h.cmd.name === n);
}));
out.leading_case_all_with_args = builtinNames.every(n => caseForms(n).every(t => {
  const h = ctx.cmdLeadingMatch(list, t + ' my task');
  return !!(h && h.name === n && h.args === 'my task' && h.cmd && h.cmd.name === n);
}));
out.leading_unknown_any_case = ['/zzz','/ZZZ','/ZzZ','/zzz my task','/ZZZ my task','/ZzZ my task'].every(t => {
  const h = ctx.cmdLeadingMatch(list, t);
  const k = ctx.cmdKeyResult('Enter', {value: t, commands: list, active: -1});
  return h === null && !k.handled && !k.run && !k.fill && !k.complete && !k.skill;
});
const picks = {model:'endpoint:one:remote-a', reasoning:'high', tool:'all', project_id:'proj-1', acceptance:'auto'};
const cleared = ctx.cmdAfterClear(picks);
out.clear_keeps_picks_clears_chat = !!(cleared && cleared.chatId === null && cleared.chatPin === null
  && JSON.stringify(cleared.chatVotes || {}) === '{}' && Array.isArray(cleared.history) && cleared.history.length === 0
  && cleared.picks && cleared.picks.model === picks.model && cleared.picks.reasoning === picks.reasoning
  && cleared.picks.tool === picks.tool && cleared.picks.project_id === picks.project_id
  && cleared.picks.acceptance === picks.acceptance);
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

    log(f"=== Pass 103a website commands test started {res['started']} ===")
    try:
        for stale in (TEST_DIR, PARENT):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        PARENT.mkdir(parents=True, exist_ok=True)

        # Fake services (memory, graph, J-Space) and fake model.
        ports = {}
        for role, tool in (("memory", "memory_search"), ("graph", "graph_search"), ("jspace", "jspace_search")):
            handler = type("H_" + role, (FakeService,), {"role": role, "tool_name": tool, "calls": []})
            port = pick_port()
            srv = sg.LocalHTTPServer(("127.0.0.1", port), handler)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
            servers.append(srv)
            ports[role] = (port, handler)
        model_port = pick_port()
        FakeModel.script = []
        FakeModel.calls = []
        model_srv = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=model_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(model_srv)
        clouda_port = pick_port()
        FakeCloudA.calls = []
        FakeCloudA.key = "sk-test-secret-9988"
        clouda_srv = sg.LocalHTTPServer(("127.0.0.1", clouda_port), FakeCloudA)
        threading.Thread(target=clouda_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(clouda_srv)

        port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        log_path = TEST_DIR / "website.log"
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=log_path, request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["memory"] = f"http://127.0.0.1:{ports['memory'][0]}"
        svc.upstreams["graph"] = f"http://127.0.0.1:{ports['graph'][0]}"
        svc.upstreams["jspace"] = f"http://127.0.0.1:{ports['jspace'][0]}"
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(server)
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, fake model {model_port}, fake endpoint {clouda_port}")

        # ---------- page, styles and script markers ----------
        st_html, html, h_html = c.req("GET", "/")
        st_css, css, _h = c.req("GET", "/styles.css")
        st_app, app_js, h_app = c.req("GET", "/app.js")
        low_html = html.lower()
        low_css = css.lower()
        low_js = app_js.lower()
        ck(checks, "page_loaded_csp", st_html == 200 and st_css == 200 and st_app == 200
           and h_html.get("content-security-policy") == CSP_EXPECTED
           and h_app.get("content-security-policy") == CSP_EXPECTED)
        ck(checks, "quick_prompts_gone",
           not any(m in low_html for m in QUICK_MARKERS)
           and not any(m in low_css for m in QUICK_MARKERS)
           and not any(m in low_js for m in QUICK_MARKERS)
           and "quickprompts" not in low_js and ".prompt-chip" not in css and "prompt_chip" not in low_js,
           {"html": [m for m in QUICK_MARKERS if m in low_html],
            "css": [m for m in QUICK_MARKERS if m in low_css],
            "js": [m for m in QUICK_MARKERS if m in low_js]})
        chat_at = html.find('<section id="chat"')
        chat_end = html.find("</section>", chat_at)
        chat_html = html[chat_at:chat_end] if chat_at >= 0 else ""
        code_at = html.find('<section id="coding"')
        code_end = html.find("</section>", code_at)
        code_html = html[code_at:code_end] if code_at >= 0 else ""
        models_at = html.find('<section id="models"')
        models_end = html.find("</section>", models_at)
        models_html = html[models_at:models_end] if models_at >= 0 else ""
        ck(checks, "composer_row_chat_markers",
           all(x in chat_html for x in ('id="chat-form"', 'id="chat-main-row"', 'id="chat-more"', 'id="chat-model"',
                                        'id="chat-reasoning"', 'id="chat-project"', 'id="chat-tool"',
                                        'id="chat-cmd-menu"', 'id="chat-cmd-edit"', 'id="chat-cmd-edit-toggle"',
                                        'id="chat-cmd-name"', 'id="chat-cmd-hint"', 'id="chat-cmd-instructions"',
                                        'id="chat-cmd-save"', 'id="chat-cmd-delete"', 'id="chat-cmd-badge"',
                                        '<option value="auto" selected>Auto</option>',
                                        '<option value="all">All · memory + J-Space + graph</option>',
                                        '<option value="auto" selected>Auto</option>',
                                        'id="chat-token-limit"', 'id="chat-orchestrate"',
                                        'id="chat-agent-run"', 'id="chat-limit-pause"')))
        ck(checks, "composer_row_coding_markers",
           all(x in code_html for x in ('id="cw-chat-form"', 'id="cw-main-row"', 'id="cw-chat-model"',
                                        'id="cw-chat-thinking"', 'id="cw-chat-tool"', 'id="cw-cmd-menu"',
                                        'id="cw-cmd-edit"', 'id="cw-cmd-edit-toggle"', 'id="cw-cmd-name"',
                                        'id="cw-cmd-save"', 'id="cw-cmd-delete"', 'id="cw-cmd-badge"',
                                        '<option value="all">All · memory + J-Space + graph + files</option>',
                                        '<option value="auto" selected>Auto</option>',
                                        'id="cw-main-row"', 'id="cw-more"', 'id="cw-more-body"',
                                        'id="cw-chat-token-limit"', 'id="cw-orchestrate"',
                                        'id="cw-agent-run"', 'id="cw-limit-pause"')))
        # Pass 139: Mode, Model, Reasoning and Send share the main row; Project and the
        # other secondary controls sit behind the closed More fold.
        ck(checks, "project_picker_in_coding_more_fold",
           'id="cw-chat-project"' in code_html
           and code_html.index('id="cw-main-row"') < code_html.index('id="cw-more"')
           and code_html.index('id="cw-more"') < code_html.index('id="cw-chat-project"')
           and code_html.index('id="cw-chat-mode"') < code_html.index('id="cw-chat-model"')
           and code_html.index('id="cw-chat-model"') < code_html.index('id="cw-chat-thinking"')
           and code_html.index('id="cw-chat-thinking"') < code_html.index('id="cw-chat-send"')
           and code_html.index('id="cw-chat-send"') < code_html.index('id="cw-more"')
           and code_html.index('id="cw-more"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-chat-agent"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-chat-tool"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-freedive-toggle"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-cmd-edit-toggle"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-browser-btn"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and code_html.index('id="cw-computer-btn"') < code_html.index('</details>', code_html.index('id="cw-more"'))
           and '<details id="cw-more" class="cw-more">' in code_html)
        ck(checks, "endpoint_form_markers",
           all(x in models_html for x in ('id="endpoint-form"', 'id="ep-id"', 'id="ep-name"', 'id="ep-url"',
                                          'id="ep-key"', 'id="ep-model"', 'id="ep-fetch"', 'id="ep-models"',
                                          'id="ep-new"', 'id="endpoints-list"', 'id="ep-note"')))
        ck(checks, "app_js_command_and_endpoint_markers",
           all(x in app_js for x in ("COMMANDS-CORE-START", "cmdMenuQuery", "cmdFilter", "cmdKeyResult",
                                     "cmdFillText", "cmdLeading", "no commands match", "cmdSyncEditFromName",
                                     "Custom", "/api/commands", "/api/commands/delete", "/api/endpoints",
                                     "/api/endpoints/delete", "/api/endpoints/models", "/api/chat/project",
                                     "/api/chat/rename", "populateModelSelects", "Endpoint · ",
                                     "endpoint:", "loadEndpoints", "initEndpoints",
                                     "handleLeadingCommand", "tools attached:", "reasoning")))
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in low_html
           and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html))
        ck(checks, "data_commands_never_served",
           c.req("GET", "/data/commands/plan.md")[0] == 404
           and c.req("GET", "/data/endpoints/endpoints.json")[0] == 404)

        # ---------- command core in Node ----------
        node_res, node_err = run_node_commands_harness(ROOT / "website" / "app.js", TEST_DIR, log)
        res["node"] = node_res
        expected_node = ["menu_open_root", "menu_open_partial", "menu_closed_plain", "menu_closed_with_space",
                         "menu_closed_mid_message", "filter_empty_all", "filter_plan", "filter_no_match",
                         "filter_prefix_first", "filter_custom", "arrow_down", "arrow_up_wraps",
                         "enter_runs_action", "enter_fills_prompt", "enter_fill_with_args", "tab_completes",
                         "escape_closes", "no_match_enter_no_run", "leading_name_args",
                         "leading_mid_message_null", "fill_args", "fill_no_args"]
        if node_res is None:
            ck(checks, "command_core_node_harness", False, {"error": node_err})
        else:
            missing = {k: node_res.get(k) for k in expected_node if node_res.get(k) is not True}
            ck(checks, "command_core_node_harness", not missing, {"bad": missing, "all": node_res})
            res["node_checks"] = len(expected_node)
        ck(checks, "command_case_insensitive_all_builtins",
           bool(node_res) and node_res.get("leading_case_all_without_args") is True
           and node_res.get("leading_case_all_with_args") is True,
           {"without_args": (node_res or {}).get("leading_case_all_without_args"),
            "with_args": (node_res or {}).get("leading_case_all_with_args")})
        ck(checks, "clear_command_keeps_picks_clears_messages",
           bool(node_res) and node_res.get("clear_keeps_picks_clears_chat") is True,
           {"clear_keeps_picks_clears_chat": (node_res or {}).get("clear_keeps_picks_clears_chat")})
        ck(checks, "unknown_command_case_falls_through",
           bool(node_res) and node_res.get("leading_unknown_any_case") is True,
           {"leading_unknown_any_case": (node_res or {}).get("leading_unknown_any_case")})

        # ---------- commands API and files ----------
        st_cm, cm, _h = c.req("GET", "/api/commands")
        cmds = cm.get("commands") or []
        names = [x.get("name") for x in cmds]
        kinds = {x.get("name"): x.get("kind") for x in cmds}
        ck(checks, "builtin_commands_eight",
           st_cm == 200 and names[:8] == BUILTINS and len(cmds) == 8
           and all(x.get("custom") is False and x.get("hint") and len(x.get("instructions") or "") >= 12
                   for x in cmds)
           and kinds.get("new") == "action" and kinds.get("model") == "action"
           and kinds.get("clear") == "action" and kinds.get("rename") == "action"
           and kinds.get("help") == "action" and kinds.get("plan") == "prompt"
           and kinds.get("review") == "prompt" and kinds.get("compact") == "prompt",
           {"names": names, "kinds": kinds})
        clear_cmd = next((x for x in cmds if x.get("name") == "clear"), {})
        clear_hint = (clear_cmd.get("hint") or "").lower()
        clear_inst = (clear_cmd.get("instructions") or "").lower()
        ck(checks, "clear_help_text_and_wiring",
           "messages" in clear_hint and "keep" in clear_hint
           and "messages" in clear_inst and "keep" in clear_inst
           and all(s in app_js for s in ("clearChatKeepPicks", "cwClearCodingChat", "cmdLeadingMatch", "cmdAfterClear")),
           {"hint": clear_cmd.get("hint"), "instructions": clear_cmd.get("instructions")})
        cmd_files = sorted(p.name for p in (TEST_DATA / "commands").glob("*.md"))
        ck(checks, "builtin_command_files_seeded",
           all(f"{n}.md" in cmd_files for n in BUILTINS)
           and all((TEST_DATA / "commands" / f"{n}.md").read_text(encoding="utf-8").startswith(f"# /{n}")
                   for n in BUILTINS), cmd_files)
        st_bd, bad_del = c.post("/api/commands/delete", {"name": "plan"})
        ck(checks, "builtin_command_delete_refused",
           st_bd == 400 and "built-in" in (bad_del.get("error") or "")
           and (TEST_DATA / "commands" / "plan.md").is_file(), bad_del)
        st_sv, saved = c.post("/api/commands", {"name": "tidy", "hint": "Tidy the notes",
                                                "instructions": "Tidy these notes and list what changed."})
        tidy_path = TEST_DATA / "commands" / "tidy.md"
        tidy_text = tidy_path.read_text(encoding="utf-8") if tidy_path.is_file() else ""
        saved_cmd = saved.get("command") or {}
        ck(checks, "custom_command_saved_file",
           st_sv == 200 and saved_cmd.get("name") == "tidy" and saved_cmd.get("custom") is True
           and saved_cmd.get("kind") == "prompt" and saved_cmd.get("hint") == "Tidy the notes"
           and tidy_path.is_file() and tidy_text.startswith("# /tidy")
           and "Hint: Tidy the notes" in tidy_text and "Kind: prompt" in tidy_text
           and "Tidy these notes and list what changed." in tidy_text,
           {"status": st_sv, "cmd": saved_cmd, "file": tidy_text[:200]})
        # A fresh service instance reloads the saved command from disk.
        svc2 = web.WebsiteService(cfg_path, port=pick_port(), data_dir=TEST_DATA,
                                  log_file=TEST_DIR / "website2.log", request_log=TEST_DIR / "req2.jsonl",
                                  pid_file=TEST_DIR / "pids2.json", children_file=TEST_DIR / "children2.json",
                                  site_kill_log=TEST_DIR / "kill2.log")
        rows2 = svc2.list_commands().get("commands") or []
        tidy2 = next((x for x in rows2 if x.get("name") == "tidy"), None)
        ck(checks, "custom_command_reloaded_from_disk",
           tidy2 is not None and tidy2.get("custom") is True and tidy2.get("hint") == "Tidy the notes"
           and "Tidy these notes" in (tidy2.get("instructions") or "")
           and [x.get("name") for x in rows2][:8] == BUILTINS, tidy2)
        # Hand-dropped markdown file is read too.
        (TEST_DATA / "commands" / "by-hand.md").write_text(
            "# /by-hand\nHint: A hand made command\nKind: prompt\n\nDo the hand made thing.\n", encoding="utf-8")
        rows3 = c.req("GET", "/api/commands")[1].get("commands") or []
        byhand = next((x for x in rows3 if x.get("name") == "by-hand"), None)
        ck(checks, "hand_dropped_command_file",
           byhand is not None and byhand.get("custom") is True
           and byhand.get("hint") == "A hand made command"
           and [x.get("name") for x in rows3][:8] == BUILTINS, byhand)
        st_bc, bad_cmd = c.post("/api/commands", {"name": "bad name!", "hint": "x", "instructions": "y"})
        st_bi, bad_cmd2 = c.post("/api/commands", {"name": "empty", "hint": "x", "instructions": ""})
        ck(checks, "bad_command_refused", st_bc == 400 and st_bi == 400, {"a": bad_cmd, "b": bad_cmd2})
        st_d1, del1 = c.post("/api/commands/delete", {"name": "tidy"})
        st_d2, del2 = c.post("/api/commands/delete", {"name": "by-hand"})
        rows4 = del2.get("commands") or []
        ck(checks, "custom_command_deleted",
           st_d1 == 200 and st_d2 == 200 and not tidy_path.exists()
           and "tidy" not in [x.get("name") for x in rows4]
           and "by-hand" not in [x.get("name") for x in rows4]
           and [x.get("name") for x in rows4] == BUILTINS, {"names": [x.get("name") for x in rows4]})
        # Pass 122: pass 118 made unknown slash commands go as plain messages.
        # Prove the live chat route accepts one instead of running a command.
        FakeModel.calls = []
        plain_msgs = ["/zzz not a command", "/ZZZ not a command", "/ZzZ not a command"]
        FakeModel.script = [{"content": f"Plain slash reply {i}."} for i in range(len(plain_msgs))]
        plain_statuses = []
        plain_sent_ok = []
        plain_replies = []
        for m in plain_msgs:
            st_us, rep_us = c.post("/api/chat", {"message": m, "model": "bubba-4b",
                                                "tool": "none", "reasoning": "auto"})
            plain_statuses.append(st_us)
            plain_replies.append(rep_us.get("reply"))
            sent_us = FakeModel.calls[-1]["body"] if FakeModel.calls else {}
            plain_sent_ok.append(m in json.dumps(sent_us, ensure_ascii=False))
        ck(checks, "unknown_slash_message_plain_chat",
           all(s == 200 for s in plain_statuses)
           and all(r == f"Plain slash reply {i}." for i, r in enumerate(plain_replies))
           and all(plain_sent_ok),
           {"statuses": plain_statuses, "replies": plain_replies, "sent_ok": plain_sent_ok})

        # ---------- Tools: Auto and All in 02 Chat ----------
        FakeModel.calls = []
        FakeModel.script = [{"content": "Auto plain answer."}]
        st, rep_auto = c.post("/api/chat", {"message": "Tell me a short hello.", "model": "bubba-4b",
                                            "tool": "auto", "reasoning": "auto"})
        att_auto = rep_auto.get("tools_attached") or []
        sent_tools_auto = [t["function"]["name"] for t in (FakeModel.calls[-1]["body"].get("tools") or [])]
        ck(checks, "tools_auto_memory_and_graph",
           st == 200 and rep_auto.get("tool_service") == "memory+graph"
           and "memory_search" in att_auto and "graph_search" in att_auto
           and "jspace_search" not in att_auto
           and "memory_search" in sent_tools_auto and "graph_search" in sent_tools_auto
           and "jspace_search" not in sent_tools_auto
           and "always attached" in (rep_auto.get("auto_reason") or ""),
           {"attached": att_auto, "sent": sent_tools_auto, "service": rep_auto.get("tool_service"),
            "reason": rep_auto.get("auto_reason")})
        FakeModel.script = [{"content": "Earlier steps answer."}]
        st, rep_last = c.post("/api/chat", {"message": "What steps did you take earlier? Show me the earlier steps from last time.",
                                            "model": "bubba-4b", "tool": "auto"})
        att_last = rep_last.get("tools_attached") or []
        ck(checks, "tools_auto_adds_jspace_for_earlier_steps",
           st == 200 and rep_last.get("tool_service") == "memory+jspace+graph"
           and all(n in att_last for n in ("memory_search", "jspace_search", "graph_search"))
           and "J-Space added" in (rep_last.get("auto_reason") or ""),
           {"attached": att_last, "reason": rep_last.get("auto_reason")})
        FakeModel.script = [{"content": "All tools answer."}]
        st, rep_all = c.post("/api/chat", {"message": "Tell me a short hello.", "model": "bubba-4b", "tool": "all"})
        att_all = rep_all.get("tools_attached") or []
        ck(checks, "tools_all_attaches_every_service",
           st == 200 and rep_all.get("tool_service") == "memory+jspace+graph"
           and all(n in att_all for n in ("memory_search", "jspace_search", "graph_search"))
           and "all tool services attached" in (rep_all.get("tool_note") or ""),
           {"attached": att_all, "service": rep_all.get("tool_service"), "note": rep_all.get("tool_note")})
        FakeModel.script = [{"content": "No tools answer."}]
        st, rep_none = c.post("/api/chat", {"message": "Plain answer please.", "model": "bubba-4b", "tool": "none"})
        ck(checks, "tools_none_no_services",
           st == 200 and rep_none.get("tools_attached") == [] and not rep_none.get("tool_service")
           and "tools" not in (FakeModel.calls[-1]["body"] or {}), rep_none.get("tools_attached"))

        # ---------- Reasoning tiers in 02 Chat ----------
        tier_low = cw.thinking_tier("low")
        tier_high = cw.thinking_tier("high")
        FakeModel.calls = []
        FakeModel.script = [{"content": "Low answer."}, {"content": "High answer."}, {"content": "Auto answer."}]
        st_lo, rep_lo = c.post("/api/chat", {"message": "Quick question.", "model": "bubba-4b", "tool": "none",
                                             "reasoning": "low"})
        body_lo = FakeModel.calls[-1]["body"]
        st_hi, rep_hi = c.post("/api/chat", {"message": "Deep question.", "model": "bubba-4b", "tool": "none",
                                             "reasoning": "high"})
        body_hi = FakeModel.calls[-1]["body"]
        st_au, rep_au = c.post("/api/chat", {"message": "Plain question.", "model": "bubba-4b", "tool": "none",
                                             "reasoning": "auto"})
        ck(checks, "reasoning_tiers_chat",
           st_lo == 200 and rep_lo.get("reasoning") == "low" and rep_lo.get("max_tokens") == tier_low["maxTokens"]
           and body_lo.get("max_tokens") == tier_low["maxTokens"]
           and (body_lo.get("chat_template_kwargs") or {}).get("enable_thinking") is True
           and st_hi == 200 and rep_hi.get("reasoning") == "high" and rep_hi.get("max_tokens") == tier_high["maxTokens"]
           and body_hi.get("max_tokens") == tier_high["maxTokens"]
           and st_au == 200 and rep_au.get("reasoning") == "auto"
           and rep_lo.get("reasoning") != rep_hi.get("reasoning"),
           {"low": [rep_lo.get("reasoning"), rep_lo.get("max_tokens")],
            "high": [rep_hi.get("reasoning"), rep_hi.get("max_tokens")],
            "expect_low": tier_low["maxTokens"], "expect_high": tier_high["maxTokens"]})
        st_badr, badr = c.post("/api/chat", {"message": "x", "model": "bubba-4b", "tool": "none",
                                             "reasoning": "extreme"})
        ck(checks, "reasoning_bad_value_refused", st_badr == 400 and "reasoning" in (badr.get("error") or ""), badr)
        st_tbad, tbad = c.post("/api/chat", {"message": "x", "model": "bubba-4b", "tool": "extreme"})
        ck(checks, "tool_bad_value_refused", st_tbad == 400, tbad)

        # ---------- Project picker link in 02 Chat ----------
        st_pc, created = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "chatproj"})
        pid = (created.get("project") or {}).get("id") or ""
        proj_dir = PARENT / "chatproj"
        ck(checks, "project_created_for_chat_link", st_pc == 200 and bool(pid) and proj_dir.is_dir(), created)
        root_dir = proj_dir
        (root_dir / "BUBBA.md").write_text("# Memory\n\nThe project code word is banana stand.\n", encoding="utf-8")
        mem_handler = ports["memory"][1]
        mem_handler.calls = []
        FakeModel.calls = []
        FakeModel.script = [
            {"tool_calls": [{"name": "memory_search", "args": {"query": "banana"}},
                            {"name": "write_file", "args": {"path": "notes/chat.txt", "content": "hello from chat\n"}}]},
            {"content": "Project linked answer."},
        ]
        st_cp, rep_proj = c.post("/api/chat", {"message": "Use project memory and write notes/chat.txt",
                                               "model": "bubba-4b", "tool": "auto", "project_id": pid})
        att_proj = rep_proj.get("tools_attached") or []
        sys_msg = next((m.get("content") or "" for m in (FakeModel.calls[0]["body"].get("messages") or [])
                        if m.get("role") == "system"), "")
        mem_call = next((x for x in mem_handler.calls if x.get("path") == "/tools/memory_search"), {})
        chat_changes = rep_proj.get("changes") or []
        st_ch, chlist, _h = c.req("GET", f"/api/coding/changes?id={pid}")
        pending_rows = [x for x in (chlist.get("changes") or []) if x.get("state") == "pending"]
        ck(checks, "project_link_attaches_folder_tools_memory_bubbamd",
           st_cp == 200 and rep_proj.get("project_id") == pid
           and all(n in att_proj for n in ("list_files", "write_file", "edit_file", "memory_search", "graph_search"))
           and "banana stand" in sys_msg
           and rep_proj.get("tool_service") == "memory+graph",
           {"status": st_cp, "attached": att_proj, "project": rep_proj.get("project_id"),
            "sys_has_bubba": "banana stand" in sys_msg, "error": rep_proj.get("error")})
        ck(checks, "project_link_memory_namespace",
           (mem_call.get("body") or {}).get("session") == f"project:{pid}"
           and (root_dir / "notes" / "chat.txt").is_file() is False
           and len(chat_changes) == 1 and chat_changes[0].get("state") == "pending"
           and any(r.get("path") == "notes/chat.txt" and r.get("chat_id") == rep_proj.get("chat_id")
                   for r in pending_rows),
           {"mem_session": (mem_call.get("body") or {}).get("session"), "changes": chat_changes,
            "pending": len(pending_rows)})
        ck(checks, "project_link_change_log_and_approval",
           len(chat_changes) == 1 and chat_changes[0].get("path") == "notes/chat.txt"
           and chat_changes[0].get("kind") == "created" and chat_changes[0].get("state") == "pending",
           chat_changes)
        chat_id_proj = rep_proj.get("chat_id")
        st_hist, hist, _h = c.req("GET", f"/api/chat/history?chat_id={chat_id_proj}")
        chat_jsonl = (TEST_DATA / "chat" / f"{chat_id_proj}.jsonl").read_text(encoding="utf-8")
        ck(checks, "project_link_saved_and_reopened",
           st_hist == 200 and hist.get("project_id") == pid
           and '"type": "project"' in chat_jsonl and f'"project_id": "{pid}"' in chat_jsonl
           and any(m.get("role") == "assistant" and m.get("project_id") == pid for m in (hist.get("messages") or [])),
           {"project_id": hist.get("project_id"), "chat": chat_id_proj})
        st_un, un = c.post("/api/chat/project", {"chat_id": chat_id_proj, "project_id": ""})
        hist_un = c.req("GET", f"/api/chat/history?chat_id={chat_id_proj}")[1]
        st_rl, rl = c.post("/api/chat/project", {"chat_id": chat_id_proj, "project_id": pid})
        hist_rl = c.req("GET", f"/api/chat/history?chat_id={chat_id_proj}")[1]
        ck(checks, "project_link_unlink_and_relink",
           st_un == 200 and un.get("project_id") is None and hist_un.get("project_id") is None
           and st_rl == 200 and rl.get("project_id") == pid and hist_rl.get("project_id") == pid,
           {"un": hist_un.get("project_id"), "rl": hist_rl.get("project_id")})
        st_bp, badp = c.post("/api/chat/project", {"chat_id": chat_id_proj, "project_id": "no-such-project"})
        ck(checks, "project_link_bad_project_refused", st_bp == 400, badp)

        # ---------- Endpoint model source ----------
        base_v1 = f"http://127.0.0.1:{clouda_port}/v1"
        secret = "sk-test-secret-9988"
        FakeCloudA.calls = []
        st_fm, fetched = c.post("/api/endpoints/models", {"base_url": base_v1, "key": secret})
        ck(checks, "endpoint_models_fetched",
           st_fm == 200 and fetched.get("models") == ["remote-a", "remote-b"]
           and "secret" not in json.dumps(fetched).lower(), fetched)
        st_fm2, fetched2 = c.post("/api/endpoints/models", {"base_url": f"http://127.0.0.1:{pick_port()}/v1",
                                                            "key": ""})
        ck(checks, "endpoint_models_bad_url_refused", st_fm2 in (400, 502) and fetched2.get("ok") is False, fetched2)
        st_es, ep_saved = c.post("/api/endpoints", {"name": "Remote One", "base_url": base_v1,
                                                    "key": secret, "models": ["remote-a", "remote-b"]})
        ep = ep_saved.get("endpoint") or {}
        eid = ep.get("id") or ""
        ck(checks, "endpoint_saved_and_key_masked",
           st_es == 200 and bool(eid) and ep.get("name") == "Remote One"
           and ep.get("has_key") is True and ep.get("key_hint") == "...9988"
           and "key" not in ep and secret not in json.dumps(ep_saved)
           and (TEST_DATA / "endpoints" / "endpoints.json").is_file()
           and (TEST_DATA / "endpoints" / "endpoint-keys.json").is_file()
           and secret in (TEST_DATA / "endpoints" / "endpoint-keys.json").read_text(encoding="utf-8")
           and secret not in (TEST_DATA / "endpoints" / "endpoints.json").read_text(encoding="utf-8"),
           {"endpoint": ep, "status": st_es})
        st_el, ep_list, _h = c.req("GET", "/api/endpoints")
        ep_models = ep_list.get("models") or []
        ck(checks, "endpoint_model_list_values",
           st_el == 200 and [m.get("value") for m in ep_models] ==
           [f"endpoint:{eid}:remote-a", f"endpoint:{eid}:remote-b"]
           and all(m.get("endpoint_id") == eid and m.get("endpoint_name") == "Remote One"
                   and m.get("source") == "endpoint" for m in ep_models)
           and secret not in json.dumps(ep_list), {"models": ep_models})
        st_hi3, hist3, _h = c.req("GET", f"/api/chat/history?chat_id={chat_id_proj}")
        ck(checks, "endpoint_key_not_shown_anywhere",
           secret not in json.dumps(ep_list) and secret not in json.dumps(ep_saved)
           and secret not in json.dumps(hist3) and secret not in html and secret not in app_js)

        # Fake chat-completions compatible call from 02 Chat with Low reasoning.
        FakeCloudA.calls = []
        tier_low = cw.thinking_tier("low")
        st_ec, rep_ep = c.post("/api/chat", {"message": "Hello remote endpoint.", "tool": "none",
                                             "reasoning": "low", "model": f"endpoint:{eid}:remote-a"})
        oc = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
        ck(checks, "endpoint_chat_call_fake_clouda",
           st_ec == 200 and rep_ep.get("reply") == "Remote hello from the endpoint."
           and rep_ep.get("model") == "remote-a" and rep_ep.get("model_source") == "endpoint"
           and rep_ep.get("endpoint_name") == "Remote One"
           and oc.get("path") == "/v1/chat/completions" and oc.get("auth") == "Bearer " + secret
           and (oc.get("body") or {}).get("model") == "remote-a"
           and any(m.get("role") == "user" and m.get("content") == "Hello remote endpoint."
                   for m in ((oc.get("body") or {}).get("messages") or [])),
           {"status": st_ec, "reply": rep_ep.get("reply"), "model": rep_ep.get("model"),
            "source": rep_ep.get("model_source"), "call": {"path": oc.get("path"), "auth": oc.get("auth")}})
        ck(checks, "endpoint_chat_reasoning_low_applied",
           rep_ep.get("reasoning") == "low" and rep_ep.get("max_tokens") == tier_low["maxTokens"]
           and (oc.get("body") or {}).get("max_tokens") == tier_low["maxTokens"]
           and ((oc.get("body") or {}).get("chat_template_kwargs") or {}).get("enable_thinking") is True,
           {"reasoning": rep_ep.get("reasoning"), "max_tokens": rep_ep.get("max_tokens"),
            "sent": (oc.get("body") or {}).get("max_tokens")})
        # Endpoint call from coding chat goes through the same client.
        FakeCloudA.calls = []
        st_cc, rep_cep = c.post("/api/coding/chat", {"project_id": pid, "message": "Say hi from coding chat.",
                                                     "tool": "none", "model": f"endpoint:{eid}:remote-a",
                                                     "acceptance": "ask"})
        oc2 = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
        ck(checks, "endpoint_coding_chat_call",
           st_cc == 200 and rep_cep.get("model_source") == "endpoint"
           and rep_cep.get("endpoint_name") == "Remote One" and rep_cep.get("model") == "remote-a"
           and oc2.get("auth") == "Bearer " + secret
           and (oc2.get("body") or {}).get("model") == "remote-a", rep_cep)

        # Edit endpoint: keep saved key when the key field is empty; change model list.
        FakeCloudA.calls = []
        st_eu, ep_upd = c.post("/api/endpoints", {"id": eid, "name": "Remote Two", "base_url": base_v1,
                                                  "key": "", "models": ["remote-b"]})
        ep2 = ep_upd.get("endpoint") or {}
        ck(checks, "endpoint_edited_keeps_key",
           st_eu == 200 and ep2.get("id") == eid and ep2.get("name") == "Remote Two"
           and ep2.get("has_key") is True and ep2.get("key_hint") == "...9988"
           and ep2.get("models") == ["remote-b"] and secret not in json.dumps(ep_upd),
           ep2)
        # Bubba on a non-stack endpoint falls back to Ultra with the plain note.
        FakeCloudA.calls = []
        tier_ultra = cw.thinking_tier("ultra")
        st_bb, rep_bb = c.post("/api/chat", {"message": "Deep answer please.", "tool": "none",
                                             "reasoning": "bubba", "model": f"endpoint:{eid}:remote-b"})
        oc3 = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
        ck(checks, "endpoint_bubba_falls_back_to_ultra",
           st_bb == 200 and rep_bb.get("reasoning") == "ultra"
           and "Bubba extras cannot run on this source" in (rep_bb.get("reasoning_note") or "")
           and "highest real level (ultra)" in (rep_bb.get("reasoning_note") or "")
           and rep_bb.get("max_tokens") == tier_ultra["maxTokens"]
           and (oc3.get("body") or {}).get("max_tokens") == tier_ultra["maxTokens"]
           and rep_bb.get("reasoning_true_top") == "ultra",
           {"status": st_bb, "reasoning": rep_bb.get("reasoning"), "note": rep_bb.get("reasoning_note"),
            "sent": (oc3.get("body") or {}).get("max_tokens"), "want": tier_ultra["maxTokens"]})
        # Own front door on loopback: Bubba reasoning stays Bubba (no fallback note).
        st_eo, ep_own = c.post("/api/endpoints", {"name": "Own Front", "base_url": base_v1,
                                                  "key": secret, "models": ["remote-a"]})
        own = ep_own.get("endpoint") or {}
        own_id = own.get("id") or ""
        orig_ports = svc.own_stack_ports
        try:
            svc.own_stack_ports = frozenset({8080, clouda_port})
            FakeCloudA.calls = []
            tier_bubba = cw.thinking_tier("bubba")
            st_ob, rep_ob = c.post("/api/chat", {"message": "Bubba tier on our front door.", "tool": "none",
                                                 "reasoning": "bubba", "model": f"endpoint:{own_id}:remote-a"})
            oc4 = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
            ck(checks, "endpoint_own_stack_bubba_no_fallback",
               st_ob == 200 and rep_ob.get("reasoning") == "ultra"
               and "Model true top reasoning level: ultra" in (rep_ob.get("reasoning_note") or "")
               and "Bubba extras ran on top" in (rep_ob.get("reasoning_note") or "")
               and len(rep_ob.get("reasoning_extras") or []) >= 4
               and rep_ob.get("max_tokens") == tier_bubba["maxTokens"]
               and (oc4.get("body") or {}).get("max_tokens") == tier_bubba["maxTokens"],
               {"status": st_ob, "reasoning": rep_ob.get("reasoning"), "note": rep_ob.get("reasoning_note")})
        finally:
            svc.own_stack_ports = orig_ports
        ck(checks, "own_stack_detection_loopback_only",
           svc._endpoint_is_own_stack({"base_url": "http://127.0.0.1:8080/v1"}) is True
           and svc._endpoint_is_own_stack({"base_url": "http://127.0.0.1:8081/v1"}) is False
           and svc._endpoint_is_own_stack({"base_url": "https://127.0.0.1:8080/v1"}) is False
           and svc._endpoint_is_own_stack({"base_url": "http://example.test:8080/v1"}) is False)
        # Remove endpoints; model reference then refused.
        st_del1, del_e1 = c.post("/api/endpoints/delete", {"id": own_id})
        st_del2, del_e2 = c.post("/api/endpoints/delete", {"id": eid})
        st_after, rep_after = c.post("/api/chat", {"message": "Gone now.", "tool": "none",
                                                   "model": f"endpoint:{eid}:remote-b"})
        ck(checks, "endpoint_removed_and_model_refused",
           st_del1 == 200 and st_del2 == 200 and del_e2.get("endpoints") == []
           and del_e2.get("models") == [] and st_after == 400
           and "not found" in (rep_after.get("error") or ""), {"del": del_e2, "after": rep_after})
        # The API key never appears in the website logs or the endpoint list response.
        logs_text = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                              for p in (log_path, TEST_DIR / "requests.jsonl") if p.is_file())
        ck(checks, "endpoint_key_never_logged",
           secret not in logs_text and "sk-test-secret" not in logs_text
           and "key=yes" in log_path.read_text(encoding="utf-8", errors="replace"),
           {"log_has_key": secret in logs_text})

        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"WEBSITE COMMANDS RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("WEBSITE COMMANDS ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in servers:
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


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
