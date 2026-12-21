#!/usr/bin/env python3
"""Phase 6 smoke test for scripts/jspace_service.py (temp data dir on E:)."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_common as p

OUT_TXT = p.LOGS / "phase6-smoke.txt"
OUT_JSON = p.LOGS / "phase6-smoke.json"
SMOKE_DIR = p.JSPACE_DIR / "_smoke"
SMOKE_CFG = p.LOGS / "phase6-smoke-config.json"
SERVICE_LOG = p.LOGS / "phase6-smoke-service.log"
REQ_LOG = p.LOGS / "phase6-smoke-requests.jsonl"


def main():
    lines = []
    res = {"started": p.now()}
    proc = None

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    if SMOKE_DIR.exists():
        shutil.rmtree(SMOKE_DIR)
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    for f in (SMOKE_CFG, REQ_LOG):
        try:
            f.unlink()
        except Exception:
            pass
    cfg = json.loads(p.JSPACE_JSON.read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(SMOKE_DIR).replace("/", "\\")
    cfg["service"]["log_file"] = str(SERVICE_LOG).replace("/", "\\")
    cfg["service"]["request_log"] = str(REQ_LOG).replace("/", "\\")
    cfg["service"]["port"] = 8087
    SMOKE_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    log(f"=== Phase 6 J-Space smoke test started {p.now()} ===")
    log(f"temp config: {SMOKE_CFG}; temp data: {SMOKE_DIR}")
    try:
        logf = open(SERVICE_LOG, "w", encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-B", str(p.ROOT / "scripts/jspace_service.py"),
                                 "--config", str(SMOKE_CFG)],
                                cwd=str(p.ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        base = p.SERVICE_URL
        ok = False
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 30:
            st, body, _e = p.http_request("GET", base + "/health", timeout=2)
            if st == 200:
                ok = True
                res["health"] = {"status": st, "body": body, "start_s": round(time.perf_counter() - t0, 3)}
                log(f"health: {json.dumps(body)}")
                break
            if proc.poll() is not None:
                raise RuntimeError(f"service exited code={proc.returncode}: "
                                   + "\n".join(p.c.tail(SERVICE_LOG, 15)))
            time.sleep(0.05)
        if not ok:
            raise RuntimeError("service health timeout: " + "\n".join(p.c.tail(SERVICE_LOG, 20)))
        st, tools, _e = p.http_request("GET", base + "/tools", timeout=5)
        names = [t["function"]["name"] for t in (tools or {}).get("tools", [])]
        res["tools"] = {"status": st, "names": names}
        log(f"tools: status={st} names={names}")
        if st != 200 or set(names) != set(p.JSPACE_TOOL_PATHS):
            raise RuntimeError(f"unexpected tools: {names}")

        calls = {}
        c1 = p.svc_call(base, "/tools/jspace_open",
                        {"task": "Smoke task: plan a small library workshop.",
                         "workspace": "smoke-plan"}, sample=True)
        calls["open"] = c1
        ws = (c1["response"] or {}).get("workspace")
        log(f"open: status={c1['status']} workspace={ws} path={(c1['response'] or {}).get('path')} "
            f"elapsed={c1['elapsed_s']}s peak={c1.get('peak')}")
        c2 = p.svc_call(base, "/tools/jspace_write_step",
                        {"workspace": ws, "text": "Step 1: Pick the Oak Room (30 seats)."})
        calls["write1"] = c2
        c3 = p.svc_call(base, "/tools/jspace_write_step",
                        {"workspace": ws, "text": "Step 2: 3 sessions x 12 seats = 36 seats."})
        calls["write2"] = c3
        log(f"write steps: statuses={c2['status']}/{c3['status']} numbers="
            f"{(c2['response'] or {}).get('step', {}).get('n')}/{(c3['response'] or {}).get('step', {}).get('n')}")
        c4 = p.svc_call(base, "/tools/jspace_read", {"workspace": ws})
        calls["read"] = c4
        rd = c4["response"] or {}
        log(f"read: status={c4['status']} steps={rd.get('step_count')} texts="
            f"{[s.get('text') for s in rd.get('steps', [])]}")
        c5 = p.svc_call(base, "/tools/jspace_list", {})
        calls["list"] = c5
        log(f"list: status={c5['status']} count={(c5['response'] or {}).get('count')}")
        c6 = p.svc_call(base, "/tools/jspace_read", {"workspace": "does-not-exist"})
        calls["missing"] = c6
        log(f"missing workspace: status={c6['status']} body={json.dumps(c6['response'])}")
        st, stats, _e = p.http_request("GET", base + "/stats", timeout=10)
        res["stats"] = {"status": st, "body": stats}
        log(f"stats: status={st} workspaces={(stats or {}).get('workspaces')} "
            f"steps={(stats or {}).get('total_steps')} bytes={(stats or {}).get('data_bytes')}")
        res["calls"] = calls
        file_path = Path(str(rd.get("path") or ""))
        res["saved_file_exists"] = bool(rd.get("path") and file_path.exists())
        log(f"saved file: {file_path} exists={res['saved_file_exists']} size="
            f"{file_path.stat().st_size if file_path.exists() else None}")
        st, sh, _e = p.http_request("POST", base + "/admin/shutdown", {}, timeout=10)
        res["shutdown"] = {"status": st, "body": sh}
        try:
            proc.wait(timeout=15)
            res["exit_code"] = proc.returncode
        except Exception:
            res["exit_code"] = None
            proc.kill()
        log(f"shutdown: status={st} exit={res.get('exit_code')} body={json.dumps(sh)}")

        checks = {
            "health": (res["health"]["status"] == 200),
            "tools": names == ["jspace_open", "jspace_write_step", "jspace_read", "jspace_list"],
            "open": c1["status"] == 200 and bool(ws),
            "writes": c2["status"] == 200 and c3["status"] == 200
            and (c2["response"] or {}).get("step", {}).get("n") == 1
            and (c3["response"] or {}).get("step", {}).get("n") == 2,
            "read": c4["status"] == 200 and rd.get("step_count") == 2
            and "Oak Room" in json.dumps(rd.get("steps")),
            "list": c5["status"] == 200 and (c5["response"] or {}).get("count") == 1,
            "missing": c6["status"] == 404,
            "saved_file": res["saved_file_exists"],
            "stats": st == 200 and (stats or {}).get("workspaces") == 1 and (stats or {}).get("total_steps") == 2,
            "shutdown": res.get("exit_code") == 0,
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        log("checks: " + json.dumps(checks))
        log(f"SMOKE RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        log("SMOKE ERROR: " + res["error"])
    finally:
        if proc is not None and proc.poll() is None:
            try:
                p.http_request("POST", p.SERVICE_URL + "/admin/shutdown", {}, timeout=5)
            except Exception:
                pass
            time.sleep(0.5)
            if proc.poll() is None:
                proc.kill()
        # stop any left-over child imported by the smoke service (none expected)
        time.sleep(0.3)
        res["after"] = {"health": p.http_request("GET", p.SERVICE_URL + "/health", timeout=1)[0],
                        "llama_server": p.c.llama_server_count(), "gpu": p.gpu_mem(), "ram": p.ram_status()}
        log(f"after: {json.dumps(res['after'])}")
        try:
            if SMOKE_DIR.exists():
                shutil.rmtree(SMOKE_DIR)
            for f in (SMOKE_CFG, REQ_LOG):
                if f.exists():
                    f.unlink()
            res["temp_removed"] = not SMOKE_DIR.exists() and not SMOKE_CFG.exists() and not REQ_LOG.exists()
        except Exception as e:
            res["temp_removed"] = False
            res["cleanup_error"] = str(e)
        res["finished"] = p.now()
        log(f"=== Phase 6 J-Space smoke test done {p.now()} ===")
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p.write_json(OUT_JSON, res)


if __name__ == "__main__":
    main()
