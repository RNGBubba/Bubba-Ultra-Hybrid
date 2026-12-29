#!/usr/bin/env python3
"""Pass 142w finish: real memory save+recall, J-Space flow, and bounded memory search.

No model is loaded. Embed/rerank are stubbed in-process; a temp DB and temp J-Space
folder under tmp/ are used. No live data is touched.
"""
import contextlib
import json
import os
import shutil
import sqlite3
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import memory_service as ms  # noqa: E402
import jspace_service as js  # noqa: E402

TEST_DIR = bp.TEMP / f"_pass142w_memory_jspace_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()
OUT_JSON = bp.LOGS / "pass142w-memory-jspace-test.json"


def write_out(obj):
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def stub_manager(mgr):
    def fake_embed(text):
        t = str(text).lower()
        if "blue fox" in t or "garden" in t:
            return [1.0, 0.0, 0.0, 0.0], 1.0, {"prompt_tokens": 4}
        if "red car" in t:
            return [0.0, 1.0, 0.0, 0.0], 1.0, {"prompt_tokens": 4}
        return [0.0, 0.0, 1.0, 0.0], 1.0, {"prompt_tokens": 4}
    mgr._policy = lambda: {"device": "cpu", "ephemeral": False, "keep_both": True}
    mgr._apply_device = lambda policy: None
    mgr._ensure_model = lambda key, policy: None
    mgr.embed = fake_embed
    mgr.rerank = lambda query, docs: ([], 0.0, {})
    mgr.unload_all = lambda: {}
    return mgr


class _CursorProxy:
    def __init__(self, cur, sql, events):
        self._cur = cur
        self._sql = sql
        self._events = events

    def fetchmany(self, size=1):
        rows = self._cur.fetchmany(size)
        self._events["fetchmany"].append((self._sql, size, len(rows)))
        return rows

    def fetchall(self):
        rows = self._cur.fetchall()
        self._events["fetchall"].append((self._sql, len(rows)))
        return rows

    def fetchone(self):
        return self._cur.fetchone()

    def __iter__(self):
        return iter(self._cur)

    def __getattr__(self, name):
        return getattr(self._cur, name)


class _ConnProxy:
    def __init__(self, conn, events):
        self._conn = conn
        self._events = events

    def execute(self, sql, params=()):
        norm = " ".join(str(sql).split())
        self._events["queries"].append(norm)
        return _CursorProxy(self._conn.execute(sql, params), norm, self._events)

    def __getattr__(self, name):
        return getattr(self._conn, name)


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    (TEST_DIR / "memory").mkdir(parents=True, exist_ok=True)
    (TEST_DIR / "jspace").mkdir(parents=True, exist_ok=True)
    try:
        # ---------- M23: real memory save then recall on a temp DB ----------
        cfg = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
        cfg["service"]["database"] = f"{TEST_REL}/memory/memory.db"
        cfg["service"]["data_dir"] = f"{TEST_REL}/memory"
        cfg["service"]["log_file"] = f"{TEST_REL}/memory/service.log"
        cfg["service"]["request_log"] = f"{TEST_REL}/memory/requests.jsonl"
        cfg_path = TEST_DIR / "memory.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        db_path = TEST_DIR / "memory" / "memory.db"
        mgr = stub_manager(ms.MemoryManager(cfg_path, service_log=TEST_DIR / "memory" / "service.log"))

        saved = mgr.save({"text": "The blue fox lives in the garden.",
                          "facts": ["The blue fox lives in the garden."],
                          "session": "qa-mem", "source": "qa-test",
                          "triples": [["blue fox", "lives in", "garden"]]})
        checks["memory_save_ok"] = bool(saved.get("ok") and saved.get("fact_ids"))
        fox_fid = saved["fact_ids"][0]
        saved_other = mgr.save({"text": "The red car is very fast.",
                                "facts": ["The red car is very fast."],
                                "session": "qa-mem", "source": "qa-test"})
        checks["memory_save_second_ok"] = bool(saved_other.get("ok") and saved_other.get("fact_ids"))

        got = mgr.get_fact({"fact_id": fox_fid})
        checks["memory_get_saved_fact"] = bool(got.get("ok") and "blue fox" in str(got.get("fact", {}).get("text", "")))

        recall = mgr.search({"query": "Where is the blue fox?", "k": 2, "session": "qa-mem"})
        top_text = (recall.get("results") or [{}])[0].get("text", "")
        checks["memory_search_recalls_saved_fact"] = bool(
            recall.get("ok") and recall.get("results") and "blue fox" in top_text
            and (recall.get("results") or [{}])[0].get("fact_id") == fox_fid)

        # Reload a fresh manager from the same temp DB: saved data is on disk, not only RAM.
        mgr2 = stub_manager(ms.MemoryManager(cfg_path, service_log=TEST_DIR / "memory" / "service2.log"))
        recall2 = mgr2.search({"query": "blue fox garden", "k": 2, "session": "qa-mem"})
        checks["memory_recall_after_reload"] = bool(
            recall2.get("ok") and recall2.get("results")
            and "blue fox" in (recall2["results"][0].get("text") or "")
            and recall2["results"][0].get("fact_id") == fox_fid)

        # ---------- M23: real J-Space open -> write_step -> read/list, persisted ----------
        jcfg = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))
        jcfg["service"]["data_dir"] = f"{TEST_REL}/jspace"
        jcfg["service"]["log_file"] = f"{TEST_REL}/jspace/service.log"
        jcfg["service"]["request_log"] = f"{TEST_REL}/jspace/requests.jsonl"
        jcfg_path = TEST_DIR / "jspace.json"
        jcfg_path.write_text(json.dumps(jcfg, indent=2), encoding="utf-8")
        store = js.JSpaceStore(jcfg_path)
        opened = store.open_workspace({"task": "Find the answer with J-Space"})
        wid = opened.get("workspace")
        checks["jspace_open_ok"] = bool(opened.get("ok") and wid and opened.get("created"))
        step1 = store.write_step({"workspace": wid, "text": "Step 1 saved answer: 42"})
        step2 = store.write_step({"workspace": wid, "text": "Step 2 saved answer: 43"})
        checks["jspace_write_steps_ok"] = bool(
            step1.get("ok") and step2.get("ok") and step1.get("step", {}).get("n") == 1
            and step2.get("step", {}).get("n") == 2)
        read = store.read_workspace({"workspace": wid})
        checks["jspace_read_workspace"] = bool(
            read.get("ok") and read.get("workspace") == wid and read.get("step_count") == 2
            and [s.get("text") for s in read.get("steps", [])]
            == ["Step 1 saved answer: 42", "Step 2 saved answer: 43"])
        listed = store.list_workspaces({})
        row = next((x for x in (listed.get("workspaces") or []) if x.get("workspace") == wid), None)
        checks["jspace_list_workspace"] = bool(row and row.get("step_count") == 2)
        store2 = js.JSpaceStore(jcfg_path)
        read2 = store2.read_workspace({"workspace": wid})
        checks["jspace_flow_survives_reload"] = bool(
            read2.get("ok") and read2.get("step_count") == 2
            and read2.get("steps", [])[1].get("text") == "Step 2 saved answer: 43")

        # ---------- L16: search streams chunks and queries only touched graph rows ----------
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        ts = "2026-01-01T00:00:00"
        raw = conn.execute("INSERT INTO raw(ts,session,source,text,sha256) VALUES (?,?,?,?,?)",
                           (ts, "noise", "qa-noise", "noise raw", "x")).lastrowid
        for i in range(600):
            fcur = conn.execute(
                "INSERT INTO facts(ts,session,raw_id,episode_id,text,tags) VALUES (?,?,?,?,?,?)",
                (ts, "noise", raw, None, f"Noise chunk {i}", "[]"))
            fid = fcur.lastrowid
            conn.execute(
                "INSERT INTO chunks(ts,raw_id,fact_id,text,token_count,embedding,dim) VALUES (?,?,?,?,?,?,?)",
                (ts, raw, fid, f"Noise chunk {i}", 3, json.dumps([0.0, 0.0, 1.0, 0.0]), 4))
        for i in range(400):
            conn.execute("INSERT INTO graph_nodes(key,tier,ref_id,label,kind) VALUES (?,?,?,?,?)",
                         (f"noise:{i}", "entities", i, f"Noise Node {i}", "entity"))
        for i in range(400):
            conn.execute(
                "INSERT INTO graph_edges(src,dst,relation,ts,fact_id) VALUES (?,?,?,?,?)",
                (f"noise:{i}", f"noise:{(i + 1) % 400}", "noise_rel", ts, 999000 + i))
        conn.commit()
        conn.close()
        total_edges = 400

        events = {"queries": [], "fetchall": [], "fetchmany": []}
        orig_db = mgr.db

        @contextlib.contextmanager
        def traced_db():
            with orig_db() as c:
                yield _ConnProxy(c, events)

        mgr.db = traced_db
        try:
            traced = mgr.search({"query": "Where is the blue fox?", "k": 2, "session": "qa-mem"})
        finally:
            mgr.db = orig_db
        top_traced = (traced.get("results") or [{}])[0]
        checks["memory_search_bounded_still_recalls"] = bool(
            traced.get("ok") and "blue fox" in (top_traced.get("text") or "")
            and top_traced.get("fact_id") == fox_fid)
        chunk_sql = [q for q in events["queries"] if "FROM chunks c JOIN facts f" in q and "ORDER BY c.id" in q
                     and "WHERE c.fact_id" not in q]
        chunk_fetchall = [row for row in events["fetchall"] if row[0] in chunk_sql]
        chunk_fetchmany = [row for row in events["fetchmany"] if row[0] in chunk_sql]
        checks["memory_chunks_streamed_in_batches"] = bool(
            chunk_sql and not chunk_fetchall and len(chunk_fetchmany) >= 3
            and all(row[1] <= 256 for row in chunk_fetchmany))
        graph_sql = [q for q in events["queries"] if "FROM graph_edges" in q or "FROM graph_nodes" in q]
        graph_fetchall = [row for row in events["fetchall"]
                          if "FROM graph_edges" in row[0] or "FROM graph_nodes" in row[0]]
        rows_touched = sum(row[1] for row in graph_fetchall)
        checks["memory_graph_queries_are_targeted"] = bool(
            graph_sql and all(" WHERE " in q for q in graph_sql)
            and rows_touched < total_edges)
        checks["memory_graph_recall_keeps_fields"] = bool(
            isinstance(top_traced.get("graph_paths"), list) and top_traced.get("rank") == 1
            and isinstance(top_traced.get("entities"), list))

        passed = sum(1 for v in checks.values() if v)
        res["passed"] = passed
        res["total"] = len(checks)
        res["result"] = "PASS" if passed == len(checks) else "FAIL"
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "FAIL"
    finally:
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    write_out(res)
    for k, v in checks.items():
        print(("[PASS] " if v else "[FAIL] ") + k)
    if res.get("error"):
        print("ERROR:", res["error"])
        print(res.get("traceback", ""))
    print(f"pass142w_memory_jspace_test: {res.get('passed')}/{res.get('total')} checks, result {res.get('result')}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
