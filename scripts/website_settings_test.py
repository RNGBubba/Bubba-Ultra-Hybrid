#!/usr/bin/env python3
"""Pass 105 Settings tab, export/import and local server presets test (light; no GPU).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a TEMP copy of config/ and a temp data folder, so the real config files are
never changed. A fake local model server answers on one temp loopback port for
the scan and preset checks. The live stack is never called. Temp files live
under tmp/ and are removed at the end.

Checks:
  - settings list has all 13 named sections, each row with plain-word help,
    config key, file, current value and default;
  - search filters rows by name, key, file or section;
  - save writes the temp config file and validation refuses bad values with a
    reason (host, zero tokens, bad enum);
  - Reset this setting restores the shipped default;
  - export holds every setting and no API key; import returns a dry-run preview
    first (change/same/error with reasons), applies only valid rows, and a clean
    round trip reports 0 changes;
  - local preset list (Ollama, LM Studio, llama.cpp, vLLM, custom), a scan with
    a fake server answering on one port fills its model ids, llama.cpp on busy
    8080 offers 8093, presets add through the same endpoint store with no key;
  - page markers, no inline script or handler.

Writes logs/pass105-website-settings-test.txt and .json.
"""
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402
import website_settings as wset  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass105-website-settings-test.txt"
OUT_JSON = LOGS / "pass105-website-settings-test.json"
TEST_DIR = bp.TEMP / f"_website_settings_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
CSP_EXPECTED = ("default-src 'self'; img-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
SECTIONS = ["General", "Models", "Endpoints", "Chat", "Coding", "Agents", "Tools", "Memory",
            "Missions", "Benchmarks", "Fine-Tune", "Backups", "Advanced"]
PRESET_IDS = ["ollama", "lm-studio", "llamacpp", "vllm", "custom"]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port outside 8080-8089")


def port_open(port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        res_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed, res_headers

    def post(self, path, body=None, timeout=60):
        st, data, _h = self.req("POST", path, body if body is not None else {}, timeout=timeout)
        return st, data


class FakeLocal(http.server.BaseHTTPRequestHandler):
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
        if path in ("/v1/models", "/models", "/api/tags"):
            self._send(200, {"object": "list", "data": [
                {"id": "fake-local-a", "object": "model"}, {"id": "fake-local-b", "object": "model"}],
                "models": [{"name": "fake-local-a"}]})
        else:
            self._send(404, {"error": "not found"})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    log(f"=== Pass 105 website settings test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted((bp.CONFIG).glob("*.json")):
            if p.name in ("serving-auth.json",):
                continue
            shutil.copy2(p, TEST_CONFIG / p.name)

        fake_port = pick_port()
        srv_fake = sg.LocalHTTPServer(("127.0.0.1", fake_port), FakeLocal)
        threading.Thread(target=srv_fake.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_fake)

        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site port {port}, temp config {TEST_CONFIG}, fake local server {fake_port}")

        # ---------- page markers ----------
        st_html, html, h_html = c.req("GET", "/")
        st_app, app_js, _h = c.req("GET", "/app.js")
        st_css, css, _h = c.req("GET", "/styles.css")
        ck(checks, "page_loaded_csp", st_html == 200 and st_app == 200 and st_css == 200
           and h_html.get("content-security-policy") == CSP_EXPECTED)
        ck(checks, "page_settings_markers",
           all(x in html for x in ('id="tab-settings"', 'href="#settings"', 'id="settings"',
                                   'id="settings-search"', 'id="settings-sections"', 'id="settings-export"',
                                   'id="settings-import-file"', 'id="settings-import-preview"',
                                   'id="settings-presets"', 'id="settings-scan"',
                                   'id="preset-ollama"', 'id="preset-lm-studio"', 'id="preset-llamacpp"',
                                   'id="preset-vllm"', 'id="preset-custom"', 'id="preset-custom-form"',
                                   '<i>05</i>', 'Settings', 'Export settings', 'Import settings')))
        ck(checks, "app_js_settings_markers",
           all(x in app_js for x in ("/api/settings", "/api/settings/export", "/api/settings/save",
                                     "/api/settings/reset", "/api/settings/import", "/api/settings/scan",
                                     "/api/settings/presets/add", "renderSettings", "settingInputFor",
                                     "Reset this setting",
                                     "dry_run", "loadSettings")))
        ck(checks, "no_inline_script_or_handlers",
           not re.search(r"\son[a-z]+\s*=", html) and "javascript:" not in html.lower()
           and not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html))
        ck(checks, "settings_css_rules",
           all(x in css for x in (".settings-section", ".setting-row", ".settings-presets",
                                  ".preset-row", ".settings-import-preview")))

        # ---------- list ----------
        st_l, listed, _h = c.req("GET", "/api/settings")
        sec_names = [s["name"] for s in listed.get("sections") or []]
        all_rows = [r for s in (listed.get("sections") or []) for r in s["settings"]]
        ck(checks, "settings_list_all_sections",
           st_l == 200 and sec_names == SECTIONS,
           {"sections": sec_names})
        ck(checks, "settings_rows_have_plain_words_key_file_value",
           len(all_rows) >= 40 and all(r.get("help") and r.get("key") and r.get("file")
                                       and "value" in r and "default" in r and r.get("label")
                                       and not r["help"].startswith("Value for ")
                                       for r in all_rows),
           {"total": len(all_rows), "generic": [r["id"] for r in all_rows if r["help"].startswith("Value for ")][:5],
            "sample": all_rows[0] if all_rows else None})
        row_ids = {r["id"] for r in all_rows}
        ck(checks, "settings_edit_every_config_value",
           all(x in row_ids for x in ("website.json::service.max_tokens", "website.json::service.host",
                                      "website.json::auto.context_soft_limit", "coding.json::missionPollS",
                                      "coding.json::missionSoftCapSteps", "agents.json::default_reasoning",
                                      "paths.json::backups", "website.json::tool_precedence",
                                      "website.json::upstreams.memory", "freedive.json::maxActionsInARow",
                                      "memory.json::service.port", "graph.json::service.port")),
           {"missing": [x for x in ("website.json::service.max_tokens", "coding.json::missionPollS",
                                    "paths.json::backups") if x not in row_ids]})
        ck(checks, "settings_presets_listed",
           [p["id"] for p in (listed.get("presets") or [])] == PRESET_IDS
           and all(p.get("key_required") is False for p in listed.get("presets") or []))

        # ---------- search ----------
        st_q, searched, _h = c.req("GET", "/api/settings?q=mission")
        srows = [r for s in (searched.get("sections") or []) for r in s["settings"]]
        ck(checks, "settings_search_filters",
           st_q == 200 and len(srows) >= 3
           and all("mission" in (json.dumps(r, ensure_ascii=False).lower()) for r in srows),
           {"count": len(srows)})
        st_q2, none, _h = c.req("GET", "/api/settings?q=zzzznotasetting")
        ck(checks, "settings_search_empty", st_q2 == 200 and (none.get("sections") or []) == [])
        st_q3, hostq, _h = c.req("GET", "/api/settings?q=service.host")
        ck(checks, "settings_search_by_key",
           any(r["key"] == "service.host" for s in hostq.get("sections") or [] for r in s["settings"]))

        # ---------- save and validate ----------
        rid = "website.json::service.max_tokens"
        st_s, saved = c.post("/api/settings/save", {"id": rid, "value": 2048})
        disk_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        ck(checks, "settings_save_writes_config",
           st_s == 200 and (saved.get("setting") or {}).get("value") == 2048
           and disk_cfg["service"]["max_tokens"] == 2048 and svc.max_tokens == 2048,
           {"status": st_s, "error": saved.get("error"), "disk": disk_cfg["service"]["max_tokens"]})
        st_bad, bad = c.post("/api/settings/save", {"id": rid, "value": 0})
        st_host, bad_host = c.post("/api/settings/save", {"id": "website.json::service.host", "value": "0.0.0.0"})
        st_enum, bad_enum = c.post("/api/settings/save", {"id": "coding.json::defaultAcceptanceMode", "value": "reckless"})
        disk_after_bad = json.loads(cfg_path.read_text(encoding="utf-8"))
        ck(checks, "settings_refused_value_reason_inline",
           st_bad == 400 and "1 or more" in (bad.get("error") or "")
           and st_host == 400 and "127.0.0.1" in (bad_host.get("error") or "")
           and st_enum == 400 and "ask, ask_once, auto" in (bad_enum.get("error") or "")
           and disk_after_bad["service"]["max_tokens"] == 2048
           and disk_after_bad["service"]["host"] == "127.0.0.1",
           {"tokens": bad.get("error"), "host": bad_host.get("error"), "enum": bad_enum.get("error")})

        # ---------- reset one setting ----------
        st_r, reset = c.post("/api/settings/reset", {"id": rid})
        disk_reset = json.loads(cfg_path.read_text(encoding="utf-8"))
        ck(checks, "settings_reset_one_setting",
           st_r == 200 and (reset.get("setting") or {}).get("value") == 1024
           and (reset.get("setting") or {}).get("default") == 1024
           and disk_reset["service"]["max_tokens"] == 1024,
           {"status": st_r, "value": (reset.get("setting") or {}).get("value"),
            "disk": disk_reset["service"]["max_tokens"]})

        # ---------- export and import round trip with dry-run preview ----------
        svc.save_endpoint({"name": "Key Box", "base_url": "http://127.0.0.1:9999/v1",
                           "key": "sk-never-export-7788", "models": ["m1"]})
        st_ex, exported, _h = c.req("GET", "/api/settings/export")
        exp_text = json.dumps(exported, ensure_ascii=False)
        ex_settings = exported.get("settings") or {}
        ck(checks, "settings_export_all_and_no_key",
           st_ex == 200 and len(ex_settings) == len(all_rows)
           and "sk-never-export-7788" not in exp_text
           and ex_settings.get(rid) == 1024,
           {"count": len(ex_settings), "total": len(all_rows)})
        modified = {"format": "bubba-settings-v1", "settings": dict(ex_settings)}
        modified["settings"]["website.json::service.max_tokens"] = 1500
        modified["settings"]["coding.json::missionPollS"] = 0.5
        modified["settings"]["website.json::service.host"] = "0.0.0.0"  # invalid
        file_before = cfg_path.read_text(encoding="utf-8")
        st_dry, dry = c.post("/api/settings/import", {"data": modified, "apply": False})
        file_after_dry = cfg_path.read_text(encoding="utf-8")
        ch_status = {ch.get("id"): ch for ch in (dry.get("changes") or [])}
        ck(checks, "settings_import_dry_run_preview",
           st_dry == 200 and dry.get("dry_run") is True and dry.get("applied") == 0
           and dry.get("counts", {}).get("change") == 2 and dry.get("counts", {}).get("error") == 1
           and ch_status.get("website.json::service.max_tokens", {}).get("status") == "change"
           and ch_status.get("website.json::service.max_tokens", {}).get("old") == 1024
           and ch_status.get("website.json::service.max_tokens", {}).get("new") == 1500
           and ch_status.get("website.json::service.host", {}).get("status") == "error"
           and "127.0.0.1" in ch_status.get("website.json::service.host", {}).get("reason", "")
           and file_after_dry == file_before,
           {"counts": dry.get("counts"), "status": ch_status})
        st_ap, applied = c.post("/api/settings/import", {"data": modified, "apply": True})
        disk_applied = json.loads(cfg_path.read_text(encoding="utf-8"))
        disk_coding = json.loads((TEST_CONFIG / "coding.json").read_text(encoding="utf-8"))
        ck(checks, "settings_import_applies_only_valid",
           st_ap == 200 and applied.get("dry_run") is False and applied.get("applied") == 2
           and disk_applied["service"]["max_tokens"] == 1500
           and disk_coding["missionPollS"] == 0.5
           and disk_applied["service"]["host"] == "127.0.0.1",
           {"applied": applied.get("applied"), "tokens": disk_applied["service"]["max_tokens"],
            "poll": disk_coding.get("missionPollS")})
        st_ex2, exported2, _h = c.req("GET", "/api/settings/export")
        st_rt, rt = c.post("/api/settings/import", {"data": exported2, "apply": True})
        ck(checks, "settings_export_import_round_trip",
           st_ex2 == 200 and st_rt == 200 and rt.get("counts", {}).get("change") == 0
           and rt.get("counts", {}).get("error") == 0
           and rt.get("counts", {}).get("same") == len(exported2.get("settings") or {}),
           {"counts": rt.get("counts")})

        # ---------- local presets, scan and endpoint store reuse ----------
        st_sc, scan = c.post("/api/settings/scan", {"ports": {"ollama": fake_port}, "timeout_s": 0.2})
        by_id = {p["id"]: p for p in (scan.get("presets") or [])}
        oll = by_id.get("ollama") or {}
        ck(checks, "local_scan_finds_fake_server",
           st_sc == 200 and oll.get("answering") is True and oll.get("port") == fake_port
           and oll.get("models") == ["fake-local-a", "fake-local-b"]
           and by_id.get("lm-studio", {}).get("answering") is False
           and by_id.get("vllm", {}).get("answering") is False,
           {"ollama": oll, "lm-studio": by_id.get("lm-studio")})
        # llama.cpp 8080 rule: simulate both busy and free states, so the result does not depend
        # on whether the live stack happens to use port 8080 (pass 142w).
        orig_open = wset._local_port_open
        flag = {"busy": False}
        wset._local_port_open = (lambda port, timeout=0.2: flag["busy"] if port == 8080
                                 else orig_open(port, timeout=timeout))
        try:
            st_free, free_scan = c.post("/api/settings/scan", {"ports": {"ollama": fake_port}, "timeout_s": 0.2})
            free_llama = {p["id"]: p for p in (free_scan.get("presets") or [])}.get("llamacpp") or {}
            flag["busy"] = True
            st_busy, busy_scan = c.post("/api/settings/scan", {"ports": {"ollama": fake_port}, "timeout_s": 0.2})
            busy_llama = {p["id"]: p for p in (busy_scan.get("presets") or [])}.get("llamacpp") or {}
            ck(checks, "llamacpp_8080_busy_offers_8093",
               st_free == 200 and st_busy == 200
               and free_llama.get("busy") is False and "free" in (free_llama.get("note") or "").lower()
               and busy_llama.get("busy") is True and busy_llama.get("alt_port") == 8093
               and "8093" in (busy_llama.get("note") or "")
               and str(busy_llama.get("alt_url") or "").startswith("http://127.0.0.1:8093"),
               {"free": free_llama, "busy": busy_llama})
            st_lb, lb = c.post("/api/settings/presets/add", {"preset_id": "llamacpp"})
            ck(checks, "llamacpp_8080_refused_with_8093_hint",
               st_lb == 400 and "8093" in (lb.get("error") or ""), {"status": st_lb, "error": lb.get("error")})
            st_alt, alt = c.post("/api/settings/presets/add", {"preset_id": "llamacpp", "use_alt": True,
                                                               "model": "llama-local"})
            alt_ep = alt.get("endpoint") or {}
            ck(checks, "llamacpp_alt_8093_added",
               st_alt == 200 and alt_ep.get("base_url") == "http://127.0.0.1:8093/v1"
               and "llama-local" in (alt_ep.get("models") or []),
               {"status": st_alt, "error": alt.get("error"), "endpoint": alt_ep})
        finally:
            wset._local_port_open = orig_open
        st_add, added = c.post("/api/settings/presets/add", {"preset_id": "ollama",
                                                            "base_url": f"http://127.0.0.1:{fake_port}/v1"})
        ep = added.get("endpoint") or {}
        ck(checks, "preset_add_uses_endpoint_store",
           st_add == 200 and ep.get("base_url") == f"http://127.0.0.1:{fake_port}/v1"
           and ep.get("models") == ["fake-local-a", "fake-local-b"]
           and ep.get("has_key") is False and ep.get("key_hint") == "",
           {"status": st_add, "error": added.get("error"), "endpoint": ep})
        st_ep, eps, _h = c.req("GET", "/api/endpoints")
        ep_ids = [e["id"] for e in eps.get("endpoints") or []]
        model_vals = [m["value"] for m in eps.get("models") or []]
        ck(checks, "preset_endpoint_in_shared_store",
           st_ep == 200 and ep.get("id") in ep_ids
           and any(v.startswith(f"endpoint:{ep.get('id')}:fake-local-a") for v in model_vals),
           {"ids": ep_ids, "models": model_vals})
        st_cu, custom = c.post("/api/settings/presets/add", {"preset_id": "custom", "name": "My Local Box",
                                                             "base_url": f"http://127.0.0.1:{fake_port}/v1",
                                                             "model": "custom-m1"})
        ck(checks, "custom_local_entry_added",
           st_cu == 200 and (custom.get("endpoint") or {}).get("name") == "My Local Box"
           and "custom-m1" in ((custom.get("endpoint") or {}).get("models") or [])
           and (custom.get("endpoint") or {}).get("has_key") is False,
           {"status": st_cu, "error": custom.get("error"), "endpoint": custom.get("endpoint")})
        ep_file = TEST_DATA / "endpoints" / "endpoints.json"
        ep_doc = json.loads(ep_file.read_text(encoding="utf-8")) if ep_file.is_file() else {}
        store_by_id = {e.get("id"): e for e in ep_doc.get("endpoints") or []}
        preset_ids = [ep.get("id"), (custom.get("endpoint") or {}).get("id"),
                      (alt.get("endpoint") or {}).get("id")]
        ck(checks, "local_presets_need_no_key",
           len(store_by_id) >= 2
           and all(store_by_id.get(i, {}).get("key", "x") == "" for i in preset_ids if i)
           and all("sk-" not in json.dumps(store_by_id.get(i) or {}) for i in preset_ids if i),
           {"preset_records": [store_by_id.get(i) for i in preset_ids if i]})

        passed = sum(1 for v in checks.values() if v)
        total = len(checks)
        res["passed"] = passed
        res["total"] = total
        res["result"] = "PASS" if passed == total else "FAIL"
        res["finished"] = now()
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        log("ERROR: " + res["error"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE SETTINGS RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
