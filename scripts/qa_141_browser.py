#!/usr/bin/env python3
"""Pass 141: real headless browser QA for the editable agents list and compact chat.

Starts a temporary website service on a free temp port with temp data (no model
load, no GPU work), then with a real headless browser:
  - adds an agent from the create screen (template pick fills the form);
  - checks the new agent is in the Agent pickers (chat and coding);
  - deletes it after the one confirm dialog and checks it is gone;
  - deletes the QA preset, restores it from the always-available template list;
  - takes screenshots of normal chat at 430, 390, 1366 and 1920 wide, closed
    More fold and open More fold, and measures the composer.

Writes logs/qa/pass141/*.png and logs/pass141-browser.json.
"""
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402
import website_service as web  # noqa: E402

SHOTS = bp.LOGS / "qa" / "pass141"
QA_IMG = bp.TEMP / f"_qa141_browser_{os.getpid()}"
WORK = bp.TEMP / f"_qa141_work_{os.getpid()}"
OUT = bp.LOGS / "pass141-browser.json"
WIDTHS = [("430x900", 430, 900, True), ("390x844", 390, 844, True),
          ("1366x768", 1366, 768, False), ("1920x1080", 1920, 1080, False)]
TEMPLATE_NAMES = ["Brain", "Code", "Reviewer", "QA", "Critic", "User Tester",
                  "Security", "Vulnerability Checker"]
FOLD_IDS = ["chat-agent", "chat-tool", "chat-project", "chat-acceptance",
            "chat-token-limit", "chat-freedive-toggle", "chat-orchestrate",
            "chat-browser-btn", "chat-computer-btn", "chat-cmd-edit-toggle",
            "chat-mode-hint", "chat-mode-edit"]

METRICS_JS = r"""JSON.stringify((function(){
  function r(el){ if(!el) return null; var b=el.getBoundingClientRect();
    return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),
            left:Math.round(b.left),right:Math.round(b.right),top:Math.round(b.top),bottom:Math.round(b.bottom)}; }
  function visible(el){ if(!el) return false; if(el.closest('[hidden]')) return false;
    if(el.closest('details:not([open])') && !el.closest('summary')) return false;
    var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return false;
    var b=el.getBoundingClientRect(); return b.width>1 && b.height>1; }
  var form=document.getElementById('chat-form');
  var send=document.getElementById('chat-send');
  var msgs=document.getElementById('chat-messages');
  var more=document.getElementById('chat-more');
  var main=document.getElementById('chat-main-row');
  var moreBody=document.getElementById('chat-more-body');
  var labels=[];
  if(main){ main.querySelectorAll('.composer-pick > span').forEach(function(s){
    if(visible(s)) labels.push(s.textContent.trim()); }); }
  if(visible(send)) labels.push('Send');
  var visibleControls=[];
  if(form){ form.querySelectorAll('button, select, input').forEach(function(c){
    if(visible(c)) visibleControls.push((c.id||c.tagName)+':'+(c.textContent||c.options&&c.options[c.selectedIndex]&&c.options[c.selectedIndex].text||c.value||'').trim().slice(0,30)); }); }
  var sb=r(send);
  var fold={};
  ['chat-agent','chat-tool','chat-project','chat-acceptance','chat-token-limit',
   'chat-freedive-toggle','chat-orchestrate','chat-browser-btn','chat-computer-btn',
   'chat-cmd-edit-toggle','chat-mode-hint','chat-mode-edit'].forEach(function(id){
    var el=document.getElementById(id); fold[id]={exists:!!el, visible:visible(el), inFold: !!(el && el.closest('#chat-more'))};
  });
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
    visibleControlsInForm: visibleControls.length,
    visibleControlIds: visibleControls.slice(0, 40),
    fold: fold
  };
})())"""

REACH_JS = r"""JSON.stringify((function(){
  function visible(el){ if(!el) return false; if(el.closest('[hidden]')) return false;
    if(el.closest('details:not([open])') && !el.closest('summary')) return false;
    var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return false;
    var b=el.getBoundingClientRect(); return b.width>1 && b.height>1; }
  var ids=['chat-agent','chat-tool','chat-project','chat-acceptance','chat-token-limit',
   'chat-freedive-toggle','chat-orchestrate','chat-browser-btn','chat-computer-btn','chat-cmd-edit-toggle'];
  var last=document.getElementById('chat-cmd-edit-toggle');
  var box=document.getElementById('chat-more');
  if(box) box.scrollIntoView({block:'end'});
  var lr=last?last.getBoundingClientRect():null;
  var out={lastVisible: visible(last), allVisible: ids.every(function(id){return visible(document.getElementById(id));}),
           lastBottom: lr?Math.round(lr.bottom):0, vh: innerHeight,
           lastReachable: !!lr && lr.top >= -1 && lr.bottom <= document.documentElement.scrollHeight + 1 &&
                          lr.width > 1 && lr.height > 1,
           docH: document.documentElement.scrollHeight, scrollY: Math.round(window.scrollY)};
  window.scrollTo(0, 0);
  return out;
})())"""


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free test port")


def prep_work(site_port):
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    data = WORK / "data"
    cfg_dir = WORK / "config"
    data.mkdir(parents=True)
    cfg_dir.mkdir(parents=True)
    base_cfg = cfg_dir / "llama-swap.yaml"
    base_cfg.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"),
                        encoding="utf-8")
    wcfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
    wcfg["service"]["port"] = site_port
    site_cfg = WORK / "website.json"
    site_cfg.write_text(json.dumps(wcfg, indent=2), encoding="utf-8")
    return data, cfg_dir, base_cfg, site_cfg


def api_get(base, path):
    with urllib.request.urlopen(base + path.lstrip("/"), timeout=10) as rr:
        return json.loads(rr.read().decode("utf-8"))


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "shots": [], "details": {},
           "agents": {}, "console_errors": []}
    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    site_port = pick_port()
    data, cfg_dir, base_cfg, site_cfg = prep_work(site_port)
    site_srv = None
    proc = None
    cdp = None
    base = f"http://127.0.0.1:{site_port}/"
    try:
        svc = web.WebsiteService(site_cfg, port=site_port, data_dir=data,
                                 log_file=WORK / "site.log", request_log=WORK / "requests.jsonl",
                                 pid_file=WORK / "pids.json", children_file=WORK / "children.json",
                                 site_kill_log=WORK / "kill.log", swap_config=base_cfg)
        site_srv = http.server.HTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_srv.daemon_threads = True
        threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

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
                 "--mute-audio", "--disable-popup-blocking", f"--user-data-dir={profile}", "about:blank"]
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
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js, timeout=25.0):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True,
                                               "awaitPromise": True}, timeout=timeout)
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def wait_js(cond, timeout=20.0):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if ev("JSON.stringify(!!(" + cond + "))") == "true":
                        return True
                except Exception:
                    pass
                time.sleep(0.15)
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

        cdp._send("Emulation.setDeviceMetricsOverride",
                  {"width": 1366, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
        cdp.open(base + "?qa=141agents#agents")
        wait_js("document.querySelectorAll('#agents-list .agents-row').length >= 8")
        wait_js("document.getElementById('agents-template-picks') && document.querySelectorAll('#agents-template-picks button').length >= 8")
        time.sleep(0.7)

        # ---- 1. Create screen shows always-available templates from code ----
        ev("document.getElementById('agents-add').click(); 1")
        wait_js("!document.getElementById('agents-create').hidden")
        time.sleep(0.4)
        create_info = json.loads(ev("JSON.stringify((function(){"
            "var names=[].slice.call(document.querySelectorAll('#agents-template-picks button')).map(function(b){return b.textContent.trim();});"
            "return {open: !document.getElementById('agents-create').hidden, names: names,"
            "source: (document.getElementById('agents-template-source')||{}).textContent||'',"
            "hasFields: ['agents-new-name','agents-new-role','agents-new-job','agents-new-model','agents-new-reasoning','agents-new-text','agents-new-memory','agents-new-jspace','agents-new-graph'].every(function(id){return !!document.getElementById(id);})};"
            "})())"))
        out["agents"]["create"] = create_info
        out["agents"]["create"]["templateNamesOk"] = all(n in (create_info.get("names") or []) for n in TEMPLATE_NAMES)
        out["agents"]["create"]["sourceInCode"] = "app code" in (create_info.get("source") or "")
        out["agents"]["create"]["screenshot"] = shot("agents-create.png")

        # ---- 2. Add a custom agent ----
        ev("(function(){"
           "function set(id,v){var e=document.getElementById(id); e.value=v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change'));}"
           "set('agents-new-name','Field Helper'); set('agents-new-role','Helper'); set('agents-new-job','Help with checks');"
           "set('agents-new-text','# Field Helper\\n\\nRole: Helper\\n\\n## Job\\n\\nHelp with checks.\\n');"
           "set('agents-new-reasoning','low');"
           "document.getElementById('agents-new-add-model');"
           "document.getElementById('agents-new-save').click(); return 1;})()")
        wait_js("Array.prototype.some.call(document.querySelectorAll('#agents-list .agents-row strong'), function(s){return s.textContent==='Field Helper';})")
        time.sleep(0.5)
        listed = api_get(base, "/api/agents")
        added = next((a for a in (listed.get("agents") or []) if a.get("name") == "Field Helper"), None)
        pickers = json.loads(ev("JSON.stringify({chat: Array.from(document.getElementById('chat-agent').options).map(function(o){return o.value;}),"
                               "coding: Array.from(document.getElementById('cw-chat-agent').options).map(function(o){return o.value;})})"))
        out["agents"]["added"] = {"id": (added or {}).get("id"), "inList": bool(added),
                                  "inChatPicker": (added or {}).get("id") in pickers.get("chat", []),
                                  "inCodingPicker": (added or {}).get("id") in pickers.get("coding", []),
                                  "listedCount": len(listed.get("agents") or []),
                                  "screenshot": shot("agents-added.png")}

        # ---- 3. Delete with one short confirm ----
        ev("(function(){var wraps=[].slice.call(document.querySelectorAll('#agents-list .agents-row-wrap'));"
           "var w=wraps.find(function(x){var s=x.querySelector('strong'); return s && s.textContent==='Field Helper';});"
           "if(w){w.querySelector('.agents-row-del').click(); return 1;} return 0;})()")
        wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open")
        time.sleep(0.3)
        confirm_text = ev("document.getElementById('cw-confirm-text').textContent")
        out["agents"]["deleteConfirm"] = {"text": confirm_text,
                                          "mentionsMemory": "memory store" in confirm_text,
                                          "mentionsChatFiles": "chat files" in confirm_text,
                                          "screenshot": shot("agents-delete-confirm.png")}
        ev("document.getElementById('cw-confirm-ok').click(); 1")
        wait_js("!Array.prototype.some.call(document.querySelectorAll('#agents-list .agents-row strong'), function(s){return s.textContent==='Field Helper';})")
        time.sleep(0.4)
        after_del = api_get(base, "/api/agents")
        after_pickers = json.loads(ev("JSON.stringify({chat: Array.from(document.getElementById('chat-agent').options).map(function(o){return o.value;}),"
                                      "coding: Array.from(document.getElementById('cw-chat-agent').options).map(function(o){return o.value;})})"))
        _added_id = (added or {}).get("id")
        out["agents"]["deleted"] = {
            "goneFromList": not any(a.get("name") == "Field Helper" for a in (after_del.get("agents") or [])),
            "goneFromPickers": (_added_id not in after_pickers.get("chat", [])
                                and _added_id not in after_pickers.get("coding", [])),
            "remaining": len(after_del.get("agents") or []),
            "screenshot": shot("agents-deleted.png")}

        # ---- 4. Delete the QA preset, then restore it from the template list ----
        ev("(function(){var wraps=[].slice.call(document.querySelectorAll('#agents-list .agents-row-wrap'));"
           "var w=wraps.find(function(x){var b=x.querySelector('.agents-row'); return b && b.textContent.indexOf('QA') >= 0;});"
           "if(w){w.querySelector('.agents-row-del').click(); return 1;} return 0;})()")
        wait_js("document.getElementById('cw-confirm-dialog') && document.getElementById('cw-confirm-dialog').open")
        ev("document.getElementById('cw-confirm-ok').click(); 1")
        wait_js("!Array.prototype.some.call(document.querySelectorAll('#agents-list .agents-row strong'), function(s){return s.textContent==='QA';})")
        time.sleep(0.4)
        ev("document.getElementById('agents-add').click(); 1")
        wait_js("!document.getElementById('agents-create').hidden")
        wait_js("Array.prototype.some.call(document.querySelectorAll('#agents-template-picks button'), function(b){return b.getAttribute('data-template-id')==='qa';})")
        time.sleep(0.3)
        ev("(function(){var b=document.querySelector('#agents-template-picks button[data-template-id=\"qa\"]'); if(b) b.click(); return 1;})()")
        time.sleep(0.3)
        filled = json.loads(ev("JSON.stringify({name:(document.getElementById('agents-new-name')||{}).value||'',"
                               "role:(document.getElementById('agents-new-role')||{}).value||'',"
                               "text:(document.getElementById('agents-new-text')||{}).value||'',"
                               "qaTemplateStillListed: Array.prototype.some.call(document.querySelectorAll('#agents-template-picks button'), function(b){return b.getAttribute('data-template-id')==='qa';})})"))
        ev("document.getElementById('agents-new-save').click(); 1")
        wait_js("Array.prototype.some.call(document.querySelectorAll('#agents-list .agents-row strong'), function(s){return s.textContent==='QA';})")
        time.sleep(0.5)
        restored = api_get(base, "/api/agents")
        qa_restored = next((a for a in (restored.get("agents") or []) if a.get("name") == "QA"), None)
        out["agents"]["templateRestore"] = {
            "filledName": filled.get("name"), "filledRole": filled.get("role"),
            "filledTextMatches": (filled.get("text") or "").startswith("# QA"),
            "qaTemplateStillListed": filled.get("qaTemplateStillListed"),
            "restoredId": (qa_restored or {}).get("id"), "restoredInList": bool(qa_restored),
            "templateStillInCode": any(t.get("id") == "qa" for t in (restored.get("templates") or [])),
            "screenshot": shot("agents-template-restored.png")}

        # ---- 5. Compact normal chat composer at 430, 390, 1366 and 1920 wide ----
        for name, w, h, mobile in WIDTHS:
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile})
            cdp.open(base + "?qa=141chat" + name + "#chat")
            ok = wait_js("document.querySelector('#chat-form') && document.querySelector('#chat-send') && !document.getElementById('chat').hidden", timeout=20)
            time.sleep(0.9)
            metrics = json.loads(ev(METRICS_JS))
            metrics["screenshot"] = shot(f"chat-141-{name}.png")
            ev("(function(){var m=document.getElementById('chat-more'); if(m){m.open=true;} if(m){m.scrollIntoView({block:'end'});} return 1;})()")
            time.sleep(0.35)
            more = json.loads(ev(METRICS_JS))
            more["screenshot"] = shot(f"chat-141-{name}-more.png")
            reach = json.loads(ev(REACH_JS))
            more["reach"] = reach
            ev("(function(){var m=document.getElementById('chat-more'); if(m){m.open=false;} window.scrollTo(0,0); return 1;})()")
            time.sleep(0.2)
            out["details"][name] = {"ready": ok, "closed": metrics, "more": more}
            print(f"[chat] {name} form_h={ (metrics.get('form') or {}).get('h')} msgs_h={(metrics.get('messages') or {}).get('h')} "
                  f"send_in_view={metrics.get('sendInView')} labels={metrics.get('mainRowLabels')}", flush=True)

        out["console_errors"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
    except Exception as e:
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc()
        print(out["error"], flush=True)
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
            if site_srv is not None:
                site_srv.shutdown()
                site_srv.server_close()
        except Exception:
            pass
        try:
            shutil.rmtree(QA_IMG, ignore_errors=True)
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
    out["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    agents = out.get("agents") or {}
    chat_ok = True
    for name, _w, _h, _m in WIDTHS:
        d = (out.get("details") or {}).get(name) or {}
        closed = d.get("closed") or {}
        more = d.get("more") or {}
        reach = more.get("reach") or {}
        fold = closed.get("fold") or {}
        if not (d.get("ready") and closed.get("mainRowLabels") == ["Mode", "Model", "Reasoning", "Send"]
                and closed.get("moreOpen") is False and closed.get("moreBodyVisible") is False
                and closed.get("sendInView") is True and closed.get("sendNotClipped") is True
                and closed.get("sideways") is False
                and ((closed.get("messages") or {}).get("h") or 0) >= 140
                and more.get("moreOpen") is True and more.get("moreBodyVisible") is True
                and all((fold.get(k) or {}).get("exists") and (fold.get(k) or {}).get("inFold")
                        for k in FOLD_IDS)
                and all((more.get("fold") or {}).get(k, {}).get("visible") for k in FOLD_IDS if k != "chat-mode-edit")
                and (more.get("fold") or {}).get("chat-mode-edit", {}).get("exists") is True
                and reach.get("allVisible") is True and reach.get("lastReachable") is True):
            chat_ok = False
    ok = (not out.get("error")
          and agents.get("create", {}).get("templateNamesOk") is True
          and agents.get("create", {}).get("sourceInCode") is True
          and agents.get("added", {}).get("inList") is True
          and agents.get("added", {}).get("inChatPicker") is True
          and agents.get("added", {}).get("inCodingPicker") is True
          and agents.get("deleteConfirm", {}).get("mentionsMemory") is True
          and agents.get("deleteConfirm", {}).get("mentionsChatFiles") is True
          and agents.get("deleted", {}).get("goneFromList") is True
          and agents.get("deleted", {}).get("goneFromPickers") is True
          and agents.get("templateRestore", {}).get("filledName") == "QA"
          and agents.get("templateRestore", {}).get("filledTextMatches") is True
          and agents.get("templateRestore", {}).get("qaTemplateStillListed") is True
          and agents.get("templateRestore", {}).get("restoredInList") is True
          and chat_ok
          and out.get("console_errors") == [])
    out["ok"] = bool(ok)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "error": out.get("error"),
                      "agents": {k: (v if k != "create" else {kk: vv for kk, vv in v.items() if kk != "screenshot"})
                                 for k, v in agents.items() if isinstance(v, dict)},
                      "console_errors": out.get("console_errors")}, ensure_ascii=False)[:1400])
    print("wrote", OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
