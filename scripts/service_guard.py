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
"""
import json
import os
import socket
import subprocess
import time
import traceback
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

MAX_BODY_BYTES = 2_000_000

PORTS = {
    "llama_swap": 8080,
    "model_4b": 8081,
    "slot": 8082,
    "ornith": 8083,
    "memory": 8084,
    "memory_embed": 8085,
    "memory_rerank": 8086,
    "jspace": 8087,
    "graph": 8088,
    "website": 8089,
}
FIXED_PORTS = frozenset(PORTS.values())
SERVICE_PORTS = {"memory": PORTS["memory"], "jspace": PORTS["jspace"],
                 "graph": PORTS["graph"], "website": PORTS["website"]}
SERVICE_NAMES = {"memory": "bubba-memory", "jspace": "bubba-jspace",
                 "graph": "bubba-graph", "website": "bubba-website"}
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


def port_owner(port):
    """Return the PID listening on <port> from netstat, or None.

    The state word is not checked (Windows localizes it); a listening socket has
    foreign port 0. Works for IPv4 and IPv6 lines.
    """
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=15)
    except Exception:
        return None
    want = int(port)
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0].upper() == "TCP" and _endpoint_port(parts[1]) == want \
                and _endpoint_port(parts[2]) == 0:
            try:
                return int(parts[-1])
            except Exception:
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


def drain_body(handler, cap=65536):
    """Read and discard a small request body before rejecting a POST.

    A 403/415 reply sent before the body is read leaves unread bytes in the
    receive buffer; Windows can then abort or reset the connection and the
    client raises ConnectionAbortedError instead of reading the reply.
    Draining up to cap bytes fixes that for every client.
    """
    try:
        raw_len = handler.headers.get("Content-Length")
        try:
            n = int(raw_len or 0)
        except Exception:
            return 0
        if n <= 0:
            return 0
        n = min(n, int(cap))
        got = 0
        while got < n:
            chunk = handler.rfile.read(min(65536, n - got))
            if not chunk:
                break
            got += len(chunk)
        return got
    except Exception:
        return 0


def test_port_base(pid, offsets=(0, 2, 4, 6), start=None, tries=300):
    """Return a free test-port base for this process.

    The base starts at 20000 + (pid % 700) * 40 (plus the given offsets) and
    steps by 40 until the ports are free, so a busy port cannot cause a false
    FAIL. Different processes usually get different bases because their PIDs
    differ.
    """
    base = int(start) if start is not None else 20000 + (int(pid) % 700) * 40
    for i in range(int(tries)):
        cand = base + i * 40
        if cand + max(offsets) > 65000:
            break
        if all(not port_open(cand + off) for off in offsets):
            return cand
    raise SystemExit(f"[FAIL] no free test port base found near {base}")


def write_log(path, text, failed=False):
    """Write through a per-run temp name then replace, so two runs cannot mix bytes.

    A failed run also keeps its own copy with a timestamp and PID, so a later
    rerun that replaces the main log cannot hide the failed run's evidence.
    """
    path = Path(path)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    # Two suite copies may replace the same shared JSON log at the same moment;
    # Windows can refuse the replace for a few milliseconds while the other
    # copy holds the target open, so retry briefly.
    for attempt in range(50):
        try:
            os.replace(tmp, path)
            break
        except PermissionError:
            if attempt == 49:
                raise
            time.sleep(0.02 * (attempt + 1) if attempt < 10 else 0.2)
    if failed:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        copy = path.with_name(f"{path.stem}.fail-{stamp}-{os.getpid()}{path.suffix}")
        copy.write_text(text, encoding="utf-8")
        return copy
    return None


def check_failure_traceback(res):
    """Traceback-style text for a run that failed on checks and raised nothing.

    Every failed run stores a traceback. An exception has a real Python
    traceback; a check-only failure gets this short summary of the failed
    checks, so a .fail copy always says why the run failed.
    """
    failed = [k for k, v in (res.get("checks") or {}).items() if v is not True]
    lines = ["Traceback (no Python exception was raised; one or more checks failed):"]
    for k in failed:
        lines.append(f'  File "checks", line 1, in {k}')
        lines.append(f"{k}: FAILED")
    if res.get("error"):
        lines.append("error: " + str(res.get("error")))
    if not failed and not res.get("error"):
        lines.append("the run set pass false without a failed check or error text")
    return "\n".join(lines)


def fail_traceback(res):
    """Return the traceback text for a failed run: the real one, or the check summary."""
    if res.get("traceback"):
        return res["traceback"]
    return check_failure_traceback(res)


def run_guarded(suite_main, out_paths):
    """Run a suite main; an uncaught exception still keeps a .fail log with a traceback."""
    try:
        return int(suite_main())
    except SystemExit:
        raise
    except Exception as e:
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"uncaught_exception": False},
               "error": f"{type(e).__name__}: {e}",
               "traceback": traceback.format_exc(),
               "pass": False}
        text = json.dumps(res, indent=2, ensure_ascii=False)
        paths = list(out_paths) if isinstance(out_paths, (list, tuple)) else [out_paths]
        copies = []
        for path in paths:
            copy = write_log(path, text, failed=True)
            if copy:
                copies.append(str(copy))
        print("ERROR:", res["error"])
        print(res["traceback"])
        for c in copies:
            print("FAILED_RUN_LOG:", c)
        print("RESULT: FAIL")
        return 1


def read_json_object(handler):
    """Read a capped JSON object body from a BaseHTTPRequestHandler."""
    raw_len = handler.headers.get("Content-Length")
    try:
        n = int(raw_len or 0)
    except Exception:
        raise ValueError("Content-Length must be an integer")
    if n < 0:
        raise ValueError("Content-Length must be zero or more")
    if n == 0:
        return {}
    if n > MAX_BODY_BYTES:
        raise BodyTooLarge(f"request body is too large (max {MAX_BODY_BYTES} bytes)")
    raw = handler.rfile.read(n)
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        raise ValueError("request body must be valid JSON")
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    return body
