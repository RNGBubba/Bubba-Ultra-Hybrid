#!/usr/bin/env python3
"""Pass 109: fake local debug-port browser used only by scripts/browser_service_test.py.

It speaks the small part of the DevTools protocol that browser_service.py uses:
  HTTP GET /json/list on the port given with --remote-debugging-port
  WebSocket upgrade on the same port, JSON messages:
    Page.enable, Runtime.enable
    Page.navigate {url} -> follows the page with urllib, sends Page.loadEventFired
    Runtime.evaluate {expression} -> answers the three small scripts that the
      service sends (read state, click, type) against a tiny in-memory DOM
    Page.captureScreenshot -> returns a tiny valid PNG
    Page.getNavigationHistory / Page.navigateToHistoryEntry
The page DOM is kept in memory: a link with text "Next" navigates to the link
target, a field named "q" stores typed text. It never touches the internet
except 127.0.0.1 pages that the test itself serves.
"""
import argparse
import base64
import hashlib
import json
import re
import socket
import struct
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urljoin, urlsplit

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class Page:
    def __init__(self, url="about:blank"):
        self.url = url
        self.title = ""
        self.text = ""
        self.links = []
        self.field = ""
        self.history = [{"id": 1, "url": url}]
        self.hindex = 0
        self.next_entry_id = 2
        self.log = []

    def navigate(self, url, keep_history=True):
        self.url = url
        self.log.append(("navigate", url))
        if url in ("about:blank", ""):
            self.title = ""
            self.text = ""
            self.links = []
            return
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "fake-cdp"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                final = resp.geturl() or url
            self.url = final
        except Exception:
            # A plain missing page still "loads" as an error page.
            self.title = "Error"
            self.text = "This page could not be loaded."
            self.links = []
            if keep_history:
                self._push(final if 'final' in dir() else url)
            return
        m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
        self.title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", body, flags=re.S | re.I)
        links = []
        for a, t in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, re.S | re.I):
            label = re.sub(r"<[^>]+>", "", t).strip()
            links.append({"href": urljoin(self.url, a), "text": label})
        self.links = links
        self.text = " ".join(re.sub(r"<[^>]+>", " ", text).split())
        if keep_history:
            self._push(self.url)

    def _push(self, url):
        if self.history and self.history[self.hindex]["url"] == url:
            return
        self.history = self.history[:self.hindex + 1]
        self.history.append({"id": self.next_entry_id, "url": url})
        self.next_entry_id += 1
        self.hindex = len(self.history) - 1
        self.log.append(("history", url))


def _ws_frame(opcode, payload=b""):
    header = bytearray([0x80 | opcode])
    n = len(payload)
    if n < 126:
        header.append(n)
    elif n < 65536:
        header.append(126)
        header += struct.pack(">H", n)
    else:
        header.append(127)
        header += struct.pack(">Q", n)
    return bytes(header) + payload


def _ws_read(sock, buf):
    def need(n):
        while len(buf) < n:
            chunk = sock.recv(65536)
            if not chunk:
                raise ConnectionError("closed")
            buf.extend(chunk)
        out = bytes(buf[:n])
        del buf[:n]
        return out
    b1, b2 = need(2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    n = b2 & 0x7F
    if n == 126:
        n = struct.unpack(">H", need(2))[0]
    elif n == 127:
        n = struct.unpack(">Q", need(8))[0]
    mask = need(4) if masked else b""
    payload = need(n) if n else b""
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload


class Fake:
    def __init__(self, port, page, logfile):
        self.port = port
        self.page = page
        self.logfile = logfile
        self.lock = threading.Lock()
        self.conns = []
        self.stop_flag = False
        self._after_load = False

    def log(self, msg):
        if not self.logfile:
            return
        try:
            with open(self.logfile, "a", encoding="utf-8") as f:
                f.write(json.dumps(msg, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def handle_http(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/json/list":
                    rows = [{"id": "FAKE1", "type": "page", "title": fake.page.title or "about:blank",
                             "url": fake.page.url,
                             "webSocketDebuggerUrl": f"ws://127.0.0.1:{fake.port}/devtools/page/FAKE1"}]
                    data = json.dumps(rows).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self.send_response(404)
                self.end_headers()

            def do_GET_ws(self):
                pass

        srv = HTTPServer(("127.0.0.1", self.port), H)
        # Handle websocket upgrades on the same socket by inspecting the request.
        def handle_one(req, addr):
            try:
                req.settimeout(30)
                raw = b""
                while b"\r\n\r\n" not in raw:
                    chunk = req.recv(4096)
                    if not chunk:
                        req.close()
                        return
                    raw += chunk
                head, rest = raw.split(b"\r\n\r\n", 1)
                lines = head.decode("latin-1", errors="replace").split("\r\n")
                first = lines[0]
                headers = {}
                for ln in lines[1:]:
                    if ":" in ln:
                        k, v = ln.split(":", 1)
                        headers[k.strip().lower()] = v.strip()
                if "upgrade" in headers.get("connection", "").lower() or "websocket" in headers.get("upgrade", "").lower():
                    key = headers.get("sec-websocket-key", "")
                    accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
                    req.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                                 "Connection: Upgrade\r\nSec-WebSocket-Accept: " + accept + "\r\n\r\n").encode())
                    with fake.lock:
                        fake.conns.append(req)
                    fake.serve_ws(req, bytearray(rest))
                    return
                if first.startswith("GET /json/list"):
                    data = json.dumps([{"id": "FAKE1", "type": "page", "title": fake.page.title or "about:blank",
                                        "url": fake.page.url,
                                        "webSocketDebuggerUrl": f"ws://127.0.0.1:{fake.port}/devtools/page/FAKE1"}]).encode()
                    req.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                                + str(len(data)).encode() + b"\r\n\r\n" + data)
                    req.close()
                    return
                req.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
                req.close()
            except Exception:
                try:
                    req.close()
                except Exception:
                    pass

        # Replace the HTTP server with a raw socket server on the same port.
        srv.server_close()
        ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        ls.bind(("127.0.0.1", self.port))
        ls.listen(8)
        while not self.stop_flag:
            try:
                ls.settimeout(0.4)
                conn, addr = ls.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=handle_one, args=(conn, addr), daemon=True).start()
        try:
            ls.close()
        except Exception:
            pass

    def serve_ws(self, sock, buf):
        try:
            while True:
                opcode, payload = _ws_read(sock, buf)
                if opcode == 0x8:
                    break
                if opcode == 0x9:
                    sock.sendall(_ws_frame(0xA, payload))
                    continue
                if opcode != 0x1:
                    continue
                try:
                    msg = json.loads(payload.decode("utf-8", errors="replace"))
                except Exception:
                    continue
                rid = msg.get("id")
                method = msg.get("method")
                params = msg.get("params") or {}
                with self.lock:
                    res = self.dispatch(method, params)
                    after = self._after_load
                    self._after_load = False
                if res is not None:
                    out = json.dumps({"id": rid, "result": res}).encode("utf-8")
                    sock.sendall(_ws_frame(0x1, out))
                if after:
                    ev = json.dumps({"method": "Page.loadEventFired", "params": {"timestamp": 1.0}}).encode("utf-8")
                    sock.sendall(_ws_frame(0x1, ev))
        except Exception:
            pass
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def emit(self, sock, method, params=None):
        # Events are queued on the page and sent through the next answer path.
        self._events.append({"method": method, "params": params or {}})

    def dispatch(self, method, params):
        p = self.page
        if method == "Page.enable":
            return {}
        if method == "Runtime.enable":
            return {}
        if method == "Page.navigate":
            url = params.get("url") or ""
            p.navigate(url)
            self._after_load = True
            self.log({"nav": url})
            return {"frameId": "F1", "loaderId": "L1"}
        if method == "Page.captureScreenshot":
            self.log({"shot": p.url})
            return {"data": base64.b64encode(TINY_PNG).decode()}
        if method == "Page.getNavigationHistory":
            return {"currentIndex": p.hindex, "entries": list(p.history)}
        if method == "Page.navigateToHistoryEntry":
            eid = params.get("entryId")
            for i, e in enumerate(p.history):
                if e["id"] == eid:
                    p.hindex = i
                    p.navigate(e["url"], keep_history=False)
                    self._after_load = True
                    self.log({"back": e["url"]})
                    return {}
            return {}
        if method == "Runtime.evaluate":
            expr = params.get("expression") or ""
            if "location.href" in expr and "document.body" in expr:
                data = {"url": p.url, "title": p.title, "text": p.text, "links": p.links}
                return {"result": {"type": "string", "value": json.dumps(data)}}
            if "el.click()" in expr:
                # Find which button was asked for: selector or text.
                sel_m = re.search(r"querySelector\((\"(?:[^\"\\]|\\.)*\")\)", expr)
                want_m = re.search(r"var want = (\"(?:[^\"\\]|\\.)*\")", expr)
                clicked = None
                if "querySelector(" in expr and sel_m:
                    try:
                        sel = json.loads(sel_m.group(1))
                    except Exception:
                        sel = ""
                    if sel in ("#next", "a#next", "a.next") and any(l["text"] == "Next" for l in p.links):
                        clicked = "Next"
                elif want_m:
                    try:
                        want = json.loads(want_m.group(1))
                    except Exception:
                        want = ""
                    for l in p.links:
                        if want and want.lower() in l["text"].lower():
                            clicked = l["text"]
                            p._target = l["href"]
                            break
                if clicked:
                    if clicked == "Next":
                        target = next((l["href"] for l in p.links if l["text"] == "Next"), None)
                        if target:
                            p._pending_next = target
                    p.log.append(("click", clicked))
                    self.log({"click": clicked})
                    nxt = getattr(p, "_pending_next", None)
                    if clicked == "Next" and nxt:
                        p._pending_next = None
                        p.navigate(nxt)
                        self._after_load = True
                    return {"result": {"type": "string", "value": json.dumps(
                        {"ok": True, "clicked": clicked, "tag": "a"})}}
                err = "no element matched selector" if "querySelector(" in expr else "no clickable element with text " + want
                return {"result": {"type": "string", "value": json.dumps({"ok": False, "error": err})}}
            if "el.value" in expr and "dispatchEvent" in expr:
                val_m = re.search(r"var value = (\"(?:[^\"\\]|\\.)*\")", expr)
                sel_m = re.search(r"var sel = (\"(?:[^\"\\]|\\.)*\")", expr)
                tgt_m = re.search(r"var want = (\"(?:[^\"\\]|\\.)*\")", expr)
                val = json.loads(val_m.group(1)) if val_m else ""
                sel = json.loads(sel_m.group(1)) if sel_m else ""
                tgt = json.loads(tgt_m.group(1)) if tgt_m else ""
                if sel == "#missing":
                    return {"result": {"type": "string", "value": json.dumps(
                        {"ok": False, "error": "no element matched selector #missing"})}}
                # The fake page has one field named "q".
                if sel in ("#q", "input[name=q]", "") and (not tgt or tgt.lower() in ("q", "search", "query")):
                    p.field = val
                    p.log.append(("type", val))
                    self.log({"type": val})
                    return {"result": {"type": "string", "value": json.dumps(
                        {"ok": True, "typed": val, "field": "q"})}}
                return {"result": {"type": "string", "value": json.dumps(
                    {"ok": False, "error": "no element matched selector " + (sel or tgt)})}}
            return {"result": {"type": "string", "value": "null"}}
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--remote-debugging-port", type=int, required=True)
    ap.add_argument("--user-data-dir", default="")
    ap.add_argument("--log-file", default="")
    ap.add_argument("--fail-start", action="store_true")
    ap.add_argument("--exit-after", type=float, default=0)
    args, _unknown = ap.parse_known_args()
    if args.fail_start:
        sys.stderr.write("fake browser refuses to start\n")
        return 3
    if args.exit_after:
        def stopper():
            time.sleep(args.exit_after)
            os_exit()
        threading.Thread(target=stopper, daemon=True).start()
    page = Page()
    fake = Fake(args.remote_debugging_port, page, args.log_file)
    fake._events = []
    fake.log({"pid": __import__("os").getpid(), "port": args.remote_debugging_port})
    try:
        fake.handle_http()
    except KeyboardInterrupt:
        pass
    return 0


def os_exit():
    import os
    os._exit(0)


if __name__ == "__main__":
    raise SystemExit(main())
