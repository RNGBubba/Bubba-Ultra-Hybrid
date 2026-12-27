#!/usr/bin/env python3
"""Pass 104b FreeDive runtime test (light; no screen, no mouse, no window).

Checks the vendored runtime and wheels, the offline install, /health
runtime_ready, and the real helper self-check:
  1. the vendored wheels are present and pinned to requirements-freedive.txt;
  2. the embeddable Python 3.12 and working venv are present;
  3. install-offline.sh works with no internet in a temp folder under
     data/freedive/tmp;
  4. /health reports runtime_ready false when the runtime or browser path is
     missing and true when both are present (also on the real config);
  5. the real helper self-check imports FreeDive's modules and lists the
     detected browser;
  6. its data paths stay inside data/freedive;
  7. nothing is left under the real system-drive user profile.
No screenshot is taken, no mouse or keyboard input is sent, no FreeDive window
is opened. Writes logs/pass104b-freedive-runtime-test.txt and .json.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import freedive_service as fs  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass104b-freedive-runtime-test.txt"
OUT_JSON = LOGS / "pass104b-freedive-runtime-test.json"
VENDOR = ROOT / "tools" / "freedive" / "vendor"
WHEELS = VENDOR / "wheels"
REQS = VENDOR / "requirements-freedive.txt"
VENV_PY = VENDOR / "venv" / "python.exe"
DATA_FD = ROOT / "data" / "freedive"
TMP_BASE = DATA_FD / "tmp"
TEST_DIR = TMP_BASE / f"_runtime_test_{os.getpid()}"


class Results:
    def __init__(self):
        self.rows = []
        self.t0 = time.perf_counter()

    def check(self, name, ok, detail=""):
        self.rows.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        return bool(ok)

    def passed(self):
        return sum(1 for r in self.rows if r["ok"])

    def total(self):
        return len(self.rows)


def free_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if 1024 <= port <= 65535 and port not in fs.FORBIDDEN_PORTS:
            return port
    raise RuntimeError("no free test port")


def read_reqs():
    pins = {}
    for raw in REQS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, ver = line.split("==", 1)
        pins[name.strip().lower()] = ver.strip()
    return pins


def norm(name):
    return re.sub(r"[-_.]+", "_", name.lower())


def health(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def start_service(cfg, tag):
    cfg_path = TEST_DIR / f"{tag}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    port = free_port()
    svc = fs.FreediveService(cfg_path, port=port)
    svc.port = port
    svc.port_file.write_text(str(port), encoding="utf-8")
    server = sg.LocalHTTPServer(("127.0.0.1", port), fs.make_handler(svc))
    th = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    th.start()
    return svc, server, port


def profile_snapshot():
    home = Path(os.path.expanduser("~"))
    known = [home / ".freedive", home / "AppData" / "Roaming" / "FreeDive",
             home / "AppData" / "Local" / "FreeDive", home / ".cache" / "pip",
             home / "AppData" / "Local" / "pip", home / "AppData" / "Roaming" / "pip"]
    snap = {str(p): p.exists() for p in known}
    named = []
    for base in (home, home / "AppData" / "Roaming", home / "AppData" / "Local"):
        try:
            for p in base.iterdir():
                if "freedive" in p.name.lower() and "recent" not in str(p).lower():
                    named.append(str(p))
        except OSError:
            pass
    snap["__named__"] = sorted(named)
    return snap


def run_helper_selfcheck(svc):
    proc = subprocess.run(
        [str(svc.python_exe), "-B", str(svc.helper_script)],
        input=json.dumps({"op": "selfcheck"}) + "\n",
        capture_output=True, text=True, timeout=25, cwd=str(ROOT), env=svc._env())
    lines = [ln for ln in (proc.stdout or "").strip().splitlines() if ln.strip()]
    reply = json.loads(lines[0]) if lines else {"ok": False, "error": "no reply"}
    return reply, proc


def main():
    res = Results()
    servers = []
    services = []
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        before_profile = profile_snapshot()

        # 1. Wheels present and pinned.
        pins = read_reqs()
        wheel_files = sorted(p.name for p in WHEELS.glob("*") if p.is_file())
        missing_pins = []
        bad_tags = []
        for name, ver in pins.items():
            matches = [f for f in wheel_files
                       if f.lower().startswith(norm(name) + "-" + ver + "-") and f.endswith(".whl")]
            if not matches:
                missing_pins.append(f"{name}=={ver}")
        for f in wheel_files:
            if not f.endswith(".whl"):
                bad_tags.append(f)
            elif "win_amd64" in f and not ("cp312" in f or "abi3" in f):
                bad_tags.append(f)
        pywin = [f for f in wheel_files if f.lower().startswith("pywin32-312-")]
        wheels_ok = (not missing_pins and not bad_tags and len(wheel_files) >= len(pins)
                     and bool(pywin))
        res.check("1 vendored wheels present and pinned for cp312 win_amd64",
                  wheels_ok, f"pins={len(pins)} wheels={len(wheel_files)} missing={missing_pins} "
                             f"bad={bad_tags[:3]}")

        # 2. Embeddable Python and working venv.
        embed_ok = (VENDOR / "python" / "python.exe").is_file() and (VENDOR / "venv" / "python.exe").is_file()
        ready_json = VENDOR / "venv" / "runtime-ready.json"
        ver_proc = subprocess.run([str(VENV_PY), "-B", "-c", "import sys; print(sys.version.split()[0])"],
                                  capture_output=True, text=True, timeout=15)
        venv_ver = (ver_proc.stdout or "").strip()
        venv_ok = embed_ok and venv_ver == "3.12.10" and ready_json.is_file()
        res.check("2 vendored embeddable Python 3.12 and venv present", venv_ok,
                  f"python={venv_ver} ready={ready_json.is_file()}")

        # 3. Offline install in a temp folder under data/freedive/tmp.
        tmp_venv = TEST_DIR / "venv"
        env = dict(os.environ)
        env.update({"PIP_INDEX_URL": "http://127.0.0.1:1/simple", "PIP_EXTRA_INDEX_URL": "http://127.0.0.1:1/simple",
                    "TMP": str(TEST_DIR), "TEMP": str(TEST_DIR)})
        bash_exe = shutil.which("bash") or "bash"
        inst = subprocess.run([bash_exe, str(VENDOR / "install-offline.sh"), str(tmp_venv)],
                              capture_output=True, text=True, timeout=180, env=env, cwd=str(ROOT))
        inst_tail = ((inst.stdout or "") + (inst.stderr or ""))[-300:]
        tmp_py = tmp_venv / "python.exe"
        tmp_imp = subprocess.run(
            [str(tmp_py), "-B", "-c",
             "import sys; sys.path.insert(0, r'" + str(ROOT / "tools" / "freedive" / "src") + "'); "
             "from freedive.clock import SessionClock; from freedive.commands import parse_line; "
             "from freedive.act.backend import live_backend; from freedive.act.executor import Executor; "
             "from freedive.capture.backends import make_backend; "
             "from freedive.capture.displays import pick_display; "
             "from freedive.capture.gate import encode_jpeg; print('FREEDIVE_IMPORTS_OK')"],
            capture_output=True, text=True, timeout=25)
        install_ok = (inst.returncode == 0 and tmp_py.is_file()
                      and (tmp_venv / "runtime-ready.json").is_file()
                      and "FREEDIVE_IMPORTS_OK" in (tmp_imp.stdout or "")
                      and str(TEST_DIR).replace("\\", "/").lower().startswith(str(DATA_FD).replace("\\", "/").lower()))
        res.check("3 offline install works in temp folder under data/freedive/tmp", install_ok,
                  f"exit={inst.returncode} imports={tmp_imp.returncode} tail={inst_tail[-120:]}")

        # Prepare a temp data folder and a dummy browser file for the service checks.
        fd_data = TEST_DIR / "data" / "freedive"
        for sub in ("home", "cache", "tmp", "models", "shots"):
            (fd_data / sub).mkdir(parents=True, exist_ok=True)
        dummy_browser = TEST_DIR / "browser.exe"
        dummy_browser.write_bytes(b"MZ")

        base_cfg = {
            "installHome": str(ROOT / "tools" / "freedive"),
            "pythonExe": str(VENV_PY),
            "helperScript": str(ROOT / "scripts" / "freedive_helper.py"),
            "dataDir": str(fd_data),
            "homeDir": str(fd_data / "home"),
            "cacheDir": str(fd_data / "cache"),
            "tempDir": str(fd_data / "tmp"),
            "modelsDir": str(fd_data / "models"),
            "shotsDir": str(fd_data / "shots"),
            "denyListFile": str(TEST_DIR / "deny.json"),
            "browserPath": str(dummy_browser),
            "browserCandidates": [],
            "portCandidates": [8090, 8091, 8092],
            "idleStopS": 60,
        }
        (TEST_DIR / "deny.json").write_text('{"drives": [], "folders": [], "paths": []}', encoding="utf-8")

        # 4a. Missing runtime -> runtime_ready false.
        bad_cfg = dict(base_cfg)
        bad_cfg["pythonExe"] = str(TEST_DIR / "missing-python.exe")
        svc, srv, port = start_service(bad_cfg, "bad-runtime")
        services.append(svc)
        servers.append(srv)
        h_bad = health(port)
        false_ok = h_bad.get("runtime_ready") is False
        svc.shutdown()
        srv.shutdown()
        srv.server_close()
        services.remove(svc)
        servers.remove(srv)

        # 4b. Missing browser -> runtime_ready false.
        bad_browser_cfg = dict(base_cfg)
        bad_browser_cfg["browserPath"] = str(TEST_DIR / "missing-browser.exe")
        svc, srv, port = start_service(bad_browser_cfg, "bad-browser")
        services.append(svc)
        servers.append(srv)
        h_nobrow = health(port)
        false_browser_ok = h_nobrow.get("runtime_ready") is False
        svc.shutdown()
        srv.shutdown()
        srv.server_close()
        services.remove(svc)
        servers.remove(srv)

        # 4c. Good runtime + browser setting -> runtime_ready true (flip).
        svc, srv, port = start_service(base_cfg, "good")
        services.append(svc)
        servers.append(srv)
        h_good = health(port)
        good_ok = (h_good.get("runtime_ready") is True
                   and h_good.get("browser_path") == str(dummy_browser))
        res.check("4 /health flips to runtime_ready only with imports and browser path",
                  false_ok and false_browser_ok and good_ok,
                  f"missing_runtime={false_ok} missing_browser={false_browser_ok} "
                  f"good={good_ok} browser={h_good.get('browser_path')}")

        # 5 & 6. Real helper self-check: imports succeed, browser listed, paths inside data/freedive.
        reply, proc = run_helper_selfcheck(svc)
        imports_ok = (reply.get("ok") is True and isinstance(reply.get("imports"), list)
                      and len(reply["imports"]) == 7 and bool(reply.get("version")))
        browser_listed = reply.get("browser") == str(dummy_browser)
        shots = list((fd_data / "shots").glob("*"))
        no_shot = not shots and "self-check only" in str(reply.get("note") or "")
        res.check("5 self-check imports FreeDive modules and lists detected browser",
                  imports_ok and browser_listed and no_shot,
                  f"ok={reply.get('ok')} imports={len(reply.get('imports') or [])} "
                  f"browser={reply.get('browser')} shots={len(shots)} err={reply.get('error')}")

        data_dir = str(fd_data.resolve())
        paths = reply.get("data_paths") or {}
        inside = bool(reply.get("data_paths_inside")) and bool(paths)
        for _k, v in paths.items():
            try:
                Path(v).resolve().relative_to(Path(data_dir))
            except Exception:
                inside = False
        res.check("6 self-check data paths are inside data/freedive", inside, f"paths={sorted(paths.keys())}")

        # 4d. Real config: /health runtime_ready true with the vendored runtime and a real browser.
        real_cfg_path = ROOT / "config" / "freedive.json"
        real_cfg = json.loads(real_cfg_path.read_text(encoding="utf-8"))
        real_py = ROOT / real_cfg.get("pythonExe", "")
        real_svc, real_srv, real_port = start_service(real_cfg, "real-config")
        services.append(real_svc)
        servers.append(real_srv)
        h_real = health(real_port)
        real_ok = (real_py.is_file() and h_real.get("runtime_ready") is True
                   and bool(h_real.get("browser_path")))
        res.check("4b real config /health runtime_ready true with browser resolved",
                  real_ok, f"runtime_ready={h_real.get('runtime_ready')} "
                           f"browser={h_real.get('browser_path')}")
        real_svc.shutdown()
        real_srv.shutdown()
        real_srv.server_close()
        services.remove(real_svc)
        servers.remove(real_srv)

        # 7. Nothing under the real profile changed; helper env points inside data/freedive.
        env_map = svc._env()
        env_inside = all(str(env_map.get(k, "")).replace("\\", "/").lower().startswith(data_dir.replace("\\", "/").lower())
                         for k in ("FREEDIVE_DATA_DIR", "FREEDIVE_HOME", "FREEDIVE_CACHE_DIR", "FREEDIVE_TMP_DIR",
                                   "FREEDIVE_MODELS_DIR", "FREEDIVE_SHOTS_DIR", "HOME", "USERPROFILE",
                                   "APPDATA", "LOCALAPPDATA", "TMP", "TEMP"))
        after_profile = profile_snapshot()
        profile_ok = before_profile == after_profile
        res.check("7 nothing left under the user profile and helper env stays in data/freedive",
                  profile_ok and env_inside,
                  f"profile_same={profile_ok} env_inside={env_inside} "
                  f"named={after_profile.get('__named__')}")

    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])
    finally:
        for svc in list(services):
            try:
                svc.shutdown()
            except Exception:
                pass
        for srv in list(servers):
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"] +
                     ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"freedive_runtime_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
    lines.append(summary)
    out = "\n".join(lines)
    print(out)
    try:
        OUT_TXT.write_text(out + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps({"ok": res.passed() == res.total(), "passed": res.passed(),
                                        "total": res.total(), "elapsed_s": elapsed, "checks": res.rows},
                                       indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("log write failed:", e)
    return 0 if res.passed() == res.total() else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
