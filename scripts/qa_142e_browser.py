#!/usr/bin/env python3
"""Pass 142e live browser walk: Markdown replies, copy buttons, model search, Stop.

Drives the real running BubbaAI site (default http://127.0.0.1:8089) with a real
headless browser over the loopback debug port. No model load and no GPU work: the
chat and coding chat use a local fake chat-completions endpoint on this PC.

Checks both tabs at 1366x768 and 390x844:
  - a reply with heading, bold, italic, inline code, list, table, safe link,
    blocked javascript: link, raw HTML text, fenced code, diff block and a
    user@host:~$ command block;
  - safe rendering: no script or image injected, one https link in a new tab;
  - phone: no sideways page scroll, only the code block scrolls inside itself;
  - reply Copy (plain text, no Markdown markup) and per-code-block Copy, with
    the Copied state and a blocked-clipboard fallback;
  - a long slow stream: partial code fence stays a code block, no scroll jump,
    Stop is visible outside the closed More fold, Enter while busy names Stop;
  - model search boxes in Chat, Coding, Agents and Swap, plus context size
    beside models in the Agents and Swap pickers;
  - 0 console errors.

Writes logs/qa/pass142e/*.png and logs/pass142e-browser.json.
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
SHOTS = bp.LOGS / "qa" / "pass142e"
QA_IMG = bp.TEMP / f"_qa142e_browser_{os.getpid()}"
OUT = bp.LOGS / "pass142e-browser.json"
WIDTHS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
FAKE_MODEL = "qa-md-model"

RICH = """# Release notes

This is **bold** and *italic* and `inline code`.

- First item
- Second item

| Name | Value |
| --- | --- |
| Alpha | 1 |
| Beta | 2 |

Read [the docs](https://example.com/docs) and [unsafe](javascript:alert(1)).

Raw HTML stays text: <script>window.__xss=1;</script> and <img src=x onerror="window.__xss=2">.

```python
def add(a, b):
    return a + b
long_line = "abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnopqrstuvwxyz0123456789"
```

```diff
@@ -1,2 +1,2 @@
-old line
+new line
 keep line
```

```
user@host:~$ echo done
done
```
"""


def long_reply():
    lines = ["# Long stream", "", "Counting slowly.", "", "```python"]
    for i in range(60):
        lines.append('print("line %d")' % i)
    lines.append("```")
    lines.append("")
    lines.append("The end of the long reply.")
    return "\n".join(lines) + "\n"


LONG = long_reply()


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
        is_long = "STREAM_LONG" in last
        text = LONG if is_long else RICH
        if body.get("stream"):
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                step = 24
                delay = 0.045 if is_long else 0.004
                for i in range(0, len(text), step):
                    piece = text[i:i + step]
                    chunk = {"choices": [{"index": 0, "delta": {"content": piece}}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                    time.sleep(delay)
                usage = {"prompt_tokens": 20, "completion_tokens": 80, "total_tokens": 100}
                self.wfile.write(("data: " + json.dumps({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": usage}) + "\n\n").encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except Exception:
                pass
            return
        if is_long:
            # Blocking call used by coding chat: hold a few seconds so Stop is visible.
            for _ in range(30):
                time.sleep(0.1)
        self._json(200, {
            "id": "fake-142e", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 80, "total_tokens": 100}})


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
           "shots": [], "checks": {}, "widths": {}, "pick": {}, "console_errors": []}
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
            "name": "QA 142e fake", "base_url": f"http://127.0.0.1:{fake_port}/v1",
            "models": [FAKE_MODEL], "model_id": FAKE_MODEL, "tools": "no", "tools_manual": True})
        ev_id = (ep_res.get("endpoint") or {}).get("id")
        ck("fake_endpoint_added", bool(ev_id), ep_res)
        ep_value = f"endpoint:{ev_id}:{FAKE_MODEL}"

        model_path = pick_model_path()
        if model_path and model_path.is_file():
            try:
                loc = api("POST", "/api/model-sources/local", {
                    "path": str(model_path), "context": 8192, "tools": True, "name": "QA 142e local"})
                local_id = loc.get("added_id") or (loc.get("model") or {}).get("id")
            except Exception as e:
                out["local_add_error"] = f"{type(e).__name__}: {e}"
        if local_id:
            try:
                api("POST", "/api/context-limits/scan", {"key": "local:" + local_id})
            except Exception as e:
                out["local_scan_error"] = f"{type(e).__name__}: {e}"

        parent = ROOT / "tmp" / "qa142e-live"
        parent.mkdir(parents=True, exist_ok=True)
        proj_dir = parent / "qa142e-live"
        try:
            proj_res = api("POST", "/api/coding/projects/create", {"name": "qa142e-live", "parent": str(parent)})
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
                time.sleep(0.12)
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
            x = rect["x"] + rect["w"] / 2.0
            y = rect["y"] + rect["h"] / 2.0
            cdp._send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y,
                                                   "button": "left", "clickCount": 1})
            cdp._send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y,
                                                   "button": "left", "clickCount": 1})

        def key_press(key_name, code=None, vk=0, modifiers=0):
            code = code or key_name
            args = {"key": key_name, "code": code, "windowsVirtualKeyCode": vk,
                    "nativeVirtualKeyCode": vk, "modifiers": modifiers}
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyDown"}, **args))
            cdp._send("Input.dispatchKeyEvent", dict({"type": "keyUp"}, **args))

        def type_text(text):
            cdp._send("Input.insertText", {"text": text})

        def click_pick(sel_id):
            real_click("JSON.stringify((function(){var el=document.getElementById(%s);"
                       "el.scrollIntoView({block:'center'}); var r=el.getBoundingClientRect();"
                       "return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(sel_id + "-pick"))

        INSPECT = r"""JSON.stringify((function(sel){
          var msgs = [].slice.call(document.querySelectorAll(sel + ' .msg.assistant:not(.streaming) .msg-bubble.md'));
          var b = msgs[msgs.length - 1];
          if (!b) return {missing: true};
          var codes = [].slice.call(b.querySelectorAll('.md-code'));
          var table = b.querySelector('.md-table');
          var links = [].slice.call(b.querySelectorAll('a')).map(function(a){
            return {text: a.textContent, href: a.getAttribute('href'), target: a.target, rel: a.rel};});
          return {
            text: b.textContent,
            headings: b.querySelectorAll('h1,h2,h3,h4').length,
            strong: b.querySelectorAll('strong').length,
            em: b.querySelectorAll('em').length,
            inlineCode: [].slice.call(b.querySelectorAll('code.md-inline-code')).map(function(c){return c.textContent;}),
            listItems: b.querySelectorAll('ul.md-list li').length,
            tableCells: b.querySelectorAll('.md-table td').length,
            links: links,
            badNodes: b.querySelectorAll('script,img,iframe').length,
            xss: window.__xss || null,
            codes: codes.map(function(c){
              return {label: (c.querySelector('.md-code-lang') || {}).textContent || '',
                      text: c.querySelector('code').textContent,
                      copy: !!c.querySelector('.md-copy'), kind: c.className};}),
            replyCopies: b.closest('.msg').querySelectorAll('.reply-copy').length,
            pre: [].slice.call(b.querySelectorAll('.md-pre')).map(function(p){
              return {sw: p.scrollWidth, cw: p.clientWidth};}),
            tableW: table ? Math.round(table.getBoundingClientRect().width) : 0,
            bubbleW: Math.round(b.getBoundingClientRect().width),
            bubbleRight: Math.round(b.getBoundingClientRect().right),
            docSW: document.documentElement.scrollWidth, innerW: innerWidth
          };
        })"""

        def inspect(sel):
            return json.loads(ev(INSPECT + "(" + json.dumps(sel) + "))"))

        def set_select(sel_id, value):
            ev("(function(){var s=document.getElementById(%s); if(!s) return 0; s.value=%s; s.dispatchEvent(new Event('change')); return 1;})()"
               % (json.dumps(sel_id), json.dumps(value)))

        def chat_ready():
            cdp.open(BASE + "/?qa=142e#chat")
            return wait_js("document.getElementById('chat-form') && document.getElementById('chat-model') && document.getElementById('chat-model').options.length > 4", 25)

        def send_chat(text):
            ev("(function(){var i=document.getElementById('chat-input'); i.value=%s;"
               "i.dispatchEvent(new Event('input')); document.getElementById('chat-send').click(); return 1;})()" % json.dumps(text))

        def check_rich(prefix, sel, info):
            labels = [c["label"].lower() for c in info.get("codes", [])]
            safe_link = [l for l in info.get("links", []) if l.get("href") == "https://example.com/docs"]
            ck(prefix + "_headings_bold_italic_inline", info.get("headings", 0) >= 1 and info.get("strong", 0) >= 1
               and info.get("em", 0) >= 1 and "inline code" in (info.get("inlineCode") or []), info.get("inlineCode"))
            ck(prefix + "_list_and_table", info.get("listItems", 0) >= 2 and info.get("tableCells", 0) >= 4, info)
            ck(prefix + "_safe_link_new_tab_only", len(safe_link) == 1 and safe_link[0].get("target") == "_blank"
               and "noopener" in (safe_link[0].get("rel") or "") and "noreferrer" in (safe_link[0].get("rel") or "")
               and len(info.get("links", [])) == 1
               and not any((l.get("href") or "").lower().startswith("javascript:") for l in info.get("links", [])),
               info.get("links"))
            ck(prefix + "_no_script_or_img_injection", info.get("badNodes") == 0 and info.get("xss") is None
               and "<script>window.__xss=1;</script>" in (info.get("text") or ""),
               {"bad": info.get("badNodes"), "xss": info.get("xss")})
            ck(prefix + "_code_diff_command_labels", len(info.get("codes", [])) == 3
               and labels == ["python", "diff", "command"]
               and all(c.get("copy") for c in info.get("codes", [])),
               {"labels": labels})
            ck(prefix + "_code_texts", "def add(a, b):" in (info["codes"][0]["text"] if info.get("codes") else "")
               and "-old line" in (info["codes"][1]["text"] if len(info.get("codes", [])) > 1 else "")
               and "+new line" in (info["codes"][1]["text"] if len(info.get("codes", [])) > 1 else "")
               and "user@host:~$ echo done" in (info["codes"][2]["text"] if len(info.get("codes", [])) > 2 else ""),
               info.get("codes"))
            ck(prefix + "_reply_copy_button_one", info.get("replyCopies") == 1, info.get("replyCopies"))
            ck(prefix + "_no_sideways_page_scroll", info.get("docSW", 9999) <= info.get("innerW", 0) + 1,
               {"sw": info.get("docSW"), "iw": info.get("innerW")})
            pre = info.get("pre") or []
            ck(prefix + "_code_scrolls_inside_only", bool(pre) and pre[0]["sw"] > pre[0]["cw"]
               and all(p["sw"] >= p["cw"] for p in pre)
               and info.get("tableW", 0) <= info.get("bubbleW", 0) + 2
               and info.get("bubbleRight", 9999) <= info.get("innerW", 0) + 1, pre)

        def check_copies(prefix, sel):
            # capture clipboard write
            ev("(function(){window.__copied=[]; document.documentElement.style.scrollBehavior='auto'; document.querySelectorAll('.chat-messages,.cw-chat-messages').forEach(function(b){b.style.scrollBehavior='auto';}); if(navigator.clipboard){ navigator.clipboard.writeText=function(t){window.__copied.push(String(t)); return Promise.resolve();}; } return 1;})()")
            ev("(function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
               "var m=msgs[msgs.length-1]; var b=m.querySelector('.reply-copy'); b.scrollIntoView({block:'center'}); return 1;})()" % json.dumps(sel))
            time.sleep(0.2)
            real_click("JSON.stringify((function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                       "var m=msgs[msgs.length-1]; var r=m.querySelector('.reply-copy').getBoundingClientRect();"
                       "return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(sel))
            time.sleep(0.35)
            rep = json.loads(ev("JSON.stringify({copied: window.__copied||[], btn: (function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                                "var m=msgs[msgs.length-1]; return m.querySelector('.reply-copy').textContent;})()})" % json.dumps(sel)))
            text = (rep.get("copied") or [""])[0]
            ck(prefix + "_reply_copy_plain_no_markup",
               rep.get("btn") == "Copied" and "Release notes" in text and "Alpha | 1" in text
               and "def add(a, b):" in text and "-old line" in text and "user@host:~$ echo done" in text
               and "(link not allowed)" in text and "https://example.com/docs" in text
               and "javascript:" not in text
               and "**" not in text and "```" not in text and "](" not in text,
               {"btn": rep.get("btn"), "head": text[:180]})
            time.sleep(1.5)
            back = ev("(function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                      "var m=msgs[msgs.length-1]; return m.querySelector('.reply-copy').textContent;})()" % json.dumps(sel))
            ck(prefix + "_reply_copy_returns_to_normal", back == "Copy", back)
            # per code block copy: diff block (index 1)
            real_click("JSON.stringify((function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                       "var m=msgs[msgs.length-1]; var c=m.querySelectorAll('.md-code')[1].querySelector('.md-copy');"
                       "c.scrollIntoView({block:'center'}); var r=c.getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(sel))
            time.sleep(0.35)
            got = json.loads(ev("JSON.stringify({copied: window.__copied||[], btn: (function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                                "var m=msgs[msgs.length-1]; return m.querySelectorAll('.md-code')[1].querySelector('.md-copy').textContent;})()})" % json.dumps(sel)))
            block = (got.get("copied") or ["", ""])[1] if len(got.get("copied") or []) > 1 else ""
            ck(prefix + "_code_block_copy_only_that_block",
               got.get("btn") == "Copied" and block == "@@ -1,2 +1,2 @@\n-old line\n+new line\n keep line",
               {"btn": got.get("btn"), "block": block})
            # blocked clipboard API: fallback execCommand path, no console error
            ev("(function(){try{navigator.clipboard.writeText=function(){return Promise.reject(new Error('blocked'));};}catch(e){}"
               "window.__fallback=null; document.addEventListener('copy', function(){var a=document.activeElement;"
               "window.__fallback=(a && 'value' in a) ? a.value : String(window.getSelection());}); return 1;})()")
            real_click("JSON.stringify((function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                       "var m=msgs[msgs.length-1]; var c=m.querySelectorAll('.md-code')[0].querySelector('.md-copy');"
                       "c.scrollIntoView({block:'center'}); var r=c.getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})())" % json.dumps(sel))
            time.sleep(0.4)
            fb = json.loads(ev("JSON.stringify({fallback: window.__fallback, btn: (function(){var msgs=[].slice.call(document.querySelectorAll(%s+' .msg.assistant:not(.streaming)'));"
                               "var m=msgs[msgs.length-1]; return m.querySelectorAll('.md-code')[0].querySelector('.md-copy').textContent;})()})" % json.dumps(sel)))
            ck(prefix + "_blocked_clipboard_fallback_copied",
               fb.get("btn") == "Copied" and "def add(a, b):" in (fb.get("fallback") or ""), fb)

        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            ok = chat_ready()
            ck("chat_" + name + "_ready", ok)
            set_select("chat-mode", "off")
            set_select("chat-model", ep_value)
            set_select("chat-tool", "none")
            send_chat("SHOW_MARKDOWN")
            wait_js("document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming) .msg-bubble.md').length >= 1 && document.getElementById('chat-stop').hidden", 40)
            time.sleep(0.4)
            info = inspect("#chat-messages")
            out["widths"]["chat-" + name] = {"info": info, "shot": shot(f"chat-{name}-rich.png")}
            check_rich("chat_" + name, "#chat-messages", info)
            check_copies("chat_" + name, "#chat-messages")

            # long stream in Chat: partial fence, no scroll jump, Stop visible, Enter busy
            before = int(ev("document.querySelectorAll('#chat-messages .msg.user').length"))
            send_chat("STREAM_LONG please")
            wait_js("(function(){var m=document.querySelector('#chat-messages .msg.assistant.streaming'); return m && m.querySelector('.msg-bubble').textContent.indexOf('print(') >= 0;})()", 20)
            mid = json.loads(ev("JSON.stringify((function(){"
                "var m=document.querySelector('#chat-messages .msg.assistant.streaming'); if(!m) return {missing:true};"
                "var b=m.querySelector('.msg-bubble'); var stop=document.getElementById('chat-stop');"
                "var r=stop?stop.getBoundingClientRect():null;"
                "var st=getComputedStyle(stop);"
                "var inClosed=!!(stop && stop.closest('details:not([open])'));"
                "var box=document.getElementById('chat-messages'); box.style.scrollBehavior='auto'; box.scrollTop=0;"
                "return {text:b.textContent, mdCode:b.querySelectorAll('.md-code').length,"
                " stopVisible: !!r && r.width>1 && r.height>1 && !stop.hidden && st.display!=='none' && !inClosed,"
                " stopInDetails: !!(stop && stop.closest('details')), boxTop: box.scrollTop};})())"))
            time.sleep(0.55)
            top_now = ev("(function(){var b=document.getElementById('chat-messages'); b.style.scrollBehavior='auto'; return b.scrollTop;})()")
            ck("chat_" + name + "_stream_partial_fence_is_code_and_no_raw_ticks",
               not mid.get("missing") and mid.get("mdCode", 0) >= 1 and "```" not in (mid.get("text") or ""), mid)
            ck("chat_" + name + "_stream_no_scroll_jump_while_reading", mid.get("boxTop") == 0 and top_now == 0,
               {"before": mid.get("boxTop"), "after": top_now})
            ck("chat_" + name + "_stop_visible_outside_more_fold",
               mid.get("stopVisible") is True and mid.get("stopInDetails") is False, mid)
            before_enter = int(ev("document.querySelectorAll('#chat-messages .msg.user').length"))
            # Pass 142g: a normal busy Enter queues the message; the pass 142e
            # running message stays for the edit path where the queue cannot be used.
            ev("(function(){CHAT_EDIT={tab:'chat', input:document.getElementById('chat-input'), msg:null,"
               "prevDraft:'', chatId:state.chatId, messageId:'qa-edit', originalText:''};"
               "var i=document.getElementById('chat-input'); i.value='second while busy';"
               "i.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true, cancelable:true})); return 1;})()")
            time.sleep(0.2)
            toast = json.loads(ev("JSON.stringify({text:document.getElementById('toast').textContent, cls:document.getElementById('toast').className})"))
            ck("chat_" + name + "_enter_while_busy_names_stop",
               "reply is already running" in toast.get("text", "") and "Stop" in toast.get("text", "")
               and "show" in toast.get("cls", ""), toast)
            after_enter = int(ev("document.querySelectorAll('#chat-messages .msg.user').length"))
            ev("(function(){CHAT_EDIT=null; var i=document.getElementById('chat-input'); i.value=''; return 1;})()")
            ck("chat_" + name + "_enter_while_busy_adds_no_message", after_enter == before_enter, {"before": before_enter, "after": after_enter})
            shot(f"chat-{name}-streaming.png")
            real_click("JSON.stringify((function(){var r=document.getElementById('chat-stop').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})())")
            wait_js("!document.querySelector('#chat-messages .msg.assistant.streaming') && !!document.querySelector('#chat-messages .msg-stopped')", 20)
            stop_state = json.loads(ev("JSON.stringify((function(){"
                "var st=document.getElementById('chat-stop'); var msgs=[].slice.call(document.querySelectorAll('#chat-messages .msg.assistant:not(.streaming)'));"
                "var m=msgs[msgs.length-1];"
                "return {hidden:st.hidden, copyInStopped:!!(m && m.querySelector('.reply-copy')), stopped:!!document.querySelector('#chat-messages .msg-stopped')};})())"))
            ck("chat_" + name + "_stopped_reply_has_copy_and_stop_hides",
               stop_state.get("hidden") is True and stop_state.get("copyInStopped") is True
               and stop_state.get("stopped") is True, stop_state)
            out["widths"]["chat-" + name]["stream"] = mid
            time.sleep(0.2)

            # ---- Coding tab ----
            cdp.open(BASE + "/?qa=142e#coding")
            ready = wait_js("document.getElementById('cw-chat-form') && typeof cwLoadProjects === 'function'", 25)
            if proj_id:
                ev("cwLoadProjects(" + json.dumps(proj_id) + ")")
                wait_js("document.getElementById('cw-chat-input') && !document.getElementById('cw-chat-send').disabled", 20)
            set_select("cw-chat-mode", "off")
            set_select("cw-chat-model", ep_value)
            set_select("cw-chat-tool", "none")
            set_select("cw-chat-acceptance", "auto")
            time.sleep(0.3)
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value='SHOW_MARKDOWN';"
               "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()")
            wait_js("document.querySelectorAll('#cw-chat-messages .msg.assistant:not(.streaming) .msg-bubble.md').length >= 1 && document.getElementById('cw-chat-stop').hidden", 40)
            time.sleep(0.4)
            cinfo = inspect("#cw-chat-messages")
            out["widths"]["coding-" + name] = {"ready": ready, "info": cinfo, "shot": shot(f"coding-{name}-rich.png")}
            check_rich("coding_" + name, "#cw-chat-messages", cinfo)
            check_copies("coding_" + name, "#cw-chat-messages")

            # coding stop visible + Ctrl+Enter while busy
            ev("(function(){var i=document.getElementById('cw-chat-input'); i.value='STREAM_LONG please';"
               "i.dispatchEvent(new Event('input')); document.getElementById('cw-chat-send').click(); return 1;})()")
            time.sleep(0.7)
            cmid = json.loads(ev("JSON.stringify((function(){var stop=document.getElementById('cw-chat-stop');"
                "var r=stop?stop.getBoundingClientRect():null; var st=getComputedStyle(stop);"
                "var inClosed=!!(stop && stop.closest('details:not([open])'));"
                "return {visible: !!r && r.width>1 && r.height>1 && !stop.hidden && st.display!=='none' && !inClosed,"
                "inDetails: !!(stop && stop.closest('details'))};})())"))
            ck("coding_" + name + "_stop_visible_outside_more_fold",
               cmid.get("visible") is True and cmid.get("inDetails") is False, cmid)
            ev("(function(){CHAT_EDIT={tab:'coding', input:document.getElementById('cw-chat-input'), msg:null,"
               "prevDraft:'', chatId:CW.chatId, messageId:'qa-edit', originalText:''};"
               "var i=document.getElementById('cw-chat-input'); i.value='second while busy';"
               "i.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', ctrlKey:true, bubbles:true, cancelable:true})); return 1;})()")
            time.sleep(0.2)
            ctoast = json.loads(ev("JSON.stringify({text:document.getElementById('toast').textContent, cls:document.getElementById('toast').className})"))
            ev("(function(){CHAT_EDIT=null; var i=document.getElementById('cw-chat-input'); i.value=''; return 1;})()")
            ck("coding_" + name + "_busy_send_names_stop",
               "reply is already running" in ctoast.get("text", "") and "Stop" in ctoast.get("text", ""),
               ctoast)
            shot(f"coding-{name}-streaming.png")
            real_click("JSON.stringify((function(){var r=document.getElementById('cw-chat-stop').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})())")
            want_js = "document.getElementById('cw-chat-stop').hidden && !document.getElementById('cw-chat-send').disabled"
            wait_js(want_js, 20)
            time.sleep(0.2)
            out["widths"]["coding-" + name]["busy"] = cmid
            end_state = json.loads(ev("JSON.stringify({hidden:document.getElementById('cw-chat-stop').hidden, sendOff:document.getElementById('cw-chat-send').disabled})"))
            ck("coding_" + name + "_stop_ends_reply_and_hides",
               end_state.get("hidden") is True and end_state.get("sendOff") is False, end_state)
            time.sleep(0.2)

        # ---- Model search and context in all four pickers (on 1366 viewport) ----
        cdp._send("Emulation.setDeviceMetricsOverride", {"width": 1366, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        chat_ready()
        time.sleep(0.8)

        def pick_state(sel_id):
            return json.loads(ev("JSON.stringify((function(){var s=document.getElementById(%s); var t=document.getElementById(%s);"
                                 "var p=document.getElementById(%s); var l=document.getElementById(%s); var f=document.getElementById(%s);"
                                 "var rows=l?[].slice.call(l.querySelectorAll('.model-pick-option')):[];"
                                 "var empty=l?l.querySelector('.model-pick-empty'):null;"
                                 "return {open: !!(p && !p.hidden), expanded: t?t.getAttribute('aria-expanded'):null,"
                                 "focused: document.activeElement && document.activeElement.id,"
                                 "filterValue: f?f.value:null, triggerText: t?t.textContent:null,"
                                 "rowCount: rows.length, selectedCount: s?s.options.length:0,"
                                 "shown: rows.map(function(r){return {v:r.getAttribute('data-value'), t:r.textContent,"
                                 "active:r.classList.contains('is-active'), selected:r.getAttribute('aria-selected')};}),"
                                 "hasEmpty: !!(empty && empty.getBoundingClientRect().height > 0),"
                                 "empty: empty?empty.textContent:null, selectValue: s?s.value:null};})())"
                                 % tuple(json.dumps(x) for x in (sel_id, sel_id + '-pick', sel_id + '-panel',
                                                                 sel_id + '-list', sel_id + '-filter'))))

        def search_state(sel_id, query):
            return json.loads(ev("JSON.stringify((function(){var s=document.getElementById(%s);"
                                 "openModelPick(%s); var i=document.getElementById(%s); var before=s.value;"
                                 "i.value=%s; i.dispatchEvent(new Event('input'));"
                                 "var rows=[].slice.call(document.querySelectorAll('#'+%s+' .model-pick-option'));"
                                 "var shown=rows.map(function(r){return {v:r.getAttribute('data-value'), t:r.textContent};});"
                                 "var res={count:s.options.length, shown:shown, value:s.value, before:before};"
                                 "i.value=''; i.dispatchEvent(new Event('input'));"
                                 "closeModelPick(%s, false);"
                                 "res.afterCount=s.options.length; res.afterValue=s.value; return res;})())"
                                 % (json.dumps(sel_id), json.dumps(sel_id), json.dumps(sel_id + '-filter'),
                                    json.dumps(query), json.dumps(sel_id + '-list'), json.dumps(sel_id))))
        p = out["pick"]

        # ---- Inside-dropdown search: old separate fields must be gone ----
        p["old_search_inputs"] = json.loads(ev("JSON.stringify(['chat-model','cw-chat-model','agents-model','agents-new-model','swap-target'].map(function(id){return !!document.getElementById(id+'-search');}))"))
        p["inside_filters"] = json.loads(ev("JSON.stringify(['chat-model','cw-chat-model','agents-model','agents-new-model','swap-target'].map(function(id){var p=document.getElementById(id+'-panel'); var f=document.getElementById(id+'-filter'); return !!(p && f && p.querySelector('.model-pick-search')===f && document.getElementById(id+'-pick'));}))"))
        ck("inside_dropdown_search_all_pickers",
           p["old_search_inputs"] == [False, False, False, False, False]
           and p["inside_filters"] == [True, True, True, True, True], p)

        def _match(o, q):
            return q in (o.get("t") or "").lower() or q in (o.get("v") or "").lower()

        def _filtered_ok(st, q):
            before = st.get("before")
            shown = st.get("shown", [])
            return (bool(shown)
                    and all(_match(o, q) or o.get("v") == before for o in shown)
                    and any(_match(o, q) for o in shown)
                    and st.get("value") == before
                    and st.get("afterValue") == before)

        # ---- Real user flow in Chat: click, type, arrows, Enter, no match, clear, Escape ----
        ev("document.getElementById('chat-model-pick').scrollIntoView({block:'center'}); 1")
        time.sleep(0.2)
        form_before = json.loads(ev("JSON.stringify((function(){var r=document.getElementById('chat-form').getBoundingClientRect(); return {h:Math.round(r.height), top:Math.round(r.top)};})())"))
        orig_chat = ev("document.getElementById('chat-model').value")
        msg_before = ev("document.querySelectorAll('#chat-messages .msg').length")
        click_pick("chat-model")
        wait_js("!document.getElementById('chat-model-panel').hidden", 5)
        time.sleep(0.2)
        st_open = pick_state("chat-model")
        form_after = json.loads(ev("JSON.stringify((function(){var r=document.getElementById('chat-form').getBoundingClientRect(); return {h:Math.round(r.height), top:Math.round(r.top)};})())"))
        p["chat_open"] = st_open
        ck("chat_picker_no_layout_jump",
           form_before == form_after and st_open.get("open") is True,
           {"before": form_before, "after": form_after})
        ck("chat_picker_opens_with_cursor_in_filter",
           st_open.get("open") is True and st_open.get("expanded") == "true"
           and st_open.get("focused") == "chat-model-filter" and (st_open.get("rowCount") or 0) > 4
           and st_open.get("triggerText") == ev("document.getElementById('chat-model-pick').textContent"), st_open)
        type_text("bubba")
        time.sleep(0.2)
        st_typed = pick_state("chat-model")
        p["chat_typed"] = st_typed
        ck("chat_picker_typing_filters_immediately",
           st_typed.get("filterValue") == "bubba" and bool(st_typed.get("shown"))
           and all(_match(o, "bubba") for o in st_typed.get("shown", []))
           and len(st_typed.get("shown", [])) < (st_typed.get("selectedCount") or 0)
           and st_typed.get("selectValue") == orig_chat, st_typed)
        rows_now = st_typed.get("shown", [])
        if len(rows_now) >= 2:
            key_press("ArrowDown", "ArrowDown", 40)
            time.sleep(0.1)
            st_arrow = pick_state("chat-model")
            active_after_down = [o["v"] for o in st_arrow.get("shown", []) if o.get("active")]
            key_press("ArrowUp", "ArrowUp", 38)
            time.sleep(0.1)
            key_press("ArrowDown", "ArrowDown", 40)
            time.sleep(0.1)
            st_target = pick_state("chat-model")
        else:
            active_after_down = [rows_now[0]["v"]] if rows_now else []
            st_target = st_typed
        active_rows = [o["v"] for o in st_target.get("shown", []) if o.get("active")]
        target = active_rows[0] if active_rows else (rows_now[0]["v"] if rows_now else None)
        key_press("Enter", "Enter", 13)
        time.sleep(0.2)
        st_picked = pick_state("chat-model")
        msg_after = ev("document.querySelectorAll('#chat-messages .msg').length")
        p["chat_picked"] = {"target": target, "state": st_picked, "active_after_down": active_after_down}
        ck("chat_picker_arrows_enter_picks_without_loading",
           bool(active_after_down) and bool(st_target.get("shown"))
           and any(o.get("active") for o in st_target.get("shown", []))
           and st_picked.get("open") is False and st_picked.get("selectValue") == target
           and st_picked.get("expanded") == "false"
           and st_picked.get("focused") == "chat-model-pick"
           and msg_before == msg_after,
           {"target": target, "picked": st_picked, "down": active_after_down, "msgs": [msg_before, msg_after]})
        ev("(function(){var s=document.getElementById('chat-model'); s.value=%s; s.dispatchEvent(new Event('change')); return 1;})()" % json.dumps(orig_chat))
        time.sleep(0.1)
        click_pick("chat-model")
        wait_js("!document.getElementById('chat-model-panel').hidden", 5)
        type_text("zzzz-no-model")
        time.sleep(0.2)
        st_none = pick_state("chat-model")
        key_press("a", "KeyA", 65, modifiers=2)
        key_press("Backspace", "Backspace", 8)
        time.sleep(0.2)
        st_cleared = pick_state("chat-model")
        key_press("Escape", "Escape", 27)
        time.sleep(0.2)
        st_esc = pick_state("chat-model")
        p["chat_nomatch"] = {"none": st_none, "cleared": st_cleared, "escaped": st_esc}
        ck("chat_picker_no_match_and_clear",
           st_none.get("rowCount") == 0 and st_none.get("hasEmpty") is True
           and st_none.get("empty") == "No models match"
           and st_none.get("selectValue") == orig_chat
           and st_cleared.get("filterValue") == ""
           and st_cleared.get("rowCount") == st_cleared.get("selectedCount")
           and st_cleared.get("hasEmpty") is False,
           {"none": st_none, "cleared": st_cleared})
        ck("chat_picker_escape_closes_and_focus",
           st_esc.get("open") is False and st_esc.get("expanded") == "false"
           and st_esc.get("focused") == "chat-model-pick", st_esc)
        # reopen after a no-match close: full list must render before placement
        click_pick("chat-model")
        wait_js("!document.getElementById('chat-model-panel').hidden", 5)
        type_text("zzzz-no-model")
        time.sleep(0.15)
        key_press("Escape", "Escape", 27)
        time.sleep(0.15)
        click_pick("chat-model")
        wait_js("!document.getElementById('chat-model-panel').hidden", 5)
        time.sleep(0.15)
        st_reopen = pick_state("chat-model")
        reopen_rect = json.loads(ev("JSON.stringify((function(){var p=document.getElementById('chat-model-panel'); var r=p.getBoundingClientRect(); return {top:r.top,bottom:r.bottom,left:r.left,right:r.right,w:innerWidth,h:innerHeight};})())"))
        p["chat_reopen"] = {"state": st_reopen, "rect": reopen_rect}
        ck("chat_picker_reopen_after_no_match_fits_viewport",
           st_reopen.get("open") is True
           and st_reopen.get("rowCount") == st_reopen.get("selectedCount")
           and reopen_rect.get("top", -1) >= 0
           and reopen_rect.get("bottom", 9999) <= reopen_rect.get("h", 0) + 1
           and reopen_rect.get("left", -1) >= 0
           and reopen_rect.get("right", 9999) <= reopen_rect.get("w", 0) + 1,
           p["chat_reopen"])
        key_press("Escape", "Escape", 27)
        time.sleep(0.15)

        st = search_state("chat-model", "bubba-9b")
        p["chat"] = st
        ck("chat_model_search_filters_and_restores",
           _filtered_ok(st, "bubba-9b") and len(st.get("shown", [])) < 10, st)
        ctx_texts = json.loads(ev("JSON.stringify([].slice.call(document.getElementById('chat-model').options).map(function(o){return o.textContent;}))"))
        p["chat_ctx"] = [t for t in ctx_texts if "tokens" in t]
        ck("chat_picker_shows_context", any("max 149,897 tokens" in t for t in ctx_texts), p["chat_ctx"])
        p["reasoning_search"] = ev("!!document.getElementById('chat-reasoning-search') || !!document.querySelector('#chat-reasoning + .model-pick')")
        ck("reasoning_picker_has_no_search_box", p["reasoning_search"] is False, p["reasoning_search"])

        # ---- Real user flow in Coding ----
        cdp.open(BASE + "/?qa=142e#coding")
        wait_js("document.getElementById('cw-chat-form') && document.getElementById('cw-chat-model').options.length > 4", 25)
        time.sleep(0.6)
        orig_cw = ev("document.getElementById('cw-chat-model').value")
        click_pick("cw-chat-model")
        wait_js("!document.getElementById('cw-chat-model-panel').hidden", 5)
        time.sleep(0.2)
        cw_open = pick_state("cw-chat-model")
        type_text("bubba")
        time.sleep(0.2)
        cw_typed = pick_state("cw-chat-model")
        p["coding_open"] = cw_open
        p["coding_typed"] = cw_typed
        ck("coding_picker_typing_filters_immediately",
           cw_open.get("open") is True and cw_open.get("focused") == "cw-chat-model-filter"
           and cw_typed.get("filterValue") == "bubba" and bool(cw_typed.get("shown"))
           and all(_match(o, "bubba") for o in cw_typed.get("shown", []))
           and len(cw_typed.get("shown", [])) < (cw_typed.get("selectedCount") or 0)
           and cw_typed.get("selectValue") == orig_cw, {"open": cw_open, "typed": cw_typed})
        cw_rows = cw_typed.get("shown", [])
        if len(cw_rows) >= 2:
            key_press("ArrowDown", "ArrowDown", 40)
            time.sleep(0.1)
        cw_target_state = pick_state("cw-chat-model")
        cw_active = [o["v"] for o in cw_target_state.get("shown", []) if o.get("active")]
        cw_target = cw_active[0] if cw_active else (cw_rows[0]["v"] if cw_rows else None)
        key_press("Enter", "Enter", 13)
        time.sleep(0.2)
        cw_picked = pick_state("cw-chat-model")
        ck("coding_picker_arrows_enter_picks_without_loading",
           cw_picked.get("open") is False and cw_picked.get("selectValue") == cw_target
           and cw_picked.get("focused") == "cw-chat-model-pick",
           {"target": cw_target, "picked": cw_picked})
        ev("(function(){var s=document.getElementById('cw-chat-model'); s.value=%s; s.dispatchEvent(new Event('change')); return 1;})()" % json.dumps(orig_cw))
        time.sleep(0.1)
        click_pick("cw-chat-model")
        wait_js("!document.getElementById('cw-chat-model-panel').hidden", 5)
        type_text("zzzz-no-model")
        time.sleep(0.2)
        cw_none = pick_state("cw-chat-model")
        key_press("a", "KeyA", 65, modifiers=2)
        key_press("Backspace", "Backspace", 8)
        time.sleep(0.2)
        cw_cleared = pick_state("cw-chat-model")
        key_press("Escape", "Escape", 27)
        time.sleep(0.2)
        cw_esc = pick_state("cw-chat-model")
        ck("coding_picker_no_match_and_clear",
           cw_none.get("rowCount") == 0 and cw_none.get("empty") == "No models match"
           and cw_cleared.get("filterValue") == ""
           and cw_cleared.get("rowCount") == cw_cleared.get("selectedCount"),
           {"none": cw_none, "cleared": cw_cleared})
        ck("coding_picker_escape_closes_and_focus",
           cw_esc.get("open") is False and cw_esc.get("focused") == "cw-chat-model-pick", cw_esc)
        st = search_state("cw-chat-model", "bubba-9b")
        p["coding"] = st
        ck("coding_model_search_filters_and_restores",
           _filtered_ok(st, "bubba-9b"), st)
        cctx = json.loads(ev("JSON.stringify([].slice.call(document.getElementById('cw-chat-model').options).map(function(o){return o.textContent;}))"))
        ck("coding_picker_shows_context", any("max 149,897 tokens" in t for t in cctx), cctx[:6])

        cdp.open(BASE + "/?qa=142e#agents")
        wait_js("document.getElementById('agents-model') && document.getElementById('agents-new-model') && document.getElementById('agents-model').options.length > 1", 25)
        time.sleep(0.6)
        p["agents_model_inputs"] = json.loads(ev("JSON.stringify({pick: !!document.getElementById('agents-model-filter') && !!document.getElementById('agents-model-panel'), create: !!document.getElementById('agents-new-model-filter') && !!document.getElementById('agents-new-model-panel')})"))
        ck("agents_model_search_boxes_exist", p["agents_model_inputs"].get("pick") is True and p["agents_model_inputs"].get("create") is True, p["agents_model_inputs"])
        aopts = json.loads(ev("JSON.stringify([].slice.call(document.getElementById('agents-model').options).map(function(o){return o.textContent;}))"))
        p["agents_opts"] = aopts
        ck("agents_picker_shows_context", any("tokens" in t for t in aopts), aopts[:8])
        st = search_state("agents-model", "bubba-9b")
        p["agents"] = st
        ck("agents_model_search_filters_and_restores",
           _filtered_ok(st, "bubba-9b"), st)
        ev("openAgentCreate(true); 1")
        time.sleep(0.2)
        stn = search_state("agents-new-model", "bubba-9b")
        p["agents_new"] = stn
        ck("agents_new_model_search_filters_and_restores",
           _filtered_ok(stn, "bubba-9b"), stn)
        ev("openAgentCreate(false); 1")
        time.sleep(0.2)
        click_pick("agents-model")
        wait_js("!document.getElementById('agents-model-panel').hidden", 5)
        time.sleep(0.15)
        type_text("bubba")
        time.sleep(0.15)
        ag_typed = pick_state("agents-model")
        key_press("Escape", "Escape", 27)
        time.sleep(0.15)
        ag_esc = pick_state("agents-model")
        p["agents_real"] = {"typed": ag_typed, "escaped": ag_esc}
        ck("agents_picker_typing_escape_real",
           ag_typed.get("open") is True and ag_typed.get("focused") == "agents-model-filter"
           and ag_typed.get("filterValue") == "bubba" and bool(ag_typed.get("shown"))
           and all(_match(o, "bubba") for o in ag_typed.get("shown", []))
           and len(ag_typed.get("shown", [])) < (ag_typed.get("selectedCount") or 0)
           and ag_esc.get("open") is False and ag_esc.get("focused") == "agents-model-pick",
           p["agents_real"])

        cdp.open(BASE + "/?qa=142e#models")
        wait_js("typeof openSwapDialog === 'function' && document.getElementById('swap-target')", 25)
        time.sleep(0.6)
        ev("openSwapDialog('bubba-4b'); 1")
        wait_js("document.getElementById('swap-dialog') && document.getElementById('swap-dialog').open", 10)
        time.sleep(0.4)
        p["swap_search"] = ev("!!document.getElementById('swap-target-filter') && !!document.getElementById('swap-target-panel')")
        ck("swap_model_search_box_exists", p["swap_search"] is True)
        sopts = json.loads(ev("JSON.stringify([].slice.call(document.getElementById('swap-target').options).map(function(o){return o.textContent;}))"))
        p["swap_opts"] = sopts
        ck("swap_picker_shows_context", any("tokens" in t for t in sopts), sopts)
        shot("swap-search-1366.png")
        st = search_state("swap-target", "QA 142e")
        p["swap"] = st
        ck("swap_model_search_filters_and_restores",
           _filtered_ok(st, "qa 142e"), st)
        click_pick("swap-target")
        wait_js("!document.getElementById('swap-target-panel').hidden", 5)
        time.sleep(0.15)
        type_text("QA 142e")
        time.sleep(0.15)
        sw_typed = pick_state("swap-target")
        key_press("Escape", "Escape", 27)
        time.sleep(0.15)
        sw_esc = pick_state("swap-target")
        sw_dialog_open = ev("!!(document.getElementById('swap-dialog') && document.getElementById('swap-dialog').open)")
        p["swap_real"] = {"typed": sw_typed, "escaped": sw_esc, "dialog_open": sw_dialog_open}
        ck("swap_picker_typing_escape_in_dialog",
           sw_typed.get("open") is True and sw_typed.get("focused") == "swap-target-filter"
           and sw_typed.get("filterValue") == "QA 142e" and bool(sw_typed.get("shown"))
           and all(_match(o, "qa 142e") or o.get("v") == sw_typed.get("selectValue") for o in sw_typed.get("shown", []))
           and sw_esc.get("open") is False and sw_esc.get("focused") == "swap-target-pick"
           and sw_dialog_open is True,
           p["swap_real"])
        ev("(function(){var d=document.getElementById('swap-dialog'); if(d && d.open) d.close(); return 1;})()")

        # console errors from page hooks and CDP events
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
        # clean up the test endpoint, local model, project record and folder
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
    print(json.dumps({"ok": out["ok"], "passed": passed, "total": len(checks), "error": out.get("error"),
                      "console_errors": out.get("console_errors")}, ensure_ascii=False)[:1200])
    print("wrote", OUT)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
