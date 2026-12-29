#!/usr/bin/env python3
"""Pass 142g live browser walk: message queue while busy and pinned folders.

Drives the real running BubbaAI site (http://127.0.0.1:8089) in headless
Chromium with a local fake chat-completions endpoint. No model load and no GPU work.

Checks both tabs (Chat and Coding) at 1366x768 and 390x844:
  - the composer stays usable while a reply runs; Enter/Ctrl+Enter queues the
    message with a visible number instead of dropping it;
  - two queued messages show numbers 1 and 2; removing the second leaves one;
  - the first queued message sends by itself when the running reply finishes;
  - Stop cancels the running reply only; the queued message stays, says it will
    send next, and Escape does not remove it;
  - a page refresh mid-queue keeps the queue and its numbers;
  - a failed reply pauses the queue and says so; Resume sends the next message;
  - Tab reaches the new queue controls, Enter sends or queues as designed;
  - folder pin and unpin in the Chat and Coding history lists, pinned order is
    the pin order, and the chats inside a folder keep their order;
  - 0 console errors.

Writes logs/qa/pass142g/*.png and logs/pass142g-browser.json.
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
SHOTS = bp.LOGS / "qa" / "pass142g"
QA_IMG = bp.TEMP / f"_qa142g_browser_{os.getpid()}"
OUT = bp.LOGS / "pass142g-browser.json"
WIDTHS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
FAKE_MODEL = "qa-142g-model"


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
        fail_slow = "FAIL_SLOW" in last
        if fail_slow:
            time.sleep(0.9)
            self._json(500, {"error": "QA fake failure for queue pause test"})
            return
        if body.get("stream"):
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                step = 12
                delay = 0.35 if slow_stream else 0.002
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
            time.sleep(2.2)
        self._json(200, {
            "id": "fake-142g", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 40, "total_tokens": 60}})


def api(method, path, body=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            return {"ok": False, "error": "HTTP " + str(e.code)}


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
    proj_a = None
    proj_b = None
    proj_dir = None
    proc = None
    cdp = None
    try:
        ep_res = api("POST", "/api/endpoints", {
            "name": "QA 142g fake", "base_url": f"http://127.0.0.1:{fake_port}/v1",
            "models": [FAKE_MODEL], "model_id": FAKE_MODEL, "tools": "no", "tools_manual": True})
        ev_id = (ep_res.get("endpoint") or {}).get("id")
        ck("fake_endpoint_added", bool(ev_id), ep_res)
        ep_value = f"endpoint:{ev_id}:{FAKE_MODEL}"

        parent = (ROOT / "tmp" / "qa142g-live").resolve()
        parent.mkdir(parents=True, exist_ok=True)
        proj_dir = parent
        for nm in ("pin-a", "pin-b"):
            d = parent / nm
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
        a_res = api("POST", "/api/coding/projects/create", {"name": "pin-a", "parent": str(parent)})
        proj_a = (a_res.get("project") or {}).get("id")
        b_res = api("POST", "/api/coding/projects/create", {"name": "pin-b", "parent": str(parent)})
        proj_b = (b_res.get("project") or {}).get("id")
        ck("test_projects_created", bool(proj_a and proj_b), {"a": proj_a, "b": proj_b, "a_res": a_res, "b_res": b_res})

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
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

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
            rect = json.loads(js_rect) if str(js_rect).lstrip().startswith("{") else json.loads(ev(js_rect))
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
                    "el.scrollIntoView({block:'center', inline:'nearest', behavior:'instant'}); var r=el.getBoundingClientRect();"
                    "return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(selector))

        def click_sel(selector):
            ev("(function(){var el=document.querySelector(%s); if(el) el.scrollIntoView({block:'center', inline:'nearest', behavior:'instant'}); return 1;})()" % json.dumps(selector))
            time.sleep(0.2)
            return real_click(rect_of(selector))

        def set_select(sel_id, value):
            ev("(function(){var s=document.getElementById(%s); if(!s) return 0; s.value=%s; s.dispatchEvent(new Event('change')); return 1;})()"
               % (json.dumps(sel_id), json.dumps(value)))

        def tab_reaches(selector, label):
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

        def queue_state(tab):
            pre = "cw-queue" if tab == "coding" else "chat-queue"
            return json.loads(ev("JSON.stringify((function(){"
                "var wrap=document.getElementById(%s), note=document.getElementById(%s);"
                "var list=document.getElementById(%s);"
                "var items=[].slice.call(list.querySelectorAll('.msg-queue-item')).map(function(li){"
                "return {num:(li.querySelector('.msg-queue-num')||{}).textContent||'',"
                "text:(li.querySelector('.msg-queue-text')||{}).textContent||'',"
                "remove:!!li.querySelector('.msg-queue-remove')};});"
                "var res=document.getElementById(%s), snd=document.getElementById(%s);"
                "return {hidden:!wrap || wrap.hidden, note:(note||{}).textContent||'', items:items,"
                "resumeHidden:!res || res.hidden, sendHidden:!snd || snd.hidden};})())"
                % (json.dumps(pre), json.dumps(pre + "-note"), json.dumps(pre + "-list"),
                   json.dumps(pre + "-resume"), json.dumps(pre + "-send"))))

        def queue_texts(tab):
            return [x["text"] for x in queue_state(tab)["items"]]

        def thread_users(box):
            return json.loads(ev("JSON.stringify([].slice.call(document.querySelectorAll(%s+' .msg.user .msg-bubble')).map(function(n){return n.textContent||'';}))" % json.dumps(box)))

        def thread_assistants(box):
            return json.loads(ev("JSON.stringify([].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming) .msg-bubble')).map(function(n){return n.textContent||'';}))" % json.dumps(box)))

        def send_chat_key(text):
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); i.focus(); return 1;})()" % json.dumps(text))
            press_key("Enter")

        def send_coding_key(text):
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input'));"
               "i.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', ctrlKey:true, bubbles:true, cancelable:true}));"
               "return 1;})()" % json.dumps(text))

        def clear_queues():
            ev("(function(){localStorage.removeItem('bubba-msg-queue-chat-v1');"
               "localStorage.removeItem('bubba-msg-queue-coding-v1'); return 1;})()")

        def page_no_side_scroll():
            return bool(ev("document.documentElement.scrollWidth <= window.innerWidth + 1"))

        def folder_names(container):
            return json.loads(ev("JSON.stringify([].slice.call(document.querySelectorAll(%s+' .hist-proj-row')).map(function(r){"
                                 "return {name:(r.querySelector('.hist-proj-pick')||{}).textContent||'',"
                                 "pin:(r.querySelector('.hist-proj-pin')||{}).textContent||'',"
                                 "pinned:r.classList.contains('is-pinned')};}))" % json.dumps(container)))

        def folder_pin_click(container, name, label):
            rect = ev("JSON.stringify((function(){var rows=[].slice.call(document.querySelectorAll(%s+' .hist-proj-row'));"
                      "for(var i=0;i<rows.length;i++){var r=rows[i];var p=(r.querySelector('.hist-proj-pick')||{}).textContent||'';"
                      "var b=r.querySelector('.hist-proj-pin');"
                      "if(p.indexOf(%s)===0 && b && b.textContent.trim()===%s){r.scrollIntoView({block:'center', behavior:'instant'});"
                      "var q=b.getBoundingClientRect(); return {x:q.left,y:q.top,w:q.width,h:q.height};}}"
                      "return {x:null};})())" % (json.dumps(container), json.dumps(name), json.dumps(label)))
            return real_click(rect)

        # start from clean queue storage on this browser profile
        cdp.open(BASE + "/?qa=142g#chat")
        wait_js("document.getElementById('chat-form')", 25)
        clear_queues()

        chats_before = {}
        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})

            # ================= Chat tab =================
            cdp.open(BASE + "/?qa=142g#" + "chat")
            ok = wait_js("document.getElementById('chat-form') && document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 4", 25)
            time.sleep(1.2)
            ev("startNewChat(); 1")
            time.sleep(0.25)
            set_select("chat-mode", "off")
            set_select("chat-model", ep_value)
            set_select("chat-tool", "none")
            ck("chat_" + name + "_ready", ok)

            # 1. queue two, remove the second, first auto-sends
            send_chat_key("SLOW_STREAM_CQ1_" + name)
            wait_js("!!document.querySelector('#chat-messages .msg.assistant.streaming') && !!document.getElementById('chat-queue')", 15)
            send_chat_key("QUEUE_TWO_" + name)
            send_chat_key("REMOVE_ME_" + name)
            time.sleep(0.2)
            q1 = queue_state("chat")
            ck("chat_" + name + "_queue_two_numbered",
               q1["hidden"] is False and len(q1["items"]) == 2
               and q1["items"][0]["num"] == "1" and q1["items"][1]["num"] == "2"
               and q1["items"][0]["text"] == "QUEUE_TWO_" + name
               and q1["items"][1]["text"] == "REMOVE_ME_" + name,
               q1)
            click_sel("#chat-queue-list .msg-queue-item:nth-child(2) .msg-queue-remove")
            time.sleep(0.2)
            q2 = queue_state("chat")
            ck("chat_" + name + "_remove_second_keeps_first_number_one",
               len(q2["items"]) == 1 and q2["items"][0]["num"] == "1"
               and q2["items"][0]["text"] == "QUEUE_TWO_" + name, q2)
            ok_auto = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#chat-messages .msg.user .msg-bubble'));"
                              "var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming) .msg-bubble'));"
                              "return !document.querySelector('#chat-messages .msg.assistant.streaming') && document.getElementById('chat-stop').hidden"
                              " && us.length===2 && us[0].textContent.indexOf('SLOW_STREAM_CQ1_')>=0 && us[1].textContent==="
                              + json.dumps("QUEUE_TWO_" + name) + " && as.length===2 && as[1].textContent.indexOf("
                              + json.dumps("QUEUE_TWO_" + name) + ")>=0;})()", 20)
            time.sleep(0.2)
            q3 = queue_state("chat")
            ck("chat_" + name + "_first_queued_auto_sends_after_reply",
               ok_auto and q3["hidden"] is True, {"ok": ok_auto, "queue": q3,
                                                   "users": thread_users("#chat-messages")})
            shot("chat-" + name + "-queue.png")

            # 2. Stop with one queued; queue stays and says will send next; Escape keeps it
            send_chat_key("SLOW_STREAM_S1_" + name)
            wait_js("!!document.querySelector('#chat-messages .msg.assistant.streaming')", 15)
            send_chat_key("QUEUE_STAY_" + name)
            time.sleep(0.15)
            users_before_stop = len(thread_users("#chat-messages"))
            click_sel("#chat-stop")
            wait_js("!document.querySelector('#chat-messages .msg.assistant.streaming') && document.getElementById('chat-stop').hidden && "
                    "!!document.querySelector('#chat-messages .msg-stopped')", 20)
            time.sleep(0.25)
            qstop = queue_state("chat")
            ck("chat_" + name + "_stop_keeps_queue_and_says_send_next",
               len(qstop["items"]) == 1 and qstop["items"][0]["num"] == "1"
               and qstop["items"][0]["text"] == "QUEUE_STAY_" + name
               and "will send next" in qstop["note"].lower()
               and len(thread_users("#chat-messages")) == users_before_stop,
               {"queue": qstop, "users": thread_users("#chat-messages")})
            press_key("Escape")
            time.sleep(0.15)
            ck("chat_" + name + "_escape_removes_nothing_from_queue",
               len(queue_state("chat")["items"]) == 1, queue_state("chat"))
            tab_reaches("#chat-queue-list .msg-queue-remove", "chat_" + name + "_tab_reaches_queue_remove")
            tab_reaches("#chat-queue-send", "chat_" + name + "_tab_reaches_send_queued")
            click_sel("#chat-queue-send")
            ok_held_send = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#chat-messages .msg.user .msg-bubble'));"
                                   "return us.length===4 && us[3].textContent===" + json.dumps("QUEUE_STAY_" + name)
                                   + " && !document.querySelector('#chat-messages .msg.assistant.streaming') && document.getElementById('chat-stop').hidden;})()", 20)
            time.sleep(0.2)
            ck("chat_" + name + "_send_queued_sends_held_message",
               ok_held_send and queue_state("chat")["hidden"] is True, queue_state("chat"))

            # 3. refresh mid-queue keeps the queue and numbers
            send_chat_key("SLOW_STREAM_R1_" + name)
            wait_js("!!document.querySelector('#chat-messages .msg.assistant.streaming')", 15)
            send_chat_key("QUEUE_REF_1_" + name)
            send_chat_key("QUEUE_REF_2_" + name)
            time.sleep(0.15)
            pre_ref = queue_state("chat")
            cdp.open(BASE + "/?qa=142g&r=" + str(int(time.time() * 1000)) + "#chat")
            ok_ref = wait_js("document.getElementById('chat-form') && document.getElementById('chat-queue') && !document.getElementById('chat-queue').hidden"
                            " && document.querySelectorAll('#chat-messages .msg.user').length >= 4 && document.getElementById('chat-stop').hidden", 25)
            time.sleep(0.5)
            qref = queue_state("chat")
            ck("chat_" + name + "_refresh_mid_queue_keeps_queue",
               ok_ref and len(qref["items"]) == 2
               and qref["items"][0]["num"] == "1" and qref["items"][1]["num"] == "2"
               and qref["items"][0]["text"] == "QUEUE_REF_1_" + name
               and qref["items"][1]["text"] == "QUEUE_REF_2_" + name,
               {"ok": ok_ref, "pre": pre_ref, "after": qref})
            ck("chat_" + name + "_refresh_queue_tab_reaches_remove",
               tab_reaches("#chat-queue-list .msg-queue-remove", "chat_" + name + "_refresh_tab_reaches_remove"))
            time.sleep(2.6)
            click_sel("#chat-queue-list .msg-queue-item:nth-child(1) .msg-queue-remove")
            time.sleep(0.15)
            click_sel("#chat-queue-list .msg-queue-item:nth-child(1) .msg-queue-remove")
            time.sleep(0.2)
            ck("chat_" + name + "_refresh_queue_can_be_removed",
               queue_state("chat")["hidden"] is True, queue_state("chat"))

            # 4. failed reply pauses the queue; Resume sends the next message
            send_chat_key("FAIL_SLOW_" + name)
            time.sleep(0.25)
            send_chat_key("QUEUE_AFTER_ERROR_" + name)
            time.sleep(0.15)
            wait_js("state.busy === false && !document.querySelector('#chat-messages .msg.assistant.streaming')", 20)
            time.sleep(0.25)
            qerr = queue_state("chat")
            users_err = thread_users("#chat-messages")
            ck("chat_" + name + "_error_pauses_queue_and_says_so",
               len(qerr["items"]) == 1 and qerr["items"][0]["text"] == "QUEUE_AFTER_ERROR_" + name
               and "paused" in qerr["note"].lower() and "failed" in qerr["note"].lower()
               and not any("QUEUE_AFTER_ERROR_" in u for u in users_err)
               and qerr["resumeHidden"] is False,
               {"queue": qerr, "users": users_err})
            tab_reaches("#chat-queue-resume", "chat_" + name + "_tab_reaches_resume")
            click_sel("#chat-queue-resume")
            ok_resume = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#chat-messages .msg.user .msg-bubble'));"
                                "var as=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming) .msg-bubble'));"
                                "return !document.querySelector('#chat-messages .msg.assistant.streaming') && document.getElementById('chat-stop').hidden"
                                " && us.length>=4 && us[us.length-1].textContent===" + json.dumps("QUEUE_AFTER_ERROR_" + name)
                                + " && as.length>=4 && as[as.length-1].textContent.indexOf(" + json.dumps("QUEUE_AFTER_ERROR_" + name) + ")>=0;})()", 20)
            time.sleep(0.2)
            ck("chat_" + name + "_resume_sends_next_message",
               ok_resume and queue_state("chat")["hidden"] is True, queue_state("chat"))
            ck("chat_" + name + "_no_sideways_scroll", page_no_side_scroll())

            # ================= Coding tab =================
            cdp.open(BASE + "/?qa=142g#coding")
            ready = wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function' && CW.inited === true", 25)
            ev("cwLoadProjects(" + json.dumps(proj_a) + ")")
            wait_js("document.getElementById('cw-chat-input') && CW.current && CW.current.id===" + json.dumps(proj_a), 20)
            ev("cwNewCodingChat(); 1")
            time.sleep(0.3)
            set_select("cw-chat-mode", "off")
            set_select("cw-chat-model", ep_value)
            set_select("cw-chat-tool", "none")
            set_select("cw-chat-acceptance", "auto")
            ck("coding_" + name + "_ready", ready)

            # 1. queue two, remove second, first auto-sends
            send_coding_key("SLOW_BLOCK_CQ1_" + name)
            wait_js("CW.chatBusy === true && !document.getElementById('cw-chat-stop').hidden", 15)
            send_coding_key("CQUEUE_TWO_" + name)
            send_coding_key("CREMOVE_ME_" + name)
            time.sleep(0.2)
            cq1 = queue_state("coding")
            ck("coding_" + name + "_queue_two_numbered",
               cq1["hidden"] is False and len(cq1["items"]) == 2
               and cq1["items"][0]["num"] == "1" and cq1["items"][1]["num"] == "2"
               and cq1["items"][0]["text"] == "CQUEUE_TWO_" + name
               and cq1["items"][1]["text"] == "CREMOVE_ME_" + name,
               cq1)
            click_sel("#cw-queue-list .msg-queue-item:nth-child(2) .msg-queue-remove")
            time.sleep(0.2)
            cq2 = queue_state("coding")
            ck("coding_" + name + "_remove_second_keeps_first_number_one",
               len(cq2["items"]) == 1 and cq2["items"][0]["num"] == "1"
               and cq2["items"][0]["text"] == "CQUEUE_TWO_" + name, cq2)
            ok_cauto = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.user .msg-bubble'));"
                               "var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming) .msg-bubble'));"
                               "return CW.chatBusy===false && document.getElementById('cw-chat-stop').hidden"
                               " && us.length===2 && us[1].textContent===" + json.dumps("CQUEUE_TWO_" + name)
                               + " && as.length===2 && as[1].textContent.indexOf(" + json.dumps("CQUEUE_TWO_" + name) + ")>=0;})()", 20)
            time.sleep(0.2)
            cq3 = queue_state("coding")
            ck("coding_" + name + "_first_queued_auto_sends_after_reply",
               ok_cauto and cq3["hidden"] is True, {"ok": ok_cauto, "queue": cq3,
                                                    "users": thread_users("#cw-chat-messages")})
            shot("coding-" + name + "-queue.png")

            # 2. Stop keeps queue
            send_coding_key("SLOW_BLOCK_S1_" + name)
            wait_js("CW.chatBusy === true && !document.getElementById('cw-chat-stop').hidden", 15)
            send_coding_key("CQUEUE_STAY_" + name)
            time.sleep(0.15)
            cusers_before_stop = len(thread_users("#cw-chat-messages"))
            click_sel("#cw-chat-stop")
            wait_js("CW.chatBusy === false && document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled", 20)
            time.sleep(0.25)
            cqstop = queue_state("coding")
            ck("coding_" + name + "_stop_keeps_queue_and_says_send_next",
               len(cqstop["items"]) == 1 and cqstop["items"][0]["num"] == "1"
               and cqstop["items"][0]["text"] == "CQUEUE_STAY_" + name
               and "will send next" in cqstop["note"].lower()
               and len(thread_users("#cw-chat-messages")) == cusers_before_stop,
               {"queue": cqstop, "users": thread_users("#cw-chat-messages")})
            press_key("Escape")
            time.sleep(0.15)
            ck("coding_" + name + "_escape_removes_nothing_from_queue",
               len(queue_state("coding")["items"]) == 1, queue_state("coding"))
            tab_reaches("#cw-queue-list .msg-queue-remove", "coding_" + name + "_tab_reaches_queue_remove")
            tab_reaches("#cw-queue-send", "coding_" + name + "_tab_reaches_send_queued")
            click_sel("#cw-queue-send")
            ok_cheld = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.user .msg-bubble'));"
                               "return CW.chatBusy===false && us.length===4 && us[3].textContent===" + json.dumps("CQUEUE_STAY_" + name)
                               + " && document.getElementById('cw-chat-stop').hidden;})()", 20)
            time.sleep(0.2)
            ck("coding_" + name + "_send_queued_sends_held_message",
               ok_cheld and queue_state("coding")["hidden"] is True, queue_state("coding"))

            # 3. refresh mid-queue
            send_coding_key("SLOW_BLOCK_R1_" + name)
            wait_js("CW.chatBusy === true", 15)
            send_coding_key("CQUEUE_REF_1_" + name)
            send_coding_key("CQUEUE_REF_2_" + name)
            time.sleep(0.15)
            pre_cref = queue_state("coding")
            cdp.open(BASE + "/?qa=142g&r=" + str(int(time.time() * 1000)) + "#coding")
            ok_cref = wait_js("document.getElementById('cw-chat-form') && document.getElementById('cw-queue') && !document.getElementById('cw-queue').hidden"
                             " && document.querySelectorAll('#cw-chat-messages .msg.user').length >= 4 && CW.chatBusy === false", 25)
            time.sleep(0.4)
            cqref = queue_state("coding")
            ck("coding_" + name + "_refresh_mid_queue_keeps_queue",
               ok_cref and len(cqref["items"]) == 2
               and cqref["items"][0]["num"] == "1" and cqref["items"][1]["num"] == "2"
               and cqref["items"][0]["text"] == "CQUEUE_REF_1_" + name
               and cqref["items"][1]["text"] == "CQUEUE_REF_2_" + name,
               {"ok": ok_cref, "pre": pre_cref, "after": cqref})
            ck("coding_" + name + "_refresh_queue_tab_reaches_remove",
               tab_reaches("#cw-queue-list .msg-queue-remove", "coding_" + name + "_refresh_tab_reaches_remove"))
            time.sleep(3.0)
            click_sel("#cw-queue-list .msg-queue-item:nth-child(1) .msg-queue-remove")
            time.sleep(0.15)
            click_sel("#cw-queue-list .msg-queue-item:nth-child(1) .msg-queue-remove")
            time.sleep(0.2)
            ck("coding_" + name + "_refresh_queue_can_be_removed",
               queue_state("coding")["hidden"] is True, queue_state("coding"))

            # 4. error pause and resume
            send_coding_key("FAIL_SLOW_C" + name)
            time.sleep(0.25)
            send_coding_key("CQUEUE_AFTER_ERROR_" + name)
            time.sleep(0.15)
            wait_js("CW.chatBusy === false && !document.getElementById('cw-chat-send').disabled", 20)
            time.sleep(0.25)
            cqerr = queue_state("coding")
            cusers_err = thread_users("#cw-chat-messages")
            ck("coding_" + name + "_error_pauses_queue_and_says_so",
               len(cqerr["items"]) == 1 and cqerr["items"][0]["text"] == "CQUEUE_AFTER_ERROR_" + name
               and "paused" in cqerr["note"].lower() and "failed" in cqerr["note"].lower()
               and not any("CQUEUE_AFTER_ERROR_" in u for u in cusers_err)
               and cqerr["resumeHidden"] is False,
               {"queue": cqerr, "users": cusers_err})
            tab_reaches("#cw-queue-resume", "coding_" + name + "_tab_reaches_resume")
            click_sel("#cw-queue-resume")
            ok_cresume = wait_js("(function(){var us=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.user .msg-bubble'));"
                                 "var as=[].slice.call(document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming) .msg-bubble'));"
                                 "return CW.chatBusy===false && us.length>=4 && us[us.length-1].textContent==="
                                 + json.dumps("CQUEUE_AFTER_ERROR_" + name)
                                 + " && as[as.length-1].textContent.indexOf(" + json.dumps("CQUEUE_AFTER_ERROR_" + name) + ")>=0;})()", 20)
            time.sleep(0.2)
            ck("coding_" + name + "_resume_sends_next_message",
               ok_cresume and queue_state("coding")["hidden"] is True, queue_state("coding"))
            ck("coding_" + name + "_no_sideways_scroll", page_no_side_scroll())

        # ================= Pinned folders (Chat and Coding history lists) =================
        # Chat list chat order before pin for project A
        chats_a_before = [c.get("chat_id") for c in (api("GET", "/api/coding/chats?id=" + proj_a).get("chats") or [])]
        chats_b_before = [c.get("chat_id") for c in (api("GET", "/api/coding/chats?id=" + proj_b).get("chats") or [])]
        chats_before = {"a": chats_a_before, "b": chats_b_before}

        cdp._send("Emulation.setDeviceMetricsOverride",
                  {"width": 1366, "height": 768, "deviceScaleFactor": 1, "mobile": False})
        cdp.open(BASE + "/?qa=142g#coding")
        wait_js("document.getElementById('cw-chat-form') && document.getElementById('cw-hist-projects') && CW.inited === true", 25)
        time.sleep(0.8)
        ev("cwSideTab('history'); 1")
        time.sleep(0.4)
        # Pin B first, then A: pinned order must be A, B (newest pinned first? no: order pinned -> B then A)
        folder_pin_click("#cw-hist-projects", "pin-b", "Pin")
        time.sleep(0.6)
        ck("coding_pin_b_moves_b_to_top_with_unpin",
           (folder_names("#cw-hist-projects") or [{}])[0].get("name", "").startswith("pin-b")
           and (folder_names("#cw-hist-projects") or [{}])[0].get("pin") == "Unpin",
           folder_names("#cw-hist-projects"))
        folder_pin_click("#cw-hist-projects", "pin-a", "Pin")
        time.sleep(0.6)
        names = [x["name"] for x in folder_names("#cw-hist-projects")]
        ck("coding_pin_order_is_pin_order",
           len(names) >= 2 and names[0].startswith("pin-b") and names[1].startswith("pin-a"),
           names)
        shot("coding-1366-folders-pinned.png")

        # Chat history folder list shows pinned folders first in the same order
        cdp.open(BASE + "/?qa=142g#chat")
        wait_js("document.getElementById('chat-hist-folders') && !document.getElementById('chat-hist-folders').hidden", 25)
        time.sleep(0.6)
        cf = folder_names("#chat-hist-folders")
        cnames = [x["name"] for x in cf]
        ck("chat_folders_show_pinned_first_in_pin_order",
           len(cnames) >= 2 and cnames[0].startswith("pin-b") and cnames[1].startswith("pin-a")
           and cf[0]["pinned"] is True and cf[0]["pin"] == "Unpin" and cf[1]["pin"] == "Unpin",
           cf)
        ck("chat_folders_pin_button_tab_reaches",
           tab_reaches("#chat-hist-folders .hist-proj-pin", "chat_1366_tab_reaches_folder_pin"))
        shot("chat-1366-folders-pinned.png")
        # one click unpin in Chat folder list
        folder_pin_click("#chat-hist-folders", "pin-b", "Unpin")
        time.sleep(0.6)
        cf2 = folder_names("#chat-hist-folders")
        b_row = next((x for x in cf2 if x["name"].startswith("pin-b")), {})
        a_row = next((x for x in cf2 if x["name"].startswith("pin-a")), {})
        ck("chat_unpin_folder_one_click_plain_label",
           a_row.get("pinned") is True and a_row.get("pin") == "Unpin"
           and b_row.get("pinned") is False and b_row.get("pin") == "Pin"
           and [x["name"] for x in cf2][0].startswith("pin-a"),
           cf2)
        # chats inside pinned folder A keep their order
        chats_a_mid = [c.get("chat_id") for c in (api("GET", "/api/coding/chats?id=" + proj_a).get("chats") or [])]
        ck("pinned_folder_keeps_chats_order",
           chats_a_mid == chats_a_before and len(chats_a_mid) > 0,
           {"before": chats_a_before, "after": chats_a_mid})

        # 390 width: pin and unpin in Coding history list too
        cdp._send("Emulation.setDeviceMetricsOverride",
                  {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
        cdp.open(BASE + "/?qa=142g#coding")
        wait_js("document.getElementById('cw-chat-form') && document.getElementById('cw-hist-projects') && CW.inited === true", 25)
        time.sleep(0.8)
        ev("cwSideTab('history'); 1")
        time.sleep(0.4)
        folder_pin_click("#cw-hist-projects", "pin-b", "Pin")
        time.sleep(0.6)
        names390 = [x["name"] for x in folder_names("#cw-hist-projects")]
        ck("coding_390_pin_moves_pinned_to_top",
           len(names390) >= 2 and names390[0].startswith("pin-a") and names390[1].startswith("pin-b"),
           names390)
        ck("coding_390_folder_pin_tab_reaches",
           tab_reaches("#cw-hist-projects .hist-proj-pin", "coding_390_tab_reaches_folder_pin"))
        ck("coding_390_no_sideways_scroll", page_no_side_scroll())
        shot("coding-390x844-folders-pinned.png")
        folder_pin_click("#cw-hist-projects", "pin-b", "Unpin")
        time.sleep(0.6)
        names390b = [x["name"] for x in folder_names("#cw-hist-projects")]
        b_row2 = next((x for x in folder_names("#cw-hist-projects") if x["name"].startswith("pin-b")), {})
        ck("coding_390_unpin_one_click_plain_label",
           b_row2.get("pinned") is False and b_row2.get("pin") == "Pin"
           and names390b[0].startswith("pin-a"), folder_names("#cw-hist-projects"))
        ck("pinned_folder_keeps_chats_order_after_unpin",
           [c.get("chat_id") for c in (api("GET", "/api/coding/chats?id=" + proj_a).get("chats") or [])] == chats_a_before,
           chats_a_before)

        # leave project A pinned for the stack restart proof
        plist = api("GET", "/api/coding/projects").get("projects") or []
        pa = next((p for p in plist if p.get("id") == proj_a), {})
        pb = next((p for p in plist if p.get("id") == proj_b), {})
        ck("pinned_flag_saved_for_restart_test",
           pa.get("pinned") is True and pb.get("pinned") is False,
           {"a": pa.get("pinned"), "b": pb.get("pinned")})
        out["pinned_project_id"] = proj_a
        out["unpinned_project_id"] = proj_b
        out["chats_before"] = chats_before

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
        # Projects stay on disk for the separate stack-restart proof.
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
