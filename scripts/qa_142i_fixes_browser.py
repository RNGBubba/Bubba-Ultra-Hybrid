#!/usr/bin/env python3
"""Pass 142i fixes live browser walk.

Drives the real running site (http://127.0.0.1:8089) in a real headless
browser at 1366x768 and 390x844. No model load and no GPU work.

Checks the five breaks from GamePlan/142i-usertest-rows19-27.md:
  - row 22: Activate a user theme, switch across every tab without refresh,
    and the new theme colours hold everywhere (no stale draft preview);
  - row 12: Services Memory card shows memory models idle with no model loaded;
  - row 18: edit a custom agent role and text, Reset to template restores the
    create-time role and job as the confirm dialog says;
  - row 24: the example theme download note names the example pack, not Sepia;
  - row 25: bad settings JSON clears and hides the old dry-run preview rows,
    and the single 400 log line is the only console noise.

Writes logs/pass142i-fixes-browser.json and screenshots in logs/qa/142i/.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402

BASE = "http://127.0.0.1:8089"
SHOTS = bp.LOGS / "qa" / "142i"
QA_IMG = bp.TEMP / f"_qa142i_fixes_{os.getpid()}"
OUT = bp.LOGS / "pass142i-fixes-browser.json"
WIDTHS = [("1366x768", 1366, 768, False), ("390x844", 390, 844, True)]
THEME_NAME = "QA 142i Theme"
AGENT_NAME = "QA 142i Agent"
NEW_PAPER = "#e8e8e8"
NEW_ACCENT = "#2a5d9e"


def api(method, path, body=None):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            return e.code, {"ok": False, "error": "HTTP " + str(e.code)}


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "shots": [], "checks": {}, "widths": {}, "console_errors": [],
           "page_errors": [], "network_log_errors": []}
    checks = out["checks"]
    res_by_width = out["widths"]

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        print(line, flush=True)

    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    bad_path = QA_IMG / "bad-settings.json"
    bad_path.write_text("{ this is not valid json ", encoding="utf-8")
    good_path = QA_IMG / "good-settings.json"
    st_exp, export_body = api("GET", "/api/settings/export")
    good_path.write_text(json.dumps(export_body), encoding="utf-8")
    ck("setup_export_for_preview", st_exp == 200 and bool(export_body.get("ok")), export_body)

    tid = None
    proc = None
    cdp = None
    try:
        st_dup, dup = api("POST", "/api/themes/duplicate", {"id": "light", "name": THEME_NAME})
        dup_theme = dup.get("theme") or {}
        tid = dup_theme.get("id")
        ck("setup_user_theme_duplicated", st_dup == 200 and bool(tid), dup)
        st_rd, rd = api("GET", "/api/themes/read?id=" + str(tid))
        theme = rd.get("theme") or {}
        theme.setdefault("modes", {}).setdefault("light", {})
        theme["modes"]["light"]["bg.canvas"] = NEW_PAPER
        theme["modes"]["light"]["accent.base"] = NEW_ACCENT
        st_sv, sv = api("POST", "/api/themes/save", {"id": tid, "theme": theme})
        ck("setup_user_theme_saved_colours", st_sv == 200 and bool(sv.get("ok")), sv)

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
        cdp._send("DOM.enable")
        cdp._send("Runtime.enable")
        cdp._send("Log.enable")
        try:
            cdp._send("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(QA_IMG / "downloads")})
        except Exception:
            pass
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js, timeout=30.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:500])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=20.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.1)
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

        def set_input(selector, value):
            return ev("(function(){var el=document.querySelector(%s);if(!el)return false;"
                      "el.value=%s;el.dispatchEvent(new Event('input',{bubbles:true}));"
                      "el.dispatchEvent(new Event('change',{bubbles:true}));return true;})()"
                      % (json.dumps(selector), json.dumps(value)))

        def click_sel(selector):
            return ev("(function(){var el=document.querySelector(%s);if(!el)return false;"
                      "el.scrollIntoView({block:'center',inline:'nearest'});el.click();return true;})()"
                      % json.dumps(selector))

        def set_select(sel_id, value):
            return ev("(function(){var s=document.getElementById(%s);if(!s)return 0;s.value=%s;"
                      "s.dispatchEvent(new Event('change',{bubbles:true}));return 1;})()"
                      % (json.dumps(sel_id), json.dumps(value)))

        def set_files(selector, paths):
            doc = cdp._send("DOM.getDocument", {"depth": 0})
            node = cdp._send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": selector})
            nid = node.get("nodeId")
            if not nid:
                return False
            cdp._send("DOM.setFileInputFiles", {"nodeId": nid, "files": [str(p) for p in paths]})
            return True

        def current_hash(name):
            ev("location.hash=" + json.dumps("#" + name))
            time.sleep(0.35)

        def activate_user_theme():
            return ev("(function(){var rows=[].slice.call(document.querySelectorAll('#theme-list .theme-row'));"
                      "for(var i=0;i<rows.length;i++){var inp=rows[i].querySelector('input.theme-name-input');"
                      "if(!inp||inp.value!==%s)continue;var btns=rows[i].querySelectorAll('button');"
                      "for(var j=0;j<btns.length;j++){if(btns[j].textContent.trim()==='Activate'){"
                      "btns[j].scrollIntoView({block:'center'});btns[j].click();return 'clicked';}}}"
                      "return 'notfound';})()" % json.dumps(THEME_NAME))

        def css_colors():
            raw = ev("JSON.stringify((function(){var cs=getComputedStyle(document.documentElement);"
                     "return {paper:cs.getPropertyValue('--paper').trim(),accent:cs.getPropertyValue('--vermilion').trim(),"
                     "inline:document.documentElement.style.getPropertyValue('--paper').trim(),hash:location.hash};})())")
            return json.loads(raw)

        agent_id = None
        try:
            for name, w, h, mobile in WIDTHS:
                cdp._send("Emulation.setDeviceMetricsOverride",
                          {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
                wrec = {}

                # ---------------- Row 22: stale theme preview ----------------
                cdp.open(BASE + "/?qa=142i&r=" + str(int(time.time() * 1000)) + "#settings")
                ok_theme = wait_js("state.themeDraft && state.themeSchema && state.themeEditingId === 'system'", 20)
                ck("row22_" + name + "_theme_editor_ready", ok_theme)
                set_select("theme-select", "light")
                ok_light = wait_js("state.themeEditingId === 'light' && state.themeValidation && "
                                   "state.themeValidation.ok && document.documentElement.style.getPropertyValue('--paper') !== ''", 20)
                preview_paper = ev("document.documentElement.style.getPropertyValue('--paper').trim()")
                dirty_before = ev("themeIsDirty()")
                wrec["preview_paper_inline"] = preview_paper
                wrec["dirty_before_activate"] = dirty_before
                ck("row22_" + name + "_light_draft_preview_active",
                   ok_light and bool(preview_paper) and preview_paper.lower() != NEW_PAPER
                   and dirty_before is False, wrec)
                clicked = activate_user_theme()
                ok_act = wait_js("document.documentElement.getAttribute('data-theme-active') === " + json.dumps(tid)
                                 + " && state.themeActive === " + json.dumps(tid), 20)
                act_note = ev("(document.getElementById('theme-note')||{}).textContent||''")
                wrec["activate"] = {"click": clicked, "note": act_note, "active": ev("state.themeActive")}
                ck("row22_" + name + "_user_theme_activated", clicked == "clicked" and ok_act
                   and "Activated theme" in act_note, wrec["activate"])
                tab_results = {}
                all_tabs_ok = True
                for tab in ("overview", "chat", "coding", "models", "agents", "settings"):
                    current_hash(tab)
                    col = css_colors()
                    good = (col["paper"].lower() == NEW_PAPER and col["accent"].lower() == NEW_ACCENT
                            and col["inline"] == "" and col["hash"] == "#" + tab)
                    tab_results[tab] = col
                    if not good:
                        all_tabs_ok = False
                    if tab in ("overview", "settings"):
                        shot("fix-row22-" + tab + "-" + name + ".png")
                wrec["tabs"] = tab_results
                ck("row22_" + name + "_user_theme_colours_on_every_tab_without_refresh", all_tabs_ok, tab_results)

                # ---------------- Row 12: memory card idle ----------------
                current_hash("settings")
                wait_js("document.querySelectorAll('#settings-sections .settings-section').length > 5", 20)
                time.sleep(0.3)
                ev("(function(){var d=document.getElementById('page-services');if(d)d.open=true;return 1;})()")
                ok_idle = wait_js("((document.querySelector('.service-card.memory .service-foot')||{}).textContent||'')"
                                  ".indexOf('memory models idle') >= 0", 20)
                foot = ev("(document.querySelector('.service-card.memory .service-foot')||{}).textContent||''")
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8084/stats", timeout=10) as mr:
                        stats = json.loads(mr.read().decode("utf-8") or "{}")
                    st_st = 200
                except Exception as me:
                    stats, st_st = {"error": str(me)}, 0
                wrec["memory"] = {"foot": foot, "stats_status": st_st,
                                  "manager": (stats.get("manager") if isinstance(stats, dict) else None)}
                mgr = (stats.get("manager") if isinstance(stats, dict) else {}) or {}
                ck("row12_" + name + "_memory_card_shows_idle",
                   ok_idle and "memory models idle" in foot and "models loaded:" not in foot
                   and isinstance(mgr, dict) and mgr.get("loaded") == {} and mgr.get("gpu_pair_loaded") is True,
                   wrec["memory"])
                ev("(function(){var d=document.getElementById('page-services');if(d)d.open=true;"
                   "var el=document.querySelector('.service-card.memory');"
                   "if(el){var y=el.getBoundingClientRect().top+window.pageYOffset-60;window.scrollTo({top:y,left:0,behavior:'instant'});}"
                   "return 1;})()")
                time.sleep(0.4)
                shot("fix-row12-memory-" + name + ".png")

                # ---------------- Row 18: agent reset to template ----------------
                current_hash("agents")
                ok_agents = wait_js("state.agents && state.agents.length === 8 && "
                                    "document.querySelectorAll('#agents-list .agents-row').length === 8", 20)
                ck("row18_" + name + "_agents_ready", ok_agents)
                click_sel("#agents-add")
                wait_js("!document.getElementById('agents-create').hidden", 10)
                set_input("#agents-new-name", AGENT_NAME)
                set_input("#agents-new-role", "Brain")
                set_input("#agents-new-job", "Plan QA work")
                set_input("#agents-new-text", "")
                click_sel("#agents-new-save")
                ok_added = wait_js("state.agentSelected && String(state.agentSelected).indexOf('custom_qa_142i_agent') === 0 "
                                   "&& state.agents.length === 9", 20)
                agent_id = ev("state.agentSelected")
                created = json.loads(ev("JSON.stringify((function(){var a=agentById(state.agentSelected)||{};"
                                        "return {id:a.id,name:a.name,role:a.role,job:a.job,is_template:a.is_template};})())"))
                wrec["agent_created"] = created
                ck("row18_" + name + "_custom_agent_created",
                   ok_added and created.get("id") == agent_id and created.get("role") == "Brain"
                   and created.get("job") == "Plan QA work", created)
                set_input("#agents-role-input", "QA Tester Walk")
                set_input("#agents-text", "# QA 142i Agent\n\nRole: QA Tester Walk\n\n## Job\n\nEdited job text for QA Tester Walk\n")
                click_sel("#agents-save")
                ok_saved = wait_js("((document.getElementById('agents-note')||{}).textContent||'').indexOf('Saved ') === 0 "
                                   "&& (document.getElementById('agents-role')||{}).textContent === 'Role: QA Tester Walk'", 20)
                edited = json.loads(ev("JSON.stringify((function(){return {role_display:(document.getElementById('agents-role')||{}).textContent||'',"
                                       "role_input:(document.getElementById('agents-role-input')||{}).value||'',"
                                       "job:(document.getElementById('agents-job')||{}).textContent||'',"
                                       "text:(document.getElementById('agents-text')||{}).value||''};})())"))
                wrec["agent_edited"] = edited
                ck("row18_" + name + "_agent_role_and_text_edited",
                   ok_saved and "QA Tester Walk" in edited.get("role_display", "")
                   and "QA Tester Walk" in edited.get("text", ""), edited)
                click_sel("#agents-reset")
                ok_dlg = wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open", 10)
                confirm = json.loads(ev("JSON.stringify((function(){return {title:(document.getElementById('cw-confirm-title')||{}).textContent||'',"
                                         "text:(document.getElementById('cw-confirm-text')||{}).textContent||'',"
                                         "ok:(document.getElementById('cw-confirm-ok')||{}).textContent||''};})())"))
                wrec["reset_confirm"] = confirm
                ck("row18_" + name + "_reset_confirm_promises_lost_edits",
                   ok_dlg and confirm.get("title") == "Reset this agent to the shipped template?"
                   and "Your edits are lost." in confirm.get("text", ""), confirm)
                click_sel("#cw-confirm-ok")
                ok_reset = wait_js("((document.getElementById('agents-note')||{}).textContent||'').indexOf('Reset ') === 0 "
                                   "&& (document.getElementById('agents-role')||{}).textContent === 'Role: Brain'", 20)
                after = json.loads(ev("JSON.stringify((function(){var a=agentById(state.agentSelected)||{};"
                                      "return {role_display:(document.getElementById('agents-role')||{}).textContent||'',"
                                      "role_input:(document.getElementById('agents-role-input')||{}).value||'',"
                                      "job_display:(document.getElementById('agents-job')||{}).textContent||'',"
                                      "text:(document.getElementById('agents-text')||{}).value||'',"
                                      "role:a.role,job:a.job,is_template:a.is_template};})())"))
                st_ag, ag_res = api("GET", "/api/agents")
                api_agent = next((a for a in (ag_res.get("agents") or []) if a.get("id") == agent_id), {})
                wrec["agent_after_reset"] = {"ui": after, "api": api_agent}
                ck("row18_" + name + "_reset_restores_create_role_and_job",
                   ok_reset and after.get("role_display") == "Role: Brain"
                   and after.get("role_input") == "Brain" and after.get("role") == "Brain"
                   and after.get("job_display") == "Plan QA work" and after.get("job") == "Plan QA work"
                   and after.get("is_template") is True
                   and "Role: Brain" in after.get("text", "") and "Plan QA work" in after.get("text", "")
                   and "QA Tester Walk" not in after.get("text", "")
                   and "Edited job text" not in after.get("text", "")
                   and api_agent.get("role") == "Brain" and api_agent.get("job") == "Plan QA work",
                   wrec["agent_after_reset"])
                shot("fix-row18-agent-reset-" + name + ".png")
                click_sel(".agents-row-del[data-agent-id=" + json.dumps(agent_id) + "]")
                wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open", 10)
                click_sel("#cw-confirm-ok")
                ok_del = wait_js("state.agents && state.agents.length === 8", 20)
                ck("row18_" + name + "_custom_agent_deleted",
                   ok_del and not any(a.get("id") == agent_id for a in (api("GET", "/api/agents")[1].get("agents") or [])))
                agent_id = None

                # ---------------- Row 24: example theme note ----------------
                current_hash("settings")
                wait_js("typeof themeDownloadExample === 'function' && state.themeDraft", 15)
                click_sel("#theme-example")
                ok_note = wait_js("((document.getElementById('theme-note')||{}).textContent||'')"
                                  ".indexOf('example theme pack') >= 0", 20)
                ex_note = ev("(document.getElementById('theme-note')||{}).textContent||''")
                wrec["example_note"] = ex_note
                ck("row24_" + name + "_example_theme_note_names_example_pack",
                   ok_note and "example theme pack" in ex_note
                   and "Downloaded the Sepia theme as a valid" not in ex_note, ex_note)
                ev("(function(){var el=document.getElementById('theme-note');if(el)el.scrollIntoView({block:'center',behavior:'instant'});return 1;})()")
                time.sleep(0.25)
                shot("fix-row24-example-note-" + name + ".png")

                # ---------------- Row 25: bad JSON clears preview ----------------
                current_hash("settings")
                set_files("#settings-import-file", [good_path])
                ok_prev = wait_js("(function(){var b=document.getElementById('settings-import-preview');"
                                  "return b && b.hidden === false && b.querySelectorAll('.import-row').length > 100;})()", 20)
                prev_before = json.loads(ev("JSON.stringify((function(){var b=document.getElementById('settings-import-preview');"
                                            "return {hidden:b.hidden,rows:b.querySelectorAll('.import-row').length,"
                                            "text:(b.innerText||'').slice(0,120)};})())"))
                set_files("#settings-import-file", [bad_path])
                ok_bad = wait_js("((document.getElementById('settings-note')||{}).textContent||'')"
                                 ".indexOf('not valid JSON') >= 0", 20)
                prev_after = json.loads(ev("JSON.stringify((function(){var b=document.getElementById('settings-import-preview');"
                                           "return {hidden:b.hidden,rows:b.querySelectorAll('.import-row').length,"
                                           "text:(b.innerText||'').trim(),textContent:b.textContent,"
                                           "visible:!!(b.offsetParent!==null && !b.hidden)};})())"))
                bad_note = ev("(document.getElementById('settings-note')||{}).textContent||''")
                wrec["import_bad_json"] = {"before": prev_before, "after": prev_after, "note": bad_note}
                ck("row25_" + name + "_bad_json_clears_and_hides_preview_rows",
                   ok_prev and ok_bad and "not valid JSON" in bad_note
                   and prev_after.get("hidden") is True and prev_after.get("visible") is False
                   and prev_after.get("rows") == 0 and prev_after.get("text") == ""
                   and prev_after.get("textContent") == "", wrec["import_bad_json"])
                ev("(function(){var el=document.querySelector('.settings-toolbar');if(el)el.scrollIntoView({block:'center',behavior:'instant'});return 1;})()")
                time.sleep(0.25)
                shot("fix-row25-bad-json-" + name + ".png")
                ck("row25_" + name + "_no_sideways_scroll", bool(ev("document.documentElement.scrollWidth <= window.innerWidth + 1")),
                   ev("JSON.stringify({sw:document.documentElement.scrollWidth,iw:window.innerWidth})"))
                res_by_width[name] = wrec

                # Clean up active theme and browser storage before next width.
                api("POST", "/api/themes/active", {"id": "system", "mode": "system"})
                ev("localStorage.clear(); 1")
        finally:
            if agent_id:
                try:
                    api("POST", "/api/agents/delete", {"id": agent_id})
                except Exception:
                    pass

        page_errors = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
        cdp_errors = []
        net_errors = []
        for e in list(cdp._events):
            m = e.get("method")
            if m == "Runtime.exceptionThrown":
                cdp_errors.append(json.dumps(e.get("params"))[:300])
            elif m == "Log.entryAdded":
                ent = (e.get("params") or {}).get("entry") or {}
                if ent.get("level") == "error":
                    item = {"text": str(ent.get("text"))[:300], "url": str(ent.get("url") or "")[:300],
                            "source": str(ent.get("source") or "")}
                    if "400" in item["text"] and ("settings/import" in item["url"] or "400" in item["text"]):
                        net_errors.append(item)
                    else:
                        cdp_errors.append(json.dumps(item)[:400])
            elif m == "Runtime.consoleAPICalled":
                if (e.get("params") or {}).get("type") == "error":
                    cdp_errors.append("console.error")
        out["page_errors"] = page_errors
        out["console_errors"] = page_errors + cdp_errors
        out["network_log_errors"] = net_errors
        ck("console_page_and_script_errors_zero", out["console_errors"] == [], out["console_errors"])
        ck("console_only_single_400_from_bad_json", len(net_errors) == 1
           and "400" in net_errors[0].get("text", ""), net_errors)
    except Exception as e:
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc()
        print(out["traceback"], flush=True)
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
        try:
            api("POST", "/api/themes/active", {"id": "system", "mode": "system"})
        except Exception:
            pass
        try:
            if tid:
                api("POST", "/api/themes/delete", {"id": tid})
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
    print(json.dumps({"ok": out["ok"], "passed": passed, "total": len(checks),
                      "error": out.get("error"), "console_errors": out.get("console_errors"),
                      "network_log_errors": out.get("network_log_errors")},
                     ensure_ascii=False)[:1500])
    print("wrote", OUT)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
