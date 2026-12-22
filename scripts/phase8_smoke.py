#!/usr/bin/env python3
"""Phase 8 website smoke test with no llama-swap and no tool services live.

Starts scripts/website_service.py on a free per-run loopback port with a temp
config and temp service/request logs under tmp/_phase8_smoke_<pid>/ (the live
website port 8089 is not needed), checks the page and static files, the API
shapes, the offline states, the read-only graph snapshot, friendly errors,
Host guard, path guard, the owned process is alive, and clean shutdown.
Evidence: logs/phase8-smoke.txt/.json (failed runs also keep a .fail copy).
"""
import http.client
import json
import os
import shutil
import socket
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import phase8_common as p
import service_guard as sg  # noqa: E402

OUT_TXT = p.LOGS / "phase8-smoke.txt"
OUT_JSON = p.LOGS / "phase8-smoke.json"
# Fix pass 7: per-process temp folder, website port and stdout log so two smoke
# runs (or a live website on 8089) do not collide.
TEST_DIR = p.ROOT / "tmp" / f"_phase8_smoke_{os.getpid()}"


def pick_free_port():
    """One free loopback test port; see sg.test_port_base for the shared window rule."""
    return sg.pick_free_port(os.getpid())


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def main():
    lines = []
    res = {"started": p.now(), "checks": {}}
    checks = res["checks"]
    svc = None

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    log(f"=== Phase 8 website smoke test started {p.now()} ===")
    try:
        # The smoke test starts its own website on a per-run port with a temp
        # config and temp logs; the live website port 8089 is not needed.
        stack = (("llama-swap", sg.PORTS["llama_swap"]), ("memory", sg.PORTS["memory"]),
                 ("memory-embed", sg.PORTS["memory_embed"]), ("memory-rerank", sg.PORTS["memory_rerank"]),
                 ("jspace", sg.PORTS["jspace"]), ("graph", sg.PORTS["graph"]))
        busy = [f"{name}:{port}" for name, port in stack if sg.port_open(port)]
        checks["stack_ports_free"] = not busy
        if busy:
            raise RuntimeError("refusing to run: live stack ports are open: " + ", ".join(busy)
                               + "; stop the stack before this offline smoke test")
        p.c.kill_all()
        time.sleep(0.8)
        res["idle"] = p.snapshot()
        log(f"idle: gpu={res['idle']['gpu']} ram={res['idle']['ram']}")

        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        rel = TEST_DIR.relative_to(p.ROOT).as_posix()
        port = pick_free_port()
        p.SERVICE_PORT = port
        p.SERVICE_URL = f"http://{p.SERVICE_HOST}:{port}"
        res["port"] = port
        cfg = json.loads(p.WEBSITE_JSON.read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg["service"]["log_file"] = f"{rel}/website-service.log"
        cfg["service"]["request_log"] = f"{rel}/website-requests.jsonl"
        tmp_cfg = TEST_DIR / "website.json"
        tmp_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        log(f"website port: {port} (per-run; live stack ports free)")

        smoke_stdout_log = p.LOGS / f"phase8-smoke-website-{os.getpid()}.stdout.log"
        svc = p.website_service(smoke_stdout_log.name,
                                config=tmp_cfg, url=p.SERVICE_URL)
        res["start"] = svc.start()
        # Fix pass 9: check liveness again after a short pause, so a process that
        # dies right after start() cannot pass on a single poll.
        if svc.proc is not None and svc.proc.poll() is None:
            time.sleep(0.1)
        checks["website_owned_process_alive"] = svc.proc is not None and svc.proc.poll() is None
        log(f"website start: {res['start']['start_s']}s health={json.dumps(res['start']['health'])}")
        if not checks["website_owned_process_alive"]:
            raise RuntimeError("website process died right after start (another listener on the test port?)")

        # Health
        h = p.get_json(p.SERVICE_URL + "/health", timeout=5)
        res["health"] = h
        log(f"GET /health: status={h['status']} body={json.dumps(h['body'])}")

        # Page and static assets
        assets = {}
        for path, marker in (("/", "BubbaAI"), ("/styles.css", "--paper"), ("/app.js", "fetchJson"),
                             ("/favicon.svg", "<svg")):
            r = p.get_json(p.SERVICE_URL + path, timeout=10)
            body = r["body"] if isinstance(r["body"], str) else json.dumps(r["body"])
            assets[path] = {"status": r["status"], "bytes": len(body.encode("utf-8")),
                            "has_marker": marker in body, "elapsed_s": r["elapsed_s"]}
            log(f"GET {path}: status={r['status']} bytes={assets[path]['bytes']} marker={assets[path]['has_marker']}")
        res["assets"] = assets

        # Local-only proof: no external URLs in the three front files.
        refs = {}
        for name in ("index.html", "styles.css", "app.js"):
            text = (p.WEBSITE_DIR / name).read_text(encoding="utf-8")
            refs[name] = p.external_refs(text)
        res["external_refs"] = refs
        log(f"external refs in site files: {json.dumps(refs)}")

        # Combined status (offline stack)
        st = p.get_json(p.SERVICE_URL + "/api/status?fresh=1", timeout=15)
        body = st["body"] or {}
        res["status_offline"] = {"status": st["status"], "elapsed_s": st["elapsed_s"], "body_summary": {
            "ok": body.get("ok"), "port": body.get("port"), "local_only": body.get("local_only"),
            "llama_online": (body.get("llama_swap") or {}).get("online"),
            "services_online": {k: (v or {}).get("online") for k, v in (body.get("services") or {}).items()},
            "system": body.get("system"),
        }}
        log(f"GET /api/status: status={st['status']} elapsed={st['elapsed_s']}s summary={json.dumps(res['status_offline']['body_summary'])}")

        models = p.get_json(p.SERVICE_URL + "/api/models", timeout=10)
        res["models_offline"] = {"status": models["status"], "online": (models["body"] or {}).get("llama_swap", {}).get("online")}
        log(f"GET /api/models: status={models['status']} online={res['models_offline']['online']}")
        services = p.get_json(p.SERVICE_URL + "/api/services", timeout=15)
        res["services_offline"] = {"status": services["status"],
                                   "online": {k: (v or {}).get("online") for k, v in ((services["body"] or {}).get("services") or {}).items()}}
        log(f"GET /api/services: status={services['status']} online={json.dumps(res['services_offline']['online'])}")

        graph = p.get_json(p.SERVICE_URL + "/api/graph", timeout=10)
        gb = graph["body"] or {}
        res["graph"] = {"status": graph["status"], "ok": gb.get("ok"), "available": gb.get("available"),
                        "read_only": gb.get("read_only"), "note_count": gb.get("note_count"),
                        "link_count": gb.get("link_count"), "database": gb.get("database"),
                        "database_bytes": gb.get("database_bytes"),
                        "two_hop_path": (gb.get("two_hop_path") or {}).get("display"),
                        "titles": (gb.get("two_hop_path") or {}).get("titles"),
                        "steps": (gb.get("two_hop_path") or {}).get("steps")}
        log(f"GET /api/graph: status={graph['status']} available={res['graph']['available']} "
            f"notes={res['graph']['note_count']} links={res['graph']['link_count']} path={res['graph']['two_hop_path']!r}")

        # Errors and guards
        chat_offline = p.post_json(p.SERVICE_URL + "/api/chat", {"message": "Hello", "tool": "none"}, timeout=15)
        unload_offline = p.post_json(p.SERVICE_URL + "/api/models/unload", {}, timeout=15)
        bad_msg = p.post_json(p.SERVICE_URL + "/api/chat", {"message": "", "tool": "none"}, timeout=10)
        bad_model = p.post_json(p.SERVICE_URL + "/api/chat", {"message": "Hi", "model": "nope", "tool": "none"}, timeout=10)
        bad_tool = p.post_json(p.SERVICE_URL + "/api/chat", {"message": "Hi", "tool": "bogus"}, timeout=10)
        bad_tools_string = p.post_json(p.SERVICE_URL + "/api/chat", {"message": "Hi", "tools": "graph"}, timeout=10)
        res["errors"] = {
            "chat_offline": {"status": chat_offline["status"], "error": (chat_offline["body"] or {}).get("error")},
            "unload_offline": {"status": unload_offline["status"], "error": (unload_offline["body"] or {}).get("error")},
            "bad_msg": {"status": bad_msg["status"], "error": (bad_msg["body"] or {}).get("error")},
            "bad_model": {"status": bad_model["status"], "error": (bad_model["body"] or {}).get("error")},
            "bad_tool": {"status": bad_tool["status"], "error": (bad_tool["body"] or {}).get("error")},
            "bad_tools_string": {"status": bad_tools_string["status"], "error": (bad_tools_string["body"] or {}).get("error")},
        }
        log("errors: " + json.dumps(res["errors"]))

        # Host, Origin, Content-Type and path guards (raw HTTP)
        def raw(method, path, headers=None, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", p.SERVICE_PORT, timeout=5)
            conn.request(method, path, body=body, headers=headers or {})
            r = conn.getresponse()
            out = {"status": r.status, "body": r.read().decode("utf-8", errors="replace")[:200]}
            conn.close()
            return out

        good_host = f"127.0.0.1:{p.SERVICE_PORT}"
        res["host_guard"] = raw("GET", "/api/status", {"Host": "evil.example"})
        res["host_guard_strict"] = {
            "dot_suffix": raw("GET", "/health", {"Host": good_host + ".evil.com"})["status"],
            "at_userinfo": raw("GET", "/health", {"Host": good_host + "@evil.com"})["status"],
            "wrong_port": raw("GET", "/health", {"Host": "127.0.0.1:9999"})["status"],
        }
        raw_host = {"Host": good_host}
        bad_origin = raw("POST", "/api/models/unload",
                         {**raw_host, "Origin": "http://evil.example", "Content-Type": "application/json"}, "{}")
        get_bad_origin = raw("GET", "/health", {**raw_host, "Origin": "http://evil.example"})
        get_good_origin = raw("GET", "/health", {**raw_host, "Origin": f"http://{good_host}"})
        good_origin = raw("POST", "/api/models/unload",
                          {**raw_host, "Origin": f"http://{good_host}", "Content-Type": "application/json"}, "{}")
        bad_ctype = raw("POST", "/api/models/unload",
                        {**raw_host, "Content-Type": "text/plain"}, "{}")
        no_ctype = raw("POST", "/api/models/unload", raw_host, "{}")
        res["post_guards"] = {
            "bad_origin": bad_origin["status"],
            "good_origin_offline": good_origin["status"],
            "bad_ctype": bad_ctype["status"],
            "no_ctype": no_ctype["status"],
        }
        res["get_guards"] = {"bad_origin": get_bad_origin["status"], "good_origin": get_good_origin["status"]}
        res["data_guard"] = {
            "dotdot": raw("GET", "/data/../index.html", raw_host)["status"],
            "probe": raw("GET", "/data/probe.txt", raw_host)["status"],
        }
        trav = p.get_json(p.SERVICE_URL + "/..%2fconfig/website.json", timeout=5)
        res["traversal_guard"] = {"status": trav["status"]}
        log(f"host guard: {res['host_guard']['status']}; strict: {res['host_guard_strict']}; "
            f"post guards: {res['post_guards']}; data guard: {res['data_guard']}; "
            f"traversal guard: {res['traversal_guard']['status']}")

        # Path list proof: website files and logs stay inside the folder from config/paths.json
        files = p.website_files()
        res["website_files"] = files
        res["website_files_inside_root"] = bool(files) and all(bp.is_inside(f["path"], p.ROOT) for f in files)
        log(f"website dir files: {len(files)}; inside root: {res['website_files_inside_root']}")
        res["data_dir_exists"] = p.WEBSITE_DATA.is_dir()
        res["logs_inside_root"] = bp.is_inside(p.LOGS / "phase8-website-service.log", p.ROOT)

        # Shutdown
        sh = p.post_json(p.SERVICE_URL + "/admin/shutdown", {}, timeout=10)
        try:
            svc.proc.wait(timeout=15)
            exit_code = svc.proc.returncode
        except Exception:
            exit_code = None
        res["shutdown"] = {"status": sh["status"], "body": sh["body"], "exit_code": exit_code}
        log(f"shutdown: status={sh['status']} exit={exit_code} body={json.dumps(sh['body'])}")
        res["after_health"] = p.http_request("GET", p.SERVICE_URL + "/health", timeout=1.5)[0]
        svc = None

        checks.update({
            "health": h["status"] == 200 and (h["body"] or {}).get("status") == "ok"
            and (h["body"] or {}).get("service") == "bubba-website" and (h["body"] or {}).get("port") == p.SERVICE_PORT
            and (h["body"] or {}).get("model_weights") == "none" and (h["body"] or {}).get("local_only") is True,
            "page_loads": assets["/"].copy() and assets["/"]["status"] == 200 and assets["/"]["has_marker"],
            "css_ok": assets["/styles.css"]["status"] == 200 and assets["/styles.css"]["has_marker"],
            "js_ok": assets["/app.js"]["status"] == 200 and assets["/app.js"]["has_marker"],
            "favicon_ok": assets["/favicon.svg"]["status"] == 200 and assets["/favicon.svg"]["has_marker"],
            "no_external_refs": all(len(v) == 0 for v in refs.values()),
            "status_ok": st["status"] == 200 and body.get("ok") is True and body.get("port") == p.SERVICE_PORT
            and body.get("local_only") is True,
            "status_offline_swap": (body.get("llama_swap") or {}).get("online") is False,
            "status_offline_services": all(v is False for v in res["status_offline"]["body_summary"]["services_online"].values()),
            "status_system": bool((body.get("system") or {}).get("ram", {}).get("used_gb"))
            and (body.get("system") or {}).get("gpu", {}).get("used_mib") is not None,
            "models_offline": models["status"] == 200 and res["models_offline"]["online"] is False,
            "services_offline": services["status"] == 200 and all(v is False for v in res["services_offline"]["online"].values()),
            "graph_snapshot": graph["status"] == 200 and gb.get("ok") is True and gb.get("available") is True
            and gb.get("read_only") is True and gb.get("note_count") == 3 and gb.get("link_count") == 2
            and res["graph"]["two_hop_path"] == p.EXPECTED_GRAPH_PATH,
            "graph_db_inside_root": bool(gb.get("database")) and bp.is_inside(gb.get("database"), p.ROOT),
            "get_origin_guard_403": res["get_guards"]["bad_origin"] == 403,
            "get_origin_allowed_200": res["get_guards"]["good_origin"] == 200,
            "chat_offline_503": chat_offline["status"] == 503 and "llama-swap" in res["errors"]["chat_offline"]["error"],
            "unload_offline_503": unload_offline["status"] == 503 and "llama-swap" in res["errors"]["unload_offline"]["error"],
            "bad_msg_400": bad_msg["status"] == 400,
            "bad_model_400": bad_model["status"] == 400,
            "bad_tool_400": bad_tool["status"] == 400,
            "bad_tools_string_400": bad_tools_string["status"] == 400,
            "host_guard_403": res["host_guard"]["status"] == 403,
            "host_guard_strict_403": all(v == 403 for v in res["host_guard_strict"].values()),
            "origin_guard_403": res["post_guards"]["bad_origin"] == 403,
            "post_content_type_415": res["post_guards"]["bad_ctype"] == 415 and res["post_guards"]["no_ctype"] == 415,
            "good_origin_allowed_503": res["post_guards"]["good_origin_offline"] == 503,
            "data_guard_404": all(v == 404 for v in res["data_guard"].values()),
            "traversal_guard_404": res["traversal_guard"]["status"] == 404,
            "website_files_inside_root": res["website_files_inside_root"] and len(files) >= 4,
            "data_dir_exists": res["data_dir_exists"],
            "shutdown_exit_0": sh["status"] == 200 and exit_code == 0,
            "health_down_after": res["after_health"] != 200,
        })
        res["pass"] = bool(checks) and all(v is True for v in checks.values())
        log("checks: " + json.dumps(checks))
        log(f"SMOKE RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        res["pass"] = False
        log("SMOKE ERROR: " + res["error"])
        log("SMOKE TRACEBACK:\n" + res["traceback"])
    finally:
        if svc is not None:
            try:
                svc.stop()
            except Exception:
                pass
        # Fix pass 13: remove the per-PID smoke stdout log so logs/ does not grow
        # by one file per run, and record the cleanup as a check.
        stdout_log_cleaned = False
        try:
            (p.LOGS / f"phase8-smoke-website-{os.getpid()}.stdout.log").unlink(missing_ok=True)
            stdout_log_cleaned = not (p.LOGS / f"phase8-smoke-website-{os.getpid()}.stdout.log").exists()
        except Exception:
            stdout_log_cleaned = False
        if isinstance(res.get("checks"), dict):
            res["checks"]["smoke_stdout_log_cleaned"] = stdout_log_cleaned
        time.sleep(0.4)
        res["after"] = {"health": p.http_request("GET", p.SERVICE_URL + "/health", timeout=1)[0],
                        "gpu": p.gpu_mem(), "ram": p.ram_status()}
        res["finished"] = p.now()
        res["pass"] = bool(res.get("checks")) and not res.get("error") and all(
            v is True for v in (res.get("checks") or {}).values())
        if not res["pass"] and not res.get("traceback"):
            res["failure_summary"] = sg.check_failure_summary(res)
            log("SMOKE FAILURE SUMMARY:\n" + res["failure_summary"])
        log(f"after: {json.dumps(res['after'])}")
        log(f"=== Phase 8 website smoke test done {res['finished']} ===")
        failed = not res.get("pass")
        res["exit_code"] = 0 if res.get("pass") else 1
        for copy in (write_out(OUT_TXT, "\n".join(lines) + "\n", failed=failed),
                     write_out(OUT_JSON, json.dumps(res, indent=2, ensure_ascii=False), failed=failed)):
            if copy:
                log("FAILED_RUN_LOG: " + str(copy))
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
