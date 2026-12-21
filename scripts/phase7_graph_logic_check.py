#!/usr/bin/env python3
"""Phase 7 Graph RAG selection regression checks (no HTTP, no GPU).

Checks the audit fixes in scripts/graph_service.py:
1. best_path comes from the best-ranked seed before path length is compared.
2. Every seed appears in notes even when max_paths is small.
3. graph_get stores a real elapsed_ms, not a hard-coded 0.0.

Uses a temporary SQLite DB under logs/_phase7_logic_tmp on E: and removes it.
Evidence: logs/phase7-graph-logic-check.txt / .json.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p
import graph_service as gs

OUT_TXT = p.LOGS / "phase7-graph-logic-check.txt"
OUT_JSON = p.LOGS / "phase7-graph-logic-check.json"
TMP_DIR = p.LOGS / "_phase7_logic_tmp"
TMP_CFG = p.LOGS / "_phase7_logic_config.json"
TMP_LOG = p.LOGS / "_phase7_logic_service.log"
TMP_REQ = p.LOGS / "_phase7_logic_requests.jsonl"


def main():
    started = p.now()
    t0 = time.perf_counter()
    res = {"started": started, "checks": {}}
    store = None
    try:
        if TMP_DIR.exists():
            shutil.rmtree(TMP_DIR)
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(p.GRAPH_JSON.read_text(encoding="utf-8"))
        cfg["service"]["data_dir"] = str(TMP_DIR).replace("/", "\\")
        cfg["service"]["database"] = str(TMP_DIR / "graph.db").replace("/", "\\")
        cfg["service"]["log_file"] = str(TMP_LOG).replace("/", "\\")
        cfg["service"]["request_log"] = str(TMP_REQ).replace("/", "\\")
        cfg["service"]["max_paths"] = 1
        TMP_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        store = gs.GraphStore(TMP_CFG)
        notes = [
            {"title": "Alpha", "text": "alpha gamma", "tags": []},
            {"title": "Beta", "text": "plain note.", "tags": []},
            {"title": "Gamma", "text": "gamma", "tags": []},
            {"title": "Delta", "text": "plain note.", "tags": []},
            {"title": "Epsilon", "text": "plain note.", "tags": []},
        ]
        for n in notes:
            store.add_note(n)
        for src, dst in (("Alpha", "Beta"), ("Gamma", "Delta"), ("Delta", "Epsilon")):
            store.add_link({"source": src, "target": dst, "relation": "r"})

        # max_paths = 1: both seeds must still be in notes even though Alpha fills the path cap.
        r_cap = store.search({"query": "alpha gamma", "hops": 2})
        seed_ids = [s["id"] for s in r_cap["seeds"]]
        note_ids = [n["id"] for n in r_cap["notes"]]
        res["cap_probe"] = {"seeds": seed_ids, "note_ids": note_ids,
                            "paths": [x["display"] for x in r_cap["paths"]],
                            "best_path": (r_cap.get("best_path") or {}).get("display")}
        res["checks"]["seed_order_best_is_alpha"] = seed_ids[:2] == ["alpha", "gamma"]
        res["checks"]["all_seeds_present_under_cap"] = (
            seed_ids[:2] == ["alpha", "gamma"] and "alpha" in note_ids and "gamma" in note_ids)
        res["checks"]["cap_limits_paths"] = len(r_cap["paths"]) == 1
        res["checks"]["best_path_from_best_seed_under_cap"] = (
            (r_cap.get("best_path") or {}).get("seed_id") == "alpha")

        # max_paths = 40: Gamma has the longer path (2 hops) but Alpha is the best seed,
        # so best_path must come from Alpha (1 hop) under the fixed ordering.
        store.max_paths = 40
        r_full = store.search({"query": "alpha gamma", "hops": 2})
        best = r_full.get("best_path") or {}
        displays = [x["display"] for x in r_full["paths"]]
        res["full_probe"] = {"seeds": [s["id"] for s in r_full["seeds"]],
                             "paths": displays,
                             "best_path": best.get("display"), "best_seed": best.get("seed_id")}
        res["checks"]["longer_path_exists_from_gamma"] = any(
            x["seed_id"] == "gamma" and x["hops"] == 2 for x in r_full["paths"])
        res["checks"]["best_path_from_best_seed_not_longest"] = (
            best.get("seed_id") == "alpha" and best.get("hops") == 1
            and best.get("display") == "Alpha -[r]-> Beta")

        # graph_get timing must be measured, not hard-coded 0.0.
        g = store.get_note({"entity": "Alpha", "hops": 2})
        row = store.conn.execute(
            "SELECT elapsed_ms FROM searches WHERE kind='get' ORDER BY id DESC LIMIT 1").fetchone()
        get_ms = row["elapsed_ms"] if row else None
        res["get_probe"] = {"entity": g.get("entity"), "elapsed_ms": get_ms,
                            "paths": [x["display"] for x in g["paths"]]}
        res["checks"]["get_records_measured_elapsed"] = (
            get_ms is not None and isinstance(get_ms, (int, float)) and get_ms > 0)
        res["pass"] = all(res["checks"].values())
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
    finally:
        if store is not None:
            try:
                store.close()
            except Exception:
                pass
        for path in (TMP_DIR,):
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)
        for path in (TMP_CFG, TMP_LOG, TMP_REQ):
            if path.exists():
                try:
                    path.unlink()
                except Exception:
                    pass
        res["temp_removed"] = not any(x.exists() for x in (TMP_DIR, TMP_CFG, TMP_LOG, TMP_REQ))
        res["finished"] = p.now()
        res["elapsed_s"] = round(time.perf_counter() - t0, 2)
        lines = [f"=== Phase 7 graph logic check {started} ===",
                 f"cap_probe: {json.dumps(res.get('cap_probe'))}",
                 f"full_probe: {json.dumps(res.get('full_probe'))}",
                 f"get_probe: {json.dumps(res.get('get_probe'))}",
                 f"checks: {json.dumps(res.get('checks'))}",
                 f"error: {res.get('error')}" if res.get("error") else "error: none",
                 f"temp_removed: {res['temp_removed']}",
                 f"RESULT: {'PASS' if res.get('pass') else 'FAIL'} ({res['finished']})"]
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p.write_json(OUT_JSON, res)
        print("\n".join(lines))


if __name__ == "__main__":
    main()
