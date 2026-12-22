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
import socket
import subprocess
import time
import traceback
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

MAX_BODY_BYTES = 2_000_000
DRAIN_CAP = 1024 * 1024
DRAIN_LINGER_SECONDS = 5.0
DRAIN_LINGER_MAX_BYTES = 16 * 1024 * 1024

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
        te = str(handler.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            got = 0
            while got < cap:
                line = handler.rfile.readline(1024)
                if not line:
                    break
                try:
                    size = int(line.split(b";", 1)[0].strip(), 16)
                except Exception:
                    break
                if size <= 0:
                    for _ in range(64):
                        trailer = handler.rfile.readline(1024)
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    handler._body_fully_drained = True
                    break
                want = min(size, cap - got)
                chunk = handler.rfile.read(want)
                got += len(chunk)
                if len(chunk) < want or size > want:
                    break
                handler.rfile.read(2)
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
            chunk = handler.rfile.read(min(65536, n - got))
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
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                return False
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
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
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()} {time.time()}")
        try:
            current = claim.read_text(encoding="utf-8")
        except OSError:
            current = None
        if current == expected_text:
            try:
                claim.unlink()
            except OSError:
                pass
    finally:
        try:
            lock.unlink()
        except OSError:
            pass
    return True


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
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"{os.getpid()} {pid}")
        except OSError:
            try:
                claim.unlink()
            except OSError:
                pass
            return False
        atexit.register(lambda p=claim: p.unlink(missing_ok=True))
        return True
    return False


def _release_test_base(cand):
    try:
        (_TEST_CLAIM_DIR / f"base-{int(cand)}.claim").unlink(missing_ok=True)
    except OSError:
        pass


def test_port_base(pid, offsets=(0, 2, 4, 6), start=None, tries=300):
    """Return a free test-port base for this process that no other copy holds.

    Fix pass 11: the base no longer comes from the PID alone (PIDs 1488 and 8488
    used to give the same base). It comes from a port that the operating system
    assigns as free (bind port 0, read the number, close), rounded down to a
    multiple of 40 inside the 20000..65000 test range. The block is claimed with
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
    lo, hi = 20000, 65000 - max(offsets)
    if start is not None:
        base = int(start)
        for i in range(int(tries)):
            cand = base + i * 40
            if cand > hi:
                break
            if all(not port_open(cand + off) for off in offsets):
                return cand
        raise SystemExit(f"[FAIL] no free test port base found near {base}")
    seed_base = None
    for _ in range(20):
        seed = _os_free_port()
        cand_base = max(lo, (seed // 40) * 40)
        if lo <= cand_base <= hi:
            seed_base = cand_base
            break
    if seed_base is None:
        seed_base = 20000 + (int(pid) % 700) * 40
    span = ((hi - lo) // 40 + 1) * 40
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
    if res.get("traceback"):
        lines.append(str(res["traceback"]))
    lines.append("RESULT: FAIL")
    return "\n".join(lines) + "\n"


def _finish_guarded_fail(res, out_paths, exit_code):
    """Write the guarded failure to every output path and report it."""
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
    copies = []
    for path in paths:
        try:
            text = (json.dumps(res, indent=2, ensure_ascii=False)
                    if Path(path).suffix.lower() == ".json" else _guarded_plain_text(res))
            copy = write_log(path, text, failed=True)
            if copy:
                copies.append(str(copy))
        except Exception as e:
            print("FAILED_RUN_LOG_ERROR:", f"{type(e).__name__}: {e}")
    print("ERROR:", res["error"])
    if res.get("exit_code") is not None:
        print("EXIT_CODE:", res["exit_code"])
    print(res["traceback"])
    for c in copies:
        print("FAILED_RUN_LOG:", c)
    print("RESULT: FAIL")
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
    try:
        return int(suite_main())
    except SystemExit as e:
        code = e.code
        exit_code = 1
        try:
            if code is None or code == 0:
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
        return _finish_guarded_fail(res, out_paths, exit_code)
    except KeyboardInterrupt as e:
        text = _safe_text(e)
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"interrupted": False},
               "error": (f"KeyboardInterrupt: {text}" if text else "KeyboardInterrupt"),
               "exit_code": 130,
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_guarded_fail(res, out_paths, 130)
    except Exception as e:
        res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
               "checks": {"uncaught_exception": False},
               "error": f"{type(e).__name__}: {_safe_text(e)}",
               "traceback": _safe_format_exc(),
               "pass": False}
        return _finish_guarded_fail(res, out_paths, 1)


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

    def fail(message):
        handler._body_incomplete = True
        raise ValueError(message)

    while True:
        try:
            line = handler.rfile.readline(1024)
        except read_timeout:
            fail("chunked body ended early (timed out before the final zero chunk)")
        if not line:
            fail("chunked body ended early")
        if not line.endswith(b"\n"):
            fail("chunked body has an invalid chunk size")
        try:
            size = int(line.split(b";", 1)[0].strip(), 16)
        except Exception:
            fail("chunked body has an invalid chunk size")
        if size < 0:
            fail("chunked body has an invalid chunk size")
        if size == 0:
            trailer_closed = False
            for _ in range(64):
                try:
                    trailer = handler.rfile.readline(1024)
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
            chunk = handler.rfile.read(size)
        except read_timeout:
            fail("chunked body ended early (timed out inside a chunk)")
        if len(chunk) < size:
            fail("chunked body ended early")
        raw.extend(chunk)
        try:
            term = handler.rfile.read(2)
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
        raise ValueError("Content-Length must be an integer")
    if n < 0:
        raise ValueError("Content-Length must be zero or more")
    if n == 0:
        handler._body_fully_drained = True
        return {}
    if n > MAX_BODY_BYTES:
        handler._body_too_large = True
        handler._body_bytes_left = n
        raise BodyTooLarge(f"request body is too large (max {MAX_BODY_BYTES} bytes)")
    try:
        raw = handler.rfile.read(n)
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
