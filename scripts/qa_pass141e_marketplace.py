#!/usr/bin/env python3
"""Pass 141e: live browser walk of the marketplaces at three window sizes.

Uses the running stack on http://127.0.0.1:8089 and a real headless browser
over the loopback debug port. At 1920x1080, 1366x768 and 390x844 it:
  - checks the Current and Marketplace tabs show one panel at a time;
  - types "weather" in the MCP search, checks the count text, checks the list
    box scrolls inside itself (scrollHeight > clientHeight) and scrolls to its end;
  - switches to Current and back and checks the search is kept;
  - clicks Get/Setup on the first card and records the page it opens;
  - saves a private MCP server then deletes it;
  - downloads the "osw" skill in the Skills Marketplace then deletes it;
  - checks the tab/search/scroll CSS and collects browser console errors (must be 0).

Writes logs/qa/pass141e/*.png and logs/pass141e-marketplace.json.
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
SHOTS = bp.LOGS / "qa" / "pass141e"
QA_IMG = bp.TEMP / f"_qa141e_browser_{os.getpid()}"
OUT = bp.LOGS / "pass141e-marketplace.json"
VIEWPORTS = [("1920x1080", 1920, 1080, False), ("1366x768", 1366, 768, False),
             ("390x844", 390, 844, True)]
PRIVATE_NAME = "QA 141e Server"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "viewports": {}, "console_errors": [], "cdp_exceptions": [], "log_errors": []}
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
        cdp = bs._CDP(ws_url, proc, 30.0)
        cdp._send("Page.enable")
        cdp._send("Runtime.enable")
        cdp._send("Log.enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js, timeout=30.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=45.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.2)
            return False

        def shot(name):
            p = SHOTS / name
            p.write_bytes(cdp.screenshot())
            return str(p)

        for label, w, h, mobile in VIEWPORTS:
            res = {"width": w, "height": h, "errors": []}
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            cdp.open(BASE + "?qa=141e#settings")
            wait_js("document.querySelector('#settings-mcp') && document.querySelector('#mcp-tab-market')")
            time.sleep(0.8)
            ev("(function(){var t=document.getElementById('tab-settings'); if(t) t.click(); return 1;})()")
            wait_js("document.getElementById('settings') && !document.getElementById('settings').hidden")
            time.sleep(0.4)
            res["tabs_start"] = json.loads(ev("JSON.stringify((function(){"
                "function vis(id){var e=document.getElementById(id); return !!(e && !e.hidden);}"
                "var mt=document.getElementById('mcp-tab-market'), ct=document.getElementById('mcp-tab-computer');"
                "return {mcpCurrentLabel: (ct||{}).textContent||'', mcpMarketLabel: (mt||{}).textContent||'',"
                "mcpCurrentVisible: vis('mcp-panel-computer'), mcpMarketVisible: vis('mcp-panel-market'),"
                "skillsCurrentLabel: ((document.getElementById('skills-tab-computer')||{}).textContent)||'',"
                "skillsMarketLabel: ((document.getElementById('skills-tab-market')||{}).textContent)||'',"
                "skillsCurrentVisible: vis('skills-panel-computer'), skillsMarketVisible: vis('skills-panel-market')};"
                "})())"))
            # MCP > Marketplace
            ev("(function(){var c=document.getElementById('settings-mcp'); if(c) c.scrollIntoView({block:'start'});"
               "window.scrollBy(0,-30); var b=document.getElementById('mcp-tab-market'); if(b) b.click(); return 1;})()")
            wait_js("!document.getElementById('mcp-panel-market').hidden")
            time.sleep(0.3)
            res["tabs_after_market_click"] = json.loads(ev("JSON.stringify((function(){"
                "function vis(id){var e=document.getElementById(id); return !!(e && !e.hidden);}"
                "return {mcpCurrentVisible: vis('mcp-panel-computer'), mcpMarketVisible: vis('mcp-panel-market'),"
                "marketSelected: document.getElementById('mcp-tab-market').getAttribute('aria-selected'),"
                "currentSelected: document.getElementById('mcp-tab-computer').getAttribute('aria-selected')};"
                "})())"))
            # Type weather
            ev("(function(){var i=document.getElementById('mcp-market-search'); i.focus(); i.value='weather';"
               "i.dispatchEvent(new Event('input',{bubbles:true})); return 1;})()")
            wait_js("(function(){var s=document.getElementById('mcp-market-status'); return s && / of [0-9,]+ result/.test(s.textContent);})()")
            time.sleep(0.3)
            res["mcp_weather"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-market-results');"
                "var cs=getComputedStyle(box);"
                "var cards=box.querySelectorAll('.market-card');"
                "var first=cards.length?cards[0]:null;"
                "var tabs=document.querySelector('#settings-mcp .market-tabs');"
                "var row=document.querySelector('#mcp-panel-market .market-search-row');"
                "var tb=tabs?getComputedStyle(tabs):null; var rw=row?getComputedStyle(row):null;"
                "function rect(e){if(!e) return null; var b=e.getBoundingClientRect();"
                "return {x:Math.round(b.x), right:Math.round(b.right)};}"
                "return {status: document.getElementById('mcp-market-status').textContent,"
                "cards: cards.length, firstTitle: first?((first.querySelector('strong')||{}).textContent||''):'',"
                "searchValue: document.getElementById('mcp-market-search').value,"
                "clientHeight: box.clientHeight, scrollHeight: box.scrollHeight,"
                "overflowY: cs.overflowY, maxHeight: cs.maxHeight,"
                "scrollsInside: box.scrollHeight > box.clientHeight + 2 && cs.overflowY === 'auto',"
                "boxWidth: Math.round(box.getBoundingClientRect().width),"
                "boxRight: Math.round(box.getBoundingClientRect().right), vw: innerWidth,"
                "tabsSticky: tb?tb.position:'', rowSticky: rw?rw.position:'',"
                "sideways: document.documentElement.scrollWidth > innerWidth + 1};"
                "})())"))
            res["screenshots"] = []
            res["screenshots"].append(shot(f"141e-{label}-mcp-weather.png"))
            # Scroll the box to its end
            res["scroll_end"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-market-results');"
                "box.scrollTop = box.scrollHeight;"
                "return {before: true};"
                "})())"))
            time.sleep(0.3)
            res["scroll_end"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-market-results');"
                "var atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 2;"
                "var pageY = window.scrollY;"
                "return {scrollTop: Math.round(box.scrollTop), clientHeight: box.clientHeight,"
                "scrollHeight: box.scrollHeight, atEnd: atEnd, pageScrollY: Math.round(pageY)};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-mcp-scrolled.png"))
            # Switch to Current and back; search kept
            ev("(function(){var b=document.getElementById('mcp-tab-computer'); if(b) b.click(); return 1;})()")
            time.sleep(0.3)
            res["current_switch"] = json.loads(ev("JSON.stringify((function(){"
                "function vis(id){var e=document.getElementById(id); return !!(e && !e.hidden);}"
                "return {mcpCurrentVisible: vis('mcp-panel-computer'), mcpMarketVisible: vis('mcp-panel-market'),"
                "currentSelected: document.getElementById('mcp-tab-computer').getAttribute('aria-selected')};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-mcp-current.png"))
            ev("(function(){var b=document.getElementById('mcp-tab-market'); if(b) b.click(); return 1;})()")
            time.sleep(0.4)
            res["back_market"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-market-results');"
                "return {mcpCurrentVisible: !document.getElementById('mcp-panel-computer').hidden,"
                "mcpMarketVisible: !document.getElementById('mcp-panel-market').hidden,"
                "searchValue: document.getElementById('mcp-market-search').value,"
                "status: document.getElementById('mcp-market-status').textContent,"
                "cards: box.querySelectorAll('.market-card').length};"
                "})())"))
            # Open one card (Get/Setup)
            res["open_card"] = json.loads(ev("JSON.stringify((function(){"
                "window.__openedPage=[]; if(!window.__origOpen) window.__origOpen=window.open;"
                "window.open=function(u){ window.__openedPage.push(String(u||'')); return null; };"
                "var b=document.querySelector('#mcp-market-results .market-card .market-get');"
                "if(b) b.click();"
                "window.open=window.__origOpen;"
                "return {clicked: !!b, opened: window.__openedPage.slice(0,2)};"
                "})())"))
            # Install one private MCP then remove it
            ev("(function(){var b=document.getElementById('mcp-tab-computer'); if(b) b.click(); return 1;})()")
            wait_js("!document.getElementById('mcp-panel-computer').hidden")
            ev("(function(){var n=document.getElementById('mcp-private-name'); var c=document.getElementById('mcp-private-command');"
               "if(n) n.value='QA 141e Server'; if(c) c.value='python';"
               "var s=document.getElementById('mcp-private-save'); if(s) s.click(); return 1;})()")
            wait_js("(function(){var b=document.getElementById('mcp-private-list'); return b && b.textContent.indexOf('QA 141e Server') >= 0;})()")
            time.sleep(0.4)
            res["mcp_private_added"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-private-list');"
                "return {cards: box.querySelectorAll('.market-card').length,"
                "hasName: box.textContent.indexOf('QA 141e Server') >= 0,"
                "note: (document.getElementById('mcp-private-note')||{}).textContent||''};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-mcp-private.png"))
            ev("(function(){var cards=document.querySelectorAll('#mcp-private-list .market-card');"
               "for(var i=0;i<cards.length;i++){ if(cards[i].textContent.indexOf('QA 141e Server')>=0){"
               "var b=cards[i].querySelector('button'); if(b){ b.click(); return 1; } } } return 0;})()")
            wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open")
            time.sleep(0.2)
            ev("(function(){var b=document.getElementById('cw-confirm-ok'); if(b) b.click(); return 1;})()")
            wait_js("(function(){var b=document.getElementById('mcp-private-list'); return b && b.textContent.indexOf('QA 141e Server') < 0;})()")
            time.sleep(0.4)
            res["mcp_private_removed"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('mcp-private-list');"
                "return {hasName: box.textContent.indexOf('QA 141e Server') >= 0,"
                "note: (document.getElementById('mcp-private-note')||{}).textContent||''};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-mcp-private-removed.png"))
            # Skills Marketplace: search osw, download, then delete
            ev("(function(){var c=document.getElementById('settings-skills'); if(c) c.scrollIntoView({block:'start'});"
               "window.scrollBy(0,-30); var b=document.getElementById('skills-tab-market'); if(b) b.click(); return 1;})()")
            wait_js("!document.getElementById('skills-panel-market').hidden")
            time.sleep(0.3)
            ev("(function(){var i=document.getElementById('skills-market-search'); i.focus(); i.value='osw';"
               "i.dispatchEvent(new Event('input',{bubbles:true})); return 1;})()")
            time.sleep(0.3)
            res["skills_osw_filter"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-market-results'); var cs=getComputedStyle(box);"
                "var cards=box.querySelectorAll('.market-card');"
                "return {status: document.getElementById('skills-market-status').textContent,"
                "cards: cards.length, firstTitle: cards.length?((cards[0].querySelector('strong')||{}).textContent||''):'',"
                "overflowY: cs.overflowY, maxHeight: cs.maxHeight,"
                "tabsSticky: getComputedStyle(document.querySelector('#settings-skills .market-tabs')).position,"
                "rowSticky: getComputedStyle(document.querySelector('#skills-panel-market .market-search-row')).position};"
                "})())"))
            ev("(function(){var c=document.querySelector('#skills-market-results .market-card .btn-primary'); if(c) c.click(); return 1;})()")
            wait_js("document.getElementById('skill-confirm-dialog') && document.getElementById('skill-confirm-dialog').open", timeout=60.0)
            time.sleep(0.3)
            res["skill_confirm"] = json.loads(ev("JSON.stringify((function(){"
                "var d=document.getElementById('skill-confirm-dialog');"
                "return {open: !!(d && d.open), name: (document.getElementById('skill-confirm-name')||{}).textContent||'',"
                "hash: (document.getElementById('skill-confirm-hash')||{}).textContent||'',"
                "saveDisabled: !!document.getElementById('skill-confirm-save').disabled};"
                "})())"))
            ev("(function(){var b=document.getElementById('skill-confirm-save'); if(b) b.click(); return 1;})()")
            wait_js("!(document.getElementById('skill-confirm-dialog') && document.getElementById('skill-confirm-dialog').open)", timeout=60.0)
            time.sleep(0.6)
            ev("(function(){var b=document.getElementById('skills-tab-computer'); if(b) b.click(); return 1;})()")
            wait_js("document.getElementById('skills-downloaded-list') && document.getElementById('skills-downloaded-list').textContent.indexOf('osw') >= 0", timeout=30.0)
            time.sleep(0.4)
            res["skill_downloaded"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-downloaded-list');"
                "return {cards: box.querySelectorAll('.market-card').length,"
                "hasOsw: box.textContent.toLowerCase().indexOf('osw') >= 0,"
                "note: (document.getElementById('skills-market-status')||{}).textContent||''};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-skills-osw-downloaded.png"))
            ev("(function(){var cards=document.querySelectorAll('#skills-downloaded-list .market-card');"
               "for(var i=0;i<cards.length;i++){ if(cards[i].textContent.toLowerCase().indexOf('osw')>=0){"
               "var b=cards[i].querySelector('button'); if(b){ b.click(); return 1; } } } return 0;})()")
            wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open")
            time.sleep(0.2)
            ev("(function(){var b=document.getElementById('cw-confirm-ok'); if(b) b.click(); return 1;})()")
            wait_js("(function(){var b=document.getElementById('skills-downloaded-list'); return b && b.textContent.toLowerCase().indexOf('osw') < 0;})()")
            time.sleep(0.4)
            res["skill_deleted"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-downloaded-list');"
                "return {hasOsw: box.textContent.toLowerCase().indexOf('osw') >= 0,"
                "note: (document.getElementById('skills-market-status')||{}).textContent||''};"
                "})())"))
            res["screenshots"].append(shot(f"141e-{label}-skills-osw-deleted.png"))
            # Clear with Escape on Skills Marketplace and check count text
            ev("(function(){var b=document.getElementById('skills-tab-market'); if(b) b.click(); return 1;})()")
            time.sleep(0.2)
            ev("(function(){var i=document.getElementById('skills-market-search'); i.value='osw';"
               "i.dispatchEvent(new Event('input',{bubbles:true}));"
               "i.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); return 1;})()")
            time.sleep(0.3)
            res["skills_escape_clear"] = json.loads(ev("JSON.stringify((function(){"
                "return {value: document.getElementById('skills-market-search').value,"
                "status: document.getElementById('skills-market-status').textContent,"
                "cards: document.querySelectorAll('#skills-market-results .market-card').length};"
                "})())"))
            res["page_errors"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
            out["viewports"][label] = res
            time.sleep(0.2)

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
        out["url"] = ev("location.href")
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
    for label, w, h, mobile in VIEWPORTS:
        v = out.get("viewports", {}).get(label) or {}
        print(label, "errors", v.get("page_errors"), "status", (v.get("mcp_weather") or {}).get("status"),
              "scrollEnd", v.get("scroll_end"), "private", (v.get("mcp_private_removed") or {}).get("hasName"),
              "osw", (v.get("skill_deleted") or {}).get("hasOsw"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
