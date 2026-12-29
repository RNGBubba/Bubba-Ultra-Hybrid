#!/usr/bin/env python3
"""Pass 142h live browser walk: file attachments in Chat and Coding.

Drives the real running BubbaAI site (http://127.0.0.1:8089) in headless
Chromium with a local fake chat-completions endpoint. No model load, no GPU work.

Checks both tabs (Chat and Coding) at 1366x768 and 390x844:
  - the Attach files button opens a file picker; the picked file becomes a chip
    with name, size and a remove X, and the X removes it;
  - a dropped code file and a pasted text file each become chips;
  - an oversized file, a binary file and an unknown type show a plain refusal
    in the composer and add no chip;
  - an image becomes a thumbnail chip with a plain note that images are saved
    but not read by the model yet;
  - Tab reaches the Attach button and every chip's remove X;
  - Send with two files sends their names, markers and text to the model;
  - a page refresh shows the saved chip row again from history;
  - 0 console errors, no sideways scroll.

Writes logs/qa/pass142h/*.png and logs/pass142h-browser.json.
"""
import base64
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402

BASE = "http://127.0.0.1:8089"
SHOTS = bp.LOGS / "qa" / "pass142h"
QA_IMG = bp.TEMP / f"_qa142h_browser_{os.getpid()}"
OUT = bp.LOGS / "pass142h-browser.json"
WIDTHS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
FAKE_MODEL = "qa-142h-model"


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free test port")


def tiny_png():
    def chunk(tag, raw):
        c = struct.pack(">I", len(raw)) + tag + raw
        return c + struct.pack(">I", zlib.crc32(tag + raw) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class FakeModel(http.server.BaseHTTPRequestHandler):
    lock = threading.Lock()
    prompts = []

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
        with FakeModel.lock:
            FakeModel.prompts.append(body.get("messages") or [])
        if body.get("stream"):
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                txt = "Got the files."
                chunk = {"choices": [{"index": 0, "delta": {"content": txt}}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
                final = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
                self.wfile.write(("data: " + json.dumps(final) + "\n\n").encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except Exception:
                pass
            return
        self._json(200, {
            "id": "fake-142h", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Got the files."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


def last_user_prompt():
    with FakeModel.lock:
        if not FakeModel.prompts:
            return ""
        msgs = FakeModel.prompts[-1]
    for m in reversed(msgs):
        if m.get("role") == "user":
            return str(m.get("content") or "")
    return ""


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
    # Real files for the picker path.
    pick_path = QA_IMG / "pick_me.txt"
    pick_path.write_text("picker note text for 142h\n", encoding="utf-8")
    png_path = QA_IMG / "pixel.png"
    png_path.write_bytes(tiny_png())

    fake_port = pick_port()
    fake_srv = http.server.ThreadingHTTPServer(("127.0.0.1", fake_port), FakeModel)
    fake_srv.daemon_threads = True
    threading.Thread(target=fake_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    ev_id = None
    proj_id = None
    proc = None
    cdp = None
    try:
        ep_res = api("POST", "/api/endpoints", {
            "name": "QA 142h fake", "base_url": f"http://127.0.0.1:{fake_port}/v1",
            "models": [FAKE_MODEL], "model_id": FAKE_MODEL, "tools": "no", "tools_manual": True})
        ev_id = (ep_res.get("endpoint") or {}).get("id")
        ck("fake_endpoint_added", bool(ev_id), ep_res)
        ep_value = f"endpoint:{ev_id}:{FAKE_MODEL}"

        parent = (ROOT / "tmp" / "qa142h-live").resolve()
        parent.mkdir(parents=True, exist_ok=True)
        proj_dir = parent / "attach-proj"
        if proj_dir.exists():
            shutil.rmtree(proj_dir, ignore_errors=True)
        a_res = api("POST", "/api/coding/projects/create", {"name": "attach-proj", "parent": str(parent)})
        proj_id = (a_res.get("project") or {}).get("id")
        ck("test_project_created", bool(proj_id), a_res)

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
        cdp._send("DOM.enable")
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
                    "var list=[].slice.call(document.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex=\\\"-1\\\"])'));"
                    "list=list.filter(function(e){return e.offsetParent!==null && !e.hidden;});"
                    "var target=document.querySelector(%s); if(!target) return 'no-target';"
                    "var idx=list.indexOf(target); if(idx<0) return 'not-tabbable';"
                    "if(idx===0) return 'first';"
                    "list[idx-1].focus(); return 'ok';})()" % json.dumps(selector))
            if ok != "ok":
                ck(label, False, ok)
                return False
            landed = False
            active = ""
            for _step in range(4):
                press_key("Tab")
                landed = ev("(function(){var t=document.querySelector(%s); return !!(t && document.activeElement===t);})()" % json.dumps(selector))
                if landed:
                    break
                active = ev("(function(){var a=document.activeElement; return a ? ((a.id||'') + '|' + a.tagName + '|' + (a.className||'')) : 'none';})()")
            ck(label, bool(landed), {"active": active, "selector": selector})
            return bool(landed)

        def set_files(selector, paths):
            doc = cdp._send("DOM.getDocument", {"depth": 0})
            node = cdp._send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": selector})
            nid = node.get("nodeId")
            if not nid:
                return False
            cdp._send("DOM.setFileInputFiles", {"nodeId": nid, "files": [str(p) for p in paths]})
            return True

        def attach_state(tab):
            pre = "cw-" if tab == "coding" else "chat-"
            return json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById(%s), note=document.getElementById(%s);"
                "var chips=[].slice.call((box||document.querySelectorAll('.attach-chip')).querySelectorAll('.attach-chip'));"
                "if(!box) chips=[];"
                "var items=chips.map(function(c){return {name:(c.querySelector('.attach-name')||{}).textContent||'',"
                "size:(c.querySelector('.attach-size')||{}).textContent||'',"
                "x:!!c.querySelector('.attach-x'),thumb:!!c.querySelector('img.attach-thumb')};});"
                "return {hidden:!box||box.hidden, note:(note||{}).textContent||'',"
                "noteHidden:!note||note.hidden, noteError:!!(note&&note.classList.contains('is-error')),"
                "items:items};})())" % (json.dumps(pre + "attach-chips"), json.dumps(pre + "attach-note"))))

        def saved_chips(tab, index=-1):
            box = "#cw-chat-messages" if tab == "coding" else "#chat-messages"
            idx_expr = str(index) if index >= 0 else "(rows.length-1)"
            return json.loads(ev("JSON.stringify((function(){"
                "var rows=[].slice.call(document.querySelectorAll(%s+' .msg.user .msg-attach-row'));"
                "if(!rows.length) return []; var row=rows[%s]; if(!row) return [];"
                "return [].slice.call(row.querySelectorAll('.attach-chip')).map(function(c){"
                "return {name:(c.querySelector('.attach-name')||{}).textContent||'',"
                "size:(c.querySelector('.attach-size')||{}).textContent||'',thumb:!!c.querySelector('img.attach-thumb')};});})())"
                % (json.dumps(box), idx_expr)))

        def drop_js(tab, name, content, mime="text/plain"):
            form = "cw-chat-form" if tab == "coding" else "chat-form"
            js = ("(function(){var form=document.getElementById(%s);"
                  "var f=new File([%s],%s,{type:%s}); var dt=new DataTransfer(); dt.items.add(f);"
                  "form.dispatchEvent(new DragEvent('dragenter',{bubbles:true,cancelable:true,dataTransfer:dt}));"
                  "form.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:dt}));"
                  "return 1;})()" % (json.dumps(form), json.dumps(content), json.dumps(name), json.dumps(mime)))
            ev(js)
            time.sleep(0.15)
            marked = ev("document.getElementById(%s).classList.contains('is-dragover')" % json.dumps(form))
            ev("(function(){var form=document.getElementById(%s);"
               "var f=new File([%s],%s,{type:%s}); var dt=new DataTransfer(); dt.items.add(f);"
               "form.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));"
               "return 1;})()" % (json.dumps(form), json.dumps(content), json.dumps(name), json.dumps(mime)))
            return bool(marked)

        def paste_js(tab, name, content, mime="text/plain"):
            area = "cw-chat-input" if tab == "coding" else "chat-input"
            ev("(function(){var area=document.getElementById(%s);"
               "var f=new File([%s],%s,{type:%s});"
               "var ev=new Event('paste',{bubbles:true,cancelable:true});"
               "Object.defineProperty(ev,'clipboardData',{value:{files:[f],items:[]}});"
               "area.dispatchEvent(ev); return 1;})()"
               % (json.dumps(area), json.dumps(content), json.dumps(name), json.dumps(mime)))

        def page_no_side_scroll():
            return bool(ev("document.documentElement.scrollWidth <= window.innerWidth + 1"))

        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            for tab in ("chat", "coding"):
                pre = "cw-" if tab == "coding" else "chat-"
                box_sel = "#cw-chat-messages" if tab == "coding" else "#chat-messages"
                cdp.open(BASE + "/?qa=142h&r=" + str(int(time.time() * 1000)) + "#" + tab)
                if tab == "chat":
                    ready = wait_js("document.getElementById('chat-form') && document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 4", 25)
                    time.sleep(0.8)
                    ev("startNewChat(); 1")
                    time.sleep(0.25)
                    set_select("chat-mode", "off")
                    set_select("chat-model", ep_value)
                    set_select("chat-tool", "none")
                else:
                    ready = wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function' && CW.inited === true", 25)
                    ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                    wait_js("document.getElementById('cw-chat-input') && CW.current && CW.current.id===" + json.dumps(proj_id), 20)
                    ev("cwNewCodingChat(); 1")
                    time.sleep(0.3)
                    set_select("cw-chat-mode", "off")
                    set_select("cw-chat-model", ep_value)
                    set_select("cw-chat-tool", "none")
                    set_select("cw-chat-acceptance", "auto")
                base_key = tab + "_" + name
                ck(base_key + "_ready", ready)

                # 1. Attach button text and picker
                btn_label = ev("(document.getElementById(%s)||{}).textContent||''" % json.dumps(pre + "attach"))
                ck(base_key + "_attach_button_plain_label", "Attach files" in btn_label, btn_label)
                ok_pick = set_files("#" + pre + "file-input", [pick_path])
                ok_wait = wait_js("(function(){var s=document.getElementById(%s); return s && !s.hidden && s.textContent.indexOf('pick_me.txt')>=0;})()" % json.dumps(pre + "attach-chips"), 15)
                st1 = attach_state(tab)
                ck(base_key + "_picker_adds_chip_with_name_size_and_x",
                   ok_pick and ok_wait and len(st1["items"]) == 1 and st1["items"][0]["name"] == "pick_me.txt"
                   and "bytes" in st1["items"][0]["size"] and st1["items"][0]["x"] is True, st1)
                click_sel("#" + pre + "attach-chips .attach-chip .attach-x")
                time.sleep(0.4)
                st2 = attach_state(tab)
                ck(base_key + "_remove_x_removes_chip", len(st2["items"]) == 0 and st2["hidden"] is True, st2)

                # 2. Drop a code file
                marked = drop_js(tab, "drop_code.py", 'print("hi from dropped code")\n', "text/x-python")
                ok_drop = wait_js("(function(){var s=document.getElementById(%s); return s && s.textContent.indexOf('drop_code.py')>=0;})()" % json.dumps(pre + "attach-chips"), 15)
                dragover_clear = not ev("document.getElementById(%s).classList.contains('is-dragover')" % json.dumps(pre + ("chat-form" if tab == "coding" else "form")))
                st3 = attach_state(tab)
                ck(base_key + "_drop_code_file_adds_chip",
                   marked and ok_drop and dragover_clear and len(st3["items"]) == 1
                   and st3["items"][0]["name"] == "drop_code.py" and st3["items"][0]["x"] is True, st3)

                # 3. Paste a text file
                paste_js(tab, "paste_note.txt", "pasted note content for " + tab + "\n")
                ok_paste = wait_js("(function(){var s=document.getElementById(%s); return s && s.textContent.indexOf('paste_note.txt')>=0;})()" % json.dumps(pre + "attach-chips"), 15)
                st4 = attach_state(tab)
                ck(base_key + "_paste_text_file_adds_chip",
                   ok_paste and len(st4["items"]) == 2 and st4["items"][1]["name"] == "paste_note.txt"
                   and st4["items"][1]["x"] is True, st4)

                # 4. Oversized, binary and unknown refusals in plain words
                drop_js(tab, "big.txt", "a" * 300000)
                ok_big = wait_js("(function(){var n=document.getElementById(%s); return n && !n.hidden && n.textContent.indexOf('256 KB')>=0;})()" % json.dumps(pre + "attach-note"), 15)
                st_big = attach_state(tab)
                ck(base_key + "_oversize_file_plain_refusal",
                   ok_big and st_big["noteError"] is True and "too big" in st_big["note"]
                   and len(st_big["items"]) == 2, st_big)
                drop_js(tab, "bad.txt", "abc\u0000def")
                ok_bin = wait_js("(function(){var n=document.getElementById(%s); return n && n.textContent.indexOf('binary file')>=0;})()" % json.dumps(pre + "attach-note"), 15)
                st_bin = attach_state(tab)
                ck(base_key + "_binary_file_plain_refusal",
                   ok_bin and st_bin["noteError"] is True and "Attach text" in st_bin["note"]
                   and len(st_bin["items"]) == 2, st_bin)
                drop_js(tab, "run.exe", "MZ")
                ok_unk = wait_js("(function(){var n=document.getElementById(%s); return n && n.textContent.indexOf('not a file type')>=0;})()" % json.dumps(pre + "attach-note"), 15)
                st_unk = attach_state(tab)
                ck(base_key + "_unknown_file_plain_refusal",
                   ok_unk and st_unk["noteError"] is True and len(st_unk["items"]) == 2, st_unk)

                # 5. Image thumbnail chip and honest note
                set_files("#" + pre + "file-input", [png_path])
                ok_img = wait_js("(function(){var s=document.getElementById(%s); return s && s.textContent.indexOf('pixel.png')>=0;})()" % json.dumps(pre + "attach-chips"), 15)
                time.sleep(0.3)
                st_img = attach_state(tab)
                ck(base_key + "_image_thumbnail_chip_and_not_read_note",
                   ok_img and len(st_img["items"]) == 3 and st_img["items"][2]["name"] == "pixel.png"
                   and st_img["items"][2]["thumb"] is True and st_img["noteHidden"] is False
                   and "saved with the message" in st_img["note"] and "does not read images yet" in st_img["note"], st_img)
                ck(base_key + "_no_sideways_scroll_with_chips", page_no_side_scroll())

                # keyboard: Attach and every chip's remove X
                tab_reaches("#" + pre + "attach", base_key + "_tab_reaches_attach")
                for ci in range(3):
                    sel = "#" + pre + "attach-chips .attach-chip:nth-child(%d) .attach-x" % (ci + 1)
                    tab_reaches(sel, base_key + "_tab_reaches_chip_x_%d" % (ci + 1))
                shot(tab + "-" + name + "-attachments.png")

                # Remove image chip, keep the two text/code chips
                click_sel("#" + pre + "attach-chips .attach-chip:nth-child(3) .attach-x")
                time.sleep(0.4)
                st_rm = attach_state(tab)
                ck(base_key + "_remove_image_chip_clears_note",
                   len(st_rm["items"]) == 2 and st_rm["noteHidden"] is True, st_rm)

                # 6. Send with two files
                with FakeModel.lock:
                    FakeModel.prompts.clear()
                msg_text = "ATTACH_WALK_" + tab + "_" + name
                if tab == "chat":
                    ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
                       "i.dispatchEvent(new Event('input')); i.focus(); return 1;})()" % json.dumps(msg_text))
                    press_key("Enter")
                    wait_js("!document.querySelector('#chat-messages .msg.assistant.streaming') && "
                            "document.querySelectorAll('#chat-messages .msg.assistant .msg-bubble').length >= 1 && state.busy === false", 25)
                else:
                    ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
                       "i.dispatchEvent(new Event('input')); return 1;})()" % json.dumps(msg_text))
                    click_sel("#cw-chat-send")
                    wait_js("CW.chatBusy === false && !document.getElementById('cw-chat-send').disabled && "
                            "document.querySelectorAll('#cw-chat-messages .msg.assistant .msg-bubble').length >= 1", 25)
                time.sleep(0.5)
                sent_prompt = last_user_prompt()
                ck(base_key + "_send_two_files_prompt_has_names_markers_and_text",
                   "--- begin drop_code.py ---" in sent_prompt
                   and "hi from dropped code" in sent_prompt
                   and "--- end drop_code.py ---" in sent_prompt
                   and "--- begin paste_note.txt ---" in sent_prompt
                   and "pasted note content" in sent_prompt
                   and msg_text in sent_prompt, sent_prompt[:900])
                st_after = attach_state(tab)
                ck(base_key + "_composer_chips_clear_after_send",
                   len(st_after["items"]) == 0 and st_after["hidden"] is True, st_after)
                saved = saved_chips(tab)
                ck(base_key + "_sent_message_shows_two_saved_chips",
                   len(saved) == 2 and saved[0]["name"] == "drop_code.py" and saved[1]["name"] == "paste_note.txt"
                   and "bytes" in saved[0]["size"] and "bytes" in saved[1]["size"], saved)
                shot(tab + "-" + name + "-sent.png")

                # 7. Refresh: saved chips come back from history
                cdp.open(BASE + "/?qa=142h&r=" + str(int(time.time() * 1000) + 7) + "#" + tab)
                if tab == "chat":
                    ok_reload = wait_js("document.querySelectorAll('#chat-messages .msg-attach-row .attach-chip').length >= 2", 25)
                else:
                    wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function' && CW.inited === true", 25)
                    ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                    ok_reload = wait_js("CW.current && CW.current.id===" + json.dumps(proj_id)
                                        + " && document.querySelectorAll('#cw-chat-messages .msg-attach-row .attach-chip').length >= 2", 20)
                    if not ok_reload:
                        ev("cwLoadCodingChat(); 1")
                        ok_reload = wait_js("document.querySelectorAll('#cw-chat-messages .msg-attach-row .attach-chip').length >= 2", 15)
                time.sleep(0.4)
                saved_after = saved_chips(tab)
                ck(base_key + "_refresh_chips_return_from_history",
                   ok_reload and len(saved_after) >= 2
                   and any(c["name"] == "drop_code.py" for c in saved_after)
                   and any(c["name"] == "paste_note.txt" for c in saved_after), saved_after)

                # 8. Send an image and check the saved thumbnail chip and note after refresh
                if tab == "chat":
                    wait_js("document.getElementById('chat-form') && document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 4", 25)
                    time.sleep(0.6)
                    ev("startNewChat(); 1")
                    time.sleep(0.2)
                    set_select("chat-mode", "off")
                    set_select("chat-model", ep_value)
                    set_select("chat-tool", "none")
                else:
                    wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function' && CW.inited === true", 25)
                    ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                    wait_js("CW.current && CW.current.id===" + json.dumps(proj_id), 20)
                    ev("cwNewCodingChat(); 1")
                    time.sleep(0.25)
                    set_select("cw-chat-mode", "off")
                    set_select("cw-chat-model", ep_value)
                    set_select("cw-chat-tool", "none")
                    set_select("cw-chat-acceptance", "auto")
                set_files("#" + pre + "file-input", [png_path])
                ok_img_chip = wait_js("(function(){var s=document.getElementById(%s); return s && s.textContent.indexOf('pixel.png')>=0;})()" % json.dumps(pre + "attach-chips"), 15)
                with FakeModel.lock:
                    FakeModel.prompts.clear()
                img_text = "IMAGE_WALK_" + tab + "_" + name
                if tab == "chat":
                    ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
                       "i.dispatchEvent(new Event('input')); i.focus(); return 1;})()" % json.dumps(img_text))
                    press_key("Enter")
                    wait_js("!document.querySelector('#chat-messages .msg.assistant.streaming') && state.busy === false", 25)
                else:
                    ev("(function(){var i=document.getElementById('cw-chat-input'); i.value=%s;"
                       "i.dispatchEvent(new Event('input')); return 1;})()" % json.dumps(img_text))
                    click_sel("#cw-chat-send")
                    wait_js("CW.chatBusy === false && !document.getElementById('cw-chat-send').disabled", 25)
                time.sleep(0.5)
                img_prompt = last_user_prompt()
                img_saved = saved_chips(tab)
                box_pin = "#cw-chat-messages" if tab == "coding" else "#chat-messages"
                ck(base_key + "_image_send_prompt_and_saved_thumbnail",
                   ok_img_chip and "pixel.png" in img_prompt and "cannot read images yet" in img_prompt
                   and any(c["name"] == "pixel.png" and c["thumb"] for c in img_saved)
                   and wait_js("(function(){var rows=document.querySelectorAll(%s+' .msg.user .msg-attach-row');"
                               "if(!rows.length) return false; var im=rows[rows.length-1].querySelector('img.attach-thumb');"
                               "return !!im && im.complete && im.naturalWidth > 0;})()" % json.dumps(box_pin), 10),
                   {"prompt": img_prompt[:500], "saved": img_saved})
                cdp.open(BASE + "/?qa=142h&r=" + str(int(time.time() * 1000) + 11) + "#" + tab)
                if tab == "chat":
                    ok_img_reload = wait_js("(function(){var rows=document.querySelectorAll('#chat-messages .msg.user .msg-attach-row');"
                                            "if(!rows.length) return false; var r=rows[rows.length-1];"
                                            "var im=r.querySelector('img.attach-thumb'); var n=r.querySelector('.attach-notice');"
                                            "return !!im && !!n && n.textContent.indexOf('not read by the model yet')>=0;})()", 25)
                else:
                    wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function' && CW.inited === true", 25)
                    ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                    ok_img_reload = wait_js("(function(){var rows=document.querySelectorAll('#cw-chat-messages .msg.user .msg-attach-row');"
                                            "if(!rows.length) return false; var r=rows[rows.length-1];"
                                            "var im=r.querySelector('img.attach-thumb'); var n=r.querySelector('.attach-notice');"
                                            "return !!im && !!n && n.textContent.indexOf('not read by the model yet')>=0;})()", 20)
                    if not ok_img_reload:
                        ev("cwLoadCodingChat(); 1")
                        ok_img_reload = wait_js("(function(){var rows=document.querySelectorAll('#cw-chat-messages .msg.user .msg-attach-row');"
                                                "if(!rows.length) return false; var r=rows[rows.length-1];"
                                                "var im=r.querySelector('img.attach-thumb'); var n=r.querySelector('.attach-notice');"
                                                "return !!im && !!n && n.textContent.indexOf('not read by the model yet')>=0;})()", 15)
                ok_thumb = wait_js("(function(){var r=document.querySelector(%s+' .msg.user .msg-attach-row:last-child img.attach-thumb');"
                                   "return !!r && r.complete && r.naturalWidth > 0;})()" % json.dumps(box_pin), 10)
                ck(base_key + "_image_refresh_keeps_thumbnail_and_note", ok_img_reload and ok_thumb,
                   {"reload": ok_img_reload, "thumb": ok_thumb})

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
        print(out["traceback"], flush=True)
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
            if proj_id:
                api("POST", "/api/coding/projects/forget", {"id": proj_id})
        except Exception as e:
            out["cleanup_project_error"] = str(e)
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
