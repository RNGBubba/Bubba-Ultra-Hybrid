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
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import stop_bubba as sb  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-stop-ownership-test.json"
TEST_DIR = bp.TEMP / "_phase9_stop_ownership_test"


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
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
        "        if self.path == '/admin/shutdown':\n"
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
            status == 200 and marker_lines(marker) == 1 and proc.poll() is None and healthy(port))

        children_file = TEST_DIR / "children.json"
        children_file.write_text(json.dumps({
            str(proc.pid): {"pid": proc.pid, "key": "embed", "port": port,
                            "model": str(TEST_DIR / "not-a-llama-model.gguf")}}), encoding="utf-8")
        sb.CHILDREN_FILE = children_file
        sb.stop_memory_children()
        checks["memory_child_foreign_image_not_killed"] = (
            proc.poll() is None and healthy(port) and str(proc.pid) in json.loads(
                children_file.read_text(encoding="utf-8")))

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
            "phase3_common.py", "stop_bubba.py", "phase8_clean_stop.py",
            "phase9_clean_stop_part2a.py", "phase9_clean_stop_part2b.py",
            "phase9_clean_stop_mem_end.py", "phase9_clean_stop_jspace_fix.py",
            "phase9_clean_stop_part3.py")]
        bad_src = []
        for p in stop_sources:
            src = p.read_text(encoding="utf-8")
            if "/IM" in src or "Stop-Process -Id" in src or "CommandLine -match" in src:
                bad_src.append(p.name)
        checks["stop_code_has_no_image_name_kill"] = not bad_src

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
        checks["recorded_stop_posts_shutdown_to_own_pid"] = marker_lines(marker) == 2
        checks["recorded_stop_kills_own_pid"] = proc.poll() is not None and not healthy(port)
        checks["recorded_stop_summary_counts_one"] = len(stop_summary.get("stopped") or []) == 1
        sb.PID_FILE = old_pid_file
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
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    for k, v in checks.items():
        print(f"{k}: {v}")
    print("RESULT:", "PASS" if res.get("pass") else "FAIL")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())
