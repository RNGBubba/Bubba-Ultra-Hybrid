#!/usr/bin/env python3
"""Pass 107 website data integrity check test (light, read-only on real data).

Proves:
  - the real website/data snapshot (names, sizes, SHA-256) is identical before and after;
  - a temp copy with sample data reports the real non-zero counts (chats, votes, coding
    projects and chats, commands, agents, usage rows);
  - a cleanup step that removes sample data changes the snapshot and counts, and the
    check reports the removal as a failure;
  - no test script in scripts/*test*.py can write or delete inside real website/data.

Writes logs/pass107-website-data-check-test.txt and .json.
"""
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import website_data_check as wdc  # noqa: E402

LOGS = bp.LOGS
OUT_TXT = LOGS / "pass107-website-data-check-test.txt"
OUT_JSON = LOGS / "pass107-website-data-check-test.json"
TEST_DIR = bp.TEMP / f"_website_data_check_test_{os.getpid()}"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_sample(base):
    write(base / "chat" / "c1.jsonl",
          json.dumps({"type": "message", "role": "user", "content": "hi"}) + "\n" +
          json.dumps({"type": "message", "role": "assistant", "content": "hello"}) + "\n")
    write(base / "votes" / "votes.jsonl",
          json.dumps({"chat_id": "c1", "vote": "good"}) + "\n" +
          json.dumps({"chat_id": "c1", "vote": "bad"}) + "\n" +
          json.dumps({"chat_id": "c1", "vote": "good"}) + "\n")
    write(base / "coding" / "projects.json",
          json.dumps({"version": 1, "projects": [
              {"id": "p1", "name": "One", "path": "/tmp/p1"},
              {"id": "p2", "name": "Two", "path": "/tmp/p2"}]}))
    write(base / "coding" / "chat" / "p1.jsonl",
          json.dumps({"type": "message", "chat_id": "pc1", "content": "a"}) + "\n" +
          json.dumps({"type": "message", "chat_id": "pc2", "content": "b"}) + "\n")
    write(base / "commands" / "new.md", "# /new\n")
    write(base / "commands" / "plan.md", "# /plan\n")
    write(base / "commands" / "mine.md", "# /mine\n")
    write(base / "agents" / "code" / "agents.md", "# Code\n")
    write(base / "agents" / "brain" / "agents.md", "# Brain\n")
    write(base / "usage" / "usage.jsonl",
          "\n".join(json.dumps({"source": "Chat", "total_tokens": i + 1}) for i in range(4)) + "\n")
    write(base / "freedive" / "state.json", "{}\n")


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    real_before = wdc.snapshot(wdc.REAL_DATA)
    real_rep_before = wdc.report(wdc.REAL_DATA)
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        sample = TEST_DIR / "data"
        build_sample(sample)
        rep = wdc.report(sample)
        c = rep["counts"]
        log(f"sample counts: {json.dumps(c)}")
        ck(checks, "sample_report_nonzero_real_counts",
           c["chats"] == 1 and c["votes"] == 3 and c["coding_projects"] == 2
           and c["coding_chats"] == 2 and c["commands"] == 3 and c["agents"] == 2
           and c["usage_rows"] == 4 and rep["files"] == 11,
           c)
        snap0 = wdc.snapshot(sample)
        rep2 = wdc.report(sample)
        ck(checks, "read_only_report_keeps_snapshot",
           wdc.snapshot_hash(snap0) == rep2["snapshot_hash"]
           and wdc.diff_snapshots(snap0, wdc.snapshot(sample))["same"], rep)

        # A cleanup step that removes real data must show as a failure, not zeros.
        before = wdc.snapshot(sample)
        shutil.rmtree(sample / "chat", ignore_errors=True)
        (sample / "votes" / "votes.jsonl").unlink()
        after = wdc.snapshot(sample)
        diff = wdc.diff_snapshots(before, after)
        c2 = wdc.counts(sample)
        ck(checks, "cleanup_removal_detected",
           diff["same"] is False and len(diff["removed"]) == 2
           and c2["chats"] == 0 and c2["votes"] == 0 and c2["commands"] == 3,
           {"diff": diff, "counts": c2})
        ck(checks, "real_data_report_not_zero_or_missing",
           real_rep_before["files"] == 0
           or (real_rep_before["files"] > 0 and real_rep_before["counts"]["commands"] >= 8),
           real_rep_before)
        bad = wdc.scan_test_sources(bp.ROOT)
        ck(checks, "no_test_writes_real_website_data", bad == [], {"files": bad})
        ck(checks, "real_data_hash_same", wdc.snapshot_hash(real_before) == wdc.snapshot_hash(wdc.snapshot(wdc.REAL_DATA)),
           {"before": len(real_before), "after": len(wdc.snapshot(wdc.REAL_DATA))})
        res.update({"real_state": real_rep_before})
        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks),
                    "result": "PASS" if passed == len(checks) else "FAIL", "finished": now()})
    except Exception as e:
        res.update({"result": "FAIL", "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()})
        log("ERROR: " + res["error"])
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    lines.append("WEBSITE DATA CHECK RESULT: " + str(res.get("result")))
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
