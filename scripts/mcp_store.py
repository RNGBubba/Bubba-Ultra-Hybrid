#!/usr/bin/env python3
"""Pass 108: MCP tool-server store and pending approval store.

Server records live in <website data>/mcp/servers.json (never served, never in
git). Each record has:
  id            short slug (lowercase letters, digits and dash)
  name          plain display name
  transport     "stdio" or "http"
  command, args for stdio
  url           for http
  env           extra environment values (a value may point to a private file)
  env_file      optional private KEY=VALUE file
  enabled       disabled servers are never contacted
  auto_approve  True runs tools without asking first; default False
  timeout       seconds for each request (default 30)

Secrets stay on disk: the public view lists env keys only and never a value.
Pending approvals live in <website data>/mcp/pending.json: an MCP tool call
waits there until the user presses Keep (run it) or Deny (drop it, never run).
"""
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

SERVER_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TRANSPORTS = ("stdio", "http")
DEFAULT_TIMEOUT_S = 30


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower()).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    s = s[:24].strip("-")
    if s and not s[0].isalpha():
        s = "s-" + s[:22].rstrip("-")
    return s


def _parse_bool(value, default=True):
    if isinstance(value, bool):
        return value
    v = str(value if value is not None else "").strip().lower()
    if v in ("false", "no", "off", "0"):
        return False
    if v in ("true", "yes", "on", "1"):
        return True
    return default


def _parse_timeout(value, default=DEFAULT_TIMEOUT_S):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError("Timeout must be a number of seconds between 1 and 600")
    try:
        t = float(value)
    except (TypeError, ValueError):
        raise ValueError("Timeout must be a number of seconds between 1 and 600")
    if not (1 <= t <= 600):
        raise ValueError("Timeout must be between 1 and 600 seconds")
    return int(t) if float(t).is_integer() else round(t, 1)


def _check_env_file_path(value, root):
    text = str(value or "").strip()
    if not text:
        return ""
    p = Path(text)
    if not p.is_absolute():
        p = (Path(root) / p)
    try:
        resolved = p.resolve()
        resolved.relative_to(Path(root).resolve())
    except Exception:
        raise ValueError("The env file path must stay inside the install folder (for example private/mcp.env)")
    return str(text).replace("\\", "/")


class McpStore:
    def __init__(self, root, data_dir, template_path=None, log=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.mcp_dir = self.data_dir / "mcp"
        self.servers_file = self.mcp_dir / "servers.json"
        self.template_path = Path(template_path) if template_path else (self.root / "config" / "mcp.json")
        self.log = log or (lambda msg: None)
        self._lock = threading.Lock()
        self.ensure_file()

    # ---------- storage ----------

    def ensure_file(self):
        with self._lock:
            self.mcp_dir.mkdir(parents=True, exist_ok=True)
            if self.servers_file.is_file():
                return
            servers = []
            if self.template_path.is_file():
                try:
                    data = json.loads(self.template_path.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and isinstance(data.get("servers"), list):
                        servers = [s for s in data["servers"] if isinstance(s, dict)]
                except Exception:
                    servers = []
            self._write({"servers": servers})

    def _write(self, data):
        self.mcp_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.servers_file.with_name(self.servers_file.name + f".tmp-{os.getpid()}-{threading.get_ident()}")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.servers_file)

    def _read(self):
        if not self.servers_file.is_file():
            return []
        try:
            data = json.loads(self.servers_file.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = data.get("servers") if isinstance(data, dict) else data
        return [r for r in (rows or []) if isinstance(r, dict)]

    def raw_servers(self):
        return [dict(r) for r in self._read()]

    def enabled_servers(self):
        """Every enabled server with its real settings (internal use only)."""
        return [dict(r) for r in self._read() if r.get("enabled", True) is not False]

    def get_raw(self, sid):
        sid = str(sid or "").strip().lower()
        for r in self._read():
            if r.get("id") == sid:
                return dict(r)
        return None

    @staticmethod
    def _public(rec):
        """Public view: no secret values, only env key names and where values come from."""
        env = rec.get("env") or {}
        out = {
            "id": rec.get("id") or "", "name": rec.get("name") or rec.get("id") or "",
            "transport": rec.get("transport") or "stdio",
            "command": rec.get("command") or "", "args": list(rec.get("args") or []),
            "url": rec.get("url") or "",
            "env_keys": list(env.keys()),
            "env": {k: "" for k in env.keys()},
            "env_file": rec.get("env_file") or "",
            "enabled": rec.get("enabled", True) is not False,
            "auto_approve": bool(rec.get("auto_approve")),
            "timeout": rec.get("timeout", DEFAULT_TIMEOUT_S),
            "has_env": bool(env) or bool(rec.get("env_file")),
        }
        return out

    def list_servers(self):
        rows = [self._public(r) for r in self._read()]
        return {"ok": True, "servers": rows, "count": len(rows),
                "config_file": self._rel(self.servers_file),
                "template_file": self._rel(self.template_file_path())}

    def template_file_path(self):
        try:
            return self.template_path.resolve().relative_to(self.root.resolve()).as_posix()
        except Exception:
            return "config/mcp.json"

    def _rel(self, path):
        try:
            return Path(path).resolve().relative_to(self.root.resolve()).as_posix()
        except Exception:
            return str(path)

    # ---------- validation and save ----------

    def save_server(self, body, dry_run=False):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid_in = str(body.get("id") or "").strip().lower()
        existing = None
        if sid_in:
            if not SERVER_ID_RE.fullmatch(sid_in):
                raise ValueError("Server ID must start with a letter and use lowercase letters, digits or dash (max 24)")
            existing = self.get_raw(sid_in)
        name = body.get("name")
        if name is None and existing:
            name = existing.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Server name is required")
        name = " ".join(name.split())
        if len(name) > 80:
            raise ValueError("Server name must be at most 80 characters")
        transport = str(body.get("transport") if body.get("transport") is not None
                        else (existing or {}).get("transport") or "stdio").strip().lower()
        if transport not in TRANSPORTS:
            raise ValueError("Transport must be stdio or http")
        command = str(body.get("command") if body.get("command") is not None
                      else (existing or {}).get("command") or "").strip()
        args_in = body.get("args") if body.get("args") is not None else (existing or {}).get("args")
        if isinstance(args_in, str):
            args = [a for a in args_in.strip().splitlines() if a.strip()] if "\n" in args_in else (args_in.split() if args_in.strip() else [])
        elif isinstance(args_in, list):
            args = [str(a) for a in args_in if str(a).strip() != "" or a == ""]
        elif args_in is None:
            args = []
        else:
            raise ValueError("Args must be a list of text values")
        if any("\n" in a or "\r" in a for a in args):
            raise ValueError("Args values must be one line each")
        url = str(body.get("url") if body.get("url") is not None
                  else (existing or {}).get("url") or "").strip()
        if transport == "stdio":
            if not command:
                raise ValueError("Command is required for a stdio tool server")
            if "\n" in command or "\r" in command:
                raise ValueError("Command must be one line")
            url = ""
        else:
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise ValueError("URL must start with http:// or https:// and name a host")
            command, args = "", []
        old_env = dict((existing or {}).get("env") or {})
        env_in = body.get("env")
        env = {}
        if env_in in ({}, "") and existing:
            env = old_env
        elif env_in is not None:
            if isinstance(env_in, str):
                pairs = {}
                for line in env_in.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" not in line:
                        raise ValueError("Each env line must look like KEY=VALUE")
                    k, v = line.split("=", 1)
                    pairs[k.strip()] = v.strip()
                env_in = pairs
            if not isinstance(env_in, dict):
                raise ValueError("Env must be an object of names to values")
            for k, v in env_in.items():
                key = str(k).strip()
                if not key:
                    continue
                if not ENV_KEY_RE.fullmatch(key):
                    raise ValueError(f"Env key {key!r} must use letters, digits and underscore only")
                val = "" if v is None else str(v)
                if "\n" in val or "\r" in val:
                    raise ValueError("Env values must be one line; use file:<path> to point at a private file")
                if val == "" and key in old_env:
                    env[key] = old_env[key]
                elif val != "":
                    env[key] = val
        elif existing:
            env = old_env
        env_file_in = body.get("env_file") if "env_file" in body else (existing or {}).get("env_file")
        env_file = _check_env_file_path(env_file_in, self.root) if env_file_in is not None else ""
        enabled_in = body.get("enabled") if body.get("enabled") is not None else (
            (existing or {}).get("enabled", True))
        enabled = _parse_bool(enabled_in, True)
        auto_in = body.get("auto_approve") if body.get("auto_approve") is not None else (
            (existing or {}).get("auto_approve", False))
        auto_approve = _parse_bool(auto_in, False)
        timeout_in = body.get("timeout") if body.get("timeout") not in (None, "") else (
            (existing or {}).get("timeout", DEFAULT_TIMEOUT_S))
        timeout = _parse_timeout(timeout_in)

        if existing:
            sid = existing["id"]
        else:
            sid = sid_in or slugify(name)
            if not SERVER_ID_RE.fullmatch(sid):
                raise ValueError("Server name must start with a letter and use letters, digits or dash for its id")
            if self.get_raw(sid) is not None:
                raise ValueError(f"A tool server with the ID {sid!r} already exists; edit it or pick another name")
        rec = {"id": sid, "name": name, "transport": transport,
               "command": command, "args": args, "url": url,
               "env": env, "env_file": env_file,
               "enabled": enabled, "auto_approve": auto_approve, "timeout": timeout}
        if dry_run:
            return dict(rec)
        with self._lock:
            rows = self._read()
            replaced = False
            for i, r in enumerate(rows):
                if r.get("id") == sid:
                    rows[i] = rec
                    replaced = True
                    break
            if not replaced:
                rows.append(rec)
            self._write({"servers": rows})
        self.log(f"mcp server saved id={sid} transport={transport} enabled={enabled} auto_approve={auto_approve}")
        out = self.list_servers()
        out["server"] = self._public(rec)
        return out

    def delete_server(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid = str(body.get("id") or "").strip().lower()
        if not SERVER_ID_RE.fullmatch(sid):
            raise ValueError("Server ID is not valid")
        with self._lock:
            rows = self._read()
            keep = [r for r in rows if r.get("id") != sid]
            if len(keep) == len(rows):
                raise ValueError(f"Tool server not found: {sid}")
            self._write({"servers": keep})
        self.log(f"mcp server deleted id={sid}")
        out = self.list_servers()
        out["note"] = f"Deleted tool server {sid}."
        return out


class McpPendingStore:
    """MCP tool calls waiting for a yes from the user (Keep runs, Deny drops)."""

    def __init__(self, data_dir, log=None):
        self.data_dir = Path(data_dir)
        self.mcp_dir = self.data_dir / "mcp"
        self.file = self.mcp_dir / "pending.json"
        self.log = log or (lambda msg: None)
        self._lock = threading.Lock()

    def _read(self):
        if not self.file.is_file():
            return []
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = data.get("pending") if isinstance(data, dict) else data
        return [r for r in (rows or []) if isinstance(r, dict)]

    def _write(self, rows):
        self.mcp_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_name(self.file.name + f".tmp-{os.getpid()}-{threading.get_ident()}")
        # Keep the newest 200 records so the file cannot grow without limit.
        rows = rows[-200:]
        tmp.write_text(json.dumps({"pending": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.file)

    def add(self, rec):
        with self._lock:
            rid = f"mcp-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
            item = dict(rec)
            item.update({"id": rid, "state": "pending", "created": time.strftime("%Y-%m-%d %H:%M:%S")})
            rows = self._read()
            rows.append(item)
            self._write(rows)
        self.log(f"mcp pending id={rid} server={item.get('server')} tool={item.get('tool')}")
        return item

    def get(self, rid):
        for r in self._read():
            if r.get("id") == rid:
                return dict(r)
        return None

    def set_state(self, rid, state, extra=None):
        with self._lock:
            rows = self._read()
            for r in rows:
                if r.get("id") == rid:
                    r["state"] = state
                    r["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    for k, v in (extra or {}).items():
                        r[k] = v
                    self._write(rows)
                    return dict(r)
        return None

    def pending_for_message(self, message_id):
        return [self.public(r) for r in self._read()
                if r.get("message_id") == message_id and r.get("state") == "pending"]

    @staticmethod
    def public(rec):
        return {"id": rec.get("id"), "kind": "mcp", "server": rec.get("server") or "",
                "server_name": rec.get("server_name") or rec.get("server") or "",
                "tool": rec.get("tool") or "", "tool_name": rec.get("tool") or "",
                "namespace": rec.get("namespace") or "", "args": rec.get("args") or {},
                "chat_id": rec.get("chat_id") or "", "message_id": rec.get("message_id") or "",
                "project_id": rec.get("project_id") or "", "state": rec.get("state") or "pending",
                "created": rec.get("created") or "", "error": rec.get("error") or ""}
