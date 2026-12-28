#!/usr/bin/env python3
"""Pass 110 computer-use extras test (light; fake helper, no screen, no real input).

Uses the fake helper layer already in the repo (scripts/freedive_fake_helper.py)
and the real FreediveService and FreediveBridge on a free temp loopback port
outside 8080-8089. No screenshot of the real screen, no mouse, no keyboard and
no model call happen here. Temp files live under tmp/ and are removed at the end.

Checks:
  1. Emergency stop stops held input and reports the user stop to the model.
  2. A blocked window title and a blocked folder path are refused before any call.
  3. Read-only mode refuses clicks and typing and still allows a screenshot read.
  4. The action log records every action with time, detail, window and approval,
     newest first, and saves to a text file.
  5. Screenshot limits keep only maxShotsPerChat files, the interval setting
     refuses a rapid second shot, chat delete removes that chat's shots, and
     shutdown clears every shot.
  6. The step limit asks the user to carry on, and Carry on allows more actions.
  7. Computer actions count in the usage counter with kind computer_use.
  8. Website panel and settings endpoints: /api/computer/state, readonly,
     continue, log/save, emergency-stop, settings rows for the new keys and the
     do-not-touch windows list, usage count, page markers and unchanged CSP.

Writes logs/pass110-computer-use-extras-test.txt and .json.
"""
import http.client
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
import freedive_bridge as fb  # noqa: E402
import freedive_service as fs  # noqa: E402
import service_guard as sg  # noqa: E402
import token_counter as tc  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass110-computer-use-extras-test.txt"
OUT_JSON = LOGS / "pass110-computer-use-extras-test.json"
TEST_DIR = bp.TEMP / f"_computer_use_extras_{os.getpid()}"
DATA_DIR = TEST_DIR / "data"
FD_DIR = DATA_DIR / "freedive"
DENY_FILE = TEST_DIR / "deny.json"
CONFIG_FILE = TEST_DIR / "freedive.json"
WINDOW_FILE = TEST_DIR / "window.txt"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


class Results:
    def __init__(self):
        self.rows = []
        self.t0 = time.perf_counter()

    def check(self, name, ok, detail=""):
        self.rows.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        return bool(ok)

    def passed(self):
        return sum(1 for r in self.rows if r["ok"])

    def total(self):
        return len(self.rows)


def free_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if 1024 <= port <= 65535 and port not in fs.FORBIDDEN_PORTS:
            return port
    raise RuntimeError("no free test port")


def read_log(path):
    if not Path(path).is_file():
        return []
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def set_window(text):
    WINDOW_FILE.write_text(text, encoding="utf-8")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=30):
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

    def post(self, path, body=None):
        st, data, _h = self.req("POST", path, body if body is not None else {})
        return st, data


def run_part_a(res):
    server = None
    svc = None
    bridge = None
    port = free_port()
    fake_log = FD_DIR / "fake-helper.log"
    cfg = {
        "installHome": str(ROOT / "tools" / "freedive"),
        "dataDir": str(FD_DIR),
        "homeDir": str(FD_DIR / "home"),
        "cacheDir": str(FD_DIR / "cache"),
        "tempDir": str(FD_DIR / "tmp"),
        "modelsDir": str(FD_DIR / "models"),
        "shotsDir": str(FD_DIR / "shots"),
        "denyListFile": str(DENY_FILE),
        "pythonExe": sys.executable,
        "helperScript": str(ROOT / "scripts" / "freedive_fake_helper.py"),
        "portCandidates": [port],
        "idleStopS": 60,
        "helperTimeoutS": 10,
        "callTimeoutS": 8,
        "screenshotMaxEdge": 1280,
        "maxShotBytes": 400000,
        "maxActionsPerTurn": 50,
        "maxActionsInARow": 20,
        "readOnlyMode": False,
        "maxShotsPerChat": 3,
        "minShotIntervalS": 0,
        "requireWholeScreenConsent": True,
        "browserCandidates": [str(Path(os.environ.get("PROGRAMFILES") or ".") / "BraveSoftware/Brave-Browser/Application/brave.exe")],
    }
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    DNS = {"drives": [], "folders": ["Secret Folder"], "paths": [], "windows": ["Bank Window"]}
    DENY_FILE.write_text(json.dumps(DNS), encoding="utf-8")
    set_window("Normal Editor")
    os.environ["FREEDIVEFAKE_WINDOW_FILE"] = str(WINDOW_FILE)
    svc = fs.FreediveService(CONFIG_FILE, port=port)
    svc.port = port
    svc.port_file.write_text(str(port), encoding="utf-8")
    server = sg.LocalHTTPServer(("127.0.0.1", port), fs.make_handler(svc))
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    bridge = fb.FreediveBridge(ROOT, DATA_DIR, config_path=CONFIG_FILE)
    counter = tc.TokenCounter(TEST_DIR / "usage")

    def sink(action, detail, allowed):
        counter.report_estimated("Tools", model="freedive_" + str(action), agent="computer use",
                                 prompt_text=str(detail or ""), answer_text="",
                                 note="estimated: computer action (FreeDive)", kind="computer_use")
    bridge.usage_sink = sink
    bridge.toggle({"on": True, "consent": True, "whole_screen_consent": True})

    # 1. Emergency stop stops held input and reports the user stop.
    held = bridge.dispatch("freedive_key", {"name": "hold:shift"}, chat_id="em", message_id="m1", acceptance="auto")
    before_stop = read_log(fake_log)
    em = bridge.emergency_stop("em")
    after_stop = read_log(fake_log)
    stop_rows = [r for r in after_stop if r.get("op") == "stop"]
    after_call = bridge.dispatch("freedive_click", {"x": 1, "y": 2}, chat_id="em", message_id="m2", acceptance="auto")
    em_ok = (held.get("ok") is True and em.get("ok") is True and em.get("stopped_by_user") is True
             and em.get("on") is False and "user" in (em.get("message") or "").lower()
             and "emergency" in (em.get("message") or "").lower()
             and "shift" in (em.get("released") or [])
             and bool(stop_rows) and "shift" in (stop_rows[-1].get("released") or [])
             and after_call.get("ok") is False and after_call.get("stopped_by_user") is True
             and "user" in (after_call.get("error") or "").lower()
             and "stop" in (after_call.get("error") or "").lower())
    res.check("1 emergency stop stops a run and reports the user stop", em_ok,
              f"em={em.get('message')} released={em.get('released')} after={after_call.get('error')}")

    # 2. Blocked window and folder path are refused before any call.
    bridge.toggle({"on": True, "consent": True, "whole_screen_consent": True})
    shots_before = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    set_window("Bank Window")
    blocked_shot = bridge.dispatch("freedive_screenshot", {}, chat_id="blk", message_id="m1", acceptance="auto")
    shots_after = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    set_window("Normal Editor")
    opens_before = len([r for r in read_log(fake_log) if r.get("op") == "open"])
    blocked_path = bridge.dispatch("freedive_open", {"target": "Secret Folder/report.txt"},
                                   chat_id="blk", message_id="m2", acceptance="auto")
    opens_after = len([r for r in read_log(fake_log) if r.get("op") == "open"])
    scope = bridge.scope_state()
    blk_ok = (blocked_shot.get("ok") is False and "do-not-touch" in (blocked_shot.get("error") or "")
              and "deny list" in (blocked_shot.get("error") or "") and shots_after == shots_before
              and blocked_path.get("ok") is False and "deny list" in (blocked_path.get("error") or "")
              and opens_after == opens_before
              and any("Bank Window" in p for p in (scope.get("places") or []))
              and scope.get("windows") == 1)
    res.check("2 blocked window or path is refused before any action", blk_ok,
              f"shot={blocked_shot.get('error')} path={blocked_path.get('error')} scope={scope.get('places')}")

    # 3. Read-only refuses clicks and typing, still allows screenshot reads.
    bridge.set_read_only(True)
    cfg_ro = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    ro_shot_before = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    ro_shot = bridge.dispatch("freedive_screenshot", {}, chat_id="ro", message_id="m1", acceptance="auto")
    ro_shot_after = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    clicks_before = len([r for r in read_log(fake_log) if r.get("op") == "click"])
    ro_click = bridge.dispatch("freedive_click", {"x": 5, "y": 6}, chat_id="ro", message_id="m2", acceptance="auto")
    ro_type = bridge.dispatch("freedive_type", {"text": "hello"}, chat_id="ro", message_id="m2", acceptance="auto")
    clicks_after = len([r for r in read_log(fake_log) if r.get("op") == "click"])
    ro_ok = (cfg_ro.get("readOnlyMode") is True and ro_shot.get("ok") is True and ro_shot_after == ro_shot_before + 1
             and ro_click.get("ok") is False and ro_type.get("ok") is False
             and "read-only" in (ro_click.get("error") or "").lower()
             and "read-only" in (ro_type.get("error") or "").lower() and clicks_after == clicks_before)
    res.check("3 read-only mode refuses clicks and typing, allows reads", ro_ok,
              f"read_only_cfg={cfg_ro.get('readOnlyMode')} shot_ok={ro_shot.get('ok')} click={ro_click.get('error')}")
    bridge.set_read_only(False)

    # 4. Action log records every action and its approval, newest first, and saves.
    pend = bridge.dispatch("freedive_click", {"x": 77, "y": 88}, chat_id="log", message_id="m1", acceptance="ask")
    kept = bridge.keep(pend.get("change_id") or "")
    pend2 = bridge.dispatch("freedive_type", {"text": "undo me"}, chat_id="log", message_id="m2", acceptance="ask")
    undone = bridge.undo(pend2.get("change_id") or "")
    log_shot = bridge.dispatch("freedive_screenshot", {}, chat_id="log", message_id="m3", acceptance="auto")
    log_deny = bridge.dispatch("freedive_open", {"target": "Secret Folder/x.txt"},
                               chat_id="log", message_id="m4", acceptance="auto")
    rows = bridge.action_log("log")
    actions = [(r.get("action"), r.get("allowed"), r.get("approval")) for r in rows]
    fields_ok = all(k in rows[0] for k in ("time", "action", "detail", "window", "allowed", "approval")) if rows else False
    click_row = next((r for r in rows if r.get("action") == "freedive_click" and r.get("allowed") is True), None)
    type_row = next((r for r in rows if r.get("action") == "freedive_type" and r.get("allowed") is False
                     and "denied" in str(r.get("approval"))), None)
    shot_row = next((r for r in rows if r.get("action") == "freedive_screenshot" and r.get("allowed") is True), None)
    deny_row = next((r for r in rows if r.get("action") == "freedive_open" and r.get("allowed") is False), None)
    ts_desc = all(rows[i].get("ts", 0) >= rows[i + 1].get("ts", 0) for i in range(len(rows) - 1))
    saved = bridge.save_action_log("log")
    saved_path = Path(saved.get("path") or "")
    saved_text = saved_path.read_text(encoding="utf-8") if saved_path.is_file() else ""
    log_ok = (pend.get("pending_approval") is True and kept.get("ok") is True and undone.get("ok") is True
              and log_shot.get("ok") is True and log_deny.get("ok") is False
              and fields_ok and ts_desc and bool(rows)
              and click_row is not None and "77" in (click_row.get("detail") or "")
              and click_row.get("window") == "Normal Editor" and click_row.get("approval") == "kept_by_user"
              and type_row is not None and shot_row is not None and deny_row is not None
              and saved.get("ok") is True and saved_path.is_file() and "freedive_click" in saved_text
              and str(saved_path.resolve()).startswith(str(FD_DIR.resolve())))
    res.check("4 action log records every action and approval, saves to text", log_ok,
              f"actions={actions[:8]} saved={saved.get('path')} exists={saved_path.is_file()}")

    # 5. Screenshot limits, interval, chat delete cleanup and shutdown cleanup.
    shot_ids = []
    for i in range(5):
        out = bridge.dispatch("freedive_screenshot", {}, chat_id="shots", message_id=f"ms{i}", acceptance="auto")
        if out.get("shot_id"):
            shot_ids.append(out["shot_id"])
    shots_kept = bridge.shots_for_chat("shots")
    kept_ids = {r.get("shot_id") for r in shots_kept}
    files_exist = {sid: (FD_DIR / "shots" / f"{sid}.jpg").is_file() for sid in shot_ids}
    limit_ok = (len(shot_ids) == 5 and len(shots_kept) == 3 and set(shot_ids[-3:]) == kept_ids
                and all(files_exist[sid] is False for sid in shot_ids[:2])
                and all(files_exist[sid] is True for sid in shot_ids[-3:]))
    bridge.min_shot_interval_s = 60
    before_interval = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    too_soon = bridge.dispatch("freedive_screenshot", {}, chat_id="shots", message_id="mint", acceptance="auto")
    after_interval = len([r for r in read_log(fake_log) if r.get("op") == "shot"])
    bridge.min_shot_interval_s = 0
    interval_ok = (too_soon.get("ok") is False and ("too soon" in (too_soon.get("error") or "")
                   or "wait" in (too_soon.get("error") or "")) and after_interval == before_interval)
    del_shot = bridge.dispatch("freedive_screenshot", {}, chat_id="delchat", message_id="md", acceptance="auto")
    del_id = del_shot.get("shot_id") or ""
    del_file = FD_DIR / "shots" / f"{del_id}.jpg"
    del_existed = del_file.is_file()
    removed = bridge.delete_chat_shots("delchat")
    del_ok = (del_existed and removed == 1 and not del_file.is_file() and not bridge.shots_for_chat("delchat")
              and all((FD_DIR / "shots" / f"{sid}.jpg").is_file() for sid in shot_ids[-3:]))
    res.check("5a screenshot limit keeps maxShotsPerChat and interval refuses a rapid shot",
              limit_ok and interval_ok,
              f"ids={len(shot_ids)} kept={sorted(kept_ids)} interval={too_soon.get('error')}")
    res.check("5b deleting a chat removes its screenshots only", del_ok,
              f"existed={del_existed} removed={removed}")

    # 6. Step limit asks to carry on; Carry on allows more actions.
    bridge.max_actions_in_row = 2
    bridge.continue_chat("limit-chat")
    c1 = bridge.dispatch("freedive_click", {"x": 1, "y": 1}, chat_id="limit-chat", message_id="l1", acceptance="auto")
    c2 = bridge.dispatch("freedive_click", {"x": 2, "y": 2}, chat_id="limit-chat", message_id="l1", acceptance="auto")
    clicks_before_limit = len([r for r in read_log(fake_log) if r.get("op") == "click"])
    c3 = bridge.dispatch("freedive_click", {"x": 3, "y": 3}, chat_id="limit-chat", message_id="l1", acceptance="auto")
    clicks_after_limit = len([r for r in read_log(fake_log) if r.get("op") == "click"])
    pstate = bridge.panel_state("limit-chat")
    cont = bridge.continue_chat("limit-chat")
    pstate2 = bridge.panel_state("limit-chat")
    c4 = bridge.dispatch("freedive_click", {"x": 4, "y": 4}, chat_id="limit-chat", message_id="l1", acceptance="auto")
    step_ok = (c1.get("ok") is True and c2.get("ok") is True and c3.get("ok") is False
               and c3.get("need_continue") is True and c3.get("ask_user") is True
               and "carry on" in (c3.get("error") or "").lower()
               and clicks_after_limit == clicks_before_limit
               and pstate.get("needs_continue") is True and cont.get("ok") is True
               and pstate2.get("needs_continue") is False and c4.get("ok") is True)
    res.check("6 step limit asks to carry on, Carry on allows more actions", step_ok,
              f"c3={c3.get('error')} need_continue={pstate.get('needs_continue')} after={pstate2.get('needs_continue')}")
    bridge.max_actions_in_row = 20

    # 7. Computer actions counted in the usage counter with kind computer_use.
    usage_rows = [r for r in counter.rows() if r.get("kind") == "computer_use"]
    summary = counter.summary("total")
    usage_ok = (len(usage_rows) >= 8 and all(r.get("source") == "Tools" for r in usage_rows)
                and all(str(r.get("model") or "").startswith("freedive_") for r in usage_rows)
                and summary.get("computer_actions") == len(usage_rows))
    res.check("7 computer actions counted in usage with their own kind", usage_ok,
              f"rows={len(usage_rows)} summary={summary.get('computer_actions')}")

    # 8a. Shutdown clears every screenshot.
    bridge.shutdown()
    leftover = list((FD_DIR / "shots").glob("*.jpg"))
    index_left = (FD_DIR / "shots" / "index.json").exists()
    res.check("8a service shutdown deletes every screenshot", not leftover and not index_left,
              f"leftover={len(leftover)} index={index_left}")
    try:
        bridge.shutdown()
    except Exception:
        pass
    return cfg, port


def run_part_b(res, cfg_a, port_a):
    server = None
    svc = None
    base = TEST_DIR / "web"
    test_data = base / "data"
    test_config = base / "config"
    test_config.mkdir(parents=True, exist_ok=True)
    test_data.mkdir(parents=True, exist_ok=True)
    for p in sorted(bp.CONFIG.glob("*.json")):
        if p.name in ("serving-auth.json",):
            continue
        shutil.copy2(p, test_config / p.name)
    port = free_port()
    cfg_path = test_config / "website.json"
    web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    web_cfg["service"]["port"] = port
    cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
    svc = web.WebsiteService(cfg_path, port=port, data_dir=test_data,
                             log_file=base / "website.log", request_log=base / "requests.jsonl",
                             pid_file=base / "pids.json", children_file=base / "children.json",
                             site_kill_log=base / "kill.log")
    # Point the embedded FreeDive bridge at temp folders and the temp config copy.
    fd = svc.freedive
    fd.config_path = test_config / "freedive.json"
    fd.deny_file = test_config / "computer-scope.json"
    fd.fd_dir = test_data / "freedive"
    fd.fd_dir.mkdir(parents=True, exist_ok=True)
    fd.service_dir = test_data / "freedive" / "service"
    fd.service_dir.mkdir(parents=True, exist_ok=True)
    fd.shots_dir = test_data / "freedive" / "shots"
    fd.shots_dir.mkdir(parents=True, exist_ok=True)
    fd.state_file = fd.fd_dir / "state.json"
    fd.pending_file = fd.fd_dir / "pending.json"
    fd.shot_index_file = fd.shots_dir / "index.json"
    fd._shot_index = {}
    fd.reload_config()
    server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    c = Client(port)

    st_html, html, h_html = c.req("GET", "/")
    st_app, app_js, _h = c.req("GET", "/app.js")
    st_css, css, _h = c.req("GET", "/styles.css")

    markers = [
        'id="chat-computer-panel"', 'id="cw-computer-panel"',
        'id="chat-computer-emergency"', 'id="cw-computer-emergency"',
        'id="chat-computer-readonly"', 'id="cw-computer-readonly"',
        'id="chat-computer-window"', 'id="cw-computer-window"',
        'id="chat-computer-log"', 'id="cw-computer-log"',
        'id="chat-computer-log-save"', 'id="cw-computer-log-save"',
        'id="chat-computer-carry-on"', 'id="cw-computer-carry-on"',
        'id="chat-computer-btn"', 'id="cw-computer-btn"',
        'Emergency stop', 'tells BubbaAI the stop came from the user',
    ]
    missing_markers = [m for m in markers if m not in html]
    js_bits = ['/api/computer/state', '/api/computer/readonly', '/api/computer/continue',
               '/api/computer/log/save', '/api/computer/emergency-stop', 'initComputerPanel',
               'computerRender', 'Computer actions', 'computer_actions']
    missing_js = [b for b in js_bits if b not in app_js]
    css_ok = all(x in css for x in ('.computer-panel', '.computer-emergency', '.computer-log', '.computer-stop-text'))
    no_inline = not re.search(r"\son[a-z]+\s*=", html) and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    res.check("8b panel page markers and CSP unchanged",
              st_html == 200 and st_app == 200 and st_css == 200
              and h_html.get("content-security-policy") == CSP_EXPECTED
              and not missing_markers and not missing_js and css_ok and no_inline,
              f"markers={missing_markers[:4]} js={missing_js[:4]} css={css_ok} csp={h_html.get('content-security-policy')}")

    st_cs, pstate, _h = c.req("GET", "/api/computer/state?chat_id=web&tab=chat")
    panel_ok = (st_cs == 200 and pstate.get("ok") is True and "read_only" in pstate
                and "window" in pstate and "action_log" in pstate and "needs_continue" in pstate
                and "computer_actions" in pstate and "emergency_text" in pstate)
    res.check("8c GET /api/computer/state returns the panel fields", panel_ok,
              f"status={st_cs} keys={sorted(pstate)[:12]}")

    st_ro, ro = c.post("/api/computer/readonly", {"read_only": True})
    disk_ro = json.loads((test_config / "freedive.json").read_text(encoding="utf-8"))
    st_ro2, ro2 = c.post("/api/computer/readonly", {"read_only": False})
    readonly_ok = (st_ro == 200 and ro.get("read_only") is True and disk_ro.get("readOnlyMode") is True
                   and st_ro2 == 200 and ro2.get("read_only") is False)
    res.check("8d read-only endpoint saves the setting and reports state", readonly_ok,
              f"status={st_ro} read_only={ro.get('read_only')} disk={disk_ro.get('readOnlyMode')}")

    st_cont, cont = c.post("/api/computer/continue", {"chat_id": "web"})
    st_save, saved = c.post("/api/computer/log/save", {"chat_id": "web"})
    saved_file = Path(saved.get("path") or "")
    save_ok = (st_cont == 200 and cont.get("ok") is True and cont.get("needs_continue") is False
               and st_save == 200 and saved.get("ok") is True and saved_file.is_file()
               and "BubbaAI computer action log" in saved_file.read_text(encoding="utf-8"))
    res.check("8e continue and log-save endpoints work", save_ok,
              f"cont={st_cont} save={st_save} file={saved.get('path')}")

    st_em, em = c.post("/api/computer/emergency-stop", {"chat_id": "web"})
    em_ok = (st_em == 200 and em.get("stopped_by_user") is True and em.get("on") is False
             and "user" in (em.get("message") or "").lower() and "emergency" in (em.get("message") or "").lower())
    res.check("8f emergency-stop endpoint reports the user stop", em_ok,
              f"status={st_em} msg={em.get('message')}")

    st_set, listed, _h = c.req("GET", "/api/settings")
    rows = {r["id"]: r for s in (listed.get("sections") or []) for r in s.get("settings") or []}
    wanted = ["freedive.json::readOnlyMode", "freedive.json::maxActionsInARow",
              "freedive.json::maxShotsPerChat", "freedive.json::minShotIntervalS",
              "computer-scope.json::windows"]
    settings_ok = (st_set == 200 and all(i in rows and rows[i].get("help") and rows[i].get("label")
                                         and "default" in rows[i] for i in wanted))
    res.check("8g settings list includes the new computer-use keys", settings_ok,
              f"missing={[i for i in wanted if i not in rows]}")

    st_win, saved_win = c.post("/api/settings/save",
                               {"id": "computer-scope.json::windows", "value": ["Bank Window"]})
    disk_scope = json.loads((test_config / "computer-scope.json").read_text(encoding="utf-8"))
    st_scope, scope, _h = c.req("GET", "/api/computer/scope")
    st_bad, bad = c.post("/api/settings/save", {"id": "computer-scope.json::windows", "value": "not-a-list"})
    st_ro3, _ro3 = c.post("/api/settings/save", {"id": "freedive.json::readOnlyMode", "value": True})
    live_ro = svc.freedive.read_only
    st_ro4, _ro4 = c.post("/api/settings/save", {"id": "freedive.json::readOnlyMode", "value": False})
    deny_ok = (st_win == 200 and disk_scope.get("windows") == ["Bank Window"]
               and st_scope == 200 and any("Bank Window" in p for p in (scope.get("places") or []))
               and st_bad == 400 and "list" in (bad.get("error") or "").lower()
               and st_ro3 == 200 and live_ro is True)
    res.check("8h do-not-touch windows list saves, blocks and refuses a bad value", deny_ok,
              f"save={st_win} scope={scope.get('places')} bad={bad.get('error')} live_ro={live_ro}")

    svc._record_computer_usage("freedive_click", "click x=1, y=2", True)
    st_u, usage, _h = c.req("GET", "/api/usage?window=total")
    usage_ok = (st_u == 200 and usage.get("computer_actions", 0) >= 1)
    res.check("8i usage endpoint shows the computer action count", usage_ok,
              f"computer_actions={usage.get('computer_actions')}")

    svc_text = (ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8", errors="replace")
    wired_ok = "delete_chat_shots" in svc_text and "computer_panel_state" in svc_text
    res.check("8j chat delete is wired to screenshot cleanup", wired_ok, "")
    return server, svc


def main():
    res = Results()
    server_b = None
    svc_b = None
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        FD_DIR.mkdir(parents=True, exist_ok=True)
        cfg_a, port_a = run_part_a(res)
        server_b, svc_b = run_part_b(res, cfg_a, port_a)
    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])
    finally:
        try:
            if svc_b is not None:
                svc_b.freedive.shutdown()
        except Exception:
            pass
        try:
            if server_b is not None:
                server_b.shutdown()
                server_b.server_close()
        except Exception:
            pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"]
                     + ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"computer_use_extras_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
    lines.append(summary)
    out = "\n".join(lines)
    print(out)
    try:
        OUT_TXT.write_text(out + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps({"ok": res.passed() == res.total(), "passed": res.passed(),
                                        "total": res.total(), "elapsed_s": elapsed, "checks": res.rows},
                                       indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("log write failed:", e)
    return 0 if res.passed() == res.total() else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
