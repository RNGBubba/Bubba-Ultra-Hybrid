#!/usr/bin/env python3
"""Pass 108: MCP (Model Context Protocol) client for BubbaAI tool servers.

One standard way to connect to outside tool servers (programs that offer tools
over stdio pipes or HTTP). This module is the client side only. It uses the
Python standard library and makes no network calls of its own; it talks only to
the server the user configured.

What it does:
  - handshake (initialize, then notifications/initialized),
  - tools/list (with pagination by cursor),
  - tools/call with arguments,
  - resources/list when the server offers resources,
  - clean shutdown (close stdin, stop the child process).

Every failure raises McpError with a plain message that names the server and
what went wrong (timeout, dead server, bad reply, refused request).
"""
import http.client
import json
import os
import queue
import socket
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_VERSION = "2024-11-05"
CLIENT_INFO = {"name": "bubba-website", "version": "1.0"}
DEFAULT_TIMEOUT_S = 30
MAX_MCP_MESSAGE_BYTES = 8 * 1024 * 1024
TOOL_NAME_RE = re.compile(r"[^A-Za-z0-9_-]+")
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class McpError(Exception):
    """One clear failure from a tool server (connect, timeout, protocol, call)."""


def tool_namespace(server_id, tool_name):
    """Namespaced model-facing tool name: mcp__<server id>__<tool name>.

    Server ids use lowercase letters, digits and dash only, so the double
    underscore separator never appears inside an id. Tool names are reduced to
    letters, digits, underscore and dash and capped at 64 characters (the model
    tool-name limit). Built-in tools never start with mcp__, so no collision.
    """
    sid = TOOL_NAME_RE.sub("_", str(server_id or "server").strip().lower()) or "server"
    tname = TOOL_NAME_RE.sub("_", str(tool_name or "tool").strip()) or "tool"
    prefix = f"mcp__{sid}__"
    room = max(1, 64 - len(prefix))
    return prefix + tname[:room]


def _server_name(server):
    return str((server or {}).get("name") or (server or {}).get("id") or "tool server")


def _resolve_inside(value, root):
    p = Path(str(value))
    if not p.is_absolute():
        p = (Path(root or ROOT) / p)
    try:
        return p.resolve()
    except Exception:
        return p


def _read_secret_value(spec, root, label):
    """Read one env value from a private file: 'file:<path>' or 'file:<path>#KEY'."""
    body = spec[len("file:"):].strip()
    key = ""
    if "#" in body:
        body, key = body.rsplit("#", 1)
        key = key.strip()
    path = _resolve_inside(body.strip(), root)
    if not path.is_file():
        raise McpError(f"env value for {label} points to a private file that does not exist: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise McpError(f"env value for {label} could not be read from {path}: {e}")
    if key:
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return v.strip()
        raise McpError(f"private file {path} has no {key} entry for {label}")
    return text.strip()


def resolve_env(server, root=None):
    """Build the child process env: current env, then env_file, then env values.

    env values may be plain text or point to a private file:
      "file:private/mcp.env"        -> whole file text (trimmed)
      "file:private/mcp.env#KEY"    -> the KEY=VALUE line's value
    """
    root = Path(root) if root else ROOT
    env = os.environ.copy()
    env_file = str((server or {}).get("env_file") or "").strip()
    if env_file:
        path = _resolve_inside(env_file, root)
        if not path.is_file():
            raise McpError(f"env file for {_server_name(server)} does not exist: {path}")
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            raise McpError(f"env file for {_server_name(server)} could not be read: {e}")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            if ENV_KEY_RE.fullmatch(k):
                env[k] = v.strip().strip('"').strip("'")
    for k, v in ((server or {}).get("env") or {}).items():
        key = str(k).strip()
        if not ENV_KEY_RE.fullmatch(key):
            raise McpError(f"env key {key!r} on {_server_name(server)} is not a valid variable name")
        val = "" if v is None else str(v)
        if val.strip().lower().startswith("file:"):
            val = _read_secret_value(val.strip(), root, f"{_server_name(server)} {key}")
        env[key] = val
    return env


def _content_text(content):
    """Flatten MCP content items into plain text for the model."""
    parts = []
    for item in content or []:
        if isinstance(item, str):
            parts.append(item)
            continue
        if not isinstance(item, dict):
            parts.append(json.dumps(item, ensure_ascii=False))
            continue
        typ = item.get("type")
        if typ == "text":
            parts.append(str(item.get("text") or ""))
        elif typ == "resource":
            res = item.get("resource") or {}
            if res.get("text") is not None:
                parts.append(str(res.get("text")))
            else:
                parts.append(f"[resource {res.get('uri') or ''} {res.get('mimeType') or ''}]")
        elif typ == "resource_link":
            parts.append(f"[resource link {item.get('uri') or ''} {item.get('name') or ''}]")
        else:
            parts.append(json.dumps(item, ensure_ascii=False))
    return "\n".join(p for p in parts if p is not None)


class _StdioTransport:
    def __init__(self, server, root=None, timeout=DEFAULT_TIMEOUT_S):
        self.server = server
        self.name = _server_name(server)
        self.timeout = float(timeout)
        command = str(server.get("command") or "").strip()
        if not command:
            raise McpError(f"Tool server {self.name!r} has no command to start")
        args = server.get("args") or []
        if isinstance(args, str):
            args = args.split()
        if not isinstance(args, list):
            raise McpError(f"Tool server {self.name!r} args must be a list of text")
        cmd = [command] + [str(a) for a in args]
        if not (Path(command).is_file() or shutil.which(command)):
            raise McpError(f"Tool server {self.name!r} could not start: command not found: {command}")
        try:
            env = resolve_env(server, root)
        except McpError:
            raise
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self.proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=env, text=True, encoding="utf-8", errors="replace", bufsize=1, **kwargs)
        except OSError as e:
            raise McpError(f"Tool server {self.name!r} could not start: {e}")
        self._queue = queue.Queue()
        self._stderr = []
        self._closed = False
        self._reader = threading.Thread(target=self._read_stdout, daemon=True)
        self._reader.start()
        self._err_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self._err_reader.start()

    def _read_stdout(self):
        stream = self.proc.stdout
        try:
            while True:
                line = stream.readline()
                if line == "":
                    break
                s = line.strip()
                if not s:
                    continue
                if s.lower().startswith("content-length:"):
                    try:
                        n = int(s.split(":", 1)[1].strip())
                    except ValueError:
                        continue
                    if n < 0 or n > MAX_MCP_MESSAGE_BYTES:
                        # Pass 142w: a huge or invalid frame ends the transport; never clamp and read on.
                        raise ValueError("MCP stdio frame is too large")
                    while True:
                        head = stream.readline()
                        if head in ("", "\n", "\r\n"):
                            break
                    body = stream.read(n)
                    try:
                        msg = json.loads(body)
                    except Exception:
                        continue
                    self._queue.put(msg)
                else:
                    try:
                        msg = json.loads(s)
                    except Exception:
                        # Ignore non-JSON chatter on stdout (some servers log there).
                        continue
                    self._queue.put(msg)
        except Exception:
            pass
        finally:
            self._queue.put(None)

    def _read_stderr(self):
        try:
            for line in self.proc.stderr:
                line = line.rstrip()
                if line:
                    self._stderr.append(line[-300:])
                    if len(self._stderr) > 8:
                        self._stderr.pop(0)
        except Exception:
            pass

    def _stderr_tail(self):
        return " | ".join(self._stderr[-3:])

    def _dead_message(self):
        code = None
        try:
            code = self.proc.poll()
        except Exception:
            pass
        tail = self._stderr_tail()
        msg = f"Tool server {self.name!r} stopped before answering"
        if code is not None:
            msg += f" (exit code {code})"
        if tail:
            msg += f": {tail}"
        return msg

    def _send(self, msg):
        raw = json.dumps(msg, ensure_ascii=False) + "\n"
        try:
            self.proc.stdin.write(raw)
            self.proc.stdin.flush()
        except Exception:
            raise McpError(self._dead_message())

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    def request(self, req_id, method, params=None, timeout=None, cancel=None):
        wait = self.timeout if timeout is None else float(timeout)
        msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        deadline = time.monotonic() + wait
        while True:
            if cancel is not None and getattr(cancel, "is_set", lambda: False)():
                self.close()
                raise McpError(f"stopped by you while waiting for {method}")
            left = deadline - time.monotonic()
            if left <= 0:
                raise McpError(
                    f"Tool server {self.name!r} timed out after {wait:g}s while waiting for {method}")
            try:
                got = self._queue.get(timeout=min(left, 0.25))
            except queue.Empty:
                if self.proc.poll() is not None and self._queue.empty():
                    raise McpError(self._dead_message())
                continue
            if got is None:
                raise McpError(self._dead_message())
            if not isinstance(got, dict):
                continue
            if got.get("id") == req_id and ("result" in got or "error" in got):
                if "error" in got:
                    err = got.get("error") or {}
                    if isinstance(err, dict):
                        text = str(err.get("message") or "request refused")
                        code = err.get("code")
                        raise McpError(f"Tool server {self.name!r} refused {method}: {text}"
                                       + (f" (code {code})" if code is not None else ""))
                    raise McpError(f"Tool server {self.name!r} refused {method}: {err}")
                return got.get("result")
            # A request from the server: answer ping, refuse anything else so it never waits.
            if got.get("method") and got.get("id") is not None:
                if got.get("method") == "ping":
                    self._send({"jsonrpc": "2.0", "id": got["id"], "result": {}})
                else:
                    self._send({"jsonrpc": "2.0", "id": got["id"],
                                "error": {"code": -32601, "message": "not supported by the BubbaAI client"}})
            # Notifications and unrelated messages are ignored.

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=1.0)
        except Exception:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=1.0)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        try:
            for stream in (self.proc.stdout, self.proc.stderr):
                if stream:
                    stream.close()
        except Exception:
            pass


class _HttpTransport:
    def __init__(self, server, root=None, timeout=DEFAULT_TIMEOUT_S):
        self.server = server
        self.name = _server_name(server)
        self.timeout = float(timeout)
        url = str(server.get("url") or "").strip()
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise McpError(f"Tool server {self.name!r} URL must start with http:// or https://")
        self.url = url
        self.session_id = ""
        self.headers = {"Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"}
        for k, v in ((server or {}).get("headers") or {}).items():
            self.headers[str(k)] = str(v)

    def _post(self, msg, timeout, cancel=None):
        headers = dict(self.headers)
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        raw = json.dumps(msg, ensure_ascii=False).encode("utf-8")
        parts = urlsplit(self.url)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        conn_cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
        box = {}
        done = threading.Event()
        held = {}

        def _work():
            conn = None
            try:
                conn = conn_cls(parts.hostname, parts.port, timeout=timeout)
                held["conn"] = conn
                conn.request("POST", path, body=raw, headers=headers)
                resp = conn.getresponse()
                sid = resp.getheader("Mcp-Session-Id")
                if sid:
                    self.session_id = sid
                ctype = (resp.getheader("Content-Type") or "").lower()
                raw_b = resp.read(MAX_MCP_MESSAGE_BYTES + 1)
                if len(raw_b) > MAX_MCP_MESSAGE_BYTES:
                    raise McpError(f"Tool server {self.name!r} sent a reply larger than 8 MB")
                body = raw_b.decode("utf-8", errors="replace")
                if resp.status >= 400:
                    box["http"] = (resp.status, body[:300])
                else:
                    box["res"] = (body, ctype)
                conn.close()
            except BaseException as e:  # noqa: BLE001 - re-raised on the caller thread
                box["err"] = e
            finally:
                done.set()

        if cancel is None:
            _work()
        else:
            worker = threading.Thread(target=_work, daemon=True)
            worker.start()
            while not done.wait(0.05):
                if getattr(cancel, "is_set", lambda: False)():
                    conn = held.get("conn")
                    if conn is not None:
                        try:
                            if conn.sock:
                                conn.sock.shutdown(socket.SHUT_RDWR)
                        except Exception:
                            pass
                        try:
                            conn.close()
                        except Exception:
                            pass
                    raise McpError("stopped by you while waiting for a tool server reply")
        if "http" in box:
            code, detail = box["http"]
            raise McpError(f"Tool server {self.name!r} returned HTTP {code}"
                           + (f": {detail}" if detail else ""))
        if "err" in box:
            e = box["err"]
            if isinstance(e, TimeoutError):
                raise McpError(f"Tool server {self.name!r} timed out after {timeout:g}s")
            if isinstance(e, OSError):
                raise McpError(f"Tool server {self.name!r} did not answer at {self.url}. "
                               "Check that it is running and that the address and port are right.")
            if isinstance(e, McpError):
                raise e
            raise McpError(f"Tool server {self.name!r} call failed: {type(e).__name__}: {e}")
        return box["res"]

    @staticmethod
    def _from_sse(body, req_id):
        event = {}
        for line in body.splitlines():
            if line.startswith("data:"):
                event = json.loads(line[5:].strip() or "{}")
                if isinstance(event, dict) and event.get("id") == req_id:
                    return event
        if event:
            return event
        return None

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._post(msg, self.timeout)

    def request(self, req_id, method, params=None, timeout=None, cancel=None):
        wait = self.timeout if timeout is None else float(timeout)
        msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        body, ctype = self._post(msg, wait, cancel=cancel)
        if not body.strip():
            raise McpError(f"Tool server {self.name!r} sent an empty reply to {method}")
        if "text/event-stream" in ctype:
            got = self._from_sse(body, req_id)
            if got is None:
                raise McpError(f"Tool server {self.name!r} sent no matching event for {method}")
        else:
            try:
                got = json.loads(body)
            except Exception:
                raise McpError(f"Tool server {self.name!r} sent an answer that is not JSON for {method}")
        if not isinstance(got, dict):
            raise McpError(f"Tool server {self.name!r} sent an unexpected answer for {method}")
        if "error" in got:
            err = got.get("error") or {}
            if isinstance(err, dict):
                text = str(err.get("message") or "request refused")
                code = err.get("code")
                raise McpError(f"Tool server {self.name!r} refused {method}: {text}"
                               + (f" (code {code})" if code is not None else ""))
            raise McpError(f"Tool server {self.name!r} refused {method}: {err}")
        return got.get("result")

    def close(self):
        return


class McpClient:
    """One tool-server connection: handshake, list, call, list resources, close."""

    def __init__(self, server, root=None, timeout=None, log=None):
        self.server = dict(server or {})
        self.root = Path(root) if root else ROOT
        self.name = _server_name(self.server)
        t = timeout if timeout is not None else self.server.get("timeout", DEFAULT_TIMEOUT_S)
        try:
            self.timeout = max(1.0, min(600.0, float(t)))
        except (TypeError, ValueError):
            self.timeout = float(DEFAULT_TIMEOUT_S)
        self.log = log or (lambda msg: None)
        self.transport = None
        self.server_info = {}
        self.protocol_version = ""
        self.capabilities = {}
        self._next_id = 1

    def _next(self):
        rid = self._next_id
        self._next_id += 1
        return rid

    def connect(self):
        transport_kind = str(self.server.get("transport") or "stdio").strip().lower()
        if transport_kind == "http":
            self.transport = _HttpTransport(self.server, self.root, self.timeout)
        elif transport_kind == "stdio":
            self.transport = _StdioTransport(self.server, self.root, self.timeout)
        else:
            raise McpError(f"Tool server {self.name!r} has an unknown transport: {transport_kind!r}")
        try:
            res = self.transport.request(self._next(), "initialize", {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": dict(CLIENT_INFO),
            })
            if not isinstance(res, dict):
                raise McpError(f"Tool server {self.name!r} sent an unexpected initialize result")
            self.protocol_version = str(res.get("protocolVersion") or PROTOCOL_VERSION)
            self.capabilities = res.get("capabilities") if isinstance(res.get("capabilities"), dict) else {}
            info = res.get("serverInfo") if isinstance(res.get("serverInfo"), dict) else {}
            self.server_info = {"name": str(info.get("name") or self.name),
                                "version": str(info.get("version") or "")}
            self.transport.notify("notifications/initialized")
        except Exception:
            self.close()
            raise
        self.log(f"mcp connected server={self.server.get('id')} name={self.server_info['name']} "
                 f"version={self.server_info['version']} protocol={self.protocol_version}")
        return self

    def list_tools(self, timeout=None):
        """List every tool the server offers (follows nextCursor pages)."""
        if self.transport is None:
            self.connect()
        tools = []
        cursor = None
        seen = set()
        for _ in range(50):
            params = {"cursor": cursor} if cursor else {}
            res = self.transport.request(self._next(), "tools/list", params, timeout=timeout)
            if not isinstance(res, dict):
                raise McpError(f"Tool server {self.name!r} sent an unexpected tools/list result")
            for t in (res.get("tools") or []):
                if not isinstance(t, dict):
                    continue
                nm = str(t.get("name") or "").strip()
                if not nm or nm in seen:
                    continue
                seen.add(nm)
                schema = t.get("inputSchema")
                if not isinstance(schema, dict):
                    schema = {"type": "object", "properties": {}}
                tools.append({"name": nm, "description": str(t.get("description") or ""),
                              "inputSchema": schema})
            cursor = res.get("nextCursor")
            if not cursor or cursor in seen:
                break
        return tools

    def list_resources(self, timeout=None):
        """List resources if the server offers them; [] when it does not."""
        if self.transport is None:
            self.connect()
        if "resources" not in (self.capabilities or {}):
            return []
        out = []
        cursor = None
        seen = set()
        for _ in range(50):
            params = {"cursor": cursor} if cursor else {}
            res = self.transport.request(self._next(), "resources/list", params, timeout=timeout)
            if not isinstance(res, dict):
                break
            for r in (res.get("resources") or []):
                if isinstance(r, dict) and r.get("uri"):
                    out.append({"uri": str(r.get("uri")), "name": str(r.get("name") or ""),
                                "description": str(r.get("description") or ""),
                                "mimeType": str(r.get("mimeType") or "")})
            cursor = res.get("nextCursor")
            if not cursor or cursor in seen:
                break
        return out

    def call_tool(self, tool_name, arguments=None, timeout=None, cancel=None):
        """Run one tool through the server. Returns a plain result dict.

        A tool that reports an error returns ok False with the server's text;
        transport and protocol failures raise McpError. When cancel is set,
        the transport is closed and the call ends at once.
        """
        if self.transport is None:
            self.connect()
        args = arguments if isinstance(arguments, dict) else {}
        res = self.transport.request(self._next(), "tools/call",
                                      {"name": str(tool_name), "arguments": args}, timeout=timeout,
                                      cancel=cancel)
        if not isinstance(res, dict):
            raise McpError(f"Tool server {self.name!r} sent an unexpected tools/call result for {tool_name}")
        content = res.get("content") if isinstance(res.get("content"), list) else []
        text = _content_text(content)
        if not text and res.get("structuredContent") is not None:
            text = json.dumps(res.get("structuredContent"), ensure_ascii=False)
        is_error = bool(res.get("isError"))
        out = {"ok": not is_error, "is_error": is_error, "text": text,
               "content": content, "tool": str(tool_name)}
        if res.get("structuredContent") is not None:
            out["structured"] = res.get("structuredContent")
        return out

    def close(self):
        if self.transport is not None:
            try:
                self.transport.close()
            except Exception:
                pass
            self.transport = None

    def __enter__(self):
        return self.connect()

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


def probe_server(server, root=None, timeout=None, log=None):
    """Test connection for Settings: handshake, server name and version, tools.

    Returns a dict with ok True and the server's own name, version, tool count,
    tool names and descriptions, and resource count when offered. Never raises
    for a server problem; ok is False with a clear error then.
    """
    out = {"ok": False, "id": (server or {}).get("id") or "", "name": _server_name(server),
           "version": "", "protocol": "", "tool_count": 0, "tools": [],
           "resources_offered": False, "resource_count": 0, "error": ""}
    try:
        with McpClient(server, root=root, timeout=timeout, log=log) as cli:
            tools = cli.list_tools()
            resources = []
            if "resources" in (cli.capabilities or {}):
                try:
                    resources = cli.list_resources()
                except McpError:
                    resources = []
            out.update({
                "ok": True,
                "name": cli.server_info.get("name") or out["name"],
                "configured_name": _server_name(server),
                "version": cli.server_info.get("version") or "",
                "protocol": cli.protocol_version,
                "tool_count": len(tools),
                "tools": [{"name": t["name"], "description": t["description"]} for t in tools],
                "resources_offered": "resources" in (cli.capabilities or {}),
                "resource_count": len(resources),
            })
    except McpError as e:
        out["error"] = str(e)
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


if __name__ == "__main__":
    # Light manual check: python scripts/mcp_client.py <server.json or server id>
    import argparse
    ap = argparse.ArgumentParser(description="Probe one BubbaAI tool server (MCP)")
    ap.add_argument("server", help="path to a JSON server record or server id in website/data/mcp/servers.json")
    ap.add_argument("--data-dir", default="")
    args = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bubba_paths as bp  # noqa: E402
    record = None
    p = Path(args.server)
    if p.is_file():
        record = json.loads(p.read_text(encoding="utf-8"))
    else:
        data_dir = Path(args.data_dir) if args.data_dir else bp.resolve_value("website/data", bp.ROOT)
        sfile = data_dir / "mcp" / "servers.json"
        if sfile.is_file():
            data = json.loads(sfile.read_text(encoding="utf-8"))
            record = next((s for s in (data.get("servers") or []) if s.get("id") == args.server), None)
    if not record:
        print(json.dumps({"ok": False, "error": "server not found"}, ensure_ascii=False))
        raise SystemExit(1)
    print(json.dumps(probe_server(record, root=bp.ROOT), indent=2, ensure_ascii=False))
