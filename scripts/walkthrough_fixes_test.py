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
    # Pass 139: the secondary controls moved behind the closed More fold.
    markers = all(x in html for x in ('id="cw-chat-model"', 'id="cw-chat-thinking"',
                                      'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                      'id="cw-more"', 'class="cw-more-body"'))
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


def _node(js, idx=0):
    node = shutil.which("node")
    if not node:
        return None, "node is not installed"
    path = TEST_DIR / f"harness_{os.getpid()}_{idx}.js"
    path.write_text(js, encoding="utf-8")
    try:
        p = subprocess.run([node, str(path)], capture_output=True, text=True, timeout=30)
    except Exception as e:
        return None, str(e)
    return (p.stdout.strip() if p.returncode == 0 else None), (p.stderr.strip() if p.returncode else "")


def _js_between(js, start, end):
    a = js.find(start)
    if a < 0:
        return ""
    b = js.find(end, a + len(start))
    return js[a:b] if b > a else js[a:]


def settings_rows(c):
    st, data, _h = c.req("GET", "/api/settings")
    if st != 200 or not isinstance(data, dict):
        return []
    return [r for sec in (data.get("sections") or []) for r in (sec.get("settings") or [])]


def check_f1_form(checks, c, js):
    seg = _js_between(js, "function pbFormPick(", "function pbRunResumeTarget(")
    app_path = TEST_DIR / "served_app.js"
    app_path.write_text(js, encoding="utf-8")
    js_test = (
        "const fs=require('fs');\n"
        f"const src=fs.readFileSync({json.dumps(str(app_path))},'utf8');\n"
        "const a=src.indexOf('function pbFormPick('), b=src.indexOf('function pbRunResumeTarget(',a);\n"
        "const code=src.slice(a,b);\n"
        "const f=(new Function(code+'\\nreturn {pbFormPick,pbItemCount,pbSizePickText};'))();\n"
        "const out={\n"
        " stored:f.pbFormPick({runs:[{benchmark:'gpqa_diamond',size:'quick'}]},null,{bench:'bfcl_style',size:'quick'}),\n"
        " latest:f.pbFormPick({runs:[{benchmark:'gpqa_diamond',size:'quick'}]},null,{}),\n"
        " active:f.pbFormPick({runs:[{run_id:'pb-x',benchmark:'bfcl_style',size:'quick'},{benchmark:'gpqa_diamond',size:'full'}]},{kind:'public_bench',run_id:'pb-x',state:'paused'},{bench:'gpqa_diamond',size:'full'}),\n"
        " quick:f.pbSizePickText({items:12,quick_n:6,public_suite:true},'quick'),\n"
        " full:f.pbSizePickText({items:12,quick_n:6,public_suite:true},'full'),\n"
        " std:f.pbSizePickText({items:198,quick_n:100},'quick')\n};\n"
        "console.log(JSON.stringify(out));\n"
    )
    out, err = _node(js_test, 1)
    try:
        got = json.loads(out) if out else {}
    except Exception:
        got = {}
    node_ok = (got.get("stored") == {"bench": "bfcl_style", "size": "quick"}
               and got.get("latest") == {"bench": "gpqa_diamond", "size": "quick"}
               and got.get("active") == {"bench": "bfcl_style", "size": "quick"}
               and got.get("quick") == "Quick sample: 6 of 12 items"
               and got.get("full") == "Full set: all 12 of 12 items"
               and got.get("std") == "Quick sample: 100 of 198 items")
    markers = [
        "const formPick = pbFormPick(state.pb || {}, state.bmProgress, pbReadRunForm())",
        "if (formPick.bench && choices.has(formPick.bench)) runSel.value = formPick.bench",
        "if (sizeSel) sizeSel.value = formPick.size",
        "pbSaveRunForm(id === 'pb-run-bench' ? { bench: node.value } : { size: node.value })",
        "pbSaveRunForm({ bench: body.benchmark || '', size: body.size || 'quick' })",
        "const countText = pbSizePickText(b, size)",
    ]
    has_markers = all(m in js for m in markers) and bool(seg)
    ck(checks, "public_form_refresh_keeps_suite_and_count", node_ok and has_markers,
       {"node_ok": node_ok, "got": got, "err": err, "markers": has_markers})


def check_f2_f4_help(checks, rows):
    by_id = {r.get("id"): r for r in rows}
    url_helps = {}
    f2_ok = True
    for name in ("graph", "jspace", "memory"):
        row = by_id.get(f"website.json::upstreams.{name}") or {}
        h = str(row.get("help") or "").strip()
        url_helps[name] = h
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", h) if s.strip()]
        if not (h.lower().startswith("base url")
                and name.replace("jspace", "j-space") in h.lower()
                and "service" in h.lower()
                and "prompt text" not in h.lower()
                and len(sentences) == 1 and h.endswith(".")):
            f2_ok = False
    for name in ("graph", "jspace", "memory"):
        row = by_id.get(f"{name}.json::service.port") or {}
        h = str(row.get("help") or "").lower()
        if "localhost" not in h and "loopback" not in h:
            f2_ok = False
        if "website" in h:
            f2_ok = False
    ck(checks, "url_help_says_what_field_is", f2_ok, {"url_helps": url_helps})

    bad_suffix = [r.get("id") for r in rows if "; it is " in str(r.get("help") or "").lower()]
    bad_generic = [r.get("id") for r in rows
                   if " setting for " in str(r.get("help") or "").lower()
                   or "whether " in str(r.get("help") or "").lower()
                   and " is on for " in str(r.get("help") or "").lower()
                   or not str(r.get("help") or "").strip().endswith(".")]
    models_dir = str((by_id.get("finetune.json::models_dir") or {}).get("help") or "")
    ok = (len(rows) >= 500 and not bad_suffix and not bad_generic and "model files" in models_dir.lower()
          and "models dir setting" not in models_dir.lower())
    ck(checks, "settings_help_no_generated_suffix_or_generic_rows", ok,
       {"rows": len(rows), "suffix": bad_suffix[:10], "generic": bad_generic[:10], "models_dir": models_dir})


def check_f3_chip(checks, js):
    attach = _js_between(js, "function cwAttachActive() {", "  if (empty) empty.hidden = true;")
    remap = _js_between(js, "function cwRemapPathList(", "function cwPromptRename(")
    delete = _js_between(js, "function cwConfirmDelete(", "/* ----- per-project memory ----- */")
    refresh = _js_between(js, "async function cwRefreshTabsFromChanges(", "async function cwSendCodingChat(")
    ok = ("cwRenderContextChip();" in attach
          and "cwRenderContextChip();" in remap
          and "cwRenderContextChip();" in delete
          and "c.action === 'rename'" in refresh and "c.oldPath" in refresh
          and "c.action === 'delete'" in refresh
          and "CW.openTabs = CW.openTabs.filter" in refresh
          and "if (!CW.active || !CW.diffOpen) cwAttachActive();" in refresh)
    ck(checks, "coding_context_chip_clears_on_delete_and_follows_rename", ok,
       {"attach": "cwRenderContextChip();" in attach, "remap": "cwRenderContextChip();" in remap,
        "delete": "cwRenderContextChip();" in delete, "refresh": bool(refresh)})


def check_f5_copy(checks, html, js):
    bad = [x for x in ("in 02 Chat", "in 03 Coding", "as 04 Models", "02 Chat or 03 Coding") if x in html]
    ok = (not bad and "in Chat or Coding" in html and "as Models" in html
          and "available in Chat, Coding, missions" in html)
    ck(checks, "copy_no_stale_tab_numbers", ok, {"bad": bad})


def check_f6_paused_stop(checks, svc, js):
    bm = svc.benchmarks
    rid = "pb-20261227-120000-abc125"
    orig_runs_dir = bm.public_runs_dir
    bm.public_runs_dir = TEST_DIR / "public-runs"
    d = bm.public_runs_dir / rid
    d.mkdir(parents=True, exist_ok=True)
    rec = {
        "format": "bubba-public-bench-v1", "run_id": rid, "kind": "public_bench", "state": "paused",
        "benchmark": "gpqa_diamond", "size": "quick", "items_done": 3, "items_total": 10,
        "correct": 2, "model": "bubba-test", "variant": "base", "configuration": "model_only",
        "date": "2026-12-27", "created": "2026-12-27T12:00:00", "updated": "2026-12-27T12:01:00",
        "remaining": 7, "error": None, "score": None, "label": "Test paused run",
        "sampling": {"temperature": 0, "seed": 42, "max_tokens": 1024}, "context": {"note": "test"},
        "scorer": {"name": "test", "version": "1"}, "dataset": {"revision": "test", "manifest_sha256": "abc"},
        "thinking": True, "quant_note": "test", "project_commit": "test",
    }
    (d / "run.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    prog = {"run_id": rid, "kind": "public_bench", "state": "paused", "error": None,
            "pause_requested": False, "stop_requested": False, "active_mode": "",
            "modes": [{"id": "A", "state": "paused"}], "public": {"remaining": 7, "state": "paused", "items_done": 3, "items_total": 10}}
    (d / "progress.json").write_text(json.dumps(prog, indent=2), encoding="utf-8")
    orig = bm._public_stop_unload
    calls = []
    def fake_unload(wait_s=None):
        calls.append(wait_s)
        return {"confirmed_clear": True, "running_after": [], "waited_s": 0.0, "post_ok": True,
                "post_status": 200, "gpu_ok": True, "note": "fake unload for test"}
    bm._public_stop_unload = fake_unload
    try:
        res = bm.public_control({"action": "stop", "run_id": rid})
    finally:
        bm._public_stop_unload = orig
        bm.public_runs_dir = orig_runs_dir
    saved = json.loads((d / "run.json").read_text(encoding="utf-8"))
    saved_prog = json.loads((d / "progress.json").read_text(encoding="utf-8"))
    shutil.rmtree(TEST_DIR / "public-runs", ignore_errors=True)
    backend_ok = (res.get("ok") is True and res.get("stopped") is True and res.get("state") == "stopped"
                  and saved.get("state") == "stopped" and saved_prog.get("state") == "stopped"
                  and saved_prog.get("modes", [{}])[0].get("state") == "stopped"
                  and saved.get("remaining") == 7 and len(calls) == 1
                  and "7 of 10 problems were left" in str(saved.get("error") or ""))
    sync = _js_between(js, "function pbSyncRunControls() {", "async function pbControlRun(")
    ctl = _js_between(js, "async function pbControlRun(", "async function pbResumeRun(")
    ui_ok = ("const canStop = (going || paused)" in sync
             and "const paused = Boolean(p && p.kind === 'public_bench' && p.state === 'paused');" in ctl
             and "if (!running && !(action === 'stop' && paused))" in ctl
             and "Stop this paused run" in sync)
    ck(checks, "paused_public_stop_backend_and_ui", backend_ok and ui_ok,
       {"backend_ok": backend_ok, "ui_ok": ui_ok, "res": {k: res.get(k) for k in ("ok", "stopped", "state", "message", "error")},
        "saved_state": saved.get("state"), "progress_state": saved_prog.get("state"), "calls": len(calls)})


def check_f7_confirm(checks, js):
    theme_ok = ("cwOpenConfirm({" in _js_between(js, "del.addEventListener('click', () => {", "el('span', { class: 'theme-row-meta' }")
               and "title: 'Delete theme " in js)
    skill_ok = ("cwOpenConfirm({" in _js_between(js, "if (delBtn) delBtn.addEventListener('click', () => {", "const resetBtn = document.getElementById('skills-reset')")
                and "title: 'Delete skill " in js)
    mcp_ok = ("cwOpenConfirm({" in _js_between(js, "const delBtn = document.getElementById('mcp-delete');", "let settingsSearchTimer = null;")
              and "title: 'Delete tool server " in js)
    ck(checks, "destructive_delete_confirm_dialogs", theme_ok and skill_ok and mcp_ok,
       {"theme": theme_ok, "skills": skill_ok, "mcp": mcp_ok})


def check_f8_hint(checks, html, root):
    m = re.search(r'<p class="ft-hint" id="ft-auto-merge-note">(.*?)</p>', html, re.S)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip() if m else ""
    words = len(text.split())
    sentences = len([s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()])
    vault_text = ""
    vp = root / "vault" / "60 Website" / "Trainer Website.md"
    if vp.is_file():
        vault_text = vp.read_text(encoding="utf-8")
    ok = (bool(text) and words <= 40 and sentences <= 2 and "snapshot" in text.lower()
          and "real" in text.lower() and "dry run" in text.lower() and "failed" in text.lower()
          and "stopped" in text.lower() and "backups/auto-merge" in vault_text)
    ck(checks, "auto_merge_hint_two_short_sentences", ok,
       {"found": bool(text), "words": words, "sentences": sentences, "text": text,
        "vault_detail": "backups/auto-merge" in vault_text})


def check_f9_theme_error(checks, c):
    st, data, _h = c.post("/api/themes/preview", {"data": "{not valid json"})
    msg = str((data or {}).get("error") or "") if isinstance(data, dict) else ""
    low = msg.lower()
    ok = (st != 200 and msg.startswith("That file is not valid JSON.")
          and "parser" not in low and "expecting" not in low and "line 1" not in low and "char" not in low)
    ck(checks, "bad_theme_json_plain_message", ok, {"status": st, "msg": msg})


def check_f10_folders(checks, js):
    ok = (". = the install folder" in js
          and "key === 'root' && String(f.value || '') === '.'" in js)
    ck(checks, "folders_root_dot_explained", ok, {"dot_text": ". = the install folder" in js})


def check_f11_preset_note(checks, svc, js, app_path):
    orig_open = ws._local_port_open
    ws._local_port_open = lambda port, timeout=0.3: int(port) == 8080
    try:
        scan = svc.settings.scan({})
    finally:
        ws._local_port_open = orig_open
    llama = next((p for p in (scan.get("presets") or []) if p.get("id") == "llamacpp"), {})
    note = str(llama.get("note") or "")
    backend_ok = (llama.get("busy") is True and llama.get("alt_port") == 8093
                  and "8093" in note and "Port 8080 is in use" in note)
    js_test = (
        "const fs=require('fs');\n"
        f"const src=fs.readFileSync({json.dumps(str(app_path))},'utf8');\n"
        "const a=src.indexOf('function presetStatusText('), b=src.indexOf('async function addPreset(',a);\n"
        "const fn=(new Function(src.slice(a,b)+'\\nreturn presetStatusText;'))();\n"
        "console.log(JSON.stringify({a:fn('Port 8080 is in use (our llama-swap front door). Use 8093 instead.'),b:fn('Port 8080 is in use (our llama-swap front door). Use port 8093 instead.')}));\n"
    )
    out, err = _node(js_test, 2)
    try:
        got = json.loads(out) if out else {}
    except Exception:
        got = {}
    ui_ok = (got.get("a") == "Port 8080 is in use (our llama-swap front door)."
             and got.get("b") == "Port 8080 is in use (our llama-swap front door)."
             and "presetStatusText(p.note)" in js and "presetStatusText(rawMsg)" in js)
    ck(checks, "preset_scan_use_instead_not_repeated", backend_ok and ui_ok,
       {"backend_ok": backend_ok, "ui_ok": ui_ok, "note": note, "got": got, "err": err})


def check_f12_empty_send(checks, js):
    chat = _js_between(js, "async function sendChat(", "  if (handleLeadingCommand('chat', text)) return;")
    coding = _js_between(js, "async function cwSendCodingChat() {", "  if (handleLeadingCommand('coding', text)) return;")
    agents = _js_between(js, "const form = document.getElementById('agents-chat-form');", "const metaEl = document.getElementById('agents-chat-meta');")
    ok = ("function emptySendPrompt(input)" in js and "'Type a message first.'" in js
          and "emptySendPrompt($('#chat-input'))" in chat
          and "emptySendPrompt(input)" in coding and "emptySendPrompt(input)" in agents
          and "typeof input.focus === 'function'" in js)
    ck(checks, "empty_send_shows_prompt", ok,
       {"chat": "emptySendPrompt" in chat, "coding": "emptySendPrompt" in coding, "agents": "emptySendPrompt" in agents})


def check_f13_errors(checks, c, js):
    cases = [
        ("skills", "/api/skills", {"name": "", "description": "", "instructions": ""}, "Skill name is required"),
        ("mcp", "/api/mcp", {}, "Server name is required"),
        ("theme", "/api/themes/rename", {"id": "missing-theme", "name": ""}, "New theme name is required"),
        ("folders", "/api/paths", {"key": "root", "path": str(TEST_DIR / "no-such-root-125")}, "Root folder does not exist"),
    ]
    got = {}
    ok = True
    for name, path, body, expect in cases:
        st, data, _h = c.post(path, body)
        msg = str((data or {}).get("error") or "") if isinstance(data, dict) else ""
        got[name] = {"status": st, "msg": msg}
        if not (st != 200 and msg[:1].isupper() and expect in msg):
            ok = False
    ui_ok = ("function sentenceCase(text)" in js and "sentenceCase(data && data.error" in js
             and "run(s) on disk" not in js
             and "state.bmRuns.length === 1 ? 'run' : 'runs'" in js)
    ck(checks, "errors_sentence_case_and_plural", ok and ui_ok, {"cases": got, "ui_ok": ui_ok})


def check_c1_badge(checks, html):
    m = re.search(r'<span id="agents-badge"[^>]*>', html)
    tag = m.group(0) if m else ""
    # Pass 133: neutral template wording; the old alarm badge is hidden and empty.
    ok = ('title="Some agents use the shipped template"' in tag
          and 'aria-label="Some agents use the shipped template"' in tag
          and "hidden" in tag and ">!</span>" not in html
          and "template text" not in tag.lower())
    ck(checks, "agents_badge_label_matches_tooltip", ok, {"tag": tag})


def check_c4_header_css(checks, css):
    blocks = re.findall(r"@media \(max-width: 560px\)\s*\{(.*?)\n\}", css, re.S)
    block = next((b for b in blocks if ".brand-text small" in b and ".topbar-status" in b), "")
    compact = (block and ".topbar { padding: 7px 10px 6px; gap: 5px 6px; }" in block
               and ".brand { gap: 3px; }" in block
               and ".brand-text small { font-size: 7px; letter-spacing: 0.01em; margin-top: 2px; }" in block
               and ".topbar-status { gap: 2px; flex-wrap: nowrap; }" in block
               and ".pill { padding: 2px 3px; font-size: 8.5px; gap: 3px; }" in block
               and ".kill-btn { padding: 3px 4px; font-size: 8.5px; }" in block
               and "font-size: 8px" not in block)
    ck(checks, "mobile_header_compact_css_guard", bool(compact),
       {"block": block[:600]})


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
        st_js, js, _h = c.req("GET", "/app.js")
        js = js if st_js == 200 and isinstance(js, str) else ""
        rows = settings_rows(c)
        check_f1_form(checks, c, js)
        check_f2_f4_help(checks, rows)
        check_f3_chip(checks, js)
        check_f5_copy(checks, html if st_html == 200 else "", js)
        check_f6_paused_stop(checks, svc, js)
        check_f7_confirm(checks, js)
        check_f8_hint(checks, html if st_html == 200 else "", ROOT)
        check_f9_theme_error(checks, c)
        check_f10_folders(checks, js)
        check_f11_preset_note(checks, svc, js, TEST_DIR / "served_app.js")
        check_f12_empty_send(checks, js)
        check_f13_errors(checks, c, js)
        check_c1_badge(checks, html if st_html == 200 else "")
        check_c4_header_css(checks, css if st_css == 200 else "")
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
