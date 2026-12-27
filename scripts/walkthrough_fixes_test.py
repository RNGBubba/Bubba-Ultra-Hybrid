#!/usr/bin/env python3
"""Pass 118 regression tests for the three major walkthrough fixes.

1. Coding chat composer layout: the CSS must not return to the nowrap row that
   overlapped labels and clipped selects. Checks the served stylesheet and page
   markers for the grid/wrap rules and the unclipped hint.
2. Settings reset path: save a whole number (3) into the float setting
   service.status_cache_s, then reset it. Reset must accept the shipped default
   2.0 and write it back, not fail with "saved default is not valid".
3. Protected-folder project refusal: New project and Open folder must refuse a
   protected parent (a built-in do-not-touch rule) with a short plain message
   before any folder or project record is made.

No model is loaded and the live stack is never called. Temp files live under
tmp/ and are removed at the end. Writes logs/pass118-walkthrough-fixes-test.txt
and .json.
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
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass118-walkthrough-fixes-test.txt"
OUT_JSON = LOGS / "pass118-walkthrough-fixes-test.json"
TEST_DIR = bp.TEMP / f"_walkthrough_fixes_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
ID = "website.json::service.status_cache_s"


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

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=headers)
        r = conn.getresponse()
        raw = r.read().decode("utf-8", errors="replace")
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        conn.close()
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = raw
        return r.status, parsed, hdrs

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body, timeout=timeout)


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    line = ("[PASS] " if cond else "[FAIL] ") + name
    if detail is not None and not cond:
        line += " :: " + str(detail)[:400]
    print(line, flush=True)


def css_blocks(css, selector_re):
    return re.findall(selector_re + r"\s*\{([^}]*)\}", css)


def check_composer(checks, html, css):
    ctl_blocks = css_blocks(css, r"\.cw-chat-form\s+\.composer-controls")
    pick_blocks = css_blocks(css, r"\.cw-chat-form\s+\.composer-pick")
    sel_blocks = css_blocks(css, r"\.cw-chat-form\s+\.composer-pick\s+select")
    hint_blocks = css_blocks(css, r"\.cw-chat-actions\s+\.composer-hint")
    grid_ok = any("display: grid" in b for b in ctl_blocks)
    no_nowrap = bool(ctl_blocks) and not any("nowrap" in b for b in ctl_blocks)
    no_squash = bool(pick_blocks) and not any("flex: 1 1 0" in b for b in pick_blocks)
    full_select = any("width: 100%" in b and "max-width: none" in b for b in sel_blocks)
    hint_ok = any("white-space: normal" in b and "overflow: visible" in b for b in hint_blocks)
    phone_ok = bool(re.search(r"@media \(max-width: 640px\)\s*\{.*?\.chat-form \.composer-pick select\s*\{[^}]*width: 100%",
                              css, re.S))
    markers = all(x in html for x in ('id="cw-chat-model"', 'id="cw-chat-thinking"',
                                      'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                      'id="cw-chat-reasoning-hint"', 'class="cw-chat-actions"'))
    ck(checks, "composer_layout_css_grid_and_wrap",
       grid_ok and no_nowrap and no_squash and full_select and hint_ok and phone_ok and markers,
       {"grid": grid_ok, "no_nowrap": no_nowrap, "no_squash": no_squash,
        "full_select": full_select, "hint": hint_ok, "phone": phone_ok, "markers": markers})


def check_reset(checks, c):
    cfg_path = TEST_CONFIG / "website.json"
    before = json.loads(cfg_path.read_text(encoding="utf-8"))["service"]["status_cache_s"]
    # The Settings page loads first, which seeds the shipped defaults file.
    st_l, _listed, _h = c.req("GET", "/api/settings")
    st_save, saved, _h = c.post("/api/settings/save", {"id": ID, "value": 3})
    st_reset, reset, _h = c.post("/api/settings/reset", {"id": ID})
    after = json.loads(cfg_path.read_text(encoding="utf-8"))["service"]["status_cache_s"]
    row = (reset or {}).get("setting") or {}
    ok = (before == 2.0 and st_l == 200 and st_save == 200 and saved.get("ok") is True
          and st_reset == 200 and reset.get("ok") is True
          and row.get("value") == 2.0 and after == 2.0
          and "not valid" not in str(reset.get("error") or ""))
    ck(checks, "settings_reset_after_whole_number_save", ok,
       {"before": before, "save": st_save, "saved_ok": saved.get("ok"), "reset": st_reset,
        "reset_ok": reset.get("ok"), "row_value": row.get("value"), "after": after,
        "error": reset.get("error")})


def protected_parent():
    if os.name == "nt":
        la = os.environ.get("LOCALAPPDATA") or ""
        p = Path(la) / "Temp" if la else Path("C:/Windows/Temp")
        if not p.is_dir():
            p = Path(os.environ.get("WINDIR") or "C:/Windows") / "Temp"
        return p
    return Path("/etc")


def check_protected(checks, c):
    parent = protected_parent()
    name = f"walk118-should-not-exist-{os.getpid()}"
    target = parent / name
    st, created, _h = c.post("/api/coding/projects/create", {"parent": str(parent), "name": name})
    msg = str((created or {}).get("error") or "")
    create_ok = (st == 400 and created.get("ok") is False
                 and "protected" in msg.lower() and "pick another parent folder" in msg.lower()
                 and "blocked by do-not-touch" not in msg.lower()
                 and not target.exists())
    st_o, opened, _h = c.post("/api/coding/projects/open", {"path": str(parent)})
    msg_o = str((opened or {}).get("error") or "")
    open_ok = (st_o == 400 and "protected" in msg_o.lower()
               and "blocked by do-not-touch" not in msg_o.lower())
    st_l, lst, _h = c.req("GET", "/api/coding/projects")
    list_ok = st_l == 200 and lst.get("projects") == []
    ck(checks, "protected_parent_project_refused_plainly", create_ok and open_ok and list_ok,
       {"status": st, "msg": msg, "exists": target.exists(), "open_status": st_o,
        "open_msg": msg_o, "projects": (lst or {}).get("projects")})


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 118 walkthrough fixes regression test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted(bp.CONFIG.glob("*.json")):
            if p.name in ("serving-auth.json",):
                continue
            shutil.copy2(p, TEST_CONFIG / p.name)
        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log",
                                 request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json",
                                 children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, temp config {TEST_CONFIG}")
        st_html, html, _h = c.req("GET", "/")
        st_css, css, _h = c.req("GET", "/styles.css")
        check_composer(checks, html if st_html == 200 else "", css if st_css == 200 else "")
        check_reset(checks, c)
        check_protected(checks, c)
    except Exception:
        checks["unhandled_error"] = False
        log(traceback.format_exc())
    finally:
        try:
            if "server" in locals():
                server.shutdown()
                server.server_close()
        except Exception:
            pass
        try:
            svc.shutdown()
        except Exception:
            pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res["passed"] = passed
    res["total"] = total
    res["ended"] = now()
    log(f"walkthrough_fixes_test: {passed}/{total} checks passed")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
