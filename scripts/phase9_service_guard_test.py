#!/usr/bin/env python3
"""No-model test: shared Host/Origin/Content-Type guard on memory, J-Space and graph.

Starts the three small services on temporary ports with temporary data/config
copies under tmp/ and checks 403/415 responses. No model is loaded. The live
memory.db and graph.db are only read (hash check at start and end).
"""
import hashlib
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import http.client
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-service-guard-test.json"
# Fix pass 6: per-run temp folder, per-run test ports (no collision between two suite runs)
TEST_DIR = bp.TEMP / f"_phase9_guard_test_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()
# Fix pass 7: step the port base until the ports are free (a busy port cannot
# cause a false FAIL). Fix pass 9: the base is picked at the start of main(),
# so a SystemExit from test_port_base still runs through run_guarded and keeps
# a .fail copy and a traceback.
PORT_BASE = None
MEM_PORT = None
GRAPH_PORT = None
JSPACE_PORT = None
JSPACE_BUSY_PORT = None


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def sha(path):
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db_state(db_path):
    """Hash the database file plus -wal and -shm so a write cannot hide in the side files."""
    return {suffix: sha(Path(str(db_path) + suffix)) for suffix in ("", "-wal", "-shm")}


def request(port, method, path, body=None, host=None, origin=None, ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {"Host": host or f"127.0.0.1:{port}"}
    if origin is not None:
        headers["Origin"] = origin
    if body is not None:
        headers["Content-Type"] = ctype
    data = body if isinstance(body, (bytes, str)) else json.dumps(body)
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return resp.status, parsed


def start(script, cfg, port, wait_port):
    logf = open(TEST_DIR / f"{script.stem}.stdout.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-B", str(bp.ROOT / "scripts" / script.name),
                             "--config", str(cfg), "--port", str(port)],
                            cwd=str(bp.ROOT), stdout=logf, stderr=subprocess.STDOUT)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 25:
        try:
            st, _ = request(wait_port, "GET", "/health")
            if st == 200:
                return proc, logf
        except Exception:
            pass
        if proc.poll() is not None:
            break
        time.sleep(0.15)
    raise RuntimeError(f"{script.name} did not start; log: {logf.name}")


def stop(proc, logf, port):
    try:
        request(port, "POST", "/admin/shutdown", {})
    except Exception:
        pass
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    try:
        logf.close()
    except Exception:
        pass


def request_chunked(port, path, chunks, origin=None, ctype="application/json"):
    """POST a chunked body (no Content-Length) and return (status, text)."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        conn.putrequest("POST", path, skip_host=True, skip_accept_encoding=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        if origin is not None:
            conn.putheader("Origin", origin)
        if ctype is not None:
            conn.putheader("Content-Type", ctype)
        conn.putheader("Transfer-Encoding", "chunked")
        conn.endheaders()
        for chunk in chunks:
            conn.send(f"{len(chunk):X}\r\n".encode("ascii") + chunk + b"\r\n")
        conn.send(b"0\r\n\r\n")
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        return resp.status, raw
    finally:
        conn.close()


def jspace_atomic_unit_checks(checks):
    """Fix pass 9: J-Space prune is all or nothing (locked, vanished, failed save)."""
    import jspace_service as js
    base = TEST_DIR / "jspace_unit"
    base.mkdir(parents=True, exist_ok=True)
    template = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))

    def make_store(name, file_count, cap, idle=0.0):
        data = base / name
        data.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(json.dumps(template))
        cfg["service"]["port"] = 8097
        cfg["service"]["data_dir"] = data.relative_to(bp.ROOT).as_posix()
        cfg["service"]["max_workspaces"] = cap
        cfg["service"]["workspace_idle_seconds"] = idle
        cfg_path = base / f"{name}.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        for i in range(file_count):
            ws = f"ws-20200101-00000{i}-old{i}"
            (data / f"{ws}.json").write_text(json.dumps({
                "workspace": ws, "task": f"old {i}",
                "created": "2020-01-01T00:00:00", "updated": "2020-01-01T00:00:00",
                "steps": []}), encoding="utf-8")
        store = js.JSpaceStore(cfg_path, log_file=str(data / "service.log"))
        return store, data

    def leftover(data):
        trash = data / ".trash"
        return sorted(p.name for p in trash.glob("*.json")) if trash.exists() else []

    # 1. Locked second victim: the first victim is moved, the second is locked, so
    # the first must come back and the reply is 409 with nothing pruned.
    store, data = make_store("locked", 2, 1)
    before = {p.name: p.read_bytes() for p in data.glob("*.json")}
    victims = store._sorted_workspaces()
    handle = open(victims[-1], "rb")
    busy = None
    try:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                store.open_workspace({"task": "unit locked"})
        except js.WorkspaceCapBusy as e:
            busy = e
    finally:
        handle.close()
    after = {p.name: p.read_bytes() for p in data.glob("*.json")}
    checks["jspace_prune_locked_file_409"] = bool(
        busy is not None and "nothing was pruned" in str(busy).lower())
    checks["jspace_prune_locked_file_restores_all"] = bool(
        after == before and not leftover(data) and store.pruned_total == 0)

    # 2. Oldest planned file vanishes after the listing: no spurious 409 (idle
    # grace 300 s would turn a 0.0 age into a 409); the other victim is pruned.
    store, data = make_store("vanished", 2, 1, idle=300.0)
    listed = store._sorted_workspaces()
    first_stem, second_stem = listed[0].stem, listed[1].stem
    real_sorted = store._sorted_workspaces
    state = {"done": False}

    def sorted_then_vanish():
        files = real_sorted()
        if not state["done"]:
            state["done"] = True
            files[0].unlink()
        return files

    store._sorted_workspaces = sorted_then_vanish
    opened, open_err = None, None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            opened = store.open_workspace({"task": "unit vanished"})
    except Exception as e:
        open_err = e
    checks["jspace_prune_vanished_file_no_409"] = bool(
        open_err is None and isinstance(opened, dict) and opened.get("ok") is True
        and opened.get("pruned_workspaces") == [second_stem]
        and (data / f"{opened.get('workspace')}.json").exists()
        and not (data / f"{first_stem}.json").exists()
        and not leftover(data))

    # 3. Failed save after the victims moved: every victim is restored.
    store, data = make_store("failsave", 2, 1)
    before = {p.name: p.read_bytes() for p in data.glob("*.json")}

    def boom(rec, path):
        raise OSError("deliberate save failure")

    store._save = boom
    save_err = None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            store.open_workspace({"task": "unit failed save"})
    except OSError as e:
        save_err = e
    after = {p.name: p.read_bytes() for p in data.glob("*.json")}
    checks["jspace_prune_failed_save_restores"] = bool(
        save_err is not None and "deliberate save failure" in str(save_err)
        and after == before and not leftover(data) and store.pruned_total == 0)


def guarded_unit_checks(checks):
    """Fix pass 9: run_guarded covers SystemExit, locked targets, plain text and unique names."""
    out_dir = TEST_DIR / "guarded_unit"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = sg.check_failure_summary({"checks": {"alpha": False, "beta": True}})
    checks["guard_failure_summary_label"] = bool(
        summary.startswith("Check failure summary (no Python exception was raised):")
        and "alpha: FAILED" in summary and 'File "' not in summary
        and sg.fail_traceback({"checks": {"alpha": False}}) == summary)

    # SystemExit from test_port_base through run_guarded: .json and .txt outputs
    # both keep a .fail copy; the .json copy has exit_code and a real traceback.
    log_json = out_dir / "systemexit.json"
    log_txt = out_dir / "systemexit.txt"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = sg.run_guarded(
            lambda: sg.test_port_base(os.getpid(), (0, 2, 4, 6), start=65000),
            [log_txt, log_json])
    printed = buf.getvalue()
    json_copies = sorted(out_dir.glob("systemexit.fail-*.json"))
    txt_copies = sorted(out_dir.glob("systemexit.fail-*.txt"))
    data = json.loads(json_copies[-1].read_text(encoding="utf-8")) if json_copies else {}
    txt = txt_copies[-1].read_text(encoding="utf-8") if txt_copies else ""
    main_log = json.loads(log_json.read_text(encoding="utf-8")) if log_json.exists() else {}
    checks["run_guarded_system_exit_fail_copy"] = bool(
        rc == 1 and len(json_copies) == 1 and len(txt_copies) == 1
        and data.get("pass") is False and data.get("exit_code") == 1
        and str(data.get("error", "")).startswith("SystemExit: [FAIL] no free test port base")
        and "SystemExit" in str(data.get("traceback", ""))
        and main_log.get("exit_code") == 1
        and printed.count("FAILED_RUN_LOG:") == 2 and "EXIT_CODE: 1" in printed)
    checks["run_guarded_txt_is_plain_text"] = bool(
        txt.startswith("started:") and "RESULT: FAIL" in txt
        and "ERROR: SystemExit:" in txt and not txt.lstrip().startswith("{"))

    # Two failed writes in the same process and second keep two distinct copies.
    uniq = out_dir / "unique.json"
    c1 = sg.write_log(uniq, "first failure", failed=True)
    c2 = sg.write_log(uniq, "second failure", failed=True)
    checks["write_log_fail_copy_names_unique"] = bool(
        c1 is not None and c2 is not None and c1 != c2
        and Path(c1).exists() and Path(c2).exists()
        and Path(c1).read_text(encoding="utf-8") == "first failure"
        and Path(c2).read_text(encoding="utf-8") == "second failure")

    # Persistent locked target: write_log returns the pre-written .fail copy and
    # run_guarded still writes the other output path and returns 1.
    locked = out_dir / "locked.json"
    locked.write_text('{"old": true}', encoding="utf-8")

    def locked_raiser():
        raise RuntimeError("deliberate locked-target failure")

    handle = open(locked, "rb")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc_locked = sg.run_guarded(locked_raiser, [out_dir / "locked.txt", locked])
    finally:
        handle.close()
    locked_copies = sorted(out_dir.glob("locked.fail-*.json"))
    locked_txt = sorted(out_dir.glob("locked.fail-*.txt"))
    ldata = json.loads(locked_copies[-1].read_text(encoding="utf-8")) if locked_copies else {}
    checks["run_guarded_locked_target_keeps_fail_copy"] = bool(
        rc_locked == 1 and len(locked_copies) == 1 and len(locked_txt) == 1
        and ldata.get("pass") is False
        and "deliberate locked-target failure" in str(ldata.get("error", ""))
        and "Traceback (most recent call last)" in str(ldata.get("traceback", ""))
        and locked.read_text(encoding="utf-8") == '{"old": true}'
        and "FAILED_RUN_LOG_ERROR:" not in buf.getvalue()
        and buf.getvalue().count("FAILED_RUN_LOG:") == 2)


def main():
    global PORT_BASE, MEM_PORT, GRAPH_PORT, JSPACE_PORT, JSPACE_BUSY_PORT
    PORT_BASE = sg.test_port_base(os.getpid(), (0, 2, 4, 6))
    MEM_PORT = PORT_BASE
    GRAPH_PORT = PORT_BASE + 2
    JSPACE_PORT = PORT_BASE + 4
    JSPACE_BUSY_PORT = PORT_BASE + 6
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    atexit.register(shutil.rmtree, TEST_DIR, ignore_errors=True)
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    live_mem = db_state(bp.MEMORY / "memory.db")
    live_graph = db_state(bp.GRAPH / "graph.db")
    res["live_memory_db_hashes"] = live_mem
    res["live_graph_db_hashes"] = live_graph

    # Fix pass 9: atomic J-Space prune and guarded-runner checks (in-process, no service).
    jspace_atomic_unit_checks(checks)
    guarded_unit_checks(checks)

    # shared helper unit checks
    checks["guard_host_ok"] = sg.host_allowed("127.0.0.1:8084", 8084) and sg.host_allowed("localhost:8084", 8084)
    checks["guard_host_bad"] = not sg.host_allowed("evil.example:8084", 8084) and not sg.host_allowed("192.168.1.5:8084", 8084)
    checks["guard_origin_website_only"] = (
        sg.origin_allowed("http://127.0.0.1:8089", 8084, allowed_ports=(8089,))
        and sg.origin_allowed("http://localhost:8089", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("http://127.0.0.1:8084", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("http://evil.example:8089", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("null", 8084, allowed_ports=(8089,))
        and sg.origin_allowed(None, 8084, allowed_ports=(8089,)))
    checks["guard_json_ct"] = sg.content_type_is_json("application/json") and sg.content_type_is_json("Application/JSON; charset=utf-8") and not sg.content_type_is_json("text/plain") and not sg.content_type_is_json(None)

    # temp configs
    mem_cfg = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
    mem_cfg["service"]["database"] = f"{TEST_REL}/memory/memory.db"
    mem_cfg["service"]["data_dir"] = f"{TEST_REL}/memory"
    # Fix pass 7: temp memory logs so test services never append to the live logs.
    mem_cfg["service"]["log_file"] = f"{TEST_REL}/memory/service.log"
    mem_cfg["service"]["request_log"] = f"{TEST_REL}/memory/requests.jsonl"
    mem_cfg_path = TEST_DIR / "memory.json"
    mem_cfg_path.write_text(json.dumps(mem_cfg, indent=2), encoding="utf-8")

    graph_cfg = json.loads((bp.CONFIG / "graph.json").read_text(encoding="utf-8"))
    graph_cfg["service"]["database"] = f"{TEST_REL}/graph/graph.db"
    graph_cfg["service"]["data_dir"] = f"{TEST_REL}/graph"
    graph_cfg["service"]["log_file"] = f"{TEST_REL}/graph/service.log"
    graph_cfg["service"]["request_log"] = f"{TEST_REL}/graph/requests.jsonl"
    graph_cfg_path = TEST_DIR / "graph.json"
    graph_cfg_path.write_text(json.dumps(graph_cfg, indent=2), encoding="utf-8")

    jspace_cfg = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))
    jspace_cfg["service"]["data_dir"] = f"{TEST_REL}/jspace"
    jspace_cfg["service"]["log_file"] = f"{TEST_REL}/jspace/service.log"
    jspace_cfg["service"]["request_log"] = f"{TEST_REL}/jspace/requests.jsonl"
    jspace_cfg["service"]["max_workspaces"] = 2  # small cap so the prune path is proven
    jspace_cfg["service"]["workspace_idle_seconds"] = 0  # no grace in the prune-path service
    jspace_cfg_path = TEST_DIR / "jspace.json"
    jspace_cfg_path.write_text(json.dumps(jspace_cfg, indent=2), encoding="utf-8")

    # Fix pass 7: a second J-Space service with a real grace time proves that a
    # fresh (in-use) workspace is not pruned and the new caller gets HTTP 409.
    jspace_busy_cfg = json.loads(json.dumps(jspace_cfg))
    jspace_busy_cfg["service"]["data_dir"] = f"{TEST_REL}/jspace_busy"
    jspace_busy_cfg["service"]["log_file"] = f"{TEST_REL}/jspace_busy/service.log"
    jspace_busy_cfg["service"]["request_log"] = f"{TEST_REL}/jspace_busy/requests.jsonl"
    jspace_busy_cfg["service"]["max_workspaces"] = 1
    jspace_busy_cfg["service"]["workspace_idle_seconds"] = 300
    jspace_busy_cfg_path = TEST_DIR / "jspace_busy.json"
    jspace_busy_cfg_path.write_text(json.dumps(jspace_busy_cfg, indent=2), encoding="utf-8")

    procs = []
    try:
        g_proc, g_log = start(bp.ROOT / "scripts/graph_service.py", graph_cfg_path, GRAPH_PORT, GRAPH_PORT)
        procs.append((g_proc, g_log, GRAPH_PORT))
        m_proc, m_log = start(bp.ROOT / "scripts/memory_service.py", mem_cfg_path, MEM_PORT, MEM_PORT)
        procs.append((m_proc, m_log, MEM_PORT))
        j_proc, j_log = start(bp.ROOT / "scripts/jspace_service.py", jspace_cfg_path, JSPACE_PORT, JSPACE_PORT)
        procs.append((j_proc, j_log, JSPACE_PORT))
        b_proc, b_log = start(bp.ROOT / "scripts/jspace_service.py", jspace_busy_cfg_path,
                              JSPACE_BUSY_PORT, JSPACE_BUSY_PORT)
        procs.append((b_proc, b_log, JSPACE_BUSY_PORT))

        cases = {
            "graph": (GRAPH_PORT, "/tools/graph_search", {"query": "x"}, graph_cfg["service"]["name"]),
            "memory": (MEM_PORT, "/admin/unload", {}, mem_cfg["service"]["name"]),
            "jspace": (JSPACE_PORT, "/tools/jspace_list", {}, jspace_cfg["service"]["name"]),
        }
        for name, (port, path, body, svc_name) in cases.items():
            st, _ = request(port, "POST", path, body, host=f"evil.example:{port}")
            checks[f"{name}_bad_host_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://evil.example")
            checks[f"{name}_bad_origin_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin=f"http://127.0.0.1:{port}")
            checks[f"{name}_own_origin_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://evil.example", ctype="text/plain")
            checks[f"{name}_bad_origin_text_plain_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://127.0.0.1:8089", ctype="text/plain")
            checks[f"{name}_text_plain_415"] = st == 415
            st, _ = request(port, "GET", "/health", host=f"evil.example:{port}")
            checks[f"{name}_get_bad_host_403"] = st == 403
            st, _ = request(port, "GET", "/health", origin="http://evil.example")
            checks[f"{name}_get_bad_origin_403"] = st == 403
            st, _ = request(port, "GET", "/health", origin=f"http://127.0.0.1:{port}")
            checks[f"{name}_get_own_origin_403"] = st == 403
            st, hbody = request(port, "GET", "/health", origin="http://127.0.0.1:8089")
            checks[f"{name}_get_website_origin_ok"] = (
                st == 200 and isinstance(hbody, dict) and hbody.get("status") == "ok"
                and hbody.get("service") == svc_name and hbody.get("port") == port)
            st, pbody = request(port, "POST", path, body, origin="http://127.0.0.1:8089", ctype="application/json")
            checks[f"{name}_website_origin_ok"] = (
                st == 200 and isinstance(pbody, dict) and pbody.get("ok") is True)
        # Fix pass 6: J-Space contract checks (long step text refused; oldest workspace pruned at cap)
        ws_origin = "http://127.0.0.1:8089"
        st, opened = request(JSPACE_PORT, "POST", "/tools/jspace_open", {"task": "guard long step"}, origin=ws_origin)
        ws_long = opened.get("workspace") if isinstance(opened, dict) else None
        st, body = request(JSPACE_PORT, "POST", "/tools/jspace_write_step",
                           {"workspace": ws_long, "text": "a" * 8001}, origin=ws_origin)
        checks["jspace_write_step_long_text_400"] = (
            st == 400 and isinstance(body, dict) and "too long" in str(body.get("error", "")))
        st, body = request(JSPACE_PORT, "POST", "/tools/jspace_write_step",
                           {"workspace": ws_long, "text": "b" * 8000}, origin=ws_origin)
        checks["jspace_write_step_max_text_ok"] = (
            st == 200 and isinstance(body, dict) and len((body.get("step") or {}).get("text", "")) == 8000)
        ids = [ws_long]
        pruned_last = []
        for i in range(2):
            st, opened = request(JSPACE_PORT, "POST", "/tools/jspace_open",
                                 {"task": f"guard prune {i}"}, origin=ws_origin)
            if st == 200 and isinstance(opened, dict):
                ids.append(opened.get("workspace"))
                pruned_last = opened.get("pruned_workspaces") or []
        st, lst = request(JSPACE_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        names = [w.get("workspace") for w in (lst.get("workspaces") or [])] if isinstance(lst, dict) else []
        checks["jspace_prune_keeps_limit"] = bool(
            isinstance(lst, dict) and lst.get("count") == 2 and len(ids) == 3
            and all(isinstance(x, str) for x in ids) and len(set(ids)) == 3
            and ids[-1] in names and sum(1 for x in ids if x in names) == 2)
        checks["jspace_prune_reported"] = bool(
            len(pruned_last) == 1 and pruned_last[0] in ids[:-1] and pruned_last[0] not in names)
        # Fix pass 7: a requested label that existed before the call and was pruned
        # in this call is reported honestly and never reused for the new workspace.
        p0 = ids[-2]
        st, req_pruned = request(JSPACE_PORT, "POST", "/tools/jspace_open",
                                 {"task": "guard requested prune", "workspace": p0}, origin=ws_origin)
        st_list, lst2 = request(JSPACE_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        names2 = [w.get("workspace") for w in (lst2.get("workspaces") or [])] if isinstance(lst2, dict) else []
        checks["jspace_requested_existed_before_prune"] = bool(
            st == 200 and isinstance(req_pruned, dict)
            and req_pruned.get("requested_workspace_existed") is True
            and req_pruned.get("requested_workspace_pruned") is True
            and p0 in (req_pruned.get("pruned_workspaces") or []))
        checks["jspace_requested_pruned_not_reused"] = bool(
            st == 200 and isinstance(req_pruned, dict)
            and req_pruned.get("workspace") != p0 and req_pruned.get("workspace") not in names
            and p0 not in names2 and req_pruned.get("workspace") in names2)
        # Fix pass 7: fresh workspace is still in use -> 409 and nothing is deleted.
        st, b1 = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                         {"task": "guard busy first"}, origin=ws_origin)
        busy_ws = b1.get("workspace") if isinstance(b1, dict) else None
        st, b2 = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                         {"task": "guard busy second"}, origin=ws_origin)
        checks["jspace_prune_refuses_active_409"] = bool(
            st == 409 and isinstance(b2, dict)
            and "still in use" in str(b2.get("error", "")).lower() and busy_ws)
        st, bl = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        busy_names = [w.get("workspace") for w in (bl.get("workspaces") or [])] if isinstance(bl, dict) else []
        checks["jspace_prune_refusal_keeps_workspace"] = bool(
            st == 200 and isinstance(bl, dict) and bl.get("count") == 1 and busy_ws in busy_names)
        # Fix pass 8: when the folder is already over the cap, a fresh workspace in
        # the prune set must stop the whole prune (all or nothing, no half state).
        idle_ws = "ws-20200101-000000-idle"
        busy_dir = TEST_DIR / "jspace_busy"
        (busy_dir / f"{idle_ws}.json").write_text(json.dumps({
            "workspace": idle_ws, "task": "guard over-cap idle", "created": "2020-01-01T00:00:00",
            "updated": "2020-01-01T00:00:00", "steps": []}), encoding="utf-8")
        st, over = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                           {"task": "guard over-cap third"}, origin=ws_origin)
        files_after = sorted(p.name for p in busy_dir.glob("*.json"))
        checks["jspace_overcap_refusal_deletes_nothing"] = bool(
            st == 409 and isinstance(over, dict) and "still in use" in str(over.get("error", "")).lower()
            and f"{idle_ws}.json" in files_after and f"{busy_ws}.json" in files_after
            and len(files_after) == 2)
        # Fix pass 9: a rejected POST with a body over 64 KB or chunked, and a 413
        # body over the 2,000,000 byte cap, are drained up to 1 MB and the
        # connection closes cleanly, so the client reads the 403/413 reply.
        try:
            st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", "x" * 70_000,
                            origin="http://evil.example")
            checks["drain_reject_70kb_no_abort"] = st == 403
            st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", "x" * 1_048_576,
                            origin="http://evil.example")
            checks["drain_reject_1mb_no_abort"] = st == 403
            chunks = [b"x" * 16384 for _ in range(70)]  # ~1.12 MB, over the cap
            st, _raw = request_chunked(JSPACE_PORT, "/tools/jspace_list", chunks,
                                       origin="http://evil.example")
            checks["drain_reject_chunked_no_abort"] = st == 403
            big_json = json.dumps({"x": "a" * 2_100_000})
            st, parsed = request(JSPACE_PORT, "POST", "/tools/jspace_open", big_json, origin=ws_origin)
            checks["drain_reject_over_2mb_413_no_abort"] = bool(
                st == 413 and isinstance(parsed, dict)
                and "too large" in str(parsed.get("error", "")).lower())
        except Exception as e:
            checks["drain_probe_error"] = f"{type(e).__name__}: {e}"
        # Fix pass 7: rejected POST with an 8 KB unread body must not abort the
        # connection; the service drains the body before the 403/415 reply.
        big_body = "x" * 8192
        stress_ok = True
        stress_errors = []
        stress_cases = [(JSPACE_PORT, "/tools/jspace_list", {})
                        for _ in range(100)]
        stress_cases += [(GRAPH_PORT, "/tools/graph_search", {"query": "x"})
                         for _ in range(100)]
        stress_cases += [(MEM_PORT, "/admin/unload", {}) for _ in range(100)]
        for port, path, _body in stress_cases:
            try:
                st, _ = request(port, "POST", path, big_body, origin="http://evil.example")
                if st != 403:
                    stress_ok = False
                    stress_errors.append(f"{port} {path}: status {st}")
            except Exception as e:
                stress_ok = False
                stress_errors.append(f"{port} {path}: {type(e).__name__}: {e}")
                break
        if stress_ok:
            for _ in range(100):
                try:
                    st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", big_body,
                                    origin=ws_origin, ctype="text/plain")
                    if st != 415:
                        stress_ok = False
                        stress_errors.append(f"jspace text/plain: status {st}")
                except Exception as e:
                    stress_ok = False
                    stress_errors.append(f"jspace text/plain: {type(e).__name__}: {e}")
                    break
        res["reject_stress"] = {"requests": 400, "ok": stress_ok, "errors": stress_errors[:5]}
        checks["reject_post_large_body_no_abort"] = stress_ok
        # live models/db untouched by guard probes
        checks["live_memory_db_unchanged"] = db_state(bp.MEMORY / "memory.db") == live_mem
        checks["live_graph_db_unchanged"] = db_state(bp.GRAPH / "graph.db") == live_graph
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    finally:
        for proc, logf, port in procs:
            stop(proc, logf, port)

    # memory service must refuse a non-loopback bind and a path outside the root
    bad_host = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(mem_cfg_path), "--host", "0.0.0.0"],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    checks["memory_host_0000_refused"] = bad_host.returncode != 0 and "127.0.0.1" in (bad_host.stdout + bad_host.stderr)
    bad_cfg = json.loads(mem_cfg_path.read_text(encoding="utf-8"))
    bad_cfg["service"]["database"] = "C:/outside_root/memory.db"
    bad_cfg_path = TEST_DIR / "memory_badpath.json"
    bad_cfg_path.write_text(json.dumps(bad_cfg), encoding="utf-8")
    bad_path = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(bad_cfg_path)],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    checks["memory_outside_path_refused"] = bad_path.returncode != 0 and "inside the install root" in (bad_path.stdout + bad_path.stderr)

    # a foreign listener on the service port must make the service start fail loudly
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    busy_port = sock.getsockname()[1]
    try:
        busy = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(mem_cfg_path), "--port", str(busy_port)],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    finally:
        sock.close()
    checks["memory_port_conflict_refused"] = (
        busy.returncode != 0 and "already in use" in (busy.stdout + busy.stderr))
    shutil.rmtree(TEST_DIR, ignore_errors=True)

    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    if not res["pass"] and not res.get("traceback"):
        res["failure_summary"] = sg.check_failure_summary(res)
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
