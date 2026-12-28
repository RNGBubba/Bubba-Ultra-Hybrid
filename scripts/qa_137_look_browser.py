#!/usr/bin/env python3
"""Pass 137 look pass: headless browser screenshots and layout checks.

Extends the pass 134b CDP browser harness (logs/qa_134b_browser.py) with:
- every tab, Settings section, theme editor, Add Model flow and empty state
- three widths (1920x1080, 1366x768, 390x844) in light and dark themes
- per-shot checks: horizontal overflow, clipped/spilled elements, console
  errors and failed requests, text contrast ratio, empty states, hover
  feedback and keyboard focus rings
- top bar fit sweep 1101..1366 and coding workspace phone metrics

Run with the isolated dry-run stack up (ports 18080-18090), for example:
  python -B scripts/qa_137_look_browser.py
  python -B scripts/qa_137_look_browser.py --only chat,coding
  python -B scripts/qa_137_look_browser.py --topbar-sweep
No model is loaded. All temporary browser files live under tmp/.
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

BASE = "http://127.0.0.1:18089/"
SHOTS = bp.LOGS / "qa" / "final"
OUT_JSON = bp.LOGS / "pass137-look.json"
QA_IMG = bp.TEMP / f"_qa137_browser_{os.getpid()}"

WIDTHS = [("1920x1080", 1920, 1080, False), ("1366x768", 1366, 768, False),
          ("390x844", 390, 844, True)]
THEMES = ["light", "dark"]

CONFIG_SECTIONS = [
    ("general", "General"), ("models", "Models"), ("endpoints", "Endpoints"),
    ("chat", "Chat"), ("coding", "Coding"), ("agents", "Agents"),
    ("tools", "Tools"), ("memory", "Memory"), ("missions", "Missions"),
    ("benchmarks", "Benchmarks"), ("fine-tune", "Fine-Tune"),
    ("backups", "Backups"), ("advanced", "Advanced"),
]

# JS helpers (strings evaluated in the page).
JS_CONTRAST = r"""(function(){
  function parseColor(s){ var m=String(s).match(/rgba?\(([^)]+)\)/); if(!m) return null;
    var p=m[1].split(',').map(function(x){return parseFloat(x);});
    return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
  function lum(c){ function f(v){v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function blend(top,bot){ var a=top.a; return {r:top.r*a+bot.r*(1-a), g:top.g*a+bot.g*(1-a), b:top.b*a+bot.b*(1-a), a:1}; }
  function effBg(el){ var chain=[]; var n=el;
    while(n && n.nodeType===1){ var cs=getComputedStyle(n); chain.push(parseColor(cs.backgroundColor)); n=n.parentElement; }
    var base={r:255,g:255,b:255,a:1};
    for(var i=chain.length-1;i>=0;i--){ var c=chain[i]; if(c && c.a>0) base=blend(c,base); }
    return base; }
  function effFg(cs, bg){ var c=parseColor(cs.color); if(!c) return bg; if(c.a<1) return blend(c,bg); return c; }
  function ratio(f,b){ var l1=lum(f), l2=lum(b); var hi=Math.max(l1,l2), lo=Math.min(l1,l2); return (hi+0.05)/(lo+0.05); }
  function visible(el){ var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)===0) return false;
    if(el.closest('details:not([open])') && !el.closest('summary')) return false;
    var r=el.getBoundingClientRect(); if(r.width<1||r.height<1) return false; if(el.closest('[hidden]')) return false; return true; }
  function sel(el){ var s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    var cl=(el.className&&typeof el.className==='string')?el.className.trim().split(/\s+/).slice(0,2).join('.'):'';
    if(cl) s+='.'+cl; return s; }
  var vh=innerHeight, vw=innerWidth; var out=[];
  var nodes=document.querySelectorAll('body *');
  for(var i=0;i<nodes.length;i++){
    var el=nodes[i];
    if(['SCRIPT','STYLE','NOSCRIPT','SVG','PATH','OPTION','SELECT','TEXTAREA','CANVAS'].indexOf(el.tagName)>=0) continue;
    var hasText=false;
    for(var k=0;k<el.childNodes.length;k++){ var cn=el.childNodes[k]; if(cn.nodeType===3 && cn.nodeValue.trim().length>0){hasText=true;break;} }
    if(!hasText) continue;
    if(!visible(el)) continue;
    var r=el.getBoundingClientRect();
    if(r.bottom < -2 || r.top > vh+2 || r.right < -2 || r.left > vw+2) continue;
    var cs=getComputedStyle(el); var bg=effBg(el); var fg=effFg(cs,bg);
    var fs=parseFloat(cs.fontSize)||16; var fw=parseInt(cs.fontWeight,10)||400;
    var large = fs>=24 || (fs>=18.66 && fw>=700);
    var cr=ratio(fg,bg);
    out.push({ratio:Math.round(cr*100)/100, need:large?3:4.5, large:large, tag:sel(el),
      text:(el.textContent||'').trim().replace(/\s+/g,' ').slice(0,70), color:cs.color,
      bg:'rgb('+Math.round(bg.r)+','+Math.round(bg.g)+','+Math.round(bg.b)+')', px:fs, fw:fw});
  }
  out.sort(function(a,b){return a.ratio-b.ratio;});
  var fails=out.filter(function(x){return x.ratio + 0.005 < x.need;});
  return JSON.stringify({count:out.length, min:out[0]||null, fails:fails.slice(0,12), lowest:out.slice(0,5)});
})()"""

JS_OVERFLOW = r"""(function(){
  var vw=innerWidth, vh=innerHeight, de=document.documentElement;
  function isVisible(el){var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)===0) return false;
    var r=el.getBoundingClientRect(); return r.width>0&&r.height>0;}
  function sel(el){ var s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    var cl=(el.className&&typeof el.className==='string')?el.className.trim().split(/\s+/).slice(0,2).join('.'):'';
    if(cl) s+='.'+cl; return s; }
  function inScroller(el){ var n=el.parentElement;
    while(n&&n!==document.body){ var cs=getComputedStyle(n); if(cs.overflowX==='auto'||cs.overflowX==='scroll') return true; n=n.parentElement; }
    return false; }
  var off=[], clip=[], spill=[];
  var all=document.querySelectorAll('body *');
  for(var i=0;i<all.length;i++){
    var el=all[i];
    if(el.closest('dialog:not([open]),[hidden]')) continue;
    if(el.classList.contains('skip-link')) continue;
    if(!isVisible(el)) continue;
    var cs=getComputedStyle(el); var r=el.getBoundingClientRect();
    if(el.tagName!=='HTML' && (r.right > vw + 1.5 || r.left < -1.5) && !inScroller(el)){
      off.push({tag:sel(el), left:Math.round(r.left), right:Math.round(r.right), w:Math.round(r.width)});
    }
    var inView = !(r.bottom < -2 || r.top > vh+2);
    if(inView && ['INPUT','TEXTAREA','SELECT','OPTION','SVG','PATH','CANVAS','IMG'].indexOf(el.tagName)<0
       && (cs.overflowX==='hidden'||cs.overflowX==='clip') && el.scrollWidth > el.clientWidth + 2){
      clip.push({tag:sel(el), sw:el.scrollWidth, cw:el.clientWidth, ellipsis:(cs.textOverflow==='ellipsis'),
        text:(el.textContent||'').trim().replace(/\s+/g,' ').slice(0,60)});
    }
    if(inView && cs.overflowX==='visible' && el.children.length && ['HTML','BODY'].indexOf(el.tagName)<0){
      for(var k=0;k<el.children.length;k++){
        var ch=el.children[k]; if(!isVisible(ch)) continue; var cr=ch.getBoundingClientRect();
        if(cr.bottom < -2 || cr.top > vh+2) continue;
        if(cr.right > r.right + 2 || cr.left < r.left - 2){
          spill.push({tag:sel(el), child:sel(ch), parent:[Math.round(r.left),Math.round(r.right)], childRect:[Math.round(cr.left),Math.round(cr.right)]});
          break;
        }
      }
    }
  }
  function uniq(a){var s={},o=[]; a.forEach(function(x){var k=JSON.stringify(x); if(!s[k]){s[k]=1;o.push(x);}}); return o;}
  off=uniq(off).slice(0,20); clip=uniq(clip).slice(0,20); spill=uniq(spill).slice(0,20);
  return JSON.stringify({innerWidth:vw, clientWidth:de.clientWidth, scrollWidth:de.scrollWidth,
    bodyScrollWidth:document.body.scrollWidth, horizontalOverflow: de.scrollWidth > vw + 1,
    scrollHeight:de.scrollHeight, offscreen:off, clipped:clip, spill:spill});
})()"""

JS_TOPBAR = r"""(function(){
  var tb=document.querySelector('.topbar'); if(!tb) return JSON.stringify({error:'no topbar'});
  var r=tb.getBoundingClientRect(); var parts={};
  ['.brand','.tabs','.theme-pick','.topbar-status'].forEach(function(s){
    var e=document.querySelector(s); if(!e) return; var b=e.getBoundingClientRect();
    parts[s]={left:Math.round(b.left),right:Math.round(b.right),top:Math.round(b.top),bottom:Math.round(b.bottom),
      w:Math.round(b.width),h:Math.round(b.height),sw:e.scrollWidth,cw:e.clientWidth,sh:e.scrollHeight,ch:e.clientHeight};
  });
  var tabs=Array.from(document.querySelectorAll('.tabs .tab')).map(function(t){
    var b=t.getBoundingClientRect(); return {id:t.id,left:Math.round(b.left),right:Math.round(b.right),
      top:Math.round(b.top),bottom:Math.round(b.bottom),sw:t.scrollWidth,cw:t.clientWidth,text:t.innerText.trim()};
  });
  var overlap=[]; var names=['.brand','.tabs','.theme-pick','.topbar-status'];
  for(var i=0;i<names.length;i++)for(var j=i+1;j<names.length;j++){
    var a=parts[names[i]],b=parts[names[j]]; if(!a||!b) continue;
    var hov=!(a.right<=b.left+1||b.right<=a.left+1); var vov=!(a.bottom<=b.top+1||b.bottom<=a.top+1);
    if(hov&&vov) overlap.push([names[i],names[j]]);
  }
  var rows={}; tabs.forEach(function(t){rows[t.top]=1;});
  var clipped=[]; Object.keys(parts).forEach(function(k){var p=parts[k];
    if(p.right>r.right+1||p.left<r.left-1||p.bottom>r.bottom+1||p.top<r.top-1) clipped.push(k);});
  var tabClipped=tabs.filter(function(t){return t.sw>t.cw+1;}).map(function(t){return t.id;});
  return JSON.stringify({vw:innerWidth, topbar:{left:Math.round(r.left),right:Math.round(r.right),top:Math.round(r.top),
    bottom:Math.round(r.bottom),h:Math.round(r.height),sw:tb.scrollWidth,cw:tb.clientWidth}, parts:parts,
    tabRows:Object.keys(rows).length, tabs:tabs, overlap:overlap, partsOutside:clipped, tabsClipped:tabClipped,
    fits: overlap.length===0 && clipped.length===0 && tabClipped.length===0 && Object.keys(rows).length===1 && tb.scrollWidth<=tb.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth+1});
})()"""

JS_CODING = r"""(function(){
  var ws=document.getElementById('coding-workspace'); if(!ws) return JSON.stringify({error:'no workspace'});
  var wr=ws.getBoundingClientRect(); var parts={};
  ['.cw-strip','#cw-side','.cw-main','#cw-chat'].forEach(function(s){
    var e=document.querySelector(s); if(!e) return; var r=e.getBoundingClientRect(); var cs=getComputedStyle(e);
    parts[s]={display:cs.display,left:Math.round(r.left),top:Math.round(r.top),w:Math.round(r.width),h:Math.round(r.height),
      visible:r.width>1&&r.height>1&&cs.display!=='none'&&cs.visibility!=='hidden'};
  });
  var vis=Object.keys(parts).filter(function(k){return parts[k].visible;});
  var widths=vis.map(function(k){return parts[k].w;});
  return JSON.stringify({vw:innerWidth, ws:{left:Math.round(wr.left),w:Math.round(wr.width),h:Math.round(wr.height)},
    parts:parts, visibleColumns:vis, minVisibleWidth:widths.length?Math.min.apply(null,widths):0,
    docOverflow: document.documentElement.scrollWidth>innerWidth+1});
})()"""

JS_EMPTY = r"""(function(){
  var out=[];
  document.querySelectorAll('[id$="-empty"], [class*="empty"], .summary-strip, .ft-hint.ft-guard-note, #models-summary, #ft-summary, #bm-summary, #agents-summary').forEach(function(e){
    if(e.closest('[hidden]')) return; var cs=getComputedStyle(e); if(cs.display==='none'||cs.visibility==='hidden') return;
    var r=e.getBoundingClientRect(); if(r.width<1||r.height<1) return;
    var t=(e.innerText||'').trim().replace(/\s+/g,' '); if(!t) return;
    out.push({id:e.id||'', cls:(typeof e.className==='string'?e.className.split(/\s+/).slice(0,2).join('.'):''), text:t.slice(0,180)});
  });
  var seen={}, res=[]; out.forEach(function(x){var k=x.id+x.text; if(!seen[k]){seen[k]=1; res.push(x);}});
  return JSON.stringify(res.slice(0,14));
})()"""

JS_PICK = r"""(function(rootSel){
  var root=document.querySelector(rootSel); if(!root) return '';
  function ok(el){
    if(!el||el.disabled) return false;
    if(el.getAttribute('aria-pressed')==='true'||el.getAttribute('aria-selected')==='true') return false;
    var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)===0) return false;
    if(el.closest('[hidden]')) return false;
    var r=el.getBoundingClientRect(); if(r.width<6||r.height<6) return false;
    if(r.bottom<4||r.top>innerHeight-4||r.right<4||r.left>innerWidth-4) return false;
    return true;
  }
  var groups=['button, a[href], summary', 'select, input:not([type=hidden]), textarea'];
  for(var g=0;g<groups.length;g++){
    var nodes=root.querySelectorAll(groups[g]);
    for(var i=0;i<nodes.length;i++){
      var el=nodes[i]; if(!ok(el)) continue;
      el.setAttribute('data-qa-hover','1');
      return '[data-qa-hover="1"]';
    }
  }
  return '';
})"""

JS_STYLE_SIG = r"""(function(sel){
  var el=document.querySelector(sel); if(!el) return null;
  var cs=getComputedStyle(el);
  return JSON.stringify({outline:cs.outlineStyle+' '+cs.outlineWidth+' '+cs.outlineColor,
    boxShadow:cs.boxShadow, bg:cs.backgroundColor, color:cs.color, border:cs.borderColor,
    textDecoration:cs.textDecorationLine, cursor:cs.cursor, transform:cs.transform});
})"""


def parse_png_size(raw):
    if len(raw) < 24:
        return 0, 0
    return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", default=str(SHOTS))
    ap.add_argument("--json", default=str(OUT_JSON))
    ap.add_argument("--only", default="", help="comma list of entity keys")
    ap.add_argument("--widths", default="1920x1080,1366x768,390x844")
    ap.add_argument("--themes", default="light,dark")
    ap.add_argument("--topbar-sweep", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/") + "/"
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    only = [x.strip() for x in args.only.split(",") if x.strip()]
    width_names = [x.strip() for x in args.widths.split(",") if x.strip()]
    widths = [w for w in WIDTHS if w[0] in width_names]
    themes = [t for t in THEMES if t in [x.strip() for x in args.themes.split(",")]]

    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": base, "out": str(out_dir),
           "shots": {}, "page_errors": {}, "failed_requests": {}, "topbar_sweep": {}}
    try:
        if Path(args.json).exists():
            old = json.loads(Path(args.json).read_text(encoding="utf-8"))
            res["shots"] = old.get("shots", {})
            res["page_errors"] = old.get("page_errors", {})
            res["failed_requests"] = old.get("failed_requests", {})
            res["topbar_sweep"] = old.get("topbar_sweep", {})
    except Exception:
        pass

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
    args_b = [str(exe), "--headless=new", f"--remote-debugging-port={port}",
              "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
              "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-gpu",
              "--mute-audio", "--disable-popup-blocking", f"--user-data-dir={profile}", "about:blank"]
    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
    proc = subprocess.Popen(args_b, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **kwargs)
    cdp = None
    try:
        ws_url = ""
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and not ws_url:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1.0) as r:
                    rows = json.loads(r.read().decode("utf-8", errors="replace"))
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
        for dom in ("Page", "Runtime", "DOM", "Network", "Log", "CSS"):
            cdp._send(dom + ".enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        req_urls = {}

        def drain_events():
            out = {"console_errors": [], "failed_requests": []}
            evs = cdp._events[:]
            cdp._events.clear()
            for e in evs:
                m = e.get("method")
                p = e.get("params") or {}
                if m == "Runtime.exceptionThrown":
                    d = p.get("exceptionDetails") or {}
                    txt = ((d.get("exception") or {}).get("description") or d.get("text") or "script error")
                    out["console_errors"].append(str(txt)[:300])
                elif m == "Runtime.consoleAPICalled" and p.get("type") == "error":
                    parts = []
                    for a in p.get("args") or []:
                        parts.append(str(a.get("value", a.get("description", "")))[:200])
                    out["console_errors"].append("console.error: " + " ".join(parts)[:300])
                elif m == "Log.entryAdded":
                    en = p.get("entry") or {}
                    if en.get("level") == "error":
                        out["console_errors"].append(("log: " + str(en.get("text") or ""))[:300])
                elif m == "Network.requestWillBeSent":
                    req_urls[p.get("requestId")] = (p.get("request") or {}).get("url", "")
                elif m == "Network.responseReceived":
                    r = p.get("response") or {}
                    if int(r.get("status") or 0) >= 400:
                        out["failed_requests"].append({"url": r.get("url", ""), "status": r.get("status")})
                elif m == "Network.loadingFailed":
                    rid = p.get("requestId")
                    url = req_urls.get(rid, "")
                    if "favicon" in url:
                        continue
                    out["failed_requests"].append({"url": url, "error": p.get("errorText", ""),
                                                   "canceled": bool(p.get("canceled"))})
            return out

        def ev(js, timeout=25.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def evj(js):
            raw = ev(js)
            return json.loads(raw) if isinstance(raw, str) and raw else raw

        def wait(js, timeout=12.0, step=0.15):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + js + "))") is True:
                        return True
                    if ev("JSON.stringify(!!(" + js + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(step)
            return False

        nonce = [0]

        def open_page(hash_name):
            nonce[0] += 1
            cdp.open(f"{base}?qa={nonce[0]}#{hash_name}")
            cdp._events.clear()
            # Measure settled styles: no transitions/animations and no smooth scroll.
            ev("(function(){var s=document.createElement('style'); s.id='qa137-settle';"
               "s.textContent='*,*::before,*::after{transition:none !important;animation:none !important;"
               "scroll-behavior:auto !important;}'; document.head.append(s); return true;})()")

        def set_view(width, height, mobile):
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile})
            time.sleep(0.25)

        def set_theme(theme):
            ev("(function(){var b=document.querySelector('.theme-btn[data-theme-choice=" + json.dumps(theme) + "]');"
               "if(b) b.click(); return true;})()")
            wait("document.documentElement.getAttribute('data-theme') === " + json.dumps(theme), 6)
            time.sleep(0.3)

        def scroll_to(sel, extra=0):
            ev("(function(){var e=document.querySelector(" + json.dumps(sel) + "); if(!e) return false;"
               "var off = window.innerWidth > 1100 ? 82 : 8;"
               "var y = e.getBoundingClientRect().top + window.scrollY - off - " + str(extra) + ";"
               "window.scrollTo({top: Math.max(0, y), behavior: 'instant'}); return true;})()")
            time.sleep(0.25)

        def scroll_top():
            ev("window.scrollTo({top:0,left:0,behavior:'instant'}); true")
            time.sleep(0.2)

        def pick_interactive(root_sel):
            js = "(function(){var f=" + JS_PICK + "; return f(" + json.dumps(root_sel) + ");})()"
            return ev(js) or ""

        def _style_of(sel):
            return evj("(function(){return (" + JS_STYLE_SIG + ")(" + json.dumps(sel) + ");})()")

        def _desc_of(sel):
            try:
                return evj("JSON.stringify((function(){var e=document.querySelector(" + json.dumps(sel) + "); if(!e) return null;"
                           "return {tag:e.tagName.toLowerCase(), id:e.id, cls:String(e.className||'').slice(0,40),"
                           "text:(e.innerText||e.getAttribute('aria-label')||'').trim().replace(/\\s+/g,' ').slice(0,40)};})())")
            except Exception:
                return None

        def _forced_hover(sel):
            before = _style_of(sel)
            doc = cdp._send("DOM.getDocument", {"depth": 0})
            q = cdp._send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": sel})
            node_id = q.get("nodeId")
            if not node_id:
                return before, None
            cdp._send("CSS.forcePseudoState", {"nodeId": node_id, "forcedPseudoClasses": ["hover"]})
            time.sleep(0.1)
            after = _style_of(sel)
            cdp._send("CSS.forcePseudoState", {"nodeId": node_id, "forcedPseudoClasses": []})
            return before, after

        def hover_check(sel):
            if not sel:
                return {"target": "", "hovered": False, "changed": False, "note": "no visible control found"}
            try:
                cdp._send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 1, "y": 1})
                time.sleep(0.08)
                target = _desc_of(sel)
                before, after = _forced_hover(sel)
                diffs = [k for k in (before or {}) if after and before[k] != after[k]]
                used = sel
                fallback = False
                if not diffs:
                    fb = ev("(function(){var e=document.querySelector('.theme-btn[aria-pressed=\"false\"]')"
                            "||document.querySelector('.tab[aria-selected=\"true\"]'); if(!e) return '';"
                            "e.setAttribute('data-qa-hover','1'); return '[data-qa-hover=\"1\"]';})()")
                    if fb:
                        used = fb
                        target = _desc_of(fb)
                        before, after = _forced_hover(fb)
                        diffs = [k for k in (before or {}) if after and before[k] != after[k]]
                        fallback = bool(diffs)
                ev("(function(){document.querySelectorAll('[data-qa-hover]').forEach(function(e){e.removeAttribute('data-qa-hover');}); return true;})()")
                return {"target": used, "target_desc": target, "fallback": fallback,
                        "hovered": bool(diffs), "changed": bool(diffs), "changed_props": diffs,
                        "before": before, "after": after}
            except Exception as e:
                return {"target": sel, "hovered": False, "changed": False, "note": str(e)[:120]}

        def focus_check():
            stops = []
            try:
                ev("(function(){if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.scrollTo({top:0,left:0,behavior:'instant'}); return true;})()")
                for i in range(8):
                    cdp._send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": "Tab", "code": "Tab",
                                                         "windowsVirtualKeyCode": 9, "nativeVirtualKeyCode": 9})
                    cdp._send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Tab", "code": "Tab",
                                                         "windowsVirtualKeyCode": 9, "nativeVirtualKeyCode": 9})
                    time.sleep(0.08)
                    info = evj("""JSON.stringify((function(){
                      var a=document.activeElement; if(!a||a===document.body) return {tag:'body',ring:false};
                      var cs=getComputedStyle(a);
                      var ow=parseFloat(cs.outlineWidth)||0; var os=cs.outlineStyle||'none';
                      var oc=cs.outlineColor||''; var out = (ow>=1 && os!=='none' && oc!=='rgba(0, 0, 0, 0)' && oc!=='transparent');
                      var bs=cs.boxShadow||'none'; var shadow = (bs!=='none' && bs.indexOf('rgba(0, 0, 0, 0)')<0);
                      var tag=a.tagName.toLowerCase(); var id=a.id?('#'+a.id):'';
                      var cl=(typeof a.className==='string'&&a.className)?('.'+a.className.trim().split(/\\s+/)[0]):'';
                      var txt=(a.innerText||a.getAttribute('aria-label')||a.value||'').trim().replace(/\\s+/g,' ').slice(0,40);
                      return {tag:tag, sel:tag+id+cl, text:txt, ring:(out||shadow), outline:os+' '+ow+' '+oc, boxShadow:bs,
                              focusVisible:!!(a.matches && a.matches(':focus-visible'))};
                    })())""")
                    stops.append(info)
                ev("(function(){if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.scrollTo({top:0,left:0,behavior:'instant'}); return true;})()")
            except Exception as e:
                stops.append({"error": str(e)[:120]})
            ring_ok = any(s.get("ring") for s in stops if s.get("tag") not in ("body", None, "a"))
            return {"stops": stops, "any_ring": bool(ring_ok),
                    "first_ring": next((s for s in stops if s.get("ring")), None)}

        def ensure_theme_ready():
            ok = wait("typeof state === 'object' && state.status && document.querySelectorAll('#settings-sections > details').length === 13 "
                      "&& state.themeDraft && document.querySelectorAll('#theme-role-list > *').length > 0", 20)
            if not ok:
                try:
                    print("[debug settings]", evj("JSON.stringify({state:typeof state, status:!!(typeof state==='object'&&state.status),"
                          "secs:document.querySelectorAll('#settings-sections > details').length, draft:!!(typeof state==='object'&&state.themeDraft),"
                          "roles:document.querySelectorAll('#theme-role-list > *').length, contrast:document.querySelectorAll('#theme-contrast > *').length,"
                          "sel:document.querySelectorAll('#theme-select option').length, errs:(window.__qaErrors||[]).slice(0,5)})"))
                except Exception as e:
                    print("[debug settings] failed", e)
            return ok

        def close_all_details():
            ev("(function(){document.querySelectorAll('#settings details[open]').forEach(function(d){d.open=false;});"
               "document.querySelectorAll('details.settings-page[open]').forEach(function(d){d.open=false;}); return true;})()")

        def open_config_section(name):
            ev("(function(){var want=" + json.dumps(name) + ";"
               "document.querySelectorAll('#settings-sections > details').forEach(function(d){d.open=false;});"
               "document.querySelectorAll('details.settings-page').forEach(function(d){d.open=false;});"
               "var hit=null; document.querySelectorAll('#settings-sections > details').forEach(function(d){"
               "var s=d.querySelector('summary strong'); if(s && s.textContent.trim()===want) hit=d;});"
               "if(hit){hit.open=true; return true;} return false;})()")
            time.sleep(0.2)

        def open_page_section(pid):
            ev("(function(){document.querySelectorAll('#settings-sections > details').forEach(function(d){d.open=false;});"
               "document.querySelectorAll('details.settings-page').forEach(function(d){d.open=false;});"
               "var d=document.getElementById(" + json.dumps(pid) + "); if(!d) return false; d.open=true; return true;})()")
            time.sleep(0.25)

        def apply_viewport():
            # Re-apply after any reload is handled in caller.
            pass

        def capture(entity, label, width_name, w, h, theme, prepare_fn, hover_root, close_modal=False, reload_on_theme=False):
            file_name = f"{entity}-{width_name}-{theme}.png"
            out_path = out_dir / file_name
            # Prepare the entity state again for each theme (scroll, open section, modal).
            prepare_fn()
            time.sleep(0.2)
            set_theme(theme)
            if reload_on_theme:
                # Settings editor state follows the active theme at load; reload so the
                # editor draft and preview match the shown theme.
                time.sleep(0.3)
                open_page("settings")
                ensure_theme_ready()
                prepare_fn()
            else:
                prepare_fn()
            time.sleep(0.3)
            overflow = evj("(function(){return " + JS_OVERFLOW + ";})()")
            contrast = evj("(function(){return " + JS_CONTRAST + ";})()")
            topbar = evj("(function(){return " + JS_TOPBAR + ";})()")
            empty = evj("(function(){return " + JS_EMPTY + ";})()")
            coding = None
            if entity == "coding":
                coding = evj("(function(){return " + JS_CODING + ";})()")
            qa_errs = evj("JSON.stringify(window.__qaErrors || [])") or []
            raw = cdp.screenshot()
            out_path.write_bytes(raw)
            sw, sh = parse_png_size(raw)
            events = drain_events()
            # hover + focus checks after the screenshot
            root_sel = hover_root or "#overview"
            hover_sel = pick_interactive(root_sel) or ""
            if not hover_sel:
                aid = ev("(document.querySelector('.tab[aria-selected=\"true\"]')||{}).id||''")
                if aid:
                    hover_sel = "#" + aid
            hover = hover_check(hover_sel)
            focus = focus_check()
            if close_modal:
                ev("(function(){if(window.closeModelAddPopup) closeModelAddPopup(); return true;})()")
            if entity == "settings-theme-editor":
                ev("(function(){if(typeof themeClearPreview === 'function') themeClearPreview(); return true;})()")
                open_page("settings")
                ensure_theme_ready()
            ev("(function(){if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); return true;})()")
            # Accumulate page errors
            pe = res["page_errors"].setdefault(label, [])
            fr = res["failed_requests"].setdefault(label, [])
            for e in events["console_errors"] + list(qa_errs):
                if e not in pe:
                    pe.append(e)
            for e in events["failed_requests"]:
                if e not in fr:
                    fr.append(e)
            key = f"{entity}-{width_name}-{theme}"
            res["shots"][key] = {
                "entity": entity, "page": label, "width_name": width_name, "width": w, "height": h,
                "theme": theme, "file": str(out_path).replace("\\", "/"), "shot_size": [sw, sh],
                "shot_size_ok": (sw == w and sh == h),
                "overflow": overflow, "contrast": contrast, "topbar": topbar, "empty_states": empty,
                "coding": coding, "events": events, "page_console_errors": pe,
                "page_failed_requests": fr, "hover": hover, "focus": focus,
                "hover_target": hover_sel,
            }
            print(f"[shot] {key} file={file_name} size={sw}x{sh} overflow={overflow.get('horizontalOverflow')} "
                  f"min_contrast={contrast.get('min', {}).get('ratio')} hover={hover.get('changed')} focus_ring={focus.get('any_ring')} "
                  f"errors={len(events['console_errors'])} failed={len(events['failed_requests'])}", flush=True)

        # ---- entity definitions ----
        # Each entity: key, label, tab, ready_js, prepare(width,height,mobile), scroll_block(before shot).
        def build_entities():
            ents = []

            def prep_top(w, h, mob):
                scroll_top()

            def tab_entity(key, label, hash_name, ready_js, prepare=None):
                ents.append({"key": key, "label": label, "tab": hash_name, "ready": ready_js,
                             "prepare": prepare or (lambda w, h, mob: None),
                             "hover_root": {"overview": "#overview .hero-actions", "chat": "#chat .chat-toolbar",
                                            "coding": "#coding .cw-head", "models": "#models .section-actions",
                                            "agents": "#agents", "settings": "#settings"}.get(hash_name, "#overview")})

            tab_entity("overview", "overview", "overview",
                       "typeof state === 'object' && state.status && document.querySelector('#hero-swap-state') "
                       "&& !/checking/i.test(document.querySelector('#hero-swap-state').textContent)")
            tab_entity("chat", "chat", "chat",
                       "typeof state === 'object' && state.status && document.querySelector('#chat-model') "
                       "&& document.querySelector('#chat-model').options.length >= 2")
            tab_entity("coding", "coding", "coding",
                       "typeof state === 'object' && state.status && document.querySelector('#cw-chat-model') "
                       "&& document.querySelector('#cw-chat-model').options.length >= 2 && document.querySelector('#cw-side')")
            tab_entity("models", "models", "models",
                       "typeof state === 'object' && state.status && !/Reading/i.test((document.querySelector('#models-summary')||{}).textContent||'Reading')"
                       " && !/Reading serving/i.test((document.querySelector('#fd-detail')||{}).textContent||'')")
            tab_entity("agents", "agents", "agents",
                       "typeof state === 'object' && state.status && !/Reading/i.test((document.querySelector('#agents-summary')||{}).textContent||'Reading')"
                       " && document.querySelector('#agents-list') && document.querySelector('#agents-list').children.length > 0")

            for e in ents:
                if e["tab"] in ("overview", "chat", "coding", "models", "agents"):
                    e["prepare"] = prep_top

            def prep_add_model(w, h, mob):
                scroll_top()
                ev("(function(){var s=document.querySelector('#chat-model'); if(!s) return false;"
                   "s.value='__add_model__'; s.dispatchEvent(new Event('change',{bubbles:true})); return true;})()")
                for _ in range(30):
                    if ev("(function(){var p=document.querySelector('#model-add-popup'); return !!(p && !p.hidden);})()"):
                        break
                    time.sleep(0.1)
                time.sleep(0.2)
                ev("(function(){var p=document.querySelector('#model-add-popup'); if(p) p.scrollTop=0; return true;})()")

            ents.append({"key": "add-model", "label": "add-model", "tab": "chat",
                         "ready": "typeof state === 'object' && state.status && document.querySelector('#chat-model') "
                                  "&& document.querySelector('#chat-model').options.length >= 2",
                         "prepare": prep_add_model, "hover_root": "#model-add-popup .modal-card",
                         "close_modal": True})

            def prep_settings_base(w, h, mob):
                close_all_details()
                scroll_top()

            ents.append({"key": "settings-overview", "label": "settings", "tab": "settings", "ready": None,
                         "settings": True, "prepare": prep_settings_base, "hover_root": "#settings .section-head"})

            def make_settings_ent(key, label, prepare, hover_root="#settings"):
                ents.append({"key": key, "label": label, "tab": "settings", "ready": None, "settings": True,
                             "prepare": prepare, "hover_root": hover_root})

            def prep_scroll(sel, pid=None, cfg=None, top=False):
                def f(w, h, mob):
                    if top:
                        close_all_details(); scroll_top(); return
                    if cfg is not None:
                        open_config_section(cfg)
                    elif pid is not None:
                        open_page_section(pid)
                    else:
                        close_all_details()
                    if sel:
                        scroll_to(sel)
                return f

            make_settings_ent("settings-usage", "settings", prep_scroll("#settings-usage"))
            make_settings_ent("settings-appearance", "settings", prep_scroll("#settings-appearance"), "#settings-appearance .theme-toolbar")
            def prep_theme_editor(w, h, mob):
                prep_scroll("#theme-editor")(w, h, mob)
                ev("(function(){if(typeof themeRunValidate === 'function' && !document.querySelector('#theme-contrast .theme-contrast-ok, #theme-contrast .theme-contrast-row')) themeRunValidate(); return true;})()")
                wait("!!document.querySelector('#theme-contrast .theme-contrast-ok, #theme-contrast .theme-contrast-row')", 6)
                time.sleep(0.1)

            make_settings_ent("settings-theme-editor", "settings", prep_theme_editor, "#theme-editor .theme-mode-switch")
            make_settings_ent("settings-do-not-touch", "settings", prep_scroll("#settings-scope"), "#settings-scope .scope-add-row")
            for slug, name in CONFIG_SECTIONS:
                make_settings_ent(f"settings-config-{slug}", "settings",
                                  prep_scroll("#settings-sections > details[open]", cfg=name),
                                  "#settings-sections > details[open] .settings-section-head")
            make_settings_ent("settings-page-services", "settings", prep_scroll("#page-services", pid="page-services"),
                              "#page-services")
            make_settings_ent("settings-page-models", "settings", prep_scroll("#page-models", pid="page-models"),
                              "#page-models")
            make_settings_ent("settings-page-graph", "settings", prep_scroll("#page-graph", pid="page-graph"),
                              "#page-graph")
            make_settings_ent("settings-page-folders", "settings", prep_scroll("#page-folders", pid="page-folders"),
                              "#page-folders")
            make_settings_ent("finetune", "finetune", prep_scroll("#page-finetune", pid="page-finetune"), "#page-finetune")
            make_settings_ent("benchmarks", "benchmarks", prep_scroll("#page-benchmarks", pid="page-benchmarks"),
                              "#page-benchmarks")
            make_settings_ent("settings-skills", "settings", prep_scroll("#settings-skills"), "#settings-skills")
            make_settings_ent("settings-mcp", "settings", prep_scroll("#settings-mcp"), "#settings-mcp")
            make_settings_ent("settings-add-local-server", "settings", prep_scroll("#settings-presets"), "#settings-presets")
            for e in ents:
                if e["key"] in ("settings-appearance", "settings-theme-editor"):
                    e["reload_on_theme"] = True
            return ents

        entities = build_entities()
        if only:
            entities = [e for e in entities if e["key"] in only or e["label"] in only]

        if args.topbar_sweep:
            # Top bar fit sweep 1101..1366 on overview and chat, both themes.
            sweep = res.setdefault("topbar_sweep", {})
            for theme in themes:
                for w in (1101, 1140, 1180, 1220, 1260, 1300, 1333, 1366):
                    set_view(w, 768, False)
                    open_page("overview")
                    wait("typeof state === 'object' && state.status && document.querySelector('#hero-swap-state') "
                         "&& !/checking/i.test(document.querySelector('#hero-swap-state').textContent)", 15)
                    set_theme(theme)
                    time.sleep(0.35)
                    tb = evj("(function(){return " + JS_TOPBAR + ";})()")
                    ov = evj("(function(){return " + JS_OVERFLOW + ";})()")
                    key = f"{w}x768-{theme}"
                    sweep[key] = {"width": w, "height": 768, "theme": theme, "topbar": tb,
                                  "doc_scrollWidth": ov.get("scrollWidth"), "doc_overflow": ov.get("horizontalOverflow")}
                    print(f"[topbar] {key} fits={tb.get('fits')} rows={tb.get('tabRows')} overlap={tb.get('overlap')} "
                          f"clipped={tb.get('tabsClipped')} outside={tb.get('partsOutside')}", flush=True)
                    if w in (1101, 1366):
                        fname = f"topbar-{w}x768-{theme}.png"
                        raw = cdp.screenshot()
                        (out_dir / fname).write_bytes(raw)
                        sweep[key]["file"] = str(out_dir / fname).replace("\\", "/")
            drain_events()

        # Group by (viewport, tab) to reduce reloads.
        for width_name, w, h, mobile in widths:
            set_view(w, h, mobile)
            tabs_needed = []
            for e in entities:
                tab = e["tab"]
                if tab not in tabs_needed:
                    tabs_needed.append(tab)
            loaded = {}
            for tab in tabs_needed:
                ents = [e for e in entities if e["tab"] == tab]
                open_page(tab)
                time.sleep(0.5)
                if tab == "settings":
                    ready = ensure_theme_ready()
                else:
                    ready = wait(ents[0]["ready"], 15)
                loaded[tab] = bool(ready)
                if not ready:
                    print(f"[warn] page {tab} not ready at {width_name}", flush=True)
                for ent in ents:
                    if ent.get("settings") and not loaded[tab]:
                        continue

                    def do_prepare(e=ent):
                        e["prepare"](w, h, mobile)

                    close_modal = bool(ent.get("close_modal"))
                    for theme in themes:
                        if close_modal and not ev("(function(){var p=document.querySelector('#model-add-popup'); return !!(p && !p.hidden);})()"):
                            do_prepare()
                            time.sleep(0.2)
                        capture(ent["key"], ent["label"], width_name, w, h, theme,
                                do_prepare, ent.get("hover_root"), close_modal,
                                reload_on_theme=bool(ent.get("reload_on_theme")))
                    if ent["key"] == "coding" and w <= 560:
                        # Phone proof: the stacked workspace sections, chat section in view.
                        proofs = res.setdefault("phone_proofs", {})
                        for theme in themes:
                            set_theme(theme)
                            scroll_to("#cw-chat")
                            time.sleep(0.3)
                            fname = f"coding-{width_name}-{theme}-chat.png"
                            raw = cdp.screenshot()
                            (out_dir / fname).write_bytes(raw)
                            parts = evj("(function(){return " + JS_CODING + ";})()")
                            proofs[f"coding-{width_name}-{theme}-chat"] = {
                                "file": str(out_dir / fname).replace("\\", "/"),
                                "coding": parts, "theme": theme}
                            print(f"[phone-proof] {fname} parts=" +
                                  " ".join(f"{k}:{v.get('w')}x{v.get('h')}" for k, v in (parts.get("parts") or {}).items()),
                                  flush=True)
                        scroll_top()
                # end entities in tab
            drain_events()
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        res["pass"] = True
        print("QA137 DONE shots", len(res["shots"]))
    except Exception as e:
        import traceback
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        print(res["traceback"])
    finally:
        try:
            if cdp is not None:
                cdp.close()
        except Exception:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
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
        Path(args.json).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())
