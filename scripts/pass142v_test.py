#!/usr/bin/env python3
"""Pass 142v tests: startup audit fixes 1-24.

Runs only with temp copies and temp folders under tmp/. Never touches the live
stack ports 8080-8090, never loads a model, never uses the GPU and never runs
training. Writes logs/142v-pass-test.txt and prints one PASS/FAIL line per check.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import bubba_paths as bp  # noqa: E402
import first_start as fs  # noqa: E402
import service_guard as sg  # noqa: E402
import stop_bubba as sb  # noqa: E402
import start_bubba as stb  # noqa: E402
import finetune_service as ft  # noqa: E402
import fetch_trainer_bases as fb  # noqa: E402
import export_trainer_target as ett  # noqa: E402
import export_finetune_model as efm  # noqa: E402
import auto_merge as am  # noqa: E402

TEST_DIR = ROOT / "tmp" / f"_pass142v_test_{os.getpid()}"
OUT_TXT = ROOT / "logs" / "142v-pass-test.txt"
PY = sys.executable


class Results:
    def __init__(self):
        self.rows = []

    def check(self, name, cond, detail=""):
        ok = bool(cond)
        self.rows.append({"ok": ok, "name": name, "detail": str(detail)[:500]})
        print(("[PASS] " if ok else "[FAIL] ") + name + ((" :: " + str(detail)[:500]) if detail and not ok else ""),
              flush=True)

    def passed(self):
        return sum(1 for r in self.rows if r["ok"])

    def total(self):
        return len(self.rows)


res = Results()


def env_clean(**extra):
    env = dict(os.environ)
    for key in ("PYTHONPATH", "BUBBA_FIRST_START_JUST_RAN", "BUBBA_START_LOCK_HELD", "BUBBA_DATA_ROOT",
                "BUBBA_PATHS", "BUBBA_PORT_BASE", "BUBBA_NO_BROWSER", "BUBBA_ROOT"):
        env.pop(key, None)
    env.update({k: str(v) for k, v in extra.items()})
    return env


def run(cmd, cwd=None, env=None, input_text=None, timeout=120):
    return subprocess.run(cmd, cwd=str(cwd or ROOT), env=env, input=input_text, capture_output=True,
                          text=True, timeout=timeout)


def make_tree_copy(name, with_config=True):
    dest = TEST_DIR / name
    (dest / "scripts").mkdir(parents=True, exist_ok=True)
    for p in SCRIPTS.glob("*.py"):
        shutil.copy2(p, dest / "scripts" / p.name)
    if with_config:
        shutil.copytree(ROOT / "config", dest / "config")
    else:
        (dest / "config").mkdir(parents=True, exist_ok=True)
    stale = dest / "config" / "setup.json"
    if stale.exists():
        stale.unlink()
    (dest / "requirements.txt").write_text("# empty temp requirements\n", encoding="utf-8")
    (dest / "logs").mkdir(parents=True, exist_ok=True)
    return dest


# ---------------------------------------------------------------------------
# 1. BLOCKER 1: spaced install path + spaced --models-dir survive the restart
# ---------------------------------------------------------------------------
def test_blocker_spaced_restart():
    inst = make_tree_copy("Bubba App Space")
    home = TEST_DIR / "My Bubba Data Space"
    proc = run([PY, "-B", str(inst / "scripts" / "start_bubba.py"), "--no-browser",
                "--models-dir", str(home)], cwd=inst,
               env=env_clean(BUBBA_PORT_BASE="38080", BUBBA_NO_BROWSER="1"),
               input_text="n\nn\n", timeout=240)
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    res.check("blocker1_spaced_first_start_survives_restart",
              proc.returncode == 1
              and "[FAIL] required tool files are missing" in out
              and "can't open file" not in out.lower()
              and "unrecognized arguments" not in out.lower()
              and "Traceback" not in out,
              f"rc={proc.returncode} tail={out[-500:]}")
    # The same parse on an unspaced control path reaches the same point.
    ctrl = make_tree_copy("BubbaNoSpace")
    proc2 = run([PY, "-B", str(ctrl / "scripts" / "start_bubba.py"), "--no-browser",
                 "--models-dir", str(TEST_DIR / "ctrl-data")], cwd=ctrl,
                env=env_clean(BUBBA_PORT_BASE="38080", BUBBA_NO_BROWSER="1"),
                input_text="n\nn\n", timeout=240)
    out2 = (proc2.stdout or "") + "\n" + (proc2.stderr or "")
    res.check("blocker1_unspaced_control_same_result",
              proc2.returncode == 1 and "[FAIL] required tool files are missing" in out2,
              f"rc={proc2.returncode} tail={out2[-300:]}")


# ---------------------------------------------------------------------------
# 4. HIGH: spaced download script call returns the real exit code
# ---------------------------------------------------------------------------
def test_spaced_download_call():
    inst = TEST_DIR / "Install With Space"
    target = TEST_DIR / "Models Target With Space"
    inst.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    script = inst / "download-bubba.cmd"
    script.write_text("@echo off\r\necho MARKER target=%~1> \"%~dp0marker.txt\"\r\nexit /b 7\r\n",
                      encoding="ascii")
    msgs = []
    old_say = fs.say
    fs.say = lambda text="": msgs.append(str(text))
    try:
        rc = fs.call_download_script(inst, target, launcher="cmd")
    finally:
        fs.say = old_say
    marker = (inst / "marker.txt").read_text(encoding="utf-8", errors="replace") if (inst / "marker.txt").is_file() else ""
    res.check("high4_spaced_download_call_real_exit_code",
              rc == 7 and f"MARKER target={target}" in marker,
              f"rc={rc} marker={marker!r} msgs={msgs[-3:]}")
    inst2 = TEST_DIR / "NoSpaceInstall"
    inst2.mkdir(parents=True, exist_ok=True)
    target2 = TEST_DIR / "NoSpaceModels"
    (inst2 / "download-bubba.cmd").write_text(
        "@echo off\r\necho MARKER target=%~1> \"%~dp0marker.txt\"\r\nexit /b 7\r\n", encoding="ascii")
    msgs2 = []
    fs.say = lambda text="": msgs2.append(str(text))
    try:
        rc2 = fs.call_download_script(inst2, target2, launcher="cmd")
    finally:
        fs.say = old_say
    marker2 = (inst2 / "marker.txt").read_text(encoding="utf-8", errors="replace") if (inst2 / "marker.txt").is_file() else ""
    res.check("high4_unspaced_download_call_control",
              rc2 == 7 and f"MARKER target={target2}" in marker2, f"rc={rc2} marker={marker2!r} msgs={msgs2[-2:]}")


# ---------------------------------------------------------------------------
# 17. MEDIUM: direct first_start.py exits 0 after a successful fresh setup
# ---------------------------------------------------------------------------
def test_first_start_direct_exit():
    inst = make_tree_copy("First Start Direct Space")
    home = TEST_DIR / "Direct Home Space"
    proc = run([PY, "-B", str(inst / "scripts" / "first_start.py"), "--models-dir", str(home)],
               cwd=inst, env=env_clean(BUBBA_PORT_BASE="38080"), input_text="n\nn\n", timeout=240)
    state = {}
    sf = inst / "config" / "setup.json"
    if sf.is_file():
        try:
            state = json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    res.check("med17_first_start_direct_exit_zero",
              proc.returncode == 0 and state.get("first_start_done") is True
              and "Traceback" not in out,
              f"rc={proc.returncode} done={state.get('first_start_done')} tail={out[-400:]}")
    # Unit seam too: main returns 0 when setup just succeeded (status None).
    old = fs.run_if_needed
    fs.run_if_needed = lambda argv=None, **kw: (None, True)
    try:
        rc = fs.main([])
    finally:
        fs.run_if_needed = old
    res.check("med17_main_none_status_returns_zero", rc == 0, f"rc={rc}")


# ---------------------------------------------------------------------------
# 2. BLOCKER 2: dry run starts on a clean install with no weights and no model
# ---------------------------------------------------------------------------
def test_blocker_dry_run():
    root = TEST_DIR / "clean-finetune"
    cfgdir = root / "config"
    cfgdir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "context_min": 4096, "context_max": 262144, "default_context": 4096,
        "models_dir": "models", "local_trainer_command": [PY, "-B", "scripts/finetune_worker.py"],
        "targets": {
            "main_4b": {"title": "Main model (Bubba 4B)", "kind": "causal_lm",
                        "base_hf": str(root / "training" / "base" / "Qwen3.5-4B"),
                        "base_download_bytes": 9319828096,
                        "method": "qlora", "runs_on_pc": True, "context_min": 4096, "context_max": 262144,
                        "default_context": 4096, "dataset_format": "text", "trainer": "bubba_trainer",
                        "export": {"type": "chat_gguf", "title": "GGUF chat model", "implemented": True}},
        },
        "target_trainer_commands": {},
    }
    (cfgdir / "finetune.json").write_text(json.dumps(cfg), encoding="utf-8")
    ds = root / "data.txt"
    ds.write_text("Hello Bubba dry run line one.\nHello dry run line two.\n", encoding="utf-8")
    # Root stays the real repo so the shipped public benchmark guard data is
    # found; only the config/data/runs and missing base weights are in temp.
    svc = ft.FinetuneService(ROOT, root / "data", config_path=cfgdir / "finetune.json")
    t = svc.list_targets()[0]
    res.check("blocker2_clean_target_dry_run_enabled",
              t.get("base_present") is False and t.get("can_start") is True
              and t.get("can_start_dry_run") is True and t.get("can_start_local") is False
              and "weights not downloaded yet" in str(t.get("status")),
              {k: t.get(k) for k in ("base_present", "can_start", "can_start_dry_run", "can_start_local", "status")})
    started = {}
    try:
        started = svc.start_run({"target": "main_4b", "model": "", "dataset": str(ds), "engine": "dry_run",
                                 "context": 4096,
                                 "settings": {"target_steps": 2, "checkpoint_every": 1,
                                              "dry_run_step_delay_ms": 5}})
    except Exception as e:
        started = {"error": f"{type(e).__name__}: {e}"}
    rr = started.get("run") or {}
    rd = Path(rr.get("run_dir") or "")
    prog = {}
    t0 = time.perf_counter()
    while rd.name and time.perf_counter() - t0 < 15:
        try:
            prog = json.loads((rd / "progress.json").read_text(encoding="utf-8"))
        except Exception:
            prog = {}
        if prog.get("state") in ("completed", "failed", "stopped"):
            break
        time.sleep(0.1)
    rjson = {}
    if rd.name and (rd / "run.json").is_file():
        rjson = json.loads((rd / "run.json").read_text(encoding="utf-8"))
    res.check("blocker2_dry_run_without_model_or_weights_runs",
              started.get("ok") is True and rr.get("target") == "main_4b"
              and prog.get("state") == "completed"
              and "dry run, no model" in str((rjson.get("model") or {}).get("path", ""))
              and int((rjson.get("model") or {}).get("bytes") or 0) == 0,
              f"error={started.get('error')} state={prog.get('state')} model={rjson.get('model')}")
    local_err = ""
    try:
        svc.start_run({"target": "main_4b", "model": "", "dataset": str(ds), "engine": "local", "context": 4096})
    except Exception as e:
        local_err = str(e)
    res.check("blocker2_local_still_needs_model", "model" in local_err.lower(), local_err[:240])
    app = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    cfg_blocked = json.loads(json.dumps(cfg))
    cfg_blocked["targets"]["main_4b"]["requires"] = [
        {"module": "definitely_missing_module_xyz", "label": "Test Module"}]
    cfgp2 = cfgdir / "finetune-blocked.json"
    cfgp2.write_text(json.dumps(cfg_blocked), encoding="utf-8")
    svc2 = ft.FinetuneService(ROOT, root / "data", config_path=cfgp2)
    tb = svc2.list_targets()[0]
    res.check("blocker2_missing_base_and_blocker_disables_dry_run_and_label",
              tb.get("base_present") is False and tb.get("can_start") is False
              and tb.get("can_start_dry_run") is False
              and "t.can_start_dry_run === false" in app and "dry run off: " in app,
              {k: tb.get(k) for k in ("base_present", "can_start", "can_start_dry_run", "status", "blockers")})
    res.check("blocker2_ui_button_and_text_use_engine_rules",
              "ftTargetEnabled" in app and "can_start_dry_run" in app and "can_start_local" in app
              and "if (isMain && engId === 'local' && !model)" in app
              and "renderFtTargetInfo();" in app and "ftEngineId()" in app
              and "Dry run needs no model file, no base weights and no GPU" in html
              and "local trainer only; dry run needs no model" in html
              and "ft-dryrun-note" in html,
              "app.js/index.html markers")


# ---------------------------------------------------------------------------
# 3. HIGH: Linux/macOS start/stop claims removed; .sh exits plainly off Windows
# ---------------------------------------------------------------------------
def test_linux_claims_and_wrappers():
    bin_dir = TEST_DIR / "fakebin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    uname = bin_dir / "uname"
    uname.write_text("#!/usr/bin/env bash\necho Linux\n", encoding="utf-8")
    env = env_clean()
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    bash = shutil.which("bash") or "bash"
    p1 = run([bash, str(ROOT / "Start-BubbaAI.sh")], env=env, timeout=30)
    p2 = run([bash, str(ROOT / "Stop-Bubba.sh")], env=env, timeout=30)
    o1 = (p1.stdout or "") + (p1.stderr or "")
    o2 = (p2.stdout or "") + (p2.stderr or "")
    res.check("high3_sh_wrappers_exit_plain_off_windows",
              p1.returncode == 1 and "needs Windows 10 or 11" in o1
              and p2.returncode == 1 and "Stop needs Windows 10 or 11" in o2,
              f"start_rc={p1.returncode} stop_rc={p2.returncode} out={o1[-200:]} / {o2[-200:]}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = (ROOT / "START.md").read_text(encoding="utf-8")
    res.check("high3_docs_no_linux_start_claims",
              "Linux and macOS scripts exist" not in readme
              and "(Linux/macOS, untested)" not in readme
              and "exist for Linux/macOS but are not tested" not in start
              and "Windows 10 or 11 is the only supported platform" in start
              and "BUBBA_PORT_BASE" in start and "38080" in start
              and "no base weights and no GPU" in start,
              "docs wording")


# ---------------------------------------------------------------------------
# 5, 6, 16. MEDIUM: docs/tests for download-later command, HF wiring, 3.15 prompt
# ---------------------------------------------------------------------------
def test_first_start_related():
    src = (SCRIPTS / "first_start.py").read_text(encoding="utf-8")
    res.check("high5_download_later_exact_commands_in_source_and_tests",
              'download-bubba.cmd \\"{target}\\"' in src.replace("'", '"')
              or 'say(f\'  download-bubba.cmd "{target}"\')' in src,
              "command lines present")
    tsrc = (SCRIPTS / "first_start_test.py").read_text(encoding="utf-8")
    res.check("high6_first_start_test_covers_hf_wiring_and_315_prompt",
              "hf_base_root" in tsrc and "hf_targets" in tsrc
              and "requirements_unsupported_python_skips_prompt" in tsrc)
    res.check("med16_python_install_supported_range",
              "def python_install_supported" in src and "(3, 15)" in src
              and "py_supported = python_install_supported()" in src)


# ---------------------------------------------------------------------------
# 7. HIGH: finetune stop fallback tree-kills worker and its child
# ---------------------------------------------------------------------------
def spawn_parent_with_child(child_file, extra_args=None):
    # One line so Windows PowerShell CommandLine output is not cut at a newline.
    code = ("import subprocess,sys,time,pathlib; "
            "p=subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(60)']); "
            "pathlib.Path(sys.argv[-1]).write_text(str(p.pid)); time.sleep(60)")
    args = [PY, "-B", "-c", code] + list(extra_args or []) + [str(child_file)]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.perf_counter()
    cpid = None
    while time.perf_counter() - t0 < 8:
        try:
            cpid = int(Path(child_file).read_text(encoding="utf-8").strip())
            break
        except Exception:
            time.sleep(0.05)
    return proc, cpid


def alive(pid):
    return bool(pid) and sb.pid_alive(int(pid))


def wait_dead(pid, seconds=6.0):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        if not alive(pid):
            return True
        time.sleep(0.1)
    return not alive(pid)


def test_finetune_worker_tree_kill():
    root = TEST_DIR / "ft-control"
    data = root / "data"
    cfgdir = root / "config"
    cfgdir.mkdir(parents=True, exist_ok=True)
    cfg = {"models_dir": "models", "targets": {}, "target_trainer_commands": {}}
    cfgp = cfgdir / "finetune.json"
    cfgp.write_text(json.dumps(cfg), encoding="utf-8")
    svc = ft.FinetuneService(root, data, config_path=cfgp)
    rid = "ft-20261229-010101-abcdef"
    rd = svc.runs_dir / rid
    rd.mkdir(parents=True, exist_ok=True)
    child_file = TEST_DIR / "control-child.pid"
    proc, cpid = spawn_parent_with_child(child_file)
    (rd / "run.json").write_text(json.dumps({
        "format": "bubba-finetune-run-v1", "run_id": rid, "state": "running", "engine": "dry_run",
        "target": "main_4b", "target_steps": 5, "worker_pid": proc.pid, "sessions": [{"session": 1, "state": "running"}],
    }), encoding="utf-8")
    (rd / "progress.json").write_text(json.dumps({"state": "running", "step": 1, "session": 1}),
                                      encoding="utf-8")
    svc._procs[rid] = proc
    out = {}
    try:
        out = svc.control(rid, "stop", wait_s=0.2)
    except Exception as e:
        out = {"error": f"{type(e).__name__}: {e}"}
    parent_dead = proc.poll() is not None or wait_dead(proc.pid)
    child_dead = wait_dead(cpid) if cpid else False
    run_after = json.loads((rd / "run.json").read_text(encoding="utf-8"))
    res.check("high7_finetune_control_tree_kills_worker_and_child",
              out.get("ok") is True and run_after.get("state") == "stopped" and parent_dead and child_dead,
              f"out={out.get('error') or out.get('ok')} parent_dead={parent_dead} child_dead={child_dead} pid={cpid}")
    if alive(proc.pid):
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=8)
        except Exception:
            pass
    if alive(cpid):
        try:
            subprocess.run(["taskkill", "/PID", str(cpid), "/T", "/F"], capture_output=True, timeout=8)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 8, 22. HIGH/MEDIUM: failed kill is not reported as stopped; PID file kept;
# model ports 8081-8083 are checked and report the owner
# ---------------------------------------------------------------------------
def test_stop_kill_failure_and_model_ports():
    proc = subprocess.Popen([PY, "-B", "-c", "import time; time.sleep(60)"])
    old_tk = sb.taskkill_pid
    sb.taskkill_pid = lambda pid, tree=False: 1
    try:
        ok_failed = sb.kill_and_verify(proc.pid, timeout=0.4)
    finally:
        sb.taskkill_pid = old_tk
    still_alive = alive(proc.pid)
    res.check("high8_kill_and_verify_false_when_taskkill_fails_and_pid_alive",
              ok_failed is False and still_alive, f"ok={ok_failed} alive={still_alive}")
    try:
        proc.kill()
        proc.wait(timeout=5)
    except Exception:
        pass

    ch_file = TEST_DIR / "children.json"
    ch_file.write_text(json.dumps({"12345": {"pid": 12345, "port": 18095, "model": "fake-model.gguf"}}),
                       encoding="utf-8")
    saved = {k: getattr(sb, k) for k in ("port_open", "pid_alive", "process_info", "kill_and_verify")}
    sb.port_open = lambda port: False
    sb.pid_alive = lambda pid: True
    sb.process_info = lambda pid: {
        "name": "llama-server.exe", "exe": str(bp.TOOLS / "llama.cpp" / "b13435" / "llama-server.exe"),
        "cmd": "llama-server --model fake-model.gguf"}
    sb.kill_and_verify = lambda pid, tree=False, timeout=6.0: False
    msgs = []
    try:
        cres = sb.stop_memory_children(log=msgs.append, children_file=ch_file)
    finally:
        for k, v in saved.items():
            setattr(sb, k, v)
    kept = json.loads(ch_file.read_text(encoding="utf-8"))
    res.check("high8_failed_child_kill_keeps_record_and_logs_fail",
              len(cres.get("stopped") or []) == 0 and len(cres.get("failed") or []) == 1
              and len(cres.get("refused") or []) == 0
              and "12345" in kept and any("[fail] memory child pid 12345" in m for m in msgs),
              f"result={cres} kept={list(kept)} msgs={msgs[-2:]}")
    saved_child_summary = {k: getattr(sb, k) for k in ("PID_FILE", "stop_saved_finetune_workers",
                                                        "stop_memory_children", "wait_ports_closed")}
    wait_seen = []
    try:
        sb.PID_FILE = TEST_DIR / "no-such-pids.json"
        sb.stop_saved_finetune_workers = lambda log=print: {"stopped": [], "failed": [], "refused": []}
        sb.stop_memory_children = lambda log=print: {"stopped": [], "failed": [
            {"pid": 12345, "port": 18095, "why": "taskkill failed or the process is still alive"}],
            "refused": [], "pruned": []}
        sb.wait_ports_closed = lambda ports, seconds=0: wait_seen.append(seconds)
        child_summary = sb.stop_recorded_processes(log=lambda *_a: None)
    finally:
        for k, v in saved_child_summary.items():
            setattr(sb, k, v)
    res.check("high8_memory_child_failure_reaches_stop_summary",
              any(x.get("pid") == 12345 for x in (child_summary.get("failed") or [])),
              f"summary_failed={child_summary.get('failed')}")
    res.check("high7_stop_waits_for_finetune_shutdown_grace",
              bool(wait_seen) and wait_seen[0] >= 40.0, f"wait_seen={wait_seen}")
    saved_ref = {k: getattr(sb, k) for k in ("PID_FILE", "stop_saved_finetune_workers",
                                              "stop_memory_children", "wait_ports_closed")}
    try:
        sb.PID_FILE = TEST_DIR / "no-such-pids-refused.json"
        sb.stop_saved_finetune_workers = lambda log=print: {
            "stopped": [], "failed": [],
            "refused": [{"name": "finetune_worker", "pid": 22222,
                         "why": "image or --run-dir does not match the saved run"}]}
        sb.stop_memory_children = lambda log=print: {"stopped": [], "failed": [], "refused": [], "pruned": []}
        sb.wait_ports_closed = lambda ports, seconds=0: None
        ref_summary = sb.stop_recorded_processes(log=lambda *_a: None)
    finally:
        for k, v in saved_ref.items():
            setattr(sb, k, v)
    res.check("high8_refused_saved_finetune_worker_reaches_stop_failure",
              any(x.get("pid") == 22222 for x in (ref_summary.get("failed") or [])),
              f"summary_failed={ref_summary.get('failed')}")

    pid_file = TEST_DIR / "pids.json"
    pid_file.write_text(json.dumps({"website": {"pid": 55555}}), encoding="utf-8")
    saved2 = {k: getattr(sb, k) for k in ("PID_FILE", "stop_recorded_processes", "wait_ports_closed",
                                          "port_open", "port_owner")}
    sb.PID_FILE = pid_file
    sb.stop_recorded_processes = lambda log=print: {"failed": [{"name": "website", "pid": 55555}],
                                                    "stopped": [], "refused": []}
    sb.wait_ports_closed = lambda ports, seconds=8.0: None
    sb.port_open = lambda port: int(port) == sg.PORTS["model_4b"]
    sb.port_owner = lambda port: 7777
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rc = sb.main()
    finally:
        for k, v in saved2.items():
            setattr(sb, k, v)
    out = buf.getvalue()
    res.check("high8_med22_main_failure_keeps_pid_file_and_names_model_port_owner",
              rc == 1 and "model-4b:" in out and f"{sg.PORTS['model_4b']} (pid 7777)" in out
              and "records were kept" in out and pid_file.is_file()
              and all(("model-4b", sg.PORTS["model_4b"]) in sb.PORTS for _ in (0,))
              and sg.PORTS["slot"] in sb.ALL_PORTS and sg.PORTS["ornith"] in sb.ALL_PORTS,
              f"rc={rc} out={out[-300:]} pidfile={pid_file.is_file()}")


# ---------------------------------------------------------------------------
# 9, 20. HIGH: fetch_trainer_bases creates the folder; corrupt same-size base
# is removed and redownloaded; bad sha is refused and bad part removed
# ---------------------------------------------------------------------------
def test_fetch_trainer_bases():
    root = TEST_DIR / "fetch-base"
    (root / "config").mkdir(parents=True, exist_ok=True)
    cfg = {
        "hf_base_root": str(root / "My HF Base"),
        "targets": {"main_4b": {"base_url": "https://huggingface.co/Qwen/Qwen3.5-4B",
                                "base_hf": "training/base/Qwen3.5-4B", "base_download_bytes": 9319828096}},
    }
    (root / "config" / "finetune.json").write_text(json.dumps(cfg), encoding="utf-8")
    log = fb.Log(root / "logs" / "test.log")
    old_fetch = fb.fetch_json
    fb.fetch_json = lambda url, timeout=60: (_ for _ in ()).throw(RuntimeError("stop-after-mkdir"))
    err = ""
    try:
        fb.check_target(cfg, "main_4b", root, False, log)
    except Exception as e:
        err = str(e)
    finally:
        fb.fetch_json = old_fetch
    bdir = root / "My HF Base" / "training" / "base" / "Qwen3.5-4B"
    res.check("high9_fetch_trainer_bases_creates_folder_using_hf_root",
              "stop-after-mkdir" in err and bdir.is_dir(), f"err={err} dir={bdir.is_dir()}")
    p_chk = run([PY, "-B", str(SCRIPTS / "fetch_trainer_bases.py"), "--root", str(root),
                 "--targets", "main_4b", "--check-only", "--log", str(root / "logs" / "check.log")],
                timeout=60)
    out_chk = (p_chk.stdout or "") + (p_chk.stderr or "")
    res.check("high9_check_only_fails_cleanly_without_manifest",
              p_chk.returncode == 1 and "no manifest.json" in out_chk and "Traceback" not in out_chk,
              f"rc={p_chk.returncode} out={out_chk[-300:]}")

    payload = {"data": b"GOODGOOD"}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            data = self.server.payload["data"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.payload = payload
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    port = srv.server_address[1]
    old_url = fb.FILE_URL
    fb.FILE_URL = f"http://127.0.0.1:{port}/{{repo}}/{{rev}}/{{path}}"
    good = b"GOODGOOD"
    good_sha = hashlib.sha256(good).hexdigest()
    dl = TEST_DIR / "downloads"
    dl.mkdir(parents=True, exist_ok=True)
    d1 = dl / "model.safetensors"
    d1.write_bytes(b"BADBAD!!")
    msgs = []
    try:
        action = fb.download_one("Qwen/Qwen3.5-4B", "rev1", "model.safetensors", str(d1), len(good),
                                 fb.Log(dl / "1.log"), expected_sha=good_sha)
    except Exception as e:
        action = f"ERR {type(e).__name__}: {e}"
    res.check("high20_corrupt_same_size_existing_file_removed_and_redownloaded",
              action == "downloaded" and d1.is_file() and d1.read_bytes() == good,
              f"action={action} bytes={d1.read_bytes() if d1.is_file() else None}")
    payload["data"] = b"EVILBAD!"
    d2 = dl / "bad.safetensors"
    d2.write_bytes(b"BADBAD!!")
    err2 = ""
    try:
        fb.download_one("Qwen/Qwen3.5-4B", "rev1", "bad.safetensors", str(d2), len(good),
                        fb.Log(dl / "2.log"), expected_sha=good_sha)
    except Exception as e:
        err2 = str(e)
    res.check("high20_bad_downloaded_sha_refused_and_bad_part_removed",
              "sha256 mismatch" in err2 and not d2.exists() and not Path(str(d2) + ".part").exists(),
              f"err={err2[:200]} dest={d2.exists()} part={Path(str(d2) + '.part').exists()}")
    fb.FILE_URL = old_url
    srv.shutdown()
    srv.server_close()


# ---------------------------------------------------------------------------
# 10. HIGH: fetch_public_benchmarks checks pyarrow before downloads and finds
# <data_root>/python-packages
# ---------------------------------------------------------------------------
def test_fetch_public_benchmarks():
    root = TEST_DIR / "bench-clean"
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    for name in ("fetch_public_benchmarks.py", "public_suites.py", "bubba_paths.py"):
        shutil.copy2(SCRIPTS / name, root / "scripts" / name)
    (root / "config").mkdir(parents=True, exist_ok=True)
    paths = root / "config" / "paths.json"
    paths.write_text(json.dumps({"root": "."}), encoding="utf-8")
    env = env_clean(BUBBA_PATHS=str(paths))
    proc = run([PY, "-S", "-B", str(root / "scripts" / "fetch_public_benchmarks.py"), "--only", "hmmt"],
               cwd=root, env=env, timeout=60)
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    res.check("high10_pyarrow_checked_before_download_with_plain_message",
              proc.returncode != 0 and "pyarrow is not installed" in out
              and not (root / "benchmarks" / "vendor").exists()
              and not (root / "benchmarks" / "data").exists(),
              f"rc={proc.returncode} out={out[-300:]}")

    root2 = TEST_DIR / "bench-data-root"
    (root2 / "scripts").mkdir(parents=True, exist_ok=True)
    for name in ("fetch_public_benchmarks.py", "public_suites.py", "bubba_paths.py"):
        shutil.copy2(SCRIPTS / name, root2 / "scripts" / name)
    (root2 / "config").mkdir(parents=True, exist_ok=True)
    data = root2 / "chosen"
    pkg = data / "python-packages"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "pyarrow.py").write_text("FAKE = True\n", encoding="utf-8")
    paths2 = root2 / "config" / "paths.json"
    paths2.write_text(json.dumps({"root": ".", "data_root": str(data)}), encoding="utf-8")
    code = ("import sys\n"
            f"sys.path.insert(0, r'{root2 / 'scripts'}')\n"
            "import fetch_public_benchmarks as f\n"
            "f.require_pyarrow()\n"
            "print('PYARROW_OK', 'pyarrow' in sys.modules)\n"
            f"print('PATH_OK', any(r'{pkg}'.lower() == str(p).lower() for p in sys.path))\n")
    proc2 = run([PY, "-S", "-B", "-c", code], cwd=root2,
                env=env_clean(BUBBA_PATHS=str(paths2)), timeout=60)
    out2 = (proc2.stdout or "") + (proc2.stderr or "")
    res.check("high10_data_root_python_packages_on_sys_path",
              proc2.returncode == 0 and "PYARROW_OK True" in out2 and "PATH_OK True" in out2,
              f"rc={proc2.returncode} out={out2[-300:]}")


# ---------------------------------------------------------------------------
# 11, 12. MEDIUM: fail-fast start, single-instance lock, atomic PID write
# ---------------------------------------------------------------------------
def test_start_failfast_and_lock():
    pid_file = TEST_DIR / "start-pids.json"
    log_dir = TEST_DIR / "start-logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = TEST_DIR / "llama-swap.yaml"
    cfg_file.write_text("models: {}\n", encoding="utf-8")
    saved = {k: getattr(stb, k) for k in ("PID_FILE", "LOGS", "CONFIG", "tool_files_missing",
                                         "model_files_missing", "announce_website", "healthy",
                                         "wait_health", "subprocess")}
    saved_sb = {k: getattr(sb, k) for k in ("taskkill_pid",)}
    saved_sg = {k: getattr(sg, k) for k in ("port_open", "port_owner", "service_healthy")}
    stb.PID_FILE = pid_file
    stb.LOGS = log_dir
    stb.CONFIG = cfg_file
    stb.tool_files_missing = lambda: []
    stb.model_files_missing = lambda: []
    opened = []
    stb.announce_website = lambda *a, **k: opened.append(True)
    stb.healthy = lambda port, name: False
    sg.service_healthy = lambda port, name, timeout=1.0: False
    sg.port_open = lambda port: int(port) == sg.SERVICE_PORTS["memory"]
    sg.port_owner = lambda port: 4321
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rc = stb.main(["--no-browser"])
    finally:
        for k, v in saved_sg.items():
            setattr(sg, k, v)
    out = buf.getvalue()
    res.check("med11_busy_port_fails_fast_before_announce",
              rc == 1 and "is already in use by pid 4321" in out and not opened
              and "refusing to continue" not in out,
              f"rc={rc} out={out[-300:]} opened={opened}")
    # Health failure: the started child is stopped again, later services skipped.
    class FakeProc:
        pid = 9999
        def poll(self):
            return None
    killed = []
    stb.healthy = lambda port, name: False
    sg.port_open = lambda port: False
    sg.port_owner = lambda port: None
    stb.subprocess = SimpleNamespace(Popen=lambda *a, **k: FakeProc(),
                                     CREATE_NO_WINDOW=0, STDOUT=subprocess.STDOUT)
    stb.wait_health = lambda *a, **k: False
    sb.taskkill_pid = lambda pid, tree=False: (killed.append((pid, tree)) or 0)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rc2 = stb.main(["--no-browser"])
    finally:
        for k, v in saved.items():
            setattr(stb, k, v)
        for k, v in saved_sb.items():
            setattr(sb, k, v)
        for k, v in saved_sg.items():
            setattr(sg, k, v)
    out2 = buf.getvalue()
    res.check("med11_failed_health_stops_started_child_and_skips_announce",
              rc2 == 1 and (9999, True) in killed and not opened
              and "did not answer /health" in out2,
              f"rc={rc2} killed={killed} opened={opened} out={out2[-300:]}")
    # Lock: one holder wins; a live holder blocks the second; release removes.
    lock = TEST_DIR / "start.lock"
    env_saved = os.environ.pop("BUBBA_START_LOCK_HELD", None)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            first = stb.acquire_start_lock(lock)
            second = stb.acquire_start_lock(lock)
        stb.release_start_lock(lock)
    finally:
        if env_saved is not None:
            os.environ["BUBBA_START_LOCK_HELD"] = env_saved
    saved_load_paths = stb.bp.load_paths
    stb.bp.load_paths = lambda *a, **k: (ROOT, {"logs": TEST_DIR / "chosen-logs"}, {})
    try:
        dyn_lock = stb.start_lock_path()
    finally:
        stb.bp.load_paths = saved_load_paths
    dlock = TEST_DIR / "direct-first-start.lock"
    direct_called = []
    saved_stb_lock = stb.start_lock_path
    saved_fs_run = fs.run_if_needed
    stb.start_lock_path = lambda: dlock
    fs.run_if_needed = lambda argv=None, **kw: (direct_called.append(1) or (None, True))
    try:
        dlock.write_text(str(os.getpid()), encoding="utf-8")
        rc_direct_blocked = fs.main([])
        dlock.unlink(missing_ok=True)
        rc_direct_ok = fs.main([])
    finally:
        stb.start_lock_path = saved_stb_lock
        fs.run_if_needed = saved_fs_run
    res.check("med12_start_lock_blocks_overlapping_start_and_releases",
              first is True and second is False and not lock.exists()
              and "already starting or running" in buf.getvalue()
              and str(dyn_lock).replace("\\", "/").endswith("chosen-logs/bubba-start.lock")
              and rc_direct_blocked == 1 and rc_direct_ok == 0 and len(direct_called) == 1
              and not dlock.exists(),
              f"first={first} second={second} exists={lock.exists()} dyn={dyn_lock} "
              f"direct={rc_direct_blocked}/{rc_direct_ok} called={len(direct_called)} out={buf.getvalue()[-200:]}")
    old_pid_file = stb.PID_FILE
    stb.PID_FILE = TEST_DIR / "atomic-pids.json"
    try:
        stb.write_pids({"memory": {"pid": 1}})
        atomic_ok = json.loads(stb.PID_FILE.read_text(encoding="utf-8")).get("memory", {}).get("pid") == 1
        leftovers = list(TEST_DIR.glob("atomic-pids.json.tmp-*"))
    finally:
        stb.PID_FILE = old_pid_file
    res.check("med12_write_pids_atomic_no_tmp_left", atomic_ok and not leftovers,
              f"atomic={atomic_ok} leftovers={leftovers}")


# ---------------------------------------------------------------------------
# 13. MEDIUM: FreeDive LFS DLLs do not block when FreeDive is off
# ---------------------------------------------------------------------------
def test_lfs_freedive():
    tools = TEST_DIR / "fake-tools"
    for rel in stb.LFS_DLL_FILES:
        p = tools / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if rel.startswith("freedive/"):
            p.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 123\n",
                         encoding="utf-8")
        else:
            p.write_bytes(b"MZ" + b"0" * 64)
    for rel in ("llama.cpp/b13435/llama-server.exe", "llama-swap/v284/llama-swap.exe"):
        p = tools / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"MZ" + b"0" * 64)
    saved_dirs = stb.DIRS
    saved_enabled = stb.freedive_enabled
    stb.DIRS = dict(stb.DIRS, tools=tools)
    try:
        stb.freedive_enabled = lambda: False
        off_missing = stb.tool_files_missing()
        stb.freedive_enabled = lambda: True
        on_missing = stb.tool_files_missing()
    finally:
        stb.DIRS = saved_dirs
        stb.freedive_enabled = saved_enabled
    start = (ROOT / "START.md").read_text(encoding="utf-8")
    res.check("med13_freedive_lfs_pointers_skipped_when_off_and_documented",
              off_missing == [] and len(on_missing) == 21
              and all("Git LFS pointer file" in x for x in on_missing)
              and "FreeDive vendor DLLs are needed only while" in start
              and "links above" not in start and "git lfs pull" in start,
              f"off={len(off_missing)} on={len(on_missing)}")


# ---------------------------------------------------------------------------
# 14. MEDIUM: export chain uses configured models_dir
# ---------------------------------------------------------------------------
def test_export_models_dir():
    root = TEST_DIR / "export-root"
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    cfg = {
        "training_python": PY, "models_dir": "My Models/out",
        "targets": {"main_4b": {"title": "Main", "base_hf": "training/base/Qwen3.5-4B",
                                "export": {"type": "chat_gguf", "title": "GGUF chat model",
                                           "implemented": True}}},
    }
    (root / "config" / "finetune.json").write_text(json.dumps(cfg), encoding="utf-8")
    rd = root / "run"
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "run.json").write_text(json.dumps({"target": "main_4b", "run_id": "ft-20261229-010101-abcdef",
                                             "base_hf": "training/base/Qwen3.5-4B",
                                             "checkpoints_dir": str(rd / "checkpoints")}),
                                 encoding="utf-8")
    want = root / "My Models" / "out"
    cap = []
    old_run = am.subprocess.run
    am.subprocess.run = lambda cmd, **kw: (cap.append(list(cmd)) or SimpleNamespace(returncode=1, stdout="", stderr="x"))
    try:
        am.default_exporter(root, rd)
    finally:
        am.subprocess.run = old_run
    flat = " ".join(cap[0]) if cap else ""
    src_efm = (SCRIPTS / "export_finetune_model.py").read_text(encoding="utf-8")
    res.check("med14_export_chain_reads_and_passes_models_dir",
              ett.configured_models_dir(root) == want
              and efm.configured_models_dir(root) == want
              and "--models-dir" in flat and str(want) in flat
              and 'default=str(configured_models_dir())' in src_efm,
              f"ett={ett.configured_models_dir(root)} efm={efm.configured_models_dir(root)} cmd={flat[-220:]}")


# ---------------------------------------------------------------------------
# 15. MEDIUM: normalize_folder refuses drive roots and system/profile roots
# ---------------------------------------------------------------------------
def test_normalize_folder():
    good = TEST_DIR / "normal folder"
    got = fs.normalize_folder(str(good), ROOT)
    res.check("med15_normal_folder_still_allowed", Path(got).resolve() == good.resolve(), str(got))
    if os.name == "nt":
        bad = ["C:\\", "C:\\Windows", "C:\\Windows\\System32", "C:\\Program Files",
               "C:\\Program Files\\Mine", "C:\\ProgramData", "C:\\Users", str(Path.home())]
        refused = []
        for value in bad:
            try:
                fs.normalize_folder(value, ROOT)
                refused.append((value, "ACCEPTED"))
            except fs.SetupError:
                pass
        allowed_inside_home = ""
        try:
            allowed_inside_home = str(fs.normalize_folder(str(Path.home() / "BubbaAllowedTest"), ROOT))
        except Exception as e:
            allowed_inside_home = f"ERR {e}"
        res.check("med15_system_and_profile_roots_refused_normal_subfolder_allowed",
                  not refused and allowed_inside_home.lower().endswith("bubbaallowedtest"),
                  f"refused={refused} inside_home={allowed_inside_home}")
    else:
        res.check("med15_system_and_profile_roots_refused_normal_subfolder_allowed", True, "POSIX host")


# ---------------------------------------------------------------------------
# 18. MEDIUM: phase1-download.sh retired; runtime-ready target relative;
# hardcoded PC test extended
# ---------------------------------------------------------------------------
def test_retired_download_and_hardcoded():
    rp = ROOT / "tools" / "freedive" / "vendor" / "venv" / "runtime-ready.json"
    target = json.loads(rp.read_text(encoding="utf-8")).get("target", "") if rp.is_file() else ""
    proc = run([PY, "-B", str(SCRIPTS / "no_hardcoded_pc_test.py")], timeout=120)
    out = (proc.stdout or "") + (proc.stderr or "")
    res.check("med18_phase1_removed_runtime_ready_relative_hardcoded_check_extended",
              not (ROOT / "scripts" / "phase1-download.sh").exists()
              and target == "tools/freedive/vendor/venv"
              and proc.returncode == 0 and "2b shipped files have no hard-coded author work path" in out
              and "no_hardcoded_pc_test: 5/5 checks passed" in out,
              f"target={target!r} rc={proc.returncode} tail={out[-200:]}")


# ---------------------------------------------------------------------------
# 19. MEDIUM: one port base moves all 11 ports, config generator and services
# ---------------------------------------------------------------------------
def test_port_base():
    out_yaml = TEST_DIR / "shifted-llama-swap.yaml"
    env = env_clean(BUBBA_PORT_BASE="38080")
    p1 = run([PY, "-B", str(SCRIPTS / "phase3_slot_config.py"), "--out", str(out_yaml)], env=env,
             timeout=120)
    ytext = out_yaml.read_text(encoding="utf-8") if out_yaml.is_file() else ""
    res.check("med19_phase3_generates_shifted_stack_and_keeps_shipped_configs_valid",
              p1.returncode == 0 and "--port 38081" in ytext and "proxy: http://127.0.0.1:38083" in ytext
              and "#   38084 memory service" in ytext and "#   38089 Website" in ytext
              and '"port": 38084' in (p1.stdout or "") and '"slot_port": 38082' in (p1.stdout or "")
              and '"ornith_port": 38083' in (p1.stdout or ""),
              f"rc={p1.returncode} tail={(p1.stdout or '')[-200:]} {(p1.stderr or '')[-200:]}")
    code = r'''
import json, sys
sys.path.insert(0, r"%s")
import service_guard as sg
import memory_service as ms
import website_service as ws
import freedive_service as fd
import start_bubba as stb
svc = {"port": 8084}
models = {"embed": {"port": 8085}, "rerank": {"port": 8086}}
ms.apply_port_base(svc, models)
ups = ws.port_base_upstreams({"llama_swap": "http://127.0.0.1:8080", "memory": "http://127.0.0.1:8084",
                              "jspace": "http://127.0.0.1:8087", "graph": "http://127.0.0.1:8088"})
shifted = stb.port_base_config_text("--port 8080\nproxy: http://127.0.0.1:8081\nother 9000\n")
refuse = False
try:
    fd.pick_port(None, override=38080)
except SystemExit:
    refuse = True
print(json.dumps({
    "ports": sg.PORTS, "active": sg.PORT_BASE_ACTIVE,
    "ok_default": sg.port_ok("memory", 8084), "ok_shift": sg.port_ok("memory", 38084),
    "bad": sg.port_ok("memory", 8085),
    "mem": svc, "models": {k: v["port"] for k, v in models.items()},
    "ups": ups, "fd_forbid_38080": 38080 in fd.FORBIDDEN_PORTS,
    "fd_forbid_8080": 8080 in fd.FORBIDDEN_PORTS, "fd_allow_38090": 38090 not in fd.FORBIDDEN_PORTS,
    "fd_pick": fd.pick_port(None, override=38090), "fd_refuse": refuse,
    "shifted": shifted,
}))
''' % str(SCRIPTS)
    p2 = run([PY, "-S", "-B", "-c", code], env=env, timeout=60)
    try:
        info = json.loads((p2.stdout or "").splitlines()[-1]) if p2.returncode == 0 else {}
    except Exception:
        info = {}
    ports = info.get("ports") or {}
    res.check("med19_port_base_shifts_services_children_upstreams_freedive_and_runtime_config",
              p2.returncode == 0
              and info.get("active") is True and ports.get("llama_swap") == 38080
              and ports.get("model_4b") == 38081 and ports.get("slot") == 38082
              and ports.get("ornith") == 38083 and ports.get("memory") == 38084
              and ports.get("memory_embed") == 38085 and ports.get("memory_rerank") == 38086
              and ports.get("jspace") == 38087 and ports.get("graph") == 38088
              and ports.get("website") == 38089 and ports.get("freedive") == 38090
              and info.get("ok_default") is True and info.get("ok_shift") is True and info.get("bad") is False
              and (info.get("mem") or {}).get("port") == 38084
              and (info.get("models") or {}).get("embed") == 38085
              and (info.get("models") or {}).get("rerank") == 38086
              and (info.get("ups") or {}).get("llama_swap") == "http://127.0.0.1:38080"
              and (info.get("ups") or {}).get("memory") == "http://127.0.0.1:38084"
              and (info.get("ups") or {}).get("jspace") == "http://127.0.0.1:38087"
              and (info.get("ups") or {}).get("graph") == "http://127.0.0.1:38088"
              and info.get("fd_forbid_38080") is True and info.get("fd_forbid_8080") is True
              and info.get("fd_allow_38090") is True and info.get("fd_pick") == 38090
              and info.get("fd_refuse") is True
              and "--port 38080" in str(info.get("shifted")) and "127.0.0.1:38081" in str(info.get("shifted"))
              and "other 9000" in str(info.get("shifted")),
              f"rc={p2.returncode} info={json.dumps(info)[:500]} err={(p2.stderr or '')[-200:]}")
    default_out = TEST_DIR / "default-out-test.yaml"
    code_def = r'''
import os, sys
from pathlib import Path
sys.path.insert(0, r"%s")
import phase3_slot_config as p3
out = Path(r"%s")
p3.DEFAULT_OUT = out
p3.validate = lambda path: (0, "ok")
sys.argv = ["phase3_slot_config.py"]
p3.main()
''' % (str(SCRIPTS), str(default_out))
    p3 = run([PY, "-S", "-B", "-c", code_def], env=env, timeout=120)
    dtext = default_out.read_text(encoding="utf-8") if default_out.is_file() else ""
    res.check("med19_default_out_keeps_shipped_config_on_default_ports",
              p3.returncode == 0 and "--port 8081" in dtext and "#   8080 llama-swap" in dtext
              and "#   8089 Website" in dtext and "38080" not in dtext and "38081" not in dtext,
              f"rc={p3.returncode} out={(p3.stdout or '')[-200:]} err={(p3.stderr or '')[-300:]}")
    code_overlap = r'''
import json, re, sys
sys.path.insert(0, r"%s")
import start_bubba as stb
src = " ".join(str(p) for p in range(8080, 8091)) + " 18080 38080"
out = stb.port_base_config_text(src)
print(json.dumps({"nums": re.findall(r"\d+", out)}))
''' % str(SCRIPTS)
    p4 = run([PY, "-S", "-B", "-c", code_overlap], env=env_clean(BUBBA_PORT_BASE="8085"), timeout=60)
    try:
        onums = (json.loads((p4.stdout or "").splitlines()[-1]) if p4.returncode == 0 else {}).get("nums") or []
    except Exception:
        onums = []
    want_nums = [str(p) for p in range(8085, 8096)] + ["18080", "38080"]
    out_ov = TEST_DIR / "overlap-8085.yaml"
    p6 = run([PY, "-B", str(SCRIPTS / "phase3_slot_config.py"), "--out", str(out_ov)],
             env=env_clean(BUBBA_PORT_BASE="8085"), timeout=120)
    ovtext = out_ov.read_text(encoding="utf-8") if out_ov.is_file() else ""
    res.check("med19_overlapping_base_rewrites_ports_once",
              p4.returncode == 0 and onums == want_nums
              and p6.returncode == 0 and "--port 8086" in ovtext
              and "proxy: http://127.0.0.1:8088" in ovtext
              and "#   8089 memory service" in ovtext and "#   8094 Website" in ovtext,
              f"rc={p4.returncode}/{p6.returncode} nums={onums} "
              f"err={(p4.stderr or '')[-200:]} gen={(p6.stdout or '')[-200:]} {(p6.stderr or '')[-200:]}")
    order_dir = TEST_DIR / "portbase-start-order"
    (order_dir / "logs").mkdir(parents=True, exist_ok=True)
    (order_dir / "llama-swap.yaml").write_text(
        "--port 8080\nproxy: http://127.0.0.1:8081\n#   8080 llama-swap\n#   8089 Website\n", encoding="utf-8")
    code_order = r'''
import json, sys
from pathlib import Path
sys.path.insert(0, r"%s")
import start_bubba as stb
import bubba_paths as bp
tmp = Path(r"%s")
stb.CONFIG = tmp / "llama-swap.yaml"
stb.bp.CONFIG = tmp
stb.LOGS = tmp / "logs"
stb.PID_FILE = tmp / "pids.json"
stb.SERVICES = [("probe", "scripts/probe.py", [], 38099, "probe")]
stb.tool_files_missing = lambda: []
stb.model_files_missing = lambda: []
stb.write_pids = lambda *a, **kw: None
stb.healthy = lambda *a, **kw: False
stb.sg.port_open = lambda *a, **kw: False
seen = []
class StopNow(Exception):
    pass
def fake_popen(*a, **kw):
    p = tmp / "llama-swap.portbase.yaml"
    seen.append(p.is_file() and "--port 38080" in p.read_text(encoding="utf-8"))
    raise StopNow()
stb.subprocess.Popen = fake_popen
try:
    stb.main(["--no-browser"])
except StopNow:
    pass
p = tmp / "llama-swap.portbase.yaml"
print(json.dumps({"seen": seen, "exists": p.is_file(),
                  "text": p.read_text(encoding="utf-8") if p.is_file() else ""}))
''' % (str(SCRIPTS), str(order_dir))
    p5 = run([PY, "-S", "-B", "-c", code_order], env=env_clean(BUBBA_PORT_BASE="38080"), timeout=60)
    try:
        oinfo = json.loads((p5.stdout or "").splitlines()[-1]) if p5.returncode == 0 else {}
    except Exception:
        oinfo = {}
    res.check("med19_start_writes_shifted_config_before_services",
              p5.returncode == 0 and oinfo.get("seen") == [True] and oinfo.get("exists") is True
              and "#   38080 llama-swap" in str(oinfo.get("text")) and "#   38089 Website" in str(oinfo.get("text")),
              f"rc={p5.returncode} info={str(oinfo)[:300]} err={(p5.stderr or '')[-300:]}")


# ---------------------------------------------------------------------------
# 21. MEDIUM: stop scans saved fine-tune runs, checks image and --run-dir,
# tree-kills the worker and saves the run as stopped
# ---------------------------------------------------------------------------
def test_stop_saved_finetune_worker():
    data = TEST_DIR / "saved-ft-data"
    rd = data / "finetune" / "runs" / "ft-pass142v"
    rd.mkdir(parents=True, exist_ok=True)
    child_file = TEST_DIR / "saved-ft-child.pid"
    proc, cpid = spawn_parent_with_child(child_file, extra_args=["--run-dir", str(rd)])
    (rd / "run.json").write_text(json.dumps({
        "format": "bubba-finetune-run-v1", "run_id": "ft-pass142v", "state": "running",
        "worker_pid": proc.pid, "sessions": [{"session": 1, "state": "running"}],
    }), encoding="utf-8")
    (rd / "progress.json").write_text(json.dumps({"state": "running", "step": 2}), encoding="utf-8")
    old_dirs = sb._website_data_dirs
    sb._website_data_dirs = lambda: [data]
    msgs = []
    try:
        fres = sb.stop_saved_finetune_workers(log=msgs.append)
    finally:
        sb._website_data_dirs = old_dirs
    parent_dead = proc.poll() is not None or wait_dead(proc.pid)
    child_dead = wait_dead(cpid) if cpid else False
    run_after = json.loads((rd / "run.json").read_text(encoding="utf-8"))
    prog_after = json.loads((rd / "progress.json").read_text(encoding="utf-8"))
    res.check("med21_saved_finetune_worker_tree_stopped_and_marked_stopped",
              len(fres.get("stopped") or []) == 1 and parent_dead and child_dead
              and run_after.get("state") == "stopped" and prog_after.get("state") == "stopped"
              and any("[stop] fine-tune worker pid" in m for m in msgs),
              f"res={fres} parent_dead={parent_dead} child_dead={child_dead} run={run_after.get('state')}")
    # A foreign process whose command line lacks --run-dir is refused, not killed.
    rd2 = data / "finetune" / "runs" / "ft-pass142v-foreign"
    rd2.mkdir(parents=True, exist_ok=True)
    decoy = subprocess.Popen([PY, "-B", "-c", "import time; time.sleep(60)"])
    (rd2 / "run.json").write_text(json.dumps({
        "format": "bubba-finetune-run-v1", "run_id": "ft-pass142v-foreign", "state": "running",
        "worker_pid": decoy.pid, "sessions": [{"session": 1, "state": "running"}],
    }), encoding="utf-8")
    sb._website_data_dirs = lambda: [data]
    msgs2 = []
    try:
        fres2 = sb.stop_saved_finetune_workers(log=msgs2.append)
    finally:
        sb._website_data_dirs = old_dirs
    res.check("med21_worker_without_matching_run_dir_refused",
              len(fres2.get("refused") or []) == 1 and alive(decoy.pid)
              and "not the recorded fine-tune worker" in " ".join(msgs2),
              f"res={fres2} alive={alive(decoy.pid)}")
    try:
        decoy.kill()
        decoy.wait(timeout=5)
    except Exception:
        pass
    if alive(proc.pid):
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    if alive(cpid):
        subprocess.run(["taskkill", "/PID", str(cpid), "/T", "/F"], capture_output=True)


# ---------------------------------------------------------------------------
# 23. MEDIUM: vision Pillow check sees <data_root>/python-packages
# ---------------------------------------------------------------------------
def test_pillow_package_dirs():
    def make(root, with_pil, make_pkg=True):
        (root / "config").mkdir(parents=True, exist_ok=True)
        if make_pkg:
            (root / "data" / "python-packages").mkdir(parents=True, exist_ok=True)
        if with_pil:
            (root / "data" / "python-packages" / "PIL").mkdir(parents=True, exist_ok=True)
            (root / "data" / "python-packages" / "PIL" / "__init__.py").write_text("", encoding="utf-8")
        (root / "config" / "paths.json").write_text(json.dumps({"root": ".", "data_root": "data"}),
                                                     encoding="utf-8")
        base = root / "hf" / "vision"
        base.mkdir(parents=True, exist_ok=True)
        (base / "config.json").write_text("{}", encoding="utf-8")
        (base / "model.safetensors").write_bytes(b"0" * 64)
        cfg = {
            "models_dir": "models", "local_trainer_command": [PY, "-B", "scripts/finetune_worker.py"],
            "targets": {"vision_4b": {"title": "Vision projector", "kind": "vision_projector",
                                      "base_hf": "hf/vision", "base_download_bytes": 0,
                                      "method": "projector_sft", "runs_on_pc": True,
                                      "context_min": 128, "context_max": 1024, "default_context": 256,
                                      "dataset_format": "image", "trainer": "bubba_vision_trainer",
                                      "requires": [{"module": "PIL", "label": "Pillow"}],
                                      "export": {"type": "mmproj_gguf", "title": "mmproj", "implemented": True}}},
            "target_trainer_commands": {"vision_4b": [PY, "-B", "scripts/finetune_worker.py"]},
        }
        (root / "config" / "finetune.json").write_text(json.dumps(cfg), encoding="utf-8")
        svc = ft.FinetuneService(root, root / "data", config_path=root / "config" / "finetune.json")
        return svc.list_targets()[0]

    with_pil = make(TEST_DIR / "pillow-yes", True)
    without = make(TEST_DIR / "pillow-no", False, make_pkg=False)
    res.check("med23_pillow_found_in_data_root_python_packages_and_missing_detected",
              not with_pil.get("blockers") and with_pil.get("can_start_local") is True
              and with_pil.get("status") == "ready"
              and any("Pillow" in b for b in (without.get("blockers") or []))
              and without.get("can_start_local") is False,
              f"with={with_pil.get('blockers')}/{with_pil.get('status')} "
              f"without={without.get('blockers')}/{without.get('status')}")


# ---------------------------------------------------------------------------
# 24. MEDIUM: vault note gives the real start/stop and Settings > Fine-tuner
# ---------------------------------------------------------------------------
def test_vault_note():
    note = (ROOT / "vault" / "60 Website" / "Trainer Website.md").read_text(encoding="utf-8")
    res.check("med24_vault_note_current_start_stop_and_settings_finetuner",
              "Start-BubbaAI.cmd" in note and "Stop-Bubba.cmd" in note
              and "Settings > Fine-tuner" in note and "not top-level tabs" in note
              and "Start-TrainWebsite.cmd" not in note)
    res.check("med24_vault_note_no_stale_phase8_clean_stop_instruction",
              "The Phase 8 clean-stop script" not in note
              and "phase8_clean_stop.py` is old Phase 8 history" in note)


# ---------------------------------------------------------------------------
# 5/6 detail: run first_start_test real suite for decline command + HF wiring
# ---------------------------------------------------------------------------
def test_first_start_suite():
    proc = run([PY, "-B", str(SCRIPTS / "first_start_test.py")], timeout=180)
    out = (proc.stdout or "") + (proc.stderr or "")
    res.check("high5_high6_first_start_test_suite_includes_new_assertions",
              proc.returncode == 0 and "RESULT: PASS (26/26)" in out
              and "requirements_unsupported_python_skips_prompt" in out,
              f"rc={proc.returncode} tail={out[-300:]}")


def main():
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for name, fn in (
            ("blocker1", test_blocker_spaced_restart),
            ("spaced_download", test_spaced_download_call),
            ("direct_first_start", test_first_start_direct_exit),
            ("blocker2", test_blocker_dry_run),
            ("linux_wrappers", test_linux_claims_and_wrappers),
            ("first_start_related", test_first_start_related),
            ("worker_tree_kill", test_finetune_worker_tree_kill),
            ("stop_failure_ports", test_stop_kill_failure_and_model_ports),
            ("fetch_trainer_bases", test_fetch_trainer_bases),
            ("fetch_public_benchmarks", test_fetch_public_benchmarks),
            ("start_failfast_lock", test_start_failfast_and_lock),
            ("lfs_freedive", test_lfs_freedive),
            ("export_models_dir", test_export_models_dir),
            ("normalize_folder", test_normalize_folder),
            ("retired_download", test_retired_download_and_hardcoded),
            ("port_base", test_port_base),
            ("saved_finetune_worker", test_stop_saved_finetune_worker),
            ("pillow_package_dirs", test_pillow_package_dirs),
            ("vault_note", test_vault_note),
            ("first_start_suite", test_first_start_suite),
        ):
            try:
                fn()
            except Exception:
                res.check(f"{name}_unhandled_error", False, traceback.format_exc()[-500:])
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"]
                     + ((" :: " + r["detail"]) if (r["detail"] and not r["ok"]) else ""))
    summary = f"pass142v_test: {res.passed()}/{res.total()} checks passed"
    lines.append(summary)
    text = "\n".join(lines)
    print(summary)
    try:
        OUT_TXT.write_text(text + "\n", encoding="utf-8")
    except Exception:
        pass
    return 0 if res.passed() == res.total() else 1


if __name__ == "__main__":
    sys.exit(main())
