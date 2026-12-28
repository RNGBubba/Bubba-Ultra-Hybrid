#!/usr/bin/env python3
"""No-model test: stop_bubba ownership checks with a foreign listener.

Starts a small temporary Python HTTP server on a free loopback port and checks
that stop_bubba.py refuses to send /admin/shutdown or kill it when there is no
recorded PID, when the recorded image or script is wrong, and when a memory
child state entry points at a non-llama-server process. Only the matching
recorded entry is allowed to receive the shutdown POST.

No model is loaded. No real stack port is touched. Log:
logs/phase9-stop-ownership-test.json.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import stop_bubba as sb  # noqa: E402
import service_guard as sg  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-stop-ownership-test.json"
# Fix pass 6: per-run temp folder and log write (no collision between two suite runs)
TEST_DIR = bp.TEMP / f"_phase9_stop_ownership_test_{os.getpid()}"


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def free_port():
    """One free loopback test port; see sg.test_port_base for the shared window rule."""
    return sg.pick_free_port(os.getpid())


def healthy(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.0) as r:
            return r.status == 200
    except Exception:
        return False


def marker_lines(path):
    try:
        return len([x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()])
    except Exception:
        return 0


def wait_marker(path, expected, timeout=10.0):
    """Poll the marker up to timeout seconds (the helper writes before its 200 reply).

    Fix pass 12: the marker wait is zero on the success path, so this poll is only
    a cheap safety net. The real fix is in the helper deadlines: round-12 load
    measured a worst case of 1.23 s for process_info under an 18-process two-copy
    run; process_info now allows 45 s with one retry (about 73x margin), port_owner
    30 s with one retry (about 400x margin against the round-12 0.137 s worst case)
    and the shutdown POST 20 s (about 700x margin against 0.028 s). Fix pass 13:
    the default wait rises from 3 s to 10 s; one two-copy round still missed the
    marker count under 18-process load at 3 s.
    """
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        if marker_lines(path) >= expected:
            return True
        time.sleep(0.05)
    return marker_lines(path) >= expected


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    try:
        _run_checks(res, checks)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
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


def _run_checks(res, checks):
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    port = free_port()
    marker = TEST_DIR / "shutdown-requests.txt"
    helper = TEST_DIR / "foreign_server.py"
    helper.write_text(
        "import json, sys\n"
        "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
        "port = int(sys.argv[1]); marker = sys.argv[2]\n"
        "class H(BaseHTTPRequestHandler):\n"
        "    def _send(self, code, obj):\n"
        "        body = json.dumps(obj).encode('utf-8')\n"
        "        self.send_response(code)\n"
        "        self.send_header('Content-Type', 'application/json')\n"
        "        self.send_header('Content-Length', str(len(body)))\n"
        "        self.end_headers()\n"
        "        self.wfile.write(body)\n"
        "    def do_GET(self):\n"
        "        self._send(200 if self.path == '/health' else 404, {'status': 'ok'} if self.path == '/health' else {'ok': False})\n"
        "    def do_POST(self):\n"
        "        if self.path == '/admin/shutdown':\n            _body_len = int(self.headers.get('Content-Length') or 0)\n            if _body_len > 0:\n                self.rfile.read(_body_len)\n"
        "            with open(marker, 'a', encoding='utf-8') as f:\n"
        "                f.write('shutdown\\n')\n"
        "            self._send(200, {'ok': True, 'shutting_down': True})\n"
        "        else:\n"
        "            self._send(404, {'ok': False})\n"
        "    def log_message(self, *args):\n"
        "        pass\n"
        "HTTPServer(('127.0.0.1', port), H).serve_forever()\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen([sys.executable, "-B", str(helper), str(port), str(marker)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    old_children_file = sb.CHILDREN_FILE
    old_pid_file = sb.PID_FILE
    try:
        t0 = time.perf_counter()
        while not healthy(port) and time.perf_counter() - t0 < 10 and proc.poll() is None:
            time.sleep(0.1)
        if not healthy(port):
            raise RuntimeError("temporary foreign server did not start")
        checks["foreign_server_started"] = proc.poll() is None and healthy(port)
        checks["port_owner_is_foreign_pid"] = sb.port_owner(port) == proc.pid

        status = sb.request_service_shutdown("foreign", port, {})
        checks["foreign_no_recorded_pid_refused_no_post"] = (
            status is None and marker_lines(marker) == 0 and proc.poll() is None and healthy(port))

        bad_image = {"pid": proc.pid, "port": port, "image": str(TEST_DIR / "not_owned_server.exe"),
                     "script": str(helper.resolve())}
        status = sb.request_service_shutdown("foreign", port, bad_image)
        checks["foreign_wrong_image_refused_no_post"] = (
            status is None and marker_lines(marker) == 0 and proc.poll() is None and healthy(port))

        bad_script = {"pid": proc.pid, "port": port, "image": sys.executable,
                      "script": str(TEST_DIR / "some_other_script.py")}
        status = sb.request_service_shutdown("foreign", port, bad_script)
        checks["foreign_wrong_script_refused_no_post"] = (
            status is None and marker_lines(marker) == 0 and proc.poll() is None and healthy(port))

        good = {"pid": proc.pid, "port": port, "image": sys.executable, "script": str(helper.resolve())}
        ok, why = sb.service_shutdown_allowed(good, port)
        checks["recorded_good_entry_allowed"] = ok is True and why == "ok"
        status = sb.request_service_shutdown("owned", port, good)
        checks["recorded_good_entry_posts_shutdown"] = (
            status == 200 and wait_marker(marker, 1) and proc.poll() is None and healthy(port))

        children_file = TEST_DIR / "children.json"
        children_file.write_text(json.dumps({
            str(proc.pid): {"pid": proc.pid, "key": "embed", "port": port,
                            "model": str(TEST_DIR / "not-a-llama-model.gguf")}}), encoding="utf-8")
        sb.CHILDREN_FILE = children_file
        sb.stop_memory_children()
        checks["memory_child_foreign_image_not_killed"] = (
            proc.poll() is None and healthy(port) and str(proc.pid) in json.loads(
                children_file.read_text(encoding="utf-8")))
        orig_pinfo = sb.process_info
        sb.process_info = lambda pid: {
            "pid": int(pid), "name": "llama-server.exe",
            "exe": str(TEST_DIR / "fake" / "llama-server.exe"),
            "cmd": "llama-server.exe --model " + str(TEST_DIR / "x.gguf")}
        try:
            children_file.write_text(json.dumps({
                str(proc.pid): {"pid": proc.pid, "key": "embed", "port": port,
                                "model": str(TEST_DIR / "x.gguf")}}), encoding="utf-8")
            sb.stop_memory_children(log=lambda *_a: None)
            checks["memory_child_wrong_image_path_not_killed"] = (
                proc.poll() is None and healthy(port) and str(proc.pid) in json.loads(
                    children_file.read_text(encoding="utf-8")))
        finally:
            sb.process_info = orig_pinfo

        # memory_service startup cleanup must refuse the same foreign listener too.
        import memory_service as mm
        stub = object.__new__(mm.MemoryManager)
        stub.models = {"embed": {"port": port}, "rerank": {"port": free_port()}}
        stub.children_file = TEST_DIR / "startup-children.json"
        stub.log = (stub_logs := []).append
        stub.children_file.write_text("{}", encoding="utf-8")
        stub._cleanup_stale_children()
        checks["memory_service_refuses_unrecorded_listener"] = (
            proc.poll() is None and healthy(port)
            and any("not a recorded child" in x for x in stub_logs))
        stub.children_file.write_text(json.dumps({
            str(proc.pid): {"pid": proc.pid, "port": port, "key": "embed"}}), encoding="utf-8")
        stub_logs.clear()
        stub._cleanup_stale_children()
        checks["memory_service_refuses_foreign_image"] = (
            proc.poll() is None and healthy(port)
            and any("not llama-server.exe" in x for x in stub_logs))
        # exact image path and a recorded model are required, even when the image name matches
        stub._process_image = lambda pid: "llama-server.exe"
        stub._process_command = lambda pid: (
            "llama-server.exe --model " + str(TEST_DIR / "x.gguf"),
            str(TEST_DIR / "fake" / "llama-server.exe"))
        stub.children_file.write_text(json.dumps({
            str(proc.pid): {"pid": proc.pid, "port": port, "key": "embed",
                            "model": str(TEST_DIR / "x.gguf")}}), encoding="utf-8")
        stub_logs.clear()
        stub._cleanup_stale_children()
        checks["memory_service_refuses_wrong_image_path"] = (
            proc.poll() is None and healthy(port)
            and any("image path is" in x for x in stub_logs))
        stub._process_command = lambda pid: (
            "llama-server.exe --model " + str(TEST_DIR / "x.gguf"),
            str(bp.TOOLS / "llama.cpp/b13435/llama-server.exe"))
        stub.children_file.write_text(json.dumps({
            str(proc.pid): {"pid": proc.pid, "port": port, "key": "embed"}}), encoding="utf-8")
        stub_logs.clear()
        stub._cleanup_stale_children()
        checks["memory_service_refuses_missing_model"] = (
            proc.poll() is None and healthy(port)
            and any("recorded model" in x for x in stub_logs))

        # Same image/script as the test process but this is not a recorded service entry.
        checks["missing_entry_still_refused_after_checks"] = (
            sb.request_service_shutdown("foreign", port, {}) is None and marker_lines(marker) == 1)

        # kill_all must stop only recorded PIDs: a foreign listener stays alive, no POST.
        import phase3_common as c
        empty_pids = TEST_DIR / "empty-pids.json"
        empty_pids.write_text("{}", encoding="utf-8")
        sb.PID_FILE = empty_pids
        c.kill_all()
        checks["kill_all_leaves_foreign_server_alive_no_post"] = (
            proc.poll() is None and healthy(port) and marker_lines(marker) == 1)

        stop_sources = [bp.ROOT / "scripts" / n for n in (
            "phase2_common.py", "phase3_common.py", "stop_bubba.py", "phase8_clean_stop.py",
            "phase9_clean_stop_part2a.py", "phase9_clean_stop_part2b.py",
            "phase9_clean_stop_mem_end.py", "phase9_clean_stop_jspace_fix.py",
            "phase9_clean_stop_part3.py")]
        bad_src = []
        for p in stop_sources:
            src = p.read_text(encoding="utf-8")
            if "/IM" in src or "Stop-Process -Id" in src or "CommandLine -match" in src:
                bad_src.append(p.name)
        checks["stop_code_has_no_image_name_kill"] = not bad_src
        p2_src = (bp.ROOT / "scripts" / "phase2_common.py").read_text(encoding="utf-8")
        checks["phase2_common_stop_uses_recorded_pids"] = (
            "stop_recorded_processes" in p2_src and "taskkill" not in p2_src)

        # corrupt PID file values must not crash stop_bubba
        corrupt_pids = TEST_DIR / "corrupt-pids.json"
        corrupt_pids.write_text(json.dumps({
            "website": "not-a-dict", "graph": [1, 2], "llama_swap": 5, "memory": None}),
            encoding="utf-8")
        empty_children = TEST_DIR / "empty-children.json"
        empty_children.write_text("{}", encoding="utf-8")
        sb.PID_FILE = corrupt_pids
        sb.CHILDREN_FILE = empty_children
        try:
            corrupt_summary = sb.stop_recorded_processes(log=lambda *_a: None)
            checks["corrupt_pid_file_values_refused"] = (
                isinstance(corrupt_summary, dict) and len(corrupt_summary.get("shutdown") or []) == 5
                and any(x.get("name") == "freedive" for x in corrupt_summary.get("shutdown") or []))
        except Exception:
            checks["corrupt_pid_file_values_refused"] = False

        # dead memory-child entries are pruned from memory-children.json
        dead_children = TEST_DIR / "dead-children.json"
        dead_children.write_text(json.dumps({
            "999999": {"pid": 999999, "key": "embed", "port": free_port(), "model": "x.gguf"},
            "bad": "not-a-dict"}), encoding="utf-8")
        sb.CHILDREN_FILE = dead_children
        sb.stop_memory_children(log=lambda *_a: None)
        checks["memory_child_dead_entries_pruned"] = (
            json.loads(dead_children.read_text(encoding="utf-8")) == {})

        # dummy-parent: a child Python process calls the real helper functions; the
        # test process is its Python parent and must not appear in the other list.
        dummy_dir = TEST_DIR / "dummy_parent"
        dummy_dir.mkdir(parents=True, exist_ok=True)
        count_script = dummy_dir / "real_count.py"
        count_script.write_text(
            "import json, os, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import stop_bubba as sb\n"
            "all_pids = [ln.split(' | ', 1)[0].strip() for ln in sb.python_process_lines()]\n"
            "other_pids = [ln.split(' | ', 1)[0].strip() for ln in sb.other_python_processes()]\n"
            "print(json.dumps({'own': str(os.getpid()), 'parent': str(os.getppid()),\n"
            "                  'all': all_pids, 'others': other_pids}))\n",
            encoding="utf-8")
        dummy = subprocess.run([sys.executable, "-B", str(count_script), str(bp.ROOT / "scripts")],
                               capture_output=True, text=True, timeout=60)
        try:
            dummy_data = json.loads((dummy.stdout or "").strip().splitlines()[-1])
        except Exception:
            dummy_data = {}
        checks["dummy_parent_excluded_from_python_count"] = bool(
            dummy_data.get("own") and dummy_data.get("parent")
            and dummy_data["parent"] in dummy_data.get("all", [])
            and dummy_data["parent"] not in dummy_data.get("others", [])
            and dummy_data["own"] not in dummy_data.get("others", []))

        helper_names = ("phase9_clean_stop_part2a.py", "phase9_clean_stop_part2b.py",
                        "phase9_clean_stop_mem_end.py", "phase9_clean_stop_jspace_fix.py",
                        "phase9_clean_stop_part3.py")
        helper_bad = []
        for name in helper_names:
            src = (bp.ROOT / "scripts" / name).read_text(encoding="utf-8")
            if ("sb.other_python_processes()" not in src or "bk.dir_bytes(" not in src
                    or "LISTENING" in src or '"du"' in src or "shutil.disk_usage" in src
                    or "PRAGMA query_only=ON" not in src):
                helper_bad.append(name)
        sb_src = (bp.ROOT / "scripts" / "stop_bubba.py").read_text(encoding="utf-8")
        checks["clean_stop_helpers_parent_pid_read_only"] = bool(
            not helper_bad and "os.getppid()" in sb_src and "def other_python_processes(" in sb_src)
        p8c_src = (bp.ROOT / "scripts" / "phase8_clean_stop.py").read_text(encoding="utf-8")
        checks["phase8_clean_stop_immutable_read_only"] = bool(
            p8c_src.count("?mode=ro&immutable=1") == 2 and '?mode=ro"' not in p8c_src)
        # Fix pass 7: the clean-stop helpers also read the live DBs with immutable=1,
        # and Stop-Bubba.cmd passes the stop script exit code through.
        helper_immutable_bad = []
        for name in ("phase9_clean_stop_part2a.py", "phase9_clean_stop_part2b.py",
                     "phase9_clean_stop_mem_end.py", "phase9_clean_stop_jspace_fix.py",
                     "phase9_clean_stop_part3.py", "phase9_graph.py"):
            hsrc = (bp.ROOT / "scripts" / name).read_text(encoding="utf-8")
            if "?mode=ro\"" in hsrc or ("mode=ro" in hsrc and "mode=ro&immutable=1" not in hsrc):
                helper_immutable_bad.append(name)
        checks["clean_stop_helpers_immutable_read_only"] = not helper_immutable_bad
        stop_cmd = (bp.ROOT / "Stop-Bubba.cmd").read_text(encoding="utf-8")
        idx_script = stop_cmd.find("scripts\\stop_bubba.py")
        idx_err = stop_cmd.find("if errorlevel 1", idx_script if idx_script >= 0 else 0)
        idx_pause = stop_cmd.find("pause", idx_err if idx_err >= 0 else 0)
        idx_zero = stop_cmd.find("exit /b 0")
        checks["stop_wrapper_checks_exit_code"] = bool(
            -1 < idx_script < idx_err < idx_pause and idx_zero > idx_err
            and "exit /b 1" in stop_cmd)
        import backup as bk
        backups_walk = sum(p.stat().st_size for p in (bp.ROOT / "backups").rglob("*") if p.is_file())
        checks["backups_dir_bytes_matches_walk"] = bool(bk.dir_bytes(bp.ROOT / "backups") == backups_walk)

        # positive case: a recorded own PID gets the shutdown POST, then a verified kill.
        rec_pids = TEST_DIR / "recorded-pids.json"
        rec_pids.write_text(json.dumps({"website": {
            "pid": proc.pid, "port": port, "image": sys.executable,
            "script": str(helper.resolve())}}), encoding="utf-8")
        sb.PID_FILE = rec_pids
        stop_logs = []
        stop_summary = sb.stop_recorded_processes(log=stop_logs.append)
        t0 = time.perf_counter()
        while proc.poll() is None and time.perf_counter() - t0 < 8:
            time.sleep(0.1)
        checks["recorded_stop_posts_shutdown_to_own_pid"] = wait_marker(marker, 2)
        checks["recorded_stop_kills_own_pid"] = proc.poll() is not None and not healthy(port)
        checks["recorded_stop_summary_counts_one"] = len(stop_summary.get("stopped") or []) == 1
        sb.PID_FILE = old_pid_file

        # Fix pass 13: standing checks for the pass-12 stop-helper changes that
        # only had probe coverage before (retries, timeouts, real deadlines).
        orig_run_sb = sb.subprocess.run
        pi_calls = {"n": 0, "timeouts": []}

        def fake_run_sb(args, **kw):
            pi_calls["n"] += 1
            pi_calls["timeouts"].append(kw.get("timeout"))
            if pi_calls["n"] == 1:
                raise subprocess.TimeoutExpired(args, kw.get("timeout"))

            class _R:
                returncode = 0
                stdout = "NAME=python.exe\nEXE=C:\\py\\python.exe\nCMD=python x.py\n"
                stderr = ""

            return _R()

        sb.subprocess.run = fake_run_sb
        try:
            info_pi = sb.process_info(4242)
        finally:
            sb.subprocess.run = orig_run_sb
        checks["stop_process_info_retries_once_45s"] = bool(
            pi_calls["n"] == 2 and pi_calls["timeouts"] == [45, 45]
            and isinstance(info_pi, dict) and info_pi.get("name") == "python.exe")

        orig_run_sg = sg.subprocess.run
        po_calls = {"n": 0, "timeouts": []}

        def fake_run_sg(args, **kw):
            po_calls["n"] += 1
            po_calls["timeouts"].append(kw.get("timeout"))
            if po_calls["n"] == 1:
                raise subprocess.TimeoutExpired(args, kw.get("timeout"))

            class _R:
                returncode = 0
                stdout = "  TCP    127.0.0.1:54321   127.0.0.1:0   LISTENING   4321\n"
                stderr = ""

            return _R()

        sg.subprocess.run = fake_run_sg
        try:
            owner_po = sg.port_owner(54321)
        finally:
            sg.subprocess.run = orig_run_sg
        checks["stop_port_owner_retries_once_30s"] = bool(
            po_calls["n"] == 2 and po_calls["timeouts"] == [30, 30] and owner_po == 4321)

        orig_allowed = (sb.port_open, sb.port_owner, sb.recorded_owned)
        allowed_calls = {"n": 0}

        def fake_port_owner_retry(port):
            allowed_calls["n"] += 1
            return None if allowed_calls["n"] == 1 else 4242

        sb.port_open = lambda port: True
        sb.port_owner = fake_port_owner_retry
        sb.recorded_owned = lambda entry: (True, "ok")
        try:
            ok_retry, why_retry = sb.service_shutdown_allowed({"pid": 4242}, 54321)
            allowed_calls["n"] = 0

            def fake_port_owner_none(port):
                allowed_calls["n"] += 1
                return None

            sb.port_owner = fake_port_owner_none
            ok_none, why_none = sb.service_shutdown_allowed({"pid": 4242}, 54321)
            none_calls = allowed_calls["n"]
        finally:
            sb.port_open, sb.port_owner, sb.recorded_owned = orig_allowed
        checks["stop_service_shutdown_allowed_retries_port_owner"] = bool(
            ok_retry is True and why_retry == "ok" and none_calls == 2
            and ok_none is False and "could not be verified" in why_none)

        orig_urlopen = sb.urllib.request.urlopen
        orig_sg_port_open = sg.port_open
        seen_to = {"post": None, "probe": None}

        class _Resp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=None):
            seen_to["post"] = timeout
            return _Resp()

        def fake_port_open(port, host="127.0.0.1", timeout=0.4):
            seen_to["probe"] = timeout
            return False

        sb.urllib.request.urlopen = fake_urlopen
        sg.port_open = fake_port_open
        try:
            st_post = sb.post_shutdown(54321)
            opened_probe = sb.port_open(54321)
        finally:
            sb.urllib.request.urlopen = orig_urlopen
            sg.port_open = orig_sg_port_open
        checks["stop_post_timeout_20_and_port_open_15"] = bool(
            st_post == 200 and seen_to["post"] == 20
            and opened_probe is False and seen_to["probe"] == 1.5)

        orig_skip = (sb.port_open, sb.service_shutdown_allowed, sb.post_shutdown)
        skip_logs = []
        sb.port_open = lambda port: False
        sb.service_shutdown_allowed = lambda entry, port: (True, "ok")
        sb.post_shutdown = lambda port: 200
        try:
            skip_rc = sb.request_service_shutdown("website", 54321, {"pid": 4242},
                                                  log=skip_logs.append)
        finally:
            sb.port_open, sb.service_shutdown_allowed, sb.post_shutdown = orig_skip
        checks["stop_closed_port_skip_logged"] = bool(
            skip_rc is None and any("closed before the shutdown POST" in ln for ln in skip_logs))
        res["checks"] = checks
        res["pass"] = bool(checks) and all(v is True for v in checks.values())
    finally:
        sb.CHILDREN_FILE = old_children_file
        sb.PID_FILE = old_pid_file
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
