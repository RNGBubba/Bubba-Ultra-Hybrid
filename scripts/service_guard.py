#!/usr/bin/env python3
"""One shared request guard and port map for every BubbaAI HTTP service.

One port map:
  llama-swap 8080, Bubba 4B 8081, drafter slot 8082, Ornith 8083,
  memory service 8084, memory embed 8085, memory rerank 8086,
  J-Space 8087, graph 8088, website 8089.
Every service, the launcher, the stop script and the config generator read these
values. Health checks must prove that the expected service answers, not just
that any HTTP server returns 200.

Request rules:
- Host header must be 127.0.0.1 or localhost on the service's own port (403).
- POST requests must be Content-Type: application/json (415).
- On GET and POST, if an Origin header is present it must be http://127.0.0.1:<port>
  or http://localhost:<port> for an allowed port (403 otherwise). For the tool
  services the only allowed caller is the website on port 8089. Requests with no
  Origin (local scripts and the website server itself) are allowed after the Host check.
- POST bodies are capped at 2,000,000 bytes and must be a JSON object (400/413).
  A Content-Length body or a Transfer-Encoding: chunked body (a body sent in
  size-labelled pieces) is decoded on accepted POSTs; an over-cap body gets 413.
  A malformed or incomplete chunked body is a 400 with Connection: close (fix
  pass 11), and an over-cap body of either kind is refused before it is read.
- A rejected POST reply (403/413/415) first drains up to 1,048,576 bytes of the
  body (Content-Length or Transfer-Encoding: chunked), sends Connection: close,
  then closes cleanly: it discards the rest for up to 5 s (16 MB cap) so the
  client reads the reply on Windows and a worker cannot hang.
"""
import atexit
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import time
import traceback
import urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

MAX_BODY_BYTES = 2_000_000
DRAIN_CAP = 1024 * 1024
DRAIN_LINGER_SECONDS = 5.0
DRAIN_LINGER_MAX_BYTES = 16 * 1024 * 1024

DEFAULT_PORT_BASE = 8080
PORT_OFFSETS = {
    "llama_swap": 0,
    "model_4b": 1,
    "slot": 2,
    "ornith": 3,
    "memory": 4,
    "memory_embed": 5,
    "memory_rerank": 6,
    "jspace": 7,
    "graph": 8,
    "website": 9,
    "freedive": 10,
}


def port_map_for_base(base):
    """Single owner for every port map derived from a port base.

    Checks the range and returns the ports plus all derived maps. No other
    module should build or normalize its own copy of these numbers.
    """
    try:
        base = int(base)
    except Exception:
        raise ValueError(f"port base must be a whole number, got {base!r}")
    if base < 1024 or base + max(PORT_OFFSETS.values()) > 65535:
        raise ValueError(f"port base must be 1024 to {65535 - max(PORT_OFFSETS.values())}, got {base}")
    ports = {k: base + off for k, off in PORT_OFFSETS.items()}
    return {"base": base, "ports": ports, "fixed": frozenset(ports.values()),
            "service_ports": {k: ports[k] for k in ("memory", "jspace", "graph", "website", "freedive")},
            "child_ports": {"embed": ports["memory_embed"], "rerank": ports["memory_rerank"]},
            "website_port": ports["website"]}


def _read_port_base():
    """Read BUBBA_PORT_BASE (default 8080) so one copy can run on other ports."""
    raw = os.environ.get("BUBBA_PORT_BASE", "").strip()
    if not raw:
        return DEFAULT_PORT_BASE
    try:
        base = int(raw)
    except Exception:
        raise SystemExit(f"BUBBA_PORT_BASE must be a whole number, got {raw!r}")
    try:
        return port_map_for_base(base)["base"]
    except ValueError:
        raise SystemExit(f"BUBBA_PORT_BASE must be 1024 to {65535 - max(PORT_OFFSETS.values())}, got {base}")


def apply_port_map(base):
    """Apply one normalized port map to this module's globals; returns the map."""
    global PORT_BASE, PORT_BASE_ACTIVE, PORTS, FIXED_PORTS, SERVICE_PORTS, CHILD_PORTS, WEBSITE_PORT
    m = port_map_for_base(base)
    PORT_BASE = m["base"]
    PORT_BASE_ACTIVE = PORT_BASE != DEFAULT_PORT_BASE
    PORTS = dict(m["ports"])
    FIXED_PORTS = m["fixed"]
    SERVICE_PORTS = dict(m["service_ports"])
    CHILD_PORTS = dict(m["child_ports"])
    WEBSITE_PORT = m["website_port"]
    return m


PORT_BASE = _read_port_base()
DEFAULT_PORTS = port_map_for_base(DEFAULT_PORT_BASE)["ports"]
PORT_BASE_ACTIVE = PORT_BASE != DEFAULT_PORT_BASE
PORTS = port_map_for_base(PORT_BASE)["ports"]
FIXED_PORTS = frozenset(PORTS.values())


def port_ok(key, configured):
    """True when a config port matches the map, or the shipped port while a base is set."""
    try:
        configured = int(configured)
    except Exception:
        return False
    return configured == PORTS[key] or (PORT_BASE_ACTIVE and configured == DEFAULT_PORTS[key])
SERVICE_PORTS = {k: PORTS[k] for k in ("memory", "jspace", "graph", "website", "freedive")}
SERVICE_NAMES = {"memory": "bubba-memory", "jspace": "bubba-jspace",
                 "graph": "bubba-graph", "website": "bubba-website",
                 "freedive": "bubba-freedive"}
CHILD_PORTS = {"embed": PORTS["memory_embed"], "rerank": PORTS["memory_rerank"]}
WEBSITE_PORT = PORTS["website"]


class BodyTooLarge(Exception):
    pass


class LocalHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with no address reuse and exclusive bind on Windows."""

    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        super().server_bind()


def port_open(port, host="127.0.0.1", timeout=0.4):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def _endpoint_port(endpoint):
    try:
        return int(str(endpoint).rsplit(":", 1)[1])
    except Exception:
        return None


def port_owner(port, timeout=30):
    """Return the PID listening on <port> from netstat, or None.

    The state word is not checked (Windows localizes it); a listening socket has
    foreign port 0. Works for IPv4 and IPv6 lines. Fix pass 12: the netstat
    timeout is 30 s (was 15 s) and a failed or timed-out netstat call is retried
    once, so a loaded machine does not make an ownership check false-fail.
    """
    want = int(port)
    for _attempt in range(2):
        try:
            r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=timeout)
        except Exception:
            continue
        if r.returncode != 0:
            continue
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[0].upper() == "TCP" and _endpoint_port(parts[1]) == want \
                    and _endpoint_port(parts[2]) == 0:
                try:
                    return int(parts[-1])
                except Exception:
                    return None
        return None
    return None


def require_port_free(port, label, host="127.0.0.1"):
    """Exit with a clear message when another listener already owns the port."""
    if port_open(port, host):
        owner = port_owner(port)
        who = f"pid {owner}" if owner else "another process"
        raise SystemExit(f"[FAIL] {label}: port {port} on {host} is already in use by {who}; refusing to start")


def _get_json(port, path, timeout=1.0):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}{path}", timeout=timeout) as r:
            raw = r.read()
            if r.status != 200:
                return None
            try:
                return json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                return None
    except Exception:
        return None


def service_healthy(port, service_name=None, timeout=1.0):
    """True only when /health answers 200 with status ok and the expected service."""
    body = _get_json(port, "/health", timeout)
    if not isinstance(body, dict):
        return False
    if body.get("status") != "ok":
        return False
    if body.get("port") is not None:
        try:
            if int(body["port"]) != int(port):
                return False
        except Exception:
            return False
    if service_name and body.get("service") != service_name:
        return False
    return True


def model_healthy(port, alias, timeout=1.5):
    """True only when a llama-server answers health and lists the expected alias."""
    body = _get_json(port, "/health", timeout)
    if not isinstance(body, dict) or body.get("status") != "ok":
        return False
    models = _get_json(port, "/v1/models", timeout)
    if not isinstance(models, dict):
        return False
    data = models.get("data")
    if not isinstance(data, list):
        return False
    return any(isinstance(m, dict) and m.get("id") == alias for m in data)


def swap_healthy(port=None, timeout=1.0):
    """True only when llama-swap answers /health and /running with its JSON shape."""
    port = PORTS["llama_swap"] if port is None else int(port)
    if not port_open(port, "127.0.0.1", timeout=timeout):
        return False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}/health", timeout=timeout) as r:
            if r.status != 200:
                return False
    except Exception:
        return False
    body = _get_json(port, "/running", timeout)
    return isinstance(body, dict) and isinstance(body.get("running"), list)


def host_allowed(host_header, port):
    host = str(host_header or "").strip().lower()
    if not host:
        return False
    if host == f"127.0.0.1:{int(port)}" or host == f"localhost:{int(port)}":
        return True
    if ":" not in host:
        return int(port) == 80 and host in ("127.0.0.1", "localhost")
    try:
        u = urlsplit("//" + host)
        up = u.port
    except Exception:
        return False
    if u.netloc != host or u.path or u.query or u.fragment or u.username is not None or u.password is not None:
        return False
    if u.hostname not in ("127.0.0.1", "localhost"):
        return False
    return up in (None, int(port))


def origin_allowed(origin_header, port, allowed_ports=None):
    """Absent Origin is allowed. Present Origin must match an allowed local port."""
    if origin_header is None or str(origin_header).strip() == "":
        return True
    allowed = tuple(int(p) for p in (allowed_ports if allowed_ports is not None else (port,)))
    origin = str(origin_header).strip().lower()
    try:
        u = urlsplit(origin)
        up = u.port
    except Exception:
        return False
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost"):
        return False
    if up not in allowed or u.path or u.query or u.fragment or u.username is not None or u.password is not None:
        return False
    return True


def content_type_is_json(header):
    ctype = str(header or "").split(";", 1)[0].strip().lower()
    return ctype == "application/json"


def request_deadline(handler):
    """Return the monotonic deadline for the whole request (headers plus body).

    Fix pass 12: each service Handler sets 
    `self._request_deadline = time.monotonic() + self.timeout` in setup(), so the
    deadline starts when the connection is accepted and covers header reads and
    body reads. A handler built without setup() gets a deadline here.
    """
    dl = getattr(handler, "_request_deadline", None)
    if dl is None:
        try:
            seconds = float(getattr(handler, "timeout", 0) or 30)
        except Exception:
            seconds = 30.0
        dl = time.monotonic() + seconds
        handler._request_deadline = dl
    return dl


def _current_read_deadline(handler):
    """Request deadline, capped by a shorter per-call deadline (fix pass 13)."""
    dl = request_deadline(handler)
    active = getattr(handler, "_read_deadline", None)
    if isinstance(active, (int, float)) and active < dl:
        dl = active
    return dl


def _set_read_timeout(handler, deadline):
    try:
        handler._read_deadline = deadline
    except Exception:
        pass
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError("request deadline exceeded")
    try:
        per_read = float(getattr(handler, "timeout", 0) or left)
        timeout = min(left, per_read) if per_read > 0 else left
        handler.connection.settimeout(max(0.01, timeout))
    except Exception:
        pass
    return left


def _read_some(handler, n, deadline):
    """Read up to n bytes once, with the socket timeout capped at the deadline."""
    _set_read_timeout(handler, deadline)
    read1 = getattr(handler.rfile, "read1", None)
    if read1 is not None:
        return read1(n)
    return handler.rfile.read(min(n, 65536))


def _read_exact_deadline(handler, n, deadline):
    """Read up to n bytes, checking the whole-request deadline on every read."""
    buf = bytearray()
    while len(buf) < n:
        if deadline - time.monotonic() <= 0:
            raise TimeoutError("request deadline exceeded")
        chunk = _read_some(handler, min(n - len(buf), 65536), deadline)
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def _readline_deadline(handler, limit, deadline):
    """Read one newline-terminated line (max limit bytes) under the deadline."""
    buf = bytearray()
    while len(buf) < limit:
        if deadline - time.monotonic() <= 0:
            raise TimeoutError("request deadline exceeded")
        chunk = _read_some(handler, 1, deadline)
        if not chunk:
            break
        buf.extend(chunk)
        if chunk == b"\n":
            break
    return bytes(buf)


DRAIN_WAIT_SECONDS = 1.0


class _DeadlineRfile:
    """Reader wrapper that checks the whole-request deadline on every read.

    Fix pass 13: header reads now share the whole-request deadline. The base
    reader's readline() can wait on a trickled header line until the per-read
    socket timeout; this wrapper reads in chunks, sets the socket timeout to
    the time left before the deadline, and raises TimeoutError once the
    deadline has passed. Bytes read past a newline stay buffered for the next
    read.
    """

    def __init__(self, handler, base):
        self.handler = handler
        self.base = base
        self.buffer = bytearray()

    def _fill(self, deadline):
        if deadline - time.monotonic() <= 0:
            raise TimeoutError("request deadline exceeded")
        _set_read_timeout(self.handler, deadline)
        chunk = self.base.read1(4096)
        if chunk:
            self.buffer.extend(chunk)
        return bool(chunk)

    def readline(self, limit=-1):
        deadline = _current_read_deadline(self.handler)
        if limit is None or limit < 0:
            limit = 65537
        while b"\n" not in self.buffer and len(self.buffer) < limit:
            if not self._fill(deadline):
                break
        idx = self.buffer.find(b"\n")
        end = idx + 1 if idx >= 0 else min(len(self.buffer), limit)
        out = bytes(self.buffer[:end])
        del self.buffer[:end]
        return out

    def read(self, n=-1):
        deadline = _current_read_deadline(self.handler)
        if n is None or n < 0:
            while self._fill(deadline):
                pass
            out = bytes(self.buffer)
            self.buffer.clear()
            return out
        while len(self.buffer) < n:
            if not self._fill(deadline):
                break
        out = bytes(self.buffer[:n])
        del self.buffer[:n]
        return out

    def read1(self, n=-1):
        deadline = _current_read_deadline(self.handler)
        if n is None or n < 0:
            n = 65536
        if not self.buffer:
            if not self._fill(deadline):
                return b""
        out = bytes(self.buffer[:n])
        del self.buffer[:n]
        return out

    def __getattr__(self, name):
        return getattr(self.base, name)


def install_deadline_reader(handler):
    """Wrap handler.rfile so header and body reads share one request deadline."""
    if getattr(handler, "_deadline_rfile", False):
        return
    try:
        handler.rfile = _DeadlineRfile(handler, handler.rfile)
        handler._deadline_rfile = True
    except Exception:
        pass


def drain_body(handler, cap=DRAIN_CAP):
    """Read and discard a bounded request body before rejecting a POST.

    A 403/413/415 reply sent before the body is read leaves unread bytes in the
    receive buffer; Windows can then abort or reset the connection and the
    client raises ConnectionAbortedError instead of reading the reply.
    Drains up to cap bytes (1 MB by default) when Content-Length is present,
    and decodes Transfer-Encoding: chunked up to the same cap. Sets
    handler._body_fully_drained to True only when the whole body was consumed;
    close_after_reply() handles anything left after the cap.
    A body that read_json_object already consumed (for example an accepted
    chunked POST that was too large) sets _body_fully_drained, so this returns
    at once and leaves the flag set. Fix pass 11: a body refused as too large
    (over-cap Content-Length or an oversized chunk size) was not read at all;
    this returns at once instead of waiting on a body the client may never
    send, and close_after_reply discards what does arrive within its bounds.
    """
    if getattr(handler, "_body_fully_drained", False):
        return 0
    if getattr(handler, "_body_too_large", False):
        return 0
    handler._body_fully_drained = False
    try:
        cap = int(cap)
        # Fix pass 13: the pre-reply drain waits at most DRAIN_WAIT_SECONDS (1 s),
        # capped by the whole-request deadline, so a stalled rejected POST gets
        # its 403/413/415 reply quickly instead of waiting the full timeout.
        deadline = min(request_deadline(handler), time.monotonic() + DRAIN_WAIT_SECONDS)
        te = str(handler.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            got = 0
            while got < cap:
                if deadline - time.monotonic() <= 0:
                    break
                line = _readline_deadline(handler, 1024, deadline)
                if not line:
                    break
                token = line.split(b";", 1)[0].strip()
                if not re.fullmatch(rb"[0-9A-Fa-f]+", token or b""):
                    break
                try:
                    size = int(token, 16)
                except Exception:
                    break
                if size <= 0:
                    for _ in range(64):
                        trailer = _readline_deadline(handler, 1024, deadline)
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    handler._body_fully_drained = True
                    break
                want = min(size, cap - got)
                chunk = _read_exact_deadline(handler, want, deadline)
                got += len(chunk)
                if len(chunk) < want or size > want:
                    break
                _read_exact_deadline(handler, 2, deadline)
            return got
        raw_len = handler.headers.get("Content-Length")
        try:
            n = int(raw_len or 0)
        except Exception:
            return 0
        if n <= 0:
            handler._body_fully_drained = True
            return 0
        original = n
        n = min(n, cap)
        got = 0
        while got < n:
            if deadline - time.monotonic() <= 0:
                break
            chunk = _read_some(handler, min(65536, n - got), deadline)
            if not chunk:
                break
            got += len(chunk)
        handler._body_fully_drained = got >= original
        handler._body_bytes_left = original - got
        return got
    except Exception:
        return 0


def close_after_reply(handler):
    """Close a rejected POST connection cleanly after the reply is written.

    Flushes the reply, shuts down the write side, then reads and discards any
    body bytes the client is still sending. The discard is bounded twice: at
    most DRAIN_LINGER_SECONDS (5 s) and at most DRAIN_LINGER_MAX_BYTES (16 MB),
    so a worker cannot hang on a slow or endless sender. When Content-Length is
    known, the loop stops as soon as the remaining bytes are read. The caller
    sends Connection: close on the reply, so a client that is still sending
    reads the 403/413/415 reply instead of getting an aborted connection.
    """
    try:
        handler.wfile.flush()
    except Exception:
        pass
    try:
        handler.connection.shutdown(socket.SHUT_WR)
    except Exception:
        pass
    if not getattr(handler, "_body_fully_drained", False):
        left = getattr(handler, "_body_bytes_left", None)
        discarded = 0
        try:
            handler.connection.settimeout(0.25)
            deadline = time.monotonic() + DRAIN_LINGER_SECONDS
            while time.monotonic() < deadline and discarded < DRAIN_LINGER_MAX_BYTES:
                if isinstance(left, int) and left > 0 and discarded >= left:
                    break
                if isinstance(left, int) and left <= 0:
                    break
                try:
                    data = handler.connection.recv(65536)
                except socket.timeout:
                    continue
                if not data:
                    break
                discarded += len(data)
        except Exception:
            pass
    handler.close_connection = True


_TEST_CLAIM_DIR = Path(__file__).resolve().parent.parent / "tmp" / "_test_port_claims"


def _os_free_port():
    """Ask the operating system for one free loopback port (bind port 0)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _pid_alive(pid):
    """True when a process with this PID exists (best effort)."""
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.OpenProcess.restype = ctypes.c_void_p
            k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            k.WaitForSingleObject.restype = ctypes.c_ulong
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = k.OpenProcess(0x1000 | 0x00100000, False, pid)
            if not handle:
                return False
            try:
                # Fix pass 13: a terminated PID can still be opened while another
                # process holds a handle to it; the wait object is signaled when
                # the process has exited, so a dead process is not reported alive.
                return k.WaitForSingleObject(handle, 0) != 0
            finally:
                k.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def _reclaim_stale_claim(claim, expected_text):
    """Remove a stale test-port claim only if it still matches what was read.

    A per-block reclaim lock makes the check-and-unlink one step: only the
    process that wins the lock checks the content again and unlinks it; any
    other process that saw the same stale claim skips this block and moves on
    to the next one. Returns True when the caller may retry the create.
    """
    lock = claim.with_name(claim.name + ".reclaim")
    try:
        _TEST_CLAIM_DIR.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            if time.time() - lock.stat().st_mtime > 60:
                lock.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    except OSError:
        return False
    removed = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()} {time.time()}")
        try:
            current = claim.read_text(encoding="utf-8")
        except OSError:
            current = None
        if current == expected_text:
            removed = _unlink_claim_if_mine(claim, expected_text)
        else:
            removed = True
    finally:
        try:
            lock.unlink()
        except OSError:
            pass
    return removed


def _claim_test_base(cand, pid):
    """Hold one test-port block for this process with an exclusive claim file.

    The file holds the owner's real PID (for a liveness check) and the caller's
    pid argument (a label only; tests may pass made-up PIDs). A claim whose owner
    process is gone is stale and is reclaimed at once; an unreadable claim gets
    60 s to finish being written before it is treated as stale.
    """
    claim = _TEST_CLAIM_DIR / f"base-{int(cand)}.claim"
    for _ in range(3):
        try:
            _TEST_CLAIM_DIR.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(claim), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raw_claim = ""
            try:
                raw_claim = claim.read_text(encoding="utf-8")
            except Exception:
                raw_claim = ""
            owner = 0
            try:
                owner = int(raw_claim.split()[0])
            except Exception:
                owner = 0
            if owner > 0 and _pid_alive(owner):
                return False
            if owner <= 0:
                try:
                    if time.time() - claim.stat().st_mtime <= 60:
                        return False
                except OSError:
                    continue
            # Fix pass 11: one reclaimer at a time (lock file) and only unlink
            # the exact stale claim that was read, so two processes cannot
            # delete each other's fresh claim for the same block.
            if not _reclaim_stale_claim(claim, raw_claim):
                return False
            continue
        except OSError:
            return False
        token = secrets.token_hex(8)
        claim_text = f"{os.getpid()} {pid} {token}"
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(claim_text)
        except OSError:
            try:
                claim.unlink()
            except OSError:
                pass
            return False
        # Fix pass 12: the claim holds a per-claim random token. Both release
        # paths unlink only when the file still holds this exact token, so a
        # stale atexit handler from a released claim cannot delete a later
        # owner's claim (the round-12 W1 bug).
        _OWNED_CLAIMS[claim] = claim_text
        atexit.register(_atexit_release_claim, claim, claim_text)
        return True
    return False


_OWNED_CLAIMS = {}


def _unlink_claim_if_mine(claim, expected_text):
    """Unlink a claim file only when it still holds this owner's exact text.

    Fix pass 18: retry a temporary Windows sharing violation briefly and return
    False if the file still holds this owner's text. It never reports a claim
    gone while the file remains.
    """
    try:
        current = claim.read_text(encoding="utf-8")
    except FileNotFoundError:
        return True
    except OSError:
        current = None
    if not expected_text:
        return False
    if current is not None and current != expected_text:
        return False
    if current is None and not claim.exists():
        return True
    return _unlink_claim_if_mine_retry(claim, expected_text)


def _atexit_release_claim(claim, expected_text):
    _OWNED_CLAIMS.pop(claim, None)
    _unlink_claim_if_mine(claim, expected_text)


def _release_test_base(cand):
    claim = _TEST_CLAIM_DIR / f"base-{int(cand)}.claim"
    expected_text = _OWNED_CLAIMS.pop(claim, None)
    if expected_text is None:
        return True
    return _unlink_claim_if_mine(claim, expected_text)


def test_port_base(pid, offsets=(0, 2, 4, 6), start=None, tries=300):
    """Return a free test-port base for this process that no other copy holds.

    Fix pass 11: the base no longer comes from the PID alone (PIDs 1488 and 8488
    used to give the same base). It comes from a port that the operating system
    assigns as free (bind port 0, read the number, close), rounded down to a
    multiple of 40 inside the 20000..48000 test range. Fix pass 12: the test range
    stays below the Windows dynamic port range (49152..65535), so test services
    cannot collide with OS-assigned ports. Fix pass 13: the OS seed is mapped
    into the range with a modulo, so the seed is usable on Windows (the OS
    dynamic range starts at 49152, above the test range). The block is claimed with
    an exclusive claim file under `tmp/_test_port_claims` (whose owner process is
    checked for liveness, so a crashed run cannot hold it), the whole block (base
    + every offset) is checked free, and the claim is released at exit, so two
    copies of a suite cannot get the same block even when they start together. A
    busy port or a held claim steps to the next block of 40. An explicit `start`
    skips the OS seed and the claim (the unit check uses it to force a
    SystemExit).

    The probe-then-start window (a free port is checked, then a child service
    binds it a moment later) is deliberate and stays for every test helper:
    pick_free_port, test_port_base, smoke, stop ownership, paths web, guard and
    the manual J-Space check all use this one helper. The suites run locally with
    no other service on the 20000+ test range, and a port stolen in that short
    window makes the service fail to start or the health check fail, so it gives
    a loud FAIL and never a false PASS. The claim is shared state only in the
    ignored `tmp` folder and is removed on exit.
    """
    lo, hi = 20000, 48000 - max(offsets)
    if start is not None:
        base = int(start)
        for i in range(int(tries)):
            cand = base + i * 40
            if cand > hi:
                break
            if all(not port_open(cand + off) for off in offsets):
                return cand
        raise SystemExit(f"[FAIL] no free test port base found near {base}")
    span = ((hi - lo) // 40 + 1) * 40
    seed_base = None
    for _ in range(20):
        # Fix pass 14: a failed bind (OSError, for example 10048) is caught
        # inside the retry loop, so the documented PID fallback below really
        # can run after 20 failed binds instead of escaping from test_port_base.
        try:
            seed = _os_free_port()
        except OSError:
            continue
        # Fix pass 13: map the OS seed into the test range. The old rounding
        # max(lo, seed // 40 * 40) was always above 48000 on Windows because the
        # OS dynamic range starts at 49152, so every base came from the PID
        # fallback. The block still stays in 20000..48000 and is held by an
        # exclusive claim file.
        cand_base = lo + ((int(seed) % span) // 40) * 40
        if lo <= cand_base <= hi:
            seed_base = cand_base
            break
    if seed_base is None:
        # Fallback only when the OS seed bind fails after 20 tries.
        seed_base = 20000 + (int(pid) % 700) * 40
    for i in range(int(tries)):
        cand = lo + ((seed_base - lo) + i * 40) % span
        if cand > hi:
            continue
        if not _claim_test_base(cand, pid):
            continue
        if any(port_open(cand + off) for off in offsets):
            _release_test_base(cand)
            continue
        return cand
    raise SystemExit(f"[FAIL] no free test port base found near {seed_base}")


def pick_free_port(pid=None, start=None):
    """Return one free loopback test port; see test_port_base for the shared rule.

    Used by the smoke test, the stop ownership suite and the manual J-Space fix
    check so every bind-then-start helper shares one port pick (OS-assigned seed
    plus an exclusive claim, fix pass 11) and one explanation of the probe/start
    window (in test_port_base above).
    """
    return test_port_base(os.getpid() if pid is None else pid, (0,), start=start)


def write_log(path, text, failed=False):
    """Write through a per-run temp name then replace, so two runs cannot mix bytes.

    A failed run also keeps its own copy with a timestamp, PID and a counter
    (-1, -2, ... when that name is already taken), so a later rerun cannot hide
    the failed run's evidence and two failed writes in the same process and
    second cannot overwrite each other. The failed copy is written before the
    replace is tried, so a target that stays locked still keeps the copy; when
    the replace fails for a failed run, the copy path is returned.
    """
    path = Path(path)
    copy = None
    if failed:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = f"{path.stem}.fail-{stamp}-{os.getpid()}"
        n = 0
        while True:
            suffix = f"-{n}" if n else ""
            copy = path.with_name(f"{base}{suffix}{path.suffix}")
            if not copy.exists():
                break
            n += 1
        copy.write_text(text, encoding="utf-8")
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    replaced = False
    last_error = None
    try:
        tmp.write_text(text, encoding="utf-8")
        # Two suite copies may replace the same shared JSON log at the same moment;
        # Windows can refuse the replace for a few milliseconds while the other
        # copy holds the target open, so retry briefly.
        for attempt in range(50):
            try:
                os.replace(tmp, path)
                replaced = True
                break
            except PermissionError as e:
                last_error = e
                time.sleep(0.02 * (attempt + 1) if attempt < 10 else 0.2)
    except OSError as e:
        last_error = e
    if not replaced:
        try:
            tmp.unlink()
        except OSError:
            pass
        if failed:
            return copy
        raise last_error
    return copy


def check_failure_summary(res):
    """Short summary text for a run that failed on checks and raised nothing.

    This is not a traceback: an exception stores the real Python traceback,
    while a check-only failure stores this summary under the key
    failure_summary, so a .fail copy always says why the run failed.
    Fix pass 15 failure-record rule: a check-only failure is a complete record
    when it exits 1 and writes a .fail JSON with failure_summary and
    exit_code 1; a real traceback is required for crash-type failures
    (unexpected exception).
    """
    failed = [k for k, v in (res.get("checks") or {}).items() if v is not True]
    lines = ["Check failure summary (no Python exception was raised):"]
    for k in failed:
        lines.append(f"{k}: FAILED")
    if res.get("error"):
        lines.append("error: " + str(res.get("error")))
    if not failed and not res.get("error"):
        lines.append("the run set pass false without a failed check or error text")
    return "\n".join(lines)


def fail_traceback(res):
    """Return the real traceback when one exists, otherwise the check summary."""
    if res.get("traceback"):
        return res["traceback"]
    return check_failure_summary(res)


def _safe_text(value):
    """str(value) that never raises; falls back to the value's type name."""
    try:
        return str(value)
    except BaseException as e:
        try:
            return f"<{type(value).__name__} could not be printed: {type(e).__name__}>"
        except BaseException:
            return "<unprintable value>"


def _safe_format_exc():
    """traceback.format_exc() that never raises; returns a plain fallback."""
    try:
        text = traceback.format_exc()
        if isinstance(text, str) and text.strip():
            return text
        return "traceback unavailable"
    except BaseException as e:
        try:
            return f"{type(e).__name__}: traceback formatting failed"
        except BaseException:
            return "traceback formatting failed"


def _guarded_plain_text(res):
    """Plain-text form of a guarded failure, for outputs that are not .json files."""
    lines = [f"started: {res.get('started')}", f"finished: {res.get('finished')}"]
    for k, v in (res.get("checks") or {}).items():
        lines.append(f"{k}: {v}")
    if res.get("error"):
        lines.append("ERROR: " + str(res["error"]))
    if res.get("exit_code") is not None:
        lines.append(f"exit_code: {res['exit_code']}")
    if res.get("interrupts_during_fail_write"):
        lines.append(f"interrupts_during_fail_write: {res['interrupts_during_fail_write']}")
    if res.get("traceback"):
        lines.append(str(res["traceback"]))
    lines.append("RESULT: FAIL")
    return "\n".join(lines) + "\n"


def _finish_guarded_fail(res, out_paths, exit_code):
    """Write the guarded failure to every output path and report it.

    Fix pass 12: a second Ctrl+C while the failure copy is being written is
    counted (not raised) by a temporary SIGINT handler, and each output write is
    retried with a direct fallback, so a .fail copy is still written and the
    exit code stays 130; the 64-round loop is exact up to 64 interrupts (pass 16).
    """
    paths = list(out_paths) if isinstance(out_paths, (list, tuple)) else [out_paths]
    # Fix pass 10: a failure result without details (for example a SystemExit
    # raised before the vault check built its details) keeps the previous run's
    # details, so the stored baseline totals are not wiped by an error result.
    if "details" not in res:
        for path in paths:
            if Path(path).suffix.lower() != ".json":
                continue
            try:
                old = json.loads(Path(path).read_text(encoding="utf-8"))
                if isinstance(old, dict) and isinstance(old.get("details"), dict) and old["details"]:
                    res["details"] = old["details"]
                    res["details_note"] = "previous run details kept (this failed run has no new totals)"
            except Exception as e:
                res["details_note"] = ("previous run details not merged: "
                                       f"{type(e).__name__}: {_safe_text(e)}")
                print("DETAILS_KEEP_ERROR:", res["details_note"])
            break
    res.setdefault("exit_code", exit_code)
    copies = []
    # Fix pass 13: the Ctrl+C count is per run (no module global that leaks into
    # a later failure result) and it is written into the failure result and
    # printed.
    interrupts = [0]

    def _count_interrupt(signum, frame):
        interrupts[0] += 1

    old_sigint = None
    try:
        old_sigint = signal.signal(signal.SIGINT, _count_interrupt)
    except Exception:
        old_sigint = None

    def _write_outputs():
        got = []
        for path in paths:
            try:
                text = (json.dumps(res, indent=2, ensure_ascii=False)
                        if Path(path).suffix.lower() == ".json" else _guarded_plain_text(res))
            except BaseException as e:
                print("FAILED_RUN_LOG_ERROR:", f"{type(e).__name__}: {_safe_text(e)}")
                continue
            last_err = None
            written = None
            for _attempt in range(3):
                try:
                    written = write_log(path, text, failed=True)
                    last_err = None
                    break
                except BaseException as e:
                    last_err = e
                    continue
            if last_err is None:
                if written:
                    got.append(str(written))
                continue
            print("FAILED_RUN_LOG_ERROR:", f"{type(last_err).__name__}: {_safe_text(last_err)}")
            # Direct fallback: a second interrupt or a broken writer must not
            # lose the failure copy entirely.
            try:
                stamp = time.strftime("%Y%m%d-%H%M%S")
                suffix = 0
                while True:
                    extra = f"-{suffix}" if suffix else ""
                    fallback = Path(path).with_name(
                        f"{Path(path).stem}.fail-{stamp}-{os.getpid()}{extra}{Path(path).suffix}")
                    if not fallback.exists():
                        break
                    suffix += 1
                fallback.write_text(text, encoding="utf-8")
                got.append(str(fallback))
            except BaseException as e:
                print("FAILED_RUN_LOG_ERROR:", f"{type(e).__name__}: {_safe_text(e)}")
        return got

    try:
        # Fix pass 14: keep writing until the interrupt count is stable, and
        # remove the intermediate .fail copies from earlier attempts, so every
        # kept .fail copy carries the final count (two Ctrl+C keys count as 2).
        # Fix pass 15/16: the bound is 64 rewrite rounds. The recorded count is
        # exact up to 64 interrupts; 65 or more can record 64 (stated honestly).
        stale_copies = []
        copies = []
        for _write_round in range(64):
            before_write = interrupts[0]
            if before_write:
                res["interrupts_during_fail_write"] = before_write
            else:
                res.pop("interrupts_during_fail_write", None)
            fresh_copies = _write_outputs()
            copies = fresh_copies
            if interrupts[0] == before_write:
                break
            stale_copies.extend(fresh_copies)
        else:
            before_write = interrupts[0]
            if before_write:
                res["interrupts_during_fail_write"] = before_write
            copies = _write_outputs()
        for old_copy in stale_copies:
            try:
                Path(old_copy).unlink(missing_ok=True)
            except OSError:
                pass
        print("ERROR:", res["error"])
        if res.get("exit_code") is not None:
            print("EXIT_CODE:", res["exit_code"])
        if res.get("interrupts_during_fail_write"):
            print("INTERRUPTS_DURING_FAIL_WRITE:", res["interrupts_during_fail_write"])
        print(res["traceback"])
        for c in copies:
            print("FAILED_RUN_LOG:", c)
        print("RESULT: FAIL")
    finally:
        if old_sigint is not None:
            try:
                signal.signal(signal.SIGINT, old_sigint)
            except Exception:
                pass
    return exit_code


def run_guarded(suite_main, out_paths):
    """Run a suite main; an uncaught exception or a non-zero SystemExit still
    keeps a .fail copy and a real traceback.

    .json outputs get the JSON result; other outputs (for example .txt) get
    plain text. A failing log write is reported but does not escape this
    function, so every output path is tried and the exit code stays non-zero.
    Fix pass 11: the error text and the traceback are built through helpers that
    cannot raise, so an exception whose text cannot be printed, or a traceback
    that cannot be formatted, still writes the .fail copy and Ctrl+C still
    returns 130.
    """
    owned_before = set(_OWNED_CLAIMS)
    try:
        rc = int(suite_main())
        failures = _release_created_claims(owned_before)
        if failures:
            return _finish_claim_cleanup_failure(out_paths, failures)
        return rc
    except SystemExit as e:
        code = e.code
        exit_code = 1
        try:
            if code is None or code == 0:
                failures = _release_created_claims(owned_before)
                if failures:
                    return _finish_claim_cleanup_failure(out_paths, failures)
                return 0
            if isinstance(code, int):
                exit_code = code
        except BaseException:
            exit_code = 1
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"uncaught_system_exit": False},
               "error": "SystemExit: " + _safe_text(code),
               "exit_code": exit_code,
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_crash_with_claims(res, out_paths, exit_code, owned_before)
    except KeyboardInterrupt as e:
        text = _safe_text(e)
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"interrupted": False},
               "error": (f"KeyboardInterrupt: {text}" if text else "KeyboardInterrupt"),
               "exit_code": 130,
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_crash_with_claims(res, out_paths, 130, owned_before)
    except Exception as e:
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"uncaught_exception": False},
               "error": f"{type(e).__name__}: {_safe_text(e)}",
               "exit_code": 1,
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_crash_with_claims(res, out_paths, 1, owned_before)
    except BaseException as e:
        # Fix pass 13: a custom BaseException (not Exception, SystemExit or
        # KeyboardInterrupt) still keeps a .fail copy, a real traceback, exit 1.
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"uncaught_base_exception": False},
               "error": f"{type(e).__name__}: {_safe_text(e)}",
               "exit_code": 1,
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_crash_with_claims(res, out_paths, 1, owned_before)


def _read_chunked_json(handler):
    """Read a Transfer-Encoding: chunked JSON object body up to MAX_BODY_BYTES.

    Fix pass 10: the chunks are decoded under the same 2,000,000 byte cap as a
    Content-Length body. Fix pass 11: an oversized chunk size is refused before
    its data is read (the caller sends 413 at once; the stream stays unread and
    close_after_reply discards it within its 5 s / 16 MB bound), a negative or
    malformed chunk size and a missing final zero chunk are a 400 with
    Connection: close, each chunk must end with CRLF, and a read timeout becomes
    a plain "chunked body ended early" error instead of a 500. Fix pass 11
    follow-up: a trailer section that ends at EOF or exceeds 64 lines is also
    "chunked body ended early" (not a 200).
    """
    handler._body_incomplete = True
    raw = bytearray()
    read_timeout = (TimeoutError, socket.timeout)
    deadline = request_deadline(handler)

    def fail(message):
        handler._body_incomplete = True
        raise ValueError(message)

    while True:
        try:
            line = _readline_deadline(handler, 1024, deadline)
        except read_timeout:
            fail("chunked body ended early (timed out before the final zero chunk)")
        if not line:
            fail("chunked body ended early")
        if not line.endswith(b"\n"):
            fail("chunked body has an invalid chunk size")
        # Fix pass 12: RFC chunk size is plain hex digits only; Python int()
        # accepts +1F and 0x1F, which are rejected now.
        token = line.split(b";", 1)[0].strip()
        if not re.fullmatch(rb"[0-9A-Fa-f]+", token or b""):
            fail("chunked body has an invalid chunk size")
        try:
            size = int(token, 16)
        except Exception:
            fail("chunked body has an invalid chunk size")
        if size == 0:
            trailer_closed = False
            for _ in range(64):
                try:
                    trailer = _readline_deadline(handler, 1024, deadline)
                except read_timeout:
                    fail("chunked body ended early (timed out before the trailer ended)")
                if trailer in (b"\r\n", b"\n"):
                    trailer_closed = True
                    break
                if not trailer:
                    fail("chunked body ended early (before the trailer ended)")
                if not trailer.endswith(b"\n"):
                    fail("chunked body ended early (in the trailer)")
            if not trailer_closed:
                fail("chunked body ended early (trailer too long)")
            handler._body_incomplete = False
            handler._body_fully_drained = True
            break
        if len(raw) + size > MAX_BODY_BYTES:
            handler._body_chunked_too_large = True
            handler._body_too_large = True
            raise BodyTooLarge(f"request body is too large (max {MAX_BODY_BYTES} bytes)")
        try:
            chunk = _read_exact_deadline(handler, size, deadline)
        except read_timeout:
            fail("chunked body ended early (timed out inside a chunk)")
        if len(chunk) < size:
            fail("chunked body ended early")
        raw.extend(chunk)
        try:
            term = _read_exact_deadline(handler, 2, deadline)
        except read_timeout:
            fail("chunked body ended early (timed out after a chunk)")
        if term != b"\r\n":
            fail("chunked body has an invalid chunk terminator")
    try:
        body = json.loads(bytes(raw).decode("utf-8"))
    except Exception:
        raise ValueError("request body must be valid JSON")
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    return body


def read_json_object(handler):
    """Read a capped JSON object body from a BaseHTTPRequestHandler.

    Accepts Content-Length bodies and Transfer-Encoding: chunked bodies; both
    are capped at MAX_BODY_BYTES. _body_fully_drained is set only when the whole
    body was consumed, so a rejected reply knows whether it must drain more.
    """
    te = str(handler.headers.get("Transfer-Encoding") or "").lower()
    if "chunked" in te:
        return _read_chunked_json(handler)
    raw_len = handler.headers.get("Content-Length")
    try:
        n = int(raw_len or 0)
    except Exception:
        # Fix pass 12: a bad or negative Content-Length marks the body incomplete,
        # so the reply is 400 with Connection: close and the bounded linger, the
        # same as the chunked-body errors.
        handler._body_incomplete = True
        raise ValueError("Content-Length must be an integer")
    if n < 0:
        handler._body_incomplete = True
        raise ValueError("Content-Length must be zero or more")
    if n == 0:
        handler._body_fully_drained = True
        return {}
    if n > MAX_BODY_BYTES:
        handler._body_too_large = True
        handler._body_bytes_left = n
        raise BodyTooLarge(f"request body is too large (max {MAX_BODY_BYTES} bytes)")
    deadline = request_deadline(handler)
    try:
        raw = _read_exact_deadline(handler, n, deadline)
    except (TimeoutError, socket.timeout):
        handler._body_incomplete = True
        raise ValueError("request body ended early (timed out)")
    if len(raw) < n:
        handler._body_incomplete = True
        raise ValueError("request body ended early")
    handler._body_fully_drained = True
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        raise ValueError("request body must be valid JSON")
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    return body

def read_json_object_to_file(handler, tmp_dir, max_bytes=None):
    """Read a JSON object body by streaming the raw bytes to a temp file, then parse it.

    Used by the coding write routes (pass 99b) so a huge file body does not sit
    in memory as raw bytes plus decoded text plus object at once. Accepts
    Content-Length and Transfer-Encoding: chunked bodies, capped at max_bytes
    (None = MAX_BODY_BYTES), keeps the same error shapes as read_json_object,
    and removes the temp file afterwards.
    """
    cap = MAX_BODY_BYTES if max_bytes is None else int(max_bytes)
    te = str(handler.headers.get("Transfer-Encoding") or "").lower()
    chunked = "chunked" in te
    read_timeout = (TimeoutError, socket.timeout)
    if not chunked:
        raw_len = handler.headers.get("Content-Length")
        try:
            n = int(raw_len or 0)
        except Exception:
            handler._body_incomplete = True
            raise ValueError("Content-Length must be an integer")
        if n < 0:
            handler._body_incomplete = True
            raise ValueError("Content-Length must be zero or more")
        if n == 0:
            handler._body_fully_drained = True
            return {}
        if n > cap:
            handler._body_too_large = True
            handler._body_bytes_left = n
            raise BodyTooLarge(f"request body is too large (max {cap} bytes)")
    tmp_dir = Path(tmp_dir)
    tmp_path = None
    deadline = request_deadline(handler)
    total = 0
    try:
        try:
            tmp_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        tmp_path = tmp_dir / f"body-{os.getpid()}-{secrets.token_hex(6)}.json"
        with open(tmp_path, "wb") as fh:
            if not chunked:
                remaining = n
                while remaining > 0:
                    try:
                        chunk = _read_some(handler, min(remaining, 65536), deadline)
                    except read_timeout:
                        handler._body_incomplete = True
                        raise ValueError("request body ended early (timed out)")
                    if not chunk:
                        break
                    fh.write(chunk)
                    remaining -= len(chunk)
                if remaining > 0:
                    handler._body_incomplete = True
                    raise ValueError("request body ended early")
                handler._body_fully_drained = True
            else:
                while True:
                    try:
                        line = _readline_deadline(handler, 1024, deadline)
                    except read_timeout:
                        handler._body_incomplete = True
                        raise ValueError("chunked body ended early (timed out before the final zero chunk)")
                    if not line:
                        handler._body_incomplete = True
                        raise ValueError("chunked body ended early")
                    if not line.endswith(b"\n"):
                        handler._body_incomplete = True
                        raise ValueError("chunked body has an invalid chunk size")
                    token = line.split(b";", 1)[0].strip()
                    if not re.fullmatch(rb"[0-9A-Fa-f]+", token or b""):
                        handler._body_incomplete = True
                        raise ValueError("chunked body has an invalid chunk size")
                    size = int(token, 16)
                    if size == 0:
                        trailer_closed = False
                        for _ in range(64):
                            try:
                                trailer = _readline_deadline(handler, 1024, deadline)
                            except read_timeout:
                                handler._body_incomplete = True
                                raise ValueError("chunked body ended early (timed out before the trailer ended)")
                            if trailer in (b"\r\n", b"\n"):
                                trailer_closed = True
                                break
                            if not trailer:
                                handler._body_incomplete = True
                                raise ValueError("chunked body ended early (before the trailer ended)")
                            if not trailer.endswith(b"\n"):
                                handler._body_incomplete = True
                                raise ValueError("chunked body ended early (in the trailer)")
                        if not trailer_closed:
                            handler._body_incomplete = True
                            raise ValueError("chunked body ended early (trailer too long)")
                        handler._body_incomplete = False
                        handler._body_fully_drained = True
                        break
                    if total + size > cap:
                        handler._body_chunked_too_large = True
                        handler._body_too_large = True
                        raise BodyTooLarge(f"request body is too large (max {cap} bytes)")
                    remaining = size
                    while remaining > 0:
                        try:
                            chunk = _read_some(handler, min(remaining, 65536), deadline)
                        except read_timeout:
                            handler._body_incomplete = True
                            raise ValueError("chunked body ended early (timed out inside a chunk)")
                        if not chunk:
                            handler._body_incomplete = True
                            raise ValueError("chunked body ended early")
                        fh.write(chunk)
                        remaining -= len(chunk)
                        total += len(chunk)
                    try:
                        term = _read_exact_deadline(handler, 2, deadline)
                    except read_timeout:
                        handler._body_incomplete = True
                        raise ValueError("chunked body ended early (timed out after a chunk)")
                    if term != b"\r\n":
                        handler._body_incomplete = True
                        raise ValueError("chunked body has an invalid chunk terminator")
            fh.flush()
        with open(tmp_path, "r", encoding="utf-8") as fh:
            try:
                body = json.load(fh)
            except Exception:
                raise ValueError("request body must be valid JSON")
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        return body
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass


def _unlink_claim_if_mine_retry(claim, expected_text, attempts=30, delay=0.02):
    """Fix pass 18: retry a Windows sharing violation on one owned claim.

    A reader in another process can hold the claim file open for a moment, which
    makes unlink fail with PermissionError (sharing violation). Try again for a
    bounded time; True means the file is gone. False means it is still ours or
    another owner's text replaced it.
    """
    if not expected_text:
        return False
    for n in range(max(1, int(attempts))):
        try:
            claim.unlink()
            return True
        except FileNotFoundError:
            return True
        except OSError:
            try:
                current = claim.read_text(encoding="utf-8")
            except FileNotFoundError:
                return True
            except OSError:
                current = None
            if current is not None and current != expected_text:
                return False
            if n + 1 < attempts:
                time.sleep(delay)
    return False


def _release_claim_list(claims):
    """Fix pass 18: release claims created by one run and return the failures.

    A failure is a claim file that still holds this owner's text after the retry
    window, so a sharing violation or locked file cannot vanish silently.
    """
    failures = []
    for claim in list(claims):
        expected_text = _OWNED_CLAIMS.pop(claim, None)
        if expected_text is None:
            continue
        if _unlink_claim_if_mine(claim, expected_text):
            continue
        try:
            still_ours = claim.exists() and claim.read_text(encoding="utf-8") == expected_text
        except OSError:
            still_ours = True
        if still_ours:
            failures.append(str(claim))
    return failures


def _finish_claim_cleanup_failure(out_paths, failures):
    """Fix pass 18: a claim cleanup failure is a check-only failure, exit 1."""
    paths = list(out_paths) if isinstance(out_paths, (list, tuple)) else [out_paths]
    message = "test-port claim cleanup failed (file still holds this owner's text): " + ", ".join(failures)
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
           "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
           "checks": {"test_port_claims_clean": False},
           "error": message, "pass": False, "exit_code": 1}
    res["failure_summary"] = check_failure_summary(res)
    copies = []
    for path in paths:
        try:
            text = (json.dumps(res, indent=2, ensure_ascii=False)
                    if Path(path).suffix.lower() == ".json" else _guarded_plain_text(res))
            written = write_log(path, text, failed=True)
            if written:
                copies.append(str(written))
        except BaseException as e:
            print("FAILED_RUN_LOG_ERROR:", type(e).__name__, _safe_text(e))
    print("ERROR:", message)
    print(res["failure_summary"])
    for copy in copies:
        print("FAILED_RUN_LOG:", copy)
    print("RESULT: FAIL")
    return 1


def _release_created_claims(owned_before):
    """Fix pass 19: release every claim created since this guarded run began."""
    created = [claim for claim in list(_OWNED_CLAIMS) if claim not in owned_before]
    return _release_claim_list(created)


def _finish_crash_with_claims(res, out_paths, exit_code, owned_before):
    """Fix pass 19: a crashed run releases its claims and fails loudly on failure.

    A crash branch used to leave cleanup to the atexit handler, which ignored the
    result. Now the crash result is written through _finish_guarded_fail and, when
    a claim still holds this owner's text, the result gains
    checks.test_port_claims_clean false, names the cleanup failure in error and
    exits 1; the real traceback stays in the result.
    """
    failures = _release_created_claims(owned_before)
    if failures:
        res.setdefault("checks", {})["test_port_claims_clean"] = False
        res["error"] = ((str(res.get("error") or "") +
                         "; test-port claim cleanup failed (file still holds this owner's text): "
                         + ", ".join(failures)).lstrip("; "))
        res["exit_code"] = 1
        exit_code = 1
    return _finish_guarded_fail(res, out_paths, exit_code)


def swap_health_ok(body):
    """True when llama-swap /health is healthy: plain "OK" (v284) or JSON {"status": "ok"}.

    llama-swap v284 GET /health writes the plain text "OK" (internal/server/api.go
    handleHealth); older checks and local stubs answer {"status": "ok"}. Every caller
    still confirms the /running shape (a JSON object with a "running" list) or the
    /v1/models list before it trusts the rest of the API.
    """
    if isinstance(body, dict):
        return body.get("status") == "ok"
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    if isinstance(body, str):
        return body.strip().lower() == "ok"
    return False


def swap_auth_headers(api_key):
    """Headers for a llama-swap call: Bearer while the serving key is on, else none."""
    key = str(api_key or "").strip()
    return {"Authorization": "Bearer " + key} if key else {}


def _get_url_json(url, timeout=1.0, api_key=None):
    try:
        req = urllib.request.Request(url, headers=swap_auth_headers(api_key))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None, f"HTTP {r.status}"
            raw = r.read()
        try:
            return json.loads(raw.decode("utf-8", errors="replace")), None
        except Exception:
            return None, "reply is not JSON"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return None, "HTTP 401 (llama-swap asked for an API key)"
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def swap_probe(base, timeout=1.0, api_key=None):
    """Probe a llama-swap base URL once; the one probe shared by FrontDoor and benchmarks.

    Accepts the real llama-swap v284 /health reply (plain text "OK") and the older
    JSON {"status": "ok"}. Online needs both a healthy /health reply and a /running
    JSON object with a "running" list. api_key is sent as Authorization: Bearer;
    HTTP 401 on /health sets unauthorized True and a plain error naming the key.
    """
    base = str(base or "").strip().rstrip("/")
    out = {"online": False, "base": base, "health_http": None, "running_ok": False,
           "running": None, "error": None, "unauthorized": False, "key_sent": bool(str(api_key or "").strip())}
    if not base:
        out["error"] = "URL is not set"
        return out
    try:
        req = urllib.request.Request(base + "/health", headers=swap_auth_headers(api_key))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out["health_http"] = r.status
            raw = r.read(4096)
    except urllib.error.HTTPError as e:
        out["health_http"] = e.code
        if e.code == 401:
            out["unauthorized"] = True
            out["error"] = "/health: HTTP 401 (llama-swap asked for an API key)"
        else:
            out["error"] = f"/health: HTTP {e.code} is not the llama-swap healthy reply"
        return out
    except Exception as e:
        out["error"] = f"/health: {type(e).__name__}: {e}"
        return out
    text = raw.decode("utf-8", errors="replace")
    try:
        body = json.loads(text)
    except Exception:
        body = text
    if out["health_http"] != 200 or not swap_health_ok(body):
        out["error"] = f"/health: HTTP {out['health_http']} is not the llama-swap healthy reply"
        return out
    rr, err = _get_url_json(base + "/running", timeout=timeout, api_key=api_key)
    rows = rr.get("running") if isinstance(rr, dict) else None
    if err or not isinstance(rows, list):
        out["error"] = f"/running: {err or 'reply has no running list'}"
        if err and "401" in str(err):
            out["unauthorized"] = True
        return out
    out.update({"online": True, "running_ok": True, "running": rows})
    return out


def swap_healthy(port=None, timeout=1.0, api_key=None):
    """True only when llama-swap answers /health and /running with its shapes."""
    port = PORTS["llama_swap"] if port is None else int(port)
    if not port_open(port, "127.0.0.1", timeout=timeout):
        return False
    return bool(swap_probe(f"http://127.0.0.1:{int(port)}", timeout=timeout, api_key=api_key).get("online"))
