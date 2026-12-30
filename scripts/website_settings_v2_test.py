#!/usr/bin/env python3
"""Pass 111 Settings v2, uploadable themes and agent roles test (light; no GPU).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a copy of config/ under tmp/, a temp data folder and no model calls. The real
config and website/data are never written. Temp files are removed at the end.

Checks:
  - top bar keeps Chat, Coding, Models, Agents and Settings only; Folders,
    Fine-tuner and Benchmarks live inside Settings in that order;
  - every config key appears in the page model; every row has a plain help line
    and typed control metadata (switch, number range, list rows, choices);
  - every setting saves back with its own value; bad values are refused with a
    message; Reset to default restores the shipped value;
  - theme upload: good file accepted, bad files rejected with a reason, scripts
    and links refused, built-in themes cannot be overwritten or deleted, a theme
    applies (client markers and boot script) and can be renamed and deleted;
  - each of the 14 role presets fills a template; a typed role is kept; role
    text has no product, project, person or path names; every built-in agent.md
    has the memory/J-Space/graph/extras section; editing an agent keeps its
    role-template text unless the text changes;
  - CSP unchanged, no inline script, real website/data untouched.

Writes logs/pass111-website-settings-v2-test.txt and .json.
"""
import http.client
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
import website_settings as ws  # noqa: E402
import theme_store as ths  # noqa: E402
import agent_hub as ah, banned_names_scan_test as bn  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass111-website-settings-v2-test.txt"
OUT_JSON = LOGS / "pass111-website-settings-v2-test.json"
TEST_DIR = bp.TEMP / f"_website_settings_v2_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
ROLE_NAMES = ["Brain", "Code", "Reviewer", "QA", "Critic", "User Tester", "Security",
              "Vulnerability Checker", "Researcher", "Planner", "Docs Writer", "Data Analyst",
              "Designer", "Debugger"]
BANNED = ["BubbaAI", "Bubba", "Qwen", "Ornith", "FreeDive", "a code editor", "the cloud API vendor",
          "the other chat app", "agents.md", "config/", "website/",
          "C:\\", "E:\\", "http://", "https://", *bn.BRAND_WORDS]
GENERAL_HEAD = "## Working with memory, J-Space, the graph and extras"
GOOD_THEME = ths.builtin_theme("sepia")
GOOD_THEME.update({"id": "warm-desk", "name": "Warm Desk", "description": "Warm test theme", "builtin": False})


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
    raise RuntimeError("could not pick a free test port")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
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

    def post(self, path, body=None, timeout=60):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:900]}", flush=True)


def snapshot(base):
    if not base.is_dir():
        return {}
    out = {}
    for p in sorted(base.rglob("*")):
        if p.is_file():
            out[p.relative_to(base).as_posix()] = p.stat().st_size
    return out


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 111 settings v2, themes and roles test started {res['started']} ===")
    servers = []
    real_before = snapshot(ROOT / "website" / "data")
    real_cfg_before = {p.name: p.read_bytes() for p in sorted((ROOT / "config").glob("*.json"))}
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted((ROOT / "config").glob("*.json")):
            if p.name in ("serving-auth.json",):
                continue
            shutil.copy2(p, TEST_CONFIG / p.name)

        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, temp config {TEST_CONFIG}")

        # ---------- top bar and moved pages ----------
        st_h, html, h_html = c.req("GET", "/")
        st_a, app_js, _ = c.req("GET", "/app.js")
        st_c, css, _ = c.req("GET", "/styles.css")
        st_b, boot_js, _ = c.req("GET", "/theme-boot.js")
        ck(checks, "page_loaded_csp", st_h == 200 and st_a == 200 and st_c == 200 and st_b == 200
           and h_html.get("content-security-policy") == CSP_EXPECTED)
        tab_ids = re.findall(r'<a class="tab" id="tab-([a-z]+)"', html)
        ck(checks, "topbar_five_tabs_and_home_link", tab_ids == ["chat", "coding", "models", "agents", "settings"] and 'id="home-link"' in html and 'href="#overview"' in html,
           {"tabs": tab_ids})
        order = [html.find(f'id="page-{x}"') for x in ("folders", "finetune", "benchmarks")]
        ck(checks, "moved_pages_in_settings_order",
           html.count('id="settings"') == 1 and all(x > html.find('id="settings"') for x in order)
           and order == sorted(order) and all(x > 0 for x in order), {"order": order})
        ck(checks, "moved_pages_controls_kept",
           all(x in html for x in ('id="folders-list"', 'id="folders-refresh"', 'id="ft-form"',
                                   'id="ft-start"', 'id="bm-summary"', 'id="bm-refresh"',
                                   'id="bm-progress"', 'id="folders"', 'id="finetune"', 'id="benchmarks"')))
        ck(checks, "old_links_route_to_settings_section",
           all(x in app_js for x in ("LEGACY_PAGES", "page-folders", "page-finetune", "page-benchmarks",
                                      "openSettingsPage", "hashchange"))
           and "folders: 'page-folders'" in app_js)
        ck(checks, "appearance_card_markers",
           all(x in html for x in ('id="settings-appearance"', 'id="theme-upload-file"', 'id="theme-preview"',
                                   'id="theme-save"', 'id="theme-list"', 'id="theme-note"'))
           and all(x in app_js for x in ("/api/themes/preview", "/api/themes/save", "/api/themes/rename",
                                         "/api/themes/delete", "loadThemes", "activateUploadedTheme",
                                         "renderThemePreview", "theme-btn-uploaded")))
        st_e, editor_js, h_e = c.req("GET", "/theme-editor.js")
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+=", html) and "javascript:" not in html.lower()
           and len(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)) == 0)
        ck(checks, "appearance_editor_markers",
           st_e == 200 and h_e.get("content-security-policy") == CSP_EXPECTED
           and '<script src="/theme-editor.js"></script>' in html
           and all(x in html for x in ('id="theme-editor"', 'id="theme-select"', 'id="theme-duplicate"',
                                       'id="theme-reset-all"', 'id="theme-revert"', 'id="theme-undo"',
                                       'id="theme-redo"', 'id="theme-mode-light"', 'id="theme-mode-dark"',
                                       'id="theme-copy-mode"', 'id="theme-page-select"', 'id="theme-contrast"',
                                       'id="theme-role-list"', 'id="theme-upload-font"', 'id="theme-upload-image"',
                                       'id="theme-image-role"', 'id="theme-import-folder"', 'id="theme-export"',
                                       'id="theme-role-search"'))
           and all(x in editor_js for x in ("schema.roles", "schema.groups", "themeSchema.pages",
                                            "schema.page_roles", "schema.image_targets", "schema.font_stacks",
                                            "/api/themes/validate", "/api/themes/upload-asset",
                                            "/api/themes/import", "/api/themes/export",
                                            "/api/themes/save", "/api/themes/duplicate",
                                            "/api/themes/rename", "/api/themes/delete", "themeApplyActive"))
           and "/api/themes/active" in app_js,
           {"status": st_e, "csp": h_e.get("content-security-policy")})
        role_keys = [r["name"] for r in ths.schema_public()["roles"]]
        hard_roles = [k for k in role_keys if (chr(34) + k + chr(34)) in editor_js or (chr(39) + k + chr(39)) in editor_js]
        ck(checks, "appearance_editor_schema_driven_safe",
           not hard_roles and "innerHTML" not in editor_js and "cssText" not in editor_js
           and "document.write" not in editor_js and "eval(" not in editor_js
           and "http://" not in editor_js and "https://" not in editor_js
           and "\"--" not in editor_js
           and all(x in css for x in (".theme-toolbar", ".theme-editor-grid", ".theme-role-row",
                                      ".theme-contrast-row", ".theme-mode-btn", "@media (max-width: 760px)")),
           {"hard_roles": hard_roles[:10]})
        ck(checks, "appearance_editor_has_upload_and_page_labels",
           all(x in editor_js for x in ("Differs from all pages", "Clear override", "Copied the ",
                                        "Uploaded font", "Uploaded image", "Contrast check"))
           and all(x in html for x in ("Undo", "Redo", "Upload WOFF2 font", "Import zip pack",
                                       "Import folder pack", "Export current theme as zip")))
        ck(checks, "theme_boot_handles_uploaded_theme",
           "theme:" in boot_js and "data-theme-mode" in boot_js and "data-theme-active" in boot_js
           and "getItem(CUSTOM_KEY)" not in boot_js and "theme.colors" not in boot_js
           and "setProperty" not in boot_js
           and "load" not in boot_js and "DOMContentLoaded" not in boot_js)
        ck(checks, "appearance_editor_page_image_upload_and_undo_safe",
           all(x in editor_js for x in ("Image roles apply to all pages", "state.themeSaved = themeClone(res.theme)",
                                        "themePushHistory();", "themeCleanPage", "theme-page-wallpaper",
                                        "themeSetPageWallpaper", "if (kind === 'image' && state.themePage)"))
           and "state.themeSaved.assets = themeClone(res.theme.assets)" not in editor_js
           and "state.themeDraft.modes[state.themeMode][roleName] = res.asset.id" not in editor_js
           and all(x in html for x in ('id="theme-page-wallpaper"', 'id="theme-page-wallpaper-label"')),
           {"saved_assign": "state.themeSaved.assets = themeClone" in editor_js,
            "old_role_line": "state.themeDraft.modes[state.themeMode][roleName] = res.asset.id" in editor_js,
            "wallpaper_picker": "theme-page-wallpaper" in html})
        ck(checks, "theme_system_mode_kept_on_page",
           "themeSwapHeadCss" in app_js
           and "(mode === 'light' || mode === 'dark' || mode === 'system') ? mode : 'light'" in app_js)
        ck(checks, "theme_preview_page_scope_and_hashchange",
           "shownPage === state.themePage" in editor_js
           and "shownPage === 'settings' && themeIsDirty()" in editor_js
           and "window.addEventListener('hashchange'" in editor_js)
        ck(checks, "theme_active_delete_and_reset_note",
           "await themeApplyActive('system')" in editor_js
           and editor_js.find("themeNote((res && res.note) || 'Active theme is now System.');")
           > editor_js.find("await loadThemeIntoEditor('system');"))
        ck(checks, "theme_bad_file_early_refusal",
           all(x in editor_js for x in ("themeFileExt", "themeFileHead",
                                         "SVG images are not allowed. Use PNG, JPEG or WebP.",
                                         "That file is not a valid zip pack.",
                                         "Fonts must be WOFF2 files (.woff2).")))
        ck(checks, "appearance_docs_do_not_claim_sliders",
           "number box with a slider" not in (ROOT / "vault" / "60 Website" / "Settings and appearance" / "Themes.md").read_text(encoding="utf-8")
           and "number box with a slider" not in (ROOT / "vault" / "60 Website" / "Trainer Website.md").read_text(encoding="utf-8")
           and "number box plus slider" not in (ROOT / "GamePlan" / "132b-theme-editor.md").read_text(encoding="utf-8")
           and "number boxes with sliders" not in (ROOT / "vault" / "60 Website" / "Trainer Website.md").read_text(encoding="utf-8"))

        # ---------- page model covers every config key ----------
        rows_by_id = {}
        raw_keys = {}
        for p in sorted(TEST_CONFIG.glob("*.json")):
            if p.name in ws.SKIP_FILES:
                continue
            doc = json.loads(p.read_text(encoding="utf-8"))
            for key, value in ws._walk(doc):
                raw_keys[f"{p.name}::{key}"] = value
        st_l, listed, _ = c.req("GET", "/api/settings")
        all_rows = [r for s in (listed.get("sections") or []) for r in s["settings"]]
        rows_by_id = {r["id"]: r for r in all_rows}
        missing = sorted(set(raw_keys) - set(rows_by_id))
        ck(checks, "every_config_key_in_page_model",
           st_l == 200 and not missing and len(all_rows) == len(raw_keys),
           {"missing": missing[:10], "rows": len(all_rows), "keys": len(raw_keys)})
        ck(checks, "every_row_has_help_and_typed_control",
           all(r.get("help") and r.get("label") and r.get("file") and not r["help"].startswith("Value for ")
               and (r["type"] != "bool" or "min" not in r)
               and (r["type"] not in ("int", "float") or ("min" in r and "max" in r))
               and (r["type"] != "list" or "item_type" in r)
               for r in all_rows),
           {"sample": [r for r in all_rows if r["type"] in ("int", "list", "bool")][:3]})
        ck(checks, "page_has_switch_range_list_markers",
           all(x in app_js for x in ("setting-switch", "setting-list", "setting-list-add",
                                     "setting-list-remove", "Reset to default", "row.min", "row.max"))
           and all(x in css for x in (".setting-switch", ".setting-list-row", ".theme-preview")))

        # ---------- every setting saves back its own value ----------
        save_fail = []
        t0 = time.time()
        for rid, row in rows_by_id.items():
            st_s, saved = c.post("/api/settings/save", {"id": rid, "value": row["value"]})
            if st_s != 200 or (saved.get("setting") or {}).get("value") != row["value"]:
                save_fail.append({"id": rid, "status": st_s, "error": saved.get("error")})
                if len(save_fail) >= 5:
                    break
        res["save_all_seconds"] = round(time.time() - t0, 2)
        ck(checks, "every_setting_saves_back", not save_fail, {"failed": save_fail, "secs": res["save_all_seconds"]})

        # ---------- bad values refused with a message ----------
        bad_cases = [
            ("website.json::service.host", "0.0.0.0", "127.0.0.1"),
            ("website.json::service.max_tokens", 0, "1 or more"),
            ("website.json::service.max_tokens", 9999999, "between"),
            ("coding.json::defaultAcceptanceMode", "reckless", "ask, ask_once, auto"),
            ("concurrency.json::resources.vramPct", 150, "between"),
            ("website.json::service.cache_prompt", "yes", "true or false"),
            ("website.json::chat_models", ["ok", ""], "model IDs"),
            ("website.json::tool_precedence", ["memory", "memory", "graph"], "memory, jspace and graph"),
            ("freedive.json::portCandidates", ["8090"], "port numbers"),
            ("browser.json::max_sessions", 0, "1 or more"),
        ]
        bad_results = {}
        for rid, bad, word in bad_cases:
            st_bad, resp = c.post("/api/settings/save", {"id": rid, "value": bad})
            bad_results[rid + "=" + str(bad)] = {"status": st_bad, "error": resp.get("error")}
        ck(checks, "bad_values_refused_with_message",
           all(v["status"] == 400 and v["error"] for v in bad_results.values())
           and any("127.0.0.1" in (v["error"] or "") for v in bad_results.values())
           and any("between" in (v["error"] or "") for v in bad_results.values()),
           bad_results)

        # ---------- reset to default ----------
        rid = "website.json::service.max_tokens"
        st_set, _ = c.post("/api/settings/save", {"id": rid, "value": 2048})
        st_rst, rst = c.post("/api/settings/reset", {"id": rid})
        disk = json.loads(cfg_path.read_text(encoding="utf-8"))
        ck(checks, "reset_to_default_restores_value",
           st_set == 200 and st_rst == 200 and (rst.get("setting") or {}).get("value") == 1024
           and (rst.get("setting") or {}).get("default") == 1024 and disk["service"]["max_tokens"] == 1024,
           {"status": st_rst, "error": rst.get("error"), "disk": disk["service"]["max_tokens"]})
        # Pass 133: every save and reset carries a plain restart hint, and the
        # page shows it plus asks before a reset. No-op FreeDive keys are gone.
        st_rn, saved_rn = c.post("/api/settings/save", {"id": "memory.json::service.port", "value": 8084})
        _fd_rows = [r["id"] for s in (c.req("GET", "/api/settings")[1].get("sections") or [])
                    for r in s["settings"] if str(r.get("id") or "").startswith("freedive.json::")]
        _fd_cfg = json.loads((TEST_CONFIG / "freedive.json").read_text(encoding="utf-8"))
        ck(checks, "settings_restart_note_and_noop_keys",
           st_rn == 200 and "restart" in (saved_rn.get("restart_note") or "").lower()
           and "restart" in (saved_rn.get("restart_note") or "").lower()
           and "restart" in (rst.get("restart_note") or "").lower()
           and "enabledDefault" not in _fd_cfg and "orchestratorHook" not in _fd_cfg
           and "enabledDefault" not in _fd_rows and "orchestratorHook" not in _fd_rows
           and "maxTurns" in _fd_cfg and "freedive.json::maxTurns" in _fd_rows
           and "restart_note" in app_js and "window.confirm('Reset '" in app_js
           and "Download example theme" in html and "theme-example" in html
           and "the slot list" in html,
           {"save_note": saved_rn.get("restart_note"), "reset_note": rst.get("restart_note"),
            "freedive_keys": sorted(_fd_cfg.keys())[:8]})

        # ---------- themes: list, validate, bad files, save, update, delete ----------
        st_t, tl, _h_t = c.req("GET", "/api/themes")
        ck(checks, "themes_builtins_listed",
           st_t == 200 and tl.get("builtins") == ["system", "light", "dark", "sepia", "midnight", "contrast"]
           and tl.get("themes") == [], {"themes": tl})
        st_p, pv = c.post("/api/themes/validate", {"theme": GOOD_THEME})
        ck(checks, "theme_good_file_preview_accepted",
           st_p == 200 and pv.get("ok") is True
           and (pv.get("theme") or {}).get("name") == "Warm Desk"
           and (pv.get("theme") or {}).get("modes", {}).get("light", {}).get("bg.canvas") == "#f4ead5"
           and (pv.get("theme") or {}).get("version") == 2
           and not (TEST_DATA / "themes" / "warm-desk").exists(),
           {"status": st_p, "errors": pv.get("errors"), "theme": pv.get("theme")})
        bad_themes = []
        t = json.loads(json.dumps(GOOD_THEME)); t["name"] = "<script>alert(1)</script>"
        bad_themes.append(("script value", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["description"] = "url(http://example.test/a.png)"
        bad_themes.append(("link value", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["name"] = "<b>X</b>"
        bad_themes.append(("html name", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["modes"]["light"]["bg.canvas"] = "#fff; body{}"
        bad_themes.append(("bad colour", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["modes"]["light"]["radius.md"] = "6"
        bad_themes.append(("bad length", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["modes"]["light"]["shadow.sm"] = "url(x)"
        bad_themes.append(("bad enum", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["modes"]["light"].pop("bg.canvas")
        bad_themes.append(("missing role", json.dumps(t)))
        t = json.loads(json.dumps(GOOD_THEME)); t["script"] = "alert(1)"
        bad_themes.append(("script key", json.dumps(t)))
        bad_themes.append(("not json", "{broken"))
        bad_theme_results = {}
        for label, raw in bad_themes:
            st_bt, resp = c.post("/api/themes/validate", {"data": raw})
            st_bs, resp2 = c.post("/api/themes/save", {"data": raw})
            bad_theme_results[label] = {"validate": st_bt, "save": st_bs,
                                        "error": (resp.get("errors") or [{}])[0].get("message") if isinstance(resp, dict) else None}
        ck(checks, "theme_bad_files_rejected_with_reason",
           all(v["validate"] == 400 and v["save"] == 400 and v["error"] for v in bad_theme_results.values()),
           bad_theme_results)
        ck(checks, "theme_bad_files_not_saved",
           not (TEST_DATA / "themes" / "warm-desk").exists(),
           {"exists": (TEST_DATA / "themes" / "warm-desk").exists()})

        st_sv, saved_t = c.post("/api/themes/save", {"theme": GOOD_THEME})
        theme = saved_t.get("theme") or {}
        tid = theme.get("id") or ""
        theme_file = TEST_DATA / "themes" / tid / "theme.json"
        st_r0, tl0, _ = c.req("GET", "/api/themes")
        disk_themes = tl0.get("themes") if isinstance(tl0, dict) else []
        ck(checks, "theme_good_file_saved",
           st_sv == 200 and tid == "warm-desk" and theme.get("name") == "Warm Desk"
           and theme_file.is_file() and len(disk_themes) == 1 and disk_themes[0].get("id") == tid,
           {"status": st_sv, "errors": saved_t.get("errors"), "theme_id": tid})
        st_ov, ov = c.post("/api/themes/save", {"id": "light", "theme": dict(GOOD_THEME, name="Cool")})
        st_ov2, ov2 = c.post("/api/themes/save", {"id": tid, "theme": dict(GOOD_THEME, name="Warm Desk 2")})
        ck(checks, "builtin_theme_and_duplicate_safe",
           st_ov == 400 and "built-in" in (((ov.get("errors") or [{}])[0].get("message")) or "").lower()
           and st_ov2 == 200 and (ov2.get("theme") or {}).get("name") == "Warm Desk 2",
           {"builtin": ov.get("errors"), "update": ov2.get("errors")})
        st_rn, rn = c.post("/api/themes/duplicate", {"id": "midnight", "name": "Midnight Copy"})
        ck(checks, "theme_rename_works",
           st_rn == 200 and (rn.get("theme") or {}).get("name") == "Midnight Copy"
           and (rn.get("theme") or {}).get("basedOn") == "midnight"
           and (TEST_DATA / "themes" / (rn.get("theme") or {}).get("id", "x") / "theme.json").is_file(),
           {"status": st_rn, "errors": rn.get("errors")})
        st_db, db = c.post("/api/themes/delete", {"id": "dark"})
        ck(checks, "builtin_theme_delete_refused",
           st_db == 400 and "built-in" in (((db.get("errors") or [{}])[0].get("message")) or "").lower()
           and (TEST_DATA / "themes" / "dark" / "theme.json").is_file(), {"errors": db.get("errors")})

        # Active theme CSS is linked in the head before paint.
        st_act, act = c.post("/api/themes/active", {"id": tid})
        st_h, html, _h = c.req("GET", "/")
        html = html.decode("utf-8") if isinstance(html, bytes) else html
        head = html.split("</head>", 1)[0] if isinstance(html, str) else ""
        mm = re.search(r'href="(/theme-css/[0-9a-f]{64}\.css)" data-theme-active="warm-desk"', head)
        css_body = b""
        if mm:
            st_cc, css_body, _ch = c.req("GET", mm.group(1))
        else:
            st_cc = 0
        ck(checks, "theme_applies_before_paint",
           st_act == 200 and bool(mm) and st_cc == 200
           and head.find("styles.css") < head.find("/theme-css/")
           and html.find("</head>") > html.find("/theme-css/")
           and "--paper: #f4ead5;" in (css_body.decode("utf-8") if isinstance(css_body, bytes) else css_body)
           and ':root[data-theme="dark"]' in (css_body.decode("utf-8") if isinstance(css_body, bytes) else css_body),
           {"active": st_act, "link": mm.group(0) if mm else None, "css": st_cc})

        st_dl, dl = c.post("/api/themes/delete", {"id": tid})
        st_t2, tl2, _h_t2 = c.req("GET", "/api/themes")
        ck(checks, "theme_delete_works",
           st_dl == 200 and not any(t.get("id") == tid for t in (tl2.get("themes") or []))
           and not (TEST_DATA / "themes" / tid).exists(),
           {"status": st_dl, "left": tl2.get("themes")})

        # Pass 132c: folder import escape refused and active theme mode saved with the theme
        st_fesc, r_fesc = c.post("/api/themes/import", {"folder": str(TEST_DIR)})
        st_fesc2, r_fesc2 = c.post("/api/themes/import", {"folder": "../escape"})
        st_msv, r_msv = c.post("/api/themes/save", {"theme": GOOD_THEME})
        st_mact, r_mact = c.post("/api/themes/active", {"id": "warm-desk", "mode": "dark"})
        st_mh, mh, _h_mh = c.req("GET", "/")
        mh = mh.decode("utf-8") if isinstance(mh, bytes) else mh
        ck(checks, "folder_import_escape_refused_and_mode_head",
           st_fesc == 400 and r_fesc.get("ok") is False
           and st_fesc2 == 400 and r_fesc2.get("ok") is False
           and st_msv == 200 and st_mact == 200 and r_mact.get("mode") == "dark"
           and '<html lang="en" data-theme-active="warm-desk" data-theme-mode="dark">' in mh,
           {"abs": [st_fesc, r_fesc.get("errors") if isinstance(r_fesc, dict) else None],
            "dotdot": st_fesc2, "active": [st_mact, r_mact.get("mode")]})
        c.post("/api/themes/active", {"id": "system", "mode": "system"})
        c.post("/api/themes/delete", {"id": "warm-desk"})

        # ---------- agent roles and templates ----------
        st_g, agents_res, _ = c.req("GET", "/api/agents")
        presets = {p["name"]: p["text"] for p in (agents_res.get("role_presets") or [])}
        ck(checks, "fourteen_role_presets_present",
           st_g == 200 and [p["name"] for p in (agents_res.get("role_presets") or [])] == ROLE_NAMES
           and (agents_res.get("role_names") or []) == ROLE_NAMES,
           {"names": list(presets)})
        sections_ok = True
        for name, text in presets.items():
            need = ["## Job", "## What to check", "## What not to do", "## How to report",
                    "## When to hand back", GENERAL_HEAD, f"Role: {name}"]
            if not all(x in text for x in need):
                sections_ok = False
        ck(checks, "role_preset_templates_have_all_sections", sections_ok)
        banned_hits = {}
        for name, text in presets.items():
            hits = [w for w in BANNED if w.lower() in text.lower()]
            if hits:
                banned_hits[name] = hits
        ck(checks, "role_text_has_no_product_project_or_path", not banned_hits, banned_hits)

        fill_ok = True
        fill_bad = {}
        for name in ROLE_NAMES:
            st_a, ares = c.post("/api/agents/save", {
                "id": "code", "role": name, "text": presets[name]})
            got = ares.get("agent") or {}
            if not (st_a == 200 and got.get("role") == name and got.get("is_template") is True
                    and got.get("text", "").strip() == presets[name].strip()):
                fill_ok = False
                fill_bad[name] = {"status": st_a, "error": ares.get("error"),
                                  "role": got.get("role"), "is_template": got.get("is_template")}
        ck(checks, "each_role_preset_fills_template", fill_ok, fill_bad)

        typed_text = ah.role_template("Field Bot", display_name="Code")
        st_ty, tyres = c.post("/api/agents/save", {"id": "code", "role": "Field Bot", "text": typed_text})
        ty = tyres.get("agent") or {}
        ck(checks, "typed_role_is_kept",
           st_ty == 200 and ty.get("role") == "Field Bot" and "Role: Field Bot" in (ty.get("text") or "")
           and GENERAL_HEAD in (ty.get("text") or ""),
           {"status": st_ty, "error": tyres.get("error"), "role": ty.get("role")})
        code_md = TEST_DATA / "agents" / "code" / "agents.md"
        before_text = code_md.read_text(encoding="utf-8")
        st_keep, keepres = c.post("/api/agents/save", {"id": "code", "model": "auto", "reasoning": "high"})
        kept = keepres.get("agent") or {}
        ck(checks, "edit_keeps_role_template_text",
           st_keep == 200 and kept.get("role") == "Field Bot" and kept.get("reasoning") == "high"
           and code_md.read_text(encoding="utf-8") == before_text,
           {"status": st_keep, "role": kept.get("role"), "reasoning": kept.get("reasoning")})

        builtin_ok = True
        missing_general = []
        for a in (agents_res.get("agents") or []):
            md_path = TEST_DATA / "agents" / a["id"] / "agents.md"
            text = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
            if GENERAL_HEAD not in text or GENERAL_HEAD not in (a.get("text") or ""):
                builtin_ok = False
                missing_general.append(a["id"])
        ck(checks, "builtin_agent_files_have_general_section", builtin_ok and len(agents_res.get("agents") or []) == 8,
           {"missing": missing_general})
        ck(checks, "agent_role_in_list_and_panel_markers",
           all(x in html for x in ('id="agents-role-input"', 'id="agents-role-list"', 'id="agents-role"'))
           and all(x in app_js for x in ("renderAgentsList", "agents-row-role", "fillAgentRoleList",
                                         "applyPresetRoleTemplate", "role: String(")))
        st_rs, rsres = c.post("/api/agents/reset", {"id": "code"})
        rsa = rsres.get("agent") or {}
        ck(checks, "agent_reset_restores_role_template_and_general",
           st_rs == 200 and rsa.get("role") == "Code" and rsa.get("is_template") is True
           and GENERAL_HEAD in (rsa.get("text") or ""), {"status": st_rs, "role": rsa.get("role")})

        ck(checks, "settings_restart_all_button_exists_and_bound",
           st_h == 200 and 'id="settings-restart-all"' in html
           and '>Restart all services</button>' in html
           and html.find('id="settings"') < html.find('id="settings-restart-all"')
           and "const restartAllBtn = $('#settings-restart-all');" in app_js
           and "restartAllBtn.addEventListener('click', handleKillWebsite);" in app_js,
           {"has_button": 'id="settings-restart-all"' in html,
            "bound": "$('#settings-restart-all')" in app_js})
        ck(checks, "stop_all_services_wording_and_plain_plate",
           st_a == 200 and "Kill website" not in html and "Kill website" not in app_js
           and "Stop all services refused" in app_js
           and "Stop all services did not finish" in app_js
           and "refused: [{ name: 'Stop all services'" in app_js
           and "This stops all services: the website, the front door and every local service. Continue?" in app_js
           and ">Stop all services</button>" in html
           and "4B + small helper that drafts" in html
           and "4B + drafter slot" not in html,
           {"old_in_app": "Kill website" in app_js, "old_in_html": "Kill website" in html,
            "plain_plate": "4B + small helper that drafts" in html})

        # ---------- no test leaked into real data or real config ----------
        ck(checks, "real_website_data_unchanged", snapshot(ROOT / "website" / "data") == real_before)
        ck(checks, "real_config_unchanged",
           {p.name: p.read_bytes() for p in sorted((ROOT / "config").glob("*.json"))} == real_cfg_before)

        passed = sum(1 for v in checks.values() if v)
        total = len(checks)
        res.update({"passed": passed, "total": total, "result": "PASS" if passed == total else "FAIL"})
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE SETTINGS V2 RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
