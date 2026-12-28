#!/usr/bin/env python3
"""Pass 105b concurrency, resource guard and FreeDive orchestrator test (light).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp copy of config/ and a temp data folder, plus a fake model server.
Checks:
  - source defaults (endpoint 32, local 2, bubba 1) and per-agent override;
  - concurrency and all three threshold settings save and validate in Settings;
  - a resource threshold queues a new agent instead of starting it, shows the
    waiting message, starts it when resources free up, and none is lost;
  - max concurrent slots queue extra agents, none is lost, and a queued agent
    never blocks a running one; Stop removes a queued agent; queueWhenBusy is
    editable and can turn queuing off;
  - the Agent run panel markers show and hide correctly;
  - FreeDive orchestrator splits a goal into steps with a fake helper and stops
    cleanly; with the toggle off it is unavailable and says so;
  - the shared model-load lock is still present; real website data is untouched.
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
OUT_TXT = LOGS / "pass105b-website-concurrency-test.txt"
OUT_JSON = LOGS / "pass105b-website-concurrency-test.json"
TEST_DIR = bp.TEMP / f"_website_concurrency_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
REAL_DATA = ROOT / "website" / "data"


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

    def req(self, method, path, body=None, timeout=90):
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

    def post(self, path, body=None, timeout=90):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)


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
        self._send(200, {"id": "fake-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "Queued agent reply."},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:800]}", flush=True)


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    before_hash = data_hash(REAL_DATA)
    log(f"=== Pass 105b website concurrency test started {res['started']} ===")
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
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{model_port}"
        probe = {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
        svc._resource_probe = lambda: dict(probe)
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, fake model {model_port}")

        # ---------- page markers ----------
        st_h, html = c.req("GET", "/")
        st_a, app_js = c.req("GET", "/app.js")
        st_c, css = c.req("GET", "/styles.css")
        ck(checks, "agent_run_panel_markers",
           st_h == 200 and st_a == 200 and st_c == 200
           and all(x in html for x in ('id="chat-agent-run"', 'id="chat-agent-run-list"',
                                       'id="chat-agent-run-stop-all"', 'id="cw-agent-run"',
                                       'id="cw-agent-run-list"', 'id="cw-agent-run-stop-all"',
                                       'id="chat-orchestrate"', 'id="cw-orchestrate"'))
           and all(x in app_js for x in ("renderAgentRun", "loadAgentRun", "/api/concurrency",
                                         "/api/freedive/orchestrate", "appendDelegationRows",
                                         "orchestrateGoal")),
           {"status": st_h})
        ck(checks, "agent_run_panel_shows_and_hides_logic",
           all(x in app_js for x in ("renderAgentRun", "loadAgentRun", "/api/concurrency",
                                     "panel.hidden = rows.length === 0",
                                     "Agents are waiting for resources", "/api/freedive/orchestrate",
                                     "appendDelegationRows"))
           and all(x in css for x in (".agent-run-panel", ".agent-run-panel[hidden]",
                                       ".agent-run-row", ".delegation-row"))
           and 'id="chat-agent-run" class="agent-run-panel" aria-label="Agent run" hidden' in html
           and 'id="cw-agent-run" class="agent-run-panel" aria-label="Agent run" hidden' in html,
           {"has_css": ".agent-run-panel" in css})

        # ---------- defaults, overrides and settings ----------
        st_s, st0 = c.req("GET", "/api/concurrency")
        cfg0 = st0.get("settings") or {}
        ck(checks, "source_defaults_endpoint_high_local_low_bubba_one",
           st_s == 200 and cfg0.get("defaults") == {"local": 2, "endpoint": 32, "bubba": 1}
           and cfg0.get("resources") == {"vramPct": 90, "gpuUtilPct": 90, "systemRamPct": 80}
           and cfg0.get("queueWhenBusy") is True,
           cfg0)
        st_ag, ag = c.post("/api/agents/save", {"id": "code", "max_concurrent": 1})
        st_ag2, ag2 = c.post("/api/agents/save", {"id": "code", "max_concurrent": 0})
        st_s2, st1 = c.req("GET", "/api/concurrency")
        ck(checks, "per_agent_override_saved_and_refused",
           st_ag == 200 and ((ag.get("concurrency") or {}).get("perAgent") or {}).get("code") == 1
           and ((st1.get("settings") or {}).get("perAgent") or {}).get("code") == 1
           and st_ag2 == 400 and "whole number of 1 or more" in (ag2.get("error") or ""),
           {"ag": ag.get("concurrency"), "bad": ag2.get("error")})
        st_set, settings = c.req("GET", "/api/settings?q=concurrency")
        rows = [r for s in (settings.get("sections") or []) for r in s["settings"]]
        row_ids = {r["id"] for r in rows}
        ck(checks, "concurrency_settings_rows_present",
           "concurrency.json::defaults.local" in row_ids
           and "concurrency.json::defaults.endpoint" in row_ids
           and "concurrency.json::resources.vramPct" in row_ids
           and "concurrency.json::resources.gpuUtilPct" in row_ids
           and "concurrency.json::resources.systemRamPct" in row_ids
           and "concurrency.json::queueWhenBusy" in row_ids
           and any(rid == "concurrency.json::perAgent" or rid.startswith("concurrency.json::perAgent.")
                   for rid in row_ids),
           {"ids": sorted(row_ids)})
        st_l, saved_l = c.post("/api/settings/save", {"id": "concurrency.json::defaults.local", "value": 1})
        st_bad, bad_l = c.post("/api/settings/save", {"id": "concurrency.json::defaults.local", "value": 0})
        st_t, saved_t = c.post("/api/settings/save", {"id": "concurrency.json::resources.vramPct", "value": 85})
        st_tb, bad_t = c.post("/api/settings/save", {"id": "concurrency.json::resources.vramPct", "value": 150})
        st_g, saved_g = c.post("/api/settings/save", {"id": "concurrency.json::resources.gpuUtilPct", "value": 70})
        st_r, saved_r = c.post("/api/settings/save", {"id": "concurrency.json::resources.systemRamPct", "value": 75})
        st_q, saved_q = c.post("/api/settings/save", {"id": "concurrency.json::queueWhenBusy", "value": False})
        ck(checks, "thresholds_and_queue_behaviour_editable_and_validated",
           st_l == 200 and st_bad == 400 and "1 or more" in (bad_l.get("error") or "")
           and st_t == 200 and st_tb == 400 and "between 1 and 100" in (bad_t.get("error") or "")
           and st_g == 200 and st_r == 200 and st_q == 200
           and svc.concurrency.settings_public()["defaults"]["local"] == 1
           and svc.concurrency.settings_public()["resources"]["vramPct"] == 85
           and svc.concurrency.settings_public()["queueWhenBusy"] is False,
           {"local": saved_l, "vram": saved_t, "queue": saved_q, "bad": bad_t})
        # Put queue behaviour back on and raise thresholds for the next checks.
        c.post("/api/settings/save", {"id": "concurrency.json::queueWhenBusy", "value": True})
        c.post("/api/settings/save", {"id": "concurrency.json::resources.vramPct", "value": 90})
        c.post("/api/settings/save", {"id": "concurrency.json::resources.gpuUtilPct", "value": 90})
        c.post("/api/settings/save", {"id": "concurrency.json::resources.systemRamPct", "value": 80})
        c.post("/api/settings/save", {"id": "concurrency.json::defaults.local", "value": 2})
        c.post("/api/agents/save", {"id": "code", "max_concurrent": ""})

        # ---------- resource threshold queues and none is lost ----------
        c.post("/api/agents/save", {"id": "code", "model": "bubba-4b-coding", "reasoning": "low"})
        probe.update({"gpu_vram_pct": 95, "gpu_util_pct": 20, "ram_pct": 20})
        FakeModel.calls = []
        box = {}

        def call_agent():
            box["res"] = Client(port).post("/api/agents/chat",
                                           {"agent_id": "code", "message": "Do work.", "tool": "none"},
                                           timeout=30)

        th = threading.Thread(target=call_agent, daemon=True)
        th.start()
        queued_seen = None
        for _ in range(60):
            time.sleep(0.05)
            st_poll, poll = c.req("GET", "/api/concurrency")
            if (poll.get("queued") or []) and not (poll.get("running") or []):
                queued_seen = poll
                break
        qrow = (queued_seen or {}).get("queued", [{}])[0]
        ck(checks, "resource_threshold_queues_agent_and_says_so",
           queued_seen is not None and len(FakeModel.calls) == 0
           and qrow.get("agent") == "code" and qrow.get("model") == "bubba-4b-coding"
           and qrow.get("state") == "queued" and "GPU VRAM" in (qrow.get("reason") or "")
           and queued_seen.get("waiting") is True
           and queued_seen.get("waiting_text") == "Agents are waiting for resources.",
           {"queued": queued_seen})
        probe.update({"gpu_vram_pct": 10, "gpu_util_pct": 10, "ram_pct": 10})
        th.join(timeout=10)
        st_done, rep_done = box.get("res", (0, {}))
        st_after, after = c.req("GET", "/api/concurrency")
        ck(checks, "queued_agent_runs_when_resources_free_and_none_lost",
           st_done == 200 and rep_done.get("reply") == "Queued agent reply."
           and len(FakeModel.calls) == 1 and not (after.get("queued") or [])
           and not (after.get("running") or []) and after.get("waiting") is False,
           {"status": st_done, "reply": rep_done.get("reply"), "calls": len(FakeModel.calls),
            "after": after})

        # ---------- max concurrent slots, no lost task, queued never blocks running ----------
        svc.concurrency.cfg["defaults"]["local"] = 1
        gate = threading.Event()
        started_first = threading.Event()
        done = {}

        def task_fn(name):
            def fn(_task):
                started_first.set()
                if name in ("one", "three"):
                    gate.wait(5)
                return {"name": name}
            return fn

        t1 = svc.concurrency.submit("task-one", source="local", agent="code", model="bubba-4b-coding",
                                    fn=task_fn("one"))
        started_first.wait(2)
        t2 = svc.concurrency.submit("task-two", source="local", agent="code", model="bubba-4b-coding",
                                    fn=task_fn("two"))
        st_q2, q2 = c.req("GET", "/api/concurrency")
        queued_ids = [r["task_id"] for r in (q2.get("queued") or [])]
        running_ids = [r["task_id"] for r in (q2.get("running") or [])]
        gate.set()
        t1["event"].wait(5)
        t2["event"].wait(5)
        done = {"one": t1.get("result"), "two": t2.get("result"),
                "q_ids": queued_ids, "run_ids": running_ids}
        ck(checks, "max_concurrent_queues_extra_and_none_lost",
           t2.get("result") == {"name": "two"} and t1.get("result") == {"name": "one"}
           and "task-two" in queued_ids and "task-one" in running_ids
           and t2.get("event").is_set() and t1.get("event").is_set(),
           done)

        # Stop a queued agent removes it cleanly.
        gate.clear()
        started_first.clear()
        t3 = svc.concurrency.submit("task-three", source="local", agent="code", model="bubba-4b-coding",
                                    fn=task_fn("three"))
        started_first.wait(2)
        t4 = svc.concurrency.submit("task-four", source="local", agent="code", model="bubba-4b-coding",
                                    fn=task_fn("four"))
        st_stop, stopped = c.post("/api/concurrency/stop", {"task_id": "task-four"})
        st_q3, q3 = c.req("GET", "/api/concurrency")
        gate.set()
        t3["event"].wait(5)
        st_q4, q4 = c.req("GET", "/api/concurrency")
        ck(checks, "stop_queued_agent_cleanly",
           st_stop == 200 and "task-four" in (stopped.get("stopped") or [])
           and t4["event"].is_set() and not any(r["task_id"] == "task-four"
                                                for r in (q3.get("queued") or []))
           and any(r["task_id"] == "task-three" for r in (q3.get("running") or []))
           and not (q4.get("running") or []) and not (q4.get("queued") or []),
           {"stop": stopped, "q3": q3, "q4": q4})
        svc.concurrency.cfg["defaults"]["local"] = 2

        # Shared model-load lock still exists.
        ck(checks, "shared_model_load_lock_present",
           callable(getattr(svc.benchmarks, "acquire_service_lock", None))
           and callable(getattr(svc.benchmarks, "release_service_lock", None)))

        # ---------- FreeDive orchestrator ----------
        # Pass 139: with FreeDive off, Orchestrate still works for agent/coding steps.
        off_calls = []
        st_o0, o0 = c.req("GET", "/api/freedive/orchestrator")
        svc.orchestrator.planner = lambda goal: [
            {"text": "Plan the work", "agent": "brain"},
            {"text": "Write the code", "agent": "code"},
            {"text": "Take a screenshot", "kind": "tool", "tool": "screenshot"}]
        svc.orchestrator.agent_runner = lambda step: (off_calls.append(step.get("agent")) or
                                                      {"model": "fake-off-model", "did": "did " + step.get("text", "")[:20]})
        svc.orchestrator.tool_runner = lambda step: {"model": "fake-tool", "did": "ran tool"}
        st_ob, o_off = c.post("/api/freedive/orchestrate", {"goal": "Plan the work. Write the code. Take a screenshot."})
        off_rows = o_off.get("rows") or []
        ck(checks, "orchestrator_agents_only_when_freedive_off",
           st_o0 == 200 and o0.get("available") is False and o0.get("agents_only") is True
           and o0.get("freedive") is False and "coding and agent work" in (o0.get("message") or "")
           and st_ob == 200 and o_off.get("ok") is True and o_off.get("mode") == "agents_only"
           and o_off.get("freedive") is False and o_off.get("step_count") == 3
           and off_calls == ["brain", "code"]
           and [r.get("status") for r in off_rows] == ["done", "done", "needs_freedive"]
           and off_rows[0].get("model") == "fake-off-model"
           and "needs FreeDive on" in (off_rows[2].get("did") or "")
           and "coding and agent work" in (o_off.get("note") or ""),
           {"state": o0, "status": st_ob, "post": o_off, "off_calls": off_calls})
        # Turn FreeDive on in memory (fake bridge state; no helper is started).
        svc.freedive.state.update({"on": True, "consent": True, "whole_screen_consent": True})
        calls = []

        def fake_planner(goal):
            calls.append(("plan", goal))
            return [{"text": "Plan the work", "agent": "brain"},
                    {"text": "Write the code", "agent": "code"},
                    {"text": "Run the checks", "agent": "qa"}]

        def fake_agent(step):
            calls.append(("agent", step.get("agent"), step.get("text")))
            return {"model": "fake-helper-model", "did": "did " + step.get("text", "")[:30], "tokens": 12}

        svc.orchestrator.set_planner(fake_planner) if hasattr(svc.orchestrator, "set_planner") else None
        svc.orchestrator.planner = fake_planner
        svc.orchestrator.agent_runner = fake_agent
        svc.orchestrator.tool_runner = lambda step: {"model": "fake-tool", "did": "ran tool"}
        st_or, orr = c.post("/api/freedive/orchestrate", {"goal": "Plan the work. Write the code. Run the checks.",
                                                          "chat_id": ""})
        rows = orr.get("delegation_rows") or orr.get("rows") or []
        ck(checks, "orchestrator_splits_goal_and_delegates_rows",
           st_or == 200 and orr.get("ok") is True and orr.get("step_count") == 3
           and [r.get("agent") for r in rows] == ["brain", "code", "qa"]
           and all(r.get("model") == "fake-helper-model" and r.get("did") for r in rows)
           and all(r.get("status") == "done" for r in rows),
           {"status": st_or, "rows": rows})

        # Pass 133: maxTurns in config/freedive.json caps the steps of one task.
        _b133 = svc.orchestrator.bridge
        _cfg133 = dict(getattr(_b133, "config", {}) or {})
        _had_cfg133 = hasattr(_b133, "config")
        try:
            _b133.config = dict(_cfg133, maxTurns=2)
            st_ot, ot = c.post("/api/freedive/orchestrate", {"goal": "Plan one. Write two. Check three."})
        finally:
            if _had_cfg133:
                _b133.config = _cfg133
            else:
                try:
                    del _b133.config
                except Exception:
                    pass
        ck(checks, "orchestrator_max_turns_caps_steps",
           st_ot == 200 and ot.get("ok") is True and ot.get("step_count") == 2
           and len(ot.get("rows") or ot.get("delegation_rows") or []) == 2,
           {"status": st_ot, "step_count": ot.get("step_count"), "rows": ot.get("rows")})

        # Stop during a hit: the running delegation stops cleanly and rows are marked.
        stop_calls = []

        def slow_agent(step):
            calls.append(("slow", step.get("agent")))
            if step.get("n") == 1:
                svc.orchestrator._stop.set()
            return {"model": "fake-helper-model", "did": "first step done"}

        svc.orchestrator.agent_runner = slow_agent
        st_os, ores = c.post("/api/freedive/orchestrate", {"goal": "One. Two. Three."})
        orows = ores.get("rows") or []
        ck(checks, "orchestrator_stops_cleanly_with_others",
           st_os == 200 and ores.get("stopped") is True
           and len(orows) == 3 and orows[0].get("did") == "first step done"
           and all(r.get("status") == "stopped" for r in orows[1:]),
           {"rows": orows})
        st_fs, fstop = c.post("/api/freedive/stop", {})
        ck(checks, "orchestrator_stop_calls_bridge",
           st_fs == 200 and svc.freedive.state.get("on") is False,
           {"stop": fstop})
        svc.freedive.state.update({"on": True, "consent": True})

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
        try:
            svc.concurrency.shutdown()
        except Exception:
            pass
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE CONCURRENCY RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
