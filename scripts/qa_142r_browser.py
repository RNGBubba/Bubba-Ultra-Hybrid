#!/usr/bin/env python3
"""Pass 142r: live browser walk of skill upload and two-click trashcan delete.

Uses the running stack on http://127.0.0.1:8089 and a real headless browser
over the loopback debug port. Real mouse clicks (CDP Input.dispatchMouseEvent),
real key presses (CDP Input.dispatchKeyEvent) are used. Each upload starts
with a real mouse click on the Upload skill button (a spy confirms the button
calls click() on the hidden .md file input); the chosen file is then set on
that input through DOM.setFileInputFiles, which fires the real change handler.
At 1366x768 and 390x844 it:
  - opens Settings > Skills (Current) and checks the Upload skill button beside
    the Current skills list and one trashcan on every skill box;
  - uploads a bad file (.txt) through the file chooser and checks the plain
    error and that nothing changed;
  - uploads a good Markdown skill file and checks it shows in the list at once,
    is selected in the editor and its file is on disk;
  - uploads the same skill again, cancels the replace ask, then confirms the
    overwrite and checks the skill was replaced and nothing else changed;
  - trashcan on a skill box: first click turns it red and the hover text asks
    for a second click; click elsewhere, Escape and moving to another box reset
    with nothing deleted; the second click deletes only that skill after a
    backup was saved first;
  - adds two MCP tool servers with real typing, checks one trashcan on each box,
    resets the armed state the same ways, deletes one server (backup first,
    other server kept), then deletes the last one;
  - collects page errors, script exceptions and console error log entries.

Writes logs/qa/pass142r/*.png and logs/142r-browser.json.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402

BASE = "http://127.0.0.1:8089/"
SHOTS = bp.LOGS / "qa" / "pass142r"
QA_IMG = bp.TEMP / f"_qa142r_browser_{os.getpid()}"
OUT = bp.LOGS / "142r-browser.json"
VIEWPORTS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
DATA = ROOT / "website" / "data"
SKILLS_DIR = DATA / "skills"
MCP_FILE = DATA / "mcp" / "servers.json"
BACKUPS = DATA / "backups" / "pre-delete"
SKILL_ID = "qa-142r-skill"
SKILL_NAME = "QA 142r Skill"
BUILTINS = ["memory-use", "coding", "agentic-workflow", "sub-agents", "reasoning", "tool-use"]
BAD_FILE = "---\nname: Nope\n---\nplain text file\n"
GOOD_V1 = ("---\nname: QA 142r Skill\n"
           "description: QA 142r skill for the live walk.\n"
           "keywords: qa142r, walk\n"
           "enabled: true\n"
           "---\n"
           "Follow the QA 142r walk rules.\n")
GOOD_V2 = ("---\nname: QA 142r Skill\n"
           "description: QA 142r skill version two.\n"
           "keywords: qa142r, walk\n"
           "enabled: true\n"
           "---\n"
           "Follow the QA 142r walk rules, version two.\n")


def sha(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except Exception:
        return ""


def skill_tree():
    out = {}
    if SKILLS_DIR.is_dir():
        for p in sorted(SKILLS_DIR.rglob("*")):
            if p.is_file():
                out[p.relative_to(SKILLS_DIR).as_posix()] = sha(p)
    return out


def read_servers():
    try:
        return json.loads(MCP_FILE.read_text(encoding="utf-8")).get("servers") or []
    except Exception:
        return []


def backup_names():
    if not BACKUPS.is_dir():
        return set()
    return {p.name for p in BACKUPS.iterdir() if p.is_dir()}


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "viewports": {}, "console_errors": [], "cdp_exceptions": [], "log_errors": [],
           "failed_responses": []}
    tmp_files = Path(tempfile.mkdtemp(prefix="bubba_142r_qa_"))
    bad_path = tmp_files / "qa-142r-bad.txt"
    good1_path = tmp_files / "qa-142r-skill.md"
    good2_path = tmp_files / "qa-142r-skill-v2.md"
    bad_path.write_text(BAD_FILE, encoding="utf-8")
    good1_path.write_text(GOOD_V1, encoding="utf-8")
    good2_path.write_text(GOOD_V2, encoding="utf-8")
    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    svc = bs.BrowserService(ROOT, QA_IMG)
    exe = svc.browser_path()
    if not exe:
        out["error"] = "no browser found"
        OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(out["error"])
        return 1
    port = bs._pick_free_port()
    profile = QA_IMG / "profile"
    profile.mkdir(parents=True, exist_ok=True)
    cargs = [str(exe), "--headless=new", f"--remote-debugging-port={port}",
             "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
             "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-gpu",
             "--mute-audio", "--disable-popup-blocking", f"--user-data-dir={profile}", "about:blank"]
    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
    proc = subprocess.Popen(cargs, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **kwargs)
    cdp = None
    all_checks = []

    def targets():
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1.0) as rr:
                return json.loads(rr.read().decode("utf-8", errors="replace"))
        except Exception:
            return []

    try:
        ws_url = ""
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not ws_url:
            for row in targets() or []:
                if row.get("type") == "page" and row.get("webSocketDebuggerUrl"):
                    ws_url = row["webSocketDebuggerUrl"]
                    break
            if not ws_url:
                time.sleep(0.1)
        if not ws_url:
            raise RuntimeError("browser did not offer a debug page")
        cdp = bs._CDP(ws_url, proc, 30.0)

        def ev(js, timeout=30.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def jval(js):
            raw = ev("JSON.stringify(" + js + ")")
            return json.loads(raw) if raw is not None else None

        def wait_js(cond, timeout=12.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.12)
            return False

        def rect(selector):
            js = ("(function(){var e=document.querySelector(%s); if(!e) return null;"
                  "e.scrollIntoView({block:'center', inline:'center', behavior:'instant'});"
                  "var r=e.getBoundingClientRect();"
                  "return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,h:r.height});})()"
                  % json.dumps(selector))
            raw = ev(js)
            if raw:
                time.sleep(0.12)
                raw = ev(js) or raw
            return json.loads(raw) if raw else None

        def mouse_click(selector, settle=0.25):
            r = rect(selector)
            if not r or r["w"] <= 0 or r["h"] <= 0:
                raise RuntimeError("no visible element for click: " + selector)
            time.sleep(0.1)
            r = rect(selector) or r
            x, y = r["x"], r["y"]
            cdp._send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "none"})
            cdp._send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y,
                                                  "button": "left", "clickCount": 1})
            cdp._send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y,
                                                  "button": "left", "clickCount": 1})
            time.sleep(settle)

        def mouse_move(selector):
            r = rect(selector)
            if not r:
                raise RuntimeError("no element for move: " + selector)
            time.sleep(0.1)
            r = rect(selector) or r
            cdp._send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": r["x"], "y": r["y"],
                                                   "button": "none"})
            time.sleep(0.2)

        def type_text(text):
            for ch in str(text):
                cdp._send("Input.dispatchKeyEvent", {"type": "keyDown", "text": ch, "key": ch,
                                                     "unmodifiedText": ch})
                cdp._send("Input.dispatchKeyEvent", {"type": "keyUp", "key": ch})
                time.sleep(0.015)

        def press_key(key, code, vk):
            cdp._send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code,
                                                 "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})
            cdp._send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code,
                                                 "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})
            time.sleep(0.2)

        def shot(name):
            p = SHOTS / name
            p.write_bytes(cdp.screenshot())
            return str(p)

        def upload_file(file_path):
            """Real mouse click on Upload skill, then set the file on the input it opens."""
            before_clicks = jval("window.__qaUploadClicks||0")
            mark = len(cdp._events)
            mouse_click("#skills-upload", settle=0.0)
            opened = None
            end = time.monotonic() + 0.8
            while time.monotonic() < end and not opened:
                for e in list(cdp._events)[mark:]:
                    if e.get("method") == "Page.fileChooserOpened":
                        opened = e
                        break
                if not opened:
                    time.sleep(0.05)
            after_clicks = jval("window.__qaUploadClicks||0")
            res.setdefault("upload_clicks", []).append(after_clicks - before_clicks)
            if opened:
                params = opened.get("params") or {}
                params_out = {"files": [str(file_path)]}
                if params.get("backendNodeId"):
                    params_out["backendNodeId"] = params["backendNodeId"]
                else:
                    params_out["nodeId"] = params.get("nodeId")
                cdp._send("DOM.setFileInputFiles", params_out)
                return "chooser"
            doc = cdp._send("DOM.getDocument", {})
            root_id = (doc.get("root") or {}).get("nodeId")
            q = cdp._send("DOM.querySelector", {"nodeId": root_id, "selector": "#skills-upload-input"})
            cdp._send("DOM.setFileInputFiles", {"files": [str(file_path)], "nodeId": q.get("nodeId")})
            return "button-click+input-set"

        def ck(checks, name, cond, detail=None):
            checks.append({"name": name, "ok": bool(cond),
                           "detail": (json.dumps(detail, ensure_ascii=False)[:500] if detail is not None else "")})

        cdp._send("Page.enable")
        cdp._send("Runtime.enable")
        cdp._send("Log.enable")
        cdp._send("Network.enable")
        cdp._send("DOM.enable")
        cdp._send("Page.setInterceptFileChooserDialog", {"enabled": True})
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        for label, w, h, mobile in VIEWPORTS:
            checks = []
            res = {"width": w, "height": h, "checks": checks, "screenshots": [],
                   "upload_mode": {}, "expected_http": []}
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            cdp.open(BASE + "?qa=142r#settings")
            wait_js("document.getElementById('skills-list') && document.querySelectorAll('#skills-list .skills-row-wrap').length >= 6")
            time.sleep(0.8)
            mouse_click("#tab-settings")
            wait_js("document.getElementById('settings') && !document.getElementById('settings').hidden")
            time.sleep(0.4)
            mouse_click("#skills-tab-computer")
            wait_js("!document.getElementById('skills-panel-computer').hidden")
            time.sleep(0.3)
            ev("(function(){var inp=document.getElementById('skills-upload-input');"
               "window.__qaUploadClicks=0; if(inp && !inp.__qaSpy){inp.__qaSpy=true;"
               "var orig=inp.click.bind(inp); inp.click=function(){window.__qaUploadClicks++; return orig();};}"
               "return 1;})()")

            # ---------- initial UI ----------
            init_state = jval("""(function(){
              var list=document.getElementById('skills-list');
              var wraps=list.querySelectorAll('.skills-row-wrap');
              var trashes=list.querySelectorAll('.trash-btn');
              var disabled=Array.prototype.filter.call(trashes,function(b){return b.disabled;}).length;
              var upload=document.getElementById('skills-upload');
              var btnR=upload.getBoundingClientRect();
              var listR=list.getBoundingClientRect();
              return {count:wraps.length, trashes:trashes.length, disabled:disabled,
                uploadText:(upload.textContent||'').trim(),
                uploadVisible: btnR.width>0 && btnR.height>0,
                beside: upload.closest('.skills-list-wrap') === list.closest('.skills-list-wrap'),
                uploadAboveList: btnR.top <= listR.top + 2,
                wrapHasTrash: Array.prototype.every.call(wraps,function(w){return w.querySelectorAll('.trash-btn').length===1;}),
                overflow: document.documentElement.scrollWidth > innerWidth + 1};
            })()""")
            ck(checks, label + "_upload_button_beside_current_skills",
               init_state["count"] == 6 and init_state["uploadVisible"] and init_state["beside"]
               and init_state["uploadText"] == "Upload skill" and init_state["uploadAboveList"],
               init_state)
            ck(checks, label + "_trashcan_on_every_skill_box_builtin_disabled",
               init_state["trashes"] == 6 and init_state["wrapHasTrash"] and init_state["disabled"] == 6,
               init_state)
            ck(checks, label + "_no_sideways_scroll_initial", init_state["overflow"] is False, init_state)

            builtin_before = {b: sha(SKILLS_DIR / b / "SKILL.md") for b in BUILTINS}
            skills_before = skill_tree()
            backups_before = backup_names()

            # ---------- bad upload ----------
            res["upload_mode"]["bad"] = upload_file(bad_path)
            wait_js("(function(){var n=document.getElementById('skills-upload-note');"
                    "return n && n.classList.contains('is-error') && /Only Markdown skill files/.test(n.textContent);})()",
                    timeout=10)
            bad_state = jval("""(function(){
              var n=document.getElementById('skills-upload-note');
              return {note:(n.textContent||''), error:n.classList.contains('is-error'),
                count:document.querySelectorAll('#skills-list .skills-row-wrap').length};
            })()""")
            ck(checks, label + "_bad_file_plain_error_and_nothing_changed",
               bad_state["error"] and "Only Markdown skill files (.md)" in bad_state["note"]
               and bad_state["count"] == 6 and skill_tree() == skills_before,
               bad_state)
            ck(checks, label + "_upload_button_click_opens_file_input",
               (res.get("upload_clicks") or [0])[-1] >= 1,
               {"upload_clicks": res.get("upload_clicks"), "mode": res["upload_mode"].get("bad")})

            # ---------- good upload ----------
            res["upload_mode"]["good"] = upload_file(good1_path)
            wait_js("document.querySelectorAll('#skills-list .skills-row-wrap').length === 7 && "
                    "/Uploaded skill/.test((document.getElementById('skills-upload-note')||{}).textContent||'')",
                    timeout=12)
            time.sleep(0.4)
            up_state = jval("""(function(){
              var rows=document.querySelectorAll('#skills-list .skills-row-wrap');
              var target=document.querySelector('#skills-list .skills-row-wrap[data-skill-id="qa-142r-skill"]');
              var note=document.getElementById('skills-upload-note');
              var local=Array.prototype.map.call(document.querySelectorAll('#skills-local-list strong'),function(e){return e.textContent;});
              return {count:rows.length, hasTarget:!!target,
                targetTag: target ? (target.querySelector('.skills-tag')||{}).textContent : '',
                targetHasTrash: target ? target.querySelectorAll('.trash-btn').length : 0,
                note:(note.textContent||''), noteError:note.classList.contains('is-error'),
                selected:(document.getElementById('skills-name')||{}).value||'',
                desc:(document.getElementById('skills-description')||{}).value||'',
                localHas: local.indexOf('QA 142r Skill') !== -1,
                overflow: document.documentElement.scrollWidth > innerWidth + 1};
            })()""")
            ck(checks, label + "_good_upload_shows_in_list_at_once",
               up_state["count"] == 7 and up_state["hasTarget"] and up_state["targetTag"] == "Custom"
               and up_state["targetHasTrash"] == 1 and "Uploaded skill QA 142r Skill." in up_state["note"]
               and not up_state["noteError"] and up_state["selected"] == SKILL_NAME
               and up_state["desc"] == "QA 142r skill for the live walk."
               and up_state["localHas"] and up_state["overflow"] is False,
               up_state)
            f_skill = SKILLS_DIR / SKILL_ID / "SKILL.md"
            ck(checks, label + "_uploaded_file_on_disk",
               f_skill.is_file() and "Follow the QA 142r walk rules." in f_skill.read_text(encoding="utf-8"),
               {"exists": f_skill.is_file()})
            res["screenshots"].append(shot(f"142r-{label}-skill-uploaded.png"))

            # ---------- duplicate upload asks before overwrite ----------
            hash_v1 = sha(f_skill)
            res["upload_mode"]["dup"] = upload_file(good2_path)
            wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open", timeout=10)
            ask = jval("""(function(){
              var d=document.getElementById('cw-confirm-dialog');
              return {open: !!(d && d.open),
                title:(document.getElementById('cw-confirm-title')||{}).textContent||'',
                text:(document.getElementById('cw-confirm-text')||{}).textContent||'',
                ok:(document.getElementById('cw-confirm-ok')||{}).textContent||''};
            })()""")
            ck(checks, label + "_duplicate_upload_asks_before_overwrite",
               ask["open"] and "Replace skill" in ask["title"] and "already exists" in ask["text"]
               and ask["ok"] == "Overwrite skill", ask)
            mouse_click("#cw-confirm-cancel")
            time.sleep(0.5)
            after_cancel = jval("""(function(){
              return {open: !!document.getElementById('cw-confirm-dialog').open,
                count:document.querySelectorAll('#skills-list .skills-row-wrap').length,
                desc:(document.getElementById('skills-description')||{}).value||''};
            })()""")
            ck(checks, label + "_duplicate_cancel_changes_nothing",
               not after_cancel["open"] and after_cancel["count"] == 7
               and after_cancel["desc"] == "QA 142r skill for the live walk."
               and sha(f_skill) == hash_v1,
               after_cancel)
            res["upload_mode"]["over"] = upload_file(good2_path)
            wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open", timeout=10)
            mouse_click("#cw-confirm-ok")
            wait_js("(function(){var d=document.getElementById('cw-confirm-dialog');"
                    "var n=document.getElementById('skills-upload-note');"
                    "return (!d || !d.open) && n && /Replaced skill/.test(n.textContent);})()", timeout=12)
            time.sleep(0.4)
            over_state = jval("""(function(){
              return {count:document.querySelectorAll('#skills-list .skills-row-wrap').length,
                note:(document.getElementById('skills-upload-note')||{}).textContent||'',
                desc:(document.getElementById('skills-description')||{}).value||''};
            })()""")
            ck(checks, label + "_duplicate_overwrite_replaces_only_that_skill",
               over_state["count"] == 7 and "Replaced skill QA 142r Skill." in over_state["note"]
               and over_state["desc"] == "QA 142r skill version two."
               and "version two" in f_skill.read_text(encoding="utf-8")
               and all(sha(SKILLS_DIR / b / "SKILL.md") == builtin_before[b] for b in BUILTINS),
               over_state)

            # ---------- skill trashcan state machine ----------
            trash_sel = f'.trash-btn[data-trash-kind="skill"][data-trash-id="{SKILL_ID}"]'
            armed_state = """(function(){
              var b=document.querySelector(%s);
              if(!b) return JSON.stringify({exists:false});
              var cs=getComputedStyle(b);
              return JSON.stringify({exists:true, armed:b.classList.contains('is-armed'),
                title:b.title, pressed:b.getAttribute('aria-pressed'),
                bg:cs.backgroundColor, color:cs.color,
                count:document.querySelectorAll('#skills-list .skills-row-wrap').length});
            })()""" % json.dumps(trash_sel)
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}) && document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=5)
            arm1 = json.loads(ev(armed_state))
            ck(checks, label + "_trash_first_click_red_and_asks_second_click",
               arm1["armed"] and "Click again to delete this skill" in arm1["title"]
               and arm1["pressed"] == "true"
               and arm1["bg"] not in ("rgba(0, 0, 0, 0)", "transparent")
               and arm1["count"] == 7 and f_skill.is_file(),
               arm1)
            res["screenshots"].append(shot(f"142r-{label}-skill-trash-armed.png"))

            def plain_state():
                return json.loads(ev(armed_state))

            # click elsewhere resets
            mouse_click("#settings-skills .card-head h3")
            wait_js(f"!document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            st_reset = plain_state()
            ck(checks, label + "_trash_click_elsewhere_resets_nothing_deleted",
               not st_reset["armed"] and "Click again" not in st_reset["title"]
               and st_reset["count"] == 7 and f_skill.is_file(), st_reset)

            # clicking a disabled built-in trashcan also resets
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            mouse_click('#skills-list .trash-btn[data-trash-kind="skill"][data-trash-id="coding"]')
            wait_js(f"!document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            st_dis = plain_state()
            ck(checks, label + "_trash_click_disabled_builtin_resets_nothing_deleted",
               not st_dis["armed"] and st_dis["count"] == 7 and f_skill.is_file(), st_dis)

            # Escape resets
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            press_key("Escape", "Escape", 27)
            wait_js(f"!document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            st_esc = plain_state()
            ck(checks, label + "_trash_escape_resets_nothing_deleted",
               not st_esc["armed"] and st_esc["count"] == 7 and f_skill.is_file(), st_esc)

            # moving to another box resets
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            mouse_move('#skills-list .skills-row-wrap[data-skill-id="coding"]')
            wait_js(f"!document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            st_move = plain_state()
            ck(checks, label + "_trash_moving_to_another_box_resets_nothing_deleted",
               not st_move["armed"] and st_move["count"] == 7 and f_skill.is_file(), st_move)

            # clicking another skill box resets too
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            mouse_click('#skills-list .skills-row-wrap[data-skill-id="memory-use"] .skills-row')
            wait_js("(document.getElementById('skills-name')||{}).value === 'Memory Use'", timeout=4)
            st_box = plain_state()
            ck(checks, label + "_trash_click_another_box_resets_nothing_deleted",
               not st_box["armed"] and st_box["count"] == 7 and f_skill.is_file(), st_box)

            # first click again only arms, second click deletes that one skill
            mouse_click(trash_sel)
            wait_js(f"document.querySelector({json.dumps(trash_sel)}).classList.contains('is-armed')", timeout=4)
            ck(checks, label + "_trash_first_click_after_reset_arms_only",
               plain_state()["armed"] and f_skill.is_file() and plain_state()["count"] == 7,
               plain_state())
            mouse_click(trash_sel, settle=0.6)
            wait_js("document.querySelectorAll('#skills-list .skills-row-wrap').length === 6", timeout=12)
            time.sleep(0.4)
            del_state = jval("""(function(){
              var note=document.getElementById('skills-upload-note');
              var local=Array.prototype.map.call(document.querySelectorAll('#skills-local-list strong'),function(e){return e.textContent;});
              return {count:document.querySelectorAll('#skills-list .skills-row-wrap').length,
                hasTarget: !!document.querySelector('#skills-list .skills-row-wrap[data-skill-id="qa-142r-skill"]'),
                note:(note.textContent||''), localHas: local.indexOf('QA 142r Skill') !== -1};
            })()""")
            new_backups = sorted(backup_names() - backups_before)
            skill_backups = [n for n in new_backups if n.endswith("-skill-" + SKILL_ID)]
            bk = BACKUPS / skill_backups[0] if skill_backups else None
            backup_ok = bool(bk and (bk / "skills" / SKILL_ID / "SKILL.md").is_file()
                             and (bk / "skills" / "coding" / "SKILL.md").is_file()
                             and (bk / "manifest.json").is_file()
                             and json.loads((bk / "manifest.json").read_text(encoding="utf-8")).get("kind") == "skill")
            ck(checks, label + "_skill_trash_second_click_deletes_only_that_skill",
               del_state["count"] == 6 and not del_state["hasTarget"] and not f_skill.exists()
               and "Deleted skill" in del_state["note"] and "Backup saved first" in del_state["note"]
               and not del_state["localHas"] and backup_ok
               and all(sha(SKILLS_DIR / b / "SKILL.md") == builtin_before[b] for b in BUILTINS)
               and len(skill_backups) == 1,
               {"state": del_state, "backups": skill_backups, "backup_ok": backup_ok})
            res["screenshots"].append(shot(f"142r-{label}-skill-after-delete.png"))

            # ---------- MCP servers: create two with real typing ----------
            mouse_click("#mcp-tab-computer")
            wait_js("!document.getElementById('mcp-panel-computer').hidden")
            time.sleep(0.2)
            servers_before = {s.get("id"): sha(MCP_FILE) for s in read_servers()}
            mcp_count_before = len(read_servers())
            for name, arg in (("QA 142r Server", "fake_one.py"), ("QA 142r Other", "fake_two.py")):
                mouse_click("#mcp-new")
                mouse_click("#mcp-name")
                type_text(name)
                mouse_click("#mcp-command")
                type_text("python")
                mouse_click("#mcp-args")
                type_text(arg)
                mouse_click("#mcp-save")
            wait_js("document.querySelectorAll('#mcp-list .mcp-row-wrap').length === 2", timeout=12)
            time.sleep(0.3)
            mcp_state = jval("""(function(){
              var wraps=document.querySelectorAll('#mcp-list .mcp-row-wrap');
              return {count:wraps.length,
                trashes:document.querySelectorAll('#mcp-list .trash-btn').length,
                everyBoxHasTrash: Array.prototype.every.call(wraps,function(w){return w.querySelectorAll('.trash-btn').length===1;}),
                names: Array.prototype.map.call(wraps,function(w){return (w.querySelector('strong')||{}).textContent||'';})};
            })()""")
            live = read_servers()
            ids = sorted(s.get("id") for s in live)
            res["expected_http"].append("mcp saved")
            ck(checks, label + "_mcp_two_servers_added_with_real_typing_and_trash_each",
               mcp_state["count"] == 2 and mcp_state["trashes"] == 2 and mcp_state["everyBoxHasTrash"]
               and ids == ["qa-142r-other", "qa-142r-server"]
               and mcp_count_before == 0
               and all(s.get("command") == "python" for s in live),
               {"state": mcp_state, "ids": ids})

            other_before = [s for s in live if s.get("id") == "qa-142r-other"]
            other_hash = json.dumps(other_before, sort_keys=True)
            mcp_trash = '.trash-btn[data-trash-kind="mcp"][data-trash-id="qa-142r-server"]'
            mcp_armed_js = """(function(){
              var b=document.querySelector(%s);
              if(!b) return JSON.stringify({exists:false});
              var cs=getComputedStyle(b);
              return JSON.stringify({exists:true, armed:b.classList.contains('is-armed'),
                title:b.title, bg:cs.backgroundColor,
                count:document.querySelectorAll('#mcp-list .mcp-row-wrap').length});
            })()""" % json.dumps(mcp_trash)
            backups_before_mcp = backup_names()
            mouse_click(mcp_trash)
            wait_js(f"document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=5)
            ma = json.loads(ev(mcp_armed_js))
            ck(checks, label + "_mcp_trash_first_click_red_and_asks_second_click",
               ma["armed"] and "Click again to delete this tool server" in ma["title"]
               and ma["bg"] not in ("rgba(0, 0, 0, 0)", "transparent")
               and ma["count"] == 2 and len(read_servers()) == 2, ma)
            res["screenshots"].append(shot(f"142r-{label}-mcp-trash-armed.png"))

            mouse_click("#settings-mcp .card-head h3")
            wait_js(f"!document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            mcp_reset = json.loads(ev(mcp_armed_js))
            ck(checks, label + "_mcp_trash_click_elsewhere_resets",
               not mcp_reset["armed"] and mcp_reset["count"] == 2 and len(read_servers()) == 2, mcp_reset)

            mouse_click(mcp_trash)
            wait_js(f"document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            press_key("Escape", "Escape", 27)
            wait_js(f"!document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            mcp_esc = json.loads(ev(mcp_armed_js))
            ck(checks, label + "_mcp_trash_escape_resets",
               not mcp_esc["armed"] and mcp_esc["count"] == 2 and len(read_servers()) == 2, mcp_esc)

            mouse_click(mcp_trash)
            wait_js(f"document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            mouse_move('#mcp-list .mcp-row-wrap[data-server-id="qa-142r-other"]')
            wait_js(f"!document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            mcp_move = json.loads(ev(mcp_armed_js))
            ck(checks, label + "_mcp_trash_moving_to_another_box_resets",
               not mcp_move["armed"] and mcp_move["count"] == 2 and len(read_servers()) == 2, mcp_move)

            # second click deletes one server only, after a backup
            mouse_click(mcp_trash)
            wait_js(f"document.querySelector({json.dumps(mcp_trash)}).classList.contains('is-armed')", timeout=4)
            mouse_click(mcp_trash, settle=0.6)
            wait_js("document.querySelectorAll('#mcp-list .mcp-row-wrap').length === 1", timeout=12)
            time.sleep(0.4)
            live_after = read_servers()
            new_mcp_backups = sorted(backup_names() - backups_before_mcp)
            mcp_backups = [n for n in new_mcp_backups if n.endswith("-mcp-qa-142r-server")]
            mbk = BACKUPS / mcp_backups[0] if mcp_backups else None
            copied = []
            if mbk and (mbk / "mcp" / "servers.json").is_file():
                copied = sorted(s.get("id") for s in
                                json.loads((mbk / "mcp" / "servers.json").read_text(encoding="utf-8")).get("servers") or [])
            mcp_del_state = jval("""(function(){
              var note=document.getElementById('mcp-trash-note');
              return {count:document.querySelectorAll('#mcp-list .mcp-row-wrap').length,
                note:(note.textContent||'')};
            })()""")
            other_after = [s for s in live_after if s.get("id") == "qa-142r-other"]
            ck(checks, label + "_mcp_trash_second_click_deletes_only_that_server",
               mcp_del_state["count"] == 1
               and [s.get("id") for s in live_after] == ["qa-142r-other"]
               and json.dumps(other_after, sort_keys=True) == other_hash
               and "Deleted tool server" in mcp_del_state["note"]
               and "Backup saved first" in mcp_del_state["note"]
               and copied == ["qa-142r-other", "qa-142r-server"]
               and len(mcp_backups) == 1
               and all(sha(SKILLS_DIR / b / "SKILL.md") == builtin_before[b] for b in BUILTINS),
               {"state": mcp_del_state, "ids": [s.get("id") for s in live_after],
                "copied": copied, "backups": mcp_backups})
            res["screenshots"].append(shot(f"142r-{label}-mcp-after-delete.png"))

            # delete the last server with the trashcan too
            other_trash = '.trash-btn[data-trash-kind="mcp"][data-trash-id="qa-142r-other"]'
            mouse_click(other_trash)
            wait_js(f"document.querySelector({json.dumps(other_trash)}).classList.contains('is-armed')", timeout=4)
            mouse_click(other_trash, settle=0.6)
            wait_js("document.querySelectorAll('#mcp-list .mcp-row-wrap').length === 0", timeout=12)
            time.sleep(0.3)
            ck(checks, label + "_mcp_last_server_deleted_clean",
               read_servers() == [] and
               jval("document.querySelectorAll('#mcp-list .mcp-row-wrap').length") == 0,
               {"servers": read_servers()})

            page_errors = jval("window.__qaErrors || []") or []
            overflow_end = jval("document.documentElement.scrollWidth > innerWidth + 1")
            ck(checks, label + "_no_sideways_scroll_end", overflow_end is False, {"overflow": overflow_end})
            ck(checks, label + "_no_page_script_errors", page_errors == [], page_errors)
            all_checks.extend(checks)
            # gather browser events for this navigation
            for e in list(cdp._events):
                m = e.get("method")
                p = e.get("params") or {}
                if m == "Runtime.exceptionThrown":
                    det = p.get("exceptionDetails") or {}
                    txt = ((det.get("exception") or {}).get("description") or det.get("text") or "exception")
                    out["cdp_exceptions"].append(str(txt)[:300])
                elif m == "Log.entryAdded":
                    ent = p.get("entry") or {}
                    if ent.get("level") == "error":
                        out["log_errors"].append({"text": str(ent.get("text") or "")[:300],
                                                  "url": str(ent.get("url") or "")[:300]})
                elif m == "Network.responseReceived":
                    r = p.get("response") or {}
                    if int(r.get("status") or 0) >= 400:
                        out["failed_responses"].append({"url": str(r.get("url") or "")[:200],
                                                        "status": r.get("status")})
            res["page_errors"] = page_errors
            out["viewports"][label] = res
            out["console_errors"] = [e for e in out["console_errors"] if e] + page_errors
            time.sleep(0.2)

        out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    except Exception as e:
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc()
        print(out["error"])
    finally:
        try:
            if cdp is not None:
                cdp.close()
        except Exception:
            pass
        try:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        except Exception:
            pass
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        shutil.rmtree(QA_IMG, ignore_errors=True)
        shutil.rmtree(tmp_files, ignore_errors=True)

    out.setdefault("finished", time.strftime("%Y-%m-%d %H:%M:%S"))
    passed = sum(1 for c in all_checks if c["ok"])
    total = len(all_checks)
    out["passed"] = passed
    out["total"] = total
    unexpected_log = []
    for ent in out.get("log_errors") or []:
        u = ent.get("url") or ""
        t = ent.get("text") or ""
        if u.endswith("/api/skills/upload") and ("400" in t or "409" in t):
            continue
        if ("400" in t or "409" in t) and "Failed to load resource" in t and "/api/skills/upload" in u:
            continue
        unexpected_log.append(ent)
    out["unexpected_log_errors"] = unexpected_log
    out["result"] = ("PASS" if (not out.get("error") and passed == total and total > 0
                                and not out.get("console_errors") and not out.get("cdp_exceptions")
                                and not unexpected_log
                                and not any(int(r.get("status") or 0) >= 500
                                            for r in out.get("failed_responses") or []))
                     else "FAIL")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT)
    for label, w, h, mobile in VIEWPORTS:
        v = out.get("viewports", {}).get(label) or {}
        cs = v.get("checks") or []
        print(label, sum(1 for c in cs if c["ok"]), "/", len(cs), "checks;",
              "upload modes", v.get("upload_mode"), "screenshots", len(v.get("screenshots") or []))
        for c in cs:
            if not c["ok"]:
                print("  FAIL", c["name"], c["detail"][:300])
    print("pass142r browser walk:", passed, "/", total, "checks; result", out["result"])
    print("page/script console errors:", len(out.get("console_errors") or []),
          "| cdp exceptions:", len(out.get("cdp_exceptions") or []),
          "| log error entries:", len(out.get("log_errors") or []),
          "| unexpected log errors:", len(unexpected_log),
          "| HTTP >=400 responses:", len(out.get("failed_responses") or []))
    for ent in out.get("log_errors") or []:
        print("  log error:", ent.get("text"), "|", ent.get("url"))
    for r in out.get("failed_responses") or []:
        print("  http", r.get("status"), r.get("url"))
    return 0 if out["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
