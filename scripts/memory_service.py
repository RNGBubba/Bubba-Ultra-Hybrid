#!/usr/bin/env python3
"""Bubba memory service (Phase 5) on the memory port from service_guard.PORTS.

Six linked tiers + unified graph + Graph RAG, all stored in the memory database set by config/paths.json and config/memory.json:
  1. raw       - verbatim saved text, source, session, time
  2. episodes  - save/search events linked to raw records
  3. facts     - atomic plain facts linked to raw/episode
  4. chunks    - text chunks with embeddings from Bubba Embed 0.6B
  5. entities  - entity nodes (names, kinds, mentions)
  6. summaries - per-session rollups linked to facts

The two memory models are llama.cpp llama-server processes started on demand on
the embed and rerank ports from service_guard.PORTS (embedding, /v1/embeddings;
reranker, /v1/rerank):
  - GPU when the card has at least gpu_min_free_mib free (e.g. Mode A + room).
  - CPU/RAM when VRAM is tight (Mode B/C/D): both models when RAM allows, one at
    a time when RAM is tight (Mode B); beside Mode C (ephemeral_modes) the pair is
    unloaded after each request so it is never kept resident there.
A monitor thread unloads GPU memory models when llama-swap switches to a tight mode
or when idle for idle_unload_seconds.

Tools (the cloud API vendor function schemas at GET /tools):
  POST /tools/memory_save   {"text": "...", "facts": [...], "session": "...", "source": "...",
                             "triples": [["subject","relation","object"],...], "entities": [...]}
  POST /tools/memory_search {"query": "...", "k": 5, "session": "..."}
  POST /tools/memory_get    {"fact_id": 1}
  POST /tools/memory_update {"fact_id": 1, "text": "new fact text"}
  POST /tools/memory_delete {"fact_id": 1}
  POST /tools/graph_lookup  {"entity": "green tea", "hops": 2}
Admin: GET /health, GET /stats, POST /admin/unload, POST /admin/shutdown.
Aliases: /memory/save, /memory/search, /memory/get, /graph/lookup, /save, /search.
"""
import argparse
import atexit
import csv
import heapq
import json
import math
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p  # noqa: E402
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import token_counter as tc_usage  # noqa: E402
import process_time as tc  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
DEFAULT_CONFIG = bp.CONFIG / "memory.json"
SERVER_BIN = p.SERVER_BIN
REQUESTS_LOG = LOGS / "phase5-memory-requests.jsonl"

TIERS = [
    ("raw", "Tier 1 raw: verbatim saved text, source, session, timestamp."),
    ("episodes", "Tier 2 episodes: save and search events linked to raw records."),
    ("facts", "Tier 3 facts: atomic plain facts linked to raw text and episodes."),
    ("chunks", "Tier 4 chunks: text chunks with Bubba Embed 0.6B vectors for similarity search."),
    ("entities", "Tier 5 entities: names and aliases linked to facts, chunks, summaries and graph edges."),
    ("summaries", "Tier 6 summaries: per-session rollups linked to the facts they summarise."),
]

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "memory_save",
            "description": "Save a fact or note to Bubba long-term memory (six linked tiers).",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The exact fact or note to remember."},
                    "facts": {"type": "array", "items": {"type": "string"},
                              "description": "Optional list of short atomic facts. If omitted, the text is used."},
                    "session": {"type": "string", "description": "Optional session label."},
                    "source": {"type": "string", "description": "Optional source label."},
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_search",
            "description": "Search Bubba long-term memory: vector search, rerank, and one-hop graph expansion. Use this before answering questions about stored facts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for."},
                    "k": {"type": "integer", "description": "How many results to return (default 5)."},
                    "session": {"type": "string", "description": "Optional session label for the search log."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_get",
            "description": "Read one saved fact by its id, with source, entities and graph links.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fact_id": {"type": "integer", "description": "The fact id returned by memory_save or memory_search."},
                },
                "required": ["fact_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_update",
            "description": "Edit one saved fact by its id. Re-embeds the fact so search finds the new text. Use memory_get or memory_search first to find the fact id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fact_id": {"type": "integer", "description": "The fact id to edit."},
                    "text": {"type": "string", "description": "The corrected fact text."},
                },
                "required": ["fact_id", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_delete",
            "description": "Delete one saved fact by its id, with its chunks and graph links. Use memory_get or memory_search first to find the fact id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fact_id": {"type": "integer", "description": "The fact id to delete."},
                },
                "required": ["fact_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "graph_lookup",
            "description": "Look up an entity in the unified memory graph and return linked paths up to N hops.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {"type": "string", "description": "Entity name to look up."},
                    "hops": {"type": "integer", "description": "How many graph hops (default 2)."},
                },
                "required": ["entity"],
            },
        },
    },
]

STOP_ENTITIES = {
    "the", "this", "that", "these", "those", "a", "an", "in", "on", "at", "for", "and", "or",
    "to", "of", "is", "are", "was", "were", "it", "its", "be", "by", "as", "with", "from",
    "when", "what", "where", "who", "why", "how", "use", "you", "your", "i", "we", "they",
    "a", "if", "then", "than", "so", "not", "no", "yes", "do", "does", "did", "can", "will",
    "keep", "remember", "save", "note", "fact", "facts",
}


def now_str():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def iso_now():
    return datetime.now().isoformat(timespec="seconds")


def cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = math.fsum(x * y for x, y in zip(a, b))
    na = math.sqrt(math.fsum(x * x for x in a))
    nb = math.sqrt(math.fsum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def extract_entities(text):
    """Small deterministic entity heuristic: capitalised phrases and quoted terms."""
    found = []
    for m in re.finditer(r'"([^"]{2,60})"|\u201c([^\u201d]{2,60})\u201d', text or ""):
        val = (m.group(1) or m.group(2) or "").strip()
        if val and val.lower() not in STOP_ENTITIES:
            found.append(val)
    for m in re.finditer(r"\b(?:[A-Z][A-Za-z0-9_.-]+(?:\s+[A-Z][A-Za-z0-9_.-]+)*)", text or ""):
        val = m.group(0).strip()
        if val.lower() in STOP_ENTITIES:
            continue
        if len(val) <= 1:
            continue
        found.append(val)
    # Preserve order, dedupe case-insensitively.
    out, seen = [], set()
    for v in found:
        k = v.lower()
        if k not in seen:
            seen.add(k)
            out.append(v)
    return out[:20]


MAX_FACT_CHARS = 2000
MAX_FACTS = 50


def split_facts(text):
    """Split text into facts; long parts are cut at word boundaries under the fact cap.

    Raises ValueError when the text splits into more than MAX_FACTS parts. Facts
    are never dropped silently.
    """
    t = (text or "").strip()
    if not t:
        return []
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", t) if s.strip()]
    if not parts:
        parts = [t]
    out = []
    for part in parts:
        while len(part) > MAX_FACT_CHARS:
            cut = part.rfind(" ", 0, MAX_FACT_CHARS + 1)
            if cut < MAX_FACT_CHARS // 2:
                cut = MAX_FACT_CHARS
            piece = part[:cut].strip()
            if piece:
                out.append(piece)
            part = part[cut:].strip()
        if part:
            out.append(part)
    if len(out) > MAX_FACTS:
        raise ValueError(f"text splits into more than {MAX_FACTS} facts; send a shorter text or an explicit facts list")
    return out


def clean_tags(tags):
    """Validate and clean a tags value; None means no tags. Shared by save and update."""
    if tags is None:
        return []
    if not isinstance(tags, list):
        raise ValueError("tags must be a list of strings")
    if len(tags) > 50:
        raise ValueError("tags is too long (max 50 items)")
    clean_tags_out = []
    for i, tag in enumerate(tags):
        if not isinstance(tag, str) or not tag.strip():
            raise ValueError(f"tags[{i}] must be a non-empty string")
        if len(tag.strip()) > 200:
            raise ValueError(f"tags[{i}] is too long (max 200 chars)")
        clean_tags_out.append(tag.strip())
    return clean_tags_out


def clip_text(s, n=600):
    s = str(s or "").replace("\r", " ").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 3] + "..."


def bounded_int(req, key, default, lo=1, hi=50):
    """Read an integer request value and clamp it to lo-hi; reject a wrong type."""
    raw = req.get(key)
    if raw is None or raw == "":
        raw = default
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"{key} must be an integer between {lo} and {hi}")
    return max(lo, min(hi, int(raw)))


def apply_port_base(svc, models):
    """Move this service and its child model ports when BUBBA_PORT_BASE is set."""
    if not sg.PORT_BASE_ACTIVE:
        return svc, models
    svc["port"] = sg.SERVICE_PORTS["memory"]
    for key, pkey in (("embed", "memory_embed"), ("rerank", "memory_rerank")):
        if isinstance(models.get(key), dict):
            models[key]["port"] = sg.PORTS[pkey]
    return svc, models


class MemoryManager:
    def __init__(self, config_path, service_log=None, host=None, port=None):
        self.config_path = Path(config_path)
        self.cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.svc = dict(self.cfg["service"])
        self.models = self.cfg["models"]
        # Pass 142v: BUBBA_PORT_BASE shifts this service and its child model ports.
        apply_port_base(self.svc, self.models)
        if host is not None:
            self.svc["host"] = host
        if port is not None:
            self.svc["port"] = int(port)
        self.root, self.dirs, self.raw_paths = bp.load_paths()
        self.host = str(self.svc.get("host", "127.0.0.1"))
        if self.host != "127.0.0.1":
            raise SystemExit(f"memory service must bind to 127.0.0.1 only, got {self.host!r}")
        self.port = int(self.svc["port"])
        self.db_path = bp.resolve_value(self.svc["database"], self.root)
        self.data_dir = bp.resolve_value(self.svc["data_dir"], self.root)
        bp.validate_inside(self.db_path, self.root, "memory database")
        bp.validate_inside(self.data_dir, self.root, "memory data_dir")
        for key, m in self.models.items():
            m["path"] = str(bp.resolve_value(m.get("path", ""), self.root))
            bp.validate_inside(m["path"], self.root, f"memory model {key} path")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._log_lock = threading.Lock()
        self.procs = {}
        self.load_history = []
        self.last_used = 0.0
        # Fix pass 7: read log paths from the config so test services keep their
        # logs in the test folder and never append to the live memory logs.
        if service_log:
            self.service_log_path = Path(service_log)
        elif self.svc.get("log_file"):
            self.service_log_path = bp.resolve_value(self.svc["log_file"], self.root)
        else:
            self.service_log_path = bp.LOGS / "phase5-memory-service.log"
        if not self.service_log_path.is_absolute():
            self.service_log_path = bp.resolve_value(self.service_log_path, self.root)
        bp.validate_inside(self.service_log_path, self.root, "memory service log")
        self.service_log_path.parent.mkdir(parents=True, exist_ok=True)
        self.request_log_path = bp.resolve_value(
            self.svc.get("request_log") or "logs/phase5-memory-requests.jsonl", self.root)
        bp.validate_inside(self.request_log_path, self.root, "memory request log")
        self.request_log_path.parent.mkdir(parents=True, exist_ok=True)
        self.children_file = bp.LOGS / "memory-children.json"
        bp.validate_inside(self.children_file, self.root, "memory children state file")
        self.children_file.parent.mkdir(parents=True, exist_ok=True)
        self._stop_event = threading.Event()
        # Pass 105: memory, embedding and reranker calls report to the one token counter.
        self.usage_counter = tc_usage.TokenCounter(bp.ROOT / "website" / "data" / "usage")
        self._init_db()
        self._cleanup_stale_children()
        self.monitor = threading.Thread(target=self._monitor_loop, name="memory-monitor", daemon=True)
        self.monitor.start()

    # ---------- logging ----------
    def log(self, msg):
        line = f"{now_str()} {msg}"
        print(line, flush=True)
        try:
            with open(self.service_log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    # ---------- database ----------
    def connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    @contextmanager
    def db(self):
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self.db() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tier_info (tier TEXT PRIMARY KEY, description TEXT);
                CREATE TABLE IF NOT EXISTS raw (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session TEXT, source TEXT,
                    text TEXT, sha256 TEXT);
                CREATE TABLE IF NOT EXISTS episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session TEXT, kind TEXT,
                    raw_id INTEGER, note TEXT);
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session TEXT, raw_id INTEGER,
                    episode_id INTEGER, text TEXT, tags TEXT);
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, raw_id INTEGER, fact_id INTEGER,
                    text TEXT, token_count INTEGER, embedding TEXT, dim INTEGER);
                CREATE TABLE IF NOT EXISTS entities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE,
                    kind TEXT, mentions INTEGER DEFAULT 1);
                CREATE TABLE IF NOT EXISTS summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session TEXT, text TEXT,
                    fact_ids TEXT, episode_id INTEGER);
                CREATE TABLE IF NOT EXISTS graph_nodes (
                    key TEXT PRIMARY KEY, tier TEXT, ref_id INTEGER, label TEXT, kind TEXT);
                CREATE TABLE IF NOT EXISTS graph_edges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, src TEXT, dst TEXT, relation TEXT,
                    ts TEXT, fact_id INTEGER);
                CREATE TABLE IF NOT EXISTS searches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, session TEXT, query TEXT,
                    top_ids TEXT, graph_paths TEXT, latency_ms REAL, mode TEXT);
                """
            )
            for tier, desc in TIERS:
                conn.execute("INSERT OR IGNORE INTO tier_info(tier, description) VALUES (?,?)", (tier, desc))
            conn.commit()

    def _table_counts(self):
        with self.db() as conn:
            counts = {}
            for t in ("raw", "episodes", "facts", "chunks", "entities", "summaries",
                      "graph_nodes", "graph_edges", "searches"):
                counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        return counts

    # ---------- own child state (recorded PIDs only) ----------
    def _read_children(self):
        try:
            data = json.loads(self.children_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_children(self, data):
        self.children_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.children_file.with_name(self.children_file.name + ".tmp-" + str(os.getpid()))
        try:
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, self.children_file)
        except Exception:
            try:
                tmp.unlink()
            except Exception:
                pass
            raise

    def _record_child(self, pid, key, port, model):
        data = self._read_children()
        data[str(int(pid))] = {"pid": int(pid), "key": key, "port": int(port), "model": str(model),
                               "created": tc.process_creation_time(pid)}
        self._write_children(data)

    def _forget_child(self, pid):
        data = self._read_children()
        try:
            key = str(int(pid))
        except Exception:
            key = str(pid)
        if data.pop(key, None) is not None:
            self._write_children(data)

    def _process_image(self, pid):
        """Return the exact image name for a live PID, or None. Parses the PID column, not text search."""
        try:
            out = subprocess.check_output(
                ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                text=True, stderr=subprocess.STDOUT, timeout=10)
        except Exception:
            return None
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                parts = next(csv.reader([line]))
            except Exception:
                continue
            if len(parts) >= 2 and parts[1].strip() == str(int(pid)):
                return parts[0].strip()
        return None

    def _process_command(self, pid):
        """Return (command line, image path) for a live PID, or ('', '') on failure."""
        script = (
            f"$p = Get-CimInstance Win32_Process -Filter \"ProcessId={int(pid)}\" -ErrorAction SilentlyContinue; "
            "if ($null -ne $p) { Write-Output ('CMD=' + $p.CommandLine); "
            "Write-Output ('EXE=' + $p.ExecutablePath) }"
        )
        try:
            out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", script],
                                 capture_output=True, text=True, timeout=20)
        except Exception:
            return "", ""
        cmd = exe = ""
        for line in out.stdout.splitlines():
            if line.startswith("CMD="):
                cmd = line[4:].strip()
            elif line.startswith("EXE="):
                exe = line[4:].strip()
        return cmd, exe

    def _cleanup_stale_children(self):
        """Stop a leftover listener on the embed/rerank ports only if it is our recorded llama-server child.

        Uses service_guard.port_owner for the listener PID, checks the image name, the
        recorded model path in the command line and the recorded port, and prunes dead
        entries from the children state file.
        """
        try:
            recorded = self._read_children()
            for key, ent in list(recorded.items()):
                if not isinstance(ent, dict):
                    self._forget_child(key)
                    continue
                pid = ent.get("pid") or key
                try:
                    pid_int = int(pid)
                except Exception:
                    self._forget_child(key)
                    continue
                if self._process_image(pid_int) is None:
                    self._forget_child(pid_int if str(pid_int) in recorded else key)
            recorded = self._read_children()
            own_ports = (int(self.models["embed"]["port"]), int(self.models["rerank"]["port"]))
            listeners = {}
            for port in own_ports:
                owner = sg.port_owner(port)
                if owner:
                    listeners[int(owner)] = int(port)
            for pid, port in listeners.items():
                ent = recorded.get(str(pid))
                if not ent:
                    self.log(f"refusing to stop pid {pid} on port {port}: not a recorded child of this service")
                    continue
                image = self._process_image(pid)
                if not image or image.lower() != "llama-server.exe":
                    self.log(f"refusing to stop pid {pid} on port {port}: image is {image!r}, not llama-server.exe")
                    continue
                if int(ent.get("port", -1)) != int(port):
                    self.log(f"refusing to stop pid {pid} on port {port}: recorded port is {ent.get('port')!r}")
                    continue
                rec_created = ent.get("created")
                if rec_created:
                    live_created = tc.process_creation_time(pid)
                    if live_created != str(rec_created):
                        self.log(f"refusing to stop pid {pid} on port {port}: creation time is {live_created!r}, "
                                 f"recorded {rec_created!r}")
                        continue
                model = str(ent.get("model") or "")
                cmd, exe = self._process_command(pid)
                want_exe = os.path.normcase(os.path.normpath(str(SERVER_BIN)))
                got_exe = os.path.normcase(os.path.normpath(exe)) if exe else ""
                if not got_exe or got_exe != want_exe:
                    self.log(f"refusing to stop pid {pid} on port {port}: image path is {exe!r}, not {SERVER_BIN}")
                    continue
                if not model or not cmd or os.path.normcase(model).replace("/", "\\") not in os.path.normcase(cmd).replace("/", "\\"):
                    self.log(f"refusing to stop pid {pid} on port {port}: command line does not hold recorded model {model}")
                    continue
                p.stop_pid(pid)
                self._forget_child(pid)
                self.log(f"stopped recorded stale child pid {pid} on port {port}")
        except Exception as e:
            self.log(f"stale child cleanup skipped: {type(e).__name__}: {e}")

    # ---------- child llama-server management ----------
    def _model_flags(self, key, device):
        m = self.models[key]
        parts = [m["mode_flag"]] + list(m["common_flags"]) + list(m.get("gpu_flags" if device == "gpu" else "cpu_flags", []))
        out = []
        for part in parts:
            out.extend(shlex.split(str(part)))
        return out

    def _start_model(self, key, device):
        m = self.models[key]
        if sg.port_open(m["port"], self.host):
            owner = sg.port_owner(m["port"])
            raise RuntimeError(f"memory child {key} port {m['port']} is already in use by "
                               f"pid {owner or 'another process'}; refusing to start")
        log_path = LOGS / f"phase5-server-service-{key}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logf = open(log_path, "a", encoding="utf-8", errors="replace")
        logf.write(f"\n# --- {now_str()} start {key} device={device} ---\n")
        logf.flush()
        args = [str(SERVER_BIN), "--host", str(self.svc.get("host", "127.0.0.1")),
                "--port", str(m["port"]), "--model", str(m["path"]), "--alias", m["alias"]] + self._model_flags(key, device)
        gpu_before = p.gpu_mem()
        ram_before = p.ram_status()
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        t0 = time.perf_counter()
        try:
            proc = subprocess.Popen(args, cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, creationflags=creation)
        except Exception:
            logf.close()
            raise
        try:
            self._record_child(proc.pid, key, m["port"], m["path"])
        except Exception as e:
            try:
                p.stop_pid(proc.pid)
            except Exception:
                pass
            logf.close()
            raise RuntimeError(f"could not record {key} child pid {proc.pid}: {e}") from e
        deadline = t0 + float(self.svc.get("request_timeout_s", 180))
        while time.perf_counter() < deadline:
            if proc.poll() is not None:
                self._forget_child(proc.pid)
                logf.close()
                raise RuntimeError(f"{key} llama-server exited code={proc.returncode}: {p.tail(log_path, 10)}")
            if sg.model_healthy(m["port"], m["alias"], timeout=1.5) and proc.poll() is None:
                load_s = round(time.perf_counter() - t0, 3)
                info = {"key": key, "device": device, "port": m["port"], "pid": proc.pid,
                        "started": now_str(), "load_s": load_s, "log": str(log_path),
                        "gpu_before": gpu_before, "gpu_after": p.gpu_mem(),
                        "ram_before": ram_before, "ram_after": p.ram_status()}
                self.procs[key] = {"proc": proc, "device": device, "logf": logf, "info": info}
                self.load_history.append(info)
                self.log(f"started {key} on {device} port {m['port']} pid {proc.pid} in {load_s}s; "
                         f"gpu={(info['gpu_after'] or {}).get('used_mib')} ram={(info['ram_after'] or {}).get('used_gb')}")
                return info
            time.sleep(0.05)
        try:
            p.stop_pid(proc.pid)
        except Exception:
            pass
        self._forget_child(proc.pid)
        logf.close()
        raise RuntimeError(f"{key} health timeout on port {m['port']}")

    def _stop_model(self, key):
        ent = self.procs.pop(key, None)
        stopped = None
        if ent:
            proc = ent["proc"]
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                ent["logf"].close()
            except Exception:
                pass
            stopped = p.stop_pid(proc.pid)
            self._forget_child(proc.pid)
            self.log(f"stopped {key} on {ent['device']} pid {proc.pid}")
        return stopped

    def unload_all(self):
        for key in ("rerank", "embed"):
            if key in self.procs:
                self._stop_model(key)
        time.sleep(0.2)
        return {"loaded": list(self.procs.keys()), "gpu": p.gpu_mem(), "ram": p.ram_status()}

    def _swap_running(self):
        try:
            st, body, _e = p.http_request("GET", f"http://{p.HOST}:{sg.PORTS['llama_swap']}/running", timeout=0.3)
            if st == 200 and isinstance(body, dict):
                return [r.get("model") for r in body.get("running", [])]
        except Exception:
            pass
        return []

    def _policy(self):
        gpu = p.gpu_mem()
        ram = p.ram_status()
        running = self._swap_running()
        free_mib = int(gpu.get("free_mib", 0) or 0)
        used_gb = float(ram.get("used_gb", 0) or 0)
        limit = float(self.svc.get("ram_limit_gb", 19.2))
        reserve = float(self.svc.get("cpu_pair_reserve_gb", 2.4))
        safety = float(self.svc.get("ram_safety_gb", 0.3))
        ephemeral_modes = list(self.svc.get("ephemeral_modes", []))
        tight_running = any(m in running for m in ephemeral_modes)
        gpu_threshold = int(self.svc.get("gpu_min_free_mib", 2400))
        if not tight_running and free_mib >= gpu_threshold:
            device = "gpu"
            keep_both = True
            reason = f"free VRAM {free_mib} MiB >= {gpu_threshold} MiB; {len(running)} llama-swap model(s) running"
        else:
            device = "cpu"
            keep_both = (used_gb + reserve <= (limit - safety))
            reason = ("tight VRAM ({free} MiB free < {thr} MiB) or tight mode running {run}; RAM {used} GB + reserve {res} GB {cmp} limit {lim} GB"
                      .format(free=free_mib, thr=gpu_threshold, run=running, used=used_gb, res=reserve,
                              cmp="<=" if keep_both else ">", lim=round(limit - safety, 2)))
        ephemeral = tight_running
        return {"device": device, "keep_both": bool(keep_both), "ephemeral": bool(ephemeral),
                "gpu": gpu, "ram": ram, "llama_swap_running": running, "reason": reason,
                "gpu_min_free_mib": gpu_threshold}

    def _apply_device(self, policy):
        """Stop child servers whose device does not match the chosen policy; clear GPU on CPU choice."""
        for key in list(self.procs.keys()):
            ent = self.procs.get(key)
            if not ent:
                continue
            if policy["device"] == "cpu" and ent["device"] == "gpu":
                self._stop_model(key)
            elif ent["device"] != policy["device"]:
                self._stop_model(key)

    def _ensure_model(self, key, policy):
        self._apply_device(policy)
        ent = self.procs.get(key)
        if ent is None:
            return self._start_model(key, policy["device"])
        return ent["info"]

    def _monitor_loop(self):
        idle_s = float(self.svc.get("idle_unload_seconds", 120))
        poll_s = float(self.svc.get("monitor_poll_s", 0.5))
        while not self._stop_event.wait(max(0.2, poll_s)):
            if not self.lock.acquire(blocking=False):
                continue
            try:
                if not self.procs:
                    continue
                gpu_loaded = any(e["device"] == "gpu" for e in self.procs.values())
                if gpu_loaded:
                    gpu = p.gpu_mem()
                    free_mib = int(gpu.get("free_mib", 0) or 0)
                    running = self._swap_running()
                    tight_modes = list(self.svc.get("ephemeral_modes", [])) + list(
                        self.svc.get("gpu_tight_modes", ["bubba-9b", "bubba-9b-long", "bubba-4b-256k", "bubba-4b-coding"]))
                    tight = any(m in running for m in tight_modes)
                    if free_mib < int(self.svc.get("gpu_min_free_mib", 2400)) - 200 or tight:
                        self.log(f"monitor: unloading GPU memory models (free={free_mib} MiB, running={running})")
                        for key in list(self.procs.keys()):
                            if self.procs[key]["device"] == "gpu":
                                self._stop_model(key)
                if idle_s >= 0 and self.last_used and (time.time() - self.last_used) > idle_s:
                    self.log(f"monitor: idle for more than {idle_s}s; unloading memory models")
                    self.unload_all()
            except Exception as e:
                self.log(f"monitor error: {type(e).__name__}: {e}")
            finally:
                self.lock.release()

    def manager_state(self):
        with self.lock:
            loaded = {k: {"device": e["device"], "port": e["info"]["port"], "pid": e["info"]["pid"],
                          "started": e["info"]["started"], "load_s": e["info"]["load_s"]}
                      for k, e in self.procs.items()}
            history = list(self.load_history[-20:])
        return {
            "loaded": loaded, "gpu_pair_loaded": len(loaded) == 0,
            "load_history": history,
            "config": {"gpu_min_free_mib": self.svc.get("gpu_min_free_mib"),
                       "ram_limit_gb": self.svc.get("ram_limit_gb"),
                       "ephemeral_modes": self.svc.get("ephemeral_modes")},
        }

    # ---------- model HTTP calls ----------
    def _report_memory_usage(self, model, prompt_text, usage, elapsed_s):
        try:
            self.usage_counter.report_model("Tools", model=model, agent="memory service",
                                            usage=usage, prompt_text=prompt_text, answer_text="",
                                            elapsed_s=elapsed_s)
        except Exception as e:
            try:
                self.log(f"usage report error: {type(e).__name__}: {e}")
            except Exception:
                pass

    def embed(self, text):
        m = self.models["embed"]
        body = {"model": m["alias"], "input": text}
        st, resp, el = p.http_request("POST", f"http://127.0.0.1:{m['port']}/v1/embeddings", body,
                                      timeout=float(self.svc.get("request_timeout_s", 180)))
        if st != 200 or not isinstance(resp, dict):
            raise RuntimeError(f"embedding call HTTP {st}: {str(resp)[:500]}")
        data = resp.get("data") or []
        if not data or not isinstance(data[0].get("embedding"), list):
            raise RuntimeError(f"embedding response has no vector: {str(resp)[:300]}")
        usage = resp.get("usage") or {}
        self._report_memory_usage(str(m.get("name") or m.get("alias") or "embedder"), text, usage, el)
        return data[0]["embedding"], round(el * 1000, 2), usage

    def rerank(self, query, docs):
        m = self.models["rerank"]
        body = {"model": m["alias"], "query": query, "documents": docs, "top_n": len(docs)}
        st, resp, el = p.http_request("POST", f"http://127.0.0.1:{m['port']}/v1/rerank", body,
                                      timeout=float(self.svc.get("request_timeout_s", 180)))
        if st != 200 or not isinstance(resp, dict):
            raise RuntimeError(f"rerank call HTTP {st}: {str(resp)[:500]}")
        raw = resp.get("results") if isinstance(resp.get("results"), list) else (resp.get("data") or [])
        out = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            idx = item.get("index", item.get("document_index"))
            score = item.get("relevance_score", item.get("score"))
            if idx is not None and score is not None:
                out.append({"index": int(idx), "score": float(score)})
        out.sort(key=lambda x: x["score"], reverse=True)
        usage = resp.get("usage") or {}
        prompt_text = str(query or "") + "\n" + "\n".join(str(d) for d in (docs or []))
        self._report_memory_usage(str(m.get("name") or m.get("alias") or "reranker"), prompt_text, usage, el)
        return out, round(el * 1000, 2), usage

    # ---------- graph helpers ----------
    def _node(self, conn, key, tier, ref_id, label, kind):
        conn.execute("INSERT OR IGNORE INTO graph_nodes(key,tier,ref_id,label,kind) VALUES (?,?,?,?,?)",
                     (key, tier, ref_id, clip_text(label, 400), kind))

    def _edge(self, conn, src, dst, relation, fact_id=None):
        conn.execute("INSERT INTO graph_edges(src,dst,relation,ts,fact_id) VALUES (?,?,?,?,?)",
                     (src, dst, relation, iso_now(), fact_id))

    def _entity_id(self, conn, name, kind="entity"):
        name = (name or "").strip()
        if not name:
            return None
        row = conn.execute("SELECT id FROM entities WHERE lower(name)=lower(?)", (name,)).fetchone()
        if row:
            conn.execute("UPDATE entities SET mentions=mentions+1 WHERE id=?", (row["id"],))
            eid = row["id"]
        else:
            cur = conn.execute("INSERT INTO entities(name,kind,mentions) VALUES (?,?,1)", (name, kind))
            eid = cur.lastrowid
        self._node(conn, f"entity:{name.lower()}", "entities", eid, name, kind)
        return eid

    # ---------- operations ----------
    def save(self, req):
        with self.lock:
            t_start = time.perf_counter()
            text = (req.get("text") or req.get("content") or "").strip()
            facts = req.get("facts")
            if isinstance(req.get("fact"), str):
                facts = [req["fact"]]
                text = text or req["fact"]
            if not text and facts:
                text = " ".join(str(x) for x in facts)
            if not text:
                raise ValueError("text is required")
            if len(text) > 8000:
                raise ValueError("text is too long (max 8000 chars)")
            if isinstance(facts, list) and len(facts) > 50:
                raise ValueError("facts is too long (max 50 items)")
            if not isinstance(facts, list) or not facts:
                facts = split_facts(text)
            facts = [str(f).strip() for f in facts if str(f).strip()]
            if len(facts) > 50:
                raise ValueError("facts is too long (max 50 items)")
            for i, f in enumerate(facts):
                if len(f) > 2000:
                    raise ValueError(f"facts[{i}] is too long (max 2000 chars)")
            session = str(req.get("session") or "default")
            if len(session) > 200:
                raise ValueError("session is too long (max 200 chars)")
            source = str(req.get("source") or "api")
            if len(source) > 200:
                raise ValueError("source is too long (max 200 chars)")
            tags = clean_tags(req.get("tags"))
            triples_raw = req.get("triples")
            if triples_raw is None:
                triples = []
            elif not isinstance(triples_raw, list):
                raise ValueError("triples must be a list of [subject, relation, object] strings")
            elif len(triples_raw) > 100:
                raise ValueError("triples is too long (max 100 items)")
            else:
                triples = []
                for i, tr in enumerate(triples_raw):
                    if not isinstance(tr, (list, tuple)) or len(tr) != 3:
                        raise ValueError(f"triples[{i}] must be a list of three strings: [subject, relation, object]")
                    parts = []
                    for x in tr:
                        if not isinstance(x, str) or not x.strip():
                            raise ValueError(f"triples[{i}] must hold three non-empty strings")
                        if len(x.strip()) > 1000:
                            raise ValueError(f"triples[{i}] item is too long (max 1000 chars)")
                        parts.append(x.strip())
                    triples.append(parts)
            entities_raw = req.get("entities")
            if entities_raw is None:
                extra_entities = []
            elif not isinstance(entities_raw, list):
                raise ValueError("entities must be a list of strings")
            elif len(entities_raw) > 100:
                raise ValueError("entities is too long (max 100 items)")
            else:
                extra_entities = []
                for i, x in enumerate(entities_raw):
                    if not isinstance(x, str) or not x.strip():
                        raise ValueError(f"entities[{i}] must be a non-empty string")
                    if len(x.strip()) > 200:
                        raise ValueError(f"entities[{i}] is too long (max 200 chars)")
                    extra_entities.append(x.strip())

            policy = self._policy()
            self._apply_device(policy)
            self._ensure_model("embed", policy)
            t_embed0 = time.perf_counter()
            embeddings = []
            embed_calls = []
            for f in facts:
                vec, ms, usage = self.embed(f)
                embeddings.append(vec)
                embed_calls.append({"tokens": usage.get("prompt_tokens"), "ms": ms})
            embed_ms = round((time.perf_counter() - t_embed0) * 1000, 2)
            loaded_during = {k: e["device"] for k, e in self.procs.items()}
            loaded_phases = {"embed": dict(loaded_during)}

            with self.db() as conn:
                ts = iso_now()
                raw_cur = conn.execute(
                    "INSERT INTO raw(ts,session,source,text,sha256) VALUES (?,?,?,?,?)",
                    (ts, session, source, text, __import__("hashlib").sha256(text.encode("utf-8")).hexdigest()))
                raw_id = raw_cur.lastrowid
                ep_cur = conn.execute(
                    "INSERT INTO episodes(ts,session,kind,raw_id,note) VALUES (?,?,?,?,?)",
                    (ts, session, "save", raw_id, f"{len(facts)} fact(s) from {source}"))
                episode_id = ep_cur.lastrowid
                self._node(conn, f"raw:{raw_id}", "raw", raw_id, text, "raw")
                self._node(conn, f"episode:{episode_id}", "episodes", episode_id,
                           f"{session} save {ts}", "episode")
                self._edge(conn, f"episode:{episode_id}", f"raw:{raw_id}", "logs_save", None)

                # entities across facts + explicit + triples
                all_entities = list(extra_entities)
                for f in facts:
                    all_entities += extract_entities(f)
                for tr in triples:
                    if isinstance(tr, (list, tuple)) and len(tr) >= 3:
                        all_entities += [str(tr[0]).strip(), str(tr[2]).strip()]
                entity_ids = {}
                for name in all_entities:
                    eid = self._entity_id(conn, name, "entity")
                    if eid:
                        entity_ids[name.lower()] = eid

                fact_ids = []
                chunk_ids = []
                for i, f in enumerate(facts):
                    fact_cur = conn.execute(
                        "INSERT INTO facts(ts,session,raw_id,episode_id,text,tags) VALUES (?,?,?,?,?,?)",
                        (ts, session, raw_id, episode_id, f, json.dumps(tags)))
                    fid = fact_cur.lastrowid
                    fact_ids.append(fid)
                    chunk_cur = conn.execute(
                        "INSERT INTO chunks(ts,raw_id,fact_id,text,token_count,embedding,dim) VALUES (?,?,?,?,?,?,?)",
                        (ts, raw_id, fid, f, int(embed_calls[i]["tokens"] or len(f.split())),
                         json.dumps(embeddings[i]), len(embeddings[i])))
                    cid = chunk_cur.lastrowid
                    chunk_ids.append(cid)
                    self._node(conn, f"fact:{fid}", "facts", fid, f, "fact")
                    self._node(conn, f"chunk:{cid}", "chunks", cid, f, "chunk")
                    self._edge(conn, f"raw:{raw_id}", f"fact:{fid}", "contains_fact", fid)
                    self._edge(conn, f"raw:{raw_id}", f"chunk:{cid}", "contains_chunk", fid)
                    self._edge(conn, f"fact:{fid}", f"chunk:{cid}", "has_chunk", fid)
                    self._edge(conn, f"episode:{episode_id}", f"fact:{fid}", "records_fact", fid)
                    for name, eid in entity_ids.items():
                        self._edge(conn, f"fact:{fid}", f"entity:{name}", "mentions", fid)
                        self._edge(conn, f"chunk:{cid}", f"entity:{name}", "mentions", fid)

                for tr in triples:
                    if isinstance(tr, (list, tuple)) and len(tr) >= 3:
                        s, rel, o = [str(x).strip() for x in tr[:3]]
                        self._entity_id(conn, s, "entity")
                        self._entity_id(conn, o, "entity")
                        self._edge(conn, f"entity:{s.lower()}", f"entity:{o.lower()}", rel, fact_ids[0] if fact_ids else None)

                # Tier 6 summary: rebuild for the session (deterministic rollup, no LLM).
                rows = conn.execute("SELECT id,text FROM facts WHERE session=? ORDER BY id", (session,)).fetchall()
                summary_text = f"Session {session}: {len(rows)} fact(s). " + " ".join(r["text"] for r in rows[:6])
                sum_cur = conn.execute(
                    "INSERT INTO summaries(ts,session,text,fact_ids,episode_id) VALUES (?,?,?,?,?)",
                    (ts, session, clip_text(summary_text, 900), json.dumps([r["id"] for r in rows]), episode_id))
                summary_id = sum_cur.lastrowid
                self._node(conn, f"summary:{summary_id}", "summaries", summary_id, summary_text, "summary")
                for r in rows:
                    self._edge(conn, f"summary:{summary_id}", f"fact:{r['id']}", "summarizes", r["id"])
                self._edge(conn, f"summary:{summary_id}", f"episode:{episode_id}", "summarises_episode", None)
                conn.commit()

            self.last_used = time.time()
            after_unload = None
            if policy.get("ephemeral") or not policy.get("keep_both"):
                after_unload = self.unload_all()
            total_ms = round((time.perf_counter() - t_start) * 1000, 2)
            return {
                "ok": True, "raw_id": raw_id, "episode_id": episode_id, "fact_ids": fact_ids,
                "chunk_ids": chunk_ids, "summary_id": summary_id,
                "entities": sorted({n for n in all_entities if n}),
                "session": session, "source": source,
                "embedding_model": self.models["embed"]["name"],
                "policy": policy, "loaded_during": loaded_during, "loaded_phases": loaded_phases,
                "timings_ms": {"embed": embed_ms, "embed_calls": embed_calls, "total": total_ms},
                "after_request_unloaded": after_unload,
            }

    @staticmethod
    def _graph_edges_for_nodes(conn, nodes):
        """Fetch graph edges touching only these node keys, in stable sorted order."""
        nodes = [str(n) for n in nodes if n]
        out = []
        seen_ids = set()
        for i in range(0, len(nodes), 50):
            batch = nodes[i:i + 50]
            marks = ",".join("?" for _ in batch)
            rows = conn.execute(
                f"SELECT id,src,dst,relation,fact_id FROM graph_edges "
                f"WHERE src IN ({marks}) OR dst IN ({marks}) ORDER BY id",
                batch + batch).fetchall()
            for row in rows:
                if row["id"] in seen_ids:
                    continue
                seen_ids.add(row["id"])
                out.append({"src": row["src"], "dst": row["dst"],
                            "relation": row["relation"], "fact_id": row["fact_id"]})
        out.sort(key=lambda e: (str(e["src"]), str(e["dst"]), str(e["relation"]),
                                str(e["fact_id"])))
        return out

    @staticmethod
    def _graph_edges_for_facts(conn, fact_ids):
        """Fetch graph edges whose fact_id is one of these facts, in stable edge-id order."""
        ids = sorted({int(f) for f in fact_ids if f is not None})
        marks = ",".join("?" for _ in ids)
        if not ids:
            return []
        return [{"src": r["src"], "dst": r["dst"], "relation": r["relation"],
                 "fact_id": r["fact_id"]}
                for r in conn.execute(
                    f"SELECT src,dst,relation,fact_id FROM graph_edges "
                    f"WHERE fact_id IN ({marks}) ORDER BY id", ids).fetchall()]

    @staticmethod
    def _graph_labels_for(conn, keys):
        """Fetch labels only for the node keys that the search touched."""
        keys = list(dict.fromkeys(str(k) for k in keys if k))
        labels = {}
        for i in range(0, len(keys), 50):
            batch = keys[i:i + 50]
            marks = ",".join("?" for _ in batch)
            for r in conn.execute(
                    f"SELECT key,label FROM graph_nodes WHERE key IN ({marks})", batch).fetchall():
                labels[r["key"]] = r["label"]
        return labels

    @staticmethod
    def _top_vector_candidates(conn, qvec, candidate_k):
        """Stream chunks in small batches and keep only the best candidate_k in memory."""
        if candidate_k <= 0:
            return []
        cur = conn.execute(
            "SELECT c.id AS chunk_id, c.fact_id, c.text, c.embedding, c.token_count, "
            "f.session, f.raw_id, f.ts, r.source, r.text AS raw_text "
            "FROM chunks c JOIN facts f ON f.id=c.fact_id LEFT JOIN raw r ON r.id=f.raw_id "
            "ORDER BY c.id")
        heap = []
        while True:
            rows = cur.fetchmany(256)
            if not rows:
                break
            for row in rows:
                try:
                    vec = json.loads(row["embedding"])
                except Exception:
                    vec = []
                score = round(cosine(qvec, vec), 6)
                rec = {"chunk_id": row["chunk_id"], "fact_id": row["fact_id"], "text": row["text"],
                       "session": row["session"], "source": row["source"], "raw_id": row["raw_id"],
                       "vector_score": score}
                # Min-heap keeps the worst candidate on top: lower score is worse; for equal
                # score a larger chunk_id is worse, so the stable ascending-id order is kept.
                key = (score, -int(row["chunk_id"]))
                if len(heap) < candidate_k:
                    heapq.heappush(heap, (key[0], key[1], rec))
                elif key > (heap[0][0], heap[0][1]):
                    heapq.heapreplace(heap, (key[0], key[1], rec))
        picked = [h[2] for h in heap]
        picked.sort(key=lambda c: (-c["vector_score"], c["chunk_id"]))
        return picked

    def _attach_graph_info(self, conn, top):
        """Attach entity and graph-path info using targeted edge/node queries only."""
        if not top:
            return
        fact_ids = [item["fact_id"] for item in top]
        fact_edges = self._graph_edges_for_nodes(conn, [f"fact:{fid}" for fid in fact_ids])
        by_fact = self._graph_edges_for_facts(conn, fact_ids)
        entity_keys = {e["dst"] for e in fact_edges
                       if e["src"].startswith("fact:") and e["dst"].startswith("entity:")}
        entity_edges = self._graph_edges_for_nodes(conn, sorted(entity_keys)) if entity_keys else []
        touched = set()
        for e in fact_edges + by_fact + entity_edges:
            touched.add(e["src"])
            touched.add(e["dst"])
        labels = self._graph_labels_for(conn, touched)
        for i, item in enumerate(top, 1):
            fn = f"fact:{item['fact_id']}"
            ent_names = [labels.get(e["dst"], e["dst"]) for e in fact_edges
                         if e["src"] == fn and e["dst"].startswith("entity:")]
            item["rank"] = i
            item["entities"] = sorted(set(ent_names))
            item["graph_paths"] = []
            for e in by_fact:
                if e["fact_id"] == item["fact_id"] and e["relation"] not in (
                        "contains_fact", "contains_chunk", "has_chunk", "records_fact", "mentions",
                        "summarizes", "logs_save", "summarises_episode"):
                    item["graph_paths"].append(
                        [labels.get(e["src"], e["src"]), e["relation"],
                         labels.get(e["dst"], e["dst"])])
            if not item["graph_paths"] and ent_names:
                for en in ent_names:
                    if len(item["graph_paths"]) >= 4:
                        break
                    key = f"entity:{en.lower()}"
                    for e in entity_edges:
                        if e["src"] == key or e["dst"] == key:
                            other = e["dst"] if e["src"] == key else e["src"]
                            if other == key:
                                continue
                            if len(item["graph_paths"]) < 4:
                                item["graph_paths"].append(
                                    [labels.get(e["src"], e["src"]), e["relation"],
                                     labels.get(e["dst"], e["dst"])])

    def search(self, req):
        """Search memory. Chunk scoring streams in batches and graph expansion asks only
        for edges/nodes touched by the current candidates. The manager lock stays around
        embed/rerank because the embed and rerank child processes and unload state are
        shared across requests; removing that lock needs a separate model-lifecycle design.
        """
        with self.lock:
            t_start = time.perf_counter()
            query = str(req.get("query") or req.get("q") or "").strip()
            if not query:
                raise ValueError("query is required")
            ret = self.svc.get("retrieval", {})
            k = bounded_int(req, "k", ret.get("top_k", 5))
            session = str(req.get("session") or "default")
            candidate_k = bounded_int(req, "candidate_k", ret.get("candidate_k", 12))
            graph_hops = int(ret.get("graph_hops", 1))
            policy = self._policy()
            self._apply_device(policy)
            sequence = policy["device"] == "cpu" and not policy["keep_both"]

            t0 = time.perf_counter()
            self._ensure_model("embed", policy)
            embed_loaded = {k2: e["device"] for k2, e in self.procs.items()}
            qvec, embed_ms, embed_usage = self.embed(query)
            if sequence:
                self._stop_model("embed")

            t1 = time.perf_counter()
            graph_paths = []
            with self.db() as conn:
                vector_candidates = self._top_vector_candidates(conn, qvec, candidate_k)
                candidate_ids = {c["fact_id"] for c in vector_candidates}
                candidate_map = {c["fact_id"]: c for c in vector_candidates}

                # Graph RAG expansion: fetch only edges touching the candidate facts,
                # then only edges touching the next hop's nodes.
                if graph_hops > 0 and candidate_ids:
                    vector_fact_order = list(dict.fromkeys(c["fact_id"] for c in vector_candidates))
                    fact_nodes = [f"fact:{fid}" for fid in candidate_ids]
                    first_edges = self._graph_edges_for_nodes(conn, fact_nodes)
                    first_adj = {}
                    for e in first_edges:
                        first_adj.setdefault(e["src"], []).append((e["dst"], e["relation"]))
                        first_adj.setdefault(e["dst"], []).append((e["src"], e["relation"]))
                    top_fact_entities = []
                    for fid in vector_fact_order[:6]:
                        for nb, _rel in first_adj.get(f"fact:{fid}", []):
                            if nb.startswith("entity:"):
                                top_fact_entities.append(nb)
                    starts = fact_nodes
                    seen_nodes = set(starts) | set(top_fact_entities[:12])
                    frontier = list(dict.fromkeys(list(starts) + list(top_fact_entities[:12])))
                    labels = self._graph_labels_for(conn, seen_nodes)
                    for hop in range(graph_hops):
                        if not frontier:
                            break
                        hop_edges = self._graph_edges_for_nodes(conn, frontier)
                        hop_adj = {}
                        for e in hop_edges:
                            if e["src"] in seen_nodes or e["dst"] in seen_nodes or e["src"] in frontier or e["dst"] in frontier:
                                hop_adj.setdefault(e["src"], []).append((e["dst"], e["relation"]))
                                hop_adj.setdefault(e["dst"], []).append((e["src"], e["relation"]))
                        endpoints = set()
                        for e in hop_edges:
                            endpoints.add(e["src"])
                            endpoints.add(e["dst"])
                        missing_labels = endpoints - set(labels)
                        if missing_labels:
                            labels.update(self._graph_labels_for(conn, missing_labels))
                        nxt = []
                        for node in frontier:
                            for nb, rel in hop_adj.get(node, []):
                                if nb in seen_nodes:
                                    continue
                                seen_nodes.add(nb)
                                nxt.append(nb)
                                if len(graph_paths) < 12:
                                    graph_paths.append({
                                        "path": [labels.get(node, node), rel, labels.get(nb, nb)],
                                        "from": labels.get(node, node), "relation": rel,
                                        "to": labels.get(nb, nb), "hop": hop + 1})
                        frontier = nxt
                    extra_fids = set()
                    for node in seen_nodes:
                        if node.startswith("fact:"):
                            try:
                                extra_fids.add(int(node.split(":", 1)[1]))
                            except Exception:
                                pass
                    missing = sorted(fid for fid in extra_fids if fid not in candidate_ids)
                    for fid in missing[: max(0, candidate_k)]:
                        row = conn.execute(
                            "SELECT c.id AS chunk_id, c.fact_id, c.text, f.session, f.raw_id, r.source "
                            "FROM chunks c JOIN facts f ON f.id=c.fact_id LEFT JOIN raw r ON r.id=f.raw_id "
                            "WHERE c.fact_id=? ORDER BY c.id LIMIT 1", (fid,)).fetchone()
                        if row:
                            rec = {"chunk_id": row["chunk_id"], "fact_id": row["fact_id"], "text": row["text"],
                                   "session": row["session"], "source": row["source"], "raw_id": row["raw_id"],
                                   "vector_score": 0.0, "via_graph": True}
                            candidate_ids.add(fid)
                            candidate_map[fid] = rec
                db_ms = round((time.perf_counter() - t1) * 1000, 2)

            # rerank candidates
            t2 = time.perf_counter()
            cand_list = list(candidate_map.values())
            docs = [c["text"] for c in cand_list]
            if docs:
                self._ensure_model("rerank", policy)
            rerank_loaded = {k2: e["device"] for k2, e in self.procs.items()}
            rr, rerank_ms, rerank_usage = self.rerank(query, docs) if docs else ([], 0.0, {})
            rerank_by_idx = {x["index"]: x["score"] for x in rr}
            for i, c in enumerate(cand_list):
                c["rerank_score"] = rerank_by_idx.get(i)
            if rr:
                ranked = sorted(
                    [c for c in cand_list if c.get("rerank_score") is not None],
                    key=lambda c: c["rerank_score"], reverse=True)
            else:
                ranked = sorted(cand_list, key=lambda c: c["vector_score"], reverse=True)
            top = ranked[:k]

            # attach entity/graph info for top facts (targeted queries only)
            with self.db() as conn:
                self._attach_graph_info(conn, top)
                conn.execute(
                    "INSERT INTO episodes(ts,session,kind,raw_id,note) VALUES (?,?,?,?,?)",
                    (iso_now(), session, "search", None, f"query={clip_text(query, 200)} top={[x['fact_id'] for x in top]}"))
                conn.execute(
                    "INSERT INTO searches(ts,session,query,top_ids,graph_paths,latency_ms,mode) VALUES (?,?,?,?,?,?,?)",
                    (iso_now(), session, query, json.dumps([x["fact_id"] for x in top]),
                     json.dumps(graph_paths[:8]), 0.0, policy["device"]))
                conn.commit()

            total_ms = round((time.perf_counter() - t_start) * 1000, 2)
            with self.db() as conn:
                conn.execute("UPDATE searches SET latency_ms=? WHERE id=(SELECT MAX(id) FROM searches)", (total_ms,))
            if policy.get("ephemeral") or not policy.get("keep_both"):
                after_unload = self.unload_all()
            else:
                after_unload = None
            self.last_used = time.time()
            return {
                "ok": True, "query": query, "session": session,
                "results": top,
                "result_count": len(top),
                "candidate_count": len(cand_list),
                "graph_paths": graph_paths,
                "embedding_model": self.models["embed"]["name"] + " (" + self.models["embed"].get("upstream", "") + ")",
                "rerank_model": self.models["rerank"]["name"] + " (" + self.models["rerank"].get("upstream", "") + ")",
                "policy": policy,
                "loaded_during": dict(rerank_loaded),
                "loaded_phases": {"embed": embed_loaded, "rerank": rerank_loaded},
                "after_request_unloaded": after_unload,
                "timings_ms": {"embed": embed_ms, "db_and_graph": db_ms, "rerank": rerank_ms,
                               "total": total_ms},
                "usage": {"embed": embed_usage, "rerank": rerank_usage},
            }

    def get_fact(self, req):
        with self.lock:
            fid = req.get("fact_id", req.get("id"))
            if fid is None:
                raise ValueError("fact_id is required")
            try:
                fid = int(fid)
            except Exception:
                raise ValueError("fact_id must be an integer")
            with self.db() as conn:
                row = conn.execute(
                    "SELECT f.*, r.source, r.text AS raw_text FROM facts f LEFT JOIN raw r ON r.id=f.raw_id WHERE f.id=?",
                    (fid,)).fetchone()
                if not row:
                    return {"ok": False, "error": f"fact {fid} not found"}
                item = dict(row)
                item["links"] = [dict(e) for e in conn.execute(
                    "SELECT src,dst,relation FROM graph_edges WHERE fact_id=? OR src=? OR dst=?",
                    (fid, f"fact:{fid}", f"fact:{fid}")).fetchall()]
                item["entities"] = [r["name"] for r in conn.execute(
                    "SELECT e.name FROM entities e JOIN graph_edges g ON g.dst='entity:'||lower(e.name) "
                    "WHERE g.src=?", (f"fact:{fid}",)).fetchall()]
            return {"ok": True, "fact": item}

    def graph_lookup(self, req):
        with self.lock:
            entity = str(req.get("entity") or req.get("name") or "").strip()
            if not entity:
                raise ValueError("entity is required")
            hops = bounded_int(req, "hops", 2, 1, 4)
            with self.db() as conn:
                nodes = [dict(r) for r in conn.execute(
                    "SELECT key,tier,ref_id,label,kind FROM graph_nodes WHERE lower(label)=lower(?) OR lower(key)=lower(?)",
                    (entity, f"entity:{entity.lower()}")).fetchall()]
                if not nodes:
                    nodes = [dict(r) for r in conn.execute(
                        "SELECT key,tier,ref_id,label,kind FROM graph_nodes WHERE lower(label) LIKE lower(?) LIMIT 10",
                        (f"%{entity}%",)).fetchall()]
                if not nodes:
                    return {"ok": True, "entity": entity, "nodes": [], "edges": [], "paths": [],
                            "facts": [], "note": "no graph node matched"}
                start_keys = [n["key"] for n in nodes]
                edges = [dict(r) for r in conn.execute("SELECT src,dst,relation,fact_id FROM graph_edges").fetchall()]
                labels = {r["key"]: r["label"] for r in conn.execute("SELECT key,label FROM graph_nodes").fetchall()}
                adj = {}
                for e in edges:
                    adj.setdefault(e["src"], []).append((e["dst"], e["relation"], e["fact_id"]))
                    adj.setdefault(e["dst"], []).append((e["src"], e["relation"], e["fact_id"]))
                seen = set(start_keys)
                frontier = [(k, 0) for k in start_keys]
                paths = []
                related_facts = set()
                while frontier and len(paths) < 40:
                    node, depth = frontier.pop(0)
                    if depth >= hops:
                        continue
                    for nb, rel, fid in adj.get(node, []):
                        if nb in seen:
                            continue
                        seen.add(nb)
                        frontier.append((nb, depth + 1))
                        paths.append({"path": [labels.get(node, node), rel, labels.get(nb, nb)],
                                      "hop": depth + 1})
                        if nb.startswith("fact:"):
                            try:
                                related_facts.add(int(nb.split(":", 1)[1]))
                            except Exception:
                                pass
                        if node.startswith("fact:"):
                            try:
                                related_facts.add(int(node.split(":", 1)[1]))
                            except Exception:
                                pass
                facts = []
                for fid in sorted(related_facts):
                    row = conn.execute("SELECT id,text,session FROM facts WHERE id=?", (fid,)).fetchone()
                    if row:
                        facts.append(dict(row))
                sub_edges = [e for e in edges if e["src"] in seen or e["dst"] in seen]
                return {"ok": True, "entity": entity, "hops": hops,
                        "nodes": [{"key": k, "label": labels.get(k, k),
                                   "tier": (k.split(":", 1)[0] if ":" in k else "entity")} for k in seen],
                        "edges": [{"src": e["src"], "dst": e["dst"], "relation": e["relation"]} for e in sub_edges],
                        "paths": paths, "facts": facts}

    def update_fact(self, req):
        with self.lock:
            fid = req.get("fact_id", req.get("id"))
            if fid is None:
                raise ValueError("fact_id is required")
            try:
                fid = int(fid)
            except Exception:
                raise ValueError("fact_id must be an integer")
            text = str(req.get("text") or req.get("fact") or "").strip()
            if not text:
                raise ValueError("text is required")
            if len(text) > MAX_FACT_CHARS:
                raise ValueError(f"text is too long (max {MAX_FACT_CHARS} chars)")
            new_tags = clean_tags(req.get("tags")) if req.get("tags") is not None else None
            with self.db() as conn:
                if not conn.execute("SELECT id FROM facts WHERE id=?", (fid,)).fetchone():
                    raise ValueError(f"fact {fid} not found")
            t0 = time.perf_counter()
            policy = self._policy()
            self._apply_device(policy)
            self._ensure_model("embed", policy)
            vec, embed_ms, usage = self.embed(text)
            with self.db() as conn:
                conn.execute("UPDATE facts SET text=? WHERE id=?", (text, fid))
                if new_tags is not None:
                    conn.execute("UPDATE facts SET tags=? WHERE id=?", (json.dumps(new_tags), fid))
                chunks = conn.execute("SELECT id FROM chunks WHERE fact_id=?", (fid,)).fetchall()
                for ch in chunks:
                    conn.execute("UPDATE chunks SET text=?, embedding=?, dim=?, token_count=? WHERE id=?",
                                 (text, json.dumps(vec), len(vec),
                                  int(usage.get("prompt_tokens") or len(text.split())), ch["id"]))
                    conn.execute("UPDATE graph_nodes SET label=? WHERE key=?",
                                 (clip_text(text, 400), f"chunk:{ch['id']}"))
                conn.execute("UPDATE graph_nodes SET label=? WHERE key=?",
                             (clip_text(text, 400), f"fact:{fid}"))
                conn.commit()
            after_unload = None
            if policy.get("ephemeral") or not policy.get("keep_both"):
                after_unload = self.unload_all()
            self.last_used = time.time()
            total_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"ok": True, "updated": True, "fact_id": fid, "text": text,
                    "chunk_ids": [ch["id"] for ch in chunks],
                    "embedding_model": self.models["embed"]["name"], "policy": policy,
                    "after_request_unloaded": after_unload,
                    "timings_ms": {"embed": embed_ms, "total": total_ms}}

    def delete_fact(self, req):
        with self.lock:
            fid = req.get("fact_id", req.get("id"))
            if fid is None:
                raise ValueError("fact_id is required")
            try:
                fid = int(fid)
            except Exception:
                raise ValueError("fact_id must be an integer")
            with self.db() as conn:
                if not conn.execute("SELECT id FROM facts WHERE id=?", (fid,)).fetchone():
                    raise ValueError(f"fact {fid} not found")
                chunk_ids = [r["id"] for r in
                             conn.execute("SELECT id FROM chunks WHERE fact_id=?", (fid,)).fetchall()]
                keys = [f"fact:{fid}"] + [f"chunk:{cid}" for cid in chunk_ids]
                for key in keys:
                    conn.execute("DELETE FROM graph_nodes WHERE key=?", (key,))
                    conn.execute("DELETE FROM graph_edges WHERE src=? OR dst=?", (key, key))
                conn.execute("DELETE FROM graph_edges WHERE fact_id=?", (fid,))
                conn.execute("DELETE FROM chunks WHERE fact_id=?", (fid,))
                conn.execute("DELETE FROM facts WHERE id=?", (fid,))
                conn.commit()
            return {"ok": True, "deleted": True, "fact_id": fid, "deleted_chunks": len(chunk_ids)}

    def delete_session(self, req):
        """Pass 103b: erase every memory row that belongs to one chat namespace."""
        session = req.get("session") if isinstance(req, dict) else None
        if not isinstance(session, str) or not session.strip():
            raise ValueError("session is required")
        session = session.strip()
        if len(session) > 200:
            raise ValueError("session is too long (max 200 chars)")
        with self.lock:
            with self.db() as conn:
                fact_ids = [r["id"] for r in conn.execute(
                    "SELECT id FROM facts WHERE session=?", (session,)).fetchall()]
                chunk_ids = []
                if fact_ids:
                    q = ",".join("?" for _ in fact_ids)
                    chunk_ids = [r["id"] for r in conn.execute(
                        f"SELECT id FROM chunks WHERE fact_id IN ({q})", fact_ids).fetchall()]
                summary_ids = [r["id"] for r in conn.execute(
                    "SELECT id FROM summaries WHERE session=?", (session,)).fetchall()]
                raw_ids = [r["id"] for r in conn.execute(
                    "SELECT id FROM raw WHERE session=?", (session,)).fetchall()]
                episode_ids = [r["id"] for r in conn.execute(
                    "SELECT id FROM episodes WHERE session=?", (session,)).fetchall()]
                keys = ([f"fact:{i}" for i in fact_ids] + [f"chunk:{i}" for i in chunk_ids]
                        + [f"summary:{i}" for i in summary_ids] + [f"raw:{i}" for i in raw_ids]
                        + [f"episode:{i}" for i in episode_ids])
                for key in keys:
                    conn.execute("DELETE FROM graph_nodes WHERE key=?", (key,))
                    conn.execute("DELETE FROM graph_edges WHERE src=? OR dst=?", (key, key))
                for fid in fact_ids:
                    conn.execute("DELETE FROM graph_edges WHERE fact_id=?", (fid,))
                if fact_ids:
                    q = ",".join("?" for _ in fact_ids)
                    conn.execute(f"DELETE FROM chunks WHERE fact_id IN ({q})", fact_ids)
                    conn.execute(f"DELETE FROM facts WHERE id IN ({q})", fact_ids)
                conn.execute("DELETE FROM summaries WHERE session=?", (session,))
                conn.execute("DELETE FROM episodes WHERE session=?", (session,))
                conn.execute("DELETE FROM raw WHERE session=?", (session,))
                conn.execute("DELETE FROM searches WHERE session=?", (session,))
                conn.commit()
            return {"ok": True, "deleted": True, "session": session,
                    "facts_deleted": len(fact_ids), "chunks_deleted": len(chunk_ids)}

    def stats(self):
        counts = self._table_counts()
        with_tiers = {}
        with self.db() as conn:
            for r in conn.execute("SELECT tier,description FROM tier_info ORDER BY tier").fetchall():
                with_tiers[r["tier"]] = r["description"]
        try:
            db_bytes = self.db_path.stat().st_size
        except Exception:
            db_bytes = None
        return {
            "service": self.svc["name"], "version": "phase5",
            "host": self.host, "port": self.port,
            "data_dir": str(self.data_dir), "database": str(self.db_path), "db_bytes": db_bytes,
            "six_tiers": with_tiers, "counts": counts,
            "graph": {"nodes": counts["graph_nodes"], "edges": counts["graph_edges"]},
            "models": {k: {"name": m["name"], "alias": m["alias"], "port": m["port"],
                           "upstream": m.get("upstream"), "path": m["path"]}
                       for k, m in self.models.items()},
            "manager": self.manager_state(),
        }

    def shutdown(self):
        self._stop_event.set()
        with self.lock:
            self.unload_all()


def make_handler(manager):
    class Handler(BaseHTTPRequestHandler):
        server_version = "BubbaMemory/1.0"
        timeout = float(manager.svc.get("request_timeout_s", 180))

        def setup(self):
            # Fix pass 12: whole-request deadline (headers plus body).
            super().setup()
            self._request_deadline = time.monotonic() + float(self.timeout or 30)
            # Fix pass 13: header reads share the same request deadline.
            sg.install_deadline_reader(self)

        def log_message(self, fmt, *args):
            return

        def _send(self, status, obj):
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
            try:
                with manager._log_lock:
                    with open(manager.request_log_path, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"ts": iso_now(), "method": self.command, "path": self.path,
                                            "status": status,
                                            "elapsed_ms": getattr(self, "_elapsed_ms", None)}) + "\n")
            except Exception:
                pass
            if self.command == "POST" and (
                    status in (403, 413, 415)
                    or (status == 400 and getattr(self, "_body_incomplete", False))):
                sg.close_after_reply(self)

        def _host_ok(self):
            return sg.host_allowed(self.headers.get("Host"), manager.port)

        def _body(self):
            return sg.read_json_object(self)

        def do_GET(self):
            t0 = self._t0 = time.perf_counter()
            try:
                if not self._host_ok():
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"})
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), manager.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    self._send(403, {"ok": False, "error": f"cross-origin GET blocked; only the local website ({sg.WEBSITE_PORT}) may call this service"})
                    return
                path = self.path.split("?", 1)[0]
                if path == "/health":
                    counts = manager._table_counts()
                    with manager.lock:
                        loaded = list(manager.procs.keys())
                    self._send(200, {"status": "ok", "service": manager.svc["name"], "port": manager.svc["port"],
                                     "database": str(manager.db_path), "facts": counts["facts"],
                                     "loaded": loaded})
                elif path in ("/tools", "/v1/tools"):
                    self._send(200, {"tools": TOOL_SCHEMAS})
                elif path in ("/stats", "/memory/stats", "/v1/stats"):
                    self._send(200, manager.stats())
                elif path in ("/", "/docs"):
                    self._send(200, {"service": manager.svc["name"], "port": manager.svc["port"],
                                     "endpoints": ["/health", "/tools", "/stats", "/tools/memory_save",
                                                   "/tools/memory_search", "/tools/memory_get",
                                                   "/tools/memory_update", "/tools/memory_delete",
                                                   "/tools/graph_lookup", "/admin/unload", "/admin/shutdown"]})
                else:
                    self._send(404, {"ok": False, "error": "not found"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            finally:
                self._elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        def do_POST(self):
            t0 = self._t0 = time.perf_counter()
            path = self.path.split("?", 1)[0]
            try:
                if not self._host_ok():
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"})
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), manager.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": f"cross-origin POST blocked; only the local website ({sg.WEBSITE_PORT}) may call this service"})
                    return
                if not sg.content_type_is_json(self.headers.get("Content-Type")):
                    sg.drain_body(self)
                    self._send(415, {"ok": False, "error": "POST requests must use Content-Type: application/json"})
                    return
                body = self._body()
                if path in ("/tools/memory_save", "/memory/save", "/save"):
                    res = manager.save(body)
                elif path in ("/tools/memory_search", "/memory/search", "/search", "/v1/search"):
                    res = manager.search(body)
                elif path in ("/tools/memory_get", "/memory/get", "/get"):
                    res = manager.get_fact(body)
                elif path in ("/tools/memory_update", "/tools/memory_edit", "/memory/update", "/memory/edit", "/update", "/edit"):
                    res = manager.update_fact(body)
                elif path in ("/tools/memory_delete", "/memory/delete", "/delete"):
                    res = manager.delete_fact(body)
                elif path in ("/tools/memory_delete_session", "/memory/delete_session"):
                    res = manager.delete_session(body)
                elif path in ("/tools/graph_lookup", "/graph/lookup", "/graph"):
                    res = manager.graph_lookup(body)
                elif path == "/admin/unload":
                    with manager.lock:
                        res = {"ok": True, **manager.unload_all()}
                elif path == "/admin/shutdown":
                    res = {"ok": True, "shutting_down": True}
                    self._send(200, res)
                    threading.Thread(target=self._do_shutdown, daemon=True).start()
                    return
                else:
                    self._send(404, {"ok": False, "error": "not found"})
                    return
                self._send(200 if res.get("ok") is True else 400, res)
            except sg.BodyTooLarge as e:
                sg.drain_body(self)
                self._send(413, {"ok": False, "error": str(e)})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                manager.log(f"request error {path}: {type(e).__name__}: {e}\n{traceback.format_exc()}")
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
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
    ap = argparse.ArgumentParser(description=f"Bubba memory service on 127.0.0.1:{sg.PORTS['memory']}")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    args = ap.parse_args()
    cfg_path = Path(args.config)
    mgr = MemoryManager(cfg_path, host=args.host, port=args.port)
    atexit.register(mgr.shutdown)
    host = mgr.host
    port = int(mgr.port)
    sg.require_port_free(port, "memory service", host)
    server = sg.LocalHTTPServer((host, port), make_handler(mgr))
    server.daemon_threads = True
    mgr.log(f"Bubba memory service listening on http://{host}:{port} data={mgr.db_path}")
    print(json.dumps({"service": mgr.svc["name"], "host": host, "port": port,
                      "database": str(mgr.db_path), "tiers": [t for t, _d in TIERS],
                      "models": {k: {"alias": m["alias"], "port": m["port"]} for k, m in mgr.models.items()}},
                     ensure_ascii=False), flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        mgr.shutdown()
        mgr.log("Bubba memory service stopped")


if __name__ == "__main__":
    main()
