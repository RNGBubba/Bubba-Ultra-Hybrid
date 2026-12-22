#!/usr/bin/env python3
"""No-model test: graph update/delete tools on a temporary graph DB copy.

Starts scripts/graph_service.py on a per-run loopback port with a temp config and DB copy.
Checks note update, link update, note delete, link delete, 404s, and that the
live graph/graph.db is unchanged.
"""
import hashlib
import http.client
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-graph-tools-test.json"
# Fix pass 6: per-run temp folder, loopback test port and log write (no collision between runs)
TEST_DIR = bp.TEMP / f"_phase9_graph_tools_test_{os.getpid()}"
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


def db_state(db_path):
    return {suffix: sha(Path(str(db_path) + suffix)) for suffix in ("", "-wal", "-shm")}


def request(method, path, body=None, origin="http://127.0.0.1:8089", ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    headers = {"Host": f"127.0.0.1:{PORT}"}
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


def main():
    global PORT
    PORT = sg.test_port_base(os.getpid(), (0, 2, 4, 6)) + 2
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    (TEST_DIR / "graph").mkdir(parents=True, exist_ok=True)
    live_db = bp.GRAPH / "graph.db"
    live_hash = db_state(live_db)
    res["live_graph_db_hashes"] = live_hash
    test_db = TEST_DIR / "graph" / "graph.db"
    if live_db.exists():
        # immutable=1 keeps the read-only backup from creating -wal/-shm sidecars on the live DB
        src = sqlite3.connect(f"file:{live_db.as_posix()}?mode=ro&immutable=1", uri=True)
        dst = sqlite3.connect(str(test_db))
        src.backup(dst)
        dst.close()
        src.close()
    cfg = json.loads((bp.CONFIG / "graph.json").read_text(encoding="utf-8"))
    cfg["service"]["database"] = f"{TEST_REL}/graph/graph.db"
    cfg["service"]["data_dir"] = f"{TEST_REL}/graph"
    cfg["service"]["log_file"] = f"{TEST_REL}/graph/service.log"
    cfg["service"]["request_log"] = f"{TEST_REL}/graph/requests.jsonl"
    cfg_path = TEST_DIR / "graph.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    logf = open(TEST_DIR / "graph.stdout.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-B", str(bp.ROOT / "scripts/graph_service.py"),
                             "--config", str(cfg_path), "--port", str(PORT)],
                            cwd=str(bp.ROOT), stdout=logf, stderr=subprocess.STDOUT)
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
                raise RuntimeError("graph service exited early")
            time.sleep(0.15)
        else:
            raise RuntimeError("graph service health timeout")

        st, tools = request("GET", "/tools", origin=None)
        names = [t.get("function", {}).get("name") for t in tools.get("tools", [])] if isinstance(tools, dict) else []
        checks["tools_list_has_update_delete"] = all(n in names for n in (
            "graph_update_note", "graph_update_link", "graph_delete_note", "graph_delete_link"))

        # Fix pass 6: hops and k reject booleans and other non-integers (HTTP 400)
        st, _ = request("POST", "/tools/graph_search", {"query": "Test", "hops": True})
        checks["search_rejects_bool_hops_400"] = st == 400
        st, _ = request("POST", "/tools/graph_search", {"query": "Test", "k": True})
        checks["search_rejects_bool_k_400"] = st == 400
        st, _ = request("POST", "/tools/graph_search", {"query": "Test", "hops": "2"})
        checks["search_rejects_string_hops_400"] = st == 400
        st, _ = request("POST", "/tools/graph_search", {"query": "Test", "k": 2.5})
        checks["search_rejects_float_k_400"] = st == 400

        st, r = request("POST", "/tools/graph_add_note", {"title": "Test Note A", "text": "Original text A.", "tags": ["t1"]})
        note_a = r.get("id") if isinstance(r, dict) else None
        checks["add_note_a"] = st == 200 and bool(note_a) and r.get("ok") is True
        st, r = request("POST", "/tools/graph_add_note", {"title": "Test Note B", "text": "Original text B."})
        note_b = r.get("id") if isinstance(r, dict) else None
        checks["add_note_b"] = st == 200 and bool(note_b)
        st, r = request("POST", "/tools/graph_add_link", {"source": note_a, "target": note_b, "relation": "knows"})
        link_id = (r.get("edge") or {}).get("id") if isinstance(r, dict) else None
        checks["add_link"] = st == 200 and bool(link_id)

        st, r = request("POST", "/tools/graph_update_note", {"id": note_a, "title": "Test Note A2", "text": "Edited text A."})
        checks["update_note"] = st == 200 and r.get("ok") and r.get("title") == "Test Note A2" and r.get("text") == "Edited text A."
        st, r = request("POST", "/tools/graph_get", {"id": note_a})
        got = r.get("note") or r.get("result") or r if isinstance(r, dict) else {}
        checks["update_note_readback"] = st == 200 and "Edited text A." in json.dumps(r)

        st, r = request("POST", "/tools/graph_update_link", {"id": link_id, "relation": "works_with"})
        checks["update_link"] = st == 200 and r.get("ok") and (r.get("edge") or {}).get("relation") == "works_with"

        st, r = request("POST", "/tools/graph_update_note", {"id": "missing-note-id", "text": "x"})
        checks["update_missing_note_404"] = st == 404
        st, r = request("POST", "/tools/graph_update_link", {"id": 999999, "relation": "x"})
        checks["update_missing_link_404"] = st == 404

        st, r = request("POST", "/tools/graph_delete_link", {"id": link_id})
        checks["delete_link"] = st == 200 and r.get("ok") and r.get("deleted") is True
        st, r = request("POST", "/tools/graph_delete_link", {"id": link_id})
        checks["delete_link_again_404"] = st == 404

        st, r = request("POST", "/tools/graph_add_link", {"source": note_a, "target": note_b, "relation": "knows"})
        link2 = (r.get("edge") or {}).get("id") if isinstance(r, dict) else None
        st, r = request("POST", "/tools/graph_delete_note", {"id": note_a})
        checks["delete_note"] = st == 200 and r.get("ok") and r.get("deleted") is True and r.get("links_removed", 0) >= 1
        st, r = request("POST", "/tools/graph_update_note", {"id": note_a, "text": "after delete"})
        checks["delete_note_gone_404"] = st == 404
        conn = sqlite3.connect(str(test_db))
        row = conn.execute("SELECT COUNT(*) FROM notes WHERE id=?", (note_a,)).fetchone()
        conn.close()
        checks["delete_note_row_gone"] = row[0] == 0
        st, r = request("POST", "/tools/graph_delete_link", {"id": link2})
        checks["link_removed_with_note"] = st == 404
        checks["live_graph_db_unchanged"] = db_state(live_db) == live_hash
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
    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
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
