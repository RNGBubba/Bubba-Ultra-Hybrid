#!/usr/bin/env python3
"""Pass 105b token limit test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp copy of config/ and a temp data folder, plus a fake chat-completions compatible
model server that reports usage. Checks:
  - no limit means no pause at all;
  - a token limit pauses the turn at the limit with four choices and the numbers
    used (limit, used, prompt, completion, remaining), and no call is made past it;
  - Continue raises the limit and carries on; Switch model is validated; Use Bubba
    names the true top level;
  - Save state writes goal, done, in progress, next step and to-do list, and a
    later "continue" on a fresh service (restart) resumes and names what it resumed;
  - limits can be set per chat, per agent and per mission, and empty means off;
  - page markers exist; real website data is untouched.
"""
import hashlib
import http.client
import http.server
import json
import os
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
import website_service as web  # noqa: E402

ROOT, LOGS = bp.ROOT, bp.LOGS
OUT_TXT = LOGS / "pass105b-website-limits-test.txt"
OUT_JSON = LOGS / "pass105b-website-limits-test.json"
TEST_DIR = bp.TEMP / f"_website_limits_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
REAL_DATA = ROOT / "website" / "data"
CHOICES = ["continue", "switch_model", "use_bubba", "save_state"]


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


def data_hash(base):
    h = hashlib.sha256()
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(base)).encode("utf-8"))
                h.update(p.read_bytes())
    return h.hexdigest()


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
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)


class FakeModel(http.server.BaseHTTPRequestHandler):
    calls = []
    usage_total = 60
    script = None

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
        content = "Limit reply."
        if isinstance(type(self).script, list) and type(self).script:
            nxt = type(self).script.pop(0)
            if isinstance(nxt, dict):
                content = nxt.get("content") or ""
                msg = {"role": "assistant", "content": content, "tool_calls": nxt.get("tool_calls") or []}
            else:
                msg = {"role": "assistant", "content": str(nxt)}
        else:
            msg = {"role": "assistant", "content": content}
        if not msg.get("tool_calls"):
            msg.pop("tool_calls", None)
        u = type(self).usage_total
        self._send(200, {"id": "fake-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": u // 2, "completion_tokens": u - u // 2, "total_tokens": u}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:800]}", flush=True)


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers, svc = [], None
    before_hash = data_hash(REAL_DATA)
    log(f"=== Pass 105b website limits test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted((bp.CONFIG).glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CONFIG / p.name)
        model_port = pick_port()
        srv = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv)
        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")

        def make_service(p):
            s = web.WebsiteService(cfg_path, port=p, data_dir=TEST_DATA,
                                   log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                   pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                   site_kill_log=TEST_DIR / "kill.log")
            s.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
            s._resource_probe = lambda: {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
            srv_h = sg.LocalHTTPServer(("127.0.0.1", p), web.make_handler(s))
            srv_h.daemon_threads = True
            threading.Thread(target=srv_h.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
            servers.append(srv_h)
            return s

        svc = make_service(port)
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, fake model {model_port}")

        # ---------- page markers ----------
        st_h, html = c.req("GET", "/")
        st_a, app_js = c.req("GET", "/app.js")
        ck(checks, "page_limit_markers",
           st_h == 200 and st_a == 200 and all(x in html for x in (
               'id="chat-token-limit"', 'id="cw-chat-token-limit"', 'id="cw-mission-token-limit"',
               'id="agents-token-limit"', 'id="chat-limit-pause"', 'id="cw-limit-pause"'))
           and all(x in app_js for x in ("showLimitPause", "limitChoice", "/api/limits",
                                         "/api/limits/action", "Token limit reached")),
           {"status": st_h, "app_ok": st_a == 200})

        # ---------- no limit means no pause ----------
        FakeModel.usage_total = 9999
        FakeModel.calls = []
        FakeModel.script = None
        st_nl, rep_nl = c.post("/api/chat", {"message": "No limit here.", "model": "bubba-4b",
                                             "tool": "none", "token_limit": ""})
        ck(checks, "no_limit_means_no_pause",
           st_nl == 200 and rep_nl.get("paused") is False and not rep_nl.get("limit_pause")
           and rep_nl.get("token_limit") is None and len(FakeModel.calls) == 1,
           {"status": st_nl, "paused": rep_nl.get("paused"), "limit": rep_nl.get("token_limit")})

        # ---------- limit pauses with four choices and numbers ----------
        FakeModel.usage_total = 60
        FakeModel.calls = []
        FakeModel.script = None
        st_p, rep_p = c.post("/api/chat", {"message": "Limited turn.", "model": "bubba-4b",
                                           "tool": "none", "token_limit": 50})
        lp = rep_p.get("limit_pause") or {}
        choice_ids = [x.get("id") for x in (lp.get("choices") or [])]
        labels = [x.get("label") for x in (lp.get("choices") or [])]
        chat_id = rep_p.get("chat_id") or ""
        ck(checks, "limit_pauses_with_four_choices_and_numbers",
           st_p == 200 and rep_p.get("paused") is True and lp.get("active") is True
           and lp.get("limit") == 50 and lp.get("used") == 60
           and lp.get("prompt_tokens") == 30 and lp.get("completion_tokens") == 30
           and lp.get("remaining") == 0 and choice_ids == CHOICES
           and labels == ["Continue", "Switch to another model", "Use Bubba to continue",
                          "Save current state until I resume"]
           and "used 60 of 50" in (lp.get("message") or "")
           and len(FakeModel.calls) == 1 and rep_p.get("token_limit") == 50,
           {"status": st_p, "paused": rep_p.get("paused"), "lp": lp, "calls": len(FakeModel.calls)})

        # ---------- Continue raises the limit and carries on ----------
        st_c, cont = c.post("/api/limits/action", {"action": "continue", "tab": "chat", "chat_id": chat_id,
                                                   "scope": "chat", "id": chat_id, "limit": 50, "raise_by": 100})
        ck(checks, "continue_raises_limit",
           st_c == 200 and cont.get("token_limit") == 150
           and (svc.limit_store.get("chat", chat_id) == 150)
           and "150" in (cont.get("note") or ""), cont)
        FakeModel.calls = []
        st_cc, rep_cc = c.post("/api/chat", {"message": "Carry on.", "model": "bubba-4b",
                                             "tool": "none", "token_limit": 150, "chat_id": chat_id})
        ck(checks, "carry_on_after_limit_raise",
           st_cc == 200 and rep_cc.get("paused") is False and len(FakeModel.calls) == 1,
           {"paused": rep_cc.get("paused"), "limit": rep_cc.get("token_limit")})

        # ---------- switch model validated, use Bubba names true top ----------
        st_sw, sw = c.post("/api/limits/action", {"action": "switch_model", "model": "bubba-4b-coding"})
        st_sw_bad, sw_bad = c.post("/api/limits/action", {"action": "switch_model", "model": "nope-model"})
        st_ub, ub = c.post("/api/limits/action", {"action": "use_bubba", "model": "bubba-4b"})
        ck(checks, "switch_and_bubba_actions",
           st_sw == 200 and sw.get("model") == "bubba-4b-coding" and st_sw_bad == 400
           and st_ub == 200 and ub.get("reasoning") == "bubba"
           and ub.get("true_top_level") == "ultra",
           {"switch": sw, "bad": sw_bad, "bubba": ub})

        # ---------- Save state, then resume after a restart ----------
        save_body = {"action": "save_state", "tab": "chat", "chat_id": chat_id, "model": "bubba-4b",
                     "goal": "Build feature X", "done": ["read files", "planned steps"],
                     "in_progress": "wrote parser", "next_step": "write tests",
                     "todo": ["add tests", "run checks"], "limit": 50, "tokens_used": 60}
        st_sv, sv = c.post("/api/limits/action", save_body)
        saved_file = TEST_DATA / "usage" / "resume_state.json"
        saved_data = json.loads(saved_file.read_text(encoding="utf-8")) if saved_file.is_file() else {}
        saved_state = saved_data.get(f"chat:{chat_id}") or saved_data.get("chat:latest") or {}
        ck(checks, "save_state_writes_all_fields",
           st_sv == 200 and sv.get("saved") is True
           and saved_state.get("goal") == "Build feature X"
           and saved_state.get("done") == ["read files", "planned steps"]
           and saved_state.get("in_progress") == "wrote parser"
           and saved_state.get("next") == "write tests"
           and saved_state.get("todo") == ["add tests", "run checks"],
           {"status": st_sv, "state": saved_state})

        # Restart: a fresh service on the same data folder reads the saved state.
        port2 = pick_port()
        svc2 = make_service(port2)
        time.sleep(0.1)
        c2 = Client(port2)
        FakeModel.calls = []
        FakeModel.usage_total = 10
        st_rs, rep_rs = c2.post("/api/chat", {"message": "continue", "model": "bubba-4b",
                                              "tool": "none", "chat_id": chat_id, "token_limit": 500})
        resumed = rep_rs.get("resumed") or ""
        prompt = json.dumps(FakeModel.calls[-1].get("messages") if FakeModel.calls else [], ensure_ascii=False)
        ck(checks, "continue_resumes_after_restart_and_names_state",
           st_rs == 200 and rep_rs.get("paused") is False
           and all(x in resumed for x in ("Build feature X", "read files", "wrote parser",
                                          "write tests", "add tests"))
           and "Resumed saved work" in resumed and "Build feature X" in prompt,
           {"status": st_rs, "resumed": resumed})
        st_rs2, rep_rs2 = c2.post("/api/chat", {"message": "continue", "model": "bubba-4b",
                                               "tool": "none", "chat_id": chat_id, "token_limit": 500})
        ck(checks, "resume_state_consumed_once", st_rs2 == 200 and not rep_rs2.get("resumed"),
           {"resumed": rep_rs2.get("resumed")})

        # ---------- per agent and per mission limits, empty means off ----------
        st_al, al = c.post("/api/limits", {"scope": "agent", "id": "code", "token_limit": 40})
        st_ml, ml = c.post("/api/limits", {"scope": "mission", "id": "proj-m", "token_limit": 30})
        st_ls, ls = c.req("GET", "/api/limits")
        st_bad, bad = c.post("/api/limits", {"scope": "chat", "id": "x", "token_limit": -5})
        ck(checks, "limits_per_agent_and_mission_saved",
           st_al == 200 and al.get("token_limit") == 40 and st_ml == 200 and ml.get("token_limit") == 30
           and (ls.get("limits") or {}).get("agent:code") == 40
           and (ls.get("limits") or {}).get("mission:proj-m") == 30
           and st_bad == 400 and "whole number" in (bad.get("error") or ""),
           {"status": st_ls, "bad": bad})
        FakeModel.calls = []
        FakeModel.usage_total = 60
        FakeModel.script = None
        st_ac, rep_ac = c.post("/api/agents/chat", {"agent_id": "code", "message": "Agent limited.",
                                                      "tool": "none"})
        ck(checks, "agent_chat_pauses_at_agent_limit",
           st_ac == 200 and rep_ac.get("paused") is True
           and (rep_ac.get("limit_pause") or {}).get("limit") == 40,
           {"status": st_ac, "paused": rep_ac.get("paused"),
            "lp": rep_ac.get("limit_pause")})
        st_clr, clr = c.post("/api/limits", {"scope": "agent", "id": "code", "token_limit": ""})
        ck(checks, "empty_limit_clears", st_clr == 200 and clr.get("token_limit") is None
           and svc2.limit_store.get("agent", "code") is None, clr)

        # Mission limit used by a coding chat with a mission chat id.
        st_pr, pr = c.post("/api/coding/projects/create", {"name": "limproj", "parent": str(TEST_DIR)})
        pid = pr.get("id") or (pr.get("project") or {}).get("id") or ""
        if pid:
            svc2.limit_store.set("mission", pid, 30)
        FakeModel.calls = []
        FakeModel.script = None
        st_mc, rep_mc = c2.post("/api/coding/chat", {"project_id": pid, "message": "Mission step.",
                                                     "model": "bubba-4b-coding", "tool": "none",
                                                     "chat_id": "mission-m1"})
        ck(checks, "mission_chat_pauses_at_mission_limit",
           bool(pid) and st_mc == 200 and rep_mc.get("paused") is True
           and (rep_mc.get("limit_pause") or {}).get("limit") == 30,
           {"status": st_mc, "pid": pid, "lp": rep_mc.get("limit_pause")})

        ck(checks, "real_website_data_untouched", data_hash(REAL_DATA) == before_hash)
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
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE LIMITS RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
