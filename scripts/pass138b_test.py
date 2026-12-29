#!/usr/bin/env python3
"""Pass 138b test: no model load, no GPU run; fakes and local GGUF headers only.

Covers:
  1. theme editor Advanced starts collapsed and saves the open/closed state;
  2. Off mode saves with chat prefs and makes no mode pick;
  3. Orchestrate purpose title, reason line and consent action;
  4. compact coding composer row at 1920, 1366 and 390 wide;
  5. GGUF metadata context reading, endpoint probe and known-spec fallback;
  6. per-model context limit saving, warnings and window trimming;
  7. per-mode model + context overrides;
  8. front-door config receives the chosen context value.

Writes logs/pass138b-test.txt and logs/pass138b-test.json.
"""
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)
TMP = ROOT / "tmp" / f"_pass138b_{os.getpid()}"

import front_door_config as fdc
import model_limits as mlm
import model_sources as msrc
import modes as bmodes
import model_sources_test as mst
import theme_store as tstore
import website_service as web

OUT_TXT = LOGS / "pass138b-test.txt"
OUT_JSON = LOGS / "pass138b-test.json"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    line = ("[PASS] " if cond else "[FAIL] ") + name
    if detail is not None and not cond:
        line += " :: " + str(detail)[:500]
    print(line, flush=True)


def main():
    lines = []
    checks = {}

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    res = {"started": now(), "checks": checks}
    log(f"=== Pass 138b test started {res['started']} ===")
    try:
        TMP.mkdir(parents=True, exist_ok=True)
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        te_js = (ROOT / "website" / "theme-editor.js").read_text(encoding="utf-8")
        svc_src = (SCRIPTS / "website_service.py").read_text(encoding="utf-8")

        # ---------- 1. Theme editor Advanced collapsed ----------
        adv_at = html.find('<details id="theme-advanced"')
        adv_tag = html[adv_at:html.find(">", adv_at) + 1] if adv_at >= 0 else ""
        adv_block = ""
        if adv_at >= 0:
            adv_end = html.find("</details>", adv_at)
            adv_block = html[adv_at:adv_end] if adv_end > adv_at else ""
        ck(checks, "advanced_details_closed_by_default",
           adv_at >= 0 and " open" not in adv_tag and "<summary>Advanced</summary>" in adv_block,
           {"tag": adv_tag})
        ck(checks, "advanced_keeps_same_fields_inside",
           all(x in adv_block for x in ('id="theme-upload-font"', 'id="theme-upload-image"',
                                        'class="theme-upload-row"',
                                        'id="theme-role-list"', 'id="theme-contrast"',
                                        'id="theme-image-role"', 'Upload WOFF2 font', 'Upload image',
                                        'Use image for')),
           {"len": len(adv_block)})
        ck(checks, "advanced_state_wiring_in_theme_editor_js",
           "/api/themes/editor-prefs" in te_js
           and "adv.open = !!(res && res.advanced_open)" in te_js
           and "addEventListener('toggle'" in te_js
           and "advanced_open: !!adv.open" in te_js)
        ts_dir = TMP / "themes-ts"
        ts_dir.mkdir(parents=True, exist_ok=True)
        store = tstore.ThemeStore(ts_dir)
        p0 = store.get_editor_prefs()
        p1 = store.save_editor_prefs({"advanced_open": True})
        p2 = store.get_editor_prefs()
        bad = store.save_editor_prefs({"advanced_open": "yes"})
        store2 = tstore.ThemeStore(ts_dir)  # simulated restart reads the same file
        p3 = store2.get_editor_prefs()
        p4 = store2.save_editor_prefs({"advanced_open": False})
        ck(checks, "editor_prefs_default_closed_saved_and_survives_restart",
           p0 == {"ok": True, "advanced_open": False}
           and p1.get("ok") is True and p1.get("advanced_open") is True
           and p2.get("advanced_open") is True and p3.get("advanced_open") is True
           and bad.get("ok") is False and bad.get("http_status") == 400
           and p4.get("advanced_open") is False,
           {"p0": p0, "p1": p1, "p2": p2, "bad": bad, "p3": p3, "p4": p4})
        ck(checks, "editor_prefs_routes_present",
           'path == "/api/themes/editor-prefs"' in svc_src
           and "service.themes.get_editor_prefs()" in svc_src
           and "service.themes.save_editor_prefs(body)" in svc_src)

        # ---------- 2. Off mode ----------
        ck(checks, "off_option_in_both_mode_pickers",
           html.count('<option value="off">') == 2
           and 'id="chat-mode"' in html and 'id="cw-chat-mode"' in html
           and "Off · no mode rules; your model and reasoning picks are used as they are" in html)

        class Stub:
            data_dir = TMP / "svc"
            def _mode_available_models(self):
                return ["bubba-4b", "bubba-9b", "bubba-9b-long", "bubba-4b-coding"]
            def _context_key_for_choice(self, app, mc, rr):
                return web.WebsiteService._context_key_for_choice(self, app, mc, rr)

        Stub.data_dir.mkdir(parents=True, exist_ok=True)
        stub = Stub()
        off_info = web.WebsiteService.resolve_mode_choice(stub, {"mode": "off"}, "hello")
        ck(checks, "off_mode_makes_no_pick_and_badge_says_off",
           off_info and off_info.get("off") is True and off_info.get("mode") == "off"
           and off_info.get("model") is None and off_info.get("applied") is False
           and off_info.get("badge", "").startswith("Mode Off")
           and "manual model and reasoning picks are used as they are" in off_info.get("badge", ""),
           off_info)
        ok_auto = web.WebsiteService.resolve_mode_choice(stub, {"mode": "auto"}, "debug this python code?")
        ck(checks, "auto_mode_still_picks_a_model",
           ok_auto and ok_auto.get("mode") in bmodes.MODES and ok_auto.get("model"),
           ok_auto)
        bad_mode = None
        try:
            web.WebsiteService.resolve_mode_choice(stub, {"mode": "E"}, "x")
        except ValueError as e:
            bad_mode = str(e)
        ck(checks, "bad_mode_still_rejected", bool(bad_mode), bad_mode)

        class PrefsStub:
            def __init__(self, base):
                self.chat_defaults_file = base / "chat-defaults.json"
                self.coding_chat_defaults_file = base / "coding-defaults.json"
                self._chat_lock = threading.Lock()
            def _check_chat_id(self, x, required=False):
                return None
        PrefsStub._read_defaults = web.WebsiteService._read_defaults
        PrefsStub._write_defaults = web.WebsiteService._write_defaults
        PrefsStub._normalize_prefs = web.WebsiteService._normalize_prefs
        pdir = TMP / "prefs"
        pdir.mkdir(parents=True, exist_ok=True)
        ps = PrefsStub(pdir)
        saved = web.WebsiteService.save_chat_prefs(ps, {"tab": "chat", "model": "bubba-4b",
                                                         "mode": "Off", "reasoning": "high",
                                                         "tool": "auto"})
        ps_restart = PrefsStub(pdir)
        again = web.WebsiteService.get_chat_prefs(ps_restart, "chat")
        ck(checks, "off_mode_saves_with_chat_and_survives_reload",
           saved.get("ok") is True and saved["prefs"].get("mode") == "off"
           and saved["defaults"].get("mode") == "off"
           and again["defaults"].get("mode") == "off"
           and again["defaults"].get("model") == "bubba-4b"
           and again["defaults"].get("reasoning") == "high",
           {"saved": saved, "again": again})
        saved_cw = web.WebsiteService.save_chat_prefs(ps, {"tab": "coding", "model": "bubba-4b-coding",
                                                           "mode": "off", "reasoning": "auto",
                                                           "tool": "auto"})
        ck(checks, "off_mode_saves_for_coding_too",
           saved_cw["prefs"].get("mode") == "off" and saved_cw["defaults"].get("mode") == "off",
           saved_cw.get("prefs"))
        ck(checks, "off_mode_skips_mode_rules_in_chat_and_coding",
           svc_src.count('not mode_info.get("off") and mode_info.get("mode") in bmodes.MODES') == 2
           and '"mode": "auto", "reasoning"' in svc_src)

        # ---------- 3. Orchestrate hover text + FreeDive note (Pass 139: works with FreeDive off) ----------
        purpose = "the project manager that directs the other agents"
        ck(checks, "orchestrate_enabled_with_hover_states_both_tabs",
           purpose in html and html.count(purpose) >= 2
           and 'id="chat-orchestrate" class="fd-toggle is-on" type="button"' in html
           and 'id="cw-orchestrate" class="fd-toggle is-on" type="button"' in html
           and 'disabled' not in html[html.find('id="chat-orchestrate"'):html.find('>Orchestrate</button>', html.find('id="chat-orchestrate"'))]
           and 'disabled' not in html[html.find('id="cw-orchestrate"'):html.find('>Orchestrate</button>', html.find('id="cw-orchestrate"'))]
           and html.count("Without FreeDive: files, code, commands and agents. With FreeDive: full control of the PC (screen, mouse, keyboard, apps).") >= 2)
        ck(checks, "orchestrate_freedive_add_note_and_action_both_tabs",
           all(x in html for x in ('id="chat-orchestrate-why"', 'id="cw-orchestrate-why"',
                                   'id="chat-freedive-on"', 'id="cw-freedive-on"'))
           and "FreeDive is off, and FreeDive turns off on every server restart." not in html
           and html.count("With FreeDive on, Orchestrate also gets full control of the PC (screen, mouse, keyboard, apps).") >= 2)
        ck(checks, "orchestrate_js_enables_button_and_uses_consent_dialog",
           ("orch.disabled = false;" in app_js
            and "orch.classList.add('is-on');" in app_js
            and "Without FreeDive: files, code, commands and agents. With FreeDive: full control of the PC" in app_js
            and "why.hidden = on;" in app_js
            and "fdById(key + '-orchestrate-why')" in app_js
            and "b.addEventListener('click', () => fdOpenConsent());" in app_js
            and "body: JSON.stringify({ on: true, consent: true, whole_screen_consent: !!wholeScreen, model })" in app_js
            and "fdTurnOn" in app_js))

        # ---------- 4. Compact coding composer row ----------
        form_at = html.find('id="cw-chat-form"')
        form_end = html.find("</form>", form_at)
        form_html = html[form_at:form_end] if form_at >= 0 else ""
        row_at = form_html.find('id="cw-main-row"')
        row_end = form_html.find("</div>", form_html.find('id="cw-chat-send"')) if row_at >= 0 else -1
        row_html = form_html[row_at:row_end + 6] if row_at >= 0 and row_end > row_at else ""
        more_at = form_html.find('id="cw-more"')
        more_html = form_html[more_at:form_html.find('</details>', more_at)] if more_at >= 0 else ""
        ck(checks, "coding_composer_main_row_only_mode_model_reasoning_send",
           row_at >= 0 and all(x in row_html for x in ('id="cw-chat-mode"', 'id="cw-chat-model"',
                                                       'id="cw-chat-thinking"', 'id="cw-chat-send"'))
           and len(row_html) < 2600
           and not any(x in row_html for x in ('id="cw-chat-project"', 'id="cw-chat-token-limit"',
                                               'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                               'id="cw-freedive-toggle"', 'id="cw-orchestrate"',
                                               'id="cw-chat-acceptance"', 'id="cw-browser-btn"',
                                               'id="cw-computer-btn"', 'id="cw-cmd-edit-toggle"'))
           and more_at >= 0 and all(x in more_html for x in ('id="cw-chat-project"', 'id="cw-chat-token-limit"',
                                                              'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                                              'id="cw-freedive-toggle"', 'id="cw-orchestrate"',
                                                              'id="cw-chat-acceptance"', 'id="cw-browser-btn"',
                                                              'id="cw-computer-btn"', 'id="cw-cmd-edit-toggle"',
                                                              'id="cw-chat-mode-hint"'))
           and 'id="cw-chat-reasoning-hint"' not in form_html,
           {"len": len(row_html)})
        ck(checks, "coding_composer_css_compact_main_row",
           ".cw-chat-form .cw-main-row { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.95fr) minmax(0, 0.95fr) auto auto;" in css
           and ".cw-chat-form .cw-main-row .cw-send { min-width: 54px;" in css
           and ".cw-more > summary { cursor: pointer;" in css
           and ".cw-side-panel .cw-chat-messages { min-height: 140px; }" in css)
        ck(checks, "coding_composer_phone_grid_and_tabs_keep_6",
           ".cw-chat-form .cw-main-row { grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.9fr) minmax(0, 0.9fr) auto auto; gap: 3px; }" in css
           and "repeat(6, minmax(0, 1fr))" in css)
        # Width checks are static: no fixed pixel width on the row, controls stay in a fluid grid.
        main_css = css[css.find(".cw-chat-form .cw-main-row"):css.find(".cw-chat-form .cw-main-row") + 1400]
        ck(checks, "coding_composer_no_fixed_width_controls_for_1920_1366_390",
           ".cw-chat-form .cw-main-row .composer-pick select" in css
           and "min-width: 0" in main_css and "width: 100%" in main_css
           and "max-width: none" in main_css)
        ck(checks, "coding_composer_other_controls_still_present",
           all(x in form_html for x in ('id="cw-chat-input"', 'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                        'id="cw-freedive-toggle"', 'id="cw-orchestrate"',
                                        'id="cw-chat-token-limit"', 'id="cw-chat-send"',
                                        'id="cw-chat-stop"', 'id="cw-chat-model-fit"')))

        # ---------- 5. GGUF metadata context reading ----------
        real_gguf = ROOT / "models" / "Qwen3.5-0.8B-Q4_K_M.gguf"
        real_scan = mlm.scan_gguf(real_gguf) if real_gguf.is_file() else {}
        ck(checks, "gguf_metadata_real_model_context",
           real_scan.get("ok") is True and real_scan.get("max") == 262144
           and real_scan.get("trained") == 262144 and real_scan.get("source") == "gguf-metadata"
           and "262,144" in real_scan.get("source_text", ""),
           real_scan)
        fake_gguf = TMP / "fake-model.gguf"
        mst.make_gguf(fake_gguf, arch="qwen35", name="Fake 138b", ctx=131072)
        fake_scan = mlm.scan_gguf(fake_gguf)
        ck(checks, "gguf_metadata_fake_file_context",
           fake_scan.get("ok") is True and fake_scan.get("max") == 131072
           and fake_scan.get("source") == "gguf-metadata",
           fake_scan)
        clamp = mlm.scan_gguf(fake_gguf, free_mib=4096, size_bytes=fake_gguf.stat().st_size)
        ck(checks, "gguf_context_clamped_to_loadable_vram_estimate",
           clamp.get("ok") is True and 4096 <= clamp.get("max", 0) < 131072
           and clamp.get("source") == "gguf-metadata+vram"
           and clamp.get("trained") == 131072 and clamp.get("max") == clamp.get("loadable"),
           clamp)
        no_ctx = TMP / "noctx.gguf"
        mst.make_gguf(no_ctx, arch="qwen35", ctx=None, include_ctx=False)
        nscan = mlm.scan_gguf(no_ctx)
        ck(checks, "gguf_without_context_key_reports_none",
           nscan.get("ok") is False and nscan.get("max") is None, nscan)
        shipped = mlm.scan_shipped(ROOT, "bubba-4b")
        ck(checks, "shipped_front_model_scan_reads_config_and_gguf",
           shipped.get("ok") is True and shipped.get("max") == 262144
           and "config/llama-swap.yaml" in shipped.get("source_text", ""),
           shipped)
        ck(checks, "shipped_context_table_matches_tracked_config",
           mlm._shipped_entries(ROOT).get("bubba-4b", {}).get("ctx") == 32768
           and mlm._shipped_entries(ROOT).get("bubba-9b-long", {}).get("ctx") == 262144)

        # ---------- 5b. Endpoint probe with a fake HTTP function ----------
        def fake_http(routes):
            calls = []
            def _http(method, url, body=None, timeout=5, headers=None):
                calls.append({"url": url, "headers": dict(headers or {})})
                for suffix, resp in routes.items():
                    if url.endswith(suffix):
                        return {"status": 200, "body": resp, "error": None}
                return {"status": 404, "body": None, "error": None}
            _http.calls = calls
            return _http

        h1 = fake_http({"/v1/models": {"data": [{"id": "other", "max_model_len": 8192},
                                               {"id": "m1", "max_model_len": 131072}]}})
        pr1 = mlm.probe_endpoint_context("http://127.0.0.1:9", "m1", key="super-secret-key", http=h1)
        ck(checks, "endpoint_probe_reads_models_list_field",
           pr1.get("ok") is True and pr1.get("max") == 131072
           and pr1.get("source") == "endpoint-probe"
           and "/v1/models" in pr1.get("source_text", "") and "max_model_len" in pr1.get("source_text", "")
           and "super-secret-key" not in json.dumps(pr1)
           and all(c["url"].startswith("http://127.0.0.1:9/v1/models") for c in h1.calls),
           {"probe": pr1, "calls": h1.calls})
        h2 = fake_http({"/v1/models": {"data": []}, "/props": {"default_generation_settings": {"n_ctx": 65536}}})
        pr2 = mlm.probe_endpoint_context("http://127.0.0.1:9/v1", "m2", http=h2)
        ck(checks, "endpoint_probe_falls_to_props_n_ctx",
           pr2.get("ok") is True and pr2.get("max") == 65536
           and "/props" in pr2.get("source_text", "")
           and any(c["url"].endswith("/props") for c in h2.calls), pr2)
        h3 = fake_http({})
        pr3 = mlm.probe_endpoint_context("http://127.0.0.1:9", "Qwen3.5-4B", http=h3)
        ck(checks, "endpoint_probe_empty_falls_back_to_known_spec_with_source",
           pr3.get("ok") is True and pr3.get("max") == 262144
           and pr3.get("source") == "known-spec" and "known spec" in pr3.get("source_text", ""),
           pr3)
        pr4 = mlm.probe_endpoint_context("http://127.0.0.1:9", "mystery-model-7", http=h3)
        ck(checks, "endpoint_probe_unknown_stays_none_not_invented",
           pr4.get("ok") is False and pr4.get("max") is None and pr4.get("source") == "none", pr4)
        h5 = fake_http({"/v1/models/m5": {"id": "m5", "context_length": 40000}})
        pr5 = mlm.probe_endpoint_context("http://127.0.0.1:9", "m5", http=h5)
        ck(checks, "endpoint_probe_single_model_route",
           pr5.get("ok") is True and pr5.get("max") == 40000
           and "/v1/models/m5" in pr5.get("source_text", ""),
           pr5)

        # ---------- 6. Per-model limits saving and applying ----------
        data_dir = TMP / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        info = {"max": 262144, "source": "gguf-metadata", "source_text": "GGUF metadata: 262,144 tokens trained"}
        rec = mlm.save_limit(data_dir, "front:bubba-4b", 32768, info=info)
        limits_file = data_dir / "model-sources" / "context-limits.json"
        loaded = mlm.load_limits(data_dir)
        ck(checks, "per_model_limit_saves_in_model_sources_store",
           limits_file.is_file() and loaded["front:bubba-4b"]["context"] == 32768
           and loaded["front:bubba-4b"]["max"] == 262144
           and msrc.owner_only_ok(limits_file),
           {"rec": rec, "loaded": loaded})
        ck(checks, "per_model_limit_key_forms",
           mlm.front_key("bubba-4b") == "front:bubba-4b"
           and mlm.local_key("um-1") == "local:um-1"
           and mlm.endpoint_key("http://127.0.0.1:9000", "m1") == "endpoint:http://127.0.0.1:9000/v1|m1"
           and mlm.endpoint_key("http://127.0.0.1:9000/v1/", "m1") == mlm.endpoint_key("http://127.0.0.1:9000", "m1"))
        over = mlm.save_limit(data_dir, "front:bubba-4b", 500000)
        ck(checks, "limit_above_max_allowed_with_plain_warning",
           over.get("context") == 500000 and over.get("max") == 262144
           and "above the scanned maximum" in mlm.above_max_warning(500000, 262144)
           and "may fail or cut off" in mlm.above_max_warning(500000, 262144)
           and mlm.above_max_warning(32000, 262144) == "",
           over)
        bad_key = bad_ctx = None
        try:
            mlm.save_limit(data_dir, "nope:1", 1000)
        except ValueError as e:
            bad_key = str(e)
        try:
            mlm.save_limit(data_dir, "front:bubba-4b", "many")
        except ValueError as e:
            bad_ctx = str(e)
        ck(checks, "bad_limit_inputs_rejected", bool(bad_key) and bool(bad_ctx), {"k": bad_key, "c": bad_ctx})
        mlm.save_limit(data_dir, "front:bubba-4b", 32768)
        mlm.save_limit(data_dir, "local:um-1", 2048)
        ws = web.WebsiteService
        s2 = Stub()
        s2.data_dir = data_dir
        ctx1, src1 = ws._turn_context_limit(s2, None, False, "bubba-4b", {"kind": "local"}, "bubba-4b")
        ctx2, src2 = ws._turn_context_limit(s2, None, False, "um-1", {"kind": "local", "user_model": True}, "um-1")
        ctx3, src3 = ws._turn_context_limit(s2, None, False, "bubba-9b", {"kind": "local"}, "bubba-9b")
        ck(checks, "per_model_limit_applies_to_front_and_local_choices",
           (ctx1, src1) == (32768, "front:bubba-4b") and (ctx2, src2) == (2048, "local:um-1")
           and ctx3 is None and src3 == "front:bubba-9b",
           {"front": (ctx1, src1), "local": (ctx2, src2), "none": (ctx3, src3)})
        msgs = [{"role": "system", "content": "You are Bubba."},
                {"role": "user", "content": "a" * 4000},
                {"role": "assistant", "content": "b" * 4000},
                {"role": "user", "content": "newest question"}]
        trimmed, new_max, winfo = mlm.apply_window(msgs, 2000, 4096)
        ck(checks, "window_trims_oldest_and_caps_output",
           winfo.get("applied") is True and winfo.get("trimmed") >= 1
           and trimmed[0]["role"] == "system" and trimmed[-1]["content"] == "newest question"
           and new_max == 500 and len(trimmed) < len(msgs),
           {"winfo": winfo, "max": new_max, "roles": [m["role"] for m in trimmed]})
        same_msgs, same_max, winfo2 = mlm.apply_window(msgs, None, 4096)
        ck(checks, "window_without_limit_changes_nothing",
           winfo2.get("applied") is False and same_msgs == msgs and same_max == 4096)
        # storage keys stay out of returned UI state (no endpoint secrets in keys)
        key_txt = json.dumps(mlm.load_limits(data_dir))
        ck(checks, "limits_store_has_no_secret_text", "super-secret-key" not in key_txt)

        # ---------- 7. Per-mode model and context ----------
        modes_saved = mlm.save_mode_overrides(data_dir, {"modes": {
            "A": {"model": "bubba-9b", "context": 65536},
            "C": {"model": "bubba-4b", "context": 4096},
        }})
        mlm.load_mode_overrides(data_dir)
        rA = bmodes.resolve_mode("A", ["bubba-4b", "bubba-9b", "bubba-9b-long"], overrides=modes_saved)
        rC = bmodes.resolve_mode("C", ["bubba-4b", "bubba-9b", "bubba-9b-long"], overrides=modes_saved)
        rB = bmodes.resolve_mode("B", ["bubba-4b", "bubba-9b", "bubba-9b-long"], overrides=modes_saved)
        ml = {m["id"]: m for m in bmodes.mode_list(modes_saved)}
        ck(checks, "mode_model_and_context_overrides_apply",
           rA["model"] == "bubba-9b" and rA["context_limit"] == 65536
           and rC["model"] == "bubba-4b" and rC["context_limit"] == 4096
           and rB["model"] == "bubba-9b" and rB["context_limit"] == 32768
           and ml["A"]["model"] == "bubba-9b" and ml["A"]["context_limit"] == 65536
           and ml["D"]["model"] == "bubba-9b-long" and ml["D"]["context_limit"] == 262144,
           {"A": rA.get("model"), "C": rC.get("model"), "B": rB.get("model")})
        stub.data_dir = data_dir
        svcA = web.WebsiteService.resolve_mode_choice(stub, {"mode": "A"}, "hello")
        ck(checks, "service_mode_resolution_uses_saved_override",
           svcA.get("model") == "bubba-9b" and svcA.get("context_limit") == 65536,
           {"model": svcA.get("model"), "ctx": svcA.get("context_limit")})
        ctxm, srcm = ws._turn_context_limit(s2, svcA, True, "auto", {"kind": "local"}, "bubba-9b")
        ck(checks, "mode_context_limit_wins_when_mode_applied",
           (ctxm, srcm) == (65536, "mode"), {"ctx": ctxm, "src": srcm})
        bad_mode_save = None
        try:
            mlm.save_mode_overrides(data_dir, {"modes": {"E": {"model": "x"}}})
        except ValueError as e:
            bad_mode_save = str(e)
        ck(checks, "bad_mode_override_rejected", bool(bad_mode_save), bad_mode_save)
        modes_file = data_dir / "model-sources" / "mode-models.json"
        ck(checks, "mode_overrides_stored_owner_only",
           modes_file.is_file() and msrc.owner_only_ok(modes_file)
           and mlm.load_mode_overrides(data_dir) == modes_saved)

        # ---------- 8. Front-door config receives the context value ----------
        base_cfg = ROOT / "config" / "llama-swap.yaml"
        base_text = base_cfg.read_text(encoding="utf-8")
        fd_data = TMP / "fd-data"
        fd_data.mkdir(parents=True, exist_ok=True)
        (fd_data / "model-sources").mkdir(parents=True, exist_ok=True)
        auth_dir = TMP / "fd-auth"
        auth_dir.mkdir(parents=True, exist_ok=True)
        mlm.save_limit(fd_data, "front:bubba-9b", 131072, info={"max": 262144, "source": "gguf-metadata"})
        prev = fdc.build_preview(ROOT, base_cfg, fd_data, auth_dir=auth_dir)
        ovr = {o["app_id"]: o for o in prev["overrides"]}
        ptext = prev["text"]
        cfg_now = base_cfg.read_text(encoding="utf-8")
        ck(checks, "front_door_config_gets_shipped_context_value",
           prev["generated"] is True and ovr.get("bubba-9b", {}).get("context") == 131072
           and ovr.get("bubba-9b", {}).get("kind") == "shipped"
           and "--ctx-size 131072" in ptext
           # Pass 140: mode B adds one 32768 copy back, modes C/D add two 262144 copies,
           # and modes A/B add one 8192 and one 32768 copy relative to the old preview.
           and ptext.count("--ctx-size 32768") == base_text.count("--ctx-size 32768")
           and ptext.count("--ctx-size 131072") == 1
           and ptext.count("--ctx-size 262144") == base_text.count("--ctx-size 262144") + 2
           and ptext.count("--ctx-size 8192") == 1
           and cfg_now == base_text,
           {"ovr": ovr.get("bubba-9b"), "gen": prev["generated"]})
        p1 = fdc.prepare_runtime_config_full(ROOT, auth_dir, base_cfg, fd_data)
        p2 = fdc.prepare_runtime_config_full(ROOT, auth_dir, base_cfg, fd_data)
        rt_path = Path(p1["path"])
        same = p1["signature"] == p2["signature"] and p1["text"] == p2["text"]
        mlm.save_limit(fd_data, "front:bubba-9b", 98304)
        p3 = fdc.prepare_runtime_config_full(ROOT, auth_dir, base_cfg, fd_data)
        ck(checks, "front_door_runtime_same_value_no_text_change_new_value_changes",
           same and p1["signature"] != p3["signature"]
           and "--ctx-size 98304" in p3["text"] and "--ctx-size 131072" not in p3["text"]
           and rt_path.is_file() and "--ctx-size 98304" in rt_path.read_text(encoding="utf-8"),
           {"sig1": p1.get("signature"), "sig3": p3.get("signature"), "path": str(rt_path)})
        # mapped local model uses the front-door context value in its generated entry
        um_gguf = TMP / "um.gguf"
        mst.make_gguf(um_gguf, arch="qwen35", name="User model", ctx=65536)
        (fd_data / "model-sources" / "registry.json").write_text(json.dumps({
            "models": {"um-1": {"id": "um-1", "name": "User model", "path": str(um_gguf),
                                "context": 8192, "tools": True,
                                "size_bytes": um_gguf.stat().st_size}}}), encoding="utf-8")
        (fd_data / "model-sources" / "model-map.json").write_text(json.dumps({
            "map": {"bubba-4b": {"kind": "local", "model": "um-1"}}}), encoding="utf-8")
        mlm.save_limit(fd_data, "front:bubba-4b", 20000)
        prev2 = fdc.build_preview(ROOT, base_cfg, fd_data, auth_dir=auth_dir)
        ovr2 = {o["app_id"]: o for o in prev2["overrides"]}
        ck(checks, "front_door_config_local_swap_uses_user_context",
           ovr2.get("bubba-4b", {}).get("kind") == "local"
           and ovr2.get("bubba-4b", {}).get("context") == 20000
           and ovr2.get("bubba-4b", {}).get("context_source") == "user"
           and prev2["text"].count("--ctx-size 20000") == 1
           and "um.gguf" in prev2["text"],
           {"ovr": ovr2.get("bubba-4b"), "count": prev2["text"].count("--ctx-size 20000")})

        # ---------- 9. UI + route markers ----------
        ck(checks, "context_ui_markers_in_html",
           all(x in html for x in ('id="model-context-list"', 'id="mode-model-list"',
                                   'id="model-context-note"', 'id="mode-model-note"',
                                   "A chosen limit sets only the raw input and output window of that model.",
                                   "Memory, the graph, J-Space and the multi-pass work stay on and carry work past the window.",
                                   "it may fail or cut off")))
        ck(checks, "context_ui_wiring_in_app_js",
           all(x in app_js for x in ("/api/context-limits", "/api/context-limits/scan",
                                     "/api/context-limits/save", "/api/model-modes/save",
                                     "ctxSuffixForSelect", "contextMaxForApp",
                                     "may fail or cut off", "cwRenderChatProjectPick")))
        ck(checks, "context_routes_present",
           all(x in svc_src for x in ('path == "/api/context-limits"',
                                      'path == "/api/context-limits/scan"',
                                      'path == "/api/context-limits/save"',
                                      'path == "/api/model-modes/save"',
                                      "service.context_limits_state()")))
        ck(checks, "modes_route_includes_off_and_overrides",
           '"off": {"id": "off", "name": "Off"}' in svc_src
           and "bmodes.mode_list(service._mode_overrides())" in svc_src)
    except Exception as e:
        import traceback
        traceback.print_exc()
        res["error"] = f"{type(e).__name__}: {e}"
        checks["no_unexpected_error"] = False
    finally:
        try:
            shutil.rmtree(TMP, ignore_errors=True)
        except Exception:
            pass
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res.update({"ended": now(), "passed": passed, "total": total})
    summary = f"pass138b_test: {passed}/{total} checks passed"
    log(summary)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
