#!/usr/bin/env python3
"""Pass 139: real headless browser screenshots of the 03 Coding chat box.

Takes shots at 430, 390, 1366 and 1920 wide and measures the composer:
main row controls, whether the extra controls are behind a closed "More"
fold, chat message area height, Send visibility and page overflow.
No model is loaded and no chat message is sent.

  python -B scripts/qa_139_coding_browser.py --tag before
  python -B scripts/qa_139_coding_browser.py --tag after
Writes logs/qa/pass139/coding-<tag>-<width>x<height>.png and
logs/pass139-coding-browser-<tag>.json. Temp browser files live under tmp/.
"""
import argparse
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
SHOTS = bp.LOGS / "qa" / "pass139"
QA_IMG = bp.TEMP / f"_qa139_browser_{os.getpid()}"
WIDTHS = [("430x900", 430, 900, True), ("390x844", 390, 844, True),
          ("1366x768", 1366, 768, False), ("1920x1080", 1920, 1080, False)]

METRICS_JS = r"""JSON.stringify((function(){
  function r(el){ if(!el) return null; var b=el.getBoundingClientRect();
    return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),
            left:Math.round(b.left),right:Math.round(b.right),top:Math.round(b.top),bottom:Math.round(b.bottom)}; }
  function visible(el){ if(!el) return false; if(el.closest('[hidden]')) return false;
    if(el.closest('details:not([open])') && !el.closest('summary')) return false;
    var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return false;
    var b=el.getBoundingClientRect(); return b.width>1 && b.height>1; }
  var form=document.getElementById('cw-chat-form');
  var send=document.getElementById('cw-chat-send');
  var msgs=document.getElementById('cw-chat-messages');
  var more=document.getElementById('cw-more');
  var main=document.getElementById('cw-main-row');
  var moreBody=document.getElementById('cw-more-body');
  var labels=[];
  if(main){ main.querySelectorAll('.composer-pick > span').forEach(function(s){
    if(visible(s)) labels.push(s.textContent.trim()); }); }
  if(visible(send)) labels.push('Send');
  var visibleButtons=[];
  if(form){ form.querySelectorAll('button, select, input').forEach(function(c){
    if(visible(c)) visibleButtons.push((c.id||c.tagName)+':'+(c.textContent||c.options&&c.options[c.selectedIndex]&&c.options[c.selectedIndex].text||c.value||'').trim().slice(0,30)); }); }
  var sb=r(send);
  return {
    vw:innerWidth, vh:innerHeight, scrollY:Math.round(window.scrollY),
    docH:document.documentElement.scrollHeight,
    scrollW:document.documentElement.scrollWidth,
    sideways:document.documentElement.scrollWidth > innerWidth + 1,
    form:r(form), messages:r(msgs), send:r(send),
    sendInView: !!sb && sb.x >= -1 && sb.right <= innerWidth + 1 && sb.top >= 0 && sb.bottom <= innerHeight,
    sendNotClipped: !!send && send.scrollWidth <= send.clientWidth + 1,
    mainRowLabels:labels,
    moreExists:!!more, moreOpen: !!(more && more.open),
    moreBodyVisible: visible(moreBody),
    visibleControlsInForm: visibleButtons.length,
    visibleControlIds: visibleButtons.slice(0, 40)
  };
})())"""


EXTRAS_INFO_JS = r"""JSON.stringify((function(){
  function info(el, keyAttr){
    if(!el) return null;
    return {key: keyAttr || el.getAttribute('data-ctx-key') || '',
            text: el.textContent.replace(/\s+/g,' ').trim().slice(0,300),
            hasScan: /Scan/.test(el.textContent), hasSave: /Save limit/.test(el.textContent),
            hasDefault: /Use default/.test(el.textContent),
            hasInput: !!el.querySelector('input[type=number]'),
            hasWarn: !!el.querySelector('.ctx-warn')};
  }
  var cards = [].slice.call(document.querySelectorAll('#models .model-ctx-slot')).map(function(s){
    return info(s.querySelector('.model-ctx'), s.getAttribute('data-ctx-slot')); });
  var front = [].slice.call(document.querySelectorAll('#fd-context-list .fd-context-row')).map(function(r){
    var s = r.querySelector('.model-ctx-slot');
    return info(r.querySelector('.model-ctx'), s ? s.getAttribute('data-ctx-slot') : ''); });
  return {cards: cards.filter(Boolean), front: front.filter(Boolean),
          frontRows: document.querySelectorAll('#fd-context-list .fd-context-row').length,
          slotCount: document.querySelectorAll('.model-ctx-slot').length};
})())"""


def run_extras(cdp, ev, args, shots):
    """Real-browser checks for 03 Models context controls, Swap add, Agents add and Usage totals."""
    out = {}
    cdp._send("Emulation.setDeviceMetricsOverride",
              {"width": 1366, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

    def wait_js(cond, timeout=15.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if ev("JSON.stringify(!!(" + cond + "))") == "true":
                    return True
            except Exception:
                pass
            time.sleep(0.15)
        return False

    def shot(name):
        p = shots / name
        p.write_bytes(cdp.screenshot())
        return str(p)

    # --- 03 Models context controls ---
    ev("location.hash='#models'; 1")
    wait_js("document.querySelector('#models .model-ctx-slot .model-ctx')")
    time.sleep(0.6)
    # Press the first card's real Scan button (reads the GGUF header only, no model load).
    scan_clicked = bool(json.loads(ev("(function(){var b=document.querySelector('#models .model-ctx-slot .model-ctx button'); "
                                      "if(b && /Scan/.test(b.textContent)){b.click(); return JSON.stringify(true);} "
                                      "return JSON.stringify(false);})()")))
    wait_js("Array.prototype.some.call(document.querySelectorAll('#models .model-ctx-slot .model-ctx'), "
            "function(c){return /scanned max/.test(c.textContent);})", timeout=30.0)
    time.sleep(0.5)
    models = json.loads(ev(EXTRAS_INFO_JS))
    models["scanClicked"] = scan_clicked
    warn_text = ev("(function(){var bs=document.querySelectorAll('#models .model-ctx-slot .model-ctx'); "
                   "for(var i=0;i<bs.length;i++){var c=bs[i]; if(!/scanned max/.test(c.textContent)) continue; "
                   "var inp=c.querySelector('input[type=number]'); var w=c.querySelector('.ctx-warn'); "
                   "if(!inp||!w) continue; var old=inp.value; inp.value='999999999'; "
                   "inp.dispatchEvent(new Event('input')); var t=w.textContent; inp.value=old; "
                   "inp.dispatchEvent(new Event('input')); return t;} return '';})()")
    models["warnAboveMax"] = warn_text
    ev("(function(){var c=document.querySelector('#models .model-ctx-slot'); if(c) c.scrollIntoView({block:'center'}); return 1;})()")
    time.sleep(0.3)
    models["screenshot"] = shot(f"models-{args.tag}.png")
    out["models"] = models

    # --- Swap dialog: Add a model button opens the shared add flow ---
    ev("(function(){var bs=Array.prototype.slice.call(document.querySelectorAll('#models button')); "
       "var b=bs.find(function(x){return /^Swap/.test(x.getAttribute('aria-label')||'');}); "
       "if(b){b.click(); return 1;} return 0;})()")
    wait_js("document.getElementById('swap-dialog') && document.getElementById('swap-dialog').open")
    time.sleep(0.6)
    swap_open = json.loads(ev("JSON.stringify({open: !!(document.getElementById('swap-dialog')||{}).open, "
                              "addVisible: (function(){var b=document.getElementById('swap-add'); if(!b) return false; "
                              "var r=b.getBoundingClientRect(); return r.width>1 && r.height>1 && !b.hidden;})()})"))
    ev("document.getElementById('swap-add').click(); 1")
    wait_js("!document.getElementById('model-add-popup').hidden")
    time.sleep(0.4)
    swap_add = json.loads(ev("JSON.stringify({popupOpen: !document.getElementById('model-add-popup').hidden, "
                              "swapClosed: !(document.getElementById('swap-dialog')||{}).open, "
                              "sources: Array.prototype.map.call(document.getElementById('ma-source').options||[], function(o){return o.value;}), "
                              "title: (document.getElementById('model-add-title')||{}).textContent||''})"))
    swap_add["screenshot"] = shot(f"swap-add-{args.tag}.png")
    swap_add.update(swap_open)
    ev("document.getElementById('model-add-close').click(); 1")
    time.sleep(0.3)
    swap_add["popupClosedByButton"] = bool(json.loads(ev("JSON.stringify(document.getElementById('model-add-popup').hidden)")))
    out["swapAdd"] = swap_add

    # --- Agents model pick: Add Model option and button open the same flow ---
    ev("location.hash='#agents'; 1")
    wait_js("document.getElementById('agents-add-model') && document.getElementById('agents-model')")
    time.sleep(0.6)
    agents = json.loads(ev("JSON.stringify({hasAddOption: Array.prototype.some.call(document.getElementById('agents-model').options, function(o){return o.value==='__add_model__';}), "
                            "hasAddButton: !!document.getElementById('agents-add-model')})"))
    ev("document.getElementById('agents-add-model').click(); 1")
    wait_js("!document.getElementById('model-add-popup').hidden")
    time.sleep(0.4)
    agents["popupOpenFromButton"] = bool(json.loads(ev("JSON.stringify(!document.getElementById('model-add-popup').hidden)")))
    agents["screenshot"] = shot(f"agents-add-{args.tag}.png")
    ev("document.getElementById('model-add-close').click(); 1")
    time.sleep(0.3)
    ev("(function(){var s=document.getElementById('agents-model'); s.value='__add_model__'; s.dispatchEvent(new Event('change')); return 1;})()")
    time.sleep(0.3)
    agents["popupOpenFromOption"] = bool(json.loads(ev("JSON.stringify(!document.getElementById('model-add-popup').hidden)")))
    agents["optionRestored"] = ev("document.getElementById('agents-model').value")
    ev("document.getElementById('model-add-close').click(); 1")
    out["agentsAdd"] = agents

    # --- Settings > Usage per-model totals ---
    ev("location.hash='#settings'; 1")
    wait_js("document.querySelector('#usage-model-totals .usage-model-row')")
    time.sleep(0.6)
    usage = json.loads(ev(r"""JSON.stringify((function(){
      var rows=[].slice.call(document.querySelectorAll('#usage-model-totals .usage-model-row'));
      var box=document.getElementById('usage-model-totals');
      var controls=document.getElementById('usage-controls') || document.querySelector('.usage-controls');
      var totalsTop=box?box.getBoundingClientRect().top:0;
      var ctrlTop=controls?controls.getBoundingClientRect().top:0;
      return {count:rows.length,
              aboveTimeWindow: !!(box && controls && box.compareDocumentPosition(controls) & Node.DOCUMENT_POSITION_FOLLOWING),
              rows: rows.map(function(r){return {model:r.getAttribute('data-model'), num:(r.querySelector('.usage-model-num')||{}).textContent||'',
                hasBar:!!r.querySelector('.usage-bar'), hasFill:!!r.querySelector('.usage-bar-fill'),
                hasDelete:!!r.querySelector('.usage-model-del')};})};
    })())"""))
    ev("document.getElementById('usage-model-totals').scrollIntoView({block:'start'}); window.scrollBy(0,-70); 1")
    time.sleep(0.3)
    usage["screenshot"] = shot(f"settings-usage-{args.tag}.png")
    out["usage"] = usage
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="after", choices=["before", "after"])
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--extras", action="store_true",
                    help="Also check 03 Models context controls, Swap add, Agents add and Usage totals at 1366 wide")
    args = ap.parse_args()
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"tag": args.tag, "base": args.base, "shots": [], "details": {},
           "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    svc = bs.BrowserService(ROOT, QA_IMG)
    exe = svc.browser_path()
    if not exe:
        print("no browser found")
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
        cdp = bs._CDP(ws_url, proc, 20.0)
        cdp._send("Page.enable")
        cdp._send("Runtime.enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js, timeout=20.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            cdp.open(args.base + "?qa=139" + name + "#coding")
            deadline = time.monotonic() + 15
            ready = False
            while time.monotonic() < deadline:
                try:
                    ready = bool(json.loads(ev("JSON.stringify(!!(document.querySelector('#cw-chat-form') && document.querySelector('#coding') && !document.querySelector('#coding').hidden && document.querySelector('#cw-chat-send')))")))
                except Exception:
                    ready = False
                if ready:
                    break
                time.sleep(0.15)
            time.sleep(0.9)
            if mobile:
                try:
                    # The chat column stacks below the editor on a phone: scroll it into view so
                    # the shot shows the chat box and the Send button, like the user's screenshot.
                    ev("(function(){var p=document.getElementById('cw-side-panel-chat'); if(!p) return 0; "
                       "var y=Math.max(0, p.getBoundingClientRect().top + window.pageYOffset - 12); "
                       "window.scrollTo(0, y); if(window.scrollY < y - 2) document.documentElement.scrollTop = y; "
                       "if(window.scrollY < y - 2) p.scrollIntoView({block:'start'}); return window.scrollY;})()")
                except Exception:
                    pass
                time.sleep(0.45)
            metrics = json.loads(ev(METRICS_JS))
            shot_path = SHOTS / f"coding-{args.tag}-{name}.png"
            raw = cdp.screenshot()
            shot_path.write_bytes(raw)
            b = raw[:24]
            pw = int.from_bytes(b[16:20], "big")
            ph = int.from_bytes(b[20:24], "big")
            out["shots"].append({"file": str(shot_path), "width": pw, "height": ph,
                                 "matches_view": pw == w and ph == h})
            out["details"][name] = metrics
            print(f"[shot] {name} -> {shot_path.name} ({pw}x{ph}) form_h={metrics['form']['h']} "
                  f"msgs_h={metrics['messages']['h']} send_in_view={metrics['sendInView']}")
            # Open the More fold to confirm the same controls are inside, then close it again.
            ev("(function(){var m=document.getElementById('cw-more'); if(m){m.open=true;} return 1;})()")
            time.sleep(0.25)
            more_metrics = json.loads(ev(METRICS_JS))
            raw_more = cdp.screenshot()
            more_path = SHOTS / f"coding-{args.tag}-{name}-more.png"
            more_path.write_bytes(raw_more)
            reach = json.loads(ev("JSON.stringify((function(){var p=document.getElementById('cw-side-panel-chat'); "
                                  "var last=document.getElementById('cw-computer-btn'); if(!p||!last) return {reach:false}; "
                                  "p.scrollTop=0; p.scrollTop=p.scrollHeight; "
                                  "var pr=p.getBoundingClientRect(), lr=last.getBoundingClientRect(); "
                                  "var ok=lr.top>=pr.top-1 && lr.bottom<=pr.bottom+1; "
                                  "var info={reach:ok, scrollable:p.scrollHeight>p.clientHeight+1, "
                                  "overflowY:getComputedStyle(p).overflowY, lastTop:Math.round(lr.top), "
                                  "lastBottom:Math.round(lr.bottom), panelTop:Math.round(pr.top), panelBottom:Math.round(pr.bottom)}; "
                                  "p.scrollTop=0; return info;})())"))
            more_metrics["moreReach"] = reach
            out["details"][name]["moreState"] = more_metrics
            ev("(function(){var m=document.getElementById('cw-more'); if(m){m.open=false;} return 1;})()")
        if args.extras:
            out["extras"] = run_extras(cdp, ev, args, SHOTS)
        errs = ev("JSON.stringify(window.__qaErrors||[])")
        out["page_errors"] = json.loads(errs) if errs else []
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
    json_path = bp.LOGS / f"pass139-coding-browser-{args.tag}.json"
    json_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", json_path)
    return 1 if out.get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
