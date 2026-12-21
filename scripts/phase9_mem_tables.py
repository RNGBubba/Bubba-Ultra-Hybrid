#!/usr/bin/env python3
"""Phase 9 Part 2A read-only helper: print the memory rerun tables from the JSON files.

No GPU, no model load, no file edits. Reads logs/phase9-mem-*.json and prints the
numbers used in the vault notes so the doc and the JSON cannot drift apart.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"


def load(tag):
    p = LOGS / f"phase9-mem-{tag}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def j(v, n=None):
    s = json.dumps(v, ensure_ascii=False)
    return s if n is None else s[:n]


def show_recall():
    d = load("recall")
    if not d:
        return print("recall: missing")
    print("== recall ==")
    for k in ("started", "finished", "swap_start_s", "graph_start", "jspace_start", "memory_start",
              "mode_a_baseline", "after_recall", "graph_check_after_recall", "budget", "summary",
              "child_startup_s", "live_db_unchanged", "live_db_before", "live_db_after"):
        print(f"  {k}: {j(d.get(k))}")
    w4, ws = d.get("warm_4b") or {}, d.get("warm_slot") or {}
    print(f"  warm_4b: ready={w4.get('load_to_ready_s')} wall={w4.get('request_wall_s')} status={w4.get('status')} reply={w4.get('reply')!r}")
    print(f"  warm_slot: ready={ws.get('load_to_ready_s')} wall={ws.get('request_wall_s')} status={ws.get('status')} reply={ws.get('reply')!r}")
    print(f"  graph_cycles: {j([(c['run'], c['status'], c['elapsed_s'], c['best_path']) for c in d.get('graph_cycles', [])])}")
    print(f"  jspace_cycles: {j([(c['run'], c['statuses'], c['steps'], c['elapsed_s']) for c in d.get('jspace_cycles', [])])}")
    for q in d.get("queries", []):
        print(f"  {q['id']}: hits {q['top1_hits']}/3 top3 {q['top3_hits']}/3 mean_wall={q['mean_elapsed_s']} "
              f"embed={q['mean_embed_ms']} rerank={q['mean_rerank_ms']} db_graph={q['mean_db_graph_ms']} total={q['mean_total_ms']}")
    runs = [r for q in d.get("queries", []) for r in q["runs"]]
    print(f"  runs walls: {[r['elapsed_s'] for r in runs]}")
    print(f"  embed ms: {[ (r.get('timings_ms') or {}).get('embed') for r in runs]}")
    print(f"  rerank ms: {[ (r.get('timings_ms') or {}).get('rerank') for r in runs]}")
    print(f"  db_graph ms: {[ (r.get('timings_ms') or {}).get('db_and_graph') for r in runs]}")
    print(f"  candidates: {sorted(set(r.get('candidate_count') for r in runs))}")


def show_long261k():
    d = load("long261k")
    if not d:
        return print("long261k: missing")
    print("== long261k ==")
    for k in ("started", "finished", "swap_start_s", "memory_start", "mode_d_baseline", "pre_search",
              "pair_state_before_prompt", "prompt", "after_prompt", "post_search", "budget",
              "summary", "monitor_lines", "idle_unload_seen", "live_db_unchanged", "child_startup_pre_s",
              "child_startup_post_s"):
        print(f"  {k}: {j(d.get(k))}")
    for k in ("warm_256k", "warm_slot_256k"):
        w = d.get(k) or {}
        print(f"  {k}: ready={w.get('load_to_ready_s')} wall={w.get('request_wall_s')} status={w.get('status')} reply={w.get('reply')!r}")
    run = d.get("run") or {}
    print(f"  run: http={run.get('http_status')} elapsed={run.get('elapsed_s')} peak={j(run.get('peak'))} "
          f"usage={j(run.get('usage'))} finish={run.get('finish_reason')}")
    t = run.get("timings") or {}
    print(f"  timings: prompt_n={t.get('prompt_n')} prompt_ms={t.get('prompt_ms')} prompt_per_second={t.get('prompt_per_second')} "
          f"predicted_n={t.get('predicted_n')} predicted_ms={t.get('predicted_ms')} predicted_per_second={t.get('predicted_per_second')}")


def show_large():
    d = load("large-set")
    if not d:
        return print("large_set: missing")
    print("== large_set ==")
    for k in ("started", "finished", "size_choice", "saves", "stats_after_saves", "child_startup_s",
              "stats_after_searches", "summary", "budget", "live_db_unchanged"):
        print(f"  {k}: {j(d.get(k), 1800)}")
    runs = [r for q in d.get("queries", []) for r in q["runs"]]
    print(f"  runs walls: {[r['elapsed_s'] for r in runs]}")
    print(f"  candidates per run: {[r.get('candidate_count') for r in runs]}")
    print(f"  embed ms: {[ (r.get('timings_ms') or {}).get('embed') for r in runs]}")
    print(f"  rerank ms: {[ (r.get('timings_ms') or {}).get('rerank') for r in runs]}")
    print(f"  db_graph ms: {[ (r.get('timings_ms') or {}).get('db_and_graph') for r in runs]}")
    for q in d.get("queries", []):
        print(f"  {q['id']}: hits {q['top1_hits']}/3 mean_wall={q['mean_elapsed_s']} embed={q['mean_embed_ms']} rerank={q['mean_rerank_ms']}")


def show_mode(tag):
    d = load(tag)
    if not d:
        return print(f"{tag}: missing")
    print(f"== {tag} ==")
    for k in ("started", "finished", "idle", "loads", "baseline", "tools", "stats_after_save",
              "stats_after_search", "after_chats", "after_short_chat", "short_chat", "budget",
              "summary", "live_db_unchanged"):
        print(f"  {k}: {j(d.get(k), 2200)}")
    for s in ("session_a", "session_b"):
        ss = d.get(s) or {}
        print(f"  {s}: wall={ss.get('elapsed_s')} peak={j(ss.get('peak'))} final={ss.get('final_content')!r} "
              f"error={ss.get('error')} tools={ss.get('tool_call_count')}")
        for e in ss.get("events", []):
            print(f"    event: tool={e.get('tool')} args={j(e.get('arguments'))} http={e.get('http_status')} "
                  f"elapsed={e.get('elapsed_s')} device={e.get('device')} keep_both={e.get('keep_both')} "
                  f"ephemeral={e.get('ephemeral')} after_unload={e.get('after_request_unloaded') is not None} "
                  f"timings={j(e.get('timings_ms'))} top={j(e.get('top_texts'))}")
        for rd in ss.get("rounds", []):
            print(f"    round {rd.get('round')}: status={rd.get('status')} elapsed={rd.get('elapsed_s')} finish={rd.get('finish_reason')} content={str(rd.get('content'))[:160]!r}")
    print(f"  checks: {j(d.get('checks'))}")


def show_seq():
    d = load("seq-cpu")
    if not d:
        return print("seq-cpu: missing")
    print("== seq-cpu ==")
    for k in ("started", "finished", "forced_config", "idle", "memory_start", "save", "counts_after_save",
              "child_startup_each_search_s", "child_startup_values_s", "extra_search", "child_startup_extra_s",
              "summary", "budget", "stats_after", "live_db_unchanged"):
        print(f"  {k}: {j(d.get(k), 1800)}")
    runs = [r for q in d.get("queries", []) for r in q["runs"]]
    print(f"  runs walls: {[r['elapsed_s'] for r in runs]}")
    print(f"  embed ms: {[ (r.get('timings_ms') or {}).get('embed') for r in runs]}")
    print(f"  rerank ms: {[ (r.get('timings_ms') or {}).get('rerank') for r in runs]}")
    print(f"  db_graph ms: {[ (r.get('timings_ms') or {}).get('db_and_graph') for r in runs]}")
    print(f"  platforms: {sorted(set(str(r.get('loaded_phases')) for r in runs))}")
    for q in d.get("queries", []):
        print(f"  {q['id']}: hits {q['top1_hits']}/3 mean_wall={q['mean_elapsed_s']} embed={q['mean_embed_ms']} rerank={q['mean_rerank_ms']}")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    table = {"recall": show_recall, "long261k": show_long261k, "large_set": show_large,
             "mode_c": lambda: show_mode("mode-c"), "mode_d": lambda: show_mode("mode-d"), "seq_cpu": show_seq}
    if which == "all":
        for fn in table.values():
            fn()
    elif which in table:
        table[which]()
    else:
        raise SystemExit(f"usage: phase9_mem_tables.py <{'|'.join(table)}|all>")


if __name__ == "__main__":
    main()
