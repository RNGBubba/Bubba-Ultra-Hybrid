#!/usr/bin/env python3
r"""Bubba graph service (Phase 7) on 127.0.0.1:8088.

A light knowledge graph with notes (nodes) and typed links (edges), plus
Graph RAG search that follows the links. It adds NO model weights: one Python
HTTP process with one SQLite database in the graph folder set in config/paths.json and config/graph.json.

Tools (the cloud API vendor function schemas at GET /tools):
  POST /tools/graph_add_note  {"title": "...", "text": "...", "tags": ["..."]}
  POST /tools/graph_add_link  {"source": "id or title", "target": "id or title", "relation": "..."}
  POST /tools/graph_search    {"query": "...", "hops": 2, "k": 3}
  POST /tools/graph_get       {"entity": "id or title", "hops": 2}
  POST /tools/graph_update_note {"id": "note id", "title"?, "text"?, "tags"?}
  POST /tools/graph_update_link {"id": 1, "relation"?, "source"?, "target"?}
  POST /tools/graph_delete_note {"id": "note id"}
  POST /tools/graph_delete_link {"id": 1}
Aliases: /graph/add_note, /graph/add_link, /graph/search, /graph/get,
and /add_note, /add_link, /search, /lookup.
Admin: GET /health, GET /tools, GET /stats, GET /, POST /admin/shutdown.

Graph RAG:
  1. Lexical seed search over note titles, tags and text (no model, no GPU).
  2. Walk the links from the best seed notes up to N hops (default 2).
  3. Return the reached notes, the readable linked paths and a context block.

Writes are serialized with a lock. Each link row is unique by (source, target,
relation). Link traversal works in both directions; reverse steps are shown
with a left arrow so the directed edge stays clear.

Run: python -B scripts/graph_service.py [--config PATH] [--port N]
         [--data-dir PATH] [--database PATH] [--log-file PATH]
"""
import argparse
import atexit
import json
import re
import sqlite3
import sys
import threading
import time
import traceback
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = bp.ROOT
DEFAULT_CONFIG = bp.CONFIG / "graph.json"
DEFAULT_TOOLS = ["graph_add_note", "graph_add_link", "graph_search", "graph_get",
                 "graph_update_note", "graph_update_link", "graph_delete_note", "graph_delete_link"]

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "graph_add_note",
            "description": (
                "Add a note (node) to the knowledge graph with a unique title and text. "
                "Returns the note id. Use graph_add_link to join notes."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short unique note title."},
                    "text": {"type": "string", "description": "The note text or fact."},
                    "tags": {
                        "type": "string",
                        "description": "Optional comma-separated tags for the note.",
                    },
                },
                "required": ["title", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_add_link",
            "description": (
                "Add a typed link (edge) between two notes in the knowledge graph. "
                "Use the note id or exact title for source and target."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Source note id or title."},
                    "target": {"type": "string", "description": "Target note id or title."},
                    "relation": {"type": "string", "description": "Short link word, for example keeps or stored_in."},
                },
                "required": ["source", "target", "relation"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_search",
            "description": (
                "Search the knowledge graph and follow its links (Graph RAG). Give a question or "
                "words. Returns matching notes, reached notes and the linked paths with note text. "
                "Use the returned path in your answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The question or words to search for."},
                    "hops": {
                        "type": "integer",
                        "description": "How many links to follow from the best notes (default 2, max 3).",
                    },
                    "k": {
                        "type": "integer",
                        "description": "How many matching notes to start from (default 3, max 5).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_get",
            "description": (
                "Look up one note by id or title and show the notes connected to it up to N links "
                "away, with the linked paths."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {"type": "string", "description": "Note id or title to look up."},
                    "hops": {
                        "type": "integer",
                        "description": "How many links to follow (default 2, max 3).",
                    },
                },
                "required": ["entity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_update_note",
            "description": "Edit an existing note by its id. Change the title, text or tags. Returns the updated note.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "The note id to edit."},
                    "title": {"type": "string", "description": "New note title (optional)."},
                    "text": {"type": "string", "description": "New note text (optional)."},
                    "tags": {"type": "string", "description": "Optional comma-separated tags."},
                },
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_update_link",
            "description": "Edit an existing link by its id. Change the relation word, source or target.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "The link id to edit."},
                    "relation": {"type": "string", "description": "New relation word (optional)."},
                    "source": {"type": "string", "description": "New source note id or title (optional)."},
                    "target": {"type": "string", "description": "New target note id or title (optional)."},
                },
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_delete_note",
            "description": "Delete a note by its id, with all links that touch it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "The note id to delete."},
                },
                "required": ["id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_delete_link",
            "description": "Delete one link by its id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "The link id to delete."},
                },
                "required": ["id"],
            },
        },
    },
]

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by", "can",
    "could", "did", "do", "does", "for", "from", "had", "has", "have", "he", "her",
    "here", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "me",
    "my", "no", "not", "of", "on", "or", "our", "she", "should", "so", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those", "to", "us",
    "was", "we", "were", "what", "when", "where", "which", "who", "whom", "why",
    "will", "with", "would", "you", "your",
}


def now_str():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def iso_now():
    return datetime.now().isoformat(timespec="seconds")


def clip(s, n=600):
    s = str(s or "").replace("\r", " ").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 3] + "..."


class NoteNotFound(Exception):
    pass


def tokenize(text):
    return re.findall(r"[a-z0-9]+", str(text or "").lower())


def query_tokens(text):
    return [t for t in tokenize(text) if t not in STOP_WORDS and len(t) > 1]


def norm_tags(raw):
    if raw is None:
        return []
    if isinstance(raw, str):
        items = re.split(r"[,;]", raw)
    elif isinstance(raw, (list, tuple)):
        items = raw
    else:
        items = [raw]
    out = []
    seen = set()
    for item in items:
        t = str(item or "").strip().lower()
        t = re.sub(r"\s+", " ", t)[:40]
        if t and t not in seen:
            seen.add(t)
            out.append(t)
        if len(out) >= 20:
            break
    return out


class GraphStore:
    def __init__(self, config_path, host=None, port=None, data_dir=None, database=None, log_file=None):
        self.config_path = Path(config_path)
        self.cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.svc = dict(self.cfg.get("service") or {})
        if not self.svc:
            raise SystemExit("graph.json must hold a 'service' object")
        if host:
            self.svc["host"] = host
        if port is not None:
            self.svc["port"] = int(port)
        if data_dir:
            self.svc["data_dir"] = str(data_dir)
        if database:
            self.svc["database"] = str(database)
        self.host = str(self.svc.get("host", "127.0.0.1"))
        if self.host != "127.0.0.1":
            raise SystemExit("graph service must bind to 127.0.0.1 only")
        self.port = int(self.svc["port"])
        self.root, self.dirs, self.raw_paths = bp.load_paths()
        self.data_dir = bp.resolve_value(self.svc["data_dir"], self.root)
        bp.validate_inside(self.data_dir, self.root, "graph data_dir")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.database = bp.resolve_value(self.svc["database"], self.root)
        bp.validate_inside(self.database, self.root, "graph database")
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.max_notes = int(self.svc.get("max_notes", 2000))
        self.max_links = int(self.svc.get("max_links", 8000))
        self.max_title = int(self.svc.get("max_title_chars", 200))
        self.max_text = int(self.svc.get("max_text_chars", 8000))
        self.default_hops = int(self.svc.get("default_hops", 2))
        self.max_hops = int(self.svc.get("max_hops", 3))
        self.max_paths = int(self.svc.get("max_paths", 40))
        self.max_search_seeds = int(self.svc.get("max_search_seeds", 5))
        self.request_timeout_s = float(self.svc.get("request_timeout_s", 30))
        if self.request_timeout_s <= 0:
            raise SystemExit(f"request_timeout_s must be positive, got {self.request_timeout_s}")
        if self.max_hops < 1 or self.default_hops < 1 or self.default_hops > self.max_hops:
            raise SystemExit("graph hops settings must satisfy 1 <= default_hops <= max_hops")
        self.tools = list(self.cfg.get("tools") or DEFAULT_TOOLS)
        self.log_path = Path(log_file) if log_file else bp.resolve_value(
            self.svc.get("log_file", "logs/phase7-graph-service.log"), self.root)
        if not self.log_path.is_absolute():
            self.log_path = bp.resolve_value(self.log_path, self.root)
        bp.validate_inside(self.log_path, self.root, "graph log_file")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.request_log = bp.resolve_value(
            self.svc.get("request_log", "logs/phase7-graph-requests.jsonl"), self.root)
        bp.validate_inside(self.request_log, self.root, "graph request_log")
        self.request_log.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._log_lock = threading.Lock()
        self.started = now_str()
        self.request_count = 0
        self.conn = sqlite3.connect(str(self.database), check_same_thread=False, timeout=30)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA foreign_keys=ON")
            self._ensure_schema()

    def _ensure_schema(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL UNIQUE COLLATE NOCASE,
                text TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '[]',
                created TEXT NOT NULL,
                updated TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                src TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                dst TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                relation TEXT NOT NULL,
                created TEXT NOT NULL,
                UNIQUE(src, dst, relation)
            );
            CREATE INDEX IF NOT EXISTS idx_links_src ON links(src);
            CREATE INDEX IF NOT EXISTS idx_links_dst ON links(dst);
            CREATE TABLE IF NOT EXISTS searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                kind TEXT NOT NULL,
                query TEXT NOT NULL,
                hops INTEGER,
                seed_ids TEXT,
                path_count INTEGER,
                elapsed_ms REAL
            );
            """
        )
        self.conn.commit()

    def close(self):
        with self.lock:
            try:
                self.conn.commit()
                self.conn.close()
            except Exception:
                pass

    def log(self, msg):
        line = f"{now_str()} {msg}"
        print(line, flush=True)
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def _session_log(self, entry):
        try:
            with self._log_lock:
                with open(self.request_log, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ---------- note / link helpers ----------
    def _note(self, row):
        if row is None:
            return None
        try:
            tags = json.loads(row["tags"] or "[]")
        except Exception:
            tags = []
        return {"id": row["id"], "title": row["title"], "text": row["text"],
                "tags": tags, "created": row["created"], "updated": row["updated"]}

    def _slug(self, title):
        base = re.sub(r"[^a-z0-9]+", "-", str(title or "").lower()).strip("-")[:48] or "note"
        cand = base
        n = 2
        while self.conn.execute("SELECT 1 FROM notes WHERE id=?", (cand,)).fetchone():
            cand = f"{base}-{n}"
            n += 1
        return cand

    def _find_note(self, ref):
        s = str(ref or "").strip()
        if not s:
            raise ValueError("note id or title is required")
        row = self.conn.execute("SELECT * FROM notes WHERE id=?", (s.lower(),)).fetchone()
        if row is None:
            row = self.conn.execute("SELECT * FROM notes WHERE title=? COLLATE NOCASE", (s,)).fetchone()
        if row is None:
            raise NoteNotFound(f"note {s!r} not found")
        return self._note(row)

    def _all_notes(self):
        rows = self.conn.execute("SELECT * FROM notes ORDER BY title COLLATE NOCASE").fetchall()
        return {r["id"]: self._note(r) for r in rows}

    def _adjacency(self):
        adj = {}
        rows = self.conn.execute("SELECT src, dst, relation FROM links ORDER BY id").fetchall()
        for r in rows:
            src, dst, rel = r["src"], r["dst"], r["relation"]
            adj.setdefault(src, []).append({"neighbor": dst, "relation": rel, "direction": "forward",
                                            "from": src, "to": dst})
            adj.setdefault(dst, []).append({"neighbor": src, "relation": rel, "direction": "reverse",
                                            "from": src, "to": dst})
        return adj

    def _walk(self, seed_ids, hops, notes, adj):
        """Breadth-first walk over links from seed notes. Returns (paths, note_hits)."""
        paths = []
        hits = {}
        for seed_id in seed_ids:
            seed = notes.get(seed_id)
            if not seed:
                continue
            hits.setdefault(seed_id, {"note": seed, "distance": 0, "seed_id": seed_id, "via_graph": False})
            if len(paths) >= self.max_paths:
                continue
            q = deque([(seed_id, [seed_id], [])])
            while q and len(paths) < self.max_paths:
                cur, node_ids, edges = q.popleft()
                depth = len(edges)
                if depth >= hops:
                    continue
                for step in adj.get(cur, []):
                    nxt = step["neighbor"]
                    if nxt in node_ids or nxt not in notes:
                        continue
                    new_nodes = node_ids + [nxt]
                    new_edges = edges + [step]
                    new_depth = depth + 1
                    if new_depth > hops:
                        continue
                    display = notes[new_nodes[0]]["title"]
                    for i, e in enumerate(new_edges):
                        title_next = notes[new_nodes[i + 1]]["title"]
                        if e["direction"] == "forward":
                            display += f" -[{e['relation']}]-> {title_next}"
                        else:
                            display += f" <-[{e['relation']}]- {title_next}"
                    path = {
                        "seed_id": seed_id,
                        "seed_title": notes[seed_id]["title"],
                        "hops": new_depth,
                        "nodes": new_nodes,
                        "titles": [notes[x]["title"] for x in new_nodes],
                        "relations": [e["relation"] for e in new_edges],
                        "edges": new_edges,
                        "display": display,
                    }
                    paths.append(path)
                    prev = hits.get(nxt)
                    if prev is None or new_depth < prev["distance"]:
                        hits[nxt] = {"note": notes[nxt], "distance": new_depth, "seed_id": seed_id,
                                     "via_graph": new_depth > 0}
                    q.append((nxt, new_nodes, new_edges))
            # do not explode paths on dense graphs: max_paths cap above
        return paths, hits

    def _path_result(self, seeds, hops, paths, hits, notes, extra=None):
        ordered_hits = sorted(hits.values(), key=lambda h: (h["distance"], h["note"]["title"].lower()))
        out_notes = []
        for h in ordered_hits:
            n = dict(h["note"])
            n["distance"] = h["distance"]
            n["via_graph"] = h["via_graph"]
            n["seed_id"] = h["seed_id"]
            out_notes.append(n)
        best_path = None
        if paths:
            seed_rank = {s["id"]: i for i, s in enumerate(seeds)}
            best_path = sorted(paths, key=lambda p: (seed_rank.get(p["seed_id"], 99), -p["hops"],
                                                        p["display"].lower()))[0]
        context_lines = []
        for n in out_notes:
            context_lines.append(f"[{n['title']}] {n['text']}")
        if paths:
            if best_path:
                context_lines.append(f"Best path: {best_path['display']}")
            context_lines.append("Linked paths:")
            for p in paths:
                context_lines.append(f"- {p['display']}")
        res = {
            "ok": True,
            "hops": hops,
            "seeds": seeds,
            "notes": out_notes,
            "paths": paths,
            "best_path": best_path,
            "context": "\n".join(context_lines),
            "counts": {"seeds": len(seeds), "notes": len(out_notes), "paths": len(paths),
                       "total_notes": len(notes)},
        }
        if extra:
            res.update(extra)
        return res

    # ---------- operations ----------
    def add_note(self, req):
        with self.lock:
            title = str(req.get("title") or "").strip()
            if not title:
                raise ValueError("title is required")
            if len(title) > self.max_title:
                raise ValueError(f"title is too long (max {self.max_title} chars)")
            text = req.get("text")
            if isinstance(text, (dict, list)):
                text = json.dumps(text, ensure_ascii=False)
            text = str(text or "").strip()
            if not text:
                raise ValueError("text is required")
            if len(text) > self.max_text:
                raise ValueError(f"text is too long (max {self.max_text} chars)")
            exists = self.conn.execute("SELECT id FROM notes WHERE title=? COLLATE NOCASE", (title,)).fetchone()
            if exists:
                raise ValueError(f"note title already exists: {title!r} (id {exists['id']})")
            count = self.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            if count >= self.max_notes:
                raise ValueError(f"note limit reached ({self.max_notes})")
            note_id = str(req.get("id") or "").strip().lower()
            if note_id:
                if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", note_id):
                    raise ValueError("id must be a lowercase id (letters, numbers, . _ -), max 64 chars")
                if self.conn.execute("SELECT 1 FROM notes WHERE id=?", (note_id,)).fetchone():
                    raise ValueError(f"note id already exists: {note_id!r}")
            else:
                note_id = self._slug(title)
            tags = norm_tags(req.get("tags"))
            ts = iso_now()
            self.conn.execute(
                "INSERT INTO notes(id, title, text, tags, created, updated) VALUES(?,?,?,?,?,?)",
                (note_id, title, text, json.dumps(tags), ts, ts))
            self.conn.commit()
            self.log(f"add_note id={note_id} title={clip(title, 80)!r} chars={len(text)} tags={len(tags)}")
            return {"ok": True, "id": note_id, "title": title, "text": text, "tags": tags,
                    "created_at": ts, "updated_at": ts, "database": str(self.database),
                    "hint": "Use this id or the title with graph_add_link."}

    def add_link(self, req):
        with self.lock:
            source = req.get("source") or req.get("src") or req.get("from")
            target = req.get("target") or req.get("dst") or req.get("to")
            relation = str(req.get("relation") or req.get("rel") or "").strip()
            if not source or not target:
                raise ValueError("source and target are required")
            if not relation:
                raise ValueError("relation is required")
            relation = re.sub(r"\s+", "_", relation)[:64]
            src = self._find_note(source)
            dst = self._find_note(target)
            if src["id"] == dst["id"]:
                raise ValueError("a note cannot link to itself")
            if relation.startswith("_"):
                raise ValueError("relation must contain letters or numbers")
            row = self.conn.execute(
                "SELECT id, created FROM links WHERE src=? AND dst=? AND relation=?",
                (src["id"], dst["id"], relation)).fetchone()
            if row:
                created = False
                edge_id = row["id"]
                created_at = row["created"]
            else:
                count = self.conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
                if count >= self.max_links:
                    raise ValueError(f"link limit reached ({self.max_links})")
                ts = iso_now()
                cur = self.conn.execute(
                    "INSERT INTO links(src, dst, relation, created) VALUES(?,?,?,?)",
                    (src["id"], dst["id"], relation, ts))
                self.conn.commit()
                created = True
                edge_id = cur.lastrowid
                created_at = ts
                self.log(f"add_link {src['id']} -[{relation}]-> {dst['id']} created=True")
            return {"ok": True, "created": created, "edge": {
                "id": edge_id, "source": src["id"], "source_title": src["title"],
                "target": dst["id"], "target_title": dst["title"],
                "relation": relation, "display": f"{src['title']} -[{relation}]-> {dst['title']}",
                "created_at": created_at}}

    def update_note(self, req):
        with self.lock:
            note_id = str(req.get("id") or req.get("note_id") or "").strip().lower()
            if not note_id:
                raise ValueError("id is required (note id)")
            row = self.conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
            if row is None:
                raise NoteNotFound(f"note {note_id!r} not found")
            title = row["title"]
            text = row["text"]
            tags = json.loads(row["tags"] or "[]")
            if req.get("title") is not None:
                title = str(req.get("title") or "").strip()
                if not title:
                    raise ValueError("title must not be empty")
                if len(title) > self.max_title:
                    raise ValueError(f"title is too long (max {self.max_title} chars)")
                dup = self.conn.execute(
                    "SELECT id FROM notes WHERE title=? COLLATE NOCASE AND id<>?", (title, note_id)).fetchone()
                if dup:
                    raise ValueError(f"note title already exists: {title!r} (id {dup['id']})")
            if req.get("text") is not None:
                text = req.get("text")
                if isinstance(text, (dict, list)):
                    text = json.dumps(text, ensure_ascii=False)
                text = str(text or "").strip()
                if not text:
                    raise ValueError("text must not be empty")
                if len(text) > self.max_text:
                    raise ValueError(f"text is too long (max {self.max_text} chars)")
            if "tags" in req:
                tags = norm_tags(req.get("tags"))
            ts = iso_now()
            self.conn.execute(
                "UPDATE notes SET title=?, text=?, tags=?, updated=? WHERE id=?",
                (title, text, json.dumps(tags), ts, note_id))
            self.conn.commit()
            self.log(f"update_note id={note_id} title={clip(title, 80)!r} chars={len(text)}")
            return {"ok": True, "updated": True, "id": note_id, "title": title, "text": text,
                    "tags": tags, "updated_at": ts, "database": str(self.database)}

    def update_link(self, req):
        with self.lock:
            raw_id = req.get("id") if req.get("id") is not None else req.get("link_id")
            if raw_id is None:
                raise ValueError("id is required (link id)")
            try:
                link_id = int(raw_id)
            except Exception:
                raise ValueError("link id must be an integer")
            row = self.conn.execute("SELECT * FROM links WHERE id=?", (link_id,)).fetchone()
            if row is None:
                raise NoteNotFound(f"link {link_id} not found")
            src, dst, relation = row["src"], row["dst"], row["relation"]
            if req.get("source") is not None:
                src = self._find_note(req.get("source"))["id"]
            if req.get("target") is not None:
                dst = self._find_note(req.get("target"))["id"]
            if req.get("relation") is not None:
                relation = str(req.get("relation") or "").strip()
                if not relation:
                    raise ValueError("relation must not be empty")
                relation = re.sub(r"\s+", "_", relation)[:64]
                if relation.startswith("_"):
                    raise ValueError("relation must contain letters or numbers")
            if src == dst:
                raise ValueError("a note cannot link to itself")
            dup = self.conn.execute(
                "SELECT id FROM links WHERE src=? AND dst=? AND relation=? AND id<>?",
                (src, dst, relation, link_id)).fetchone()
            if dup:
                raise ValueError(f"the same link already exists (id {dup['id']})")
            self.conn.execute("UPDATE links SET src=?, dst=?, relation=? WHERE id=?",
                              (src, dst, relation, link_id))
            self.conn.commit()
            src_note, dst_note = self._find_note(src), self._find_note(dst)
            self.log(f"update_link id={link_id} {src} -[{relation}]-> {dst}")
            return {"ok": True, "updated": True, "edge": {
                "id": link_id, "source": src, "source_title": src_note["title"],
                "target": dst, "target_title": dst_note["title"], "relation": relation,
                "display": f"{src_note['title']} -[{relation}]-> {dst_note['title']}"}}

    def delete_note(self, req):
        with self.lock:
            note_id = str(req.get("id") or req.get("note_id") or "").strip().lower()
            if not note_id:
                raise ValueError("id is required (note id)")
            row = self.conn.execute("SELECT id, title FROM notes WHERE id=?", (note_id,)).fetchone()
            if row is None:
                raise NoteNotFound(f"note {note_id!r} not found")
            link_count = self.conn.execute(
                "SELECT COUNT(*) FROM links WHERE src=? OR dst=?", (note_id, note_id)).fetchone()[0]
            self.conn.execute("DELETE FROM links WHERE src=? OR dst=?", (note_id, note_id))
            self.conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
            self.conn.commit()
            self.log(f"delete_note id={note_id} links_removed={link_count}")
            return {"ok": True, "deleted": True, "id": note_id, "title": row["title"],
                    "links_removed": link_count}

    def delete_link(self, req):
        with self.lock:
            raw_id = req.get("id") if req.get("id") is not None else req.get("link_id")
            if raw_id is None:
                raise ValueError("id is required (link id)")
            try:
                link_id = int(raw_id)
            except Exception:
                raise ValueError("link id must be an integer")
            row = self.conn.execute("SELECT * FROM links WHERE id=?", (link_id,)).fetchone()
            if row is None:
                raise NoteNotFound(f"link {link_id} not found")
            self.conn.execute("DELETE FROM links WHERE id=?", (link_id,))
            self.conn.commit()
            self.log(f"delete_link id={link_id} {row['src']} -[{row['relation']}]-> {row['dst']}")
            return {"ok": True, "deleted": True, "id": link_id}

    def get_note(self, req):
        with self.lock:
            t0 = time.perf_counter()
            entity = str(req.get("entity") or req.get("id") or req.get("title") or req.get("note") or "").strip()
            if not entity:
                raise ValueError("entity (note id or title) is required")
            hops = self._hops(req.get("hops"))
            notes = self._all_notes()
            matches = []
            try:
                exact = self._find_note(entity)
                matches = [exact["id"]]
            except NoteNotFound:
                q = entity.lower()
                matches = [nid for nid, n in notes.items() if q in n["title"].lower() or n["title"].lower() in q]
                if not matches:
                    qt = query_tokens(entity)
                    if qt:
                        matches = [nid for nid, n in notes.items()
                                   if all(any(t.startswith(tok) or tok.startswith(t) for t in
                                              tokenize(n["title"] + " " + " ".join(n["tags"])))
                                          for tok in qt)]
            if not matches:
                raise NoteNotFound(f"no note matches {entity!r}")
            # deterministic: exact/title first, then title length
            matches = sorted(set(matches), key=lambda nid: (len(notes[nid]["title"]), notes[nid]["title"].lower()))
            seeds = [{"id": nid, "title": notes[nid]["title"], "text": notes[nid]["text"],
                      "tags": notes[nid]["tags"], "score": None} for nid in matches[:self.max_search_seeds]]
            adj = self._adjacency()
            paths, hits = self._walk([s["id"] for s in seeds], hops, notes, adj)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            self._record_search("get", entity, hops, [s["id"] for s in seeds], len(paths), elapsed_ms)
            self.log(f"get entity={clip(entity, 80)!r} seeds={len(seeds)} notes={len(hits)} paths={len(paths)} ms={elapsed_ms}")
            return self._path_result(seeds, hops, paths, hits, notes,
                                     extra={"entity": entity, "query": entity})

    def _hops(self, raw):
        if raw is None:
            hops = self.default_hops
        elif isinstance(raw, bool) or not isinstance(raw, int):
            raise ValueError("hops must be an integer")
        else:
            hops = raw
        if hops < 1:
            raise ValueError("hops must be at least 1")
        if hops > self.max_hops:
            hops = self.max_hops
        return hops

    def _score_notes(self, query, notes):
        qt = query_tokens(query)
        if not qt:
            return [], qt
        scored = []
        for nid, n in notes.items():
            title_t = tokenize(n["title"])
            tag_t = tokenize(" ".join(n["tags"]))
            text_t = tokenize(n["text"])
            score = 0
            matched = []
            for tok in qt:
                def has(tokens):
                    for t in tokens:
                        if t == tok:
                            return True
                        if len(tok) >= 4 and len(t) >= 4 and (t.startswith(tok) or tok.startswith(t)):
                            return True
                    return False
                hit = False
                if has(title_t):
                    score += 3
                    hit = True
                if has(tag_t):
                    score += 2
                    hit = True
                if has(text_t):
                    score += 1
                    hit = True
                if hit:
                    matched.append(tok)
            if score > 0:
                scored.append((score, len(matched), nid, matched))
        scored.sort(key=lambda x: (-x[0], -x[1], notes[x[2]]["title"].lower()))
        return scored, qt

    def search(self, req):
        with self.lock:
            t0 = time.perf_counter()
            query = str(req.get("query") or req.get("q") or "").strip()
            if not query:
                raise ValueError("query is required")
            if len(query) > self.max_text:
                raise ValueError(f"query is too long (max {self.max_text} chars)")
            hops = self._hops(req.get("hops"))
            raw_k = req.get("k")
            if raw_k is None:
                k = 3
            elif isinstance(raw_k, bool) or not isinstance(raw_k, int):
                raise ValueError("k must be an integer")
            else:
                k = raw_k
            k = max(1, min(k, self.max_search_seeds))
            notes = self._all_notes()
            scored, qt = self._score_notes(query, notes)
            if not scored:
                self._record_search("search", query, hops, [], 0, 0.0)
                self.log(f"search query={clip(query, 100)!r} tokens={qt} seeds=0 paths=0")
                return self._path_result([], hops, [], {}, notes,
                                         extra={"query": query, "tokens": qt,
                                                "message": "no note matched the query words"})
            top = scored[:k]
            seeds = []
            for score, matched_n, nid, matched in top:
                n = notes[nid]
                seeds.append({"id": nid, "title": n["title"], "text": n["text"], "tags": n["tags"],
                              "score": score, "matched_terms": matched})
            adj = self._adjacency()
            paths, hits = self._walk([s["id"] for s in seeds], hops, notes, adj)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            self._record_search("search", query, hops, [s["id"] for s in seeds], len(paths), elapsed_ms)
            self.log(f"search query={clip(query, 100)!r} tokens={qt} seeds={len(seeds)} "
                     f"notes={len(hits)} paths={len(paths)} ms={elapsed_ms}")
            return self._path_result(seeds, hops, paths, hits, notes,
                                     extra={"query": query, "tokens": qt, "k": k})

    def _record_search(self, kind, query, hops, seed_ids, path_count, elapsed_ms):
        try:
            self.conn.execute(
                "INSERT INTO searches(ts, kind, query, hops, seed_ids, path_count, elapsed_ms) VALUES(?,?,?,?,?,?,?)",
                (iso_now(), kind, str(query)[:500], hops, json.dumps(seed_ids), path_count, elapsed_ms))
            self.conn.commit()
        except Exception:
            pass

    def stats(self):
        with self.lock:
            notes_n = self.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            links_n = self.conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
            searches_n = self.conn.execute("SELECT COUNT(*) FROM searches").fetchone()[0]
            by_kind = {r["kind"]: r["n"] for r in self.conn.execute(
                "SELECT kind, COUNT(*) AS n FROM searches GROUP BY kind").fetchall()}
            db_bytes = 0
            for suffix in ("", "-wal", "-shm"):
                p = Path(str(self.database) + suffix)
                if p.exists():
                    db_bytes += p.stat().st_size
            return {
                "service": self.svc.get("name", "bubba-graph"),
                "version": "phase7",
                "host": self.host, "port": self.port,
                "data_dir": str(self.data_dir), "database": str(self.database),
                "database_bytes": db_bytes,
                "notes": notes_n, "links": links_n, "searches": searches_n,
                "searches_by_kind": by_kind,
                "limits": {"max_notes": self.max_notes, "max_links": self.max_links,
                           "max_title_chars": self.max_title, "max_text_chars": self.max_text,
                           "default_hops": self.default_hops, "max_hops": self.max_hops,
                           "max_paths": self.max_paths, "max_search_seeds": self.max_search_seeds},
                "tools": self.tools,
                "model_weights": "none",
                "hosted_on": "CPU/RAM only; no GPU or llama-server child",
                "ram_limit_gb": self.svc.get("ram_limit_gb", 19.2),
                "request_count": self.request_count,
                "started": self.started,
            }


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        server_version = "BubbaGraph/1.0"
        timeout = store.request_timeout_s

        def setup(self):
            # Fix pass 12: whole-request deadline (headers plus body).
            super().setup()
            self._request_deadline = time.monotonic() + float(self.timeout or 30)
            # Fix pass 13: header reads share the same request deadline.
            sg.install_deadline_reader(self)

        def log_message(self, fmt, *args):
            return

        def _send(self, status, obj, action=None):
            if hasattr(self, "_t0"):
                self._elapsed_ms = round((time.perf_counter() - self._t0) * 1000, 2)
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            # Fix pass 10: tell a client with an unread body that the connection closes.
            # Fix pass 11: a 400 for an incomplete chunked body also closes.
            close_reply = self.command == "POST" and (
                status in (403, 413, 415)
                or (status == 400 and getattr(self, "_body_incomplete", False)))
            if close_reply:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(raw)
            store._session_log({
                "ts": iso_now(), "method": self.command, "path": self.path,
                "action": action, "status": status,
                "elapsed_ms": getattr(self, "_elapsed_ms", None),
                "ok": bool(obj.get("ok", status == 200)) if isinstance(obj, dict) else None,
            })
            if self.command == "POST" and (
                    status in (403, 413, 415)
                    or (status == 400 and getattr(self, "_body_incomplete", False))):
                sg.close_after_reply(self)

        def _host_ok(self):
            return sg.host_allowed(self.headers.get("Host"), store.port)

        def _body(self):
            return sg.read_json_object(self)

        def do_GET(self):
            t0 = self._t0 = time.perf_counter()
            try:
                if not self._host_ok():
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"}, action="blocked")
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), store.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    self._send(403, {"ok": False, "error": "cross-origin GET blocked; only the local website (8089) may call this service"}, action="blocked")
                    return
                path = self.path.split("?", 1)[0]
                store.request_count += 1
                if path == "/health":
                    st = store.stats()
                    self._send(200, {"status": "ok", "service": st["service"], "port": st["port"],
                                     "data_dir": st["data_dir"], "database": st["database"],
                                     "notes": st["notes"], "links": st["links"],
                                     "model_weights": "none"}, action="health")
                elif path in ("/tools", "/v1/tools"):
                    self._send(200, {"tools": TOOL_SCHEMAS}, action="tools")
                elif path in ("/stats", "/graph/stats"):
                    self._send(200, store.stats(), action="stats")
                elif path in ("/", "/docs"):
                    self._send(200, {
                        "service": store.svc.get("name", "bubba-graph"), "port": store.port,
                        "data_dir": str(store.data_dir), "database": str(store.database),
                        "endpoints": ["/health", "/tools", "/stats", "/tools/graph_add_note",
                                      "/tools/graph_add_link", "/tools/graph_search",
                                      "/tools/graph_get", "/tools/graph_update_note",
                                      "/tools/graph_update_link", "/tools/graph_delete_note",
                                      "/tools/graph_delete_link", "/admin/shutdown"],
                    }, action="index")
                else:
                    self._send(404, {"ok": False, "error": "not found"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            finally:
                self._elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        def do_POST(self):
            t0 = self._t0 = time.perf_counter()
            path = self.path.split("?", 1)[0]
            action = None
            try:
                if not self._host_ok():
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"}, action="blocked")
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), store.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": "cross-origin POST blocked; only the local website (8089) may call this service"}, action="blocked")
                    return
                if not sg.content_type_is_json(self.headers.get("Content-Type")):
                    sg.drain_body(self)
                    self._send(415, {"ok": False, "error": "POST requests must use Content-Type: application/json"}, action="blocked")
                    return
                body = self._body()
                store.request_count += 1
                if path in ("/tools/graph_add_note", "/graph/add_note", "/add_note"):
                    action = "graph_add_note"
                    res = store.add_note(body)
                elif path in ("/tools/graph_add_link", "/graph/add_link", "/graph/link", "/add_link"):
                    action = "graph_add_link"
                    res = store.add_link(body)
                elif path in ("/tools/graph_search", "/graph/search", "/search"):
                    action = "graph_search"
                    res = store.search(body)
                elif path in ("/tools/graph_get", "/graph/get", "/graph/lookup", "/lookup"):
                    action = "graph_get"
                    res = store.get_note(body)
                elif path in ("/tools/graph_update_note", "/graph/update_note", "/update_note"):
                    action = "graph_update_note"
                    res = store.update_note(body)
                elif path in ("/tools/graph_update_link", "/graph/update_link", "/update_link"):
                    action = "graph_update_link"
                    res = store.update_link(body)
                elif path in ("/tools/graph_delete_note", "/graph/delete_note", "/delete_note"):
                    action = "graph_delete_note"
                    res = store.delete_note(body)
                elif path in ("/tools/graph_delete_link", "/graph/delete_link", "/delete_link"):
                    action = "graph_delete_link"
                    res = store.delete_link(body)
                elif path == "/admin/shutdown":
                    res = {"ok": True, "shutting_down": True}
                    self._send(200, res, action="shutdown")
                    threading.Thread(target=self._do_shutdown, daemon=True).start()
                    return
                else:
                    self._send(404, {"ok": False, "error": "not found"})
                    return
                self._send(200 if res.get("ok") is True else 400, res, action=action)
            except sg.BodyTooLarge as e:
                sg.drain_body(self)
                self._send(413, {"ok": False, "error": str(e)}, action=action)
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)}, action=action)
            except NoteNotFound as e:
                self._send(404, {"ok": False, "error": str(e)}, action=action)
            except Exception as e:
                store.log(f"request error {path}: {type(e).__name__}: {e}\n{traceback.format_exc()}")
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"}, action=action)
            finally:
                self._elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        def _do_shutdown(self):
            time.sleep(0.1)
            try:
                self.server.shutdown()
            except Exception:
                pass

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Bubba graph service on 127.0.0.1:8088")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--database", default=None)
    ap.add_argument("--log-file", default=None)
    args = ap.parse_args()
    store = GraphStore(args.config, host=args.host, port=args.port, data_dir=args.data_dir,
                       database=args.database, log_file=args.log_file)
    atexit.register(lambda: store.log("Bubba graph service process exit"))
    sg.require_port_free(store.port, "graph service", store.host)
    server = sg.LocalHTTPServer((store.host, store.port), make_handler(store))
    server.daemon_threads = True
    store.log(f"Bubba graph service listening on http://{store.host}:{store.port} database={store.database}")
    print(json.dumps({"service": store.svc.get("name", "bubba-graph"), "host": store.host,
                      "port": store.port, "data_dir": str(store.data_dir),
                      "database": str(store.database), "tools": store.tools,
                      "model_weights": "none"}, ensure_ascii=False), flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        store.log("Bubba graph service stopped")
        store.close()


if __name__ == "__main__":
    main()
