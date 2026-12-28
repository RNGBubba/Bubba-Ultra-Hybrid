#!/usr/bin/env python3
"""Pass 105 Agent Hub test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder, fake memory/graph tool services and a fake llama-swap
model server. The live stack is never called. Temp files live under tmp/ and are
removed at the end.

Checks:
  - eight preset agents exist, each with its own agents/<id>/agents.md file,
    a model pick and a reasoning tier; none are empty on first run;
  - the "!" template badge is on while any agent has template text and clears
    once every agent is edited; editing one agent clears it for that agent;
  - Reset restores the template text and default model/tier;
  - agent chat uses that agent's own model and reasoning tier;
  - a missing hub falls back to the current model plus built-in template and
    says so in the meta note; a hub pick works as a sub-agent in 02 Chat;
  - page markers, CSP, no inline script/handler and data/agents never served.

Writes logs/pass105-website-agents-test.txt and .json.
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
import agent_hub as ah  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass105-website-agents-test.txt"
OUT_JSON = LOGS / "pass105-website-agents-test.json"
TEST_DIR = bp.TEMP / f"_website_agents_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
AGENTS8 = ["brain", "code", "reviewer", "qa", "critic", "user_tester", "security", "vulnerability_checker"]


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
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Agent reply."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    log(f"=== Pass 105 website agents test started {res['started']} ===")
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
        log(f"temp site port {port}, fake model {model_port}, fake tools {tool_port}")

        # ---------- page markers, CSP, data guard ----------
        st_html, html, h_html = c.req("GET", "/")
        st_app, app_js, _h = c.req("GET", "/app.js")
        st_css, css, _h = c.req("GET", "/styles.css")
        ck(checks, "page_loaded_csp", st_html == 200 and st_app == 200 and st_css == 200
           and h_html.get("content-security-policy") == CSP_EXPECTED)
        ck(checks, "page_agents_markers",
           all(x in html for x in ('id="tab-agents"', 'href="#agents"', 'id="agents"',
                                   'id="agents-badge"', 'id="agents-list"', 'id="agents-model"',
                                   'id="agents-reasoning"', 'id="agents-text"', 'id="agents-save"',
                                   'id="agents-reset"', 'id="agents-chat-form"', 'id="agents-chat-input"',
                                   'id="chat-agent"', 'id="cw-chat-agent"', 'id="agents-role-input"', '<i>04</i>', 'Agents')))
        ck(checks, "app_js_agents_markers",
           all(x in app_js for x in ("/api/agents", "/api/agents/save", "/api/agents/reset",
                                     "/api/agents/chat", "loadAgents", "renderAgentEditor",
                                     "agents-badge", "fillAgentPickers", "loadAgentChat",
                                     "agents-chat-stop", "/api/chat/stop", "/api/chat/delete",
                                     "on template", "All edited")))
        # Pass 133: neutral template wording, no alarm bang, Stop button present.
        ck(checks, "neutral_template_ui_markers",
           '>Template</span>' in html and 'id="agents-chat-stop"' in html
           and "Not customized yet" not in app_js and "not customized yet" not in app_js
           and "agents-bang" not in app_js,
           {"has_stop": 'id="agents-chat-stop"' in html})
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower()
           and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html))
        ck(checks, "agents_data_never_served",
           c.req("GET", "/data/agents/brain/agents.md")[0] == 404)

        # ---------- eight agents ready from templates ----------
        st, data, _h = c.req("GET", "/api/agents")
        agents = data.get("agents") or []
        ids = [a.get("id") for a in agents]
        ck(checks, "eight_agents_present",
           st == 200 and data.get("ok") is True and ids == AGENTS8 and len(agents) == 8,
           {"ids": ids})
        files_ok = True
        meta_ok = True
        for a in agents:
            md = TEST_DATA / "agents" / a["id"] / "agents.md"
            if not md.is_file() or len(md.read_text(encoding="utf-8").strip()) < 40:
                files_ok = False
            if not a.get("model") or not a.get("reasoning") or not a.get("name") or not a.get("role"):
                meta_ok = False
            if a.get("is_template") is not True:
                meta_ok = False
        ck(checks, "agents_have_md_files", files_ok, {"dir": str(TEST_DATA / "agents")})
        ck(checks, "agents_have_model_and_tier", meta_ok)
        ck(checks, "template_badge_on_first_run",
           data.get("badge") is True and data.get("template_count") == 8
           and sorted(data.get("template_ids") or []) == sorted(AGENTS8), data.get("template_ids"))

        # ---------- edit clears the badge for that agent ----------
        st_s, saved = c.post("/api/agents/save", {
            "id": "brain", "model": "bubba-4b", "reasoning": "high",
            "text": "# Brain\n\nCustom planner text that is not the template.\n"})
        brain = saved.get("agent") or {}
        ck(checks, "edit_saves_model_tier_and_text",
           st_s == 200 and brain.get("model") == "bubba-4b" and brain.get("reasoning") == "high"
           and brain.get("is_template") is False
           and (TEST_DATA / "agents" / "brain" / "agents.md").read_text(encoding="utf-8").startswith("# Brain\n\nCustom"),
           {"status": st_s, "agent": {k: brain.get(k) for k in ("model", "reasoning", "is_template")}})
        ck(checks, "badge_clears_per_agent",
           saved.get("badge") is True and saved.get("template_count") == 7
           and "brain" not in (saved.get("template_ids") or []), saved.get("template_ids"))
        st_bm, _bad = c.post("/api/agents/save", {"id": "brain", "model": "nope-model"})
        st_br, _badr = c.post("/api/agents/save", {"id": "brain", "reasoning": "wild"})
        ck(checks, "bad_model_and_tier_refused", st_bm == 400 and st_br == 400)
        # Edit all remaining agents and check the badge clears fully.
        for aid in AGENTS8:
            if aid == "brain":
                continue
            st_e, _ = c.post("/api/agents/save", {"id": aid, "text": f"# {aid}\n\nEdited text for this agent.\n"})
            if st_e != 200:
                break
        st_all, all_data, _h = c.req("GET", "/api/agents")
        ck(checks, "badge_clears_when_all_edited",
           st_all == 200 and all_data.get("badge") is False and all_data.get("template_count") == 0,
           {"count": all_data.get("template_count")})

        # ---------- Reset restores the template ----------
        st_r, reset = c.post("/api/agents/reset", {"id": "brain"})
        ra = reset.get("agent") or {}
        ck(checks, "reset_restores_template",
           st_r == 200 and ra.get("is_template") is True
           and ra.get("text", "").strip() == ah.template_text("brain").strip()
           and ra.get("model") == "auto" and ra.get("reasoning") == "medium"
           and reset.get("badge") is True, {"agent": {k: ra.get(k) for k in ("model", "reasoning", "is_template")}})

        # ---------- agent chat uses its own model and tier ----------
        st_c, saved2 = c.post("/api/agents/save", {
            "id": "code", "model": "bubba-4b-coding", "reasoning": "high",
            "text": "# Code\n\nCustom agent rule text for code.\n"})
        ck(checks, "code_agent_saved", st_c == 200 and (saved2.get("agent") or {}).get("model") == "bubba-4b-coding")
        _defaults_before = svc._read_defaults("chat")
        FakeModel.calls = []
        st_ac, ares = c.post("/api/agents/chat", {"agent_id": "code", "message": "Write a small function."})
        calls = FakeModel.calls
        call_body = calls[0] if calls else {}
        ck(checks, "agent_chat_ok",
           st_ac == 200 and ares.get("ok") is True and ares.get("reply") == "Agent reply."
           and (ares.get("agent") or {}).get("id") == "code" and ares.get("fallback") is False,
           {"status": st_ac, "error": ares.get("error")})
        ck(checks, "agent_chat_uses_own_model_and_tier",
           bool(call_body) and call_body.get("model") == "bubba-4b-coding"
           and call_body.get("chat_template_kwargs", {}).get("enable_thinking") is True
           and call_body.get("max_tokens") == 1536,
           {"model": call_body.get("model"), "max_tokens": call_body.get("max_tokens"),
            "kwargs": call_body.get("chat_template_kwargs")})

        # Pass 133: the agent's own agents.md text must reach the model.
        _sys133 = ""
        try:
            _sys133 = ((call_body.get("messages") or [{}])[0].get("content") or "")
        except Exception:
            _sys133 = ""
        ck(checks, "agent_chat_prompt_includes_agent_text",
           _sys133.startswith("Agent instructions (Code):") and "Custom agent rule text for code." in _sys133,
           {"head": _sys133[:80]})
        # Pass 133: stable agent-<id> chat id, hidden from Chat history, saved, can stop and clear.
        st_ah, hist_a, _h = c.req("GET", "/api/chat/history?chat_id=agent-code")
        st_al, list_a, _h = c.req("GET", "/api/chat/list")
        _list_ids = [x.get("id") or x.get("chat_id") for x in (list_a.get("chats") or [])]
        _defaults_after = svc._read_defaults("chat")
        ck(checks, "agent_chat_stable_id_history_and_defaults",
           st_ah == 200 and len(hist_a.get("messages") or []) >= 2
           and any((m.get("role") == "assistant") for m in (hist_a.get("messages") or []))
           and "agent-code" not in _list_ids and _defaults_after == _defaults_before
           and (TEST_DATA / "chat" / "agent-code.jsonl").is_file(),
           {"history": len(hist_a.get("messages") or []), "in_list": "agent-code" in _list_ids})
        st_as, stop_a, _h = c.req("POST", "/api/chat/stop", {"chat_id": "agent-code", "turn_id": ""})
        ck(checks, "agent_chat_stop_route_ok", st_as == 200 and stop_a.get("ok") is True,
           {"status": st_as, "stop": stop_a})
        st_ad, del_a, _h = c.req("POST", "/api/chat/delete",
                                 {"tab": "chat", "chat_id": "agent-code", "confirm": "DELETE"})
        st_ah2, hist_a2, _h = c.req("GET", "/api/chat/history?chat_id=agent-code")
        ck(checks, "agent_chat_clear_deletes_history",
           st_ad == 200 and len(hist_a2.get("messages") or []) == 0
           and not (TEST_DATA / "chat" / "agent-code.jsonl").is_file(),
           {"status": st_ad, "delete": del_a, "left": len(hist_a2.get("messages") or [])})
        # Pass 133: Chat approval picker value is accepted and saved in chat prefs.
        ck(checks, "chat_acceptance_pref_accepted",
           svc._normalize_prefs("chat", {"acceptance": "auto", "model": "auto"}).get("acceptance") == "auto"
           and "acceptance" in svc._read_defaults("chat")
           and 'id="chat-acceptance"' in html and "appendChatChanges" in app_js,
           {"pref": svc._normalize_prefs("chat", {"acceptance": "auto"})})

        # ---------- sub-agent in 02 Chat comes from the hub ----------
        FakeModel.calls = []
        st_sub, sub_res = c.post("/api/chat", {"message": "Review this plan.", "model": "auto",
                                               "reasoning": "auto", "tool": "none", "subagent": "critic"})
        sub_body = FakeModel.calls[0] if FakeModel.calls else {}
        ck(checks, "chat_subagent_uses_hub_agent",
           st_sub == 200 and sub_body.get("model") in ("bubba-4b", "auto")
           and "Agent Hub agent Critic" in (sub_res.get("agent_note") or "")
           and sub_res.get("agent") == "Critic",
           {"note": sub_res.get("agent_note"), "model": sub_body.get("model")})

        # ---------- missing hub falls back and says so ----------
        shutil.rmtree(TEST_DATA / "agents", ignore_errors=True)
        st_g, gone, _h = c.req("GET", "/api/agents")
        ck(checks, "missing_hub_reported", st_g == 200 and gone.get("available") is False
           and len(gone.get("agents") or []) == 0 and gone.get("badge") is False)
        FakeModel.calls = []
        st_fb, fb = c.post("/api/agents/chat", {"agent_id": "code", "message": "Fallback please.",
                                                "model": "bubba-4b", "reasoning": "low"})
        fb_body = FakeModel.calls[0] if FakeModel.calls else {}
        note = fb.get("agent_note") or ""
        ck(checks, "missing_hub_agent_chat_fallback",
           st_fb == 200 and fb.get("fallback") is True and fb_body.get("model") == "bubba-4b"
           and "current model and the built-in template were used" in note,
           {"status": st_fb, "note": note, "model": fb_body.get("model")})
        FakeModel.calls = []
        st_fb2, fb2 = c.post("/api/chat", {"message": "Fallback in chat.", "model": "bubba-4b",
                                           "reasoning": "low", "tool": "none", "subagent": "code"})
        note2 = fb2.get("agent_note") or ""
        ck(checks, "missing_hub_chat_subagent_fallback",
           st_fb2 == 200 and "The Agent Hub has no agents, so the current model and the built-in template were used." in note2,
           {"note": note2})
        # A missing pick on a present hub also falls back and says so.
        svc.agents.ensure()
        FakeModel.calls = []
        st_fb3, fb3 = c.post("/api/chat", {"message": "Bad pick.", "model": "bubba-4b",
                                           "reasoning": "low", "tool": "none", "subagent": "not-an-agent"})
        ck(checks, "missing_pick_falls_back",
           st_fb3 == 200 and "was not found" in (fb3.get("agent_note") or "")
           and "current model and the built-in template were used" in (fb3.get("agent_note") or ""),
           {"note": fb3.get("agent_note")})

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
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE AGENTS RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
