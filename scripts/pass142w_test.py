#!/usr/bin/env python3
"""Pass 142w test: code and website audit fixes.

Light only: temp ports outside 8080-8090, fake upstream servers, temp folders
under tmp/. No model load, no GPU work, no live stack call.

Covers:
  H1  Stop in Chat, Coding and Agent Hub keeps streamed partial text;
      Stop with no text says "Stopped." only.
  H2  Edit-and-resend with a failed check leaves the live chat intact.
  H3  Mid-stream reset keeps partial text, marks stream_lost, and does not
      report the stack as down.
  H4  Saving a new Listen port keeps the running site reachable on its port.
  H8  A diagnostic run where every item fails at the route layer is failed
      with score None, not complete 0%.
  H9  A pre-run failure releases the GPU/service lock.
  H11 Browser suites skip cleanly (exit 0) in a clean copy without logs/.
  H12 Owner-only key save on a folder with explicit System/Administrator ACEs.
  H13 Edit, branches, restore, regenerate over HTTP; message queue in Node.
  H5/H6/H7 source guards for picker sync and poll render guards.

Writes logs/pass142w-test.txt and logs/pass142w-test.json.
"""
import http.client
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import benchmark_service as bm  # noqa: E402
import model_sources as ms  # noqa: E402
import website_service as web  # noqa: E402

LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass142w-test.txt"
OUT_JSON = LOGS / "pass142w-test.json"
TEST_DIR = bp.TEMP / f"_pass142w_test_{os.getpid()}"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(60):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8090):
            return port
    raise RuntimeError("no free temp port")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs = {}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed

    def get(self, path, timeout=60):
        return self.req("GET", path, None, timeout)

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body if body is not None else {}, timeout)


class FakeModel(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    mode = "text"
    calls = []
    release = threading.Event()

    def log_message(self, *args):
        return

    def _send(self, code, obj, ctype="application/json"):
        raw = obj.encode("utf-8") if isinstance(obj, str) else json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, "OK", "text/plain")
        elif path == "/running":
            self._send(200, {"running": []})
        elif path == "/v1/models":
            self._send(200, {"object": "list", "data": [
                {"id": "bubba-4b"}, {"id": "bubba-4b-coding"}, {"id": "bubba-9b"}]})
        elif path == "/tools":
            self._send(200, {"ok": True, "tools": []})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path.split("?")[0] != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append(body)
        mode = type(self).mode
        if mode == "text":
            if body.get("stream"):
                self._send_sse([{"choices": [{"delta": {"content": "Hello world"}}]},
                                {"choices": [{"delta": {}, "finish_reason": "stop"}]}])
            else:
                self._send(200, {
                    "id": "fake-1", "object": "chat.completion",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello world"},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}})
            return
        if mode == "reset":
            import struct
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            chunk = b'data: {"choices":[{"delta":{"content":"Hello wor"}}]}\n\n'
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
                time.sleep(0.25)
                self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
                self.connection.close()
            except Exception:
                pass
            self.close_connection = True
            return
        if mode in ("hang", "hang_quiet"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                if mode == "hang":
                    for piece in ("Hello ", "world"):
                        ev = {"choices": [{"delta": {"content": piece}}]}
                        self.wfile.write(("data: " + json.dumps(ev) + "\n\n").encode("utf-8"))
                        self.wfile.flush()
                end_t = time.time() + 14
                while not type(self).release.is_set() and time.time() < end_t:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    type(self).release.wait(0.05)
                if mode == "hang":
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            self.close_connection = True
            return
        self._send(500, {"error": "fake model error"})

    def _send_sse(self, chunks):
        body = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
        raw = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False, default=str)[:700]}", flush=True)
    return bool(cond)


def wait_for(fn, timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if fn():
            return True
        time.sleep(0.03)
    return False


def main():
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    server = model_server = None
    lines = []
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 142w test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        data_dir = TEST_DIR / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        projects_dir = TEST_DIR / "projects"
        projects_dir.mkdir(parents=True, exist_ok=True)

        FakeModel.mode = "text"
        FakeModel.calls = []
        FakeModel.release = threading.Event()
        model_port = pick_port()
        model_server = web.sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=model_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

        port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = port
        cfg_path = TEST_DIR / "website.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=data_dir,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        for key in ("llama_swap", "memory", "jspace", "graph"):
            svc.upstreams[key] = f"http://127.0.0.1:{model_port}"
        server = web.sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        c = Client(port)

        base_body = {"model": "bubba-4b", "tool": "none"}

        # ---------- H1: Stop keeps partial text ----------
        cid = "chat-h1-stop"
        st, first = c.post("/api/chat", dict(base_body, chat_id=cid, message="first"))
        if not (st == 200 and (first.get("ok") or first.get("reply"))):
            log(f"warmup chat reply: st={st} body={str(first)[:300]}")
        # Use a fresh chat id for stop test.
        cid_stop = "chat-h1-stop2"
        FakeModel.mode = "hang"
        FakeModel.release.clear()
        box = {}

        def run_chat():
            try:
                box["res"] = svc.chat({"chat_id": cid_stop, "message": "hi", **base_body},
                                      on_event=lambda ev: None)
            except Exception as e:
                box["err"] = f"{type(e).__name__}: {e}"

        th = threading.Thread(target=run_chat, daemon=True)
        th.start()
        got_partial = wait_for(lambda: len(svc._turn_controls.get(f"chat:{cid_stop}").partial) > 0
                               if svc._turn_controls.get(f"chat:{cid_stop}") else False)
        stop_res = svc.stop_turn({"chat_id": cid_stop}, "chat")
        th.join(timeout=10)
        FakeModel.release.set()
        r1 = box.get("res") or {}
        ck(checks, "h1_chat_stop_keeps_partial",
           got_partial and stop_res.get("stopped") is True
           and "text so far is kept" in str(stop_res.get("message", "")).lower()
           and r1.get("stopped") is True and r1.get("reply") == "Hello world"
           and "text so far is kept" in str(r1.get("stopped_marker", "")).lower(),
           {"stop": stop_res, "res": {k: r1.get(k) for k in ("reply", "stopped", "stopped_marker")},
            "err": box.get("err"), "partial": got_partial})

        # Stop with no text at all -> plain "Stopped."
        FakeModel.mode = "hang_quiet"
        FakeModel.release.clear()
        cid_empty = "chat-h1-empty"
        box2 = {}
        th2 = threading.Thread(target=lambda: box2.__setitem__(
            "res", svc.chat({"chat_id": cid_empty, "message": "hi", **base_body},
                            on_event=lambda ev: None)), daemon=True)
        th2.start()
        wait_for(lambda: svc._turn_controls.get(f"chat:{cid_empty}") is not None)
        time.sleep(0.25)
        stop2 = svc.stop_turn({"chat_id": cid_empty}, "chat")
        th2.join(timeout=10)
        FakeModel.release.set()
        r2 = box2.get("res") or {}
        ck(checks, "h1_chat_stop_no_partial_says_stopped",
           stop2.get("stopped") is True and stop2.get("message") == "Stopped."
           and r2.get("stopped") is True and r2.get("reply") == ""
           and r2.get("stopped_marker") == "Stopped by you.",
           {"stop": stop2, "res": {k: r2.get(k) for k in ("reply", "stopped", "stopped_marker")}})

        # Coding chat stop keeps partial text (project under temp).
        st_p, created = c.post("/api/coding/projects/create", {"parent": str(projects_dir), "name": "h1proj"})
        pid = ((created or {}).get("project") or {}).get("id") or ""
        FakeModel.mode = "hang"
        FakeModel.release.clear()
        cid_c = "coding-h1-stop"
        box3 = {}

        def run_coding():
            try:
                box3["res"] = svc.coding_chat({"project_id": pid, "chat_id": cid_c, "message": "hi",
                                               "model": "bubba-4b-coding", "tool": "none"})
            except Exception as e:
                box3["err"] = f"{type(e).__name__}: {e}"

        th3 = threading.Thread(target=run_coding, daemon=True)
        th3.start()
        got_c = wait_for(lambda: svc._turn_controls.get(f"coding:{cid_c}") is not None
                         and len(svc._turn_controls[f"coding:{cid_c}"].partial) > 0)
        stop3 = svc.stop_turn({"chat_id": cid_c, "project_id": pid}, "coding")
        th3.join(timeout=10)
        FakeModel.release.set()
        r3 = box3.get("res") or {}
        ck(checks, "h1_coding_stop_keeps_partial",
           st_p == 200 and bool(pid) and got_c and stop3.get("stopped") is True
           and r3.get("stopped") is True and r3.get("reply") == "Hello world"
           and "text so far is kept" in str(r3.get("stopped_marker", "")).lower(),
           {"pid": pid, "stop": stop3, "res": {k: r3.get(k) for k in ("reply", "stopped", "stopped_marker")},
            "err": box3.get("err"), "partial": got_c})

        # ---------- H2: failed edit check leaves the live chat intact ----------
        cid_h2 = "chat-h2-edit"
        FakeModel.mode = "text"
        st, a = c.post("/api/chat", dict(base_body, chat_id=cid_h2, message="original one"))
        st2, b = c.post("/api/chat", dict(base_body, chat_id=cid_h2, message="original two"))
        hist_before = svc.get_chat(cid_h2)
        recs_before = [r for r in svc._read_chat_records(cid_h2)
                       if isinstance(r, dict) and r.get("type") == "message"]
        st_e, err_e = c.post("/api/chat", dict(base_body, chat_id=cid_h2, message="edited",
                                               edit_message_id=a.get("user_message_id"), max_tokens=0))
        hist_after = svc.get_chat(cid_h2)
        recs_after = [r for r in svc._read_chat_records(cid_h2)
                      if isinstance(r, dict) and r.get("type") == "message"]
        ck(checks, "h2_chat_failed_edit_keeps_live_chat",
           st == 200 and st2 == 200 and st_e >= 400
           and len(recs_before) == 4 and len(recs_after) == 4
           and [r.get("content") or r.get("reply") for r in recs_after] ==
               [r.get("content") or r.get("reply") for r in recs_before],
           {"status": st_e, "err": str(err_e)[:200], "before": len(recs_before), "after": len(recs_after),
            "history_keys": list(hist_before.keys())[:12]})

        cid_h2c = "coding-h2-edit"
        st_c1, c1 = c.post("/api/coding/chat", {"project_id": pid, "chat_id": cid_h2c, "message": "code one",
                                                "model": "bubba-4b-coding", "tool": "none"})
        precs_before = [r for r in svc._read_coding_chat_records(pid, cid_h2c)
                        if isinstance(r, dict) and r.get("type") == "message"]
        st_c2, c2e = c.post("/api/coding/chat", {"project_id": pid, "chat_id": cid_h2c, "message": "code edit",
                                                 "model": "bubba-4b-coding", "tool": "none",
                                                 "reasoning": "bogus-level",
                                                 "edit_message_id": c1.get("user_message_id")})
        precs_after = [r for r in svc._read_coding_chat_records(pid, cid_h2c)
                       if isinstance(r, dict) and r.get("type") == "message"]
        ck(checks, "h2_coding_failed_edit_keeps_live_chat",
           st_c1 == 200 and st_c2 >= 400 and len(precs_before) > 0
           and len(precs_after) == len(precs_before)
           and [r.get("content") or r.get("reply") for r in precs_after] ==
               [r.get("content") or r.get("reply") for r in precs_before],
           {"status": st_c2, "err": str(c2e)[:200], "before": len(precs_before), "after": len(precs_after)})

        # ---------- H3: mid-stream reset keeps partial text ----------
        FakeModel.mode = "reset"
        cid_h3 = "chat-h3-reset"
        st3, r3r = c.post("/api/chat", dict(base_body, chat_id=cid_h3, message="reset please"))
        ck(checks, "h3_mid_stream_reset_keeps_partial_not_stack_down",
           st3 == 200 and (r3r.get("ok") is True or r3r.get("stopped") is True)
           and r3r.get("stream_lost") is True and r3r.get("reply") == "Hello wor"
           and "connection ended early" in str(r3r.get("stopped_marker", "")).lower()
           and "stack" not in str(r3r.get("error") or "").lower()
           and r3r.get("error_kind") != "stack_down",
           {"status": st3, "reply": r3r.get("reply"), "stream_lost": r3r.get("stream_lost"),
            "marker": r3r.get("stopped_marker"), "error": r3r.get("error"),
            "error_kind": r3r.get("error_kind"), "keys": list(r3r.keys())[:15]})
        FakeModel.mode = "text"

        # ---------- H4: saving Listen port keeps the site reachable ----------
        old_port = svc.port
        st4, r4 = c.post("/api/settings/save", {"id": "website.json::service.port", "value": old_port + 1})
        st_home, home = c.post("/api/chat", dict(base_body, chat_id="chat-h4-after", message="still there"))
        ck(checks, "h4_port_save_keeps_site_reachable",
           st4 == 200 and r4.get("ok") is True and svc.port == old_port
           and st_home == 200 and (home.get("ok") or home.get("reply")),
           {"save_status": st4, "save": str(r4)[:200], "svc_port": svc.port, "old_port": old_port,
            "home_status": st_home, "home": str(home)[:200]})

        # ---------- H12: owner-only on folder with explicit other-account ACEs ----------
        acl_dir = TEST_DIR / "h12acl"
        acl_dir.mkdir(parents=True, exist_ok=True)
        acl_file = acl_dir / "key.txt"
        acl_file.write_text("secret", encoding="utf-8")
        h12_ok = False
        h12_detail = {}
        if os.name == "nt":
            for sid in ("*S-1-5-18", "*S-1-5-32-544"):
                subprocess.run(["icacls", str(acl_dir), "/grant", f"{sid}:(OI)(CI)F"],
                               capture_output=True, text=True)
            target = acl_dir / "nested_key.txt"
            ms.atomic_write(target, "secret-value", owner_only=True)
            proc = subprocess.run(["icacls", str(target)], capture_output=True, text=True)
            out = (proc.stdout or "").lower()
            h12_ok = (ms.owner_only_ok(target) is True and "system" not in out
                      and "administrators" not in out and "(i)" not in out
                      and target.read_text(encoding="utf-8") == "secret-value")
            h12_detail = {"icacls": (proc.stdout or "")[:400], "ok": ms.owner_only_ok(target)}
        else:
            ms.atomic_write(acl_file, "secret-value", owner_only=True)
            h12_ok = ms.owner_only_ok(acl_file)
            h12_detail = {"mode": oct(os.stat(acl_file).st_mode & 0o777)}
        ck(checks, "h12_owner_only_with_explicit_parent_aces", h12_ok, h12_detail)

        # ---------- H8: all-route-failure diagnostic is failed with score None ----------
        p8 = TEST_DIR / "pb_h8"
        p8.mkdir(parents=True, exist_ok=True)

        def fail_chat(payload):
            raise RuntimeError("llama-swap returned HTTP 500 (fake route down)")

        rid8 = "dg-20261229-120001-a8a001"
        s8 = bm.BenchmarkService(
            ROOT, p8 / "data",
            {"llama_swap": "http://127.0.0.1:1", "memory": "http://127.0.0.1:1",
             "jspace": "http://127.0.0.1:1", "graph": "http://127.0.0.1:1"},
            chat_models=["bubba-4b"], finetune_service=None,
            config_path=ROOT / "config" / "benchmark-tests.json",
            public_data_dir=p8 / "pdata", public_runs_dir=p8 / "runs",
            stack_chat=fail_chat,
            stack_meta={"path": "WebsiteService.chat", "max_tool_rounds": 8,
                        "cache_prompt": True, "prompts_file": "config/website-prompts.json"})
        s8.mode_defs = lambda: {"ok": True, "modes": {
            "A": {"name": "Mode A: test", "primary": "bubba-4b",
                  "members": ["bubba-4b", "bubba-slot"], "group": "main-4k"}}}
        s8.full_stack_state = lambda mode_ids=None: {"ok": True, "ready": True, "reasons": [], "message": "ready"}
        s8._warm_stack_mode = lambda mode, md, timings=None: {
            "ok": True, "mode": mode, "warmed": list(md.get("members") or []), "elapsed_s": 1.0}
        s8._diag_cleanup_item = lambda item, calls, seed: {"removed": [], "errors": [], "left_behind": 0}
        s8._new_diag_run_id = lambda: rid8
        r8 = s8.start_diagnostic_run({"suite": "s4_reasoning", "size": "quick",
                                      "configuration": "full_stack", "mode": "A", "seed": 830101})
        rec8 = r8.get("run") or {}
        rows8 = []
        resp8 = s8.public_runs_dir / rid8 / "responses.jsonl"
        if resp8.is_file():
            rows8 = [json.loads(x) for x in resp8.read_text(encoding="utf-8").splitlines() if x.strip()]
        latest8 = ((s8.diagnostic_bench_state().get("latest") or {}).get("s4_reasoning") or {}).get("A") or {}
        ck(checks, "h8_all_route_failures_mark_failed_no_score",
           r8.get("ok") is False and rec8.get("state") == "failed"
           and rec8.get("score") is None and bool(rec8.get("error"))
           and len(rows8) == 12 and all(r.get("error_kind") == "route" and r.get("scored") is False
                                        for r in rows8)
           and latest8.get("score") is None and latest8.get("state") == "failed",
           {"ok": r8.get("ok"), "state": rec8.get("state"), "score": rec8.get("score"),
            "error": str(rec8.get("error"))[:200], "rows": len(rows8),
            "kinds": sorted({r.get("error_kind") for r in rows8}), "latest": latest8})

        # ---------- H9: pre-run failure releases GPU/service lock ----------
        p9 = TEST_DIR / "pb_h9"
        pd9 = p9 / "pdata"
        (pd9 / "mmlu_pro").mkdir(parents=True, exist_ok=True)
        (pd9 / "mmlu_pro" / "manifest.json").write_text('{"id": "mmlu_pro"}', encoding="utf-8")
        (pd9 / "mmlu_pro" / "test.jsonl").write_text('{"broken json\n', encoding="utf-8")
        s9 = bm.BenchmarkService(
            ROOT, p9 / "data",
            {"llama_swap": "http://127.0.0.1:1", "memory": "http://127.0.0.1:1",
             "jspace": "http://127.0.0.1:1", "graph": "http://127.0.0.1:1"},
            chat_models=["fake-model"], finetune_service=None,
            config_path=ROOT / "config" / "benchmark-tests.json",
            public_data_dir=pd9, public_runs_dir=p9 / "runs")
        s9.gpu_wait_state = lambda: {"ok": True, "ready": True, "reasons": [], "message": "ready",
                                     "gpu": {}, "services": {}}
        s9.known_models = lambda: ["fake-model"]
        s9._new_public_run_id = lambda: "pb-20261229-130000-a9a001"
        raised9 = None
        try:
            out9 = s9.start_public_run({"benchmark": "all", "size": "quick",
                                        "configuration": "model_only", "model": "fake-model"})
            raised9 = f"no raise; out={str(out9)[:200]}"
        except Exception as e:
            raised9 = f"{type(e).__name__}: {e}"
        lock9 = (sorted(s9._active), sorted(s9._active_gpu), sorted(s9._public_controls.keys()))
        raised9b = ""
        again9 = {}
        try:
            again9 = s9.start_public_run({"benchmark": "all", "size": "quick",
                                          "configuration": "model_only", "model": "fake-model"})
        except Exception as e:
            raised9b = f"{type(e).__name__}: {e}"
        again_busy = bool(again9.get("busy")) or "already using the GPU" in raised9b
        ck(checks, "h9_sweep_corrupt_dataset_releases_lock",
           ("JSONDecodeError" in raised9 or "Expecting" in raised9)
           and lock9 == ([], [], []) and not again_busy,
           {"raised": raised9, "lock": lock9, "again_busy": again_busy,
            "again_error": (raised9b or str(again9.get("error")))[:200]})

        # Diagnostic pre-run failure path releases the lock too.
        p9d = TEST_DIR / "pb_h9d"
        rid9 = "dg-20261229-130002-a9d001"
        s9d = bm.BenchmarkService(
            ROOT, p9d / "data",
            {"llama_swap": "http://127.0.0.1:1", "memory": "http://127.0.0.1:1",
             "jspace": "http://127.0.0.1:1", "graph": "http://127.0.0.1:1"},
            chat_models=["bubba-4b"], finetune_service=None,
            config_path=ROOT / "config" / "benchmark-tests.json",
            public_data_dir=p9d / "pdata", public_runs_dir=p9d / "runs",
            stack_chat=lambda payload: None)
        s9d.mode_defs = lambda: {"ok": True, "modes": {
            "A": {"name": "Mode A: test", "primary": "bubba-4b",
                  "members": ["bubba-4b"], "group": "main-4k"}}}
        s9d.full_stack_state = lambda mode_ids=None: {"ok": True, "ready": True, "reasons": [], "message": "ready"}
        s9d._warm_stack_mode = lambda mode, md, timings=None: {"ok": True, "mode": mode, "elapsed_s": 0.1}
        s9d._new_diag_run_id = lambda: rid9

        def boom_diag(*a, **k):
            raise RuntimeError("pre-try diagnostics failure")

        s9d._run_diagnostic = boom_diag
        raised9d = None
        try:
            s9d.start_diagnostic_run({"suite": "s4_reasoning", "size": "quick",
                                      "configuration": "full_stack", "mode": "A", "seed": 1})
        except Exception as e:
            raised9d = f"{type(e).__name__}: {e}"
        lock9d = (sorted(s9d._active), sorted(s9d._active_gpu))
        ck(checks, "h9_diagnostic_pre_run_failure_releases_lock",
           "pre-try diagnostics failure" in str(raised9d) and lock9d == ([], []),
           {"raised": raised9d, "lock": lock9d})

        # ---------- H13: edit, branches, restore, regenerate over HTTP ----------
        cid13 = "chat-h13-flow"
        FakeModel.mode = "text"
        st13a, a13 = c.post("/api/chat", dict(base_body, chat_id=cid13, message="first question"))
        st13b, b13 = c.post("/api/chat", dict(base_body, chat_id=cid13, message="second question"))
        u1 = a13.get("user_message_id")
        a1 = a13.get("message_id")
        st13e, e13 = c.post("/api/chat", dict(base_body, chat_id=cid13, message="first question edited",
                                              edit_message_id=u1))
        branch_id = e13.get("edit_branch_id") or ""
        recs_edit = [r for r in svc._read_chat_records(cid13) if isinstance(r, dict)
                     and r.get("type") == "message"]
        users_after_edit = [r.get("content") for r in recs_edit if r.get("role") == "user"]
        st13bl, bl13 = c.get("/api/chat/branches?tab=chat&chat_id=" + urllib.parse.quote(cid13))
        branches = bl13.get("branches") or []
        st13r, r13 = c.post("/api/chat/branch/restore", {"tab": "chat", "chat_id": cid13,
                                                         "branch_id": branch_id})
        recs_restored = [r for r in svc._read_chat_records(cid13) if isinstance(r, dict)
                         and r.get("type") == "message"]
        users_restored = [r.get("content") for r in recs_restored if r.get("role") == "user"]
        st13g, g13 = c.post("/api/chat", dict(base_body, chat_id=cid13, regenerate_of=a1))
        recs_regen = [r for r in svc._read_chat_records(cid13) if isinstance(r, dict)
                      and r.get("type") == "message"]
        asst_versions = [r for r in recs_regen if r.get("role") == "assistant"
                         and str(r.get("reply_group") or r.get("message_id") or "") ==
                         str(g13.get("reply_group") or "")]
        ck(checks, "h13_chat_edit_branch_restore_regenerate",
           st13a == 200 and st13b == 200 and st13e == 200 and e13.get("edited") is True
           and bool(branch_id) and users_after_edit == ["first question edited"]
           and st13bl == 200 and any(x.get("branch_id") == branch_id for x in branches)
           and st13r == 200 and users_restored == ["first question", "second question"]
           and len(recs_restored) == 4
           and st13g == 200 and g13.get("regenerate") is True and g13.get("version_index") == 2
           and len(asst_versions) >= 2,
           {"st": [st13a, st13b, st13e, st13bl, st13r, st13g], "edited": e13.get("edited"),
            "branch": branch_id, "users_edit": users_after_edit, "users_restored": users_restored,
            "branches": branches, "regen": {k: g13.get(k) for k in ("regenerate", "version_index",
                                                                    "reply_group", "message_id")},
            "asst_versions": len(asst_versions), "restore": str(r13)[:160]})

        # Coding chat regenerate over HTTP.
        st13c, g13c = c.post("/api/coding/chat", {"project_id": pid, "chat_id": cid_h2c,
                                                  "regenerate_of": c1.get("message_id"),
                                                  "model": "bubba-4b-coding", "tool": "none"})
        ck(checks, "h13_coding_regenerate",
           st13c == 200 and g13c.get("regenerate") is True and g13c.get("version_index") == 2
           and bool(g13c.get("reply")),
           {"status": st13c, "regen": {k: g13c.get(k) for k in ("regenerate", "version_index", "reply")}})

        # Node harness for the message queue functions.
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        start = app_js.index("const MSG_QUEUE = {")
        end = app_js.index("function editBarEls(", start)
        src = app_js[start:end]
        harness = r"""
const _store = {};
global.localStorage = { getItem: k => (_store[k] === undefined ? null : _store[k]), setItem: (k, v) => { _store[k] = String(v); } };
const _els = {};
function _el(id) { return _els[id] || (_els[id] = { id, hidden: false, textContent: '', append: () => {}, addEventListener: () => {} }); }
global.document = { getElementById: id => _el(id) };
function el(tag, attrs, ...kids) { return { tag, attrs, kids }; }
let _sent = [];
let _busy = { chat: false, coding: false };
function threadBusy(t) { return !!_busy[t]; }
function sendChat(text, a, opts) { _sent.push({ tab: 'chat', text, opts }); }
function cwSendCodingChat(text, opts) { _sent.push({ tab: 'coding', text, opts }); }
""" + src + r"""
function assert(c, m) { if (!c) { throw new Error('assert: ' + m); } }
MSG_QUEUE.chat.items = []; MSG_QUEUE.chat.paused = false; MSG_QUEUE.chat.held = false;
MSG_QUEUE.coding.items = []; MSG_QUEUE.coding.paused = false; MSG_QUEUE.coding.held = false;
assert(msgQueueAdd('chat', 'one') === true, 'add one');
assert(msgQueueAdd('chat', 'two') === true, 'add two');
assert(msgQueueAdd('chat', '   ') === false, 'blank refused');
assert(MSG_QUEUE.chat.items.length === 2, 'two queued');
assert(JSON.parse(_store['bubba-msg-queue-chat-v1']).items.length === 2, 'saved');
_busy.chat = true;
assert(msgQueueDrain('chat') === false, 'no drain while busy');
_busy.chat = false;
assert(msgQueueDrain('chat') === true, 'drain one');
assert(_sent.length === 1 && _sent[0].text === 'one' && _sent[0].opts.fromQueue === true, 'sent one');
assert(MSG_QUEUE.chat.items.length === 1 && MSG_QUEUE.chat.items[0].text === 'two', 'two left');
msgQueueAfterTurn('chat', 'error');
assert(MSG_QUEUE.chat.paused === true, 'error pauses');
_sent = [];
assert(msgQueueDrain('chat') === false && _sent.length === 0, 'paused holds');
msgQueueResume('chat');
assert(_sent.length === 1 && _sent[0].text === 'two', 'resume drains');
msgQueueAdd('coding', 'c1'); msgQueueAdd('coding', 'c2');
_busy.coding = true;
msgQueueAfterTurn('coding', 'stopped');
assert(MSG_QUEUE.coding.held === true && MSG_QUEUE.coding.paused === false, 'stop holds');
_busy.coding = false;
assert(msgQueueDrain('coding') === true && _sent[_sent.length - 1].tab === 'coding'
       && _sent[_sent.length - 1].text === 'c1', 'coding drain');
const id = MSG_QUEUE.coding.items[0].id;
msgQueueRemove('coding', id);
assert(MSG_QUEUE.coding.items.length === 0 && MSG_QUEUE.coding.held === false, 'remove last clears held');
MSG_QUEUE.chat.items = []; MSG_QUEUE.chat.paused = true; MSG_QUEUE.chat.held = false;
msgQueueAdd('chat', 'persist');
MSG_QUEUE.chat.items = []; MSG_QUEUE.chat.paused = false; MSG_QUEUE.chat.held = false;
msgQueueLoad('chat');
assert(MSG_QUEUE.chat.paused === true && MSG_QUEUE.chat.items.length === 1
       && MSG_QUEUE.chat.items[0].text === 'persist', 'load persisted paused queue');
console.log('QUEUE_OK');
"""
        tmp_js = TEST_DIR / "queue_harness.js"
        tmp_js.write_text(harness, encoding="utf-8")
        proc = subprocess.run(["node", str(tmp_js)], capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            print("node queue stderr:", (proc.stderr or "")[-500:], flush=True)
        ck(checks, "h13_msg_queue_node_harness",
           proc.returncode == 0 and "QUEUE_OK" in (proc.stdout or ""),
           {"rc": proc.returncode, "out": (proc.stdout or "")[-200:], "err": (proc.stderr or "")[-400:]})

        # ---------- H5/H6/H7 source guards ----------
        def between(name, end_marker):
            a = app_js.index("function " + name + "(")
            b = app_js.find(end_marker, a)
            return app_js[a:b if b > 0 else a + 6000]

        h5_ok = ("histApplySelect('chat-model'" in between("loadChatHistory", "function ")
                 or "histApplySelect('chat-model'" in app_js)
        h5_ok = h5_ok and ("cwSetSelectValue('cw-chat-model'" in app_js)
        h6_ok = ("editorInsideHasFocus(" in app_js and "editorDirtyInside(" in app_js
                 and "dataset.dirty = '1'" in app_js)
        h7_ok = ("function renderFtDetail" in app_js and "editorInsideHasFocus" in app_js
                 and "ft-more-steps" in app_js and "dataset.dirty" in app_js)
        ck(checks, "h5_picker_sync_sources", h5_ok, {})
        ck(checks, "h6_h7_poll_guard_sources", h6_ok and h7_ok, {"h6": h6_ok, "h7": h7_ok})

    except Exception:
        res["error"] = traceback.format_exc()[-2000:]
        print(res["error"], flush=True)
    finally:
        for srv in (server, model_server):
            try:
                if srv is not None:
                    srv.shutdown()
                    srv.server_close()
            except Exception:
                pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    # ---------- H11: clean copy without logs/ artifacts still exits 0 ----------
    try:
        clean = TEST_DIR.parent / f"_pass142w_clean_{os.getpid()}"
        if clean.exists():
            shutil.rmtree(clean, ignore_errors=True)
        clean.mkdir(parents=True, exist_ok=True)
        names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"],
                               capture_output=True, text=True, timeout=30).stdout.split("\0")
        for rel in names:
            if not rel:
                continue
            srcf = ROOT / rel
            dstf = clean / rel
            if srcf.is_file():
                dstf.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(srcf, dstf)
        h11_detail = {}
        h11_ok = True
        LOGS.mkdir(parents=True, exist_ok=True)
        for script in ("pass142e_test.py", "pass142f_test.py", "pass142g_test.py",
                       "pass142h_test.py", "pass139b_test.py"):
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            p = subprocess.run([sys.executable, str(clean / "scripts" / script)],
                               cwd=str(clean), capture_output=True, text=True, timeout=240, env=env)
            out = (p.stdout or "") + (p.stderr or "")
            h11_detail[script] = {"rc": p.returncode,
                                  "skip": "[SKIP]" in out,
                                  "tail": out[-220:]}
            h11_ok = h11_ok and p.returncode == 0 and "[SKIP]" in out
        (LOGS / "pass142w-h11-debug.json").write_text(json.dumps(h11_detail, indent=2), encoding="utf-8")
        ck(checks, "h11_browser_suites_clean_clone_skip", h11_ok, h11_detail)
        shutil.rmtree(clean, ignore_errors=True)
    except Exception:
        checks["h11_browser_suites_clean_clone_skip"] = False
        print("H11 clean clone test error:", traceback.format_exc()[-800:], flush=True)

    res["passed"] = sum(1 for v in checks.values() if v)
    res["total"] = len(checks)
    res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
    res["finished"] = now()
    lines.append(f"pass142w_test: {res['passed']}/{res['total']} checks, result {res['result']}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"pass142w_test: {res['passed']}/{res['total']} checks, result {res['result']}")
    return 0 if res["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
