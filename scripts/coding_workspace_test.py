#!/usr/bin/env python3
"""Pass 98 coding workspace test (light; no GPU, no model, no stack port).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder and a fake memory service on another temp port (the live
memory service on 8084 is never called, so no embed model loads). Test projects
are created in a temp folder under tmp/ and deleted at the end.

Checks:
  - project create, validation (names, parents), open folder, reopen, forget;
  - tree (folders, files, hidden toggle, ignored folders, link skip, entry cap);
  - read / write / create / rename / delete, folder rename and delete;
  - path escape refusals: .., absolute path, drive path, null byte, symlink or
    junction that points out of the project;
  - pass 99b no caps: 40 MB file read whole, 40 MB write verified on disk and
    streamed through a temp file, 25,000-entry tree, content search over 2,000
    matches with the true count, whole before/after snapshots for a large edit;
  - paged model reads (offset/limit, start_line/end_line, lines a-b of n),
    file_info, search_in_file, edit_file on a large file, binary refusal and
    free-space refusal;
  - file-name fuzzy search and content search (literal, regex, case, include,
    exclude globs, binary skip, ignored folder skip);
  - BUBBA.md memory file, memory row saved and updated through the fake memory
    service under session project:<id>, fallback save when update fails, and a
    plain note when the memory service is unreachable;
  - per-project state: open tabs, active tab, sidebar width clamp, hidden flag;
  - site on the temp port: tab order and count 9, panel ids, no inline script or
    inline handlers, CSP intact, vendor editor bundle and licence served, data
    folder never served.

Writes logs/coding-workspace-test.txt and logs/coding-workspace-test.json.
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
import coding_workspace as cw  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass100b-coding-workspace-test.txt"
OUT_JSON = LOGS / "pass100b-coding-workspace-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_coding_ws_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
OUTSIDE_DIR = TEST_DIR / "outside"
TEST_PROJECTS = TEST_DIR / "test-projects"
PARENT = TEST_PROJECTS / RUN_ID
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

    def req(self, method, path, body=None, timeout=30, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = dict(headers or {})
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

    def post(self, path, body=None, timeout=30):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


class FakeMemory(http.server.BaseHTTPRequestHandler):
    calls = []
    state = {"fact_id": 100, "fail_update": False}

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

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?", 1)[0]
        type(self).calls.append({"path": path, "body": body})
        st = type(self).state
        if path == "/tools/memory_save":
            st["fact_id"] += 1
            self._send(200, {"ok": True, "fact_ids": [st["fact_id"]], "raw_id": st["fact_id"],
                             "session": body.get("session"), "source": body.get("source")})
        elif path == "/tools/memory_update":
            if st["fail_update"]:
                self._send(400, {"ok": False, "error": "fact not found"})
                return
            self._send(200, {"ok": True, "updated": True, "fact_id": body.get("fact_id"),
                             "text": body.get("text")})
        else:
            self._send(404, {"ok": False, "error": "not found"})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:400]}", flush=True)
    return bool(cond)


def make_link(link_path, target_path):
    """Make a directory symlink, or an NTFS junction when symlinks are not permitted."""
    try:
        os.symlink(str(target_path), str(link_path), target_is_directory=True)
        return "symlink"
    except Exception:
        pass
    try:
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
                           capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and os.path.isdir(str(link_path)):
            return "junction"
    except Exception:
        pass
    return ""


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = None
    thread = None
    fake_server = None
    log = lambda s: (lines.append(str(s)), print(s, flush=True))

    log(f"=== Pass 99b coding workspace test started {res['started']} ===")
    try:
        for stale in (TEST_DIR, PARENT):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        OUTSIDE_DIR.mkdir(parents=True, exist_ok=True)
        (OUTSIDE_DIR / "secret.txt").write_text("outside secret needle\n", encoding="utf-8")
        PARENT.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)

        # Fake memory service on a temp port (never the live 8084 service).
        fake_port = pick_port()
        FakeMemory.calls = []
        FakeMemory.state = {"fact_id": 100, "fail_update": False}
        fake_server = sg.LocalHTTPServer(("127.0.0.1", fake_port), FakeMemory)
        threading.Thread(target=fake_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        # Real website handler in-process on a free temp port with temp data and logs.
        port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["memory"] = f"http://127.0.0.1:{fake_port}"
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        thread.start()
        time.sleep(0.1)
        c = Client(port)
        res["port"] = port
        res["fake_memory_port"] = fake_port
        log(f"temp site port {port}, fake memory port {fake_port}, data {TEST_DATA}")

        # ---------- site markup: tabs, CSP, vendor asset ----------
        st_html, html, h_html = c.req("GET", "/")
        tab_ids = re.findall(r'<a class="tab" id="tab-([a-z]+)"', html)
        want_tabs = ["chat", "coding", "models", "agents", "settings"]
        all_panels = ["overview", "chat", "coding", "models", "services", "graph", "folders",
                      "finetune", "benchmarks", "agents", "settings"]
        ck(checks, "page_200", st_html == 200 and "BubbaAI" in html)
        ck(checks, "tab_order_and_count_5", tab_ids == want_tabs, {"tabs": tab_ids})
        ck(checks, "tab_panels_present_once",
           all(html.count(f'id="{t}"') == 1 for t in all_panels)
           and all(html.count(f'id="tab-{t}"') == 1 for t in want_tabs)
           and all(f'<section id="{t}"' in html and f'aria-labelledby="tab-{t}"' in html for t in want_tabs))
        ck(checks, "moved_pages_inside_settings",
           all(f'id="page-{t}"' in html for t in ("folders", "finetune", "benchmarks"))
           and html.find('id="settings"') < html.find('id="page-folders"') < html.find('id="page-finetune"') < html.find('id="page-benchmarks"'))
        tab_numbers = re.findall(r'<a class="tab" id="tab-[a-z]+"[^>]*><i>(\d+)</i>', html)
        ck(checks, "tab_numbers_01_to_05", tab_numbers == [f"{i:02d}" for i in range(1, 6)], {"numbers": tab_numbers})
        eyebrows = re.findall(r'<span class="eyebrow-line"></span>(?:Field note )?(\d+)', html)
        ck(checks, "eyebrow_numbers_match_tabs",
           eyebrows == ["00", "01", "02", "03", "04", "05", "05", "06", "07", "08", "09"], {"eyebrows": eyebrows})
        coding_at = html.find('<section id="coding"')
        coding_end = html.find("</section>", coding_at)
        coding_html = html[coding_at:coding_end] if coding_at >= 0 else ""
        ck(checks, "coding_panel_after_chat_before_models",
           0 <= html.find('id="chat"') < coding_at and coding_at < html.find('<section id="models"'))
        ck(checks, "coding_panel_markers", all(x in coding_html for x in (
            'id="coding-workspace"', 'class="cw-strip"', 'id="cw-tool-files"', 'id="cw-tool-search"',
            'id="cw-side"', 'id="cw-project-name"', 'id="cw-projects"', 'id="cw-new-project"', 'id="cw-open-folder"',
            'id="cw-tree"', 'id="cw-show-hidden"', 'id="cw-tabs"', 'id="cw-cm-host"', 'id="cw-textarea"',
            'class="cw-status"', 'id="cw-status-path"', 'id="cw-status-pos"', 'id="cw-status-size"',
            'id="cw-status-type"', 'id="cw-save"', 'id="cw-find"', 'id="cw-memory-open"',
            'id="cw-name-input"', 'id="cw-content-input"', 'id="cw-content-regex"', 'id="cw-content-case"',
            'id="cw-content-include"', 'id="cw-content-exclude"', "02 / Coding workspace")))
        # Pass 112: coding right sidebar panels in tabs.
        side_tabs = re.findall(r'<button id="cw-side-tab-([a-z]+)"[^>]*role="tab"[^>]*data-cw-tab="\1"', coding_html)
        ck(checks, "cw_side_tab_strip_buttons", side_tabs == ["chat", "history", "mission", "agents", "computer"],
           {"tabs": side_tabs})
        ck(checks, "cw_side_tab_default_selected",
           coding_html.count('aria-selected="true"') == 1
           and 'id="cw-side-tab-chat" class="cw-side-tab" type="button" role="tab" aria-selected="true" aria-controls="cw-side-panel-chat" tabindex="0" data-cw-tab="chat"' in coding_html
           and re.findall(r'<div id="cw-side-panel-([a-z]+)"[^>]* hidden', coding_html) == ["history", "mission", "agents", "computer"]
           and all(f'id="cw-side-panel-{t}"' in coding_html and f'aria-controls="cw-side-panel-{t}"' in coding_html
                   for t in side_tabs))
        panel_order = re.findall(r'<div id="cw-side-panel-([a-z]+)"', coding_html)
        ck(checks, "cw_side_panel_order", panel_order == ["chat", "history", "mission", "agents", "computer"],
           {"panels": panel_order})
        panel_controls = {
            "chat": ["cw-chat-new", "cw-chat-mode-badge", "cw-chat-acceptance", "cw-freedive-banner",
                     "cw-limit-pause", "cw-chat-messages", "cw-chat-chip", "cw-chat-details-btn",
                     "cw-chat-context-details", "cw-chat-form", "cw-chat-input", "cw-chat-model",
                     "cw-chat-thinking", "cw-chat-agent", "cw-chat-tool", "cw-chat-token-limit",
                     "cw-chat-stop", "cw-browser-btn", "cw-computer-btn", "cw-chat-send", "cw-chat-note",
                     "cw-cmd-menu", "cw-cmd-edit"],
            "history": ["cw-hist", "cw-hist-arch-toggle", "cw-hist-search", "cw-hist-note",
                        "cw-hist-search-results", "cw-hist-projects", "cw-hist-list", "cw-hist-more"],
            "mission": ["cw-mission", "cw-mission-status", "cw-mission-goal", "cw-mission-start",
                        "cw-mission-pause", "cw-mission-stop", "cw-mission-resume", "cw-mission-clear",
                        "cw-mission-meta", "cw-mission-steps", "cw-mission-token-limit", "cw-mission-note"],
            "agents": ["cw-agent-run", "cw-agent-run-stop-all", "cw-agent-run-list", "cw-agent-run-note",
                       "cw-agent-empty"],
            "computer": ["cw-browser-panel", "cw-browser-mode", "cw-browser-stop", "cw-browser-hide",
                         "cw-browser-url", "cw-browser-title", "cw-browser-last", "cw-computer-panel",
                         "cw-computer-status", "cw-computer-emergency", "cw-computer-hide", "cw-computer-window",
                         "cw-computer-readonly", "cw-computer-count", "cw-computer-note", "cw-computer-log-save",
                         "cw-computer-log", "cw-computer-empty"],
        }
        starts = [(m.start(), m.group(1)) for m in re.finditer(r'<div id="cw-side-panel-([a-z]+)"', coding_html)]
        chunks = {}
        for idx, (pos, nm) in enumerate(starts):
            end = starts[idx + 1][0] if idx + 1 < len(starts) else len(coding_html)
            chunks[nm] = coding_html[pos:end]
        all_controls = [cid for ids in panel_controls.values() for cid in ids]
        ck(checks, "cw_side_every_panel_in_one_tab",
           all(all(f'id="{cid}"' in chunks.get(nm, "") for cid in ids)
               for nm, ids in panel_controls.items())
           and all(coding_html.count(f'id="{cid}"') == 1 for cid in all_controls),
           {"missing": {nm: [c for c in ids if f'id="{c}"' not in chunks.get(nm, "")]
                        for nm, ids in panel_controls.items()},
            "duplicates": [c for c in all_controls if coding_html.count(f'id="{c}"') != 1]})
        ck(checks, "cw_side_no_panel_in_two_tabs",
           all(sum(1 for nm in panel_controls if f'id="{cid}"' in chunks.get(nm, "")) == 1
               for cid in all_controls),
           {"panels": len(all_controls)})
        ck(checks, "no_inline_handlers_in_html",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower())
        inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)
        ck(checks, "no_inline_script_blocks", len(inline_scripts) == 0, {"inline": inline_scripts[:3]})
        ck(checks, "vendor_script_tag", '<script src="/vendor/codemirror.bundle.js"></script>' in html
           and html.find('/vendor/codemirror.bundle.js') < html.find('<script src="/app.js"></script>'))
        ck(checks, "csp_header_intact", h_html.get("content-security-policy") == CSP_EXPECTED,
           {"csp": h_html.get("content-security-policy")})
        ck(checks, "old_ids_still_present", all(x in html for x in (
            'id="chat-model"', 'id="chat-reply-template"', 'id="folders-list"', 'id="finetune"',
            'id="benchmarks"', 'id="kill-dialog"', 'id="toast"')))

        st_app, app_js, h_app = c.req("GET", "/app.js")
        st_css, css_text, h_css = c.req("GET", "/styles.css")
        tabs_js = re.search(r"const TABS = \[([^\]]+)\];", app_js)
        tabs_js_list = re.findall(r"'([a-z]+)'", tabs_js.group(1)) if tabs_js else []
        ck(checks, "app_js_tabs_match", st_app == 200 and tabs_js_list == ["overview"] + want_tabs, {"tabs": tabs_js_list})
        ck(checks, "app_js_coding_markers", all(x in app_js for x in (
            "/api/coding/", "initCoding", "window.BubbaCM", "cwPost('search/files'",
            "cwPost('search/content'", "/api/coding/memory?id=", "cwSaveActive", "cwRunContentSearch")))
        ck(checks, "app_js_csp_header", h_app.get("content-security-policy") == CSP_EXPECTED)
        ck(checks, "css_has_workspace_rules", st_css == 200 and all(x in css_text for x in (
            ".cw {", ".cw-strip", ".cw-side", ".cw-status", ".cw-tree", ".cw-tab")))
        # Pass 112 markers: default tab, stored tab restore, keyboard switch, tab CSS.
        ck(checks, "cw_side_tab_js_default_and_storage",
           all(x in app_js for x in (
               "const CW_SIDE_TABS = ['chat', 'history', 'mission', 'agents', 'computer'];",
               "const CW_SIDE_TAB_KEY = 'bubba-coding-side-tab';",
               "function cwStoredSideTab()", "localStorage.getItem(CW_SIDE_TAB_KEY)",
               "localStorage.setItem(CW_SIDE_TAB_KEY", "cwSideTab(cwStoredSideTab(), { save: false })",
               "return CW_SIDE_TABS.includes(v) ? v : 'chat';")))
        ck(checks, "cw_side_tab_js_keyboard",
           all(x in app_js for x in (
               "function cwSideTabKeydown(ev)", "ev.key === 'ArrowLeft'", "ev.key === 'ArrowRight'",
               "ev.key === 'Home'", "ev.key === 'End'", "ev.key === 'Enter'", "ev.key === ' '",
               "dataset.cwTab", "addEventListener('keydown', cwSideTabKeydown)",
               "btn.tabIndex = on ? 0 : -1", "aria-selected")))
        ck(checks, "cw_side_tab_css_markers",
           st_css == 200 and all(x in css_text for x in (
               ".cw-side-tabs", '.cw-side-tab[aria-selected="true"]', ".cw-side-panel",
               "overflow-y: auto", "var(--cw-tab-bg)", "var(--cw-tab-active-bg)")))

        st_vendor, vendor_js, h_vendor = c.req("GET", "/vendor/codemirror.bundle.js")
        ck(checks, "editor_asset_served",
           st_vendor == 200 and isinstance(vendor_js, str) and vendor_js.startswith("var BubbaCM=")
           and "text/javascript" in (h_vendor.get("content-type") or "") and len(vendor_js) > 100000,
           {"status": st_vendor, "bytes": len(vendor_js) if isinstance(vendor_js, str) else 0,
            "type": h_vendor.get("content-type")})
        ck(checks, "editor_asset_csp_header", h_vendor.get("content-security-policy") == CSP_EXPECTED)
        st_lic, lic_text, _h = c.req("GET", "/vendor/LICENSES.txt")
        ck(checks, "editor_licence_served", st_lic == 200 and "MIT License" in lic_text
           and "codemirror" in lic_text.lower())
        st_data, _d, _h = c.req("GET", "/data/coding/projects.json")
        ck(checks, "data_folder_not_served", st_data == 404, {"status": st_data})
        st_docs, docs_body, _h = c.req("GET", "/docs")
        ck(checks, "docs_lists_coding_routes", st_docs == 200 and isinstance(docs_body, dict)
           and all(x in (docs_body.get("endpoints") or []) for x in (
               "/api/coding/projects", "/api/coding/tree", "/api/coding/read", "/api/coding/write",
               "/api/coding/search/content", "/api/coding/memory")))

        # ---------- projects ----------
        st, lst, _h = c.req("GET", "/api/coding/projects")
        ck(checks, "project_list_empty_start", st == 200 and lst.get("ok") is True and lst.get("projects") == []
           and lst.get("ignoredDirs") == list(cw.IGNORED_DIRS)
           and (lst.get("limits") or {}).get("readBytes") == cw.READ_MAX_BYTES == 0
           and (lst.get("limits") or {}).get("writeBytes") == cw.WRITE_MAX_BYTES == 0
           and (lst.get("limits") or {}).get("treeEntries") == cw.TREE_MAX_ENTRIES == 0
           and (lst.get("limits") or {}).get("searchHits") == cw.SEARCH_MAX_HITS == 0
           and (lst.get("limits") or {}).get("bodyBytes") == cw.MAX_BODY_BYTES
           and (lst.get("limits") or {}).get("config") == "config/coding.json")

        st, created = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "alpha"})
        proj = (created or {}).get("project") or {}
        pid = proj.get("id", "")
        proj_dir = PARENT / "alpha"
        ck(checks, "project_create_ok", st == 200 and created.get("ok") is True and created.get("created") is True
           and proj.get("name") == "alpha" and os.path.isdir(proj_dir)
           and os.path.normcase(proj.get("path", "")) == os.path.normcase(str(proj_dir))
           and proj.get("memoryFile") == "BUBBA.md" and bool(proj.get("createdAt")) and bool(proj.get("lastOpenedAt"))
           and re.match(r"^[a-z0-9][a-z0-9-]{0,63}$", pid or "") is not None,
           {"status": st, "project": proj, "body": created})
        ck(checks, "project_memory_template_created",
           (proj_dir / "BUBBA.md").is_file()
           and (proj_dir / "BUBBA.md").read_text(encoding="utf-8").startswith("# Project memory\n")
           and "short memory of this project" in (proj_dir / "BUBBA.md").read_text(encoding="utf-8"))
        records = json.loads((TEST_DATA / "coding" / "projects.json").read_text(encoding="utf-8"))
        ck(checks, "project_record_file",
           records.get("version") == 1 and len(records.get("projects") or []) == 1
           and set((records["projects"][0]).keys()) == {"id", "name", "path", "createdAt", "lastOpenedAt", "memoryFile"})
        ck(checks, "project_state_file_created", (TEST_DATA / "coding" / "state" / f"{pid}.json").is_file())
        ck(checks, "project_files_outside_project_folder",
           cw.CodingWorkspace._inside(str(TEST_DATA / "coding" / "projects.json"), str(TEST_DATA))
           and not cw.CodingWorkspace._inside(str(TEST_DATA / "coding" / "projects.json"), str(proj_dir)))

        st, dup = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "alpha"})
        ck(checks, "project_create_refuses_existing", st == 400 and "already exists" in (dup.get("error") or "").lower(),
           {"status": st, "body": dup})

        bad_names = ["..", "a/b", "a\\b", "CON", "nul.txt", "bad<name>", "bad:name", "trail.", " lead", "", "a?b", "lpt1"]
        bad_name_results = {}
        for nm in bad_names:
            st, r = c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": nm})
            bad_name_results[repr(nm)] = st
        ck(checks, "project_name_validation_refuses",
           all(v == 400 for v in bad_name_results.values()), bad_name_results)
        ck(checks, "project_name_validation_plain_errors",
           "reserved" in (c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": "CON"})[1].get("error") or "").lower()
           and ".." in (c.post("/api/coding/projects/create", {"parent": str(PARENT), "name": ".."})[1].get("error") or ""))
        st, r = c.post("/api/coding/projects/create", {"parent": "relative/folder", "name": "x1"})
        st2, r2 = c.post("/api/coding/projects/create", {"parent": str(PARENT / "missing-parent"), "name": "x1"})
        st3, r3 = c.post("/api/coding/projects/create", {"parent": "\\\\server\\share", "name": "x1"})
        st4, r4 = c.post("/api/coding/projects/create", {"parent": "", "name": "x1"})
        ck(checks, "project_parent_validation",
           all(s == 400 for s in (st, st2, st3, st4))
           and "full path" in (r.get("error") or "") and "does not exist" in (r2.get("error") or "")
           and "network" in (r3.get("error") or ""), {"r": [r, r2, r3, r4]})

        # Open folder as a project, reopen, case-insensitive canonical path.
        beta_dir = PARENT / "beta"
        beta_dir.mkdir()
        (beta_dir / "notes.txt").write_text("beta note\n", encoding="utf-8")
        st, opened = c.post("/api/coding/projects/open", {"path": str(beta_dir)})
        beta = (opened or {}).get("project") or {}
        ck(checks, "open_folder_creates_project", st == 200 and opened.get("ok") is True
           and opened.get("created") is True and opened.get("reopened") is False
           and beta.get("name") == "beta" and (beta_dir / "BUBBA.md").is_file()
           and "notes.txt" in [p.name for p in beta_dir.iterdir()], {"status": st, "body": opened})
        st, reopened = c.post("/api/coding/projects/open", {"path": str(beta_dir) + os.sep + "."})
        ck(checks, "open_folder_reopen_same_id", st == 200 and reopened.get("reopened") is True
           and (reopened.get("project") or {}).get("id") == beta.get("id")
           and reopened.get("created") is False)
        if os.name == "nt":
            st, reopened2 = c.post("/api/coding/projects/open", {"path": str(beta_dir).upper()})
            ck(checks, "open_folder_canonical_case_same_id", st == 200 and reopened2.get("reopened") is True
               and (reopened2.get("project") or {}).get("id") == beta.get("id"))
        else:
            checks["open_folder_canonical_case_same_id"] = True
        st, r = c.post("/api/coding/projects/open", {"path": str(PARENT / "no-such-folder")})
        st2, r2 = c.post("/api/coding/projects/open", {"path": "relative\\beta"})
        ck(checks, "open_folder_validation", st == 400 and st2 == 400
           and "does not exist" in (r.get("error") or ""))
        st, lst, _h = c.req("GET", "/api/coding/projects")
        ck(checks, "project_list_two_projects",
           st == 200 and [p["id"] for p in lst.get("projects", [])].count(beta.get("id")) == 1
           and len(lst.get("projects") or []) == 2)
        st, fg = c.post("/api/coding/projects/forget", {"id": beta.get("id")})
        st_lst, lst2, _h = c.req("GET", "/api/coding/projects")
        ck(checks, "forget_project_keeps_files",
           st == 200 and fg.get("ok") is True and "not touched" in (fg.get("note") or "").lower()
           and (beta_dir / "notes.txt").is_file() and (beta_dir / "BUBBA.md").is_file()
           and not (TEST_DATA / "coding" / "state" / f"{beta.get('id')}.json").exists()
           and all(p["id"] != beta.get("id") for p in lst2.get("projects", [])))
        st, fg2 = c.post("/api/coding/projects/forget", {"id": beta.get("id")})
        ck(checks, "forget_unknown_project_400", st == 400)

        # ---------- tree, create, read, write, rename, delete ----------
        def post(path, body, timeout=30):
            return c.post("/api/coding/" + path, body, timeout=timeout)

        st, r = post("create", {"id": pid, "path": "", "name": "src", "kind": "folder"})
        ck(checks, "create_folder_root", st == 200 and r.get("path") == "src" and r.get("kind") == "folder")
        st, r = post("create", {"id": pid, "path": "src", "name": "main.py", "kind": "file"})
        ck(checks, "create_file_in_folder", st == 200 and r.get("path") == "src/main.py"
           and r.get("type") == "Python" and (proj_dir / "src" / "main.py").is_file())
        st, r = post("create", {"id": pid, "path": "", "name": "README.md", "kind": "file"})
        st2, r2 = post("create", {"id": pid, "path": "", "name": ".hidden.txt", "kind": "file"})
        st3, r3 = post("create", {"id": pid, "path": "", "name": "node_modules", "kind": "folder"})
        st4, r4 = post("create", {"id": pid, "path": "node_modules", "name": "dep.js", "kind": "file"})
        ck(checks, "create_root_files_and_ignored_folder",
           all(s == 200 for s in (st, st2, st3, st4))
           and (proj_dir / ".hidden.txt").is_file() and (proj_dir / "node_modules" / "dep.js").is_file())
        st, r = post("create", {"id": pid, "path": "", "name": "README.md", "kind": "file"})
        st2, r2 = post("create", {"id": pid, "path": "src", "name": "bad*name.txt", "kind": "file"})
        st3, r3 = post("create", {"id": pid, "path": "nope", "name": "x.txt", "kind": "file"})
        st4, r4 = post("create", {"id": pid, "path": "src", "name": "x.txt", "kind": "link"})
        ck(checks, "create_refusals", st == 400 and st2 == 400 and st3 == 400 and st4 == 400
           and "already exists" in (r.get("error") or ""))
        # A .git folder directly on disk (hidden + ignored).
        (proj_dir / ".git").mkdir()
        (proj_dir / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

        st, tree = post("tree", {"id": pid})
        ck(checks, "tree_ok", st == 200 and tree.get("ok") is True and tree.get("entries") == 5,
           {"status": st, "entries": tree.get("entries") if isinstance(tree, dict) else None})
        root_names = [n["name"] for n in tree.get("tree") or []]
        nm_node = next((n for n in tree.get("tree") or [] if n["name"] == "node_modules"), None)
        src_node = next((n for n in tree.get("tree") or [] if n["name"] == "src"), None)
        ck(checks, "tree_hidden_skipped_by_default", ".hidden.txt" not in root_names and ".git" not in root_names,
           {"names": root_names})
        ck(checks, "tree_ignored_folder_marked_collapsed",
           nm_node is not None and nm_node.get("ignored") is True and nm_node.get("children") == []
           and nm_node.get("type") == "dir")
        ck(checks, "tree_nested_files_listed",
           src_node is not None and [c2["name"] for c2 in src_node.get("children") or []] == ["main.py"])
        st, tree_h = post("tree", {"id": pid, "showHidden": True})
        names_h = [n["name"] for n in tree_h.get("tree") or []]
        git_node = next((n for n in tree_h.get("tree") or [] if n["name"] == ".git"), None)
        ck(checks, "tree_hidden_toggle_shows_hidden",
           ".hidden.txt" in names_h and ".git" in names_h
           and git_node is not None and git_node.get("ignored") is True and git_node.get("children") == []
           and git_node.get("hidden") is True)

        content = "def hello():\n    return 'needle here'\n\nprint(hello())\n"
        st, r = post("write", {"id": pid, "path": "src/main.py", "content": content})
        ck(checks, "write_file_ok", st == 200 and r.get("size") == len(content.encode("utf-8"))
           and (proj_dir / "src" / "main.py").read_text(encoding="utf-8") == content)
        st, rd = post("read", {"id": pid, "path": "src/main.py"})
        ck(checks, "read_file_ok", st == 200 and rd.get("content") == content
           and rd.get("type") == "Python" and rd.get("size") == len(content.encode("utf-8"))
           and rd.get("name") == "main.py")
        st, rd2 = post("read", {"id": pid, "path": "src\\main.py"})
        ck(checks, "read_backslash_path_same_file", st == 200 and rd2.get("content") == content
           and rd2.get("path") == "src/main.py")
        st, r = post("read", {"id": pid, "path": "src"})
        ck(checks, "read_folder_refused", st == 400 and "folder" in (r.get("error") or "").lower())
        st, r = post("read", {"id": pid, "path": "nope.txt"})
        ck(checks, "read_missing_404", st == 404)
        st, r = post("write", {"id": pid, "path": "nope.txt", "content": "x"})
        ck(checks, "write_missing_refused", st == 400 and "does not exist" in (r.get("error") or ""))
        st, r = post("write", {"id": pid, "path": "src/main.py", "content": "bad\u0000text"})
        ck(checks, "write_null_byte_refused", st == 400)

        st, r = post("rename", {"id": pid, "path": "src/main.py", "newName": "app.py"})
        ck(checks, "rename_file_ok", st == 200 and r.get("path") == "src/app.py" and r.get("oldPath") == "src/main.py"
           and (proj_dir / "src" / "app.py").is_file() and not (proj_dir / "src" / "main.py").exists())
        st, r = post("create", {"id": pid, "path": "src", "name": "clash.txt", "kind": "file"})
        st, r = post("rename", {"id": pid, "path": "src/app.py", "newName": "clash.txt"})
        ck(checks, "rename_refuses_existing", st == 400 and "already exists" in (r.get("error") or "")
           and (proj_dir / "src" / "app.py").is_file())
        post("delete", {"id": pid, "path": "src/clash.txt"})
        st, r = post("rename", {"id": pid, "path": "", "newName": "root2"})
        ck(checks, "rename_root_refused", st == 400)
        st, r = post("rename", {"id": pid, "path": "src/app.py", "newName": "..\\evil.py"})
        ck(checks, "rename_bad_name_refused", st == 400)

        st, r = post("create", {"id": pid, "path": "src", "name": "sub", "kind": "folder"})
        post("create", {"id": pid, "path": "src/sub", "name": "deep.txt", "kind": "file"})
        post("write", {"id": pid, "path": "src/sub/deep.txt", "content": "deep needle\n"})
        st, r = post("rename", {"id": pid, "path": "src/sub", "newName": "nested"})
        ck(checks, "rename_folder_moves_children", st == 200 and (proj_dir / "src" / "nested" / "deep.txt").is_file()
           and not (proj_dir / "src" / "sub").exists())
        st, r = post("delete", {"id": pid, "path": "src/nested"})
        ck(checks, "delete_folder_recursive", st == 200 and r.get("kind") == "folder"
           and not (proj_dir / "src" / "nested").exists())
        st, r = post("delete", {"id": pid, "path": ""})
        ck(checks, "delete_root_refused", st == 400)
        st, r = post("delete", {"id": pid, "path": "src/nope.txt"})
        ck(checks, "delete_missing_404", st == 404)
        st, r = post("create", {"id": pid, "path": "src", "name": "temp.txt", "kind": "file"})
        st, r = post("delete", {"id": pid, "path": "src/temp.txt"})
        ck(checks, "delete_file_ok", st == 200 and r.get("kind") == "file" and not (proj_dir / "src" / "temp.txt").exists())

        # ---------- path escape refusals ----------
        outside_file = OUTSIDE_DIR / "secret.txt"
        before_outside = outside_file.read_text(encoding="utf-8")
        esc = {}
        esc["dotdot_read"] = post("read", {"id": pid, "path": "../beta/notes.txt"})
        esc["dotdot_write"] = post("write", {"id": pid, "path": "../beta/notes.txt", "content": "x"})
        esc["dotdot_backslash"] = post("read", {"id": pid, "path": "..\\beta\\notes.txt"})
        esc["nested_dotdot"] = post("read", {"id": pid, "path": "src/../../beta/notes.txt"})
        esc["absolute"] = post("read", {"id": pid, "path": str(outside_file)})
        esc["absolute_fwd"] = post("read", {"id": pid, "path": str(outside_file).replace("\\", "/")})
        esc["drive_relative"] = post("read", {"id": pid, "path": "C:/Windows/win.ini"})
        esc["leading_slash"] = post("read", {"id": pid, "path": "/etc/passwd"})
        esc["null_byte"] = post("read", {"id": pid, "path": "src/app.py\u0000.txt"})
        esc["create_dotdot_name"] = post("create", {"id": pid, "path": "src", "name": "..", "kind": "file"})
        esc["tree_dotdot_parent"] = post("create", {"id": pid, "path": "..", "name": "x.txt", "kind": "file"})
        esc["write_dotdot"] = post("write", {"id": pid, "path": "src/../../../outside/secret.txt", "content": "x"})
        ck(checks, "escape_refusals_400",
           all(st == 400 for st, _r in esc.values()),
           {k: (v[0], (v[1] or {}).get("error")) for k, v in esc.items()})
        ck(checks, "escape_plain_errors",
           ".." in ((esc["dotdot_read"][1] or {}).get("error") or "")
           and "absolute" in ((esc["absolute"][1] or {}).get("error") or "").lower()
           and "null" in ((esc["null_byte"][1] or {}).get("error") or "").lower()
           and outside_file.read_text(encoding="utf-8") == before_outside)

        link_kind = make_link(proj_dir / "outlink", OUTSIDE_DIR)
        if link_kind:
            st_link_read, r_link_read = post("read", {"id": pid, "path": "outlink/secret.txt"})
            st_link_write, _r = post("write", {"id": pid, "path": "outlink/secret.txt", "content": "changed\n"})
            st_link_del, _r = post("delete", {"id": pid, "path": "outlink"})
            st_tree, tree_link = post("tree", {"id": pid, "showHidden": True})
            names_link = [n["name"] for n in tree_link.get("tree") or []]
            ck(checks, "symlink_escape_refused",
               st_link_read == 400 and "outside the project folder" in (r_link_read.get("error") or "")
               and st_link_write == 400 and st_link_del == 400
               and outside_file.read_text(encoding="utf-8") == before_outside
               and "outlink" not in names_link,
               {"read": st_link_read, "write": st_link_write, "del": st_link_del, "err": r_link_read.get("error"),
                "link": link_kind})
            res["link_kind"] = link_kind
            try:
                if link_kind == "junction":
                    os.rmdir(str(proj_dir / "outlink"))
                else:
                    os.unlink(str(proj_dir / "outlink"))
            except Exception:
                pass
        else:
            checks["symlink_escape_refused"] = False
            res["link_kind"] = "could not create symlink or junction"

        st, r = post("read", {"id": "no-such-id", "path": "README.md"})
        st2, r2 = post("read", {"id": "../x", "path": "README.md"})
        ck(checks, "bad_project_id_refused", st == 400 and st2 == 400)

        # ---------- pass 99b: no size caps, paged reads, new tools, safety ----------
        ws = cw.CodingWorkspace(ROOT, TEST_DATA, lambda: f"http://127.0.0.1:{fake_port}")
        ck(checks, "limits_documented_in_config",
           cw.READ_MAX_BYTES == 0 and cw.WRITE_MAX_BYTES == 0 and cw.TREE_MAX_ENTRIES == 0
           and cw.SEARCH_MAX_HITS == 0 and cw.CONTENT_FILE_MAX_BYTES == 0
           and cw.CHANGE_SNAPSHOT_MAX_BYTES == 0 and cw.FILE_SEARCH_MAX == 0
           and cw.MAX_BODY_BYTES >= 1024 * 1024 * 1024 and cw.WRITE_ROUTE_TIMEOUT_S >= 300
           and (bp.CONFIG / "coding.json").is_file()
           and json.loads((bp.CONFIG / "coding.json").read_text(encoding="utf-8")).get("maxReadBytes") == 0)

        # 40 MB text file read whole over the old route (editor behaviour).
        line40 = "0123456789abcde " * 4 + "\n"      # 65 bytes per line
        huge_text = line40 * 650_000                 # 42,250,000 bytes
        huge_path = proj_dir / "huge40.txt"
        huge_path.write_bytes(huge_text.encode("utf-8"))
        st, huge_rd = post("read", {"id": pid, "path": "huge40.txt"})
        ck(checks, "read_40mb_file_whole",
           st == 200 and huge_rd.get("ok") is True and huge_rd.get("size") == len(huge_text.encode("utf-8")) >= 40 * 1024 * 1024
           and len(huge_rd.get("content") or "") == len(huge_text) and huge_rd.get("lines") == 650_000
           and huge_rd.get("content") == huge_text,
           {"status": st, "size": (huge_rd or {}).get("size"), "lines": (huge_rd or {}).get("lines")})
        st, huge_rd2 = post("read", {"id": pid, "path": "huge40.txt", "offset": 10, "limit": 5})
        ck(checks, "read_route_optional_page",
           st == 200 and huge_rd2.get("startLine") == 10 and huge_rd2.get("endLine") == 14
           and huge_rd2.get("returnedLines") == 5 and huge_rd2.get("totalLines") == 650_000
           and huge_rd2.get("message") == "lines 10-14 of 650000"
           and huge_rd2.get("content") == "\n".join([line40.rstrip("\n")] * 5))
        huge_path.unlink()

        # 40 MB write over HTTP: accepted, streamed body to disk, written through a temp file.
        post("create", {"id": pid, "path": "", "name": "huge40w.txt", "kind": "file"})
        stream_calls = {"n": 0}
        orig_stream = sg.read_json_object_to_file

        def stream_spy(*a, **k):
            stream_calls["n"] += 1
            return orig_stream(*a, **k)

        replaced = []
        orig_replace = os.replace

        def replace_spy(src, dst):
            replaced.append((str(src), str(dst)))
            return orig_replace(src, dst)

        sg.read_json_object_to_file = stream_spy
        os.replace = replace_spy
        try:
            st, huge_wr = c.post("/api/coding/write", {"id": pid, "path": "huge40w.txt", "content": huge_text}, timeout=180)
        finally:
            sg.read_json_object_to_file = orig_stream
            os.replace = orig_replace
        huge_expected = len(huge_text.encode("utf-8"))
        on_disk = proj_dir / "huge40w.txt"
        ck(checks, "write_40mb_file_accepted_and_on_disk",
           st == 200 and huge_wr.get("ok") is True and huge_wr.get("size") == huge_expected >= 40 * 1024 * 1024
           and on_disk.stat().st_size == huge_expected
           and on_disk.read_text(encoding="utf-8")[:65] == line40,
           {"status": st, "size": (huge_wr or {}).get("size"), "disk": on_disk.stat().st_size if on_disk.exists() else -1})
        ck(checks, "write_body_streamed_to_temp_file",
           stream_calls["n"] == 1 and any(".bubba-tmp-" in a and b.endswith("huge40w.txt") for a, b in replaced)
           and not any(svc.coding.tmp_dir.iterdir()) if svc.coding.tmp_dir.is_dir() else stream_calls["n"] == 1,
           {"stream_calls": stream_calls["n"], "replaced": replaced[-3:],
            "tmp_left": [p.name for p in svc.coding.tmp_dir.iterdir()] if svc.coding.tmp_dir.is_dir() else []})
        post("delete", {"id": pid, "path": "huge40w.txt"})

        # Large tree: 25,000 real files in one temp project folder, listed in full.
        bigtree = proj_dir / "bigtree"
        bigtree.mkdir()
        t_tree = time.perf_counter()
        for i in range(25_000):
            with open(bigtree / f"f{i:05d}.txt", "xb"):
                pass
        tree_make_s = round(time.perf_counter() - t_tree, 2)
        st, tree_big = post("tree", {"id": pid}, timeout=120)
        node_big = next((n for n in tree_big.get("tree") or [] if n["name"] == "bigtree"), None)
        ck(checks, "tree_lists_25000_entries",
           st == 200 and tree_big.get("ok") is True and node_big is not None
           and len(node_big.get("children") or []) == 25_000
           and tree_big.get("truncated") is False and tree_big.get("entries", 0) >= 25_000
           and tree_big.get("message") == "",
           {"status": st, "entries": (tree_big or {}).get("entries"),
            "children": len((node_big or {}).get("children") or []), "make_s": tree_make_s})
        res["bigtree_make_s"] = tree_make_s
        res["bigtree_kind"] = "real 25000 files on disk"
        shutil.rmtree(bigtree, ignore_errors=True)

        # Paged model reads, file_info, search_in_file, edit on a large file.
        paged_text = "".join(f"line {n}\n" for n in range(1, 1001))
        (proj_dir / "paged.txt").write_bytes(paged_text.encode("utf-8"))
        pr1 = ws.run_file_tool(pid, "read_file", {"path": "paged.txt"})
        ck(checks, "tool_read_paged_default_window",
           pr1.get("ok") is True and pr1.get("lines") == 1000 and pr1.get("totalLines") == 1000
           and pr1.get("start_line") == 1 and pr1.get("end_line") == 400 and pr1.get("returned_lines") == 400
           and "lines 1-400 of 1000" in (pr1.get("message") or "")
           and "offset=401" in (pr1.get("message") or "")
           and pr1.get("has_more") is True and pr1.get("next_offset") == 401
           and (pr1.get("content") or "").startswith("line 1\n") and (pr1.get("content") or "").endswith("line 400"),
           {k: pr1.get(k) for k in ("lines", "start_line", "end_line", "message", "next_offset")})
        pr2 = ws.run_file_tool(pid, "read_file", {"path": "paged.txt", "offset": 801, "limit": 100})
        ck(checks, "tool_read_paged_offset_limit",
           pr2.get("ok") is True and pr2.get("start_line") == 801 and pr2.get("end_line") == 900
           and pr2.get("returned_lines") == 100 and "lines 801-900 of 1000" in (pr2.get("message") or "")
           and (pr2.get("content") or "").startswith("line 801\n"),
           {k: pr2.get(k) for k in ("start_line", "end_line", "message")})
        pr3 = ws.run_file_tool(pid, "read_file", {"path": "paged.txt", "start_line": 990, "end_line": 1000})
        ck(checks, "tool_read_paged_start_end_lines",
           pr3.get("ok") is True and pr3.get("start_line") == 990 and pr3.get("end_line") == 1000
           and pr3.get("returned_lines") == 11 and "lines 990-1000 of 1000" in (pr3.get("message") or "")
           and pr3.get("has_more") is False)
        fi = ws.run_file_tool(pid, "file_info", {"path": "paged.txt"})
        ck(checks, "tool_file_info",
           fi.get("ok") is True and fi.get("path") == "paged.txt"
           and fi.get("size") == len(paged_text.encode("utf-8")) and fi.get("lines") == 1000
           and fi.get("type") == "Text" and fi.get("binary") is False,
           fi)
        sif = ws.run_file_tool(pid, "search_in_file", {"path": "paged.txt", "pattern": "line 500", "context": 2})
        sh0 = (sif.get("hits") or [{}])[0]
        ck(checks, "tool_search_in_file",
           sif.get("ok") is True and sif.get("count") == 1 and sh0.get("line") == 500
           and sh0.get("text") == "line 500"
           and [c2["line"] for c2 in sh0.get("before") or []] == [498, 499]
           and [c2["line"] for c2 in sh0.get("after") or []] == [501, 502]
           and "1 match in paged.txt" in (sif.get("message") or ""),
           {"count": sif.get("count"), "hit": sh0})
        sif_re = ws.run_file_tool(pid, "search_in_file", {"path": "paged.txt", "pattern": r"line 9\d\d$", "regex": True})
        ck(checks, "tool_search_in_file_regex", sif_re.get("ok") is True and sif_re.get("count") == 100,
           {"count": sif_re.get("count"), "error": sif_re.get("error")})
        cancel_search = threading.Event()
        cancel_search.set()
        sf_cancel = ws.run_file_tool(pid, "search_files", {"query": "line 500"},
                                     cancel=cancel_search)
        ck(checks, "tool_search_files_honors_cancel",
           sf_cancel.get("ok") is False and sf_cancel.get("stopped") is True,
           {"result": sf_cancel})
        # L11: paged reads stream lines; they must not call Path.read_bytes on the whole file.
        orig_read_bytes = Path.read_bytes
        def forbidden_read_bytes(self):
            raise AssertionError("whole-file read_bytes called for " + str(self))
        Path.read_bytes = forbidden_read_bytes
        try:
            pr_stream = ws.run_file_tool(pid, "read_file", {"path": "paged.txt", "offset": 801, "limit": 100})
            st_rng, rd_rng = post("read", {"id": pid, "path": "paged.txt", "offset": 10, "limit": 5})
            st_full, rd_full = post("read", {"id": pid, "path": "paged.txt"})
        finally:
            Path.read_bytes = orig_read_bytes
        ck(checks, "tool_read_paged_does_not_read_whole_file",
           pr_stream.get("ok") is True and pr_stream.get("start_line") == 801
           and pr_stream.get("end_line") == 900 and pr_stream.get("returned_lines") == 100
           and (pr_stream.get("content") or "").startswith("line 801\n"),
           {"result": pr_stream})
        ck(checks, "editor_read_range_and_full_stream_without_read_bytes",
           st_rng == 200 and rd_rng.get("ok") is True and rd_rng.get("content") == "line 10\nline 11\nline 12\nline 13\nline 14"
           and rd_rng.get("startLine") == 10 and rd_rng.get("endLine") == 14
           and "lines 10-14 of 1000" in (rd_rng.get("message") or "")
           and st_full == 200 and rd_full.get("content") == paged_text and rd_full.get("lines") == 1000,
           {"range_status": st_rng, "range": {k: rd_rng.get(k) for k in ("content", "startLine", "endLine", "message", "error")},
            "full_status": st_full, "full_ok": rd_full.get("ok")})
        # L11: Stop set during a line scan stops read_file and search_in_file mid-file.
        orig_is_cancelled = cw._is_cancelled
        for tool_name, tool_args in (("read_file", {"path": "paged.txt"}),
                                     ("search_in_file", {"path": "paged.txt", "pattern": "line 999"})):
            state = {"n": 0}
            def cancel_at_line(cancel=None, state=state):
                state["n"] += 1
                return state["n"] >= 4
            cw._is_cancelled = cancel_at_line
            try:
                mid = ws.run_file_tool(pid, tool_name, tool_args)
            finally:
                cw._is_cancelled = orig_is_cancelled
            ck(checks, f"{tool_name}_mid_read_cancel_stops",
               mid.get("ok") is False and mid.get("stopped") is True and state["n"] >= 4,
               {"result": mid, "calls": state["n"]})
        big_edit_text = "HEAD\n" + ("row\n" * 300_000) + "NEEDLE_MARK\n" + ("tail\n" * 10)
        (proj_dir / "bigedit.txt").write_bytes(big_edit_text.encode("utf-8"))
        ed = ws.run_file_tool(pid, "edit_file", {"path": "bigedit.txt", "old_text": "NEEDLE_MARK",
                                                   "new_text": "CHANGED_MARK"}, "chat-x", "msg-x")
        after_edit = (proj_dir / "bigedit.txt").read_text(encoding="utf-8")
        ed_change = ws.get_change({"id": pid, "change_id": ed.get("change_id")})
        ck(checks, "edit_file_on_large_file",
           ed.get("ok") is True and "CHANGED_MARK" in after_edit and "NEEDLE_MARK" not in after_edit
           and ed.get("bytes_before") == len(big_edit_text.encode("utf-8")) >= 1_000_000
           and ed.get("bytes_after") == len(after_edit.encode("utf-8")),
           {"status": ed.get("error"), "before": ed.get("bytes_before"), "after": ed.get("bytes_after")})
        ck(checks, "snapshot_stores_whole_large_file",
           ed_change.get("before") == big_edit_text and ed_change.get("after") == after_edit
           and len(ed_change.get("before") or "") > 512_000,
           {"before_len": len(ed_change.get("before") or ""), "after_len": len(ed_change.get("after") or "")})
        huge_edit = ws.run_file_tool(pid, "edit_file", {"path": "bigedit.txt", "old_text": "CHANGED_MARK",
                                                         "new_text": "DONE_MARK"}, "chat-x", "msg-x2")
        ck(checks, "snapshot_no_cap_600kb_write",
           huge_edit.get("ok") is True and huge_edit.get("bytes_before", 0) > 512_000
           and "DONE_MARK" in (proj_dir / "bigedit.txt").read_text(encoding="utf-8"))

        # Binary and non-UTF-8 refusals with plain sentences.
        (proj_dir / "binref.dat").write_bytes(b"\x00\x01\x02needle")
        st, br = post("read", {"id": pid, "path": "binref.dat"})
        brt = ws.run_file_tool(pid, "read_file", {"path": "binref.dat"})
        ck(checks, "binary_refusal_plain_sentence",
           st == 400 and "binary" in (br.get("error") or "").lower() and "utf-8" in (br.get("error") or "").lower()
           and "not opened" in (br.get("error") or "") and brt.get("ok") is False
           and "binary" in (brt.get("error") or "").lower(), {"api": br.get("error"), "tool": brt.get("error")})
        (proj_dir / "nonutf8.txt").write_bytes(b"\xff\xfe not utf8\x80")
        st, nu = post("read", {"id": pid, "path": "nonutf8.txt"})
        ck(checks, "non_utf8_refusal_plain_sentence",
           st == 400 and "utf-8" in (nu.get("error") or "").lower(), nu)

        # Free-space refusal before any write.
        app_before_free = (proj_dir / "src" / "app.py").read_text(encoding="utf-8")
        orig_free = cw.disk_free_bytes
        cw.disk_free_bytes = lambda path: 100
        try:
            st, fs_out = post("write", {"id": pid, "path": "src/app.py", "content": "blocked by free space\n"})
            fs_tool = ws.run_file_tool(pid, "write_file", {"path": "src/app.py", "content": "blocked too\n"})
        finally:
            cw.disk_free_bytes = orig_free
        ck(checks, "free_space_refusal_write",
           st == 400 and "free space" in (fs_out.get("error") or "").lower()
           and "only 100 bytes are free" in (fs_out.get("error") or "")
           and fs_tool.get("ok") is False and "free space" in (fs_tool.get("error") or "").lower()
           and (proj_dir / "src" / "app.py").read_text(encoding="utf-8") == app_before_free,
           {"api": fs_out, "tool": fs_tool})
        post("delete", {"id": pid, "path": "bigedit.txt"})
        post("delete", {"id": pid, "path": "binref.dat"})
        post("delete", {"id": pid, "path": "nonutf8.txt"})
        post("delete", {"id": pid, "path": "paged.txt"})

        # ---------- file-name and content search ----------
        st, sf = post("search/files", {"id": pid, "query": "app"})
        ck(checks, "file_search_finds", st == 200 and sf.get("ok") is True
           and [h["path"] for h in sf.get("hits") or []] == ["src/app.py"]
           and all(isinstance(h.get("positions"), list) and h["positions"] for h in sf.get("hits") or []))
        top = (sf.get("hits") or [{}])[0]
        ck(checks, "file_search_top_and_positions",
           top.get("path") == "src/app.py" and top.get("positions") == [4, 5, 6], {"top": top})
        st, sf2 = post("search/files", {"id": pid, "query": "srcapp"})
        ck(checks, "file_search_path_fuzzy", st == 200
           and any(h["path"] == "src/app.py" for h in sf2.get("hits") or []))
        st, sf3 = post("search/files", {"id": pid, "query": "dep"})
        ck(checks, "file_search_skips_ignored_and_hidden",
           st == 200 and all(h["path"] != "node_modules/dep.js" for h in sf3.get("hits") or [])
           and all(".hidden" not in h["path"] for h in sf3.get("hits") or []))
        st, sf4 = post("search/files", {"id": pid, "query": "   "})
        ck(checks, "file_search_empty_400", st == 400)

        post("create", {"id": pid, "path": "", "name": "notes.md", "kind": "file"})
        post("write", {"id": pid, "path": "notes.md", "content": "# Notes\nA needle here and another Needle\nneedle42\n"})
        post("write", {"id": pid, "path": "node_modules/dep.js", "content": "const needle = 1;\n"})
        (proj_dir / "binary.dat").write_bytes(b"\x00\x01needle\x00binary\n")
        st, sc = post("search/content", {"id": pid, "query": "needle"})
        hits = (sc or {}).get("hits") or []
        paths = sorted({h["path"] for h in hits})
        ck(checks, "content_search_literal", st == 200 and sc.get("ok") is True
           and paths == ["notes.md", "src/app.py"] and sc.get("engine") in ("python", "ripgrep")
           and sc.get("truncated") is False and sc.get("message") == "",
           {"status": st, "paths": paths, "body_keys": list((sc or {}).keys()) if isinstance(sc, dict) else None})
        md_hits = [h for h in hits if h["path"] == "notes.md"]
        ck(checks, "content_search_hit_fields",
           any(h["line"] == 2 and h["col"] == 3 and "needle" in h["text"] for h in md_hits)
           and any(h["line"] == 3 and h["col"] == 1 for h in md_hits)
           and len(md_hits) == 2, {"md_hits": md_hits})
        ck(checks, "content_search_skips_binary_and_ignored",
           all(h["path"] not in ("binary.dat", "node_modules/dep.js") for h in hits)
           and (sc.get("skippedBinary") == 1 if sc.get("engine") == "python" else True))
        st, sc_cs = post("search/content", {"id": pid, "query": "Needle", "caseSensitive": True})
        ck(checks, "content_search_case_sensitive",
           st == 200 and sorted({h["path"] for h in sc_cs.get("hits") or []}) == ["notes.md"]
           and len(sc_cs.get("hits") or []) == 1)
        st, sc_re = post("search/content", {"id": pid, "query": r"needle\d+", "regex": True})
        ck(checks, "content_search_regex", st == 200 and [(h["path"], h["line"]) for h in sc_re.get("hits") or []] == [("notes.md", 3)])
        st, sc_bad = post("search/content", {"id": pid, "query": "(", "regex": True})
        ck(checks, "content_search_bad_regex_400", st == 400 and "regular expression is not valid" in (sc_bad.get("error") or ""))
        st, sc_inc = post("search/content", {"id": pid, "query": "needle", "include": "*.py"})
        ck(checks, "content_search_include_glob",
           st == 200 and sorted({h["path"] for h in sc_inc.get("hits") or []}) == ["src/app.py"])
        st, sc_exc = post("search/content", {"id": pid, "query": "needle", "exclude": "*.py, *.md"})
        ck(checks, "content_search_exclude_globs", st == 200 and (sc_exc.get("hits") or []) == [])
        st, sc_glob = post("search/content", {"id": pid, "query": "needle", "include": "src/**"})
        ck(checks, "content_search_glob_folder", st == 200
           and sorted({h["path"] for h in sc_glob.get("hits") or []}) == ["src/app.py"])
        st, sc_empty = post("search/content", {"id": pid, "query": ""})
        ck(checks, "content_search_empty_400", st == 400)

        # Content search returns every match: 5,000 matches, true total, no cut.
        post("create", {"id": pid, "path": "", "name": "many.txt", "kind": "file"})
        post("write", {"id": pid, "path": "many.txt", "content": "capword line\n" * 5000})
        st, sc_cap = post("search/content", {"id": pid, "query": "capword"})
        ck(checks, "content_search_all_5000_matches_true_total",
           st == 200 and len(sc_cap.get("hits") or []) == 5000 and sc_cap.get("total") == 5000
           and sc_cap.get("shown") == 5000 and sc_cap.get("truncated") is False
           and sc_cap.get("message") == "",
           {"status": st, "shown": len((sc_cap or {}).get("hits") or []),
            "total": (sc_cap or {}).get("total"), "msg": (sc_cap or {}).get("message")})
        post("delete", {"id": pid, "path": "many.txt"})

        # File-name search and model list_files list all 215 files (no 200 cap).
        many_dir = proj_dir / "many"
        many_dir.mkdir()
        for i in range(215):
            (many_dir / f"item-{i:03d}.txt").write_text("x", encoding="utf-8")
        st, sf_cap = post("search/files", {"id": pid, "query": "item-"})
        ck(checks, "file_search_returns_all_215",
           st == 200 and len(sf_cap.get("hits") or []) == 215 and sf_cap.get("truncated") is False
           and sf_cap.get("total") == 215 and sf_cap.get("message") == "",
           {"shown": len((sf_cap or {}).get("hits") or []), "total": (sf_cap or {}).get("total")})
        tl = ws.run_file_tool(pid, "list_files", {"path": "many"})
        ck(checks, "tool_list_files_lists_all_215",
           tl.get("ok") is True and tl.get("count") == 215 and tl.get("truncated") is False,
           {"count": tl.get("count"), "truncated": tl.get("truncated")})
        st, _r = post("delete", {"id": pid, "path": "many"})

        # ripgrep argument list (never a shell string) even when rg is not on PATH.
        rg = cw.rg_args("rg", "-needle", False, False, ["*.py"], ["*.min.js"])
        ck(checks, "rg_args_list_no_shell",
           isinstance(rg, list) and rg[0] == "rg" and "-F" in rg and "-i" in rg
           and "--" in rg and rg[rg.index("--") + 1] == "-needle" and "*.py" in rg and "!*.min.js" in rg
           and all(isinstance(x, str) for x in rg))

        # ---------- project state ----------
        st, r = post("state", {"id": pid, "openTabs": ["src/app.py", "notes.md"], "active": "src/app.py",
                               "sidebarWidth": 320, "sidebarCollapsed": True, "showHidden": True})
        st_g, state_g, _h = c.req("GET", f"/api/coding/state?id={pid}")
        ck(checks, "state_roundtrip", st == 200 and st_g == 200 and state_g.get("openTabs") == ["src/app.py", "notes.md"]
           and state_g.get("active") == "src/app.py" and state_g.get("sidebarWidth") == 320
           and state_g.get("sidebarCollapsed") is True and state_g.get("showHidden") is True)
        post("state", {"id": pid, "sidebarWidth": 9999})
        post("state", {"id": pid, "sidebarWidth": 10})
        st_g, state_g, _h = c.req("GET", f"/api/coding/state?id={pid}")
        ck(checks, "state_width_clamped_200_to_560", state_g.get("sidebarWidth") == 200)
        post("state", {"id": pid, "sidebarWidth": 9999})
        st_g, state_g, _h = c.req("GET", f"/api/coding/state?id={pid}")
        ck(checks, "state_width_clamped_max", state_g.get("sidebarWidth") == 560)
        st, r = post("state", {"id": pid, "openTabs": ["../escape.py"]})
        st2, r2 = post("state", {"id": pid, "sidebarCollapsed": "yes"})
        ck(checks, "state_validation", st == 400 and st2 == 400)

        # ---------- per-project memory ----------
        st_m, mem, _h = c.req("GET", f"/api/coding/memory?id={pid}")
        ck(checks, "memory_read_bubba_md", st_m == 200 and mem.get("exists") is True
           and mem.get("path") == "BUBBA.md" and "Project memory" in (mem.get("content") or "")
           and mem.get("session") == f"project:{pid}")
        FakeMemory.calls = []
        mem_text = "This project is a small Python demo.\nRun it with python src/app.py.\nKeep README.md short.\n"
        st, saved = post("memory", {"id": pid, "content": mem_text})
        mem_res = (saved or {}).get("memory") or {}
        ck(checks, "memory_save_file_and_row",
           st == 200 and saved.get("saved") is True and mem_res.get("saved") is True
           and mem_res.get("mode") == "saved" and mem_res.get("factId") == 101
           and (proj_dir / "BUBBA.md").read_text(encoding="utf-8") == mem_text,
           {"status": st, "body": saved})
        save_calls = [x for x in FakeMemory.calls if x["path"] == "/tools/memory_save"]
        ck(checks, "memory_row_uses_memory_save_tool",
           len(save_calls) == 1 and save_calls[0]["body"].get("session") == f"project:{pid}"
           and save_calls[0]["body"].get("source") == "coding-memory"
           and "small Python demo" in (save_calls[0]["body"].get("text") or "")
           and "BUBBA.md" in (save_calls[0]["body"].get("text") or "")
           and len(save_calls[0]["body"].get("facts") or []) == 1
           and "small Python demo" in save_calls[0]["body"]["facts"][0]
           and len(save_calls[0]["body"].get("text") or "") <= 8000
           and len(save_calls[0]["body"]["facts"][0]) <= 2000,
           {"calls": save_calls[:1]})
        st_g, state_g, _h = c.req("GET", f"/api/coding/state?id={pid}")
        ck(checks, "memory_fact_id_stored_in_state", state_g.get("memoryFactId") == 101)
        FakeMemory.calls = []
        mem_text2 = mem_text + "A new line was added.\n"
        st, saved2 = post("memory", {"id": pid, "content": mem_text2})
        mem_res2 = (saved2 or {}).get("memory") or {}
        upd_calls = [x for x in FakeMemory.calls if x["path"] == "/tools/memory_update"]
        ck(checks, "memory_save_updates_existing_row",
           st == 200 and mem_res2.get("mode") == "updated" and mem_res2.get("factId") == 101
           and len(upd_calls) == 1 and upd_calls[0]["body"].get("fact_id") == 101
           and "A new line was added" in (upd_calls[0]["body"].get("text") or "")
           and not any(x["path"] == "/tools/memory_save" for x in FakeMemory.calls)
           and (proj_dir / "BUBBA.md").read_text(encoding="utf-8") == mem_text2,
           {"calls": FakeMemory.calls, "memory": mem_res2})
        # Update fails (row gone): one new row is saved instead.
        FakeMemory.calls = []
        FakeMemory.state["fail_update"] = True
        st, saved3 = post("memory", {"id": pid, "content": mem_text2 + "Third line.\n"})
        FakeMemory.state["fail_update"] = False
        mem_res3 = (saved3 or {}).get("memory") or {}
        ck(checks, "memory_update_failure_falls_back_to_save",
           st == 200 and mem_res3.get("saved") is True and mem_res3.get("mode") == "saved"
           and mem_res3.get("factId") == 102
           and any(x["path"] == "/tools/memory_save" for x in FakeMemory.calls))
        # Long text clips the fact to 2,000 characters and the raw text to 8,000.
        # The update is made to fail so the clipped save payload is the one checked.
        FakeMemory.calls = []
        FakeMemory.state["fail_update"] = True
        long_text = "Long memory start.\n" + ("line of text " * 700)
        st, saved4 = post("memory", {"id": pid, "content": long_text})
        FakeMemory.state["fail_update"] = False
        save_long = [x for x in FakeMemory.calls if x["path"] == "/tools/memory_save"]
        ck(checks, "memory_text_clipped_for_service",
           st == 200 and len(save_long) == 1
           and len(save_long[0]["body"].get("text") or "") == 8000
           and len(save_long[0]["body"]["facts"][0]) == 2000)
        # Memory service unreachable: file is saved, note says the row was not saved.
        good_url = svc.upstreams["memory"]
        svc.upstreams["memory"] = f"http://127.0.0.1:{pick_port()}"
        st, down_res = post("memory", {"id": pid, "content": "Saved while memory is down.\n"})
        svc.upstreams["memory"] = good_url
        mem_down = (down_res or {}).get("memory") or {}
        ck(checks, "memory_down_keeps_file_and_says_so",
           st == 200 and (down_res or {}).get("saved") is True and mem_down.get("saved") is False
           and mem_down.get("mode") == "down" and "not running" in (down_res.get("note") or "").lower()
           and (proj_dir / "BUBBA.md").read_text(encoding="utf-8") == "Saved while memory is down.\n",
           {"status": st, "body": down_res})
        st, r = post("memory", {"id": pid, "content": "bad\u0000"})
        ck(checks, "memory_null_byte_refused", st == 400)

        # ---------- forget alpha at the end (files kept) ----------
        st, fg = c.post("/api/coding/projects/forget", {"id": pid})
        ck(checks, "forget_alpha_keeps_files", st == 200 and (proj_dir / "src" / "app.py").is_file()
           and (proj_dir / "BUBBA.md").is_file())
        # Pass 100b: mission config budgets and read-only file tool list live with the workspace config.
        ck(checks, "mission_config_and_readonly_tools",
           cw.MISSION_SOFT_CAP_STEPS == 30 and cw.MISSION_EXTRA_STEPS == 15
           and cw.MISSION_HARD_CAP_STEPS == 60 and cw.MISSION_CALL_TIMEOUT_S == 600
           and cw.MISSION_MAX_SECONDS == 14400
           and cw.READ_ONLY_FILE_TOOLS == ("list_files", "read_file", "file_info", "search_in_file", "search_files")
           and all(n in cw.FILE_TOOL_NAMES for n in cw.READ_ONLY_FILE_TOOLS)
           and len(cw.FILE_TOOL_NAMES) == 10)

        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"CODING WORKSPACE RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("CODING WORKSPACE ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        try:
            if server is not None:
                server.shutdown()
                server.server_close()
        except Exception:
            pass
        try:
            if fake_server is not None:
                fake_server.shutdown()
                fake_server.server_close()
        except Exception:
            pass
        for folder in (PARENT, TEST_DIR):
            try:
                if folder.exists():
                    shutil.rmtree(folder, ignore_errors=True)
            except Exception:
                pass
        for folder in (TEST_PROJECTS, TEST_PROJECTS.parent):
            try:
                if folder.is_dir() and not any(folder.iterdir()):
                    folder.rmdir()
            except Exception:
                pass
        res["finished"] = now()
        res["pass"] = bool(res.get("checks")) and not res.get("error") and all(
            v is True for v in (res.get("checks") or {}).values())
        if not res["pass"] and not res.get("traceback"):
            res["failure_summary"] = sg.check_failure_summary(res)
        failed = not res.get("pass")
        res["exit_code"] = 0 if res.get("pass") else 1
        text = "\n".join(lines) + "\n"
        for path, body in ((OUT_TXT, text), (OUT_JSON, json.dumps(res, indent=2, ensure_ascii=False))):
            copy = sg.write_log(path, body, failed=failed)
            if copy:
                log("FAILED_RUN_LOG: " + str(copy))
        passed = sum(1 for v in (res.get("checks") or {}).values() if v is True)
        total = len(res.get("checks") or {})
        log(f"checks passed {passed}/{total}")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
