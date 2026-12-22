#!/usr/bin/env python3
"""No-model test: real memory HTTP routes (/memory/update, /memory/delete), bounds/type
checks and memory service guards.

Uses temporary copies of memory.db under tmp/. The embed and rerank models are
stubbed in-process, so no model is loaded. The real memory HTTP handler
(make_handler, the same one main() uses) runs on a per-run 127.0.0.1 port and receives
real POST requests for /memory/update and /memory/delete. The live memory.db
is only hashed and read with mode=ro&immutable=1, so no -wal/-shm sidecar file
is created next to it.
"""
import hashlib
import http.client
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import memory_service as ms  # noqa: E402
import service_guard as sg  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-memory-tools-test.json"
# Fix pass 6: per-run temp folder, loopback test port and log write (no collision between runs)
TEST_DIR = bp.TEMP / f"_phase9_memory_tools_test_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()
# Fix pass 7: step the port base until the port is free.
# Fix pass 9: the port is picked at the start of main() so a SystemExit from
# test_port_base still runs through run_guarded and keeps a .fail copy.
PORT = None


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def db_state(db_path):
    return {suffix: sha(Path(str(db_path) + suffix)) for suffix in ("", "-wal", "-shm")}


def request(method, path, body=None, host=None, origin=None, ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    headers = {"Host": host or f"127.0.0.1:{PORT}"}
    if origin is not None:
        headers["Origin"] = origin
    if body is not None:
        headers["Content-Type"] = ctype
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return resp.status, parsed


def stub_manager(mgr):
    mgr._policy = lambda: {"device": "cpu", "ephemeral": False, "keep_both": True}
    mgr._apply_device = lambda policy: None
    mgr._ensure_model = lambda key, policy: None
    mgr.embed = lambda text: ([0.1, 0.2, 0.3, 0.4], 1.0, {"prompt_tokens": 4})
    mgr.rerank = lambda query, docs: ([], 0.0, {})
    mgr.unload_all = lambda: {}
    return mgr


def insert_fact(conn, text, with_graph=True):
    raw = conn.execute("INSERT INTO raw(ts,session,source,text,sha256) VALUES(?,?,?,?,?)",
                       ("2026-01-01T00:00:00", "default", "test", text, "0" * 64))
    raw_id = raw.lastrowid
    fact = conn.execute("INSERT INTO facts(ts,session,raw_id,episode_id,text,tags) VALUES(?,?,?,?,?,?)",
                        ("2026-01-01T00:00:00", "default", raw_id, None, text, "[]"))
    fid = fact.lastrowid
    chunk = conn.execute(
        "INSERT INTO chunks(ts,raw_id,fact_id,text,token_count,embedding,dim) VALUES(?,?,?,?,?,?,?)",
        ("2026-01-01T00:00:00", raw_id, fid, text, 2, json.dumps([0.0, 0.0, 0.0, 0.0]), 4))
    cid = chunk.lastrowid
    if with_graph:
        conn.execute("INSERT OR REPLACE INTO graph_nodes(key,tier,ref_id,label,kind) VALUES(?,?,?,?,?)",
                     (f"fact:{fid}", "facts", fid, text, "fact"))
        conn.execute("INSERT OR REPLACE INTO graph_nodes(key,tier,ref_id,label,kind) VALUES(?,?,?,?,?)",
                     (f"chunk:{cid}", "chunks", cid, text, "chunk"))
        conn.execute("INSERT INTO graph_edges(src,dst,relation,ts,fact_id) VALUES(?,?,?,?,?)",
                     (f"fact:{fid}", f"chunk:{cid}", "has_chunk", "2026-01-01T00:00:00", fid))
    return fid, cid


def main():
    global PORT
    PORT = sg.test_port_base(os.getpid(), (0, 2, 4, 6))
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    (TEST_DIR / "memory").mkdir(parents=True, exist_ok=True)
    (TEST_DIR / "clamp").mkdir(parents=True, exist_ok=True)
    live_db = bp.MEMORY / "memory.db"
    live_hash = db_state(live_db)
    live_sidecars_before = {s: Path(str(live_db) + s).exists() for s in ("-wal", "-shm")}
    res["live_memory_db_hashes"] = live_hash
    test_db = TEST_DIR / "memory" / "memory.db"
    if live_db.exists():
        # immutable=1 keeps the read-only open from creating -shm/-wal sidecar files.
        src = sqlite3.connect(f"file:{live_db}?mode=ro&immutable=1", uri=True)
        dst = sqlite3.connect(str(test_db))
        src.backup(dst)
        dst.close()
        src.close()

    cfg = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
    cfg["service"]["database"] = f"{TEST_REL}/memory/memory.db"
    cfg["service"]["data_dir"] = f"{TEST_REL}/memory"
    cfg["service"]["port"] = PORT
    # Fix pass 7: temp memory logs so the test never appends to the live logs.
    cfg["service"]["log_file"] = f"{TEST_REL}/memory/service.log"
    cfg["service"]["request_log"] = f"{TEST_REL}/memory/requests.jsonl"
    cfg_path = TEST_DIR / "memory.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    mgr = None
    server = None
    thread = None
    clamp_mgr = None
    try:
        # ---------- real HTTP routes on a temp DB with the embed model stubbed ----------
        mgr = stub_manager(ms.MemoryManager(cfg_path, service_log=TEST_DIR / "memory" / "service.log"))
        conn = sqlite3.connect(str(test_db))
        fid_a, cid_a = insert_fact(conn, "seed fact A")
        fid_b, cid_b = insert_fact(conn, "seed fact B")
        conn.commit()
        conn.close()

        server = ms.ThreadingHTTPServer(("127.0.0.1", PORT), ms.make_handler(mgr))
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 15:
            try:
                st, _ = request("GET", "/health", origin=None)
                if st == 200:
                    break
            except Exception:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("in-process memory HTTP server health timeout")

        st, health = request("GET", "/health", origin=None)
        checks["http_health_ok"] = st == 200 and isinstance(health, dict) and health.get("status") == "ok"
        checks["http_health_body_service"] = bool(
            isinstance(health, dict) and health.get("service") == cfg["service"]["name"]
            and health.get("port") == PORT)
        st, _ = request("POST", "/tools/memory_get", {"fact_id": fid_a}, host=f"evil.example:{PORT}",
                        origin="http://127.0.0.1:8089")
        checks["http_bad_host_403"] = st == 403
        st, _ = request("POST", "/tools/memory_get", {"fact_id": fid_a}, origin="http://evil.example")
        checks["http_bad_origin_403"] = st == 403
        st, _ = request("GET", "/health", origin="http://evil.example")
        checks["http_get_bad_origin_403"] = st == 403
        st, _ = request("POST", "/tools/memory_update", {"fact_id": fid_a, "text": "x"},
                        origin="http://evil.example")
        checks["http_update_bad_origin_403"] = st == 403
        st, _ = request("POST", "/tools/memory_update", {"fact_id": fid_a, "text": "x"},
                        origin="http://127.0.0.1:8089", ctype="text/plain")
        checks["http_update_text_plain_415"] = st == 415
        st, body = request("POST", "/tools/memory_get", {"fact_id": fid_a},
                           origin="http://127.0.0.1:8089")
        checks["http_website_origin_memory_get_ok"] = st == 200 and isinstance(body, dict)

        conn = sqlite3.connect(str(test_db))
        bad_http_tables = ("raw", "facts", "chunks", "entities", "graph_nodes", "graph_edges")
        before_bad_http = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in bad_http_tables}
        conn.close()
        bad_http = {
            "http_search_bad_k_400": ("/tools/memory_search", {"query": "seed", "k": "5"}),
            "http_search_bad_candidate_k_400": ("/tools/memory_search", {"query": "seed", "candidate_k": True}),
            "http_save_bad_entities_400": ("/tools/memory_save", {"text": "x", "entities": "Alice"}),
            "http_save_bad_triples_400": ("/tools/memory_save", {"text": "x", "triples": [["a", "b"]]}),
            "http_save_text_too_long_400": ("/tools/memory_save", {"text": "a" * 8001}),
            "http_save_too_many_facts_400": ("/tools/memory_save", {"text": "x", "facts": ["f"] * 51}),
            "http_save_split_over_50_facts_400": ("/tools/memory_save", {"text": " ".join(f"s{i}." for i in range(55))}),
            "http_save_fact_too_long_400": ("/tools/memory_save", {"text": "x", "facts": ["f" * 2001]}),
            "http_save_too_many_entities_400": ("/tools/memory_save", {"text": "x", "entities": ["e"] * 101}),
            "http_save_entity_too_long_400": ("/tools/memory_save", {"text": "x", "entities": ["e" * 201]}),
            "http_save_too_many_triples_400": ("/tools/memory_save", {"text": "x", "triples": [["a", "b", "c"]] * 101}),
            "http_save_triple_too_long_400": ("/tools/memory_save", {"text": "x", "triples": [["a" * 1001, "b", "c"]]}),
            "http_save_session_too_long_400": ("/tools/memory_save", {"text": "x", "session": "s" * 201}),
            "http_save_source_too_long_400": ("/tools/memory_save", {"text": "x", "source": "s" * 201}),
            "http_save_tags_wrong_type_400": ("/tools/memory_save", {"text": "x", "tags": "one"}),
            "http_save_too_many_tags_400": ("/tools/memory_save", {"text": "x", "tags": ["t"] * 51}),
            "http_save_tag_too_long_400": ("/tools/memory_save", {"text": "x", "tags": ["t" * 201]}),
            "http_update_text_too_long_400": ("/tools/memory_update", {"fact_id": fid_a, "text": "a" * 2001}),
            "http_update_tags_wrong_type_400": ("/tools/memory_update", {"fact_id": fid_a, "text": "x", "tags": "one"}),
            "http_update_too_many_tags_400": ("/tools/memory_update", {"fact_id": fid_a, "text": "x", "tags": ["t"] * 51}),
            "http_update_tag_too_long_400": ("/tools/memory_update", {"fact_id": fid_a, "text": "x", "tags": ["t" * 201]}),
            "http_update_tag_empty_400": ("/tools/memory_update", {"fact_id": fid_a, "text": "x", "tags": [""]}),
        }
        for check_name, (path, payload) in bad_http.items():
            st, _ = request("POST", path, payload, origin="http://127.0.0.1:8089")
            checks[check_name] = st == 400
        conn = sqlite3.connect(str(test_db))
        after_bad_http = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in bad_http_tables}
        conn.close()
        checks["http_bad_requests_no_side_effect"] = before_bad_http == after_bad_http

        # real /memory/update route
        st, upd = request("POST", "/memory/update", {"fact_id": fid_a, "text": "edited fact text for test"},
                          origin="http://127.0.0.1:8089")
        checks["update_fact_http_200"] = st == 200 and upd.get("ok") is True and upd.get("updated") is True
        conn = sqlite3.connect(str(test_db))
        conn.row_factory = sqlite3.Row
        checks["update_fact_db_text"] = conn.execute(
            "SELECT text FROM facts WHERE id=?", (fid_a,)).fetchone()["text"] == "edited fact text for test"
        row = conn.execute("SELECT text, embedding FROM chunks WHERE id=?", (cid_a,)).fetchone()
        checks["update_fact_chunk_reembedded"] = (
            row is not None and row["text"] == "edited fact text for test"
            and json.loads(row["embedding"]) == [0.1, 0.2, 0.3, 0.4])
        conn.close()
        st, _ = request("POST", "/memory/update", {"fact_id": 99999999, "text": "x"},
                        origin="http://127.0.0.1:8089")
        checks["update_missing_fact_http_400"] = st == 400

        # real /memory/delete route
        st, dele = request("POST", "/memory/delete", {"fact_id": fid_b},
                           origin="http://127.0.0.1:8089")
        checks["delete_fact_http_200"] = st == 200 and dele.get("ok") is True and dele.get("deleted") is True
        conn = sqlite3.connect(str(test_db))
        checks["delete_fact_db_gone"] = conn.execute(
            "SELECT COUNT(*) FROM facts WHERE id=?", (fid_b,)).fetchone()[0] == 0
        checks["delete_fact_chunks_gone"] = conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE fact_id=?", (fid_b,)).fetchone()[0] == 0
        checks["delete_fact_graph_nodes_gone"] = all(
            conn.execute("SELECT COUNT(*) FROM graph_nodes WHERE key=?", (key,)).fetchone()[0] == 0
            for key in (f"fact:{fid_b}", f"chunk:{cid_b}"))
        checks["delete_fact_graph_edges_gone"] = conn.execute(
            "SELECT COUNT(*) FROM graph_edges WHERE fact_id=? OR src=? OR dst=?",
            (fid_b, f"fact:{fid_b}", f"fact:{fid_b}")).fetchone()[0] == 0
        conn.close()
        st, _ = request("POST", "/memory/delete", {"fact_id": fid_b}, origin="http://127.0.0.1:8089")
        checks["delete_missing_fact_http_400"] = st == 400

        st, tools = request("GET", "/tools", origin=None)
        names = [t.get("function", {}).get("name") for t in tools.get("tools", [])] if isinstance(tools, dict) else []
        checks["tools_list_has_update_delete"] = "memory_update" in names and "memory_delete" in names

        # ---------- search bounds and save type checks on a clean temp DB ----------
        clamp_cfg = json.loads(json.dumps(cfg))
        clamp_cfg["service"]["database"] = f"{TEST_REL}/clamp/memory.db"
        clamp_cfg["service"]["data_dir"] = f"{TEST_REL}/clamp"
        clamp_cfg_path = TEST_DIR / "memory_clamp.json"
        clamp_cfg_path.write_text(json.dumps(clamp_cfg, indent=2), encoding="utf-8")
        clamp_mgr = stub_manager(ms.MemoryManager(clamp_cfg_path,
                                                  service_log=TEST_DIR / "clamp" / "service.log"))
        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        for i in range(60):
            insert_fact(conn, f"clamp fact {i}", with_graph=False)
        conn.commit()
        conn.close()

        r = clamp_mgr.search({"query": "clamp", "k": 100, "candidate_k": 100})
        checks["search_k_high_clamped_to_50"] = r.get("result_count") == 50
        checks["search_candidate_k_high_clamped_to_50"] = r.get("candidate_count") == 50
        r = clamp_mgr.search({"query": "clamp", "k": 0, "candidate_k": 0})
        checks["search_k_low_clamped_to_1"] = r.get("result_count") == 1
        checks["search_candidate_k_low_clamped_to_1"] = r.get("candidate_count") == 1
        r = clamp_mgr.search({"query": "clamp", "k": -5, "candidate_k": -5})
        checks["search_negative_values_clamped_to_1"] = (
            r.get("result_count") == 1 and r.get("candidate_count") == 1)

        def raises_value(fn):
            try:
                fn()
                return False
            except ValueError:
                return True

        checks["search_rejects_string_k"] = raises_value(
            lambda: clamp_mgr.search({"query": "clamp", "k": "5"}))
        checks["search_rejects_bool_k"] = raises_value(
            lambda: clamp_mgr.search({"query": "clamp", "k": True}))
        checks["search_rejects_float_k"] = raises_value(
            lambda: clamp_mgr.search({"query": "clamp", "k": 2.5}))
        checks["search_rejects_string_candidate_k"] = raises_value(
            lambda: clamp_mgr.search({"query": "clamp", "candidate_k": "12"}))
        bad_host_ok = False
        try:
            ms.MemoryManager(cfg_path, host="0.0.0.0", port=PORT)
        except SystemExit:
            bad_host_ok = True
        checks["manager_refuses_non_loopback_host"] = bad_host_ok

        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        before = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        conn.close()
        bad_saves = [
            {"text": "bad entity string", "entities": "Alice"},
            {"text": "bad entity item", "entities": ["Alice", 3]},
            {"text": "bad triples string", "triples": "Alice knows Bob"},
            {"text": "bad triple short", "triples": [["Alice", "knows"]]},
            {"text": "bad triple item", "triples": [["Alice", 5, "Bob"]]},
            {"text": "bad triple empty", "triples": [["", "knows", "Bob"]]},
        ]
        checks["save_rejects_wrong_entity_triple_types"] = all(
            raises_value(lambda b=b: clamp_mgr.save(b)) for b in bad_saves)
        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        after = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        conn.close()
        checks["save_wrong_types_no_side_effect"] = before == after == 60
        cap_saves = [
            {"text": "a" * 8001},
            {"text": " ".join(f"p{i}." for i in range(51))},
            {"text": "x", "facts": ["f"] * 51},
            {"text": "x", "facts": ["f" * 2001]},
            {"text": "x", "entities": ["e"] * 101},
            {"text": "x", "entities": ["e" * 201]},
            {"text": "x", "triples": [["a", "b", "c"]] * 101},
            {"text": "x", "triples": [["a" * 1001, "b", "c"]]},
        ]
        checks["save_rejects_size_caps"] = all(
            raises_value(lambda b=b: clamp_mgr.save(b)) for b in cap_saves)
        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        after_caps = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        conn.close()
        checks["save_size_caps_no_side_effect"] = after_caps == 60
        good = clamp_mgr.save({"text": "Alice knows Bob", "entities": ["Alice", "Bob"],
                               "triples": [["Alice", "knows", "Bob"]]})
        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        after_good = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        conn.close()
        checks["save_accepts_valid_lists"] = (
            good.get("ok") is True and after_good == 61
            and "Alice" in (good.get("entities") or []))
        long_text = "Longword " * 300  # 2700 chars with no sentence break
        checks["split_facts_clips_long_part"] = (
            len(ms.split_facts(long_text)) >= 2
            and all(len(p) <= ms.MAX_FACT_CHARS for p in ms.split_facts(long_text))
            and "".join(ms.split_facts(long_text)).replace(" ", "") == long_text.replace(" ", ""))
        clamp_mgr.save({"text": long_text})
        conn = sqlite3.connect(str(TEST_DIR / "clamp" / "memory.db"))
        long_rows = [r[0] for r in conn.execute("SELECT text FROM facts WHERE id > 61 ORDER BY id")]
        conn.close()
        checks["save_long_text_split_ok"] = (
            len(long_rows) >= 2 and all(len(r) <= 2000 for r in long_rows)
            and "".join(reversed(long_rows)).replace(" ", "") == long_text.replace(" ", ""))
        try:
            ms.split_facts(" ".join(f"s{i}." for i in range(51)))
            split_over_rejected = False
        except ValueError:
            split_over_rejected = True
        checks["split_facts_rejects_over_50"] = bool(
            split_over_rejected and len(ms.split_facts(" ".join(f"s{i}." for i in range(50)))) == 50)
        dead_proc = subprocess.Popen([sys.executable, "-B", "-c", "pass"])
        dead_proc.wait(timeout=10)
        dead_file = TEST_DIR / "dead-children.json"
        dead_file.write_text(json.dumps({str(dead_proc.pid): {
            "pid": dead_proc.pid, "key": "embed", "port": clamp_mgr.models["embed"]["port"],
            "model": "dead.gguf"}}), encoding="utf-8")
        old_children_file = clamp_mgr.children_file
        clamp_mgr.children_file = dead_file
        clamp_mgr._cleanup_stale_children()
        clamp_mgr.children_file = old_children_file
        checks["stale_child_dead_entry_pruned"] = json.loads(dead_file.read_text(encoding="utf-8")) == {}
        checks["graph_lookup_hops_high_clamped_to_4"] = clamp_mgr.graph_lookup(
            {"entity": "Alice", "hops": 99}).get("hops") == 4
        checks["graph_lookup_hops_low_clamped_to_1"] = clamp_mgr.graph_lookup(
            {"entity": "Alice", "hops": 0}).get("hops") == 1
        checks["graph_lookup_hops_default_2"] = clamp_mgr.graph_lookup(
            {"entity": "Alice"}).get("hops") == 2
        checks["graph_lookup_rejects_string_hops"] = raises_value(
            lambda: clamp_mgr.graph_lookup({"entity": "Alice", "hops": "2"}))
        checks["graph_lookup_rejects_bool_hops"] = raises_value(
            lambda: clamp_mgr.graph_lookup({"entity": "Alice", "hops": True}))
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    finally:
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        if thread is not None:
            try:
                thread.join(timeout=5)
            except Exception:
                pass
        for m in (mgr, clamp_mgr):
            if m is not None:
                try:
                    m.shutdown()
                except Exception:
                    pass
        checks["live_memory_db_unchanged"] = db_state(live_db) == live_hash
        checks["live_memory_no_sidecar_created"] = {
            s: Path(str(live_db) + s).exists() for s in ("-wal", "-shm")} == live_sidecars_before
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    if not res["pass"] and not res.get("traceback"):
        res["failure_summary"] = sg.check_failure_summary(res)
    res["exit_code"] = 0 if res["pass"] else 1
    failed_copy = write_out(OUT_JSON, json.dumps(res, indent=2), failed=not res["pass"])
    for k, v in checks.items():
        print(f"{k}: {v}")
    if res.get("error"):
        print("ERROR:", res["error"])
    if res.get("traceback"):
        print(res["traceback"])
    if res.get("failure_summary"):
        print(res["failure_summary"])
    if failed_copy:
        print("FAILED_RUN_LOG:", failed_copy)
    print("RESULT:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
