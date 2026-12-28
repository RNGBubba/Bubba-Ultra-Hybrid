#!/usr/bin/env python3
"""Pass 140: real headless browser screenshots of the serving fold and model ids.

Starts a temporary website service with a fake llama-swap state and temp data
(no model load, no GPU work), then with a real headless browser takes:
  logs/qa/pass140/serving-closed.png  - serving section with Advanced fold closed
  logs/qa/pass140/serving-open.png    - the same fold open, state saved on the server
  logs/qa/pass140/models-id-alias.png - 03 Models showing the exposed id and alias

Writes logs/pass140-browser.json with what the page showed and any console errors.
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
import front_door_config as fdc  # noqa: E402
import model_limits as mlm  # noqa: E402
import model_sources as msrc  # noqa: E402
import serving_auth as sa  # noqa: E402
import website_service as web  # noqa: E402

SHOTS = bp.LOGS / "qa" / "pass140"
QA_IMG = bp.TEMP / f"_qa140_browser_{os.getpid()}"
WORK = bp.TEMP / f"_qa140_work_{os.getpid()}"
OUT = bp.LOGS / "pass140-browser.json"
ENDPOINT_MODEL = "deepseek-v4"


def pick_port():
    for _ in range(80):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free test port")


class FakeSwap(http.server.BaseHTTPRequestHandler):
    """Fake llama-swap front door: live model list with an exposed id and its alias."""

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            raw = b"OK"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/running":
            self._send(200, {"running": [{"model": "bubba-a", "state": "ready"}]})
        elif path == "/v1/models":
            models = [
                {"id": ENDPOINT_MODEL, "name": "DeepSeek / " + ENDPOINT_MODEL,
                 "meta": {"llamaswap": {"aliases": ["bubba-4b"], "type": "model"}},
                 "status": {"value": "ready"}},
                {"id": "bubba-4b", "name": "DeepSeek / " + ENDPOINT_MODEL,
                 "meta": {"llamaswap": {"modelID": ENDPOINT_MODEL, "type": "alias"}},
                 "status": {"value": "unloaded"}},
                {"id": "bubba-4b-256k", "name": "Bubba 4B (256k)", "status": {"value": "unloaded"}},
                {"id": "bubba-4b-coding", "name": "Bubba 4B (coding)", "status": {"value": "unloaded"}},
                {"id": "bubba-9b", "name": "Bubba 9B", "status": {"value": "unloaded"}},
                {"id": "bubba-9b-long", "name": "Bubba 9B long", "status": {"value": "unloaded"}},
                {"id": "bubba-a", "name": "Bubba Mode A (Quick) - bubba-9b", "status": {"value": "ready"}},
                {"id": "bubba-b", "name": "Bubba Mode B (Standard) - bubba-4b-coding",
                 "status": {"value": "unloaded"}},
            ]
            self._send(200, {"object": "list", "data": models})
        else:
            self._send(404, {"error": "not found"})


class FakeFrontDoor:
    def __init__(self, config_path, runtime_path):
        self.config_path = Path(config_path)
        self.runtime_path = Path(runtime_path)
        self.running = True
        self.recorded_config = str(self.runtime_path)

    def status(self):
        return {"owned": True, "state": "running", "answering": True, "port": 18080,
                "recorded_pid": 4242, "version": "v284",
                "endpoint": "http://127.0.0.1:18080/v1"}

    def _recorded(self):
        return {"pid": 4242, "config": str(self.recorded_config)}

    def stop(self):
        self.running = False
        return {"ok": True, "stopped": True}

    def start(self):
        self.running = True
        return {"ok": True, "started": True, "pid": 4243}


def prep_work(site_port, swap_port):
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    data = WORK / "data"
    cfg_dir = WORK / "config"
    (data / "model-sources").mkdir(parents=True)
    (data / "endpoints").mkdir(parents=True)
    cfg_dir.mkdir(parents=True)
    base_cfg = cfg_dir / "llama-swap.yaml"
    base_cfg.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"),
                        encoding="utf-8")
    msrc.save_endpoints(data / "endpoints", [{
        "id": "ep-ds", "name": "DeepSeek", "base_url": "http://127.0.0.1:19999/v1",
        "models": [ENDPOINT_MODEL], "model_id": ENDPOINT_MODEL, "updated": "2026-12-28",
        "status": "reachable", "tools": "yes", "tools_manual": True, "key": "sk-fake-140"}])
    (data / "model-sources" / "model-map.json").write_text(json.dumps({
        "version": 1, "map": {"bubba-4b": {"kind": "endpoint", "endpoint_id": "ep-ds",
                                            "model": ENDPOINT_MODEL}}}), encoding="utf-8")
    mlm.save_mode_overrides(data, {"modes": {
        "A": {"model": "bubba-9b", "context": 65536},
        "B": {"model": "bubba-4b-coding", "context": 16384},
        "C": {"model": "off"},
        "D": {"model": "missing-model"}}})
    wcfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
    wcfg["service"]["port"] = site_port
    site_cfg = WORK / "website.json"
    site_cfg.write_text(json.dumps(wcfg, indent=2), encoding="utf-8")
    return data, cfg_dir, base_cfg, site_cfg


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
           "console_errors": [], "cdp_exceptions": [], "log_errors": []}
    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)
    site_port = pick_port()
    swap_port = pick_port()
    data, cfg_dir, base_cfg, site_cfg = prep_work(site_port, swap_port)
    # Write the runtime config so the fold shows the real generated state.
    fdc.prepare_runtime_config_full(ROOT, cfg_dir, base_cfg, data, llama_server=ROOT / "tools" / "llama.cpp" / "b13435" / "llama-server.exe")

    swap_srv = http.server.HTTPServer(("127.0.0.1", swap_port), FakeSwap)
    swap_srv.daemon_threads = True
    threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
    svc = web.WebsiteService(site_cfg, port=site_port, data_dir=data,
                             log_file=WORK / "site.log", request_log=WORK / "requests.jsonl",
                             pid_file=WORK / "pids.json", children_file=WORK / "children.json",
                             site_kill_log=WORK / "kill.log", swap_config=base_cfg)
    svc.upstreams["llama_swap"] = f"http://127.0.0.1:{swap_port}"
    svc.model_sources.swap_base = f"http://127.0.0.1:{swap_port}"
    svc.model_sources._free_gpu_mib = 8192
    svc.front_door = FakeFrontDoor(base_cfg, sa.runtime_path(cfg_dir))
    site_srv = http.server.HTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
    site_srv.daemon_threads = True
    threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    bsvc = bs.BrowserService(ROOT, QA_IMG)
    exe = bsvc.browser_path()
    if not exe:
        out["error"] = "no browser found"
        OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(out["error"])
        return 1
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
    cdp = None
    base = f"http://127.0.0.1:{site_port}/"
    try:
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
        cdp.open(base + "?qa=140#models")
        wait_js("document.querySelector('#fd-advanced') && document.querySelector('#fd-model-ids .fd-id-chip')")
        wait_js("document.querySelector('#models-grid .model-card .model-alias')")
        wait_js("document.querySelectorAll('#fd-modes-list .mode-model-row').length >= 4")
        time.sleep(0.8)

        def shot(name):
            p = SHOTS / name
            p.write_bytes(cdp.screenshot())
            return str(p)

        # 1. Serving section, fold closed.
        ev("(function(){var c=document.getElementById('front-door'); if(c) c.scrollIntoView({block:'start'}); window.scrollBy(0,-40); return 1;})()")
        time.sleep(0.4)
        closed = json.loads(ev("JSON.stringify((function(){"
            "function vis(el){ if(!el) return false; if(el.closest('[hidden]')) return false;"
            "if(el.closest('details:not([open])') && !el.closest('summary')) return false;"
            "var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return false;"
            "var b=el.getBoundingClientRect(); return b.width>1 && b.height>1; }"
            "var adv=document.getElementById('fd-advanced');"
            "var chips=[].slice.call(document.querySelectorAll('#fd-model-ids .fd-id-chip')).map(function(c){return c.textContent.replace(/\\s+/g,' ').trim();});"
            "var modes=[].slice.call(document.querySelectorAll('#fd-modes-list .mode-model-row')).map(function(r){return {id:(r.querySelector('.mode-id')||{}).textContent||'', text:r.textContent.replace(/\\s+/g,' ').trim().slice(0,160)};});"
            "return {advOpen: !!(adv&&adv.open), endpointVisible: vis(document.getElementById('fd-endpoint')),"
            "keyVisible: vis(document.getElementById('key-field')), stateVisible: vis(document.getElementById('fd-state-line')),"
            "stateText: (document.getElementById('fd-state-line')||{}).textContent||'',"
            "chips: chips, hasExposed: chips.join(' ').indexOf('deepseek-v4')>=0, hasAlias: chips.join(' ').indexOf('bubba-4b')>=0,"
            "modes: modes, modeNote: (document.getElementById('fd-mode-note')||{}).textContent||'',"
            "startVisible: vis(document.getElementById('fd-start')), stopVisible: vis(document.getElementById('fd-stop'))};"
            "})())"))
        out["serving_closed_shot"] = shot("serving-closed.png")
        out["serving_closed"] = closed

        # 2. Open the fold and check the saved state.
        ev("(function(){var s=document.querySelector('#fd-advanced > summary'); if(s) s.click(); return 1;})()")
        wait_js("(document.getElementById('fd-advanced')||{}).open === true")
        time.sleep(0.6)
        opened = json.loads(ev("JSON.stringify((function(){"
            "function vis(el){ if(!el) return false; if(el.closest('[hidden]')) return false;"
            "if(el.closest('details:not([open])') && !el.closest('summary')) return false;"
            "var cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return false;"
            "var b=el.getBoundingClientRect(); return b.width>1 && b.height>1; }"
            "return {advOpen: !!document.getElementById('fd-advanced').open,"
            "endpointVisible: vis(document.getElementById('fd-endpoint')), keyVisible: vis(document.getElementById('key-field')),"
            "contextRows: document.querySelectorAll('#fd-context-list .fd-context-row').length};"
            "})())"))
        try:
            with urllib.request.urlopen(base + "api/serving/prefs", timeout=5) as rr:
                opened["savedPrefs"] = json.loads(rr.read().decode("utf-8"))
        except Exception as e:
            opened["savedPrefs"] = {"error": str(e)}
        out["serving_open_shot"] = shot("serving-open.png")
        out["serving_open"] = opened

        # 3. 03 Models card with exposed id and alias, plus the mode ids card list.
        ev("(function(){var c=document.getElementById('models-grid'); if(c) c.scrollIntoView({block:'start'}); window.scrollBy(0,-40); return 1;})()")
        time.sleep(0.4)
        models_info = json.loads(ev("JSON.stringify((function(){"
            "var cards=[].slice.call(document.querySelectorAll('#models-grid .model-card'));"
            "var swap=null;"
            "cards.forEach(function(c){ var a=c.querySelector('.model-alias'); if(a && !swap){"
            "swap={id:(c.querySelector('.model-id')||{}).textContent||'', alias:a.textContent||'',"
            "text:c.textContent.replace(/\\s+/g,' ').trim().slice(0,300)}; } });"
            "var modeRows=[].slice.call(document.querySelectorAll('#models-modes-list .mode-model-row')).map(function(r){return r.textContent.replace(/\\s+/g,' ').trim().slice(0,160);});"
            "return {cards: cards.length, swap: swap, modeRows: modeRows};"
            "})())"))
        out["models_shot"] = shot("models-id-alias.png")
        out["models"] = models_info
        out["console_errors"] = json.loads(ev("JSON.stringify(window.__qaErrors||[])"))
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        try:
            if cdp is not None:
                cdp.close()
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass
        try:
            site_srv.shutdown()
            site_srv.server_close()
        except Exception:
            pass
        try:
            swap_srv.shutdown()
            swap_srv.server_close()
        except Exception:
            pass
        try:
            shutil.rmtree(QA_IMG, ignore_errors=True)
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
    out["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    ok = (not out.get("error")
          and out.get("serving_closed", {}).get("advOpen") is False
          and out.get("serving_closed", {}).get("endpointVisible") is False
          and out.get("serving_closed", {}).get("hasExposed") is True
          and out.get("serving_closed", {}).get("hasAlias") is True
          and out.get("serving_closed", {}).get("stateVisible") is True
          and out.get("serving_open", {}).get("advOpen") is True
          and out.get("serving_open", {}).get("endpointVisible") is True
          and bool((out.get("serving_open", {}).get("savedPrefs") or {}).get("advanced_open"))
          and bool((out.get("models", {}).get("swap") or {}).get("alias"))
          and "deepseek-v4" in ((out.get("models", {}).get("swap") or {}).get("id") or "")
          and all(Path(x).is_file() for x in (out.get("serving_closed_shot"),
                                               out.get("serving_open_shot"),
                                               out.get("models_shot")) if x))
    out["ok"] = bool(ok)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "error": out.get("error"),
                      "closed": out.get("serving_closed", {}),
                      "open": out.get("serving_open", {}),
                      "models": out.get("models", {}),
                      "shots": [out.get("serving_closed_shot"), out.get("serving_open_shot"),
                                out.get("models_shot")]}, ensure_ascii=False)[:1200])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
