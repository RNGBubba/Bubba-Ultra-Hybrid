#!/usr/bin/env python3
"""Re-embed every chunk in memory.db with the active embedder file.

Pass 58. Called by the owner-gated "Switch memory embedder" chain in scripts/auto_merge.py
(and can be run by hand). Stdlib only.

What it does:
  1. Refuses to run when --backup is missing or does not open as a SQLite database with the
     memory tables.
  2. Reads every chunk row from the memory database: table chunks, columns id, text, embedding,
     dim (the schema scripts/memory_service.py creates).
  3. Embeds each chunk text with the active embedder (llama-server /v1/embeddings, or --embed-url
     for an already running embedder; tests use a fake HTTP endpoint). Batches default to 8 rows
     so a 32 GB machine stays safe.
  4. Keeps the old vectors and the new ones: writes old-vectors.jsonl and new-vectors.jsonl into
     the snapshot folder beside the backup.
  5. Only after every row succeeds and every vector has 1024 numbers, updates the rows in ONE
     transaction (UPDATE chunks SET embedding=?, dim=? WHERE id=?). A failed row leaves the
     database unchanged.
  6. Prints row count before and after, the vector size and progress; the last stdout line is a
     JSON object ({"ok": true, "rows": N, "dim": 1024, ...}).

  --plan-only  count rows, print the plan, touch nothing (no writes, no model, no HTTP).
  --check      print a short JSON check; imports only stdlib.

No model is loaded by this script itself when --check or --plan-only is used. A real run starts
llama-server for the active embedder on a spare port and stops it before exit.
"""
import argparse
import json
import math
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIM = 1024
FINAL_MARK = "__REEMBED_RESULT__"


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def resolve(path, root=ROOT):
    p = Path(path)
    if not p.is_absolute():
        p = Path(root) / p
    return p


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def row_fingerprints(conn):
    """Per-row cheap fingerprints from the chunks table: id, sha256(text), vector size.

    One row is read at a time and each vector is parsed and dropped at once, so memory
    stays low even on a large database (pass 62 backup gate).
    """
    import hashlib
    out = []
    for cid, text, emb in conn.execute("SELECT id, text, embedding FROM chunks ORDER BY id"):
        t = "" if text is None else str(text)
        size = None
        if emb is not None and emb != "":
            try:
                v = json.loads(emb)
                size = len(v) if isinstance(v, list) else None
            except Exception:
                size = None
        out.append({"id": cid, "text_sha256": hashlib.sha256(t.encode("utf-8")).hexdigest(),
                    "vector_size": size})
    return out


def check_backup(backup_path):
    """Refuse a missing or unopenable backup. Returns counts and per-row fingerprints."""
    if not backup_path:
        raise RuntimeError("refused: no --backup path given; the switch must pass its memory.db backup")
    bp = Path(backup_path)
    if not bp.is_file():
        raise RuntimeError(f"refused: backup file is missing: {bp}")
    if bp.stat().st_size == 0:
        raise RuntimeError(f"refused: backup file is empty: {bp}")
    try:
        conn = sqlite3.connect(f"file:{bp}?mode=ro", uri=True, timeout=10)
        try:
            ic = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if str(ic).lower() != "ok":
                raise RuntimeError(f"refused: backup integrity check failed: {ic}")
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for t in ("chunks", "facts"):
                if t not in tables:
                    raise RuntimeError(f"refused: backup has no {t} table: {bp}")
            chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            rows = row_fingerprints(conn)
            chunk_ids = [r["id"] for r in rows]
            facts = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.DatabaseError as e:
        raise RuntimeError(f"refused: backup does not open as a SQLite database: {bp}: {e}")
    return {"backup_path": str(bp), "sha256": sha256_file(bp), "bytes": bp.stat().st_size,
            "chunks": chunks, "chunk_ids": chunk_ids, "rows": rows, "facts": facts}


def read_rows(db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
    try:
        rows = conn.execute("SELECT id, text, embedding, dim FROM chunks ORDER BY id").fetchall()
    finally:
        conn.close()
    out = []
    for cid, text, emb, dim in rows:
        out.append({"id": cid, "text": "" if text is None else str(text),
                    "embedding": emb, "dim": dim})
    return out


def read_counts(db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
    try:
        if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='chunks'").fetchone() is None:
            raise RuntimeError(f"database has no chunks table: {db_path}")
        chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        dims = sorted({int(r[0]) for r in conn.execute("SELECT DISTINCT dim FROM chunks WHERE dim IS NOT NULL")})
        facts = 0
        if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='facts'").fetchone():
            facts = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    finally:
        conn.close()
    return {"chunks": chunks, "facts": facts, "dims": dims}


def http_embed_batch(url, model, texts, timeout=180.0):
    body = json.dumps({"model": model, "input": texts}).encode("utf-8")
    req = urllib.request.Request(url.rstrip("/") + "/v1/embeddings", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            st = resp.status
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        raise RuntimeError(f"embedding HTTP {e.code}: {detail}")
    except Exception as e:
        raise RuntimeError(f"embedding call failed: {type(e).__name__}: {e}")
    if st != 200 or not isinstance(data, dict):
        raise RuntimeError(f"embedding HTTP {st}: {str(data)[:300]}")
    items = data.get("data")
    if not isinstance(items, list) or len(items) != len(texts):
        raise RuntimeError(f"embedding response count mismatch: wanted {len(texts)}, got {len(items) if isinstance(items, list) else items}")
    ordered = [None] * len(texts)
    for pos, item in enumerate(items):
        if not isinstance(item, dict):
            raise RuntimeError("embedding response item is not an object")
        idx = item.get("index", pos)
        if not isinstance(idx, int) or idx < 0 or idx >= len(texts):
            raise RuntimeError(f"embedding response bad index: {idx}")
        ordered[idx] = item.get("embedding")
    out = []
    for i, vec in enumerate(ordered):
        if not isinstance(vec, list) or len(vec) != DIM:
            raise RuntimeError(f"row {i}: vector size {len(vec) if isinstance(vec, list) else 'missing'} is not {DIM}")
        for v in vec:
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                raise RuntimeError(f"row {i}: vector has a non-finite or non-number value")
        out.append([float(v) for v in vec])
    return out


def free_port(host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((host, 0))
    port = s.getsockname()[1]
    s.close()
    return port


def start_llama_server(root, model_path, port, log_path):
    root = Path(root)
    server = root / "tools" / "llama.cpp" / "b13435" / "llama-server.exe"
    if not server.is_file():
        raise RuntimeError(f"llama-server not found: {server}")
    if not Path(model_path).is_file():
        raise RuntimeError(f"embedder model file not found: {model_path}")
    mem_cfg = read_json(root / "config" / "memory.json", {}) or {}
    m = ((mem_cfg.get("models") or {}).get("embed") or {})
    alias = m.get("alias") or "bubba-embed"
    flags = []
    for part in [m.get("mode_flag") or "--embedding"] + list(m.get("common_flags") or []) + list(m.get("gpu_flags") or []):
        flags.extend(str(part).split())
    args = [str(server), "--host", "127.0.0.1", "--port", str(port), "--model", str(model_path),
            "--alias", alias] + flags
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logf = open(log_path, "a", encoding="utf-8", errors="replace")
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(args, cwd=str(root), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
    deadline = time.time() + 240
    while time.time() < deadline:
        if proc.poll() is not None:
            logf.close()
            raise RuntimeError(f"llama-server exited code {proc.returncode}; see {log_path}")
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    return proc, logf, alias
        except Exception:
            pass
        time.sleep(0.25)
    try:
        proc.kill()
    except Exception:
        pass
    logf.close()
    raise RuntimeError(f"llama-server health timeout on port {port}; see {log_path}")


def stop_llama_server(proc, logf):
    if proc is not None:
        try:
            proc.terminate()
            proc.wait(timeout=8)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    if logf is not None:
        try:
            logf.close()
        except Exception:
            pass


def write_jsonl_atomic(path, records):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except Exception:
                pass


def emit(result):
    print(FINAL_MARK)
    print(json.dumps(result))


def run_reembed(args, root):
    db_path = resolve(args.db, root)
    backup_path = resolve(args.backup, root) if args.backup else None
    mem_cfg = read_json(root / "config" / "memory.json", {}) or {}
    model_rel = args.model or ((mem_cfg.get("models") or {}).get("embed") or {}).get("path") or "models/Qwen3-Embedding-0.6B-Q8_0.gguf"
    model_path = resolve(model_rel, root)
    alias = ((mem_cfg.get("models") or {}).get("embed") or {}).get("alias") or "bubba-embed"
    counts = read_counts(db_path)
    rows = read_rows(db_path)
    rows_before = len(rows)

    if args.plan_only:
        plan = {
            "ok": True, "plan_only": True, "db": str(db_path), "backup": str(backup_path) if backup_path else None,
            "backup_exists": bool(backup_path and Path(backup_path).is_file()),
            "backup_required": "yes for a real run; missing or unopenable backup is refused",
            "model": str(model_path), "model_exists": model_path.is_file(),
            "embed_url": args.embed_url or (("http://127.0.0.1:%d" % args.port) if args.port else "a free port chosen at run time"),
            "rows_before": rows_before, "rows_after_planned": rows_before, "chunks": counts["chunks"],
            "facts": counts["facts"], "current_dims": counts["dims"], "vector_size": DIM,
            "batch_size": args.batch_size, "batches": (rows_before + args.batch_size - 1) // args.batch_size if args.batch_size > 0 else 0,
            "schema": "chunks(id, text, embedding, dim) from scripts/memory_service.py",
            "keeps_old_and_new": "old in backup memory.db and backup folder old-vectors.jsonl; new in backup folder new-vectors.jsonl then one transaction",
            "writes": "none in plan-only",
        }
        print("plan: re-embed %d chunk rows, vector size %d, batch %d, db=%s" % (rows_before, DIM, args.batch_size, db_path))
        emit(plan)
        return 0

    # A real run: backup must exist and open, or refuse before any read/write of the live DB.
    bk = check_backup(backup_path)
    if bk["chunks"] != rows_before:
        raise RuntimeError(f"refused: backup has {bk['chunks']} chunks but live db has {rows_before}; backup is not from this database")
    live_ids = [r["id"] for r in rows]
    if bk.get("chunk_ids") != live_ids:
        raise RuntimeError("refused: backup chunk set differs from the live database; backup is not from this database")
    # Pass 62 backup gate: compare every row's text hash and vector size, not only the id set.
    import hashlib
    live_meta = {}
    for r in rows:
        size = None
        if r["embedding"] is not None and r["embedding"] != "":
            try:
                v = json.loads(r["embedding"])
                size = len(v) if isinstance(v, list) else None
            except Exception:
                size = None
        live_meta[r["id"]] = {"text_sha256": hashlib.sha256(r["text"].encode("utf-8")).hexdigest(),
                               "vector_size": size}
    for old_m in bk.get("rows") or []:
        cid = old_m["id"]
        new_m = live_meta.get(cid)
        if new_m is None:
            raise RuntimeError(f"refused: backup chunk id {cid} is missing from the live database; backup is not from this database")
        if new_m["text_sha256"] != old_m["text_sha256"]:
            raise RuntimeError(f"refused: backup chunk id {cid} has different text (text hash changed); backup is not from this database")
        if new_m["vector_size"] != old_m["vector_size"]:
            raise RuntimeError(
                f"refused: backup chunk id {cid} has a different vector size (backup {old_m['vector_size']}, live {new_m['vector_size']}); backup is not from this database")
    if args.batch_size < 1:
        raise RuntimeError("batch size must be 1 or more")
    snap_dir = Path(backup_path).parent
    old_vectors_path = snap_dir / "old-vectors.jsonl"
    new_vectors_path = snap_dir / "new-vectors.jsonl"

    old_records = []
    for r in rows:
        try:
            old_vec = json.loads(r["embedding"]) if r["embedding"] else None
        except Exception:
            old_vec = None
        old_records.append({"chunk_id": r["id"], "dim": r["dim"],
                            "vector_size": len(old_vec) if isinstance(old_vec, list) else None,
                            "embedding": old_vec})
    write_jsonl_atomic(old_vectors_path, old_records)

    proc = None
    logf = None
    try:
        if args.embed_url:
            embed_url = args.embed_url
            if not embed_url.startswith("http"):
                embed_url = "http://" + embed_url
        else:
            # Default is a free port, so a running memory service embed child on 8085 is not disturbed.
            port = int(args.port) if args.port else free_port()
            proc, logf, alias = start_llama_server(root, model_path, port, snap_dir / "llama-embed.log")
            embed_url = f"http://127.0.0.1:{port}"
        new_records = []
        new_vectors = []
        done = 0
        batch_no = 0
        t0 = time.time()
        for start in range(0, rows_before, args.batch_size):
            batch = rows[start:start + args.batch_size]
            batch_no += 1
            texts = [r["text"] for r in batch]
            try:
                vecs = http_embed_batch(embed_url, alias, texts, timeout=float(args.timeout))
            except Exception as e:
                raise RuntimeError(f"batch {batch_no} (chunk ids {[r['id'] for r in batch]}): {e}")
            for r, vec in zip(batch, vecs):
                new_records.append({"chunk_id": r["id"], "dim": DIM, "vector_size": len(vec), "embedding": vec})
                new_vectors.append((r["id"], vec))
            done += len(batch)
            el = round(time.time() - t0, 1)
            print(f"progress: {done}/{rows_before} rows embedded (batch {batch_no}, {len(batch)} rows, vector size {DIM}, {el}s)", flush=True)
        write_jsonl_atomic(new_vectors_path, new_records)
        # One transaction: every row or none.
        conn = sqlite3.connect(str(db_path), timeout=30, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            for cid, vec in new_vectors:
                cur = conn.execute("UPDATE chunks SET embedding=?, dim=? WHERE id=?",
                                   (json.dumps(vec), DIM, cid))
                if cur.rowcount != 1:
                    raise RuntimeError(f"chunk id {cid}: update touched {cur.rowcount} rows")
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()
        after = read_counts(db_path)
        rows_after = after["chunks"]
        if rows_after != rows_before or after["dims"] != [DIM]:
            emit({"ok": False, "committed": True,
                  "error": f"post-check failed after the transaction committed: rows {rows_before}->{rows_after}, dims {after['dims']}"})
            return 1
        result = {
            "ok": True, "rows": rows_after, "rows_before": rows_before, "rows_after": rows_after,
            "dim": DIM, "vector_size": DIM, "batches": batch_no, "batch_size": args.batch_size,
            "model": str(model_path), "embed_url": embed_url, "alias": alias,
            "db": str(db_path), "backup": str(backup_path), "backup_sha256": bk["sha256"],
            "old_vectors": str(old_vectors_path), "new_vectors": str(new_vectors_path),
            "elapsed_s": round(time.time() - t0, 2),
            "note": "old vectors kept in backup memory.db and old-vectors.jsonl; new vectors written in one transaction",
        }
        emit(result)
        return 0
    finally:
        stop_llama_server(proc, logf)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Re-embed all memory chunks with the active embedder (pass 58).")
    ap.add_argument("--db", default="memory/memory.db", help="memory database path (default: memory/memory.db)")
    ap.add_argument("--backup", default=None, help="backup path from the switch; required for a real run")
    ap.add_argument("--model", default=None, help="embedder GGUF path (default: config/memory.json models.embed.path)")
    ap.add_argument("--embed-url", default=None, help="use an already running embedder at this URL (skip own llama-server)")
    ap.add_argument("--port", type=int, default=None, help="port for the embedder started by this script (default: a free port)")
    ap.add_argument("--batch-size", type=int, default=8, help="rows per embedding batch (default 8)")
    ap.add_argument("--timeout", type=float, default=180.0, help="HTTP timeout per batch in seconds")
    ap.add_argument("--root", default=str(ROOT), help="install root")
    ap.add_argument("--plan-only", action="store_true", help="count rows, print the plan, touch nothing")
    ap.add_argument("--check", action="store_true", help="print a small check JSON (stdlib only), touch nothing")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if args.check:
        print(json.dumps({"ok": True, "check": True, "script": "reembed_memory.py",
                          "imports": "stdlib only", "python": sys.version.split()[0],
                          "touches": "nothing"}))
        return 0
    try:
        return run_reembed(args, root)
    except Exception as e:
        emit({"ok": False, "error": str(e)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
