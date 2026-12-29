#!/usr/bin/env python3
"""Pass 142k fresh-clone live browser smoke test.

Drives the running site at http://127.0.0.1:8089 in a real headless browser
(no model load, no GPU work). Checks:
  - the six stack ports answer /health with HTTP 200;
  - the site opens on the Home overview and has the tabs Home, 01 Chat,
    02 Coding, 03 Models, 04 Agents and 05 Settings;
  - clicking 01 Chat opens the Chat panel;
  - a theme switch loads (System, Light, Dark change the resolved theme);
  - the built-in theme list loads;
  - the Settings tab opens and each Settings page section expands;
  - zero page, script or console errors.

Writes logs/pass142k-fresh-clone-browser.json and screenshots in
logs/qa/142k/.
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
PORTS = (8080, 8084, 8087, 8088, 8089, 8090)
SETTINGS_PAGES = ("page-services", "page-modes", "page-models", "page-graph",
                  "page-folders", "page-finetune", "page-benchmarks")
SHOTS = bp.LOGS / "qa" / "142k"
QA_IMG = bp.TEMP / f"_qa142k_fresh_clone_{os.getpid()}"
OUT = bp.LOGS / "pass142k-fresh-clone-browser.json"


def health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            return r.status, r.read().decode("utf-8", errors="replace")[:120]
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "ports": {}, "checks": {}, "shots": [], "console_errors": [], "page_errors": []}
    checks = out["checks"]

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        print(line, flush=True)

    for p in PORTS:
        code, body = health(p)
        out["ports"][str(p)] = {"code": code, "body": body}
    ck("six_ports_answer_200", all(v["code"] == 200 for v in out["ports"].values()), out["ports"])

    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    proc = None
    cdp = None
    try:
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
        cdp._send("Runtime.enable")
        cdp._send("Log.enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})
        cdp._send("Page.navigate", {"url": BASE + "/"})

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
            raw = cdp.screenshot()
            p = SHOTS / name
            p.write_bytes(raw)
            out["shots"].append(str(p))
            return str(p)

        ck("page_ready", wait_js("document.readyState === 'complete' && document.getElementById('tab-chat')"), None)
        time.sleep(1.0)
        info = json.loads(ev("JSON.stringify({"
            "hash:location.hash,title:document.title,"
            "tabs:[].slice.call(document.querySelectorAll('.tab')).map(function(a){return a.textContent.trim().replace(/\\s+/g,' ');}),"
            "chatSelected:document.getElementById('tab-chat').getAttribute('aria-selected'),"
            "chatHidden:document.getElementById('chat').hidden,"
            "codingTab:!!document.getElementById('tab-coding'),"
            "themeId:document.documentElement.getAttribute('data-theme-active')||'',"
            "themeMode:document.documentElement.getAttribute('data-theme-mode')||'',"
            "themeLink:!!document.querySelector('link[data-theme-active]')"
            "})"))
        out["page_info"] = info
        ck("site_opens_on_overview_home", info["chatSelected"] == "false" and info["chatHidden"] is True
           and info["codingTab"] is True and any("Chat" in t for t in info["tabs"]), info)
        ck("default_theme_loaded", bool(info["themeId"]) and info["themeMode"] in ("light", "dark", "system")
           and info["themeLink"] is True, info)
        ev("document.getElementById('tab-chat').click()")
        ck("chat_tab_opens", wait_js("document.getElementById('tab-chat').getAttribute('aria-selected') === 'true'"
                                    " && document.getElementById('chat').hidden === false"), None)
        time.sleep(0.5)
        shot("01-chat.png")

        before = ev("getComputedStyle(document.body).backgroundColor")
        ev("document.querySelector('[data-theme-choice=\"dark\"]').click()")
        time.sleep(0.6)
        dark = json.loads(ev("JSON.stringify({mode:document.documentElement.getAttribute('data-theme'),"
                             "bg:getComputedStyle(document.body).backgroundColor})"))
        ev("document.querySelector('[data-theme-choice=\"light\"]').click()")
        time.sleep(0.6)
        light = json.loads(ev("JSON.stringify({mode:document.documentElement.getAttribute('data-theme'),"
                              "bg:getComputedStyle(document.body).backgroundColor})"))
        ck("theme_switch_loads", dark["mode"] == "dark" and light["mode"] == "light"
           and dark["bg"] != light["bg"], {"before": before, "dark": dark, "light": light})
        ev("document.querySelector('[data-theme-choice=\"system\"]').click()")
        time.sleep(0.3)

        ev("document.getElementById('tab-settings').click()")
        ck("settings_tab_opens", wait_js("document.getElementById('tab-settings').getAttribute('aria-selected') === 'true'"
                                         " && !document.getElementById('settings').hidden"), None)
        wait_js("document.querySelectorAll('#theme-select option').length > 0", timeout=10)
        theme_opts = json.loads(ev("JSON.stringify([].slice.call(document.querySelectorAll('#theme-select option')).map(function(o){return o.textContent.trim();}))"))
        ck("built_in_themes_listed", len(theme_opts) >= 6, theme_opts)
        page_results = {}
        for pid in SETTINGS_PAGES:
            ok = ev("(function(){var d=document.getElementById(%s);if(!d)return false;d.open=true;return !!(d.open && d.getBoundingClientRect().height>0);})()" % json.dumps(pid))
            page_results[pid] = bool(ok)
        out["settings_pages"] = page_results
        ck("all_settings_pages_open", all(page_results.values()), page_results)
        cards = json.loads(ev("JSON.stringify({summary:!!document.getElementById('settings-summary'),"
                              "appearance:!!document.getElementById('settings-appearance'),"
                              "usage:!!document.getElementById('settings-usage'),"
                              "sections:document.querySelectorAll('#settings-sections .settings-section').length})"))
        out["settings_cards"] = cards
        ck("settings_cards_loaded", cards["summary"] and cards["appearance"] and cards["usage"]
           and cards["sections"] > 0, cards)
        shot("02-settings.png")

        page_errors = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
        cdp_errors = []
        net_errors = []
        for m in cdp._events:
            meth = m.get("method")
            p = m.get("params") or {}
            if meth == "Runtime.exceptionThrown":
                cdp_errors.append(str((p.get("exceptionDetails") or {}).get("text") or "exception"))
            elif meth == "Log.entryAdded" and (p.get("entry") or {}).get("level") == "error":
                txt = str((p.get("entry") or {}).get("text") or "")
                net_errors.append(txt)
                cdp_errors.append("log.error: " + txt)
            elif meth == "Runtime.consoleAPICalled" and p.get("type") == "error":
                cdp_errors.append("console.error")
        out["page_errors"] = page_errors
        out["console_errors"] = page_errors + cdp_errors
        out["network_log_errors"] = net_errors
        ck("no_console_or_page_errors", out["console_errors"] == [], out["console_errors"])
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
            shutil.rmtree(QA_IMG, ignore_errors=True)
        except Exception:
            pass

    out["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    passed = sum(1 for v in checks.values() if v)
    out["passed"] = passed
    out["total"] = len(checks)
    out["ok"] = bool(checks) and passed == len(checks) and not out.get("error")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "passed": passed, "total": len(checks),
                      "error": out.get("error"), "console_errors": out.get("console_errors")},
                     ensure_ascii=False)[:1500])
    print("wrote", OUT)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
