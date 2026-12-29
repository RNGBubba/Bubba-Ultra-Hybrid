#!/usr/bin/env python3
"""Pass 141g: live browser walk of the Skills Marketplace SkillsLLM source.

Uses the running stack on http://127.0.0.1:8089 and a real headless browser
over the loopback debug port. At 1920x1080, 1366x768 and 390x844 it:
  - opens Settings > Skills and switches to the Marketplace tab;
  - types "pdf" and checks both counts: curated list and live SkillsLLM;
  - checks the SkillsLLM card fields, credit link and two buttons;
  - scrolls the SkillsLLM box to its end and checks it scrolls inside itself;
  - clicks the first card's "Open SkillsLLM listing" button, waits for the
    real new tab, records its URL, then closes that tab;
  - uses Clear and Escape, and checks the curated list filters and restores;
  - collects page errors, CDP exceptions and console error log entries (0).

Writes logs/qa/pass141g/*.png and logs/pass141g-browser.json.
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
SHOTS = bp.LOGS / "qa" / "pass141g"
QA_IMG = bp.TEMP / f"_qa141g_browser_{os.getpid()}"
OUT = bp.LOGS / "pass141g-browser.json"
VIEWPORTS = [("1920x1080", 1920, 1080, False), ("1366x768", 1366, 768, False),
             ("390x844", 390, 844, True)]
SEARCH_LIVE = "pdf"
SEARCH_CURATED = "osw"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "search_live": SEARCH_LIVE, "search_curated": SEARCH_CURATED,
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
    all_page_errors = []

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

        def collect_cdp(errors, exceptions):
            for e in list(cdp._events):
                if e.get("method") == "Runtime.exceptionThrown":
                    det = (e.get("params") or {}).get("exceptionDetails") or {}
                    txt = ((det.get("exception") or {}).get("description") or det.get("text") or "exception")
                    exceptions.append(str(txt)[:300])
                elif e.get("method") == "Log.entryAdded":
                    ent = (e.get("params") or {}).get("entry") or {}
                    if ent.get("level") == "error":
                        errors.append(str(ent.get("text") or "")[:300])

        for label, w, h, mobile in VIEWPORTS:
            res = {"width": w, "height": h, "errors": [], "screenshots": []}
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            cdp.open(BASE + "?qa=141g#settings")
            wait_js("document.querySelector('#settings-skills') && document.getElementById('skills-tab-market')")
            time.sleep(0.8)
            ev("(function(){var t=document.getElementById('tab-settings'); if(t) t.click(); return 1;})()")
            wait_js("document.getElementById('settings') && !document.getElementById('settings').hidden")
            time.sleep(0.4)
            res["tabs_start"] = json.loads(ev("JSON.stringify((function(){"
                "function vis(id){var e=document.getElementById(id); return !!(e && !e.hidden);}"
                "return {skillsCurrentLabel: ((document.getElementById('skills-tab-computer')||{}).textContent)||'',"
                "skillsMarketLabel: ((document.getElementById('skills-tab-market')||{}).textContent)||'',"
                "skillsCurrentVisible: vis('skills-panel-computer'), skillsMarketVisible: vis('skills-panel-market')};"
                "})())"))
            # Open Settings > Skills > Marketplace
            ev("(function(){var c=document.getElementById('settings-skills'); if(c) c.scrollIntoView({block:'start'});"
               "window.scrollBy(0,-30); var b=document.getElementById('skills-tab-market'); if(b) b.click(); return 1;})()")
            wait_js("!document.getElementById('skills-panel-market').hidden")
            time.sleep(0.4)
            res["market_open"] = json.loads(ev("JSON.stringify((function(){"
                "function vis(id){var e=document.getElementById(id); return !!(e && !e.hidden);}"
                "return {marketVisible: vis('skills-panel-market'), currentVisible: vis('skills-panel-computer'),"
                "marketSelected: document.getElementById('skills-tab-market').getAttribute('aria-selected'),"
                "curatedSection: !!document.querySelector('#skills-curated-section'),"
                "llmSection: !!document.querySelector('#skills-llm-section'),"
                "llmCredit: ((document.getElementById('skills-llm-credit')||{}).textContent)||'',"
                "llmCreditHref: (document.querySelector('#skills-llm-credit a')||{}).href||''};"
                "})())"))
            # Live search "pdf"
            ev("(function(){var i=document.getElementById('skills-market-search'); i.focus(); i.value='pdf';"
               "i.dispatchEvent(new Event('input',{bubbles:true})); return 1;})()")
            got = wait_js("(function(){var s=document.getElementById('skills-llm-status');"
                          "var cards=document.querySelectorAll('#skills-llm-results .market-card');"
                          "return s && /[0-9,]+ result\\(s\\)\\./.test(s.textContent) && cards.length > 0;})()",
                          timeout=45.0)
            time.sleep(0.4)
            res["search_pdf"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-llm-results'); var cs=getComputedStyle(box);"
                "var cbox=document.getElementById('skills-market-results'); var ccs=getComputedStyle(cbox);"
                "var cards=box.querySelectorAll('.market-card'); var first=cards.length?cards[0]:null;"
                "var metas=first?Array.prototype.map.call(first.querySelectorAll('.market-card-meta'),function(e){return e.textContent;}):[];"
                "var btns=first?Array.prototype.map.call(first.querySelectorAll('button'),function(b){return {text:b.textContent,disabled:!!b.disabled};}):[];"
                "var tabs=document.querySelector('#settings-skills .market-tabs');"
                "var row=document.querySelector('#skills-panel-market .market-search-row');"
                "var tb=tabs?getComputedStyle(tabs):null; var rw=row?getComputedStyle(row):null;"
                "return {searchValue: document.getElementById('skills-market-search').value,"
                "curatedStatus: document.getElementById('skills-market-status').textContent,"
                "curatedLabel: (document.querySelector('#skills-curated-section .market-count-for')||{}).textContent||'',"
                "curatedCards: cbox.querySelectorAll('.market-card').length,"
                "llmStatus: document.getElementById('skills-llm-status').textContent,"
                "llmLabel: (document.querySelector('#skills-llm-section .market-count-for')||{}).textContent||'',"
                "llmCards: cards.length,"
                "firstCard: first ? {name: (first.querySelector('strong')||{}).textContent||'',"
                "owner: metas.filter(function(x){return x.indexOf('Owner:')===0;})[0]||'',"
                "desc: (first.querySelector('.market-card-desc')||{}).textContent||'',"
                "meta: metas, security: metas.filter(function(x){return x.indexOf('SkillsLLM catalog scan')===0;})[0]||'',"
                "buttons: btns, anchors: first.querySelectorAll('a').length} : null,"
                "clientHeight: box.clientHeight, scrollHeight: box.scrollHeight,"
                "overflowY: cs.overflowY, maxHeight: cs.maxHeight,"
                "scrollsInside: box.scrollHeight > box.clientHeight + 2 && cs.overflowY === 'auto',"
                "curatedOverflowY: ccs.overflowY, curatedMaxHeight: ccs.maxHeight,"
                "boxWidth: Math.round(box.getBoundingClientRect().width),"
                "boxRight: Math.round(box.getBoundingClientRect().right), vw: innerWidth,"
                "tabsSticky: tb?tb.position:'', rowSticky: rw?rw.position:'',"
                "sideways: document.documentElement.scrollWidth > innerWidth + 1};"
                "})())"))
            res["search_pdf"]["gotResults"] = bool(got)
            res["screenshots"].append(shot(f"141g-{label}-skillsllm-pdf.png"))
            # Scroll the SkillsLLM box to its end
            ev("(function(){var box=document.getElementById('skills-llm-results'); box.scrollTop = box.scrollHeight; return 1;})()")
            time.sleep(0.3)
            res["scroll_end"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-llm-results');"
                "return {scrollTop: Math.round(box.scrollTop), clientHeight: box.clientHeight,"
                "scrollHeight: box.scrollHeight,"
                "atEnd: box.scrollTop + box.clientHeight >= box.scrollHeight - 2,"
                "pageScrollY: Math.round(window.scrollY)};"
                "})())"))
            res["screenshots"].append(shot(f"141g-{label}-skillsllm-scrolled.png"))
            # Open one card's SkillsLLM listing in a real new tab and close it
            before_targets = targets() or []
            orig_id = next((r.get("id") for r in before_targets if r.get("type") == "page"
                            and str(r.get("url") or "").startswith(BASE)), "")
            ev("(function(){var b=document.querySelector('#skills-llm-results .market-card .skills-llm-listing');"
               "if(b) b.click(); return !!b;})()")
            new_tab = None
            end = time.monotonic() + 10
            while time.monotonic() < end and not new_tab:
                for r in targets() or []:
                    if r.get("type") == "page" and r.get("id") != orig_id:
                        u = str(r.get("url") or "")
                        if u.startswith("https://skillsllm.com/"):
                            new_tab = r
                            break
                if not new_tab:
                    time.sleep(0.2)
            opened = {"clicked": True, "new_tab_url": "", "closed": False, "original_alive": False}
            if new_tab:
                opened["new_tab_url"] = str(new_tab.get("url") or "")
                opened["new_tab_id"] = new_tab.get("id")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/close/{new_tab.get('id')}",
                                                timeout=3.0) as rr:
                        rr.read()
                except Exception:
                    pass
                end = time.monotonic() + 8
                while time.monotonic() < end:
                    now_ids = {r.get("id") for r in (targets() or [])}
                    if new_tab.get("id") not in now_ids:
                        opened["closed"] = True
                        break
                    time.sleep(0.2)
            opened["original_alive"] = bool(ev(
                "(function(){return document.getElementById('skills-llm-results') && "
                "document.querySelectorAll('#skills-llm-results .market-card').length > 0 && "
                "document.getElementById('skills-market-search').value === 'pdf';})()"))
            opened["cards_after"] = int(ev(
                "document.querySelectorAll('#skills-llm-results .market-card').length"))
            res["open_listing"] = opened
            time.sleep(0.2)
            # Clear button resets both lists
            ev("(function(){var b=document.getElementById('skills-market-clear'); if(b) b.click(); return 1;})()")
            wait_js("document.getElementById('skills-market-search').value === '' && "
                    "document.getElementById('skills-market-status').textContent === '5 of 5 result(s).'")
            time.sleep(0.3)
            res["clear"] = json.loads(ev("JSON.stringify((function(){"
                "return {value: document.getElementById('skills-market-search').value,"
                "curatedStatus: document.getElementById('skills-market-status').textContent,"
                "curatedCards: document.querySelectorAll('#skills-market-results .market-card').length,"
                "llmStatus: document.getElementById('skills-llm-status').textContent,"
                "llmCards: document.querySelectorAll('#skills-llm-results .market-card').length};"
                "})())"))
            res["screenshots"].append(shot(f"141g-{label}-skillsllm-cleared.png"))
            # Curated keyword filter, then Escape clears and restores the curated list
            ev("(function(){var i=document.getElementById('skills-market-search'); i.focus(); i.value='osw';"
               "i.dispatchEvent(new Event('input',{bubbles:true})); return 1;})()")
            wait_js("document.getElementById('skills-market-status').textContent === '1 of 5 result(s).'")
            time.sleep(0.2)
            res["search_osw"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-market-results'); var cards=box.querySelectorAll('.market-card');"
                "return {searchValue: document.getElementById('skills-market-search').value,"
                "curatedStatus: document.getElementById('skills-market-status').textContent,"
                "curatedCards: cards.length,"
                "firstTitle: cards.length?((cards[0].querySelector('strong')||{}).textContent||''):'',"
                "llmStatus: document.getElementById('skills-llm-status').textContent};"
                "})())"))
            ev("(function(){var i=document.getElementById('skills-market-search');"
               "i.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); return 1;})()")
            wait_js("document.getElementById('skills-market-search').value === '' && "
                    "document.getElementById('skills-market-status').textContent === '5 of 5 result(s).'")
            time.sleep(0.3)
            res["escape_clear"] = json.loads(ev("JSON.stringify((function(){"
                "var box=document.getElementById('skills-market-results'); var cards=box.querySelectorAll('.market-card');"
                "return {value: document.getElementById('skills-market-search').value,"
                "curatedStatus: document.getElementById('skills-market-status').textContent,"
                "curatedCards: cards.length,"
                "firstTitle: cards.length?((cards[0].querySelector('strong')||{}).textContent||''):'',"
                "downloadButtons: box.querySelectorAll('.market-card .btn-primary').length,"
                "llmStatus: document.getElementById('skills-llm-status').textContent,"
                "llmCards: document.querySelectorAll('#skills-llm-results .market-card').length,"
                "curatedCredit: (document.getElementById('skills-market-credit')||{}).textContent||''};"
                "})())"))
            res["screenshots"].append(shot(f"141g-{label}-skillsllm-curated.png"))
            res["errors"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
            all_page_errors.extend(res["errors"])
            collect_cdp(out["log_errors"], out["cdp_exceptions"])
            out["viewports"][label] = res
            time.sleep(0.2)

        out["console_errors"] = list(all_page_errors)
        out["url"] = ev("location.href")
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
    out.setdefault("finished", time.strftime("%Y-%m-%d %H:%M:%S"))
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT)
    ok = (not out.get("error")) and out.get("console_errors") == [] and not out.get("cdp_exceptions") \
        and not out.get("log_errors")
    for label, w, h, mobile in VIEWPORTS:
        v = out.get("viewports", {}).get(label) or {}
        sp = v.get("search_pdf") or {}
        so = v.get("search_osw") or {}
        ol = v.get("open_listing") or {}
        print(label, "pdf curated", sp.get("curatedStatus"), "llm", sp.get("llmStatus"),
              "cards", sp.get("llmCards"), "scrollEnd", (v.get("scroll_end") or {}).get("atEnd"),
              "newTab", ol.get("new_tab_url"), "closed", ol.get("closed"),
              "osw curated", so.get("curatedStatus"), "escape", (v.get("escape_clear") or {}).get("curatedStatus"),
              "errors", v.get("errors"))
        if not (sp.get("gotResults") and sp.get("llmCards", 0) > 0
                and sp.get("curatedStatus") == "0 of 5 result(s)."
                and (v.get("scroll_end") or {}).get("atEnd") is True
                and ol.get("new_tab_url", "").startswith("https://skillsllm.com/")
                and ol.get("closed") is True and ol.get("original_alive") is True
                and (v.get("clear") or {}).get("value") == ""
                and (v.get("clear") or {}).get("curatedStatus") == "5 of 5 result(s)."
                and so.get("curatedStatus") == "1 of 5 result(s)."
                and (v.get("escape_clear") or {}).get("curatedStatus") == "5 of 5 result(s)."
                and (v.get("escape_clear") or {}).get("firstTitle", "") != ""
                and ((sp.get("firstCard") or {}).get("anchors", -1) == 0)
                and len((sp.get("firstCard") or {}).get("buttons") or []) == 2):
            ok = False
            print("viewport check failed:", label)
    print("console_errors", len(out.get("console_errors") or []),
          "cdp_exceptions", len(out.get("cdp_exceptions") or []),
          "log_errors", len(out.get("log_errors") or []))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
