#!/usr/bin/env python3
"""Phase 7 smoke test for scripts/graph_service.py (temp data dir under logs on E:)."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p

OUT_TXT = p.LOGS / "phase7-smoke.txt"
OUT_JSON = p.LOGS / "phase7-smoke.json"
SMOKE_DIR = p.LOGS / "_phase7_smoke"
SMOKE_CFG = p.LOGS / "phase7-smoke-config.json"
SERVICE_LOG = p.LOGS / "phase7-smoke-service.log"
SERVICE_STDOUT = p.LOGS / "phase7-smoke-service.stdout.log"
REQ_LOG = p.LOGS / "phase7-smoke-requests.jsonl"


def main():
    lines = []
    res = {"started": p.now()}
    proc = None

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    if SMOKE_DIR.exists():
        shutil.rmtree(SMOKE_DIR)
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    for f in (SMOKE_CFG, REQ_LOG, SERVICE_LOG):
        try:
            f.unlink()
        except Exception:
            pass
    cfg = json.loads(p.GRAPH_JSON.read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(SMOKE_DIR).replace("/", "\\")
    cfg["service"]["database"] = str(SMOKE_DIR / "graph.db").replace("/", "\\")
    cfg["service"]["log_file"] = str(SERVICE_LOG).replace("/", "\\")
    cfg["service"]["request_log"] = str(REQ_LOG).replace("/", "\\")
    cfg["service"]["port"] = p.SERVICE_PORT
    SMOKE_CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    log(f"=== Phase 7 graph smoke test started {p.now()} ===")
    log(f"temp config: {SMOKE_CFG}; temp data: {SMOKE_DIR}")
    try:
        logf = open(SERVICE_STDOUT, "w", encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-B", str(p.ROOT / "scripts/graph_service.py"),
                                 "--config", str(SMOKE_CFG)],
                                cwd=str(p.ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        base = p.SERVICE_URL
        ok = False
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 30:
            st, body, _e = p.http_request("GET", base + "/health", timeout=2)
            if st == 200:
                ok = True
                res["health"] = {"status": st, "body": body, "start_s": round(time.perf_counter() - t0, 3)}
                log(f"health: {json.dumps(body)} start={res['health']['start_s']}s")
                break
            if proc.poll() is not None:
                raise RuntimeError(f"service exited code={proc.returncode}: "
                                   + "\n".join(p.c.tail(SERVICE_STDOUT, 15)))
            time.sleep(0.05)
        if not ok:
            raise RuntimeError("service health timeout: " + "\n".join(p.c.tail(SERVICE_STDOUT, 20)))
        st, tools, _e = p.http_request("GET", base + "/tools", timeout=5)
        names = [t["function"]["name"] for t in (tools or {}).get("tools", [])]
        res["tools"] = {"status": st, "names": names}
        log(f"tools: status={st} names={names}")
        if st != 200 or set(names) != set(p.GRAPH_TOOL_PATHS):
            raise RuntimeError(f"unexpected tools: {names}")

        calls = {}
        notes = [
            ("orchid", {"title": "Orchid Room", "text": "The Orchid Room keeps the seed collection.", "tags": ["room"]}),
            ("store", {"title": "Hidden store", "text": "The hidden store is behind a locked door.", "tags": ["store"]}),
            ("cabinet", {"title": "Cabinet 9", "text": "Cabinet 9 is on the west wall.", "tags": ["cabinet"]}),
        ]
        ids = {}
        for key, body in notes:
            r = p.svc_call(base, "/tools/graph_add_note", body, sample=(key == "orchid"))
            calls["add_" + key] = r
            ids[key] = (r["response"] or {}).get("id")
            log(f"add note {key}: status={r['status']} id={ids[key]} elapsed={r['elapsed_s']}s")
        links = [
            ("l1", {"source": "Orchid Room", "target": "Hidden store", "relation": "keeps"}),
            ("l2", {"source": "Hidden store", "target": "Cabinet 9", "relation": "located_in"}),
        ]
        for key, body in links:
            r = p.svc_call(base, "/tools/graph_add_link", body, sample=(key == "l1"))
            calls["link_" + key] = r
            edge = (r["response"] or {}).get("edge") or {}
            log(f"add link {key}: status={r['status']} created={r['response'].get('created')} "
                f"display={edge.get('display')!r}")

        q = "Where is the collection that the Orchid Room keeps?"
        s1 = p.svc_call(base, "/tools/graph_search", {"query": q, "hops": 1}, timeout=30)
        r1 = s1["response"] or {}
        h1_titles = [n.get("title") for n in (r1.get("notes") or [])]
        s2 = p.svc_call(base, "/tools/graph_search", {"query": q, "hops": 2}, timeout=30)
        r2 = s2["response"] or {}
        h2_titles = [n.get("title") for n in (r2.get("notes") or [])]
        displays = [x.get("display") for x in (r2.get("paths") or [])]
        best = (r2.get("best_path") or {}).get("display")
        calls["search_hops1"] = s1
        calls["search_hops2"] = s2
        log(f"search hops=1: status={s1['status']} notes={h1_titles}")
        log(f"search hops=2: status={s2['status']} notes={h2_titles} best_path={best!r}")
        log(f"paths ({len(displays)}): {displays}")
        g = p.svc_call(base, "/tools/graph_get", {"entity": "Cabinet 9", "hops": 2}, timeout=30)
        gr = g["response"] or {}
        calls["get_cabinet"] = g
        log(f"get Cabinet 9: status={g['status']} paths={[x.get('display') for x in (gr.get('paths') or [])]}")
        dup = p.svc_call(base, "/tools/graph_add_note",
                         {"title": "Orchid Room", "text": "Duplicate test."}, timeout=30)
        calls["duplicate_note"] = dup
        log(f"duplicate note: status={dup['status']} body={json.dumps(dup['response'])}")
        missing = p.svc_call(base, "/tools/graph_get", {"entity": "does-not-exist"}, timeout=30)
        calls["missing_note"] = missing
        log(f"missing note: status={missing['status']} body={json.dumps(missing['response'])}")
        selfl = p.svc_call(base, "/tools/graph_add_link",
                           {"source": "Orchid Room", "target": "Orchid Room", "relation": "self"}, timeout=30)
        calls["self_link"] = selfl
        log(f"self link: status={selfl['status']} body={json.dumps(selfl['response'])}")
        st, stats, _e = p.http_request("GET", base + "/stats", timeout=10)
        res["stats"] = {"status": st, "body": stats}
        log(f"stats: status={st} notes={(stats or {}).get('notes')} links={(stats or {}).get('links')} "
            f"db_bytes={(stats or {}).get('database_bytes')} db={(stats or {}).get('database')}")
        res["calls"] = calls
        dbp = Path(str((stats or {}).get("database") or ""))
        res["saved_db_exists"] = bool(str(dbp) and dbp.exists())
        log(f"saved db: {dbp} exists={res['saved_db_exists']} size={dbp.stat().st_size if dbp.exists() else None}")
        st, sh, _e = p.http_request("POST", base + "/admin/shutdown", {}, timeout=10)
        res["shutdown"] = {"status": st, "body": sh}
        try:
            proc.wait(timeout=15)
            res["exit_code"] = proc.returncode
        except Exception:
            res["exit_code"] = None
            proc.kill()
        log(f"shutdown: status={st} exit={res.get('exit_code')} body={json.dumps(sh)}")

        path_ok = bool(best and "Orchid Room" in best and "Hidden store" in best
                       and "Cabinet 9" in best and "keeps" in best and "located_in" in best)
        checks = {
            "health": res["health"]["status"] == 200,
            "tools": set(names) == set(p.GRAPH_TOOL_PATHS),
            "notes_added": all((calls["add_" + k]["status"] == 200 and ids.get(k)) for k in ids),
            "links_added": (calls["link_l1"]["status"] == 200 and calls["link_l2"]["status"] == 200
                            and calls["link_l1"]["response"].get("created") is True
                            and calls["link_l2"]["response"].get("created") is True),
            "one_hop_misses_answer": "Cabinet 9" not in h1_titles and "Hidden store" in h1_titles,
            "two_hop_reaches_answer": "Cabinet 9" in h2_titles and "Cabinet 9" in (r2.get("context") or ""),
            "two_hop_path_shown": path_ok and any(path_ok and best == d for d in displays),
            "get_reverse_path": g["status"] == 200 and any("Cabinet 9" in (x.get("display") or "")
                                                           and "Orchid Room" in (x.get("display") or "")
                                                           for x in (gr.get("paths") or [])),
            "duplicate_400": dup["status"] == 400,
            "missing_404": missing["status"] == 404,
            "self_link_400": selfl["status"] == 400,
            "db_on_e": res["saved_db_exists"] and str(dbp).upper().startswith("E:"),
            "stats": st == 200 and (stats or {}).get("notes") == 3 and (stats or {}).get("links") == 2
            and (stats or {}).get("searches") == 3,
            "shutdown": res.get("exit_code") == 0,
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        log("checks: " + json.dumps(checks))
        log(f"SMOKE RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        log("SMOKE ERROR: " + res["error"])
    finally:
        if proc is not None and proc.poll() is None:
            try:
                p.http_request("POST", p.SERVICE_URL + "/admin/shutdown", {}, timeout=5)
            except Exception:
                pass
            time.sleep(0.5)
            if proc.poll() is None:
                proc.kill()
        time.sleep(0.3)
        res["after"] = {"health": p.http_request("GET", p.SERVICE_URL + "/health", timeout=1)[0],
                        "llama_server": p.c.llama_server_count(), "gpu": p.gpu_mem(), "ram": p.ram_status()}
        log(f"after: {json.dumps(res['after'])}")
        try:
            if SMOKE_DIR.exists():
                shutil.rmtree(SMOKE_DIR)
            for f in (SMOKE_CFG, REQ_LOG):
                if f.exists():
                    f.unlink()
            res["temp_removed"] = not SMOKE_DIR.exists() and not SMOKE_CFG.exists() and not REQ_LOG.exists()
        except Exception as e:
            res["temp_removed"] = False
            res["cleanup_error"] = str(e)
        res["finished"] = p.now()
        log(f"=== Phase 7 graph smoke test done {p.now()} ===")
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        p.write_json(OUT_JSON, res)
    return 0 if res.get("pass") is True else 1


if __name__ == "__main__":
    sys.exit(main())
