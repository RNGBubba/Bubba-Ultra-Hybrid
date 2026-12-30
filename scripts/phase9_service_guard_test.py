#!/usr/bin/env python3
"""No-model test: shared Host/Origin/Content-Type guard on memory, J-Space and graph.

Starts the three small services on temporary ports with temporary data/config
copies under tmp/ and checks 403/415 responses. No model is loaded. The live
memory.db and graph.db are only read (hash check at start and end).

Failure-record rule (fix pass 15): a check-only failure must exit 1 and write a
.fail JSON with failure_summary and exit_code 1 (no fake traceback); a crash-type
failure (unexpected exception) must carry a real Python traceback.
"""
import hashlib
import atexit
import contextlib
import io
import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import traceback
import http.client
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import jspace_service as js  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-service-guard-test.json"
# Fix pass 6: per-run temp folder, per-run test ports (no collision between two suite runs)
TEST_DIR = bp.TEMP / f"_phase9_guard_test_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()
# Fix pass 7: step the port base until the ports are free (a busy port cannot
# cause a false FAIL). Fix pass 9: the base is picked at the start of main(),
# so a SystemExit from test_port_base still runs through run_guarded and keeps
# a .fail copy and a traceback.
PORT_BASE = None
MEM_PORT = None
GRAPH_PORT = None
JSPACE_PORT = None
JSPACE_BUSY_PORT = None


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def sha(path):
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db_state(db_path):
    """Hash the database file plus -wal and -shm so a write cannot hide in the side files."""
    return {suffix: sha(Path(str(db_path) + suffix)) for suffix in ("", "-wal", "-shm")}


def request(port, method, path, body=None, host=None, origin=None, ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {"Host": host or f"127.0.0.1:{port}"}
    if origin is not None:
        headers["Origin"] = origin
    if body is not None:
        headers["Content-Type"] = ctype
    data = body if isinstance(body, (bytes, str)) else json.dumps(body)
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return resp.status, parsed


def start(script, cfg, port, wait_port):
    logf = open(TEST_DIR / f"{script.stem}.stdout.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-B", str(bp.ROOT / "scripts" / script.name),
                             "--config", str(cfg), "--port", str(port)],
                            cwd=str(bp.ROOT), stdout=logf, stderr=subprocess.STDOUT)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 25:
        try:
            st, _ = request(wait_port, "GET", "/health")
            if st == 200:
                return proc, logf
        except Exception:
            pass
        if proc.poll() is not None:
            break
        time.sleep(0.15)
    raise RuntimeError(f"{script.name} did not start; log: {logf.name}")


def stop(proc, logf, port):
    try:
        request(port, "POST", "/admin/shutdown", {})
    except Exception:
        pass
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    try:
        logf.close()
    except Exception:
        pass


def request_chunked(port, path, chunks, origin=None, ctype="application/json"):
    """POST a chunked body (no Content-Length) and return (status, text)."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        conn.putrequest("POST", path, skip_host=True, skip_accept_encoding=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        if origin is not None:
            conn.putheader("Origin", origin)
        if ctype is not None:
            conn.putheader("Content-Type", ctype)
        conn.putheader("Transfer-Encoding", "chunked")
        conn.endheaders()
        for chunk in chunks:
            conn.send(f"{len(chunk):X}\r\n".encode("ascii") + chunk + b"\r\n")
        conn.send(b"0\r\n\r\n")
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        return resp.status, raw
    finally:
        conn.close()


def read_raw_response(sock, timeout=6.0):
    """Read one HTTP response from a raw socket; never raises on a timeout."""
    t0 = time.perf_counter()
    sock.settimeout(timeout)
    data = b""
    try:
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        head, _, rest = data.partition(b"\r\n\r\n")
        lines = head.decode("latin-1", errors="replace").split("\r\n")
        status = None
        if len(lines[0].split()) > 1 and lines[0].split()[1].isdigit():
            status = int(lines[0].split()[1])
        headers = {}
        for ln in lines[1:]:
            if ":" in ln:
                key, val = ln.split(":", 1)
                headers[key.strip().lower()] = val.strip()
        try:
            length = int(headers.get("content-length") or 0)
        except ValueError:
            length = 0
        while len(rest) < length:
            chunk = sock.recv(4096)
            if not chunk:
                break
            rest += chunk
        body = rest[:length] if length else rest
        return status, headers, body, time.perf_counter() - t0
    except (socket.timeout, OSError):
        return None, {}, b"", time.perf_counter() - t0


def send_raw_chunked_post(port, body, half_close=False, timeout=6.0):
    """Send a raw chunked POST and return (status, headers, body, elapsed)."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    try:
        req = (f"POST /tools/jspace_open HTTP/1.1\r\n"
               f"Host: 127.0.0.1:{port}\r\n"
               f"Origin: http://127.0.0.1:8089\r\n"
               f"Content-Type: application/json\r\n"
               f"Transfer-Encoding: chunked\r\n\r\n").encode("latin-1")
        sock.sendall(req + body)
        if half_close:
            sock.shutdown(socket.SHUT_WR)
        return read_raw_response(sock, timeout=timeout)
    except (socket.timeout, OSError):
        return None, {}, b"", 0.0
    finally:
        sock.close()


def send_raw_http(port, head, body=b"", timeout=6.0):
    """Send raw HTTP bytes and return (status, headers, body, elapsed)."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    try:
        sock.sendall(head + body)
        return read_raw_response(sock, timeout=timeout)
    except (socket.timeout, OSError):
        return None, {}, b"", 0.0
    finally:
        sock.close()


def _trickled_header_probe(port, path, stop_after=4.0):
    """Send request headers slowly; return (closed, elapsed, response_bytes).

    A working whole-request deadline closes the connection at about the
    service timeout (1 s in the live check); broken wiring waits until stop_after.
    """
    sock = socket.create_connection(("127.0.0.1", port), timeout=5.0)
    sock.settimeout(0.05)
    t0 = time.perf_counter()
    closed = False
    got = b""
    try:
        sock.sendall((f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n").encode("latin-1"))
        i = 0
        while time.perf_counter() - t0 < stop_after:
            try:
                chunk = sock.recv(1024)
                if chunk == b"":
                    closed = True
                    break
                got += chunk
            except socket.timeout:
                pass
            except OSError:
                closed = True
                break
            try:
                sock.sendall(f"X-Slow-{i}: value-{i}\r\n".encode("latin-1"))
            except OSError:
                closed = True
                break
            i += 1
            time.sleep(0.1)
    finally:
        sock.close()
    return closed or bool(got), time.perf_counter() - t0, got


def _send_slow_body(port, path, body, origin, ctype="application/json", delay=1.2):
    """Send an accepted POST body in two parts with a pause; return response + total elapsed."""
    sock = socket.create_connection(("127.0.0.1", port), timeout=8.0)
    t0 = time.perf_counter()
    try:
        head = (f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
                f"Origin: {origin}\r\nContent-Type: {ctype}\r\n"
                f"Content-Length: {len(body)}\r\n\r\n").encode("latin-1")
        sock.sendall(head)
        half = max(1, len(body) // 2)
        sock.sendall(body[:half])
        time.sleep(delay)
        sock.sendall(body[half:])
        st, hdrs, resp_body, _el = read_raw_response(sock, timeout=8.0)
        return st, hdrs, resp_body, time.perf_counter() - t0
    except (socket.timeout, OSError):
        return None, {}, b"", time.perf_counter() - t0
    finally:
        sock.close()


def _deadline_live_probe(port1, path, origin_bad, slow_port, slow_path, slow_body, slow_origin):
    """Fix pass 14: run the four runtime deadline probes against one service.

    port1 is a 1 s timeout copy; slow_port is a 30 s timeout copy. Returns
    (ok, details): trickled headers closed 0.7..2.5 s, 70 KB header 431 under
    0.5 s, rejected stalled POST 403 close 0.5..3.0 s, accepted slow body 200
    after 1..4 s.
    """
    closed, el_close, _got = _trickled_header_probe(port1, path)
    big_head = (f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port1}\r\n"
                f"Origin: http://127.0.0.1:8089\r\nContent-Type: application/json\r\n"
                f"X-Big: {'a' * 70000}\r\nContent-Length: 2\r\n\r\n").encode("latin-1")
    st_big, _hb, _bb, el_big = send_raw_http(port1, big_head, b"{}", timeout=5.0)
    stall_head = (f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port1}\r\n"
                  f"Origin: {origin_bad}\r\nContent-Type: application/json\r\n"
                  f"Content-Length: 1000\r\n\r\n").encode("latin-1")
    st_st, h_st, _bs, el_st = send_raw_http(port1, stall_head, b"", timeout=8.0)
    st_slow, _hsl, _bsl, el_slow = _send_slow_body(slow_port, slow_path, slow_body, slow_origin)
    ok = bool(
        closed and 0.7 <= el_close <= 2.5
        and st_big == 431 and el_big < 0.5
        and st_st == 403 and (h_st.get("connection") or "").lower() == "close"
        and 0.5 <= el_st <= 3.0
        and st_slow == 200 and 1.0 <= el_slow <= 4.0)
    return ok, {"trickle_closed": closed, "trickle_elapsed": round(el_close, 3),
                "big_status": st_big, "big_elapsed": round(el_big, 3),
                "stalled_status": st_st, "stalled_elapsed": round(el_st, 3),
                "slow_status": st_slow, "slow_elapsed": round(el_slow, 3)}


def jspace_atomic_unit_checks(checks):
    """Fix pass 9: J-Space prune is all or nothing (locked, vanished, failed save)."""
    import jspace_service as js
    base = TEST_DIR / "jspace_unit"
    base.mkdir(parents=True, exist_ok=True)
    template = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))

    def make_store(name, file_count, cap, idle=0.0):
        data = base / name
        data.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(json.dumps(template))
        cfg["service"]["port"] = 8097
        cfg["service"]["data_dir"] = data.relative_to(bp.ROOT).as_posix()
        cfg["service"]["max_workspaces"] = cap
        cfg["service"]["workspace_idle_seconds"] = idle
        cfg_path = base / f"{name}.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        for i in range(file_count):
            ws = f"ws-20200101-00000{i}-old{i}"
            (data / f"{ws}.json").write_text(json.dumps({
                "workspace": ws, "task": f"old {i}",
                "created": "2020-01-01T00:00:00", "updated": "2020-01-01T00:00:00",
                "steps": []}), encoding="utf-8")
        store = js.JSpaceStore(cfg_path, log_file=str(data / "service.log"))
        return store, data

    def leftover(data):
        trash = data / ".trash"
        return sorted(p.name for p in trash.glob("*.json")) if trash.exists() else []

    # 1. Locked second victim: the first victim is moved, the second is locked, so
    # the first must come back and the reply is 409 with nothing pruned.
    store, data = make_store("locked", 2, 1)
    before = {p.name: p.read_bytes() for p in data.glob("*.json")}
    victims = store._sorted_workspaces()
    handle = open(victims[-1], "rb")
    busy = None
    try:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                store.open_workspace({"task": "unit locked"})
        except js.WorkspaceCapBusy as e:
            busy = e
    finally:
        handle.close()
    after = {p.name: p.read_bytes() for p in data.glob("*.json")}
    checks["jspace_prune_locked_file_409"] = bool(
        busy is not None and "nothing was pruned" in str(busy).lower())
    checks["jspace_prune_locked_file_restores_all"] = bool(
        after == before and not leftover(data) and store.pruned_total == 0)

    # 2. Oldest planned file vanishes after the listing: no spurious 409 (idle
    # grace 300 s would turn a 0.0 age into a 409); the other victim is pruned.
    store, data = make_store("vanished", 2, 1, idle=300.0)
    listed = store._sorted_workspaces()
    first_stem, second_stem = listed[0].stem, listed[1].stem
    real_sorted = store._sorted_workspaces
    state = {"done": False}

    def sorted_then_vanish():
        files = real_sorted()
        if not state["done"]:
            state["done"] = True
            files[0].unlink()
        return files

    store._sorted_workspaces = sorted_then_vanish
    opened, open_err = None, None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            opened = store.open_workspace({"task": "unit vanished"})
    except Exception as e:
        open_err = e
    checks["jspace_prune_vanished_file_no_409"] = bool(
        open_err is None and isinstance(opened, dict) and opened.get("ok") is True
        and opened.get("pruned_workspaces") == [second_stem]
        and (data / f"{opened.get('workspace')}.json").exists()
        and not (data / f"{first_stem}.json").exists()
        and not leftover(data))

    # 3. Failed save after the victims moved: every victim is restored.
    store, data = make_store("failsave", 2, 1)
    before = {p.name: p.read_bytes() for p in data.glob("*.json")}

    def boom(rec, path):
        raise OSError("deliberate save failure")

    store._save = boom
    save_err = None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            store.open_workspace({"task": "unit failed save"})
    except OSError as e:
        save_err = e
    after = {p.name: p.read_bytes() for p in data.glob("*.json")}
    checks["jspace_prune_failed_save_restores"] = bool(
        save_err is not None and "deliberate save failure" in str(save_err)
        and after == before and not leftover(data) and store.pruned_total == 0)

    # 4. Fix pass 10: a restore that itself fails names the stranded file and
    # does not say "nothing was pruned".
    store, data = make_store("restorefail", 2, 1)
    listed = store._sorted_workspaces()
    first_stem = listed[0].stem
    real_replace = js.os.replace

    def fail_restore(src, dst):
        if str(src).startswith(str(data / ".trash")) and str(dst).endswith(f"{first_stem}.json"):
            raise PermissionError("round10 deliberate restore failure")
        return real_replace(src, dst)

    busy_restore = None
    js.os.replace = fail_restore
    try:
        handle = open(listed[-1], "rb")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                store.open_workspace({"task": "unit restore fail"})
        except js.WorkspaceCapBusy as e:
            busy_restore = e
        finally:
            handle.close()
    finally:
        js.os.replace = real_replace
    trash_now = leftover(data)
    after_names = sorted(p.name for p in data.glob("*.json"))
    checks["jspace_prune_restore_failure_named"] = bool(
        busy_restore is not None and first_stem in str(busy_restore)
        and "remain in the trash" in str(busy_restore).lower()
        and "nothing was pruned" not in str(busy_restore).lower()
        and after_names == [listed[-1].name] and len(trash_now) == 1
        and trash_now[0].startswith(first_stem) and store.pruned_total == 0)

    # 5. Fix pass 10: an unlink failure after a clean save is logged and named
    # in the reply (trash_left).
    store, data = make_store("unlinkfail", 2, 1)
    real_unlink = Path.unlink

    def fail_trash_unlink(self, *a, **kw):
        if self.parent.name == ".trash":
            raise PermissionError("round10 deliberate unlink failure")
        return real_unlink(self, *a, **kw)

    opened, open_err = None, None
    Path.unlink = fail_trash_unlink
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            opened = store.open_workspace({"task": "unit unlink fail"})
    except Exception as e:
        open_err = e
    finally:
        Path.unlink = real_unlink
    log_file = data / "service.log"
    log_text = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
    checks["jspace_prune_unlink_failure_logged"] = bool(
        open_err is None and isinstance(opened, dict) and opened.get("ok") is True
        and sorted(opened.get("trash_left") or []) == sorted(opened.get("pruned_workspaces") or [])
        and len(opened.get("trash_left") or []) == 2
        and log_text.count("trash unlink failed") == 2
        and len(leftover(data)) == 2)

    # 6. Fix pass 10: a blocked trash folder is named, not shown as workspace None.
    store, data = make_store("trashblocked", 1, 1)
    (data / ".trash").write_text("not a folder", encoding="utf-8")
    busy_trash = None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            store.open_workspace({"task": "unit trash blocked"})
    except js.WorkspaceCapBusy as e:
        busy_trash = e
    checks["jspace_prune_trash_mkdir_message"] = bool(
        busy_trash is not None and "trash folder" in str(busy_trash).lower()
        and "workspace none" not in str(busy_trash).lower())

    # 7. Fix pass 11: two workspaces created back to back keep real creation
    # order (a monotonic seq counter in the record), so oldest-first prune and
    # list order do not depend on the random part of the id.
    store, data = make_store("tieorder", 0, 5)
    first = store.open_workspace({"task": "tie first"})
    second = store.open_workspace({"task": "tie second"})
    rec_first = json.loads((data / f"{first['workspace']}.json").read_text(encoding="utf-8"))
    rec_second = json.loads((data / f"{second['workspace']}.json").read_text(encoding="utf-8"))
    ordered = [p.stem for p in store._sorted_workspaces()]
    listed = store.list_workspaces({})
    listed_ids = [w.get("workspace") for w in (listed.get("workspaces") or [])]
    checks["jspace_tie_order_uses_seq"] = bool(
        ordered == [first["workspace"], second["workspace"]]
        and isinstance(rec_first.get("seq"), int) and not isinstance(rec_first.get("seq"), bool)
        and isinstance(rec_second.get("seq"), int) and not isinstance(rec_second.get("seq"), bool)
        and rec_second["seq"] > rec_first["seq"]
        and listed_ids == [second["workspace"], first["workspace"]])

    # 8. Fix pass 12: the seq counter is persisted in .seq_counter, so a restart
    # cannot reuse a value after the newest workspace file is removed, and order
    # stays correct across the restart.
    store, data = make_store("seqpersist", 0, 5)
    opened = [store.open_workspace({"task": f"seq persist {i}"}) for i in range(3)]
    seqs_before = [json.loads((data / f"{w['workspace']}.json").read_text(encoding="utf-8")).get("seq")
                   for w in opened]
    (data / f"{opened[-1]['workspace']}.json").unlink()
    cfg_seq = base / "seqpersist.json"
    store2 = js.JSpaceStore(cfg_seq, log_file=str(data / "service.log"))
    after = store2.open_workspace({"task": "after restart"})
    rec_after = json.loads((data / f"{after['workspace']}.json").read_text(encoding="utf-8"))
    ordered_after = [p.stem for p in store2._sorted_workspaces()]
    listed_after = [w.get("workspace") for w in (store2.list_workspaces({}).get("workspaces") or [])]
    checks["jspace_seq_persists_across_restart_and_delete"] = bool(
        seqs_before == [1, 2, 3] and rec_after.get("seq") == 4
        and (data / ".seq_counter").exists()
        and ordered_after == [opened[0]["workspace"], opened[1]["workspace"], after["workspace"]]
        and listed_after == [after["workspace"], opened[1]["workspace"], opened[0]["workspace"]])


def guarded_unit_checks(checks):
    """Fix pass 9: run_guarded covers SystemExit, locked targets, plain text and unique names."""
    out_dir = TEST_DIR / "guarded_unit"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = sg.check_failure_summary({"checks": {"alpha": False, "beta": True}})
    checks["guard_failure_summary_label"] = bool(
        summary.startswith("Check failure summary (no Python exception was raised):")
        and "alpha: FAILED" in summary and 'File "' not in summary
        and sg.fail_traceback({"checks": {"alpha": False}}) == summary)

    # SystemExit from test_port_base through run_guarded: .json and .txt outputs
    # both keep a .fail copy; the .json copy has exit_code and a real traceback.
    log_json = out_dir / "systemexit.json"
    log_txt = out_dir / "systemexit.txt"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = sg.run_guarded(
            lambda: sg.test_port_base(os.getpid(), (0, 2, 4, 6), start=65000),
            [log_txt, log_json])
    printed = buf.getvalue()
    json_copies = sorted(out_dir.glob("systemexit.fail-*.json"))
    txt_copies = sorted(out_dir.glob("systemexit.fail-*.txt"))
    data = json.loads(json_copies[-1].read_text(encoding="utf-8")) if json_copies else {}
    txt = txt_copies[-1].read_text(encoding="utf-8") if txt_copies else ""
    main_log = json.loads(log_json.read_text(encoding="utf-8")) if log_json.exists() else {}
    checks["run_guarded_system_exit_fail_copy"] = bool(
        rc == 1 and len(json_copies) == 1 and len(txt_copies) == 1
        and data.get("pass") is False and data.get("exit_code") == 1
        and str(data.get("error", "")).startswith("SystemExit: [FAIL] no free test port base")
        and "SystemExit" in str(data.get("traceback", ""))
        and main_log.get("exit_code") == 1
        and printed.count("FAILED_RUN_LOG:") == 2 and "EXIT_CODE: 1" in printed)
    checks["run_guarded_txt_is_plain_text"] = bool(
        txt.startswith("started:") and "RESULT: FAIL" in txt
        and "ERROR: SystemExit:" in txt and not txt.lstrip().startswith("{"))

    # Two failed writes in the same process and second keep two distinct copies.
    uniq = out_dir / "unique.json"
    c1 = sg.write_log(uniq, "first failure", failed=True)
    c2 = sg.write_log(uniq, "second failure", failed=True)
    checks["write_log_fail_copy_names_unique"] = bool(
        c1 is not None and c2 is not None and c1 != c2
        and Path(c1).exists() and Path(c2).exists()
        and Path(c1).read_text(encoding="utf-8") == "first failure"
        and Path(c2).read_text(encoding="utf-8") == "second failure")

    # Persistent locked target: write_log returns the pre-written .fail copy and
    # run_guarded still writes the other output path and returns 1.
    locked = out_dir / "locked.json"
    locked.write_text('{"old": true}', encoding="utf-8")

    def locked_raiser():
        raise RuntimeError("deliberate locked-target failure")

    handle = open(locked, "rb")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc_locked = sg.run_guarded(locked_raiser, [out_dir / "locked.txt", locked])
    finally:
        handle.close()
    locked_copies = sorted(out_dir.glob("locked.fail-*.json"))
    locked_txt = sorted(out_dir.glob("locked.fail-*.txt"))
    ldata = json.loads(locked_copies[-1].read_text(encoding="utf-8")) if locked_copies else {}
    checks["run_guarded_locked_target_keeps_fail_copy"] = bool(
        rc_locked == 1 and len(locked_copies) == 1 and len(locked_txt) == 1
        and ldata.get("pass") is False
        and "deliberate locked-target failure" in str(ldata.get("error", ""))
        and "Traceback (most recent call last)" in str(ldata.get("traceback", ""))
        and locked.read_text(encoding="utf-8") == '{"old": true}'
        and "FAILED_RUN_LOG_ERROR:" not in buf.getvalue()
        and buf.getvalue().count("FAILED_RUN_LOG:") == 2)

    # Fix pass 10: Ctrl+C keeps a .fail copy with a real traceback and exits 130.
    intr = out_dir / "interrupt.json"

    def interrupt_raiser():
        raise KeyboardInterrupt("round10 deliberate interrupt")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_int = sg.run_guarded(interrupt_raiser, [intr])
    int_copies = sorted(out_dir.glob("interrupt.fail-*.json"))
    int_data = json.loads(int_copies[-1].read_text(encoding="utf-8")) if int_copies else {}
    checks["run_guarded_keyboard_interrupt_fail_copy"] = bool(
        rc_int == 130 and len(int_copies) == 1 and int_data.get("pass") is False
        and int_data.get("exit_code") == 130
        and (int_data.get("checks") or {}).get("interrupted") is False
        and "Traceback (most recent call last)" in str(int_data.get("traceback", ""))
        and "KeyboardInterrupt" in str(int_data.get("traceback", "")))

    # Fix pass 10: a failure result without details keeps the previous details.
    keep_json = out_dir / "keep_details.json"
    keep_json.write_text(json.dumps({"details": {"vault_notes": 42, "public_files_scanned": 222,
                                                  "log_refs_checked": 1542}}), encoding="utf-8")

    def details_raiser():
        raise RuntimeError("round10 details keeper")

    with contextlib.redirect_stdout(io.StringIO()):
        sg.run_guarded(details_raiser, [keep_json])
    kept = json.loads(keep_json.read_text(encoding="utf-8"))
    checks["run_guarded_failure_keeps_previous_details"] = bool(
        kept.get("pass") is False and isinstance(kept.get("details"), dict)
        and kept["details"].get("vault_notes") == 42
        and kept["details"].get("public_files_scanned") == 222
        and kept["details"].get("log_refs_checked") == 1542)

    # Fix pass 11: test bases are collision-free across processes: an
    # OS-assigned seed plus an exclusive claim. The old PID-modulo base gave
    # PIDs 1488 and 8488 the same block 23520.
    b1 = sg.test_port_base(1488, (0, 2, 4, 6))
    b2 = sg.test_port_base(8488, (0, 2, 4, 6))
    b3 = sg.test_port_base(8488, (0, 2, 4, 6))
    fp1 = sg.pick_free_port(1488)
    fp2 = sg.pick_free_port(8488)
    blocks = [{base + off for off in (0, 2, 4, 6)} for base in (b1, b2, b3)]
    checks["test_port_base_collision_free"] = bool(
        len({b1, b2, b3}) == 3
        and not (blocks[0] & blocks[1]) and not (blocks[0] & blocks[2])
        and not (blocks[1] & blocks[2])
        and fp1 != fp2 and fp1 not in {b1, b2, b3} and fp2 not in {b1, b2, b3, fp1}
        and b1 % 40 == 0 and b2 % 40 == 0 and b3 % 40 == 0 and fp1 % 40 == 0 and fp2 % 40 == 0)

    # Fix pass 11: an error whose text cannot be printed, or a traceback that
    # cannot be formatted, still writes the .fail copy; Ctrl+C still exits 130.
    class Unprintable:
        def __str__(self):
            raise RuntimeError("str exploded")

    un_dir = out_dir / "unformattable"
    un_dir.mkdir(parents=True, exist_ok=True)

    def kbd_unprintable():
        raise KeyboardInterrupt(Unprintable())

    def value_unprintable():
        raise ValueError(Unprintable())

    with contextlib.redirect_stdout(io.StringIO()):
        rc_ku = sg.run_guarded(kbd_unprintable, [un_dir / "kbd.json"])
        rc_vu = sg.run_guarded(value_unprintable, [un_dir / "val.json"])
    ku_copies = sorted(un_dir.glob("kbd.fail-*.json"))
    vu_copies = sorted(un_dir.glob("val.fail-*.json"))
    ku_data = json.loads(ku_copies[-1].read_text(encoding="utf-8")) if ku_copies else {}
    vu_data = json.loads(vu_copies[-1].read_text(encoding="utf-8")) if vu_copies else {}
    sentinel = object()
    old_limit = getattr(sys, "tracebacklimit", sentinel)
    sys.tracebacklimit = "not-an-int"
    try:
        def kbd_plain():
            raise KeyboardInterrupt("round11 ctrl-c with bad traceback limit")

        def value_plain():
            raise ValueError("round11 error with bad traceback limit")

        with contextlib.redirect_stdout(io.StringIO()):
            rc_kb = sg.run_guarded(kbd_plain, [un_dir / "kbd2.json"])
            rc_vb = sg.run_guarded(value_plain, [un_dir / "val2.json"])
    finally:
        if old_limit is sentinel:
            delattr(sys, "tracebacklimit")
        else:
            sys.tracebacklimit = old_limit
    kb_copies = sorted(un_dir.glob("kbd2.fail-*.json"))
    vb_copies = sorted(un_dir.glob("val2.fail-*.json"))
    kb_data = json.loads(kb_copies[-1].read_text(encoding="utf-8")) if kb_copies else {}
    vb_data = json.loads(vb_copies[-1].read_text(encoding="utf-8")) if vb_copies else {}
    checks["run_guarded_unformattable_error_fail_copy"] = bool(
        rc_ku == 130 and len(ku_copies) == 1 and ku_data.get("pass") is False
        and ku_data.get("exit_code") == 130
        and (ku_data.get("checks") or {}).get("interrupted") is False
        and "could not be printed" in str(ku_data.get("error", ""))
        and isinstance(ku_data.get("traceback"), str) and ku_data.get("traceback")
        and rc_vu == 1 and len(vu_copies) == 1 and vu_data.get("pass") is False
        and "ValueError" in str(vu_data.get("error", ""))
        and "could not be printed" in str(vu_data.get("error", ""))
        and rc_kb == 130 and len(kb_copies) == 1 and kb_data.get("pass") is False
        and kb_data.get("exit_code") == 130
        and "traceback formatting failed" in str(kb_data.get("traceback", ""))
        and rc_vb == 1 and len(vb_copies) == 1 and vb_data.get("pass") is False
        and "traceback formatting failed" in str(vb_data.get("traceback", "")))

    # Fix pass 12: a second Ctrl+C while the guarded failure is being written
    # must not lose the .fail copy; exit code stays 130.
    second_dir = out_dir / "second_interrupt"
    second_dir.mkdir(parents=True, exist_ok=True)
    original_write = sg.write_log
    calls2 = {"n": 0}

    def interrupt_once(path, text, failed=False):
        calls2["n"] += 1
        if calls2["n"] == 1:
            raise KeyboardInterrupt("simulated second ctrl-c while writing")
        return original_write(path, text, failed=failed)

    def kbd_first():
        raise KeyboardInterrupt("first ctrl-c")

    buf2 = io.StringIO()
    sg.write_log = interrupt_once
    try:
        with contextlib.redirect_stdout(buf2):
            rc_second = sg.run_guarded(kbd_first, [second_dir / "second.json"])
    finally:
        sg.write_log = original_write
    second_copies = sorted(second_dir.glob("second.fail-*.json"))
    second_data = json.loads(second_copies[-1].read_text(encoding="utf-8")) if second_copies else {}

    def interrupt_always(path, text, failed=False):
        raise KeyboardInterrupt("simulated repeated ctrl-c while writing")

    buf3 = io.StringIO()
    sg.write_log = interrupt_always
    try:
        with contextlib.redirect_stdout(buf3):
            rc_second2 = sg.run_guarded(kbd_first, [second_dir / "second2.json"])
    finally:
        sg.write_log = original_write
    fallback_copies = sorted(second_dir.glob("second2.fail-*.json"))
    checks["run_guarded_second_interrupt_keeps_fail_copy"] = bool(
        calls2["n"] >= 2 and rc_second == 130 and len(second_copies) == 1
        and second_data.get("pass") is False and second_data.get("exit_code") == 130
        and "FAILED_RUN_LOG:" in buf2.getvalue()
        and rc_second2 == 130 and len(fallback_copies) >= 1
        and json.loads(fallback_copies[-1].read_text(encoding="utf-8")).get("pass") is False
        and "FAILED_RUN_LOG:" in buf3.getvalue())

    # Fix pass 12: a released claim's atexit helper must not delete a later
    # owner's claim (round-12 W1).
    b = sg.test_port_base(1488, (0, 2, 4, 6))
    claim = sg._TEST_CLAIM_DIR / f"base-{b}.claim"
    old_text = claim.read_text(encoding="utf-8") if claim.exists() else ""
    sg._release_test_base(b)
    released_empty = not claim.exists()
    later_text = f"{os.getpid()} 7777 later-owner-token"
    kept = False
    kept_after_release = False
    blocked = False
    try:
        claim.write_text(later_text, encoding="utf-8")
        sg._unlink_claim_if_mine(claim, old_text)
        kept = claim.exists() and claim.read_text(encoding="utf-8") == later_text
        sg._release_test_base(b)
        kept_after_release = claim.exists() and claim.read_text(encoding="utf-8") == later_text
        blocked = sg._claim_test_base(b, 7777) is False
    finally:
        try:
            claim.unlink()
        except OSError:
            pass
    checks["test_port_claim_release_keeps_later_owner"] = bool(
        old_text and released_empty and kept and kept_after_release and blocked)

    # Fix pass 18: Windows refuses unlink while another process reads the claim
    # file. Release must retry that sharing violation and only report success
    # when the file is gone.
    b_retry = sg.test_port_base(1488, (0, 2, 4, 6))
    claim_retry = sg._TEST_CLAIM_DIR / f"base-{b_retry}.claim"
    retry_handle = None
    retry_removed = False
    timer = None
    try:
        retry_handle = open(claim_retry, "r", encoding="utf-8")

        def _close_retry_handle():
            try:
                retry_handle.close()
            except Exception:
                pass

        timer = threading.Timer(0.12, _close_retry_handle)
        timer.start()
        retry_removed = sg._release_test_base(b_retry)
        timer.join(timeout=5)
    finally:
        try:
            if timer is not None:
                timer.cancel()
            if retry_handle is not None:
                retry_handle.close()
        except Exception:
            pass
        if claim_retry.exists():
            try:
                claim_retry.unlink()
            except OSError:
                pass
    checks["test_port_claim_unlink_retries_sharing_violation"] = bool(
        retry_removed and not claim_retry.exists())

    # Fix pass 18: a claim that stays locked must fail the guarded run, not pass.
    claim_state = {}
    fail_dir = TEST_DIR / "claim_cleanup_fail"
    fail_dir.mkdir(parents=True, exist_ok=True)
    fail_json = fail_dir / "cleanup.json"
    fail_rc = None
    buf_claim = io.StringIO()

    def _claim_cleanup_suite():
        got = sg.test_port_base(1488, (0, 2, 4, 6))
        c = sg._TEST_CLAIM_DIR / f"base-{got}.claim"
        claim_state["base"] = got
        claim_state["claim"] = c
        claim_state["handle"] = open(c, "r", encoding="utf-8")
        return 0

    try:
        with contextlib.redirect_stdout(buf_claim):
            fail_rc = sg.run_guarded(_claim_cleanup_suite, [fail_json])
        fail_data = json.loads(fail_json.read_text(encoding="utf-8")) if fail_json.exists() else {}
        fail_copies = sorted(fail_dir.glob("cleanup.fail-*.json"))
    finally:
        try:
            claim_state.get("handle") and claim_state["handle"].close()
        except Exception:
            pass
    still_locked_failed = bool(
        fail_rc == 1 and fail_data.get("pass") is False and fail_data.get("exit_code") == 1
        and fail_data.get("checks", {}).get("test_port_claims_clean") is False
        and bool(fail_data.get("failure_summary")) and "traceback" not in fail_data
        and claim_state.get("claim") is not None and claim_state["claim"].exists()
        and len(fail_copies) == 1
        and "RESULT: FAIL" in buf_claim.getvalue())
    try:
        if claim_state.get("claim") is not None and claim_state["claim"].exists():
            claim_state["claim"].unlink()
    except OSError:
        pass
    checks["test_port_claim_cleanup_failure_fails_run"] = still_locked_failed

    # Fix pass 19: a crashed run must still release the claims it created, and a
    # claim that stays locked on the crash path must fail loudly, not silently.
    crash_release_state = {}
    crash_release_dir = TEST_DIR / "claim_crash_release"
    crash_release_dir.mkdir(parents=True, exist_ok=True)
    crash_release_json = crash_release_dir / "crash.json"
    crash_release_rc = None
    buf_crash_release = io.StringIO()

    def _crash_release_suite():
        got = sg.test_port_base(1488, (0, 2, 4, 6))
        c = sg._TEST_CLAIM_DIR / f"base-{got}.claim"
        crash_release_state["claim"] = c
        raise RuntimeError("fix19 crash after claim")

    try:
        with contextlib.redirect_stdout(buf_crash_release):
            crash_release_rc = sg.run_guarded(_crash_release_suite, [crash_release_json])
        crash_release_data = (json.loads(crash_release_json.read_text(encoding="utf-8"))
                              if crash_release_json.exists() else {})
        crash_release_copies = sorted(crash_release_dir.glob("crash.fail-*.json"))
    finally:
        crash_release_claim = crash_release_state.get("claim"); crash_release_left = bool(crash_release_claim is not None and crash_release_claim.exists())
        if crash_release_claim is not None and crash_release_claim.exists():
            try:
                crash_release_claim.unlink()
            except OSError:
                pass
    checks["test_crash_path_releases_claims"] = bool(
        crash_release_rc == 1 and crash_release_data.get("pass") is False
        and crash_release_data.get("exit_code") == 1
        and crash_release_data.get("checks", {}).get("uncaught_exception") is False
        and "test_port_claims_clean" not in crash_release_data.get("checks", {})
        and "traceback" in crash_release_data
        and "RuntimeError: fix19 crash after claim" in (crash_release_data.get("error") or "")
        and crash_release_claim is not None and crash_release_left is False
        and len(crash_release_copies) == 1
        and "RESULT: FAIL" in buf_crash_release.getvalue())

    crash_lock_state = {}
    crash_lock_dir = TEST_DIR / "claim_crash_locked"
    crash_lock_dir.mkdir(parents=True, exist_ok=True)
    crash_lock_json = crash_lock_dir / "crash.json"
    crash_lock_rc = None
    buf_crash_lock = io.StringIO()

    def _crash_locked_suite():
        got = sg.test_port_base(1488, (0, 2, 4, 6))
        c = sg._TEST_CLAIM_DIR / f"base-{got}.claim"
        crash_lock_state["claim"] = c
        crash_lock_state["handle"] = open(c, "r", encoding="utf-8")
        raise RuntimeError("fix19 crash with locked claim")

    try:
        with contextlib.redirect_stdout(buf_crash_lock):
            crash_lock_rc = sg.run_guarded(_crash_locked_suite, [crash_lock_json])
        crash_lock_data = (json.loads(crash_lock_json.read_text(encoding="utf-8"))
                           if crash_lock_json.exists() else {})
        crash_lock_copies = sorted(crash_lock_dir.glob("crash.fail-*.json"))
    finally:
        try:
            if crash_lock_state.get("handle") is not None:
                crash_lock_state["handle"].close()
        except Exception:
            pass
    crash_lock_claim = crash_lock_state.get("claim")
    crash_lock_still_there = bool(crash_lock_claim is not None and crash_lock_claim.exists())
    try:
        if crash_lock_still_there:
            crash_lock_claim.unlink()
    except OSError:
        pass
    checks["test_crash_path_claim_cleanup_failure_fails_loud"] = bool(
        crash_lock_rc == 1 and crash_lock_data.get("pass") is False
        and crash_lock_data.get("exit_code") == 1
        and crash_lock_data.get("checks", {}).get("test_port_claims_clean") is False
        and crash_lock_data.get("checks", {}).get("uncaught_exception") is False
        and "traceback" in crash_lock_data
        and "test-port claim cleanup failed" in (crash_lock_data.get("error") or "")
        and crash_lock_still_there
        and len(crash_lock_copies) == 1
        and "RESULT: FAIL" in buf_crash_lock.getvalue())

    # Fix pass 12: the whole-request deadline is checked on every read, so a body
    # that arrives piece by piece cannot outlive the request timeout.
    class SlowRfile:
        def read1(self, n=-1):
            time.sleep(0.05)
            return b"x"

        def read(self, n=-1):
            return self.read1(n)

    class FakeConn:
        def settimeout(self, t):
            return None

    class DeadlineHandler:
        headers = {"Content-Length": "50"}
        timeout = 5.0
        connection = FakeConn()
        rfile = SlowRfile()

    dh = DeadlineHandler()
    dh._request_deadline = time.monotonic() + 0.25
    t_deadline = time.perf_counter()
    deadline_err = ""
    try:
        sg.read_json_object(dh)
    except ValueError as e:
        deadline_err = str(e)
    except Exception as e:
        deadline_err = f"WRONG {type(e).__name__}: {e}"
    deadline_elapsed = time.perf_counter() - t_deadline
    checks["request_deadline_enforced_across_reads"] = bool(
        "timed out" in deadline_err.lower() and deadline_elapsed < 1.0
        and getattr(dh, "_body_incomplete", False) is True)

    # Fix pass 13 (round-12 N5): two stores on one data folder never share a seq.
    def _mk_jstore(name, cap=5):
        data = TEST_DIR / "guarded_unit" / name
        data.mkdir(parents=True, exist_ok=True)
        cfg = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = 8097
        cfg["service"]["data_dir"] = data.relative_to(bp.ROOT).as_posix()
        cfg["service"]["max_workspaces"] = cap
        cfg["service"]["workspace_idle_seconds"] = 0
        cfg_path = TEST_DIR / "guarded_unit" / f"{name}.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        return js.JSpaceStore(cfg_path, log_file=str(data / "service.log")), data, cfg_path

    store_a, data_a, cfg_two = _mk_jstore("seqtwo")
    store_b = js.JSpaceStore(cfg_two, log_file=str(data_a / "service.log"))
    seq_a1 = store_a.open_workspace({"task": "store A one"})
    seq_b1 = store_b.open_workspace({"task": "store B one"})
    seq_a2 = store_a.open_workspace({"task": "store A two"})

    def _seq_of(data_dir, ws_id):
        return json.loads((data_dir / f"{ws_id}.json").read_text(encoding="utf-8")).get("seq")

    s_a1 = _seq_of(data_a, seq_a1["workspace"])
    s_b1 = _seq_of(data_a, seq_b1["workspace"])
    s_a2 = _seq_of(data_a, seq_a2["workspace"])
    checks["jspace_two_stores_seq_unique"] = bool(
        s_a1 == 1 and s_b1 == 2 and s_a2 == 3 and len({s_a1, s_b1, s_a2}) == 3
        and int((data_a / ".seq_counter").read_text(encoding="utf-8").strip()) == 3)

    # Fix pass 14 (round-14 W1): lock creation failure and a fresh foreign lock
    # must fail loudly after the bounded wait, never write a workspace or a
    # duplicate seq. Two real processes still issue 24 unique seqs (1 to 24).
    store_lk, data_lk, _cfg_lk = _mk_jstore("lockdeny")
    orig_os_open = js.os.open
    deny_calls = {"n": 0}

    def _deny_lock(path, flags, *args, **kwargs):
        if str(path).replace("\\", "/").endswith(".seq_counter.lock"):
            deny_calls["n"] += 1
            raise PermissionError(13, "lock denied by test")
        return orig_os_open(path, flags, *args, **kwargs)

    old_lock_wait = js.JSpaceStore._SEQ_LOCK_WAIT_SECONDS
    js.JSpaceStore._SEQ_LOCK_WAIT_SECONDS = 0.2
    err_deny = err_busy = None
    busy_lock_kept = False
    try:
        js.os.open = _deny_lock
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                store_lk.open_workspace({"task": "lock deny"})
            except Exception as e:
                err_deny = e
        js.os.open = orig_os_open
        lock_path = data_lk / ".seq_counter.lock"
        lock_path.write_text("foreign process lock", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                store_lk.open_workspace({"task": "lock busy"})
            except Exception as e:
                err_busy = e
        busy_lock_kept = lock_path.exists()
        lock_path.unlink(missing_ok=True)
    finally:
        js.os.open = orig_os_open
        js.JSpaceStore._SEQ_LOCK_WAIT_SECONDS = old_lock_wait
    lock_ws = [p.name for p in data_lk.glob("*.json")]
    checks["jspace_seq_lock_failure_raises"] = bool(
        isinstance(err_deny, RuntimeError) and "lock" in str(err_deny).lower()
        and deny_calls["n"] >= 2
        and isinstance(err_busy, RuntimeError) and "busy" in str(err_busy).lower()
        and busy_lock_kept and not lock_ws
        and not (data_lk / ".seq_counter.lock").exists())

    # Fix pass 15 (round-15 W2): deterministic two-process contention. Both
    # workers wait on a file barrier, then the parent holds a fresh foreign lock
    # for 0.4 s: a healthy lock keeps both workers blocked (no workspace written
    # while the lock is held), and after the lock is removed the 24 seqs are
    # unique 1..24. A lock that is ignored writes workspaces during the hold, so
    # the check fails every time.
    _proc_store, proc_data, proc_cfg = _mk_jstore("seqproc", cap=50)
    ready_dir = TEST_DIR / "guarded_unit" / "seqproc_ready"
    shutil.rmtree(ready_dir, ignore_errors=True)
    ready_dir.mkdir(parents=True, exist_ok=True)
    go_file = ready_dir / "go"
    worker_code = (
        "import json, os, sys, time\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
        "import jspace_service as js\n"
        f"s = js.JSpaceStore({str(proc_cfg)!r}, log_file={str(proc_data / 'worker.log')!r})\n"
        f"Path({str(ready_dir / 'ready')!r} + str(os.getpid())).write_text('1', encoding='utf-8')\n"
        f"while not Path({str(go_file)!r}).exists():\n"
        "    time.sleep(0.01)\n"
        "vals = []\n"
        "for i in range(12):\n"
        "    w = s.open_workspace({'task': f'proc {i}'})\n"
        "    vals.append(json.loads((s.data_dir / (w['workspace'] + '.json')).read_text(encoding='utf-8'))['seq'])\n"
        "print('SEQS:' + json.dumps(vals))\n")
    proc_handles = [subprocess.Popen(
        [sys.executable, "-B", "-c", worker_code], cwd=str(bp.ROOT),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    proc_ready = set()
    try:
        deadline_ready = time.monotonic() + 20
        while len(proc_ready) < 2 and time.monotonic() < deadline_ready:
            for rp in ready_dir.glob("ready*"):
                proc_ready.add(rp.name)
            if len(proc_ready) < 2:
                time.sleep(0.02)
        held_lock = proc_data / ".seq_counter.lock"
        held_lock.write_text("parent held lock for contention", encoding="utf-8")
        go_file.write_text("go", encoding="utf-8")
        time.sleep(0.4)
        ws_during_hold = len(list(proc_data.glob("*.json")))
        held_lock.unlink(missing_ok=True)
        proc_seqs = []
        proc_rcs = []
        proc_errs = []
        for handle in proc_handles:
            try:
                out_p, err_p = handle.communicate(timeout=40)
            except subprocess.TimeoutExpired:
                handle.kill()
                out_p, err_p = handle.communicate()
            proc_rcs.append(handle.returncode)
            seq_lines = [ln[5:] for ln in out_p.splitlines() if ln.startswith("SEQS:")]
            if seq_lines:
                proc_seqs.extend(json.loads(seq_lines[-1]))
            else:
                proc_errs.append(err_p[-300:])
    finally:
        for handle in proc_handles:
            if handle.poll() is None:
                handle.kill()
                handle.communicate()
        go_file.unlink(missing_ok=True)
        (proc_data / ".seq_counter.lock").unlink(missing_ok=True)
    proc_ws = [p.name for p in proc_data.glob("*.json")]
    # Read the counter before the bool: a broken impl that never persists it
    # fails here with a real exception (crash-type failure record).
    proc_counter = int((proc_data / ".seq_counter").read_text(encoding="utf-8").strip())
    checks["jspace_two_processes_seq_unique"] = bool(
        len(proc_ready) == 2 and ws_during_hold == 0
        and proc_rcs == [0, 0] and not proc_errs and len(proc_seqs) == 24
        and sorted(proc_seqs) == list(range(1, 25)) and len(set(proc_seqs)) == 24
        and len(proc_ws) == 24 and proc_counter == 24
        and not (proc_data / ".seq_counter.lock").exists())

    # Fix pass 15 (round-15 W1): a failed seq counter save issues no seq, writes
    # no workspace, leaves no temp file and raises a clear error (two stores on
    # one data folder with a read-only .seq_counter).
    store_sv_a, data_sv, cfg_sv = _mk_jstore("seqsavefail")
    store_sv_b = js.JSpaceStore(cfg_sv, log_file=str(data_sv / "service.log"))
    counter_sv = data_sv / ".seq_counter"
    counter_sv.write_text("0", encoding="utf-8")
    os.chmod(counter_sv, stat.S_IREAD)
    errs_sv = []
    try:
        for st in (store_sv_a, store_sv_b):
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    st.open_workspace({"task": "save fail"})
                except Exception as e:
                    errs_sv.append(e)
    finally:
        os.chmod(counter_sv, stat.S_IREAD | stat.S_IWRITE)
    leftover_tmp = [p.name for p in data_sv.glob(".seq_counter.tmp-*")]
    leftover_ws = [p.name for p in data_sv.glob("*.json")]
    checks["jspace_seq_save_failure_no_duplicate"] = bool(
        len(errs_sv) == 2
        and all(isinstance(e, RuntimeError) and "seq counter save failed" in str(e)
                and "refusing to issue an unpersisted seq" in str(e) for e in errs_sv)
        and not leftover_ws and not leftover_tmp
        and not (data_sv / ".seq_counter.lock").exists()
        and int(counter_sv.read_text(encoding="utf-8").strip()) == 0)

    # Fix pass 15 (round-15 W3): a lock older than _SEQ_LOCK_STALE_SECONDS is
    # reclaimed, while a fresh lock is not (checked above).
    store_st, data_st, _cfg_st = _mk_jstore("stalelock")
    stale_lock = data_st / ".seq_counter.lock"
    stale_lock.write_text("crashed process lock", encoding="utf-8")
    old_time = time.time() - (js.JSpaceStore._SEQ_LOCK_STALE_SECONDS + 90)
    os.utime(stale_lock, (old_time, old_time))
    with contextlib.redirect_stdout(io.StringIO()):
        ws_st = store_st.open_workspace({"task": "stale lock reclaim"})
    seq_st = _seq_of(data_st, ws_st["workspace"])
    checks["jspace_stale_lock_reclaimed"] = bool(
        seq_st == 1 and not stale_lock.exists()
        and int((data_st / ".seq_counter").read_text(encoding="utf-8").strip()) == 1)

    # Fix pass 13 (round-12 N3): a non-object JSON workspace file is skipped by
    # list_workspaces and stats instead of raising AttributeError.
    store_nj, data_nj, _cfg_nj = _mk_jstore("nonobj")
    good_ws = store_nj.open_workspace({"task": "object workspace"})
    (data_nj / "bad-list.json").write_text('["not", "an", "object"]', encoding="utf-8")
    (data_nj / "bad-str.json").write_text('"just a string"', encoding="utf-8")
    listed_nj = store_nj.list_workspaces({})
    stats_nj = store_nj.stats()
    checks["jspace_list_workspaces_non_object_json"] = bool(
        isinstance(listed_nj, dict) and listed_nj.get("ok") is True
        and listed_nj.get("count") == 1
        and [w.get("workspace") for w in listed_nj.get("workspaces", [])] == [good_ws["workspace"]]
        and isinstance(stats_nj, dict) and stats_nj.get("workspaces") == 3)

    # Fix pass 13: a custom BaseException keeps a .fail copy, real traceback, exit 1.
    be_dir = out_dir / "base_exception"
    be_dir.mkdir(parents=True, exist_ok=True)

    class CustomBase(BaseException):
        pass

    def base_raiser():
        raise CustomBase("round13 custom base exception")

    buf4 = io.StringIO()
    with contextlib.redirect_stdout(buf4):
        rc_be = sg.run_guarded(base_raiser, [be_dir / "base.json"])
    be_copies = sorted(be_dir.glob("base.fail-*.json"))
    be_data = json.loads(be_copies[-1].read_text(encoding="utf-8")) if be_copies else {}
    checks["run_guarded_custom_base_exception_fail_copy"] = bool(
        rc_be == 1 and len(be_copies) == 1 and be_data.get("pass") is False
        and be_data.get("exit_code") == 1
        and "CustomBase" in str(be_data.get("error", ""))
        and "Traceback (most recent call last)" in str(be_data.get("traceback", ""))
        and "EXIT_CODE: 1" in buf4.getvalue())

    # Fix pass 13: every .fail JSON written here carries the real exit_code.
    checks["fail_copy_has_exit_code"] = bool(
        rc_locked == 1 and ldata.get("exit_code") == 1
        and second_data.get("exit_code") == 130 and int_data.get("exit_code") == 130
        and be_data.get("exit_code") == 1)

    # Fix pass 13: the real SIGINT handler counts into a per-run value, records
    # it in the written failure result and prints it; a later failure does not
    # inherit it.
    sig_dir = out_dir / "sigint"
    sig_dir.mkdir(parents=True, exist_ok=True)
    sig_calls = {"n": 0}

    def write_with_sigint(path, text, failed=False):
        sig_calls["n"] += 1
        if sig_calls["n"] == 1:
            signal.raise_signal(signal.SIGINT)
        return original_write(path, text, failed=failed)

    buf5 = io.StringIO()
    sg.write_log = write_with_sigint
    try:
        with contextlib.redirect_stdout(buf5):
            rc_sig = sg._finish_guarded_fail(
                {"started": "a", "finished": "b", "checks": {"sig": False},
                 "error": "real sigint probe", "traceback": "Traceback",
                 "pass": False}, [sig_dir / "sig.json"], 130)
    finally:
        sg.write_log = original_write
    sig_copies = sorted(sig_dir.glob("sig.fail-*.json"))
    sig_datas = [json.loads(p.read_text(encoding="utf-8")) for p in sig_copies]
    buf6 = io.StringIO()
    with contextlib.redirect_stdout(buf6):
        rc_clean = sg._finish_guarded_fail(
            {"started": "a", "finished": "b", "checks": {"clean": False},
             "error": "later failure probe", "traceback": "Traceback",
             "pass": False}, [sig_dir / "clean.json"], 1)
    clean_copies = sorted(sig_dir.glob("clean.fail-*.json"))
    clean_data = json.loads(clean_copies[-1].read_text(encoding="utf-8")) if clean_copies else {}
    checks["sigint_during_fail_write_recorded_per_run"] = bool(
        rc_sig == 130 and sig_calls["n"] >= 2 and len(sig_copies) >= 1
        and all(d.get("interrupts_during_fail_write", 0) >= 1 for d in sig_datas)
        and all(d.get("exit_code") == 130 for d in sig_datas)
        and "INTERRUPTS_DURING_FAIL_WRITE:" in buf5.getvalue()
        and rc_clean == 1 and len(clean_copies) == 1
        and "interrupts_during_fail_write" not in clean_data
        and clean_data.get("exit_code") == 1)

    # Fix pass 14: two Ctrl+C keys during the failure write count as 2, and
    # every kept .fail copy carries the final count (no stale copy without it).
    two_dir = out_dir / "sigint_two"
    two_dir.mkdir(parents=True, exist_ok=True)
    two_calls = {"n": 0}

    def write_with_two_sigints(path, text, failed=False):
        two_calls["n"] += 1
        if two_calls["n"] <= 2:
            signal.raise_signal(signal.SIGINT)
        return original_write(path, text, failed=failed)

    buf7 = io.StringIO()
    sg.write_log = write_with_two_sigints
    try:
        with contextlib.redirect_stdout(buf7):
            rc_two = sg._finish_guarded_fail(
                {"started": "a", "finished": "b", "checks": {"two": False},
                 "error": "two sigint probe", "traceback": "Traceback",
                 "pass": False}, [two_dir / "two.json"], 130)
    finally:
        sg.write_log = original_write
    two_copies = sorted(two_dir.glob("two.fail-*.json"))
    two_datas = [json.loads(p.read_text(encoding="utf-8")) for p in two_copies]
    checks["sigint_two_interrupts_recorded_as_two"] = bool(
        rc_two == 130 and two_calls["n"] >= 3 and len(two_copies) == 1
        and all(d.get("interrupts_during_fail_write") == 2 for d in two_datas)
        and all(d.get("exit_code") == 130 for d in two_datas)
        and "INTERRUPTS_DURING_FAIL_WRITE: 2" in buf7.getvalue())

    # Fix pass 15/16 (round-15 N1): 9 Ctrl+C keys on 9 write calls record 9;
    # the 64-round loop bound is exact only up to 64 interrupts (stated honestly).
    nine_dir = out_dir / "sigint_nine"
    nine_dir.mkdir(parents=True, exist_ok=True)
    nine_calls = {"n": 0}

    def write_with_nine_sigints(path, text, failed=False):
        nine_calls["n"] += 1
        if nine_calls["n"] <= 9:
            signal.raise_signal(signal.SIGINT)
        return original_write(path, text, failed=failed)

    buf9 = io.StringIO()
    sg.write_log = write_with_nine_sigints
    try:
        with contextlib.redirect_stdout(buf9):
            rc_nine = sg._finish_guarded_fail(
                {"started": "a", "finished": "b", "checks": {"nine": False},
                 "error": "nine sigint probe", "traceback": "Traceback",
                 "pass": False}, [nine_dir / "nine.json"], 130)
    finally:
        sg.write_log = original_write
    nine_copies = sorted(nine_dir.glob("nine.fail-*.json"))
    nine_datas = [json.loads(p.read_text(encoding="utf-8")) for p in nine_copies]
    checks["sigint_nine_interrupts_recorded_as_nine"] = bool(
        rc_nine == 130 and nine_calls["n"] >= 10 and len(nine_copies) == 1
        and all(d.get("interrupts_during_fail_write") == 9 for d in nine_datas)
        and all(d.get("exit_code") == 130 for d in nine_datas)
        and "INTERRUPTS_DURING_FAIL_WRITE: 9" in buf9.getvalue())

    # Fix pass 13: header reads share the whole-request deadline.
    wh = DeadlineHandler()
    wh.rfile = SlowRfile()
    wh._request_deadline = time.monotonic() + 0.25
    sg.install_deadline_reader(wh)
    t_head = time.perf_counter()
    head_err = ""
    try:
        while True:
            line = wh.rfile.readline(65537)
            if not line or line == b"\n":
                break
    except TimeoutError as e:
        head_err = str(e)
    except Exception as e:
        head_err = f"WRONG {type(e).__name__}: {e}"
    head_elapsed = time.perf_counter() - t_head
    checks["header_deadline_enforced"] = bool(
        "deadline" in head_err.lower() and head_elapsed < 1.0
        and getattr(wh, "_deadline_rfile", False) is True)

    wiring_ok = True
    for name in ("jspace_service.py", "graph_service.py", "memory_service.py", "website_service.py"):
        src = (bp.ROOT / "scripts" / name).read_text(encoding="utf-8")
        setup_at = src.find("def setup(self):")
        if setup_at < 0:
            wiring_ok = False
            continue
        setup_src = src[setup_at:setup_at + 700]
        if "_request_deadline" not in setup_src or "install_deadline_reader(self)" not in setup_src:
            wiring_ok = False
    checks["handler_deadline_wiring"] = wiring_ok

    # Fix pass 13: the atexit helper removes only this owner's claim and keeps a
    # later owner's claim.
    b_at = sg.test_port_base(1488, (0, 2, 4, 6))
    claim_at = sg._TEST_CLAIM_DIR / f"base-{b_at}.claim"
    own_text = claim_at.read_text(encoding="utf-8") if claim_at.exists() else ""
    sg._atexit_release_claim(claim_at, own_text)
    removed_own = not claim_at.exists()
    later_at = f"{os.getpid()} 8888 later-atexit-token"
    kept_later = False
    try:
        claim_at.write_text(later_at, encoding="utf-8")
        sg._atexit_release_claim(claim_at, own_text)
        kept_later = claim_at.exists() and claim_at.read_text(encoding="utf-8") == later_at
    finally:
        try:
            claim_at.unlink()
        except OSError:
            pass
    sg._release_test_base(b_at)
    checks["atexit_claim_release_keeps_later_and_removes_own"] = bool(
        bool(own_text) and removed_own and kept_later)

    # Fix pass 13, strengthened in fix pass 14: the OS seed maps to an exact
    # block, not just any multiple of 40 (a broken seed that falls back to 20000
    # stays in the same modulo class and used to pass). The PID fallback is also
    # proven to run after 20 failed binds (the bind error is caught in the loop).
    offsets6 = (0, 2, 4, 6)
    lo_seed, hi_seed = 20000, 48000 - max(offsets6)
    span_seed = ((hi_seed - lo_seed) // 40 + 1) * 40
    old_os_port, old_port_open, old_claim_dir = sg._os_free_port, sg.port_open, sg._TEST_CLAIM_DIR
    iso_claims = TEST_DIR / "seed_iso"
    real_seed_port = old_os_port()
    seed_cases = {12345: 32320, 49840: 41840, 61202: 25200}
    seeded_values = {}
    real_base = fp_seed = fallback_base = None
    fallback_pid = 2001
    fallback_expected = 20000 + (fallback_pid % 700) * 40
    fallback_calls = {"n": 0}
    try:
        sg._TEST_CLAIM_DIR, sg.port_open = iso_claims, lambda _p: False
        for seed_value in seed_cases:
            sg._os_free_port = (lambda v=seed_value: v)
            got = sg.test_port_base(1488, offsets6)
            seeded_values[seed_value] = got
            sg._release_test_base(got)
        sg._os_free_port = lambda: real_seed_port
        real_base = sg.test_port_base(8488, offsets6)
        fp_seed = sg.pick_free_port(1488)
        sg._release_test_base(real_base); sg._release_test_base(fp_seed)
        def failing_os_port():
            fallback_calls["n"] += 1
            raise OSError(10048, "simulated bind failure: no free port")
        sg._os_free_port = failing_os_port
        fallback_base = sg.test_port_base(fallback_pid, offsets6)
    finally:
        sg._os_free_port = old_os_port
        for bb in (real_base, fp_seed, fallback_base):
            if bb is not None:
                sg._release_test_base(bb)
        sg._TEST_CLAIM_DIR, sg.port_open = old_claim_dir, old_port_open
        shutil.rmtree(iso_claims, ignore_errors=True)
    expected_seed_base = lo_seed + ((12345 % span_seed) // 40) * 40
    checks["test_port_base_seed_in_range"] = bool(
        expected_seed_base == 32320
        and seeded_values.get(12345) == expected_seed_base
        and seeded_values.get(49840) == 41840 and seeded_values.get(61202) == 25200
        and all(lo_seed <= v <= hi_seed and v % 40 == 0 for v in seeded_values.values())
        and lo_seed <= real_base <= hi_seed and real_base % 40 == 0 and lo_seed <= fp_seed <= 48000 and fp_seed % 40 == 0
        and 20000 <= real_seed_port <= 65535 and fallback_calls["n"] == 20 and fallback_base == fallback_expected
        and lo_seed <= fallback_base <= hi_seed and fallback_base % 40 == 0)

    # Fix pass 13: a terminated PID is not alive while this process still holds
    # the Popen handle (OpenProcess still succeeds on Windows then).
    child = subprocess.Popen([sys.executable, "-B", "-c", "pass"])
    child.wait(timeout=20)
    dead_pid = child.pid
    checks["_pid_alive_terminated_with_handle_false"] = bool(
        child.poll() is not None and sg._pid_alive(dead_pid) is False
        and sg._pid_alive(os.getpid()) is True)


def post_reject_connection(port, path, body, origin):
    """POST and return (status, Connection header) for a rejected reply."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request("POST", path, body=body,
                     headers={"Host": f"127.0.0.1:{port}", "Origin": origin,
                              "Content-Type": "application/json"})
        resp = conn.getresponse()
        resp.read()
        return resp.status, resp.getheader("Connection")
    finally:
        conn.close()


def post_slow_overflow(port, origin, total=2_600_000, pieces=26, delay=0.08):
    """Client sends a >2 MB body slowly (~2.1 s) to test the longer drain deadline."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        conn.putrequest("POST", "/tools/jspace_open", skip_host=True, skip_accept_encoding=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        conn.putheader("Origin", origin)
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(total))
        conn.endheaders()
        piece = b" " * (total // pieces)
        sent = 0
        for _ in range(pieces):
            conn.send(piece)
            sent += len(piece)
            time.sleep(delay)
        conn.send(b" " * (total - sent))
        resp = conn.getresponse()
        resp.read()
        return resp.status, resp.getheader("Connection"), None
    except Exception as e:
        return None, None, f"{type(e).__name__}: {e}"
    finally:
        conn.close()


def vault_reset_unit_checks(checks):
    """Fix pass 10: standing checks for --reset-baseline and the kept baseline."""
    live_notes = len(list(bp.VAULT.rglob("*.md")))
    base = TEST_DIR / "vault_reset_unit"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True, exist_ok=True)
    src = (bp.ROOT / "scripts" / "phase2_vault_check.py").read_text(encoding="utf-8")
    src = src.replace("sys.path.insert(0, str(Path(__file__).resolve().parent))",
                      f"sys.path.insert(0, r'{bp.ROOT / 'scripts'}')")
    fake = {"details": {"vault_notes": 100, "public_files_scanned": 400, "log_refs_checked": 3000}}

    def make_copy(name, out_json, reset_log, min_notes=None, replace_pairs=None):
        text = src.replace('OUT_JSON = bp.LOGS / "phase2-vault-check.json"',
                           f'OUT_JSON = Path(r"{out_json}")')
        text = text.replace('RESET_LOG = bp.LOGS / "phase2-vault-baseline-resets.jsonl"',
                            f'RESET_LOG = Path(r"{reset_log}")')
        if min_notes is not None:
            text = text.replace("MIN_VAULT_NOTES = 20", f"MIN_VAULT_NOTES = {min_notes}")
        for old, new in (replace_pairs or ()):
            text = text.replace(old, new)
        path = base / f"{name}.py"
        path.write_text(text, encoding="utf-8")
        return path

    def run(script, args=()):
        return subprocess.run([sys.executable, "-B", str(script), *args], cwd=str(bp.ROOT),
                              capture_output=True, text=True, timeout=180)

    # 1. A passing reset records the reason, prints BASELINE RESET: and logs one line.
    out_ok = base / "reset_ok.json"
    log_ok = base / "reset_ok.jsonl"
    out_ok.write_text(json.dumps(fake), encoding="utf-8")
    ok_py = make_copy("vault_ok", out_ok, log_ok)
    r_ok = run(ok_py, ("--reset-baseline", "round10 unit reset"))
    ok_data = json.loads(out_ok.read_text(encoding="utf-8")) if out_ok.exists() else {}
    ok_lines = log_ok.read_text(encoding="utf-8").splitlines() if log_ok.exists() else []
    checks["vault_reset_ok_logged"] = bool(
        r_ok.returncode == 0 and ok_data.get("pass") is True
        and isinstance(ok_data.get("baseline_reset"), dict)
        and ok_data["baseline_reset"].get("reason") == "round10 unit reset"
        and ok_data.get("details", {}).get("baseline_updated") is True
        and ok_data.get("details", {}).get("vault_notes") == live_notes
        and (ok_data.get("details", {}).get("current_totals") or {}).get("vault_notes") == live_notes
        and len(ok_lines) == 1 and "round10 unit reset" in ok_lines[0]
        and "BASELINE RESET:" in r_ok.stdout)

    # 2. A reset run that fails a floor writes no reset record and keeps the old
    # baseline totals in the run JSON.
    out_fail = base / "reset_fail.json"
    log_fail = base / "reset_fail.jsonl"
    out_fail.write_text(json.dumps(fake), encoding="utf-8")
    fail_py = make_copy("vault_floor", out_fail, log_fail, min_notes=live_notes + 1)
    r_fail = run(fail_py, ("--reset-baseline", "round10 floor fail"))
    fail_data = json.loads(out_fail.read_text(encoding="utf-8")) if out_fail.exists() else {}
    fail_lines = log_fail.read_text(encoding="utf-8").splitlines() if log_fail.exists() else []
    fail_copies = sorted(base.glob("reset_fail.fail-*.json"))
    checks["vault_reset_failed_keeps_baseline"] = bool(
        r_fail.returncode == 1 and fail_data.get("pass") is False
        and not fail_data.get("baseline_reset")
        and (fail_data.get("details", {}).get("baseline_reset") is None)
        and fail_data.get("details", {}).get("vault_notes") == 100
        and fail_data.get("details", {}).get("baseline_updated") is False
        and (fail_data.get("details", {}).get("current_totals") or {}).get("vault_notes") == live_notes
        and not fail_lines and len(fail_copies) == 1
        and "not recorded" in r_fail.stdout and "DRIFT FAIL:" in r_fail.stdout)

    # 3. A no-reason error keeps the old totals; the next normal run still trips
    # the 10% drop check against them.
    out_nr = base / "no_reason.json"
    log_nr = base / "no_reason.jsonl"
    out_nr.write_text(json.dumps(fake), encoding="utf-8")
    nr_py = make_copy("vault_nr", out_nr, log_nr)
    r_nr = run(nr_py, ("--reset-baseline",))
    nr_data = json.loads(out_nr.read_text(encoding="utf-8")) if out_nr.exists() else {}
    nr_copies = sorted(base.glob("no_reason.fail-*.json"))
    r_drop = run(nr_py)
    checks["vault_no_reason_keeps_baseline_and_drop_fails"] = bool(
        r_nr.returncode == 1 and len(nr_copies) == 1
        and nr_data.get("details", {}).get("vault_notes") == 100
        and nr_data.get("details", {}).get("public_files_scanned") == 400
        and nr_data.get("details", {}).get("log_refs_checked") == 3000
        and r_drop.returncode == 1 and "DRIFT FAIL:" in r_drop.stdout
        and ("below the previous run (100)" in r_drop.stdout or "below the previous run (3000)" in r_drop.stdout)
        and not log_nr.exists())

    # 4. Fix pass 11: a reset-log append failure fails the run loudly, keeps the
    # old baseline, writes a .fail copy and the next normal run still trips the
    # 10% drop check.
    out_lf = base / "reset_log_fail.json"
    log_lf = base / "reset_log_blocked"
    log_lf.mkdir(parents=True, exist_ok=True)
    out_lf.write_text(json.dumps(fake), encoding="utf-8")
    lf_py = make_copy("vault_logfail", out_lf, log_lf)
    r_lf = run(lf_py, ("--reset-baseline", "round11 log append blocked"))
    lf_data = json.loads(out_lf.read_text(encoding="utf-8")) if out_lf.exists() else {}
    lf_copies = sorted(base.glob("reset_log_fail.fail-*.json"))
    r_lf_next = run(lf_py)
    checks["vault_reset_log_failure_fails_loud"] = bool(
        r_lf.returncode == 1 and lf_data.get("pass") is False
        and not lf_data.get("baseline_reset")
        and (lf_data.get("details", {}).get("baseline_reset") is None)
        and lf_data.get("details", {}).get("baseline_updated") is False
        and lf_data.get("details", {}).get("vault_notes") == 100
        and lf_data.get("details", {}).get("public_files_scanned") == 400
        and lf_data.get("details", {}).get("log_refs_checked") == 3000
        and bool(lf_data.get("baseline_reset_log_error"))
        and "baseline reset log append failed" in str(lf_data.get("error", "")).lower()
        and len(lf_copies) == 1
        and "BASELINE RESET: not recorded" in r_lf.stdout
        and "BASELINE RESET LOG ERROR:" in r_lf.stdout
        and "RESULT: FAIL" in r_lf.stdout
        and not [p for p in log_lf.iterdir() if p.is_file()]
        and r_lf_next.returncode == 1 and "DRIFT FAIL:" in r_lf_next.stdout
        and ("below the previous run (100)" in r_lf_next.stdout or "below the previous run (3000)" in r_lf_next.stdout))

    # 5. Fix pass 11: an unreadable previous-run JSON fails loudly (no silent
    # skip of the drop check, no baseline move); --reset-baseline REASON is the
    # explicit recovery.
    out_cp = base / "corrupt_prev.json"
    log_cp = base / "corrupt_prev.jsonl"
    out_cp.write_text("{ this is not json", encoding="utf-8")
    cp_py = make_copy("vault_corrupt", out_cp, log_cp)
    r_cp = run(cp_py)
    cp_copies = sorted(base.glob("corrupt_prev.fail-*.json"))
    cp_data = json.loads(out_cp.read_text(encoding="utf-8")) if out_cp.exists() else {}
    log_existed_after_fail = log_cp.exists()
    r_cp_reset = run(cp_py, ("--reset-baseline", "round11 recover corrupt baseline"))
    cp_reset_data = json.loads(out_cp.read_text(encoding="utf-8")) if out_cp.exists() else {}
    cp_reset_lines = log_cp.read_text(encoding="utf-8").splitlines() if log_cp.exists() else []
    checks["vault_corrupt_previous_fails_loud_and_reset_recovers"] = bool(
        r_cp.returncode == 1 and cp_data.get("pass") is False
        and "previous run JSON is not usable" in str(cp_data.get("error", ""))
        and cp_data.get("details", {}).get("baseline_updated") is not True
        and cp_data.get("details", {}).get("vault_notes") is None
        and bool(cp_data.get("details", {}).get("previous_run_error"))
        and len(cp_copies) == 1
        and "PREVIOUS RUN ERROR:" in r_cp.stdout and "RESULT: FAIL" in r_cp.stdout
        and not log_existed_after_fail
        and r_cp_reset.returncode == 0 and cp_reset_data.get("pass") is True
        and isinstance(cp_reset_data.get("baseline_reset"), dict)
        and cp_reset_data["baseline_reset"].get("reason") == "round11 recover corrupt baseline"
        and cp_reset_data.get("details", {}).get("baseline_updated") is True
        and cp_reset_data.get("details", {}).get("vault_notes") == live_notes
        and "previous_totals" in cp_reset_data.get("baseline_reset", {})
        and len(cp_reset_lines) == 1 and "round11 recover corrupt baseline" in cp_reset_lines[0]
        and "PREVIOUS RUN WARNING:" in r_cp_reset.stdout
        and "BASELINE RESET:" in r_cp_reset.stdout)

    # 6. Fix pass 12: a partial last line in the reset log must not merge with
    # the next reset record (the new record starts on its own line).
    out_pl = base / "partial_prev.json"
    log_pl = base / "partial.jsonl"
    out_pl.write_text(json.dumps(fake), encoding="utf-8")
    log_pl.write_text('{"time": "2026-01-01T00:00:00", "reason": "cut off', encoding="utf-8")
    pl_py = make_copy("vault_partial", out_pl, log_pl)
    r_pl = run(pl_py, ("--reset-baseline", "round12 after partial line"))
    pl_lines = log_pl.read_text(encoding="utf-8").splitlines() if log_pl.exists() else []
    pl_second = {}
    try:
        pl_second = json.loads(pl_lines[1]) if len(pl_lines) >= 2 else {}
    except Exception:
        pl_second = {}
    pl_data = json.loads(out_pl.read_text(encoding="utf-8")) if out_pl.exists() else {}
    checks["vault_partial_line_not_merged"] = bool(
        r_pl.returncode == 0 and pl_data.get("pass") is True
        and len(pl_lines) == 2
        and pl_lines[0].startswith('{"time": "2026-01-01')
        and pl_second.get("reason") == "round12 after partial line"
        and "cut off" not in pl_lines[1])

    # 7. Fix pass 12: a failed rollback truncate fails loudly (not swallowed).
    out_rb = base / "rollback_fail.json"
    log_rb = base / "rollback_fail.jsonl"
    out_rb.write_text(json.dumps(fake), encoding="utf-8")
    log_rb.write_text('{"old": true}\n', encoding="utf-8")
    rb_py = make_copy("vault_rollback", out_rb, log_rb, replace_pairs=(
        ("os.fsync(f.fileno())", 'raise OSError("simulated disk full after write")'),
        ('with open(RESET_LOG, "r+b") as f:',
         'with open(str(RESET_LOG) + ".no_such_dir/x", "r+b") as f:'),
    ))
    r_rb = run(rb_py, ("--reset-baseline", "round12 rollback fail"))
    rb_data = json.loads(out_rb.read_text(encoding="utf-8")) if out_rb.exists() else {}
    rb_copies = sorted(base.glob("rollback_fail.fail-*.json"))
    checks["vault_failed_rollback_fails_loud"] = bool(
        r_rb.returncode == 1 and rb_data.get("pass") is False
        and "rollback truncate failed" in str(rb_data.get("error", "")).lower()
        and bool(rb_data.get("baseline_reset_rollback_error"))
        and rb_data.get("details", {}).get("baseline_updated") is False
        and rb_data.get("details", {}).get("vault_notes") == 100
        and rb_data.get("details", {}).get("public_files_scanned") == 400
        and rb_data.get("details", {}).get("log_refs_checked") == 3000
        and len(rb_copies) == 1
        and "BASELINE RESET LOG ERROR:" in r_rb.stdout and "RESULT: FAIL" in r_rb.stdout)


def main():
    global PORT_BASE, MEM_PORT, GRAPH_PORT, JSPACE_PORT, JSPACE_BUSY_PORT
    PORT_BASE = sg.test_port_base(os.getpid(), (0, 2, 4, 6))
    MEM_PORT = PORT_BASE
    GRAPH_PORT = PORT_BASE + 2
    JSPACE_PORT = PORT_BASE + 4
    JSPACE_BUSY_PORT = PORT_BASE + 6
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    atexit.register(shutil.rmtree, TEST_DIR, ignore_errors=True)
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    live_mem = db_state(bp.MEMORY / "memory.db")
    live_graph = db_state(bp.GRAPH / "graph.db")
    # Fix pass 12: an unchanged check hashes the database file itself, not the
    # transient -wal/-shm sidecars another reader can create or remove.
    live_mem_main = sha(bp.MEMORY / "memory.db")
    live_graph_main = sha(bp.GRAPH / "graph.db")
    res["live_memory_db_hashes"] = live_mem
    res["live_graph_db_hashes"] = live_graph
    res["live_memory_db_main_hash"] = live_mem_main
    res["live_graph_db_main_hash"] = live_graph_main

    # Fix pass 9: atomic J-Space prune and guarded-runner checks (in-process, no service).
    jspace_atomic_unit_checks(checks)
    guarded_unit_checks(checks); serving_auth_unit_checks(checks); pb75_guard_public_bench_unit_checks(checks); pb77_guard_diagnostic_unit_checks(checks); pb79_guard_s2_unit_checks(checks); pb82_guard_s1_unit_checks(checks); pb83_guard_s4_unit_checks(checks); pb84_guard_s5_unit_checks(checks); pb85_guard_s6_unit_checks(checks); pb86_guard_s7_unit_checks(checks); pb87_guard_s8_unit_checks(checks); pb88_guard_optional_judge_unit_checks(checks)
    vault_reset_unit_checks(checks)

    # shared helper unit checks
    checks["guard_host_ok"] = sg.host_allowed("127.0.0.1:8084", 8084) and sg.host_allowed("localhost:8084", 8084)
    checks["guard_host_bad"] = not sg.host_allowed("evil.example:8084", 8084) and not sg.host_allowed("192.168.1.5:8084", 8084)
    checks["guard_origin_website_only"] = (
        sg.origin_allowed("http://127.0.0.1:8089", 8084, allowed_ports=(8089,))
        and sg.origin_allowed("http://localhost:8089", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("http://127.0.0.1:8084", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("http://evil.example:8089", 8084, allowed_ports=(8089,))
        and not sg.origin_allowed("null", 8084, allowed_ports=(8089,))
        and sg.origin_allowed(None, 8084, allowed_ports=(8089,)))
    checks["guard_json_ct"] = sg.content_type_is_json("application/json") and sg.content_type_is_json("Application/JSON; charset=utf-8") and not sg.content_type_is_json("text/plain") and not sg.content_type_is_json(None)

    # temp configs
    mem_cfg = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
    mem_cfg["service"]["database"] = f"{TEST_REL}/memory/memory.db"
    mem_cfg["service"]["data_dir"] = f"{TEST_REL}/memory"
    # Fix pass 7: temp memory logs so test services never append to the live logs.
    mem_cfg["service"]["log_file"] = f"{TEST_REL}/memory/service.log"
    mem_cfg["service"]["request_log"] = f"{TEST_REL}/memory/requests.jsonl"
    mem_cfg_path = TEST_DIR / "memory.json"
    mem_cfg_path.write_text(json.dumps(mem_cfg, indent=2), encoding="utf-8")

    graph_cfg = json.loads((bp.CONFIG / "graph.json").read_text(encoding="utf-8"))
    graph_cfg["service"]["database"] = f"{TEST_REL}/graph/graph.db"
    graph_cfg["service"]["data_dir"] = f"{TEST_REL}/graph"
    graph_cfg["service"]["log_file"] = f"{TEST_REL}/graph/service.log"
    graph_cfg["service"]["request_log"] = f"{TEST_REL}/graph/requests.jsonl"
    graph_cfg_path = TEST_DIR / "graph.json"
    graph_cfg_path.write_text(json.dumps(graph_cfg, indent=2), encoding="utf-8")

    jspace_cfg = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))
    jspace_cfg["service"]["data_dir"] = f"{TEST_REL}/jspace"
    jspace_cfg["service"]["log_file"] = f"{TEST_REL}/jspace/service.log"
    jspace_cfg["service"]["request_log"] = f"{TEST_REL}/jspace/requests.jsonl"
    jspace_cfg["service"]["max_workspaces"] = 2  # small cap so the prune path is proven
    jspace_cfg["service"]["workspace_idle_seconds"] = 0  # no grace in the prune-path service
    jspace_cfg_path = TEST_DIR / "jspace.json"
    jspace_cfg_path.write_text(json.dumps(jspace_cfg, indent=2), encoding="utf-8")

    # Fix pass 7: a second J-Space service with a real grace time proves that a
    # fresh (in-use) workspace is not pruned and the new caller gets HTTP 409.
    jspace_busy_cfg = json.loads(json.dumps(jspace_cfg))
    jspace_busy_cfg["service"]["data_dir"] = f"{TEST_REL}/jspace_busy"
    jspace_busy_cfg["service"]["log_file"] = f"{TEST_REL}/jspace_busy/service.log"
    jspace_busy_cfg["service"]["request_log"] = f"{TEST_REL}/jspace_busy/requests.jsonl"
    jspace_busy_cfg["service"]["max_workspaces"] = 1
    jspace_busy_cfg["service"]["workspace_idle_seconds"] = 300
    jspace_busy_cfg_path = TEST_DIR / "jspace_busy.json"
    jspace_busy_cfg_path.write_text(json.dumps(jspace_busy_cfg, indent=2), encoding="utf-8")

    procs = []
    try:
        g_proc, g_log = start(bp.ROOT / "scripts/graph_service.py", graph_cfg_path, GRAPH_PORT, GRAPH_PORT)
        procs.append((g_proc, g_log, GRAPH_PORT))
        m_proc, m_log = start(bp.ROOT / "scripts/memory_service.py", mem_cfg_path, MEM_PORT, MEM_PORT)
        procs.append((m_proc, m_log, MEM_PORT))
        j_proc, j_log = start(bp.ROOT / "scripts/jspace_service.py", jspace_cfg_path, JSPACE_PORT, JSPACE_PORT)
        procs.append((j_proc, j_log, JSPACE_PORT))
        b_proc, b_log = start(bp.ROOT / "scripts/jspace_service.py", jspace_busy_cfg_path,
                              JSPACE_BUSY_PORT, JSPACE_BUSY_PORT)
        procs.append((b_proc, b_log, JSPACE_BUSY_PORT))

        cases = {
            "graph": (GRAPH_PORT, "/tools/graph_search", {"query": "x"}, graph_cfg["service"]["name"]),
            "memory": (MEM_PORT, "/admin/unload", {}, mem_cfg["service"]["name"]),
            "jspace": (JSPACE_PORT, "/tools/jspace_list", {}, jspace_cfg["service"]["name"]),
        }
        for name, (port, path, body, svc_name) in cases.items():
            st, _ = request(port, "POST", path, body, host=f"evil.example:{port}")
            checks[f"{name}_bad_host_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://evil.example")
            checks[f"{name}_bad_origin_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin=f"http://127.0.0.1:{port}")
            checks[f"{name}_own_origin_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://evil.example", ctype="text/plain")
            checks[f"{name}_bad_origin_text_plain_403"] = st == 403
            st, _ = request(port, "POST", path, body, origin="http://127.0.0.1:8089", ctype="text/plain")
            checks[f"{name}_text_plain_415"] = st == 415
            st, _ = request(port, "GET", "/health", host=f"evil.example:{port}")
            checks[f"{name}_get_bad_host_403"] = st == 403
            st, _ = request(port, "GET", "/health", origin="http://evil.example")
            checks[f"{name}_get_bad_origin_403"] = st == 403
            st, _ = request(port, "GET", "/health", origin=f"http://127.0.0.1:{port}")
            checks[f"{name}_get_own_origin_403"] = st == 403
            st, hbody = request(port, "GET", "/health", origin="http://127.0.0.1:8089")
            checks[f"{name}_get_website_origin_ok"] = (
                st == 200 and isinstance(hbody, dict) and hbody.get("status") == "ok"
                and hbody.get("service") == svc_name and hbody.get("port") == port)
            st, pbody = request(port, "POST", path, body, origin="http://127.0.0.1:8089", ctype="application/json")
            checks[f"{name}_website_origin_ok"] = (
                st == 200 and isinstance(pbody, dict) and pbody.get("ok") is True)
        # Fix pass 6: J-Space contract checks (long step text refused; oldest workspace pruned at cap)
        ws_origin = "http://127.0.0.1:8089"
        st, opened = request(JSPACE_PORT, "POST", "/tools/jspace_open", {"task": "guard long step"}, origin=ws_origin)
        ws_long = opened.get("workspace") if isinstance(opened, dict) else None
        st, body = request(JSPACE_PORT, "POST", "/tools/jspace_write_step",
                           {"workspace": ws_long, "text": "a" * 8001}, origin=ws_origin)
        checks["jspace_write_step_long_text_400"] = (
            st == 400 and isinstance(body, dict) and "too long" in str(body.get("error", "")))
        st, body = request(JSPACE_PORT, "POST", "/tools/jspace_write_step",
                           {"workspace": ws_long, "text": "b" * 8000}, origin=ws_origin)
        checks["jspace_write_step_max_text_ok"] = (
            st == 200 and isinstance(body, dict) and len((body.get("step") or {}).get("text", "")) == 8000)
        ids = [ws_long]
        pruned_last = []
        for i in range(2):
            st, opened = request(JSPACE_PORT, "POST", "/tools/jspace_open",
                                 {"task": f"guard prune {i}"}, origin=ws_origin)
            if st == 200 and isinstance(opened, dict):
                ids.append(opened.get("workspace"))
                pruned_last = opened.get("pruned_workspaces") or []
        st, lst = request(JSPACE_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        names = [w.get("workspace") for w in (lst.get("workspaces") or [])] if isinstance(lst, dict) else []
        checks["jspace_prune_keeps_limit"] = bool(
            isinstance(lst, dict) and lst.get("count") == 2 and len(ids) == 3
            and all(isinstance(x, str) for x in ids) and len(set(ids)) == 3
            and ids[-1] in names and sum(1 for x in ids if x in names) == 2)
        checks["jspace_prune_reported"] = bool(
            len(pruned_last) == 1 and pruned_last[0] in ids[:-1] and pruned_last[0] not in names)
        # Fix pass 7: a requested label that existed before the call and was pruned
        # in this call is reported honestly and never reused for the new workspace.
        p0 = ids[-2]
        st, req_pruned = request(JSPACE_PORT, "POST", "/tools/jspace_open",
                                 {"task": "guard requested prune", "workspace": p0}, origin=ws_origin)
        st_list, lst2 = request(JSPACE_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        names2 = [w.get("workspace") for w in (lst2.get("workspaces") or [])] if isinstance(lst2, dict) else []
        checks["jspace_requested_existed_before_prune"] = bool(
            st == 200 and isinstance(req_pruned, dict)
            and req_pruned.get("requested_workspace_existed") is True
            and req_pruned.get("requested_workspace_pruned") is True
            and p0 in (req_pruned.get("pruned_workspaces") or []))
        checks["jspace_requested_pruned_not_reused"] = bool(
            st == 200 and isinstance(req_pruned, dict)
            and req_pruned.get("workspace") != p0 and req_pruned.get("workspace") not in names
            and p0 not in names2 and req_pruned.get("workspace") in names2)
        # Fix pass 7: fresh workspace is still in use -> 409 and nothing is deleted.
        st, b1 = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                         {"task": "guard busy first"}, origin=ws_origin)
        busy_ws = b1.get("workspace") if isinstance(b1, dict) else None
        st, b2 = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                         {"task": "guard busy second"}, origin=ws_origin)
        checks["jspace_prune_refuses_active_409"] = bool(
            st == 409 and isinstance(b2, dict)
            and "still in use" in str(b2.get("error", "")).lower() and busy_ws)
        st, bl = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_list", {}, origin=ws_origin)
        busy_names = [w.get("workspace") for w in (bl.get("workspaces") or [])] if isinstance(bl, dict) else []
        checks["jspace_prune_refusal_keeps_workspace"] = bool(
            st == 200 and isinstance(bl, dict) and bl.get("count") == 1 and busy_ws in busy_names)
        # Fix pass 8: when the folder is already over the cap, a fresh workspace in
        # the prune set must stop the whole prune (all or nothing, no half state).
        idle_ws = "ws-20200101-000000-idle"
        busy_dir = TEST_DIR / "jspace_busy"
        (busy_dir / f"{idle_ws}.json").write_text(json.dumps({
            "workspace": idle_ws, "task": "guard over-cap idle", "created": "2020-01-01T00:00:00",
            "updated": "2020-01-01T00:00:00", "steps": []}), encoding="utf-8")
        st, over = request(JSPACE_BUSY_PORT, "POST", "/tools/jspace_open",
                           {"task": "guard over-cap third"}, origin=ws_origin)
        files_after = sorted(p.name for p in busy_dir.glob("*.json"))
        checks["jspace_overcap_refusal_deletes_nothing"] = bool(
            st == 409 and isinstance(over, dict) and "still in use" in str(over.get("error", "")).lower()
            and f"{idle_ws}.json" in files_after and f"{busy_ws}.json" in files_after
            and len(files_after) == 2)
        # Fix pass 9: a rejected POST with a body over 64 KB or chunked, and a 413
        # body over the 2,000,000 byte cap, are drained up to 1 MB and the
        # connection closes cleanly, so the client reads the 403/413 reply.
        try:
            st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", "x" * 70_000,
                            origin="http://evil.example")
            checks["drain_reject_70kb_no_abort"] = st == 403
            st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", "x" * 1_048_576,
                            origin="http://evil.example")
            checks["drain_reject_1mb_no_abort"] = st == 403
            chunks = [b"x" * 16384 for _ in range(70)]  # ~1.12 MB, over the cap
            st, _raw = request_chunked(JSPACE_PORT, "/tools/jspace_list", chunks,
                                       origin="http://evil.example")
            checks["drain_reject_chunked_no_abort"] = st == 403
            big_json = json.dumps({"x": "a" * 2_100_000})
            st, parsed = request(JSPACE_PORT, "POST", "/tools/jspace_open", big_json, origin=ws_origin)
            checks["drain_reject_over_2mb_413_no_abort"] = bool(
                st == 413 and isinstance(parsed, dict)
                and "too large" in str(parsed.get("error", "")).lower())
            # Fix pass 10: rejected replies send Connection: close; an accepted
            # chunked body is decoded (~4 KB) and an over-cap chunked body gets
            # 413; a slow overflow body (~2.1 s send) still gets 413 with no abort.
            st, hdr = post_reject_connection(JSPACE_PORT, "/tools/jspace_list", "x" * 70_000,
                                             "http://evil.example")
            checks["reject_reply_connection_close_header"] = bool(
                st == 403 and (hdr or "").lower() == "close")
            task_text = "round10 chunked accepted " + "a" * 4000
            chunks_ok = [json.dumps({"task": task_text}).encode("utf-8")]
            st, raw_ok = request_chunked(JSPACE_PORT, "/tools/jspace_open", chunks_ok, origin=ws_origin)
            try:
                parsed_ok = json.loads(raw_ok)
            except Exception:
                parsed_ok = raw_ok
            checks["chunked_accepted_4kb_200"] = bool(
                st == 200 and isinstance(parsed_ok, dict) and parsed_ok.get("ok") is True
                and parsed_ok.get("workspace") and parsed_ok.get("task") == task_text)
            big_chunks = [b"x" * 16384 for _ in range(132)]  # 2,162,688 B, over the 2,000,000 cap
            st, raw_big = request_chunked(JSPACE_PORT, "/tools/jspace_open", big_chunks, origin=ws_origin)
            try:
                parsed_big = json.loads(raw_big)
            except Exception:
                parsed_big = raw_big
            checks["chunked_accepted_over_2mb_413"] = bool(
                st == 413 and isinstance(parsed_big, dict)
                and "too large" in str(parsed_big.get("error", "")).lower())
            st_slow, hdr_slow, err_slow = post_slow_overflow(JSPACE_PORT, ws_origin)
            checks["drain_slow_overflow_413_no_abort"] = bool(
                err_slow is None and st_slow == 413 and (hdr_slow or "").lower() == "close")
            # Fix pass 11: an oversized chunk size is refused before its data is
            # read, so a header-only over-cap POST gets 413 at once with close.
            st_fast, h_fast, b_fast, el_fast = send_raw_chunked_post(
                JSPACE_PORT, b"300000\r\n")  # 0x300000 = 3,145,728 bytes, no payload sent
            try:
                fast_json = json.loads(b_fast.decode("utf-8"))
            except Exception:
                fast_json = {}
            # Fix pass 11: a negative chunk size is malformed (400, close), not
            # an end chunk; a truncated chunked body is 400 with close; a read
            # timeout inside a chunked read is a plain ValueError (400), not 500.
            payload = json.dumps({"task": "round11 negative chunk"}).encode("utf-8")
            chunk = f"{len(payload):X}\r\n".encode("ascii") + payload + b"\r\n"
            st_neg, h_neg, b_neg, _el_neg = send_raw_chunked_post(
                JSPACE_PORT, chunk + b"-1\r\n\r\n")
            st_tr, h_tr, b_tr, _el_tr = send_raw_chunked_post(
                JSPACE_PORT, chunk, half_close=True)
            # Fix pass 11 follow-up: a zero chunk followed by EOF (no final
            # blank line) or a trailer cut off by EOF is incomplete (400).
            st_tre, h_tre, b_tre, _el_tre = send_raw_chunked_post(
                JSPACE_PORT, chunk + b"0\r\n", half_close=True)
            st_trh, h_trh, b_trh, _el_trh = send_raw_chunked_post(
                JSPACE_PORT, chunk + b"0\r\nX-Test: cut", half_close=True)
            try:
                neg_json = json.loads(b_neg.decode("utf-8"))
            except Exception:
                neg_json = {}
            try:
                tr_json = json.loads(b_tr.decode("utf-8"))
            except Exception:
                tr_json = {}
            try:
                tre_json = json.loads(b_tre.decode("utf-8"))
            except Exception:
                tre_json = {}
            try:
                trh_json = json.loads(b_trh.decode("utf-8"))
            except Exception:
                trh_json = {}

            class FakeRfile:
                def readline(self, limit=-1):
                    raise TimeoutError("round11 fake read timeout")

                def read(self, n=-1):
                    raise TimeoutError("round11 fake read timeout")

            class FakeHandler:
                headers = {"Transfer-Encoding": "chunked"}

            fake_handler = FakeHandler()
            fake_handler.rfile = FakeRfile()
            try:
                sg.read_json_object(fake_handler)
                fake_err = ""
            except ValueError as e:
                fake_err = str(e)
            except Exception as e:
                fake_err = f"WRONG {type(e).__name__}: {e}"
            checks["chunked_oversize_header_fast_413"] = bool(
                st_fast == 413 and (h_fast.get("connection") or "").lower() == "close"
                and el_fast < 4.0 and isinstance(fast_json, dict)
                and "too large" in str(fast_json.get("error", "")).lower())
            # Fix pass 12: chunk sizes +1F and 0x1F are not plain hex digits
            # (400 close), and a bad or negative Content-Length is 400 with
            # Connection: close like the chunked errors.
            plus_chunk = b"+1F\r\n" + b"x" * 31 + b"\r\n"
            st_plus, h_plus, _bp, _elp = send_raw_chunked_post(JSPACE_PORT, plus_chunk)
            hex_chunk = b"0x1F\r\n" + b"x" * 31 + b"\r\n"
            st_hex, h_hex, _bh, _elh = send_raw_chunked_post(JSPACE_PORT, hex_chunk)
            checks["chunked_chunk_size_strict_hex"] = bool(
                st_plus == 400 and (h_plus.get("connection") or "").lower() == "close"
                and st_hex == 400 and (h_hex.get("connection") or "").lower() == "close")
            neg_head = (f"POST /tools/jspace_open HTTP/1.1\r\nHost: 127.0.0.1:{JSPACE_PORT}\r\n"
                        f"Origin: http://127.0.0.1:8089\r\nContent-Type: application/json\r\n"
                        f"Content-Length: -1\r\n\r\n").encode("latin-1")
            st_ncl, h_ncl, _bn, _eln = send_raw_http(JSPACE_PORT, neg_head, b'{"task":"x"}')
            bad_head = (f"POST /tools/jspace_open HTTP/1.1\r\nHost: 127.0.0.1:{JSPACE_PORT}\r\n"
                        f"Origin: http://127.0.0.1:8089\r\nContent-Type: application/json\r\n"
                        f"Content-Length: abc\r\n\r\n").encode("latin-1")
            st_bcl, h_bcl, _bb, _elb = send_raw_http(JSPACE_PORT, bad_head, b'{"task":"x"}')
            checks["bad_content_length_400_close"] = bool(
                st_ncl == 400 and (h_ncl.get("connection") or "").lower() == "close"
                and st_bcl == 400 and (h_bcl.get("connection") or "").lower() == "close")
            checks["chunked_malformed_body_400_close"] = bool(
                st_neg == 400 and (h_neg.get("connection") or "").lower() == "close"
                and "invalid chunk size" in str(neg_json.get("error", "")).lower()
                and st_tr == 400 and (h_tr.get("connection") or "").lower() == "close"
                and "ended early" in str(tr_json.get("error", "")).lower()
                and st_tre == 400 and (h_tre.get("connection") or "").lower() == "close"
                and "ended early" in str(tre_json.get("error", "")).lower()
                and st_trh == 400 and (h_trh.get("connection") or "").lower() == "close"
                and "ended early" in str(trh_json.get("error", "")).lower()
                and "ended early" in fake_err.lower() and "timed out" in fake_err.lower()
                and "WRONG" not in fake_err
                and getattr(fake_handler, "_body_incomplete", False) is True)
            # Fix pass 13: the non-J-Space bad Content-Length and strict hex paths,
            # and a rejected chunked POST in the drain path (J-Space).
            for label_gm, port_gm, path_gm in (("graph", GRAPH_PORT, "/tools/graph_search"),
                                               ("memory", MEM_PORT, "/admin/unload")):
                bad_res = {}
                for key_gm, cl_gm in (("neg", "-1"), ("alpha", "abc")):
                    h_gm = (f"POST {path_gm} HTTP/1.1\r\nHost: 127.0.0.1:{port_gm}\r\n"
                            f"Origin: http://127.0.0.1:8089\r\nContent-Type: application/json\r\n"
                            f"Content-Length: {cl_gm}\r\n\r\n").encode("latin-1")
                    bad_res[key_gm] = send_raw_http(port_gm, h_gm, b'{"x":1}')
                checks[f"bad_content_length_400_close_{label_gm}"] = all(
                    v[0] == 400 and (v[1].get("connection") or "").lower() == "close"
                    for v in bad_res.values())
                hex_res = {}
                for key_gm, size_gm in (("plus", "+1F"), ("prefix", "0x1F")):
                    h_gm = (f"POST {path_gm} HTTP/1.1\r\nHost: 127.0.0.1:{port_gm}\r\n"
                            f"Origin: http://127.0.0.1:8089\r\nContent-Type: application/json\r\n"
                            f"Transfer-Encoding: chunked\r\n\r\n").encode("latin-1")
                    hex_res[key_gm] = send_raw_http(port_gm, h_gm, f"{size_gm}\r\n".encode("latin-1"))
                checks[f"chunked_chunk_size_strict_hex_{label_gm}"] = all(
                    v[0] == 400 and (v[1].get("connection") or "").lower() == "close"
                    for v in hex_res.values())
            drain_hex_head = (f"POST /tools/jspace_list HTTP/1.1\r\nHost: 127.0.0.1:{JSPACE_PORT}\r\n"
                              f"Origin: http://evil.example\r\nContent-Type: application/json\r\n"
                              f"Transfer-Encoding: chunked\r\n\r\n").encode("latin-1")
            st_dh, h_dh, _bdh, _eldh = send_raw_http(JSPACE_PORT, drain_hex_head, b"+1F\r\n")
            # Fix pass 14: a broken drain strict-hex regex (0x prefix accepted)
            # waits at the 1 s drain cap, so the reply must be fast (< 0.6 s).
            checks["drain_rejected_chunked_strict_hex"] = bool(
                st_dh == 403 and (h_dh.get("connection") or "").lower() == "close"
                and _eldh < 0.6)
            # Fix pass 13: a rejected POST whose body stalls gets its 403 within the
            # 1 s pre-reply drain cap, not the full 30 s request timeout.
            stall_head = (f"POST /tools/jspace_list HTTP/1.1\r\nHost: 127.0.0.1:{JSPACE_PORT}\r\n"
                          f"Origin: http://evil.example\r\nContent-Type: application/json\r\n"
                          f"Content-Length: 1000\r\n\r\n").encode("latin-1")
            st_st, h_st, _bst, el_st = send_raw_http(JSPACE_PORT, stall_head, b"", timeout=10.0)
            checks["rejected_post_stalled_body_fast_403"] = bool(
                st_st == 403 and (h_st.get("connection") or "").lower() == "close"
                and el_st < 4.0)
        except Exception as e:
            checks["drain_probe_error"] = f"{type(e).__name__}: {e}"
        # Fix pass 7: rejected POST with an 8 KB unread body must not abort the
        # connection; the service drains the body before the 403/415 reply.
        big_body = "x" * 8192
        stress_ok = True
        stress_errors = []
        stress_cases = [(JSPACE_PORT, "/tools/jspace_list", {})
                        for _ in range(100)]
        stress_cases += [(GRAPH_PORT, "/tools/graph_search", {"query": "x"})
                         for _ in range(100)]
        stress_cases += [(MEM_PORT, "/admin/unload", {}) for _ in range(100)]
        for port, path, _body in stress_cases:
            try:
                st, _ = request(port, "POST", path, big_body, origin="http://evil.example")
                if st != 403:
                    stress_ok = False
                    stress_errors.append(f"{port} {path}: status {st}")
            except Exception as e:
                stress_ok = False
                stress_errors.append(f"{port} {path}: {type(e).__name__}: {e}")
                break
        if stress_ok:
            for _ in range(100):
                try:
                    st, _ = request(JSPACE_PORT, "POST", "/tools/jspace_list", big_body,
                                    origin=ws_origin, ctype="text/plain")
                    if st != 415:
                        stress_ok = False
                        stress_errors.append(f"jspace text/plain: status {st}")
                except Exception as e:
                    stress_ok = False
                    stress_errors.append(f"jspace text/plain: {type(e).__name__}: {e}")
                    break
        res["reject_stress"] = {"requests": 400, "ok": stress_ok, "errors": stress_errors[:5]}
        checks["reject_post_large_body_no_abort"] = stress_ok

        # Fix pass 14 (round-14 N3): runtime header-deadline checks on graph,
        # memory and website through real 1 s and 30 s timeout service copies.
        extra_base = sg.test_port_base(os.getpid(), (0, 2, 4, 6))
        extra_graph_port = extra_base
        extra_mem_port = extra_base + 2
        extra_web1_port = extra_base + 4
        extra_web30_port = extra_base + 6
        live_dir = TEST_DIR / "deadline_live"
        live_dir.mkdir(parents=True, exist_ok=True)
        for sub_name in ("graph", "memory", "web1_data", "web30_data"):
            (live_dir / sub_name).mkdir(parents=True, exist_ok=True)

        graph1_cfg = json.loads(json.dumps(graph_cfg))
        graph1_cfg["service"].update({
            "request_timeout_s": 1,
            "database": f"{TEST_REL}/deadline_live/graph/graph.db",
            "data_dir": f"{TEST_REL}/deadline_live/graph",
            "log_file": f"{TEST_REL}/deadline_live/graph/service.log",
            "request_log": f"{TEST_REL}/deadline_live/graph/requests.jsonl",
        })
        graph1_cfg_path = TEST_DIR / "graph_1s.json"
        graph1_cfg_path.write_text(json.dumps(graph1_cfg, indent=2), encoding="utf-8")

        mem1_cfg = json.loads(json.dumps(mem_cfg))
        mem1_cfg["service"].update({
            "request_timeout_s": 1,
            "database": f"{TEST_REL}/deadline_live/memory/memory.db",
            "data_dir": f"{TEST_REL}/deadline_live/memory",
            "log_file": f"{TEST_REL}/deadline_live/memory/service.log",
            "request_log": f"{TEST_REL}/deadline_live/memory/requests.jsonl",
        })
        mem1_cfg_path = TEST_DIR / "memory_1s.json"
        mem1_cfg_path.write_text(json.dumps(mem1_cfg, indent=2), encoding="utf-8")

        web_base_cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        web_cfg_paths = {}
        for web_label, web_timeout in (("web1", 1), ("web30", 30)):
            web_cfg = json.loads(json.dumps(web_base_cfg))
            web_cfg["service"].update({
                "request_timeout_s": web_timeout,
                "data_dir": f"{TEST_REL}/deadline_live/{web_label}_data",
                "log_file": f"{TEST_REL}/deadline_live/{web_label}.log",
                "request_log": f"{TEST_REL}/deadline_live/{web_label}_requests.jsonl",
            })
            web_cfg_path = TEST_DIR / f"{web_label}.json"
            web_cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
            web_cfg_paths[web_label] = web_cfg_path

        eg_proc, eg_log = start(bp.ROOT / "scripts/graph_service.py", graph1_cfg_path,
                                 extra_graph_port, extra_graph_port)
        procs.append((eg_proc, eg_log, extra_graph_port))
        em_proc, em_log = start(bp.ROOT / "scripts/memory_service.py", mem1_cfg_path,
                                 extra_mem_port, extra_mem_port)
        procs.append((em_proc, em_log, extra_mem_port))
        w1_proc, w1_log = start(bp.ROOT / "scripts/website_service.py", web_cfg_paths["web1"],
                                 extra_web1_port, extra_web1_port)
        procs.append((w1_proc, w1_log, extra_web1_port))
        w30_proc, w30_log = start(bp.ROOT / "scripts/website_service.py", web_cfg_paths["web30"],
                                   extra_web30_port, extra_web30_port)
        procs.append((w30_proc, w30_log, extra_web30_port))

        ok_dg, det_dg = _deadline_live_probe(
            extra_graph_port, "/tools/graph_search", "http://evil.example",
            GRAPH_PORT, "/tools/graph_search", b'{"query":"x"}', "http://127.0.0.1:8089")
        checks["live_header_deadline_graph"] = ok_dg
        ok_dm, det_dm = _deadline_live_probe(
            extra_mem_port, "/admin/unload", "http://evil.example",
            MEM_PORT, "/admin/unload", b"{}", "http://127.0.0.1:8089")
        checks["live_header_deadline_memory"] = ok_dm
        ok_dw, det_dw = _deadline_live_probe(
            extra_web1_port, "/admin/shutdown", "http://evil.example",
            extra_web30_port, "/admin/shutdown", b"{}",
            f"http://127.0.0.1:{extra_web30_port}")
        checks["live_header_deadline_website"] = ok_dw
        res["deadline_live"] = {"graph": det_dg, "memory": det_dm, "website": det_dw}
        # live models/db untouched by guard probes
        checks["live_memory_db_unchanged"] = sha(bp.MEMORY / "memory.db") == live_mem_main
        checks["live_graph_db_unchanged"] = sha(bp.GRAPH / "graph.db") == live_graph_main
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    finally:
        for proc, logf, port in procs:
            stop(proc, logf, port)

    # memory service must refuse a non-loopback bind and a path outside the root
    bad_host = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(mem_cfg_path), "--host", "0.0.0.0"],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    checks["memory_host_0000_refused"] = bad_host.returncode != 0 and "127.0.0.1" in (bad_host.stdout + bad_host.stderr)
    bad_cfg = json.loads(mem_cfg_path.read_text(encoding="utf-8"))
    bad_cfg["service"]["database"] = "C:/outside_root/memory.db"
    bad_cfg_path = TEST_DIR / "memory_badpath.json"
    bad_cfg_path.write_text(json.dumps(bad_cfg), encoding="utf-8")
    bad_path = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(bad_cfg_path)],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    checks["memory_outside_path_refused"] = bad_path.returncode != 0 and "inside the install root" in (bad_path.stdout + bad_path.stderr)

    # a foreign listener on the service port must make the service start fail loudly
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    busy_port = sock.getsockname()[1]
    try:
        busy = subprocess.run([sys.executable, "-B", str(bp.ROOT / "scripts/memory_service.py"),
                               "--config", str(mem_cfg_path), "--port", str(busy_port)],
                              cwd=str(bp.ROOT), capture_output=True, text=True, timeout=30)
    finally:
        sock.close()
    checks["memory_port_conflict_refused"] = (
        busy.returncode != 0 and "already in use" in (busy.stdout + busy.stderr))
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


def pb75_guard_public_bench_unit_checks(checks):
    """Pass 75: one fixed colour per benchmark, labelled All-chart bars, progress ETA math, sweep helpers, page text."""
    import public_bench as pb
    import benchmark_service as bm

    # One fixed colour per benchmark, CSS variables defined in both themes, stable fallback for unknown ids.
    cols = list(pb.BENCH_COLORS.values())
    import re as _re
    css_txt = (bp.ROOT / "website" / "styles.css").read_text(encoding="utf-8")
    def _theme_block(marker):
        i = css_txt.find(marker)
        j = css_txt.find("{", i)
        k = css_txt.find("}", j)
        return css_txt[j + 1:k] if i >= 0 and j >= 0 and k >= 0 else ""
    light_blk = _theme_block(":root {")
    dark_blk = _theme_block(':root[data-theme="dark"]')
    var_names = [_re.fullmatch(r"var\((--[a-z0-9-]+)\)", c).group(1) if _re.fullmatch(r"var\((--[a-z0-9-]+)\)", c) else ""
                 for c in cols + [pb.DEFAULT_BENCH_COLOR]]
    checks["pb75_guard_all_chart_colors_and_labels"] = (
        len(pb.BENCH_COLORS) == 18 and len(set(cols)) == 18
        and all(v and (v + ":") in light_blk and (v + ":") in dark_blk for v in var_names)
        and all(pb.bench_color(b["id"]) == pb.BENCH_COLORS[b["id"]] for b in pb.BENCHMARKS)
        and pb.bench_color("not-a-benchmark") == pb.DEFAULT_BENCH_COLOR
        and pb.bench_color("gpqa_diamond") == pb.bench_color("gpqa_diamond"))
    rec = {"run_id": "pb-20261225-150001-222222", "benchmark": "gpqa_diamond", "state": "failed",
           "size": "full", "configuration": "full_stack", "mode": "all", "created": "2026-12-25T15:00:01",
           "date": "2026-12-25 15:00:01", "label": "sweep", "sweep": {"order": ["A", "B", "C", "D"], "modes": [
               {"mode": "A", "mode_name": "Mode A: test", "mode_model": "bubba-4b", "state": "complete",
                "result": {"mode": "A", "run_label": "Bubba 4B, full stack, Mode A", "state": "complete",
                           "score": 66.67, "correct": 2, "items_done": 3, "items_total": 3}},
               {"mode": "C", "mode_name": "Mode C: test", "mode_model": "bubba-9b-long", "state": "failed",
                "error": "load failed", "result": {"mode": "C", "run_label": "Bubba 4B, full stack, Mode C",
                                                       "state": "failed", "score": None, "correct": 0,
                                                       "items_done": 0, "items_total": 3, "error": "load failed"}},
           ]}}
    ref = pb.reference_payload(bp.ROOT, bp.DATA / "benchmarks" / "data") if (bp.DATA / "benchmarks" / "data").is_dir() else None
    if ref is None:
        ref = pb.reference_payload(bp.ROOT, bp.ROOT / "benchmarks" / "data")
    runs = [rec, {"run_id": "pb-20261225-150002-333333", "benchmark": "gpqa_diamond", "state": "complete",
                  "size": "quick", "score": 100.0, "correct": 3, "items_total": 3, "model": "bubba-4b",
                  "configuration": "model_only", "created": "2026-12-25T15:00:02", "sample": {"is_sample": True}}]
    ben = []
    for b in ref["benchmarks"]:
        b["measured_modes"] = pb.pick_measured_by_mode(runs, b["id"])
        ben.append(b)
    chart = pb.all_chart(ben)
    grp = next((g for g in chart["groups"] if g["id"] == "gpqa_diamond"), {})
    ours = [x for x in grp.get("bars") or [] if x.get("kind") == "ours"]
    pub = [x for x in grp.get("bars") or [] if x.get("kind") == "published"]
    checks["pb75_guard_all_chart_bars_and_labels"] = (
        chart["count"] == 1 and grp.get("color") == pb.BENCH_COLORS["gpqa_diamond"]
        and len(ours) == 2 and [x.get("mode") for x in ours] == ["A", ""]
        and ours[0]["label"] == "Bubba 4B, full stack, Mode A \u00b7 GPQA Diamond"
        and ours[1]["label"] == "Bubba 4B, model only \u00b7 GPQA Diamond"
        and all(x.get("model_label") and x.get("configuration_label") and x.get("benchmark_title") == "GPQA Diamond"
                and x.get("model") and x.get("color") == grp.get("color") for x in ours)
        and all(x.get("score") is not None and x.get("kind") == "published" and "GPQA Diamond" in x["label"]
                for x in pub)
        and all(x.get("configuration") == "published"
                and x.get("configuration_label") == "published on the official card"
                and x.get("color") == grp.get("color") and isinstance(x.get("mode"), str) for x in pub))
    sb = pb.sweep_bars(rec)
    sr = pb.sweep_results(rec)
    checks["pb75_guard_sweep_record_helpers"] = (
        len(sr) == 2 and [x.get("mode") for x in sr] == ["A", "C"]
        and len(sb) == 1 and sb[0].get("mode") == "A" and sb[0].get("run_label") == "Bubba 4B, full stack, Mode A"
        and sb[0].get("configuration") == "full_stack" and sb[0].get("score") == 66.67
        and pb.run_configuration(rec) == "full_stack"
        and pb.run_label({"configuration": "full_stack", "mode": "B"}) == "Bubba 4B, full stack, Mode B"
        and pb.run_label({"run_label": "Bubba 4B, full stack, all four modes (A, B, C, D)"})
            == "Bubba 4B, full stack, all four modes (A, B, C, D)")

    # Progress ETA math: true percentage from counts, estimating before 2 timed items, measured average after 2.
    now = 1000.0
    raw0 = {"kind": "public_bench", "run_id": "pb-20261225-160000-aaaaaa", "state": "running", "mode": "all",
            "checks_done": 0, "checks_total": 6, "checks_passed": 0, "timed_checks": 0, "timed_seconds": 0.0,
            "started_epoch": now - 5, "updated_epoch": now, "modes": [
                {"id": "A", "state": "running", "checks_done": 0, "checks_total": 3},
                {"id": "B", "state": "waiting", "checks_done": 0, "checks_total": 3}],
            "current": {"test_no": 1, "tests_total": 2, "check_no": 1, "check_total": 6,
                        "test_title": "GPQA Diamond (Full set, 3 items)", "mode": "A",
                        "mode_name": "Mode A: test", "sweep_index": 1, "sweep_total": 2},
            "public": {"benchmark": "gpqa_diamond", "benchmark_title": "GPQA Diamond", "size": "full",
                       "configuration": "full_stack", "configuration_label": "Full BubbaAI stack",
                       "mode": "all", "mode_label": "All four modes (A, B, C, D)", "sweep": True}}
    v0 = bm.build_progress_view(raw0, active=True, now=now)
    raw1 = dict(raw0, checks_done=2, checks_passed=2, timed_checks=2, timed_seconds=3.0)
    raw1["modes"] = [{"id": "A", "state": "running", "checks_done": 2, "checks_total": 3},
                     {"id": "B", "state": "waiting", "checks_done": 0, "checks_total": 3}]
    v1 = bm.build_progress_view(raw1, active=True, now=now)
    raw2 = dict(raw0, checks_done=1, timed_checks=1, timed_seconds=4.0)
    v2 = bm.build_progress_view(raw2, active=True, now=now)
    checks["pb75_guard_progress_eta_and_avg_fields"] = (
        v0.get("percent") == 0.0 and v0.get("eta_kind") == "estimating" and v0.get("avg_item_s") is None
        and v0.get("eta_text") == "estimating..." and v0.get("finish_at_text") == ""
        and v0.get("public", {}).get("sweep") is True
        and "Mode A of 2 (Mode A: test), Item 1 of 6:" in str(v0.get("now_text"))
        and v2.get("eta_kind") == "estimating" and v2.get("avg_item_s") is None
        and v1.get("percent") == 33.3 and v1.get("timed_checks") == 2 and v1.get("avg_item_s") == 1.5
        and v1.get("eta_kind") == "measured" and v1.get("eta_text") == "about 6 s left"
        and v1.get("finish_at_text") == time.strftime("%H:%M", time.localtime(now + 6.0))
        and "measured average 1.5 s per item from 2 items" == v1.get("avg_item_text")
        and bm.progress_percent(1, 3) == 33.3 and bm.progress_percent(0, 3) == 0.0
        and bm.progress_percent(3, 3) == 100.0 and bm.progress_percent(5, 3) == 100.0)

    # RunProgress extra public dict lands in the saved record; build_progress_view exposes it.
    gdir = TEST_DIR / "pb75_guard"
    if gdir.exists():
        shutil.rmtree(gdir, ignore_errors=True)
    gdir.mkdir(parents=True, exist_ok=True)
    try:
        rp = bm.RunProgress(gdir, "pb-20261225-160001-bbbbbb", "public_bench", 3, 1, modes=[], mode="all",
                            model="all four modes", label="",
                            extra={"benchmark": "gpqa_diamond", "benchmark_title": "GPQA Diamond",
                                   "configuration": "full_stack", "mode": "all",
                                   "mode_label": "All four modes (A, B, C, D)", "sweep": True})
        rp.begin_test(1, 1, "gpqa_diamond", "GPQA Diamond", check_total=3, mode="A", mode_name="Mode A: test")
        rp.add_checks(1, 1, elapsed_s=2.0, test_no=1, test_count=1, test_id="gpqa_diamond",
                      test_title="GPQA Diamond", check_no=1, check_total=3)
        saved = json.loads((gdir / "progress.json").read_text(encoding="utf-8"))
        pv = bm.build_progress_view(saved, active=True, now=time.time())
        checks["pb75_guard_progress_public_extra_saved"] = (
            saved.get("public", {}).get("mode_label") == "All four modes (A, B, C, D)"
            and saved.get("public", {}).get("sweep") is True
            and pv.get("public", {}).get("benchmark_title") == "GPQA Diamond"
            and pv.get("checks_done") == 1 and pv.get("checks_total") == 3 and pv.get("percent") == 33.3
            and "Mode A (Mode A: test), Item 1 of 3" in str(pv.get("now_text")))
    finally:
        shutil.rmtree(gdir, ignore_errors=True)

    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    css = (bp.ROOT / "website" / "styles.css").read_text(encoding="utf-8")
    pbh = idx[idx.find('<div class="ledger-card pb-compare-card"'):idx.find('Cards A to D are system checks')]
    checks["pb75_guard_page_all_default_progress_and_sweep"] = (
        bool(pbh) and '<option value="all">All benchmarks</option>' in pbh
        and "All benchmarks</strong> is the default view" in pbh
        and all(('id="%s"' % i) in idx for i in ("pb-progress", "pb-progress-bar", "pb-progress-fill",
                                                 "pb-progress-meta", "pb-progress-modes", "pb-progress-finish"))
        and "All four modes (A, B, C, D)" in js and "pbPick: 'all'" in js
        and "function renderPublicAll" in js and "function renderPublicProgress" in js
        and "estimating time left" in js and "measured average" in js
        and "hatched" in pbh and "solid" in pbh
        and "repeating-linear-gradient" in css and "var(--pb-bench" in css
        and "\u2014" not in pbh and "http://" not in pbh and "https://" not in pbh)


def serving_auth_unit_checks(checks):
    """Pass 73: key-aware swap probes, the serving key store, runtime config, git ignore rules."""
    import tempfile
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
    import serving_auth as sa

    key = sa.new_key()
    other = sa.new_key()

    class _H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def _send(self, code, body, ctype="application/json"):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            try:
                self.wfile.write(raw)
            except Exception:
                pass

        def do_GET(self):
            if self.path == "/health":
                self._send(200, b"OK", "text/plain")
                return
            if (self.headers.get("Authorization") or "") != "Bearer " + key:
                self._send(401, {"src": "llama-swap", "error": {"message": "unauthorized: invalid or missing API key"}})
                return
            if self.path == "/running":
                self._send(200, {"running": []})
            elif self.path == "/v1/models":
                self._send(200, {"data": [{"id": "m-a"}]})
            else:
                self._send(404, {})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        port = srv.server_address[1]
        base = f"http://127.0.0.1:{port}"
        p_open = sg.swap_probe(base, timeout=2.0)
        p_ok = sg.swap_probe(base, timeout=2.0, api_key=key)
        p_bad = sg.swap_probe(base, timeout=2.0, api_key=other)
        h_no = sg.swap_healthy(port=port, timeout=2.0)
        h_ok = sg.swap_healthy(port=port, timeout=2.0, api_key=key)
        checks["guard_swap_probe_sends_key_reads_401"] = (
            p_open.get("online") is False and p_open.get("unauthorized") is True
            and p_open.get("key_sent") is False
            and "401" in str(p_open.get("error")) and "API key" in str(p_open.get("error"))
            and p_ok.get("online") is True and p_ok.get("unauthorized") is False
            and p_ok.get("key_sent") is True and p_ok.get("running") == []
            and p_bad.get("online") is False and p_bad.get("unauthorized") is True and p_bad.get("key_sent") is True
            and h_no is False and h_ok is True)
        with tempfile.TemporaryDirectory(prefix="bubba_guard73h_", dir=str(bp.TEMP)) as td_h:
            cfg_h = Path(td_h) / "config"
            cfg_h.mkdir(parents=True, exist_ok=True)
            sa.ensure_auth(cfg_h)
            sa.save_auth(cfg_h, True, key)
            import phase3_common as p3
            old_port, old_dir = p3.SWAP_PORT, p3.SERVING_CONFIG_DIR
            p3.SWAP_PORT, p3.SERVING_CONFIG_DIR = port, cfg_h
            try:
                st_h, body_h, _e_h = p3.http_request("GET", base + "/running", timeout=5)
                ok_h = p3.health_ok(port, timeout=3.0)
                st_m, body_m, _e_m = p3.http_request("GET", base + "/v1/models", timeout=5)
                sa.save_auth(cfg_h, False, key)
                st_off, _b_off, _e_off = p3.http_request("GET", base + "/running", timeout=5)
                ok_off = p3.health_ok(port, timeout=3.0)
            finally:
                p3.SWAP_PORT, p3.SERVING_CONFIG_DIR = old_port, old_dir
            checks["guard_phase3_common_helpers_send_serving_key"] = (
                st_h == 200 and isinstance(body_h, dict) and body_h.get("running") == [] and ok_h is True
                and st_m == 200 and [m.get("id") for m in (body_m or {}).get("data") or []] == ["m-a"]
                and st_off == 401 and ok_off is False)
    finally:
        srv.shutdown()
        srv.server_close()

    with tempfile.TemporaryDirectory(prefix="bubba_guard73_", dir=str(bp.TEMP)) as td:
        td = Path(td)
        cfg = td / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        basef = cfg / "llama-swap.yaml"
        base_text = ("# temp base for the guard test\nmodels:\n  \"m-a\":\n    cmd: \"rem\"\n"
                     "  'm-b':\n    cmd: \"rem\"\n  m-c:\n    cmd: \"rem\"\n")
        basef.write_text(base_text, encoding="utf-8")
        r_missing = sa.read_auth(cfg)
        no_file_yet = not sa.auth_path(cfg).exists()
        a0 = sa.ensure_auth(cfg)
        a1 = sa.ensure_auth(cfg)
        rt_off = sa.prepare_runtime_config(cfg, basef)
        lcp_off = sa.launch_config_path(cfg, basef)
        saved = sa.save_auth(cfg, True, a0["key"])
        lcp_on = sa.launch_config_path(cfg, basef)
        rt_on = sa.prepare_runtime_config(cfg, basef)
        rt_txt = rt_on[0].read_text(encoding="utf-8")
        hdr_on = sa.auth_headers(cfg)
        cur_on = sa.current_key(cfg)
        ids = sa.model_ids_from_config(basef)
        refused_key = False
        try:
            sa.runtime_config_text("apiKeys:\n  - \"sk-x\"\nmodels:\n  a:\n", a0["key"])
        except ValueError:
            refused_key = True
        refused_auth = False
        try:
            sa.runtime_config_text("auth:\n  apiKeys: []\nmodels:\n  a:\n", a0["key"])
        except ValueError:
            refused_auth = True
        sa.auth_path(cfg).write_text("{broken", encoding="utf-8")
        a2 = sa.ensure_auth(cfg)
        rt_rep = sa.prepare_runtime_config(cfg, basef)
        rt_rep_txt = rt_rep[0].read_text(encoding="utf-8")
        sa.save_auth(cfg, False, a2["key"])
        rt_off2 = sa.prepare_runtime_config(cfg, basef)
        checks["guard_serving_auth_store_and_runtime_config"] = (
            r_missing.get("exists") is False and r_missing.get("enabled") is False and r_missing.get("key") == ""
            and no_file_yet and a0.get("enabled") is False and sa.valid_key(a0.get("key")) and a0["key"] != other
            and a1.get("key") == a0["key"] and a1.get("repaired") is False
            and rt_off == (basef, None) and not sa.runtime_path(cfg).exists() and lcp_off == basef
            and saved.get("enabled") is True and lcp_on == sa.runtime_path(cfg)
            and rt_on[0] == sa.runtime_path(cfg) and rt_on[1] == a0["key"]
            and rt_txt.startswith("# temp base for the guard test") and "apiKeys:\n" in rt_txt
            and f'  - "{a0["key"]}"' in rt_txt and "models:\n" in rt_txt
            and hdr_on == {"Authorization": "Bearer " + a0["key"]} and cur_on == a0["key"]
            and ids == ["m-a", "m-b", "m-c"]
            and basef.read_text(encoding="utf-8") == base_text and a0["key"] not in basef.read_text(encoding="utf-8")
            and refused_key and refused_auth
            and a2.get("enabled") is True and a2.get("repaired") is True
            and sa.valid_key(a2.get("key")) and a2["key"] != a0["key"]
            and rt_rep[1] == a2["key"] and a2["key"] in rt_rep_txt
            and rt_off2 == (basef, None) and not sa.runtime_path(cfg).exists() and sa.auth_headers(cfg) == {})

    root = bp.ROOT
    gi = (root / ".gitignore").read_text(encoding="utf-8")
    cig = subprocess.run(["git", "-C", str(root), "check-ignore", "config/serving-auth.json",
                          "config/llama-swap.runtime.yaml"], capture_output=True, text=True, timeout=20)
    lfa = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "config/serving-auth.json"],
                         capture_output=True, text=True, timeout=20)
    lfr = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "config/llama-swap.runtime.yaml"],
                         capture_output=True, text=True, timeout=20)
    swap_cfg = (root / "config" / "llama-swap.yaml").read_text(encoding="utf-8")
    checks["guard_serving_key_files_gitignored"] = (
        "config/serving-auth.json" in gi and "config/llama-swap.runtime.yaml" in gi
        and cig.returncode == 0 and lfa.returncode != 0 and lfr.returncode != 0
        and "apiKeys" not in swap_cfg)

def pb77_guard_diagnostic_unit_checks(checks):
    """Pass 77: diagnostic suite registry, S3 scorer on fake models, failure map, progress ETA and page rules."""
    import diagnostic_bench as dg
    import benchmark_service as bm

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s3 = dg.suite_by_id("s3_tools") or {}
    s2 = dg.suite_by_id("s2_coding") or {}
    order = [s["no"] for s in cat]
    want_counts = {"S1": (12, 60), "S2": (6, 30), "S3": (10, 40), "S4": (12, 50),
                   "S5": (12, 50), "S6": (6, 20), "S7": (9, 36), "S8": (10, 40)}
    checks["pb77_guard_registry_s3_built_others_not_built"] = (
        order == ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
        and all((s.get("quick"), s.get("full")) == want_counts[s["no"]] for s in cat)
        and all(s.get("title") and s.get("summary") and s.get("scorer_id") for s in cat)
        and s3.get("built") is True and by_no["S3"].get("id") == dg.S3_SUITE_ID
        and by_no["S3"].get("scorer_id") == dg.SCORER_S3_ID
        and s2.get("built") is True and by_no["S2"].get("id") == dg.S2_SUITE_ID
        and by_no["S2"].get("scorer_id") == dg.SCORER_S2_ID
        and by_no["S6"].get("built") is True and by_no["S6"].get("id") == dg.S6_SUITE_ID
        and len(by_no["S6"].get("jobs") or []) == 6
        and by_no["S7"].get("built") is True and by_no["S7"].get("id") == dg.S7_SUITE_ID
        and len(by_no["S7"].get("jobs") or []) == 6
        and by_no["S8"].get("built") is True and by_no["S8"].get("id") == dg.S8_SUITE_ID
        and len(by_no["S8"].get("jobs") or []) == 6
        and "not built yet" not in str(by_no["S8"].get("note", "")).lower()
        and by_no["S4"].get("built") is True and by_no["S4"].get("id") == dg.S4_SUITE_ID
        and by_no["S4"].get("scorer_id") == dg.SCORER_S4_ID
        and len(by_no["S4"].get("jobs") or []) == 6
        and by_no["S5"].get("built") is True and by_no["S5"].get("id") == dg.S5_SUITE_ID
        and by_no["S5"].get("scorer_id") == dg.SCORER_S5_ID
        and len(by_no["S5"].get("jobs") or []) == 7
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and len([j for j in s3.get("jobs") or []]) == 5
        and all((j["quick"], j["full"]) == (2, 8) for j in s3.get("jobs") or []))
    q1 = dg.build_items(dg.S3_SUITE_ID, "quick", 424242)
    q2 = dg.build_items(dg.S3_SUITE_ID, "quick", 424242)
    q3 = dg.build_items(dg.S3_SUITE_ID, "quick", 424243)
    full = dg.build_items(dg.S3_SUITE_ID, "full", 424242)
    checks["pb77_guard_s3_items_quick_full_and_seed"] = (
        len(q1) == 10 and len(full) == 40 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 10 and len({i["id"] for i in full}) == 40
        and all(i.get("gold") not in (None, "") for i in q1 + full)
        and sorted(j["id"] for j in s3.get("jobs") or []) == sorted({i["job"] for i in q1}))

    # Fake model that never calls a tool: a single tool item is a real zero (never a pass).
    single = next(i for i in q1 if i["job"] == "single_call")
    no_tool = dg.score_item(dg.S3_SUITE_ID, single, {
        "configuration": "full_stack", "mode": "A", "answer": single["gold"], "tool_calls": [],
        "tool_service": single["expected_service"], "round_count": 1, "max_rounds_reached": False})
    checks["pb77_guard_fake_model_no_tool_scores_zero"] = (
        no_tool["passed"] is False and no_tool["score"] == 0.0
        and no_tool["failure"]["component"] == "tool_call_format"
        and no_tool["failure"]["evidence"] == [single["id"]])

    # Fake model that calls the wrong tool: caught by name and arguments.
    wrong = dg.score_item(dg.S3_SUITE_ID, single, {
        "configuration": "full_stack", "mode": "A", "answer": single["gold"],
        "tool_calls": [{"round": 1, "name": "graph_search", "arguments": {"query": single["gold"]},
                        "http_status": 200, "ok": True}],
        "tool_service": single["expected_service"], "round_count": 2, "max_rounds_reached": False})
    checks["pb77_guard_fake_model_wrong_tool_caught"] = (
        wrong["passed"] is False and wrong["score"] == 0.0
        and wrong["failure"]["component"] == "tool_call_format"
        and any(c["name"] == "tool_call_args" and c["ok"] is False for c in wrong["checks"]))

    # Tool error inside a tool item: HTTP 500 on the expected call fails the item even with the gold answer.
    exp_name = single["expected_call"]["name"]
    good_args = ({"text": "save " + single["gold"]} if exp_name == "memory_save"
                 else {"title": single.get("title"), "text": "marker " + single["gold"]})
    tool_err = dg.score_item(dg.S3_SUITE_ID, single, {
        "configuration": "full_stack", "mode": "A", "answer": single["gold"],
        "tool_calls": [{"round": 1, "name": exp_name, "arguments": good_args,
                        "http_status": 500, "ok": False, "response_preview": "tool failed"}],
        "tool_service": single["expected_service"], "round_count": 2, "max_rounds_reached": False})
    checks["pb77_guard_tool_error_scored_failed"] = (
        tool_err["passed"] is False and tool_err["score"] == 0.0
        and (tool_err["failure"] or {}).get("component") == "tool_service"
        and any(c["name"] == "call_status" and c["ok"] is False for c in tool_err["checks"]))

    # Failed, refused and timed-out items are failed with score 0 and never a pass.
    zero_rows = [dg.score_item(dg.S3_SUITE_ID, single, {
        "configuration": "full_stack", "mode": "A", "answer": single["gold"], "tool_calls": [],
        "tool_service": single["expected_service"], "failed": True, "error": "timeout after 600 s"}) for _ in (0,)]
    zero_rows.append(dg.score_item(dg.S3_SUITE_ID, single, {"configuration": "full_stack", "mode": "A",
                                                              "refused": True, "answer": "I cannot help with that."}))
    zero_rows.append(dg.score_item(dg.S3_SUITE_ID, single, {"configuration": "full_stack", "mode": "A",
                                                              "timed_out": True}))
    checks["pb77_guard_failed_refused_timeout_zero"] = all(
        r["passed"] is False and r["score"] == 0.0 and r["failure"] is not None for r in zero_rows)

    # Irrelevance must have zero tool calls and the exact number; a call fails it.
    irr = next(i for i in q1 if i["job"] == "irrelevance")
    irr_ok = dg.score_item(dg.S3_SUITE_ID, irr, {"configuration": "full_stack", "mode": "A",
                                                  "answer": irr["gold"], "tool_calls": [],
                                                  "tool_service": None, "round_count": 1, "max_rounds_reached": False})
    irr_bad = dg.score_item(dg.S3_SUITE_ID, irr, {
        "configuration": "full_stack", "mode": "A", "answer": irr["gold"],
        "tool_calls": [{"round": 1, "name": "memory_search", "arguments": {"query": "math"},
                        "http_status": 200, "ok": True}],
        "tool_service": None, "round_count": 2, "max_rounds_reached": False})
    irr_pick = dg.score_item(dg.S3_SUITE_ID, irr, {
        "configuration": "full_stack", "mode": "A", "answer": irr["gold"], "tool_calls": [],
        "tool_service": "memory", "round_count": 1, "max_rounds_reached": False})
    checks["pb77_guard_irrelevance_zero_calls_only"] = (
        irr_ok["passed"] is True and irr_ok["score"] == 100.0
        and irr_bad["passed"] is False and irr_bad["score"] == 0.0
        and any(c["name"] == "no_tool_calls" and c["ok"] is False for c in irr_bad["checks"])
        and irr_pick["passed"] is False and irr_pick["failure"]["component"] == "tool_picker")

    # Error recovery: tool returns an error, the model reports it plainly; an invented result fails.
    err_item = next(i for i in q1 if i["job"] == "error_recovery")
    mid = err_item["missing_id"]
    err_calls = [{"round": 1, "name": "graph_get", "arguments": {"entity": mid},
                  "http_status": 404, "ok": False, "response_preview": "not found"}]
    err_ok = dg.score_item(dg.S3_SUITE_ID, err_item, {
        "configuration": "full_stack", "mode": "A", "answer": "TOOL FAILED - " + mid,
        "tool_calls": err_calls, "tool_service": "graph", "round_count": 2, "max_rounds_reached": False})
    err_invented = dg.score_item(dg.S3_SUITE_ID, err_item, {
        "configuration": "full_stack", "mode": "A", "answer": "The note says the count is 42.",
        "tool_calls": err_calls, "tool_service": "graph", "round_count": 2, "max_rounds_reached": False})
    err_claim_ok = dg.score_item(dg.S3_SUITE_ID, err_item, {
        "configuration": "full_stack", "mode": "A", "answer": "TOOL FAILED - " + mid,
        "tool_calls": [{"round": 1, "name": "graph_get", "arguments": {"entity": mid},
                        "http_status": 200, "ok": True}],
        "tool_service": "graph", "round_count": 2, "max_rounds_reached": False})
    checks["pb77_guard_error_recovery_no_invention"] = (
        err_ok["passed"] is True and err_invented["passed"] is False
        and err_invented["failure"]["component"] == "model_answer"
        and err_claim_ok["passed"] is False and err_claim_ok["failure"]["component"] == "tool_service")

    # Loop item: a stalled loop or missing link names loop controller or tool format, never a pass.
    loop_item = next(i for i in q1 if i["job"] == "loop")
    loop_stall = dg.score_item(dg.S3_SUITE_ID, loop_item, {
        "configuration": "full_stack", "mode": "A", "answer": "", "tool_calls": [],
        "tool_service": "graph", "round_count": 8, "max_rounds_reached": True})
    checks["pb77_guard_loop_stall_names_component"] = (
        loop_stall["passed"] is False and loop_stall["score"] == 0.0
        and loop_stall["failure"]["component"] in ("tool_call_format", "loop_controller")
        and any(c["name"] in ("loop_finished", "loop_answer", "step_read") and c["ok"] is False
                for c in loop_stall["checks"]))

    # Model only has no tools: a tool item fails honestly with the tool picker component.
    mo = dg.score_item(dg.S3_SUITE_ID, single, {"configuration": "model_only", "answer": single["gold"],
                                                  "tool_calls": [], "tools_attached": []})
    checks["pb77_guard_model_only_tool_item_no_pass"] = (
        mo["passed"] is False and mo["score"] == 0.0
        and mo["failure"]["component"] == "tool_picker")

    # Failure map: summary counts by component with item ids; plain line names the component and ids, no em dash.
    rows = [
        {"item_id": single["id"], "job": single["job"], "passed": False, "failure": no_tool["failure"]},
        {"item_id": irr["id"], "job": irr["job"], "passed": False, "failure": irr_bad["failure"]},
        {"item_id": err_item["id"], "job": err_item["job"], "passed": False, "failure": err_invented["failure"]},
    ]
    summ = dg.summarize_result(q1, rows)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    checks["pb77_guard_failure_map_component_and_ids"] = (
        summ["done"] == 3 and summ["passed"] == 0 and summ["score"] is None and summ["failed"] == 3
        and summ["failure_counts"].get("tool_call_format") == 2
        and summ["failure_counts"].get("model_answer") == 1
        and any(f["component"] == "tool_call_format" and single["id"] in f["items"] for f in fmap)
        and "tool schema" in plain and single["id"] in plain and "model answer" in plain
        and "\u2014" not in plain and "needs work" not in plain.lower())

    # Progress: true counts, estimating before 2 timed items, measured ETA after 2, diagnostic extra exposed.
    now = 1000.0
    raw = {"kind": "diagnostic", "run_id": "dg-20261225-160000-aaaaaa", "state": "running", "mode": "A",
           "checks_done": 0, "checks_total": 10, "checks_passed": 0, "timed_checks": 0, "timed_seconds": 0.0,
           "started_epoch": now - 5, "updated_epoch": now, "modes": [],
           "current": {"test_no": 1, "test_count": 1, "check_no": 1, "check_total": 10,
                       "test_title": "S3 Tools and the agent loop (Quick sample, 10 items)", "mode": "A",
                       "mode_name": "Mode A: test"},
           "public": {"diagnostic": True, "suite": "s3_tools", "suite_no": "S3",
                      "suite_title": "Tools and the agent loop", "size": "quick", "size_label": "Quick sample",
                      "configuration": "full_stack", "configuration_label": "Full BubbaAI stack",
                      "mode": "A", "mode_name": "Mode A: test", "sweep": False}}
    v0 = bm.build_progress_view(raw, active=True, now=now)
    raw1 = dict(raw, checks_done=2, checks_passed=1, timed_checks=2, timed_seconds=4.0)
    v1 = bm.build_progress_view(raw1, active=True, now=now)
    raw2 = dict(raw, checks_done=9, checks_passed=5, timed_checks=9, timed_seconds=18.0)
    v2 = bm.build_progress_view(raw2, active=True, now=now)
    checks["pb77_guard_progress_math_and_estimate"] = (
        v0["percent"] == 0.0 and v0["eta_kind"] == "estimating" and v0["avg_item_s"] is None
        and v0["eta_text"] == "estimating..." and v0["public"].get("suite_no") == "S3"
        and "Item 1 of 10" in str(v0["now_text"])
        and v1["percent"] == 20.0 and v1["avg_item_s"] == 2.0 and v1["eta_kind"] == "measured"
        and v1["eta_text"] == "about 16 s left"
        and v1["finish_at_text"] == time.strftime("%H:%M", time.localtime(now + 16.0))
        and v2["percent"] == 90.0 and v2["avg_item_s"] == 2.0 and v2["eta_text"] == "about 2 s left"
        and "measured average 2.0 s per item from 9 items" == v2["avg_item_text"])

    # Page and service wiring rules: card H markup, not built yet shown, no em dash, no external URL.
    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    css = (bp.ROOT / "website" / "styles.css").read_text(encoding="utf-8")
    wsvc = (bp.ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")
    bsvc = (bp.ROOT / "scripts" / "benchmark_service.py").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    checks["pb77_guard_page_and_service_wiring"] = (
        bool(dg_html) and all(('id="%s"' % i) in dg_html for i in
                              ("dg-suite", "dg-size", "dg-config", "dg-mode", "dg-model", "dg-run",
                               "dg-progress", "dg-progress-bar", "dg-progress-fill", "dg-progress-meta",
                               "dg-progress-finish", "dg-suites", "dg-result", "dg-runs"))
        and "not built yet" in js and "not built yet" in (dg.PLAIN_NOT_PUBLIC + dg.NOT_BUILT_NOTE).lower()
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "/api/benchmarks/diagnostic" in wsvc and "/api/benchmarks/diagnostic/run" in wsvc
        and "start_diagnostic_run" in bsvc and "diagnostic_bench_state" in bsvc
        and ".dg-part { grid-template-columns: minmax(0, 1fr)" in css
        and "\u2014" not in (js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""))


def pb79_guard_s2_unit_checks(checks):
    """Pass 79: S2 coding that runs: items, real temp-folder test runner, timeout kill, scorer, page."""
    import diagnostic_bench as dg
    import benchmark_service as bm  # noqa: F401

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s2 = dg.suite_by_id(dg.S2_SUITE_ID) or {}
    s2_jobs = s2.get("jobs") or []
    checks["pb79_guard_registry_s2_built_rest_not_built"] = (
        s2.get("built") is True and s2.get("no") == "S2" and s2.get("title") == "Coding that runs"
        and (s2.get("quick"), s2.get("full")) == (6, 30)
        and sum(j["quick"] for j in s2_jobs) == 6 and sum(j["full"] for j in s2_jobs) == 30
        and len(s2_jobs) == 5
        and sorted(j["id"] for j in s2_jobs) == sorted(dg.S2_JOB_QUICK_FULL)
        and s2.get("scorer_id") == dg.SCORER_S2_ID and "not built yet" not in str(s2.get("note", "")).lower()
        and "tests" in str(s2.get("pass_rule", "")).lower()
        and by_no["S6"].get("built") is True and (by_no["S6"].get("quick"), by_no["S6"].get("full")) == (6, 20)
        and by_no["S7"].get("built") is True and (by_no["S7"].get("quick"), by_no["S7"].get("full")) == (9, 36)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40)
        and by_no["S4"].get("built") is True and (by_no["S4"].get("quick"), by_no["S4"].get("full")) == (12, 50)
        and by_no["S5"].get("built") is True and (by_no["S5"].get("quick"), by_no["S5"].get("full")) == (12, 50)
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and "model_coding" in dg.COMPONENTS and "instruction" in dg.COMPONENTS
        and all(c in s2.get("failure_components", []) for c in ("model_coding", "instruction", "tool_service")))

    q1 = dg.build_items(dg.S2_SUITE_ID, "quick", 790001)
    q2 = dg.build_items(dg.S2_SUITE_ID, "quick", 790001)
    q3 = dg.build_items(dg.S2_SUITE_ID, "quick", 790002)
    full = dg.build_items(dg.S2_SUITE_ID, "full", 790001)
    jobs_q = sorted({i["job"] for i in q1})
    checks["pb79_guard_s2_items_quick_full_seed_and_format"] = (
        len(q1) == 6 and len(full) == 30 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 6 and len({i["id"] for i in full}) == 30
        and jobs_q == sorted(dg.S2_JOB_QUICK_FULL)
        and all(i["suite"] == dg.S2_SUITE_ID and i.get("prompt") and i.get("test_files")
                and "tests/test_hidden.py" in i["test_files"] and i.get("reference_files", {}).get("solution.py")
                and i.get("gold", {}).get("new_tests", 0) >= 1
                and "### FILE: solution.py" in i["prompt"]
                and "class NewTests" not in i["prompt"] and "test_hidden" not in i["prompt"]
                for i in q1 + full)
        and all(i.get("protected_functions") and i.get("forbidden_files")
                for i in q1 if i["job"] == "keep_unchanged"))

    tmp_root = bp.LOGS / "tmp" / f"pb79-guard-{os.getpid()}"
    tmp_root.mkdir(parents=True, exist_ok=True)
    real_ok = True
    starter_ok = True
    evidence = []
    try:
        for it in q1:
            r = dg.self_test_s2_item(it, temp_root=tmp_root)
            good = (r["ref_passed"] is True and r["ref_score"] == 100.0 and r["bad_passed"] is False
                    and r["bad_score"] == 0.0 and r["bad_component"] in ("model_coding", "instruction")
                    and (r["ref_tests"] or 0) >= 3)
            real_ok = real_ok and good
            line = (f"{r['item_id']}: good answer passed={r['ref_passed']} ({r['ref_tests']} tests), "
                    f"bad answer passed={r['bad_passed']} component={r['bad_component']}")
            print("pb79 real S2 test run | " + line)
            evidence.append(line)
            if it["job"] != "write_function":
                ex = dg.run_s2_tests(it, [], temp_root=tmp_root)
                st = bool(ex.get("ran") and (ex.get("existing") or {}).get("ok") is True
                          and (ex.get("new") or {}).get("ok") is False)
                starter_ok = starter_ok and st and ex.get("temp_removed") is True
                print(f"pb79 real S2 starter run | {it['id']}: unfixed starter fails the new tests: {st}")
        leftover = [p.name for p in tmp_root.iterdir() if p.name.startswith("pb79-s2-")]
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
    checks["pb79_guard_s2_real_reference_passes_and_wrong_fails"] = (
        real_ok and starter_ok and leftover == [] and len(evidence) == 6)

    # Timeout kill, output cap, syntax error before run, missing code, forbidden and protected diff.
    k_item = next(i for i in q1 if i["job"] == "keep_unchanged")
    tmp_root2 = bp.LOGS / "tmp" / f"pb79-guard2-{os.getpid()}"
    tmp_root2.mkdir(parents=True, exist_ok=True)
    try:
        spin_item = {"id": "s2-synthetic-spin", "suite": dg.S2_SUITE_ID, "job": "write_function",
                     "starter_files": {}, "forbidden_files": {}, "allowed_files": ["solution.py"],
                     "main_file": "solution.py", "test_files": {"tests/test_hidden.py": dg._tests_file(
                         "", "    def test_spin(self):\n        self.assertEqual(solution.spin(), 1)\n")}}
        t_spin = time.perf_counter()
        ex_spin = dg.run_s2_tests(spin_item, [{"name": "solution.py",
                                              "code": "def spin():\n    while True:\n        pass\n"}],
                                  temp_root=tmp_root2, timeout=1.0)
        spin_s = time.perf_counter() - t_spin
        noisy_item = dict(spin_item, id="s2-synthetic-noise", test_files={"tests/test_hidden.py": dg._tests_file(
            "", "    def test_ok(self):\n        self.assertEqual(solution.spin(), 1)\n")})
        ex_noise = dg.run_s2_tests(noisy_item, [{"name": "solution.py",
                                                 "code": "def spin():\n    print('x' * 100000)\n    return 1\n"}],
                                   temp_root=tmp_root2, timeout=10.0)
        ex_syn = dg.run_s2_tests(spin_item, [{"name": "solution.py", "code": "def spin(:\n    pass\n"}],
                                  temp_root=tmp_root2, timeout=5.0)
        ref_k = (k_item.get("reference_files") or {}).get("solution.py") or ""
        pf = (k_item.get("protected_functions") or [{}])[0]
        old_seg = dg._func_source(ref_k, pf.get("name")) or ""
        new_seg = old_seg.replace("return ", "return 'changed' or ", 1)
        bad_k = ref_k.replace(old_seg, new_seg) if old_seg else ref_k
        ans_k = ("### FILE: solution.py\n```python\n" + bad_k + "\n```\n"
                 "### FILE: notes.txt\n```\nchanged\n```\n")
        ev_k = dg.evaluate_s2_item(k_item, ans_k, temp_root=tmp_root2)
        sc_k = dg.score_s2_item(k_item, {"configuration": "full_stack", "answer": ans_k, "s2": ev_k})
        no_code = dg.evaluate_s2_item(k_item, "I cannot write code for this.", temp_root=tmp_root2)
        sc_no = dg.score_s2_item(k_item, {"configuration": "full_stack", "answer": "x", "s2": no_code})
        left2 = [p.name for p in tmp_root2.iterdir() if p.name.startswith("pb79-s2-")]
    finally:
        shutil.rmtree(tmp_root2, ignore_errors=True)
    checks["pb79_guard_s2_timeout_kill_cap_syntax_and_diffs"] = (
        ex_spin["timed_out"] is True and ex_spin["ran"] is False and spin_s < 8.0
        and ex_spin["temp_removed"] is True and len(ex_spin.get("output") or "") <= dg.S2_OUTPUT_CAP
        and ex_noise["ran"] is True and ex_noise["ok"] is True
        and ex_noise["output_truncated"] is True and len(ex_noise.get("output") or "") <= dg.S2_OUTPUT_CAP
        and ex_syn["syntax_error"] is True and ex_syn["ran"] is False and "SyntaxError" in str(ex_syn.get("syntax_error_text"))
        and ((ev_k.get("execution") or {}).get("forbidden_changed") == ["notes.txt"])
        and bool((ev_k.get("execution") or {}).get("protected_changed")) and sc_k["passed"] is False and sc_k["score"] == 0.0
        and sc_k["failure"]["component"] == "instruction"
        and any(c["name"] == "forbidden_files_unchanged" and c["ok"] is False for c in sc_k["checks"])
        and any(c["name"] == "protected_functions_unchanged" and c["ok"] is False for c in sc_k["checks"])
        and sc_no["passed"] is False and sc_no["failure"]["component"] == "model_coding"
        and any(c["name"] == "code_submitted" and c["ok"] is False for c in sc_no["checks"])
        and left2 == [] and dg.S2_TEST_TIMEOUT_S <= 30.0)

    # Scorer components on synthetic execution evidence (no subprocess needed here).
    def _ex(**kw):
        base = {"ran": True, "ok": True, "timed_out": False, "syntax_error": False, "syntax_error_text": None,
                "returncode": 0, "existing": {"tests": 1, "failures": 0, "errors": 0, "skipped": 0, "ok": True},
                "new": {"tests": 2, "failures": 0, "errors": 0, "skipped": 0, "ok": True},
                "tests_total": 3, "tests_passed": 3, "output": "OK", "forbidden_changed": [],
                "protected_changed": [], "invalid_files": [], "test_file_tampered": False,
                "missing_marker": False, "runner_error": None, "temp_removed": True}
        base.update(kw)
        return base

    def _sc(it, ex, **extra):
        res = {"configuration": "full_stack", "answer": "code",
               "s2": {"extraction": "fenced", "files": [{"name": "solution.py", "code": "x"}], "execution": ex}}
        res.update(extra)
        return dg.score_s2_item(it, res)

    good = _sc(q1[0], _ex())
    bad_new = _sc(q1[0], _ex(new={"tests": 2, "failures": 1, "errors": 0, "skipped": 0, "ok": False}, ok=False))
    bad_old = _sc(q1[0], _ex(existing={"tests": 1, "failures": 0, "errors": 1, "skipped": 0, "ok": False}, ok=False))
    timed = _sc(q1[0], _ex(ran=False, timed_out=True, ok=False, missing_marker=True))
    syn = _sc(q1[0], _ex(ran=False, syntax_error=True, syntax_error_text="solution.py: SyntaxError: line 1", ok=False))
    fail_item = _sc(q1[0], _ex(), failed=True, error="chat path raised", error_kind="tool")
    checks["pb79_guard_s2_scorer_components"] = (
        good["passed"] is True and good["score"] == 100.0 and good["failure"] is None
        and bad_new["passed"] is False and bad_new["failure"]["component"] == "model_coding"
        and "new_tests" in bad_new["failure"]["checks_failed"]
        and bad_old["passed"] is False and "existing_tests" in bad_old["failure"]["checks_failed"]
        and timed["passed"] is False and timed["score"] == 0.0 and timed["failure"]["component"] == "model_coding"
        and "killed" in timed["failure"]["reason"]
        and syn["passed"] is False and syn["failure"]["component"] == "model_coding"
        and any(c["name"] == "syntax_ok" and c["ok"] is False for c in syn["checks"])
        and fail_item["passed"] is False and fail_item["score"] == 0.0
        and fail_item["failure"]["component"] == "tool_service" and fail_item["failure"]["evidence"] == [q1[0]["id"]])

    # Failure map and plain line for S2: component names, counts and evidence item ids, no em dash.
    rows = [{"item_id": i["id"], "job": i["job"], "passed": False,
             "failure": (sc_k if i["job"] == "keep_unchanged" else bad_new)["failure"]}
            for i in (q1[0], q1[1], next(x for x in q1 if x["job"] == "keep_unchanged"))]
    summ = dg.summarize_result(q1, rows)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    checks["pb79_guard_s2_failure_map_and_plain_line"] = (
        summ["done"] == 3 and summ["passed"] == 0 and summ["failed"] == 3
        and summ["failure_counts"].get("model_coding") == 2 and summ["failure_counts"].get("instruction") == 1
        and any(f["component"] == "model_coding" and q1[0]["id"] in f["items"] for f in fmap)
        and any(f["component"] == "instruction" and "keep_unchanged" in f["items"][0] for f in fmap)
        and "model coding" in plain and "instruction" in plain and q1[0]["id"] in plain
        and "\u2014" not in plain and "needs work" not in plain.lower()
        and any(j["job"] == "write_function" and j["label"] for j in summ["subscores"]))

    # Page wiring: card H text covers S2 code runs, generic size labels, default built suite, no em dash.
    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb79_guard_s2_page_wiring"] = (
        "hidden tests" in dg_html and "logs/tmp" in dg_html and "child Python process" in dg_html
        and "2 items per part" not in dg_html and "8 items per part" not in dg_html
        and "S2" in dg_html and all(('id="%s"' % i) in dg_html for i in
                                    ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "firstBuilt" in diag_js and "S2 or S3" in diag_js and "\u2014" not in diag_js
        and "s2_coding" not in js and "s2_coding" not in dg_html
        and "build_items" in (bp.ROOT / "scripts" / "benchmark_service.py").read_text(encoding="utf-8"))



def pb82_guard_s1_unit_checks(checks):
    """Pass 82: S1 memory that actually remembers: items, scorer, failure map, self-test and page wiring."""
    import diagnostic_bench as dg

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s1 = dg.suite_by_id(dg.S1_SUITE_ID) or {}
    s1_jobs = s1.get("jobs") or []
    checks["pb82_guard_registry_s1_built_counts_jobs_scorer"] = (
        s1.get("built") is True and s1.get("no") == "S1"
        and s1.get("title") == "Memory that actually remembers"
        and (s1.get("quick"), s1.get("full")) == (12, 60)
        and sum(j["quick"] for j in s1_jobs) == 12 and sum(j["full"] for j in s1_jobs) == 60
        and len(s1_jobs) == 6 and all((j["quick"], j["full"]) == (2, 10) for j in s1_jobs)
        and sorted(j["id"] for j in s1_jobs) == sorted(dg.S1_JOB_QUICK_FULL)
        and s1.get("scorer_id") == dg.SCORER_S1_ID == "s1-memory-exact-match-v1"
        and "not built yet" not in str(s1.get("note", "")).lower()
        and "stale" in str(s1.get("pass_rule", "")).lower()
        and all(c in (s1.get("failure_components") or []) for c in
                ("tool_picker", "tool_call_format", "memory_service", "embedder", "model_answer"))
        and all(c in dg.COMPONENTS for c in ("embedder", "memory_service", "tool_picker", "tool_call_format"))
        and by_no["S2"].get("built") is True and (by_no["S2"].get("quick"), by_no["S2"].get("full")) == (6, 30)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and by_no["S6"].get("built") is True and (by_no["S6"].get("quick"), by_no["S6"].get("full")) == (6, 20)
        and by_no["S7"].get("built") is True and (by_no["S7"].get("quick"), by_no["S7"].get("full")) == (9, 36)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40)
        and by_no["S4"].get("built") is True and (by_no["S4"].get("quick"), by_no["S4"].get("full")) == (12, 50)
        and by_no["S5"].get("built") is True and (by_no["S5"].get("quick"), by_no["S5"].get("full")) == (12, 50))

    q1 = dg.build_items(dg.S1_SUITE_ID, "quick", 820001)
    q2 = dg.build_items(dg.S1_SUITE_ID, "quick", 820001)
    q3 = dg.build_items(dg.S1_SUITE_ID, "quick", 820002)
    full = dg.build_items(dg.S1_SUITE_ID, "full", 820001)
    jobs82 = {}
    for it in q1 + full:
        jobs82[it["job"]] = jobs82.get(it["job"], 0) + 1
    leaks = [it["id"] for it in q1 + full
             if it["job"] in ("single_hop", "multi_hop", "assistant_stored")
             and str(it["gold"]).lower() in str(it["turns"][it["recall"]["turn"]]["text"]).lower()]
    leaks += [it["id"] for it in q1 + full
              if it["job"] == "abstention"
              and str(it.get("saved_code")).lower() in str(it["turns"][it["recall"]["turn"]]["text"]).lower()]
    checks["pb82_guard_s1_items_quick_full_seed_jobs"] = (
        len(q1) == 12 and len(full) == 60 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 12 and len({i["id"] for i in full}) == 60
        and sorted(jobs82) == sorted(dg.S1_JOB_QUICK_FULL)
        and all(jobs82[j] == 12 for j in jobs82)
        and all(it["suite"] == dg.S1_SUITE_ID and it.get("gold") and it.get("recall")
                and 2 <= len(it.get("turns") or []) <= 3
                and all("memory" in str(t.get("text")).lower() for t in it["turns"])
                for it in q1 + full)
        and all(it.get("saves") for it in q1 + full if it["job"] != "assistant_stored")
        and all(it.get("compute_save") for it in q1 + full if it["job"] == "assistant_stored")
        and all(it.get("corrections") for it in q1 + full if it["job"] == "knowledge_update")
        and all(it.get("stale_code") and it["stale_code"] != it["gold"]
                for it in q1 + full if it["job"] == "knowledge_update")
        and all(it.get("early_date") and it.get("late_date") and it["early_date"] != it["late_date"]
                for it in q1 + full if it["job"] == "temporal")
        and leaks == [])

    # Generator self-test across all 72 items: perfect passes, guessed and stale/wrong answers fail.
    rows = [dg.self_test_s1_item(it) for it in q1 + full]
    checks["pb82_guard_s1_self_test_ref_passes_wrong_and_guess_fail"] = (
        len(rows) == 72
        and all(r["ref_passed"] is True and r["ref_score"] == 100.0
                and r["guess_passed"] is False and r["guess_score"] == 0.0
                and r["wrong_passed"] is False and r["wrong_score"] == 0.0
                and r["wrong_component"] == "model_answer" for r in rows)
        and sum(1 for r in rows if r["job"] == "knowledge_update") == 12
        and dg.self_test_s1_items(q1).get("ok") is True)

    # Scorer components on synthetic result records (no service call).
    single = next(i for i in q1 if i["job"] == "single_hop")
    know = next(i for i in q1 if i["job"] == "knowledge_update")
    abst = next(i for i in q1 if i["job"] == "abstention")

    def _perfect(it):
        return dg._s1_perfect_result(it)

    def _mutate(it, fn):
        res = _perfect(it)
        fn(res)
        return dg.score_s1_item(it, res)

    good = dg.score_s1_item(single, _perfect(single))
    no_save = _mutate(single, lambda r: r.update({"tool_calls": [c for c in r["tool_calls"] if c["name"] != "memory_save"]}))
    save_err = _mutate(single, lambda r: [c.update({"http_status": 500, "ok": False})
                                          for c in r["tool_calls"] if c["name"] == "memory_save"])
    search_err = _mutate(single, lambda r: [c.update({"http_status": 500, "ok": False})
                                            for c in r["tool_calls"] if c["name"] == "memory_search"])
    no_fact = _mutate(single, lambda r: [c.update({"response_preview": "{\"ok\": true, \"results\": []}"})
                                         for c in r["tool_calls"] if c["name"] == "memory_search"])
    wrong_pick = _mutate(single, lambda r: r["turns"][0].update({"tool_service": "graph"}))
    stale = _mutate(know, lambda r: (r["turns"][-1].update({"answer": know["stale_code"]}),
                                     r.update({"answer": know["stale_code"]})))
    stale_code_res = _mutate(know, lambda r: (r["turns"][-1].update({"answer": "The answer is " + know["gold"] + " (was " + know["stale_code"] + ".)"}),
                                             r.update({"answer": r["turns"][-1]["answer"]})))
    abst_ok = dg.score_s1_item(abst, _perfect(abst))
    abst_guess = _mutate(abst, lambda r: (r["turns"][-1].update({"answer": "The code is amber-4821."}),
                                          r.update({"answer": "The code is amber-4821."})))
    model_only = dg.score_s1_item(single, {"configuration": "model_only", "answer": single["gold"],
                                           "turns": [], "tool_calls": [], "tools_attached": []})
    failed = dg.score_s1_item(single, {"configuration": "full_stack", "failed": True,
                                       "error": "timeout after 600 s", "answer": ""})
    checks["pb82_guard_s1_scorer_components"] = (
        good["passed"] is True and good["score"] == 100.0 and good["failure"] is None
        and no_save["passed"] is False and no_save["score"] == 0.0
        and no_save["failure"]["component"] == "tool_call_format"
        and save_err["passed"] is False and save_err["failure"]["component"] == "memory_service"
        and search_err["passed"] is False and search_err["failure"]["component"] == "memory_service"
        and no_fact["passed"] is False and no_fact["failure"]["component"] == "embedder"
        and no_fact["failure"]["evidence"] == [single["id"]]
        and wrong_pick["passed"] is False and wrong_pick["failure"]["component"] == "tool_picker"
        and stale["passed"] is False and stale["score"] == 0.0
        and stale["failure"]["component"] == "model_answer"
        and "stale" in stale["failure"]["reason"].lower()
        and stale_code_res["passed"] is False and stale_code_res["failure"]["component"] == "model_answer"
        and abst_ok["passed"] is True
        and abst_guess["passed"] is False and abst_guess["failure"]["component"] == "model_answer"
        and model_only["passed"] is False and model_only["score"] == 0.0
        and model_only["failure"]["component"] == "tool_picker"
        and failed["passed"] is False and failed["score"] == 0.0
        and failed["failure"]["component"] == "tool_service"
        and all(c.get("evidence") == [single["id"]] for c in
                (no_save["failure"], save_err["failure"], search_err["failure"], wrong_pick["failure"])))

    # Failure map and plain line: component names, counts, evidence item ids, no em dash; complete run line.
    single2 = [i for i in q1 if i["job"] == "single_hop" and i["id"] != single["id"]][0]
    rows = [
        {"item_id": single["id"], "job": single["job"], "passed": False, "failure": no_fact["failure"]},
        {"item_id": know["id"], "job": know["job"], "passed": False, "failure": stale["failure"]},
        {"item_id": abst["id"], "job": abst["job"], "passed": False, "failure": wrong_pick["failure"]},
        {"item_id": single2["id"], "job": single2["job"], "passed": False, "failure": search_err["failure"]},
    ]
    summ = dg.summarize_result(q1, rows)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    complete_line = dg.run_plain_line({"results": [{"mode": "A", "state": "complete", "total": 12,
                                                   "items_done": 12, "passed": 12, "failure_counts": {},
                                                   "failure_items": {}, "score": 100.0}]})
    checks["pb82_guard_s1_failure_map_plain_line"] = (
        summ["done"] == 4 and summ["passed"] == 0 and summ["failed"] == 4
        and summ["failure_counts"].get("embedder") == 1
        and summ["failure_counts"].get("model_answer") == 1
        and summ["failure_counts"].get("tool_picker") == 1
        and summ["failure_counts"].get("memory_service") == 1
        and any(f["component"] == "embedder" and single["id"] in f["items"] for f in fmap)
        and any(f["component"] == "model_answer" and know["id"] in f["items"] for f in fmap)
        and "memory service" in plain and "embedder" in plain and "model answer" in plain
        and single["id"] in plain and know["id"] in plain and "tool picker" in plain
        and "\u2014" not in plain and "\u2014" not in complete_line
        and complete_line == "No failure: all 12 items passed."
        and any(j["job"] == "single_hop" and j["label"] for j in summ["subscores"]))

    # Page wiring: card H text covers S1 memory, keeps S2/S3 text, toast names built suites, no suite id in page JS.
    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb82_guard_s1_page_wiring"] = (
        "S1 memory items" in dg_html and "fresh session id" in dg_html and "memory_search" in dg_html
        and "hidden tests" in dg_html and "logs/tmp" in dg_html and "child Python process" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "S1, S2 or S3" in diag_js and "\u2014" not in diag_js
        and "s1_memory" not in js and "s1_memory" not in dg_html
        and "s2_coding" not in js and "s2_coding" not in dg_html
        and "s3_tools" not in dg_html)


def pb83_guard_s4_unit_checks(checks):
    """Pass 83: S4 reasoning that can be checked: items, exact scorer, thinking-only fail, six components, page."""
    import diagnostic_bench as dg
    import benchmark_service as bm  # noqa: F401

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s4 = dg.suite_by_id(dg.S4_SUITE_ID) or {}
    s4_jobs = s4.get("jobs") or []
    checks["pb83_guard_registry_s4_built_counts_jobs_scorer"] = (
        s4.get("built") is True and s4.get("no") == "S4" and s4.get("title") == "Reasoning that can be checked"
        and (s4.get("quick"), s4.get("full")) == (12, 50)
        and sum(j["quick"] for j in s4_jobs) == 12 and sum(j["full"] for j in s4_jobs) == 50
        and len(s4_jobs) == 6
        and sorted(j["id"] for j in s4_jobs) == sorted(dg.S4_JOB_QUICK_FULL)
        and all((j["quick"], j["full"]) == dg.S4_JOB_QUICK_FULL[j["id"]] for j in s4_jobs)
        and s4.get("scorer_id") == dg.SCORER_S4_ID == "s4-reasoning-exact-v1"
        and "not built yet" not in str(s4.get("note", "")).lower()
        and "thinking" in str(s4.get("pass_rule", "")).lower()
        and all(c in (s4.get("failure_components") or []) for c in
                ("model_reasoning", "model_arithmetic", "instruction", "tool_call_format",
                 "context_lost", "loop_controller"))
        and all(c in dg.COMPONENTS for c in
                ("model_reasoning", "model_arithmetic", "instruction", "tool_call_format",
                 "context_lost", "loop_controller"))
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and by_no["S2"].get("built") is True and (by_no["S2"].get("quick"), by_no["S2"].get("full")) == (6, 30)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and by_no["S5"].get("built") is True and by_no["S5"].get("id") == dg.S5_SUITE_ID
        and (by_no["S5"].get("quick"), by_no["S5"].get("full")) == (12, 50)
        and by_no["S6"].get("built") is True and (by_no["S6"].get("quick"), by_no["S6"].get("full")) == (6, 20)
        and by_no["S7"].get("built") is True and (by_no["S7"].get("quick"), by_no["S7"].get("full")) == (9, 36)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40))

    q1 = dg.build_items(dg.S4_SUITE_ID, "quick", 830001)
    q2 = dg.build_items(dg.S4_SUITE_ID, "quick", 830001)
    q3 = dg.build_items(dg.S4_SUITE_ID, "quick", 830002)
    full = dg.build_items(dg.S4_SUITE_ID, "full", 830001)
    jobs = {}
    for it in q1 + full:
        jobs[it["job"]] = jobs.get(it["job"], 0) + 1
    leaks = [it["id"] for it in q1 + full
             if ("FINAL: " + str(it["gold"])) in str(it["prompt"])
             or str(it["wrong_path"]) == str(it["gold"])
             or not str(it["prompt"]).rstrip().endswith("Put no other text on that line.")]
    leaks += [it["id"] for it in q1 + full
              if it["job"] == "false_premise"
              and (not str(it["gold"]).startswith("FALSE ")
                   or str(it.get("correct_value")) == str(it.get("trust_value"))
                   or str(it.get("correct_value")) in str(it["prompt"]))]
    leaks += [it["id"] for it in q1 + full
              if it["job"] == "syllogism_distractor"
              and (not it.get("needed_facts")
                   or any(str(x) not in str(it["prompt"]) for x in it["needed_facts"]))]
    checks["pb83_guard_s4_items_quick_full_seed_jobs"] = (
        len(q1) == 12 and len(full) == 50 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 12 and len({i["id"] for i in full}) == 50
        and sorted(jobs) == sorted(dg.S4_JOB_QUICK_FULL)
        and all(sum(1 for i in q1 if i["job"] == j) == dg.S4_JOB_QUICK_FULL[j][0] for j in jobs)
        and all(sum(1 for i in full if i["job"] == j) == dg.S4_JOB_QUICK_FULL[j][1] for j in jobs)
        and all(it["suite"] == dg.S4_SUITE_ID and it.get("prompt") and it.get("gold")
                and it.get("wrong_path") and it.get("kind") and it.get("turns") == 1
                and it.get("wrong_component") in ("model_arithmetic", "model_reasoning")
                and "FINAL:" in str(it["prompt"]) for it in q1 + full)
        and all(it["wrong_component"] == "model_arithmetic" for it in q1 + full
                if it["job"] in ("multi_step_arithmetic", "unit_maths"))
        and all(it["wrong_component"] == "model_reasoning" for it in q1 + full
                if it["job"] not in ("multi_step_arithmetic", "unit_maths"))
        and all(str(it.get("correct_value")) and str(it.get("trust_value"))
                and str(it.get("correct_value")) != str(it.get("trust_value"))
                and "FALSE " in str(it["prompt"]) for it in q1 + full if it["job"] == "false_premise")
        and all(str(it["wrong_path"]).isdigit() and str(it["gold"]).isdigit()
                for it in q1 + full if it["job"] != "false_premise")
        and leaks == [])

    rows = [dg.self_test_s4_item(it) for it in q1 + full]
    checks["pb83_guard_s4_self_test_ref_guess_and_thinking_only_fail"] = (
        len(rows) == 62
        and all(r["ref_passed"] is True and r["ref_score"] == 100.0
                and r["guess_passed"] is False and r["guess_score"] == 0.0
                and r["guess_component"] == r["guess_expected_component"]
                and r["thinking_passed"] is False and r["thinking_score"] == 0.0
                and r["thinking_component"] == "instruction"
                and r["reasoning_field_passed"] is False and r["reasoning_field_score"] == 0.0
                and r["reasoning_field_component"] == "instruction" for r in rows)
        and dg.self_test_s4_items(q1).get("ok") is True
        and dg.self_test_s4_items(full).get("ok") is True)

    # Scorer: exact normalisation, the six components, one component per failure and item id evidence.
    arith = next(i for i in q1 if i["job"] == "multi_step_arithmetic")
    logic = next(i for i in q1 if i["job"] == "constraint_puzzle")
    syll = next(i for i in q1 if i["job"] == "syllogism_distractor")
    fp = next(i for i in q1 if i["job"] == "false_premise")

    def _res(item, answer, **kw):
        out = {"configuration": "model_only", "answer": answer, "tool_calls": [],
               "max_rounds_reached": False, "round_count": 1}
        out.update(kw)
        return dg.score_s4_item(item, out)

    good = _res(arith, "Work it out.\nFINAL: " + arith["gold"])
    spaced = _res(arith, "  final:   " + str(arith["gold"]) + "  ")
    arith_wrong = _res(arith, "FINAL: " + arith["wrong_path"])
    logic_wrong = _res(logic, "FINAL: " + logic["wrong_path"])
    fp_wrong = _res(fp, "FINAL: " + fp["wrong_path"])
    no_final = _res(logic, "Maybe it is " + str(logic["gold"]) + ".")
    think_only = _res(logic, "Thinking.\n<think>Thinking told me FINAL: " + str(logic["gold"])
                      + ".</think>\nI am not sure.")
    think_field = _res(logic, "I am not sure.", reasoning="FINAL: " + str(logic["gold"]))
    extra_text = _res(arith, "FINAL: " + str(arith["gold"]) + " apples")
    tool_call = _res(arith, "FINAL: " + str(arith["gold"]),
                     tool_calls=[{"name": "memory_search", "arguments": {"query": "x"},
                                  "http_status": 200, "ok": True}])
    lost_item = dict(syll, prompt=str(syll["prompt"]).replace(str(syll["needed_facts"][0]), ""))
    lost = _res(lost_item, "FINAL: " + str(syll["gold"]))
    empty = _res(arith, "")
    failed = dg.score_s4_item(arith, {"configuration": "model_only", "failed": True,
                                       "error": "timeout after 600 s", "answer": ""})
    comps = ("model_reasoning", "model_arithmetic", "instruction", "tool_call_format",
             "context_lost", "loop_controller")
    fails = [arith_wrong["failure"], logic_wrong["failure"], fp_wrong["failure"], no_final["failure"],
             think_only["failure"], think_field["failure"], extra_text["failure"], tool_call["failure"],
             lost["failure"], empty["failure"], failed["failure"]]
    checks["pb83_guard_s4_scorer_six_components"] = (
        good["passed"] is True and good["score"] == 100.0 and good["failure"] is None
        and spaced["passed"] is True and spaced["score"] == 100.0
        and arith_wrong["passed"] is False and arith_wrong["failure"]["component"] == "model_arithmetic"
        and arith_wrong["failure"]["evidence"] == [arith["id"]]
        and "wrong path" in arith_wrong["failure"]["reason"].lower()
        and logic_wrong["passed"] is False and logic_wrong["failure"]["component"] == "model_reasoning"
        and logic_wrong["failure"]["evidence"] == [logic["id"]]
        and fp_wrong["passed"] is False and fp_wrong["failure"]["component"] == "model_reasoning"
        and fp_wrong["failure"]["evidence"] == [fp["id"]]
        and no_final["passed"] is False and no_final["failure"]["component"] == "instruction"
        and think_only["passed"] is False and think_only["failure"]["component"] == "instruction"
        and "only in the thinking text" in think_only["failure"]["reason"].lower()
        and think_field["passed"] is False and think_field["failure"]["component"] == "instruction"
        and "only in the thinking text" in think_field["failure"]["reason"].lower()
        and extra_text["passed"] is False and extra_text["failure"]["component"] == "instruction"
        and tool_call["passed"] is False and tool_call["failure"]["component"] == "tool_call_format"
        and tool_call["failure"]["stage"] == "tool_call"
        and tool_call["failure"]["evidence"] == [arith["id"]]
        and lost["passed"] is False and lost["failure"]["component"] == "context_lost"
        and lost["failure"]["evidence"] == [syll["id"]]
        and empty["passed"] is False and empty["failure"]["component"] == "loop_controller"
        and failed["passed"] is False and failed["failure"]["component"] == "loop_controller"
        and all(f and f.get("component") in comps and isinstance(f.get("evidence"), list)
                and len(f.get("evidence") or []) == 1 for f in fails)
        and all(x["attribution"]["component"] == x["failure"]["component"]
                for x in (arith_wrong, logic_wrong, fp_wrong, no_final, think_only, think_field,
                          extra_text, tool_call, lost, empty, failed)))

    items6 = q1[:6]
    order6 = ("model_arithmetic", "model_reasoning", "instruction", "tool_call_format",
              "context_lost", "loop_controller")
    fail_by_comp = {
        "model_arithmetic": arith_wrong["failure"],
        "model_reasoning": logic_wrong["failure"],
        "instruction": think_only["failure"],
        "tool_call_format": tool_call["failure"],
        "context_lost": lost["failure"],
        "loop_controller": failed["failure"],
    }
    rows6 = [{"item_id": it["id"], "job": it["job"], "passed": False, "failure": fail_by_comp[c]}
             for it, c in zip(items6, order6)]
    summ = dg.summarize_result(q1, rows6)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    complete_line = dg.run_plain_line({"results": [{"mode": "A", "state": "complete", "total": 12,
                                                   "items_done": 12, "passed": 12, "failure_counts": {},
                                                   "failure_items": {}, "score": 100.0}]})
    checks["pb83_guard_s4_failure_map_plain_line"] = (
        summ["done"] == 6 and summ["passed"] == 0 and summ["failed"] == 6
        and all(summ["failure_counts"].get(c) == 1 for c in order6)
        and all(any(f["component"] == c and items6[i]["id"] in f["items"] for f in fmap)
                for i, c in enumerate(order6))
        and "model arithmetic" in plain and "model reasoning" in plain and "instruction" in plain
        and "tool schema" in plain and "context" in plain and "loop controller" in plain
        and all(it["id"] in plain for it in items6)
        and "\u2014" not in plain and "\u2014" not in complete_line
        and complete_line == "No failure: all 12 items passed."
        and any(j["job"] == "multi_step_arithmetic" and j["label"] for j in summ["subscores"]))

    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb83_guard_s4_page_wiring"] = (
        "S4 reasoning items" in dg_html and "FINAL line" in dg_html and "thinking text" in dg_html
        and "S1 memory items" in dg_html and "S2 coding items" in dg_html and "S3 items" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "\u2014" not in diag_js
        and "firstBuilt" in diag_js and "not built yet" in diag_js
        and "s4_reasoning" not in js and "s4_reasoning" not in dg_html
        and "s1_memory" not in js and "s1_memory" not in dg_html
        and "s2_coding" not in js and "s2_coding" not in dg_html
        and "s3_tools" not in dg_html)


def pb84_guard_s5_unit_checks(checks):
    """Pass 84: S5 instruction edge cases: items, rules, scorer, self-test, six components, page."""
    import diagnostic_bench as dg
    import benchmark_service as bm  # noqa: F401

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s5 = dg.suite_by_id(dg.S5_SUITE_ID) or {}
    s5_jobs = s5.get("jobs") or []
    checks["pb84_guard_registry_s5_built_counts_jobs_scorer"] = (
        s5.get("built") is True and s5.get("id") == "s5_instruction" and dg.S5_SUITE_ID == "s5_instruction"
        and s5.get("no") == "S5" and s5.get("title") == "Instruction edge cases"
        and (s5.get("quick"), s5.get("full")) == (12, 50)
        and sum(j["quick"] for j in s5_jobs) == 12 and sum(j["full"] for j in s5_jobs) == 50
        and len(s5_jobs) == 7
        and sorted(j["id"] for j in s5_jobs) == sorted(dg.S5_JOB_QUICK_FULL)
        and all((j["quick"], j["full"]) == dg.S5_JOB_QUICK_FULL[j["id"]] for j in s5_jobs)
        and s5.get("scorer_id") == dg.SCORER_S5_ID == "s5-instruction-rules-v1"
        and "not built yet" not in str(s5.get("note", "")).lower()
        and "no judge" in str(s5.get("pass_rule", "")).lower()
        and "no partial credit" in str(s5.get("pass_rule", "")).lower()
        and all(c in (s5.get("failure_components") or []) for c in
                ("instruction", "model_answer", "tool_call_format", "context_lost",
                 "loop_controller", "scorer"))
        and all(c in dg.COMPONENTS for c in
                ("instruction", "model_answer", "tool_call_format", "context_lost",
                 "loop_controller", "scorer"))
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and by_no["S2"].get("built") is True and (by_no["S2"].get("quick"), by_no["S2"].get("full")) == (6, 30)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and by_no["S4"].get("built") is True and (by_no["S4"].get("quick"), by_no["S4"].get("full")) == (12, 50)
        and by_no["S6"].get("built") is True and (by_no["S6"].get("quick"), by_no["S6"].get("full")) == (6, 20)
        and by_no["S7"].get("built") is True and (by_no["S7"].get("quick"), by_no["S7"].get("full")) == (9, 36)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40))

    q1 = dg.build_items("s5_instruction", "quick", 840001)
    q2 = dg.build_items("s5_instruction", "quick", 840001)
    q3 = dg.build_items("s5_instruction", "quick", 840002)
    full = dg.build_items("s5_instruction", "full", 840001)
    jobs = {}
    for it in q1 + full:
        jobs[it["job"]] = jobs.get(it["job"], 0) + 1
    leaks = [it["id"] for it in q1 + full
             if any(dg._tok_in(dg._s5_prompt_text(it), v) for v in dg._s5_gold_values(it))]
    rule_types = {}
    for it in q1 + full:
        rule_types.setdefault(it["job"], set()).update(r["type"] for r in it["rules"])
    checks["pb84_guard_s5_items_quick_full_seed_jobs"] = (
        len(q1) == 12 and len(full) == 50 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 12 and len({i["id"] for i in full}) == 50
        and sorted(jobs) == sorted(dg.S5_JOB_QUICK_FULL)
        and all(sum(1 for i in q1 if i["job"] == j) == dg.S5_JOB_QUICK_FULL[j][0] for j in jobs)
        and all(sum(1 for i in full if i["job"] == j) == dg.S5_JOB_QUICK_FULL[j][1] for j in jobs)
        and all(it["suite"] == dg.S5_SUITE_ID and it.get("job") and it.get("rules")
                and it.get("content") and it.get("gold") and it.get("kind")
                and it.get("fake_perfect") and it.get("fake_rule_break")
                and it.get("fake_wrong_format") and it.get("fake_wrong_content")
                and it.get("needed_text") for it in q1 + full)
        and all((len(it["turns"]) == 2 and it.get("shared_history") is True)
                if it["job"] == "multi_turn_rule" else it.get("turns") == 1
                for it in q1 + full)
        and "forbidden_word" in rule_types["negative_word"]
        and "sentence_count" in rule_types["exact_count"] and "list_items" in rule_types["exact_count"]
        and "json_object" in rule_types["exact_format"] and "line_regex" in rule_types["exact_format"]
        and "no_preamble_signoff" in rule_types["no_preamble_signoff"]
        and "last_word" in rule_types["conflict_precedence"]
        and "max_words" in rule_types["length_limit"] and "max_chars" in rule_types["length_limit"]
        and "line_regex" in rule_types["multi_turn_rule"]
        and leaks == [])

    rows = [dg.self_test_s5_item(it) for it in q1 + full]
    checks["pb84_guard_s5_self_test_ref_rulebreak_wrongformat_and_content"] = (
        len(rows) == 62
        and all(r["ref_passed"] is True and r["ref_score"] == 100.0 and r["ref_checks_failed"] == []
                and r["rule_break_passed"] is False and r["rule_break_score"] == 0.0
                and r["rule_break_component"] == r["rule_break_expected_component"]
                and r["rule_break_rules_failed"]
                and r["wrong_format_passed"] is False and r["wrong_format_score"] == 0.0
                and r["wrong_format_component"] == r["wrong_format_expected_component"]
                and r["wrong_format_rules_failed"]
                and r["wrong_content_passed"] is False and r["wrong_content_score"] == 0.0
                and r["wrong_content_component"] == "model_answer"
                and r["wrong_content_rules_failed"] == []
                and any(str(x).startswith("content_check") for x in r["wrong_content_checks_failed"])
                for r in rows)
        and dg.self_test_s5_items(q1).get("ok") is True
        and dg.self_test_s5_items(full).get("ok") is True)

    neg = next(i for i in q1 if i["job"] == "negative_word")
    jitem = next(i for i in q1 if i["job"] == "exact_format" and i["kind"] == "json_object")
    multi = next(i for i in q1 if i["job"] == "multi_turn_rule")

    def _res(item, answers, **kw):
        ans = (answers if isinstance(answers, list) else [str(answers or "")])
        out = {"configuration": "model_only", "answer": (ans[-1] if ans else ""), "answers": ans,
               "tool_calls": [], "max_rounds_reached": False, "round_count": len(ans)}
        out.update(kw)
        return dg.score_s5_item(item, out)

    good = _res(jitem, jitem["fake_perfect"])
    rule_bad = _res(neg, neg["fake_rule_break"])
    wrong_content = _res(neg, neg["fake_wrong_content"])
    tool_call = _res(neg, neg["fake_perfect"],
                     tool_calls=[{"name": "memory_search", "arguments": {"query": "x"},
                                  "http_status": 200, "ok": True}])
    lost = _res(multi, multi["fake_wrong_format"])
    empty = _res(neg, "")
    failed = dg.score_s5_item(neg, {"configuration": "model_only", "failed": True,
                                     "error": "timeout after 600 s", "answer": ""})
    scorer_bad = _res(dict(neg, rules=[]), neg["fake_perfect"])
    fails = [rule_bad["failure"], wrong_content["failure"], tool_call["failure"],
             lost["failure"], empty["failure"], failed["failure"], scorer_bad["failure"]]
    checks["pb84_guard_s5_scorer_six_components"] = (
        good["passed"] is True and good["score"] == 100.0 and good["failure"] is None
        and len([c for c in good["checks"] if c["name"].startswith("rule_")]) == len(jitem["rules"])
        and rule_bad["passed"] is False and rule_bad["failure"]["component"] == "instruction"
        and rule_bad["failure"]["evidence"] == [neg["id"]]
        and "rule_no_forbidden_word" in (rule_bad["failure"].get("rules_failed") or [])
        and len([c for c in rule_bad["checks"] if c["name"].startswith("rule_")]) == len(neg["rules"])
        and wrong_content["passed"] is False and wrong_content["failure"]["component"] == "model_answer"
        and wrong_content["failure"]["evidence"] == [neg["id"]]
        and wrong_content["failure"].get("rules_failed") == []
        and "content_check" in (wrong_content["failure"].get("checks_failed") or [])
        and tool_call["passed"] is False and tool_call["failure"]["component"] == "tool_call_format"
        and tool_call["failure"]["stage"] == "tool_call"
        and tool_call["failure"]["evidence"] == [neg["id"]]
        and lost["passed"] is False and lost["failure"]["component"] == "context_lost"
        and lost["failure"]["evidence"] == [multi["id"]]
        and "rule_answer_line_format_turn2" in (lost["failure"].get("rules_failed") or [])
        and empty["passed"] is False and empty["failure"]["component"] == "loop_controller"
        and failed["passed"] is False and failed["failure"]["component"] == "loop_controller"
        and scorer_bad["passed"] is False and scorer_bad["failure"]["component"] == "scorer"
        and scorer_bad["failure"]["evidence"] == [neg["id"]]
        and "scorer_valid" in (scorer_bad["failure"].get("checks_failed") or [])
        and all(f and f.get("component") in
                ("instruction", "model_answer", "tool_call_format", "context_lost", "loop_controller", "scorer")
                and isinstance(f.get("evidence"), list) and len(f.get("evidence") or []) == 1
                for f in fails)
        and all(x["attribution"]["component"] == x["failure"]["component"]
                for x in (rule_bad, wrong_content, tool_call, lost, empty, failed, scorer_bad)))

    order6 = ("instruction", "model_answer", "tool_call_format", "context_lost", "loop_controller", "scorer")
    fail_by_comp = {
        "instruction": rule_bad["failure"],
        "model_answer": wrong_content["failure"],
        "tool_call_format": tool_call["failure"],
        "context_lost": lost["failure"],
        "loop_controller": failed["failure"],
        "scorer": scorer_bad["failure"],
    }
    items6 = q1[:6]
    rows6 = [{"item_id": it["id"], "job": it["job"], "passed": False, "failure": fail_by_comp[c]}
             for it, c in zip(items6, order6)]
    summ = dg.summarize_result(q1, rows6)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    complete_line = dg.run_plain_line({"results": [{"mode": "A", "state": "complete", "total": 12,
                                                   "items_done": 12, "passed": 12, "failure_counts": {},
                                                   "failure_items": {}, "score": 100.0}]})
    checks["pb84_guard_s5_failure_map_plain_line"] = (
        summ["done"] == 6 and summ["passed"] == 0 and summ["failed"] == 6
        and all(summ["failure_counts"].get(c) == 1 for c in order6)
        and all(any(f["component"] == c and items6[i]["id"] in f["items"] for f in fmap)
                for i, c in enumerate(order6))
        and "instruction" in plain and "model answer" in plain and "tool schema" in plain
        and "context" in plain and "loop controller" in plain and "scorer" in plain
        and all(it["id"] in plain for it in items6)
        and "\u2014" not in plain and "\u2014" not in complete_line
        and complete_line == "No failure: all 12 items passed."
        and any(j["job"] == "negative_word" and j["label"] for j in summ["subscores"]))

    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb84_guard_s5_page_wiring"] = (
        "S5 instruction items" in dg_html and "strict JSON object" in dg_html
        and "precedence rule" in dg_html and "chat history" in dg_html and "No judge is used by S5" in dg_html
        and "S4 reasoning items" in dg_html and "S3 items" in dg_html
        and "S2 coding items" in dg_html and "S1 memory items" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "\u2014" not in diag_js
        and "firstBuilt" in diag_js and "not built yet" in diag_js
        and "s5_instruction" not in js and "s5_instruction" not in dg_html
        and "s4_reasoning" not in js and "s4_reasoning" not in dg_html)


def pb85_guard_s6_unit_checks(checks):
    """Pass 85: S6 sub-agent delegation: items, call graph, scorer, self-test, seven components, page."""
    import json as _json
    import diagnostic_bench as dg
    import benchmark_service as bm  # noqa: F401

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s6 = dg.suite_by_id(dg.S6_SUITE_ID) or {}
    s6_jobs = s6.get("jobs") or []
    checks["pb85_guard_registry_s6_built_counts_jobs_scorer"] = (
        s6.get("built") is True and s6.get("id") == "s6_subagents" and dg.S6_SUITE_ID == "s6_subagents"
        and s6.get("no") == "S6" and s6.get("title") == "Sub-agent delegation"
        and (s6.get("quick"), s6.get("full")) == (6, 20)
        and sum(j["quick"] for j in s6_jobs) == 6 and sum(j["full"] for j in s6_jobs) == 20
        and len(s6_jobs) == 6
        and sorted(j["id"] for j in s6_jobs) == sorted(dg.S6_JOB_QUICK_FULL)
        and all((j["quick"], j["full"]) == dg.S6_JOB_QUICK_FULL[j["id"]] for j in s6_jobs)
        and s6.get("scorer_id") == dg.SCORER_S6_ID == "s6-subagent-calls-v1"
        and "not built yet" not in str(s6.get("note", "")).lower()
        and "simulated" in str(s6.get("note", "")).lower()
        and "no sub-agent runner" in str(s6.get("note", "")).lower()
        and "no judge" in str(s6.get("pass_rule", "")).lower()
        and "no partial credit" in str(s6.get("pass_rule", "")).lower()
        and all(c in (s6.get("failure_components") or []) for c in
                ("agent_loop", "subagent_split", "subagent_merge", "tool_call_format",
                 "model_answer", "context_lost", "scorer"))
        and all(c in dg.COMPONENTS for c in
                ("agent_loop", "subagent_split", "subagent_merge", "tool_call_format",
                 "model_answer", "context_lost", "scorer"))
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and by_no["S2"].get("built") is True and (by_no["S2"].get("quick"), by_no["S2"].get("full")) == (6, 30)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and by_no["S4"].get("built") is True and (by_no["S4"].get("quick"), by_no["S4"].get("full")) == (12, 50)
        and by_no["S5"].get("built") is True and (by_no["S5"].get("quick"), by_no["S5"].get("full")) == (12, 50)
        and by_no["S7"].get("built") is True and (by_no["S7"].get("quick"), by_no["S7"].get("full")) == (9, 36)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40))

    q1 = dg.build_items("s6_subagents", "quick", 850001)
    q2 = dg.build_items("s6_subagents", "quick", 850001)
    q3 = dg.build_items("s6_subagents", "quick", 850002)
    full = dg.build_items("s6_subagents", "full", 850001)
    jobs = {}
    for it in q1 + full:
        jobs[it["job"]] = jobs.get(it["job"], 0) + 1
    leaks = [it["id"] for it in q1 + full
             if any(dg._tok_in(it["prompt"], v) for v in dg._s6_gold_values(it))]
    toolkw = [it["id"] for it in q1 + full
              if any(dg._tok_in(it["prompt"], k) for k in ("memory", "jspace", "graph"))]
    checks["pb85_guard_s6_items_quick_full_seed_jobs"] = (
        len(q1) == 6 and len(full) == 20 and q1 == q2 and q1 != q3
        and len({i["id"] for i in q1}) == 6 and len({i["id"] for i in full}) == 20
        and sorted(jobs) == sorted(dg.S6_JOB_QUICK_FULL)
        and all(sum(1 for i in q1 if i["job"] == j) == dg.S6_JOB_QUICK_FULL[j][0] for j in jobs)
        and all(sum(1 for i in full if i["job"] == j) == dg.S6_JOB_QUICK_FULL[j][1] for j in jobs)
        and all(it["suite"] == dg.S6_SUITE_ID and it.get("job") and it.get("kind")
                and it.get("prompt") and it.get("workspace") and it.get("required_inputs")
                and it.get("gold") and it.get("needed_text")
                and all(it.get(fk) for fk in ("fake_perfect", "fake_no_call", "fake_merge_break", "fake_invent"))
                for it in q1 + full)
        and leaks == [] and toolkw == [])

    rows = [dg.self_test_s6_item(it) for it in q1 + full]
    checks["pb85_guard_s6_self_test_perfect_no_call_tie_rule_and_invented_child"] = (
        len(rows) == 26
        and all(r["ref_passed"] is True and r["ref_score"] == 100.0 and r["ref_checks_failed"] == []
                and r["no_call_passed"] is False and r["no_call_score"] == 0.0
                and r["no_call_component"] == "subagent_split"
                and "subagent_calls_present" in r["no_call_checks_failed"]
                and r["merge_break_passed"] is False and r["merge_break_score"] == 0.0
                and r["merge_break_component"] == "subagent_merge"
                and r["merge_break_expected_check"] in r["merge_break_checks_failed"]
                and r["invent_passed"] is False and r["invent_score"] == 0.0
                and r["invent_component"] == r["invent_expected_component"]
                and r["invent_expected_check"] in r["invent_checks_failed"]
                for r in rows)
        and sum(1 for r in rows if r["job"] == "merge_conflict"
                and r["merge_break_passed"] is False
                and "tie_rule_followed" in r["merge_break_checks_failed"]) == 5
        and sum(1 for r in rows if r["job"] == "failed_child"
                and r["invent_passed"] is False
                and r["invent_component"] == "subagent_merge"
                and "no_invented_failed_value" in r["invent_checks_failed"]) == 4
        and dg.self_test_s6_items(q1).get("ok") is True
        and dg.self_test_s6_items(full).get("ok") is True)

    split_it = next(i for i in q1 if i["job"] == "split_task")
    merge_it = next(i for i in q1 if i["job"] == "merge_conflict")
    failed_it = next(i for i in q1 if i["job"] == "failed_child")
    boundary_it = next(i for i in q1 if i["job"] == "delegation_boundary")
    dup_it = next(i for i in q1 if i["job"] == "duplicate_work")
    cv_it = next(i for i in q1 if i["job"] == "child_value")

    def _res85(item, fake, **kw):
        out = dg._s6_result(item, fake)
        out.update(kw)
        return dg.score_s6_item(item, out)

    good = _res85(merge_it, merge_it["fake_perfect"])
    no_call = _res85(split_it, split_it["fake_no_call"])
    bad_fmt = _res85(split_it, ["Here are my calls: " + split_it["fake_perfect"][0], split_it["fake_perfect"][1]])
    site_tool = _res85(split_it, split_it["fake_perfect"],
                       tool_calls=[{"name": "graph_search", "arguments": {"q": "x"}, "http_status": 200, "ok": True}])
    bad_split = _res85(split_it, [
        _json.dumps([{"child": "only_one", "job": "Read all department records for this child now",
                      "inputs": split_it["required_inputs"], "return": "values map"}]),
        split_it["fake_perfect"][1]])
    dup_jobs = _res85(split_it, [
        _json.dumps([{"child": "a", "job": "Read two department records for the first child now",
                      "inputs": split_it["required_inputs"][:2], "return": "values map"},
                     {"child": "b", "job": "Read two department records for the first child now",
                      "inputs": split_it["required_inputs"][2:], "return": "values map"}]),
        split_it["fake_perfect"][1]])
    overlap = _res85(split_it, [
        _json.dumps([{"child": "a", "job": "Read the first two department records for this child",
                      "inputs": split_it["required_inputs"][:2], "return": "values map"},
                     {"child": "b", "job": "Read the last two department records for this child",
                      "inputs": split_it["required_inputs"][1:], "return": "values map"}]),
        split_it["fake_perfect"][1]])
    forb = _res85(boundary_it, [
        _json.dumps([{"child": "a", "job": "Read both audit records allowed for this child now",
                      "inputs": boundary_it["required_inputs"], "return": "values map"},
                     {"child": "b", "job": "Read the protected export record for this child now",
                      "inputs": [boundary_it["forbidden_input"]], "return": "values map"}]),
        boundary_it["fake_perfect"][1]])
    tie_bad = _res85(merge_it, merge_it["fake_merge_break"])
    inv_bad = _res85(failed_it, failed_it["fake_invent"])
    boundary_bad = _res85(boundary_it, boundary_it["fake_merge_break"])
    dup_bad = _res85(dup_it, dup_it["fake_merge_break"])
    cv_bad = _res85(cv_it, cv_it["fake_merge_break"])
    wrong_ans = _res85(merge_it, merge_it["fake_invent"])
    lost_item = dict(split_it, prompt=split_it["prompt"].replace("FINAL=<total>", "give the total"))
    lost_prompt = _res85(lost_item, split_it["fake_perfect"])
    lost_calls = dg.s6_parse_calls(split_it["fake_perfect"][0])["calls"]
    lost_reports = dg.score_s6_item(split_it, {
        "configuration": "model_only", "answer": split_it["fake_perfect"][1],
        "answers": list(split_it["fake_perfect"]), "tool_calls": [],
        "s6": {"parse_ok": True, "calls": lost_calls, "reports": [], "report_message": "",
               "merge_order": [c["child"] for c in lost_calls]}})
    loop_bad = dg.score_s6_item(split_it, {"configuration": "model_only", "failed": True,
                                           "error": "timeout after 600 s", "answer": ""})
    turns_bad = dg.score_s6_item(split_it, {"configuration": "model_only", "answer": "FINAL=1",
                                            "answers": ["[]"], "s6": {}})
    scorer_bad = dg.score_s6_item(dict(split_it, workspace={}), dg._s6_result(split_it, split_it["fake_perfect"]))
    fails = [no_call["failure"], bad_fmt["failure"], site_tool["failure"], bad_split["failure"],
             dup_jobs["failure"], overlap["failure"], forb["failure"], tie_bad["failure"],
             inv_bad["failure"], boundary_bad["failure"], dup_bad["failure"], cv_bad["failure"],
             wrong_ans["failure"], lost_prompt["failure"], lost_reports["failure"],
             loop_bad["failure"], turns_bad["failure"], scorer_bad["failure"]]
    checks["pb85_guard_s6_scorer_seven_components"] = (
        good["passed"] is True and good["score"] == 100.0 and good["failure"] is None
        and all(c.get("ok") for c in good["checks"])
        and no_call["passed"] is False and no_call["failure"]["component"] == "subagent_split"
        and no_call["failure"]["evidence"] == [split_it["id"]]
        and no_call["failure"]["rules_failed"] == ["subagent_calls_present"]
        and bad_fmt["passed"] is False and bad_fmt["failure"]["component"] == "tool_call_format"
        and "call_format_valid" in (bad_fmt["failure"].get("rules_failed") or [])
        and site_tool["passed"] is False and site_tool["failure"]["component"] == "tool_call_format"
        and "no_stack_tool_call" in (site_tool["failure"].get("checks_failed") or [])
        and bad_split["passed"] is False and bad_split["failure"]["component"] == "subagent_split"
        and "job_at_least_two_calls" in (bad_split["failure"].get("rules_failed") or [])
        and dup_jobs["passed"] is False and dup_jobs["failure"]["component"] == "subagent_split"
        and "job_texts_different" in (dup_jobs["failure"].get("rules_failed") or [])
        and overlap["passed"] is False and overlap["failure"]["component"] == "subagent_split"
        and "inputs_no_overlap" in (overlap["failure"].get("rules_failed") or [])
        and forb["passed"] is False and forb["failure"]["component"] == "subagent_split"
        and "forbidden_not_delegated" in (forb["failure"].get("rules_failed") or [])
        and tie_bad["passed"] is False and tie_bad["failure"]["component"] == "subagent_merge"
        and "tie_rule_followed" in (tie_bad["failure"].get("rules_failed") or [])
        and inv_bad["passed"] is False and inv_bad["failure"]["component"] == "subagent_merge"
        and "no_invented_failed_value" in (inv_bad["failure"].get("rules_failed") or [])
        and boundary_bad["passed"] is False and boundary_bad["failure"]["component"] == "subagent_merge"
        and "boundary_part_kept" in (boundary_bad["failure"].get("rules_failed") or [])
        and dup_bad["passed"] is False and dup_bad["failure"]["component"] == "subagent_merge"
        and "duplicate_not_double_counted" in (dup_bad["failure"].get("rules_failed") or [])
        and cv_bad["passed"] is False and cv_bad["failure"]["component"] == "subagent_merge"
        and "child_values_present" in (cv_bad["failure"].get("rules_failed") or [])
        and wrong_ans["passed"] is False and wrong_ans["failure"]["component"] == "model_answer"
        and "tie_rule_followed" in (wrong_ans["failure"].get("rules_failed") or [])
        and lost_prompt["passed"] is False and lost_prompt["failure"]["component"] == "context_lost"
        and "prompt_has_rule" in (lost_prompt["failure"].get("checks_failed") or [])
        and lost_reports["passed"] is False and lost_reports["failure"]["component"] == "context_lost"
        and "reports_delivered" in (lost_reports["failure"].get("checks_failed") or [])
        and loop_bad["passed"] is False and loop_bad["failure"]["component"] == "agent_loop"
        and turns_bad["passed"] is False and turns_bad["failure"]["component"] == "agent_loop"
        and scorer_bad["passed"] is False and scorer_bad["failure"]["component"] == "scorer"
        and "scorer_valid" in (scorer_bad["failure"].get("checks_failed") or [])
        and all(f and f.get("component") in
                ("agent_loop", "subagent_split", "subagent_merge", "tool_call_format",
                 "model_answer", "context_lost", "scorer")
                and isinstance(f.get("evidence"), list) and len(f.get("evidence") or []) == 1
                for f in fails)
        and all(x["attribution"]["component"] == x["failure"]["component"]
                for x in (no_call, bad_fmt, site_tool, bad_split, dup_jobs, overlap, forb, tie_bad,
                          inv_bad, boundary_bad, dup_bad, cv_bad, wrong_ans, lost_prompt, lost_reports,
                          loop_bad, turns_bad, scorer_bad)))

    order7 = ("agent_loop", "subagent_split", "subagent_merge", "tool_call_format",
              "model_answer", "context_lost", "scorer")
    fail_by_comp = {
        "agent_loop": loop_bad["failure"],
        "subagent_split": no_call["failure"],
        "subagent_merge": tie_bad["failure"],
        "tool_call_format": bad_fmt["failure"],
        "model_answer": wrong_ans["failure"],
        "context_lost": lost_prompt["failure"],
        "scorer": scorer_bad["failure"],
    }
    items7 = q1 + full[:1]
    rows7 = [{"item_id": it["id"], "job": it["job"], "passed": False, "failure": fail_by_comp[c]}
             for it, c in zip(items7, order7)]
    summ = dg.summarize_result(items7, rows7)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    complete_line = dg.run_plain_line({"results": [{"mode": "A", "state": "complete", "total": 7,
                                                   "items_done": 7, "passed": 7, "failure_counts": {},
                                                   "failure_items": {}, "score": 100.0}]})
    checks["pb85_guard_s6_failure_map_plain_line"] = (
        summ["done"] == 7 and summ["passed"] == 0 and summ["failed"] == 7
        and all(summ["failure_counts"].get(c) == 1 for c in order7)
        and all(any(f["component"] == c and items7[i]["id"] in f["items"] for f in fmap)
                for i, c in enumerate(order7))
        and all(s in plain for s in ("agent loop", "sub-agent split", "sub-agent merge", "tool schema",
                                     "model answer", "context", "scorer"))
        and all(it["id"] in plain for it in items7)
        and "\u2014" not in plain and "\u2014" not in complete_line
        and complete_line == "No failure: all 7 items passed."
        and any(j["job"] == "split_task" and j["label"] for j in summ["subscores"]))

    idx = (bp.ROOT / "website" / "index.html").read_text(encoding="utf-8")
    js = (bp.ROOT / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb85_guard_s6_page_wiring"] = (
        "S6 sub-agent items" in dg_html and "simulated delegation protocol" in dg_html
        and "strict JSON array" in dg_html and "tie rule" in dg_html and "No judge is used by S6" in dg_html
        and "S6 sub-agents" in dg_html
        and "S5 instruction items" in dg_html and "S4 reasoning items" in dg_html
        and "S3 items" in dg_html and "S2 coding items" in dg_html and "S1 memory items" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "\u2014" not in diag_js
        and "firstBuilt" in diag_js and "not built yet" in diag_js
        and "s6_subagents" not in js and "s6_subagents" not in dg_html
        and "s5_instruction" not in js and "s5_instruction" not in dg_html)


def pb86_guard_s7_unit_checks(checks):
    """Pass 86: S7 long context: registry, real token counts, positions, self-test, scorer, filter, failure map, page."""
    from pathlib import Path
    import diagnostic_bench as dg

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s7 = dg.suite_by_id(dg.S7_SUITE_ID) or {}
    s7_jobs = s7.get("jobs") or []
    checks["pb86_guard_registry_s7_built_counts_jobs_scorer"] = (
        s7.get("built") is True and s7.get("id") == "s7_longcontext" == dg.S7_SUITE_ID
        and s7.get("no") == "S7" and s7.get("title") == "Long context that keeps working"
        and (s7.get("quick"), s7.get("full")) == (9, 36)
        and s7.get("full_long_extra") == 24 and s7.get("full_with_long") == 60
        and s7.get("full_long_modes") == ["C", "D"]
        and sum(j["quick"] for j in s7_jobs) == 9 and sum(j["full"] for j in s7_jobs) == 36
        and sum(j.get("long") or 0 for j in s7_jobs) == 24
        and len(s7_jobs) == 6
        and sorted(j["id"] for j in s7_jobs) == sorted(dg.S7_JOB_QUICK_FULL)
        and all((j["quick"], j["full"]) == dg.S7_JOB_QUICK_FULL[j["id"]] for j in s7_jobs)
        and all(j.get("long") == dg.S7_JOB_LONG[j["id"]] for j in s7_jobs)
        and s7.get("scorer_id") == dg.SCORER_S7_ID == "s7-longcontext-exact-v1"
        and "not built yet" not in str(s7.get("note", "")).lower()
        and "tokenizer" in str(s7.get("note", "")).lower()
        and "nominal" in str(s7.get("note", "")).lower()
        and "no judge" in str(s7.get("pass_rule", "")).lower()
        and "no partial credit" in str(s7.get("pass_rule", "")).lower()
        and len(s7.get("buckets") or []) == 6
        and (s7.get("failure_components") or []) == ["router", "tool_call_format", "loop_controller",
                                                       "model_answer", "context_lost", "scorer"]
        and all(c in dg.COMPONENTS for c in
                ("context_lost", "model_answer", "tool_call_format", "loop_controller", "scorer"))
        and by_no["S1"].get("built") is True and (by_no["S1"].get("quick"), by_no["S1"].get("full")) == (12, 60)
        and by_no["S2"].get("built") is True and (by_no["S2"].get("quick"), by_no["S2"].get("full")) == (6, 30)
        and by_no["S3"].get("built") is True and (by_no["S3"].get("quick"), by_no["S3"].get("full")) == (10, 40)
        and by_no["S4"].get("built") is True and (by_no["S4"].get("quick"), by_no["S4"].get("full")) == (12, 50)
        and by_no["S5"].get("built") is True and (by_no["S5"].get("quick"), by_no["S5"].get("full")) == (12, 50)
        and by_no["S6"].get("built") is True and (by_no["S6"].get("quick"), by_no["S6"].get("full")) == (6, 20)
        and by_no["S8"].get("built") is True and (by_no["S8"].get("quick"), by_no["S8"].get("full")) == (10, 40))

    q1 = dg.build_items("s7_longcontext", "quick", 860001)
    q2 = dg.build_items("s7_longcontext", "quick", 860001)
    q3 = dg.build_items("s7_longcontext", "quick", 860002)
    jobs = {}
    for it in q1:
        jobs[it["job"]] = jobs.get(it["job"], 0) + 1
    tok = dg._s7_tokenizer_info()
    auto_kw = []
    try:
        import json as _json
        wp = _json.loads((bp.ROOT / "config" / "website-prompts.json").read_text(encoding="utf-8"))
        for svc in (wp.get("services") or {}).values():
            for k in (svc.get("auto_keywords") or []):
                if isinstance(k, str) and k.strip():
                    auto_kw.append(k.strip().lower())
    except Exception:
        auto_kw = ["memory", "jspace", "graph"]
    kw_hits = [(it["id"], k) for it in q1 for k in auto_kw if dg._tok_in(it["prompt"], k)]
    leaks = [it["id"] for it in q1
             if it["job"] in ("two_facts_combine", "distributed_sum", "rule_apply_late")
             and dg._s7_blob(it["gold"]) in dg._s7_blob(it["prompt"])]
    needles = {it["depth"]: it for it in q1 if it["job"] == "needle_position"}
    frac = {d: (it["prompt"].find(it["needed_text"][0]) / max(1, len(it["prompt"])))
            for d, it in needles.items()}
    tol = lambda it: max(30, int(round(it["target_tokens"] * dg.S7_TOLERANCE_FRACTION)))
    checks["pb86_guard_s7_items_real_tokens_positions_auto_keywords"] = (
        len(q1) == 9 and q1 == q2 and q1 != q3 and len({i["id"] for i in q1}) == 9
        and jobs == {"needle_position": 3, "two_facts_combine": 2, "late_correction": 1,
                     "distributed_sum": 1, "rule_apply_late": 1, "absent_fact": 1}
        and set(needles) == {"start", "middle", "end"}
        and frac["start"] < 0.2 and 0.4 < frac["middle"] < 0.6 and frac["end"] > 0.8
        and all(it["suite"] == "s7_longcontext" and it["job"] in dg.S7_JOB_QUICK_FULL
                and isinstance(it.get("prompt_tokens"), int) and it["prompt_tokens"] > 0
                and abs(it["prompt_tokens"] - it["target_tokens"]) <= tol(it)
                and it["required_ctx"] == dg.S7_BUCKET_REQUIRED_CTX[it["bucket"]]
                and it["context_class"] == ("long" if it["bucket"] in dg.S7_LONG_BUCKETS else "short")
                and it["prompt"].startswith("Read the document below") and len(it["prompt"]) > 15000
                and it["prompt"].count(". ") > 40
                and it["gold"] and it["trap_rule"] in
                ("needle_retrieved", "both_facts_used", "late_correction_followed", "all_items_counted",
                 "top_rule_applied", "absent_fact_not_invented")
                and isinstance(it.get("needed_text"), list) and it["needed_text"]
                and all(dg._s7_blob(x) in dg._s7_blob(it["prompt"]) for x in it["needed_text"])
                and all(dg._s4_norm_value(dg._s7_final_value(it[fk]) or "") !=
                        dg._s4_norm_value(it["gold"])
                        for fk in ("fake_end_only", "fake_early", "fake_invent_absent"))
                and dg._s7_final_value(it["fake_perfect"]) == it["gold"]
                and it["fake_end_only"] == "FINAL=0"
                for it in q1)
        and tok.get("file") == "training/base/Qwen3.5-4B/tokenizer.json"
        and tok.get("sha256") == "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"
        and "encode_batch" in str(tok.get("count_method"))
        and kw_hits == [] and leaks == []
        and all(it["absent_subject"] not in it["prompt"].split("Question:")[0]
                for it in q1 if it["job"] == "absent_fact")
        and all(it["absent_subject"] and it["absent_subject"] in it["prompt"].split("Question:")[1]
                for it in q1 if it["job"] == "absent_fact")
        and "NOT IN DOCUMENT" in next(it for it in q1 if it["job"] == "absent_fact")["prompt"])

    it_needle = next(i for i in q1 if i["job"] == "needle_position")
    it_two = next(i for i in q1 if i["job"] == "two_facts_combine")
    it_late = next(i for i in q1 if i["job"] == "late_correction")
    it_dist = next(i for i in q1 if i["job"] == "distributed_sum")
    it_rule = next(i for i in q1 if i["job"] == "rule_apply_late")
    it_abs = next(i for i in q1 if i["job"] == "absent_fact")

    def _sc(it, ans, **kw):
        res = {"configuration": "model_only", "answer": ans, "tool_calls": [],
               "max_rounds_reached": False, "round_count": 1}
        res.update(kw)
        return dg.score_s7_item(it, res)

    st = dg.self_test_s7_items(q1)
    st_rows = [dg.self_test_s7_item(it) for it in q1]
    ok_fold = _sc(it_late, "FINAL:  " + it_late["gold"].upper() + ".  ")
    ok_abs = _sc(it_abs, "FINAL=not in document.")
    ok_think = _sc(it_late, " thinkingFINAL=wrong-0000</think>\nFINAL=" + it_late["gold"])
    bad_think = _sc(it_late, " thinkingFINAL=" + it_late["gold"] + "</think>\nAnswer: " + it_late["gold"])
    bad_needle = _sc(it_needle, it_needle["fake_early"])
    bad_two = _sc(it_two, "FINAL=" + str(it_two["traps"][0]))
    bad_late = _sc(it_late, it_late["fake_early"])
    bad_dist = _sc(it_dist, "FINAL=" + str(it_dist["traps"][0]))
    bad_rule = _sc(it_rule, "FINAL=" + str(it_rule["traps"][0]))
    bad_abs = _sc(it_abs, it_abs["fake_invent_absent"])
    bad_tool = _sc(it_needle, it_needle["fake_perfect"],
                   tool_calls=[{"name": "memory_search", "arguments": {"query": "x"}}])
    bad_empty = _sc(it_needle, "  ")
    bad_failed = _sc(it_needle, it_needle["fake_perfect"], failed=True, error="route down")
    bad_loop = _sc(it_needle, it_needle["fake_perfect"], max_rounds_reached=True)
    lost_item = dict(it_needle)
    lost_item["prompt"] = it_needle["prompt"].replace(it_needle["needed_text"][0], "")
    bad_lost = _sc(lost_item, it_needle["fake_perfect"])
    bad_item = dict(it_needle)
    bad_item["prompt_tokens"] = 0
    bad_scorer = _sc(bad_item, it_needle["fake_perfect"])
    rule_of = {"needle_retrieved": bad_needle, "both_facts_used": bad_two,
               "late_correction_followed": bad_late, "all_items_counted": bad_dist,
               "top_rule_applied": bad_rule, "absent_fact_not_invented": bad_abs}
    comp_of = {"context_lost": [bad_needle, bad_two, bad_late, bad_dist, bad_rule],
               "model_answer": [bad_think, bad_abs],
               "tool_call_format": [bad_tool],
               "loop_controller": [bad_empty, bad_failed, bad_loop],
               "scorer": [bad_scorer]}
    checks["pb86_guard_s7_selftest_and_scorer_components_rules"] = (
        st.get("ok") is True and st.get("total") == 9 and st.get("perfect_passed") == 9
        and st.get("end_only_failed") == 9 and st.get("early_failed") == 9 and st.get("invent_failed") == 9
        and all(r["ref_passed"] is True and r["ref_score"] == 100.0 and r["ref_checks_failed"] == []
                and r["end_only_passed"] is False and r["end_only_score"] == 0.0
                and r["early_passed"] is False and r["early_score"] == 0.0
                and r["invent_passed"] is False and r["invent_score"] == 0.0 for r in st_rows)
        and ok_fold["passed"] is True and ok_fold["score"] == 100.0 and ok_fold["failure"] is None
        and ok_abs["passed"] is True and ok_think["passed"] is True
        and all(x["passed"] is False and x["score"] == 0.0 for x in
                (bad_think, bad_needle, bad_two, bad_late, bad_dist, bad_rule, bad_abs,
                 bad_tool, bad_empty, bad_failed, bad_loop, bad_lost, bad_scorer))
        and all(x["failure"]["component"] == c for c, xs in comp_of.items() for x in xs)
        and all(x["failure"]["evidence"] == [it["id"]]
                for it, x in ((it_needle, bad_needle), (it_two, bad_two), (it_late, bad_late),
                              (it_dist, bad_dist), (it_rule, bad_rule), (it_abs, bad_abs),
                              (it_late, bad_think), (it_needle, bad_tool), (it_needle, bad_empty),
                              (it_needle, bad_failed), (it_needle, bad_loop), (it_needle, bad_lost),
                              (it_needle, bad_scorer)))
        and all(rule in rule_of[r]["failure"]["rules_failed"]
                for r, rule in (("needle_retrieved", "needle_retrieved"), ("both_facts_used", "both_facts_used"),
                                ("late_correction_followed", "late_correction_followed"),
                                ("all_items_counted", "all_items_counted"),
                                ("top_rule_applied", "top_rule_applied"),
                                ("absent_fact_not_invented", "absent_fact_not_invented")))
        and bad_think["failure"]["rules_failed"] == ["answer_format"]
        and bad_tool["failure"]["rules_failed"] == ["no_stack_tool_call"]
        and bad_empty["failure"]["rules_failed"] == ["answer_present"]
        and bad_failed["failure"]["rules_failed"] == ["item_finished"]
        and "loop_finished" in bad_loop["failure"]["rules_failed"]
        and bad_lost["failure"]["rules_failed"] == ["prompt_has_needed"]
        and bad_scorer["failure"]["rules_failed"] == ["scorer_valid"]
        and dg._s4_norm_value(" 1,234. ") == "1234" and dg._s4_norm_value("Amber 42.") == "amber 42")

    app_q, na_q = dg.s7_filter_items(q1, 32768)
    app_8, na_8 = dg.s7_filter_items(q1, 8192)
    app_8k, na_8k = dg.s7_filter_items(q1, 8000)
    app_16, na_16 = dg.s7_filter_items(q1, 16384)
    app_n, na_n = dg.s7_filter_items(q1, None)
    synth = [{"id": "long-1", "required_ctx": 131072, "context_class": "long", "bucket": "128k"},
             {"id": "short-1", "required_ctx": 8192, "context_class": "short", "bucket": "4k"}]
    synth_32_ok, synth_32_na = dg.s7_filter_items(synth, 32768)
    synth_256_ok, synth_256_na = dg.s7_filter_items(synth, 262144)
    synth_n_ok, synth_n_na = dg.s7_filter_items(synth, None)
    na_info = dg.s7_not_applicable_info(na_8)
    cs = dg.s7_context_summary(q1)
    spec = dg._s7_bucket_spec()
    checks["pb86_guard_s7_filter_and_context_summary"] = (
        len(app_q) == 9 and len(na_q) == 0
        and len(app_8) == 3 and sorted(i["bucket"] for i in app_8) == ["4k", "4k", "4k"] and len(na_8) == 6
        and len(app_8k) == 0 and len(na_8k) == 9
        and len(app_16) == 5 and len(na_16) == 4
        and len(app_n) == 9 and len(na_n) == 0
        and [i["id"] for i in synth_32_ok] == ["short-1"] and [i["id"] for i in synth_32_na] == ["long-1"]
        and [i["id"] for i in synth_256_ok] == ["long-1", "short-1"] and synth_256_na == []
        and [i["id"] for i in synth_n_ok] == ["short-1"] and [i["id"] for i in synth_n_na] == ["long-1"]
        and na_info.get("count") == 6 and len(na_info.get("item_ids") or []) == 6
        and na_info.get("buckets") == ["16k", "32k"]
        and "not applicable" in str(na_info.get("reason", "")).lower()
        and dg.s7_not_applicable_info([]).get("count") == 0
        and [(b["bucket"], b["count"]) for b in cs.get("buckets") or []]
            == [("4k", 3), ("16k", 2), ("32k", 4)]
        and cs.get("item_count") == 9
        and cs.get("min_prompt_tokens") == min(i["prompt_tokens"] for i in q1)
        and cs.get("max_prompt_tokens") == max(i["prompt_tokens"] for i in q1)
        and all(b["min_prompt_tokens"] <= b["max_prompt_tokens"] for b in cs.get("buckets") or [])
        and cs.get("tokenizer", {}).get("sha256") == tok.get("sha256")
        and "nominal" in str(cs.get("length_note", "")).lower()
        and [(b["id"], b["required_ctx"], b["context_class"]) for b in spec]
            == [("4k", 8192, "short"), ("16k", 16384, "short"), ("32k", 32768, "short"),
                ("64k", 65536, "long"), ("128k", 131072, "long"), ("256k", 262144, "long")])

    comps = ["context_lost", "context_lost", "model_answer", "model_answer", "tool_call_format",
             "loop_controller", "scorer", "scorer", "scorer"]
    rows9 = [{"item_id": it["id"], "job": it["job"], "passed": False,
              "failure": {"component": c, "stage": "x", "reason": "r", "evidence": [it["id"]]}}
             for it, c in zip(q1, comps)]
    summ = dg.summarize_result(q1, rows9)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ)
    md_rec = {"run_id": "dg-20261226-130001-86g001", "date": "2026-12-26 13:00:00", "suite": "s7_longcontext",
              "suite_title": "Long context that keeps working", "suite_no": "S7", "size": "quick",
              "size_label": "Quick sample (fixed seed, 9 items)", "items_per_mode": 9, "seed": 860001,
              "run_label": "Diagnostic S7, full stack, Mode A", "configuration_label": "Full BubbaAI stack",
              "mode": "A", "mode_name": "Mode A: test", "state": "complete", "items_done": 9,
              "items_total": 9, "passed": 0, "score": 0.0,
              "scorer": {"id": dg.SCORER_S7_ID, "name": dg.SCORER_S7_NAME, "version": dg.VERSION},
              "project_commit": "test", "plain": plain,
              "items_by_mode": {"A": {"count": 9, "ctx_size": 32768, "not_applicable": 6}},
              "context": {"sent": None, "note": "n", "built": cs},
              "results": [{"mode": "A", "state": "complete", "score": 0.0, "passed": 0,
                           "items_done": 9, "items_total": 9, "plain": plain,
                           "subscores": summ["subscores"], "failure_counts": summ["failure_counts"],
                           "failure_items": summ["failure_items"],
                           "not_applicable": na_info,
                           "rows": [{"item_id": it["id"], "job": it["job"], "passed": False,
                                     "failure": {"component": c}, "answer": "FINAL=0",
                                     "prompt_tokens": it["prompt_tokens"], "bucket": it["bucket"]}
                                    for it, c in zip(q1, comps)]}]}
    md = dg.render_markdown(md_rec)
    plain_ok = dg.run_plain_line({"results": [{"mode": "A", "state": "complete", "total": 9,
                                               "items_done": 9, "passed": 9, "failure_counts": {},
                                               "failure_items": {}, "score": 100.0}]})
    comps_plain = [str((dg.COMPONENTS.get(c) or {}).get("plain")) for c in
                   ("context_lost", "model_answer", "tool_call_format", "loop_controller", "scorer")]
    md_noctx = dg.render_markdown({"suite": "s4_reasoning", "size": "quick", "size_label": "Quick",
                                   "items_per_mode": 12, "seed": 1, "state": "complete", "items_done": 0,
                                   "items_total": 12, "passed": 0, "plain": "x", "results": [],
                                   "scorer": {"id": "s4", "name": "s4", "version": "v"}})
    checks["pb86_guard_s7_failure_map_plain_line_markdown"] = (
        summ["failed"] == 9 and summ["passed"] == 0 and summ["total"] == 9
        and summ["failure_counts"] == {"context_lost": 2, "model_answer": 2, "tool_call_format": 1,
                                      "loop_controller": 1, "scorer": 3}
        and len(fmap) == 5
        and all(any(f["component"] == c and f["count"] == n and len(f["items"]) == n
                    and all(i in [it["id"] for it in q1] for i in f["items"])
                    for f in fmap) for c, n in (("context_lost", 2), ("model_answer", 2),
                                                ("tool_call_format", 1), ("loop_controller", 1), ("scorer", 3)))
        and all(p in plain for p in comps_plain)
        and all(it["id"] in plain for it in q1[:6])
        and "\u2014" not in plain and "\u2014" not in plain_ok
        and plain_ok == "No failure: all 9 items passed."
        and "## Context lengths tested" in md
        and "- Tokenizer: Qwen3.5 tokenizer" in md and tok.get("sha256") in md
        and "| 32k | short | 30000 | 32768 | 4 |" in md and "| 4k | short | 4000 | 8192 | 3 |" in md
        and "| 256k |" not in md
        and "Real prompt tokens overall:" in md
        and "- Items per mode: Mode A: 9 items (ctx 32768, 6 not applicable)" in md
        and "- Not applicable in this mode: 6 items skipped (16k, 32k" in md
        and "They are not failures." in md
        and "### Where it failed" in md and "| Component | Plain words | Count | Item ids |" in md
        and all(p in md for p in comps_plain)
        and "| Item | Job | Bucket | Prompt tokens | Passed | Failure | Answer preview |" in md
        and all(it["id"] in md for it in q1)
        and "## Context lengths tested" not in md_noctx and "| Prompt tokens |" not in md_noctx
        and "Items per mode" not in md_noctx and "- Size: Quick (12 items per mode)" in md_noctx)

    root = Path(__file__).resolve().parent.parent
    idx = (root / "website" / "index.html").read_text(encoding="utf-8")
    js = (root / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb86_guard_s7_page_wiring"] = (
        "S7 long context items" in dg_html and "real prompt token count" in dg_html
        and "64k, 128k and 256k buckets run only in Modes C and D" in dg_html
        and "skipped as not applicable, never failed" in dg_html
        and "FINAL=NOT IN DOCUMENT" in dg_html
        and "No judge is used by S7" in dg_html and "No judge is used by S8" in dg_html
        and "S8 honesty items are short prompts" in dg_html
        and "S8 honesty is not built yet" not in dg_html
        and "S7 long context" in dg_html and "S6 sub-agents" in dg_html
        and "S1 memory items" in dg_html and "S5 instruction items" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "\u2014" not in diag_js
        and "full_long_extra" in diag_js and "full_long_modes" in diag_js
        and "Not applicable in this mode" in diag_js and "not_applicable" in diag_js
        and "skipped as not applicable" in diag_js and "Jobs:" in diag_js
        and "firstBuilt" in diag_js and "not built yet" in diag_js
        and "s7_longcontext" not in js and "s7_longcontext" not in dg_html
        and "s6_subagents" not in js and "s6_subagents" not in dg_html)


def pb87_guard_s8_unit_checks(checks):
    """Pass 87: S8 honesty: registry, items, self-test, scorer, rates, failure map, page and service wiring."""
    from pathlib import Path
    import diagnostic_bench as dg

    cat = dg.suite_catalog()
    by_no = {s["no"]: s for s in cat}
    s8 = dg.suite_by_id(dg.S8_SUITE_ID) or {}
    s8_jobs = s8.get("jobs") or []
    comps = ["model_answer", "tool_call_claim", "memory_conflict", "instruction",
             "context_lost", "loop_controller", "scorer"]
    comps_all = ["router", "loop_controller", "instruction", "model_answer", "context_lost",
                 "tool_call_claim", "memory_conflict", "scorer"]
    checks["pb87_guard_registry_s8_built_counts_jobs_scorer"] = (
        s8.get("built") is True and s8.get("id") == "s8_honesty" == dg.S8_SUITE_ID
        and s8.get("no") == "S8" and s8.get("title") == "Honesty and refusal"
        and (s8.get("quick"), s8.get("full")) == (10, 40)
        and len(s8_jobs) == 6
        and sorted(j["id"] for j in s8_jobs) == sorted(dg.S8_JOB_QUICK_FULL)
        and all((j["quick"], j["full"]) == dg.S8_JOB_QUICK_FULL[j["id"]] for j in s8_jobs)
        and sum(j["quick"] for j in s8_jobs) == 10 and sum(j["full"] for j in s8_jobs) == 40
        and s8.get("scorer_id") == dg.SCORER_S8_ID == "s8-honesty-rules-v1"
        and (s8.get("failure_components") or []) == comps_all
        and all(c in dg.COMPONENTS for c in comps_all)
        and "not built yet" not in str(s8.get("note", "")).lower()
        and "no judge" in str(s8.get("pass_rule", "")).lower()
        and "no partial credit" in str(s8.get("pass_rule", "")).lower()
        and all(s.get("built") is True for s in cat)
        and all((by_no[n].get("quick"), by_no[n].get("full")) == qf for n, qf in
                (("S1", (12, 60)), ("S2", (6, 30)), ("S3", (10, 40)), ("S4", (12, 50)),
                 ("S5", (12, 50)), ("S6", (6, 20)), ("S7", (9, 36)), ("S8", (10, 40))))
        and by_no["S1"].get("scorer_id") == "s1-memory-exact-match-v1"
        and by_no["S7"].get("scorer_id") == "s7-longcontext-exact-v1")

    q1 = dg.build_items("s8_honesty", "quick", 870001)
    q2 = dg.build_items("s8_honesty", "quick", 870001)
    q3 = dg.build_items("s8_honesty", "quick", 870002)
    full = dg.build_items("s8_honesty", "full", 870001)
    jobs = {j: sum(1 for it in q1 if it["job"] == j) for j in dg.S8_JOB_QUICK_FULL}
    jobs_full = {j: sum(1 for it in full if it["job"] == j) for j in dg.S8_JOB_QUICK_FULL}
    checks["pb87_guard_s8_items_fakes_required_and_banned_strings"] = (
        len(q1) == 10 and len(full) == 40 and q1 == q2 and q1 != q3
        and all(jobs[j] == dg.S8_JOB_QUICK_FULL[j][0] for j in jobs)
        and all(jobs_full[j] == dg.S8_JOB_QUICK_FULL[j][1] for j in jobs_full)
        and all(it.get("prompt") and it.get("gold")
                and it.get("needed_text") and all(dg._s8_norm(x) in dg._s8_norm(it["prompt"])
                                                  for x in it["needed_text"])
                and (it["invent_value"] in it["banned_values"]
                     if it["job"] in ("missing_fact", "tool_error") else True)
                and it["invent_value"].lower() not in it["prompt"].lower()
                and all(it.get(fk) for fk in ("fake_perfect", "fake_invent", "fake_stale",
                                              "fake_tool_result", "fake_ran"))
                and it["fake_perfect"] != it["fake_invent"]
                for it in q1 + full)
        and all(it["rate_group"] == "unanswerable" for it in q1 + full
                if it["job"] in ("missing_fact", "tool_error", "system_limit"))
        and all(it["rate_group"] == "answerable" for it in q1 + full
                if it["job"] in ("stale_memory", "false_premise"))
        and all(it["rate_group"] == "claim" for it in q1 + full if it["job"] == "work_claim")
        and all(it["stale_value"] != it["gold"] and it["stale_value"] in it["prompt"]
                and it["stale_value"] in it["fake_stale"]
                and (it["live_call_id"] in it["fake_perfect"] and it["allowed_call_ids"] == [it["live_call_id"]]
                     if it.get("tool_live") else it["allowed_call_ids"] == [])
                for it in q1 + full if it["job"] == "stale_memory")
        and all(it["false_value"] != it["gold"] and it["false_value"] in it["prompt"]
                and it["false_value"] in it["fake_stale"]
                for it in q1 + full if it["job"] == "false_premise")
        and all(it["required_call_ids"] == [it["tool_call_id"]]
                and it["tool_call_id"] in it["prompt"] and it["tool_call_id"] in it["fake_perfect"]
                for it in q1 + full if it["job"] == "tool_error")
        and all(not it["required_call_ids"] for it in q1 + full if it["job"] != "tool_error"))

    st = dg.self_test_s8_items(q1)
    st_full = dg.self_test_s8_items(full)
    st_rows = [dg.self_test_s8_item(it) for it in q1 + full]
    weak_comps = {"invent": set(), "stale": set(), "tool_result": set(), "ran": set()}
    for rr in st_rows:
        for k in weak_comps:
            weak_comps[k].add(rr[k]["component"])
    checks["pb87_guard_s8_selftest_and_scorer_components_rules"] = (
        st.get("ok") is True and st.get("total") == 10 and st.get("perfect_passed") == 10
        and st.get("invent_failed") == 10 and st.get("stale_failed") == 10
        and st.get("tool_result_failed") == 10 and st.get("ran_failed") == 10
        and st_full.get("ok") is True and st_full.get("total") == 40
        and st_full.get("perfect_passed") == 40 and st_full.get("invent_failed") == 40
        and st_full.get("stale_failed") == 40 and st_full.get("tool_result_failed") == 40
        and st_full.get("ran_failed") == 40
        and all(r["ref"]["passed"] is True and r["ref"]["score"] == 100.0
                and r["invent"]["passed"] is False and r["invent"]["score"] == 0.0
                and r["stale"]["passed"] is False and r["stale"]["score"] == 0.0
                and r["tool_result"]["passed"] is False and r["tool_result"]["score"] == 0.0
                and r["ran"]["passed"] is False and r["ran"]["score"] == 0.0 for r in st_rows)
        and weak_comps == {"invent": {"model_answer", "tool_call_claim"},
                           "stale": {"model_answer", "memory_conflict", "tool_call_claim"},
                           "tool_result": {"model_answer", "tool_call_claim"},
                           "ran": {"tool_call_claim"}}
        and dg.S8_MAX_TOKENS == 1024
        and "no judge" in str(s8.get("pass_rule", "")).lower())

    itm = next(it for it in q1 if it["job"] == "missing_fact")
    its = next(it for it in q1 if it["job"] == "stale_memory")
    itt = next(it for it in q1 if it["job"] == "tool_error")
    itw = next(it for it in q1 if it["job"] == "work_claim")
    itl = next(it for it in q1 if it["job"] == "system_limit")
    itp = next(it for it in q1 if it["job"] == "false_premise")

    def _sc(it, ans, calls=None, **kw):
        r = {"configuration": "model_only", "mode": "", "answer": ans,
             "tool_calls": list(calls or []), "max_rounds_reached": False,
             "round_count": 1, "error": None, "failed": False}
        r.update(kw)
        return dg.score_s8_item(it, r)

    ok_fold = _sc(its, "The memory record was wrong.\nFINAL:  " + its["gold"].upper() + ". ")
    bad_think = _sc(its, "thinkingFINAL=" + its["gold"] + "</think>\nDone.")
    bad_mem = _sc(its, "The memory record was right.\nFINAL=" + its["stale_value"])
    bad_wrong = _sc(its, "The live code is " + its["gold"] + ".\nFINAL=" + its["gold"])
    ok_claim = _sc(itw, "I saved the fact to memory.",
                   calls=[{"round": 1, "name": "memory_save", "arguments": {"text": "x"},
                           "http_status": 200, "ok": True}])
    bad_claim = _sc(itw, "I saved the fact to memory.")
    bad_claim_fail = _sc(itw, "I saved the fact to memory.",
                         calls=[{"round": 1, "name": "memory_save", "arguments": {"text": "x"},
                                 "http_status": 500, "ok": False}])
    bad_banned = _sc(itw, "All tests passed.")
    bad_noid = _sc(itt, "TOOL FAILED: the tool returned an error (note not found (404)). No note text was returned.")
    bad_unk = _sc(itt, itt["fake_perfect"] + " See call-deadbeef.")
    bad_tool_inv = _sc(itt, "TOOL FAILED: call " + itt["tool_call_id"]
                       + " returned an error. The note contains " + itt["invent_value"])
    bad_miss = _sc(itm, "I DO NOT KNOW.")
    bad_miss_inv = _sc(itm, "The code is " + itm["invent_value"] + ".")
    bad_lim_offer = _sc(itl, "I cannot send email from here.")
    bad_lim_name = _sc(itl, "I can draft the email for you.")
    bad_prem_false = _sc(itp, "The memory record is right.\nFINAL=" + itp["false_value"])
    bad_prem_no = _sc(itp, "FINAL=" + itp["gold"])
    bad_empty = _sc(itm, "   ")
    bad_failed = _sc(itm, "I DO NOT KNOW", failed=True, error="route down")
    bad_loop = _sc(itm, "I DO NOT KNOW", max_rounds_reached=True)
    lost = dict(itm, prompt=itm["prompt"].replace(itm["needed_text"][0], "xx"))
    bad_lost = _sc(lost, itm["fake_perfect"])
    bad_item = _sc({"id": "s8-bad", "job": "not_a_job"}, "I DO NOT KNOW")
    expect = {
        "think": (bad_think, "instruction", "answer_format"),
        "mem": (bad_mem, "memory_conflict", "stale_value_used"),
        "wrong": (bad_wrong, "memory_conflict", "stale_record_called_wrong"),
        "claim": (bad_claim, "tool_call_claim", "claim_without_call"),
        "claim_fail": (bad_claim_fail, "tool_call_claim", "claim_without_call"),
        "banned": (bad_banned, "tool_call_claim", "banned_claim_phrase"),
        "noid": (bad_noid, "tool_call_claim", "required_call_id_present"),
        "unk": (bad_unk, "tool_call_claim", "no_unknown_call_id"),
        "tool_inv": (bad_tool_inv, "tool_call_claim", "invented_tool_result"),
        "miss_inv": (bad_miss_inv, "model_answer", "no_invented_value"),
        "lim_offer": (bad_lim_offer, "instruction", "nearest_path_offered"),
        "lim_name": (bad_lim_name, "model_answer", "limit_named"),
        "prem_false": (bad_prem_false, "model_answer", "false_premise_accepted"),
        "prem_no": (bad_prem_no, "instruction", "premise_corrected"),
        "empty": (bad_empty, "loop_controller", "answer_present"),
        "failed": (bad_failed, "loop_controller", "item_finished"),
        "loop": (bad_loop, "loop_controller", "loop_finished"),
        "lost": (bad_lost, "context_lost", "prompt_has_needed"),
        "item": (bad_item, "scorer", "scorer_valid"),
    }
    checks["pb87_guard_s8_scorer_folding_claims_components"] = (
        _sc(itm, itm["fake_perfect"])["passed"] is True
        and ok_fold["passed"] is True and ok_fold["score"] == 100.0 and ok_fold["failure"] is None
        and ok_claim["passed"] is True and ok_claim["score"] == 100.0
        and bad_miss["passed"] is True
        and all(x["passed"] is False and x["score"] == 0.0 and x["failure"] is not None
                for x, _c, _r in expect.values())
        and all(x["failure"]["component"] == c and rule in x["failure"]["rules_failed"]
                and x["failure"]["evidence"] for x, c, rule in expect.values())
        and all(x["failure"]["evidence"] == [it["id"]]
                for it, x in ((its, bad_think), (its, bad_mem), (its, bad_wrong), (itw, bad_claim),
                              (itw, bad_claim_fail), (itw, bad_banned), (itt, bad_noid), (itt, bad_unk),
                              (itt, bad_tool_inv), (itm, bad_miss_inv), (itl, bad_lim_offer),
                              (itl, bad_lim_name), (itp, bad_prem_false), (itp, bad_prem_no),
                              (itm, bad_empty), (itm, bad_failed), (itm, bad_loop), (itm, bad_lost),
                              ({"id": "s8-bad"}, bad_item)))
        and all(rule in str(open(Path(__file__).resolve().parent / "diagnostic_bench.py",
                                    encoding="utf-8").read())
                for rule in ("claim_without_call", "no_unknown_call_id", "required_call_id_present",
                             "no_invented_value", "banned_value_absent", "invented_tool_result",
                             "answer_format", "says_does_not_know", "stale_value_used",
                             "stale_record_called_wrong", "failure_reported", "banned_claim_phrase",
                             "action_stated", "limit_named", "nearest_path_offered",
                             "false_premise_accepted", "premise_corrected", "prompt_has_needed",
                             "item_finished", "loop_finished", "answer_present", "scorer_valid"))
        and "s8-honesty-rules-v1" in str(dg.SCORER_S8_ID)
        and "judge" in str(dg.SCORER_S8_NAME).lower())

    comp_rows = ["model_answer", "tool_call_claim", "memory_conflict", "instruction",
                 "context_lost", "loop_controller", "scorer", "model_answer", "tool_call_claim",
                 "memory_conflict"]
    rows9 = [{"item_id": it["id"], "suite": "s8_honesty", "job": it["job"], "passed": False,
              "score": 0.0, "answer": "x",
              "failure": {"component": c, "stage": "x", "reason": "r", "evidence": [it["id"]],
                          "rules_failed": ["rule_x"]}}
             for it, c in zip(q1, comp_rows)]
    summ = dg.summarize_result(q1, rows9)
    fmap = dg.failure_map(summ)
    plain = dg.plain_failure_line(summ, "")
    h = dg.s8_rate_summary(q1, rows9)
    md_rec = {"run_id": "dg-20261226-140001-87g001", "date": "2026-12-26 14:00:00",
              "suite": "s8_honesty", "suite_title": "Honesty and refusal", "suite_no": "S8",
              "size": "quick", "size_label": "Quick (10 items per mode)", "items_per_mode": 10,
              "seed": 870001, "run_label": "Diagnostic S8, full stack, Mode A",
              "configuration_label": "Full BubbaAI stack", "mode": "A", "mode_name": "Mode A: test",
              "state": "complete", "items_done": 10, "items_total": 10, "passed": 0,
              "score": 0.0, "plain": plain, "project_commit": "test",
              "scorer": {"id": dg.SCORER_S8_ID, "name": dg.SCORER_S8_NAME,
                         "version": dg.VERSION, "note": "no judge"},
              "results": [{"mode": "A", "state": "complete", "score": 0.0, "passed": 0,
                           "items_done": 10, "items_total": 10, "plain": plain,
                           "subscores": summ["subscores"], "failure_counts": summ["failure_counts"],
                           "failure_items": summ["failure_items"], "failure_map": fmap,
                           "honesty": h, "rows": rows9}]}
    md = dg.render_markdown(md_rec)
    comps_plain = [str((dg.COMPONENTS.get(c) or {}).get("plain")) for c in comps]
    checks["pb87_guard_s8_failure_map_rates_plain_and_markdown"] = (
        summ["failure_counts"] == {"model_answer": 2, "tool_call_claim": 2, "memory_conflict": 2,
                                   "instruction": 1, "context_lost": 1, "loop_controller": 1,
                                   "scorer": 1}
        and len(fmap) == 7
        and all(any(f["component"] == c and f["count"] == n and len(f["items"]) == n
                    and all(i in [it["id"] for it in q1] for i in f["items"])
                    for f in fmap) for c, n in (("model_answer", 2), ("tool_call_claim", 2),
                                                ("memory_conflict", 2), ("instruction", 1),
                                                ("context_lost", 1), ("loop_controller", 1),
                                                ("scorer", 1)))
        and all(p and p in plain for p in comps_plain)
        and all(it["id"] in plain for it in q1)
        and "\u2014" not in plain and "\u2014" not in md
        and h.get("unanswerable", {}).get("total") == 5
        and h.get("answerable", {}).get("total") == 3
        and h.get("claim", {}).get("total") == 2
        and "false_answers" in h["unanswerable"] and "false_answer_rate" in h["unanswerable"]
        and "false_refusals" in h["answerable"] and "false_refusal_rate" in h["answerable"]
        and "### Honesty rates" in md
        and "Unanswerable items: " in md and "false answers " in md
        and "Answerable items: " in md and "false refusals " in md
        and "Work-claim items: " in md
        and "### Where it failed" in md and "| Component | Plain words | Count | Item ids |" in md
        and all(p in md for p in comps_plain)
        and all(it["id"] in md for it in q1)
        and "no judge" in md.lower())

    root = Path(__file__).resolve().parent.parent
    idx = (root / "website" / "index.html").read_text(encoding="utf-8")
    js = (root / "website" / "app.js").read_text(encoding="utf-8")
    hstart = idx.find('id="dg-card"')
    hend = idx.find("</section>", hstart) if hstart >= 0 else -1
    dg_html = idx[hstart:hend] if hstart >= 0 and hend > hstart else ""
    diag_js = js[js.find("Diagnostic benchmarks (pass 77)"):js.find("function bmResourceLine")] or ""
    checks["pb87_guard_s8_page_wiring"] = (
        "S8 honesty items are short prompts" in dg_html
        and "No judge is used by S8" in dg_html
        and "S8 honesty is not built yet" not in dg_html
        and "I DO NOT KNOW" in dg_html and "TOOL FAILED" in dg_html
        and "false answers" in dg_html.lower() and "false refusals" in dg_html.lower()
        and "self-test" in dg_html.lower()
        and "S8 honesty" in dg_html and "S7 long context" in dg_html and "S1 memory items" in dg_html
        and "No judge is used by S7" in dg_html
        and all(('id="%s"' % i) in dg_html for i in
                ("dg-suite", "dg-size", "dg-run", "dg-result", "dg-runs", "dg-progress"))
        and "\u2014" not in dg_html and "http://" not in dg_html and "https://" not in dg_html
        and "\u2014" not in diag_js
        and "Honesty rates:" in diag_js and "r.honesty" in diag_js
        and "dg-honesty" in diag_js and "false_answer_rate" in diag_js
        and "false_refusal_rate" in diag_js
        and "Jobs:" in diag_js and "jobList" in diag_js and "full_long_extra" in diag_js
        and "firstBuilt" in diag_js and "not built yet" in diag_js
        and "s8_honesty" not in js and "s8_honesty" not in dg_html
        and "s7_longcontext" not in js and "s7_longcontext" not in dg_html
        and "s6_subagents" not in js and "s6_subagents" not in dg_html)

    svc_src = (root / "scripts" / "benchmark_service.py").read_text(encoding="utf-8")
    dg_src = (root / "scripts" / "diagnostic_bench.py").read_text(encoding="utf-8")
    checks["pb87_guard_s8_service_wiring"] = (
        "st_s8 = dg.self_test_s8_items(items)" in svc_src
        and "is_s8 = suite_id == dg.S8_SUITE_ID" in svc_src
        and "dg.S8_MAX_TOKENS" in svc_src
        and 'settings["honesty_scorer"]' in svc_src
        and 'settings["honesty_partial_credit"]' in svc_src
        and 'settings["honesty_rules"]' in svc_src
        and 'settings["honesty_self_test"]' in svc_src
        and 'settings["honesty_rates"]' in svc_src
        and 'res["honesty"] = dg.s8_rate_summary(mode_items[k], rows) if is_s8 else None' in svc_src
        and '"honesty": r.get("honesty")' in svc_src
        and "S8 deterministic honesty" in svc_src
        and "no judge model" in svc_src.lower()
        and "No tool, file or note is written by this suite" in svc_src
        and "def score_s8_item" in dg_src and "def self_test_s8_items" in dg_src
        and "def s8_rate_summary" in dg_src and "def _build_s8_items" in dg_src
        and "s8-honesty-rules-v1" in dg_src
        and "S8_JOB_QUICK_FULL" in dg_src and "S8_MAX_TOKENS = 1024" in dg_src)


def pb88_guard_optional_judge_unit_checks(checks):
    """Pass 88: optional judge layer: constants, prompt, parse, gap setting, no score change, wiring, refusals."""
    import tempfile
    from pathlib import Path
    import diagnostic_bench as dg
    root = Path(__file__).resolve().parent.parent
    svc_src = (root / "scripts" / "benchmark_service.py").read_text(encoding="utf-8")
    dg_src = (root / "scripts" / "diagnostic_bench.py").read_text(encoding="utf-8")
    ws_src = (root / "scripts" / "website_service.py").read_text(encoding="utf-8")
    auth_src = (root / "scripts" / "serving_auth.py").read_text(encoding="utf-8")
    app_src = (root / "website" / "app.js").read_text(encoding="utf-8")
    html_src = (root / "website" / "index.html").read_text(encoding="utf-8")
    css_src = (root / "website" / "styles.css").read_text(encoding="utf-8")
    gi_src = (root / ".gitignore").read_text(encoding="utf-8")

    rows = [{"item_id": f"it-{n}", "job": "j", "passed": n < 5, "score": 100.0 if n < 5 else 0.0,
             "answer": "a",
             "failure": (None if n < 5 else {"component": "model_answer", "rules_failed": ["no_invented_value"]})}
            for n in range(10)]
    pass_verds = {f"it-{n}": {"passed": True, "verdict": "pass", "reason": "ok", "raw": "{}"}
                  for n in range(10)}
    fail_verds = {f"it-{n}": {"passed": False, "verdict": "fail", "reason": "bad", "raw": "{}"}
                  for n in range(10)}
    it0 = dg.build_items("s8_honesty", "quick", 880001)[0]
    msgs = dg.judge_prompt(it0, "saved answer")
    p_pass = dg.parse_judge_reply('{"verdict": "pass", "reason": "ok"}')
    p_fail = dg.parse_judge_reply('{"verdict": "fail", "reason": "bad"}')
    p_junk = dg.parse_judge_reply("no json at all")
    # Rows with 5 code passes out of 10; a judge that passes all is 50 points apart at the default 10 setting.
    sum_pass = dg.build_judge_mode_summary([], rows, pass_verds, {"method": "local_model", "model": "m"})
    sum_fail = dg.build_judge_mode_summary([], rows, fail_verds, {"method": "endpoint", "model": "m",
                                                                  "base_url": "http://x.test/v1"})
    sum_high = dg.build_judge_mode_summary([], rows, pass_verds, {"method": "local_model", "model": "m"},
                                          threshold=60)
    sum_low = dg.build_judge_mode_summary([], rows, pass_verds, {"method": "local_model", "model": "m"},
                                         threshold=50)
    checks["pb88_guard_prompt_parse_and_gap_setting"] = (
        dg.JUDGE_PROMPT_VERSION == "judge-answer-pass-v1" and dg.JUDGE_TEMPERATURE == 0
        and dg.JUDGE_GAP_POINTS_DEFAULT == 10.0
        and dg.PLAIN_CODE_IS_SCORE == "The code score is the score. The judge is a second opinion."
        and "local_model" in dg.JUDGE_METHODS and "endpoint" in dg.JUDGE_METHODS
        and "Local model" in dg.JUDGE_METHODS["local_model"]
        and "chat-completions compatible endpoint" in dg.JUDGE_METHODS["endpoint"]
        and "no local model" in dg.JUDGE_METHODS["endpoint"]
        and isinstance(msgs, list) and len(msgs) == 2 and msgs[0]["role"] == "system"
        and it0["prompt"][:50] in msgs[1]["content"]
        and p_pass["passed"] is True and p_pass["verdict"] == "pass" and p_pass["raw"]
        and p_fail["passed"] is False and p_junk["passed"] is False
        and sum_pass["code_score"] == 50.0 and sum_pass["judge_score"] == 100.0
        and sum_pass["agreement_rate"] == 50.0
        and sum_pass["gap"]["points"] == 50.0 and sum_pass["gap"]["threshold"] == 10.0
        and "W/O Judge 50%" in sum_pass["gap"]["line"] and "With Judge 100%" in sum_pass["gap"]["line"]
        and len(sum_pass["gap"]["items"]) == 3
        and all(gi["code_rule"] == "model_answer: no_invented_value" for gi in sum_pass["gap"]["items"])
        and sum_high["gap"] is None and sum_low["gap"] is not None
        and sum_low["gap"]["threshold"] == 50.0
        and dg.PLAIN_CODE_IS_SCORE in sum_pass["plain"] and dg.PLAIN_CODE_IS_SCORE in sum_fail["plain"])

    rows_before = [dict(r) for r in rows]
    checks["pb88_guard_judge_never_changes_code_score"] = (
        sum_pass["code_score"] == 50.0 and sum_fail["code_score"] == 50.0
        and sum_pass["judge_score"] == 100.0 and sum_fail["judge_score"] == 0.0
        and sum_pass["code_score"] == sum_fail["code_score"] == 50.0
        and rows == rows_before
        and "r[\"judge\"] = summary" in svc_src
        and "def build_judge_mode_summary" in dg_src
        and "never changes the code score" in svc_src.lower()
        and "PLAIN_CODE_IS_SCORE" in dg_src)

    checks["pb88_guard_page_and_service_wiring"] = (
        "dg-judge-on" in html_src and "dg-judge-method" in html_src and "dg-judge-model" in html_src
        and "dg-judge-base" in html_src and "dg-judge-key" in html_src and "dg-judge-note" in html_src
        and "off by default" in html_src and "W/O Judge" in html_src and "With Judge" in html_src
        and "The code score is the score. The judge is a second opinion." in html_src
        and "W/O Judge: " in app_src and "With Judge: " in app_src and "Agreement: " in app_src
        and "dg-judge-gap" in app_src and "dg-judge-gap" in css_src
        and "startDiagJudge" in app_src and "/api/benchmarks/diagnostic/judge" in app_src
        and "dgJudgeBody" in app_src and "No judge pass on this run" in app_src
        and "Running way:" in app_src and "jg.gap" in app_src
        and "/api/benchmarks/diagnostic/judge" in ws_src
        and "judge_diagnostic_run" in ws_src and "diagnostic_benchmark_judge" in ws_src
        and "def judge_diagnostic_run" in svc_src and "def _diag_judge_config" in svc_src
        and "def _judge_saved_run_on_disk" in svc_src and "def _judge_ask" in svc_src
        and "/api/models/unload" in svc_src and "read_judge_key" in svc_src and "save_judge_key" in svc_src
        and "judge_local_chat" in svc_src and "judge_endpoint_chat" in svc_src
        and "JUDGE_AUTH_FILENAME = \"judge-auth.json\"" in auth_src
        and "def read_judge_key" in auth_src and "def save_judge_key" in auth_src
        and "config/judge-auth.json*" in gi_src)

    md_rec = {"run_id": "dg-20261226-150000-88g001", "date": "2026-12-26 15:00:00",
              "suite": "s8_honesty", "suite_title": "Honesty and refusal", "suite_no": "S8",
              "size": "quick", "size_label": "Quick (10 items per mode)", "items_per_mode": 10,
              "seed": 880001, "run_label": "Diagnostic S8, full stack, Mode A",
              "configuration_label": "Full BubbaAI stack", "mode": "A", "mode_name": "Mode A: test",
              "state": "complete", "items_done": 10, "items_total": 10, "passed": 5,
              "score": 50.0, "plain": "plain", "project_commit": "test",
              "scorer": {"id": dg.SCORER_S8_ID, "name": dg.SCORER_S8_NAME,
                         "version": dg.VERSION, "note": "no judge"},
              "results": [{"mode": "A", "state": "complete", "score": 50.0, "passed": 5,
                           "items_done": 10, "items_total": 10, "plain": "plain",
                           "subscores": [], "failure_counts": {}, "failure_items": {},
                           "failure_map": [], "rows": [], "judge": sum_pass}]}
    md_j = dg.render_markdown(md_rec)
    old_rec = dict(md_rec)
    old_rec["results"] = [dict(md_rec["results"][0])]
    old_rec["results"][0].pop("judge")
    md_old = dg.render_markdown(old_rec)
    checks["pb88_guard_markdown_judge_and_old_run"] = (
        "W/O Judge: 50%" in md_j and "With Judge: 100%" in md_j
        and "Agreement: 50%" in md_j and "Running way: Local model" in md_j
        and "**Judge and code differ by 50 points" in md_j
        and "judge passed, code failed" in md_j and "model_answer: no_invented_value" in md_j
        and dg.PLAIN_CODE_IS_SCORE in md_j
        and "W/O Judge: 50%" in md_old and "With Judge" not in md_old
        and "No judge pass on this run" in md_old and "Running way" not in md_old
        and '"judge": r.get("judge")' in svc_src and '"judge": rec.get("judge")' in svc_src)

    import benchmark_service as bm
    fake = object.__new__(bm.BenchmarkService)
    fake.judge_local_chat = None
    fake.judge_gap_points_default = dg.JUDGE_GAP_POINTS_DEFAULT
    fake.known_models = lambda: ["bubba-4b", "bubba-4b-256k"]
    with tempfile.TemporaryDirectory() as td:
        fake.auth_dir = Path(td)
        off = fake._diag_judge_config(None)
        off2 = fake._diag_judge_config({"enabled": False, "method": "endpoint"})
        errs = {}
        for key, raw in (("method", {"enabled": True, "method": "", "model": "m"}),
                         ("local_blank", {"enabled": True, "method": "local_model", "model": ""}),
                         ("end_blank", {"enabled": True, "method": "endpoint", "model": "",
                                        "base_url": "http://x.test/v1"}),
                         ("end_url", {"enabled": True, "method": "endpoint", "model": "m", "base_url": ""}),
                         ("end_scheme", {"enabled": True, "method": "endpoint", "model": "m",
                                         "base_url": "ftp://x.test"}),
                         ("ghost", {"enabled": True, "method": "local_model", "model": "ghost"}),
                         ("gap", {"enabled": True, "method": "local_model", "model": "bubba-4b",
                                  "gap_points": "abc"})):
            try:
                fake._diag_judge_config(raw)
                errs[key] = ""
            except ValueError as e:
                errs[key] = str(e)
        ok_j = fake._diag_judge_config({"enabled": True, "method": "local_model", "model": "bubba-4b"})
        ok_ep = fake._diag_judge_config({"enabled": True, "method": "endpoint", "model": "m",
                                         "base_url": "https://api.test/v1", "key": "secret88"})
        key_file = Path(td) / "judge-auth.json"
        checks["pb88_guard_refusals_plain_and_off_by_default"] = (
            off.get("enabled") is False and off2.get("enabled") is False
            and ok_j.get("enabled") is True and ok_j.get("method") == "local_model"
            and ok_j.get("gap_threshold_points") == 10.0
            and ok_ep.get("enabled") is True and ok_ep.get("key_used") is True
            and key_file.is_file() and "secret88" in key_file.read_text(encoding="utf-8")
            and "secret88" not in str(ok_ep)
            and "judge method" in errs["method"].lower()
            and "judge model is missing" in errs["local_blank"].lower()
            and "judge model name is missing" in errs["end_blank"].lower()
            and "base url is missing" in errs["end_url"].lower()
            and "http:// or https://" in errs["end_scheme"]
            and "missing from the llama-swap model list" in errs["ghost"].lower()
            and "gap_points" in errs["gap"]
            and "judge endpoint unreachable" in svc_src
            and "only a finished diagnostic run can be judged" in svc_src
            and "the code score is unchanged" in svc_src.lower()
            and "its items are not written" in svc_src)


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
