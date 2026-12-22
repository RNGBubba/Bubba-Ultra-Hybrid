#!/usr/bin/env python3
"""No-model test: website folders API (/api/paths and /api/paths/browse).

Starts the website service on a per-run loopback port with a temp config and a temp copy of
config/paths.json (BUBBA_PATHS), so the live paths file is not changed. Checks
root/label values as real booleans, read-only folder checks, UNC refusal and
root folder validation.
"""
import hashlib
import http.client
import inspect
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import website_service as ws  # noqa: E402
import service_guard as sg  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-paths-web-test.json"
# Fix pass 6: per-run temp folder, loopback test port and log write (no collision between runs)
TEST_DIR = bp.TEMP / f"_phase9_paths_web_test_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()
# Fix pass 7: step the port base until the ports are free.
# Fix pass 9: the port is picked at the start of main() so a SystemExit from
# test_port_base still runs through run_guarded and keeps a .fail copy.
PORT = None


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def same_path(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def request(method, path, body=None, host=None, origin="auto", ctype="application/json"):
    # Fix pass 9: PORT is picked inside main(), so the default Origin is built here.
    if origin == "auto":
        origin = f"http://127.0.0.1:{PORT}"
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    headers = {"Host": host or f"127.0.0.1:{PORT}"}
    if origin is not None:
        headers["Origin"] = origin
    if body is not None:
        headers["Content-Type"] = ctype
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return resp.status, parsed


def make_fake_root(name, with_script=True, with_config=True):
    root = TEST_DIR / name
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir(parents=True, exist_ok=True)
    if with_script:
        (root / "scripts" / "bubba_paths.py").write_text("# test stub\n", encoding="utf-8")
    if with_config:
        (root / "config" / "paths.json").write_text('{"root": "."}\n', encoding="utf-8")
    return root


def add_unload_confirm_checks(checks):
    """Real service handler plus a fake llama-swap upstream: unload and chat must confirm it."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    state = {"health": (200, {"status": "ok"}), "running_get": (200, {"running": []}),
             "running_after": (200, {"running": []}), "post": (200, {"msg": "ok"}),
             "posts": 0, "posted": False}

    class FakeSwap(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send(*state["health"])
            elif self.path == "/running":
                self._send(*(state["running_after"] if state["posted"] else state["running_get"]))
            else:
                self._send(404, {"ok": False})

        def do_POST(self):
            if self.path == "/api/models/unload":
                state["posts"] += 1
                state["posted"] = True
                self._send(*state["post"])
            else:
                self._send(404, {"ok": False})

    cfg_path = TEST_DIR / "website.json"
    # Fix pass 12: bind a claimed low test port (below the Windows dynamic range
    # 49152-65535) instead of port 0, like test_port_base does.
    fport = sg.pick_free_port(os.getpid())
    fake = ThreadingHTTPServer(("127.0.0.1", fport), FakeSwap)
    fake.daemon_threads = True
    fport = fake.server_address[1]
    fthread = threading.Thread(target=fake.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    fthread.start()
    svc = ws.WebsiteService(cfg_path, port=PORT)
    svc.upstreams["llama_swap"] = f"http://127.0.0.1:{fport}"
    route = None
    rthread = None
    try:
        # 1. foreign 200 /health with no /running list: refused before any POST
        state.update({"health": (200, {"status": "ok"}), "running_get": (404, {"ok": False}),
                      "post": (200, {"msg": "ok"}), "posts": 0, "posted": False})
        refused = False
        try:
            svc.unload_models(wait_s=1.0)
        except ws.UpstreamDown:
            refused = True
        checks["unload_rejects_foreign_health_no_running"] = bool(refused and state["posts"] == 0)
        # 2. /running wrong shape: refused before any POST
        state.update({"running_get": (200, {"running": "not-a-list"}), "posts": 0, "posted": False})
        refused = False
        try:
            svc.unload_models(wait_s=1.0)
        except ws.UpstreamDown:
            refused = True
        checks["unload_rejects_wrong_running_shape"] = bool(refused and state["posts"] == 0)
        # 3. POST 404 with an empty /running list: ok false with an error message
        state.update({"running_get": (200, {"running": []}), "running_after": (200, {"running": []}),
                      "post": (404, {"ok": False}), "posts": 0, "posted": False})
        out = svc.unload_models(wait_s=1.0)
        checks["unload_post_404_not_ok"] = bool(
            out.get("ok") is False and out.get("post_status") == 404
            and out.get("running") == [] and out.get("error"))
        # 4. POST 200 but /running never confirms: running None and ok false
        state.update({"running_after": (500, {"ok": False}), "post": (200, {"msg": "ok"}),
                      "posts": 0, "posted": False})
        out = svc.unload_models(wait_s=0.3)
        checks["unload_unconfirmed_running_none"] = bool(
            out.get("ok") is False and out.get("confirmed") is False
            and out.get("running") is None and out.get("error"))
        # 5. POST 200 and /running empty: confirmed success
        state.update({"running_after": (200, {"running": []}), "post": (200, {"msg": "ok"}),
                      "posts": 0, "posted": False})
        out = svc.unload_models(wait_s=1.0)
        checks["unload_confirmed_ok"] = bool(
            out.get("ok") is True and out.get("confirmed") is True
            and out.get("running") == [] and state["posts"] == 1)
        # 6. route returns 502 when not ok and 200 when confirmed
        rout_port = sg.pick_free_port(os.getpid())
        route = ThreadingHTTPServer(("127.0.0.1", rout_port), ws.make_handler(svc))
        route.daemon_threads = True
        rout_port = route.server_address[1]
        svc.port = rout_port
        rthread = threading.Thread(target=route.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        rthread.start()

        def post_unload():
            conn = http.client.HTTPConnection("127.0.0.1", rout_port, timeout=15)
            conn.request("POST", "/api/models/unload", body=" {}".strip(),
                         headers={"Host": f"127.0.0.1:{rout_port}",
                                  "Origin": f"http://127.0.0.1:{rout_port}",
                                  "Content-Type": "application/json"})
            resp = conn.getresponse()
            raw = resp.read()
            conn.close()
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except Exception:
                parsed = None
            return resp.status, parsed

        state.update({"running_get": (200, {"running": []}), "running_after": (200, {"running": []}),
                      "post": (404, {"ok": False}), "posts": 0, "posted": False})
        st, parsed = post_unload()
        checks["unload_route_502_when_not_ok"] = bool(
            st == 502 and isinstance(parsed, dict) and parsed.get("ok") is False)
        state.update({"running_after": (200, {"running": []}), "post": (200, {"msg": "ok"}),
                      "posts": 0, "posted": False})
        st, parsed = post_unload()
        checks["unload_route_200_when_confirmed"] = bool(
            st == 200 and isinstance(parsed, dict) and parsed.get("ok") is True)
        # 7. chat refuses a foreign 200 /health with no /running list
        state.update({"health": (200, {"status": "ok"}), "running_get": (404, {"ok": False}),
                      "posted": False})
        refused = False
        try:
            svc.chat({"message": "hello", "tool": "none", "model": svc.chat_models[0]})
        except ws.UpstreamDown:
            refused = True
        checks["chat_rejects_foreign_health_no_running"] = bool(refused)
        # 8. chat refuses a JSON 200 /health that is not a llama-swap status ok
        state.update({"health": (200, {"ok": True})})
        refused = False
        try:
            svc.chat({"message": "hello", "tool": "none", "model": svc.chat_models[0]})
        except ws.UpstreamDown:
            refused = True
        checks["chat_rejects_non_swap_health_json"] = bool(refused)
    finally:
        if route is not None:
            try:
                route.shutdown()
                route.server_close()
            except Exception:
                pass
        if rthread is not None:
            try:
                rthread.join(timeout=3)
            except Exception:
                pass
        try:
            fake.shutdown()
            fake.server_close()
        except Exception:
            pass
        try:
            fthread.join(timeout=3)
        except Exception:
            pass


def main():
    global PORT
    PORT = sg.test_port_base(os.getpid(), (0, 2, 4, 6)) + 6
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    (TEST_DIR / "website").mkdir(parents=True, exist_ok=True)
    checked_dir = TEST_DIR / "checked_dir"
    checked_dir.mkdir(parents=True, exist_ok=True)
    live_paths_hash = sha(bp.PATHS_FILE)
    tmp_paths = TEST_DIR / "paths.json"
    raw_tmp = json.loads(bp.PATHS_FILE.read_text(encoding="utf-8"))
    raw_tmp["temp"] = f"{TEST_REL}/checked_dir"
    tmp_paths.write_text(json.dumps(raw_tmp, indent=2), encoding="utf-8")
    expected_root = bp.resolve_root(raw_tmp)

    cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
    cfg["service"]["port"] = PORT
    cfg["service"]["static_dir"] = "website"
    cfg["service"]["data_dir"] = f"{TEST_REL}/website"
    cfg["service"]["log_file"] = f"{TEST_REL}/website/service.log"
    cfg["service"]["request_log"] = f"{TEST_REL}/website/requests.jsonl"
    cfg_path = TEST_DIR / "website.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    env = dict(os.environ)
    env["BUBBA_PATHS"] = str(tmp_paths)
    env["BUBBA_ROOT"] = ""
    logf = open(TEST_DIR / "website.stdout.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-B", str(bp.ROOT / "scripts/website_service.py"),
                             "--config", str(cfg_path), "--port", str(PORT)],
                            cwd=str(bp.ROOT), stdout=logf, stderr=subprocess.STDOUT, env=env)
    try:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 25:
            try:
                st, _ = request("GET", "/health", origin=None)
                if st == 200:
                    break
            except Exception:
                pass
            if proc.poll() is not None:
                raise RuntimeError("website service exited early: " + (TEST_DIR / "website.stdout.log").read_text(encoding="utf-8", errors="replace")[:600])
            time.sleep(0.15)
        else:
            raise RuntimeError("website service health timeout")

        # read-only check_dir unit checks
        before_entries = sorted((p.name, p.stat().st_size) for p in checked_dir.iterdir())
        info = bp.check_dir(checked_dir)
        after_entries = sorted((p.name, p.stat().st_size) for p in checked_dir.iterdir())
        checks["check_dir_read_only"] = (
            before_entries == after_entries
            and all(isinstance(info.get(k), bool) for k in ("exists", "is_dir", "writable"))
            and info["exists"] is True and info["is_dir"] is True)
        src = inspect.getsource(bp.check_dir)
        checks["check_dir_source_has_no_write_calls"] = not any(
            token in src for token in ("mkstemp", "NamedTemporaryFile", "write_text", "write_bytes",
                                       "open(", "touch", "mkdir"))
        checks["bubba_paths_has_no_mkstemp"] = "mkstemp" not in (
            bp.ROOT / "scripts" / "bubba_paths.py").read_text(encoding="utf-8")

        raw_base = json.loads(bp.PATHS_FILE.read_text(encoding="utf-8"))

        def path_file_refused(loader, key, value):
            raw = json.loads(json.dumps(raw_base))
            raw[key] = value
            bad = TEST_DIR / "bad-paths.json"
            bad.write_text(json.dumps(raw), encoding="utf-8")
            try:
                loader(bad)
                return False
            except (ValueError, SystemExit):
                return True

        checks["read_paths_refuses_unc"] = path_file_refused(bp.read_paths, "temp", r"\\server\share")
        checks["load_paths_refuses_unc_root"] = path_file_refused(bp.load_paths, "root", r"\\server\share")
        checks["read_paths_refuses_outside_root"] = path_file_refused(bp.read_paths, "models", "D:/outside_root/models")
        checks["load_paths_refuses_outside_root"] = path_file_refused(bp.load_paths, "models", "D:/outside_root/models")
        t0 = time.perf_counter()
        try:
            ws.run_with_timeout(lambda: time.sleep(1.5), timeout=0.2)
            timeout_ok = False
        except TimeoutError:
            timeout_ok = (time.perf_counter() - t0) < 1.2
        checks["browse_timeout_helper"] = timeout_ok

        st, data = request("GET", "/api/paths", origin=None)
        folders = data.get("folders", {}) if isinstance(data, dict) else {}
        checks["get_paths_ok"] = (
            st == 200 and data.get("ok") is True
            and len(folders) == len(bp.ALL_KEYS) and all(k in folders for k in bp.ALL_KEYS))
        root_entry = folders.get("root", {})
        expected_labels = {
            "root": "Main folder (root)",
            "models": "Models folder",
            "tools": "Tools folder (llama.cpp and llama-swap)",
            "data": "Data folder",
            "memory": "Memory folder",
            "jspace": "J-Space folder",
            "graph": "Graph folder",
            "logs": "Logs folder",
            "backups": "Backups folder",
            "vault": "Vault folder",
            "website": "Website folder",
            "temp": "Temporary folder",
        }
        checks["get_paths_has_root_and_labels"] = bool(
            folders
            and same_path(root_entry.get("path", ""), expected_root)
            and data.get("root") and same_path(data.get("root"), expected_root)
            and all(folders.get(k, {}).get("label") == expected_labels.get(k) for k in bp.ALL_KEYS)
            and all(isinstance(folders.get(k, {}).get(f), bool)
                    for k in bp.ALL_KEYS for f in ("exists", "is_dir", "writable")))
        checks["get_paths_temp_value_matches"] = bool(
            same_path(folders.get("temp", {}).get("path", ""), checked_dir)
            and folders.get("temp", {}).get("exists") is True
            and folders.get("temp", {}).get("is_dir") is True)
        checks["get_paths_does_not_write_in_folders"] = list(checked_dir.iterdir()) == []
        checks["get_paths_bad_origin_403"] = request("GET", "/api/paths", origin="http://evil.example")[0] == 403
        checks["get_paths_bad_host_403"] = request(
            "GET", "/api/paths", host=f"evil.example:{PORT}", origin=None)[0] == 403

        st, br = request("GET", "/api/paths/browse?path=" + str(bp.ROOT).replace("\\", "/"), origin=None)
        names = [f.get("name") for f in br.get("folders", [])] if isinstance(br, dict) else []
        checks["browse_ok"] = st == 200 and br.get("ok") is True and "scripts" in names and "config" in names
        checks["browse_has_drives"] = isinstance(br.get("drives"), list) and len(br.get("drives", [])) >= 1

        unc_back = urllib.parse.quote(r"\\server\share", safe="")
        st1, b1 = request("GET", "/api/paths/browse?path=" + unc_back, origin=None)
        unc_fwd = urllib.parse.quote("//server/share", safe="")
        st2, b2 = request("GET", "/api/paths/browse?path=" + unc_fwd, origin=None)
        checks["browse_unc_400"] = bool(
            st1 == 400 and st2 == 400
            and "network paths" in str(b1.get("error", "")).lower()
            and "network paths" in str(b2.get("error", "")).lower())

        new_temp = TEST_DIR / "website"
        st, saved = request("POST", "/api/paths", {"key": "temp", "path": str(new_temp)})
        checks["post_paths_valid_ok"] = (
            st == 200 and saved.get("ok") is True and saved.get("saved", {}).get("key") == "temp")
        saved_raw = json.loads(tmp_paths.read_text(encoding="utf-8"))
        checks["post_paths_written_to_file"] = same_path(saved_raw.get("temp", ""), new_temp)
        before_unc = tmp_paths.read_text(encoding="utf-8")
        st, unc = request("POST", "/api/paths", {"key": "temp", "path": r"\\server\share"})
        checks["post_paths_unc_400"] = bool(
            st == 400 and "network paths" in str(unc.get("error", "")).lower()
            and tmp_paths.read_text(encoding="utf-8") == before_unc)
        st, bad = request("POST", "/api/paths", {"key": "temp", "path": str(TEST_DIR / "no_such_dir")})
        checks["post_paths_missing_400"] = st == 400
        st, bad = request("POST", "/api/paths", {"key": "bogus", "path": str(new_temp)})
        checks["post_paths_bad_key_400"] = st == 400
        st, _ = request("POST", "/api/paths", {"key": "temp", "path": str(new_temp)}, origin="http://evil.example")
        checks["post_paths_bad_origin_403"] = st == 403
        st, _ = request("POST", "/api/paths", {"key": "temp", "path": str(new_temp)}, host=f"evil.example:{PORT}")
        checks["post_paths_bad_host_403"] = st == 403
        st, _ = request("POST", "/api/paths", {"key": "temp", "path": str(new_temp)}, ctype="text/plain")
        checks["post_paths_text_plain_415"] = st == 415

        # root folder validation: must hold scripts/bubba_paths.py and config/paths.json
        before_root = tmp_paths.read_text(encoding="utf-8")
        fake_no_config = make_fake_root("fake_no_config", with_script=True, with_config=False)
        st, bad = request("POST", "/api/paths", {"key": "root", "path": str(fake_no_config)})
        checks["post_root_missing_config_400"] = bool(
            st == 400 and "config/paths.json" in str(bad.get("error", ""))
            and tmp_paths.read_text(encoding="utf-8") == before_root)
        fake_no_script = make_fake_root("fake_no_script", with_script=False, with_config=True)
        st, bad = request("POST", "/api/paths", {"key": "root", "path": str(fake_no_script)})
        checks["post_root_missing_script_400"] = bool(
            st == 400 and "scripts/bubba_paths.py" in str(bad.get("error", ""))
            and tmp_paths.read_text(encoding="utf-8") == before_root)
        fake_ok = make_fake_root("fake_root_ok", with_script=True, with_config=True)
        before_root_change = tmp_paths.read_text(encoding="utf-8")
        st, bad = request("POST", "/api/paths", {"key": "root", "path": str(fake_ok)})
        checks["post_root_rejects_stale_absolute_key_400"] = bool(
            st == 400 and "inside the main folder" in str(bad.get("error", "")).lower()
            and tmp_paths.read_text(encoding="utf-8") == before_root_change)
        st, rel = request("POST", "/api/paths", {"key": "temp", "path": "tmp"})
        checks["post_paths_relative_temp_ok"] = bool(st == 200 and rel.get("ok") is True)
        st, saved_root = request("POST", "/api/paths", {"key": "root", "path": str(fake_ok)})
        raw_after = json.loads(tmp_paths.read_text(encoding="utf-8"))
        checks["post_root_valid_200"] = bool(
            st == 200 and saved_root.get("ok") is True
            and saved_root.get("saved", {}).get("key") == "root"
            and same_path(raw_after.get("root", ""), fake_ok)
            and raw_after.get("temp") == "tmp"
            and "/" in raw_after.get("root", "") and "\\" not in raw_after.get("root", ""))
        checks["live_paths_file_unchanged"] = sha(bp.PATHS_FILE) == live_paths_hash
        add_unload_confirm_checks(checks)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    finally:
        try:
            request("POST", "/admin/shutdown", {}, origin=None)
        except Exception:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        logf.close()
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    non_bool = [k for k, v in checks.items() if not isinstance(v, bool)]
    res["non_bool_checks"] = non_bool
    res["pass"] = (bool(checks) and not non_bool and all(v is True for v in checks.values())
                   and not res.get("error"))
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    if not res["pass"] and not res.get("traceback"):
        res["failure_summary"] = sg.check_failure_summary(res)
    res["exit_code"] = 0 if res["pass"] else 1
    failed_copy = write_out(OUT_JSON, json.dumps(res, indent=2), failed=not res["pass"])
    for k, v in checks.items():
        print(f"{k}: {v}")
    if res.get("error"):
        print("ERROR:", res["error"])
    if res.get("traceback"):
        print(res["traceback"])
    if res.get("failure_summary"):
        print(res["failure_summary"])
    if failed_copy:
        print("FAILED_RUN_LOG:", failed_copy)
    print("RESULT:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
