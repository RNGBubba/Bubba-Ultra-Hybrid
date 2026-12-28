#!/usr/bin/env python3
"""Pass 141 test: editable agents list, templates in create, compact normal chat.

No model load, no GPU work. Starts the real website handler in-process on a free
temp port with temp data, fake tool and fake model servers, and checks:
  1. Add an agent (name, role, job, model, reasoning, own agents.md text,
     memory/J-Space/graph options) and it shows in the list and pickers.
  2. Delete an agent after one short confirm; memory store and chat files stay.
  3. The last agent is refused, so the list cannot become empty.
  4. Templates live in code and restore a deleted template from the create screen.
  5. Orchestration and delegation use the agents list: added agent selectable,
     deleted agent gone from orchestration, sub-agents and pickers.
  6. Compact normal chat composer layout at 430, 390, 1366 and 1920 wide
     (markers, CSS and the real browser QA JSON).

Writes logs/pass141-test.txt and logs/pass141-test.json.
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
import freedive_orchestrator as fo  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass141-test.txt"
OUT_JSON = LOGS / "pass141-test.json"
QA_JSON = LOGS / "pass141-browser.json"
TEST_DIR = bp.TEMP / f"_pass141_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEMPLATE_NAMES = ["Brain", "Code", "Reviewer", "QA", "Critic", "User Tester",
                  "Security", "Vulnerability Checker"]
WIDTHS = ["430x900", "390x844", "1366x768", "1920x1080"]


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
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)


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
        self._send(200, {"ok": True, "results": []})


class FakeModel(http.server.BaseHTTPRequestHandler):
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
        type(self).calls.append(body)
        self._send(200, {
            "id": "fake-1", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Pass 141 reply."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    line = ("[PASS] " if cond else "[FAIL] ") + name
    if not cond and detail is not None:
        line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
    print(line, flush=True)


def main():
    lines = []
    checks = {}
    res = {"started": now(), "checks": checks}
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 141 test started {res['started']} ===")
    servers = []
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)

        tool_port = pick_port()
        srv_tools = sg.LocalHTTPServer(("127.0.0.1", tool_port), FakeTools)
        threading.Thread(target=srv_tools.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_tools)
        model_port = pick_port()
        srv_model = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=srv_model.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_model)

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
        svc._resource_probe = lambda: {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)

        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")

        # ---------- 1. add an agent ----------
        st, listed0 = c.req("GET", "/api/agents")
        tpls = listed0.get("templates") or []
        ck(checks, "templates_live_in_code_and_always_available",
           st == 200 and all(n in [t.get("name") for t in tpls] for n in TEMPLATE_NAMES)
           and all(t.get("source") == "code" for t in tpls)
           and "app code" in (listed0.get("template_source") or "")
           and "templates live in the app code" in html.lower(),
           {"names": [t.get("name") for t in tpls]})
        st, added = c.post("/api/agents/add", {
            "name": "Field Helper", "role": "Helper", "job": "Help with live checks",
            "model": "auto", "reasoning": "low",
            "text": "# Field Helper\n\nRole: Helper\n\n## Job\n\nHelp with live checks.\n",
            "memory": True, "jspace": True, "graph": False})
        added_agent = added.get("agent") or {}
        added_id = added_agent.get("id")
        md_path = TEST_DATA / "agents" / str(added_id) / "agents.md"
        meta_path = TEST_DATA / "agents" / str(added_id) / "agents.json"
        ck(checks, "add_agent_creates_entry_and_files",
           st == 200 and added_id == "custom_field_helper"
           and added_agent.get("name") == "Field Helper" and added_agent.get("role") == "Helper"
           and added_agent.get("model") == "auto" and added_agent.get("reasoning") == "low"
           and md_path.is_file() and "Help with live checks." in md_path.read_text(encoding="utf-8")
           and meta_path.is_file() and len(added.get("agents") or []) == 9,
           {"status": st, "id": added_id, "agents": len(added.get("agents") or [])})
        ck(checks, "add_agent_options_saved",
           json.loads(meta_path.read_text(encoding="utf-8")).get("options") ==
           {"memory": True, "jspace": True, "graph": False})
        st_gen, gen = c.post("/api/agents/add", {
            "name": "Graph Watcher", "role": "Watcher", "job": "Watch linked notes",
            "model": "auto", "reasoning": "medium", "text": "",
            "memory": False, "jspace": False, "graph": True})
        gen_text = ((gen.get("agent") or {}).get("text") or "")
        ck(checks, "add_agent_builds_text_from_role_job_options",
           st_gen == 200 and "# Graph Watcher" in gen_text and "Watch linked notes" in gen_text
           and "Use the graph" in gen_text and "Memory can hold old facts" not in gen_text
           and "Use J-Space" not in gen_text,
           {"text": gen_text[:200]})
        gen_id = (gen.get("agent") or {}).get("id")
        st_bad, _bad = c.post("/api/agents/add", {"name": "", "role": "X"})
        ck(checks, "add_agent_refuses_empty_name", st_bad == 400)

        # create screen markers in page
        ck(checks, "create_screen_html_markers",
           all(x in html for x in ('id="agents-add"', 'id="agents-create"', 'id="agents-template-picks"',
                                   'id="agents-template-source"', 'id="agents-new-name"', 'id="agents-new-role"',
                                   'id="agents-new-job"', 'id="agents-new-model"', 'id="agents-new-reasoning"',
                                   'id="agents-new-text"', 'id="agents-new-memory"', 'id="agents-new-jspace"',
                                   'id="agents-new-graph"', 'id="agents-new-save"', 'id="agents-new-cancel"'))
           and all(x in app_js for x in ("renderAgentTemplates", "applyAgentTemplate", "openAgentCreate",
                                         "/api/agents/add", "/api/agents/delete", "askDeleteAgent")))
        ck(checks, "pick_buttons_render_from_templates",
           "const tpls = state.agentTemplates || [];" in app_js
           and "el('button', { type: 'button', class: 'agents-template-pick'" in app_js
           and "state.agentTemplates = Array.isArray(res.templates)" in app_js)

        # ---------- 2. added agent in pickers and orchestration ----------
        st_p, listedp = c.req("GET", "/api/agents")
        ids_now = [a.get("id") for a in (listedp.get("agents") or [])]
        ck(checks, "added_agents_in_agents_list",
           added_id in ids_now and gen_id in ids_now and ids_now[:8] ==
           ["brain", "code", "reviewer", "qa", "critic", "user_tester", "security", "vulnerability_checker"],
           {"ids": ids_now})
        ck(checks, "picker_reads_agents_list_no_second_copy",
           "for (const a of (state.agents || []))" in app_js
           and "state.agents = Array.isArray(res.agents) ? res.agents : [];" in app_js
           and "fillAgentPickers();" in app_js[app_js.find("async function loadAgents"):]
           and app_js.count("/api/agents") >= 4)
        choices = svc._agent_choices()
        ck(checks, "orchestration_choices_include_added_agent",
           any(x["id"] == added_id and x["name"] == "Field Helper" for x in choices)
           and fo.pick_agent("Ask Field Helper to check this", choices) == added_id,
           {"choices": [x["id"] for x in choices][-4:]})
        # Real orchestration through the service with the fake model.
        FakeModel.calls = []
        svc.orchestrator.planner = lambda goal: [{"text": "Ask Field Helper to check this"}]
        st_o, ores = c.post("/api/freedive/orchestrate", {"goal": "Ask Field Helper to check this"})
        orows = ores.get("delegation_rows") or []
        ck(checks, "orchestrate_runs_added_agent",
           st_o == 200 and ores.get("ok") is True and len(orows) == 1
           and orows[0].get("agent") == added_id
           and orows[0].get("status") == "done"
           and FakeModel.calls and "Field Helper" in (json.dumps(ores) + str(FakeModel.calls[0].get("messages"))[:2000] or ""),
           {"rows": orows, "calls": len(FakeModel.calls)})
        # Delegation (sub-agent in chat) with the added agent.
        FakeModel.calls = []
        st_sub, sub_res = c.post("/api/chat", {"message": "Help me.", "model": "auto", "reasoning": "auto",
                                               "tool": "none", "subagent": added_id})
        ck(checks, "delegation_uses_added_agent",
           st_sub == 200 and sub_res.get("agent") == "Field Helper"
           and "used Agent Hub agent Field Helper" in (sub_res.get("agent_note") or ""),
           {"note": sub_res.get("agent_note")})
        # Direct agent chat with the added agent.
        FakeModel.calls = []
        st_ac, acres = c.post("/api/agents/chat", {"agent_id": added_id, "message": "Check this."})
        ck(checks, "added_agent_chat_works",
           st_ac == 200 and acres.get("ok") is True and (acres.get("agent") or {}).get("id") == added_id
           and acres.get("fallback") is False and bool(FakeModel.calls), {"status": st_ac})

        # ---------- 3. delete with confirm; memory store and chat files stay ----------
        mem_path = TEST_DATA / "memory" / f"agent-{added_id}.md"
        chat_path = TEST_DATA / "chat" / f"agent-{added_id}.jsonl"
        mem_path.parent.mkdir(parents=True, exist_ok=True)
        chat_path.parent.mkdir(parents=True, exist_ok=True)
        mem_path.write_text("remembered fact\n", encoding="utf-8")
        chat_path.write_text('{"role":"user","content":"hi"}\n', encoding="utf-8")
        st_d, deleted = c.post("/api/agents/delete", {"id": added_id})
        ck(checks, "delete_agent_removes_from_list",
           st_d == 200 and deleted.get("deleted") == added_id
           and not any(a.get("id") == added_id for a in (deleted.get("agents") or []))
           and not (TEST_DATA / "agents" / added_id).exists()
           and "memory store" in (deleted.get("note") or ""),
           {"status": st_d, "note": deleted.get("note")})
        ck(checks, "delete_agent_keeps_memory_store_and_chat_files",
           mem_path.is_file() and mem_path.read_text(encoding="utf-8").strip() == "remembered fact"
           and chat_path.is_file() and "hi" in chat_path.read_text(encoding="utf-8"))
        ck(checks, "delete_agent_confirm_text_and_dialog_hooks",
           "cwOpenConfirm({" in app_js and "Its memory store stays, and its saved chat files stay." in app_js
           and "and its saved chat files stay." in app_js
           and "Warning: this is the last agent." in app_js
           and "orchestrate needs at least one agent" in app_js
           and "class: 'agents-row-del'" in app_js
           and "data-agent-id" in app_js)
        # deleted agent gone from delegation, pickers/list, orchestration choices
        choices2 = svc._agent_choices()
        ck(checks, "deleted_agent_gone_from_choices",
           not any(x["id"] == added_id for x in choices2))
        FakeModel.calls = []
        st_sub2, sub2 = c.post("/api/chat", {"message": "Help me.", "model": "auto", "reasoning": "auto",
                                             "tool": "none", "subagent": added_id})
        ck(checks, "deleted_agent_not_in_delegation",
           st_sub2 == 200 and "was not found" in (sub2.get("agent_note") or "")
           and "built-in template were used" in (sub2.get("agent_note") or ""),
           {"note": sub2.get("agent_note")})
        # deleted agent asked for orchestration falls back to a remaining agent
        step_res = svc._orchestrator_agent({"agent": added_id, "text": "hi"})
        ck(checks, "deleted_agent_not_run_by_orchestrator",
           step_res.get("ok") is True and step_res.get("agent") != added_id and step_res.get("agent") in choices2_ids(choices2),
           {"agent": step_res.get("agent")})

        # ---------- 4. template restore ----------
        st_dq, del_qa = c.post("/api/agents/delete", {"id": "qa"})
        names_after = [a.get("name") for a in (del_qa.get("agents") or [])]
        ck(checks, "deleted_template_disappears_but_stays_in_code_list",
           st_dq == 200 and "QA" not in names_after
           and any(t.get("id") == "qa" and t.get("name") == "QA" for t in (del_qa.get("templates") or [])),
           {"names": names_after})
        qa_tpl = next(t for t in (del_qa.get("templates") or []) if t.get("id") == "qa")
        st_rs, restored = c.post("/api/agents/add", {
            "name": qa_tpl["name"], "role": qa_tpl["role"], "job": qa_tpl["job"],
            "model": qa_tpl["model"], "reasoning": qa_tpl["reasoning"], "text": qa_tpl["text"],
            "memory": True, "jspace": True, "graph": True})
        restored_agent = restored.get("agent") or {}
        ck(checks, "template_restored_from_create_pick",
           st_rs == 200 and restored_agent.get("name") == "QA"
           and restored_agent.get("text", "").strip() == qa_tpl.get("text", "").strip()
           and restored_agent.get("id") == "custom_qa"
           and any(a.get("name") == "QA" for a in (restored.get("agents") or []))
           and any(t.get("id") == "qa" for t in (restored.get("templates") or [])),
           {"status": st_rs, "id": restored_agent.get("id")})

        # ---------- 5. empty-list refusal ----------
        st_l, listed_l = c.req("GET", "/api/agents")
        remaining = [a.get("id") for a in (listed_l.get("agents") or [])]
        refusals = []
        for aid in remaining[1:]:
            st_x, _x = c.post("/api/agents/delete", {"id": aid})
            if st_x != 200:
                refusals.append((aid, st_x))
        st_last_list, listed_last = c.req("GET", "/api/agents")
        last_id = (listed_last.get("agents") or [{}])[0].get("id")
        st_ref, ref = c.post("/api/agents/delete", {"id": last_id})
        ck(checks, "empty_list_refused_and_last_agent_kept",
           not refusals and len(listed_last.get("agents") or []) == 1
           and st_ref == 400 and "orchestrate" in str(ref.get("error", "")).lower()
           and "cannot be empty" in str(ref.get("error", ""))
           and len((svc.agents.list_agents().get("agents") or [])) == 1,
           {"last": last_id, "status": st_ref, "error": ref.get("error")})
        ck(checks, "delete_last_agent_refusal_client_warns",
           "this is the last agent" in app_js and "Delete will be refused." in app_js)
        # Put a couple of agents back for the docs/QA state checks.
        c.post("/api/agents/add", {"name": "Brain", "role": "Brain", "job": "Plan", "model": "auto",
                                   "reasoning": "high", "text": "", "memory": True, "jspace": True, "graph": True})

        # ---------- 6. compact normal chat composer ----------
        form_at = html.find('id="chat-form"')
        form_html = html[form_at:html.find("</form>", form_at)]
        main_at = form_html.find('id="chat-main-row"')
        main_end = form_html.find("</div>", form_html.find('id="chat-send"', main_at))
        main_html = form_html[main_at:main_end]
        fold_at = form_html.find('id="chat-more"')
        fold_html = form_html[fold_at:]
        ck(checks, "chat_main_row_only_mode_model_reasoning_send",
           all(x in main_html for x in ('id="chat-mode"', 'id="chat-model"', 'id="chat-reasoning"', 'id="chat-send"'))
           and not any(x in main_html for x in ('id="chat-agent"', 'id="chat-tool"', 'id="chat-project"',
                                                'id="chat-acceptance"', 'id="chat-token-limit"',
                                                'id="chat-freedive-toggle"', 'id="chat-orchestrate"',
                                                'id="chat-browser-btn"', 'id="chat-computer-btn"',
                                                'id="chat-cmd-edit-toggle"', 'id="chat-stop"')),
           {"main": main_html[:300]})
        ck(checks, "chat_more_fold_closed_with_every_other_control",
           '<details id="chat-more" class="cw-more">' in form_html
           and all(x in fold_html for x in ('id="chat-agent"', 'id="chat-tool"', 'id="chat-project"',
                                            'id="chat-acceptance"', 'id="chat-token-limit"',
                                            'id="chat-freedive-toggle"', 'id="chat-orchestrate"',
                                            'id="chat-orchestrate-why"', 'id="chat-browser-btn"',
                                            'id="chat-computer-btn"', 'id="chat-cmd-edit-toggle"',
                                            'id="chat-stop"', 'id="chat-mode-hint"', 'id="chat-mode-edit"',
                                            'id="chat-reasoning-note"', 'id="chat-model-fit"',
                                            'id="chat-model-note"', 'id="chat-pick-again"',
                                            'id="chat-skills-picked"')),
           {"fold": fold_html[:300]})
        ck(checks, "chat_hints_not_duplicated",
           html.count('id="chat-mode-hint"') == 1
           and html.count('id="chat-model-note"') == 1
           and html.count('id="chat-reasoning-note"') == 1
           and 'id="chat-main-row"' in html)
        ck(checks, "chat_compact_css_four_widths",
           "#chat-form .chat-main-row { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.95fr) minmax(0, 0.95fr) auto;" in css
           and "#chat-form .chat-main-row .chat-send { min-width: 54px;" in css
           and ".chat-messages { min-height: 160px; }" in css
           and "grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.9fr) minmax(0, 0.9fr) auto; gap: 3px;" in css
           and ".chat-messages { min-height: 140px; }" in css)
        qa = json.loads(QA_JSON.read_text(encoding="utf-8")) if QA_JSON.is_file() else {}
        ck(checks, "browser_qa_pass141_ok_and_console_clean",
           qa.get("ok") is True and qa.get("console_errors") == []
           and all(f"chat-141-{w}.png" in
                   " ".join(str(s.get("file", "")) for s in (qa.get("shots") or []))
                   and f"chat-141-{w}-more.png" in
                   " ".join(str(s.get("file", "")) for s in (qa.get("shots") or []))
                   for w in WIDTHS),
           {"ok": qa.get("ok"), "errors": qa.get("console_errors"), "shots": len(qa.get("shots") or [])})
        ck(checks, "browser_qa_agents_flows",
           (qa.get("agents") or {}).get("added", {}).get("inList") is True
           and (qa.get("agents") or {}).get("added", {}).get("inChatPicker") is True
           and (qa.get("agents") or {}).get("deleted", {}).get("goneFromList") is True
           and (qa.get("agents") or {}).get("templateRestore", {}).get("restoredInList") is True)
        for name in WIDTHS:
            d = (qa.get("details") or {}).get(name) or {}
            closed = d.get("closed") or {}
            more = d.get("more") or {}
            reach = more.get("reach") or {}
            ck(checks, f"chat_{name}_compact_and_send_visible",
               d.get("ready") is True
               and closed.get("mainRowLabels") == ["Mode", "Model", "Reasoning", "Send"]
               and closed.get("moreOpen") is False and closed.get("moreBodyVisible") is False
               and closed.get("sendInView") is True and closed.get("sendNotClipped") is True
               and closed.get("sideways") is False
               and ((closed.get("messages") or {}).get("h") or 0) >= 140
               and more.get("moreOpen") is True and more.get("moreBodyVisible") is True
               and reach.get("allVisible") is True and reach.get("lastReachable") is True,
               {"labels": closed.get("mainRowLabels"), "send": closed.get("sendInView"),
                "more": more.get("moreBodyVisible"), "reach": reach})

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
        log(res["traceback"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    lines.append(f"PASS 141 RESULT: {res.get('result')}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"pass141_test: {res.get('passed', 0)}/{res.get('total', 0)} checks, result {res.get('result')}")
    return 0 if res.get("result") == "PASS" else 1


def choices2_ids(choices):
    return {x["id"] for x in choices} | {"brain"}


if __name__ == "__main__":
    sys.exit(main())
