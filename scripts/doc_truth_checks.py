"""Pass 119 doc-truth checks used by phase2_vault_check.py.

Kept in this small module so phase2_vault_check.py keeps its existing line
numbers and old GamePlan line references to it stay valid.
"""
import json
import os
import re
from pathlib import Path


def report_line_refs_past_end_check(ROOT, ref_bt_re, ref_line_re, url_re,
                                    resolve_path, parse_ranges):
    """Every file:line reference in GamePlan must point inside the file.

    Covers every GamePlan markdown file, including audit and swarm reports.
    A ref whose file cannot be resolved is skipped here; a resolved ref past
    the file's last line or below line 1 fails.
    """
    docs = sorted((ROOT / "GamePlan").glob("*.md"))
    checked = 0
    misses = []
    for f in docs:
        rel_f = os.path.relpath(str(f), str(ROOT)).replace("\\", "/")
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except Exception as e:
            misses.append({"file": rel_f, "line": 0,
                           "error": f"{type(e).__name__}: {e}"})
            continue
        for i, line in enumerate(lines, 1):
            urls = [(m.start(), m.end()) for m in url_re.finditer(line)]
            found = []
            bt_spans = []
            for m in ref_bt_re.finditer(line):
                if any(s < m.end() and m.start() < e for s, e in urls):
                    continue
                bt_spans.append((m.start(), m.end()))
                found.append((m.group(1), m.group(2)))
            for m in ref_line_re.finditer(line):
                if any(s < m.end() and m.start() < e for s, e in urls + bt_spans):
                    continue
                found.append((m.group(1), m.group(2)))
            for rel, spec in found:
                target = resolve_path(rel)
                if target is None:
                    continue
                try:
                    target_lines = target.read_text(encoding="utf-8").splitlines()
                except Exception:
                    continue
                for ln, _end in parse_ranges(spec):
                    checked += 1
                    if ln < 1 or ln > len(target_lines):
                        misses.append({
                            "file": rel_f, "line": i,
                            "ref": f"{rel}:{ln}",
                            "reason": f"line out of range (file has {len(target_lines)} lines)",
                        })
    detail = {"docs_checked": len(docs), "refs_checked": checked,
              "miss_count": len(misses), "misses": misses[:100]}
    return len(misses) == 0 and checked > 0, detail


# Clean-clone fallback check totals. The current totals come from the release
# gate step (scripts/run_test_battery.py), which measures real runs and writes
# logs/doc-test-counts.json. That file is runtime output under logs/ and stays
# Git-ignored, so a clean clone with no counts file falls back to these
# constants until the gate runs. A doc line that names one of these scripts
# together with N/N must use the current count. Dated lines that name an older
# pass keep that pass's count as history and are skipped.
DOC_TEST_COUNTS = {
    "do_not_touch_test.py": (327, 327),
    "no_hardcoded_pc_test.py": (5, 5),
    "freedive_test.py": (20, 20),
    "computer_use_extras_test.py": (18, 18),
    "coding_workspace_test.py": (133, 133),
    "website_settings_v2_test.py": (48, 48),
    "website_settings_test.py": (27, 27),
    "notices_test.py": (16, 16),
    "public_suites_test.py": (10, 10),
    "walkthrough_fixes_test.py": (18, 18),
    "coding_chat_test.py": (112, 112),
    "coding_mission_test.py": (46, 46),
    "website_theme_test.py": (39, 39),
    "website_usage_test.py": (28, 28),
    "website_agents_test.py": (28, 28),
    "website_skills_test.py": (22, 22),
    "website_concurrency_test.py": (17, 17),
    "website_limits_test.py": (14, 14),
    "website_reasoning_test.py": (13, 13),
    "website_data_check_test.py": (6, 6),
    "browser_service_test.py": (33, 33),
    "website_mcp_test.py": (27, 27),
    "freedive_runtime_test.py": (8, 8),
    "website_history_test.py": (44, 44),
    "website_commands_test.py": (51, 51),
    "public_bench_controls_test.py": (10, 10),
    "finetune_bench_test.py": (438, 438),
    "model_sources_test.py": (63, 63),
    "stop_tool_cancel_test.py": (6, 6),
    "launcher_check.py": (35, 35), "first_start_test.py": (26, 26), "pass142v_test.py": (49, 49),
    "banned_names_scan_test.py": (1, 1), "pass142e_test.py": (24, 24),
    "pass142f_test.py": (19, 19),
    "pass142g_test.py": (31, 31), "pass142h_test.py": (30, 30), "website_attachments_test.py": (27, 27),
    "pass142w_test.py": (33, 33), "pass142w_leftovers_test.py": (24, 24),
    "pass142w_memory_jspace_test.py": (14, 14), "qa_142w_browser.py": (13, 13),
    "doc_truth_checks.py": (4, 4),
}


def load_test_counts(root):
    """Read real counts from logs/doc-test-counts.json when the gate wrote them.

    The counts file is written by scripts/run_test_battery.py from real test
    output. It stays Git-ignored under logs/; without it (a clean clone) the
    embedded DOC_TEST_COUNTS fallback is used.
    """
    counts = dict(DOC_TEST_COUNTS)
    p = Path(root) / "logs" / "doc-test-counts.json"
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, (list, tuple)) and len(v) == 2:
                        a, b = v
                        if not isinstance(a, bool) and not isinstance(b, bool):
                            a, b = int(a), int(b)
                            if b > 0 and 0 <= a <= b:
                                counts[k] = (a, b)
        except Exception:
            pass
    return counts


def _doc_count_line_is_history(line, latest):
    for m in re.finditer(r"\b(?:fix\s+pass|pass|phase)\s+(\d+)[a-z]?\b", line, re.I):
        if int(m.group(1)) < latest - 1:
            return True
    return bool(re.search(r"\b(?:was|were|old|history|historic|at the time|dated|then)\b", line, re.I))


def doc_test_counts_check(ROOT, VAULT):
    """A doc test count naming a script must match that script's real count."""
    nums = []
    for p in (ROOT / "GamePlan").glob("*.md"):
        m = re.match(r"(\d+)-", p.name)
        if m:
            nums.append(int(m.group(1)))
    latest = max(nums) if nums else 0
    docs = []
    for name in ("README.md", "START.md", "NOTICE", "MODEL-LICENCES.md",
                 "THIRD-PARTY-NOTICES.md", "LICENSES/README.md"):
        p = ROOT / name
        if p.is_file():
            docs.append(p)
    for p in sorted(VAULT.rglob("*.md")):
        q = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
        if "80 Work on the project/Logs/" in q:
            continue
        if q.endswith("70 Tests and benchmarks/Benchmarks.md"):
            continue
        docs.append(p)
    for p in sorted((ROOT / "GamePlan").glob("*.md")):
        m = re.match(r"(\d+)-", p.name)
        if m and int(m.group(1)) >= latest - 1:
            docs.append(p)
    script_re = re.compile(r"([A-Za-z0-9_./\\-]+\.py)")
    count_re = re.compile(r"(?<![0-9])(\d+)\s*/\s*(\d+)(?![0-9])")
    checked = 0
    issues = []
    counts = load_test_counts(ROOT)
    for p in docs:
        rel_f = os.path.relpath(str(p), str(ROOT)).replace("\\", "/")
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except Exception as e:
            issues.append({"file": rel_f, "line": 0,
                           "reason": f"{type(e).__name__}: {e}"})
            continue
        for i, line in enumerate(lines, 1):
            if _doc_count_line_is_history(line, latest):
                continue
            sp = [(m.start(), m.end(),
                   os.path.basename(m.group(1).replace("\\", "/")))
                  for m in script_re.finditer(line)]
            cp = [(m.start(), m.end(), int(m.group(1)), int(m.group(2)))
                  for m in count_re.finditer(line)]
            if not sp or not cp:
                continue
            used = set()
            for cs, ce, a, b in cp:
                best = None
                for ss, se, name in sp:
                    if name not in counts:
                        continue
                    if ss >= ce:
                        gap = ss - ce
                    elif cs >= se:
                        gap = cs - se
                    else:
                        gap = 0
                    if gap > 80:
                        continue
                    between = line[min(ce, se):max(ce, se)]
                    if ";" in between or "." in between:
                        continue
                    if best is None or gap < best[0]:
                        best = (gap, name)
                if best is None or (cs, ce) in used:
                    continue
                used.add((cs, ce))
                checked += 1
                name = best[1]
                exp = counts[name]
                if (a, b) != exp:
                    issues.append({"file": rel_f, "line": i, "script": name,
                                   "claimed": f"{a}/{b}",
                                   "true": f"{exp[0]}/{exp[1]}",
                                   "text": line.strip()[:220]})
    detail = {"docs_checked": len(docs), "counts_checked": checked,
              "issue_count": len(issues), "issues": issues[:100],
              "latest_report": latest}
    return len(issues) == 0 and checked > 0, detail


def server_ports_table_check(VAULT):
    """The 8089 website row and the 8090 FreeDive row each have 3 cells and match code."""
    p = VAULT / "20 Server and engine" / "Server and Ports.md"
    lines = p.read_text(encoding="utf-8").splitlines()
    row89 = next((x for x in lines if x.startswith("| 8089 |")), "")
    row90 = next((x for x in lines if x.startswith("| 8090 |")), "")
    cells89 = [c.strip() for c in row89.strip().strip("|").split("|")]
    cells90 = [c.strip() for c in row90.strip().strip("|").split("|")]
    ok = (len(cells89) == 3 and len(cells90) == 3
          and "website service" in cells89[1] and "scripts\\website_service.py" in cells89[2]
          and "bubba-website" in cells89[2]
          and "FreeDive computer-use helper" in cells90[1]
          and "scripts\\freedive_service.py" in cells90[2] and "bubba-freedive" in cells90[2]
          and "bubba-website" not in cells90[2])
    detail = {"row_8089_cells": len(cells89), "row_8090_cells": len(cells90),
              "row_8089": cells89[:2], "row_8090": cells90[:2]}
    return ok, detail


def main():
    """Standalone CLI: run the doc-truth checks and exit 1 on any failure."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import phase2_vault_check as p2
    root, vault = p2.ROOT, p2.VAULT
    past_ok, past_detail = report_line_refs_past_end_check(
        root, p2.REF_LINE_BT_RE, p2.REF_LINE_RE, p2.REF_URL_RE,
        p2._resolve_ref_path, p2._parse_ref_ranges)
    counts_ok, counts_detail = doc_test_counts_check(root, vault)
    ports_ok, ports_detail = server_ports_table_check(vault)
    backup_ok, backup_detail = p2.report_backup_paths_check()
    checks = {
        "report_line_refs_past_end": past_ok,
        "doc_test_counts": counts_ok,
        "server_ports_table": ports_ok,
        "report_backup_paths": backup_ok,
    }
    for name, ok in checks.items():
        print(("[PASS] " if ok else "[FAIL] ") + name)
    if not counts_ok:
        for issue in counts_detail.get("issues", []):
            print("  DOC COUNT:", issue)
    if not past_ok:
        for miss in past_detail.get("misses", [])[:20]:
            print("  PAST END:", miss)
    if not ports_ok:
        print("  PORTS:", ports_detail)
    if not backup_ok:
        print("  BACKUPS:", backup_detail)
    passed = sum(1 for v in checks.values() if v)
    print(f"doc_truth_checks: {passed}/{len(checks)} checks, result {'PASS' if passed == len(checks) else 'FAIL'}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
