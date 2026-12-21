#!/usr/bin/env python3
"""Direct service check for the Phase 9 Part 2B J-Space fix (no GPU, no model).

Starts scripts/jspace_service.py on a free per-run loopback port (pick_free_port)
with per-PID temp names: folder jspace/_phase9_<tag>check_<pid>, config and
service/request logs under logs/ with the PID in the name. Two copies no longer
collide and it does not clash with a live J-Space service on 8087. Checks the
model-facing tool schemas, that jspace_open always creates a fresh workspace
(even when an existing label is passed), and that a step saves and reads back
text. Removes the temporary folder; keeps per-PID results in
logs/phase9-jspace-fix-service-check-<pid>.txt / .json (prefix option).
This helper is manual-only, not one of the nine suites; it has no .fail copy
(each run writes its own per-PID files).
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
ROOT = bp.ROOT
LOGS = ROOT / "logs"
CONFIG = ROOT / "config/jspace.json"
_ap = argparse.ArgumentParser()
_ap.add_argument("--prefix", default="phase9-jspace-fix", help="Output prefix under logs/")
_ARGS = _ap.parse_args()
PREFIX = _ARGS.prefix
_TAG = PREFIX.split("-")[-1]
# Fix pass 7: per-process temp names and a free loopback port (no collision
# between two runs, and no clash with a live J-Space service on 8087).
_PID = os.getpid()
TMP_DIR = ROOT / f"jspace/_phase9_{_TAG}check_{_PID}"
TMP_CFG = LOGS / f"{PREFIX}-config-{_PID}.json"
OUT_TXT = LOGS / f"{PREFIX}-service-check-{_PID}.txt"
OUT_JSON = LOGS / f"{PREFIX}-service-check-{_PID}.json"
SERVICE_LOG = LOGS / f"{PREFIX}-check-service-{_PID}.log"
REQUEST_LOG = LOGS / f"{PREFIX}-check-requests-{_PID}.jsonl"
BASE = None
sys.path.insert(0, str(ROOT / "scripts"))
import phase3_common as c  # noqa: E402


def pick_free_port():
    import service_guard as sg
    for _ in range(50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        if not sg.port_open(port):
            return port
    raise RuntimeError("could not find a free loopback port")


def main():
    global BASE
    lines = []
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    proc = None
    logf = None
    try:
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR)
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        port = pick_free_port()
        BASE = f"http://127.0.0.1:{port}"
        res["port"] = port
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        cfg["service"]["data_dir"] = str(TMP_DIR).replace("/", "\\")
        cfg["service"]["log_file"] = str(SERVICE_LOG).replace("/", "\\")
        cfg["service"]["request_log"] = str(REQUEST_LOG).replace("/", "\\")
        cfg["service"]["port"] = port
        TMP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        lines.append(f"=== Phase 9 Part 2B J-Space fix service check started {res['started']} ===")
        lines.append("config/jspace.json has no prompt wording: service settings and the four tool names only; "
                     "tool descriptions live in scripts/jspace_service.py.")
        logf = open(SERVICE_LOG, "w", encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-B", str(ROOT / "scripts/jspace_service.py"),
                                 "--config", str(TMP_CFG)],
                                cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.perf_counter()
        health_ok = False
        while time.perf_counter() - t0 < 30:
            st, body, _e = c.http_request("GET", BASE + "/health", timeout=2)
            if st == 200:
                health_ok = True
                res["health"] = {"status": st, "start_s": round(time.perf_counter() - t0, 3)}
                break
            if proc.poll() is not None:
                raise RuntimeError(f"service exited code={proc.returncode}")
            time.sleep(0.05)
        lines.append(f"health: {json.dumps(res.get('health'))}")

        st, body, _e = c.http_request("GET", BASE + "/tools", timeout=5)
        tools = (body or {}).get("tools") or []
        names = [t["function"]["name"] for t in tools]
        schemas = {t["function"]["name"]: t["function"] for t in tools}
        open_fn = schemas.get("jspace_open") or {}
        open_props = ((open_fn.get("parameters") or {}).get("properties") or {})
        write_fn = schemas.get("jspace_write_step") or {}
        write_desc = ((write_fn.get("description") or "") + " " + (
            ((write_fn.get("parameters") or {}).get("properties") or {}).get("text") or {}
        ).get("description", "")).lower()
        write_text_desc = ((((write_fn.get("parameters") or {}).get("properties") or {})
                            .get("text") or {}).get("description") or "")
        schema_text = ((open_fn.get("description") or "") + " " + (write_fn.get("description") or "")
                       + " " + write_text_desc).lower()
        res["schemas"] = {
            "tools": names,
            "open_description": open_fn.get("description"),
            "open_parameters": sorted(open_props.keys()),
            "write_description": write_fn.get("description"),
            "write_text_description": write_text_desc,
            "schema_has_no_test_values": ("36" not in schema_text and "3 x 12" not in schema_text
                                          and "3x12" not in schema_text and "seat" not in schema_text),
        }
        lines.append(f"tools: {names}")
        lines.append(f"jspace_open schema parameters: {sorted(open_props.keys())}")
        lines.append(f"jspace_write_step description: {write_fn.get('description')}")

        st1, o1, _ = c.http_request("POST", BASE + "/tools/jspace_open",
                                    {"task": "Fix check task A", "workspace": "same-label-check"}, timeout=10)
        ws1 = (o1 or {}).get("workspace") if isinstance(o1, dict) else None
        st2, o2, _ = c.http_request("POST", BASE + "/tools/jspace_open",
                                    {"task": "Fix check task B", "workspace": "same-label-check"}, timeout=10)
        ws2 = (o2 or {}).get("workspace") if isinstance(o2, dict) else None
        st3, o3, _ = c.http_request("POST", BASE + "/tools/jspace_open",
                                    {"task": "Fix check task C"}, timeout=10)
        ws3 = (o3 or {}).get("workspace") if isinstance(o3, dict) else None
        res["opens"] = {"first": o1, "second_same_label": o2, "third_no_label": o3}
        res["workspaces"] = [ws1, ws2, ws3]
        lines.append(f"open 1 (label same-label-check): status={st1} workspace={ws1} created={(o1 or {}).get('created')}")
        lines.append(f"open 2 (same label again): status={st2} workspace={ws2} created={(o2 or {}).get('created')} "
                     f"requested_workspace_existed={(o2 or {}).get('requested_workspace_existed')} note={(o2 or {}).get('note')}")
        lines.append(f"open 3 (no label): status={st3} workspace={ws3} created={(o3 or {}).get('created')}")

        st4, w1, _ = c.http_request("POST", BASE + "/tools/jspace_write_step",
                                    {"workspace": ws2, "text": "36 seats"}, timeout=10)
        st5, rd, _ = c.http_request("POST", BASE + "/tools/jspace_read", {"workspace": ws2}, timeout=10)
        st6, lst, _ = c.http_request("POST", BASE + "/tools/jspace_list", {}, timeout=10)
        res["write"] = w1
        res["read"] = rd
        res["list"] = lst
        steps_text = json.dumps((rd or {}).get("steps") or [], ensure_ascii=False).lower()
        lines.append(f"write/read: statuses={st4}/{st5} steps={(rd or {}).get('step_count')} "
                     f"saved_has_36={'36' in steps_text} list_count={(lst or {}).get('count')}")

        st7, sd, _ = c.http_request("POST", BASE + "/admin/shutdown", {}, timeout=10)
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        res["shutdown"] = {"status": st7, "exit_code": proc.returncode}
        lines.append(f"shutdown: status={st7} exit={proc.returncode}")

        checks = {
            "health_200": health_ok,
            "tools_four": names == ["jspace_open", "jspace_write_step", "jspace_read", "jspace_list"],
            "open_schema_has_no_workspace_param": "workspace" not in open_props,
            "open_desc_says_fresh_workspace": "fresh workspace" in (open_fn.get("description") or "").lower(),
            "write_desc_says_computed_result": ("computed result" in write_desc and "not the task wording" in write_desc),
            "schema_has_no_test_values": bool(res["schemas"]["schema_has_no_test_values"]),
            "first_open_created": st1 == 200 and ws1 == "same-label-check" and (o1 or {}).get("created") is True,
            "second_open_fresh_id": st2 == 200 and bool(ws2) and ws2 != ws1 and (o2 or {}).get("created") is True
            and (o2 or {}).get("fresh_workspace") is True and (o2 or {}).get("requested_workspace_existed") is True,
            "third_open_distinct": st3 == 200 and bool(ws3) and len({ws1, ws2, ws3}) == 3,
            "write_read_ok": st4 == 200 and st5 == 200 and (rd or {}).get("step_count") == 1 and "36" in steps_text,
            "list_count_3": st6 == 200 and (lst or {}).get("count") == 3,
            "shutdown_ok": st7 == 200 and proc.returncode == 0,
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        lines.append("checks: " + json.dumps(checks))
        lines.append(f"RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        lines.append("ERROR: " + res["error"])
    finally:
        if proc is not None and proc.poll() is None:
            try:
                c.http_request("POST", BASE + "/admin/shutdown", {}, timeout=5)
                proc.wait(timeout=10)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if logf:
            try:
                logf.close()
            except Exception:
                pass
        removed = {}
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR, ignore_errors=True)
        removed["temp_dir_removed"] = not TMP_DIR.exists()
        if TMP_CFG.exists():
            TMP_CFG.unlink()
        removed["temp_config_removed"] = not TMP_CFG.exists()
        res["cleanup"] = removed
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        lines.append(f"cleanup: {json.dumps(removed)}; finished {res['finished']}")
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
