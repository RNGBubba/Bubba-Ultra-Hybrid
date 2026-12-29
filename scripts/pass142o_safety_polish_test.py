#!/usr/bin/env python3
"""Pass 142o safety polish test (light; no model, no GPU, no live stack call).

Proves the three leftovers from release gate 6 plus the non-shipped config scan:
  1. delete_chat_shots skips any shot id that is not `[A-Za-z0-9_-]+`, so a
     traversal id deletes no file outside its own shots folder; the register_shot
     prune loop has the same guard.
  2. A WebsiteService config that omits data_dir uses a temporary folder under
     tmp/ instead of the real website/data/freedive.
  3. A non-shipped config with no local computer-scope.json copy gets an empty
     temp scope file as denyListFile, and the real config/computer-scope.json is
     never read by that config.
  4. A FreediveBridge with a non-shipped config that omits dataDir, shotsDir and
     denyListFile keeps every path inside its own data_dir and never writes or
     deletes under the real data folders or scope file.

Real files (config/freedive.json, config/computer-scope.json, data/freedive,
website/data/freedive) are fingerprinted before and after and must match.
Writes logs/pass142o-safety-polish-test.txt and .json.
"""
import hashlib
import json
import os
import shutil
import socket
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import freedive_bridge as fb  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass142o-safety-polish-test.txt"
OUT_JSON = LOGS / "pass142o-safety-polish-test.json"
TEST_DIR = bp.TEMP / f"_pass142o_safety_{os.getpid()}"
REAL_CFG = ROOT / "config" / "freedive.json"
REAL_SCOPE = ROOT / "config" / "computer-scope.json"
REAL_DATA = ROOT / "data" / "freedive"
REAL_SITE_DATA = ROOT / "website" / "data" / "freedive"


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
        if 1024 <= port <= 65535 and port not in sg.PORTS.values():
            return port
    raise RuntimeError("no free test port")


def file_sha(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except Exception:
        return None


def tree_fingerprint(base):
    base = Path(base)
    out = {}
    if not base.exists():
        return out
    for p in sorted(base.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(base)).replace("\\", "/")] = file_sha(p)
    return out


def real_fingerprint():
    return {
        "freedive_cfg": file_sha(REAL_CFG),
        "scope": file_sha(REAL_SCOPE),
        "data": tree_fingerprint(REAL_DATA),
        "site_data": tree_fingerprint(REAL_SITE_DATA),
    }


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2), encoding="utf-8")
    return Path(path)


def check_delete_chat_shots(res, tmp):
    base = tmp / "part1"
    data_dir = base / "data"
    fd_base = data_dir / "freedive"
    shots_dir = fd_base / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    deny = write_json(base / "deny.json", {"drives": [], "folders": [], "paths": [], "windows": []})
    cfg = write_json(base / "freedive.json", {
        "dataDir": str(fd_base),
        "shotsDir": str(shots_dir),
        "denyListFile": str(deny),
    })
    bridge = fb.FreediveBridge(ROOT, data_dir, config_path=cfg)
    victim_fd = fd_base / "victim.jpg"
    victim_data = data_dir / "victim.jpg"
    victim_tmp = base / "victim.jpg"
    for v in (victim_fd, victim_data, victim_tmp):
        v.write_bytes(b"victim-not-a-shot")
    ok_file = shots_dir / "ok1.jpg"
    ok_file.write_bytes(b"ok-shot")
    bridge._shot_index = {
        "ok1": {"shot_id": "ok1", "chat_id": "c1", "ts": time.time()},
        "../victim": {"shot_id": "../victim", "chat_id": "c1", "ts": time.time()},
        "../../victim": {"shot_id": "../../victim", "chat_id": "c1", "ts": time.time()},
        "../../../victim": {"shot_id": "../../../victim", "chat_id": "c1", "ts": time.time()},
        "..\\..\\victim": {"shot_id": "..\\..\\victim", "chat_id": "c1", "ts": time.time()},
    }
    removed = bridge.delete_chat_shots("c1")
    traversal_ok = (removed == 1 and not ok_file.exists()
                    and victim_fd.is_file() and victim_data.is_file() and victim_tmp.is_file())
    res.check("1 delete_chat_shots skips traversal ids and deletes nothing outside its folder",
              traversal_ok,
              f"removed={removed} ok_exists={ok_file.exists()} victims="
              f"{victim_fd.is_file()},{victim_data.is_file()},{victim_tmp.is_file()}")

    # The register_shot prune loop uses the same id guard.
    bridge.max_shots_per_chat = 1
    bridge._shot_index["../victim"] = {"shot_id": "../victim", "chat_id": "prune", "ts": 1.0}
    pruned = bridge.register_shot("ok3", "prune")
    prune_ok = (victim_fd.is_file() and "../victim" in pruned and "ok3" in bridge._shot_index)
    res.check("1b register_shot prune skips a traversal id and keeps the outside file",
              prune_ok, f"pruned={pruned} victim={victim_fd.is_file()}")
    try:
        bridge.shutdown()
    except Exception:
        pass


def check_missing_data_dir(res, tmp, temp_data_dirs):
    base = tmp / "part2"
    cfg_dir = base / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    for p in sorted((ROOT / "config").glob("*.json")):
        if p.name == "serving-auth.json":
            continue
        shutil.copy2(p, cfg_dir / p.name)
    site_cfg_path = cfg_dir / "website.json"
    site_cfg = json.loads(site_cfg_path.read_text(encoding="utf-8"))
    site_cfg["service"]["port"] = free_port()
    site_cfg["service"].pop("data_dir", None)
    write_json(site_cfg_path, site_cfg)
    svc = None
    try:
        svc = web.WebsiteService(
            site_cfg_path, port=site_cfg["service"]["port"],
            log_file=base / "website.log", request_log=base / "requests.jsonl",
            pid_file=base / "pids.json", children_file=base / "children.json",
            site_kill_log=base / "kill.log")
        real_site = (ROOT / "website" / "data").resolve()
        d = Path(svc.data_dir).resolve()
        temp_data_dirs.append(d)
        under_tmp = (ROOT / "tmp").resolve() in d.parents
        not_real = d != real_site and real_site not in d.parents
        fd = svc.freedive
        inside = all(d in Path(p).resolve().parents or Path(p).resolve() == d
                     for p in (fd.fd_dir, fd.shots_dir, fd.service_dir, fd.config_path))
        no_real = all(not (Path(p).resolve() == real_site or real_site in Path(p).resolve().parents
                           or Path(p).resolve() == REAL_SITE_DATA
                           or REAL_SITE_DATA in Path(p).resolve().parents)
                      for p in (fd.fd_dir, fd.shots_dir, fd.service_dir, fd.config_path))
        res.check("2 config with no data_dir uses a temp folder, not real website/data",
                  under_tmp and not_real and inside and no_real and d.is_dir(),
                  f"data_dir={d} under_tmp={under_tmp} not_real={not_real} "
                  f"fd_inside={inside} no_real={no_real}")
    finally:
        if svc is not None:
            try:
                svc.freedive.shutdown()
            except Exception:
                pass


def check_deny_file(res, tmp):
    real_scope_resolved = str(REAL_SCOPE.resolve()).lower()
    # 3a. Non-shipped website config with no local scope copy -> temp empty scope file.
    base = tmp / "part3a"
    cfg_dir = base / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "config" / "website.json", cfg_dir / "website.json")
    data_dir = base / "data"
    read_paths = []
    real_read_text = Path.read_text

    def spy(self, *a, **k):
        try:
            read_paths.append(str(Path(self).resolve()).lower())
        except Exception:
            pass
        return real_read_text(self, *a, **k)

    Path.read_text = spy
    bridge = None
    try:
        cfg_path = web._temp_freedive_config(ROOT, cfg_dir / "website.json", data_dir)
        bridge = fb.FreediveBridge(ROOT, data_dir, config_path=cfg_path)
        user_deny = bridge.load_deny(include_private=False)
        scope = bridge.scope_state()
    finally:
        Path.read_text = real_read_text
        if bridge is not None:
            try:
                bridge.shutdown()
            except Exception:
                pass
    cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    deny_path = Path(cfg.get("denyListFile") or "").resolve()
    empty_scope = (str(data_dir.resolve()).lower() in str(deny_path).lower()
                   and str(deny_path).lower() != real_scope_resolved
                   and deny_path.is_file())
    scope_data = json.loads(deny_path.read_text(encoding="utf-8")) if deny_path.is_file() else {}
    empty_lists = all(scope_data.get(k) == [] for k in ("drives", "folders", "paths", "windows"))
    not_read = real_scope_resolved not in read_paths
    res.check("3 non-shipped config with no scope copy uses an empty temp scope; real scope not read",
              empty_scope and empty_lists and not_read and scope.get("ok") is True
              and not any(user_deny.get(k) for k in ("drives", "folders", "paths", "windows")),
              f"deny={deny_path} empty={empty_lists} real_scope_read={not not_read} "
              f"scope_loaded={scope.get('loaded')}")

    # 3b. A local copy beside the test config is still used.
    base2 = tmp / "part3b"
    cfg_dir2 = base2 / "config"
    cfg_dir2.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "config" / "website.json", cfg_dir2 / "website.json")
    copy_scope = write_json(cfg_dir2 / "computer-scope.json",
                            {"drives": [], "folders": ["Scope Marker"], "paths": [], "windows": []})
    data_dir2 = base2 / "data"
    cfg_path2 = web._temp_freedive_config(ROOT, cfg_dir2 / "website.json", data_dir2)
    bridge2 = fb.FreediveBridge(ROOT, data_dir2, config_path=cfg_path2)
    deny2 = bridge2.load_deny()
    uses_copy = (Path(json.loads(Path(cfg_path2).read_text(encoding="utf-8"))["denyListFile"]).resolve()
                 == copy_scope.resolve() and "Scope Marker" in (deny2.get("folders") or []))
    try:
        bridge2.shutdown()
    except Exception:
        pass
    res.check("3b local scope copy beside the test config is used as denyListFile",
              uses_copy, f"marker_present={uses_copy}")

    # 3c. A temp config copied from the shipped freedive.json keeps the relative
    # denyListFile value; a non-shipped config must still not read the real scope.
    base2c = tmp / "part3c"
    data_dir2c = base2c / "data"
    shipped_copy = json.loads(REAL_CFG.read_text(encoding="utf-8"))
    for key in ("dataDir", "homeDir", "cacheDir", "tempDir", "modelsDir", "shotsDir"):
        shipped_copy[key] = str(data_dir2c / "freedive" / key)
    cfg2c = write_json(base2c / "freedive.json", shipped_copy)
    reads2c = []

    def spy2c(self, *a, **k):
        try:
            reads2c.append(str(Path(self).resolve()).lower())
        except Exception:
            pass
        return real_read_text(self, *a, **k)

    Path.read_text = spy2c
    try:
        bridge2c = fb.FreediveBridge(ROOT, data_dir2c, config_path=cfg2c)
    finally:
        Path.read_text = real_read_text
    deny2c = Path(bridge2c.deny_file).resolve()
    inside2c = str(data_dir2c.resolve()).lower() in str(deny2c).lower() and deny2c.is_file()
    not_read2c = real_scope_resolved not in reads2c
    try:
        bridge2c.shutdown()
    except Exception:
        pass
    res.check("3c copied shipped config keeps relative scope name but uses temp empty scope, real scope not read",
              inside2c and not_read2c and str(deny2c).lower() != real_scope_resolved,
              f"deny_in_temp={inside2c} real_scope_not_read={not_read2c}")

    # 4. Bridge with a non-shipped config that omits dataDir, shotsDir and denyListFile.
    base3 = tmp / "part4"
    data_dir3 = base3 / "data"
    cfg3 = write_json(base3 / "freedive-min.json", {
        "installHome": str(ROOT / "tools" / "freedive"),
        "pythonExe": sys.executable,
        "helperScript": str(ROOT / "scripts" / "freedive_fake_helper.py"),
    })
    reads3 = []

    def spy3(self, *a, **k):
        try:
            reads3.append(str(Path(self).resolve()).lower())
        except Exception:
            pass
        return real_read_text(self, *a, **k)

    Path.read_text = spy3
    try:
        bridge3 = fb.FreediveBridge(ROOT, data_dir3, config_path=cfg3)
    finally:
        Path.read_text = real_read_text
    paths3 = [Path(bridge3.fd_dir), Path(bridge3.service_dir), Path(bridge3.shots_dir),
              Path(bridge3.deny_file), Path(bridge3.state_file)]
    d3 = data_dir3.resolve()
    all_inside = all(p.resolve() == d3 or d3 in p.resolve().parents for p in paths3)
    real_targets = [(ROOT / "data").resolve(), (ROOT / "website" / "data").resolve(),
                    REAL_SCOPE.resolve()]
    not_real = all(all(p.resolve() != t and t not in p.resolve().parents for t in real_targets)
                   for p in paths3)
    scope_not_read = real_scope_resolved not in reads3
    # No port file in the temp service dir, so shutdown cannot reach the live 8090 service.
    target = bridge3._service_target()
    try:
        bridge3.shutdown()
    except Exception:
        pass
    res.check("4 non-shipped bridge config with no data paths stays in its own data_dir",
              all_inside and not_real and scope_not_read and target == (None, None),
              f"inside={all_inside} not_real={not_real} scope_not_read={scope_not_read} "
              f"service_target={target}")
    res.check("4b bridge temp service dir has no live port or token file",
              not (Path(bridge3.service_dir) / "service-port.txt").exists()
              and not (Path(bridge3.service_dir) / "service-token.txt").exists(),
              f"service_dir={bridge3.service_dir}")


def main():
    res = Results()
    temp_data_dirs = []
    before = real_fingerprint()
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        check_delete_chat_shots(res, TEST_DIR)
        check_missing_data_dir(res, TEST_DIR, temp_data_dirs)
        check_deny_file(res, TEST_DIR)
        after = real_fingerprint()
        res.check("5 real config, scope, data/freedive and website/data/freedive are unchanged",
                  before == after, f"same={before == after}")
    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)
        for d in temp_data_dirs:
            shutil.rmtree(d, ignore_errors=True)

    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"]
                     + ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"pass142o_safety_polish_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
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
