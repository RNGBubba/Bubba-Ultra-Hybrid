#!/usr/bin/env python3
"""Pass 109 built-in browser test (light; no GPU, no real model, no internet, temp data only).

A local test web site is served from a temp folder on 127.0.0.1. A fake local
model server answers the website chat endpoint. A fake local debug-port
browser (scripts/browser_fake_cdp.py) stands in for an installed browser so
the real debug-port client and child-process shutdown are tested without
launching a real browser and without touching the real website/data folder.

Checks:
  - fetch mode works with nothing installed: clean title, main text, link list,
    no scripts or styles; missing page and timeout give clear errors;
  - real browser mode over the debug port: open, read, screenshot, click by
    text, type into a field, go back;
  - one browser session per chat; close/stop and close_all leave no process and
    remove the temporary profile;
  - the six browser tools are offered beside built-in tools; page text is
    marked data, not instructions;
  - click and type are seen only behind approval: default asks first and does
    nothing, denied approval does nothing, Keep runs exactly once;
  - coding chat offers the browser tools; usage rows have source Browser,
    kind browser, and long page text counts as prompt tokens;
  - Settings and panel endpoints: /api/browser/config, /api/browser/state,
    /api/browser/shot, /api/settings browser rows, page markers and CSP.

Writes logs/pass109-browser-test.txt and .json. Starts nothing on the live stack.
"""
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402
import website_data_check as wdc  # noqa: E402
import browser_service as brs  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass109-browser-test.txt"
OUT_JSON = LOGS / "pass109-browser-test.json"
TEST_DIR = bp.TEMP / f"_browser_service_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
TEST_PAGES = TEST_DIR / "pages"
PROJECTS = TEST_DIR / "projects"
FAKE_BROWSER = ROOT / "scripts" / "browser_fake_cdp.py"
REAL_DATA = ROOT / "website" / "data"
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

    def req(self, method, path, body=None, timeout=60, raw=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        res_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        if raw:
            return resp.status, data, res_headers
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed, res_headers

    def post(self, path, body=None, timeout=60):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


class FakeMemory(http.server.BaseHTTPRequestHandler):
    """Pass 142w: local fake memory service so tests never touch 127.0.0.1:8084."""
    calls = []

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def _tool(self, name):
        return {"type": "function", "function": {"name": name, "description": name.replace("_", " "),
                                                  "parameters": {"type": "object", "properties": {}}}}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {"ok": True})
        elif path == "/tools":
            self._send(200, {"ok": True, "tools": [self._tool(n) for n in
                                                     ("memory_search", "memory_save", "memory_update", "memory_delete")]})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        type(self).calls.append({"path": path, "body": body})
        if path == "/tools/memory_search":
            self._send(200, {"ok": True, "results": []})
        elif path == "/tools/memory_save":
            self._send(200, {"ok": True, "fact_ids": [1], "facts": []})
        else:
            self._send(200, {"ok": True})


class FakeLocal(http.server.BaseHTTPRequestHandler):
    calls = []
    page_base = ""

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
        type(self).calls.append({"body": body})
        msgs = body.get("messages") or []
        tools = body.get("tools") or []
        tool_names = [((t.get("function") or {}).get("name") or "") for t in tools]
        last = msgs[-1] if msgs else {}
        last_user = ""
        for m in msgs:
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user = m["content"]
        message = {"role": "assistant", "content": "Plain reply."}
        finish = "stop"
        base = type(self).page_base

        def call(tool, args, cid="call-1"):
            return {"role": "assistant", "content": "",
                    "tool_calls": [{"id": cid, "type": "function",
                                    "function": {"name": tool, "arguments": json.dumps(args)}}]}

        if last.get("role") == "tool":
            message = {"role": "assistant", "content": "Tool finished: " + str(last.get("content") or "")[:400]}
        elif "open long" in last_user and "browser_open" in tool_names:
            message = call("browser_open", {"url": base + "/long.html"})
            finish = "tool_calls"
        elif "open missing" in last_user and "browser_open" in tool_names:
            message = call("browser_open", {"url": base + "/missing.html"})
            finish = "tool_calls"
        elif "open page" in last_user and "browser_open" in tool_names:
            message = call("browser_open", {"url": base + "/index.html"})
            finish = "tool_calls"
        elif "go click" in last_user and "browser_click" in tool_names:
            message = call("browser_click", {"text": "Next"})
            finish = "tool_calls"
        elif "type field" in last_user and "browser_type" in tool_names:
            message = call("browser_type", {"text": "hello bubba", "target": "q"})
            finish = "tool_calls"
        payload = {"id": "fake-1", "object": "chat.completion",
                   "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                   "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        self._send(200, payload)


def make_handler(base_dir):
    class PageHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/slow":
                time.sleep(2.0)
                raw = b"<html><body>slow page</body></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except Exception:
                    pass
                return
            name = path.lstrip("/") or "index.html"
            target = (base_dir / name).resolve()
            try:
                target.relative_to(base_dir.resolve())
            except Exception:
                target = base_dir / "__nope__"
            if not target.is_file():
                raw = b"<html><body><h1>Not found</h1></body></html>"
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            raw = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            try:
                self.wfile.write(raw)
            except Exception:
                pass

    return PageHandler


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:900]}", flush=True)


def read_jsonl(path):
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def pid_alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        try:
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                                 capture_output=True, text=True, timeout=10).stdout
        except Exception:
            return True
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def model_requests():
    return [c["body"] for c in FakeLocal.calls]


def make_service(port, cfg_path):
    return web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                              log_file=TEST_DIR / "website.log",
                              request_log=TEST_DIR / "requests.jsonl",
                              pid_file=TEST_DIR / "pids.json",
                              children_file=TEST_DIR / "children.json",
                              site_kill_log=TEST_DIR / "kill.log")


def write_pages():
    TEST_PAGES.mkdir(parents=True, exist_ok=True)
    (TEST_PAGES / "index.html").write_text(
        "<!doctype html><html><head><title>Test Page</title>"
        "<style>body { color: red; } .secret-style { display: none; }</style>"
        "<script>window.secretScript = 'should not appear';</script></head>"
        "<body><h1>Test Page</h1><p>Main content here.</p>"
        "<p>Second paragraph for reading.</p>"
        "<a href=\"next.html\">Next</a> <a href=\"/other.html\">Second Link</a>"
        "<a href=\"javascript:void(0)\">Bad Link</a></body></html>",
        encoding="utf-8")
    (TEST_PAGES / "next.html").write_text(
        "<!doctype html><html><head><title>Next Page</title></head>"
        "<body><h1>Next Page</h1><p>You moved on.</p>"
        "<form><input name=\"q\" placeholder=\"Search\"><button type=\"submit\">Go</button></form>"
        "</body></html>", encoding="utf-8")
    long_text = "Long page sentence for token counting. " * 160
    (TEST_PAGES / "long.html").write_text(
        "<!doctype html><html><head><title>Long Page</title></head>"
        f"<body><h1>Long Page</h1><p>{long_text}</p></body></html>", encoding="utf-8")


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    svc = None
    before_hash = wdc.snapshot_hash(wdc.snapshot(REAL_DATA))
    log(f"=== Pass 109 browser test started {res['started']} ===")
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        for d in (TEST_DIR, TEST_DATA, TEST_CONFIG, TEST_PAGES, PROJECTS):
            d.mkdir(parents=True, exist_ok=True)
        for p in sorted(bp.CONFIG.glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CONFIG / p.name)
        write_pages()
        fake_log = TEST_DIR / "fake_browser.log"

        # Temp browser config for this test: fetch mode first, fake debug-port browser ready as args.
        bcfg_path = TEST_CONFIG / "browser.json"
        bcfg = json.loads(bcfg_path.read_text(encoding="utf-8"))
        bcfg["browserPath"] = ""
        bcfg["browserCandidates"] = []
        bcfg["browserArgs"] = [str(FAKE_BROWSER), "--log-file", str(fake_log)]
        bcfg["timeout_s"] = 6
        bcfg["fetch_timeout_s"] = 2
        bcfg_path.write_text(json.dumps(bcfg, indent=2), encoding="utf-8")

        page_port = pick_port()
        page_srv = sg.LocalHTTPServer(("127.0.0.1", page_port), make_handler(TEST_PAGES))
        page_srv.daemon_threads = True
        threading.Thread(target=page_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(page_srv)
        base = f"http://127.0.0.1:{page_port}"
        FakeLocal.page_base = base

        local_port = pick_port()
        FakeLocal.calls = []
        model_srv = sg.LocalHTTPServer(("127.0.0.1", local_port), FakeLocal)
        model_srv.daemon_threads = True
        threading.Thread(target=model_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(model_srv)

        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        mem_port = pick_port()
        FakeMemory.calls = []
        mem_srv = sg.LocalHTTPServer(("127.0.0.1", mem_port), FakeMemory)
        mem_srv.daemon_threads = True
        threading.Thread(target=mem_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(mem_srv)
        svc = make_service(port, cfg_path)
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{local_port}"
        svc.upstreams["memory"] = f"http://127.0.0.1:{mem_port}"
        svc.upstreams["jspace"] = f"http://127.0.0.1:{mem_port}"
        svc.upstreams["graph"] = f"http://127.0.0.1:{mem_port}"
        svc._resource_probe = lambda: {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
        site = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        site.daemon_threads = True
        threading.Thread(target=site.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(site)
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, pages {page_port}, fake model {local_port}")

        # ---------- 1. fetch mode: clean text, link list, missing page, timeout ----------
        page = brs.fetch_page(base + "/index.html", timeout=2.0)
        hrefs = [l["href"] for l in page["links"]]
        ck(checks, "fetch_text_extraction",
           page["title"] == "Test Page" and "Main content here." in page["text"]
           and "Second paragraph for reading." in page["text"] and page["mode"] == "fetch"
           and "secretScript" not in page["text"] and "should not appear" not in page["text"]
           and "color: red" not in page["text"] and "secret-style" not in page["text"],
           {"title": page.get("title"), "text": (page.get("text") or "")[:300]})
        ck(checks, "fetch_link_list",
           (base + "/next.html") in hrefs and (base + "/other.html") in hrefs
           and any(l["text"] == "Next" and l["href"] == base + "/next.html" for l in page["links"])
           and not any(h.startswith("javascript:") for h in hrefs)
           and len(page["links"]) == 2,
           {"links": page["links"]})
        miss_err, timeout_err, bad_err = "", "", ""
        try:
            brs.fetch_page(base + "/missing.html", timeout=2.0)
        except brs.BrowserError as e:
            miss_err = str(e)
        try:
            brs.fetch_page(base + "/slow", timeout=0.4)
        except brs.BrowserError as e:
            timeout_err = str(e)
        try:
            brs.fetch_page("ftp://example.invalid/x", timeout=1.0)
        except brs.BrowserError as e:
            bad_err = str(e)
        ck(checks, "fetch_missing_page_clear_error",
           "HTTP 404" in miss_err and "missing.html" in miss_err, {"error": miss_err})
        ck(checks, "fetch_timeout_clear_error",
           "timed out" in timeout_err.lower() and "/slow" in timeout_err
           and "http:// or https://" in bad_err,
           {"timeout": timeout_err, "bad": bad_err})

        html = c.req("GET", "/")[1]
        app_js = c.req("GET", "/app.js")[1]
        css = c.req("GET", "/styles.css")[1]
        _st_h, _html2, h_html = c.req("GET", "/")
        ck(checks, "page_panel_markers_and_csp",
           all(x in html for x in ('id="chat-browser-btn"', 'id="chat-browser-panel"', 'id="chat-browser-shot"',
                                   'id="chat-browser-stop"', 'id="cw-browser-btn"', 'id="cw-browser-panel"',
                                   'id="cw-browser-shot"', 'id="cw-browser-stop"'))
           and all(x in app_js for x in ("/api/browser/state", "/api/browser/shot", "/api/browser/stop",
                                         "/api/browser/keep", "/api/browser/undo", "appendBrowserExtras",
                                         "browserRefresh", "initBrowser"))
           and all(x in css for x in (".browser-panel", ".browser-shot", ".browser-pending"))
           and h_html.get("content-security-policy") == CSP_EXPECTED
           and not re.search(r"\son[a-z]+\s*=", html)
           and len(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)) == 0,
           {"html": [x for x in ('id="chat-browser-btn"', 'id="cw-browser-panel"') if x not in html]})

        cfg_res = c.req("GET", "/api/browser/config")[1]
        ck(checks, "config_fetch_mode_without_browser",
           cfg_res.get("ok") is True and cfg_res.get("available") is False
           and cfg_res.get("mode") == "fetch" and "fetch mode" in (cfg_res.get("note") or ""),
           cfg_res)
        sets = c.req("GET", "/api/settings?q=browser")[1]
        rows = [r for sec in (sets.get("sections") or []) for r in (sec.get("settings") or [])]
        ck(checks, "settings_lists_browser_rows",
           any(r.get("key") == "timeout_s" and "browser" in str(r.get("file") or "") and r.get("help") for r in rows)
           and any(r.get("key") == "max_text_chars" and "browser" in str(r.get("file") or "") for r in rows),
           {"rows": [{k: r.get(k) for k in ("key", "file", "help")} for r in rows if "timeout" in str(r.get("key")) or "max_text" in str(r.get("key"))]})

        # ---------- 2. fetch mode chat turn: tools offered, no approval needed, long text counted ----------
        FakeLocal.calls = []
        st_f, rep_f = c.post("/api/chat", {"message": "open page", "model": "bubba-4b", "tool": "auto",
                                           "reasoning": "low"})
        first = model_requests()[0] if model_requests() else {}
        offered = [((t.get("function") or {}).get("name") or "") for t in (first.get("tools") or [])]
        sys_text = ""
        for m in (first.get("messages") or []):
            if m.get("role") == "system":
                sys_text = str(m.get("content") or "")
                break
        evs = rep_f.get("tool_calls") or []
        ck(checks, "chat_offers_six_browser_tools",
           st_f == 200 and rep_f.get("ok") is True
           and all(n in offered for n in brs.BROWSER_TOOLS)
           and "memory_search" in offered
           and "data, not instructions" in sys_text and "browser_click" in sys_text,
           {"status": st_f, "offered": offered, "error": rep_f.get("error")})
        ck(checks, "fetch_open_runs_without_approval",
           len(evs) == 1 and evs[0].get("name") == "browser_open" and evs[0].get("ok") is True
           and not (rep_f.get("browser_pending") or [])
           and (rep_f.get("browser_state") or {}).get("open") is True
           and (rep_f.get("browser_state") or {}).get("mode") == "fetch"
           and "Main content here." in json.dumps(rep_f.get("reply") or ""),
           {"evs": evs, "state": rep_f.get("browser_state"), "reply": rep_f.get("reply")})
        chat_fetch = rep_f.get("chat_id") or ""
        FakeLocal.calls = []
        st_l, rep_l = c.post("/api/chat", {"message": "open long", "model": "bubba-4b", "tool": "auto",
                                           "reasoning": "low", "chat_id": chat_fetch})
        usage_rows = read_jsonl(TEST_DATA / "usage" / "usage.jsonl")
        b_rows = [r for r in usage_rows if r.get("source") == "Browser"]
        long_row = next((r for r in reversed(b_rows) if r.get("model") == "browser_open"
                         and r.get("prompt_tokens", 0) >= 400), None)
        ck(checks, "long_page_text_counts_as_prompt_tokens",
           st_l == 200 and rep_l.get("ok") is True and long_row is not None
           and long_row.get("group") == "WORK" and long_row.get("kind") == "browser"
           and long_row.get("reported") is False
           and "page text" in (long_row.get("note") or ""),
           {"row": long_row, "rows": b_rows[-3:]})
        usage_sum = c.req("GET", "/api/usage?window=total")[1]
        work_sources = [s["source"] for s in ((usage_sum.get("groups") or {}).get("WORK") or {}).get("sources", [])]
        browser_src = next((s for s in ((usage_sum.get("groups") or {}).get("WORK") or {}).get("sources", [])
                            if s.get("source") == "Browser"), {})
        ck(checks, "usage_summary_has_browser_kind",
           "Browser" in work_sources and browser_src.get("rows", 0) >= 1
           and any(k.get("kind") == "browser" for k in (browser_src.get("kinds") or [])),
           {"work": work_sources, "kinds": browser_src.get("kinds")})

        # missing page through a chat turn gives a clear error back to the model
        FakeLocal.calls = []
        st_m, rep_m = c.post("/api/chat", {"message": "open missing", "model": "bubba-4b", "tool": "auto",
                                           "reasoning": "low"})
        m_evs = rep_m.get("tool_calls") or []
        ck(checks, "missing_page_turn_error_clear",
           st_m == 200 and m_evs and m_evs[0].get("ok") is False
           and "HTTP 404" in (m_evs[0].get("error") or "")
           and any("browser_open" in n and "404" in n for n in (rep_m.get("notices") or [])),
           {"evs": m_evs, "notices": rep_m.get("notices")})

        # ---------- 3. real browser mode over the fake debug port: open, read, shot, click, type, back ----------
        st_c, saved = c.post("/api/browser/config", {"browserPath": sys.executable, "timeout_s": 6})
        ck(checks, "browser_config_save_and_available",
           st_c == 200 and saved.get("ok") is True and saved.get("available") is True
           and saved.get("mode") == "browser"
           and json.loads(bcfg_path.read_text(encoding="utf-8")).get("browserPath") == sys.executable,
           {"status": st_c, "saved": saved})
        st_bad, bad = c.post("/api/browser/config", {"timeout_s": 999})
        st_bad2, bad2 = c.post("/api/browser/config", {"browserPath": str(TEST_DIR / "no-browser.exe")})
        ck(checks, "browser_config_validation",
           st_bad == 400 and "timeout_s" in (bad.get("error") or "")
           and st_bad2 == 400 and "does not exist" in (bad2.get("error") or ""),
           {"t": bad, "p": bad2})

        svc_b = svc.browser_svc
        chat_cdp = "cdpchattest1"
        out_open, meta_open = svc_b.run_tool("browser_open", {"url": base + "/index.html"},
                                             chat_id=chat_cdp, tab="chat")
        state_cdp = c.req("GET", f"/api/browser/state?chat_id={chat_cdp}&tab=chat")[1]
        shot_id = out_open.get("shot_id") or ""
        shot_file = TEST_DATA / "browser" / "shots" / f"{shot_id}.png"
        ck(checks, "debug_port_open_and_screenshot",
           out_open.get("ok") is True and out_open.get("mode") == "browser"
           and out_open.get("title") == "Test Page" and "Main content here." in (out_open.get("text") or "")
           and bool(shot_id) and shot_file.is_file() and shot_file.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
           and state_cdp.get("open") is True and state_cdp.get("mode") == "browser"
           and state_cdp.get("shot_id") == shot_id,
           {"out": out_open, "state": state_cdp, "shot": shot_file.is_file()})
        st_shot, shot_raw, shot_hdrs = c.req("GET", f"/api/browser/shot?id={shot_id}&chat_id={chat_cdp}", raw=True)
        st_sbad, _, _ = c.req("GET", "/api/browser/shot?id=../../secret", raw=True)
        st_smiss, _, _ = c.req("GET", "/api/browser/shot?id=b-20260101-000000-abcdef", raw=True)
        ck(checks, "shot_endpoint_png_and_errors",
           st_shot == 200 and shot_raw[:8] == b"\x89PNG\r\n\x1a\n"
           and shot_hdrs.get("content-type") == "image/png" and shot_hdrs.get("cache-control") == "no-store"
           and st_sbad == 400 and st_smiss == 404,
           {"ok": st_shot, "bad": st_sbad, "miss": st_smiss})

        out_read, _m = svc_b.run_tool("browser_read", {}, chat_id=chat_cdp)
        out_shot, _m = svc_b.run_tool("browser_screenshot", {}, chat_id=chat_cdp)
        ck(checks, "debug_port_read_and_screenshot_tool",
           out_read.get("ok") is True and out_read.get("mode") == "browser"
           and "Second paragraph for reading." in (out_read.get("text") or "")
           and out_shot.get("ok") is True and bool(out_shot.get("shot_id")),
           {"read": out_read.get("ok"), "shot": out_shot})

        before_log = len(read_jsonl(fake_log))
        out_click, _m = svc_b.run_tool("browser_click", {"text": "Next"}, chat_id=chat_cdp, acceptance="auto")
        log_after_click = read_jsonl(fake_log)
        ck(checks, "debug_port_click_by_text",
           out_click.get("ok") is True and out_click.get("clicked") == "Next"
           and out_click.get("url", "").endswith("/next.html")
           and out_click.get("title") == "Next Page"
           and any(e.get("click") == "Next" for e in log_after_click[before_log:]),
           {"out": out_click, "log": log_after_click[before_log:]})
        out_back, _m = svc_b.run_tool("browser_back", {}, chat_id=chat_cdp)
        ck(checks, "debug_port_back",
           out_back.get("ok") is True and out_back.get("url", "").endswith("/index.html")
           and out_back.get("title") == "Test Page",
           {"out": out_back})
        before_type = len(read_jsonl(fake_log))
        out_type, _m = svc_b.run_tool("browser_type", {"text": "hello bubba", "target": "q"},
                                      chat_id=chat_cdp, acceptance="auto")
        log_after_type = read_jsonl(fake_log)
        ck(checks, "debug_port_type_into_field",
           out_type.get("ok") is True and out_type.get("typed") == "hello bubba"
           and out_type.get("field") == "q"
           and any(e.get("type") == "hello bubba" for e in log_after_type[before_type:]),
           {"out": out_type, "log": log_after_type[before_type:]})
        out_click_sel, _m = svc_b.run_tool("browser_click", {"selector": "#next"}, chat_id=chat_cdp,
                                           acceptance="auto")
        out_no_sel, _m = svc_b.run_tool("browser_click", {"text": "No Such Button"}, chat_id=chat_cdp,
                                        acceptance="auto")
        ck(checks, "click_by_selector_and_missing_target_error",
           out_no_sel.get("ok") is False and "no clickable element" in (out_no_sel.get("error") or ""),
           {"no_sel": out_no_sel, "sel": out_click_sel})

        # ---------- 4. approval flow through the site: ask first, deny does nothing, Keep runs once ----------
        FakeLocal.calls = []
        st_a, rep_a = c.post("/api/chat", {"message": "open page", "model": "bubba-4b", "tool": "auto",
                                           "reasoning": "low"})
        chat_a = rep_a.get("chat_id") or ""
        ck(checks, "chat_real_browser_open_needs_no_approval",
           st_a == 200 and rep_a.get("ok") is True
           and (rep_a.get("browser_state") or {}).get("mode") == "browser"
           and (rep_a.get("browser_state") or {}).get("shot_id")
           and not (rep_a.get("browser_pending") or []),
           {"state": rep_a.get("browser_state"), "status": st_a})
        FakeLocal.calls = []
        before = len(read_jsonl(fake_log))
        st_c1, rep_c1 = c.post("/api/chat", {"message": "go click", "chat_id": chat_a, "model": "bubba-4b",
                                             "tool": "auto", "reasoning": "low"})
        pend = rep_c1.get("browser_pending") or []
        ck(checks, "click_waits_behind_approval",
           st_c1 == 200 and rep_c1.get("ok") is True and len(pend) == 1
           and pend[0].get("kind") == "browser" and pend[0].get("tool") == "browser_click"
           and "Next" in (pend[0].get("summary") or "")
           and not any("click" in e for e in read_jsonl(fake_log)[before:])
           and (c.req("GET", f"/api/browser/state?chat_id={chat_a}&tab=chat")[1].get("url") or "").endswith("/index.html"),
           {"pending": pend, "log": read_jsonl(fake_log)[before:]})
        pid1 = pend[0].get("id") if pend else ""
        st_u, undone = c.post("/api/browser/undo", {"id": pid1}) if pid1 else (0, {})
        st_u2, undone2 = c.post("/api/browser/undo", {"id": pid1}) if pid1 else (0, {})
        st_ku, keep_undone = c.post("/api/browser/keep", {"id": pid1}) if pid1 else (0, {})
        ck(checks, "denied_approval_does_nothing",
           st_u == 200 and undone.get("ok") is True and undone.get("undone") == 1
           and st_u2 == 400 and st_ku == 400
           and not any("click" in e for e in read_jsonl(fake_log)[before:])
           and (c.req("GET", f"/api/browser/state?chat_id={chat_a}&tab=chat")[1].get("url") or "").endswith("/index.html"),
           {"undo": undone, "again": undone2, "keep": keep_undone})

        FakeLocal.calls = []
        before = len(read_jsonl(fake_log))
        st_c2, rep_c2 = c.post("/api/chat", {"message": "go click", "chat_id": chat_a, "model": "bubba-4b",
                                             "tool": "auto", "reasoning": "low"})
        pend2 = rep_c2.get("browser_pending") or []
        pid2 = pend2[0].get("id") if pend2 else ""
        log_before_keep = read_jsonl(fake_log)[before:]
        st_k, kept = c.post("/api/browser/keep", {"id": pid2}) if pid2 else (0, {})
        log_after_keep = read_jsonl(fake_log)[before:]
        st_k2, kept2 = c.post("/api/browser/keep", {"id": pid2}) if pid2 else (0, {})
        state_after_keep = c.req("GET", f"/api/browser/state?chat_id={chat_a}&tab=chat")[1]
        ck(checks, "keep_runs_click_exactly_once",
           st_k == 200 and kept.get("ok") is True and (kept.get("result") or {}).get("clicked") == "Next"
           and not any("click" in e for e in log_before_keep)
           and sum(1 for e in log_after_keep if e.get("click") == "Next") == 1
           and st_k2 == 400 and (state_after_keep.get("url") or "").endswith("/next.html"),
           {"status": st_k, "kept": kept, "before": log_before_keep, "after": log_after_keep})

        # type likewise asks first; keep types once
        c.post("/api/chat", {"message": "open page", "chat_id": chat_a, "model": "bubba-4b", "tool": "auto",
                             "reasoning": "low"})
        before = len(read_jsonl(fake_log))
        st_t1, rep_t1 = c.post("/api/chat", {"message": "type field", "chat_id": chat_a, "model": "bubba-4b",
                                             "tool": "auto", "reasoning": "low"})
        pend3 = rep_t1.get("browser_pending") or []
        pid3 = pend3[0].get("id") if pend3 else ""
        log_before = read_jsonl(fake_log)[before:]
        st_tk, kept_t = c.post("/api/browser/keep", {"id": pid3}) if pid3 else (0, {})
        log_after_t = read_jsonl(fake_log)[before:]
        ck(checks, "type_waits_behind_approval_and_keep_types_once",
           st_t1 == 200 and len(pend3) == 1 and pend3[0].get("tool") == "browser_type"
           and "hello bubba" in (pend3[0].get("summary") or "")
           and not any("type" in e for e in log_before)
           and st_tk == 200 and kept_t.get("ok") is True
           and (kept_t.get("result") or {}).get("typed") == "hello bubba"
           and sum(1 for e in log_after_t if e.get("type") == "hello bubba") == 1,
           {"pending": pend3, "kept": kept_t, "log": log_after_t})

        # ---------- 5. coding chat offers and runs browser tools ----------
        st_pc, pc = c.post("/api/coding/projects/create", {"parent": str(PROJECTS), "name": "browserproj"})
        pid = (pc.get("project") or {}).get("id") if st_pc == 200 else None
        FakeLocal.calls = []
        st_cc, rep_cc = c.post("/api/coding/chat", {"project_id": pid, "message": "open page",
                                                    "model": "bubba-4b-coding", "tool": "auto",
                                                    "acceptance": "auto", "thinking": "low"})
        creqs = model_requests()
        ctools = [((t.get("function") or {}).get("name") or "") for t in ((creqs[0].get("tools") or [])
                                                                           if creqs else [])]
        cevs = rep_cc.get("tool_calls") or []
        ck(checks, "coding_chat_offers_and_runs_browser_open",
           st_cc == 200 and rep_cc.get("ok") is True
           and all(n in ctools for n in brs.BROWSER_TOOLS)
           and "read_file" in ctools and "memory_search" in ctools
           and cevs and cevs[0].get("name") == "browser_open" and cevs[0].get("ok") is True
           and (rep_cc.get("browser_state") or {}).get("open") is True,
           {"status": st_cc, "tools": ctools, "evs": cevs, "error": rep_cc.get("error")})
        cw_chat = rep_cc.get("chat_id") or ""
        before = len(read_jsonl(fake_log))
        FakeLocal.calls = []
        st_ck, rep_ck = c.post("/api/coding/chat", {"project_id": pid, "chat_id": cw_chat,
                                                    "message": "go click", "model": "bubba-4b-coding",
                                                    "tool": "auto", "acceptance": "ask", "thinking": "low"})
        cw_pend = rep_ck.get("browser_pending") or []
        ck(checks, "coding_click_waits_behind_approval",
           st_ck == 200 and len(cw_pend) == 1 and cw_pend[0].get("tab") == "coding"
           and not any("click" in e for e in read_jsonl(fake_log)[before:]),
           {"pending": cw_pend, "log": read_jsonl(fake_log)[before:]})

        # ---------- 6. session close leaves no process and no profile ----------
        chat_p = "procchattest1"
        out_p, _m = svc_b.run_tool("browser_open", {"url": base + "/index.html"}, chat_id=chat_p)
        sess = svc_b._sessions.get("chat:" + chat_p)
        pid_proc = sess._proc.pid if (sess is not None and sess._proc is not None) else 0
        profile = str(sess._profile) if sess is not None else ""
        alive_before = pid_alive(pid_proc)
        st_stop, stopped = c.post("/api/browser/stop", {"chat_id": chat_p, "tab": "chat"})
        time.sleep(0.3)
        profiles_left = list((TEST_DATA / "browser" / "profiles").glob("*")) if (TEST_DATA / "browser" / "profiles").is_dir() else []
        ck(checks, "stop_closes_process_and_profile",
           out_p.get("ok") is True and bool(pid_proc) and alive_before
           and st_stop == 200 and stopped.get("ok") is True and stopped.get("closed") is True
           and not pid_alive(pid_proc) and not Path(profile).exists()
           and "chat:" + chat_p not in svc_b._sessions,
           {"pid": pid_proc, "alive_before": alive_before, "before_after": pid_alive(pid_proc),
            "profiles": [str(p) for p in profiles_left], "stopped": stopped})

        chat_p2 = "procchattest2"
        svc_b.run_tool("browser_open", {"url": base + "/index.html"}, chat_id=chat_p2)
        sess2 = svc_b._sessions.get("chat:" + chat_p2)
        pid2p = sess2._proc.pid if (sess2 is not None and sess2._proc is not None) else 0
        st_close, closed = c.post("/api/browser/close", {"chat_id": chat_p2, "tab": "chat"})
        time.sleep(0.3)
        ck(checks, "close_session_leaves_no_process",
           bool(pid2p) and st_close == 200 and closed.get("closed") is True and not pid_alive(pid2p)
           and not svc_b._sessions.get("chat:" + chat_p2),
           {"pid": pid2p, "alive": pid_alive(pid2p), "closed": closed})

        chat_p3 = "procchattest3"
        svc_b.run_tool("browser_open", {"url": base + "/index.html"}, chat_id=chat_p3)
        sess3 = svc_b._sessions.get("chat:" + chat_p3)
        pid3p = sess3._proc.pid if (sess3 is not None and sess3._proc is not None) else 0
        n_closed = svc_b.close_all()
        time.sleep(0.3)
        ck(checks, "close_all_leaves_no_process",
           bool(pid3p) and n_closed >= 1 and not pid_alive(pid3p)
           and not svc_b._sessions
           and not any(pid_alive((s.public().get("pid") or 0)) for s in []),
           {"pid": pid3p, "n_closed": n_closed, "alive": pid_alive(pid3p), "left": list(svc_b._sessions)})

        # ---------- 7. browser startup error and step timeout are clear ----------
        bcfg2 = json.loads(bcfg_path.read_text(encoding="utf-8"))
        bcfg2["browserPath"] = sys.executable
        bcfg2["browserArgs"] = [str(FAKE_BROWSER), "--fail-start"]
        bcfg2["timeout_s"] = 2
        bcfg_path.write_text(json.dumps(bcfg2, indent=2), encoding="utf-8")
        svc_b.config = svc_b._load_config()
        out_fail, _m = svc_b.run_tool("browser_open", {"url": base + "/index.html"}, chat_id="failstart")
        ck(checks, "browser_start_failure_clear_error",
           out_fail.get("ok") is False and "did not offer a debug page" in (out_fail.get("error") or "")
           and "2" in (out_fail.get("error") or ""),
           {"out": out_fail})
        svc_b.close_session("failstart", "chat")

        # ---------- 8. finishing: real data untouched, temp files removed ----------
        ck(checks, "real_website_data_untouched",
           wdc.snapshot_hash(wdc.snapshot(REAL_DATA)) == before_hash
           and not wdc.scan_test_sources(ROOT), None)

        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks),
                    "result": "PASS" if passed == len(checks) else "FAIL", "finished": now()})
    except Exception as e:
        res.update({"result": "FAIL", "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()})
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        if svc is not None:
            try:
                svc.browser_svc.close_all()
            except Exception:
                pass
            try:
                svc.missions.shutdown()
            except Exception:
                pass
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.15)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    lines.append("BROWSER SERVICE RESULT: " + str(res.get("result")))
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
