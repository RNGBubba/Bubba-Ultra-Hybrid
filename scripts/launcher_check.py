#!/usr/bin/env python3
"""Proof for the normal launcher start and stop with the new website tabs.

No GPU work, no model load, no real training run. Starts the real website
service with the same script and config shape that start_bubba.py uses, on a
temporary port and temporary data folder, with a fake local llama-swap server.
Checks:
  - Start-Bubba.cmd / Stop-Bubba.cmd call start_bubba.py / stop_bubba.py.
  - start_bubba.py lists the website service on 8089 and opens the browser
    after the site is healthy (--no-browser and BUBBA_NO_BROWSER skip it).
  - The started site serves all 9 tabs, the Fine-tuner and Benchmarks options
    and the new static assets.
  - Stop (through stop_bubba.request_service_shutdown, the same call Stop-Bubba
    uses) stops a running fine-tune worker; the real WebsiteService.shutdown()
    cancels a running benchmark run, waits, and saves both as stopped with
    partial records on disk; a start during shutdown is rejected with no run.
  - A benchmark run left as running by a closed website is marked stopped when
    the service starts again.
Writes logs/launcher-check.json and logs/launcher-check.txt.
"""
import contextlib
import http.client
import http.server
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchmark_service as bm  # noqa: E402
import bubba_paths as bp  # noqa: E402
import finetune_service as ft  # noqa: E402
import freedive_bridge as fb  # noqa: E402
import start_bubba as sb  # noqa: E402
import stop_bubba as stopper  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "launcher-check.txt"
OUT_JSON = LOGS / "launcher-check.json"
TEST_DIR = bp.TEMP / f"_launcher_check_{os.getpid()}"
GUARD_FIXTURE_RELS = (
    "gpqa_diamond/gpqa_diamond.csv",
    "mmlu_pro/test.jsonl",
    "mmlu_redux/test.jsonl",
    "supergpqa/SuperGPQA-all.jsonl",
    "ifeval/ifeval_input_data.jsonl",
    "hmmt_feb_2025/problems.json",
    "hmmt_nov_2025/problems.json",
)


def make_guard_fixture(base):
    """Pass 136 N8: tiny valid guard files inside TEST_DIR for a clean clone."""
    base = Path(base)
    (base / "gpqa_diamond").mkdir(parents=True, exist_ok=True)
    q_gpqa = "Which synthetic fixture planet has exactly seven silver rings in this guard data test?"
    a_gpqa = "The synthetic fixture answer names the planet Ringor and is longer than forty characters."
    (base / "gpqa_diamond" / "gpqa_diamond.csv").write_text(
        "Question,Correct Answer\n" + q_gpqa + "," + a_gpqa + "\n", encoding="utf-8")
    for rel, key in (("mmlu_pro/test.jsonl", "question"), ("mmlu_redux/test.jsonl", "question"),
                     ("supergpqa/SuperGPQA-all.jsonl", "question"), ("ifeval/ifeval_input_data.jsonl", "prompt")):
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        q = ("Synthetic " + p.parent.name + " fixture prompt asks about a made up local signal "
             "with seven colored markers and no real benchmark text at all?")
        row = {key: q}
        if key == "question":
            row["answer"] = ("The synthetic fixture answer for " + p.parent.name +
                             " is a long sentence with no real benchmark data in it.")
        p.write_text(json.dumps(row) + "\n", encoding="utf-8")
    for bid in ("hmmt_feb_2025", "hmmt_nov_2025"):
        d = base / bid
        d.mkdir(parents=True, exist_ok=True)
        (d / "problems.json").write_text(json.dumps([{
            "problem": "Synthetic " + bid + " fixture problem asks for a made up sum of seven colored markers in a row?",
            "answer": "The synthetic fixture answer for " + bid + " is a long sentence with no real benchmark data."
        }]) + "\n", encoding="utf-8")
    return base


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(30):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port outside 8080-8089")


def wait_for(fn, timeout=15.0, interval=0.05):
    t0 = time.perf_counter()
    last = None
    while time.perf_counter() - t0 < timeout:
        try:
            last = fn()
            if last:
                return last
        except Exception:
            pass
        time.sleep(interval)
    return None


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=20):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        headers = {}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed


class SlowSwapHandler(http.server.BaseHTTPRequestHandler):
    delay = 0.0
    calls = 0

    def log_message(self, *args):
        return

    def _send_json(self, code, obj):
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
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        elif self.path == "/v1/models":
            self._send_json(200, {"object": "list", "data": [{"id": "fake-model"}]})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._send_json(404, {"error": "not found"})
            return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            prompt = (body.get("messages") or [{}])[-1].get("content") or ""
        except Exception:
            self._send_json(400, {"error": "bad request"})
            return
        SlowSwapHandler.calls += 1
        if SlowSwapHandler.delay:
            time.sleep(SlowSwapHandler.delay)
        if "survey team measured" in prompt:
            answer = "The survey team measured the stream depth in the morning."
        elif "library keeps" in prompt:
            answer = "The boxes are on the upper floor and a researcher should wear gloves."
        elif "Name three rivers" in prompt:
            answer = "Danube\nRhine\nSeine"
        elif "ACORN" in prompt:
            answer = "ACORN"
        else:
            answer = "I do not know."
        self._send_json(200, {"choices": [{"message": {"role": "assistant", "content": answer}}]})


def main():
    res = {"started": now(), "checks": {}, "details": {}}
    checks = res["checks"]

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        if detail is not None:
            res["details"][name] = detail
        return bool(cond)

    proc = None
    fake_server = None
    guard_env_prev = None
    guard_env_changed = False
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        (TEST_DIR / "data").mkdir(parents=True, exist_ok=True)
        # Pass 136 N8: a clean clone has no official benchmark data. The
        # product guard stays active; give this service process a tiny
        # synthetic temp fixture and restore the environment in finally.
        have_real_guard = any((ROOT / "benchmarks" / "data" / rel).is_file() for rel in GUARD_FIXTURE_RELS)
        guard_fixture = TEST_DIR / "bench_data"
        if not have_real_guard:
            make_guard_fixture(guard_fixture)
            guard_env_prev = os.environ.get("BUBBA_BENCHMARK_DATA_DIR")
            os.environ["BUBBA_BENCHMARK_DATA_DIR"] = str(guard_fixture)
            guard_env_changed = True
        res["guard_fixture"] = {"used": not have_real_guard,
                                "dir": str(guard_fixture) if not have_real_guard else ""}

        def _live_snapshot():
            data_dir = ROOT / "website" / "data"
            out = []
            if data_dir.is_dir():
                for p in sorted(data_dir.rglob("*")):
                    if p.is_file():
                        try:
                            st = p.stat()
                            out.append((str(p.relative_to(data_dir)), st.st_size, st.st_mtime_ns))
                        except OSError:
                            pass
            return out
        live_data_before = _live_snapshot()

        # 1. Launcher wiring
        start_cmd = (ROOT / "Start-Bubba.cmd").read_text(encoding="utf-8", errors="replace")
        stop_cmd = (ROOT / "Stop-Bubba.cmd").read_text(encoding="utf-8", errors="replace")
        ck("start_cmd_calls_start_script", "scripts\\start_bubba.py" in start_cmd and "%*" in start_cmd)
        ck("stop_cmd_calls_stop_script", "scripts\\stop_bubba.py" in stop_cmd)
        web_entries = [s for s in sb.SERVICES if s[0] == "website"]
        web_entry = web_entries[0] if web_entries else None
        ck("start_script_includes_website_8089", bool(web_entry) and web_entry[1] == "scripts/website_service.py"
           and web_entry[2] == ["--config", str(ROOT / "config" / "website.json")]
           and web_entry[3] == 8089 and web_entry[4] == "bubba-website", {"entry": web_entry[:4] if web_entry else None})
        ssrc = (ROOT / "scripts" / "stop_bubba.py").read_text(encoding="utf-8")
        ck("stop_script_waits_for_clean_close", "seconds=15.0" in ssrc and "seconds=12.0" in ssrc)
        help_run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "start_bubba.py"), "--help"],
                                  capture_output=True, text=True, timeout=30)
        ck("start_script_has_no_browser_option", help_run.returncode == 0 and "--no-browser" in (help_run.stdout or ""),
           {"rc": help_run.returncode})
        opened_ann = []
        ann_buf = io.StringIO()
        with contextlib.redirect_stdout(ann_buf):
            ann_ok = sb.announce_website(False, website_port=18099, check_health=lambda: True,
                                         opener=lambda url: opened_ann.append(url) or True)
        skip_buf = io.StringIO()
        with contextlib.redirect_stdout(skip_buf):
            sb.announce_website(True, website_port=18099, check_health=lambda: True,
                                opener=lambda url: opened_ann.append("skip:" + url) or True)
        off_buf = io.StringIO()
        with contextlib.redirect_stdout(off_buf):
            sb.announce_website(False, website_port=18099, check_health=lambda: False,
                                opener=lambda url: opened_ann.append("off:" + url) or True)
        ck("start_opens_site_after_health_check", ann_ok is True and opened_ann == ["http://127.0.0.1:18099"]
           and "opened the website in your default browser" in ann_buf.getvalue()
           and "http://127.0.0.1:18099" in skip_buf.getvalue()
           and "http://127.0.0.1:18099" in off_buf.getvalue(),
           {"opened": opened_ann, "announce": ann_buf.getvalue().strip()})

        # 2. Browser open helper
        opened = []

        def fake_open(url, new=0):
            opened.append((url, new))
            return True

        def bad_open(url, new=0):
            raise RuntimeError("no browser")

        ck("browser_open_uses_default_browser", sb.open_website("http://127.0.0.1:18099", opener=fake_open) is True
           and opened == [("http://127.0.0.1:18099", 2)], {"opened": opened})
        ck("browser_open_failure_is_plain", sb.open_website("http://127.0.0.1:18099", opener=bad_open) is False)
        ck("browser_skip_rules", sb.should_open_website(True, False, {}) is True
           and sb.should_open_website(True, True, {}) is False
           and sb.should_open_website(True, False, {"BUBBA_NO_BROWSER": "1"}) is False
           and sb.should_open_website(False, False, {}) is False)

        # 3. Start the real website service the same way start_bubba.py does, on a temp port.
        fake_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SlowSwapHandler)
        fake_url = f"http://127.0.0.1:{fake_server.server_address[1]}"
        threading.Thread(target=fake_server.serve_forever, daemon=True).start()
        port = pick_port()
        cfg = json.loads((ROOT / "config" / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg["service"]["data_dir"] = str(TEST_DIR / "data")
        cfg["service"]["log_file"] = str(TEST_DIR / "website.log")
        cfg["service"]["request_log"] = str(TEST_DIR / "requests.jsonl")
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        # Pass 142m: FreediveBridge reads its service and shots folders from
        # freedive.json relative to ROOT, so a shutdown would stop the live
        # FreeDive service on 8090. Give the test an isolated temp copy of that
        # config (every data folder under TEST_DIR) for both the child website
        # and the in-process WebsiteService below.
        fd_iso_dir = TEST_DIR / "freedive-iso"
        fd_cfg = json.loads((ROOT / "config" / "freedive.json").read_text(encoding="utf-8"))
        for key in ("dataDir", "homeDir", "cacheDir", "tempDir", "modelsDir", "shotsDir"):
            fd_cfg[key] = str(fd_iso_dir / key)
        fd_cfg_path = TEST_DIR / "freedive-iso.json"
        fd_cfg_path.write_text(json.dumps(fd_cfg, indent=2), encoding="utf-8")
        site_iso_dir = TEST_DIR / "site_iso"
        site_iso_dir.mkdir(parents=True, exist_ok=True)
        (site_iso_dir / "sitecustomize.py").write_text(
            "import sys\n"
            f"sys.path.insert(0, {str((ROOT / 'scripts').resolve())!r})\n"
            "import freedive_bridge as fb\n"
            "_orig_init = fb.FreediveBridge.__init__\n"
            f"_CFG = {str(fd_cfg_path)!r}\n"
            f"_DATA = {str(fd_iso_dir)!r}\n"
            "def _init(self, root, data_dir, log=None, config_path=None):\n"
            "    _orig_init(self, root, _DATA, log=log, config_path=_CFG)\n"
            "fb.FreediveBridge.__init__ = _init\n",
            encoding="utf-8")
        website_script = str((ROOT / web_entry[1]).resolve())
        web_log = TEST_DIR / "website-stdout.log"
        child_env = dict(os.environ)
        child_env["PYTHONPATH"] = str(site_iso_dir) + (
            os.pathsep + child_env["PYTHONPATH"] if child_env.get("PYTHONPATH") else "")
        logf = open(web_log, "ab")
        proc = subprocess.Popen([sys.executable, "-B", website_script, "--config", str(cfg_path)],
                                cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, env=child_env)
        logf.close()
        client = Client(port)
        healthy = wait_for(lambda: client.req("GET", "/health", timeout=2)[0] == 200, timeout=15)
        ck("website_started_with_launcher_command", bool(healthy) and proc.poll() is None)

        # 4. The started site serves all 9 tabs and the new options.
        st_html, html = client.req("GET", "/")
        tabs = ["chat", "coding", "models", "agents", "settings"]
        panels = ["overview"] + tabs + ["services", "graph", "folders", "finetune", "benchmarks"]
        ck("site_serves_all_9_tabs", st_html == 200
           and all(f'id="tab-{t}"' in html and f'id="{t}"' in html for t in tabs)
           and all(f'id="{t}"' in html for t in panels)
           and all(x in html for x in ("Coding", "Fine-tuner", "Benchmarks", "Agents", "Settings"))
           and all(f'id="page-{t}"' in html for t in ("folders", "finetune", "benchmarks")), {"tabs": tabs})
        st_css, _ = client.req("GET", "/styles.css")
        st_js, js = client.req("GET", "/app.js")
        ck("site_assets_ok", st_css == 200 and st_js == 200 and "bm-compare" in js and "ft-more-steps" in js)
        st_ft, ft_opts = client.req("GET", "/api/finetune/options")
        st_bm, bm_opts = client.req("GET", "/api/benchmarks/options")
        ck("finetune_options_ok", st_ft == 200 and (ft_opts or {}).get("ok") is True
           and len((ft_opts or {}).get("engines") or []) >= 2)
        ck("benchmarks_options_ok", st_bm == 200 and (bm_opts or {}).get("ok") is True
           and len((bm_opts or {}).get("tests") or []) == 8)
        ck("benchmarks_options_expose_wait_fields", isinstance((bm_opts or {}).get("gpu_ready"), bool)
           and isinstance((bm_opts or {}).get("gpu_message"), str)
           and bool((bm_opts or {}).get("gpu_message")),
           {"gpu_ready": (bm_opts or {}).get("gpu_ready"), "message": (bm_opts or {}).get("gpu_message")})

        # 5. Start a slow dry-run worker, then stop the website through the same
        # stop helper that Stop-Bubba.cmd uses.
        fake_model = TEST_DIR / "base.gguf"
        fake_model.write_bytes(b"GGUF" + b"0" * 2048)
        st_ds, ds_res = client.req("POST", "/api/finetune/datasets",
                                   {"name": "launcher-proof.txt", "content": "A short line.\n\nA second line."})
        ds_path = ((ds_res or {}).get("dataset") or {}).get("path")
        st_slow, slow_res = client.req("POST", "/api/finetune/runs", {
            "name": "Launcher stop proof", "model": str(fake_model), "dataset": ds_path, "context": 4096,
            "engine": "dry_run", "settings": {"target_steps": 500, "checkpoint_every": 100, "dry_run_step_delay_ms": 80}})
        slow_run = (slow_res or {}).get("run") or {}
        slow_id = slow_run.get("run_id")
        slow_pid = slow_run.get("worker_pid")
        wait_for(lambda: ft.pid_alive(slow_pid), timeout=5)
        ck("worker_started_before_stop", st_ds == 200 and st_slow == 200 and bool(slow_pid) and ft.pid_alive(slow_pid),
           {"run_id": slow_id, "pid": slow_pid})

        shutdown_log = []
        entry = {"pid": proc.pid, "port": port, "image": sys.executable, "script": website_script}
        status = stopper.request_service_shutdown("website", port, entry, log=lambda m: shutdown_log.append(m))
        exited = wait_for(lambda: proc.poll() is not None, timeout=15)
        ck("stop_helper_sends_shutdown_and_website_exits", status == 200 and bool(exited),
           {"status": status, "exit_code": proc.poll(), "log": shutdown_log})
        closed = wait_for(lambda: not stopper.port_open(port), timeout=8)
        ck("temp_website_port_closed_after_stop", bool(closed))

        worker_dead = wait_for(lambda: not ft.pid_alive(slow_pid), timeout=10)
        ft_dir = TEST_DIR / "data" / "finetune" / "runs" / str(slow_id)
        ft_prog = json.loads((ft_dir / "progress.json").read_text(encoding="utf-8")) if (ft_dir / "progress.json").is_file() else {}
        ck("stop_stops_finetune_worker_cleanly", bool(worker_dead) and ft_prog.get("state") == "stopped",
           {"pid": slow_pid, "worker_alive": ft.pid_alive(slow_pid), "state": ft_prog.get("state")})

        wlog = (TEST_DIR / "website.log").read_text(encoding="utf-8", errors="replace") if (TEST_DIR / "website.log").is_file() else ""
        ck("website_shutdown_log_names_finetune_stop", "finetune shutdown: stopped=" in wlog,
           {"tail": wlog[-300:]})

        # 6. A run left as running by a closed website is marked stopped on next start.
        stale_dir = TEST_DIR / "data_stale" / "benchmarks" / "runs" / "bm-20260101-000000-abcdef"
        stale_dir.mkdir(parents=True, exist_ok=True)
        (stale_dir / "run.json").write_text(json.dumps({
            "format": "bubba-benchmark-run-v1", "run_id": "bm-20260101-000000-abcdef",
            "model": "fake-model", "variant": "base", "state": "running", "dry_run": False,
            "tests": [], "scores": {}, "average_score": None, "updated": "2026-01-01T00:00:00"},
            ensure_ascii=False, indent=2), encoding="utf-8")
        stale_svc = bm.BenchmarkService(ROOT, TEST_DIR / "data_stale", {"llama_swap": fake_url},
                                        config_path=ROOT / "config" / "benchmark-tests.json")
        stale_rec = json.loads((stale_dir / "run.json").read_text(encoding="utf-8"))
        stale_md = (stale_dir / "run.md").read_text(encoding="utf-8") if (stale_dir / "run.md").is_file() else ""
        ck("stale_running_benchmark_marked_stopped_on_start", stale_rec.get("state") == "stopped"
           and "Stopped:" in stale_md, {"state": stale_rec.get("state")})

        # 7. Direct cancel proof with a ready stub (no dependency on host GPU state).
        direct = bm.BenchmarkService(ROOT, TEST_DIR / "data_direct", {"llama_swap": fake_url},
                                     config_path=ROOT / "config" / "benchmark-tests.json")
        direct.gpu_wait_state = lambda: {"ready": True, "reasons": [], "message": "proof stub",
                                         "gpu": {"ok": True, "free_mib": 9000, "util_pct": 5, "name": "proof stub"},
                                         "llama_swap_online": True, "llama_swap_url": fake_url}
        SlowSwapHandler.delay = 0.4
        direct_box = {}

        def direct_run():
            direct_box["res"] = direct.start_run({"model": "fake-model", "variant": "base", "dry_run": False,
                                                   "tests": ["long_read_4k", "instruction_format"]})

        t = threading.Thread(target=direct_run, daemon=True)
        t.start()

        def direct_partial_ready():
            rd = direct.runs_dir
            if not rd.is_dir():
                return None
            for d in rd.iterdir():
                if d.is_dir() and (d / "run.json").is_file():
                    rec = json.loads((d / "run.json").read_text(encoding="utf-8"))
                    if rec.get("state") == "running" and rec.get("tests_count") == 1:
                        return d
            return None

        partial_dir = wait_for(direct_partial_ready, timeout=12)
        cancelled_ids = direct.cancel_active("Stopped for direct proof.")
        idle = direct.wait_idle(timeout=5)
        t.join(timeout=5)
        direct_rec = (direct_box.get("res") or {}).get("run") or {}
        direct_md = (partial_dir / "run.md").read_text(encoding="utf-8") if partial_dir and (partial_dir / "run.md").is_file() else ""
        direct_resp = (partial_dir / "responses.jsonl").read_text(encoding="utf-8").splitlines() if partial_dir and (partial_dir / "responses.jsonl").is_file() else []
        ck("direct_cancel_saves_stopped_partial_run", bool(cancelled_ids) and idle and bool(partial_dir)
           and direct_rec.get("state") == "stopped" and direct_rec.get("tests_count") == 1
           and len(direct_resp) == 2 and "Stopped:" in direct_md and "direct proof" in str(direct_rec.get("error")),
           {"state": direct_rec.get("state"), "tests": direct_rec.get("tests_count"), "idle": idle,
            "ids": cancelled_ids, "responses": len(direct_resp), "partial": bool(partial_dir)})

        # 8. Start during shutdown must be rejected, not run after cancel.
        race = bm.BenchmarkService(ROOT, TEST_DIR / "data_race", {"llama_swap": fake_url},
                                   config_path=ROOT / "config" / "benchmark-tests.json")

        def racing_wait():
            race.cancel_active("Stopped while waiting for GPU.")
            return {"ready": True, "reasons": [], "message": "ready",
                    "gpu": {"ok": True, "free_mib": 9000, "util_pct": 5, "name": "proof stub"},
                    "llama_swap_online": True, "llama_swap_url": fake_url}

        race.gpu_wait_state = racing_wait
        race_rejected = False
        try:
            race.start_run({"model": "fake-model", "variant": "base", "dry_run": False,
                            "tests": ["long_read_4k"]})
        except ValueError as e:
            race_rejected = "shutting down" in str(e)
        race_runs = []
        race_dir = TEST_DIR / "data_race" / "benchmarks" / "runs"
        if race_dir.is_dir():
            race_runs = [d.name for d in race_dir.iterdir() if d.is_dir()]
        ck("start_cancel_race_rejected_without_run", race_rejected and not race_runs,
           {"rejected": race_rejected, "runs": race_runs})

        # 9. The real WebsiteService.shutdown() path cancels an active benchmark run.
        # Pass 142m: isolate the FreediveBridge config so shutdown cannot reach 8090.
        fd_iso_orig_init = fb.FreediveBridge.__init__

        def _fd_iso_init(self, root, data_dir, log=None, config_path=None):
            fd_iso_orig_init(self, root, fd_iso_dir, log=log, config_path=fd_cfg_path)

        fb.FreediveBridge.__init__ = _fd_iso_init
        web_svc = web.WebsiteService(cfg_path, data_dir=str(TEST_DIR / "data_webstop"),
                                     log_file=str(TEST_DIR / "website-shutdown.log"),
                                     request_log=str(TEST_DIR / "requests-shutdown.jsonl"))
        web_svc.benchmarks.upstreams["llama_swap"] = fake_url
        web_svc.benchmarks.gpu_wait_state = lambda: {"ready": True, "reasons": [], "message": "proof stub",
                                                     "gpu": {"ok": True, "free_mib": 9000, "util_pct": 5, "name": "proof stub"},
                                                     "llama_swap_online": True, "llama_swap_url": fake_url}
        web_box = {}

        def web_run():
            try:
                web_box["res"] = web_svc.benchmarks.start_run({
                    "model": "fake-model", "variant": "base", "dry_run": False,
                    "tests": ["long_read_4k", "instruction_format"]})
            except Exception as e:
                web_box["error"] = f"{type(e).__name__}: {e}"

        tw = threading.Thread(target=web_run, daemon=True)
        tw.start()

        def web_partial_ready():
            rd = web_svc.benchmarks.runs_dir
            if not rd.is_dir():
                return None
            for d in rd.iterdir():
                if d.is_dir() and (d / "run.json").is_file():
                    rec = json.loads((d / "run.json").read_text(encoding="utf-8"))
                    if rec.get("state") == "running" and rec.get("tests_count") == 1:
                        return d
            return None

        web_partial = wait_for(web_partial_ready, timeout=12)
        shutdown_res = web_svc.shutdown()
        tw.join(timeout=5)
        web_rec = json.loads((web_partial / "run.json").read_text(encoding="utf-8")) if web_partial else {}
        web_md = (web_partial / "run.md").read_text(encoding="utf-8") if web_partial and (web_partial / "run.md").is_file() else ""
        shutdown_log = (TEST_DIR / "website-shutdown.log").read_text(encoding="utf-8", errors="replace") if (TEST_DIR / "website-shutdown.log").is_file() else ""
        ck("website_shutdown_cancels_running_benchmark_and_waits", bool(web_partial)
           and bool(shutdown_res.get("benchmarks_cancelled")) and shutdown_res.get("benchmarks_idle") is True
           and web_rec.get("state") == "stopped" and web_rec.get("tests_count") == 1
           and "Stopped:" in web_md and "benchmark shutdown: cancelled=" in shutdown_log,
           {"result": shutdown_res, "state": web_rec.get("state"), "tests": web_rec.get("tests_count"),
            "partial": bool(web_partial), "error": web_rec.get("error")})

        # Pass 73: the serving key store and runtime config stay out of git; the
        # launcher modules know about them; the key store roundtrips in a temp folder.
        import serving_auth as sa73
        _gi73 = (ROOT / ".gitignore").read_text(encoding="utf-8")
        _cig73 = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "config/serving-auth.json",
                                 "config/llama-swap.runtime.yaml"], capture_output=True, text=True, timeout=20)
        _lfa73 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", "config/serving-auth.json"],
                                capture_output=True, text=True, timeout=20)
        _lfr73 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", "config/llama-swap.runtime.yaml"],
                                capture_output=True, text=True, timeout=20)
        _swapcfg73 = (ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8")
        _sbsrc73 = (ROOT / "scripts" / "start_bubba.py").read_text(encoding="utf-8")
        _p3src73 = (ROOT / "scripts" / "phase3_common.py").read_text(encoding="utf-8")
        ck("serving_key_files_gitignored_and_tracked_config_clean",
           "config/serving-auth.json" in _gi73 and "config/llama-swap.runtime.yaml" in _gi73
           and _cig73.returncode == 0 and _lfa73.returncode != 0 and _lfr73.returncode != 0
           and "apiKeys" not in _swapcfg73 and (ROOT / "config" / "llama-swap.yaml").is_file()
           and "import serving_auth as sa" in _sbsrc73 and "prepare_runtime_config" in _sbsrc73
           and "api_key" in _sbsrc73
           and "import serving_auth as sa" in _p3src73 and "prepare_runtime_config" in _p3src73,
           {"check_ignore": _cig73.returncode, "tracked_auth": _lfa73.returncode, "tracked_rt": _lfr73.returncode})

        _sc73 = TEST_DIR / "serving73"
        _sccfg73 = _sc73 / "config"
        _sccfg73.mkdir(parents=True, exist_ok=True)
        _scbase73 = _sccfg73 / "llama-swap.yaml"
        _scbase_text73 = ("# temp base config for the Serving key store check\n"
                          "models:\n  \"m-a\":\n    cmd: \"rem\"\n  m-b:\n    cmd: \"rem\"\n")
        _scbase73.write_text(_scbase_text73, encoding="utf-8")
        _a0_73 = sa73.ensure_auth(_sccfg73)
        _a1_73 = sa73.ensure_auth(_sccfg73)
        _rt_off73 = sa73.prepare_runtime_config(_sccfg73, _scbase73)
        _lcp_off73 = sa73.launch_config_path(_sccfg73, _scbase73)
        _saved73 = sa73.save_auth(_sccfg73, True, _a0_73["key"])
        _lcp_on73 = sa73.launch_config_path(_sccfg73, _scbase73)
        _rt_on73 = sa73.prepare_runtime_config(_sccfg73, _scbase73)
        _rt_txt73 = _rt_on73[0].read_text(encoding="utf-8") if _rt_on73[0].is_file() else ""
        _hdr_on73 = sa73.auth_headers(_sccfg73)
        _cur_on73 = sa73.current_key(_sccfg73)
        _ids73 = sa73.model_ids_from_config(_scbase73)
        _base_after73 = _scbase73.read_text(encoding="utf-8")
        (_sccfg73 / "serving-auth.json").write_text("{not json", encoding="utf-8")
        _a2_73 = sa73.ensure_auth(_sccfg73)
        _rt_rep73 = sa73.prepare_runtime_config(_sccfg73, _scbase73)
        _rt_rep_txt73 = _rt_rep73[0].read_text(encoding="utf-8")
        _saved73b = sa73.save_auth(_sccfg73, False, _a2_73["key"])
        _hdr_off73 = sa73.auth_headers(_sccfg73)
        _rt_off2_73 = sa73.prepare_runtime_config(_sccfg73, _scbase73)
        ck("serving_auth_roundtrip_and_runtime_config",
           _a0_73["enabled"] is False and sa73.valid_key(_a0_73["key"]) and _a1_73["key"] == _a0_73["key"]
           and _a1_73.get("repaired") is False
           and _rt_off73[0] == _scbase73 and _rt_off73[1] is None and not sa73.runtime_path(_sccfg73).exists()
           and _lcp_off73 == _scbase73
           and _saved73["enabled"] is True and _saved73["key"] == _a0_73["key"]
           and _lcp_on73 == sa73.runtime_path(_sccfg73)
           and _rt_on73[0] == sa73.runtime_path(_sccfg73) and _rt_on73[1] == _a0_73["key"]
           and "apiKeys:" in _rt_txt73 and _a0_73["key"] in _rt_txt73
           and _hdr_on73 == {"Authorization": "Bearer " + _a0_73["key"]} and _cur_on73 == _a0_73["key"]
           and _ids73 == ["m-a", "m-b"] and _base_after73 == _scbase_text73
           and _a2_73["enabled"] is True and _a2_73.get("repaired") is True
           and sa73.valid_key(_a2_73["key"]) and _a2_73["key"] != _a0_73["key"]
           and _rt_rep73[1] == _a2_73["key"] and _a2_73["key"] in _rt_rep_txt73
           and _a2_73["key"] not in _base_after73
           and _saved73b["enabled"] is False and _hdr_off73 == {} and _rt_off2_73 == (_scbase73, None)
           and not sa73.runtime_path(_sccfg73).exists(),
           {"a0": _a0_73["key"][:6], "ids": _ids73, "repaired_enabled": _a2_73["enabled"],
            "rt_on": str(_rt_on73[0])})

        # Pass 133: install traps from the QA swarm audits.
        _lfp133 = TEST_DIR / "lfs-pointer.bin"
        _real133 = TEST_DIR / "real.bin"
        _lfp133.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 123\n", encoding="utf-8")
        _real133.write_bytes(b"MZ" + b"0" * 2048)
        _miss133 = TEST_DIR / "gone.bin"
        _sb133 = (ROOT / "scripts" / "start_bubba.py").read_text(encoding="utf-8")
        _dlcmd133 = (ROOT / "download-bubba.cmd").read_text(encoding="utf-8", errors="replace")
        _dlsh133 = (ROOT / "download-bubba.sh").read_text(encoding="utf-8", errors="replace")
        _startmd133 = (ROOT / "START.md").read_text(encoding="utf-8")
        _readme133 = (ROOT / "README.md").read_text(encoding="utf-8")
        _startcmd133 = (ROOT / "Start-Bubba.cmd").read_text(encoding="utf-8", errors="replace")
        ck("lfs_pointer_detected_as_not_real_file",
           sb.is_lfs_pointer(_lfp133) is True and sb.is_lfs_pointer(_real133) is False
           and sb.is_lfs_pointer(_miss133) is False
           and sb.file_problem(_lfp133) == "lfs" and sb.file_problem(_miss133) == "missing"
           and sb.file_problem(_real133) == ""
           and "(Git LFS pointer file, not the real file)" in sb._missing_entry("tool", _lfp133),
           {"lfs": sb.file_problem(_lfp133), "real": sb.file_problem(_real133),
            "missing": sb.file_problem(_miss133)})
        ck("start_bubba_lfs_and_config_guidance",
           "git lfs install" in _sb133 and "Git LFS pointer files" in _sb133
           and "release archives" in _sb133 and "maxTurns" not in _sb133
           and "llama-swap config not found" in _sb133
           and "python -B scripts/phase3_slot_config.py" in _sb133
           and _sb133.count("Close the program using this port (or run Stop-Bubba.cmd)") >= 2,
           {"port_lines": _sb133.count("Close the program using this port")})
        ck("download_scripts_keep_result_readable",
           ":maybe_pause" in _dlcmd133 and "call :maybe_pause" in _dlcmd133
           and "cmdcmdline" in _dlcmd133 and _dlcmd133.count("call :maybe_pause") >= 6
           and "stay visible" in _dlsh133,
           {"pause_calls": _dlcmd133.count("call :maybe_pause")})
        ck("install_docs_are_consistent",
           "Python 3.12 or newer" in _startcmd133
           and "any fresh copy, clone or moved folder" in _startmd133
           and "any fresh copy, clone or moved folder" in _readme133
           and "Auto is fine; leave it or pick bubba-4b by hand" in _startmd133
           and "TODO (owner)" not in _startmd133
           and "once before the first start" in _readme133,
           {"py312": "Python 3.12 or newer" in _startcmd133})
        _html133 = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        _app133 = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        _css133 = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        _te133 = (ROOT / "website" / "theme-editor.js").read_text(encoding="utf-8")
        _down133 = web.WebsiteService._model_down_message({"kind": "local", "swap_url": "http://127.0.0.1:8080"}, {"error": "refused"})
        _down_ep133 = web.WebsiteService._model_down_message({"kind": "endpoint", "endpoint_name": "E1", "endpoint_id": "e1", "endpoint": {"base_url": "http://x"}}, {"error": "refused"})
        import model_sources as msrc133
        _mf133 = msrc133.plain_error("model_failed", "HTTP 500")
        ck("model_down_messages_give_next_step",
           "Start-Bubba.cmd" in _down133 and "send again" in _down133
           and "Models tab" in _down_ep133 and "send again" in _down_ep133
           and "download-bubba.cmd" in _mf133["next_step"]
           and "python -B scripts/phase3_slot_config.py" in _mf133["next_step"]
           and "models folder" in _mf133["next_step"]
           and "failed to load" in _mf133["error"].lower()
           and _mf133.get("details") == "HTTP 500",
           {"local": _down133, "endpoint": _down_ep133, "model_failed": _mf133})
        ck("pass133_ui_markers_present",
           all(x in _html133 for x in (                                       "Overview · Local model room", "New chat", "old chat stays in History",
                                       "id=\"chat-acceptance\"", "id=\"chat-reasoning-note\"", "Add text, code or image files with the Attach button",
                                       "Keep applies a pending change", "opens a whole file", "Settings &gt; Folders",
                                       "Open the graph (Settings &gt; Graph)", "Local models, one front door.",
                                       "id=\"dg-refresh\"", "id=\"theme-example\"", "Download example theme",
                                       "the slot list", "id=\"agents-chat-stop\"", ">Template</span>"))
           and all(x in _app133 for x in ("appendChatChanges", "/api/coding/changes/", "chat-acceptance",
                                           "chat-reasoning-note", "Press New project or Open folder first.",
                                           "large (", "res.restart_note", "agent-", "agents-chat-stop",
                                           "/api/chat/delete", "Stopped by you. The server turn ended",
                                           "on template", "All edited"))
           and "repeat(6, minmax(0, 1fr))" in _css133
           and "themeDownloadExample" in _te133 and "/api/themes/export?id=sepia" in _te133
           and "'Not customized yet'" not in _app133
           and "not customized yet" not in _app133,
           {"html_hits": sum(1 for x in ("New chat", "chat-acceptance", "Download example theme") if x in _html133)})

        # Pass 134: every LFS-tracked DLL is checked as a real file, not a pointer;
        # missing model files warn and the site still starts.
        _lfsp = TEST_DIR / "fake_pointer.dll"
        _lfsp.write_bytes(b"version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 123\n")
        _sb_src = (ROOT / "scripts" / "start_bubba.py").read_text(encoding="utf-8")
        _model_block = _sb_src.split("if model_missing:", 1)[1].split("if not CONFIG.is_file():", 1)[0] if "if model_missing:" in _sb_src else ""
        ck("pass134_lfs_dll_list_and_pointer_refusal",
           len(sb.LFS_DLL_FILES) == 54 and len(set(sb.LFS_DLL_FILES)) == 54
           and all("/" in x and not x.startswith("/") for x in sb.LFS_DLL_FILES)
           and sb.is_lfs_pointer(_lfsp) is True
           and "Git LFS pointer file" in (sb._missing_entry("tool library", _lfsp) or "")
           and sb.tool_files_missing() == []
           and "git lfs install" in _sb_src and "release archives" in _sb_src,
           {"dll_count": len(sb.LFS_DLL_FILES), "missing_now": sb.tool_files_missing()[:3]})
        ck("pass134_start_without_models_warns_and_continues",
           len(sb.model_files_missing()) >= 0
           and "The site still starts" in _model_block and "return 1" not in _model_block
           and "Add Model" in _model_block,
           {"note": _model_block.strip()[:200]})

        fb.FreediveBridge.__init__ = fd_iso_orig_init
        live_data_after = _live_snapshot()
        ck("live_website_data_untouched", live_data_after == live_data_before,
           {"before": len(live_data_before), "after": len(live_data_after)})
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_exception"] = False
    finally:
        if 'fd_iso_orig_init' in locals() and fb.FreediveBridge.__init__ is not fd_iso_orig_init:
            fb.FreediveBridge.__init__ = fd_iso_orig_init
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        if fake_server is not None:
            try:
                fake_server.shutdown()
                fake_server.server_close()
            except Exception:
                pass
        if guard_env_changed:
            if guard_env_prev is None:
                os.environ.pop("BUBBA_BENCHMARK_DATA_DIR", None)
            else:
                os.environ["BUBBA_BENCHMARK_DATA_DIR"] = guard_env_prev
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    res["finished"] = now()
    bool_checks = {k: v for k, v in checks.items() if isinstance(v, bool)}
    res["pass"] = bool(checks) and all(v is True for v in bool_checks.values()) and not res.get("error")
    res["checks_passed"] = sum(1 for v in bool_checks.values() if v is True)
    res["checks_total"] = len(bool_checks)
    res["exit_code"] = 0 if res["pass"] else 1
    lines = [f"=== Launcher check {res['started']} ==="]
    for k, v in checks.items():
        lines.append(f"  {k}: {v}")
    if res.get("error"):
        lines.append("ERROR: " + res["error"])
        lines.append(res.get("traceback", ""))
    lines.append(f"RESULT: {'PASS' if res['pass'] else 'FAIL'} ({res['checks_passed']}/{res['checks_total']})")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
