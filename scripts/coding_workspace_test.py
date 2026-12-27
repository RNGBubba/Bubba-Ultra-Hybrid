#!/usr/bin/env python3
"""Pass 98 coding workspace test (light; no GPU, no model, no stack port).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp data folder and a fake memory service on another temp port (the live
memory service on 8084 is never called, so no embed model loads). Test projects
are created under website/data/coding/test-projects and deleted at the end.

Checks:
  - project create, validation (names, parents), open folder, reopen, forget;
  - tree (folders, files, hidden toggle, ignored folders, link skip, entry cap);
  - read / write / create / rename / delete, folder rename and delete;
  - path escape refusals: .., absolute path, drive path, null byte, symlink or
    junction that points out of the project;
  - size caps: read 1 MB, write 2 MB, content search 1 MB file cap, 2,000 hits,
    200 file-name results; tree entry cap via a lowered constant;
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
OUT_TXT = LOGS / "coding-workspace-test.txt"
OUT_JSON = LOGS / "coding-workspace-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_coding_ws_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
OUTSIDE_DIR = TEST_DIR / "outside"
TEST_PROJECTS = bp.WEBSITE / "data" / "coding" / "test-projects"
PARENT = TEST_PROJECTS / RUN_ID
CSP_EXPECTED = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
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

    log(f"=== Pass 98 coding workspace test started {res['started']} ===")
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
        want_tabs = ["overview", "chat", "coding", "models", "services", "graph", "folders", "finetune", "benchmarks"]
        ck(checks, "page_200", st_html == 200 and "BubbaAI" in html)
        ck(checks, "tab_order_and_count_9", tab_ids == want_tabs, {"tabs": tab_ids})
        ck(checks, "tab_panels_present_once",
           all(html.count(f'id="{t}"') == 1 for t in want_tabs)
           and all(html.count(f'id="tab-{t}"') == 1 for t in want_tabs)
           and all(f'<section id="{t}"' in html and f'aria-labelledby="tab-{t}"' in html for t in want_tabs))
        tab_numbers = re.findall(r'<a class="tab" id="tab-[a-z]+"[^>]*><i>(\d+)</i>', html)
        ck(checks, "tab_numbers_01_to_09", tab_numbers == [f"{i:02d}" for i in range(1, 10)], {"numbers": tab_numbers})
        eyebrows = re.findall(r'<span class="eyebrow-line"></span>(?:Field note )?(\d+)', html)
        ck(checks, "eyebrow_numbers_match_tabs",
           eyebrows == ["01", "02", "03", "04", "05", "06", "07", "08", "09"], {"eyebrows": eyebrows})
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
            'id="cw-content-include"', 'id="cw-content-exclude"', "03 / Coding workspace")))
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
        ck(checks, "app_js_tabs_match", st_app == 200 and tabs_js_list == want_tabs, {"tabs": tabs_js_list})
        ck(checks, "app_js_coding_markers", all(x in app_js for x in (
            "/api/coding/", "initCoding", "window.BubbaCM", "cwPost('search/files'",
            "cwPost('search/content'", "/api/coding/memory?id=", "cwSaveActive", "cwRunContentSearch")))
        ck(checks, "app_js_csp_header", h_app.get("content-security-policy") == CSP_EXPECTED)
        ck(checks, "css_has_workspace_rules", st_css == 200 and all(x in css_text for x in (
            ".cw {", ".cw-strip", ".cw-side", ".cw-status", ".cw-tree", ".cw-tab")))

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
           and (lst.get("limits") or {}).get("readBytes") == cw.READ_MAX_BYTES
           and (lst.get("limits") or {}).get("writeBytes") == cw.WRITE_MAX_BYTES
           and (lst.get("limits") or {}).get("treeEntries") == 20000
           and (lst.get("limits") or {}).get("searchHits") == 2000)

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
        def post(path, body):
            return c.post("/api/coding/" + path, body)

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

        # ---------- size caps ----------
        (proj_dir / "big.txt").write_bytes(b"a" * (cw.READ_MAX_BYTES + 1))
        st, r = post("read", {"id": pid, "path": "big.txt"})
        ck(checks, "read_cap_1mb", st == 400 and "read limit" in (r.get("error") or "")
           and "too large" in (r.get("error") or "").lower(), {"status": st, "error": r.get("error")})
        (proj_dir / "big-search.txt").write_text(("x" * 100 + " needlebig\n") * (cw.CONTENT_FILE_MAX_BYTES // 100 + 10),
                                                  encoding="utf-8")
        st, r = post("search/content", {"id": pid, "query": "needlebig"})
        ck(checks, "content_search_skips_big_file", st == 200 and all(h["path"] != "big-search.txt" for h in r.get("hits") or []))
        (proj_dir / "big.txt").unlink()
        (proj_dir / "big-search.txt").unlink()

        ws_small = cw.CodingWorkspace(ROOT, TEST_DATA, lambda: f"http://127.0.0.1:{fake_port}")
        try:
            post("create", {"id": pid, "path": "", "name": "caps.txt", "kind": "file"})
            ws_small.write_file({"id": pid, "path": "caps.txt", "content": "x" * (cw.WRITE_MAX_BYTES + 1)})
            write_cap_direct = False
        except ValueError as exc:
            write_cap_direct = "write limit" in str(exc)
        ck(checks, "write_cap_2mb_direct", write_cap_direct)
        st, r = post("write", {"id": pid, "path": "caps.txt", "content": "x" * (cw.WRITE_MAX_BYTES + 1)})
        ck(checks, "write_cap_over_http_refused", st in (400, 413), {"status": st, "error": (r or {}).get("error") if isinstance(r, dict) else None})
        post("delete", {"id": pid, "path": "caps.txt"})
        ck(checks, "limits_documented",
           cw.READ_MAX_BYTES == 1_048_576 and cw.WRITE_MAX_BYTES == 2_000_000 and cw.TREE_MAX_ENTRIES == 20_000
           and cw.SEARCH_MAX_HITS == 2_000 and cw.FILE_SEARCH_MAX == 200 and cw.CONTENT_FILE_MAX_BYTES == 1_048_576)

        # Tree entry cap with a lowered limit for the test (restored right after).
        real_tree_cap = cw.TREE_MAX_ENTRIES
        try:
            cw.TREE_MAX_ENTRIES = 4
            st, tree_cap = post("tree", {"id": pid})
        finally:
            cw.TREE_MAX_ENTRIES = real_tree_cap
        ck(checks, "tree_entry_cap_truncates", st == 200 and tree_cap.get("truncated") is True
           and tree_cap.get("entries") == 4 and "first 4 entries" in (tree_cap.get("message") or ""))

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

        # Content search cap: 2,000 hits with the "showing the first 2000" line.
        post("create", {"id": pid, "path": "", "name": "many.txt", "kind": "file"})
        post("write", {"id": pid, "path": "many.txt", "content": "capword line\n" * 2100})
        st, sc_cap = post("search/content", {"id": pid, "query": "capword"})
        ck(checks, "content_search_cap_2000",
           st == 200 and len(sc_cap.get("hits") or []) == 2000 and sc_cap.get("truncated") is True
           and sc_cap.get("message") == "Showing the first 2000 matches.",
           {"status": st, "shown": len((sc_cap or {}).get("hits") or []), "msg": (sc_cap or {}).get("message")})
        post("delete", {"id": pid, "path": "many.txt"})

        # File-name cap: 215 files on disk, one search, 200 results.
        many_dir = proj_dir / "many"
        many_dir.mkdir()
        for i in range(215):
            (many_dir / f"item-{i:03d}.txt").write_text("x", encoding="utf-8")
        st, sf_cap = post("search/files", {"id": pid, "query": "item-"})
        ck(checks, "file_search_cap_200",
           st == 200 and len(sf_cap.get("hits") or []) == 200 and sf_cap.get("truncated") is True
           and sf_cap.get("total") == 215 and sf_cap.get("message") == "Showing the first 200 file names.",
           {"shown": len((sf_cap or {}).get("hits") or []), "total": (sf_cap or {}).get("total")})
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
