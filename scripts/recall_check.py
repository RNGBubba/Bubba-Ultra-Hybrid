#!/usr/bin/env python3
"""Recall retest after the memory embedder switch (pass 58). Stdlib only.

Runs the recall check the project already uses against the live memory service HTTP API,
the same way scripts/phase5_memory_tests.py and scripts/phase9_memory.py do:
  - POST {url}/tools/memory_search {"query": ..., "k": 3, "session": "recall-check"}
  - each of the 6 questions runs 3 times (18 checks total)
  - a run is a top-1 hit when the expected answer text is in the first result text;
    a top-3 hit when it is in any of the first 3 result texts
  - recorded baseline: 18/18 top-1 and 18/18 top-3 (from logs/phase9-mem-recall.json)
  - exit code 0 only when top-1 and top-3 counts are at or above the baseline
    (--top1-baseline / --top3-baseline, default 18 and 18); non-zero below it.

Questions and scoring: RECALL_QUERIES is copied unchanged from scripts/phase5_memory_tests.py
(the same list is in scripts/phase6_recall.py and scripts/phase9_memory.py). The 120-fact set
option uses build_distractors() copied unchanged from scripts/phase9_memory.py (112 new facts
in 8 families x 14 variants; the live database holds the other 8 facts = 120). With --set 120
the 112 distractors are saved through /tools/memory_save for this check and deleted afterwards
through /tools/memory_delete (only the fact ids this check created).

  --set 18|120  which fact set to run (default 18: the live facts, 6 questions x 3 runs)
  --plan-only   print the plan; no HTTP call, nothing changed
  --check       print a small JSON check; stdlib only, touches nothing

The last stdout line is a JSON object: {"ok": bool, "top1": N, "top3": N, "total": 18, ...}.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request

# Copied unchanged from scripts/phase5_memory_tests.py (same in phase6_recall.py, phase9_memory.py).
RECALL_QUERIES = [
    ("q1", "What is the launch code?", "cedar-42"),
    ("q2", "Where does mrbubba keep the lab key?", "blue drawer"),
    ("q3", "When does the backup generator start?", "Sunday"),
    ("q4", "Which port does Project Nightingale use?", "8443"),
    ("q5", "Which GPU is stored in the server rack?", "RTX 3060"),
    ("q6", "What does the RTX 3060 connect to?", "monitoring station"),
]

BASELINE_TOP1 = 18
BASELINE_TOP3 = 18
RUNS_PER_QUERY = 3
FINAL_MARK = "__RECALL_RESULT__"


def build_distractors():
    """112 facts in 8 families x 14 variants. Copied unchanged from scripts/phase9_memory.py."""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    fam1_words = ["amber", "basil", "cobalt", "dune", "ember", "flint", "grove", "hazel", "iris", "jade", "kestrel", "larch", "moss", "opal"]
    fam2_rooms = ["attic", "cellar", "pantry", "study", "garage", "shed", "tower", "cabin", "lodge", "vault", "chapel", "barn", "dock", "mill"]
    fam2_colors = ["red", "green", "yellow", "white", "black", "gray", "silver", "gold", "purple", "orange", "brown", "pink", "teal", "bronze"]
    fam2_places = ["hallway", "workshop", "office", "closet", "porch", "lobby", "gallery", "basement", "corridor", "library", "studio", "attic", "shed", "desk"]
    fam3_devices = ["furnace", "pump", "compressor", "heater", "turbine", "kiln", "oven", "dryer", "chiller", "fan", "blower", "mixer", "press", "lathe"]
    fam3_fuels = ["diesel", "natural gas", "kerosene", "coal", "wood", "pellets", "ethanol", "biodiesel", "steam", "solar", "electric", "charcoal", "oil", "biomass"]
    fam4_names = ["Falcon", "Heron", "Osprey", "Merlin", "Kestrel", "Lark", "Swift", "Wren", "Finch", "Robin", "Starling", "Raven", "Sparrow", "Swallow"]
    fam4_purposes = ["status", "admin", "metrics", "backup", "sync", "log", "test", "debug", "cache", "queue", "relay", "audit", "data", "health"]
    fam5_gpus = ["RTX 2080", "RTX 3050", "GTX 1660", "RX 6600", "RTX 4070", "Arc A750", "RX 580", "GTX 1080", "RTX 2060", "RX 5700", "Quadro P1000", "T4", "A2000", "L4"]
    fam5_places = ["east cabinet", "west shelf", "north closet", "south bench", "media room", "test desk", "storage bin", "archive box", "tape library", "tool chest", "cold room", "parts bin", "top shelf", "back room"]
    fam6_devices = ["pressure gauge", "flow meter", "humidity probe", "thermometer", "anemometer", "barometer", "gas sensor", "level sensor", "power meter", "vibration probe", "light sensor", "thermostat", "tachometer", "voltmeter"]
    fam6_readings = ["temperature", "pressure", "flow", "humidity", "wind", "current", "voltage", "level", "vibration", "light", "power", "gas", "speed", "torque"]
    fam6_stations = ["control desk", "weather post", "gate house", "pump room", "east office", "west bench", "south kiosk", "north booth", "yard board", "dock post", "field box", "roof unit", "boiler room", "test rig"]
    fam7_teams = ["design", "research", "build", "test", "deploy", "safety", "supply", "audit", "media", "legal", "finance", "support", "sales", "training"]
    fam7_rooms = ["Fern Hall", "Spruce Hall", "Willow Hall", "Laurel Hall", "Hazel Hall", "Ivy Hall", "Linden Hall", "Magnolia Hall", "Poplar Hall", "Rowan Hall", "Sycamore Hall", "Thorn Hall", "Alder Hall", "Beech Hall"]
    fam7_topics = ["budget", "safety", "schedule", "design", "quality", "supply", "audit", "testing", "training", "media", "travel", "policy", "staffing", "release"]
    fam8_items = ["cable", "bolt", "filter", "gasket", "bearing", "fuse", "valve", "hose", "clamp", "spring", "washer", "seal", "relay", "switch"]
    fam8_units = ["boxes", "coils", "packs", "spools", "bags", "trays", "rolls", "pairs", "cases", "crates", "tubs", "bundles", "sleeves", "kits"]
    fam8_places = ["stockroom", "annex", "loft", "mezzanine", "back bay", "cold store", "tool cage", "loading dock", "upper shelf", "lower bin", "side rack", "rear case", "north wall", "south bay"]
    out = []
    for n in range(14):
        out.append(f"The spare access code is {fam1_words[n]}-{n + 10}.")
        out.append(f"The {fam2_rooms[n]} key hangs on the {fam2_colors[n]} hook in the {fam2_places[n]}.")
        out.append(f"The {fam3_devices[n]} runs on {fam3_fuels[n]} and starts every {days[n % 6]} at {5 + n:02d}:00.")
        out.append(f"Service {fam4_names[n]} listens on port {8101 + n} for the {fam4_purposes[n]} console.")
        out.append(f"The spare {fam5_gpus[n]} is kept in the {fam5_places[n]}.")
        out.append(f"The {fam6_devices[n]} sends {fam6_readings[n]} readings to the {fam6_stations[n]}.")
        out.append(f"The {fam7_teams[n]} team meets in {fam7_rooms[n]} on {days[n % 6]} at {8 + (n % 9):02d}:30 to review the {fam7_topics[n]} plan.")
        out.append(f"Note {n + 1}: the {fam8_items[n]} has {12 + n} {fam8_units[n]} in the {fam8_places[n]}.")
    assert len(out) == 112 and len(set(out)) == 112
    banned = ["cedar-42", "blue drawer", "sunday", "8443", "rtx 3060", "monitoring station", "launch code", "lab key"]
    for t in out:
        low = t.lower()
        for b in banned:
            assert b not in low, (b, t)
    return out


def post_json(url, path, body, timeout):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            st = resp.status
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        raise RuntimeError(f"memory service HTTP {e.code} on {path}: {detail}")
    except Exception as e:
        raise RuntimeError(f"memory service call failed on {path}: {type(e).__name__}: {e}")
    try:
        parsed = json.loads(raw)
    except Exception:
        raise RuntimeError(f"memory service returned non-JSON on {path}: {raw[:200]}")
    if st != 200 or not isinstance(parsed, dict):
        raise RuntimeError(f"memory service HTTP {st} on {path}: {str(parsed)[:200]}")
    return parsed


def seed_distractors(url, timeout):
    """Save the 112 distractor facts for the 120-fact set; return the fact ids this check made."""
    facts = build_distractors()
    ids = []
    for i, text in enumerate(facts):
        r = post_json(url, "/tools/memory_save",
                      {"text": text, "facts": [text], "session": "recall-check-120",
                       "source": "recall-check-120"}, timeout)
        if not r.get("ok"):
            raise RuntimeError(f"distractor save {i + 1} failed: {str(r.get('error'))[:200]}")
        for fid in (r.get("fact_ids") or []):
            ids.append(fid)
        if (i + 1) % 16 == 0 or i + 1 == len(facts):
            print(f"seed: saved {i + 1}/{len(facts)} distractor facts", flush=True)
    return ids


def cleanup_seed(url, ids, timeout):
    removed = 0
    for fid in ids:
        try:
            r = post_json(url, "/tools/memory_delete", {"fact_id": fid}, timeout)
            if r.get("ok"):
                removed += 1
        except Exception:
            pass
    return removed


def emit(result):
    print(FINAL_MARK)
    print(json.dumps(result))


def run_check(args):
    url = args.url.rstrip("/")
    if args.set not in (18, 120):
        raise RuntimeError("--set must be 18 or 120")
    if args.top1_baseline > 18 or args.top3_baseline > 18:
        raise RuntimeError("baseline cannot be above 18 (6 questions x 3 runs)")
    if args.plan_only:
        plan = {
            "ok": True, "plan_only": True, "url": url, "set": args.set,
            "queries": len(RECALL_QUERIES), "runs_per_query": RUNS_PER_QUERY,
            "total_runs": len(RECALL_QUERIES) * RUNS_PER_QUERY,
            "baseline_top1": args.top1_baseline, "baseline_top3": args.top3_baseline,
            "baseline_source": "recorded 18/18 top-1 and 18/18 top-3 in logs/phase9-mem-recall.json",
            "questions_source": "RECALL_QUERIES copied unchanged from scripts/phase5_memory_tests.py",
            "distractors_source": "build_distractors copied unchanged from scripts/phase9_memory.py",
            "distractor_facts": len(build_distractors()) if args.set == 120 else 0,
            "live_facts_for_120": "current live facts + 112 saved distractors = 120 when the live DB has 8 facts",
            "api": "POST /tools/memory_search {query, k:3, session:recall-check}, 3 runs per question",
            "scoring": "top-1 hit: expected text in first result text; top-3 hit: expected text in any of the 3 result texts",
            "exit": "0 when top1 >= baseline_top1 and top3 >= baseline_top3, else non-zero",
            "touches": "none in plan-only; a run with --set 120 saves then deletes only its own 112 distractors",
        }
        print(f"plan: recall check {len(RECALL_QUERIES)} questions x {RUNS_PER_QUERY} runs = {plan['total_runs']} checks, set {args.set}, baseline {args.top1_baseline}/18 top-1, {args.top3_baseline}/18 top-3 against {url}")
        emit(plan)
        return 0

    seeded_ids = []
    queries_out = []
    try:
        if args.set == 120:
            seeded_ids = seed_distractors(url, args.timeout)
        for qid, qtext, expect in RECALL_QUERIES:
            runs = []
            for run_i in range(1, RUNS_PER_QUERY + 1):
                rr = post_json(url, "/tools/memory_search",
                               {"query": qtext, "k": 3, "session": "recall-check"}, args.timeout)
                if not rr.get("ok", True) and rr.get("error"):
                    raise RuntimeError(f"memory_search failed for {qid}: {str(rr.get('error'))[:200]}")
                results = rr.get("results") or []
                top_texts = [str(x.get("text") or "") for x in results[:3]]
                top1_hit = bool(top_texts and expect.lower() in top_texts[0].lower())
                top3_hit = any(expect.lower() in t.lower() for t in top_texts)
                runs.append({"run": run_i, "top1_hit": top1_hit, "top3_hit": top3_hit, "top_texts": top_texts})
                print(f"recall {qid} run {run_i}/{RUNS_PER_QUERY}: top1={top1_hit} top3={top3_hit}", flush=True)
            queries_out.append({"id": qid, "query": qtext, "expected": expect, "runs": runs,
                                "top1_hits": sum(1 for x in runs if x["top1_hit"]),
                                "top3_hits": sum(1 for x in runs if x["top3_hit"])})
        total = len(queries_out) * RUNS_PER_QUERY
        top1 = sum(q["top1_hits"] for q in queries_out)
        top3 = sum(q["top3_hits"] for q in queries_out)
        ok = top1 >= args.top1_baseline and top3 >= args.top3_baseline
        result = {
            "ok": ok, "set": args.set, "url": url, "queries": len(queries_out),
            "runs_per_query": RUNS_PER_QUERY, "total": total,
            "top1": top1, "top3": top3, "top1_score": f"{top1}/{total}", "top3_score": f"{top3}/{total}",
            "baseline_top1": args.top1_baseline, "baseline_top3": args.top3_baseline,
            "baseline_score": f"{args.top1_baseline}/{total} top-1, {args.top3_baseline}/{total} top-3",
            "detail": queries_out,
        }
        if not ok:
            result["error"] = (f"recall {top1}/{total} top-1, {top3}/{total} top-3 is below the baseline "
                               f"{args.top1_baseline}/{total} top-1, {args.top3_baseline}/{total} top-3")
        print(f"recall summary: top-1 {top1}/{total}, top-3 {top3}/{total}, baseline {args.top1_baseline}/{total} and {args.top3_baseline}/{total} -> {'PASS' if ok else 'FAIL'}")
        emit(result)
        return 0 if ok else 1
    finally:
        if seeded_ids:
            removed = cleanup_seed(url, seeded_ids, args.timeout)
            print(f"cleanup: removed {removed}/{len(seeded_ids)} distractor facts", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recall retest for the memory embedder switch (pass 58).")
    ap.add_argument("--url", default="http://127.0.0.1:8084", help="memory service URL (default http://127.0.0.1:8084)")
    ap.add_argument("--set", type=int, default=18, choices=(18, 120), help="fact set: 18 (default live set, 6 x 3) or 120 (adds 112 distractors)")
    ap.add_argument("--top1-baseline", type=int, default=BASELINE_TOP1, help="minimum top-1 hits out of 18 (default 18)")
    ap.add_argument("--top3-baseline", type=int, default=BASELINE_TOP3, help="minimum top-3 hits out of 18 (default 18)")
    ap.add_argument("--timeout", type=float, default=180.0, help="HTTP timeout per call in seconds")
    ap.add_argument("--plan-only", action="store_true", help="print the plan; no HTTP call")
    ap.add_argument("--check", action="store_true", help="print a small check JSON; stdlib only")
    args = ap.parse_args(argv)
    if args.check:
        print(json.dumps({"ok": True, "check": True, "script": "recall_check.py", "imports": "stdlib only",
                          "python": sys.version.split()[0], "touches": "nothing"}))
        return 0
    try:
        return run_check(args)
    except Exception as e:
        emit({"ok": False, "error": str(e)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
