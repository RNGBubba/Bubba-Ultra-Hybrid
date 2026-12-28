#!/usr/bin/env python3
"""Pass 100b long coding mission test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder and a fake llama-swap model server on another temp port.
The live services on 8080, 8084, 8087, 8088 and 8089 are never called. All test
projects and mission records live under tmp/ and are removed at the end.

Checks:
  - config budgets: soft cap 30, 15 more, hard cap 60, 10 minutes per call, 4 hours per mission;
  - mission start to done with a stub model, checkpoint after a passing step;
  - done only after the check step passes ("claimed done" and "verified done" as two lines);
  - pause at the step boundary and resume from the checkpoint;
  - stop cancels and keeps completed work;
  - step caps: soft cap note and hard cap stop;
  - ask mode holds on a pending change and carries on after Keep;
  - one mission per project and the queued second mission on the machine lock;
  - service start turns a running mission into paused with a plain note;
  - thinking tier sets rounds and tokens per step; Bubba keeps its review pass;
  - page markers, CSP, no inline handlers, docs routes, mission folder never served.

Writes logs/pass100b-coding-mission-test.txt and logs/pass100b-coding-mission-test.json.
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
import coding_mission as cm  # noqa: E402
import coding_workspace as cw  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass100b-coding-mission-test.txt"
OUT_JSON = LOGS / "pass100b-coding-mission-test.json"
TEST_DIR = bp.TEMP / f"_coding_mission_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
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


class FakeModel(http.server.BaseHTTPRequestHandler):
    calls = []
    plan = '["Step one", "Step two", "Check the goal is complete"]'
    on_work = None
    on_check = None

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
        type(self).calls.append({"body": body})
        msgs = body.get("messages") or []
        last_user = ""
        for m in msgs:
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user = m["content"]
        if "You are planning a long coding mission" in last_user:
            step = {"content": type(self).plan}
        elif "This is a check step for a long coding mission" in last_user:
            fn = type(self).on_check
            out_c = fn(body) if fn else "CHECK: PASS"
            step = {"content": out_c} if isinstance(out_c, str) else out_c
        elif "Review pass: check your work" in last_user or "Self check: read the user" in last_user:
            fn = type(self).on_check
            step = {"content": fn(body) if fn else "CHECK: PASS"}
        else:
            fn = type(self).on_work
            step = fn(body) if fn else {"content": "Step work done."}
        if isinstance(step, str):
            step = {"content": step}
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
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:600]}", flush=True)
    return bool(cond)


def wait_until(fn, timeout=12.0, interval=0.03):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    return last


def user_texts(call):
    out = []
    for m in call.get("body", {}).get("messages") or []:
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            out.append(m["content"])
    return out


def last_user_text(call):
    t = user_texts(call)
    return t[-1] if t else ""


def stub_chat_factory(plan_text):
    def fn(body, timeout_override=None):
        msg = body.get("message") or ""
        if "You are planning" in msg:
            reply = plan_text
        elif "This is a check step" in msg:
            reply = "CHECK: PASS"
        else:
            reply = "Step finished."
        return {"ok": True, "reply": reply, "round_count": 1, "changes": [],
                "elapsed_s": 0.01, "self_check": None, "model": "bubba-4b-coding",
                "thinking_mode": body.get("thinking"), "acceptance": body.get("acceptance")}
    return fn


class DummyWorkspace:
    def project_record(self, pid):
        return {"id": pid, "name": "dummy"}


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    model_server = None
    log = lambda s: (lines.append(str(s)), print(s, flush=True))

    log(f"=== Pass 100b coding mission test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        PROJECTS = TEST_DIR / "projects"
        PROJECTS.mkdir(parents=True, exist_ok=True)

        # ---------- config budgets ----------
        cfg = json.loads((bp.CONFIG / "coding.json").read_text(encoding="utf-8"))
        ck(checks, "config_mission_budgets",
           cfg.get("missionSoftCapSteps") == 30 and cfg.get("missionExtraSteps") == 15
           and cfg.get("missionHardCapSteps") == 60 and cfg.get("missionCallTimeoutS") == 600
           and cfg.get("missionMaxSeconds") == 14400
           and cw.MISSION_SOFT_CAP_STEPS == 30 and cw.MISSION_EXTRA_STEPS == 15
           and cw.MISSION_HARD_CAP_STEPS == 60 and cw.MISSION_CALL_TIMEOUT_S == 600
           and cw.MISSION_MAX_SECONDS == 14400,
           {k: cfg.get(k) for k in ("missionSoftCapSteps", "missionExtraSteps", "missionHardCapSteps",
                                    "missionCallTimeoutS", "missionMaxSeconds")})

        # ---------- fake model server and website handler ----------
        model_port = pick_port()
        FakeModel.calls = []
        model_server = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=model_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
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
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, fake model port {model_port}")

        def mkproject(name):
            st, created = c.post("/api/coding/projects/create", {"parent": str(PROJECTS), "name": name})
            if st != 200:
                raise RuntimeError(f"project create failed: {st} {created}")
            return created["project"]["id"], PROJECTS / name

        def mstate(pid):
            st, data, _h = c.req("GET", f"/api/coding/mission/state?id={pid}")
            return data if isinstance(data, dict) else {"mission": None}

        def mrec(pid):
            return mstate(pid).get("mission") or {}

        def start_mission(pid, goal, acceptance="auto", thinking="low"):
            return c.post("/api/coding/mission/start", {
                "project_id": pid, "goal": goal, "model": "bubba-4b-coding",
                "acceptance": acceptance, "thinking": thinking})

        # ---------- page markers, docs, CSP ----------
        st_html, html, h_html = c.req("GET", "/")
        coding_at = html.find('<section id="coding"')
        coding_end = html.find("</section>", coding_at)
        coding_html = html[coding_at:coding_end] if coding_at >= 0 else ""
        ck(checks, "page_markers_mission_panel",
           st_html == 200 and all(x in coding_html for x in (
               'id="cw-mission"', 'id="cw-mission-goal"', 'id="cw-mission-start"', 'id="cw-mission-pause"',
               'id="cw-mission-stop"', 'id="cw-mission-resume"', 'id="cw-mission-clear"',
               'id="cw-mission-status"', 'id="cw-mission-steps"', 'id="cw-mission-meta"')),
           {"missing": [x for x in ('cw-mission', 'cw-mission-goal') if x not in coding_html]})
        ck(checks, "no_inline_handlers_in_html",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower())
        inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)
        ck(checks, "no_inline_script_blocks", len(inline_scripts) == 0, {"inline": inline_scripts[:3]})
        ck(checks, "csp_header_intact", h_html.get("content-security-policy") == CSP_EXPECTED)
        st_app, app_js, _h = c.req("GET", "/app.js")
        st_css, css_text, _h = c.req("GET", "/styles.css")
        ck(checks, "app_js_mission_markers",
           st_app == 200 and all(x in app_js for x in (
               "/api/coding/mission/state", "cwLoadMission", "cwRenderMission", "cwMissionAction",
               "cw-mission-steps", "mission/start", "mission/pause", "mission/stop", "mission/resume",
               "mission/clear")), None)
        ck(checks, "app_js_mission_polls",
           "cwLoadMission();" in app_js and "}, 2000);" in app_js and "cwMissionAction('start')" in app_js)
        ck(checks, "css_has_mission_rules",
           st_css == 200 and all(x in css_text for x in (
               ".cw-mission ", ".cw-mission-steps", ".cw-mission-step", ".cw-mission-status")))
        st_docs, docs, _h = c.req("GET", "/docs")
        want_routes = ("/api/coding/mission/state", "/api/coding/mission/start", "/api/coding/mission/pause",
                       "/api/coding/mission/stop", "/api/coding/mission/resume", "/api/coding/mission/clear")
        ck(checks, "docs_lists_mission_routes",
           st_docs == 200 and all(x in (docs.get("endpoints") or []) for x in want_routes))
        st_data, _d, _h = c.req("GET", "/data/coding/missions/x/y.json")
        ck(checks, "missions_folder_not_served", st_data == 404)

        # ---------- mission start to done (stub model, auto mode) ----------
        pid_a, dir_a = mkproject("mission-alpha")
        FakeModel.plan = '["Step one", "Step two", "Check the goal is complete"]'
        FakeModel.calls = []

        def auto_work(body):
            msgs = body.get("messages") or []
            last = last_user_text({"body": body})
            num = "1" if "Mission step 1 " in last else ("2" if "Mission step 2 " in last else "x")
            if any(m.get("role") == "tool" for m in msgs):
                return {"content": f"Wrote hello{num}.txt. All complete."}
            return {"tool_calls": [{"name": "write_file",
                                    "args": {"path": f"hello{num}.txt", "content": f"hi from step {num}\n"}}]}
        FakeModel.on_work = auto_work
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_a, "Build the hello files", acceptance="auto", thinking="low")
        mid_a = ((started.get("mission") or {}).get("id")) if isinstance(started, dict) else ""
        done_a = wait_until(lambda: (mrec(pid_a).get("status") == "done") and mrec(pid_a), timeout=15)
        m_a = mrec(pid_a)
        events_a = m_a.get("events") or []
        ck(checks, "mission_start_to_done",
           st == 200 and bool(mid_a) and m_a.get("status") == "done"
           and len(m_a.get("plan") or []) == 3
           and all(s.get("state") == "done" for s in (m_a.get("plan") or []))
           and m_a.get("steps_used") == 3
           and (dir_a / "hello1.txt").is_file() and (dir_a / "hello2.txt").is_file(),
           {"st": st, "status": m_a.get("status"), "plan": m_a.get("plan"), "err": m_a.get("last_error")})
        claimed = [e for e in events_a if "claimed done" in (e.get("text") or "")]
        verified = [e for e in events_a if "verified done" in (e.get("text") or "")]
        ck(checks, "claimed_and_verified_done_separate_lines",
           bool(claimed) and len(verified) == 1
           and any(e.get("type") == "claimed_done" for e in claimed)
           and verified[0].get("type") == "verified_done"
           and events_a.index(claimed[0]) < events_a.index(verified[0]),
           {"claimed": len(claimed), "verified": len(verified)})
        cp_path = TEST_DATA / "coding" / "missions" / pid_a / f"{mid_a}.checkpoint.json"
        cp = json.loads(cp_path.read_text(encoding="utf-8")) if cp_path.is_file() else {}
        ck(checks, "checkpoint_written_after_passing_step",
           cp_path.is_file() and cp.get("current_step") == 2 and cp.get("steps_used") == 3
           and bool(cp.get("plan")) and isinstance(cp.get("last_good_state"), dict)
           and bool(cp.get("last_good_state", {}).get("summary"))
           and int((cp.get("counters") or {}).get("rounds_used", 0)) > 0
           and bool(cp.get("saved_at")),
           {"cp": {k: cp.get(k) for k in ("current_step", "steps_used", "last_good_state")}})
        ck(checks, "mission_counters_and_fields",
           m_a.get("model") == "bubba-4b-coding" and m_a.get("thinking") == "low"
           and m_a.get("acceptance") == "auto"
           and (m_a.get("rounds_used") or 0) >= 3 and (m_a.get("wall_time_s") or 0) > 0
           and (m_a.get("actions_applied") or 0) >= 2
           and "Mission goal" in (m_a.get("resume_prompt") or "")
           and "Build the hello files" in (m_a.get("resume_prompt") or "")
           and bool(m_a.get("created")) and bool(m_a.get("updated")),
           {k: m_a.get(k) for k in ("rounds_used", "wall_time_s", "actions_applied", "resume_prompt")})
        # Pass 102: mission chat records have their own store and never show as the user's chat.
        user_chat_file = TEST_DATA / "coding" / "chat" / f"{pid_a}.jsonl"
        mis_chat_file = TEST_DATA / "coding" / "missions_chat" / f"{pid_a}.jsonl"
        user_chat_txt = user_chat_file.read_text(encoding="utf-8") if user_chat_file.is_file() else ""
        st_uh, uhist, _hh = c.req("GET", f"/api/coding/chat/history?id={pid_a}")
        st_mh, mhist, _hh = c.req("GET", f"/api/coding/chat/history?id={pid_a}&chat_id=mission-{mid_a}")
        ck(checks, "mission_chat_kept_out_of_user_chat",
           st_uh == 200 and (uhist.get("messages") or []) == []
           and "mission-" not in user_chat_txt and "planning a long coding mission" not in user_chat_txt
           and mis_chat_file.is_file() and ("mission-" + mid_a) in mis_chat_file.read_text(encoding="utf-8")
           and st_mh == 200 and (mhist.get("messages") or []) == [],
           {"user_messages": len(uhist.get("messages") or []), "mission_file": mis_chat_file.is_file()})
        res_a = mstate(pid_a)
        ck(checks, "state_has_count_fields_and_events_limit",
           isinstance(res_a.get("finished_count"), int) and bool(res_a.get("queue_note"))
           and len(res_a.get("events") or []) <= 60 and res_a.get("mission_count") >= 1,
           {"finished_count": res_a.get("finished_count")})
        ck(checks, "parse_plan_fallback_rules",
           [s["title"] for s in cm.parse_plan_text("I will work on it")]
           == ["Work on the goal", "Check the goal is complete"]
           and [s["title"] for s in cm.parse_plan_text("1. Read files\n2. Edit main.py\n3. Verify the result")]
           == ["Read files", "Edit main.py", "Verify the result"]
           and [s["kind"] for s in cm.parse_plan_text("1. Read files\n2. Verify the result")] == ["work", "check"],
           [s["title"] for s in cm.parse_plan_text("I will work on it")])
        st_ba, bad_acc = c.post("/api/coding/mission/start", {"project_id": pid_a, "goal": "x",
                                                              "acceptance": "sometimes"})
        st_bt, bad_th = c.post("/api/coding/mission/start", {"project_id": pid_a, "goal": "x",
                                                             "thinking": "extreme"})
        st_bm, bad_md = c.post("/api/coding/mission/start", {"project_id": pid_a, "goal": "x",
                                                             "model": "not-a-model"})
        st_bg, bad_goal = c.post("/api/coding/mission/start", {"project_id": pid_a, "goal": "g" * 8001})
        ck(checks, "mission_start_bad_values_refused",
           st_ba == 400 and "acceptance" in (bad_acc.get("error") or "")
           and st_bt == 400 and "thinking" in (bad_th.get("error") or "")
           and st_bm == 400 and "not-a-model" in (bad_md.get("error") or "")
           and st_bg == 400 and "too long" in (bad_goal.get("error") or ""),
           {"acc": bad_acc.get("error"), "think": bad_th.get("error"), "model": bad_md.get("error")})
        ev_path = TEST_DATA / "coding" / "missions" / pid_a / f"{mid_a}.events.jsonl"
        ev_rows = [json.loads(x) for x in ev_path.read_text(encoding="utf-8").splitlines() if x.strip()] \
            if ev_path.is_file() else []
        ev_types = [e.get("type") for e in ev_rows]
        ck(checks, "event_log_append_only_records",
           ev_path.is_file() and len(ev_rows) >= 8
           and "created" in ev_types and "plan" in ev_types and "step_start" in ev_types
           and ev_types.count("step_done") >= 3 and ev_types.count("checkpoint") >= 3
           and "verified_done" in ev_types and "done" in ev_types
           and all(e.get("mission_id") == mid_a and e.get("ts") and e.get("text") for e in ev_rows),
           {"types": ev_types})

        # ---------- done only after verified: model claims done, check fails ----------
        pid_b, _dir_b = mkproject("mission-beta")
        FakeModel.plan = '["Write the file", "Check the goal is complete"]'

        def claim_work(body):
            return {"content": "Everything is complete and done."}
        FakeModel.on_work = claim_work
        FakeModel.on_check = lambda body: "CHECK: FAIL: hello.txt is missing from the project"
        st, _s = start_mission(pid_b, "Claim test", acceptance="auto", thinking="low")
        wait_until(lambda: mrec(pid_b).get("status") in ("failed", "done"), timeout=12)
        m_b = mrec(pid_b)
        ev_b = m_b.get("events") or []
        ck(checks, "done_only_after_verified",
           st == 200 and m_b.get("status") == "failed"
           and any(e.get("type") == "claimed_done" for e in ev_b)
           and not any(e.get("type") == "verified_done" for e in ev_b)
           and not any(e.get("type") == "done" for e in ev_b)
           and "Check failed" in (m_b.get("last_error") or "")
           and m_b.get("checkpoint_saved") is False,
           {"status": m_b.get("status"), "err": m_b.get("last_error")})

        # ---------- pause at step boundary, then resume from the checkpoint ----------
        pid_c, _dir_c = mkproject("mission-gamma")
        FakeModel.plan = '["First step", "Second step", "Check the goal is complete"]'
        gate = threading.Event()
        entered = threading.Event()

        def gated_work(body):
            last = last_user_text({"body": body})
            if "Mission step 1 " in last and not gate.is_set():
                entered.set()
                gate.wait(timeout=8)
            if "Mission step 1 " in last:
                return {"content": "First step done."}
            return {"content": "Work finished."}
        FakeModel.on_work = gated_work
        FakeModel.on_check = lambda body: "CHECK: PASS"
        FakeModel.calls = []
        st, started = start_mission(pid_c, "Pause and resume goal", acceptance="auto", thinking="low")
        mid_c = (started.get("mission") or {}).get("id") or ""
        entered.wait(timeout=5)
        st_p, paused_req = c.post("/api/coding/mission/pause", {"project_id": pid_c, "mission_id": mid_c})
        still_running = mrec(pid_c).get("status")
        gate.set()
        paused_ok = wait_until(lambda: mrec(pid_c).get("status") == "paused", timeout=10)
        m_c = mrec(pid_c)
        ev_c = m_c.get("events") or []
        calls_before_resume = len(FakeModel.calls)
        ck(checks, "pause_takes_effect_at_step_boundary",
           st_p == 200 and still_running == "running"
           and m_c.get("status") == "paused" and m_c.get("pause_requested") is False
           and m_c.get("plan", [{}])[0].get("state") == "done"
           and m_c.get("plan", [{}, {}])[1].get("state") == "pending"
           and m_c.get("steps_used") == 1
           and any(e.get("type") == "pause" for e in ev_c),
           {"status": m_c.get("status"), "plan": m_c.get("plan"), "st_p": st_p})
        work_after_pause = [user_texts(x)[-1] for x in FakeModel.calls[:calls_before_resume]
                            if "Mission step 2 " in (user_texts(x) or [""])[-1]]
        ck(checks, "pause_stops_before_next_step", len(work_after_pause) == 0, len(work_after_pause))

        st_r, _sr = c.post("/api/coding/mission/resume", {"project_id": pid_c, "mission_id": mid_c})
        wait_until(lambda: mrec(pid_c).get("status") == "done", timeout=12)
        m_c = mrec(pid_c)
        ev_c = m_c.get("events") or []
        new_user_msgs = [user_texts(x)[-1] for x in FakeModel.calls[calls_before_resume:]
                         if user_texts(x)]
        resumed_via_cp = any("Mission step 1 " in t for t in new_user_msgs)
        continued_step2 = any("Mission step 2 " in t for t in new_user_msgs)
        ck(checks, "resume_from_checkpoint",
           st_r == 200 and m_c.get("status") == "done" and continued_step2 and not resumed_via_cp
           and m_c.get("steps_used") == 3
           and any(e.get("type") == "resume" and "checkpoint" in (e.get("text") or "").lower() for e in ev_c),
           {"status": m_c.get("status"), "step1_again": resumed_via_cp, "step2": continued_step2})

        # ---------- stop cancels and keeps completed work ----------
        pid_d, dir_d = mkproject("mission-delta")
        FakeModel.plan = '["Work one", "Work two", "Check the goal is complete"]'
        gate2 = threading.Event()
        entered2 = threading.Event()

        def gated_work2(body):
            last = last_user_text({"body": body})
            msgs = body.get("messages") or []
            if "Mission step 1 " in last and not gate2.is_set():
                entered2.set()
                gate2.wait(timeout=8)
            if any(m.get("role") == "tool" for m in msgs):
                return {"content": "Step finished."}
            num = "1" if "Mission step 1 " in last else "2"
            return {"tool_calls": [{"name": "write_file",
                                    "args": {"path": f"stop{num}.txt", "content": "kept in step\n"}}]}
        FakeModel.on_work = gated_work2
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_d, "Stop goal", acceptance="auto", thinking="low")
        mid_d = (started.get("mission") or {}).get("id") or ""
        entered2.wait(timeout=5)
        st_st, _stp = c.post("/api/coding/mission/stop", {"project_id": pid_d, "mission_id": mid_d})
        gate2.set()
        wait_until(lambda: mrec(pid_d).get("status") == "cancelled", timeout=10)
        m_d = mrec(pid_d)
        ev_d = m_d.get("events") or []
        ck(checks, "stop_cancels_and_keeps_done",
           st_st == 200 and m_d.get("status") == "cancelled"
           and m_d.get("plan", [{}])[0].get("state") == "done"
           and m_d.get("plan", [{}, {}])[1].get("state") == "pending"
           and m_d.get("steps_used") == 1
           and any(e.get("type") == "stop" for e in ev_d)
           and not any(e.get("type") == "verified_done" for e in ev_d)
           and (dir_d / "stop1.txt").is_file()
           and not list(dir_d.rglob(".bubba-tmp-*")),
           {"status": m_d.get("status"), "plan": m_d.get("plan"), "file": (dir_d / "stop1.txt").exists()})

        # ---------- clear finished, and per-project one mission plus queue ----------
        st_cl, cleared = c.post("/api/coding/mission/clear", {"project_id": pid_d})
        ck(checks, "clear_finished_missions",
           st_cl == 200 and cleared.get("cleared") == 1 and mstate(pid_d).get("mission") is None
           and cleared.get("kept_active") == 0, cleared)
        st_stop_again, stop_again = c.post("/api/coding/mission/stop",
                                           {"project_id": pid_d})
        ck(checks, "stop_without_mission_refused", st_stop_again == 400, stop_again)

        pid_e, _dir_e = mkproject("mission-zeta")
        pid_f, _dir_f = mkproject("mission-eta")
        FakeModel.plan = '["Only step", "Check the goal is complete"]'
        gate3 = threading.Event()
        entered3 = threading.Event()

        def queue_work(body):
            last = last_user_text({"body": body})
            if "QUEUEA" in last and not gate3.is_set():
                entered3.set()
                gate3.wait(timeout=8)
            return {"content": "Step finished."}
        FakeModel.on_work = queue_work
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_e, "QUEUEA first mission", acceptance="auto", thinking="low")
        mid_e = (started.get("mission") or {}).get("id") or ""
        entered3.wait(timeout=5)
        st_dup, dup = c.post("/api/coding/mission/start", {
            "project_id": pid_e, "goal": "Second on same project", "model": "bubba-4b-coding",
            "acceptance": "auto", "thinking": "low"})
        st_q, qstart = start_mission(pid_f, "Second project mission", acceptance="auto", thinking="low")
        mid_f = (qstart.get("mission") or {}).get("id") or ""
        queued_seen = wait_until(lambda: mrec(pid_f).get("status") == "queued", timeout=5)
        time.sleep(0.25)
        still_queued = mrec(pid_f).get("status") == "queued"
        c.post("/api/coding/mission/stop", {"project_id": pid_e, "mission_id": mid_e})
        gate3.set()
        wait_until(lambda: mrec(pid_e).get("status") == "cancelled", timeout=10)
        wait_until(lambda: mrec(pid_f).get("status") == "done", timeout=12)
        ck(checks, "one_mission_per_project_refused",
           st_dup == 400 and "already active" in (dup.get("error") or ""), dup)
        ck(checks, "second_mission_waits_queued",
           st_q == 200 and bool(queued_seen) and still_queued, {"status": mrec(pid_f).get("status")})
        ck(checks, "second_mission_runs_after_first_stops",
           mrec(pid_f).get("status") == "done" and mrec(pid_f).get("steps_used") == 2,
           {"status": mrec(pid_f).get("status")})

        # ---------- ask mode holds on a pending change and resumes after Keep ----------
        pid_g, dir_g = mkproject("mission-ask")
        FakeModel.plan = '["Write ask.txt", "Check the goal is complete"]'

        def ask_work(body):
            msgs = body.get("messages") or []
            if any(m.get("role") == "tool" for m in msgs):
                return {"content": "Wrote ask.txt."}
            return {"tool_calls": [{"name": "write_file", "args": {"path": "ask.txt", "content": "ask\n"}}]}
        FakeModel.on_work = ask_work
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_g, "Ask mode goal", acceptance="ask", thinking="low")
        mid_g = (started.get("mission") or {}).get("id") or ""
        waited = wait_until(lambda: mrec(pid_g).get("status") == "waiting_user", timeout=12)
        m_g = mrec(pid_g)
        pending_ids = list(m_g.get("pending_changes") or [])
        st_ch, changes_g, _h = c.req("GET", f"/api/coding/changes?id={pid_g}")
        pend_rows = [x for x in (changes_g.get("changes") or []) if x.get("state") == "pending"]
        ck(checks, "ask_mode_waits_on_pending_change",
           st == 200 and bool(waited) and m_g.get("status") == "waiting_user"
           and len(pending_ids) == 1 and not (dir_g / "ask.txt").exists()
           and len(pend_rows) == 1 and pend_rows[0].get("applied") is False
           and pend_rows[0].get("path") == "ask.txt"
           and any(e.get("type") == "waiting_user" for e in (m_g.get("events") or [])),
           {"status": m_g.get("status"), "pending": pending_ids, "exists": (dir_g / "ask.txt").exists()})
        st_keep, kept_g = c.post("/api/coding/changes/keep", {"id": pid_g, "change_id": pending_ids[0]})
        file_after_keep = (dir_g / "ask.txt").exists()
        wait_until(lambda: mrec(pid_g).get("status") == "done", timeout=12)
        m_g = mrec(pid_g)
        ev_g = m_g.get("events") or []
        ck(checks, "ask_mode_resumes_after_keep",
           st_keep == 200 and file_after_keep and m_g.get("status") == "done"
           and m_g.get("pending_changes") == []
           and any(e.get("type") == "changes_resolved" and "1 kept" in (e.get("text") or "") for e in ev_g)
           and any(e.get("type") == "verified_done" for e in ev_g)
           and (m_g.get("actions_applied") or 0) >= 1,
           {"status": m_g.get("status"), "ev": [(e.get("type"), e.get("text")) for e in ev_g[-6:] if isinstance(e, dict)]})

        # ---------- thinking tier sets rounds and tokens per step ----------
        pid_h, _dir_h = mkproject("mission-think")
        FakeModel.plan = '["Think step", "Check the goal is complete"]'
        FakeModel.calls = []
        FakeModel.on_work = lambda body: {"content": "Step finished."}
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_h, "Thinking tier goal", acceptance="auto", thinking="high")
        wait_until(lambda: mrec(pid_h).get("status") == "done", timeout=12)
        m_h = mrec(pid_h)
        tier_h = cw.thinking_tier("high")
        step_calls = [x for x in FakeModel.calls
                      if "Mission step" in last_user_text(x) or "This is a check step" in last_user_text(x)]
        plan_calls = [x for x in FakeModel.calls if "You are planning" in last_user_text(x)]
        ck(checks, "thinking_tier_sets_step_budget",
           st == 200 and m_h.get("status") == "done" and m_h.get("thinking") == "high"
           and bool(step_calls) and all(x["body"].get("max_tokens") == tier_h["maxTokens"] for x in step_calls)
           and bool(plan_calls) and all(x["body"].get("max_tokens") == cw.thinking_tier("low")["maxTokens"]
                                        for x in plan_calls),
           {"max_tokens": [x["body"].get("max_tokens") for x in step_calls]})

        # ---------- Bubba keeps its review pass in mission steps ----------
        pid_i, _dir_i = mkproject("mission-bubba")
        orig_ports = svc.own_stack_ports
        svc.own_stack_ports = {model_port}
        FakeModel.plan = '["Bubba step", "Check the goal is complete"]'
        FakeModel.calls = []
        FakeModel.on_work = lambda body: {"content": "CHECK: PASS"}
        FakeModel.on_check = lambda body: "CHECK: PASS"
        st, started = start_mission(pid_i, "Bubba review goal", acceptance="auto", thinking="bubba")
        wait_until(lambda: mrec(pid_i).get("status") == "done", timeout=12)
        m_i = mrec(pid_i)
        review_calls = [x for x in FakeModel.calls if "Review pass: check your work" in last_user_text(x)]
        svc.own_stack_ports = orig_ports
        ck(checks, "mission_bubba_keeps_review_pass",
           st == 200 and m_i.get("status") == "done" and m_i.get("thinking") == "bubba"
           and len(review_calls) >= 2,
           {"status": m_i.get("status"), "review_calls": len(review_calls)})

        # ---------- step caps: hard cap stop with soft note, and soft note then done ----------
        data3 = TEST_DIR / "data3"
        ws2 = cw.CodingWorkspace(ROOT, data3, lambda: "http://127.0.0.1:1", log=lambda m: None)
        p3 = ws2.create_project({"parent": str(PROJECTS), "name": "cap-hard"})
        pid_cap = (p3.get("project") or {}).get("id") or ""
        ms_hard = cm.CodingMissionService(
            data3, ws2, stub_chat_factory('["A", "B", "C", "D", "Check the goal is complete"]'),
            allowed_models=["bubba-4b-coding"], soft_cap=2, extra_steps=1, hard_cap=3, poll_s=0.01)
        ms_hard.start({"project_id": pid_cap, "goal": "Hard cap goal", "model": "bubba-4b-coding",
                       "acceptance": "auto", "thinking": "low"})
        wait_until(lambda: (ms_hard.state({"project_id": pid_cap}).get("mission") or {}).get("status")
                   in ("done", "failed", "cancelled"), timeout=10, interval=0.02)
        hard_state = ms_hard.state({"project_id": pid_cap})
        m_cap = hard_state.get("mission") or {}
        ev_cap = m_cap.get("events") or []
        ck(checks, "hard_cap_stops_with_soft_note",
           bool(p3.get("ok")) and m_cap.get("status") == "failed" and m_cap.get("steps_used") == 3
           and any(e.get("type") == "budget" and "Soft cap reached" in (e.get("text") or "") for e in ev_cap)
           and any(e.get("type") == "budget" and "Hard cap reached" in (e.get("text") or "") for e in ev_cap)
           and not any(e.get("type") == "verified_done" for e in ev_cap),
           {"status": m_cap.get("status"), "steps": m_cap.get("steps_used"),
            "budget": [e.get("text") for e in ev_cap if e.get("type") == "budget"]})

        p4 = ws2.create_project({"parent": str(PROJECTS), "name": "cap-soft"})
        pid_soft = (p4.get("project") or {}).get("id") or ""
        ms_soft = cm.CodingMissionService(
            data3, ws2, stub_chat_factory('["One", "Two", "Check the goal is complete"]'),
            allowed_models=["bubba-4b-coding"], soft_cap=1, extra_steps=5, hard_cap=10, poll_s=0.01)
        ms_soft.start({"project_id": pid_soft, "goal": "Soft cap goal", "model": "bubba-4b-coding",
                       "acceptance": "auto", "thinking": "low"})
        wait_until(lambda: (ms_soft.state({"project_id": pid_soft}).get("mission") or {}).get("status")
                   in ("done", "failed", "cancelled"), timeout=10, interval=0.02)
        m_soft = ms_soft.state({"project_id": pid_soft}).get("mission") or {}
        ev_soft = m_soft.get("events") or []
        ck(checks, "soft_cap_allows_more_steps_with_note",
           bool(p4.get("ok")) and m_soft.get("status") == "done" and m_soft.get("steps_used") == 3
           and any(e.get("type") == "budget" and "Soft cap reached" in (e.get("text") or "") for e in ev_soft)
           and any(e.get("type") == "verified_done" for e in ev_soft),
           {"status": m_soft.get("status"), "steps": m_soft.get("steps_used")})

        # ---------- max wall time budget ----------
        pid_time, _ = mkproject("mission-time")
        ms_time = cm.CodingMissionService(
            TEST_DATA, svc.coding, stub_chat_factory('["One", "Check the goal is complete"]'),
            allowed_models=["bubba-4b-coding"], max_seconds=0.0, poll_s=0.01)
        # A fresh service on the same data must not pause the active mission on pid_time: start first.
        ms_time.start({"project_id": pid_time, "goal": "Time budget goal", "model": "bubba-4b-coding",
                       "acceptance": "auto", "thinking": "low"})
        wait_until(lambda: (ms_time.state({"project_id": pid_time}).get("mission") or {}).get("status")
                   in ("failed", "done", "cancelled"), timeout=8, interval=0.02)
        m_time = ms_time.state({"project_id": pid_time}).get("mission") or {}
        ck(checks, "time_budget_stops_mission",
           m_time.get("status") == "failed"
           and any(e.get("type") == "budget" and "Time budget reached" in (e.get("text") or "")
                   for e in (m_time.get("events") or [])),
           {"status": m_time.get("status"), "err": m_time.get("last_error")})

        # ---------- restart turns running into paused ----------
        data2 = TEST_DIR / "data2"
        mdir = data2 / "coding" / "missions" / "p-restart"
        mdir.mkdir(parents=True, exist_ok=True)
        base_rec = {
            "id": "m-run-1", "project_id": "p-restart", "goal": "Restart goal", "plan": [],
            "current": -1, "status": "running", "created": now(), "updated": now(),
            "model": "bubba-4b-coding", "thinking": "low", "acceptance": "auto",
            "counters": {"rounds_used": 0, "wall_time_s": 0.0, "actions_applied": 0},
            "steps_used": 0, "resume_prompt": "", "pending_changes": [],
            "pause_requested": False, "stop_requested": False, "soft_noted": False,
            "chat_id": "mission-m-run-1", "last_error": None, "last_good_state": {},
        }
        done_rec = dict(base_rec, id="m-done-1", status="done")
        (mdir / "m-run-1.json").write_text(json.dumps(base_rec), encoding="utf-8")
        (mdir / "m-done-1.json").write_text(json.dumps(done_rec), encoding="utf-8")
        ms_restart = cm.CodingMissionService(data2, DummyWorkspace(), lambda b, timeout_override=None: {})
        rec_after = json.loads((mdir / "m-run-1.json").read_text(encoding="utf-8"))
        rec_done = json.loads((mdir / "m-done-1.json").read_text(encoding="utf-8"))
        ev_restart = [json.loads(x) for x in (mdir / "m-run-1.events.jsonl").read_text(encoding="utf-8").splitlines()
                      if x.strip()]
        ck(checks, "restart_turns_running_into_paused",
           rec_after.get("status") == "paused" and rec_done.get("status") == "done"
           and rec_after.get("pause_requested") is False and rec_after.get("stop_requested") is False
           and any(e.get("type") == "restart" and "paused" in (e.get("text") or "").lower()
                   and "Service restart" in (e.get("text") or "") for e in ev_restart),
           {"status": rec_after.get("status"), "ev": ev_restart[-1] if ev_restart else None})
        # Pass 102: all five active statuses turn paused on restart, flags cleared.
        mdir2 = data2 / "coding" / "missions" / "p-restart2"
        mdir2.mkdir(parents=True, exist_ok=True)
        statuses5 = ("queued", "planning", "running", "waiting_user", "verifying")
        for i, stv in enumerate(statuses5):
            rr = dict(base_rec, id=f"m-st-{i}", project_id="p-restart2", status=stv,
                      pause_requested=True, stop_requested=True,
                      chat_id=f"mission-m-st-{i}")
            (mdir2 / f"m-st-{i}.json").write_text(json.dumps(rr), encoding="utf-8")
        cm.CodingMissionService(data2, DummyWorkspace(), lambda b, timeout_override=None: {})
        paused_all = all(json.loads((mdir2 / f"m-st-{i}.json").read_text(encoding="utf-8")).get("status") == "paused"
                         and json.loads((mdir2 / f"m-st-{i}.json").read_text(encoding="utf-8")).get("pause_requested") is False
                         and json.loads((mdir2 / f"m-st-{i}.json").read_text(encoding="utf-8")).get("stop_requested") is False
                         for i in range(len(statuses5)))
        ck(checks, "restart_pauses_all_active_statuses", paused_all, {})

        # ---------- pass 102: read-only checks attach only the five read tools and refuse writes ----------
        pid_ro, dir_ro = mkproject("mission-readonly")
        FakeModel.plan = '["Write attempt", "Check the goal is complete"]'
        ro_check_tools = []
        ro_check_msgs = []

        def ro_work(body):
            return {"content": "Did read-only work."}

        def ro_check(body):
            names = [((t.get("function") or {}).get("name")) for t in (body.get("tools") or [])]
            ro_check_tools.append(names)
            msgs = body.get("messages") or []
            for m in msgs:
                if m.get("role") == "tool":
                    ro_check_msgs.append(str(m.get("content") or ""))
            if any(m.get("role") == "tool" for m in msgs):
                return "CHECK: PASS"
            return {"tool_calls": [{"name": "write_file", "args": {"path": "bad_ro.txt", "content": "no\n"}}]}

        FakeModel.on_work = ro_work
        FakeModel.on_check = ro_check
        FakeModel.calls = []
        st_ro, _sr = start_mission(pid_ro, "Read-only checks", acceptance="ask", thinking="low")
        wait_until(lambda: mrec(pid_ro).get("status") in ("done", "failed", "cancelled"), timeout=12)
        m_ro = mrec(pid_ro)
        ro_plan_calls = [x for x in FakeModel.calls if "You are planning" in last_user_text(x)]
        ro_plan_tools = [[((t.get("function") or {}).get("name")) for t in (x["body"].get("tools") or [])]
                         for x in ro_plan_calls]
        ro_read_set = set(cw.READ_ONLY_FILE_TOOLS)
        st_roc, changes_ro, _hr = c.req("GET", f"/api/coding/changes?id={pid_ro}")
        ck(checks, "mission_planning_and_check_read_only_tools",
           st_ro == 200 and m_ro.get("status") == "done"
           and bool(ro_plan_tools) and all(set(t) == ro_read_set for t in ro_plan_tools)
           and bool(ro_check_tools) and all(set(t) == ro_read_set for t in ro_check_tools)
           and all("write_file" not in t for t in ro_plan_tools + ro_check_tools),
           {"plan": ro_plan_tools, "check": ro_check_tools[:2]})
        ck(checks, "mission_read_only_write_refused",
           not (dir_ro / "bad_ro.txt").exists()
           and any("tool is not allowed in a read-only call" in x for x in ro_check_msgs)
           and st_roc == 200 and (changes_ro.get("count") or 0) == 0,
           {"msgs": ro_check_msgs[:2], "exists": (dir_ro / "bad_ro.txt").exists()})

        # ---------- pass 102: model call timeout and budget overrun fail with plain lines ----------
        data6 = TEST_DIR / "data6"
        ws6 = cw.CodingWorkspace(ROOT, data6, lambda: "http://127.0.0.1:1", log=lambda m: None)
        p6 = ws6.create_project({"parent": str(PROJECTS), "name": "timeout-proj"})
        pid_t = (p6.get("project") or {}).get("id") or ""
        seen_t = []
        lock_t = set()

        def g_acc_t(owner):
            if lock_t:
                return False, "busy"
            lock_t.add(owner)
            return True, ""

        def g_rel_t(owner):
            lock_t.discard(owner)

        def timeout_chat(body, timeout_override=None):
            seen_t.append({"body": dict(body), "timeout": timeout_override})
            if "You are planning" in (body.get("message") or ""):
                return {"ok": True, "reply": '["Step A", "Check the goal is complete"]',
                        "round_count": 1, "changes": [], "elapsed_s": 0.0, "self_check": None}
            raise TimeoutError("fake model call timed out")

        ms_to = cm.CodingMissionService(data6, ws6, timeout_chat, allowed_models=["bubba-4b-coding"],
                                        gpu_acquire=g_acc_t, gpu_release=g_rel_t, poll_s=0.01)
        ms_to.start({"project_id": pid_t, "goal": "Timeout goal", "model": "bubba-4b-coding",
                     "acceptance": "auto", "thinking": "low"})
        wait_until(lambda: (ms_to.state({"project_id": pid_t}).get("mission") or {}).get("status")
                   in ("failed", "done", "cancelled"), timeout=8, interval=0.02)
        m_to = ms_to.state({"project_id": pid_t}).get("mission") or {}
        ev_to = m_to.get("events") or []
        step_calls_t = [x for x in seen_t if "You are planning" not in (x["body"].get("message") or "")]
        deadlines_ok = bool(step_calls_t) and all(
            isinstance(x["body"].get("deadline_ts"), (int, float))
            and 14000 <= float(x["body"]["deadline_ts"]) - time.time() <= 14460 for x in step_calls_t)
        ck(checks, "mission_model_call_timeout_fails_plainly",
           m_to.get("status") == "failed" and bool(step_calls_t)
           and all(x["timeout"] is not None and 0 < x["timeout"] <= 600 for x in step_calls_t)
           and deadlines_ok and m_to.get("steps_used") == 0
           and "model call failed: TimeoutError: fake model call timed out" in (m_to.get("last_error") or "")
           and not any(e.get("type") == "verified_done" for e in ev_to)
           and not lock_t,
           {"status": m_to.get("status"), "err": m_to.get("last_error"), "lock": sorted(lock_t),
            "timeouts": [x["timeout"] for x in step_calls_t]})

        p6b = ws6.create_project({"parent": str(PROJECTS), "name": "budget-proj"})
        pid_tb = (p6b.get("project") or {}).get("id") or ""

        def budget_chat(body, timeout_override=None):
            if "You are planning" in (body.get("message") or ""):
                return {"ok": True, "reply": '["Step A", "Check the goal is complete"]',
                        "round_count": 1, "changes": [], "elapsed_s": 0.0, "self_check": None}
            raise RuntimeError("Time budget reached during the model call.")

        ms_tb = cm.CodingMissionService(data6, ws6, budget_chat, allowed_models=["bubba-4b-coding"],
                                        poll_s=0.01)
        ms_tb.start({"project_id": pid_tb, "goal": "Budget overrun goal", "model": "bubba-4b-coding",
                     "acceptance": "auto", "thinking": "low"})
        wait_until(lambda: (ms_tb.state({"project_id": pid_tb}).get("mission") or {}).get("status")
                   in ("failed", "done", "cancelled"), timeout=8, interval=0.02)
        m_tb = ms_tb.state({"project_id": pid_tb}).get("mission") or {}
        ck(checks, "mission_budget_overrun_mid_call_uses_budget_line",
           m_tb.get("status") == "failed" and "Time budget reached" in (m_tb.get("last_error") or "")
           and any(e.get("type") == "budget" and "Time budget reached" in (e.get("text") or "")
                   for e in (m_tb.get("events") or [])),
           {"status": m_tb.get("status"), "err": m_tb.get("last_error")})

        # ---------- pass 102: resume with a corrupt checkpoint and from failed ----------
        p7 = ws6.create_project({"parent": str(PROJECTS), "name": "resume-proj"})
        pid_r = (p7.get("project") or {}).get("id") or ""
        mdir_r = data6 / "coding" / "missions" / pid_r
        mdir_r.mkdir(parents=True, exist_ok=True)

        def mkrec_r(mid, status, current, steps_used, step0_state, created):
            plan_r = [{"index": 0, "title": "Work A", "kind": "work", "state": step0_state,
                       "rounds": 1, "elapsed_s": 0.1, "note": ""},
                      {"index": 1, "title": "Check the goal is complete", "kind": "check", "state": "pending",
                       "rounds": 0, "elapsed_s": 0.0, "note": ""}]
            return {"id": mid, "project_id": pid_r, "goal": "Resume goal", "plan": plan_r,
                    "current": current, "status": status, "created": created, "updated": now(),
                    "model": "bubba-4b-coding", "thinking": "low", "acceptance": "auto",
                    "counters": {"rounds_used": 1, "wall_time_s": 0.1, "actions_applied": 0},
                    "steps_used": steps_used, "resume_prompt": "Mission goal: Resume goal",
                    "pending_changes": [], "pause_requested": False, "stop_requested": False,
                    "soft_noted": False, "chat_id": f"mission-{mid}", "last_error": None,
                    "last_good_state": {}}

        rec_cp = mkrec_r("m-cp-bad", "paused", 0, 1, "done", "2026-12-27T10:00:00.000001")
        (mdir_r / "m-cp-bad.json").write_text(json.dumps(rec_cp), encoding="utf-8")
        (mdir_r / "m-cp-bad.checkpoint.json").write_text("{truncated bad json", encoding="utf-8")
        rec_fl = mkrec_r("m-from-failed", "failed", -1, 0, "pending", "2026-12-27T10:00:00.000002")
        rec_fl["last_error"] = "old failure"
        (mdir_r / "m-from-failed.json").write_text(json.dumps(rec_fl), encoding="utf-8")

        def rfile(mid):
            try:
                return json.loads((mdir_r / f"{mid}.json").read_text(encoding="utf-8"))
            except Exception:
                return {}

        def revents(mid):
            p = mdir_r / f"{mid}.events.jsonl"
            if not p.is_file():
                return []
            return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

        ms_res = cm.CodingMissionService(data6, ws6,
                                         stub_chat_factory('["Work A", "Check the goal is complete"]'),
                                         allowed_models=["bubba-4b-coding"], poll_s=0.01)
        st_rcp = ms_res.resume({"project_id": pid_r, "mission_id": "m-cp-bad"})
        wait_until(lambda: rfile("m-cp-bad").get("status") == "done", timeout=8, interval=0.02)
        ev_cp = revents("m-cp-bad")
        r_cp = rfile("m-cp-bad")
        ck(checks, "resume_with_corrupt_checkpoint_uses_plan",
           isinstance(st_rcp, dict) and st_rcp.get("ok") is True
           and r_cp.get("status") == "done" and r_cp.get("steps_used") == 2
           and any(e.get("type") == "resume" and "no checkpoint has been saved yet" in (e.get("text") or "")
                   for e in ev_cp)
           and any(e.get("type") == "verified_done" for e in ev_cp),
           {"status": r_cp.get("status"), "ev": [e.get("type") for e in ev_cp]})
        st_rff = ms_res.resume({"project_id": pid_r, "mission_id": "m-from-failed"})
        wait_until(lambda: rfile("m-from-failed").get("status") == "done", timeout=8, interval=0.02)
        ev_ff = revents("m-from-failed")
        r_ff = rfile("m-from-failed")
        ck(checks, "resume_from_failed_runs_to_done",
           isinstance(st_rff, dict) and st_rff.get("ok") is True
           and r_ff.get("status") == "done" and r_ff.get("steps_used") == 2
           and r_ff.get("last_error") is None
           and any(e.get("type") == "resume" for e in ev_ff)
           and any(e.get("type") == "verified_done" for e in ev_ff),
           {"status": r_ff.get("status"), "err": r_ff.get("last_error"),
            "resume_ok": (st_rff.get("ok") if isinstance(st_rff, dict) else None)})

        # ---------- pass 102: pause releases the machine lock; clear keeps an active mission ----------
        p8a = ws6.create_project({"parent": str(PROJECTS), "name": "lock-a"})
        p8b = ws6.create_project({"parent": str(PROJECTS), "name": "lock-b"})
        pid_la = (p8a.get("project") or {}).get("id") or ""
        pid_lb = (p8b.get("project") or {}).get("id") or ""
        gate_l = threading.Event()
        entered_l = threading.Event()
        lock_l = set()

        def acc_l(owner):
            if lock_l:
                return False, "busy"
            lock_l.add(owner)
            return True, ""

        def rel_l(owner):
            lock_l.discard(owner)

        def lock_chat(body, timeout_override=None):
            msg = body.get("message") or ""
            if "You are planning" in msg:
                return {"ok": True, "reply": '["Only work", "Check the goal is complete"]',
                        "round_count": 1, "changes": [], "elapsed_s": 0.0, "self_check": None}
            if "This is a check step" in msg:
                return {"ok": True, "reply": "CHECK: PASS", "round_count": 1, "changes": [],
                        "elapsed_s": 0.0, "self_check": None}
            if "LOCKA" in msg and not gate_l.is_set():
                entered_l.set()
                gate_l.wait(timeout=8)
            return {"ok": True, "reply": "Step finished.", "round_count": 1, "changes": [],
                    "elapsed_s": 0.0, "self_check": None}

        ms_l = cm.CodingMissionService(data6, ws6, lock_chat, allowed_models=["bubba-4b-coding"],
                                       gpu_acquire=acc_l, gpu_release=rel_l, poll_s=0.01)
        ms_l.start({"project_id": pid_la, "goal": "LOCKA busy goal", "model": "bubba-4b-coding",
                    "acceptance": "auto", "thinking": "low"})
        entered_l.wait(timeout=5)
        mid_la = ((ms_l.state({"project_id": pid_la}).get("mission") or {}).get("id")) or ""
        ms_l.start({"project_id": pid_lb, "goal": "LOCKB waiting goal", "model": "bubba-4b-coding",
                    "acceptance": "auto", "thinking": "low"})
        time.sleep(0.3)
        b_queued = (ms_l.state({"project_id": pid_lb}).get("mission") or {}).get("status") == "queued"
        cl_l = ms_l.clear({"project_id": pid_la})
        a_stays = (ms_l.state({"project_id": pid_la}).get("mission") or {}).get("status") in ("running", "planning")
        ms_l.pause({"project_id": pid_la, "mission_id": mid_la})
        gate_l.set()
        wait_until(lambda: (ms_l.state({"project_id": pid_la}).get("mission") or {}).get("status") == "paused",
                   timeout=8, interval=0.02)
        wait_until(lambda: (ms_l.state({"project_id": pid_lb}).get("mission") or {}).get("status") == "done",
                   timeout=10, interval=0.02)
        b_done = (ms_l.state({"project_id": pid_lb}).get("mission") or {}).get("status") == "done"
        ck(checks, "clear_keeps_active_mission",
           b_queued and cl_l.get("cleared") == 0 and cl_l.get("kept_active") == 1 and a_stays,
           {"clear": cl_l, "b_queued": b_queued})
        ck(checks, "pause_releases_lock_for_queued_mission",
           b_done and not lock_l,
           {"b_done": b_done, "lock": sorted(lock_l)})

        # ---------- stop the service cleanly at the end ----------
        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"CODING MISSION RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("CODING MISSION ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in (server, model_server):
            try:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
            except Exception:
                pass
        try:
            if "svc" in locals():
                svc.missions.shutdown()
        except Exception:
            pass
        try:
            if TEST_DIR.exists():
                shutil.rmtree(TEST_DIR, ignore_errors=True)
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
