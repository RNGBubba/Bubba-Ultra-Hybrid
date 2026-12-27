#!/usr/bin/env python3
"""Phase 8 logic checks: tool precedence, auto keyword pick, graph path pick."""
import copy
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase8_common as p
import phase3_slot_config as sc
import website_service as w
import service_guard as sg  # noqa: E402

OUT_TXT = p.LOGS / "phase8-logic-check.txt"
OUT_JSON = p.LOGS / "phase8-logic-check.json"
# Fix pass 6: per-run temp name for the temp config and the log write (no collision between runs)


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def main():
    res = {"started": p.now(), "checks": {}}
    checks = res["checks"]
    try:
        _run_checks(res, checks)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
    res["finished"] = p.now()
    if not res["pass"] and not res.get("traceback"):
        res["failure_summary"] = sg.check_failure_summary(res)
    lines = [f"=== Phase 8 logic check {res['started']} ==="]
    for k, v in checks.items():
        lines.append(f"  {k}: {v}")
    lines.append("graph path display: " + json.dumps((res.get("graph_path") or {}).get("display")))
    if res.get("error"):
        lines.append("ERROR: " + res["error"])
    if res.get("traceback"):
        lines.append(res["traceback"])
    if res.get("failure_summary"):
        lines.append(res["failure_summary"])
    lines.append(f"RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    failed = not res["pass"]
    res["exit_code"] = 0 if res["pass"] else 1
    copies = [write_out(OUT_TXT, "\n".join(lines) + "\n", failed=failed),
              write_out(OUT_JSON, json.dumps(res, indent=2, ensure_ascii=False), failed=failed)]
    print("\n".join(lines))
    for c in copies:
        if c:
            print("FAILED_RUN_LOG:", c)
    return 0 if res["pass"] else 1


def _run_checks(res, checks):
    # Pass 105: keep the new Agent Hub, usage and Settings stores out of the live website data folder.
    tmp_data = p.bp.TEMP / f"_phase8_logic_{os.getpid()}"
    tmp_data.mkdir(parents=True, exist_ok=True)
    svc = w.WebsiteService(p.WEBSITE_JSON, data_dir=tmp_data)

    sel = svc.select_tools({"tools": ["graph", "jspace", "memory"]}, "test")
    checks["precedence_all_three_memory"] = sel["selected"] == "memory" and "multiple" in (sel["note"] or "")
    sel = svc.select_tools({"tools": ["graph", "jspace"]}, "test")
    checks["precedence_jspace_over_graph"] = sel["selected"] == "jspace" and "multiple" in (sel["note"] or "")
    sel = svc.select_tools({"tools": ["memory", "graph"]}, "test")
    checks["precedence_memory_over_graph"] = sel["selected"] == "memory"
    sel = svc.select_tools({"tools": ["graph"]}, "test")
    checks["single_graph"] = sel["selected"] == "graph" and sel["note"] == ""

    # Pass 103a: Auto attaches memory and graph always; J-Space joins when the message asks
    # about earlier steps or "last time"; All attaches every service.
    sel = svc.select_tools({"tool": "auto"}, "Search the graph and show the linked notes.")
    checks["auto_memory_and_graph"] = sel["selected"] == "memory+graph" and sel["keys"] == ["memory", "graph"]
    sel = svc.select_tools({"tool": "auto"}, "Plan a small task with J-Space. Save each step, then read the workspace back.")
    checks["auto_plain_memory_graph"] = sel["selected"] == "memory+graph" and "jspace" not in sel["keys"]
    sel = svc.select_tools({"tool": "auto"}, "What steps did you take earlier? Show me the earlier steps from last time.")
    checks["auto_jspace_on_earlier_steps"] = (sel["selected"] == "memory+jspace+graph"
                                             and sel["keys"] == ["memory", "jspace", "graph"]
                                             and "J-Space added" in (sel["auto_reason"] or ""))
    sel = svc.select_tools({"tool": "auto"}, "Do what we did last time.")
    checks["auto_jspace_on_last_time"] = sel["keys"] == ["memory", "jspace", "graph"]
    sel = svc.select_tools({"tool": "auto"}, "In two short sentences, tell me what Bubba 4B Ultra Hybrid is.")
    checks["auto_plain_memory_graph_always"] = sel["selected"] == "memory+graph"
    sel = svc.select_tools({"tool": "all"}, "anything")
    checks["all_attaches_every_service"] = (sel["selected"] == "memory+jspace+graph"
                                            and sel["keys"] == ["memory", "jspace", "graph"]
                                            and "all tool services attached" in (sel["note"] or ""))
    sel = svc.select_tools({"tool": "none"}, "anything")
    checks["explicit_none"] = sel["selected"] is None
    bad_tool_ok = False
    try:
        svc.select_tools({"tool": "bogus"}, "x")
    except ValueError:
        bad_tool_ok = True
    checks["unknown_tool_400"] = bad_tool_ok
    bad_list_ok = False
    try:
        svc.select_tools({"tools": ["bogus"]}, "x")
    except ValueError:
        bad_list_ok = True
    checks["unknown_tools_list_400"] = bad_list_ok
    bad_tools_type_ok = False
    try:
        svc.select_tools({"tools": "graph"}, "x")
    except ValueError:
        bad_tools_type_ok = True
    checks["tools_string_400"] = bad_tools_type_ok
    empty_tools_ok = False
    try:
        svc.select_tools({"tools": []}, "x")
    except ValueError:
        empty_tools_ok = True
    checks["tools_empty_400"] = empty_tools_ok
    checks["host_guard_strict"] = (
        w.host_allowed("127.0.0.1:8089", 8089) and w.host_allowed("localhost:8089", 8089)
        and not w.host_allowed("evil.example", 8089)
        and not w.host_allowed("127.0.0.1:8089.evil.com", 8089)
        and not w.host_allowed("127.0.0.1:8089@evil.com", 8089)
        and not w.host_allowed("127.0.0.1:9999", 8089)
        and not w.host_allowed("", 8089))
    checks["origin_guard_same_site"] = (
        w.origin_allowed(None, 8089) and w.origin_allowed("http://127.0.0.1:8089", 8089)
        and w.origin_allowed("http://localhost:8089", 8089)
        and not w.origin_allowed("http://evil.example", 8089)
        and not w.origin_allowed("http://127.0.0.1:8089.evil.com", 8089)
        and not w.origin_allowed("null", 8089)
        and not w.origin_allowed("http://127.0.0.1:9999", 8089))

    notes = [
        {"id": "orchid-room", "title": "Orchid Room", "text": "The Orchid Room keeps the seed collection.", "tags": ["room"]},
        {"id": "hidden-store", "title": "Hidden store", "text": "The hidden store is behind a locked door.", "tags": ["store"]},
        {"id": "cabinet-9", "title": "Cabinet 9", "text": "Cabinet 9 is on the west wall.", "tags": ["cabinet"]},
        {"id": "lonely", "title": "Lonely note", "text": "No links here.", "tags": []},
    ]
    links = [
        {"source": "orchid-room", "target": "hidden-store", "relation": "keeps"},
        {"source": "hidden-store", "target": "cabinet-9", "relation": "located_in"},
    ]
    path = svc._longest_path(notes, links)
    checks["graph_longest_is_two_hop"] = bool(path and path["display"] == p.EXPECTED_GRAPH_PATH
                                              and path["hops"] == 2 and len(path["node_ids"]) == 3
                                              and path["relations"] == ["keeps", "located_in"])
    checks["graph_no_links_none"] = svc._longest_path(notes, []) is None

    base_cfg = json.loads(p.WEBSITE_JSON.read_text(encoding="utf-8"))
    valid_models = {"bubba-4b", "bubba-4b-256k", "bubba-4b-coding", "bubba-slot", "bubba-slot-256k",
                    "bubba-9b", "bubba-9b-long"}
    tmp_cfg = p.ROOT / "tmp" / f"_phase8_logic_website_{os.getpid()}.json"

    def generator_rejects(mutate):
        cfg = copy.deepcopy(base_cfg)
        mutate(cfg)
        tmp_cfg.parent.mkdir(parents=True, exist_ok=True)
        try:
            tmp_cfg.write_text(json.dumps(cfg), encoding="utf-8")
            try:
                sc.load_website(tmp_cfg, valid_models=valid_models)
                return False
            except SystemExit:
                return True
        finally:
            if tmp_cfg.exists():
                tmp_cfg.unlink()

    checks["generator_accepts_real_config"] = (
        sc.load_website(p.WEBSITE_JSON, valid_models=valid_models)["service"]["port"] == 8089)
    checks["generator_rejects_wrong_upstream_port"] = generator_rejects(
        lambda c: c["upstreams"].__setitem__("memory", "http://127.0.0.1:8099"))
    checks["generator_rejects_unknown_chat_model"] = generator_rejects(
        lambda c: c["chat_models"].append("no-such-model"))

    res["sample_precedence"] = sel
    res["graph_path"] = path


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
