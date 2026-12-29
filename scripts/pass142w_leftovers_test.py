#!/usr/bin/env python3
"""Pass 142w leftovers checks (no model needed)."""
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import doc_truth_checks as dtc
import model_sources as ms
import public_bench as pb
import serving_auth as sa
import website_service as web

checks = {}
def ck(name, cond, detail=None):
    checks[name] = bool(cond)
    print(("[PASS] " if cond else "[FAIL] ") + name + ("" if cond else " :: " + str(detail)[:300]))

# M17: clean-install skip path is honest and exits 0
env = dict(os.environ, PHASE9_SKIP_NO_MODELS="1")
r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/phase9_config_validate_test.py")],
                   capture_output=True, text=True, timeout=60, env=env)
ck("m17_clean_install_skip", r.returncode == 0 and "SKIP:" in r.stdout and "RESULT: PASS" in r.stdout, r.stdout[-300:])

# M18: docs name Node.js
ck("m18_node_documented", "Node.js" in (ROOT / "README.md").read_text(encoding="utf-8")
   and "Node.js" in (ROOT / "START.md").read_text(encoding="utf-8"))

# M20: release-gate counts file overrides the constants
with tempfile.TemporaryDirectory() as td:
    (Path(td) / "logs").mkdir()
    (Path(td) / "logs" / "doc-test-counts.json").write_text(json.dumps({"pass142w_test.py": [77, 77]}), encoding="utf-8")
    ck("m20_counts_from_release_file", dtc.load_test_counts(Path(td)).get("pass142w_test.py") == (77, 77))
    # M20: the real gate step runs scripts, writes measured counts, and fails loudly on a failed script.
    tdp = Path(td)
    good = tdp / "fake_good_test.py"
    bad = tdp / "fake_bad_test.py"
    good.write_text('print("fake_good_test: 3/3 checks, result PASS")\n', encoding="utf-8")
    bad.write_text('import sys\nprint("checks passed 1/2")\nsys.exit(1)\n', encoding="utf-8")
    counts_out, json_out = tdp / "counts.json", tdp / "battery.json"
    gate = ROOT / "scripts" / "run_test_battery.py"
    rg = subprocess.run([sys.executable, "-B", str(gate), str(good), "--counts-out", str(counts_out),
                         "--json-out", str(json_out), "--log-dir", str(tdp / "logs")],
                        capture_output=True, text=True, timeout=60)
    rg_data = json.loads(counts_out.read_text(encoding="utf-8")) if counts_out.is_file() else {}
    ck("m20_gate_writer_real_counts",
       rg.returncode == 0 and rg_data.get("fake_good_test.py") == [3, 3]
       and "RESULT: PASS" in rg.stdout, rg.stdout[-300:])
    rb = subprocess.run([sys.executable, "-B", str(gate), str(bad), "--counts-out", str(counts_out),
                         "--json-out", str(json_out), "--log-dir", str(tdp / "logs")],
                        capture_output=True, text=True, timeout=60)
    rb_data = json.loads(json_out.read_text(encoding="utf-8")) if json_out.is_file() else {}
    ck("m20_gate_fails_on_failed_test",
       rb.returncode == 1 and "RESULT: FAIL" in rb.stdout and rb_data.get("result") == "FAIL"
       and rb_data.get("failures") == ["fake_bad_test.py"], rb.stdout[-300:])

# L7: serving_auth atomic write uses the owner-only atomic writer
seen = {}
orig = ms.atomic_write
try:
    def fake(path, text, owner_only=False):
        seen["owner_only"] = owner_only
        Path(path).write_text(text, encoding="utf-8")
    ms.atomic_write = fake
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "auth.json"
        sa._atomic_write(p, "{}")
        ck("l7_owner_only_atomic_write", seen.get("owner_only") is True and p.read_text(encoding="utf-8") == "{}", seen)
finally:
    ms.atomic_write = orig

# L25: full set with too few items is refused
try:
    pb.sample_items("mmlu_pro", [{"id": "x"}], "full")
    ck("l25_full_set_count_guard", False, "no error")
except ValueError as e:
    ck("l25_full_set_count_guard", "full set needs" in str(e), str(e))

# L15: a second live turn on the same key is rejected
svc = object.__new__(web.WebsiteService)
svc._active_lock = threading.Lock()
svc._active_turns = {}
svc._begin_turn("chat:abc", reject_existing=True)
rejected = False
try:
    svc._begin_turn("chat:abc", reject_existing=True)
except ValueError as e:
    rejected = "already running" in str(e)
svc._end_turn("chat:abc")
ck("l15_overlapping_turn_rejected", rejected)

# L1: browse gate refuses a second scan while one is held
acq = web._BROWSE_GATE.acquire(blocking=False)
second = web._BROWSE_GATE.acquire(blocking=False)
if acq:
    web._BROWSE_GATE.release()
if second:
    web._BROWSE_GATE.release()
ck("l1_browse_gate_single_scan", acq is True and second is False)

app = (ROOT / "website/app.js").read_text(encoding="utf-8")
idx = (ROOT / "website/index.html").read_text(encoding="utf-8")
wss = (ROOT / "scripts/website_service.py").read_text(encoding="utf-8")
bms = (ROOT / "scripts/benchmark_service.py").read_text(encoding="utf-8")
ck("m5_service_tool_stop_notice", wss.count("Stop stopped waiting for this call") == 2)
ck("m8_settings_page_state", "settingsPage: null" in app and "state.settingsPage === 'page-benchmarks'" in app
   and "state.settingsPage = det.id" in app)
ck("l3_request_log_query_stripped", '.split("?", 1)[0]' in wss and "entry[\"path\"]" in wss)
ck("l4_apply_errors_surfaced", "apply_error" in (ROOT / "scripts/website_settings.py").read_text(encoding="utf-8")
   and "apply_errors" in (ROOT / "scripts/website_settings.py").read_text(encoding="utf-8"))
ck("l5_limit_save_failure_raises", "The token limit could not be saved" in wss)
ck("l10_tool_name_fragments_append", "cur_name + part" in wss)
ck("l12_mission_thinking_kept", 'rec.get("thinking") or "low"' in (ROOT / "scripts/coding_mission.py").read_text(encoding="utf-8"))
ck("l13_resume_wall_time_not_refunded", "max(float(counters.get(\"wall_time_s\"" in (ROOT / "scripts/coding_mission.py").read_text(encoding="utf-8"))
ck("l18_cw_reasoning_hint", 'id="cw-chat-reasoning-hint"' in idx and "cw-chat-thinking" in app)
ck("l19_preset_note_resets_error_class", "note.className = 'serving-note';" in app and "Adding local server..." in app)
ck("l20_history_load_seq_guard", "loadChatHistory._seq" in app)
ck("l21_model_add_busy_guard", "modelAdd.busy = true" in app and "setModelAddBusyUi" in app)
ck("n2_picker_accessible_name", "btn.setAttribute('aria-label', (btn.dataset.pickLabel || 'Model')" in app)
ck("n3_public_bench_single_suite_loop", bms.count('for b in ref.get("suites") or []:') == 1)
ck("n4_busy_message_no_duplicate_prefix", 'Another run is already using the GPU: {e}' not in bms
   and 'Another run is already using the GPU: {e}' not in (ROOT / "scripts/public_all_sweep.py").read_text(encoding="utf-8"))

passed = sum(1 for v in checks.values() if v)
print(f"pass142w_leftovers_test: {passed}/{len(checks)} checks, result {'PASS' if passed == len(checks) else 'FAIL'}")
sys.exit(0 if passed == len(checks) else 1)
