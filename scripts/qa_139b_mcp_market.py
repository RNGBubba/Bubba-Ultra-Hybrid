#!/usr/bin/env python3
"""Pass 139b: real headless browser check of Settings > MCP > Marketplace.

Opens the live site, clicks into Settings > MCP > Marketplace, types one
search into the search box and presses Search, then reads the status, the
result cards and the browser console errors. No model load and no GPU work.

Writes logs/qa/pass139b/mcp-market-after.png and logs/pass139b-mcp-market.json.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402

BASE = "http://127.0.0.1:8089/"
QUERY = "weather"
SHOTS = bp.LOGS / "qa" / "pass139b"
QA_IMG = bp.TEMP / f"_qa139b_browser_{os.getpid()}"
OUT = bp.LOGS / "pass139b-mcp-market.json"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE, "query": QUERY,
           "console_errors": [], "cdp_exceptions": [], "log_errors": []}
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
    try:
        ws_url = ""
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not ws_url:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1.0) as rr:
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

        def ev(js, timeout=25.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=40.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.2)
            return False

        cdp._send("Emulation.setDeviceMetricsOverride",
                  {"width": 1366, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
        cdp.open(BASE + "?qa=139b#settings")
        wait_js("document.querySelector('#settings-mcp') && document.querySelector('#mcp-tab-market')")
        time.sleep(1.0)
        # Click into Settings, then MCP > Marketplace.
        ev("(function(){var t=document.getElementById('tab-settings'); if(t) t.click(); return 1;})()")
        time.sleep(0.4)
        ev("(function(){var b=document.getElementById('mcp-tab-market'); if(b) b.click(); return 1;})()")
        time.sleep(0.4)
        pre = json.loads(ev("JSON.stringify((function(){"
                            "var c=document.getElementById('settings-mcp'); var m=document.getElementById('mcp-panel-market');"
                            "var b=document.getElementById('mcp-tab-market'); var st=document.getElementById('mcp-market-status');"
                            "if(c) c.scrollIntoView({block:'start'}); window.scrollBy(0,-40);"
                            "return {settingsVisible: !!document.getElementById('settings') && !document.getElementById('settings').hidden,"
                            "cardVisible: !!c && c.getBoundingClientRect().height>1,"
                            "tabActive: !!b && b.getAttribute('aria-selected')==='true',"
                            "panelVisible: !!m && !m.hidden,"
                            "statusBefore: st?st.textContent:'',"
                            "cardsBefore: document.querySelectorAll('#mcp-market-results .market-card').length};})())"))
        out["before_search"] = pre
        # Type one search and press Search.
        ev("(function(){var i=document.getElementById('mcp-market-search'); if(!i) return 0;"
           "i.focus(); i.value='weather'; i.dispatchEvent(new Event('input',{bubbles:true}));"
           "var b=document.getElementById('mcp-market-search-btn'); if(b) b.click(); return 1;})()")
        wait_js("(function(){var st=document.getElementById('mcp-market-status'); if(!st) return false;"
                "var t=st.textContent.trim(); return t.length>0 && t.indexOf('Reading the marketplace list')<0;})()",
                timeout=50.0)
        time.sleep(1.0)
        after = json.loads(ev("JSON.stringify((function(){"
                              "var st=document.getElementById('mcp-market-status');"
                              "var cards=document.querySelectorAll('#mcp-market-results .market-card');"
                              "var first=cards.length?cards[0].querySelector('strong'):null;"
                              "var m=document.getElementById('mcp-panel-market'); var b=document.getElementById('mcp-tab-market');"
                              "if(m) m.scrollIntoView({block:'start'}); window.scrollBy(0,-60);"
                              "return {status: st?st.textContent:'',"
                              "statusClass: st?st.className:'',"
                              "resultCount: cards.length,"
                              "firstTitle: first?first.textContent:'',"
                              "firstCardText: cards.length?cards[0].textContent.replace(/\\s+/g,' ').trim().slice(0,240):'',"
                              "hasGetButton: !!(cards.length && cards[0].querySelector('.market-get')),"
                              "moreHidden: !!(document.getElementById('mcp-market-more')||{}).hidden,"
                              "tabActive: !!b && b.getAttribute('aria-selected')==='true',"
                              "panelVisible: !!m && !m.hidden,"
                              "searchValue: (document.getElementById('mcp-market-search')||{}).value||''};})())"))
        out["after_search"] = after
        time.sleep(0.3)
        shot = SHOTS / "mcp-market-after.png"
        shot.write_bytes(cdp.screenshot())
        out["screenshot"] = str(shot)
        out["url"] = ev("location.href")
        out["console_errors"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
        for e in list(cdp._events):
            if e.get("method") == "Runtime.exceptionThrown":
                det = (e.get("params") or {}).get("exceptionDetails") or {}
                txt = ((det.get("exception") or {}).get("description") or det.get("text") or "exception")
                out["cdp_exceptions"].append(str(txt)[:300])
            elif e.get("method") == "Log.entryAdded":
                ent = (e.get("params") or {}).get("entry") or {}
                if ent.get("level") == "error":
                    out["log_errors"].append(str(ent.get("text") or "")[:300])
        print(json.dumps({"before": pre, "after": after, "console_errors": out["console_errors"],
                          "cdp_exceptions": out["cdp_exceptions"], "log_errors": out["log_errors"]},
                         ensure_ascii=False, indent=2)[:3000])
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
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    errs = out.get("console_errors") or []
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT)
    ok = (not out.get("error")) and errs == [] and not out.get("cdp_exceptions") and not out.get("log_errors")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
