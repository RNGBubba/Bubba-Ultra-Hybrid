#!/usr/bin/env python3
"""Pass 142v leftovers checks: startup audit LOW/NIT findings 25 to 37.

Runs every probe in temporary folders and temporary copies. It never starts
the live stack, never loads a model and never uses the GPU.
Writes logs/pass142v-leftovers-test.json and .txt.
"""
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import bubba_paths as bp  # noqa: E402
import first_start as fs  # noqa: E402
import finetune_service as ft  # noqa: E402
import memory_service as mm  # noqa: E402
import process_time as pt  # noqa: E402
import start_bubba as stb  # noqa: E402
import stop_bubba as sb  # noqa: E402
import trainer_common as tc  # noqa: E402

LOGS = bp.LOGS
OUT_JSON = LOGS / "pass142v-leftovers-test.json"
OUT_TXT = LOGS / "pass142v-leftovers-test.txt"
CMD = shutil.which("cmd") or "cmd.exe"
BASH = shutil.which("bash")

RESULTS = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}, "details": {}}


def ck(name, cond, detail=None):
    RESULTS["checks"][name] = bool(cond)
    if detail is not None:
        RESULTS["details"][name] = detail
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    return bool(cond)


def run_cmd(args, cwd, env=None, stdin_text=None, timeout=60):
    e = dict(os.environ)
    if env:
        e.update(env)
    inp = subprocess.DEVNULL if stdin_text is None else None
    p = subprocess.run(args, cwd=str(cwd), env=e, input=stdin_text, stdin=inp,
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def msys_path(path):
    s = Path(path).resolve().as_posix()
    if len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


def make_site_shim(tmp):
    sd = tmp / "pyshim"
    sd.mkdir(exist_ok=True)
    code = (
        "import os, sys\n"
        "if os.environ.get('FAKE_PY_LOG'):\n"
        "    if '-c' in sys.argv:\n"
        "        sys.version_info = tuple(int(x) for x in os.environ.get('FAKE_PY_VER', '3.12').split('.'))\n"
        "    else:\n"
        "        with open(os.environ['FAKE_PY_LOG'], 'a', encoding='utf-8') as f:\n"
        "            f.write(' '.join(a for a in sys.argv if a != '-B') + chr(10))\n"
        "        os._exit(int(os.environ.get('FAKE_PY_RC', '0')))\n")
    (sd / "sitecustomize.py").write_text(code, encoding="utf-8")
    return sd


def wrapper_probe(tmp, name, args, ver_rc, run_rc):
    wrap = tmp / "wrap"
    wrap.mkdir(exist_ok=True)
    shutil.copy2(ROOT / name, wrap / name)
    sd = make_site_shim(tmp)
    log_file = tmp / f"{name}.{ver_rc}.{run_rc}.log"
    if log_file.exists():
        log_file.unlink()
    env = {
        "PYTHONPATH": str(sd) + os.pathsep + os.environ.get("PYTHONPATH", ""),
        "FAKE_PY_VER": "3.11" if ver_rc else "3.15", "FAKE_PY_RC": str(run_rc),
        "FAKE_PY_LOG": str(log_file),
    }
    rc, out = run_cmd([CMD, "/c", str(wrap / name)] + list(args), wrap, env=env, timeout=30)
    called = log_file.read_text(encoding="utf-8", errors="replace") if log_file.is_file() else ""
    return rc, out, called


def make_install(tmp, name, with_llama=True, with_gitignore=False):
    root = tmp / name
    (root / "config").mkdir(parents=True, exist_ok=True)
    for n in fs.CONFIG_FILES:
        src = ROOT / "config" / n
        if src.is_file():
            shutil.copy2(src, root / "config" / n)
    if with_llama and (ROOT / "config" / "llama-swap.yaml").is_file():
        shutil.copy2(ROOT / "config" / "llama-swap.yaml", root / "config" / "llama-swap.yaml")
    if with_gitignore and (ROOT / ".gitignore").is_file():
        shutil.copy2(ROOT / ".gitignore", root / ".gitignore")
    stale = root / "config" / "setup.json"
    if stale.exists():
        stale.unlink()
    (root / "requirements.txt").write_text("# synthetic test requirements\n", encoding="utf-8")
    return root


def run_flow(install_root, lines, **kwargs):
    messages = []
    old_say = fs.say
    fs.say = lambda text="": messages.append(str(text)) or None
    old = fs.reset_io(lines)
    try:
        status = fs.run_setup(install_root, paths_file=install_root / "config" / "paths.json", **kwargs)
        prompts = list(fs.PROMPTS)
    finally:
        fs.restore_io(old)
        fs.say = old_say
    return status, prompts, messages


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def main():
    res = RESULTS
    checks = res["checks"]
    saved_ports = fs.ports_in_use
    saved_check = fs.check_requirements
    saved_install = fs.install_requirements
    saved_download = fs.call_download_script
    saved_requirements = fs.requirement_packages
    saved_py_supported = getattr(fs, "python_install_supported", None)
    saved_website_dirs = sb._website_data_dirs
    saved_port_owner = sb.port_owner
    saved_ports_closed = sb.wait_ports_closed
    saved_children_file = sb.CHILDREN_FILE
    probes = []
    servers = []
    try:
        with tempfile.TemporaryDirectory(prefix="pass142v_leftovers_") as td:
            TEST_DIR = Path(td)
            fs.ports_in_use = lambda: []
            fs.requirement_packages = lambda root: []

            # ---------- 25, 27, 33, 37: real .cmd wrappers with a fake python ----------
            rc, out, _ = wrapper_probe(TEST_DIR, "Start-BubbaAI.cmd", ["--no-browser"], 1, 0)
            ck("f25_start_ai_cmd_broken_python_message",
               rc != 0 and "Python 3.12 or newer was not found or does not run" in out
               and "Your Python is older" not in out, {"rc": rc, "out": out[-300:]})
            rc, out, _ = wrapper_probe(TEST_DIR, "Start-Bubba.cmd", ["--no-browser"], 1, 0)
            ck("f25_start_cmd_broken_python_message",
               rc != 0 and "Python 3.12 or newer was not found or does not run" in out
               and "Your Python is older" not in out, {"rc": rc, "out": out[-300:]})
            rc, out, called = wrapper_probe(TEST_DIR, "Start-BubbaAI.cmd",
                                            ["--no-browser", "--first-start"], 0, 0)
            ck("f27_start_ai_cmd_success_no_pause_terminal",
               rc == 0 and "scripts\\start_bubba.py --no-browser --first-start" in called
               and "Press any key" not in out, {"rc": rc, "called": called, "out": out[-200:]})
            rc, out, called = wrapper_probe(TEST_DIR, "Start-Bubba.cmd",
                                            ["--no-browser"], 0, 0)
            ck("f27_start_cmd_success_no_pause_terminal",
               rc == 0 and "scripts\\start_bubba.py --no-browser" in called
               and "Press any key" not in out, {"rc": rc, "called": called})
            for nm in ("Start-BubbaAI.cmd", "Start-Bubba.cmd", "Stop-Bubba.cmd"):
                txt = (ROOT / nm).read_text(encoding="utf-8")
                ck("f27_f33_maybe_pause_markers_" + nm.replace(".", "_"),
                   ":maybe_pause" in txt and "cmdcmdline" in txt and txt.count("call :maybe_pause") >= 3
                   and "setlocal EnableExtensions EnableDelayedExpansion" in txt,
                   {"calls": txt.count("call :maybe_pause")})
            rc, out, called = wrapper_probe(TEST_DIR, "Stop-Bubba.cmd", [], 0, 0)
            ck("f33_stop_cmd_success_no_pause_terminal",
               rc == 0 and "scripts\\stop_bubba.py" in called and "Press any key" not in out,
               {"rc": rc, "called": called})
            rc, out, _ = wrapper_probe(TEST_DIR, "Stop-Bubba.cmd", [], 0, 1)
            ck("f37_stop_cmd_generic_failure_line",
               rc != 0 and "Stop FAILED. Read the messages above." in out
               and "one or more stack ports are still open" not in out,
               {"rc": rc, "out": out[-250:]})
            wrap_exp = TEST_DIR / "wrap_explorer"
            wrap_exp.mkdir(exist_ok=True)
            shutil.copy2(ROOT / "Stop-Bubba.cmd", wrap_exp / "Stop-Bubba.cmd")
            sd_exp = make_site_shim(TEST_DIR)
            log_exp = TEST_DIR / "stop-explorer.log"
            if log_exp.exists():
                log_exp.unlink()
            env_exp = dict(os.environ)
            env_exp.update({
                "PYTHONPATH": str(sd_exp) + os.pathsep + os.environ.get("PYTHONPATH", ""),
                "FAKE_PY_VER": "3.15", "FAKE_PY_RC": "0", "FAKE_PY_LOG": str(log_exp)})
            exp_cmd = f'"{CMD}" /c ""{wrap_exp / "Stop-Bubba.cmd"}" "'
            exp_proc = subprocess.run(exp_cmd, cwd=str(wrap_exp), env=env_exp, input="\r\n",
                                      capture_output=True, text=True, timeout=30)
            out_exp = (exp_proc.stdout or "") + (exp_proc.stderr or "")
            called_exp = (log_exp.read_text(encoding="utf-8", errors="replace")
                          if log_exp.is_file() else "")
            ck("f27_f33_explorer_double_click_pauses_stop_cmd",
               exp_proc.returncode == 0 and "Press any key to continue" in out_exp
               and "scripts\\stop_bubba.py" in called_exp,
               {"rc": exp_proc.returncode, "out": out_exp[-200:], "called": called_exp})
            if BASH:
                shdir = TEST_DIR / "stopsh"
                shdir.mkdir()
                shutil.copy2(ROOT / "Stop-Bubba.sh", shdir / "Stop-Bubba.sh")
                fakebin = shdir / "bin"
                fakebin.mkdir()
                fake_py = fakebin / "python"
                fake_py.write_bytes(
                    b"#!/usr/bin/env bash\n"
                    b"if [ \"$1\" = \"-c\" ]; then exit 0; fi\n"
                    b"echo \"$@\" >> \"$FAKE_LOG\"\n"
                    b"exit ${FAKE_STOP_RC:-0}\n")
                fake_py.chmod(fake_py.stat().st_mode | 0o111)
                logp = shdir / "fake.log"
                env = {"PATH": str(fakebin) + os.pathsep + os.environ.get("PATH", ""),
                       "FAKE_LOG": str(logp), "FAKE_STOP_RC": "1"}
                pr = subprocess.run([BASH, msys_path(shdir / "Stop-Bubba.sh")], cwd=str(shdir),
                                    env=dict(os.environ, **env), capture_output=True, text=True, timeout=30)
                sh_out = (pr.stdout or "") + (pr.stderr or "")
                ck("f37_stop_sh_generic_failure_line",
                   pr.returncode != 0 and "Stop FAILED. Read the messages above." in sh_out
                   and "one or more stack ports are still open" not in sh_out,
                   {"rc": pr.returncode, "out": sh_out[-250:]})

            # ---------- 28: already fixed docs match the code wording ----------
            start_md = (ROOT / "START.md").read_text(encoding="utf-8")
            trouble = (ROOT / "vault" / "00 Start here" / "Troubleshooting Basics.md").read_text(encoding="utf-8")
            ck("f28_busy_port_docs_match_pid_wording",
               "names the port and `pid N`, or `another program`" in start_md
               and "names the port and the owner process ID" in trouble
               and "another program" in (ROOT / "scripts" / "first_start.py").read_text(encoding="utf-8"),
               {})

            # ---------- 29: only manual items missing shows no install prompt ----------
            inst29 = make_install(TEST_DIR, "manual-only", with_llama=False)
            fs.check_requirements = lambda install_root, data_root=None: [
                {"id": "python", "label": "Python 3.12 or newer", "ok": True, "detail": "ok", "auto": False},
                {"id": "gpu", "label": "NVIDIA GPU", "ok": False, "detail": "not found",
                 "auto": False, "hint": "Install the NVIDIA driver."},
            ]
            installed = []
            fs.install_requirements = lambda install_root, data_root, pkgs: (
                installed.append(list(pkgs)) or {"status": "ok", "tail": ""})
            fs.call_download_script = lambda *a, **k: 1
            status29, prompts29, messages29 = run_flow(inst29, ["", "n", "n", "y"])
            st29 = json.loads((inst29 / "config" / "setup.json").read_text(encoding="utf-8"))
            ck("f29_manual_only_missing_skips_install_prompt",
               status29 == "start"
               and not any("Do you want to download and install the missing requirements now" in p for p in prompts29)
               and any("Left for you to install" in m for m in messages29)
               and any("NVIDIA GPU" in m for m in messages29)
               and installed == [] and st29["answers"].get("requirements_choice") == "leave",
               {"prompts": prompts29, "messages": messages29[-8:]})

            # ---------- 30: chosen folder inside the project but not ignored ----------
            inst30 = make_install(TEST_DIR, "gitignore-install", with_llama=False, with_gitignore=True)
            w_custom = fs.folder_gitignore_warning(inst30 / "BubbaData", inst30)
            w_ignored = fs.folder_gitignore_warning(inst30 / "model", inst30)
            w_outside = fs.folder_gitignore_warning(TEST_DIR / "outside-data", inst30)
            fs.check_requirements = lambda install_root, data_root=None: [
                {"id": "python", "label": "Python 3.12 or newer", "ok": True, "detail": "ok", "auto": False}]
            (inst30 / "BubbaData").mkdir()
            status30, prompts30, messages30 = run_flow(inst30, ["BubbaData", "n", "n", "y"])
            ck("f30_gitignore_warning_for_untracked_chosen_folder",
               "BubbaData/" in w_custom and ".git/info/exclude" in w_custom
               and w_ignored == "" and w_outside == ""
               and status30 == "start"
               and any("The chosen folder is inside the project folder and is not ignored by .gitignore" in m
                       for m in messages30)
               and any("BubbaData/" in m and ".git/info/exclude" in m for m in messages30),
               {"warning": w_custom, "messages": messages30[-6:]})

            # ---------- 35: config confirmation names llama-swap.yaml ----------
            inst35 = make_install(TEST_DIR, "cfg-list", with_llama=True)
            fs.check_requirements = lambda install_root, data_root=None: [
                {"id": "python", "label": "Python 3.12 or newer", "ok": True, "detail": "ok", "auto": False}]
            status35, prompts35, messages35 = run_flow(inst35, ["", "n", "n", "n"])
            listed = [m for m in messages35 if "Setup will update these config files:" in m]
            ck("f35_config_confirmation_lists_llama_swap",
               status35 == 0 and bool(listed) and "llama-swap.yaml" in listed[0]
               and "finetune.json" in listed[0], {"listed": listed})

            # ---------- 31: download scripts copy the licence bundle on success only ----------
            srv_dir = TEST_DIR / "srv"
            srv_dir.mkdir()
            payload = b"BubbaAI licence test payload 1234\n"
            (srv_dir / "alpha.bin").write_bytes(payload)
            sha_alpha = hashlib.sha256(payload).hexdigest()
            handler = lambda *a, **k: QuietHandler(*a, directory=str(srv_dir), **k)
            httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
            servers.append(httpd)
            port = httpd.server_address[1]
            threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            base_url = f"http://127.0.0.1:{port}"
            dl = TEST_DIR / "dl"
            dl.mkdir()
            shutil.copy2(ROOT / "NOTICE", dl / "NOTICE")
            shutil.copytree(ROOT / "LICENSES" / "models", dl / "LICENSES" / "models")
            lic_src = ROOT / "LICENSES" / "models"
            lic_names = sorted(p.name for p in lic_src.iterdir() if p.is_file())

            def lic_bundle_ok(target):
                dst = target / "LICENSES" / "models"
                return ((target / "NOTICE").is_file() and dst.is_dir()
                        and all((dst / n).is_file()
                                and (dst / n).read_bytes() == (lic_src / n).read_bytes()
                                for n in lic_names))
            raw_sh = (ROOT / "download-bubba.sh").read_text(encoding="utf-8")
            sep_sh = "\r\n" if "\r\n" in raw_sh else "\n"
            block_sh = "FILES=(" + sep_sh + f'  "alpha.bin|{len(payload)}|{sha_alpha}|{base_url}/alpha.bin"' + sep_sh + ")" + sep_sh
            new_sh, n = re.subn(r"FILES=\([^)]*\)\r?\n", lambda _m: block_sh, raw_sh, count=1, flags=re.S)
            assert n == 1
            (dl / "download-bubba.sh").write_text(new_sh, encoding="utf-8", newline="")
            raw_cmd = (ROOT / "download-bubba.cmd").read_bytes().decode("utf-8")
            sep_cmd = "\r\n" if "\r\n" in raw_cmd else "\n"
            block_cmd = sep_cmd.join(["set \"COUNT=0\"",
                                      f'call :add "alpha.bin" "{len(payload)}" "{sha_alpha}" "{base_url}/alpha.bin"']) + sep_cmd
            new_cmd, n = re.subn(r'set "COUNT=0"\r?\n(?:call :add [^\r\n]*\r?\n)+', lambda _m: block_cmd, raw_cmd, count=1)
            assert n == 1
            (dl / "download-bubba.cmd").write_text(new_cmd, encoding="utf-8", newline="")
            sh_script = dl / "download-bubba.sh"
            cmd_script = dl / "download-bubba.cmd"
            if BASH:
                t_ok = TEST_DIR / "sh_ok"
                rc, out = run_cmd([BASH, msys_path(sh_script), msys_path(t_ok)], TEST_DIR, timeout=60)
                ck("f31_sh_success_copies_licences",
                   rc == 0 and lic_bundle_ok(t_ok)
                   and (t_ok / "NOTICE").read_bytes() == (ROOT / "NOTICE").read_bytes()
                   and "Licence bundle copied" in out,
                   {"rc": rc, "lic_files": len(lic_names), "out": out[-300:]})
                t_dry = TEST_DIR / "sh_dry"
                rc, out = run_cmd([BASH, msys_path(sh_script), msys_path(t_dry), "--dry-run"], TEST_DIR, timeout=60)
                ck("f31_sh_dry_run_skips_licences",
                   rc == 0 and not (t_dry / "NOTICE").exists() and not (t_dry / "LICENSES").exists(),
                   {"rc": rc, "out": out[-200:]})
                bad_sh = TEST_DIR / "dl_bad"
                shutil.copytree(dl, bad_sh)
                bad_raw = (bad_sh / "download-bubba.sh").read_text(encoding="utf-8")
                bad_raw = bad_raw.replace(f"{base_url}/alpha.bin", f"{base_url}/missing.bin")
                (bad_sh / "download-bubba.sh").write_text(bad_raw, encoding="utf-8", newline="")
                t_fail = TEST_DIR / "sh_fail"
                rc, out = run_cmd([BASH, msys_path(bad_sh / "download-bubba.sh"), msys_path(t_fail)], TEST_DIR, timeout=60)
                ck("f31_sh_failed_run_skips_licences",
                   rc != 0 and not (t_fail / "NOTICE").exists() and not (t_fail / "LICENSES").exists(),
                   {"rc": rc, "out": out[-200:]})
            else:
                ck("f31_sh_success_copies_licences", False, "bash not found")
            t_cmd_ok = TEST_DIR / "cmd_ok"
            rc, out = run_cmd([CMD, "/c", str(cmd_script), str(t_cmd_ok)], TEST_DIR, timeout=90)
            ck("f31_cmd_success_copies_licences",
               rc == 0 and lic_bundle_ok(t_cmd_ok)
               and (t_cmd_ok / "NOTICE").read_bytes() == (ROOT / "NOTICE").read_bytes()
               and "Licence bundle copied" in out
               and "cannot find the batch label" not in out,
               {"rc": rc, "lic_files": len(lic_names), "out": out[-300:]})
            t_cmd_dry = TEST_DIR / "cmd_dry"
            rc, out = run_cmd([CMD, "/c", str(cmd_script), str(t_cmd_dry), "--dry-run"], TEST_DIR, timeout=90)
            ck("f31_cmd_dry_run_skips_licences",
               rc == 0 and not (t_cmd_dry / "NOTICE").exists() and not (t_cmd_dry / "LICENSES").exists(),
               {"rc": rc})
            bad_cmd_dir = TEST_DIR / "dl_cmd_bad"
            shutil.copytree(dl, bad_cmd_dir)
            bad_cmd_raw = (bad_cmd_dir / "download-bubba.cmd").read_bytes().decode("utf-8")
            bad_cmd_raw = bad_cmd_raw.replace(f"{base_url}/alpha.bin", f"{base_url}/missing.bin")
            (bad_cmd_dir / "download-bubba.cmd").write_text(bad_cmd_raw, encoding="utf-8", newline="")
            t_cmd_fail = TEST_DIR / "cmd_fail"
            rc, out = run_cmd([CMD, "/c", str(bad_cmd_dir / "download-bubba.cmd"), str(t_cmd_fail)], TEST_DIR, timeout=90)
            ck("f31_cmd_failed_run_skips_licences",
               rc != 0 and not (t_cmd_fail / "NOTICE").exists() and not (t_cmd_fail / "LICENSES").exists(),
               {"rc": rc})

            # ---------- 26, 36: temp clone start script flags, import and lock ----------
            clone = TEST_DIR / "clone"
            shutil.copytree(SCRIPTS, clone / "scripts", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            shutil.copytree(ROOT / "config", clone / "config",
                            ignore=shutil.ignore_patterns("setup.json", "serving-auth.json*",
                                                          "llama-swap.runtime.yaml*", "llama-swap.portbase.yaml*"))
            rc, out = run_cmd([sys.executable, "-B", str(clone / "scripts" / "start_bubba.py"), "--no-brower"],
                              clone, timeout=30)
            ck("f26_unknown_flag_rejected_before_setup",
               rc == 2 and "unrecognized arguments" in out
               and not (clone / "config" / "setup.json").exists()
               and not (clone / "logs").exists(), {"rc": rc, "out": out[-300:]})
            rc, out = run_cmd([sys.executable, "-B", str(clone / "scripts" / "start_bubba.py"), "--help"],
                              clone, timeout=30)
            ck("f36_help_creates_no_logs",
               rc == 0 and "--no-browser" in out and not (clone / "logs").exists(),
               {"rc": rc})
            probe = ("import sys, traceback; sys.path.insert(0, 'scripts'); import start_bubba; "
                     "print(start_bubba.start_lock_path())")
            rc, out = run_cmd([sys.executable, "-B", "-c", probe], clone, timeout=30)
            lock_pre = Path(out.strip().splitlines()[-1]) if out.strip() else Path("")
            ck("f36_import_creates_no_logs_and_pre_setup_lock_in_temp",
               rc == 0 and not (clone / "logs").exists()
               and lock_pre.parent == Path(tempfile.gettempdir())
               and lock_pre.name.startswith("bubba-start-"), {"rc": rc, "lock": str(lock_pre)})
            chosen = TEST_DIR / "chosen-data"
            (chosen / "logs").mkdir(parents=True)
            raw_paths = json.loads((clone / "config" / "paths.json").read_text(encoding="utf-8"))
            raw_paths["data_root"] = chosen.as_posix()
            raw_paths["logs"] = (chosen / "logs").as_posix()
            raw_paths["temp"] = (chosen / "temp").as_posix()
            (clone / "config" / "paths.json").write_text(json.dumps(raw_paths, indent=2), encoding="utf-8")
            (chosen / "temp").mkdir()
            (clone / "config" / "setup.json").write_text(json.dumps({
                "version": 1, "first_start_done": True, "data_root": chosen.as_posix(),
                "answers": {}, "completed": ["folder", "requirements", "models", "extras", "apply"],
                "step": "done"}, indent=2), encoding="utf-8")
            rc, out = run_cmd([sys.executable, "-B", "-c", probe], clone, timeout=30)
            lock_post = Path(out.strip().splitlines()[-1]) if out.strip() else Path("")
            ck("f36_post_setup_lock_in_chosen_logs",
               rc == 0 and lock_post == chosen / "logs" / "bubba-start.lock"
               and not (clone / "logs").exists(), {"rc": rc, "lock": str(lock_post)})

            # ---------- 32: process creation time in ownership checks ----------
            pit_self = tc.process_creation_time(os.getpid())
            ck("f32_process_creation_time_real_pid",
               bool(re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$", pit_self))
               and pt.process_creation_time(os.getpid()) == pit_self,
               {"created": pit_self, "process_time": pt.process_creation_time(os.getpid())})
            child = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(30)",
                                      "--run-dir", str(TEST_DIR / "run with space")])
            probes.append(child)
            info_child = sb.process_info(child.pid)
            created_child = tc.process_creation_time(child.pid)
            ck("f32_process_info_reports_created_time",
               isinstance(info_child, dict) and bool(created_child)
               and info_child.get("created") == created_child,
               {"info": info_child, "created": created_child})
            entry = {"pid": child.pid, "image": info_child.get("exe"), "created": created_child}
            ok_good, why_good = sb.recorded_owned(entry)
            bad_entry = dict(entry, created="2000-01-01T00:00:00.000000Z")
            ok_bad, why_bad = sb.recorded_owned(bad_entry)
            no_created_info = {k: v for k, v in info_child.items() if k != "created"}
            ok_missing, why_missing = sb.matches_process(no_created_info, info_child.get("exe"), created=created_child)
            ck("f32_matches_process_requires_matching_creation_time",
               ok_good and not ok_bad and "creation time" in why_bad and not ok_missing
               and "creation time unavailable" in why_missing,
               {"good": (ok_good, why_good), "bad": (ok_bad, why_bad), "missing": (ok_missing, why_missing)})
            rdir = TEST_DIR / "run with space"
            rdir.mkdir()
            w_ok, why_w = tc.worker_owned_by_run(child.pid, rdir, info_child.get("exe"), info_child,
                                                  created=created_child)
            w_bad, why_wb = tc.worker_owned_by_run(child.pid, rdir, info_child.get("exe"), info_child,
                                                    created=bad_entry["created"])
            w_miss, why_wm = tc.worker_owned_by_run(child.pid, rdir, info_child.get("exe"), no_created_info,
                                                     created=created_child)
            ck("f32_worker_owned_checks_creation_time",
               w_ok and not w_bad and "creation time" in why_wb and not w_miss and "unavailable" in why_wm,
               {"good": (w_ok, why_w), "bad": (w_bad, why_wb), "missing": (w_miss, why_wm)})
            # record_skipped stores the real start time.
            fake_script = TEST_DIR / "fake_service.py"
            fake_script.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
            child2 = subprocess.Popen([sys.executable, "-B", str(fake_script)])
            probes.append(child2)
            saved_info = sb.process_info
            try:
                sb.port_owner = lambda port: child2.pid
                sb.process_info = saved_info
                pids32 = {}
                rec_ok = stb.record_skipped(pids32, "website", str(fake_script.resolve()), 18089,
                                            TEST_DIR / "bubba-website.stdout.log")
            finally:
                sb.port_owner = saved_port_owner
            ent32 = pids32.get("website") or {}
            ck("f32_start_record_skipped_stores_created_time",
               rec_ok and bool(ent32.get("created"))
               and ent32.get("created") == tc.process_creation_time(child2.pid),
               {"entry": ent32, "created": tc.process_creation_time(child2.pid)})
            # memory child record stores created; mismatched record is refused alive.
            stub = object.__new__(mm.MemoryManager)
            stub.children_file = TEST_DIR / "memory-children.json"
            stub._record_child(child2.pid, "embed", 18085, str(TEST_DIR / "model.gguf"))
            mem_ent = json.loads(stub.children_file.read_text(encoding="utf-8")).get(str(child2.pid)) or {}
            ck("f32_memory_record_child_stores_created_time",
               bool(mem_ent.get("created")) and mem_ent.get("created") == tc.process_creation_time(child2.pid),
               {"entry": mem_ent})
            sb.CHILDREN_FILE = stub.children_file
            mem_ent_bad = dict(mem_ent, created="2000-01-01T00:00:00.000000Z")
            sb._save_children({str(child2.pid): mem_ent_bad}, stub.children_file)
            refuse_log = []
            res_child = sb.stop_memory_children(log=refuse_log.append, children_file=stub.children_file)
            ck("f32_memory_child_creation_mismatch_refused",
               child2.poll() is None and any("creation time" in r.get("why", "") for r in res_child.get("refused", [])),
               {"refused": res_child.get("refused"), "log": refuse_log})
            # stop_saved_finetune_workers checks worker_created.
            data32 = TEST_DIR / "data32"
            run32 = data32 / "finetune" / "runs" / "ft-20260101-000000-abcdef"
            run32.mkdir(parents=True)
            child3 = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(30)",
                                       "--run-dir", str(run32)])
            probes.append(child3)
            run_rec = {"format": "bubba-finetune-run-v1", "run_id": run32.name, "state": "running",
                       "current_session": 1, "worker_pid": child3.pid, "worker_created": "2000-01-01T00:00:00.000000Z",
                       "sessions": [{"session": 1, "state": "running"}], "updated": ""}
            (run32 / "run.json").write_text(json.dumps(run_rec, indent=2), encoding="utf-8")
            (run32 / "progress.json").write_text(json.dumps({"state": "running", "step": 0}), encoding="utf-8")
            sb._website_data_dirs = lambda: [data32]
            sb.wait_ports_closed = lambda *a, **k: True
            ft_log = []
            res_ft_bad = sb.stop_saved_finetune_workers(log=ft_log.append)
            ck("f32_saved_worker_creation_mismatch_refused",
               child3.poll() is None and bool(res_ft_bad.get("refused"))
               and any("creation time" in str(x.get("why", ""))
                       for x in (res_ft_bad.get("refused") or []))
               and any("creation time" in m for m in ft_log),
               {"result": res_ft_bad, "log": ft_log})
            run_rec["worker_created"] = tc.process_creation_time(child3.pid)
            (run32 / "run.json").write_text(json.dumps(run_rec, indent=2), encoding="utf-8")
            res_ft_ok = sb.stop_saved_finetune_workers(log=ft_log.append)
            time.sleep(0.3)
            ck("f32_saved_worker_matching_created_stopped",
               child3.poll() is not None and bool(res_ft_ok.get("stopped")),
               {"result": res_ft_ok})
            # finetune _kill_pid reads worker_created and refuses a mismatch.
            child4 = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(30)",
                                       "--run-dir", str(run32)])
            probes.append(child4)
            run_rec_k = {"format": "bubba-finetune-run-v1", "run_id": run32.name, "state": "running",
                         "worker_pid": child4.pid, "worker_created": "2000-01-01T00:00:00.000000Z"}
            (run32 / "run.json").write_text(json.dumps(run_rec_k, indent=2), encoding="utf-8")
            svc32 = ft.FinetuneService(ROOT, data32, config_path=ROOT / "config" / "finetune.json")
            killed_bad = svc32._kill_pid(child4.pid, run_dir=run32)
            ck("f32_finetune_kill_pid_creation_mismatch_refused",
               killed_bad is False and child4.poll() is None, {"killed": killed_bad})
            run_rec_k["worker_created"] = tc.process_creation_time(child4.pid)
            (run32 / "run.json").write_text(json.dumps(run_rec_k, indent=2), encoding="utf-8")
            killed_ok = svc32._kill_pid(child4.pid, run_dir=run32)
            time.sleep(0.3)
            ck("f32_finetune_kill_pid_matching_created_stops",
               killed_ok is True and child4.poll() is not None, {"killed": killed_ok})
            # start_run records worker_created on dry run.
            import benchmark_service as _bm  # noqa: F401
            ds32 = TEST_DIR / "tiny-dataset.txt"
            ds32.write_text("The harbour bell rings at noon beside the wooden pier.\n\n"
                            "A green lamp burns over the north gate.\n", encoding="utf-8")
            fake_model = TEST_DIR / "fake.gguf"
            fake_model.write_bytes(b"GGUF" + b"0" * 64)
            svc32d = ft.FinetuneService(ROOT, TEST_DIR / "data32dry", config_path=ROOT / "config" / "finetune.json")
            started32 = svc32d.start_run({"model": str(fake_model), "dataset": str(ds32),
                                          "context": 4096, "engine": "dry_run", "target": "main_4b",
                                          "settings": {"target_steps": 2, "checkpoint_every": 1,
                                                       "dry_run_step_delay_ms": 5}})
            rr32 = started32.get("run") or {}
            run_dir32 = Path(rr32.get("run_dir") or "")
            rec32 = json.loads((run_dir32 / "run.json").read_text(encoding="utf-8")) if run_dir32.name else {}
            t0 = time.time()
            while time.time() - t0 < 15 and run_dir32.name:
                pg = json.loads((run_dir32 / "progress.json").read_text(encoding="utf-8")) if (run_dir32 / "progress.json").is_file() else {}
                if pg.get("state") in ("completed", "failed", "stopped"):
                    break
                time.sleep(0.05)
            ck("f32_start_run_records_worker_created",
               started32.get("ok") is True and bool(rec32.get("worker_pid"))
               and bool(re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$", str(rec32.get("worker_created") or ""))),
               {"run": {k: rec32.get(k) for k in ("worker_pid", "worker_created", "state")}})

            # ---------- 34: local engine readiness and worker Popen error ----------
            ftcfg = json.loads((ROOT / "config" / "finetune.json").read_text(encoding="utf-8"))
            ftbase = TEST_DIR / "ft_base"
            ftbase.mkdir()
            (ftbase / "config.json").write_text("{}", encoding="utf-8")
            (ftbase / "model.safetensors").write_bytes(b"0" * 2048)
            miss_root = TEST_DIR / "ft_miss_root"
            miss_root.mkdir()
            miss_py = miss_root / "venv" / "Scripts" / "python.exe"
            miss_py.parent.mkdir(parents=True)
            miss_py.write_bytes(b"not a real python")
            cfg_miss = TEST_DIR / "finetune-missing.json"
            cfg_miss.write_text(json.dumps({
                "context_min": 4096, "context_max": 262144, "context_presets": [4096, 8192],
                "trainingPython": str(miss_py),
                "local_trainer_command": ["{python}", "-B", "scripts/bubba_trainer.py"],
                "targets": {"main_4b": {"title": "Main model (Bubba 4B)", "base_hf": str(TEST_DIR / "no-base"),
                                        "base_download_bytes": 1000, "method": "qlora",
                                        "defaults": {"target_steps": 4, "checkpoint_every": 2}}},
            }), encoding="utf-8")
            svc34m = ft.FinetuneService(ROOT, TEST_DIR / "data34m", config_path=cfg_miss)
            opts34m = svc34m.options()
            eng34m = {e.get("id"): e for e in (opts34m.get("engines") or [])}.get("local", {})
            ck("f34_options_local_unavailable_lists_blockers",
               eng34m.get("available") is False
               and any("training packages are missing" in b for b in (eng34m.get("blockers") or []))
               and any("no target base weights are downloaded yet" in b for b in (eng34m.get("blockers") or []))
               and "Local trainer is not ready" in str(eng34m.get("note")),
               {"local": eng34m})
            err34a = ""
            try:
                svc34m.start_run({"model": str(fake_model), "dataset": str(ds32),
                                  "context": 4096, "engine": "local", "target": "main_4b",
                                  "settings": {"target_steps": 2, "checkpoint_every": 1}})
            except Exception as e:
                err34a = str(e)
            ck("f34_local_start_missing_base_rejected",
               "weights not downloaded yet" in err34a.lower(), {"error": err34a[:240]})
            ready_root = TEST_DIR / "ft_ready_root"
            ready_py = ready_root / "venv" / "Scripts" / "python.exe"
            ready_py.parent.mkdir(parents=True)
            ready_py.write_bytes(b"not a real python")
            sp = ready_root / "venv" / "Lib" / "site-packages"
            for mod in ("torch", "transformers", "peft", "bitsandbytes"):
                (sp / mod).mkdir(parents=True)
                (sp / mod / "__init__.py").write_text("", encoding="utf-8")
            cfg_ready = TEST_DIR / "finetune-ready.json"
            cfg_ready.write_text(json.dumps({
                "context_min": 4096, "context_max": 262144, "context_presets": [4096, 8192],
                "trainingPython": str(ready_py),
                "local_trainer_command": ["{python}", "-B", "scripts/bubba_trainer.py"],
                "targets": {"main_4b": {"title": "Main model (Bubba 4B)", "base_hf": str(ftbase),
                                        "base_download_bytes": 1000, "method": "qlora",
                                        "defaults": {"target_steps": 4, "checkpoint_every": 2}}},
            }), encoding="utf-8")
            svc34r = ft.FinetuneService(ROOT, TEST_DIR / "data34r", config_path=cfg_ready)
            eng34fake = {e.get("id"): e for e in (svc34r.options().get("engines") or [])}.get("local", {})
            ck("f34_fake_python_and_empty_packages_blocked_local",
               eng34fake.get("available") is False
               and any("does not run" in str(b) for b in (eng34fake.get("blockers") or []))
               and any("training packages are missing" in str(b) for b in (eng34fake.get("blockers") or [])),
               {"local": eng34fake})
            ready_py.write_bytes(b"MZ" + b"0" * 64)
            for mod in ("torch", "transformers", "peft", "bitsandbytes"):
                (sp / mod / "__init__.py").write_text("# fake package for test\n", encoding="utf-8")
            eng34r = {e.get("id"): e for e in (svc34r.options().get("engines") or [])}.get("local", {})
            ck("f34_options_local_available_when_python_packages_and_base_present",
               eng34r.get("available") is True and (eng34r.get("blockers") or []) == []
               and "Runs the trainer command" in str(eng34r.get("note")), {"local": eng34r})
            # Engine blockers catch packages missing even when the base is present.
            cfg_nopkg = json.loads(cfg_miss.read_text(encoding="utf-8"))
            cfg_nopkg["targets"]["main_4b"]["base_hf"] = str(ftbase)
            (TEST_DIR / "finetune-nopkg.json").write_text(json.dumps(cfg_nopkg), encoding="utf-8")
            svc34np = ft.FinetuneService(ROOT, TEST_DIR / "data34np", config_path=TEST_DIR / "finetune-nopkg.json")
            err34b = ""
            try:
                svc34np.start_run({"model": str(fake_model), "dataset": str(ds32),
                                   "context": 4096, "engine": "local", "target": "main_4b",
                                   "settings": {"target_steps": 2, "checkpoint_every": 1}})
            except Exception as e:
                err34b = str(e)
            ck("f34_local_start_missing_packages_rejected",
               "Local trainer is not ready" in err34b and "training packages are missing" in err34b,
               {"error": err34b[:260]})
            # Worker run_local catches a bad trainer command and writes a plain failed state.
            wrun = TEST_DIR / "worker-bad-command"
            wrun.mkdir()
            run_bad = {
                "format": "bubba-finetune-run-v1", "run_id": wrun.name, "engine": "local",
                "target": "main_4b", "context": 4096, "target_steps": 2,
                "model": {"path": str(fake_model), "name": "fake.gguf", "bytes": 68},
                "dataset": {"path": str(ds32), "trainer_path": str(ds32)},
                "settings": {"lora_rank": 8, "learning_rate": 0.0001, "batch_size": 1,
                             "grad_accum": 1, "checkpoint_every": 1, "ram_budget_pct": 60},
                "checkpoints_dir": str(wrun / "checkpoints"), "base_hf": str(ftbase),
                "trainer_command": [str(TEST_DIR / "no-such-python" / "python.exe"), "-B", "train.py"],
                "sessions": [{"session": 1}],
            }
            (wrun / "run.json").write_text(json.dumps(run_bad, indent=2), encoding="utf-8")
            (wrun / "progress.json").write_text(json.dumps({"state": "running", "step": 0,
                                                            "target_steps": 2, "session": 1}), encoding="utf-8")
            rc, out = run_cmd([sys.executable, "-B", str(SCRIPTS / "finetune_worker.py"),
                               "--run-dir", str(wrun)], TEST_DIR, timeout=30)
            prog_bad = json.loads((wrun / "progress.json").read_text(encoding="utf-8"))
            ev_bad = (wrun / "events.jsonl").read_text(encoding="utf-8")
            ck("f34_worker_popen_error_writes_failed_progress",
               rc == 1 and prog_bad.get("state") == "failed"
               and "Could not start the trainer command" in str(prog_bad.get("message"))
               and "Worker process ended before it wrote a final state" not in str(prog_bad.get("message"))
               and "error" in ev_bad, {"rc": rc, "progress": prog_bad, "out": out[-200:]})

        ck("no_exception", True)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_exception"] = False
        print(res["traceback"], flush=True)
    finally:
        for c in probes:
            try:
                if c.poll() is None:
                    c.kill()
                    c.wait(timeout=5)
            except Exception:
                pass
        for s in servers:
            try:
                s.shutdown()
                s.server_close()
            except Exception:
                pass
        fs.ports_in_use = saved_ports
        fs.check_requirements = saved_check
        fs.install_requirements = saved_install
        fs.call_download_script = saved_download
        fs.requirement_packages = saved_requirements
        if saved_py_supported is not None:
            fs.python_install_supported = saved_py_supported
        sb._website_data_dirs = saved_website_dirs
        sb.port_owner = saved_port_owner
        sb.wait_ports_closed = saved_ports_closed
        sb.CHILDREN_FILE = saved_children_file
        fs.restore_io((None, True, []))

    bool_checks = {k: bool(v) for k, v in checks.items()}
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    res["pass"] = bool(bool_checks) and all(bool_checks.values()) and not res.get("error")
    res["checks_passed"] = sum(1 for v in bool_checks.values() if v)
    res["checks_total"] = len(bool_checks)
    lines = [f"=== Pass 142v leftovers test {res['started']} ==="]
    for k, v in checks.items():
        lines.append(f"  {'PASS' if v else 'FAIL'} {k}")
    if res.get("error"):
        lines.append("ERROR: " + res["error"])
        lines.append(res.get("traceback", ""))
    lines.append(f"RESULT: {'PASS' if res['pass'] else 'FAIL'} ({res['checks_passed']}/{res['checks_total']})")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
