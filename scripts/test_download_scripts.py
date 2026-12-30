#!/usr/bin/env python3
"""No-network test harness for download-bubba.sh and download-bubba.cmd.

Runs 12 synthetic cases against modified copies of the two real download scripts
(only the model list block is replaced) and a local HTTP server on 127.0.0.1 with
two small test files (alpha.bin 150,000 bytes, beta.bin 70,000 bytes):

  per script (sh and cmd): space check failure, full download, skip if complete,
  resume partial file (HTTP 206), SHA-256 mismatch, HTTP 404.

The temporary folder is under the project tmp folder and is removed at the end.
No external network, no GPU, no model load. Writes logs/phase9-download-test.txt
(override with --log PATH). Use --real-dry-run to also run the real scripts'
--dry-run on the project models folder (slow: hashes 8 model files, no network).

Run: python -B scripts/test_download_scripts.py [--log PATH] [--real-dry-run]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402

ROOT = bp.ROOT
DEFAULT_LOG = bp.LOGS / "phase9-download-test.txt"
ALPHA = bytes((i * 31 + 7) % 256 for i in range(150000))
BETA = bytes((i * 17 + 3) % 256 for i in range(70000))
FILES = {"alpha.bin": ALPHA, "beta.bin": BETA}
SHA = {name: hashlib.sha256(data).hexdigest() for name, data in FILES.items()}


class State:
    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()

    def reset(self):
        with self.lock:
            self.requests = []

    def add(self, code, path, rng):
        with self.lock:
            self.requests.append((code, path, rng))

    def snapshot(self):
        with self.lock:
            return list(self.requests)


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            return

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            rng = self.headers.get("Range")
            data = FILES.get(path.lstrip("/"))
            if data is None:
                body = b"not found"
                self.send_response(404)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                state.add(404, path, rng)
                return
            start = 0
            status = 200
            if rng and rng.startswith("bytes="):
                spec = rng[len("bytes="):].split("-", 1)[0].strip()
                if spec.isdigit():
                    start = min(int(spec), len(data))
                    status = 206
            body = data[start:]
            self.send_response(status)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            state.add(status, path, rng)

    return Handler


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def msys_path(path):
    s = Path(path).resolve().as_posix()
    if len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


def entries(alpha_size, beta_size, base_url, beta_url=None, beta_sha=None):
    return [
        ("alpha.bin", str(alpha_size), SHA["alpha.bin"], base_url + "/alpha.bin"),
        ("beta.bin", str(beta_size), beta_sha or SHA["beta.bin"], beta_url or (base_url + "/beta.bin")),
    ]


def make_sh_copy(dest, items):
    raw = (ROOT / "download-bubba.sh").read_text(encoding="utf-8")
    sep = "\r\n" if "\r\n" in raw else "\n"
    block = "FILES=(" + sep + "".join(
        f'  "{name}|{size}|{sha}|{url}"' + sep for name, size, sha, url in items) + ")" + sep
    new, n = re.subn(r"FILES=\([^)]*\)\r?\n", lambda _m: block, raw, count=1, flags=re.S)
    if n != 1:
        raise RuntimeError("could not replace the FILES list block in download-bubba.sh")
    dest.write_text(new, encoding="utf-8", newline="")


def make_cmd_copy(dest, items):
    raw = (ROOT / "download-bubba.cmd").read_bytes().decode("utf-8")
    sep = "\r\n" if "\r\n" in raw else "\n"
    block = sep.join(
        ['set "COUNT=0"'] + [f'call :add "{name}" "{size}" "{sha}" "{url}"' for name, size, sha, url in items]) + sep
    new, n = re.subn(r'set "COUNT=0"\r?\n(?:call :add [^\r\n]*\r?\n)+', lambda _m: block, raw, count=1)
    if n != 1:
        raise RuntimeError("could not replace the model list block in download-bubba.cmd")
    dest.write_text(new, encoding="utf-8", newline="")


def main():
    ap = argparse.ArgumentParser(description="Run the synthetic download script tests (local HTTP server only)")
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    ap.add_argument("--real-dry-run", action="store_true", help="also run both real scripts --dry-run on models/")
    args = ap.parse_args()
    log_path = Path(args.log)
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = bp.TEMP / f"_download_test_{os.getpid()}"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    bash = shutil.which("bash")
    cmd_exe = shutil.which("cmd") or "cmd.exe"
    state = State()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    lines = []
    passed = 0
    failed = 0

    def out(s=""):
        lines.append(s)

    def assert_check(name, ok, desc):
        nonlocal passed, failed
        if ok:
            passed += 1
        else:
            failed += 1
        out(f"  ASSERT {'PASS' if ok else 'FAIL'}: {name}: {desc}")
        print(f"  ASSERT {'PASS' if ok else 'FAIL'}: {name}: {desc}", flush=True)

    def run_test(name, cmd, expected, checks):
        state.reset()
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        elapsed = time.perf_counter() - t0
        output = (proc.stdout or "") + (proc.stderr or "")
        reqs = state.snapshot()
        out("=" * 78)
        out(f"TEST: {name}")
        out("COMMAND: " + " ".join(str(c) for c in cmd))
        out(f"EXIT CODE: {proc.returncode} (expected {expected}); elapsed {elapsed:.1f} s")
        out("--- OUTPUT ---")
        out(output.rstrip())
        out("--- SERVER REQUESTS DURING THIS TEST ---")
        if reqs:
            for code, path, rng in reqs:
                out(f"  HTTP {code} {path} Range={rng or '-'}")
        else:
            out("  (none)")
        info = {"rc": proc.returncode, "out": output, "reqs": reqs}
        for desc, fn in checks:
            assert_check(name, bool(fn(info)), desc)
        out("")

    def file_ok(target, name):
        p = Path(target) / name
        return p.is_file() and p.stat().st_size == len(FILES[name]) and sha256_file(p) == SHA[name]

    try:
        out("BubbaAI download script tests (local HTTP server on 127.0.0.1, no external network)")
        out(f"test temp folder: {tmp}")
        out(f"machine time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        out(f"bash: {bash}")
        out(f"cmd: {cmd_exe}")
        for name in ("download-bubba.sh", "download-bubba.cmd"):
            p = ROOT / name
            out(f"source {name}: {len(p.read_text(encoding='utf-8').splitlines())} lines "
                f"sha256={sha256_file(p)}")
        out(f"test file alpha.bin: {len(ALPHA)} bytes sha256={SHA['alpha.bin']}")
        out(f"test file beta.bin: {len(BETA)} bytes sha256={SHA['beta.bin']}")
        out(f"local HTTP server: {base_url}")
        out("")

        huge = entries(900000000000000000, 70000, base_url)
        ok = entries(150000, 70000, base_url)
        badhash = entries(150000, 70000, base_url, beta_sha="0" * 64)
        missing = entries(150000, 70000, base_url, beta_url=base_url + "/missing.bin")

        # ---- sh copies ----
        if not bash:
            raise RuntimeError("bash was not found on PATH")
        sh_ok = tmp / "test-ok.sh"
        sh_huge = tmp / "test-huge.sh"
        sh_bad = tmp / "test-badhash.sh"
        sh_404 = tmp / "test-404.sh"
        make_sh_copy(sh_ok, ok)
        make_sh_copy(sh_huge, huge)
        make_sh_copy(sh_bad, badhash)
        make_sh_copy(sh_404, missing)
        sh_full = tmp / "sh-full"
        sh_resume = tmp / "sh-resume"
        sh_resume.mkdir()
        (sh_resume / "alpha.bin.part").write_bytes(ALPHA[:40000])

        def sh_cmd(script, target, *extra):
            return [bash, msys_path(script), msys_path(target)] + list(extra)

        def req_counts(info):
            return len(info["reqs"])

        run_test("sh space check failure", sh_cmd(sh_huge, tmp / "sh-space-low", "--dry-run"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 0", lambda i: req_counts(i) == 0),
            ("space failure message", lambda i: "not enough free disk space" in i["out"]),
        ])
        run_test("sh full download", sh_cmd(sh_ok, sh_full), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("alpha OK and hash", lambda i: file_ok(sh_full, "alpha.bin")),
            ("beta OK and hash", lambda i: file_ok(sh_full, "beta.bin")),
            ("table has 2 OK", lambda i: i["out"].count("OK: size and SHA-256 match") == 2),
            ("total bytes", lambda i: "Total bytes: 220000" in i["out"]),
        ])
        run_test("sh skip if complete (no HTTP)", sh_cmd(sh_ok, sh_full), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 0", lambda i: req_counts(i) == 0),
            ("alpha SKIPPED", lambda i: "alpha.bin" in i["out"] and "SKIPPED" in i["out"]),
            ("2 SKIPPED rows", lambda i: bool(re.search(r"alpha\.bin\s+SKIPPED\s+150000", i["out"]))
             and bool(re.search(r"beta\.bin\s+SKIPPED\s+70000", i["out"]))),
            ("total bytes", lambda i: "Total bytes: 220000" in i["out"]),
        ])
        run_test("sh resume partial file", sh_cmd(sh_ok, sh_resume), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("resume message", lambda i: "resuming download at 40000" in i["out"]),
            ("Range request", lambda i: i["reqs"][0][0] == 206 and i["reqs"][0][1] == "/alpha.bin"
             and i["reqs"][0][2] == "bytes=40000-"),
            ("alpha hash", lambda i: file_ok(sh_resume, "alpha.bin") and file_ok(sh_resume, "beta.bin")),
        ])
        run_test("sh SHA-256 mismatch fails", sh_cmd(sh_bad, tmp / "sh-badhash"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("FAILED shown", lambda i: "FAILED" in i["out"]),
            ("bad file removed", lambda i: not (tmp / "sh-badhash" / "beta.bin").exists()
             and not (tmp / "sh-badhash" / "beta.bin.part").exists()),
            ("good file OK", lambda i: file_ok(tmp / "sh-badhash", "alpha.bin")),
        ])
        run_test("sh HTTP 404 fails", sh_cmd(sh_404, tmp / "sh-404"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 2", lambda i: req_counts(i) == 2 and i["reqs"][1][0] == 404),
            ("FAILED shown", lambda i: "FAILED" in i["out"]),
            ("beta absent", lambda i: not (tmp / "sh-404" / "beta.bin").exists()),
        ])

        # ---- cmd copies ----
        cmd_ok = tmp / "test-ok.cmd"
        cmd_huge = tmp / "test-huge.cmd"
        cmd_bad = tmp / "test-badhash.cmd"
        cmd_404 = tmp / "test-404.cmd"
        make_cmd_copy(cmd_ok, ok)
        make_cmd_copy(cmd_huge, huge)
        make_cmd_copy(cmd_bad, badhash)
        make_cmd_copy(cmd_404, missing)
        cmd_full = tmp / "cmd-full"
        cmd_resume = tmp / "cmd-resume"
        cmd_resume.mkdir()
        (cmd_resume / "alpha.bin.part").write_bytes(ALPHA[:40000])

        def cmd_cmd(script, target, *extra):
            return [cmd_exe, "/c", str(script), str(target)] + list(extra)

        run_test("cmd space check failure", cmd_cmd(cmd_huge, tmp / "cmd-space-low", "--dry-run"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 0", lambda i: req_counts(i) == 0),
            ("space failure message", lambda i: "not enough free disk space" in i["out"]),
        ])
        run_test("cmd full download", cmd_cmd(cmd_ok, cmd_full), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("alpha OK and hash", lambda i: file_ok(cmd_full, "alpha.bin")),
            ("beta OK and hash", lambda i: file_ok(cmd_full, "beta.bin")),
            ("table has 2 OK", lambda i: i["out"].count("OK: size and SHA-256 match") == 2),
            ("total bytes", lambda i: "Total bytes: 220000" in i["out"]),
        ])
        run_test("cmd skip if complete (no HTTP)", cmd_cmd(cmd_ok, cmd_full), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 0", lambda i: req_counts(i) == 0),
            ("2 SKIPPED rows", lambda i: bool(re.search(r"alpha\.bin\s+SKIPPED\s+150000", i["out"]))
             and bool(re.search(r"beta\.bin\s+SKIPPED\s+70000", i["out"]))),
            ("total bytes", lambda i: "Total bytes: 220000" in i["out"]),
        ])
        run_test("cmd resume partial file", cmd_cmd(cmd_ok, cmd_resume), 0, [
            ("exit code 0", lambda i: i["rc"] == 0),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("resume message", lambda i: "resuming download at 40000" in i["out"]),
            ("Range request", lambda i: i["reqs"][0][0] == 206 and i["reqs"][0][1] == "/alpha.bin"
             and i["reqs"][0][2] == "bytes=40000-"),
            ("alpha hash", lambda i: file_ok(cmd_resume, "alpha.bin") and file_ok(cmd_resume, "beta.bin")),
        ])
        run_test("cmd SHA-256 mismatch fails", cmd_cmd(cmd_bad, tmp / "cmd-badhash"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 2", lambda i: req_counts(i) == 2),
            ("FAILED shown", lambda i: "FAILED" in i["out"]),
            ("bad file removed", lambda i: not (tmp / "cmd-badhash" / "beta.bin").exists()
             and not (tmp / "cmd-badhash" / "beta.bin.part").exists()),
            ("good file OK", lambda i: file_ok(tmp / "cmd-badhash", "alpha.bin")),
        ])
        run_test("cmd HTTP 404 fails", cmd_cmd(cmd_404, tmp / "cmd-404"), 1, [
            ("exit code 1", lambda i: i["rc"] == 1),
            ("server request count 2", lambda i: req_counts(i) == 2 and i["reqs"][1][0] == 404),
            ("FAILED shown", lambda i: "FAILED" in i["out"]),
            ("beta absent", lambda i: not (tmp / "cmd-404" / "beta.bin").exists()),
        ])

        if args.real_dry_run:
            run_test("real sh --dry-run on models folder (default target)",
                     [bash, msys_path(ROOT / "download-bubba.sh"), "--dry-run"], 0, [
                         ("exit code 0", lambda i: i["rc"] == 0),
                         ("8 SKIPPED rows", lambda i: len(re.findall(r"\.gguf\s+SKIPPED\s+\d+", i["out"])) == 8),
                         ("total 12707151680", lambda i: "Total bytes: 12707151680" in i["out"]),
                         ("verified 12707151680", lambda i: "Verified bytes (OK + SKIPPED): 12707151680" in i["out"]),
                         ("RESULT PASS", lambda i: "RESULT: PASS" in i["out"]),
                     ])
            run_test("real cmd --dry-run on models folder (default target)",
                     [cmd_exe, "/c", str(ROOT / "download-bubba.cmd"), "--dry-run"], 0, [
                         ("exit code 0", lambda i: i["rc"] == 0),
                         ("8 SKIPPED rows", lambda i: len(re.findall(r"\.gguf\s+SKIPPED\s+\d+", i["out"])) == 8),
                         ("total 12707151680", lambda i: "Total bytes: 12707151680" in i["out"]),
                         ("verified 12707151680", lambda i: "Verified bytes (OK + SKIPPED): 12707151680" in i["out"]),
                         ("RESULT PASS", lambda i: "RESULT: PASS" in i["out"]),
                     ])

        out("=" * 78)
        result = "PASS (all assertions passed)" if failed == 0 and passed > 0 else f"FAIL ({failed} failed)"
        out(f"SUMMARY: {result}; asserts pass={passed} fail={failed}; started {started}")
    except Exception as e:
        failed += 1
        out(f"ERROR: {type(e).__name__}: {e}")
        out(f"SUMMARY: FAIL (error); asserts pass={passed} fail={failed}; started {started}")
    finally:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        try:
            thread.join(timeout=5)
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("SUMMARY:", "PASS" if failed == 0 and passed > 0 else "FAIL")
    print("LOG:", log_path)
    return 0 if failed == 0 and passed > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
