#!/usr/bin/env python3
"""Pass 104 FreeDive test with a fake helper (light; no screen, no real input).

Runs the real FreediveService and FreediveBridge against
scripts/freedive_fake_helper.py on a free temp loopback port outside 8080-8089
with a temp data folder. It proves the eight embedded checks from the tests
audit, plus licence and config sanity:
  1. toggle off blocks every call and the helper is never started;
  2. toggle on needs consent, then allows a call;
  3. offline returns a clear "FreeDive is off" error;
  4. screenshot returns a picture id, URL and JPEG bytes on disk;
  5. click and type reach the fake helper with the exact coordinates and text;
  6. approval modes: ask waits for Keep and sends nothing on Undo; ask_once
     allows the same kind again; auto runs at once;
  7. the deny list blocks a protected drive or folder in bridge, service and
     helper before any call is sent;
  8. stop releases held input first and reports stopped and confirmed, and
     nothing writes outside the configured data/freedive folder or the real
     user profile.
  Pass 142c adds checks 12a to 12f: saved on and consent survive a clean
  shutdown, a crash (new bridge with no shutdown), an offline helper and the
  model stop tool; only the user's off action clears consent; a fresh install
  with no saved file starts off; a saved on without consent stays off; and the
  online model stop tool releases held input without clearing state.

Writes logs/pass104-freedive-test.txt and logs/pass104-freedive-test.json.
"""
import hashlib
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import freedive_bridge as fb  # noqa: E402
import freedive_service as fs  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass104-freedive-test.txt"
OUT_JSON = LOGS / "pass104-freedive-test.json"
TEST_DIR = bp.TEMP / f"_freedive_test_{os.getpid()}"
DATA_DIR = TEST_DIR / "data"
FD_DIR = DATA_DIR / "freedive"
DENY_FILE = TEST_DIR / "deny-list.json"
CONFIG_FILE = TEST_DIR / "freedive.json"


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


def file_tree(base, skip=None):
    out = set()
    base = Path(base)
    if not base.exists():
        return out
    skip = Path(skip).resolve() if skip else None
    for p in base.rglob("*"):
        try:
            if p.is_file():
                rp = p.resolve()
                if skip and (rp == skip or skip in rp.parents):
                    continue
                out.add(str(rp))
        except OSError:
            continue
    return out


def read_fake_log(path):
    if not Path(path).is_file():
        return []
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def main():
    res = Results()
    server = None
    svc = None
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        DENY_FILE.write_text(json.dumps({
            "drives": ["Q:"],
            "folders": ["Secret Vault", "Private Ledger"],
            "paths": [],
        }), encoding="utf-8")

        port = free_port()
        fake_log = FD_DIR / "fake-helper.log"
        cfg = {
            "installHome": str(ROOT / "tools" / "freedive"),
            "dataDir": str(FD_DIR),
            "homeDir": str(FD_DIR / "home"),
            "cacheDir": str(FD_DIR / "cache"),
            "tempDir": str(FD_DIR / "tmp"),
            "modelsDir": str(FD_DIR / "models"),
            "shotsDir": str(FD_DIR / "shots"),
            "denyListFile": str(DENY_FILE),
            "pythonExe": sys.executable,
            "helperScript": str(ROOT / "scripts" / "freedive_fake_helper.py"),
            "portCandidates": [port],
            "idleStopS": 60,
            "helperTimeoutS": 10,
            "callTimeoutS": 8,
            "screenshotMaxEdge": 1280,
            "maxShotBytes": 400000,
            "maxActionsPerTurn": 20,
            "requireWholeScreenConsent": True,
            "browserCandidates": [
                str(Path(os.environ.get("PROGRAMFILES") or ".") / "Microsoft/Edge/Application/msedge.exe"),
                str(Path(os.environ.get("PROGRAMFILES") or ".") / "Google/Chrome/Application/chrome.exe"),
                str(Path(os.environ.get("PROGRAMFILES") or ".") / "BraveSoftware/Brave-Browser/Application/brave.exe"),
            ],
        }
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        before_outside = file_tree(TEST_DIR, skip=FD_DIR)
        real_home = Path(os.path.expanduser("~"))
        profile_checks = [real_home / ".freedive", real_home / "AppData" / "Roaming" / "FreeDive",
                          real_home / "AppData" / "Local" / "FreeDive", real_home / ".cache" / "freedive",
                          real_home / ".config" / "freedive"]
        profile_before = {str(p): p.exists() for p in profile_checks}

        # Start the real loopback service with the fake helper.
        svc = fs.FreediveService(CONFIG_FILE, port=port)
        svc.port = port
        svc.port_file.write_text(str(port), encoding="utf-8")
        server = sg.LocalHTTPServer(("127.0.0.1", port), fs.make_handler(svc))
        th = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        th.start()

        bridge = fb.FreediveBridge(ROOT, DATA_DIR, config_path=CONFIG_FILE)
        bridge_sentinel = []

        # 1. Off by default: every call is blocked and the helper is not started.
        calls_off = [
            ("freedive_screenshot", {}),
            ("freedive_click", {"x": 10, "y": 20}),
            ("freedive_type", {"text": "hello"}),
            ("freedive_key", {"name": "enter"}),
            ("freedive_open", {"target": "notepad"}),
            ("freedive_stop", {}),
        ]
        off_errors = []
        for name, args in calls_off:
            out = bridge.dispatch(name, args, chat_id="c1", message_id="m0", acceptance="auto")
            off_errors.append((name, out.get("ok"), out.get("error") or ""))
        off_ok = all(o[1] is False and "FreeDive is off" in o[2] for o in off_errors) and not fake_log.exists()
        res.check("1 toggle off blocks every call and helper never starts", off_ok,
                  "errors=" + str([(o[0], o[2][:30]) for o in off_errors]) + f" log_exists={fake_log.exists()}")

        # 2. Turning on needs consent; without it it is refused; with it the call is allowed.
        refused = False
        try:
            bridge.toggle({"on": True})
        except ValueError as e:
            refused = "consent" in str(e).lower()
        st = bridge.toggle({"on": True, "consent": True, "whole_screen_consent": True, "model": "auto"})
        shot = bridge.dispatch("freedive_screenshot", {}, chat_id="c1", message_id="m1", acceptance="auto")
        on_ok = refused and st.get("on") is True and st.get("whole_screen_consent") is True and shot.get("ok") is True
        res.check("2 toggle on requires consent then allows a call", on_ok,
                  f"refused_without_consent={refused} on={st.get('on')} shot_ok={shot.get('ok')}")

        # 4. Screenshot returns a picture id, URL and real bytes on disk.
        shot_id = shot.get("shot_id") or ""
        shot_path = FD_DIR / "shots" / f"{shot_id}.jpg"
        shot_bytes = shot_path.read_bytes() if shot_path.is_file() else b""
        shot_ok = (shot.get("ok") is True and len(shot_id) >= 8 and shot.get("url") == f"/api/freedive/shot?id={shot_id}"
                   and shot_bytes[:2] == b"\xff\xd8" and len(shot_bytes) > 20 and shot.get("bytes") == len(shot_bytes))
        res.check("4 screenshot returns picture id, url and JPEG bytes", shot_ok,
                  f"id={shot_id} bytes={len(shot_bytes)} url={shot.get('url')}")

        # 5. Click and type reach the fake helper with exact coordinates and text.
        ck = bridge.dispatch("freedive_click", {"x": 321, "y": 654, "button": "left", "count": 1},
                             chat_id="c1", message_id="m2", acceptance="auto")
        tp = bridge.dispatch("freedive_type", {"text": "Hello FreeDive 123!"},
                             chat_id="c1", message_id="m2", acceptance="auto")
        logs = read_fake_log(fake_log)
        click_rows = [r for r in logs if r.get("op") == "click" and r.get("x") == 321 and r.get("y") == 654]
        type_rows = [r for r in logs if r.get("op") == "type" and r.get("text") == "Hello FreeDive 123!"]
        ct_ok = ck.get("ok") is True and tp.get("ok") is True and bool(click_rows) and bool(type_rows)
        res.check("5 click and type reach fake helper with exact coords and text", ct_ok,
                  f"click_ok={ck.get('ok')} type_ok={tp.get('ok')} click_logs={len(click_rows)} type_logs={len(type_rows)}")

        # 6. Approval: ask waits for Keep; Undo sends nothing; ask_once allows same kind again.
        n_before = len(read_fake_log(fake_log))
        pend = bridge.dispatch("freedive_click", {"x": 7, "y": 8}, chat_id="ask-chat",
                               message_id="m-ask", acceptance="ask")
        n_after_pending = len(read_fake_log(fake_log))
        ask_ok = (pend.get("ok") is True and pend.get("pending_approval") is True
                  and bool(pend.get("change_id")) and n_after_pending == n_before)
        kept = bridge.keep(pend.get("change_id") or "")
        n_after_keep = len(read_fake_log(fake_log))
        click_after_keep = [r for r in read_fake_log(fake_log) if r.get("op") == "click" and r.get("x") == 7 and r.get("y") == 8]
        pend2 = bridge.dispatch("freedive_type", {"text": "undo me"}, chat_id="ask-chat",
                                message_id="m-ask", acceptance="ask")
        undone = bridge.undo(pend2.get("change_id") or "")
        type_after_undo = [r for r in read_fake_log(fake_log) if r.get("op") == "type" and r.get("text") == "undo me"]
        approval_ok = (ask_ok and kept.get("ok") is True and n_after_keep == n_after_pending + 1
                       and bool(click_after_keep) and undone.get("ok") is True and not type_after_undo)
        # ask_once: first screenshot of this chat pends; after Keep, the next one runs at once.
        p_once = bridge.dispatch("freedive_click", {"x": 11, "y": 12}, chat_id="once-chat",
                                 message_id="m-once", acceptance="ask_once")
        k_once = bridge.keep(p_once.get("change_id") or "")
        n_after_once = len(read_fake_log(fake_log))
        p_once2 = bridge.dispatch("freedive_click", {"x": 13, "y": 14}, chat_id="once-chat",
                                  message_id="m-once2", acceptance="ask_once")
        n_after_once2 = len(read_fake_log(fake_log))
        once_ok = (p_once.get("pending_approval") is True and k_once.get("ok") is True
                   and p_once2.get("ok") is True and not p_once2.get("pending_approval")
                   and n_after_once2 == n_after_once + 1)
        res.check("6 approval ask waits, Keep sends once, Undo sends nothing, ask_once re-allows",
                  approval_ok and once_ok,
                  f"ask={ask_ok} kept={kept.get('ok')} undone={undone.get('ok')} ask_once={once_ok}")

        # 7. Deny list blocks protected drive and folder in bridge, service and helper.
        n_before_deny = len(read_fake_log(fake_log))
        d_drive = bridge.dispatch("freedive_open", {"target": "Q:\\Secret Vault\\notes.txt"}, chat_id="c1",
                                  message_id="m3", acceptance="auto")
        d_folder = bridge.dispatch("freedive_type", {"text": "open Secret Vault please"}, chat_id="c1",
                                   message_id="m3", acceptance="auto")
        d_service = svc.call_tool("freedive_open", {"target": "Q:\\anything"})
        helper_env = svc._env()
        helper_env["FREEDIVE_DENY_FILE"] = str(DENY_FILE)
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "freedive_helper.py")],
                              input=json.dumps({"op": "open", "target": "Private Ledger"}) + "\n",
                              capture_output=True, text=True, timeout=15, env=helper_env, cwd=str(ROOT))
        try:
            d_helper = json.loads((proc.stdout or "").strip().splitlines()[0])
        except Exception:
            d_helper = {"ok": True, "error": "no reply"}
        n_after_deny = len(read_fake_log(fake_log))
        deny_ok = (d_drive.get("ok") is False and "deny list" in (d_drive.get("error") or "")
                   and d_folder.get("ok") is False and "deny list" in (d_folder.get("error") or "")
                   and d_service.get("ok") is False and "deny list" in (d_service.get("error") or "")
                   and n_after_deny == n_before_deny)
        res.check("7 deny list blocks protected drive/folder in bridge and service", deny_ok,
                  f"drive={d_drive.get('error')} folder={d_folder.get('error')} service={d_service.get('error')} "
                  f"helper_ok={d_helper.get('ok')} helper_err={d_helper.get('error')} new_fake_logs={n_after_deny - n_before_deny}")
        res.check("7b deny list also enforced inside the helper", d_helper.get("ok") is False,
                  f"helper_reply={str(d_helper)[:120]}")

        # 8a. Stop releases held input first and confirms stopped.
        k1 = bridge.dispatch("freedive_key", {"name": "hold:shift"}, chat_id="c1", message_id="m4", acceptance="auto")
        k2 = bridge.dispatch("freedive_key", {"name": "hold:ctrl"}, chat_id="c1", message_id="m4", acceptance="auto")
        stopped = bridge.stop()
        logs_after = read_fake_log(fake_log)
        stop_rows = [r for r in logs_after if r.get("op") == "stop"]
        held_ok = (k1.get("ok") is True and k2.get("ok") is True and stopped.get("ok") is True
                   and stopped.get("stopped") is True and stopped.get("confirmed") is True
                   and "shift" in (stopped.get("released") or []) and "ctrl" in (stopped.get("released") or [])
                   and stopped.get("on") is False and bool(stop_rows))
        res.check("8 stop releases held input first and reports stopped + confirmed", held_ok,
                  f"released={stopped.get('released')} stopped={stopped.get('stopped')} confirmed={stopped.get('confirmed')}")

        # 3. Offline shows the clear error (service missing, then runtime missing).
        off_bridge = fb.FreediveBridge(ROOT, TEST_DIR / "offdata", config_path=CONFIG_FILE)
        off_bridge.toggle({"on": True, "consent": True, "whole_screen_consent": True})
        # Point the offline bridge at a missing service folder using its own config.
        off_cfg = dict(cfg)
        off_cfg["dataDir"] = str(TEST_DIR / "offdata" / "freedive")
        off_cfg["shotsDir"] = str(TEST_DIR / "offdata" / "freedive" / "shots")
        off_path = TEST_DIR / "off-freedive.json"
        off_path.write_text(json.dumps(off_cfg), encoding="utf-8")
        off_bridge2 = fb.FreediveBridge(ROOT, TEST_DIR / "offdata", config_path=off_path)
        off_bridge2.toggle({"on": True, "consent": True, "whole_screen_consent": True})
        off_shot = off_bridge2.dispatch("freedive_screenshot", {}, chat_id="off", message_id="moff", acceptance="auto")
        nr_cfg = dict(cfg)
        nr_base = TEST_DIR / "noruntime" / "freedive"
        nr_cfg.update({"dataDir": str(nr_base), "homeDir": str(nr_base / "home"),
                       "cacheDir": str(nr_base / "cache"), "tempDir": str(nr_base / "tmp"),
                       "modelsDir": str(nr_base / "models"), "shotsDir": str(nr_base / "shots")})
        nr_path = TEST_DIR / "nr-freedive.json"
        nr_path.write_text(json.dumps(nr_cfg), encoding="utf-8")
        no_runtime_svc = fs.FreediveService(nr_path, port=port, python_exe=TEST_DIR / "missing-python.exe")
        no_runtime = no_runtime_svc.call_tool("freedive_screenshot", {})
        offline_ok = (off_shot.get("ok") is False and "FreeDive is off" in (off_shot.get("error") or "")
                      and no_runtime.get("ok") is False and "FreeDive is off" in (no_runtime.get("error") or ""))
        res.check("3 offline shows the clear FreeDive is off error", offline_ok,
                  f"service_missing={off_shot.get('error')} | runtime_missing={no_runtime.get('error')}")

        # 8b. Real helper (freedive package absent) fails plainly and writes nothing to the real profile.
        fake_home = TEST_DIR / "fake-profile"
        fake_home.mkdir(parents=True, exist_ok=True)
        env = {
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "PATH": os.environ.get("PATH", ""),
            "FREEDIVE_DATA_DIR": str(FD_DIR),
            "FREEDIVE_HOME": str(FD_DIR / "home"),
            "FREEDIVE_CACHE_DIR": str(FD_DIR / "cache"),
            "FREEDIVE_TMP_DIR": str(FD_DIR / "tmp"),
            "FREEDIVE_DENY_FILE": str(DENY_FILE),
            "HOME": str(fake_home),
            "USERPROFILE": str(fake_home),
            "APPDATA": str(fake_home),
            "LOCALAPPDATA": str(fake_home / "cache"),
            "TMP": str(fake_home / "tmp"),
            "TEMP": str(fake_home / "tmp"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        (fake_home / "tmp").mkdir(parents=True, exist_ok=True)
        (fake_home / "cache").mkdir(parents=True, exist_ok=True)
        proc2 = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "freedive_helper.py")],
                               input=json.dumps({"op": "shot", "max_edge": 640}) + "\n",
                               capture_output=True, text=True, timeout=20, env=env, cwd=str(ROOT))
        try:
            real_reply = json.loads((proc2.stdout or "").strip().splitlines()[0])
        except Exception:
            real_reply = {"ok": True, "error": "no reply"}
        real_ok = real_reply.get("ok") is False and "FreeDive is off" in (real_reply.get("error") or "")
        res.check("8b real helper without the vendored runtime fails plainly, no silent dry-run", real_ok,
                  f"reply={str(real_reply)[:160]}")

        # One fake helper call with a fake HOME must leave the real profile untouched.
        env3 = dict(env)
        env3["FREEDIVEFAKE_LOG"] = str(FD_DIR / "fake-profile-log.jsonl")
        env3["FREEDIVE_HOME"] = str(FD_DIR / "home")
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "freedive_fake_helper.py")],
                       input=json.dumps({"op": "shot"}) + "\n", capture_output=True, text=True, timeout=15,
                       env=env3, cwd=str(ROOT))
        profile_after = {str(p): p.exists() for p in profile_checks}
        outside_after = file_tree(TEST_DIR, skip=FD_DIR)
        new_outside = sorted(outside_after - before_outside)
        # The test's own config/deny/fake-profile files live in TEST_DIR outside FD_DIR by design; the
        # helper and service must not add new files there.
        allowed_test_files = {str(CONFIG_FILE.resolve()), str(DENY_FILE.resolve()), str(off_path.resolve()),
                              str(nr_path.resolve())}
        skip_prefixes = [str(fake_home.resolve()) + os.sep,
                         str((TEST_DIR / "offdata").resolve()) + os.sep,
                         str((TEST_DIR / "noruntime").resolve()) + os.sep]
        helper_outside = [p for p in new_outside
                          if not any(p.startswith(pre) for pre in skip_prefixes)
                          and p not in allowed_test_files]
        no_profile_writes = profile_after == profile_before
        fake_home_files = [p for p in fake_home.rglob("*") if p.is_file()]
        nothing_outside = not helper_outside and not fake_home_files
        res.check("8c nothing writes under the real profile or outside data/freedive", no_profile_writes and nothing_outside,
                  f"profile_changed={profile_after != profile_before} outside_new={helper_outside[:4]} "
                  f"fake_home_files={fake_home_files[:4]}")

        # Licence and config sanity.
        lic = ROOT / "LICENSES" / "FreeDive-LICENSE.txt"
        lic_bytes = lic.read_bytes() if lic.is_file() else b""
        lic_sha = hashlib.sha256(lic_bytes).hexdigest()
        lic_lines = len(lic_bytes.decode("utf-8", "replace").splitlines())
        real_cfg = json.loads((ROOT / "config" / "freedive.json").read_text(encoding="utf-8"))
        real_cfg_ok = (
            lic_sha == "4a94ff2b78478e348d7d3b6e34c4c780e23e9f53fbeb572bb71aa3c7d77f54fb"
            and lic_lines == 46
            and all(str(real_cfg.get(k, "")).replace("\\", "/").startswith("data/freedive")
                    for k in ("dataDir", "homeDir", "cacheDir", "tempDir", "modelsDir", "shotsDir"))
            and not (set(int(p) for p in real_cfg.get("portCandidates") or []) & set(fs.FORBIDDEN_PORTS))
            and "browserPath" in real_cfg
            and len(real_cfg.get("browserCandidates") or []) >= 3
            and str(real_cfg.get("denyListFile") or "").replace("\\", "/") == "config/computer-scope.json"
        )
        res.check("9 licence copy SHA-256 and 46 lines; config data paths and ports safe", real_cfg_ok,
                  f"sha={lic_sha} lines={lic_lines}")

        # Port guard and one-session rule.
        guard_port_ok = False
        try:
            fs.pick_port([8089])
        except SystemExit:
            guard_port_ok = True
        except Exception:
            guard_port_ok = False
        picked = fs.pick_port([free_port()])
        bridge.toggle({"on": True, "consent": True, "whole_screen_consent": True})
        bridge.dispatch("freedive_screenshot", {}, chat_id="c1", message_id="m5", acceptance="auto")
        first_pid = svc.proc.pid if svc.proc is not None and svc.proc.poll() is None else None
        bridge.dispatch("freedive_screenshot", {}, chat_id="c1", message_id="m5", acceptance="auto")
        second_pid = svc.proc.pid if svc.proc is not None and svc.proc.poll() is None else None
        one_session = first_pid is not None and first_pid == second_pid
        res.check("10 guarded port and one helper session at a time", guard_port_ok and one_session and bool(picked),
                  f"stack_port_refused={guard_port_ok} pid_same={one_session} picked={picked}")

        # Pass 142c: the online model stop tool releases input but keeps on and consent.
        online_stop = bridge.dispatch("freedive_stop", {}, chat_id="c1", message_id="m6", acceptance="auto")
        online_ok = (online_stop.get("ok") is True and online_stop.get("stopped") is True
                     and online_stop.get("confirmed") is True and online_stop.get("state_changed") is False
                     and online_stop.get("on") is True
                     and bridge.state.get("on") is True and bridge.state.get("consent") is True)
        res.check("12f online model freedive_stop releases helper and keeps on and consent", online_ok,
                  f"reply={str(online_stop)[:200]} state_on={bridge.state.get('on')} consent={bridge.state.get('consent')}")

        # Pass 142c: saved state survives restarts, crashes and helper loss; only the user turns it off.
        pbase = TEST_DIR / "persist" / "freedive"
        pcfg = dict(cfg)
        pcfg.update({"dataDir": str(pbase), "homeDir": str(pbase / "home"),
                     "cacheDir": str(pbase / "cache"), "tempDir": str(pbase / "tmp"),
                     "modelsDir": str(pbase / "models"), "shotsDir": str(pbase / "shots")})
        ppath = TEST_DIR / "persist-freedive.json"
        ppath.write_text(json.dumps(pcfg), encoding="utf-8")
        pdata = TEST_DIR / "persist"
        p1 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        fresh_ok = (p1.state.get("on") is False and p1.state.get("consent") is False
                    and p1.state.get("whole_screen_consent") is False and p1.state_file.is_file())
        res.check("12a fresh install with no saved file starts off with no consent", fresh_ok,
                  f"state={p1.state} file_exists={p1.state_file.is_file()}")
        p1.toggle({"on": True, "consent": True, "whole_screen_consent": True, "model": "auto"})
        p1.shutdown()
        p2 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        saved_file = json.loads(p2.state_file.read_text(encoding="utf-8"))
        restart_ok = (p2.state.get("on") is True and p2.state.get("consent") is True
                      and p2.state.get("whole_screen_consent") is True
                      and saved_file.get("on") is True and saved_file.get("consent") is True)
        res.check("12b clean shutdown and restart keep on, consent and whole-screen consent", restart_ok,
                  f"after_shutdown_state={p2.state} file={saved_file}")
        p3 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        tool_stop = p3.dispatch("freedive_stop", {}, chat_id="p", message_id="m", acceptance="auto")
        crash_ok = (p3.state.get("on") is True and p3.state.get("consent") is True
                    and tool_stop.get("state_changed") is False and tool_stop.get("on") is True)
        res.check("12c crash (new bridge, no shutdown) and model stop tool keep on and consent", crash_ok,
                  f"state={p3.state} tool_stop={str(tool_stop)[:140]}")
        p3.toggle({"on": False})
        off_file = json.loads(p3.state_file.read_text(encoding="utf-8"))
        p4 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        user_off_ok = (p3.state.get("on") is False and p3.state.get("consent") is False
                       and p3.state.get("whole_screen_consent") is False
                       and off_file.get("on") is False and off_file.get("consent") is False
                       and p4.state.get("on") is False and p4.state.get("consent") is False)
        res.check("12d user off at the toggle clears consent and the next start stays off", user_off_ok,
                  f"after_off={p3.state} file={off_file} restarted={p4.state}")
        p4.state_file.write_text(json.dumps({"on": True, "consent": False, "whole_screen_consent": True}), encoding="utf-8")
        p5 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        p4.state_file.write_text("{not json", encoding="utf-8")
        p6 = fb.FreediveBridge(ROOT, pdata, config_path=ppath)
        no_consent_ok = (p5.state.get("on") is False and p5.state.get("consent") is False
                         and p6.state.get("on") is False and p6.state.get("consent") is False)
        res.check("12e saved on without consent or a corrupt file never turns FreeDive on", no_consent_ok,
                  f"no_consent={p5.state} corrupt={p6.state}")

        # Site wording static check (toggle, consent, reminder banner, stop key, honest local-only note).
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        ui_bits = [
            'id="chat-freedive-toggle"', 'id="cw-freedive-toggle"', 'FreeDive: OFF',
            'id="freedive-consent-dialog"', 'I agree — turn on FreeDive',
            'id="freedive-consent-whole"', 'id="freedive-banner"', 'id="cw-freedive-banner"',
            'id="chat-freedive-banner-close"', 'id="cw-freedive-banner-close"',
            'aria-label="Close FreeDive reminder"',
            'FreeDive stays on across restarts and crashes until you turn it off yourself.',
            'Stays on across restarts until you turn it off.', 'Stop now',
            'It is not local-only while it is on.', 'Scope rule:',
            'LOCAL ONLY*',
        ]
        missing_ui = [b for b in ui_bits if b not in html]
        js_bits = ['/api/freedive/toggle', '/api/freedive/stop', '/api/freedive/keep', '/api/freedive/undo', "/api/computer/scope",
                   'const FD_BANNER_TEXT =',
                   'FreeDive is on. Bubba can control this PC: screen, mouse, keyboard and apps. Turn it off any time in the FreeDive switch.',
                   'function fdDismissNotice', 'function fdSurfaceOpened', 'FD.noticeHidden']
        missing_js = [b for b in js_bits if b not in js]
        # Public site files must carry no drive path and no owner-private deny-list names.
        private_file = ROOT / "private" / "computer-scope.json"
        private_scope = {}
        if private_file.is_file():
            try:
                private_scope = json.loads(private_file.read_text(encoding="utf-8"))
            except Exception:
                private_scope = {}
        leaked = []
        for p in sorted(list((ROOT / "website").glob("*.html")) + list((ROOT / "website").glob("*.js"))):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for name in (private_scope.get("folders") or []) + (private_scope.get("paths") or []):
                if name and name.lower() in txt.lower():
                    leaked.append((p.name, name))
            if re.search(r"(?<![A-Za-z])C:[\\/]", txt):
                leaked.append((p.name, "drive path"))
        res.check("11 site has toggle, consent, banner, stop key and honest wording; no private list", not missing_ui and not missing_js and not leaked,
                  f"missing_ui={missing_ui} missing_js={missing_js} leaked={leaked[:4]}")

    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])
    finally:
        try:
            if bridge is not None:
                bridge.shutdown()
        except Exception:
            pass
        try:
            if svc is not None:
                svc.shutdown()
        except Exception:
            pass
        try:
            if server is not None:
                server.shutdown()
                server.server_close()
        except Exception:
            pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"] + ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"freedive_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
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
