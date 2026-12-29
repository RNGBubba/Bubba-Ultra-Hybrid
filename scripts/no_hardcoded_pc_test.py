#!/usr/bin/env python3
"""Pass 106a guard test: no hard-coded PC rules in the shipped tree.

Proves:
  1. config/finetune.json commands use {python} and relative script paths, and
     config/freedive.json uses the user deny list config/computer-scope.json
     with no drive path in browser candidates. config/computer-scope.json ships
     empty and editable.
  2. The public tree holds no drive-block rule for any drive letter and no
     owner-private folder name (when the private list is present).
  3. A fresh install on a fake install root with no private file blocks nothing
     and redirects nothing to another drive.
  4. When the owner-private list is present (owner PC), its drive and folder
     rules still block in the bridge and the service.

Light only: no model, no GPU, no helper launch, no real screen or input.
Writes logs/pass106a-no-hardcoded-pc-test.txt and .json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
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
OUT_TXT = LOGS / "pass106a-no-hardcoded-pc-test.txt"
OUT_JSON = LOGS / "pass106a-no-hardcoded-pc-test.json"
TEST_DIR = bp.TEMP / f"_no_hardcoded_pc_{os.getpid()}"

LETTERS = {"C": chr(67) + ":", "E": chr(69) + ":", "F": chr(70) + ":"}
DRIVE_PATH_RE = re.compile(r"(?<![A-Za-z0-9])[" + chr(67) + chr(69) + chr(70) + r"]:[\\/]", re.I)
SKIP_TOP = {"logs", "backups", "private", "BaseResearch", "tools", "models", "tmp", "memory",
            "graph", "jspace", "data", "training", "benchmarks", ".git", "__pycache__"}
TEXT_EXT = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".cmd", ".bat", ".ps1",
            ".html", ".css", ".js", ".toml", ".cfg", ".ini", ".sh"}


class Results:
    def __init__(self):
        self.rows = []
        self.t0 = time.perf_counter()

    def check(self, name, ok, detail="", skipped=False):
        row = {"name": name, "ok": bool(ok), "detail": str(detail)[:400]}
        if skipped:
            row["skip"] = True
        self.rows.append(row)
        return bool(ok)

    def passed(self):
        return sum(1 for r in self.rows if r["ok"] and not r.get("skip"))

    def total(self):
        return sum(1 for r in self.rows if not r.get("skip"))

    def skipped(self):
        return sum(1 for r in self.rows if r.get("skip"))


def tracked_files():
    try:
        raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=str(ROOT))
    except Exception:
        return set()
    return {x.decode("utf-8", "replace") for x in raw.split(b"\0") if x}


def public_files(tracked=None):
    if tracked is None:
        tracked = tracked_files()
    out = []
    skipped_untracked = 0
    scanned_audit_draft = 0
    for p in ROOT.iterdir():
        if p.is_file() and (p.suffix.lower() in TEXT_EXT or p.name == ".gitignore"):
            out.append(p)
    for name in ("scripts", "config", "website", "vault", "GamePlan", "LICENSES"):
        base = ROOT / name
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames
                           if d not in {"__pycache__", "data", "vendor", "phase3-snapshots",
                                        "phase7-snapshots", "phase8-snapshots", "phase4-snapshots",
                                        "phase5-snapshots", ".obsidian", "models"}
                           and not d.startswith("phase") or d == "models" and base.name == "LICENSES"]
            for f in filenames:
                p = Path(dirpath) / f
                # Gitignored audit reports and drafts under GamePlan are not
                # part of the shipped tree (.gitignore Audit-*.md, *draft*.md).
                # A file that is already tracked still ships, so scan it.
                if base.name == "GamePlan" and p.suffix.lower() == ".md" and (
                        f.startswith("Audit-") or "draft" in f.lower()):
                    rel_gp = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
                    if rel_gp in tracked:
                        scanned_audit_draft += 1
                    else:
                        skipped_untracked += 1
                        continue
                if p.suffix.lower() in TEXT_EXT or p.name == ".gitignore":
                    out.append(p)
    return sorted(set(out)), skipped_untracked, scanned_audit_draft


def strip_quoted(line):
    return re.sub(r"`[^`\n]*`|\"[^\"\n]*\"|'[^'\n]*'|\u201c[^\u201d\n]*\u201d|\u2018[^\u2019\n]*\u2019", " ", line)


def deny_rule_patterns():
    drv = "[" + chr(67) + chr(69) + chr(70) + "]"
    deny_words = (r"(?:never|no|not|nothing|do\s+not|don't|must\s+not|cannot|can't|forbidden|banned|"
                  r"avoid|refuse|disallow(?:ed)?|prohibit(?:ed)?|block(?:ed)?|den(?:y|ied))")
    return [
        re.compile(r"\b" + deny_words + r"\b[^\n]{0,50}(?<![A-Za-z0-9])" + drv + r":[\\/]", re.I),
        re.compile(r"(?<![A-Za-z0-9])" + drv + r":[\\/][^\n]{0,50}\b(?:is\s+)?(?:forbidden|banned|"
                   r"not\s+allowed|not\s+used|disallowed|prohibited|never|blocked|off\s+limits)\b", re.I),
        re.compile(r"\b" + deny_words + r"\b[^\n]{0,50}\b" + drv + r"\s+drive\b", re.I),
        re.compile(r"\b" + drv + r"\s+drive\b[^\n]{0,50}\b(?:is\s+)?(?:forbidden|banned|not\s+allowed|"
                   r"not\s+used|disallowed|prohibited|never|blocked|off\s+limits)\b", re.I),
        re.compile(r"\b(?:never|must\s+not|do\s+not|nothing|not\s+allowed)\b[^\n]{0,40}\bsystem\s+drive\b", re.I),
        re.compile(r"\bsystem\s+drive\b[^\n]{0,40}\b(?:is\s+)?(?:forbidden|banned|not\s+allowed|never|blocked)\b", re.I),
    ]


def main():
    res = Results()
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)

        # 1. Shipped config is drive-neutral.
        ft = json.loads((ROOT / "config" / "finetune.json").read_text(encoding="utf-8"))
        cmd_lists = [ft.get("local_trainer_command"), ft.get("embedder_reembed_command"),
                     ft.get("embedder_recall_command"), ft.get("memory_service_stop_command"),
                     ft.get("memory_service_start_command")]
        cmd_lists += list((ft.get("target_trainer_commands") or {}).values())
        cmd_lists = [c for c in cmd_lists if isinstance(c, list)]
        no_drive = all(not DRIVE_PATH_RE.search(str(x)) for c in cmd_lists for x in c)
        py_token = all(c and c[0] == "{python}" for c in cmd_lists)
        rel_scripts = all(len(c) > 2 and c[1] == "-B" and str(c[2]).replace("\\", "/").startswith("scripts/")
                          and (ROOT / str(c[2])).is_file() for c in cmd_lists)
        fd_cfg = json.loads((ROOT / "config" / "freedive.json").read_text(encoding="utf-8"))
        scope = json.loads((ROOT / "config" / "computer-scope.json").read_text(encoding="utf-8"))
        cand_clean = all(not DRIVE_PATH_RE.match(str(x)) for x in (fd_cfg.get("browserCandidates") or []))
        scope_ok = (isinstance(scope, dict) and scope.get("drives") == []
                    and scope.get("folders") == [] and scope.get("paths") == [])
        deny_file_ok = str(fd_cfg.get("denyListFile") or "").replace("\\", "/") == "config/computer-scope.json"
        res.check("1 shipped config has no drive paths; deny list ships empty",
                  no_drive and py_token and rel_scripts and cand_clean and scope_ok and deny_file_ok,
                  f"no_drive={no_drive} py_token={py_token} rel_scripts={rel_scripts} "
                  f"cand_clean={cand_clean} scope_empty={scope_ok} deny_file={deny_file_ok}")

        # 2. Public tree holds no drive-block rule and no owner-private folder name.
        pats = deny_rule_patterns()
        tf = tracked_files()
        scan_files, skipped_untracked, scanned_audit_draft = public_files(tf)
        git_ok = bool(tf)
        tracked_candidates = sum(
            1 for t in tf if t.startswith("GamePlan/") and t.lower().endswith(".md")
            and (os.path.basename(t).startswith("Audit-") or "draft" in os.path.basename(t).lower()))
        skipped_shipped = max(0, tracked_candidates - scanned_audit_draft)
        rule_hits = []
        for p in scan_files:
            rel = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                plain = strip_quoted(line)
                if any(pat.search(plain) for pat in pats):
                    rule_hits.append(f"{rel}:{lineno}")
        private_file = ROOT / "private" / "computer-scope.json"
        private_data = {}
        if private_file.is_file():
            try:
                private_data = json.loads(private_file.read_text(encoding="utf-8"))
            except Exception:
                private_data = {}
        private_names = [str(x) for x in (private_data.get("folders") or []) + (private_data.get("paths") or []) if str(x).strip()]
        name_hits = []
        if private_names:
            for p in scan_files:
                rel = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
                try:
                    low = re.sub(r"https?://\S+|www\.\S+|\S+\.(?:ai|com|org|net|io)\S*", " ",
                                 p.read_text(encoding="utf-8", errors="replace").lower())
                except Exception:
                    continue
                for name in private_names:
                    if name.lower() in low:
                        name_hits.append(f"{rel}:{name}")
        live_doc_hits = []
        live_docs = [ROOT / "README.md", ROOT / "START.md"]
        live_docs += list((ROOT / "vault").rglob("*.md")) if (ROOT / "vault").is_dir() else []
        for p in live_docs:
            try:
                if "private/computer-scope.json" in p.read_text(encoding="utf-8", errors="replace"):
                    live_doc_hits.append(os.path.relpath(str(p), str(ROOT)).replace("\\", "/"))
            except Exception:
                continue
        res.check("2 public tree has no drive-block rule or private folder name",
                  not rule_hits and not name_hits and not live_doc_hits and git_ok
                  and skipped_shipped == 0 and tracked_candidates == scanned_audit_draft,
                  f"rule_hits={rule_hits[:6]} name_hits={name_hits[:6]} live_doc_hits={live_doc_hits[:6]} "
                  f"git_ok={git_ok} tracked_audit_draft={tracked_candidates} "
                  f"skipped_shipped={skipped_shipped} scanned_audit_draft={scanned_audit_draft} "
                  f"skipped_untracked={skipped_untracked} tracked={len(tf)} scanned={len(scan_files)}")

        # 2b. Pass 142v: shipped files carry no hard-coded author work path
        # (the old phase1 download script and runtime-ready.json did).
        work_path_re = re.compile(r"(?<![A-Za-z0-9])(?:[ef]:[\\/]|/[ef]/)Bubba(?![A-Za-z0-9])", re.I)
        work_hits = []
        walk_files = list(scan_files) + [ROOT / "tools" / "freedive" / "vendor" / "venv" / "runtime-ready.json"]
        for p in walk_files:
            rel = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
            if rel.startswith("GamePlan/") or not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                if work_path_re.search(line):
                    work_hits.append(f"{rel}:{lineno}")
        ready_path = ROOT / "tools" / "freedive" / "vendor" / "venv" / "runtime-ready.json"
        ready_target = ""
        try:
            ready_target = str(json.loads(ready_path.read_text(encoding="utf-8")).get("target") or "")
        except Exception:
            pass
        ready_ok = bool(ready_target) and not ready_target.startswith(("/", "\\")) and not re.match(r"^[A-Za-z]:", ready_target)
        res.check("2b shipped files have no hard-coded author work path; runtime-ready target is relative",
                  not work_hits and ready_ok,
                  f"work_hits={work_hits[:8]} runtime_ready_target={ready_target!r}")

        # 3. Fresh install on a fake root with no private file: nothing blocked or redirected.
        fake_root = TEST_DIR / "fake_install_root"
        (fake_root / "config").mkdir(parents=True, exist_ok=True)
        (fake_root / "config" / "freedive.json").write_bytes((ROOT / "config" / "freedive.json").read_bytes())
        (fake_root / "config" / "computer-scope.json").write_bytes((ROOT / "config" / "computer-scope.json").read_bytes())
        bridge0 = fb.FreediveBridge(fake_root, fake_root / "data", config_path=fake_root / "config" / "freedive.json")
        deny0 = bridge0.load_deny()
        empty_deny = all(not deny0.get(k) for k in ("drives", "folders", "paths"))
        paths_ok = True
        base_r = fake_root.resolve()
        for p in (bridge0.fd_dir, bridge0.service_dir, bridge0.shots_dir, bridge0.deny_file):
            try:
                Path(p).resolve().relative_to(base_r)
            except Exception:
                paths_ok = False
        repo_data = [(ROOT / "data" / "freedive").resolve(), (ROOT / "website" / "data").resolve(),
                     (ROOT / "private").resolve(), (ROOT / "config" / "computer-scope.json").resolve()]
        not_redirected = True
        for p in (bridge0.fd_dir, bridge0.service_dir, bridge0.shots_dir, bridge0.deny_file):
            rp = Path(p).resolve()
            for target in repo_data:
                if rp == target or target in rp.parents:
                    not_redirected = False
        c_path = LETTERS["C"] + "\\Windows\\System32\\x.txt"
        e_path = LETTERS["E"] + "\\Bubba\\logs\\x.txt"
        f_path = LETTERS["F"] + "\\SomeFolder\\x.txt"
        nothing_blocked = (not bridge0.denied(c_path) and not bridge0.denied(e_path) and not bridge0.denied(f_path))
        scope0 = bridge0.scope_state()
        svc0 = fs.FreediveService(fake_root / "config" / "freedive.json", root=fake_root)
        svc_under_root = True
        try:
            svc0.data_dir.resolve().relative_to(base_r)
            svc0.shots_dir.resolve().relative_to(base_r)
            svc0.deny_file.resolve().relative_to(base_r)
        except Exception:
            svc_under_root = False
        svc_nothing = (not fs.deny_text(svc0.deny_file, c_path, svc0.extra_deny_file)
                       and not fs.deny_text(svc0.deny_file, e_path, svc0.extra_deny_file))
        try:
            svc0.shutdown()
        except Exception:
            pass
        bridge0.shutdown()
        res.check("3 fresh install fake root: deny list empty, nothing blocked, no redirect",
                  empty_deny and paths_ok and not_redirected and nothing_blocked and not scope0.get("loaded")
                  and not scope0.get("places") and svc_under_root and svc_nothing,
                  f"empty={empty_deny} paths_under_root={paths_ok} not_redirected={not_redirected} "
                  f"nothing_blocked={nothing_blocked} scope_loaded={scope0.get('loaded')} "
                  f"service_under_root={svc_under_root} service_nothing_blocked={svc_nothing}")

        # 4. Owner PC with the private list present: drive and folder rules still block.
        # Pass 142m: use a temporary copy of the config with every data path under
        # TEST_DIR so shutdown() cannot find or stop the live FreeDive service on 8090.
        if private_file.is_file() and private_data:
            owner_cfg = json.loads((ROOT / "config" / "freedive.json").read_text(encoding="utf-8"))
            owner_cfg_dir = TEST_DIR / "ownerdata"
            for key in ("dataDir", "homeDir", "cacheDir", "tempDir", "modelsDir", "shotsDir"):
                owner_cfg[key] = str(owner_cfg_dir / key)
            owner_cfg_path = TEST_DIR / "owner-freedive.json"
            owner_cfg_path.write_text(json.dumps(owner_cfg, indent=2), encoding="utf-8")
            bridge1 = fb.FreediveBridge(ROOT, owner_cfg_dir, config_path=owner_cfg_path)
            owner_temp_ok = TEST_DIR.resolve() in Path(bridge1.service_dir).resolve().parents
            deny1 = bridge1.load_deny()
            drive_rules = [str(x).strip() for x in (private_data.get("drives") or []) if str(x).strip()]
            blocked_drives = all(bridge1.denied(d.rstrip("\\/") + "\\blocked\\file.txt") for d in drive_rules)
            blocked_folders = all(bridge1.denied(n) for n in private_names)
            service_blocks = all(
                fs.deny_text(ROOT / "config" / "computer-scope.json", d.rstrip("\\/") + "\\x.txt", private_file)
                for d in drive_rules) and all(
                fs.deny_text(ROOT / "config" / "computer-scope.json", n, private_file) for n in private_names)
            bridge1.shutdown()
            res.check("4 owner private list still blocks its drives and folders",
                      bool(drive_rules) and blocked_drives and blocked_folders and service_blocks
                      and owner_temp_ok,
                      f"drives={len(drive_rules)} folders={len(private_names)} "
                      f"bridge_drives={blocked_drives} bridge_folders={blocked_folders} service={service_blocks} "
                      f"temp_service_dir={owner_temp_ok}")
        else:
            res.check("4 owner private list still blocks its drives and folders", True,
                      "no private list on this install (fresh install): skipped", skipped=True)

    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    lines = []
    for r in res.rows:
        tag = "[SKIP] " if r.get("skip") else ("[PASS] " if r["ok"] else "[FAIL] ")
        lines.append(tag + r["name"] + ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"no_hardcoded_pc_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
    if res.skipped():
        summary += f" ({res.skipped()} skipped)"
    lines.append(summary)
    out = "\n".join(lines)
    print(out)
    try:
        OUT_TXT.write_text(out + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps({"ok": res.passed() == res.total(), "passed": res.passed(),
                                        "total": res.total(), "skipped": res.skipped(),
                                        "elapsed_s": elapsed, "checks": res.rows},
                                       indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("log write failed:", e)
    return 0 if res.passed() == res.total() else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
