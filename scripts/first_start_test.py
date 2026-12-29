#!/usr/bin/env python3
"""No-network test harness for the Pass 142d first-start setup.

Runs the real first_start.py flow against temporary minimal install folders
(config copies only; no stack, no model download, no port listener). Console
input is fed from a list. Checks:
  - data_root paths support: folders inside the chosen folder pass, folders
    outside both root and chosen folder are refused, UNC is refused, save_paths
    keeps data_root.
  - fresh flow: default folder, folders/config written inside chosen folder,
    config backup kept, setup.json marks done; second run asks no questions.
  - decline config write leaves existing configs unchanged.
  - existing config folder that exists skips the folder question; the shipped
    relative models folder is not treated as a chosen data folder.
  - --models-dir override uses the given folder without asking.
  - rerunning setup remaps absolute model paths from the old chosen folder.
  - a skipped download marks the config generator pending and a later start
    runs it once the model files arrive without asking questions.
  - model download step calls the existing download script with <chosen>/models,
    decline skips it, failure stops with progress saved and resumes there.
  - requirements prompt both ways: install now calls the installer; leave to me
    does not. A restart-needed install saves progress and the next run resumes
    at requirements without asking the folder question again.
  - port already in use asks to retry; pressing Enter after it is free resumes;
    q pauses with progress saved.
  - the startup module carries no model URLs or model file list.
Writes logs/pass142d-first-start-test.json and .txt.
"""
import hashlib
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import first_start as fs  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_JSON = LOGS / "pass142d-first-start-test.json"
OUT_TXT = LOGS / "pass142d-first-start-test.txt"
TEST_DIR = bp.TEMP / f"_first_start_test_{os.getpid()}"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_install(base, name="install"):
    root = base / name
    (root / "config").mkdir(parents=True, exist_ok=True)
    src_cfg = ROOT / "config"
    for n in fs.CONFIG_FILES:
        p = src_cfg / n
        if p.is_file():
            shutil.copy2(p, root / "config" / n)
    # A setup marker from the live repo must never leak into a fresh test copy.
    for stale in (root / "config" / "setup.json",):
        if stale.exists():
            stale.unlink()
    # Requirements file stays empty of packages: this test mocks the installer,
    # so no real package check or network call happens.
    (root / "requirements.txt").write_text(
        "# synthetic test requirements (no packages)\n", encoding="utf-8")
    return root


def run_flow(install_root, lines, **kwargs):
    messages = []
    old_say = fs.say
    fs.say = lambda text="": messages.append(str(text)) or None
    old = fs.reset_io(lines)
    try:
        status = fs.run_setup(install_root, paths_file=install_root / "config" / "paths.json",
                              **kwargs)
        prompts = list(fs.PROMPTS)
    finally:
        fs.restore_io(old)
        fs.say = old_say
    return status, prompts, messages


ALL_OK = [
    {"id": "python", "label": "Python 3.12 or newer", "ok": True, "detail": "found", "auto": False},
    {"id": "packages", "label": "Python packages", "ok": True, "detail": "all installed", "auto": False},
]


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}, "details": {}}
    checks = res["checks"]
    old_py_ok = None

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        if detail is not None:
            res["details"][name] = detail
        return bool(cond)

    saved_ports = fs.ports_in_use
    saved_check = fs.check_requirements
    saved_install = fs.install_requirements
    saved_download = fs.call_download_script
    saved_packages = fs.requirement_packages
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        fs.ports_in_use = lambda: []
        fs.requirement_packages = lambda root: []

        # 1. data_root support in bubba_paths
        chosen = TEST_DIR / "chosen-data"
        (chosen / "models").mkdir(parents=True)
        (chosen / "tmp").mkdir(parents=True)
        other = TEST_DIR / "outside-data"
        (other / "models").mkdir(parents=True)
        fake_root = TEST_DIR / "fake-root"
        fake_root.mkdir()
        raw = json.loads((ROOT / "config" / "paths.json").read_text(encoding="utf-8"))
        raw["root"] = fake_root.as_posix()
        raw["data_root"] = chosen.as_posix()
        raw["models"] = (chosen / "models").as_posix()
        tpaths = TEST_DIR / "paths-data-root.json"
        tpaths.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        loaded = bp.read_paths(tpaths)
        root2, dirs2, _raw2 = bp.load_paths(tpaths)
        ck("paths_data_root_read_and_load",
           loaded.get("data_root") == chosen.as_posix()
           and dirs2["models"].resolve() == (chosen / "models").resolve(),
           {"models": str(dirs2["models"])})
        raw_bad = dict(raw)
        raw_bad["models"] = (other / "models").as_posix()
        bad_path = TEST_DIR / "paths-bad.json"
        bad_path.write_text(json.dumps(raw_bad, indent=2), encoding="utf-8")
        refused_outside = False
        try:
            bp.read_paths(bad_path)
        except ValueError:
            refused_outside = True
        ck("paths_refuses_outside_both", refused_outside)
        raw_unc = dict(raw)
        raw_unc["models"] = r"\\server\share\models"
        bad_path.write_text(json.dumps(raw_unc, indent=2), encoding="utf-8")
        refused_unc = False
        try:
            bp.read_paths(bad_path)
        except ValueError:
            refused_unc = True
        ck("paths_refuses_unc_with_data_root", refused_unc)
        saved = bp.save_paths({"temp": (chosen / "tmp").as_posix()}, tpaths)
        ck("save_paths_keeps_data_root",
           saved[2].get("data_root") == chosen.as_posix()
           and Path(saved[1]["temp"]).resolve() == (chosen / "tmp").resolve())
        ok_inside = False
        try:
            bp.validate_inside(chosen / "models", root2, "test", data_root=chosen)
            ok_inside = True
        except SystemExit:
            ok_inside = False
        refused_val = False
        try:
            bp.validate_inside(other / "models", root2, "test", data_root=chosen)
        except SystemExit:
            refused_val = True
        ck("validate_inside_uses_data_root", ok_inside and refused_val)

        # 2. Fresh flow with default folder and declining model download
        inst = make_install(TEST_DIR, "fresh-default")
        fs.check_requirements = lambda install_root, data_root=None: [dict(x) for x in ALL_OK]
        downloads = []
        fs.call_download_script = lambda install_root, target, launcher=None: downloads.append(str(target)) or 1
        before_cfgs = {n: sha(inst / "config" / n) for n in fs.CONFIG_FILES
                       if (inst / "config" / n).is_file()}
        status, prompts, messages = run_flow(inst, ["", "n", "n", "y"])
        home = (inst / "model").resolve()
        state = json.loads((inst / "config" / "setup.json").read_text(encoding="utf-8"))
        paths_after = json.loads((inst / "config" / "paths.json").read_text(encoding="utf-8"))
        wanted_dirs = ["models", "logs", "data", "memory", "jspace", "graph", "backups", "temp",
                       "data/website", "data/freedive", "data/freedive/shots"]
        dirs_ok = all((home / d).is_dir() for d in wanted_dirs)
        cfg_model_ok = all(
            paths_after.get(k) == (home / d).as_posix()
            for k, d in (("models", "models"), ("logs", "logs"), ("data", "data"),
                         ("memory", "memory"), ("jspace", "jspace"), ("graph", "graph"),
                         ("backups", "backups"), ("temp", "temp")))
        draft = json.loads((inst / "config" / "drafter.json").read_text(encoding="utf-8"))
        drawn = json.loads((inst / "config" / "ornith.json").read_text(encoding="utf-8"))
        mem = json.loads((inst / "config" / "memory.json").read_text(encoding="utf-8"))
        web = json.loads((inst / "config" / "website.json").read_text(encoding="utf-8"))
        fd = json.loads((inst / "config" / "freedive.json").read_text(encoding="utf-8"))
        cfg_other_ok = (
            draft["models"]["bubba-0.8b"]["path"] == (home / "models" / "Qwen3.5-0.8B-Q4_K_M.gguf").as_posix()
            and draft["drafting"]["mtp_head"] == (home / "models" / "mtp-Qwen3.5-4B-Q4_0.gguf").as_posix()
            and drawn["model"] == (home / "models" / "Ornith-1.5-9B-Q4_K_M.gguf").as_posix()
            and mem["service"]["database"] == (home / "memory" / "memory.db").as_posix()
            and mem["models"]["embed"]["path"] == (home / "models" / "Qwen3-Embedding-0.6B-Q8_0.gguf").as_posix()
            and web["service"]["data_dir"] == (home / "data" / "website").as_posix()
            and web["service"]["static_dir"] == "website"
            and fd["dataDir"] == (home / "data" / "freedive").as_posix())
        backup_dirs = list((home / "backups").glob("setup-config-*"))
        ck("fresh_flow_default_folder_and_config",
           status == "start" and home.is_dir() and dirs_ok and cfg_model_ok and cfg_other_ok
           and paths_after.get("data_root") == home.as_posix()
           and state.get("first_start_done") is True
           and bool(backup_dirs) and (backup_dirs[0] / "paths.json").is_file(),
           {"home": str(home), "status": status, "dirs": dirs_ok, "cfg": cfg_other_ok})
        ask_check = (bool(prompts) and str(home) in prompts[0]
                     and str(inst / "model") in prompts[0]
                     and str(home / "models") in prompts[1]
                     and any("Download the BubbaAI model files" in p for p in prompts)
                     and downloads == []
                     and state["answers"].get("download_models") == "no"
                     and any(f'download-bubba.cmd "{home / "models"}"' in m for m in messages)
                     and any(f'bash download-bubba.sh "{(home / "models").as_posix()}"' in m for m in messages))
        ck("fresh_flow_asks_default_and_declined_download", ask_check,
           {"prompts": prompts, "downloads": downloads, "home": str(home),
            "inst": str(inst), "answer": state["answers"].get("download_models")})
        # Second run with setup done asks nothing.
        old_io = fs.reset_io([])
        try:
            status2, ran2 = fs.run_if_needed([], install_root=inst)
            prompts2 = list(fs.PROMPTS)
        finally:
            fs.restore_io(old_io)
        state2 = json.loads((inst / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("second_run_asks_nothing",
           status2 is None and ran2 is False and prompts2 == []
           and state2.get("first_start_done") is True,
           {"status": status2, "ran": ran2, "prompts": prompts2, "done": state2.get("first_start_done")})

        # 3. Declining the config write leaves existing config unchanged.
        inst2 = make_install(TEST_DIR, "decline-write")
        fs.check_requirements = lambda install_root, data_root=None: [dict(x) for x in ALL_OK]
        before = {n: sha(inst2 / "config" / n) for n in fs.CONFIG_FILES
                  if (inst2 / "config" / n).is_file()}
        status3, prompts3, messages3 = run_flow(inst2, ["", "n", "n", "n"])
        after = {n: sha(inst2 / "config" / n) for n in fs.CONFIG_FILES
                 if (inst2 / "config" / n).is_file()}
        st3 = json.loads((inst2 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("decline_config_write_keeps_configs",
           status3 == 0 and before == after and st3.get("first_start_done") is False
           and not (inst2 / "config" / "setup.json").read_text(encoding="utf-8").count('"confirm_config": true'),
           {"status": status3})

        # 4. Existing folder in config that exists skips the folder question.
        inst3 = make_install(TEST_DIR, "existing-folder")
        existing = TEST_DIR / "already-there"
        existing.mkdir()
        raw3 = json.loads((inst3 / "config" / "paths.json").read_text(encoding="utf-8"))
        raw3["data_root"] = existing.as_posix()
        (inst3 / "config" / "paths.json").write_text(json.dumps(raw3, indent=2), encoding="utf-8")
        status4, prompts4, messages4 = run_flow(inst3, ["n", "n", "y"])
        ck("existing_folder_skips_question",
           status4 == "start" and not any("Where should BubbaAI keep" in p for p in prompts4)
           and json.loads((inst3 / "config" / "paths.json").read_text(encoding="utf-8")).get("data_root")
           == existing.as_posix(),
           {"prompts": prompts4})

        # 5. --models-dir override uses the folder without asking.
        inst4 = make_install(TEST_DIR, "override-folder")
        override = TEST_DIR / "custom drive folder"
        status5, prompts5, messages5 = run_flow(inst4, ["n", "n", "y"], override_models=str(override))
        ck("models_dir_override_no_folder_question",
           status5 == "start" and not any("Where should BubbaAI keep" in p for p in prompts5)
           and (override / "models").is_dir() and (override / "logs").is_dir()
           and json.loads((inst4 / "config" / "paths.json").read_text(encoding="utf-8")).get("data_root")
           == override.resolve().as_posix())

        # 6. Download yes calls the download script with chosen/models; failure resumes.
        inst5 = make_install(TEST_DIR, "download-yes")
        calls = []
        have_models = {"ok": False}

        def fake_download(install_root, target, launcher=None):
            calls.append(str(target))
            if not have_models["ok"]:
                return 1
            Path(target).mkdir(parents=True, exist_ok=True)
            (Path(target) / "fake.gguf").write_bytes(b"GGUF")
            return 0

        fs.call_download_script = fake_download
        status6, prompts6, messages6 = run_flow(inst5, ["", "y", "n", "y"])
        st6 = json.loads((inst5 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("download_yes_calls_script_and_failure_stops",
           status6 == 1 and calls == [str((inst5 / "model" / "models").resolve())]
           and st6.get("first_start_done") is False
           and "models" not in st6.get("completed", []),
           {"calls": calls, "status": status6})
        have_models["ok"] = True
        status7, prompts7, messages7 = run_flow(inst5, ["n", "y"])
        st7 = json.loads((inst5 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("download_failure_resumes_without_reasking",
           status7 == "start" and len(calls) == 2
           and not any("Where should BubbaAI keep" in p for p in prompts7)
           and not any("Download the BubbaAI model files" in p for p in prompts7)
           and st7.get("first_start_done") is True
           and (inst5 / "model" / "models" / "fake.gguf").is_file(),
           {"prompts": prompts7})

        # 7. Requirements install now vs leave to me
        def missing_row(install_root, data_root=None):
            return [{"id": "python", "label": "Python", "ok": True, "detail": "ok", "auto": False},
                    {"id": "packages", "label": "Python packages", "ok": False,
                     "detail": "1 missing: demo", "auto": True, "packages": ["demo"]}]

        old_py_ok = getattr(fs, "python_install_supported", None)
        fs.python_install_supported = lambda: True
        inst6 = make_install(TEST_DIR, "req-install")
        installed = []
        fs.check_requirements = missing_row
        fs.install_requirements = lambda install_root, data_root, pkgs: (installed.append(list(pkgs)) or
                                                                          {"status": "ok", "tail": ""})
        status8, prompts8, messages8 = run_flow(inst6, ["", "y", "n", "n", "y"])
        st8 = json.loads((inst6 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("requirements_install_now",
           status8 == "start" and installed == [["demo"]]
           and st8["answers"].get("requirements_choice") == "install"
           and any("Do you want to download and install the missing requirements now" in p for p in prompts8))
        inst7 = make_install(TEST_DIR, "req-leave")
        installed2 = []
        fs.check_requirements = missing_row
        fs.install_requirements = lambda install_root, data_root, pkgs: (installed2.append(list(pkgs)) or
                                                                          {"status": "ok", "tail": ""})
        status9, prompts9, messages9 = run_flow(inst7, ["", "n", "n", "n", "y"])
        st9 = json.loads((inst7 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("requirements_leave_to_me",
           status9 == "start" and installed2 == []
           and st9["answers"].get("requirements_choice") == "leave"
           and any("Left for you to install" in m for m in messages9))
        # 7b. Pass 142v: on Python newer than 3.14 the install prompt is off by default.
        inst7b = make_install(TEST_DIR, "req-unsupported")
        installed3 = []
        fs.check_requirements = missing_row
        fs.install_requirements = lambda install_root, data_root, pkgs: (installed3.append(list(pkgs)) or
                                                                          {"status": "ok", "tail": ""})
        fs.python_install_supported = lambda: False
        status9b, prompts9b, messages9b = run_flow(inst7b, ["", "n", "y"])
        st9b = json.loads((inst7b / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("requirements_unsupported_python_skips_prompt",
           status9b == "start" and installed3 == []
           and not any("Do you want to download and install the missing requirements now" in p for p in prompts9b)
           and any("Python 3.12 to 3.14" in m for m in messages9b)
           and st9b["answers"].get("requirements_choice") == "leave",
           {"messages": messages9b})
        fs.python_install_supported = lambda: True

        # 8. Restart-needed install saves progress; next run resumes at requirements.
        inst8 = make_install(TEST_DIR, "req-restart")
        fs.check_requirements = missing_row
        first_call = {"n": 0}

        def restart_then_ok(install_root, data_root, pkgs):
            first_call["n"] += 1
            if first_call["n"] == 1:
                return {"status": "restart", "tail": "restart required"}
            return {"status": "ok", "tail": ""}

        fs.install_requirements = restart_then_ok
        status10, prompts10, messages10 = run_flow(inst8, ["", "y"])
        st10 = json.loads((inst8 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("restart_install_saves_progress",
           status10 == 0 and st10.get("first_start_done") is False
           and st10.get("pending_install") is True
           and "folder" in st10.get("completed", []) and "requirements" not in st10.get("completed", []))
        status11, prompts11, messages11 = run_flow(inst8, ["n", "n", "y"])
        st11 = json.loads((inst8 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("resume_after_restart_skips_folder_and_install_question",
           status11 == "start" and first_call["n"] == 2
           and not any("Where should BubbaAI keep" in p for p in prompts11)
           and not any("Do you want to download and install the missing requirements now" in p for p in prompts11)
           and st11.get("first_start_done") is True,
           {"prompts": prompts11, "calls": first_call["n"]})

        # 9. Port in use: retry after it is free, and q pauses with progress.
        inst9 = make_install(TEST_DIR, "port-busy")
        fs.check_requirements = lambda install_root, data_root=None: [dict(x) for x in ALL_OK]
        seq = [[(8089, 4321)], []]
        fs.ports_in_use = lambda: seq.pop(0) if seq else []
        status12, prompts12, messages12 = run_flow(inst9, ["", "n", "n", "", "y"])
        ck("port_in_use_retry",
           status12 == "start" and any("Port 8089 is already in use by pid 4321" in m for m in messages12)
           and any("press Enter to check the ports again" in p for p in prompts12),
           {"prompts": prompts12, "messages": messages12})
        inst10 = make_install(TEST_DIR, "port-quit")
        fs.ports_in_use = lambda: [(8089, 4321)]
        status13, prompts13, messages13 = run_flow(inst10, ["", "n", "n", "q"])
        st13 = json.loads((inst10 / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("port_in_use_quit_pauses_saved",
           status13 == 0 and st13.get("first_start_done") is False
           and any("Port 8089 is already in use" in m for m in messages13)
           and any("Setup paused" in m for m in messages13))
        fs.ports_in_use = lambda: []

        # 10. Fine-tuner folders question creates chosen folders and stores them.
        inst11 = make_install(TEST_DIR, "finetune-folders")
        fs.check_requirements = lambda install_root, data_root=None: [dict(x) for x in ALL_OK]
        hf = TEST_DIR / "my-hf-base"
        ds = TEST_DIR / "my-datasets"
        status14, prompts14, messages14 = run_flow(inst11, ["", "n", "y", str(hf), str(ds), "y"])
        st14 = json.loads((inst11 / "config" / "setup.json").read_text(encoding="utf-8"))
        ftcfg = json.loads((inst11 / "config" / "finetune.json").read_text(encoding="utf-8"))
        main_target = (ftcfg.get("targets") or {}).get("main_4b") or {}
        hf_targets = [t for t in (ftcfg.get("targets") or {}).values()
                      if isinstance(t, dict) and str(t.get("base_hf") or "").startswith(hf.resolve().as_posix() + "/")]
        ck("fine_tuner_folders_asked_and_created",
           status14 == "start" and hf.is_dir() and ds.is_dir()
           and st14["answers"].get("hf_base_folder") == hf.resolve().as_posix()
           and st14["answers"].get("datasets_folder") == ds.resolve().as_posix()
           and ftcfg.get("datasets_subdir") == ds.resolve().as_posix()
           and ftcfg.get("hf_base_root") == hf.resolve().as_posix()
           and ftcfg.get("models_dir") == (inst11 / "model" / "models").resolve().as_posix()
           and str(main_target.get("base_hf") or "").startswith(hf.resolve().as_posix() + "/")
           and len(hf_targets) >= 2 and (hf / "Qwen3.5-4B").is_dir(),
           {"prompts": prompts14, "hf_targets": len(hf_targets), "main_base": main_target.get("base_hf")})

        # 11. Actual requirements reader and no copied model URLs/list in first_start.
        src = (ROOT / "scripts" / "first_start.py").read_text(encoding="utf-8")
        fs.requirement_packages = saved_packages
        real_rows = saved_check(ROOT, TEST_DIR / "real-home")
        pkg_row = next((r for r in real_rows if r["id"] == "packages"), {})
        ck("requirements_real_reader_and_no_model_list",
           "huggingface.co" not in src and "Qwen3" not in src and "resolve/main" not in src
           and len(pkg_row.get("packages") or []) >= 8
           and any(r["id"] == "tools" and r["ok"] for r in real_rows))
        # 12. Shipped relative models folder is not a chosen data folder.
        inst_shipped = make_install(TEST_DIR, "shipped-models")
        (inst_shipped / "models").mkdir(parents=True, exist_ok=True)
        status15, prompts15, messages15 = run_flow(inst_shipped, ["", "n", "n", "y"])
        paths15 = json.loads((inst_shipped / "config" / "paths.json").read_text(encoding="utf-8"))
        ck("shipped_models_folder_is_not_a_chosen_folder",
           status15 == "start" and any("Where should BubbaAI keep" in p for p in prompts15)
           and paths15.get("data_root") == (inst_shipped / "model").resolve().as_posix(),
           {"prompts": prompts15[:2], "data_root": paths15.get("data_root")})

        # 13. Rerun setup remaps absolute model paths from the old folder.
        old_models = TEST_DIR / "old-place" / "models"
        new_models = TEST_DIR / "new-place" / "models"
        old_file = (old_models / "Qwen3.5-4B-Q4_K_M.gguf").resolve().as_posix()
        mapped = fs._map_model_path(old_file, new_models, old_models)
        ck("map_model_path_remaps_old_absolute_models",
           mapped == (new_models / "Qwen3.5-4B-Q4_K_M.gguf").resolve().as_posix()
           and fs._map_model_path("models/other.gguf", new_models, old_models)
           == (new_models / "other.gguf").resolve().as_posix(),
           {"mapped": mapped})

        # 14. Pending generator runs on a later start once models are present.
        inst_pending = make_install(TEST_DIR, "pending-generator")
        home_pending = inst_pending / "model"
        (home_pending / "models").mkdir(parents=True, exist_ok=True)
        (home_pending / "models" / "dummy.gguf").write_bytes(b"GGUF")
        (inst_pending / "scripts").mkdir(parents=True, exist_ok=True)
        (inst_pending / "scripts" / "phase3_slot_config.py").write_text(
            "import pathlib, sys\n"
            "pathlib.Path(__file__).with_name('gen-ran.txt').write_text('ok', encoding='utf-8')\n"
            "sys.exit(0)\n", encoding="utf-8")
        (inst_pending / "config" / "setup.json").write_text(json.dumps({
            "version": 1, "first_start_done": True, "data_root": home_pending.resolve().as_posix(),
            "answers": {}, "completed": ["folder", "requirements", "models", "extras", "apply"],
            "step": "done", "pending_generator": True}, indent=2), encoding="utf-8")
        saved_just = os.environ.pop("BUBBA_FIRST_START_JUST_RAN", None)
        try:
            res_pending = fs.run_if_needed(install_root=inst_pending,
                                           paths_file=inst_pending / "config" / "paths.json")
        finally:
            if saved_just is not None:
                os.environ["BUBBA_FIRST_START_JUST_RAN"] = saved_just
        state_pending = json.loads((inst_pending / "config" / "setup.json").read_text(encoding="utf-8"))
        ck("pending_generator_updates_on_later_start",
           res_pending == (None, False)
           and (inst_pending / "scripts" / "gen-ran.txt").is_file()
           and not state_pending.get("pending_generator"),
           {"ran": (inst_pending / "scripts" / "gen-ran.txt").is_file()})

        ck("no_exception", True)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_exception"] = False
    finally:
        fs.ports_in_use = saved_ports
        fs.check_requirements = saved_check
        if old_py_ok is None:
            try:
                del fs.python_install_supported
            except Exception:
                pass
        else:
            fs.python_install_supported = old_py_ok
        fs.install_requirements = saved_install
        fs.call_download_script = saved_download
        fs.requirement_packages = saved_packages
        fs.restore_io((None, True, []))
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    bool_checks = {k: bool(v) for k, v in checks.items()}
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    res["pass"] = bool(bool_checks) and all(bool_checks.values()) and not res.get("error")
    res["checks_passed"] = sum(1 for v in bool_checks.values() if v)
    res["checks_total"] = len(bool_checks)
    lines = [f"=== First-start setup test {res['started']} ==="]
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
