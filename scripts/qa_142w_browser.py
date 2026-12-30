#!/usr/bin/env python3
"""Pass 142w live browser walk of screen-state fixes.

Starts the real website handler in-process on a temp port with temp data, a
fake chat-completions upstream (no model load, no GPU, no training), and a real
headless browser over the loopback debug port. Walks:
  - M13: Home tab is a real tab; ArrowLeft from Chat moves focus to it and shows Overview.
  - M11: Add Model popup traps Tab, closes on Escape and returns focus to its opener.
  - M9: Escape inside the open popup closes only the popup; a later Escape stops a chat stream.
  - H5: reloading a saved chat sets the select from prefs and the visible picker label matches it.
  - H6: a Models context-limit input keeps focus and typed text across the 5 s poll, and Save limit / Use default clear the dirty flag.
  - H7: a seeded Fine-tuner run detail keeps its #ft-more-steps input, focus and action button across the 1.4 s poll.
  - M7: a real slow coding search_files tool call is stopped mid-flight by the Stop button.

Writes logs/qa/pass142w/*.png and logs/pass142w-browser.json.
"""
import http.client
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402
import coding_workspace as cw  # noqa: E402
import website_service as web  # noqa: E402

SHOTS = bp.LOGS / "qa" / "pass142w"
QA_TMP = bp.TEMP / f"_qa142w_{os.getpid()}"
OUT = bp.LOGS / "pass142w-browser.json"


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free temp port")


class FakeModel(http.server.BaseHTTPRequestHandler):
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
            self._send(200, {"object": "list", "data": [
                {"id": "bubba-4b"}, {"id": "bubba-4b-coding"}, {"id": "bubba-9b"}]})
        elif path == "/tools":
            self._send(200, {"ok": True, "tools": [{"type": "function", "function": {
                "name": "qa_probe", "description": "QA probe tool",
                "parameters": {"type": "object", "properties": {}}}}]})
        else:
            self._send(404, {"error": "not found"})

    def _send_sse(self, chunks):
        raw = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks).encode("utf-8") + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            raw_in = self.rfile.read(n)
            body = json.loads(raw_in.decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path.split("?")[0] == "/v1/chat/completions":
            msgs = body.get("messages") or []
            blob = json.dumps(msgs, ensure_ascii=False)
            if "QA_SLOW_SEARCH" in blob:
                if any(isinstance(m, dict) and m.get("role") == "tool" for m in msgs):
                    self._send_sse([{"choices": [{"delta": {"content": "Search finished."}}]},
                                    {"choices": [{"delta": {}, "finish_reason": "stop"}]}])
                else:
                    args = json.dumps({"query": "ZZQ_NO_MATCH_QA_142W"})
                    self._send_sse([{"choices": [{"delta": {"tool_calls": [
                        {"index": 0, "id": "call_qa_slow_search", "type": "function",
                         "function": {"name": "search_files", "arguments": args}}]}}]},
                        {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]}])
                return
            self._send(200, {
                "id": "qa-142w", "object": "chat.completion",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "QA reply ready."},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7}})
            return
        self._send(404, {"error": "not found"})


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}, "shots": [], "console_errors": []}
    checks = out["checks"]

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False, default=str)[:700]
        print(line, flush=True)

    if QA_TMP.exists():
        shutil.rmtree(QA_TMP, ignore_errors=True)
    QA_TMP.mkdir(parents=True, exist_ok=True)
    data_dir = QA_TMP / "data"
    data_dir.mkdir()
    fake_port = pick_port()
    fake_srv = web.sg.LocalHTTPServer(("127.0.0.1", fake_port), FakeModel)
    fake_srv.daemon_threads = True
    threading.Thread(target=fake_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    site_srv = site_port = None
    proc = cdp = None
    try:
        site_port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = site_port
        cfg_path = QA_TMP / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=site_port, data_dir=data_dir,
                                 log_file=QA_TMP / "website.log", request_log=QA_TMP / "requests.jsonl",
                                 pid_file=QA_TMP / "pids.json", children_file=QA_TMP / "children.json",
                                 site_kill_log=QA_TMP / "kill.log")
        for key in ("llama_swap", "memory", "jspace", "graph"):
            svc.upstreams[key] = f"http://127.0.0.1:{fake_port}"

        # H7: seed one finished/paused Fine-tuner run on disk in the temp data folder.
        ft_run_id = "ft-20261229-170001-abc123"
        ft_dir = svc.finetune.runs_dir / ft_run_id
        (ft_dir / "checkpoints").mkdir(parents=True, exist_ok=True)
        ft_ts = "2026-12-29T17:00:01"
        (ft_dir / "run.json").write_text(json.dumps({
            "run_id": ft_run_id, "name": "QA seeded run", "target": "main_4b",
            "target_title": "Main model (Bubba 4B)", "engine": "dry_run", "state": "paused",
            "created": ft_ts, "updated": ft_ts, "context": 4096, "target_steps": 20,
            "current_session": 1, "model": {"path": "models/qa.gguf", "name": "qa.gguf", "bytes": 1},
            "dataset": {"name": "qa.txt", "examples_count": 3, "estimated_tokens": 100},
            "checkpoints_dir": str(ft_dir / "checkpoints"),
            "sessions": [{"session": 1, "state": "paused"}],
            "export_plan": {"title": "QA export plan", "implemented": False, "produces": "none", "note": ""},
        }, indent=2), encoding="utf-8")
        (ft_dir / "progress.json").write_text(json.dumps({
            "state": "paused", "step": 5, "target_steps": 20, "percent": 25.0,
            "elapsed_s": 1.2, "session": 1, "updated": ft_ts, "loss": 0.5}, indent=2), encoding="utf-8")

        # M7: real project with enough text that the Python content search runs for a few seconds.
        slow_parent = QA_TMP / "projects"
        slow_parent.mkdir(parents=True, exist_ok=True)
        proj = svc.coding.create_project({"name": "qa_slow_search", "parent": str(slow_parent)})["project"]
        proj_path = Path(proj["path"])
        line_block = "ordinary line for the QA slow search load 0123456789 abcdefghij\n" * 1000
        for fi in range(12):
            (proj_path / f"chunk_{fi:02d}.txt").write_text(line_block * 120, encoding="utf-8")
        search_trace = {"started": None, "ended": None, "cancel_at_exit": False, "files": 0}
        orig_py_search = svc.coding._search_with_python

        def traced_py_search(root, pattern, inc, exc, cancel=None):
            search_trace["started"] = time.monotonic()
            search_trace["ended"] = None
            search_trace["cancel_at_exit"] = False
            hits, trunc, files, skip = orig_py_search(root, pattern, inc, exc, cancel=cancel)
            search_trace["ended"] = time.monotonic()
            search_trace["cancel_at_exit"] = bool(cancel is not None and cancel.is_set())
            search_trace["files"] = files
            return hits, trunc, files, skip

        svc.coding._search_with_python = traced_py_search

        def force_python_search(*args, **kwargs):
            raise RuntimeError("QA forces the Python search path")

        svc.coding._search_with_rg = force_python_search
        site_srv = web.sg.LocalHTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_srv.daemon_threads = True
        threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        bsvc = bs.BrowserService(ROOT, QA_TMP / "browser")
        exe = bsvc.browser_path()
        if not exe:
            raise RuntimeError("no browser found")
        dbg_port = bs._pick_free_port()
        profile = QA_TMP / "profile"
        profile.mkdir(parents=True, exist_ok=True)
        cargs = [str(exe), "--headless=new", f"--remote-debugging-port={dbg_port}",
                 "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
                 "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-gpu",
                 "--mute-audio", "--window-size=1366,900", f"--user-data-dir={profile}", "about:blank"]
        kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
        proc = subprocess.Popen(cargs, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, **kwargs)
        ws_url = ""
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not ws_url:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{dbg_port}/json/list", timeout=1.0) as rr:
                    rows = json.loads(rr.read().decode("utf-8", errors="replace"))
                for row in rows or []:
                    if row.get("type") == "page" and row.get("webSocketDebuggerUrl"):
                        ws_url = row["webSocketDebuggerUrl"]
                        break
            except Exception:
                pass
            if not ws_url:
                time.sleep(0.1)
        if not ws_url:
            raise RuntimeError("browser did not offer a debug page")
        cdp = bs._CDP(ws_url, proc, 25.0)
        cdp._send("Page.enable")
        cdp._send("Runtime.enable")
        cdp._send("Log.enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js, timeout=30.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:500])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=20.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.12)
            return False

        def shot(name):
            p = SHOTS / name
            raw = cdp.screenshot()
            p.write_bytes(raw)
            b = raw[:24]
            out["shots"].append({"file": str(p), "width": int.from_bytes(b[16:20], "big"),
                                 "height": int.from_bytes(b[20:24], "big")})
            return str(p)

        def key_press(key_name, code=None, vk=0, modifiers=0):
            code = code or key_name
            args = {"key": key_name, "code": code, "windowsVirtualKeyCode": vk,
                    "nativeVirtualKeyCode": vk, "modifiers": modifiers}
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyDown"}, **args))
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyUp"}, **args))

        base = f"http://127.0.0.1:{site_port}"
        cdp.open(base + "/?qa=142w#chat")
        ready = wait_js("document.getElementById('chat-form') && document.getElementById('chat-model')"
                        " && document.getElementById('chat-model').options.length > 1", 25)
        ck("site_loaded_in_browser", ready, ev("document.title"))
        shot("chat_loaded.png")

        # ---------- M13: ArrowLeft from Chat selects Overview and moves focus to Home ----------
        ev("document.getElementById('tab-chat').focus()")
        key_press("ArrowLeft", "ArrowLeft", 37)
        m13_ok = wait_js("document.activeElement && document.activeElement.id === 'home-link'"
                         " && document.getElementById('overview').hidden === false"
                         " && document.getElementById('chat').hidden === true", 5)
        m13_state = json.loads(ev("JSON.stringify({active: document.activeElement && document.activeElement.id,"
                                  " homeRole: document.getElementById('home-link').getAttribute('role'),"
                                  " homeSel: document.getElementById('home-link').getAttribute('aria-selected'),"
                                  " overviewHidden: document.getElementById('overview').hidden,"
                                  " label: document.getElementById('overview').getAttribute('aria-labelledby')})"))
        ck("m13_home_tab_arrow_focus_overview", m13_ok and m13_state.get("homeRole") == "tab"
           and m13_state.get("homeSel") == "true" and m13_state.get("label") == "home-link", m13_state)
        shot("m13_overview_home_focus.png")

        # ---------- back to Chat; M11 popup Tab trap / Escape / focus return ----------
        ev("document.getElementById('tab-chat').click()")
        wait_js("document.getElementById('chat').hidden === false", 5)
        ev("window.__stopCalled = 0; state.chatStream = {stopping: false, switching: false};"
           "stopChatTurn = function(){ window.__stopCalled++; };"
           "window.__opener = document.getElementById('chat-send'); window.__opener.focus();"
           "openModelAddPopup('chat'); window.__opened = !document.getElementById('model-add-popup').hidden;")
        pop_open = wait_js("!document.getElementById('model-add-popup').hidden", 5)
        shot("m11_popup_open.png")
        for _ in range(12):
            key_press("Tab", "Tab", 9)
        focus_inside = bool(ev("document.getElementById('model-add-popup').contains(document.activeElement)"))
        key_press("Escape", "Escape", 27)
        pop_closed = wait_js("document.getElementById('model-add-popup').hidden === true", 5)
        focus_back = ev("document.activeElement && document.activeElement.id") == "chat-send"
        stop_after_popup = ev("window.__stopCalled")
        ck("m11_popup_trap_escape_focus_return",
           pop_open and focus_inside and pop_closed and focus_back and stop_after_popup == 0,
           {"open": pop_open, "trap": focus_inside, "closed": pop_closed, "focus_back": focus_back,
            "stop_called": stop_after_popup})
        shot("m11_popup_closed_focus.png")

        # ---------- M9: Escape with popup closed stops the chat stream ----------
        key_press("Escape", "Escape", 27)
        time.sleep(0.25)
        stop_after = ev("window.__stopCalled")
        ck("m9_escape_closes_popup_first_then_stops_chat",
           stop_after_popup == 0 and stop_after == 1,
           {"with_popup": stop_after_popup, "after_popup": stop_after})
        ev("state.chatStream = null;")

        # ---------- H5: send one chat, then pick-again updates visible picker label ----------
        ev("(function(){var s=document.getElementById('chat-model');"
           " var opt=[].slice.call(s.options).find(function(o){return o.value==='bubba-4b';});"
           " if(opt){ s.value='bubba-4b'; s.dispatchEvent(new Event('change')); } return s.value;})()")
        time.sleep(0.2)
        before_pick = json.loads(ev("JSON.stringify({sel: document.getElementById('chat-model').value,"
                                    " pick: (document.getElementById('chat-model-pick')||{}).textContent||'',"
                                    " opt: (document.getElementById('chat-model').selectedOptions[0]||{}).textContent||''})"))
        ev("(function(){var i=document.getElementById('chat-input'); i.value='hello qa';"
           " i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()")
        got_reply = wait_js("!!document.querySelector('#chat .msg.assistant .msg-bubble')", 20)
        # Reload the page: saved prefs set the hidden select on first load; the visible picker label must match.
        time.sleep(0.7)
        cdp.open(base + "/?qa=142w#chat")
        wait_js("document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 1"
                " && document.getElementById('chat-model-pick')", 20)
        time.sleep(0.4)
        after_pick = json.loads(ev("JSON.stringify({sel: document.getElementById('chat-model').value,"
                                   " pick: (document.getElementById('chat-model-pick')||{}).textContent||'',"
                                   " opt: (document.getElementById('chat-model').selectedOptions[0]||{}).textContent||''})"))
        ck("h5_reload_picker_label_matches_select",
           got_reply and after_pick.get("sel") == "bubba-4b"
           and after_pick.get("pick", "").strip() == after_pick.get("opt", "").strip()
           and before_pick.get("pick", "").strip() == before_pick.get("opt", "").strip(),
           {"before": before_pick, "after": after_pick, "reply": got_reply})
        shot("h5_after_pick_again.png")

        # ---------- H6: Models context input keeps focus and value across one poll ----------
        ev("document.getElementById('tab-models').click()")
        time.sleep(1.0)
        h6_has = ev("(function(){var inp=document.querySelector('#models-grid input[type=number]');"
                    " if(!inp) return false; inp.scrollIntoView({block:'center'}); inp.focus(); return true;})()")
        if h6_has:
            ev("(function(){var inp=document.querySelector('#models-grid input[type=number]');"
               " inp.value='3072'; inp.dispatchEvent(new Event('input',{bubbles:true}));"
               " inp.dispatchEvent(new Event('change',{bubbles:true}));"
               " window.__h6inp=inp; return 1;})()")
            time.sleep(5.7)
            h6_state = json.loads(ev("JSON.stringify({same: document.contains(window.__h6inp),"
                                     " value: window.__h6inp && window.__h6inp.value,"
                                     " focused: document.activeElement === window.__h6inp})"))
            ck("h6_models_context_input_survives_poll",
               h6_state.get("same") and h6_state.get("value") == "3072" and h6_state.get("focused"), h6_state)
            shot("h6_models_after_poll.png")
        else:
            out["h6_note"] = "no Models context number input present with fake upstream"
            ck("h6_models_context_input_survives_poll", False, out["h6_note"])

        # ---------- H6 save/clear dirty-flag path (UI interception of the save call) ----------
        if h6_has:
            ev("(function(){window.__ctxSaveCalls=[]; var orig=window.fetchJson;"
               " window.fetchJson=async function(url, opts){ if(url==='/api/context-limits/save'){"
               " var b=JSON.parse((opts&&opts.body)||'{}'); window.__ctxSaveCalls.push(b);"
               " return {ok:true,key:b.key,limit:{context:b.context},front_door_action:{notice:''}}; }"
               " return orig(url, opts); }; return 1;})()")
            ev("(function(){var inp=document.querySelector('#models-grid input[type=number]');"
               " var box=inp.closest('.model-ctx'); var btn=Array.from(box.querySelectorAll('button')).find(b=>b.textContent.trim()==='Save limit');"
               " window.__h6save=btn; btn.click(); return 1;})()")
            save_ok = wait_js("window.__ctxSaveCalls && window.__ctxSaveCalls.length >= 1", 8)
            time.sleep(0.3)
            save_state = json.loads(ev("JSON.stringify({calls: window.__ctxSaveCalls||[],"
                                       " dirty: (document.querySelector('#models-grid input[type=number]')||{dataset:{}}).dataset.dirty || '',"
                                       " note: (document.getElementById('model-context-note')||{}).textContent||''})"))
            ck("h6_save_limit_clears_dirty",
               save_ok and any(c.get("context") == 3072 for c in save_state.get("calls", []))
               and save_state.get("dirty") == "" and "Saved" in save_state.get("note", ""), save_state)
            # Dirty again, call the poll loader directly, and check the typed value is preserved.
            ev("(function(){var inp=document.querySelector('#models-grid input[type=number]');"
               " inp.value='4096'; inp.dispatchEvent(new Event('input',{bubbles:true}));"
               " window.__h6dirty=inp; return 1;})()")
            ev("loadContextLimits()")
            time.sleep(0.3)
            dirty_state = json.loads(ev("JSON.stringify({same: document.contains(window.__h6dirty),"
                                        " value: window.__h6dirty && window.__h6dirty.value,"
                                        " dirty: window.__h6dirty && window.__h6dirty.dataset.dirty})"))
            ev("(function(){var inp=window.__h6dirty; var box=inp.closest('.model-ctx');"
               " var btn=Array.from(box.querySelectorAll('button')).find(b=>b.textContent.trim()==='Use default');"
               " btn.click(); return 1;})()")
            clear_ok = wait_js("window.__ctxSaveCalls && window.__ctxSaveCalls.length >= 2", 8)
            time.sleep(0.3)
            clear_state = json.loads(ev("JSON.stringify({calls: window.__ctxSaveCalls||[],"
                                        " dirty: (document.querySelector('#models-grid input[type=number]')||{dataset:{}}).dataset.dirty || '',"
                                        " note: (document.getElementById('model-context-note')||{}).textContent||''})"))
            ck("h6_use_default_clears_dirty",
               dirty_state.get("same") and dirty_state.get("value") == "4096" and dirty_state.get("dirty") == "1"
               and clear_ok and any(c.get("context") is None for c in clear_state.get("calls", []))
               and clear_state.get("dirty") == "" and "Cleared" in clear_state.get("note", ""),
               {"dirty": dirty_state, "clear": clear_state})
            shot("h6_save_clear_dirty_path.png")

        # ---------- M8: settings page source of truth drives benchmark poll ----------
        ev("document.getElementById('tab-settings').click()")
        time.sleep(0.3)
        ev("openSettingsPage('page-benchmarks')")
        time.sleep(0.2)
        m8_state = json.loads(ev("JSON.stringify({active: state.activeTab, page: state.settingsPage,"
                                  " open: document.getElementById('page-benchmarks').open})"))
        ck("m8_settings_page_source_of_truth",
           m8_state.get("active") == "settings" and m8_state.get("page") == "page-benchmarks"
           and m8_state.get("open") is True, m8_state)
        # ---------- M12: agent run poll talks to /api/concurrency ----------
        m12_ok = ev("(async function(){ await loadAgentRun(); const d = await fetchJson('/api/concurrency');"
                    " return !!(d && Array.isArray(d.running) && typeof renderAgentRun === 'function'); })()")
        ck("m12_agent_run_poll", m12_ok is True, m12_ok)

        # ---------- H7: seeded Fine-tuner run detail keeps input, focus and actions across the 1.4 s poll ----------
        ev("openSettingsPage('page-finetune')")
        h7_card = wait_js("document.querySelector('#ft-runs .ft-run-card')", 8)
        if h7_card:
            ev("document.querySelector('#ft-runs .ft-run-card').click()")
        h7_detail = wait_js("!document.getElementById('ft-detail-card').hidden && document.getElementById('ft-more-steps')", 8)
        if h7_detail:
            ev("(function(){var i=document.getElementById('ft-more-steps'); i.focus(); i.value='15';"
               " i.dispatchEvent(new Event('input',{bubbles:true})); window.__h7inp=i;"
               " window.__h7btn=document.querySelector('#ft-detail .ft-run-actions button'); return 1;})()")
            time.sleep(3.2)
            h7_state = json.loads(ev("JSON.stringify({same: document.contains(window.__h7inp),"
                                      " value: window.__h7inp && window.__h7inp.value,"
                                      " focused: document.activeElement === window.__h7inp,"
                                      " btnSame: !!(window.__h7btn && document.contains(window.__h7btn)),"
                                      " btnText: (window.__h7btn||{}).textContent||'',"
                                      " title: (document.getElementById('ft-detail-title')||{}).textContent||''})"))
            ck("h7_finetune_run_detail_survives_poll",
               h7_state.get("same") and h7_state.get("value") == "15" and h7_state.get("focused")
               and h7_state.get("btnSame") and "Resume" in h7_state.get("btnText", "")
               and "QA seeded run" in h7_state.get("title", ""), h7_state)
            shot("h7_finetune_run_detail.png")
        else:
            ck("h7_finetune_run_detail_survives_poll", False, {"card": h7_card, "detail": h7_detail})

        # ---------- M7: real slow coding search_files, stopped mid-flight by the Stop button ----------
        ev("document.getElementById('tab-coding').click()")
        wait_js("document.getElementById('coding') && !document.getElementById('coding').hidden", 5)
        ev("cwLoadProjects('" + proj["id"] + "')")
        wait_js("CW.current && CW.current.id === '" + proj["id"] + "'", 10)
        ev("(function(){var inp=cwEl('cw-chat-input'); inp.value='QA_SLOW_SEARCH please run a slow search';"
           " inp.dispatchEvent(new Event('input',{bubbles:true})); cwEl('cw-chat-send').click(); return 1;})()")
        search_started = wait_js("CW.chatBusy === true", 10)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and search_trace.get("started") is None:
            time.sleep(0.02)
        search_started = search_started and search_trace.get("started") is not None
        if search_started:
            stop_clicked = time.monotonic()
            ev("cwEl('cw-chat-stop').click()")
            # wait until the server-side Python search exits
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline and search_trace.get("ended") is None:
                time.sleep(0.05)
            stopped_ui = wait_js("CW.chatBusy === false", 15)
            time.sleep(0.3)
            m7_hist = json.loads(ev("(async function(){ const r = await fetchJson('/api/coding/chat/history?id=" + proj["id"] + "');"
                                    " const msgs = (r.messages||[]).filter(m=>m.role==='assistant'); const last=msgs[msgs.length-1]||{};"
                                    " return JSON.stringify({stopped: !!last.stopped, marker: last.stopped_marker||'',"
                                    " tools: (last.tool_calls||[]).length, reply: String(last.reply||last.content||'').slice(0,80)}); })()"))
            elapsed_after_stop = (search_trace.get("ended") - stop_clicked) if search_trace.get("ended") else None
            ck("m7_mid_search_cancel_stops",
               search_trace.get("ended") is not None and search_trace.get("cancel_at_exit") is True
               and elapsed_after_stop is not None and elapsed_after_stop < 5.0
               and stopped_ui and m7_hist.get("stopped") is True,
               {"trace": search_trace, "after_stop_s": elapsed_after_stop,
                "stopped_ui": stopped_ui, "history": m7_hist})
        else:
            ck("m7_mid_search_cancel_stops", False, {"started": search_started, "trace": search_trace,
                                                     "busy": ev("CW.chatBusy"), "note": ev("cwEl('cw-chat-note').textContent")})
        shot("m7_after_stop.png")

        errs = ev("window.__qaErrors || []")
        out["console_errors"] = errs if isinstance(errs, list) else []
        ck("no_page_errors", not out["console_errors"], out["console_errors"])
    except Exception as e:
        import traceback
        out["error"] = traceback.format_exc()[-1500:]
        ck("browser_walk_completed", False, str(e))
    finally:
        try:
            if cdp is not None and proc is not None and proc.poll() is None:
                proc.terminate()
        except Exception:
            pass
        for srv in (site_srv, fake_srv):
            try:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
            except Exception:
                pass
        shutil.rmtree(QA_TMP, ignore_errors=True)
    passed = sum(1 for v in checks.values() if v)
    out["passed"] = passed
    out["total"] = len(checks)
    out["result"] = "PASS" if passed == len(checks) else "FAIL"
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"pass142w browser walk: {passed}/{len(checks)} checks, result {out['result']}", flush=True)
    return 0 if out["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
