#!/usr/bin/env python3
"""Coding workspace backend for the local BubbaAI website (pass 98).

A project is a folder on disk plus one record in website/data/coding/projects.json
(inside data_dir, never served). Per-project state (open tabs, active tab, sidebar
width, sidebar collapsed, hidden-file toggle, memory fact id) lives in
website/data/coding/state/<id>.json, outside the user's project folder.

File safety on every file endpoint:
  - a relative path is checked segment by segment: no null byte, no drive letter,
    no leading slash, no '..' segment, no ':' or characters that are illegal on Windows;
  - the joined path is resolved with os.path.realpath and must stay inside the
    project root; a symlink that points outside the project is refused;
  - no artificial size caps (pass 99b): read and write handle a file of any size,
    the tree lists every entry, content search returns every match and snapshots
    store the whole before and after text. Every size, count and timeout number
    lives in config/coding.json (0 = no limit). A write is refused only when the
    target drive does not have enough free space, and files must be UTF-8 text;
  - the model reads a huge file in pages (offset and limit in lines) with the
    file_info and search_in_file tools, so one giant read is never needed;
  - there is no command execution here. Content search runs ripgrep only when it
    is on PATH, as a subprocess with an argument list (never a shell string), and
    falls back to a pure Python scan.

Per-project memory: BUBBA.md in the project root. Saving it through the memory
endpoint writes one memory row with the file text as evidence through the memory
service HTTP tools (POST <memory>/tools/memory_save or /tools/memory_update)
under the session label "project:<project id>". This module never writes the
memory database directly. Pass 98 only stores the row.
"""
import codecs
import difflib
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime
from pathlib import Path

import do_not_touch as dnt

VERSION = 1
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "coding.json"
# Every byte-size, count and timeout number for the coding workspace lives in
# config/coding.json. Change them there. 0 means no limit.
CODING_DEFAULTS = {
    "maxReadBytes": 0,
    "maxWriteBytes": 0,
    "maxContentFileBytes": 0,
    "maxTreeEntries": 0,
    "maxSearchHits": 0,
    "maxFileSearchResults": 0,
    "maxSnapshotBytes": 0,
    "maxSnippetChars": 2000,
    "modelReadWindowLines": 400,
    "modelSearchContextLines": 2,
    "modelSearchMaxHits": 0,
    "modelListMaxEntries": 0,
    "maxBodyBytes": 2_147_483_648,
    "writeRouteTimeoutS": 3600,
    "minFreeBytesReserve": 16_777_216,
    "missionSoftCapSteps": 30,
    "missionExtraSteps": 15,
    "missionHardCapSteps": 60,
    "missionCallTimeoutS": 600,
    "missionMaxSeconds": 14400,
    "missionPollS": 0.25,
}
# Pass 100a: approval modes and thinking tiers. These live in config/coding.json too.
ACCEPTANCE_MODES = ("ask", "ask_once", "auto")
DEFAULT_ACCEPTANCE_MODE = "ask"
DEFAULT_THINKING_MODE = "medium"
THINKING_TIER_DEFAULTS = {
    "low": {"rounds": 2, "maxTokens": 512, "historyMessages": 4, "memoryWidth": 3, "graphWidth": 2,
            "graphHops": 1, "selfCheck": False, "reviewPass": False, "memoryAndGraph": False,
            "ourStackOnly": False},
    "medium": {"rounds": 4, "maxTokens": 1024, "historyMessages": 8, "memoryWidth": 5, "graphWidth": 3,
               "graphHops": 1, "selfCheck": False, "reviewPass": False, "memoryAndGraph": False,
               "ourStackOnly": False},
    "high": {"rounds": 6, "maxTokens": 1536, "historyMessages": 12, "memoryWidth": 8, "graphWidth": 4,
             "graphHops": 2, "selfCheck": False, "reviewPass": False, "memoryAndGraph": False,
             "ourStackOnly": False},
    "ultra": {"rounds": 10, "maxTokens": 2048, "historyMessages": 16, "memoryWidth": 10, "graphWidth": 5,
              "graphHops": 2, "selfCheck": True, "reviewPass": False, "memoryAndGraph": True,
              "ourStackOnly": False},
    "bubba": {"rounds": 16, "maxTokens": 4096, "historyMessages": 20, "memoryWidth": 12, "graphWidth": 5,
              "graphHops": 3, "selfCheck": True, "reviewPass": True, "memoryAndGraph": True,
              "ourStackOnly": True},
}
THINKING_INT_KEYS = ("rounds", "maxTokens", "historyMessages", "memoryWidth", "graphWidth", "graphHops")
THINKING_BOOL_KEYS = ("selfCheck", "reviewPass", "memoryAndGraph", "ourStackOnly")


def load_coding_config(path=None):
    """Read config/coding.json. Missing or bad values fall back to the defaults."""
    cfg = dict(CODING_DEFAULTS)
    cfg["defaultAcceptanceMode"] = DEFAULT_ACCEPTANCE_MODE
    cfg["defaultThinkingMode"] = DEFAULT_THINKING_MODE
    cfg["thinkingTiers"] = json.loads(json.dumps(THINKING_TIER_DEFAULTS))
    cfg_path = Path(path) if path else CONFIG_PATH
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key, default in CODING_DEFAULTS.items():
                val = raw.get(key)
                if isinstance(val, bool) or not isinstance(val, (int, float)) or val < 0:
                    continue
                cfg[key] = int(val) if isinstance(default, int) else float(val)
            acc = raw.get("defaultAcceptanceMode")
            if isinstance(acc, str) and acc.strip() in ACCEPTANCE_MODES:
                cfg["defaultAcceptanceMode"] = acc.strip()
            th = raw.get("defaultThinkingMode")
            if isinstance(th, str) and th.strip().lower() in THINKING_TIER_DEFAULTS:
                cfg["defaultThinkingMode"] = th.strip().lower()
            tiers_in = raw.get("thinkingTiers")
            if isinstance(tiers_in, dict):
                for tkey, tdef in THINKING_TIER_DEFAULTS.items():
                    row = tiers_in.get(tkey)
                    if not isinstance(row, dict):
                        continue
                    for k in THINKING_INT_KEYS:
                        v = row.get(k)
                        if isinstance(v, int) and not isinstance(v, bool) and v > 0:
                            cfg["thinkingTiers"][tkey][k] = v
                    for k in THINKING_BOOL_KEYS:
                        v = row.get(k)
                        if isinstance(v, bool):
                            cfg["thinkingTiers"][tkey][k] = v
    except Exception:
        pass
    return cfg


CODING_CONFIG = load_coding_config()
READ_MAX_BYTES = CODING_CONFIG["maxReadBytes"]
WRITE_MAX_BYTES = CODING_CONFIG["maxWriteBytes"]
CONTENT_FILE_MAX_BYTES = CODING_CONFIG["maxContentFileBytes"]
TREE_MAX_ENTRIES = CODING_CONFIG["maxTreeEntries"]
SEARCH_MAX_HITS = CODING_CONFIG["maxSearchHits"]
FILE_SEARCH_MAX = CODING_CONFIG["maxFileSearchResults"]
CHANGE_SNAPSHOT_MAX_BYTES = CODING_CONFIG["maxSnapshotBytes"]
MAX_SNIPPET_CHARS = CODING_CONFIG["maxSnippetChars"]
MODEL_READ_WINDOW_LINES = CODING_CONFIG["modelReadWindowLines"]
MODEL_SEARCH_CONTEXT_LINES = CODING_CONFIG["modelSearchContextLines"]
TOOL_SEARCH_MAX_HITS = CODING_CONFIG["modelSearchMaxHits"]
TOOL_LIST_MAX = CODING_CONFIG["modelListMaxEntries"]
MAX_BODY_BYTES = CODING_CONFIG["maxBodyBytes"]
WRITE_ROUTE_TIMEOUT_S = CODING_CONFIG["writeRouteTimeoutS"]
MIN_FREE_BYTES_RESERVE = CODING_CONFIG["minFreeBytesReserve"]
DEFAULT_ACCEPTANCE_MODE = CODING_CONFIG["defaultAcceptanceMode"]
DEFAULT_THINKING_MODE = CODING_CONFIG["defaultThinkingMode"]
THINKING_TIERS = CODING_CONFIG["thinkingTiers"]
# Pass 100b: long mission budgets (config/coding.json).
MISSION_SOFT_CAP_STEPS = CODING_CONFIG["missionSoftCapSteps"]
MISSION_EXTRA_STEPS = CODING_CONFIG["missionExtraSteps"]
MISSION_HARD_CAP_STEPS = CODING_CONFIG["missionHardCapSteps"]
MISSION_CALL_TIMEOUT_S = CODING_CONFIG["missionCallTimeoutS"]
MISSION_MAX_SECONDS = CODING_CONFIG["missionMaxSeconds"]
MISSION_POLL_S = CODING_CONFIG["missionPollS"]


def thinking_tier(mode):
    """Budget dict for one thinking tier (read from config/coding.json at import)."""
    key = str(mode or "").strip().lower()
    if key not in THINKING_TIERS:
        raise ValueError("thinking must be one of: " + ", ".join(THINKING_TIERS))
    return dict(THINKING_TIERS[key])


MEMORY_FILENAME = "BUBBA.md"
MEMORY_TEXT_MAX = 8_000             # memory service raw text cap
MEMORY_FACT_MAX = 2_000             # memory service fact cap
MEMORY_SOURCE = "coding-memory"
# Coding prompt context caps (sized for the model context; not workspace file caps).
CONTEXT_OPEN_FILE_MAX_CHARS = 12_000     # open file text put into the coding prompt
CONTEXT_SELECTION_MAX_CHARS = 4_000      # selected lines put into the coding prompt
CONTEXT_MEMORY_MAX_CHARS = 4_000         # BUBBA.md text put into the coding prompt
FILE_TOOL_NAMES = ("list_files", "read_file", "file_info", "search_in_file", "search_files",
                   "write_file", "edit_file", "create_folder", "rename_file", "delete_file")
# Pass 100b: check steps and missions run these tools read-only; no file can change.
READ_ONLY_FILE_TOOLS = ("list_files", "read_file", "file_info", "search_in_file", "search_files")
LIMIT_KEYS = {
    "readBytes": "maxReadBytes", "writeBytes": "maxWriteBytes",
    "contentFileBytes": "maxContentFileBytes", "treeEntries": "maxTreeEntries",
    "searchHits": "maxSearchHits", "fileSearchResults": "maxFileSearchResults",
    "snapshotBytes": "maxSnapshotBytes", "bodyBytes": "maxBodyBytes",
    "writeRouteTimeoutS": "writeRouteTimeoutS",
}


def over_limit(size, limit):
    """True when a limit is set (not 0) and size is over it. 0 means no limit."""
    return bool(limit) and size > limit


def disk_free_bytes(path):
    """Free bytes on the drive that holds path (test seam: replace this function)."""
    probe = Path(str(path))
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        return shutil.disk_usage(str(probe)).free
    except OSError:
        return None


def utf8_size(text):
    """UTF-8 byte size of a text string without one giant encoded copy."""
    total = 0
    step = 1 << 20
    for i in range(0, len(text), step):
        total += len(text[i:i + step].encode("utf-8"))
    return total


class _ToolStopped(Exception):
    """Raised inside a file tool when the user pressed Stop before the change landed."""


def _is_cancelled(cancel):
    return bool(cancel is not None and getattr(cancel, "is_set", lambda: False)())


def _stopped_tool_result():
    return {"ok": False, "stopped": True, "error": "stopped by you before the file was changed"}


def write_text_stream(path, text):
    """Write text to path in chunks and return its UTF-8 byte size."""
    step = 1 << 20
    with open(path, "w", encoding="utf-8", newline="") as fh:
        for i in range(0, len(text), step):
            fh.write(text[i:i + step])
    return os.path.getsize(str(path))


def write_bytes_stream(path, text):
    """Write the UTF-8 bytes of text to path in chunks and return (size, sha256 hex)."""
    step = 1 << 20
    digest = hashlib.sha256()
    total = 0
    with open(path, "wb") as fh:
        for i in range(0, len(text), step):
            chunk = text[i:i + step].encode("utf-8")
            fh.write(chunk)
            digest.update(chunk)
            total += len(chunk)
    return total, digest.hexdigest()


def sha256_text(text):
    """SHA-256 hex of the UTF-8 bytes of text, chunked."""
    digest = hashlib.sha256()
    step = 1 << 20
    for i in range(0, len(text), step):
        digest.update(text[i:i + step].encode("utf-8"))
    return digest.hexdigest()
IGNORED_DIRS = ("node_modules", ".git", "__pycache__", ".venv")
STATE_DEFAULT = {"openTabs": [], "active": "", "sidebarWidth": 260, "sidebarCollapsed": False,
                 "showHidden": False, "memoryFactId": None, "chatWidth": 420}
MEMORY_TEMPLATE = (
    "# Project memory\n"
    "\n"
    "This file is the short memory of this project for Bubba.\n"
    "Bubba reads it before helping with this project.\n"
    "Write facts here that a new helper must know: what the project is, how to run it, and what to keep unchanged.\n"
)
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
BAD_NAME_CHARS = set('<>:"/\\|?*')
PROJECT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DRIVE_RE = re.compile(r"^[A-Za-z]:")
RG_TIMEOUT_S = 20.0
RG_OVERRIDE = None  # test seam: force a ripgrep path (None = look on PATH)

TYPE_LABELS = {
    ".py": "Python", ".pyw": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".json": "JSON", ".jsonl": "JSON lines",
    ".md": "Markdown", ".markdown": "Markdown", ".txt": "Text", ".html": "HTML", ".htm": "HTML",
    ".css": "CSS", ".svg": "SVG", ".xml": "XML", ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML",
    ".ini": "INI", ".cfg": "Config", ".sh": "Shell script", ".cmd": "Command script", ".bat": "Command script",
    ".ps1": "PowerShell script", ".sql": "SQL", ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++",
    ".cs": "C#", ".java": "Java", ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".lua": "Lua",
}


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def clip_text(text, n):
    text = str(text or "")
    if len(text) <= n:
        return text
    return text[: max(0, n - 3)] + "..."


def file_type_label(path):
    ext = os.path.splitext(str(path))[1].lower()
    return TYPE_LABELS.get(ext, "Text" if ext else "File")


def validate_name(name, label="name"):
    """Validate one file or folder name (single path segment) for Windows."""
    if not isinstance(name, str):
        raise ValueError(f"{label} must be a text string")
    if not name.strip():
        raise ValueError(f"{label} is required")
    if name in (".", "..") or ".." in name:
        raise ValueError(f"{label} must not contain ..")
    if len(name) > 120:
        raise ValueError(f"{label} is too long (max 120 characters)")
    if name != name.strip():
        raise ValueError(f"{label} must not start or end with a space")
    if name.endswith("."):
        raise ValueError(f"{label} must not end with a dot")
    for ch in name:
        code = ord(ch)
        if code < 32:
            raise ValueError(f"{label} must not contain control characters")
        if ch in BAD_NAME_CHARS:
            raise ValueError(f"{label} must not contain the character {ch} (not allowed on Windows)")
    base = name.split(".", 1)[0].upper()
    if base in RESERVED_NAMES:
        raise ValueError(f"{label} must not be a reserved Windows name: {name}")
    return name


def split_globs(text):
    """Split a glob list on commas/newlines outside braces; keep {a,b} groups whole."""
    if text is None:
        return []
    if not isinstance(text, str):
        raise ValueError("globs must be text")
    out, buf, depth = [], [], 0
    for ch in text:
        if ch == "{":
            depth += 1
            buf.append(ch)
        elif ch == "}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch in ",\n" and depth == 0:
            item = "".join(buf).strip()
            if item:
                out.append(item)
            buf = []
        else:
            buf.append(ch)
    item = "".join(buf).strip()
    if item:
        out.append(item)
    return out[:20]


def glob_to_regex(glob):
    """Translate one glob: * inside a folder, ** across folders, ? one char, {a,b} groups."""
    g = str(glob).replace("\\", "/").strip()
    out, i = [], 0
    while i < len(g):
        c = g[i]
        if c == "*":
            if i + 1 < len(g) and g[i + 1] == "*":
                if i + 2 < len(g) and g[i + 2] == "/":
                    out.append("(?:.*/)?")
                    i += 3
                    continue
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
            i += 1
            continue
        if c == "?":
            out.append("[^/]")
            i += 1
            continue
        if c == "{":
            j = g.find("}", i)
            if j > i:
                alts = [re.escape(a) for a in g[i + 1:j].split(",")]
                out.append("(?:" + "|".join(alts) + ")")
                i = j + 1
                continue
        out.append(re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$", re.I)


def glob_matches(rel_path, compiled_glob, raw_glob):
    rel = rel_path.replace("\\", "/")
    if "/" in str(raw_glob).replace("\\", "/"):
        return bool(compiled_glob.match(rel))
    return bool(compiled_glob.match(rel.rsplit("/", 1)[-1]))


def fuzzy_score(query, path):
    """Score a relative path against a query. Returns (score, [matched char indexes])."""
    q = str(query or "").lower()
    p = str(path or "").lower()
    if not q or not p:
        return 0, []
    base = p.rsplit("/", 1)[-1]
    if q == p:
        return 2000, list(range(len(p)))
    if q == base:
        return 1800, list(range(len(p) - len(base), len(p)))
    idx = base.find(q)
    if idx >= 0:
        start = len(p) - len(base) + idx
        score = 1300 - idx + (60 if idx == 0 else 0)
        return score, list(range(start, start + len(q)))
    idx = p.find(q)
    if idx >= 0:
        bonus = 120 if idx == 0 or p[idx - 1] in "/._- " else 0
        return 900 - idx + bonus, list(range(idx, idx + len(q)))
    score, pos, pi, prev = 0, [], 0, -2
    base_start = len(p) - len(base)
    for ch in q:
        found = -1
        while pi < len(p):
            if p[pi] == ch:
                found = pi
                break
            pi += 1
        if found < 0:
            return 0, []
        add = 10
        if found == prev + 1:
            add += 18
        if found == 0 or p[found - 1] in "/._- ":
            add += 14
        if "/" not in q and found >= base_start:
            add += 6
        score += add
        pos.append(found)
        prev = found
        pi = found + 1
    return 100 + score + (40 if len(q) == len(p) else 0), pos


def rg_args(rg_path, query, regex, case_sensitive, include, exclude):
    """Argument list for ripgrep (never a shell string)."""
    args = [str(rg_path), "--no-config", "--no-heading", "--line-number", "--column", "--color", "never",
            "--no-messages"]
    if CONTENT_FILE_MAX_BYTES:
        args += ["--max-filesize", str(CONTENT_FILE_MAX_BYTES)]
    if not case_sensitive:
        args.append("-i")
    if not regex:
        args.append("-F")
    for ig in IGNORED_DIRS:
        args += ["-g", f"!**/{ig}/**", "-g", f"!{ig}/**"]
    for g in include:
        args += ["-g", g]
    for g in exclude:
        args += ["-g", "!" + g]
    args += ["--", query, "."]
    return args


FILE_TOOLS = [
    {"type": "function", "function": {
        "name": "list_files",
        "description": "List files and folders inside the project folder. Folders end with a slash. Ignored folders are skipped.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Optional folder path relative to the project root. Empty lists the whole project."}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read lines of one text file inside the project folder. Returns a page of lines and says which lines of the file these are. Use offset and limit (in lines) to read the next page of a huge file. Without offset it starts at line 1 and returns a window of lines.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root, for example src/app.py."},
            "offset": {"type": "integer", "description": "Optional first line to return, starting at 1. Default 1."},
            "limit": {"type": "integer", "description": "Optional number of lines to return. Default is one model read window."},
            "start_line": {"type": "integer", "description": "Optional alias for offset (first line, 1-based)."},
            "end_line": {"type": "integer", "description": "Optional last line to return (with start_line)."}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "file_info",
        "description": "Report the size in bytes, the line count and the language guess of one file inside the project folder, without reading its whole text.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root."}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search_in_file",
        "description": "Find lines in one file inside the project folder. Returns line numbers, the matching line and a few lines of context around each match. Good for a huge file.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root."},
            "pattern": {"type": "string", "description": "Text (or a regular expression when regex is true) to find."},
            "regex": {"type": "boolean", "description": "Optional: treat pattern as a regular expression."},
            "case_sensitive": {"type": "boolean", "description": "Optional: match case."},
            "context": {"type": "integer", "description": "Optional number of context lines before and after each match. Default 2."}},
            "required": ["path", "pattern"]}}},
    {"type": "function", "function": {
        "name": "search_files",
        "description": "Search text inside the project files. Returns matching lines with path and line number.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Plain text to find."},
            "include": {"type": "string", "description": "Optional comma separated file patterns, for example *.py, src/**"},
            "exclude": {"type": "string", "description": "Optional comma separated file patterns to skip."}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Write the whole text of one file inside the project folder. Makes the file if it is missing. Every write is recorded in the Change log with Keep and Undo.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root."},
            "content": {"type": "string", "description": "The full new text of the file."}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace one exact piece of text in a file inside the project folder. The old text must match exactly once. Every edit is recorded in the Change log with Keep and Undo.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root."},
            "old_text": {"type": "string", "description": "The exact text to replace. Include surrounding lines so it matches once."},
            "new_text": {"type": "string", "description": "The text to put in its place."}},
            "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "create_folder",
        "description": "Create a folder inside the project folder. Parent folders are made if needed.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Folder path relative to the project root."}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "rename_file",
        "description": "Rename or move one file or folder inside the project folder. Give the current path and the new path. The new path must not exist yet. Recorded in the Change log with Keep and Undo.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Current file or folder path relative to the project root."},
            "new_path": {"type": "string", "description": "New file or folder path relative to the project root."}},
            "required": ["path", "new_path"]}}},
    {"type": "function", "function": {
        "name": "delete_file",
        "description": "Delete one text file inside the project folder. Recorded in the Change log with Keep and Undo; Undo restores the whole text.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File path relative to the project root."}},
            "required": ["path"]}}},
]


def diff_line_counts(before, after):
    """Return (added, removed) line counts between two texts (fast path for huge files)."""
    before_s = str(before or "")
    after_s = str(after or "")
    a = before_s.splitlines()
    b = after_s.splitlines()
    if len(a) + len(b) > 40_000 or len(before_s) + len(after_s) > 8_000_000:
        # Huge file: trim the common prefix and suffix lines instead of a full matcher.
        pre = 0
        while pre < len(a) and pre < len(b) and a[pre] == b[pre]:
            pre += 1
        suf = 0
        while suf < len(a) - pre and suf < len(b) - pre and a[len(a) - 1 - suf] == b[len(b) - 1 - suf]:
            suf += 1
        return len(b) - pre - suf, len(a) - pre - suf
    added = removed = 0
    sm = difflib.SequenceMatcher(None, a, b)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return added, removed


class CodingWorkspace:
    """Projects, file tree, file read/write, search and per-project memory."""

    def __init__(self, root, data_dir, memory_url, log=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.coding_dir = self.data_dir / "coding"
        self.projects_file = self.coding_dir / "projects.json"
        self.state_dir = self.coding_dir / "state"
        self.chat_dir = self.coding_dir / "chat"
        self.changes_dir = self.coding_dir / "changes"
        self.tmp_dir = self.coding_dir / "tmp"
        self._memory_url = memory_url if callable(memory_url) else (lambda: str(memory_url))
        self._log = log or (lambda msg: None)
        self._lock = threading.RLock()
        # Pass 104: FreeDive approval hooks set by the website service.
        self.freedive_apply = None
        self.freedive_undo = None
        # Pass 110b: built-in do-not-touch guard before every file action.
        self.guard = dnt.DoNotTouchGuard(
            root=self.root,
            defaults_path=dnt.defaults_path_for(self.root),
            owner_path=self.root / "config" / "computer-scope.json",
            log_path=self.data_dir / "safety" / "do-not-touch-log.jsonl")

    # ---------- storage helpers ----------

    def _load_projects(self):
        if not self.projects_file.is_file():
            return []
        try:
            data = json.loads(self.projects_file.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = data.get("projects") if isinstance(data, dict) else None
        return [r for r in rows if isinstance(r, dict) and r.get("id") and r.get("path")] if isinstance(rows, list) else []

    def _save_projects(self, rows):
        self.coding_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.projects_file.with_name(self.projects_file.name + f".tmp-{os.getpid()}-{secrets.token_hex(3)}")
        tmp.write_text(json.dumps({"version": VERSION, "projects": rows}, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8")
        os.replace(tmp, self.projects_file)

    def _state_path(self, project_id):
        return self.state_dir / f"{project_id}.json"

    def _read_state(self, project_id):
        out = dict(STATE_DEFAULT)
        out["openTabs"] = []
        p = self._state_path(project_id)
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    out.update(data)
            except Exception:
                pass
        return out

    def _write_state(self, project_id, state):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        p = self._state_path(project_id)
        tmp = p.with_name(p.name + f".tmp-{os.getpid()}-{secrets.token_hex(3)}")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)

    def _new_project_id(self, name, rows, path=None):
        base = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:24] or "project"
        if path:
            tail = os.path.basename(os.path.normpath(path)).lower()
            base = re.sub(r"[^a-z0-9]+", "-", tail).strip("-")[:24] or base
        taken = {str(r.get("id")) for r in rows}
        for _ in range(50):
            cand = f"{base}-{secrets.token_hex(3)}"
            if cand not in taken and PROJECT_ID_RE.match(cand):
                return cand
        return f"p-{secrets.token_hex(6)}"

    def _project(self, project_id):
        if not isinstance(project_id, str) or not PROJECT_ID_RE.match(project_id):
            raise ValueError("project id is not valid")
        for rec in self._load_projects():
            if rec.get("id") == project_id:
                return rec
        raise ValueError(f"project not found: {project_id}")

    def _project_root(self, project):
        root = Path(str(project["path"]))
        if not root.is_dir():
            raise ValueError(f"project folder is missing on disk: {root}")
        real_root = Path(os.path.realpath(str(root)))
        dec = self.guard.check_path(str(real_root), action="open project folder", feature="Coding")
        if dec.blocked:
            raise ValueError(dec.message)
        return real_root

    # ---------- path safety ----------

    @staticmethod
    def _entry_is_link(entry):
        """True for a symlink or an NTFS junction (both can point out of the project)."""
        try:
            if entry.is_symlink():
                return True
            if hasattr(entry, "is_junction") and entry.is_junction():
                return True
        except OSError:
            return False
        return False

    @staticmethod
    def _inside(path_str, root_str):
        try:
            p = os.path.normcase(os.path.realpath(str(path_str)))
            r = os.path.normcase(os.path.realpath(str(root_str)))
        except Exception:
            return False
        return p == r or p.startswith(r + os.sep)

    def _rel_parts(self, rel, allow_root=False):
        if not isinstance(rel, str):
            raise ValueError("path must be a text string")
        if "\x00" in rel:
            raise ValueError("path must not hold null bytes")
        if len(rel) > 4000:
            raise ValueError("path is too long")
        s = rel.replace("\\", "/")
        if s.startswith("/") or s.startswith("//"):
            raise ValueError(f"path must be relative to the project folder: {rel}")
        if DRIVE_RE.match(s):
            raise ValueError(f"path must not be an absolute path: {rel}")
        parts = [p for p in s.split("/") if p not in ("", ".")]
        if ".." in parts:
            raise ValueError(f"path must not contain ..: {rel}")
        for seg in parts:
            if ":" in seg:
                raise ValueError(f"path must not hold a drive letter or colon: {rel}")
            if ord(seg[0]) < 32:
                raise ValueError("path must not hold control characters")
            if seg != seg.rstrip(" ."):
                raise ValueError(f"path segment must not end with a dot or space: {rel}")
            if seg.split(".", 1)[0].upper() in RESERVED_NAMES and seg not in IGNORED_DIRS:
                raise ValueError(f"path uses a reserved Windows name: {seg}")
        if not parts and not allow_root:
            raise ValueError("path is required")
        return parts

    def _resolve(self, project, rel, allow_root=False):
        """Return (lexical Path, real Path, normalised relative path)."""
        root = self._project_root(project)
        parts = self._rel_parts(rel, allow_root=allow_root)
        lexical = root.joinpath(*parts) if parts else root
        real_str = os.path.realpath(str(lexical))
        if not self._inside(real_str, str(root)):
            raise ValueError(f"path is outside the project folder: {rel}")
        # Pass 110b: check the raw path, the real path and any link target before the action.
        for check in (str(lexical), str(real_str)):
            dec = self.guard.check_path(check, action="access file", feature="Coding")
            if dec.blocked:
                raise ValueError(dec.message)
        # A parent segment that is a symlink leaving the project is caught by the realpath check above.
        return lexical, Path(real_str), "/".join(parts)

    # ---------- projects ----------

    def list_projects(self):
        with self._lock:
            rows = self._load_projects()
            # Pass 142g: pinned folders sit at the top in the order they were pinned.
            pinned_rows = sorted([r for r in rows if r.get("pinned")],
                                 key=lambda r: (int(r.get("pinnedOrder") or 1000000000),
                                                str(r.get("pinnedAt") or "")))
            other_rows = sorted([r for r in rows if not r.get("pinned")],
                                key=lambda r: str(r.get("lastOpenedAt") or ""), reverse=True)
            rows = pinned_rows + other_rows
            out = []
            for r in rows:
                item = self._public_project(r)
                out.append(item)
            return {"ok": True, "projects": out, "count": len(out),
                    "limits": {"readBytes": READ_MAX_BYTES, "writeBytes": WRITE_MAX_BYTES,
                               "treeEntries": TREE_MAX_ENTRIES, "searchHits": SEARCH_MAX_HITS,
                               "fileSearchResults": FILE_SEARCH_MAX, "contentFileBytes": CONTENT_FILE_MAX_BYTES,
                               "snapshotBytes": CHANGE_SNAPSHOT_MAX_BYTES, "bodyBytes": MAX_BODY_BYTES,
                               "writeRouteTimeoutS": WRITE_ROUTE_TIMEOUT_S,
                               "noLimitValue": 0, "config": "config/coding.json"},
                    "ignoredDirs": list(IGNORED_DIRS)}

    def _write_memory_template(self, root, strict=True):
        target = root / MEMORY_FILENAME
        if not target.exists():
            try:
                target.write_text(MEMORY_TEMPLATE, encoding="utf-8")
            except OSError:
                if strict:
                    raise
                return False
            return True
        return False

    def create_project(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        name = validate_name(body.get("name"), "project name")
        parent = body.get("parent")
        if not isinstance(parent, str) or not parent.strip():
            raise ValueError("parent folder is required")
        if "\x00" in parent or len(parent) > 4000:
            raise ValueError("parent folder path is not valid")
        if parent.startswith("\\\\") or parent.startswith("//"):
            raise ValueError("parent folder must be a local folder, not a network path")
        parent_path = Path(parent.strip())
        if not parent_path.is_absolute():
            raise ValueError("parent folder must be a full path")
        if not parent_path.exists() or not parent_path.is_dir():
            raise ValueError(f"parent folder does not exist: {parent_path}")
        parent_real = Path(os.path.realpath(str(parent_path)))
        target = parent_real / name
        if not self._inside(str(target), str(parent_real)):
            raise ValueError("new project folder must stay inside the parent folder")
        # Pass 118: refuse a protected parent before creating any folder or record.
        for check in (str(parent_real), str(target)):
            dec = self.guard.check_path(check, action="create project", feature="Coding")
            if dec.blocked:
                raise ValueError("This folder is protected (do-not-touch rule " + str(dec.rule_id)
                                 + "). Pick another parent folder.")
        with self._lock:
            rows = self._load_projects()
            if os.path.exists(target):
                raise ValueError(f"a folder with that name already exists here: {target}")
            for rec in rows:
                if os.path.normcase(os.path.realpath(str(rec.get("path") or ""))) == os.path.normcase(str(target)):
                    raise ValueError(f"that folder is already a project: {rec.get('name')}")
            created_dir = False
            try:
                os.mkdir(target)
                created_dir = True
                self._write_memory_template(target)
                ts = now_iso()
                rec = {"id": self._new_project_id(name, rows), "name": name, "path": str(target),
                       "createdAt": ts, "lastOpenedAt": ts, "memoryFile": MEMORY_FILENAME}
                rows.append(rec)
                self._save_projects(rows)
            except Exception:
                if created_dir:
                    shutil.rmtree(target, ignore_errors=True)
                raise
            self._write_state(rec["id"], dict(STATE_DEFAULT))
            self._log(f"coding project created id={rec['id']} path={target}")
            return {"ok": True, "project": self._public_project(rec), "created": True}

    def _public_project(self, rec):
        p = Path(str(rec.get("path") or ""))
        item = {k: rec.get(k) for k in ("id", "name", "path", "createdAt", "lastOpenedAt", "memoryFile")}
        item["exists"] = p.is_dir()
        item["memoryExists"] = (p / MEMORY_FILENAME).is_file() if p.is_dir() else False
        item["pinned"] = bool(rec.get("pinned"))
        if rec.get("pinnedAt"):
            item["pinnedAt"] = rec.get("pinnedAt")
        return item

    def pin_project(self, body):
        """Pass 142g: pin or unpin one folder/project record on disk."""
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = body.get("id")
        if not isinstance(pid, str) or not pid.strip():
            raise ValueError("project id is required")
        pid = pid.strip()
        pinned = body.get("pinned")
        if not isinstance(pinned, bool):
            raise ValueError("pinned must be true or false")
        with self._lock:
            rows = self._load_projects()
            rec = next((r for r in rows if r.get("id") == pid), None)
            if rec is None:
                raise ValueError(f"project not found: {pid}")
            if pinned:
                if not rec.get("pinned"):
                    orders = [int(r.get("pinnedOrder") or 0) for r in rows if r.get("pinned")]
                    rec["pinned"] = True
                    rec["pinnedAt"] = now_iso()
                    rec["pinnedOrder"] = (max(orders) + 1) if orders else 1
            else:
                rec.pop("pinned", None)
                rec.pop("pinnedAt", None)
                rec.pop("pinnedOrder", None)
            self._save_projects(rows)
            self._log(f"coding project pin id={pid} pinned={pinned}")
            return {"ok": True, "project": self._public_project(rec), "pinned": pinned}

    def open_project(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        raw = body.get("path")
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("folder path is required")
        if "\x00" in raw or len(raw) > 4000:
            raise ValueError("folder path is not valid")
        if raw.startswith("\\\\") or raw.startswith("//"):
            raise ValueError("folder must be a local folder, not a network path")
        path = Path(raw.strip())
        if not path.is_absolute():
            raise ValueError("folder path must be a full path")
        if not path.exists() or not path.is_dir():
            raise ValueError(f"folder does not exist: {path}")
        canon = str(Path(os.path.realpath(str(path))))
        dec = self.guard.check_path(canon, action="open project folder", feature="Coding")
        if dec.blocked:
            raise ValueError("This folder is protected (do-not-touch rule " + str(dec.rule_id)
                             + "). Pick another folder.")
        with self._lock:
            rows = self._load_projects()
            ts = now_iso()
            for rec in rows:
                rec_real = os.path.realpath(str(rec.get("path") or ""))
                if os.path.normcase(rec_real) == os.path.normcase(canon):
                    rec["lastOpenedAt"] = ts
                    self._save_projects(rows)
                    made = self._write_memory_template(Path(canon), strict=False)
                    self._log(f"coding project reopened id={rec['id']} path={canon}")
                    return {"ok": True, "project": self._public_project(rec), "created": False,
                            "reopened": True, "memoryCreated": made}
            name = os.path.basename(canon) or "project"
            made = self._write_memory_template(Path(canon), strict=False)
            rec = {"id": self._new_project_id(name, rows, path=canon), "name": name, "path": canon,
                   "createdAt": ts, "lastOpenedAt": ts, "memoryFile": MEMORY_FILENAME}
            rows.append(rec)
            self._save_projects(rows)
            self._write_state(rec["id"], dict(STATE_DEFAULT))
            self._log(f"coding project opened id={rec['id']} path={canon}")
            return {"ok": True, "project": self._public_project(rec), "created": True,
                    "reopened": False, "memoryCreated": made}

    def forget_project(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = body.get("id")
        with self._lock:
            rows = self._load_projects()
            keep = [r for r in rows if r.get("id") != pid]
            if len(keep) == len(rows):
                raise ValueError(f"project not found: {pid}")
            self._save_projects(keep)
            try:
                self._state_path(str(pid)).unlink(missing_ok=True)
            except Exception:
                pass
            self._log(f"coding project forgotten id={pid}")
            return {"ok": True, "forgotten": pid,
                    "note": "Project removed from the list. The folder and its files were not touched."}

    # ---------- tree ----------

    def _tree_walk(self, root_real, dir_path, prefix, show_hidden, budget):
        nodes = []
        try:
            entries = list(os.scandir(str(dir_path)))
        except OSError:
            return nodes
        entries.sort(key=lambda e: (not e.is_dir(), e.name.lower()))
        for entry in entries:
            name = entry.name
            hidden = name.startswith(".")
            if hidden and not show_hidden:
                continue
            if over_limit(budget["count"] + 1, TREE_MAX_ENTRIES):
                budget["truncated"] = True
                break
            budget["count"] += 1
            rel = f"{prefix}/{name}" if prefix else name
            is_link = self._entry_is_link(entry)
            try:
                if is_link:
                    real = os.path.realpath(entry.path)
                    if not self._inside(real, str(root_real)):
                        continue
                    if os.path.isdir(real):
                        nodes.append({"name": name, "path": rel, "type": "dir", "hidden": hidden,
                                      "ignored": False, "link": True, "children": []})
                    else:
                        size = os.path.getsize(real) if os.path.exists(real) else 0
                        nodes.append({"name": name, "path": rel, "type": "file", "hidden": hidden,
                                      "link": True, "size": size})
                    continue
                if entry.is_dir(follow_symlinks=False):
                    ignored = name in IGNORED_DIRS
                    node = {"name": name, "path": rel, "type": "dir", "hidden": hidden,
                            "ignored": ignored, "link": False, "children": []}
                    if not ignored and budget.get("depth", 0) < 40:
                        node["children"] = self._tree_walk_limited(root_real, Path(entry.path), rel, show_hidden, budget)
                    nodes.append(node)
                else:
                    try:
                        size = entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        size = 0
                    nodes.append({"name": name, "path": rel, "type": "file", "hidden": hidden,
                                  "link": False, "size": size})
            except OSError:
                continue
        return nodes

    def _tree_walk_limited(self, root_real, dir_path, prefix, show_hidden, budget):
        budget["depth"] = budget.get("depth", 0) + 1
        try:
            return self._tree_walk(root_real, dir_path, prefix, show_hidden, budget)
        finally:
            budget["depth"] -= 1

    def tree(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
            show_hidden = bool(body.get("showHidden"))
            budget = {"count": 0, "truncated": False, "depth": 0}
            nodes = self._tree_walk(root, root, "", show_hidden, budget)
            return {"ok": True, "project": project.get("id"), "tree": nodes, "entries": budget["count"],
                    "truncated": budget["truncated"], "showHidden": show_hidden,
                    "ignoredDirs": list(IGNORED_DIRS), "limit": TREE_MAX_ENTRIES,
                    "message": (f"Showing the first {TREE_MAX_ENTRIES} entries." if budget["truncated"] else "")}

    # ---------- files ----------

    @staticmethod
    def _decode_text(raw, rel):
        """UTF-8 text only. A binary file gets a plain refusal sentence."""
        if b"\x00" in raw[:8192]:
            raise ValueError(f"{rel} is a binary file (it holds a zero byte), not UTF-8 text, so it was not opened")
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"{rel} is not valid UTF-8 text, so it was not opened")

    @staticmethod
    def _stream_decode_text(real, rel, cancel=None):
        """Decode one file in chunks without keeping raw bytes and text at once."""
        head = b""
        dec = codecs.getincrementaldecoder("utf-8")("strict")
        parts = []
        try:
            with open(real, "rb") as fh:
                head = fh.read(8192)
                if b"\x00" in head:
                    raise ValueError(f"{rel} is a binary file (it holds a zero byte), not UTF-8 text, so it was not opened")
                fh.seek(0)
                while True:
                    if _is_cancelled(cancel):
                        raise _ToolStopped()
                    raw = fh.read(1 << 20)
                    if not raw:
                        parts.append(dec.decode(b"", True))
                        break
                    parts.append(dec.decode(raw))
        except UnicodeDecodeError:
            raise ValueError(f"{rel} is not valid UTF-8 text, so it was not opened")
        return "".join(parts)

    @staticmethod
    def _iter_text_lines(real, rel, cancel=None):
        """Yield text lines one at a time, checking Stop between chunks of lines."""
        if _is_cancelled(cancel):
            raise _ToolStopped()
        try:
            with open(real, "rb") as fh:
                head = fh.read(8192)
                if b"\x00" in head:
                    raise ValueError(f"{rel} is a binary file (it holds a zero byte), not UTF-8 text, so it was not opened")
                fh.seek(0)
                with io.TextIOWrapper(fh, encoding="utf-8", errors="strict", newline=None) as tf:
                    for lineno, line in enumerate(tf, 1):
                        if (lineno & 127) == 0 and _is_cancelled(cancel):
                            raise _ToolStopped()
                        yield line[:-1] if line.endswith("\n") else line
        except UnicodeDecodeError:
            raise ValueError(f"{rel} is not valid UTF-8 text, so it was not opened")

    @staticmethod
    def _line_range(args, total_lines):
        """Return (start_line, end_line) for an optional line range request (1-based)."""
        start_in = args.get("offset", args.get("start_line"))
        end_in = args.get("end_line")
        limit_in = args.get("limit")
        if isinstance(start_in, bool) or not isinstance(start_in, (int, float)):
            start = 1
        else:
            start = max(1, int(start_in))
        if isinstance(end_in, bool) or not isinstance(end_in, (int, float)):
            end_in = None
        if isinstance(limit_in, bool) or not isinstance(limit_in, (int, float)):
            limit_in = None
        if start > max(1, total_lines):
            return start, start - 1
        if limit_in is None and end_in is None:
            limit = MODEL_READ_WINDOW_LINES if MODEL_READ_WINDOW_LINES else max(0, total_lines)
            end = min(total_lines, start + limit - 1) if limit else total_lines
        elif limit_in is None:
            end = min(total_lines, max(start, int(end_in)))
        else:
            limit = max(0, int(limit_in))
            end = min(total_lines, start + limit - 1) if limit else start - 1
        return start, end

    def read_file(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            _lexical, real, rel = self._resolve(project, body.get("path"))
            if real.is_dir():
                raise ValueError(f"path is a folder, not a file: {rel}")
            if not real.exists():
                raise FileNotFoundError(f"file does not exist: {rel}")
            size = real.stat().st_size
            if over_limit(size, READ_MAX_BYTES):
                raise ValueError(f"file is too large to open (read limit {READ_MAX_BYTES} bytes): {rel}")
            # Optional line range: no offset sends the whole file (the old editor behaviour).
            if any(k in body for k in ("offset", "limit", "start_line", "end_line")):
                start_in = body.get("offset", body.get("start_line"))
                start_pre = max(1, int(start_in)) if isinstance(start_in, (int, float)) and not isinstance(start_in, bool) else 1
                end_in = body.get("end_line")
                limit_in = body.get("limit")
                has_limit = isinstance(limit_in, (int, float)) and not isinstance(limit_in, bool)
                has_end = isinstance(end_in, (int, float)) and not isinstance(end_in, bool)
                if has_limit:
                    lim = max(0, int(limit_in))
                    cap = start_pre + lim - 1 if lim else start_pre - 1
                elif has_end:
                    cap = max(start_pre, int(end_in))
                elif MODEL_READ_WINDOW_LINES:
                    cap = start_pre + MODEL_READ_WINDOW_LINES - 1
                else:
                    cap = None
                total = 0
                page_lines = []
                for lineno, line in enumerate(self._iter_text_lines(real, rel), 1):
                    total = lineno
                    if lineno >= start_pre and (cap is None or lineno <= cap):
                        page_lines.append(line)
                start, end = self._line_range(body, total)
                page = "\n".join(page_lines) if end >= start else ""
                return {"ok": True, "path": rel, "name": real.name, "size": size, "content": page,
                        "lines": total, "totalLines": total, "type": file_type_label(rel),
                        "readLimit": READ_MAX_BYTES, "startLine": start, "endLine": max(end, start - 1),
                        "returnedLines": max(0, end - start + 1),
                        "message": (f"lines {start}-{end} of {total}" if total else "0 lines")}
            content = self._stream_decode_text(real, rel)
            lines = content.splitlines()
            total = len(lines)
            return {"ok": True, "path": rel, "name": real.name, "size": size, "content": content,
                    "lines": total, "totalLines": total, "type": file_type_label(rel),
                    "readLimit": READ_MAX_BYTES}

    def _atomic_write(self, path, data, cancel=None):
        """Write bytes through a temp file in the same folder, then swap it in."""
        tmp = path.with_name(path.name + f".bubba-tmp-{os.getpid()}-{secrets.token_hex(4)}")
        try:
            if _is_cancelled(cancel):
                raise _ToolStopped()
            tmp.write_bytes(data)
            if _is_cancelled(cancel):
                raise _ToolStopped()
            os.replace(tmp, path)
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass

    def _atomic_write_text(self, path, text, cancel=None):
        """Stream text through a temp file in the same folder, then swap it in. Returns byte size.

        The temp file is written in chunks and Stop is checked between chunks and
        before the swap, so a stopped tool leaves the old file untouched.
        """
        tmp = path.with_name(path.name + f".bubba-tmp-{os.getpid()}-{secrets.token_hex(4)}")
        try:
            step = 1 << 20
            with open(tmp, "w", encoding="utf-8", newline="") as fh:
                for i in range(0, len(text), step):
                    if _is_cancelled(cancel):
                        raise _ToolStopped()
                    fh.write(text[i:i + step])
            if _is_cancelled(cancel):
                raise _ToolStopped()
            size = os.path.getsize(str(tmp))
            os.replace(tmp, path)
            return size
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass

    @staticmethod
    def _check_free_space(path, text, rel):
        """Refuse a write with a clear sentence when the target drive cannot fit it."""
        needed = utf8_size(text)
        free = disk_free_bytes(Path(str(path)).parent)
        if free is None:
            return needed
        if needed + MIN_FREE_BYTES_RESERVE > free:
            raise ValueError(f"not enough free space on the target drive to write {rel}: the write needs {needed} bytes "
                             f"and only {free} bytes are free")
        return needed

    def write_file(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        content = body.get("content")
        if not isinstance(content, str):
            raise ValueError("content must be a text string")
        if "\x00" in content:
            raise ValueError("file content must not hold null bytes")
        with self._lock:
            project = self._project(body.get("id"))
            _lexical, real, rel = self._resolve(project, body.get("path"))
            if real.is_dir():
                raise ValueError(f"path is a folder, not a file: {rel}")
            if not real.exists():
                raise ValueError(f"file does not exist: {rel}. Use New file to create it.")
            needed = self._check_free_space(real, content, rel)
            if over_limit(needed, WRITE_MAX_BYTES):
                raise ValueError(f"file is too large to save (write limit {WRITE_MAX_BYTES} bytes)")
            size = self._atomic_write_text(real, content)
            self._log(f"coding write id={project['id']} path={rel} bytes={size}")
            return {"ok": True, "path": rel, "size": size, "type": file_type_label(rel)}

    def create_entry(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        kind = body.get("kind")
        if kind not in ("file", "folder"):
            raise ValueError("kind must be file or folder")
        name = validate_name(body.get("name"), "folder name" if kind == "folder" else "file name")
        with self._lock:
            project = self._project(body.get("id"))
            parent_lex, parent_real, parent_rel = self._resolve(project, body.get("path") or "", allow_root=True)
            if not parent_real.is_dir():
                raise ValueError(f"parent folder does not exist: {parent_rel or '.'}")
            target = parent_real / name
            if not self._inside(str(target), str(self._project_root(project))):
                raise ValueError("new path must stay inside the project folder")
            dec = self.guard.check_path(str(target), action="create entry", feature="Coding")
            if dec.blocked:
                raise ValueError(dec.message)
            rel = f"{parent_rel}/{name}" if parent_rel else name
            if os.path.exists(target) or os.path.islink(target):
                raise ValueError(f"already exists: {rel}")
            if kind == "folder":
                os.mkdir(target)
            else:
                with open(target, "x", encoding="utf-8"):
                    pass
            self._log(f"coding create id={project['id']} kind={kind} path={rel}")
            return {"ok": True, "path": rel, "kind": kind, "type": file_type_label(rel) if kind == "file" else ""}

    def rename_entry(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        new_name = validate_name(body.get("newName"), "new name")
        with self._lock:
            project = self._project(body.get("id"))
            lexical, real, rel = self._resolve(project, body.get("path"))
            if rel == "" or os.path.normcase(str(lexical)) == os.path.normcase(str(self._project_root(project))):
                raise ValueError("the project root cannot be renamed")
            if not os.path.lexists(str(lexical)):
                raise FileNotFoundError(f"path does not exist: {rel}")
            if not self._inside(str(real), str(self._project_root(project))):
                raise ValueError(f"path is outside the project folder: {rel}")
            old_name = lexical.name
            if new_name == old_name:
                return {"ok": True, "path": rel, "oldPath": rel, "name": new_name}
            target = lexical.with_name(new_name)
            if os.path.lexists(str(target)):
                raise ValueError(f"already exists: {new_name}")
            dec = self.guard.check_path(str(target), action="rename entry", feature="Coding")
            if dec.blocked:
                raise ValueError(dec.message)
            os.rename(str(lexical), str(target))
            parent_rel = rel.rsplit("/", 1)[0] if "/" in rel else ""
            new_rel = f"{parent_rel}/{new_name}" if parent_rel else new_name
            self._log(f"coding rename id={project['id']} from={rel} to={new_rel}")
            return {"ok": True, "path": new_rel, "oldPath": rel, "name": new_name}

    def delete_entry(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
            lexical, real, rel = self._resolve(project, body.get("path"))
            if os.path.normcase(str(lexical)) == os.path.normcase(str(root)):
                raise ValueError("the project root cannot be deleted")
            if not os.path.lexists(str(lexical)):
                raise FileNotFoundError(f"path does not exist: {rel}")
            if os.path.islink(str(lexical)) or (hasattr(os.path, "isjunction") and os.path.isjunction(str(lexical))):
                os.rmdir(str(lexical)) if os.path.isdir(str(lexical)) and not os.path.islink(str(lexical)) else os.unlink(str(lexical))
                kind = "link"
            elif lexical.is_dir():
                shutil.rmtree(str(lexical))
                kind = "folder"
            else:
                os.remove(str(lexical))
                kind = "file"
            self._log(f"coding delete id={project['id']} path={rel} kind={kind}")
            return {"ok": True, "path": rel, "kind": kind}

    # ---------- search ----------

    def _iter_files(self, root, include_hidden=False, limit=None):
        """Yield (rel, lexical path, real path, size) for files, skipping ignored folders. limit 0/None = no limit."""
        limit = limit if limit is not None else TREE_MAX_ENTRIES
        count = 0
        stack = [("", root)]
        while stack:
            prefix, dir_path = stack.pop()
            try:
                entries = list(os.scandir(str(dir_path)))
            except OSError:
                continue
            for entry in entries:
                name = entry.name
                if name.startswith(".") and not include_hidden:
                    continue
                rel = f"{prefix}/{name}" if prefix else name
                try:
                    if self._entry_is_link(entry):
                        real_str = os.path.realpath(entry.path)
                        if not self._inside(real_str, str(root)):
                            continue
                        if os.path.isdir(real_str):
                            continue  # do not walk linked folders
                        if not os.path.isfile(real_str):
                            continue
                        yield rel, Path(entry.path), Path(real_str), os.path.getsize(real_str)
                        count += 1
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if name in IGNORED_DIRS:
                            continue
                        stack.append((rel, entry.path))
                        continue
                    yield rel, Path(entry.path), Path(entry.path), entry.stat(follow_symlinks=False).st_size
                    count += 1
                except OSError:
                    continue
                if over_limit(count, limit):
                    return

    def search_files(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        query = body.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("search text is required")
        query = query.strip()[:200]
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
            include_hidden = bool(body.get("showHidden"))
            scored = []
            scanned = 0
            for rel, _lex, _real, _size in self._iter_files(root, include_hidden=include_hidden):
                scanned += 1
                score, pos = fuzzy_score(query, rel)
                if score > 0:
                    scored.append({"path": rel, "score": score, "positions": pos})
            scored.sort(key=lambda h: (-h["score"], h["path"].lower()))
            total = len(scored)
            hits = scored[:FILE_SEARCH_MAX] if FILE_SEARCH_MAX else scored
            truncated = bool(FILE_SEARCH_MAX) and total > FILE_SEARCH_MAX
            return {"ok": True, "query": query, "hits": hits, "shown": len(hits), "scanned": scanned,
                    "total": total, "truncated": truncated, "cap": FILE_SEARCH_MAX,
                    "message": (f"Showing the first {FILE_SEARCH_MAX} file names." if truncated else "")}

    def _compile_globs(self, include, exclude):
        inc = []
        for g in include:
            inc.append((glob_to_regex(g), g))
        exc = []
        for g in exclude:
            exc.append((glob_to_regex(g), g))
        return inc, exc

    @staticmethod
    def _glob_allowed(rel, inc, exc):
        if inc and not any(glob_matches(rel, rx, g) for rx, g in inc):
            return False
        if exc and any(glob_matches(rel, rx, g) for rx, g in exc):
            return False
        return True

    def search_content(self, body, cancel=None):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        query = body.get("query")
        if not isinstance(query, str) or not query:
            raise ValueError("search text is required")
        if len(query) > 500:
            raise ValueError("search text is too long (max 500 characters)")
        regex = bool(body.get("regex"))
        case_sensitive = bool(body.get("caseSensitive"))
        include = split_globs(body.get("include") or "")
        exclude = split_globs(body.get("exclude") or "")
        flags = 0 if case_sensitive else re.IGNORECASE
        pattern = None
        if regex:
            try:
                pattern = re.compile(query, flags)
            except re.error as exc:
                raise ValueError(f"regular expression is not valid: {exc}")
        inc, exc = self._compile_globs(include, exclude)
        t0 = time.perf_counter()
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
        engine = "python"
        hits = None
        files_scanned = 0
        skipped_binary = 0
        rg_path = RG_OVERRIDE or shutil.which("rg")
        if rg_path:
            try:
                hits, truncated, files_scanned = self._search_with_rg(rg_path, root, query, regex, case_sensitive,
                                                                      include, exclude, cancel=cancel)
                engine = "ripgrep"
            except Exception as exc:
                self._log(f"coding content search: ripgrep failed ({type(exc).__name__}: {exc}); using Python scan")
                hits = None
        if hits is None:
            if pattern is None:
                pattern = re.compile(re.escape(query), flags)
            hits, truncated, files_scanned, skipped_binary = self._search_with_python(
                root, pattern, inc, exc, cancel=cancel)
        hits.sort(key=lambda h: (h["path"].lower(), h["line"], h.get("col", 1)))
        shown = len(hits)
        return {"ok": True, "query": query, "engine": engine, "hits": hits, "shown": shown, "total": shown,
                "truncated": truncated, "cap": SEARCH_MAX_HITS, "files": files_scanned,
                "skippedBinary": skipped_binary,
                "message": (f"Showing the first {SEARCH_MAX_HITS} matches." if truncated else ""),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "regex": regex, "caseSensitive": case_sensitive, "include": include, "exclude": exclude}

    def _search_with_python(self, root, pattern, inc, exc, cancel=None):
        hits = []
        truncated = False
        files_scanned = 0
        skipped_binary = 0
        stack = [("", root)]
        while stack and not truncated:
            if _is_cancelled(cancel):
                break
            prefix, dir_path = stack.pop()
            try:
                entries = list(os.scandir(str(dir_path)))
            except OSError:
                continue
            entries.sort(key=lambda e: e.name.lower(), reverse=True)
            for entry in entries:
                name = entry.name
                if name.startswith("."):
                    continue
                rel = f"{prefix}/{name}" if prefix else name
                try:
                    if self._entry_is_link(entry):
                        real_str = os.path.realpath(entry.path)
                        if not self._inside(real_str, str(root)):
                            continue
                        if os.path.isdir(real_str):
                            continue
                    if entry.is_dir(follow_symlinks=False):
                        if name in IGNORED_DIRS:
                            continue
                        stack.append((rel, entry.path))
                        continue
                    if entry.is_dir():
                        continue
                    if not self._glob_allowed(rel, inc, exc):
                        continue
                    if over_limit(entry.stat(follow_symlinks=False).st_size, CONTENT_FILE_MAX_BYTES):
                        continue
                    with open(entry.path, "rb") as fh:
                        if CONTENT_FILE_MAX_BYTES:
                            raw = fh.read(CONTENT_FILE_MAX_BYTES + 1)
                        else:
                            raw = fh.read()
                except OSError:
                    continue
                if over_limit(len(raw), CONTENT_FILE_MAX_BYTES):
                    continue
                if b"\x00" in raw[:8192]:
                    skipped_binary += 1
                    continue
                files_scanned += 1
                text = raw.decode("utf-8", errors="replace")
                for lineno, line in enumerate(text.splitlines(), 1):
                    if (lineno & 255) == 0 and _is_cancelled(cancel):
                        break
                    m = pattern.search(line)
                    if m:
                        hits.append({"path": rel, "line": lineno, "col": m.start() + 1,
                                     "text": line[:MAX_SNIPPET_CHARS]})
                        if over_limit(len(hits), SEARCH_MAX_HITS):
                            truncated = True
                            break
                if truncated:
                    break
        return hits, truncated, files_scanned, skipped_binary

    def _search_with_rg(self, rg_path, root, query, regex, case_sensitive, include, exclude, cancel=None):
        args = rg_args(rg_path, query, regex, case_sensitive, include, exclude)
        hits = []
        truncated = False
        timed_out = {"value": False}
        proc = subprocess.Popen(args, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                shell=False)
        timer = threading.Timer(RG_TIMEOUT_S, lambda: (timed_out.update(value=True), proc.kill()))
        timer.daemon = True
        timer.start()
        try:
            for raw_line in iter(proc.stdout.readline, b""):
                if _is_cancelled(cancel):
                    proc.kill()
                    break
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if not line:
                    continue
                first = line.find(":")
                second = line.find(":", first + 1) if first >= 0 else -1
                third = line.find(":", second + 1) if second >= 0 else -1
                if first <= 0 or second <= first or third <= second:
                    continue
                rel = line[:first].replace("\\", "/")
                if rel.startswith("./"):
                    rel = rel[2:]
                try:
                    lineno = int(line[first + 1:second])
                    col = int(line[second + 1:third])
                except ValueError:
                    continue
                text = line[third + 1:]
                hits.append({"path": rel, "line": lineno, "col": col, "text": text[:MAX_SNIPPET_CHARS]})
                if over_limit(len(hits), SEARCH_MAX_HITS):
                    truncated = True
                    proc.kill()
                    break
            proc.wait(timeout=5)
        finally:
            timer.cancel()
            try:
                if proc.poll() is None:
                    proc.kill()
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
        if timed_out["value"]:
            raise TimeoutError(f"ripgrep took longer than {RG_TIMEOUT_S:.0f} s")
        if proc.returncode not in (0, 1, -9) and not hits and not truncated:
            raise RuntimeError(f"ripgrep exit code {proc.returncode}")
        # ripgrep can print the same line once per match with --vimgrep only; here it prints a line once.
        return hits, truncated, 0

    # ---------- project state (tabs, sidebar) ----------

    def get_state(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            state = self._read_state(project["id"])
            state["ok"] = True
            state["project"] = project["id"]
            return state

    def save_state(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            state = self._read_state(pid)
            if "openTabs" in body:
                tabs = body.get("openTabs")
                if not isinstance(tabs, list):
                    raise ValueError("openTabs must be a list of paths")
                clean = []
                for item in tabs[:40]:
                    if not isinstance(item, str):
                        continue
                    parts = self._rel_parts(item)
                    rel = "/".join(parts)
                    if rel and rel not in clean:
                        clean.append(rel)
                state["openTabs"] = clean
            if "active" in body:
                active = body.get("active")
                if not isinstance(active, str):
                    raise ValueError("active must be a path string")
                if active == "":
                    state["active"] = ""
                else:
                    state["active"] = "/".join(self._rel_parts(active))
            if "sidebarWidth" in body:
                width = body.get("sidebarWidth")
                if isinstance(width, bool) or not isinstance(width, (int, float)):
                    raise ValueError("sidebarWidth must be a number")
                state["sidebarWidth"] = int(max(200, min(560, round(float(width)))))
            if "chatWidth" in body:
                width = body.get("chatWidth")
                if isinstance(width, bool) or not isinstance(width, (int, float)):
                    raise ValueError("chatWidth must be a number")
                state["chatWidth"] = int(max(280, min(640, round(float(width)))))
            for flag in ("sidebarCollapsed", "showHidden"):
                if flag in body:
                    if not isinstance(body.get(flag), bool):
                        raise ValueError(f"{flag} must be true or false")
                    state[flag] = body[flag]
            self._write_state(pid, state)
            out = dict(state)
            out.update({"ok": True, "project": pid})
            return out

    # ---------- per-project memory ----------

    def _memory_post(self, name, payload, timeout=180):
        base = str(self._memory_url() or "").rstrip("/")
        url = base + "/tools/" + name
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            status = exc.code
            try:
                raw = exc.read().decode("utf-8", errors="replace")
            except Exception:
                raw = ""
        except Exception as exc:
            return {"status": None, "body": None, "error": f"{type(exc).__name__}: {exc}"}
        try:
            body = json.loads(raw) if raw else None
        except Exception:
            body = None
        return {"status": status, "body": body, "error": None, "raw": raw}

    def read_memory(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
            target = root / MEMORY_FILENAME
            exists = target.is_file() and self._inside(str(target), str(root))
            content = ""
            if exists:
                if over_limit(target.stat().st_size, READ_MAX_BYTES):
                    raise ValueError(f"{MEMORY_FILENAME} is too large to open (read limit {READ_MAX_BYTES} bytes)")
                content = target.read_text(encoding="utf-8", errors="replace")
            state = self._read_state(project["id"])
            return {"ok": True, "project": project["id"], "path": MEMORY_FILENAME, "exists": exists,
                    "content": content, "template": MEMORY_TEMPLATE, "memoryFactId": state.get("memoryFactId"),
                    "session": f"project:{project['id']}"}

    def save_memory(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        content = body.get("content")
        if not isinstance(content, str):
            raise ValueError("content must be a text string")
        if "\x00" in content:
            raise ValueError("memory text must not hold null bytes")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            root = self._project_root(project)
            target = root / MEMORY_FILENAME
            if target.is_symlink() and not self._inside(str(target), str(root)):
                raise ValueError("BUBBA.md must stay inside the project folder")
            if target.is_dir():
                raise ValueError("BUBBA.md is a folder; remove it before saving project memory")
            needed = self._check_free_space(target, content, MEMORY_FILENAME)
            if over_limit(needed, WRITE_MAX_BYTES):
                raise ValueError(f"memory file is too large to save (write limit {WRITE_MAX_BYTES} bytes)")
            data_len = self._atomic_write_text(target, content)
            data = content
            session = f"project:{pid}"
            raw_text = clip_text(
                f"Project memory file {MEMORY_FILENAME} for project {project.get('name')} ({root}):\n{content}",
                MEMORY_TEXT_MAX)
            fact_text = clip_text(f"Project memory for {project.get('name')} (project:{pid}): {content}",
                                  MEMORY_FACT_MAX)
            state = self._read_state(pid)
            fact_id = state.get("memoryFactId")
            base = str(self._memory_url() or "").rstrip("/")
            memory = {"ok": False, "saved": False, "mode": "none", "error": "", "note": "", "session": session}

            def down(res):
                memory.update({"ok": False, "saved": False, "mode": "down",
                               "error": f"memory service is not running at {base} ({res.get('error')})",
                               "note": ("BUBBA.md was saved. The memory row was not saved because the memory "
                                        "service is not running.")})

            def fail(res, what):
                body_out = res.get("body") if isinstance(res.get("body"), dict) else {}
                why = body_out.get("error") or (f"HTTP {res.get('status')}" if res.get("status") else res.get("error"))
                memory.update({"ok": False, "saved": False, "mode": "error",
                               "error": f"memory {what} failed: {why}",
                               "note": f"BUBBA.md was saved. The memory row was not saved: {why}."})

            if fact_id:
                try:
                    fid_int = int(fact_id)
                except Exception:
                    fid_int = None
                if fid_int is not None:
                    res = self._memory_post("memory_update", {"fact_id": fid_int, "text": fact_text})
                    if res["status"] == 200 and isinstance(res["body"], dict) and res["body"].get("ok") is True:
                        memory.update({"ok": True, "saved": True, "mode": "updated", "factId": fid_int,
                                       "note": "BUBBA.md saved. The project memory row was updated."})
                    elif res["status"] is None:
                        down(res)
                    else:
                        fact_id = None  # row is gone; save a new one below
            if not memory["saved"] and memory["mode"] not in ("down", "error"):
                res = self._memory_post("memory_save", {"text": raw_text, "facts": [fact_text],
                                                        "session": session, "source": MEMORY_SOURCE})
                if res["status"] == 200 and isinstance(res["body"], dict) and res["body"].get("ok") is True:
                    fids = res["body"].get("fact_ids") or []
                    new_id = None
                    try:
                        new_id = int(fids[0]) if fids else None
                    except Exception:
                        new_id = None
                    if new_id is not None:
                        state["memoryFactId"] = new_id
                        state["memorySession"] = session
                        state["memorySavedAt"] = now_iso()
                        self._write_state(pid, state)
                    memory.update({"ok": True, "saved": True, "mode": "saved", "factId": new_id,
                                   "note": "BUBBA.md saved. One project memory row was saved."})
                elif res["status"] is None:
                    down(res)
                else:
                    fail(res, "memory_save")
            self._log(f"coding memory save id={pid} bytes={data_len} memory={memory.get('mode')} saved={memory.get('saved')}")
            return {"ok": True, "path": MEMORY_FILENAME, "size": data_len, "saved": True,
                    "memory": memory, "note": memory.get("note") or "BUBBA.md saved."}

    # ---------- coding chat context (pass 99) ----------

    def project_record(self, project_id):
        """Public copy of one project record (id, name, path)."""
        with self._lock:
            rec = self._project(project_id)
            return self._public_project(rec)

    def chat_context(self, body):
        """Build the capped prompt context: open file, selected lines and BUBBA.md."""
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            root = self._project_root(project)
            out = {
                "open_file": None, "open_file_text": "", "open_file_chars": 0,
                "open_file_truncated": False, "open_file_error": "",
                "selection": None, "memory": {"path": MEMORY_FILENAME, "exists": False, "text": "",
                                                       "chars": 0, "truncated": False},
                "caps": {"open_file": CONTEXT_OPEN_FILE_MAX_CHARS,
                         "selection": CONTEXT_SELECTION_MAX_CHARS,
                         "memory": CONTEXT_MEMORY_MAX_CHARS},
            }
            file_text = ""
            open_file = body.get("open_file")
            if isinstance(open_file, str) and open_file.strip():
                try:
                    _lexical, real, rel = self._resolve(project, open_file.strip())
                    out["open_file"] = rel
                    if not real.is_file():
                        out["open_file_error"] = f"the open file does not exist: {rel}"
                    elif over_limit(real.stat().st_size, READ_MAX_BYTES):
                        out["open_file_error"] = f"the open file is over the read limit: {rel}"
                    else:
                        raw = real.read_bytes()
                        if b"\x00" in raw[:8192]:
                            out["open_file_error"] = f"the open file looks binary: {rel}"
                        else:
                            file_text = raw.decode("utf-8", errors="replace")
                            if len(file_text) > CONTEXT_OPEN_FILE_MAX_CHARS:
                                out["open_file_text"] = file_text[:CONTEXT_OPEN_FILE_MAX_CHARS]
                                out["open_file_truncated"] = True
                            else:
                                out["open_file_text"] = file_text
                            out["open_file_chars"] = len(out["open_file_text"])
                except ValueError as exc:
                    out["open_file_error"] = str(exc)
            sel = body.get("selection")
            if isinstance(sel, dict) or isinstance(sel, str):
                if isinstance(sel, str):
                    sel = {"text": sel}
                text = sel.get("text")
                start = sel.get("startLine")
                end = sel.get("endLine")
                if not isinstance(text, str) or not text:
                    if isinstance(start, (int, float)) and file_text:
                        lines = file_text.splitlines()
                        s = max(1, int(start))
                        e = max(s, min(len(lines), int(end) if isinstance(end, (int, float)) else s))
                        text = "\n".join(lines[s - 1:e])
                    else:
                        text = ""
                if isinstance(start, (int, float)) and isinstance(end, (int, float)):
                    sel_out = {"startLine": int(start), "endLine": int(end)}
                else:
                    sel_out = {"startLine": None, "endLine": None}
                if len(text) > CONTEXT_SELECTION_MAX_CHARS:
                    text = text[:CONTEXT_SELECTION_MAX_CHARS]
                    sel_out["truncated"] = True
                else:
                    sel_out["truncated"] = False
                sel_out["text"] = text
                sel_out["chars"] = len(text)
                out["selection"] = sel_out
            target = root / MEMORY_FILENAME
            mem = out["memory"]
            if target.is_file() and self._inside(str(target), str(root)):
                mem["exists"] = True
                if not over_limit(target.stat().st_size, READ_MAX_BYTES):
                    raw = target.read_bytes()
                    if b"\x00" not in raw[:8192]:
                        text = raw.decode("utf-8", errors="replace")
                        if len(text) > CONTEXT_MEMORY_MAX_CHARS:
                            mem["text"] = text[:CONTEXT_MEMORY_MAX_CHARS]
                            mem["truncated"] = True
                        else:
                            mem["text"] = text
                        mem["chars"] = len(mem["text"])
            return out

    # ---------- change log (pass 99) ----------

    def _changes_file(self, pid):
        return self.changes_dir / pid / "changes.jsonl"

    def _read_changes(self, pid):
        path = self._changes_file(pid)
        if not path.is_file():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict) and rec.get("id"):
                rows.append(rec)
        return rows

    def _write_changes(self, pid, rows):
        path = self._changes_file(pid)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + f".tmp-{os.getpid()}-{secrets.token_hex(3)}")
        with open(tmp, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        os.replace(tmp, path)

    def _snapshot_path(self, pid, cid, which):
        return self.changes_dir / pid / f"{cid}.{which}"

    def _chat_change_projects(self, project_id):
        if project_id:
            return [str(project_id)]
        if not self.changes_dir.is_dir():
            return []
        return [p.name for p in self.changes_dir.iterdir() if p.is_dir()]

    def count_chat_changes(self, project_id, chat_id):
        """Pass 103b: change-log rows that belong to one chat id."""
        if not isinstance(chat_id, str) or not chat_id.strip():
            return 0
        chat_id = chat_id.strip()
        total = 0
        with self._lock:
            for pid in self._chat_change_projects(project_id):
                total += sum(1 for r in self._read_changes(pid) if r.get("chat_id") == chat_id)
        return total

    def delete_chat_changes(self, project_id, chat_id):
        """Pass 103b: erase change-log rows and snapshots that belong to one chat id."""
        if not isinstance(chat_id, str) or not chat_id.strip():
            return 0
        chat_id = chat_id.strip()
        removed = 0
        with self._lock:
            for pid in self._chat_change_projects(project_id):
                rows = self._read_changes(pid)
                if not rows:
                    continue
                keep = []
                gone = []
                for r in rows:
                    if r.get("chat_id") == chat_id:
                        gone.append(r)
                    else:
                        keep.append(r)
                if not gone:
                    continue
                for r in gone:
                    cid = r.get("id")
                    if r.get("snapshots") and isinstance(cid, str) and cid and "/" not in cid and ".." not in cid:
                        for which in ("before", "after"):
                            try:
                                p = self._snapshot_path(pid, cid, which)
                                if p.is_file():
                                    p.unlink()
                            except Exception:
                                pass
                self._write_changes(pid, keep)
                removed += len(gone)
        return removed

    @staticmethod
    def _public_change(rec):
        keys = ("id", "project_id", "chat_id", "message_id", "path", "kind", "added", "removed",
                "tool", "createdAt", "state", "beforeSize", "afterSize", "snapshots", "isFolder",
                "isUndo", "undoes", "keptAt", "undoneAt", "action", "applied", "oldPath", "appliedAt")
        out = {k: rec.get(k) for k in keys}
        if rec.get("kind") == "freedive":
            out["tool_name"] = rec.get("tool_name")
            out["snapshots"] = False
        return out

    def record_freedive_change(self, project_id, chat_id, message_id, tool_name, change_id=None):
        """Pass 104: mirror one pending FreeDive action in the project Change log."""
        if not isinstance(project_id, str) or not project_id.strip():
            return None
        with self._lock:
            project = self._project(project_id)
            rec = self._record_change(project, chat_id, message_id, tool_name, "freedive", "", "", "freedive",
                                      {"folder": True, "state": "pending", "action": tool_name,
                                       "applied": False, "change_id": change_id, "tool_name": tool_name})
            self._log(f"coding freedive pending id={project['id']} tool={tool_name} change={rec['id']}")
            return rec

    def mark_freedive_change(self, project_id, change_id, state):
        """Update the mirrored FreeDive change row to kept or undone."""
        if not isinstance(project_id, str) or not project_id.strip():
            return None
        with self._lock:
            try:
                project = self._project(project_id)
            except Exception:
                return None
            rows = self._read_changes(project["id"])
            for r in rows:
                if r.get("id") == change_id:
                    r["state"] = state
                    r["applied"] = state == "kept"
                    if state == "undone":
                        r["undoneAt"] = now_iso()
                    self._write_changes(project["id"], rows)
                    return r
        return None

    def _record_change(self, project, chat_id, message_id, rel, kind, before, after, tool, extra=None):
        pid = project["id"]
        cid = (extra or {}).get("change_id") or f"chg-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
        before_s = "" if before is None else str(before)
        after_s = "" if after is None else str(after)
        added, removed = diff_line_counts(before_s, after_s)
        is_folder = bool((extra or {}).get("folder"))
        snapshots = not is_folder
        if snapshots:
            folder = self.changes_dir / pid
            folder.mkdir(parents=True, exist_ok=True)
            before_size, before_hash = write_bytes_stream(self._snapshot_path(pid, cid, "before"), before_s)
            after_size, after_hash = write_bytes_stream(self._snapshot_path(pid, cid, "after"), after_s)
        else:
            before_size = utf8_size(before_s)
            after_size = utf8_size(after_s)
            before_hash = sha256_text(before_s)
            after_hash = sha256_text(after_s)
        rec = {
            "id": cid, "project_id": pid, "chat_id": chat_id or "", "message_id": message_id or "",
            "path": rel, "kind": kind, "added": added, "removed": removed, "tool": tool,
            "tool_name": (extra or {}).get("tool_name"),
            "createdAt": now_iso(), "state": (extra or {}).get("state", "pending"), "beforeSize": before_size,
            "afterSize": after_size, "beforeHash": before_hash,
            "afterHash": after_hash, "snapshots": snapshots,
            "isFolder": is_folder, "isUndo": bool((extra or {}).get("isUndo")),
            "undoes": (extra or {}).get("undoes"),
            "beforeExists": (extra or {}).get("beforeExists", kind == "modified"),
            "action": (extra or {}).get("action"),
            "applied": bool((extra or {}).get("applied", True)),
            "oldPath": (extra or {}).get("oldPath"),
        }
        rows = self._read_changes(pid)
        rows.append(rec)
        self._write_changes(pid, rows)
        return rec

    def list_changes(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            rows = self._read_changes(pid)
            changes = [self._public_change(r) for r in reversed(rows)]
            pending = sum(1 for c in changes if c.get("state") == "pending")
            return {"ok": True, "project": pid, "changes": changes, "count": len(changes),
                    "pending": pending, "snapshotCapBytes": CHANGE_SNAPSHOT_MAX_BYTES}

    def get_change(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            cid = body.get("change_id")
            if not isinstance(cid, str) or not cid.strip():
                raise ValueError("change_id is required")
            rec = next((r for r in self._read_changes(pid) if r.get("id") == cid), None)
            if not rec:
                raise ValueError(f"change not found: {cid}")
            out = self._public_change(rec)
            before = after = ""
            if rec.get("snapshots"):
                bpth = self._snapshot_path(pid, cid, "before")
                apth = self._snapshot_path(pid, cid, "after")
                if bpth.is_file():
                    before = bpth.read_text(encoding="utf-8", errors="replace")
                if apth.is_file():
                    after = apth.read_text(encoding="utf-8", errors="replace")
            out["before"] = before
            out["after"] = after
            out["note"] = ("Snapshot was dropped after Keep." if not rec.get("snapshots") and not rec.get("isFolder")
                           else ("Folder change has no file snapshot." if rec.get("isFolder") else ""))
            out["ok"] = True
            return out

    def _action_approved(self, pid, chat_id, action):
        """True when the user already kept a change of this action kind in this chat (ask-once mode)."""
        if not chat_id or not action:
            return False
        for r in self._read_changes(pid):
            if (r.get("chat_id") == chat_id and r.get("action") == action and r.get("state") == "kept"
                    and r.get("applied", True) is not False and not r.get("isUndo")):
                return True
        return False

    def _needs_approval(self, project, chat_id, action, acceptance):
        """True when this file action must wait in the Change log as pending and not touch disk yet."""
        if acceptance == "auto":
            return False
        if acceptance == "ask_once":
            return not self._action_approved(project["id"], chat_id, action)
        return True

    def _snapshot_text(self, pid, cid, which):
        pth = self._snapshot_path(pid, cid, which)
        return pth.read_text(encoding="utf-8", errors="replace") if pth.is_file() else ""

    def _apply_change_to_disk(self, project, rec):
        """Apply one pending, not-yet-applied change to disk (Keep in ask or ask-once mode)."""
        pid = project["id"]
        action = rec.get("action") or ("make_folder" if rec.get("isFolder") else "write")
        rel = rec.get("path") or ""
        _lex, real, rel = self._resolve(project, rel)
        root = self._project_root(project)
        if action == "make_folder":
            if real.exists():
                if not real.is_dir():
                    raise ValueError(f"a file now exists at this path, so the folder was not made: {rel}")
                return
            if not self._inside(str(real), str(root)):
                raise ValueError(f"path is outside the project folder: {rel}")
            real.mkdir(parents=True, exist_ok=True)
            return
        if action == "rename":
            old_rel_in = rec.get("oldPath") or ""
            _lo, old_real, old_rel = self._resolve(project, old_rel_in)
            if not old_real.exists():
                raise ValueError(f"the old path is gone on disk, so the rename was refused: {old_rel}")
            if real.exists():
                raise ValueError(f"the new path now exists on disk, so the rename was refused: {rel}")
            if real == old_real:
                raise ValueError(f"the new path is the same as the old path: {rel}")
            if old_real.is_dir() and self._inside(str(real), str(old_real)):
                raise ValueError(f"cannot move a folder inside itself: {old_rel}")
            real.parent.mkdir(parents=True, exist_ok=True)
            if not self._inside(str(real.parent), str(root)):
                raise ValueError(f"path is outside the project folder: {rel}")
            os.rename(str(old_real), str(real))
            return
        if action == "delete":
            if not real.is_file():
                raise ValueError(f"the file is missing on disk, so the delete was refused: {rel}")
            raw = real.read_bytes()
            if b"\x00" in raw[:8192]:
                raise ValueError(f"the file is now binary, so the delete was refused: {rel}")
            current = raw.decode("utf-8", errors="replace")
            if sha256_text(current) != rec.get("beforeHash"):
                raise ValueError(f"the file changed on disk since the model asked to delete it, so the delete was refused: {rel}")
            real.unlink()
            return
        if rec.get("snapshots") and not self._snapshot_path(pid, rec["id"], "after").is_file():
            raise ValueError(f"the saved after snapshot is missing, so the change was refused: {rel}")
        after = self._snapshot_text(pid, rec["id"], "after")
        if rec.get("kind") == "created":
            if real.exists():
                raise ValueError(f"a file now exists at this path, so the change was refused: {rel}")
        else:
            if not real.is_file():
                raise ValueError(f"the file is missing on disk, so the change was refused: {rel}")
            raw = real.read_bytes()
            if b"\x00" in raw[:8192]:
                raise ValueError(f"the file is now binary, so the change was refused: {rel}")
            current = raw.decode("utf-8", errors="replace")
            if sha256_text(current) != rec.get("beforeHash"):
                raise ValueError(f"the file changed on disk since the model asked, so the change was refused: {rel}")
        try:
            self._check_free_space(real, after, rel)
        except ValueError as exc:
            raise ValueError(str(exc))
        if not self._inside(str(real.parent), str(root)):
            raise ValueError(f"path is outside the project folder: {rel}")
        real.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write_text(real, after)

    def keep_change(self, body):
        """Mark one pending change (or every pending change of one message) as kept and drop snapshots."""
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            cid = body.get("change_id")
            mid = body.get("message_id")
            if not cid and not mid:
                raise ValueError("change_id or message_id is required")
            rows = self._read_changes(pid)
            targets = [r for r in rows if (r.get("id") == cid if cid else r.get("message_id") == mid)]
            if not targets:
                raise ValueError("change not found")
            kept = 0
            for rec in targets:
                if rec.get("state") != "pending":
                    if cid:
                        raise ValueError(f"change is already {rec.get('state')}, so it was not kept again")
                    continue
                if rec.get("kind") == "freedive":
                    if callable(self.freedive_apply):
                        ok, err = self.freedive_apply(rec)
                        if not ok:
                            self._write_changes(pid, rows)
                            raise ValueError(err or "FreeDive did not run the action")
                    rec["applied"] = True
                    rec["appliedAt"] = now_iso()
                elif rec.get("applied", True) is False:
                    try:
                        self._apply_change_to_disk(project, rec)
                    except ValueError:
                        self._write_changes(pid, rows)
                        raise
                    rec["applied"] = True
                    rec["appliedAt"] = now_iso()
                rec["state"] = "kept"
                rec["keptAt"] = now_iso()
                if rec.get("snapshots"):
                    for which in ("before", "after"):
                        try:
                            self._snapshot_path(pid, rec["id"], which).unlink(missing_ok=True)
                        except Exception:
                            pass
                    rec["snapshots"] = False
                kept += 1
            self._write_changes(pid, rows)
            self._log(f"coding change keep id={pid} count={kept}")
            return {"ok": True, "kept": kept, "changes": [self._public_change(r) for r in reversed(rows)]}

    def _undo_one(self, project, rows, rec):
        """Undo one pending change. Returns the new undo entry; raises ValueError when refused."""
        pid = project["id"]
        rel = rec.get("path") or ""
        action = rec.get("action") or ("make_folder" if rec.get("isFolder") else "write")
        if rec.get("kind") == "freedive":
            if rec.get("applied", True) is False:
                if callable(self.freedive_undo):
                    self.freedive_undo(rec)
                rec["state"] = "undone"
                rec["undoneAt"] = now_iso()
                rec["applied"] = False
                self._write_changes(pid, rows)
                return rec
        if rec.get("applied", True) is False:
            # A change that never touched disk (ask mode): rejecting it changes no file.
            rec["state"] = "undone"
            rec["undoneAt"] = now_iso()
            # Pass 102: drop the rejected change's snapshots and add no empty undo snapshots.
            if rec.get("snapshots"):
                for which in ("before", "after"):
                    try:
                        self._snapshot_path(pid, rec["id"], which).unlink(missing_ok=True)
                    except Exception:
                        pass
                rec["snapshots"] = False
            self._write_changes(pid, rows)
            entry = self._record_change(project, rec.get("chat_id"), rec.get("message_id"), rel, rec.get("kind"),
                                        "", "", "undo", {"folder": True, "isUndo": True,
                                                         "undoes": rec.get("id"), "state": "undone", "action": action,
                                                         "applied": False, "oldPath": rec.get("oldPath")})
            return entry
        _lexical, real, rel = self._resolve(project, rel)
        if action == "rename":
            old_rel_in = rec.get("oldPath") or ""
            _lo, old_real, old_rel = self._resolve(project, old_rel_in)
            if not real.exists():
                raise ValueError(f"the renamed path is missing on disk, so Undo was refused: {rel}")
            if old_real.exists():
                raise ValueError(f"the old path now exists on disk, so Undo was refused: {old_rel}")
            if real.is_dir():
                old_real.parent.mkdir(parents=True, exist_ok=True)
                os.rename(str(real), str(old_real))
                restored = ""
            else:
                if not real.is_file():
                    raise ValueError(f"the renamed path is not a file now, so Undo was refused: {rel}")
                raw = real.read_bytes()
                current = raw.decode("utf-8", errors="replace")
                if sha256_text(current) != rec.get("afterHash"):
                    raise ValueError(f"the file changed on disk since the model moved it, so Undo was refused: {rel}")
                old_real.parent.mkdir(parents=True, exist_ok=True)
                os.rename(str(real), str(old_real))
                restored = current
            rec["state"] = "undone"
            rec["undoneAt"] = now_iso()
            self._write_changes(pid, rows)
            entry = self._record_change(project, rec.get("chat_id"), rec.get("message_id"), old_rel, "renamed",
                                        restored, restored, "undo", {"isUndo": True, "undoes": rec.get("id"),
                                                                     "beforeExists": True, "state": "undone",
                                                                     "action": "rename", "applied": False,
                                                                     "oldPath": rel, "folder": bool(rec.get("isFolder"))})
            return entry
        if action == "delete":
            if real.exists():
                raise ValueError(f"a file now exists at this path, so Undo was refused: {rel}")
            before = self._snapshot_text(pid, rec["id"], "before")
            self._check_free_space(real, before, rel)
            real.parent.mkdir(parents=True, exist_ok=True)
            self._atomic_write_text(real, before)
            rec["state"] = "undone"
            rec["undoneAt"] = now_iso()
            self._write_changes(pid, rows)
            entry = self._record_change(project, rec.get("chat_id"), rec.get("message_id"), rel, "deleted",
                                        "", before, "undo", {"isUndo": True, "undoes": rec.get("id"),
                                                              "beforeExists": True, "state": "undone",
                                                              "action": "delete", "applied": False})
            return entry
        if rec.get("isFolder"):
            if not real.exists():
                raise ValueError(f"the folder is already gone on disk: {rel}")
            if not real.is_dir():
                raise ValueError(f"the path is not a folder now: {rel}")
            try:
                os.rmdir(str(real))
            except OSError:
                raise ValueError(f"the folder is not empty, so Undo was refused: {rel}")
            rec["state"] = "undone"
            rec["undoneAt"] = now_iso()
            self._write_changes(pid, rows)
            entry = self._record_change(project, rec.get("chat_id"), rec.get("message_id"), rel, rec.get("kind"),
                                        "", "", "undo", {"folder": True, "isUndo": True, "undoes": rec.get("id"),
                                                         "state": "undone"})
            return entry
        if not real.is_file():
            raise ValueError(f"the file is missing on disk, so Undo was refused: {rel}")
        raw = real.read_bytes()
        if b"\x00" in raw[:8192]:
            raise ValueError(f"the file is now binary, so Undo was refused: {rel}")
        current = raw.decode("utf-8", errors="replace")
        if sha256_text(current) != rec.get("afterHash"):
            raise ValueError(f"the file changed on disk since the model wrote it, so Undo was refused: {rel}")
        before = ""
        if rec.get("snapshots"):
            bpth = self._snapshot_path(pid, rec["id"], "before")
            if bpth.is_file():
                before = bpth.read_text(encoding="utf-8", errors="replace")
        if rec.get("kind") == "created":
            try:
                real.unlink()
            except OSError as exc:
                raise ValueError(f"the created file could not be removed for Undo: {rel} ({exc})")
            restored = ""
        else:
            self._check_free_space(real, before, rel)
            self._atomic_write_text(real, before)
            restored = before
        rec["state"] = "undone"
        rec["undoneAt"] = now_iso()
        self._write_changes(pid, rows)
        entry = self._record_change(project, rec.get("chat_id"), rec.get("message_id"), rel, rec.get("kind", "modified"),
                                    current, restored, "undo", {"isUndo": True, "undoes": rec.get("id"),
                                                                    "beforeExists": True, "state": "undone"})
        return entry

    def undo_change(self, body):
        """Undo one pending change (or every pending change of one message, newest first)."""
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        with self._lock:
            project = self._project(body.get("id"))
            pid = project["id"]
            cid = body.get("change_id")
            mid = body.get("message_id")
            if not cid and not mid:
                raise ValueError("change_id or message_id is required")
            rows = self._read_changes(pid)
            targets = [r for r in rows if (r.get("id") == cid if cid else r.get("message_id") == mid)]
            if not targets:
                raise ValueError("change not found")
            if cid:
                rec = targets[0]
                if rec.get("state") == "kept":
                    raise ValueError("this change was kept, so its snapshot was dropped and it cannot be undone")
                if rec.get("state") == "undone":
                    raise ValueError("this change is already undone")
                entry = self._undo_one(project, rows, rec)
                rows = self._read_changes(pid)
                self._log(f"coding change undo id={pid} change={cid} path={rec.get('path')}")
                return {"ok": True, "undone": 1, "refused": [], "undo_entry": self._public_change(entry),
                        "changes": [self._public_change(r) for r in reversed(rows)]}
            pending = [r for r in reversed(targets) if r.get("state") == "pending"]
            if not pending:
                raise ValueError("no pending change in this message to undo")
            undone = 0
            refused = []
            for rec in pending:
                try:
                    self._undo_one(project, rows, rec)
                    undone += 1
                    rows = self._read_changes(pid)
                except ValueError as exc:
                    refused.append({"change_id": rec.get("id"), "path": rec.get("path"), "error": str(exc)})
            if not pending:
                raise ValueError("no pending change in this message to undo")
            rows = self._read_changes(pid)
            self._log(f"coding change undo-all id={pid} undone={undone} refused={len(refused)}")
            if undone == 0 and refused:
                raise ValueError(refused[0]["error"])
            return {"ok": True, "undone": undone, "refused": refused,
                    "changes": [self._public_change(r) for r in reversed(rows)]}

    # ---------- file tools for the coding chat model (pass 99) ----------

    def change_public(self, project_id, change_id):
        with self._lock:
            project = self._project(project_id)
            rec = next((r for r in self._read_changes(project["id"]) if r.get("id") == change_id), None)
            return self._public_change(rec) if rec else None

    def run_file_tool(self, project_id, name, args, chat_id="", message_id="", acceptance="auto", cancel=None):
        """Run one file tool for the model. Returns a result dict with ok true or a plain error.

        acceptance is the chat approval mode: ask (default in the chat), ask_once or auto.
        The low-level default here is auto so direct callers keep working; the chat passes its mode.
        cancel is an optional threading.Event-like object. It is checked before every
        side effect and between write chunks; a cancelled tool never changes a file.
        """
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        if name not in FILE_TOOL_NAMES:
            return {"ok": False, "error": f"unknown file tool: {name}"}
        if not isinstance(args, dict):
            return {"ok": False, "error": "tool arguments must be a JSON object"}
        try:
            with self._lock:
                project = self._project(project_id)
                if name == "list_files":
                    return self._tool_list_files(project, args, cancel=cancel)
                if name == "read_file":
                    return self._tool_read_file(project, args, cancel=cancel)
                if name == "file_info":
                    return self._tool_file_info(project, args)
                if name == "search_in_file":
                    return self._tool_search_in_file(project, args, cancel=cancel)
                if name == "search_files":
                    return self._tool_search_files(project, args, cancel=cancel)
                if name == "write_file":
                    return self._tool_write_file(project, args, chat_id, message_id, acceptance, cancel=cancel)
                if name == "edit_file":
                    return self._tool_edit_file(project, args, chat_id, message_id, acceptance, cancel=cancel)
                if name == "create_folder":
                    return self._tool_create_folder(project, args, chat_id, message_id, acceptance, cancel=cancel)
                if name == "rename_file":
                    return self._tool_rename_file(project, args, chat_id, message_id, acceptance, cancel=cancel)
                if name == "delete_file":
                    return self._tool_delete_file(project, args, chat_id, message_id, acceptance, cancel=cancel)
        except _ToolStopped:
            return _stopped_tool_result()
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        except FileNotFoundError as exc:
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            return {"ok": False, "error": f"file action failed: {exc}"}
        return {"ok": False, "error": f"unknown file tool: {name}"}

    def _tool_list_files(self, project, args, cancel=None):
        root = self._project_root(project)
        base = args.get("path") or ""
        _lex, real, rel = self._resolve(project, base, allow_root=True)
        if not real.is_dir():
            return {"ok": False, "error": f"folder does not exist: {rel or '.'}"}
        entries = []
        truncated = False
        stack = [(rel, real)]
        while stack:
            if _is_cancelled(cancel):
                raise _ToolStopped()
            prefix, folder = stack.pop()
            try:
                items = sorted(os.scandir(str(folder)), key=lambda e: (not e.is_dir(), e.name.lower()))
            except OSError:
                continue
            for entry in items:
                if over_limit(len(entries) + 1, TOOL_LIST_MAX):
                    truncated = True
                    break
                if entry.name.startswith("."):
                    continue
                ep = f"{prefix}/{entry.name}" if prefix else entry.name
                try:
                    if self._entry_is_link(entry):
                        if not self._inside(os.path.realpath(entry.path), str(root)):
                            continue
                        if os.path.isdir(entry.path):
                            entries.append(ep + "/")
                            continue
                        entries.append(ep)
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        entries.append(ep + "/")
                        if entry.name not in IGNORED_DIRS:
                            stack.append((ep, Path(entry.path)))
                    else:
                        entries.append(ep)
                except OSError:
                    continue
            if truncated:
                break
        entries.sort()
        out = {"ok": True, "path": rel or ".", "entries": entries, "count": len(entries),
               "truncated": truncated}
        if truncated:
            out["note"] = f"Showing the first {TOOL_LIST_MAX} entries."
        return out

    def _tool_read_file(self, project, args, cancel=None):
        """Paged read: a window of lines by default, and a plain line-range sentence in every reply."""
        if _is_cancelled(cancel):
            raise _ToolStopped()
        _lexical, real, rel = self._resolve(project, args.get("path"))
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}"}
        if not real.is_file():
            return {"ok": False, "error": f"file does not exist: {rel}"}
        start_in = args.get("offset", args.get("start_line"))
        start_pre = max(1, int(start_in)) if isinstance(start_in, (int, float)) and not isinstance(start_in, bool) else 1
        end_in = args.get("end_line")
        limit_in = args.get("limit")
        has_limit = isinstance(limit_in, (int, float)) and not isinstance(limit_in, bool)
        has_end = isinstance(end_in, (int, float)) and not isinstance(end_in, bool)
        if has_limit:
            lim = max(0, int(limit_in))
            cap = start_pre + lim - 1 if lim else start_pre - 1
        elif has_end:
            cap = max(start_pre, int(end_in))
        elif MODEL_READ_WINDOW_LINES:
            cap = start_pre + MODEL_READ_WINDOW_LINES - 1
        else:
            cap = None
        total = 0
        page_lines = []
        try:
            for lineno, line in enumerate(self._iter_text_lines(real, rel, cancel=cancel), 1):
                total = lineno
                if lineno >= start_pre and (cap is None or lineno <= cap):
                    page_lines.append(line)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        start, end = self._line_range(args, total)
        page = "\n".join(page_lines) if end >= start else ""
        returned = max(0, end - start + 1)
        has_more = end < total
        if total == 0:
            message = f"{rel} has 0 lines. Returned no lines."
        elif returned == 0:
            message = f"{rel} has {total} lines. Lines {start}-{start - 1} of {total}: offset is past the end of the file."
        else:
            message = f"{rel} has {total} lines. Returned lines {start}-{end} of {total}."
            if has_more:
                message += f" Use offset={end + 1} to read the next page."
        return {"ok": True, "path": rel, "size": real.stat().st_size, "lines": total, "totalLines": total,
                "start_line": start, "end_line": end, "returned_lines": returned,
                "content": page, "truncated": has_more, "has_more": has_more,
                "next_offset": end + 1 if has_more else None, "message": message}

    def _tool_file_info(self, project, args):
        _lexical, real, rel = self._resolve(project, args.get("path"))
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}"}
        if not real.is_file():
            return {"ok": False, "error": f"file does not exist: {rel}"}
        size = real.stat().st_size
        binary = False
        lines = 0
        try:
            with open(real, "rb") as fh:
                head = fh.read(8192)
                binary = b"\x00" in head
                if not binary:
                    fh.seek(0)
                    count = 0
                    last = b""
                    while True:
                        chunk = fh.read(1 << 20)
                        if not chunk:
                            break
                        count += chunk.count(b"\n")
                        last = chunk[-1:]
                    lines = count + (1 if size and last != b"\n" else 0)
        except OSError as exc:
            return {"ok": False, "error": f"file could not be read: {exc}"}
        return {"ok": True, "path": rel, "size": size, "lines": lines or (0 if size == 0 else 1),
                "type": file_type_label(rel), "binary": binary,
                "message": (f"{rel}: {size} bytes, {lines} lines, type {file_type_label(rel)}"
                            + (", binary file" if binary else ", UTF-8 text"))}

    def _tool_search_in_file(self, project, args, cancel=None):
        if _is_cancelled(cancel):
            raise _ToolStopped()
        _lexical, real, rel = self._resolve(project, args.get("path"))
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}"}
        if not real.is_file():
            return {"ok": False, "error": f"file does not exist: {rel}"}
        pattern_text = args.get("pattern")
        if not isinstance(pattern_text, str) or not pattern_text:
            return {"ok": False, "error": "pattern is required"}
        regex = bool(args.get("regex"))
        case_sensitive = bool(args.get("case_sensitive"))
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            pattern = re.compile(pattern_text if regex else re.escape(pattern_text), flags)
        except re.error as exc:
            return {"ok": False, "error": f"regular expression is not valid: {exc}"}
        ctx_in = args.get("context")
        if isinstance(ctx_in, bool) or not isinstance(ctx_in, (int, float)):
            context = MODEL_SEARCH_CONTEXT_LINES
        else:
            context = max(0, int(ctx_in))
        hits = []
        ring = deque(maxlen=context)
        pending = []
        total = 0
        limit_reached = False
        try:
            for lineno, line in enumerate(self._iter_text_lines(real, rel, cancel=cancel), 1):
                total = lineno
                for p in pending:
                    if p["remaining"] > 0 and lineno > p["hit"]["line"]:
                        p["hit"]["after"].append({"line": lineno, "text": line})
                        p["remaining"] -= 1
                pending = [p for p in pending if p["remaining"] > 0]
                if not limit_reached:
                    m = pattern.search(line)
                    if m:
                        before = [{"line": n, "text": t} for n, t in ring]
                        hit = {"line": lineno, "col": m.start() + 1, "text": line[:MAX_SNIPPET_CHARS],
                               "before": before, "after": []}
                        hits.append(hit)
                        if context:
                            pending.append({"hit": hit, "remaining": context})
                        if over_limit(len(hits), TOOL_SEARCH_MAX_HITS):
                            limit_reached = True
                ring.append((lineno, line))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        truncated = over_limit(len(hits), TOOL_SEARCH_MAX_HITS) and len(hits) >= (TOOL_SEARCH_MAX_HITS or 0)
        return {"ok": True, "path": rel, "pattern": pattern_text, "hits": hits, "count": len(hits),
                "lines": total, "truncated": bool(truncated),
                "message": (f"{len(hits)} match{'es' if len(hits) != 1 else ''} in {rel} ({total} lines)" +
                            (f". Showing the first {TOOL_SEARCH_MAX_HITS}." if truncated else "."))}

    def _tool_search_files(self, project, args, cancel=None):
        if _is_cancelled(cancel):
            raise _ToolStopped()
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            return {"ok": False, "error": "search text is required"}
        res = self.search_content({"id": project["id"], "query": query.strip()[:200],
                                   "include": args.get("include") or "", "exclude": args.get("exclude") or ""},
                                  cancel=cancel)
        if _is_cancelled(cancel):
            raise _ToolStopped()
        hits = res.get("hits") or []
        shown = hits[:TOOL_SEARCH_MAX_HITS] if TOOL_SEARCH_MAX_HITS else hits
        truncated = bool(TOOL_SEARCH_MAX_HITS) and len(hits) > TOOL_SEARCH_MAX_HITS
        out = {"ok": True, "query": query.strip(), "hits": [{"path": h["path"], "line": h["line"],
                                                             "text": h["text"]} for h in shown],
               "count": len(shown), "total": len(hits), "truncated": truncated}
        if out["truncated"]:
            out["note"] = f"Showing the first {TOOL_SEARCH_MAX_HITS} matches."
        return out

    def _check_snapshot_cap(self, rel, *texts):
        for text in texts:
            size = utf8_size(str(text or ""))
            if over_limit(size, CHANGE_SNAPSHOT_MAX_BYTES):
                return {"ok": False, "error": (f"{rel} is larger than the change log snapshot cap of "
                                                f"{CHANGE_SNAPSHOT_MAX_BYTES} bytes, so the change was not "
                                                f"recorded and the file was not changed")}
        return None

    def _tool_write_file(self, project, args, chat_id, message_id, acceptance="auto", cancel=None):
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        path = args.get("path")
        content = args.get("content")
        if not isinstance(content, str):
            return {"ok": False, "error": "content must be a text string"}
        if "\x00" in content:
            return {"ok": False, "error": "file content must not hold null bytes"}
        _lexical, real, rel = self._resolve(project, path)
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}"}
        existed = real.is_file()
        before = ""
        if existed:
            if over_limit(real.stat().st_size, READ_MAX_BYTES):
                return {"ok": False, "error": f"the existing file is over the read limit: {rel}"}
            raw = real.read_bytes()
            try:
                before = self._decode_text(raw, rel)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
        cap = self._check_snapshot_cap(rel, before, content)
        if cap:
            return cap
        kind = "modified" if existed else "created"
        action = "write" if existed else "create"
        gated = self._needs_approval(project, chat_id, action, acceptance)
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        if not gated:
            real.parent.mkdir(parents=True, exist_ok=True)
            if not self._inside(str(real.parent), str(self._project_root(project))):
                return {"ok": False, "error": f"path is outside the project folder: {rel}"}
        try:
            needed = self._check_free_space(real, content, rel)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if over_limit(needed, WRITE_MAX_BYTES):
            return {"ok": False, "error": f"file is too large to write (write limit {WRITE_MAX_BYTES} bytes)"}
        bytes_before = utf8_size(before)
        if gated:
            rec = self._record_change(project, chat_id, message_id, rel, kind, before, content, "write_file",
                                      {"beforeExists": existed, "action": action, "applied": False})
            self._log(f"coding tool write pending id={project['id']} path={rel} kind={kind} change={rec['id']}")
            return {"ok": True, "path": rel, "kind": kind, "action": action, "applied": False,
                    "pending_approval": True, "bytes_before": bytes_before, "bytes_after": utf8_size(content),
                    "added": rec["added"], "removed": rec["removed"], "change_id": rec["id"],
                    "note": f"{rel} is waiting for your approval in the Change log. Nothing was written yet."}
        written = self._atomic_write_text(real, content, cancel=cancel)
        rec = self._record_change(project, chat_id, message_id, rel, kind, before, content, "write_file",
                                  {"beforeExists": existed, "action": action, "applied": True})
        self._log(f"coding tool write id={project['id']} path={rel} kind={kind} bytes={written} change={rec['id']}")
        return {"ok": True, "path": rel, "kind": kind, "action": action, "applied": True,
                "bytes_before": bytes_before, "bytes_after": written,
                "added": rec["added"], "removed": rec["removed"], "change_id": rec["id"]}

    def _tool_edit_file(self, project, args, chat_id, message_id, acceptance="auto", cancel=None):
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        path = args.get("path")
        old_text = args.get("old_text")
        new_text = args.get("new_text")
        if not isinstance(old_text, str) or not old_text:
            return {"ok": False, "error": "old_text is required and must not be empty"}
        if not isinstance(new_text, str):
            return {"ok": False, "error": "new_text must be a text string"}
        if "\x00" in new_text:
            return {"ok": False, "error": "new text must not hold null bytes"}
        _lexical, real, rel = self._resolve(project, path)
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}"}
        if not real.is_file():
            return {"ok": False, "error": f"file does not exist: {rel}. Use write_file to make a new file."}
        if over_limit(real.stat().st_size, READ_MAX_BYTES):
            return {"ok": False, "error": f"file is over the read limit: {rel}"}
        raw = real.read_bytes()
        try:
            before = self._decode_text(raw, rel)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        hits = before.count(old_text)
        if hits == 0:
            return {"ok": False, "error": (f"the old text was not found in {rel}. Read the file again and "
                                            f"copy the exact text to replace.")}
        if hits > 1:
            return {"ok": False, "error": (f"the old text appears {hits} times in {rel}. Add more surrounding "
                                            f"text so it matches exactly once.")}
        after = before.replace(old_text, new_text, 1)
        cap = self._check_snapshot_cap(rel, before, after)
        if cap:
            return cap
        try:
            needed = self._check_free_space(real, after, rel)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if over_limit(needed, WRITE_MAX_BYTES):
            return {"ok": False, "error": f"file is too large to write (write limit {WRITE_MAX_BYTES} bytes)"}
        bytes_before = utf8_size(before)
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        gated = self._needs_approval(project, chat_id, "write", acceptance)
        if gated:
            rec = self._record_change(project, chat_id, message_id, rel, "modified", before, after, "edit_file",
                                      {"beforeExists": True, "action": "write", "applied": False})
            self._log(f"coding tool edit pending id={project['id']} path={rel} change={rec['id']}")
            return {"ok": True, "path": rel, "kind": "modified", "action": "write", "applied": False,
                    "pending_approval": True, "bytes_before": bytes_before, "bytes_after": utf8_size(after),
                    "added": rec["added"], "removed": rec["removed"], "change_id": rec["id"],
                    "note": f"{rel} is waiting for your approval in the Change log. Nothing was written yet."}
        written = self._atomic_write_text(real, after, cancel=cancel)
        rec = self._record_change(project, chat_id, message_id, rel, "modified", before, after, "edit_file",
                                  {"beforeExists": True, "action": "write", "applied": True})
        self._log(f"coding tool edit id={project['id']} path={rel} bytes={written} change={rec['id']}")
        return {"ok": True, "path": rel, "kind": "modified", "action": "write", "applied": True,
                "bytes_before": bytes_before, "bytes_after": written,
                "added": rec["added"], "removed": rec["removed"], "change_id": rec["id"]}

    def _tool_create_folder(self, project, args, chat_id, message_id, acceptance="auto", cancel=None):
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        path = args.get("path")
        _lexical, real, rel = self._resolve(project, path)
        if real.is_dir():
            return {"ok": True, "path": rel, "kind": "created", "folder": True, "existed": True,
                    "note": "the folder already exists"}
        if real.exists():
            return {"ok": False, "error": f"a file already exists at this path: {rel}"}
        if not self._inside(str(real), str(self._project_root(project))):
            return {"ok": False, "error": f"path is outside the project folder: {rel}"}
        gated = self._needs_approval(project, chat_id, "make_folder", acceptance)
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        if not gated:
            real.mkdir(parents=True, exist_ok=True)
        rec = self._record_change(project, chat_id, message_id, rel, "created", "", "", "create_folder",
                                  {"folder": True, "beforeExists": False, "action": "make_folder",
                                   "applied": not gated})
        self._log(f"coding tool create_folder id={project['id']} path={rel} applied={not gated} change={rec['id']}")
        out = {"ok": True, "path": rel, "kind": "created", "folder": True, "existed": False,
               "action": "make_folder", "applied": not gated, "change_id": rec["id"]}
        if gated:
            out["pending_approval"] = True
            out["note"] = f"Folder {rel} is waiting for your approval in the Change log. Nothing was made yet."
        return out

    def _tool_rename_file(self, project, args, chat_id, message_id, acceptance="auto", cancel=None):
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        old_in = args.get("path")
        new_in = args.get("new_path") or args.get("to")
        if not isinstance(new_in, str) or not new_in.strip():
            return {"ok": False, "error": "new_path is required"}
        _lo, old_real, old_rel = self._resolve(project, old_in)
        _ln, new_real, new_rel = self._resolve(project, new_in)
        if not old_real.exists():
            return {"ok": False, "error": f"file or folder does not exist: {old_rel}"}
        if new_real == old_real:
            return {"ok": False, "error": f"the new path is the same as the old path: {old_rel}"}
        if new_real.exists():
            return {"ok": False, "error": f"the new path already exists: {new_rel}"}
        is_folder = old_real.is_dir()
        if is_folder:
            if self._inside(str(new_real), str(old_real)):
                return {"ok": False, "error": f"cannot move a folder inside itself: {old_rel}"}
            before = after = ""
        else:
            try:
                raw = old_real.read_bytes()
                before = after = self._decode_text(raw, old_rel)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
        if not self._inside(str(new_real.parent), str(self._project_root(project))):
            return {"ok": False, "error": f"path is outside the project folder: {new_rel}"}
        gated = self._needs_approval(project, chat_id, "rename", acceptance)
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        if not gated:
            new_real.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.rename(str(old_real), str(new_real))
            except OSError as exc:
                return {"ok": False, "error": f"rename failed: {exc}"}
        rec = self._record_change(project, chat_id, message_id, new_rel, "renamed", before, after, "rename_file",
                                  {"folder": is_folder, "beforeExists": not is_folder, "action": "rename",
                                   "applied": not gated, "oldPath": old_rel})
        self._log(f"coding tool rename id={project['id']} from={old_rel} to={new_rel} applied={not gated} change={rec['id']}")
        out = {"ok": True, "path": new_rel, "old_path": old_rel, "kind": "renamed", "folder": is_folder,
               "action": "rename", "applied": not gated, "change_id": rec["id"]}
        if gated:
            out["pending_approval"] = True
            out["note"] = f"Rename {old_rel} to {new_rel} is waiting for your approval in the Change log. Nothing was moved yet."
        return out

    def _tool_delete_file(self, project, args, chat_id, message_id, acceptance="auto", cancel=None):
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        path = args.get("path")
        _lex, real, rel = self._resolve(project, path)
        if real.is_dir():
            return {"ok": False, "error": f"path is a folder, not a file: {rel}. delete_file removes files only."}
        if not real.is_file():
            return {"ok": False, "error": f"file does not exist: {rel}"}
        try:
            raw = real.read_bytes()
            before = self._decode_text(raw, rel)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        gated = self._needs_approval(project, chat_id, "delete", acceptance)
        if _is_cancelled(cancel):
            return _stopped_tool_result()
        if not gated:
            try:
                real.unlink()
            except OSError as exc:
                return {"ok": False, "error": f"delete failed: {exc}"}
        rec = self._record_change(project, chat_id, message_id, rel, "deleted", before, "", "delete_file",
                                  {"beforeExists": True, "action": "delete", "applied": not gated})
        self._log(f"coding tool delete id={project['id']} path={rel} applied={not gated} change={rec['id']}")
        out = {"ok": True, "path": rel, "kind": "deleted", "action": "delete", "applied": not gated,
               "removed": rec["removed"], "change_id": rec["id"]}
        if gated:
            out["pending_approval"] = True
            out["note"] = f"Delete {rel} is waiting for your approval in the Change log. Nothing was deleted yet."
        return out
