#!/usr/bin/env python3
"""Phase 7 plan test: 3 linked notes, two-hop question with the real 4B model,
linked path in the answer, router wiring, attach way and tool-call count.

Uses the real graph service on 127.0.0.1:8088 with the graph database from config/paths.json,
llama-swap v284 on 127.0.0.1:8080 (Mode A: bubba-4b + bubba-slot), and
client-side tools over /v1/chat/completions. 3 runs, all kept.
Evidence: logs/phase7-plan.txt/.json, logs/phase7-router.txt.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p

OUT_TXT = p.LOGS / "phase7-plan.txt"
OUT_JSON = p.LOGS / "phase7-plan.json"
ROUTER_OUT = p.LOGS / "phase7-router.txt"

NOTES = [
    {"title": "Orchid Room", "text": "The Orchid Room keeps the seed collection.", "tags": "room, collection"},
    {"title": "Hidden store", "text": "The hidden store is behind a locked door.", "tags": "store"},
    {"title": "Cabinet 9", "text": "Cabinet 9 is on the west wall.", "tags": "cabinet"},
]
LINKS = [
    {"source": "Orchid Room", "target": "Hidden store", "relation": "keeps"},
    {"source": "Hidden store", "target": "Cabinet 9", "relation": "located_in"},
]
QUESTION = "Where is the collection that the Orchid Room keeps? Search the graph and show the linked path."
GRAPH_SYSTEM = (
    "You are Bubba, a careful assistant with a knowledge graph. "
    "Use graph_search or graph_get before you answer. "
    "Give a short answer from the note text for every note on the best_path, including the final note's "
    "location fact, and copy the best_path display into your answer exactly so the user sees the linked path."
)
EXPECTED_PATH = "Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset-db", action="store_true", help="delete the graph DB files before the test")
    args = ap.parse_args()
    log = p.Tee(OUT_TXT)
    res = {"started": p.now(), "reset_db": args.reset_db}
    swap = None
    graph = None
    try:
        p.c.kill_all()
        time.sleep(1.0)
        res["idle"] = p.snapshot()
        log.log(f"=== Phase 7 plan test started {p.now()} (reset_db={args.reset_db}) ===")
        log.log(f"idle: gpu={res['idle']['gpu']} ram={res['idle']['ram']}")

        dbp = Path(json.loads(p.GRAPH_JSON.read_text(encoding="utf-8"))["service"]["database"])
        if args.reset_db:
            removed = []
            for suffix in ("", "-wal", "-shm"):
                f = Path(str(dbp) + suffix)
                if f.exists():
                    f.unlink()
                    removed.append(str(f))
            res["db_files_removed"] = removed
            log.log(f"reset DB files removed: {removed}")

        graph = p.graph_service("phase7-plan-graph.stdout.log")
        res["graph_start"] = graph.start()
        log.log(f"graph start: {res['graph_start']['start_s']}s health={json.dumps(res['graph_start']['health'])}")
        tools = p.get_tools(p.SERVICE_URL)
        tool_names = [t["function"]["name"] for t in tools]
        res["tools"] = tool_names
        log.log(f"tools: {tool_names}")

        notes_out = []
        ids = {}
        for n in NOTES:
            r = p.svc_call(p.SERVICE_URL, "/tools/graph_add_note", n, timeout=30)
            body = r["response"] or {}
            ids[n["title"]] = body.get("id")
            notes_out.append({"request": n, "status": r["status"], "elapsed_s": r["elapsed_s"],
                              "response": body})
            log.log(f"add note {n['title']!r}: status={r['status']} id={body.get('id')} "
                    f"elapsed={r['elapsed_s']}s")
        links_out = []
        for l in LINKS:
            r = p.svc_call(p.SERVICE_URL, "/tools/graph_add_link", l, timeout=30)
            body = r["response"] or {}
            links_out.append({"request": l, "status": r["status"], "elapsed_s": r["elapsed_s"],
                              "response": body})
            log.log(f"add link {l['source']} -[{l['relation']}]-> {l['target']}: "
                    f"status={r['status']} created={body.get('created')}")
        res["notes_added"] = notes_out
        res["links_added"] = links_out
        res["ids"] = ids

        q = "Where is the collection that the Orchid Room keeps?"
        d1 = p.svc_call(p.SERVICE_URL, "/tools/graph_search", {"query": q, "hops": 1}, timeout=30)
        d2 = p.svc_call(p.SERVICE_URL, "/tools/graph_search", {"query": q, "hops": 2}, timeout=30)
        s1, s2 = d1["response"] or {}, d2["response"] or {}
        res["direct_search_hops1"] = d1
        res["direct_search_hops2"] = d2
        h1 = [n.get("title") for n in (s1.get("notes") or [])]
        h2 = [n.get("title") for n in (s2.get("notes") or [])]
        best = (s2.get("best_path") or {}).get("display")
        log.log(f"direct graph_search hops=1: notes={h1} paths={[x.get('display') for x in (s1.get('paths') or [])]}")
        log.log(f"direct graph_search hops=2: notes={h2} best_path={best!r}")
        res["direct_two_hop"] = {
            "one_hop_notes": h1, "two_hop_notes": h2,
            "one_hop_misses_answer": "Cabinet 9" not in h1,
            "two_hop_has_cabinet9": "Cabinet 9" in h2,
            "best_path": best,
            "best_path_ok": bool(best == EXPECTED_PATH),
        }

        st, stats0, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=10)
        res["graph_stats_before_model"] = {"status": st, "body": stats0}
        db_path = Path(str((stats0 or {}).get("database") or ""))
        res["db"] = {"path": str(db_path), "exists": db_path.exists(),
                     "bytes": db_path.stat().st_size if db_path.exists() else None,
                     "on_e": str(db_path).upper().startswith("E:")}
        log.log(f"graph stats: notes={(stats0 or {}).get('notes')} links={(stats0 or {}).get('links')} "
                f"db={db_path} bytes={res['db']['bytes']}")

        swap = p.c.Swap(p.LOGS / "phase7-swap-plan.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_4b"] = p.c.timed_load("bubba-4b", 8081, max_tokens=8, prompt="Reply with OK.", timeout=300)
        res["warm_slot"] = p.c.timed_load("bubba-slot", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_a_with_graph"] = p.snapshot()
        log.log(f"Mode A ready: 4b={res['warm_4b'].get('load_to_ready_s')}s "
                f"slot={res['warm_slot'].get('load_to_ready_s')}s "
                f"gpu={res['mode_a_with_graph']['gpu']} ram={res['mode_a_with_graph']['ram']} "
                f"running={res['mode_a_with_graph']['running']}")

        # Router checks with the real slot model (Mode A loaded) + precedence checks without the slot.
        router = {}
        router["r03_memory"] = p.run_router(
            "r03", ["--prompt-file", str(p.ROOT / "config/router-fixed-prompts.json")])
        router["p6_jspace"] = p.run_router(
            "p6-jspace", ["--text", "Open a J-Space workspace and save the first step.",
                          "--flags", "jspace_tool", "--ctx-tokens", "80"])
        router["p7_graph"] = p.run_router(
            "p7-graph", ["--text", "Find the linked path in the knowledge graph for the Orchid Room collection.",
                         "--flags", "graph_tool", "--ctx-tokens", "80"])
        router["precedence_memory_graph"] = p.run_router(
            "p7-precedence-memory-graph",
            ["--text", "Use memory and graph tools.", "--flags", "memory_tool,graph_tool",
             "--ctx-tokens", "80", "--no-model"])
        router["precedence_jspace_graph"] = p.run_router(
            "p7-precedence-jspace-graph",
            ["--text", "Use J-Space and graph tools.", "--flags", "jspace_tool,graph_tool",
             "--ctx-tokens", "80", "--no-model"])
        router["precedence_all_three"] = p.run_router(
            "p7-precedence-all-three",
            ["--text", "Use all three tools.", "--flags", "memory_tool,jspace_tool,graph_tool",
             "--ctx-tokens", "80", "--no-model"])
        res["router"] = router
        ROUTER_OUT.write_text(json.dumps(router, indent=2, ensure_ascii=False), encoding="utf-8")
        for k, v in router.items():
            d = v["parsed"]
            log.log(f"router {k}: exit={v['exit']} rule={d.get('rule')} mode={d.get('mode')} "
                    f"address={d.get('address')} available={d.get('available')} "
                    f"slot_label={d.get('slot_label')!r} reason={d.get('reason')!r}")
        r03 = router["r03_memory"]["parsed"]
        p6r = router["p6_jspace"]["parsed"]
        p7r = router["p7_graph"]["parsed"]
        pr = {k: router[k]["parsed"] for k in ("precedence_memory_graph", "precedence_jspace_graph",
                                               "precedence_all_three")}
        router_checks = {
            "r03_rule_3_mode_a": r03.get("rule") == "3" and r03.get("mode") == "A",
            "r03_memory_8084": r03.get("address") == p.MEMORY_URL and r03.get("available") is True,
            "r03_graph_object": (r03.get("graph_service") or {}).get("address") == p.SERVICE_URL
            and (r03.get("graph_service") or {}).get("available") is True,
            "r03_jspace_object": (r03.get("jspace_service") or {}).get("address") == p.JSPACE_URL,
            "p6_rule_3_mode_a": p6r.get("rule") == "3" and p6r.get("mode") == "A",
            "p6_jspace_8087": p6r.get("address") == p.JSPACE_URL and p6r.get("available") is True,
            "p7_rule_3_mode_a": p7r.get("rule") == "3" and p7r.get("mode") == "A",
            "p7_graph_8088": p7r.get("address") == p.SERVICE_URL and p7r.get("available") is True,
            "p7_graph_object": (p7r.get("graph_service") or {}).get("address") == p.SERVICE_URL
            and (p7r.get("graph_service") or {}).get("available") is True,
            "p7_memory_object": (p7r.get("memory_service") or {}).get("address") == p.MEMORY_URL,
            "p7_jspace_object": (p7r.get("jspace_service") or {}).get("address") == p.JSPACE_URL,
            "p7_targets_mode_a": p7r.get("targets") == ["bubba-4b", "bubba-slot"],
            "precedence_memory_over_graph": pr["precedence_memory_graph"].get("address") == p.MEMORY_URL
            and pr["precedence_memory_graph"].get("available") is True,
            "precedence_jspace_over_graph": pr["precedence_jspace_graph"].get("address") == p.JSPACE_URL
            and pr["precedence_jspace_graph"].get("available") is True,
            "precedence_memory_over_all": pr["precedence_all_three"].get("address") == p.MEMORY_URL
            and pr["precedence_all_three"].get("available") is True,
        }
        res["router_checks"] = router_checks
        log.log("router checks: " + json.dumps(router_checks))

        # Plan test: real 4B answers the two-hop question with client-side graph tools, 3 runs.
        runs = []
        for run_i in range(1, 4):
            out = p.run_tool_chat(
                "bubba-4b",
                [{"role": "system", "content": GRAPH_SYSTEM},
                 {"role": "user", "content": QUESTION}],
                tools, p.GRAPH_TOOL_PATHS, p.SERVICE_URL,
                thinking=False, cache_prompt=False, max_rounds=4, max_tokens=256, timeout=300,
                session=f"p7-graph-run{run_i}", tag=f"p7-graph-run{run_i}", sample=True)
            events = out.get("events") or []
            seq = [e.get("tool") for e in events]
            final = out.get("final_content") or ""
            low = final.lower()
            path_in_answer = bool("orchid room" in low and "hidden store" in low
                                  and "cabinet 9" in low and "keeps" in low
                                  and ("located_in" in low or "located in" in low))
            checks = {
                "no_error": not out.get("error"),
                "tool_called": out.get("tool_call_count", 0) >= 1,
                "graph_tool_called": any(t in ("graph_search", "graph_get") for t in seq),
                "tool_status_200": bool(events) and all(e.get("http_status") == 200 for e in events),
                "answer_has_cabinet9": "cabinet 9" in low,
                "answer_has_west": "west" in low,
                "answer_shows_path": path_in_answer,
            }
            checks["pass"] = all(checks.values())
            run = {"run": run_i, "tool_sequence": seq, "tool_call_count": out.get("tool_call_count"),
                   "round_count": out.get("round_count"), "elapsed_s": out.get("elapsed_s"),
                   "final_content": final, "checks": checks, "peak": out.get("peak"),
                   "rounds": out.get("rounds"), "events": events}
            runs.append(run)
            log.log(f"  run {run_i}: pass={checks['pass']} tool_calls={run['tool_call_count']} "
                    f"seq={seq} rounds={run['round_count']} elapsed={run['elapsed_s']}s "
                    f"peak={run['peak']} answer={final!r}")
            if not checks["pass"]:
                log.log(f"    failed: {[k for k, v in checks.items() if not v and k != 'pass']}")
        res["runs"] = runs
        res["model_test"] = {
            "model": "bubba-4b", "mode": "A", "thinking": False, "cache_prompt": False,
            "max_tokens": 256, "runs": len(runs),
            "passes": sum(1 for r in runs if r["checks"]["pass"]),
            "all_pass": all(r["checks"]["pass"] for r in runs),
            "attach_way": "client-side tools over /v1/chat/completions through llama-swap 8080; graph service local HTTP on 127.0.0.1:8088",
            "tool_call_counts": [r["tool_call_count"] for r in runs],
            "tool_sequences": [r["tool_sequence"] for r in runs],
            "question": QUESTION,
            "expected_path": EXPECTED_PATH,
        }

        st, stats1, _e = p.http_request("GET", p.SERVICE_URL + "/stats", timeout=10)
        res["graph_stats_after_model"] = {"status": st, "body": stats1}
        dbp2 = Path(str((stats1 or {}).get("database") or ""))
        res["db_after_model"] = {"path": str(dbp2), "exists": dbp2.exists(),
                                 "bytes": dbp2.stat().st_size if dbp2.exists() else None,
                                 "on_e": str(dbp2).upper().startswith("E:")}
        res["after_model"] = p.snapshot()
        log.log(f"graph stats after: notes={(stats1 or {}).get('notes')} links={(stats1 or {}).get('links')} "
                f"searches={(stats1 or {}).get('searches')} db_bytes={(stats1 or {}).get('database_bytes')}")
        res["summary"] = {
            "notes_added": len(notes_out), "links_added": len(links_out),
            "direct_two_hop_path_ok": res["direct_two_hop"]["best_path_ok"],
            "router_all_pass": all(router_checks.values()),
            "model_runs_pass": res["model_test"]["passes"], "model_runs_total": res["model_test"]["runs"],
            "model_all_pass": res["model_test"]["all_pass"],
            "data_on_e": res["db"]["on_e"] and res["db_after_model"]["on_e"],
            "attach_way": res["model_test"]["attach_way"],
            "tool_call_counts": res["model_test"]["tool_call_counts"],
            "all_pass": bool(res["direct_two_hop"]["best_path_ok"] and all(router_checks.values())
                             and res["model_test"]["all_pass"] and res["db"]["on_e"]),
        }
        log.log("summary: " + json.dumps(res["summary"]))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        log.log("PLAN ERROR: " + res["error"])
    finally:
        res["cleanup"] = p.stop_everything(graph)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        res["finished"] = p.now()
        log.log("cleanup: " + json.dumps((res.get("cleanup") or {}).get("final")))
        log.log(f"=== Phase 7 plan test done {p.now()} ===")
        p.write_json(OUT_JSON, res)
        log.close()


if __name__ == "__main__":
    main()
