#!/usr/bin/env python3
"""Pass 142f live browser walk: edit and resend, branches on disk, regenerate versions.

Drives the real running BubbaAI site (default http://127.0.0.1:8089) in headless
Chromium with a local fake chat-completions endpoint. No model load and no GPU work.

Checks both tabs (Chat and Coding) at 1366x768 and 390x844:
  - each user message has Edit; Edit opens full original text in the composer;
  - Escape and Cancel edit leave the thread unchanged and restore the draft;
  - resend with later replies asks in plain words what will be replaced;
  - resend drops the messages after the edit point, marks the new message Edited,
    runs the new prompt and shows the new reply;
  - edit the last message works;
  - the old branch is saved on disk and can be listed; earlier text is still there;
  - Regenerate twice makes 3 versions; arrows show "1 of 3" ... "3 of 3", step both
    ways, show which version is newest and keep the original time of each version;
  - Copy copies the version on screen;
  - Regenerate is refused while a reply is still streaming;
  - refresh the page and both the Edited mark and all versions still show;
  - keyboard: Tab reaches every new control, Enter works, Escape cancels an edit;
  - 0 console errors.

Writes logs/qa/pass142f/*.png and logs/pass142f-browser.json.
"""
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

BASE = "http://127.0.0.1:8089"
SHOTS = bp.LOGS / "qa" / "pass142f"
QA_IMG = bp.TEMP / f"_qa142f_browser_{os.getpid()}"
OUT = bp.LOGS / "pass142f-browser.json"
WIDTHS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
FAKE_MODEL = "qa-142f-model"


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free test port")


class FakeModel(http.server.BaseHTTPRequestHandler):
    lock = threading.Lock()
    calls = 0

    def log_message(self, *args):
        return

    def _json(self, code, obj):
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
        if path == "/health":
            raw = b"OK"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/running":
            self._json(200, {"running": []})
        elif path == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": FAKE_MODEL}]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path.split("?")[0] != "/v1/chat/completions":
            self._json(404, {"error": "not found"})
            return
        msgs = body.get("messages") or []
        last = ""
        for m in reversed(msgs):
            if m.get("role") == "user":
                last = str(m.get("content") or "")
                break
        with FakeModel.lock:
            FakeModel.calls += 1
            call_no = FakeModel.calls
        text = "Reply from call " + str(call_no) + " to prompt: " + last
        slow_stream = "SLOW_STREAM" in last
        slow_block = "SLOW_BLOCK" in last
        if body.get("stream"):
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                step = 12
                delay = 0.12 if slow_stream else 0.002
                for i in range(0, len(text), step):
                    piece = text[i:i + step]
                    chunk = {"choices": [{"index": 0, "delta": {"content": piece}}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                    time.sleep(delay)
                usage = {"prompt_tokens": 20, "completion_tokens": 40, "total_tokens": 60}
                final = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": usage}
                self.wfile.write(("data: " + json.dumps(final) + "\n\n").encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except Exception:
                pass
            return
        if slow_block:
            time.sleep(3.0)
        self._json(200, {
            "id": "fake-142f", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 40, "total_tokens": 60}})


def api(method, path, body=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def pick_model_path():
    try:
        paths = bp.read_paths()
        mdir = paths.get("models") or "models"
        mp = Path(mdir)
        if not mp.is_absolute():
            mp = ROOT / mp
        cands = sorted(mp.glob("*.gguf"), key=lambda p: p.stat().st_size)
        for c in cands:
            if "mmproj" in c.name.lower() or "mtp" in c.name.lower():
                continue
            return c
    except Exception:
        return None
    return None


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "shots": [], "checks": {}, "widths": {}, "console_errors": []}
    checks = out["checks"]

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        print(line, flush=True)

    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    fake_port = pick_port()
    fake_srv = http.server.ThreadingHTTPServer(("127.0.0.1", fake_port), FakeModel)
    fake_srv.daemon_threads = True
    threading.Thread(target=fake_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    ev_id = None
    local_id = None
    proj_id = None
    proj_dir = None
    proc = None
    cdp = None
    try:
        ep_res = api("POST", "/api/endpoints", {
            "name": "QA 142f fake", "base_url": f"http://127.0.0.1:{fake_port}/v1",
            "models": [FAKE_MODEL], "model_id": FAKE_MODEL, "tools": "no", "tools_manual": True})
        ev_id = (ep_res.get("endpoint") or {}).get("id")
        ck("fake_endpoint_added", bool(ev_id), ep_res)
        ep_value = f"endpoint:{ev_id}:{FAKE_MODEL}"

        model_path = pick_model_path()
        if model_path and model_path.is_file():
            try:
                loc = api("POST", "/api/model-sources/local", {
                    "path": str(model_path), "context": 8192, "tools": True, "name": "QA 142f local"})
                local_id = loc.get("added_id") or (loc.get("model") or {}).get("id")
            except Exception as e:
                out["local_add_error"] = f"{type(e).__name__}: {e}"

        parent = ROOT / "tmp" / "qa142f-live"
        parent.mkdir(parents=True, exist_ok=True)
        proj_dir = parent / "qa142f-live"
        try:
            proj_res = api("POST", "/api/coding/projects/create", {"name": "qa142f-live", "parent": str(parent)})
            proj_id = (proj_res.get("project") or {}).get("id")
        except Exception as e:
            out["project_error"] = f"{type(e).__name__}: {e}"
        ck("test_project_created", bool(proj_id), out.get("project_error"))

        bsvc = bs.BrowserService(ROOT, QA_IMG)
        exe = bsvc.browser_path()
        if not exe:
            raise RuntimeError("no browser found")
        dbg_port = bs._pick_free_port()
        profile = QA_IMG / "profile"
        profile.mkdir(parents=True, exist_ok=True)
        cargs = [str(exe), "--headless=new", f"--remote-debugging-port={dbg_port}",
                 "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
                 "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-gpu",
                 "--mute-audio", f"--user-data-dir={profile}", "about:blank"]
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
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});"
            "window.__confirmCalls=[];window.__confirmReturn=true;"
            "window.confirm=function(m){window.__confirmCalls.push(String(m)); return !!window.__confirmReturn;};")})

        def ev(js, timeout=30.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:500])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=25.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.1)
            return False

        def shot(name):
            p = SHOTS / name
            raw = cdp.screenshot()
            p.write_bytes(raw)
            b = raw[:24]
            pw = int.from_bytes(b[16:20], "big")
            ph = int.from_bytes(b[20:24], "big")
            out["shots"].append({"file": str(p), "width": pw, "height": ph})
            return str(p)

        def real_click(js_rect):
            rect = json.loads(ev(js_rect))
            if not rect or rect.get("x") is None:
                return False
            x = rect["x"] + rect["w"] / 2.0
            y = rect["y"] + rect["h"] / 2.0
            cdp._send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y,
                                                   "button": "left", "clickCount": 1})
            cdp._send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y,
                                                   "button": "left", "clickCount": 1})
            return True

        def press_key(key):
            codes = {"Enter": 13, "Escape": 27, "Tab": 9}
            base = {"key": key, "code": key, "windowsVirtualKeyCode": codes.get(key, 0),
                    "nativeVirtualKeyCode": codes.get(key, 0)}
            if key == "Enter":
                base["text"] = "\r"
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyDown"}, **base))
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyUp"}, **base))
            time.sleep(0.15)

        def rect_of(selector):
            return ("JSON.stringify((function(){var el=document.querySelector(%s); if(!el) return {x:null};"
                    "el.scrollIntoView({block:'center'}); var r=el.getBoundingClientRect();"
                    "return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(selector))

        def click_sel(selector):
            ev("(function(){var el=document.querySelector(%s); if(el) el.scrollIntoView({block:'center'}); return 1;})()" % json.dumps(selector))
            time.sleep(0.15)
            return real_click(rect_of(selector))

        def click_ver(box, cls):
            """Click a control inside the assistant message that has the version bar."""
            ev("(function(){var as=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
               "var m=null; as.forEach(function(x){if(x.querySelector('.ver-count')) m=x;});"
               "if(m){var b=m.querySelector(%s); if(b) b.click();} return 1;})()"
               % (json.dumps(box), json.dumps('.' + cls)))
            time.sleep(0.1)

        def set_select(sel_id, value):
            ev("(function(){var s=document.getElementById(%s); if(!s) return 0; s.value=%s; s.dispatchEvent(new Event('change')); return 1;})()"
               % (json.dumps(sel_id), json.dumps(value)))

        def tab_reaches(selector, label):
            """Focus the element just before selector in tab order, press real Tab, check focus lands on it."""
            ok = ev("(function(){"
                    "var list=[].slice.call(document.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex=\"-1\"])'));"
                    "list=list.filter(function(e){return e.offsetParent!==null && !e.hidden;});"
                    "var target=document.querySelector(%s); if(!target) return 'no-target';"
                    "var idx=list.indexOf(target); if(idx<0) return 'not-tabbable';"
                    "if(idx===0) return 'first';"
                    "list[idx-1].focus(); return 'ok';})()" % json.dumps(selector))
            if ok != "ok":
                ck(label, False, ok)
                return False
            press_key("Tab")
            landed = ev("(function(){var t=document.querySelector(%s); return !!(t && document.activeElement===t);})()" % json.dumps(selector))
            ck(label, bool(landed), landed)
            return bool(landed)

        def inspect_thread(box):
            return json.loads(ev("JSON.stringify((function(){"
                "var box=document.querySelector(%s);"
                "var users=[].slice.call(box.querySelectorAll('.msg.user'));"
                "var assts=[].slice.call(box.querySelectorAll('.msg.assistant:not(.streaming)'));"
                "return {users:users.map(function(m){return {text:(m.querySelector('.msg-bubble')||{}).textContent||'',"
                "edited:!!m.querySelector('.msg-edited'),editBtn:!!m.querySelector('.msg-edit-btn'),"
                "mid:m.dataset.messageId||''};}),"
                "assts:assts.map(function(m){return {text:(m.querySelector('.msg-bubble')||{}).textContent||'',"
                "regen:!!m.querySelector('.reply-regen'),copy:!!m.querySelector('.reply-copy'),"
                "ver:(m.querySelector('.ver-count')||{}).textContent||'',"
                "newest:(m.querySelector('.ver-newest')||{}).textContent||'',"
                "time:(m.querySelector('.ver-time')||{}).textContent||'',"
                "hasBar:!!m.querySelector('.reply-versions')};})};})())" % json.dumps(box)))

        def wait_count(box, sel, n, timeout=25.0):
            return wait_js("document.querySelectorAll(%s).length >= %d" %
                           (json.dumps(box + " " + sel), n), timeout)

        def start_chat_fresh():
            cdp.open(BASE + "/?qa=142f#chat")
            ok = wait_js("document.getElementById('chat-form') && document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 4", 25)
            time.sleep(1.5)
            ev("startNewChat(); 1")
            time.sleep(0.25)
            set_select("chat-mode", "off")
            set_select("chat-model", ep_value)
            set_select("chat-tool", "none")
            return ok

        def send_chat(text):
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()"
               % json.dumps(text))

        def open_edit(box, which):
            # which: 'first' or 'last'
            expr = ("(function(){var us=[].slice.call(document.querySelectorAll(%s));"
                    "var m=us[%s]; if(!m) return 0; m.querySelector('.msg-edit-btn').click(); return 1;})()"
                    % (json.dumps(box + " .msg.user"), "0" if which == "first" else "us.length-1"))
            return bool(ev(expr))

        def set_confirm(flag):
            ev("(function(){window.__confirmCalls=[]; window.__confirmReturn=%s; return 1;})()"
               % ("true" if flag else "false"))

        def confirm_calls():
            return json.loads(ev("JSON.stringify(window.__confirmCalls||[])"))

        chat_branch_info = {}
        coding_branch_info = {}
        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            ok = start_chat_fresh()
            ck("chat_" + name + "_ready", ok)
            send_chat("FIRST_" + name)
            wait_js("document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 1 && document.getElementById('chat-stop').hidden", 30)
            time.sleep(0.2)
            th = inspect_thread("#chat-messages")
            ck("chat_" + name + "_user_has_edit_control", len(th["users"]) == 1 and th["users"][0]["editBtn"] is True, th["users"])

            # cancel an edit with Escape (edit box)
            open_edit("#chat-messages", "first")
            time.sleep(0.15)
            opened = json.loads(ev("JSON.stringify((function(){var i=document.getElementById('chat-input');"
                                   "var b=document.getElementById('chat-edit-bar');"
                                   "return {val:i.value, barVisible:!b.hidden, focused:document.activeElement===i};})())"))
            ck("chat_" + name + "_edit_opens_full_text_in_composer",
               opened.get("val") == "FIRST_" + name and opened.get("barVisible") is True and opened.get("focused") is True, opened)
            press_key("Escape")
            esc = json.loads(ev("JSON.stringify((function(){var i=document.getElementById('chat-input');"
                                "var b=document.getElementById('chat-edit-bar');"
                                "return {val:i.value, barHidden:b.hidden, editing:!!document.querySelector('.msg.user.is-editing')};})())"))
            th = inspect_thread("#chat-messages")
            ck("chat_" + name + "_escape_cancels_edit",
               esc.get("barHidden") is True and esc.get("editing") is False and esc.get("val") == ""
               and len(th["users"]) == 1 and len(th["assts"]) == 1, esc)

            # second turn so the first edit has replies and a later message after it
            send_chat("SECOND_" + name)
            wait_js("document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 2 && document.getElementById('chat-stop').hidden", 30)
            time.sleep(0.2)

            # cancel with the Cancel edit button (Tab + Enter)
            open_edit("#chat-messages", "first")
            time.sleep(0.15)
            tab_reaches("#chat-edit-cancel", "chat_" + name + "_tab_reaches_cancel_edit")
            press_key("Enter")
            cancelled = json.loads(ev("JSON.stringify((function(){var b=document.getElementById('chat-edit-bar');"
                                      "return {hidden:b.hidden, val:document.getElementById('chat-input').value};})())"))
            th = inspect_thread("#chat-messages")
            ck("chat_" + name + "_cancel_button_enter_cancels_edit",
               cancelled.get("hidden") is True and cancelled.get("val") == ""
               and len(th["users"]) == 2 and len(th["assts"]) == 2, cancelled)

            # edit and resend with a real reply after it
            open_edit("#chat-messages", "first")
            time.sleep(0.15)
            set_confirm(False)
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()"
               % json.dumps("FIRST_EDITED_" + name))
            time.sleep(0.35)
            calls = confirm_calls()
            th_after_no = inspect_thread("#chat-messages")
            bar_after_no = ev("!document.getElementById('chat-edit-bar').hidden")
            ck("chat_" + name + "_resend_confirm_plain_words_and_cancel_keeps_thread",
               len(calls) == 1 and "replace" in calls[0].lower() and "2 replies" in calls[0]
               and "1 later message" in calls[0] and "saved" in calls[0].lower()
               and len(th_after_no["users"]) == 2 and len(th_after_no["assts"]) == 2 and bar_after_no is True,
               {"calls": calls, "users": len(th_after_no["users"]), "bar": bar_after_no})
            set_confirm(True)
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()"
               % json.dumps("FIRST_EDITED_" + name))
            wait_js("document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 1 && document.getElementById('chat-stop').hidden", 30)
            time.sleep(0.25)
            calls2 = confirm_calls()
            th = inspect_thread("#chat-messages")
            ck("chat_" + name + "_resend_drops_later_turns_and_marks_edited",
               len(th["users"]) == 1 and len(th["assts"]) == 1
               and th["users"][0]["text"] == "FIRST_EDITED_" + name and th["users"][0]["edited"] is True
               and "FIRST_EDITED_" + name in th["assts"][0]["text"]
               and "SECOND_" + name not in th["assts"][0]["text"],
               {"users": th["users"], "assts": th["assts"], "calls": calls2})
            chat_hist = api("GET", "/api/chat/list?limit=10").get("chats") or []
            chat_id = chat_hist[0].get("chat_id") if chat_hist else ""
            branches = api("GET", "/api/chat/branches?chat_id=" + chat_id).get("branches") or []
            chat_branch_info[name] = {"chat_id": chat_id, "branches": branches}
            archived_ok = False
            for b in branches:
                fp = ROOT / "website" / "data" / "chat" / "branches" / (b["branch_id"] + ".jsonl")
                if fp.is_file():
                    txt = fp.read_text(encoding="utf-8")
                    if "FIRST_" + name in txt and "SECOND_" + name in txt:
                        archived_ok = True
                        break
            ck("chat_" + name + "_old_branch_saved_on_disk_with_old_messages",
               bool(branches) and archived_ok, branches)

            # edit the last message
            send_chat("THIRD_" + name)
            wait_js("document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 2 && document.getElementById('chat-stop').hidden", 30)
            time.sleep(0.2)
            open_edit("#chat-messages", "last")
            time.sleep(0.15)
            set_confirm(True)
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()"
               % json.dumps("THIRD_EDITED_" + name))
            wait_js("document.querySelectorAll('#chat-messages .msg.user').length === 2 && "
                    "document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "document.getElementById('chat-stop').hidden", 30)
            time.sleep(0.25)
            calls3 = confirm_calls()
            th = inspect_thread("#chat-messages")
            ck("chat_" + name + "_edit_last_message_works",
               len(th["users"]) == 2 and th["users"][1]["text"] == "THIRD_EDITED_" + name
               and th["users"][1]["edited"] is True and "THIRD_EDITED_" + name in th["assts"][1]["text"]
               and len(calls3) == 1 and "1 reply" in calls3[0],
               {"users": th["users"], "calls": calls3})

            # regenerate twice -> 3 versions
            regen_btn = "#chat-messages .msg.assistant:last-of-type .reply-regen"
            ev("(function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant'));"
               "var m=as[as.length-1]; m.querySelector('.reply-regen').scrollIntoView({block:'center'}); return 1;})()")
            time.sleep(0.2)
            real_click("JSON.stringify((function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant'));"
                       "var m=as[as.length-1]; var r=m.querySelector('.reply-regen').getBoundingClientRect();"
                       "return {x:r.left,y:r.top,w:r.width,h:r.height};})())")
            wait_js("(function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=as[as.length-1]; return m && m.querySelector('.ver-count') && m.querySelector('.ver-count').textContent==='2 of 2';})()", 30)
            ev("(function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant'));"
               "var m=as[as.length-1]; m.querySelector('.reply-regen').scrollIntoView({block:'center'}); return 1;})()")
            time.sleep(0.15)
            real_click("JSON.stringify((function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant'));"
                       "var m=as[as.length-1]; var r=m.querySelector('.reply-regen').getBoundingClientRect();"
                       "return {x:r.left,y:r.top,w:r.width,h:r.height};})())")
            wait_js("(function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=as[as.length-1]; return m && m.querySelector('.ver-count') && m.querySelector('.ver-count').textContent==='3 of 3';})()", 30)
            time.sleep(0.25)
            v_info = json.loads(ev("JSON.stringify((function(){"
                "var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
                "var m=as[as.length-1];"
                "return {ver:(m.querySelector('.ver-count')||{}).textContent||'', newest:(m.querySelector('.ver-newest')||{}).textContent||'',"
                "time:(m.querySelector('.ver-time')||{}).textContent||'', text:(m.querySelector('.msg-bubble')||{}).textContent||'',"
                "prev:!!m.querySelector('.ver-prev'), next:!!m.querySelector('.ver-next'), regen:!!m.querySelector('.reply-regen')};})())"))
            ck("chat_" + name + "_regenerate_twice_three_versions_newest_and_time",
               v_info.get("ver") == "3 of 3" and v_info.get("newest") == "Newest"
               and bool(v_info.get("time")) and v_info.get("prev") and v_info.get("next"), v_info)

            # arrows both ways and per-version text
            def version_text():
                return json.loads(ev("JSON.stringify((function(){"
                    "var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=null; as.forEach(function(x){if(x.querySelector('.ver-count')) m=x;});"
                    "if(!m) return {ver:'', newest:'', text:'', time:''};"
                    "return {ver:(m.querySelector('.ver-count')||{}).textContent||'', newest:(m.querySelector('.ver-newest')||{}).textContent||'',"
                    "text:(m.querySelector('.msg-bubble')||{}).textContent||'', time:(m.querySelector('.ver-time')||{}).textContent||''};})())"))
            click_ver("#chat-messages", "ver-prev")
            time.sleep(0.25)
            v2 = version_text()
            click_ver("#chat-messages", "ver-prev")
            time.sleep(0.25)
            v1 = version_text()
            click_ver("#chat-messages", "ver-next")
            time.sleep(0.25)
            v2b = version_text()
            click_ver("#chat-messages", "ver-next")
            time.sleep(0.25)
            v3 = version_text()
            ck("chat_" + name + "_arrows_versions_text_and_newest_marker",
               v2.get("ver") == "2 of 3" and v2.get("newest") == "Not newest"
               and v1.get("ver") == "1 of 3" and v1.get("newest") == "Not newest"
               and v2b.get("ver") == "2 of 3" and v2b.get("text") == v2.get("text")
               and v3.get("ver") == "3 of 3" and v3.get("newest") == "Newest"
               and len({v1.get("text"), v2.get("text"), v3.get("text")}) == 3
               and v1.get("time") == v1.get("time") and bool(v1.get("time")),
               {"v1": v1, "v2": v2, "v3": v3})

            # Copy takes the version on screen
            ev("(function(){window.__copied=[]; if(navigator.clipboard){navigator.clipboard.writeText=function(t){window.__copied.push(String(t)); return Promise.resolve();};} return 1;})()")
            click_ver("#chat-messages", "ver-prev")
            time.sleep(0.2)
            click_ver("#chat-messages", "reply-copy")
            time.sleep(0.25)
            c1 = json.loads(ev("JSON.stringify(window.__copied||[])"))
            click_ver("#chat-messages", "ver-next")
            time.sleep(0.2)
            click_ver("#chat-messages", "reply-copy")
            time.sleep(0.25)
            c2 = json.loads(ev("JSON.stringify(window.__copied||[])"))
            copy_v2 = c1[-1] if c1 else ""
            copy_v3 = c2[-1] if c2 else ""
            ck("chat_" + name + "_copy_takes_version_on_screen",
               copy_v2 == v2.get("text") and copy_v3 == v3.get("text") and copy_v2 != copy_v3,
               {"c2": copy_v2[:120], "c3": copy_v3[:120]})

            # server history and disk: 3 versions with original times, edited marker
            hist = api("GET", "/api/chat/history?chat_id=" + chat_id)
            hm = hist.get("messages") or []
            ha = next((m for m in reversed(hm) if m.get("role") == "assistant"), {})
            hu = next((m for m in reversed(hm) if m.get("role") == "user"), {})
            vers = ha.get("versions") or []
            ck("chat_" + name + "_history_saves_versions_original_times_and_edited",
               hu.get("edited") is True and hu.get("content") == "THIRD_EDITED_" + name
               and len(vers) == 3 and all(v.get("created") for v in vers)
               and [int(v.get("version_index") or 0) for v in vers] == [1, 2, 3]
               and ha.get("version_count") == 3 and ha.get("reply_group")
               and all(v.get("message_id") for v in vers),
               {"user": hu, "versions": [{"i": v.get("version_index"), "c": v.get("created")} for v in vers]})

            # regenerate refused while streaming
            send_chat("SLOW_STREAM_" + name)
            wait_js("!!document.querySelector('#chat-messages .msg.assistant.streaming')", 15)
            ev("(function(){var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
               "var m=as[as.length-1]; if(m) m.querySelector('.reply-regen').click(); return 1;})()")
            time.sleep(0.25)
            toast = json.loads(ev("JSON.stringify({text:document.getElementById('toast').textContent, cls:document.getElementById('toast').className})"))
            th_stream = inspect_thread("#chat-messages")
            ck("chat_" + name + "_regenerate_refused_while_streaming",
               "Wait for the running reply" in toast.get("text", "") and "show" in toast.get("cls", "")
               and th_stream["assts"][-1]["ver"] == "3 of 3", toast)
            wait_js("document.getElementById('chat-stop').hidden && "
                    "document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 3", 30)
            time.sleep(0.2)

            # refresh: edited mark and versions still show
            cdp.open(BASE + "/?qa=142f#chat")
            wait_js("document.getElementById('chat-messages') && document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length >= 3", 30)
            time.sleep(0.4)
            th = inspect_thread("#chat-messages")
            edited_badges = [u for u in th["users"] if u["edited"]]
            vers_after = [a for a in th["assts"] if a["hasBar"]]
            ck("chat_" + name + "_refresh_keeps_edited_and_versions",
               len(th["users"]) == 3 and len(edited_badges) == 2
               and len(vers_after) == 1 and vers_after[0]["ver"] == "3 of 3"
               and vers_after[0]["newest"] == "Newest"
               and vers_after[0]["text"] != v1.get("text"),
               {"users": th["users"], "assts": th["assts"]})
            # step arrows after refresh
            click_ver("#chat-messages", "ver-prev")
            time.sleep(0.25)
            after_ref_prev = version_text()
            click_ver("#chat-messages", "ver-next")
            time.sleep(0.25)
            after_ref_next = version_text()
            ck("chat_" + name + "_refresh_arrows_still_step",
               after_ref_prev.get("ver") == "2 of 3" and after_ref_prev.get("text") == v2.get("text")
               and after_ref_next.get("ver") == "3 of 3", after_ref_prev)
            click_ver("#chat-messages", "ver-prev")
            time.sleep(0.2)

            # keyboard: Tab reaches new controls, Enter on edit opens it
            tab_reaches("#chat-messages .msg-edit-btn", "chat_" + name + "_tab_reaches_edit")
            press_key("Enter")
            time.sleep(0.2)
            kbd = json.loads(ev("JSON.stringify({bar:!document.getElementById('chat-edit-bar').hidden,"
                                "val:document.getElementById('chat-input').value})"))
            ck("chat_" + name + "_enter_on_edit_opens_it",
               kbd.get("bar") is True and (kbd.get("val", "").startswith("FIRST_EDITED_") or kbd.get("val", "").startswith("THIRD_EDITED_")),
               kbd)
            ev("(function(){var b=document.getElementById('chat-edit-cancel'); if(b) b.click(); return 1;})()")
            time.sleep(0.15)
            tab_reaches("#chat-messages .reply-regen", "chat_" + name + "_tab_reaches_regenerate")
            tab_reaches("#chat-messages .reply-copy", "chat_" + name + "_tab_reaches_copy")
            tab_reaches("#chat-messages .ver-prev", "chat_" + name + "_tab_reaches_prev_arrow")
            tab_reaches("#chat-messages .ver-next", "chat_" + name + "_tab_reaches_next_arrow")
            shot("chat-" + name + "-versions.png")
            # Restore saved messages button puts the old branch back
            set_confirm(True)
            restore_btn = ev("!document.getElementById('chat-branch-restore').hidden")
            ev("document.getElementById('chat-branch-restore').click(); 1")
            wait_js("document.querySelectorAll('#chat-messages .msg.user').length === 2 && "
                    "document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "(function(){var us=document.querySelectorAll('#chat-messages .msg.user');"
                    "return us[1] && us[1].textContent.indexOf('THIRD_" + name + "') >= 0 && us[1].textContent.indexOf('THIRD_EDITED') < 0;})()", 20)
            time.sleep(0.25)
            restore_calls = confirm_calls()
            th_r = inspect_thread("#chat-messages")
            ck("chat_" + name + "_restore_saved_messages_puts_old_branch_back",
               restore_btn and restore_calls and "Put back the messages saved before your last edit" in restore_calls[-1]
               and len(th_r["users"]) == 2 and th_r["users"][0]["text"] == "FIRST_EDITED_" + name
               and th_r["users"][1]["text"] == "THIRD_" + name and th_r["users"][1]["edited"] is False
               and len(th_r["assts"]) == 2 and all(a["ver"] == "" for a in th_r["assts"]),
               {"btn": restore_btn, "calls": restore_calls, "thread": th_r})

            # ---------- Coding tab ----------
            cdp.open(BASE + "/?qa=142f#coding")
            ready = wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function'", 25)
            if proj_id:
                ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                wait_js("document.getElementById('cw-chat-input') && !document.getElementById('cw-chat-send').disabled", 20)
            ev("cwNewCodingChat(); 1")
            time.sleep(0.3)
            set_select("cw-chat-mode", "off")
            set_select("cw-chat-model", ep_value)
            set_select("cw-chat-tool", "none")
            set_select("cw-chat-acceptance", "auto")
            ck("coding_" + name + "_ready", ready)

            def send_coding(text):
                ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
                   "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()"
                   % json.dumps(text))

            send_coding("CFIRST_" + name)
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 1 && "
                    "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 40)
            time.sleep(0.25)
            th = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_user_has_edit_control", len(th["users"]) == 1 and th["users"][0]["editBtn"] is True, th["users"])

            # Escape cancels edit
            open_edit("#cw-chat-messages", "first")
            time.sleep(0.15)
            opened = json.loads(ev("JSON.stringify((function(){var i=document.getElementById('cw-chat-input');"
                                   "var b=document.getElementById('cw-edit-bar');"
                                   "return {val:i.value, barVisible:!b.hidden, focused:document.activeElement===i};})())"))
            ck("coding_" + name + "_edit_opens_full_text_in_composer",
               opened.get("val") == "CFIRST_" + name and opened.get("barVisible") is True and opened.get("focused") is True, opened)
            press_key("Escape")
            esc = json.loads(ev("JSON.stringify((function(){var i=document.getElementById('cw-chat-input');"
                                "var b=document.getElementById('cw-edit-bar');"
                                "return {val:i.value, barHidden:b.hidden, editing:!!document.querySelector('.msg.user.is-editing')};})())"))
            th = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_escape_cancels_edit",
               esc.get("barHidden") is True and esc.get("editing") is False and esc.get("val") == ""
               and len(th["users"]) == 1 and len(th["assts"]) == 1, esc)

            send_coding("CSECOND_" + name)
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 40)
            time.sleep(0.25)

            open_edit("#cw-chat-messages", "first")
            time.sleep(0.15)
            set_confirm(False)
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()"
               % json.dumps("CFIRST_EDITED_" + name))
            time.sleep(0.35)
            calls = confirm_calls()
            th_after_no = inspect_thread("#cw-chat-messages")
            bar_after_no = ev("!document.getElementById('cw-edit-bar').hidden")
            ck("coding_" + name + "_resend_confirm_plain_words_and_cancel_keeps_thread",
               len(calls) == 1 and "replace" in calls[0].lower() and "2 replies" in calls[0]
               and "1 later message" in calls[0] and "saved" in calls[0].lower()
               and len(th_after_no["users"]) == 2 and len(th_after_no["assts"]) == 2 and bar_after_no is True,
               {"calls": calls, "bar": bar_after_no})
            set_confirm(True)
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()"
               % json.dumps("CFIRST_EDITED_" + name))
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 1 && "
                    "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 40)
            time.sleep(0.25)
            th = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_resend_drops_later_turns_and_marks_edited",
               len(th["users"]) == 1 and len(th["assts"]) == 1
               and th["users"][0]["text"] == "CFIRST_EDITED_" + name and th["users"][0]["edited"] is True
               and "CFIRST_EDITED_" + name in th["assts"][0]["text"]
               and "CSECOND_" + name not in th["assts"][0]["text"],
               th)
            clist = api("GET", "/api/coding/chats?id=" + proj_id).get("chats") or []
            cchat_id = clist[0].get("chat_id") if clist else ""
            cbranches = api("GET", "/api/chat/branches?tab=coding&project_id=" + proj_id + "&chat_id=" + cchat_id).get("branches") or []
            coding_branch_info[name] = {"chat_id": cchat_id, "branches": cbranches}
            archived_ok = False
            for b in cbranches:
                fp = ROOT / "website" / "data" / "coding" / "chat" / "branches" / proj_id / (b["branch_id"] + ".jsonl")
                if fp.is_file():
                    txt = fp.read_text(encoding="utf-8")
                    if "CFIRST_" + name in txt and "CSECOND_" + name in txt:
                        archived_ok = True
                        break
            ck("coding_" + name + "_old_branch_saved_on_disk_with_old_messages",
               bool(cbranches) and archived_ok, cbranches)

            # edit the last message
            send_coding("CTHIRD_" + name)
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 40)
            time.sleep(0.2)
            open_edit("#cw-chat-messages", "last")
            time.sleep(0.15)
            set_confirm(True)
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()"
               % json.dumps("CTHIRD_EDITED_" + name))
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.user').length === 2 && "
                    "document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 40)
            time.sleep(0.25)
            calls3 = confirm_calls()
            th = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_edit_last_message_works",
               len(th["users"]) == 2 and th["users"][1]["text"] == "CTHIRD_EDITED_" + name
               and th["users"][1]["edited"] is True and "CTHIRD_EDITED_" + name in th["assts"][1]["text"]
               and len(calls3) == 1 and "1 reply" in calls3[0],
               {"users": th["users"], "calls": calls3})

            # regenerate twice
            click_sel("#cw-chat-messages .msg.assistant:last-of-type .reply-regen")
            wait_js("(function(){var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=as[as.length-1]; return m && m.querySelector('.ver-count') && m.querySelector('.ver-count').textContent==='2 of 2';})()", 40)
            time.sleep(0.2)
            click_sel("#cw-chat-messages .msg.assistant:last-of-type .reply-regen")
            wait_js("(function(){var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=as[as.length-1]; return m && m.querySelector('.ver-count') && m.querySelector('.ver-count').textContent==='3 of 3';})()", 40)
            time.sleep(0.25)

            def cversion_text():
                return json.loads(ev("JSON.stringify((function(){"
                    "var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)'));"
                    "var m=null; as.forEach(function(x){if(x.querySelector('.ver-count')) m=x;});"
                    "if(!m) return {ver:'', newest:'', text:'', time:''};"
                    "return {ver:(m.querySelector('.ver-count')||{}).textContent||'', newest:(m.querySelector('.ver-newest')||{}).textContent||'',"
                    "text:(m.querySelector('.msg-bubble')||{}).textContent||'', time:(m.querySelector('.ver-time')||{}).textContent||''};})())"))

            cv3 = cversion_text()
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.2)
            cv2 = cversion_text()
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.2)
            cv1 = cversion_text()
            click_ver("#cw-chat-messages", "ver-next")
            time.sleep(0.2)
            cv2b = cversion_text()
            click_ver("#cw-chat-messages", "ver-next")
            time.sleep(0.2)
            cv3b = cversion_text()
            ck("coding_" + name + "_regenerate_twice_three_versions_arrows_and_newest",
               cv3b.get("ver") == "3 of 3" and cv3b.get("newest") == "Newest" and bool(cv3b.get("time"))
               and cv2.get("ver") == "2 of 3" and cv2.get("newest") == "Not newest"
               and cv1.get("ver") == "1 of 3" and cv1.get("newest") == "Not newest"
               and cv2b.get("text") == cv2.get("text") and cv3.get("text") == cv3b.get("text")
               and len({cv1.get("text"), cv2.get("text"), cv3.get("text")}) == 3
               and bool(cv1.get("time")),
               {"cv1": cv1, "cv2": cv2, "cv3": cv3, "cv3b": cv3b})

            # copy takes version on screen
            ev("(function(){window.__copied=[]; if(navigator.clipboard){navigator.clipboard.writeText=function(t){window.__copied.push(String(t)); return Promise.resolve();};} return 1;})()")
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.2)
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.2)
            click_ver("#cw-chat-messages", "reply-copy")
            time.sleep(0.25)
            cc1 = json.loads(ev("JSON.stringify(window.__copied||[])"))
            click_ver("#cw-chat-messages", "ver-next")
            time.sleep(0.15)
            click_ver("#cw-chat-messages", "ver-next")
            time.sleep(0.2)
            click_ver("#cw-chat-messages", "reply-copy")
            time.sleep(0.25)
            cc2 = json.loads(ev("JSON.stringify(window.__copied||[])"))
            ccopy1 = cc1[-1] if cc1 else ""
            ccopy3 = cc2[-1] if cc2 else ""
            ck("coding_" + name + "_copy_takes_version_on_screen",
               ccopy1 == cv1.get("text") and ccopy3 == cv3.get("text") and ccopy1 != ccopy3,
               {"c1": ccopy1[:120], "c3": ccopy3[:120]})

            chist = api("GET", "/api/coding/chat/history?id=" + proj_id + "&chat_id=" + cchat_id)
            chm = chist.get("messages") or []
            cha = next((m for m in reversed(chm) if m.get("role") == "assistant"), {})
            chu = next((m for m in reversed(chm) if m.get("role") == "user"), {})
            cvers = cha.get("versions") or []
            ck("coding_" + name + "_history_saves_versions_original_times_and_edited",
               chu.get("edited") is True and chu.get("content") == "CTHIRD_EDITED_" + name
               and len(cvers) == 3 and all(v.get("created") for v in cvers)
               and [int(v.get("version_index") or 0) for v in cvers] == [1, 2, 3]
               and cha.get("version_count") == 3 and cha.get("reply_group"),
               {"user": chu, "versions": [{"i": v.get("version_index"), "c": v.get("created")} for v in cvers]})

            # regenerate refused while busy (coding request is slow)
            send_coding("SLOW_BLOCK_" + name)
            time.sleep(0.6)
            ev("(function(){var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)'));"
               "var m=null; as.forEach(function(x){if(x.querySelector('.ver-count')) m=x;});"
               "if(m) m.querySelector('.reply-regen').click(); return 1;})()")
            time.sleep(0.25)
            ctoast = json.loads(ev("JSON.stringify({text:document.getElementById('toast').textContent, cls:document.getElementById('toast').className})"))
            cth = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_regenerate_refused_while_busy",
               "Wait for the running reply" in ctoast.get("text", "") and "show" in ctoast.get("cls", "")
               and any(a.get("ver") == "3 of 3" and a.get("hasBar") for a in cth["assts"]),
               {"toast": ctoast, "assts": cth["assts"]})
            wait_js("document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled && "
                    "document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 3", 40)
            time.sleep(0.25)

            # refresh coding: reload project and chat, check edited marks and versions
            cdp.open(BASE + "/?qa=142f#coding")
            wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function'", 25)
            ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
            wait_js("document.getElementById('cw-chat-input') && !document.getElementById('cw-chat-send').disabled", 20)
            ev("cwLoadCodingChat(" + json.dumps(cchat_id) + ")")
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length >= 3", 30)
            time.sleep(0.4)
            th = inspect_thread("#cw-chat-messages")
            edited_badges = [u for u in th["users"] if u["edited"]]
            vers_after = [a for a in th["assts"] if a["hasBar"]]
            ck("coding_" + name + "_refresh_keeps_edited_and_versions",
               len(th["users"]) == 3 and len(edited_badges) == 2
               and len(vers_after) == 1 and vers_after[0]["ver"] == "3 of 3"
               and vers_after[0]["newest"] == "Newest"
               and vers_after[0]["text"] != cv1.get("text"),
               {"users": th["users"], "assts": th["assts"]})
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.25)
            crp = cversion_text()
            click_ver("#cw-chat-messages", "ver-next")
            time.sleep(0.25)
            crn = cversion_text()
            ck("coding_" + name + "_refresh_arrows_still_step",
               crp.get("ver") == "2 of 3" and crp.get("text") == cv2.get("text")
               and crn.get("ver") == "3 of 3", crp)
            click_ver("#cw-chat-messages", "ver-prev")
            time.sleep(0.2)

            tab_reaches("#cw-chat-messages .msg-edit-btn", "coding_" + name + "_tab_reaches_edit")
            press_key("Enter")
            time.sleep(0.2)
            kbd = json.loads(ev("JSON.stringify({bar:!document.getElementById('cw-edit-bar').hidden,"
                                "val:document.getElementById('cw-chat-input').value})"))
            ck("coding_" + name + "_enter_on_edit_opens_it",
               kbd.get("bar") is True and (kbd.get("val", "").startswith("CFIRST_EDITED_") or kbd.get("val", "").startswith("CTHIRD_EDITED_")),
               kbd)
            ev("(function(){var b=document.getElementById('cw-edit-cancel'); if(b) b.click(); return 1;})()")
            time.sleep(0.15)
            tab_reaches("#cw-chat-messages .reply-regen", "coding_" + name + "_tab_reaches_regenerate")
            tab_reaches("#cw-chat-messages .reply-copy", "coding_" + name + "_tab_reaches_copy")
            tab_reaches("#cw-chat-messages .ver-prev", "coding_" + name + "_tab_reaches_prev_arrow")
            tab_reaches("#cw-chat-messages .ver-next", "coding_" + name + "_tab_reaches_next_arrow")
            shot("coding-" + name + "-versions.png")
            set_confirm(True)
            c_restore_btn = ev("!document.getElementById('cw-branch-restore').hidden")
            ev("document.getElementById('cw-branch-restore').click(); 1")
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.user').length === 2 && "
                    "document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming)').length === 2 && "
                    "(function(){var us=document.querySelectorAll('#cw-chat-messages .msg.user');"
                    "return us[1] && us[1].textContent.indexOf('CTHIRD_" + name + "') >= 0 && us[1].textContent.indexOf('CTHIRD_EDITED') < 0;})()", 20)
            time.sleep(0.25)
            c_restore_calls = confirm_calls()
            cth_r = inspect_thread("#cw-chat-messages")
            ck("coding_" + name + "_restore_saved_messages_puts_old_branch_back",
               c_restore_btn and c_restore_calls and "Put back the messages saved before your last edit" in c_restore_calls[-1]
               and len(cth_r["users"]) == 2 and cth_r["users"][0]["text"] == "CFIRST_EDITED_" + name
               and cth_r["users"][1]["text"] == "CTHIRD_" + name and cth_r["users"][1]["edited"] is False
               and len(cth_r["assts"]) == 2 and all(a["ver"] == "" for a in cth_r["assts"]),
               {"btn": c_restore_btn, "calls": c_restore_calls, "thread": cth_r})

        out["chat_branches"] = chat_branch_info
        out["coding_branches"] = coding_branch_info
        # console errors
        page_errors = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
        cdp_errors = []
        for e in list(cdp._events):
            m = e.get("method")
            if m == "Runtime.exceptionThrown":
                cdp_errors.append(json.dumps(e.get("params"))[:300])
            elif m == "Log.entryAdded":
                ent = (e.get("params") or {}).get("entry") or {}
                if ent.get("level") == "error":
                    cdp_errors.append(str(ent.get("text"))[:300])
            elif m == "Runtime.consoleAPICalled":
                if (e.get("params") or {}).get("type") == "error":
                    cdp_errors.append("console.error")
        out["console_errors"] = page_errors + cdp_errors
        ck("console_errors_zero", out["console_errors"] == [], out["console_errors"])
    except Exception as e:
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc()
        try:
            out["page_errors_at_failure"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
            out["toast_at_failure"] = ev("document.getElementById('toast').textContent")
        except Exception:
            pass
        print(out["error"], flush=True)
    finally:
        try:
            if cdp is not None:
                cdp.close()
        except Exception:
            pass
        try:
            if proc is not None:
                proc.kill()
        except Exception:
            pass
        try:
            if ev_id:
                api("POST", "/api/endpoints/delete", {"id": ev_id})
        except Exception as e:
            out["cleanup_endpoint_error"] = str(e)
        try:
            if local_id:
                api("POST", "/api/model-sources/local/remove", {"id": local_id})
        except Exception as e:
            out["cleanup_local_error"] = str(e)
        try:
            if proj_id:
                api("POST", "/api/coding/projects/forget", {"id": proj_id})
        except Exception as e:
            out["cleanup_project_error"] = str(e)
        try:
            if proj_dir and proj_dir.exists():
                shutil.rmtree(proj_dir, ignore_errors=True)
        except Exception:
            pass
        try:
            fake_srv.shutdown()
            fake_srv.server_close()
        except Exception:
            pass
        try:
            shutil.rmtree(QA_IMG, ignore_errors=True)
        except Exception:
            pass
    out["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    passed = sum(1 for v in checks.values() if v)
    out["passed"] = passed
    out["total"] = len(checks)
    out["ok"] = bool(checks) and passed == len(checks) and not out.get("error")
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "passed": passed, "total": len(checks),
                      "error": out.get("error"), "console_errors": out.get("console_errors")},
                     ensure_ascii=False)[:1200])
    print("wrote", OUT)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
