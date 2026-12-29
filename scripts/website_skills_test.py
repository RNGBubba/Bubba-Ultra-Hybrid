#!/usr/bin/env python3
"""Pass 107 Skills test (light; no GPU, no real model, temp data only).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp copy of config/ and a temp data folder. Fake local llama-swap and fake
chat-completions compatible endpoint servers answer; the live stack and real website/data
are never touched.

Checks:
  - six built-in starter skills exist with real instruction packs;
  - create, edit, disable, delete own skill; built-in delete refused; built-in reset;
  - matching by message text and by hand (manual id list);
  - auto attach cap (config max_attach, default 3) and manual picks obey the cap;
  - disabled skills are never attached (auto or manual);
  - 02 Chat, 03 Coding, missions, Agent Hub agent chat and endpoint models get the skill text;
  - agent chat and endpoint models without tools still receive the skill text in the prompt;
  - usage rows carry skills and what attached them, and skill text grows prompt tokens;
  - persistence across a fresh service start;
  - the "/" menu lists enabled skills with a Skills badge (Node harness + markers);
  - real website/data is unchanged.

Writes logs/pass107-website-skills-test.txt and .json.
"""
import hashlib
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
import website_data_check as wdc  # noqa: E402
import website_service as web  # noqa: E402

ROOT, LOGS = bp.ROOT, bp.LOGS
OUT_TXT = LOGS / "pass107-website-skills-test.txt"
OUT_JSON = LOGS / "pass107-website-skills-test.json"
TEST_DIR = bp.TEMP / f"_website_skills_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
PROJECTS = TEST_DIR / "projects"
REAL_DATA = ROOT / "website" / "data"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
BUILTINS = ["memory-use", "coding", "agentic-workflow", "sub-agents", "reasoning", "tool-use"]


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
    omit_usage = False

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
        last_user = ""
        for m in msgs:
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user = m["content"]
        if "You are planning a long coding mission" in last_user:
            reply = '["Step one", "Check the goal is complete"]'
        elif "This is a check step for a long coding mission" in last_user:
            reply = "CHECK: PASS"
        elif "Review pass: check your work" in last_user or "Self check: read the user" in last_user:
            reply = "CHECK: PASS"
        else:
            reply = "Skill reply."
        payload = {"id": "fake-1", "object": "chat.completion",
                   "choices": [{"index": 0, "message": {"role": "assistant", "content": reply},
                                "finish_reason": "stop"}]}
        if not type(self).omit_usage:
            payload["usage"] = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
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
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "Endpoint skill reply."},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def system_text(call):
    msgs = (call.get("body") or {}).get("messages") or []
    for m in msgs:
        if m.get("role") == "system":
            return str(m.get("content") or "")
    return ""


def make_service(port, cfg_path, test_dir=None):
    svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                             log_file=(test_dir or TEST_DIR) / "website.log",
                             request_log=(test_dir or TEST_DIR) / "requests.jsonl",
                             pid_file=(test_dir or TEST_DIR) / "pids.json",
                             children_file=(test_dir or TEST_DIR) / "children.json",
                             site_kill_log=(test_dir or TEST_DIR) / "kill.log")
    return svc


def run_node_harness(app_js_path, tmp_dir):
    node = shutil.which("node")
    if not node:
        return None, "node not found"
    harness = tmp_dir / "skills_menu_harness.js"
    harness.write_text(r'''
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('/* COMMANDS-CORE-START */'), b = src.indexOf('/* COMMANDS-CORE-END */');
if (a < 0 || b < 0) { console.error('markers missing'); process.exit(2); }
const ctx = {};
vm.createContext(ctx);
vm.runInContext(src.slice(a, b), ctx);
const commands = [
  {name:'new', kind:'action', hint:'New chat', instructions:'Start.'},
  {name:'plan', kind:'prompt', hint:'Plan a task', instructions:'Plan it.'}
];
const skills = [
  {id:'coding', name:'Coding', description:'Code helper', enabled:true, instructions:'Read first.'},
  {id:'off-one', name:'Off One', description:'Disabled skill', enabled:false, instructions:'Never.'}
];
const list = ctx.cmdMenuList(commands, skills);
const out = {};
out.has_commands = list.some(x => x.name === 'new') && list.some(x => x.name === 'plan');
out.lists_enabled_skill = list.some(x => x.name === 'coding' && x.kind === 'skill' && x.badge === 'Skills');
out.hides_disabled = !list.some(x => x.name === 'off-one');
out.filter_skill = ctx.cmdFilter(list, 'cod').map(x => x.name).join(',') === 'coding';
const idx = list.findIndex(x => x.name === 'coding');
const r = ctx.cmdKeyResult('Enter', {value:'/cod', commands:list, active:ctx.cmdFilter(list, 'cod').findIndex(x => x.name === 'coding')});
out.enter_returns_skill = r.handled && r.skill && r.skill.id === 'coding' && r.close === true;
console.log(JSON.stringify(out));
''', encoding="utf-8")
    proc = subprocess.run([node, str(harness), str(app_js_path)], capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        return None, proc.stderr[-400:]
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1]), ""
    except Exception as e:
        return None, str(e)


def wait_until(fn, timeout=15.0, interval=0.05):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    return last


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    before_hash = wdc.snapshot_hash(wdc.snapshot(REAL_DATA))
    log(f"=== Pass 107 website skills test started {res['started']} ===")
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
        FakeLocal.omit_usage = False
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

        # ---------- builtins ----------
        st, sk, _h = c.req("GET", "/api/skills")
        got = {s["id"]: s for s in (sk.get("skills") or [])}
        ck(checks, "builtin_six_with_instructions",
           st == 200 and all(b in got for b in BUILTINS)
           and all(got[b]["builtin"] is True and got[b]["enabled"] is True
                   and len(got[b]["description"]) > 10 and len(got[b]["instructions"]) > 80
                   and got[b]["keywords"] for b in BUILTINS)
           and sk.get("max_attach") == 3 and (sk.get("dir") or "").endswith("data/skills"),
           {"ids": list(got), "max": sk.get("max_attach")})
        ck(checks, "page_skills_markers",
           all(x in (c.req("GET", "/")[1]) for x in (
               'id="settings-skills"', 'id="skills-list"', 'id="skills-save"', 'id="skills-new"',
               'id="skills-delete"', 'id="skills-reset"', 'id="skills-enabled"',
               'id="chat-skills-picked"', 'id="cw-skills-picked"'))
           and all(x in (c.req("GET", "/app.js")[1]) for x in (
               "/api/skills", "/api/skills/delete", "/api/skills/reset", "cmdMenuList",
               "attachSkill", "skills_attached", "renderSkillsList"))
           and all(x in (c.req("GET", "/styles.css")[1]) for x in (
               ".skills-card", ".skills-row", ".composer-skill-chip")),
           None)
        st_h, html, h_html = c.req("GET", "/")
        ck(checks, "csp_and_no_inline_handlers",
           h_html.get("content-security-policy") == CSP_EXPECTED
           and not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower()
           and len(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)) == 0, None)

        # ---------- create / edit / disable / delete own --------------------
        st_c, created = c.post("/api/skills", {
            "name": "Widget Helper", "description": "Helps with widgets.",
            "keywords": "widget, gadget", "instructions": "Use the widget rules.", "enabled": True})
        wpath = TEST_DATA / "skills" / "widget-helper" / "SKILL.md"
        ck(checks, "create_skill_saved_file",
           st_c == 200 and (created.get("skill") or {}).get("id") == "widget-helper"
           and created["skill"]["builtin"] is False and wpath.is_file()
           and "Use the widget rules." in wpath.read_text(encoding="utf-8"),
           {"status": st_c, "skill": created.get("skill")})
        st_e, edited = c.post("/api/skills", {
            "id": "widget-helper", "name": "Widget Helper", "description": "Edited widget help.",
            "keywords": ["widget", "sprocket"], "instructions": "Edited widget rules.", "enabled": True})
        ck(checks, "edit_skill_persists",
           st_e == 200 and edited["skill"]["description"] == "Edited widget help."
           and "Edited widget rules." in wpath.read_text(encoding="utf-8")
           and "sprocket" in wpath.read_text(encoding="utf-8"),
           {"status": st_e, "skill": edited.get("skill")})
        st_d, dis = c.post("/api/skills", {
            "id": "widget-helper", "name": "Widget Helper", "description": "Edited widget help.",
            "keywords": "widget, sprocket", "instructions": "Edited widget rules.", "enabled": False})
        st_ch, rep_dis = c.post("/api/chat", {"message": "please use a widget", "model": "bubba-4b",
                                              "tool": "none", "reasoning": "low"})
        st_man, rep_man = c.post("/api/chat", {"message": "hello", "model": "bubba-4b", "tool": "none",
                                               "reasoning": "low", "skills": ["widget-helper"]})
        ck(checks, "disabled_never_attached",
           st_d == 200 and dis["skill"]["enabled"] is False
           and not any(x["id"] == "widget-helper" for x in (rep_dis.get("skills_attached") or []))
           and not any(x["id"] == "widget-helper" for x in (rep_man.get("skills_attached") or []))
           and rep_dis.get("ok") is True and rep_man.get("ok") is True,
           {"dis": dis.get("skill"), "auto": rep_dis.get("skills_attached"), "manual": rep_man.get("skills_attached")})
        st_del, del_res = c.post("/api/skills/delete", {"id": "widget-helper"})
        ck(checks, "delete_own_skill",
           st_del == 200 and not (TEST_DATA / "skills" / "widget-helper").exists()
           and not any(s["id"] == "widget-helper" for s in (del_res.get("skills") or [])),
           {"status": st_del, "error": del_res.get("error")})
        st_bd, bd = c.post("/api/skills/delete", {"id": "coding"})
        ck(checks, "builtin_delete_refused", st_bd == 400 and "built-in" in (bd.get("error") or "").lower(),
           {"status": st_bd, "error": bd.get("error")})
        c.post("/api/skills", {"id": "coding", "name": "Coding", "description": "Edited.",
                               "keywords": "code", "instructions": "Edited coding text.", "enabled": False})
        st_r, reset = c.post("/api/skills/reset", {"id": "coding"})
        ck(checks, "builtin_reset_restores_default",
           st_r == 200 and reset["skill"]["enabled"] is True
           and "Read the relevant files" in reset["skill"]["instructions"]
           and "Edited coding text." not in reset["skill"]["instructions"],
           {"status": st_r, "skill": reset.get("skill")})

        # ---------- matching by message ----------
        FakeLocal.calls = []
        st_m, rep_m = c.post("/api/chat", {"message": "Please debug this function traceback error",
                                           "model": "bubba-4b", "tool": "none", "reasoning": "low"})
        att_m = rep_m.get("skills_attached") or []
        created_sys = system_text(FakeLocal.calls[-1]) if FakeLocal.calls else ""
        ck(checks, "auto_match_by_message_and_prompt",
           st_m == 200 and any(a["id"] == "coding" and a["source"] == "auto" for a in att_m)
           and "## Skill: Coding" in created_sys and "Read the relevant files" in created_sys
           and "Coding (auto)" in (rep_m.get("skills_note") or ""),
           {"attached": att_m, "sys_has": "## Skill: Coding" in created_sys})

        # ---------- matching by hand ----------
        FakeLocal.calls = []
        st_mh, rep_mh = c.post("/api/chat", {"message": "hello", "model": "bubba-4b", "tool": "none",
                                             "reasoning": "low", "skills": ["memory-use"]})
        att_mh = rep_mh.get("skills_attached") or []
        sys_mh = system_text(FakeLocal.calls[-1]) if FakeLocal.calls else ""
        ck(checks, "manual_match_by_hand",
           st_mh == 200 and any(a["id"] == "memory-use" and a["source"] == "manual" for a in att_mh)
           and "## Skill: Memory Use" in sys_mh and "memory_search" in sys_mh,
           {"attached": att_mh})

        # ---------- cap ----------
        for i, nm in enumerate(["Zephyr One", "Zephyr Two", "Zephyr Three", "Zephyr Four"]):
            c.post("/api/skills", {"name": nm, "description": f"Zephyr helper {i}.",
                                   "keywords": "zephyr", "instructions": f"Zephyr rule {i}."})
        st_cap, rep_cap = c.post("/api/chat", {"message": "zephyr zephyr zephyr zephyr", "model": "bubba-4b",
                                               "tool": "none", "reasoning": "low"})
        att_cap = rep_cap.get("skills_attached") or []
        st_capm, rep_capm = c.post("/api/chat", {"message": "hello", "model": "bubba-4b", "tool": "none",
                                                 "reasoning": "low",
                                                 "skills": ["memory-use", "coding", "reasoning", "tool-use"]})
        att_capm = rep_capm.get("skills_attached") or []
        ck(checks, "attach_cap_max_three",
           st_cap == 200 and len(att_cap) == 3 and all(a["id"].startswith("zephyr-") for a in att_cap)
           and st_capm == 200 and len(att_capm) == 3 and len({a["id"] for a in att_capm}) == 3,
           {"auto": att_cap, "manual": att_capm})
        for nm in ["zephyr-one", "zephyr-two", "zephyr-three", "zephyr-four"]:
            c.post("/api/skills/delete", {"id": nm})

        # ---------- coding chat ----------
        st_pc, pc = c.post("/api/coding/projects/create", {"parent": str(PROJECTS), "name": "skillproj"})
        pid = (pc.get("project") or {}).get("id") if st_pc == 200 else None
        FakeLocal.calls = []
        st_cc, rep_cc = c.post("/api/coding/chat", {
            "project_id": pid, "message": "Please debug this function error", "model": "bubba-4b-coding",
            "tool": "none", "acceptance": "auto", "thinking": "low", "skills": ["reasoning"]})
        att_cc = rep_cc.get("skills_attached") or []
        sys_cc = system_text(FakeLocal.calls[-1]) if FakeLocal.calls else ""
        ck(checks, "coding_chat_attaches_skills",
           st_cc == 200 and st_pc == 200
           and any(a["id"] == "reasoning" and a["source"] == "manual" for a in att_cc)
           and any(a["id"] == "coding" and a["source"] == "auto" for a in att_cc)
           and "## Skill: Coding" in sys_cc and "## Skill: Reasoning" in sys_cc,
           {"status": st_cc, "attached": att_cc, "error": rep_cc.get("error")})

        # ---------- endpoint model without tools still gets skill text ----------
        st_ep, ep = c.post("/api/endpoints", {"name": "Skill API", "base_url": f"http://127.0.0.1:{ep_port}/v1",
                                              "key": "", "models": ["remote-a"]})
        eid = (ep.get("endpoint") or {}).get("id") or ""
        FakeEndpoint.calls = []
        st_ec, rep_ec = c.post("/api/chat", {
            "message": "hello there", "model": f"endpoint:{eid}:remote-a", "tool": "none",
            "reasoning": "low", "skills": ["memory-use"]})
        sys_ec = system_text(FakeEndpoint.calls[-1]) if FakeEndpoint.calls else ""
        ck(checks, "endpoint_model_gets_skill_text",
           st_ep == 200 and st_ec == 200 and rep_ec.get("model_source") == "endpoint"
           and "## Skill: Memory Use" in sys_ec
           and any(a["id"] == "memory-use" and a["source"] == "manual"
                   for a in (rep_ec.get("skills_attached") or [])),
           {"status": st_ec, "sys_has": "## Skill: Memory Use" in sys_ec, "attached": rep_ec.get("skills_attached")})

        # ---------- Agent Hub agent chat ----------
        FakeLocal.calls = []
        st_ac, rep_ac = c.post("/api/agents/chat", {"agent_id": "code", "message": "debug this error",
                                                    "skills": ["memory-use"]})
        sys_ac = system_text(FakeLocal.calls[-1]) if FakeLocal.calls else ""
        ck(checks, "agent_chat_attaches_skills",
           st_ac == 200 and "## Skill: Memory Use" in sys_ac
           and any(a["id"] == "memory-use" for a in (rep_ac.get("skills_attached") or [])),
           {"status": st_ac, "attached": rep_ac.get("skills_attached"), "error": rep_ac.get("error")})

        # ---------- mission use ----------
        FakeLocal.calls = []
        st_ms, ms = c.post("/api/coding/mission/start", {
            "project_id": pid, "goal": "check the skill pack", "model": "bubba-4b-coding",
            "acceptance": "auto", "thinking": "low", "skills": ["reasoning"]})

        def mission_done():
            stt, d, _h = c.req("GET", f"/api/coding/mission/state?id={pid}")
            m = (d or {}).get("mission") or {}
            return m if m.get("status") in ("done", "failed", "cancelled") else None

        done = wait_until(mission_done)
        mission_calls = [x for x in FakeLocal.calls]
        mission_sys = [system_text(x) for x in mission_calls]
        usage_rows = []
        ufile = TEST_DATA / "usage" / "usage.jsonl"
        if ufile.is_file():
            for line in ufile.read_text(encoding="utf-8").splitlines():
                try:
                    usage_rows.append(json.loads(line))
                except Exception:
                    pass
        mission_usage = [r for r in usage_rows if r.get("source") == "Missions"]
        ck(checks, "mission_attaches_skills_and_usage",
           st_ms == 200 and done and done.get("status") == "done"
           and any("## Skill: Reasoning" in s for s in mission_sys)
           and any("Reasoning" in (r.get("skills") or []) and "manual" in (r.get("skill_source") or "")
                   for r in mission_usage),
           {"status": st_ms, "done": (done or {}).get("status"),
            "sys_hit": any("## Skill: Reasoning" in s for s in mission_sys),
            "usage": mission_usage[-3:], "error": ms.get("error")})

        # ---------- usage rows marked and skill text counted in prompt tokens ----------
        chat_rows = [r for r in usage_rows if r.get("source") == "Chat" and r.get("skills")]
        ck(checks, "usage_rows_marked_with_skill",
           any("Coding" in r.get("skills", []) and r.get("skill_source") == "auto" for r in chat_rows)
           and any("Memory Use" in r.get("skills", []) and r.get("skill_source") == "manual" for r in chat_rows),
           chat_rows[-4:])
        FakeLocal.omit_usage = True
        FakeLocal.calls = []
        c.post("/api/chat", {"message": "plain hello", "model": "bubba-4b", "tool": "none", "reasoning": "low"})
        c.post("/api/chat", {"message": "plain hello", "model": "bubba-4b", "tool": "none",
                             "reasoning": "low", "skills": ["memory-use"]})
        FakeLocal.omit_usage = False
        est_rows = svc.usage_counter.rows()
        est_chat = [r for r in est_rows if r.get("source") == "Chat" and r.get("reported") is False
                    and r.get("model") == "bubba-4b"]
        no_skill = est_chat[-2] if len(est_chat) >= 2 else {}
        with_skill = est_chat[-1] if len(est_chat) >= 1 else {}
        ck(checks, "skill_text_counted_in_prompt_tokens",
           no_skill and with_skill and with_skill.get("skills") == ["Memory Use"]
           and with_skill.get("prompt_tokens", 0) > no_skill.get("prompt_tokens", 0) + 30,
           {"without": no_skill.get("prompt_tokens"), "with": with_skill.get("prompt_tokens")})

        # ---------- persistence across fresh service start ----------
        st_ps, ps = c.post("/api/skills", {"name": "Persist Me", "description": "Kept on disk.",
                                           "keywords": "persist", "instructions": "Stay saved."})
        port2 = pick_port()
        svc2 = target = None
        try:
            cfg2 = TEST_CONFIG / "website2.json"
            c2_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            c2_cfg["service"]["port"] = port2
            cfg2.write_text(json.dumps(c2_cfg, indent=2), encoding="utf-8")
            svc2 = make_service(port2, cfg2, test_dir=TEST_DIR / "svc2")
            listed = svc2.list_skills()
            pskill = [s for s in listed["skills"] if s["id"] == "persist-me"]
            ck(checks, "skills_persist_fresh_service",
               st_ps == 200 and pskill and pskill[0]["instructions"] == "Stay saved.",
               {"status": st_ps, "found": bool(pskill)})
        finally:
            if svc2 is not None:
                try:
                    svc2.missions.shutdown()
                except Exception:
                    pass

        # ---------- "/" menu lists skills (Node harness + markers) ----------
        node_res, node_err = run_node_harness(ROOT / "website" / "app.js", TEST_DIR)
        ck(checks, "slash_menu_lists_skills",
           node_res is not None and node_res.get("has_commands") and node_res.get("lists_enabled_skill")
           and node_res.get("hides_disabled") and node_res.get("filter_skill") and node_res.get("enter_returns_skill"),
           {"node": node_res, "err": node_err})
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        ck(checks, "slash_menu_uses_skills_and_badge",
           "menuCommandsAndSkills()" in app_js and "el('span', { class: 'cmd-badge' }, 'Skills')" in app_js
           and "cmdMenuList(state.commands || [], state.skills || [])" in app_js, None)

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
        try:
            svc.missions.shutdown()
        except Exception:
            pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    lines.append("WEBSITE SKILLS RESULT: " + str(res.get("result")))
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
