#!/usr/bin/env python3
"""Pass 131b modes A-D, mid-reply model switch, Chat Stop test (fakes only).

No GPU, no real model load. Uses a fake llama-swap/OpenAI-compatible server
that streams SSE slowly so Stop and mid-reply switch can be checked end to end.

Writes logs/pass131b-modes-test.txt and .json. Temp files live under tmp/.
"""
import http.client
import http.server
import json
import os
import shutil
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import modes  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass131b-modes-test.txt"
OUT_JSON = LOGS / "pass131b-modes-test.json"
TEST_DIR = bp.TEMP / f"_modes_test_{os.getpid()}"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("no free test port")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)
    return bool(cond)


class FakeSwap(http.server.BaseHTTPRequestHandler):
    """Fake llama-swap: health, running, models, unload, JSON and slow SSE chat."""

    stream_pieces = ["Hello", " from", " the", " fake", " model."]
    stream_delay = 0.0
    bad_models = []
    calls = []
    call_count = 0
    fail_call_numbers = []
    unload_status = 200
    unload_calls = 0
    sent_parts = 0
    aborted = False
    finished = 0
    running = []
    models = [{"id": x, "capabilities": {"function_calling": True}} for x in
              ("bubba-4b", "bubba-4b-256k", "bubba-4b-coding", "bubba-9b", "bubba-9b-long")]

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
            self._send(200, {"running": [{"model": m, "state": "ready"} for m in type(self).running]})
        elif path == "/v1/models":
            self._send(200, {"object": "list", "data": type(self).models})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        if path == "/api/models/unload":
            type(self).unload_calls += 1
            if type(self).unload_status != 200:
                self._send(type(self).unload_status, {"ok": False, "error": "unload failed"})
                return
            type(self).running = []
            self._send(200, {"ok": True, "unloaded": True})
            return
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        model = body.get("model")
        type(self).call_count += 1
        type(self).calls.append({"model": model, "messages": body.get("messages") or [],
                                 "stream": bool(body.get("stream")),
                                 "tools": bool(body.get("tools")), "n": type(self).call_count})
        if type(self).call_count in type(self).fail_call_numbers:
            self._send(500, {"error": {"message": "simulated check failure"}})
            return
        if model in type(self).bad_models:
            self._send(503, {"error": {"message": "failed to load model " + str(model)}})
            return
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                for piece in type(self).stream_pieces:
                    chunk = {"id": "s1", "object": "chat.completion.chunk",
                             "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                    type(self).sent_parts += 1
                    if type(self).stream_delay:
                        time.sleep(type(self).stream_delay)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                type(self).finished += 1
            except Exception:
                type(self).aborted = True
            return
        msg = {"role": "assistant", "content": "Fake reply from " + str(model)}
        self._send(200, {"id": "f1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}})


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=30):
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

    def post(self, path, body=None, timeout=30):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)


def stream_request(port, body, on_event, timeout=30):
    """Read NDJSON events from /api/chat/stream; returns list of events."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    conn.request("POST", "/api/chat/stream", body=json.dumps(body).encode("utf-8"),
                 headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    events = []
    while True:
        line = resp.readline()
        if not line:
            break
        txt = line.decode("utf-8", errors="replace").strip()
        if not txt:
            continue
        try:
            ev = json.loads(txt)
        except Exception:
            continue
        events.append(ev)
        if on_event:
            on_event(ev)
    conn.close()
    return events


def main():
    lines = []

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    servers = []
    log(f"=== Pass 131b modes and stop test started {res['started']} ===")
    try:
        # ---------- 1. Routing weights and boundaries ----------
        ck(checks, "weights_exact",
           modes.WEIGHTS == {"code": 30, "reasoning": 25, "technical": 25, "length": 10,
                             "simple": -5, "multi_step": 3, "question": 2},
           modes.WEIGHTS)
        ck(checks, "boundaries_0_14_0_15_0_34_0_35",
           modes.classify_score(0.14) == "A" and modes.classify_score(0.15) == "B"
           and modes.classify_score(0.34) == "B" and modes.classify_score(0.35) == "B"
           and modes.classify_score(0.36) == "C"
           and modes.classify_score(0.05) == "A" and modes.classify_score(0.60) == "C",
           {x: modes.classify_score(x) for x in (0.14, 0.15, 0.34, 0.35, 0.36)})
        s15 = modes.score_message("think step by step then compare?")  # reasoning 25 - simple? + multi? + ?
        s_b = modes.score_message("please rewrite this?")  # simple -5 + question 2 = -0.03 -> A
        s_code = modes.score_message("Please debug this python function error?")
        s_tech = modes.score_message("Explain the database protocol and network algorithm, be thorough and compare trade-offs.")
        ck(checks, "message_scores_route_modes",
           s_b["mode"] == "A" and s_code["mode"] == "B" and s_tech["mode"] == "C"
           and s_code["score"] == 0.32 and "code" in s_code["signals"],
           {"simple": s_b, "code": s_code, "tech": s_tech})
        # Boundary messages with exact known signal weights (no tautology):
        # reasoning 25 + multi_step 3 + question 2 = 0.30 -> B (Deep is 0.35+).
        s_rs = modes.score_message("think step by step then compare?")
        s_multi_q = modes.score_message("do this, then do that?")
        s_code_q = modes.score_message("debug this code?")
        s_empty = modes.score_message("")
        # reasoning 25 + question 2 = 0.27 -> B; code 30 + question 2 = 0.32 -> B;
        # question alone 2 = 0.02 -> A; empty 0.0 -> A; exact boundary 0.15/0.35 are B, 0.36 is C.
        ck(checks, "boundary_messages_exact",
           s_rs["score"] == 0.27 and s_rs["mode"] == "B"
           and s_rs["signals"] == ["reasoning", "question"]
           and s_multi_q["score"] == 0.02 and s_multi_q["mode"] == "A"
           and s_code_q["score"] == 0.32 and s_code_q["mode"] == "B"
           and s_empty["score"] == 0.0 and s_empty["mode"] == "A"
           and modes.classify_score(0.14) == "A" and modes.classify_score(0.15) == "B"
           and modes.classify_score(0.35) == "B" and modes.classify_score(0.36) == "C",
           {"rs": s_rs, "multi_q": s_multi_q, "code_q": s_code_q, "empty": s_empty})
        ck(checks, "mode_catalog_plain_words_models",
           all(modes.mode_public(mid) for mid in "ABCD")
           and modes.MODES["A"]["name"] == "Quick" and modes.MODES["B"]["name"] == "Standard"
           and modes.MODES["C"]["name"] == "Deep" and modes.MODES["D"]["name"] == "Max"
           and modes.MODES["A"]["model"] == "bubba-4b" and modes.MODES["B"]["model"] == "bubba-9b"
           and modes.MODES["C"]["model"] == "bubba-9b-long" and modes.MODES["D"]["model"] == "bubba-9b-long"
           and all(m["desc"] and m["reasoning"] and isinstance(m["rounds"], int) for m in modes.MODES.values())
           and modes.MODES["A"]["rounds"] <= 1 and modes.MODES["B"]["rounds"] == 2
           and 4 <= modes.MODES["C"]["rounds"] <= 5 and modes.MODES["D"]["rounds"] == 6
           and modes.MODES["C"]["self_check"] == 1 and modes.MODES["D"]["retry"] is True,
           {k: modes.MODES[k] for k in "ABCD"})
        ck(checks, "mode_badge_text",
           modes.badge_text(modes.resolve_mode("C", ["bubba-4b", "bubba-9b", "bubba-9b-long"], "x"))
           == "Mode C · Deep · Bubba 9B long context (bubba-9b-long) — you picked this mode"
           and "long code question" in modes.reason_text(["length", "code", "question"])
           and "code question" in modes.reason_text(["code", "question"]),
           {"badge": modes.badge_text(modes.resolve_mode("C", ["bubba-9b-long"], "x"))})

        # ---------- 2. Fallback chain D > C > B > A ----------
        r_d_to_c = modes.resolve_mode("D", ["bubba-4b", "bubba-9b-long"], "x")
        # D and C share the same primary model, so both are present; test D -> B when 9B long is missing.
        r_d_b = modes.resolve_mode("D", ["bubba-4b", "bubba-9b"], "x")
        r_d_a = modes.resolve_mode("D", ["bubba-4b"], "x")
        r_c_a = modes.resolve_mode("C", ["bubba-4b"], "x")
        ck(checks, "fallback_chain_d_c_b_a",
           r_d_to_c["mode"] == "D" and r_d_b["mode"] == "B" and r_d_b["fallback"] is True
           and "Mode D needs a model that is not installed here, so Mode B (Standard) ran this reply."
               == r_d_b["fallback_line"]
           and r_d_a["mode"] == "A" and r_d_a["fallback_line"] ==
               "Mode D needs a model that is not installed here, so Mode A (Quick) ran this reply."
           and r_c_a["mode"] == "A" and r_c_a["fallback"] is True,
           {"d_b": r_d_b, "d_a": r_d_a, "c_a": r_c_a})

        # ---------- 3. Service with fake model server ----------
        FakeSwap.calls = []
        FakeSwap.unload_calls = 0
        FakeSwap.sent_parts = 0
        FakeSwap.aborted = False
        FakeSwap.finished = 0
        FakeSwap.stream_delay = 0.0
        FakeSwap.stream_pieces = ["Hello", " from", " the", " fake", " model."]
        FakeSwap.bad_models = []
        swap_port = pick_port()
        swap_srv = sg.LocalHTTPServer(("127.0.0.1", swap_port), FakeSwap)
        swap_srv.daemon_threads = True
        threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(swap_srv)
        swap_base = f"http://127.0.0.1:{swap_port}"

        site_port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = site_port
        site_cfg = TEST_DIR / "website.json"
        site_cfg.parent.mkdir(parents=True, exist_ok=True)
        site_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        site_data = TEST_DIR / "data"
        site_data.mkdir(parents=True, exist_ok=True)
        svc = web.WebsiteService(site_cfg, port=site_port, data_dir=site_data,
                                 log_file=TEST_DIR / "site.log",
                                 request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json",
                                 children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["llama_swap"] = swap_base
        svc.model_sources.swap_base = swap_base
        svc.model_sources._free_gpu_mib = 8192
        for key in ("memory", "jspace", "graph"):
            svc.upstreams[key] = "http://127.0.0.1:1"
        site_srv = sg.LocalHTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_srv.daemon_threads = True
        threading.Thread(target=site_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(site_srv)
        time.sleep(0.1)
        c = Client(site_port)

        # GET /api/modes
        st_m, md = c.req("GET", "/api/modes")
        ck(checks, "api_modes_lists_four",
           st_m == 200 and md.get("ok") is True and [m["id"] for m in md.get("modes", [])] == ["A", "B", "C", "D"]
           and md.get("default") == "B" and all(m.get("desc") and m.get("model") for m in md["modes"]),
           md)

        # Sticky per chat: first short message auto picks A; second code message stays A.
        st1, r1 = c.post("/api/chat", {"message": "hi", "model": "auto", "mode": "auto",
                                       "tool": "none", "reasoning": "auto"})
        cid = r1.get("chat_id")
        st2, r2 = c.post("/api/chat", {"message": "please debug this python function error?",
                                       "model": "auto", "mode": "auto", "tool": "none",
                                       "reasoning": "auto", "chat_id": cid})
        ck(checks, "sticky_mode_per_chat_auto",
           st1 == 200 and st2 == 200 and r1.get("mode", {}).get("mode") == "A"
           and r2.get("mode", {}).get("mode") == "A"
           and r2.get("mode", {}).get("model") == "bubba-4b"
           and "Mode A" in (r1.get("mode_badge") or "") and "bubba-4b" in (r1.get("mode_badge") or "")
           and r1.get("mode", {}).get("reason") == "short simple question",
           {"r1": r1.get("mode"), "r2": r2.get("mode")})

        # Pass 131c M5: a hand pick (Mode C) stays for explicit picks, and choosing Auto clears it.
        st3, r3 = c.post("/api/chat", {"message": "hello", "model": "auto", "mode": "C",
                                       "tool": "none", "reasoning": "auto"})
        cid3 = r3.get("chat_id")
        st4a, r4a = c.post("/api/chat", {"message": "hi", "model": "auto", "mode": "C",
                                        "tool": "none", "reasoning": "auto", "chat_id": cid3})
        st4, r4 = c.post("/api/chat", {"message": "please debug this python function error?",
                                       "model": "auto", "mode": "auto",
                                       "tool": "none", "reasoning": "auto", "chat_id": cid3})
        ck(checks, "hand_pick_stays_when_mode_picked",
           st3 == 200 and st4a == 200 and r3.get("mode", {}).get("mode") == "C"
           and r3.get("mode", {}).get("manual") is True
           and r4a.get("mode", {}).get("mode") == "C"
           and r4a.get("mode", {}).get("manual") is True
           and r4a.get("mode", {}).get("model") == "bubba-9b-long"
           and "Mode C" in (r4a.get("mode_badge") or ""),
           {"r3": r3.get("mode"), "r4a": r4a.get("mode")})
        ck(checks, "auto_clears_hand_pick",
           st4 == 200 and r4.get("mode", {}).get("mode") == "B"
           and r4.get("mode", {}).get("manual") is False
           and r4.get("mode", {}).get("manual_pick") is False
           and r4.get("mode", {}).get("model") == "bubba-9b"
           and r4.get("model") == "bubba-9b"
           and "Mode B" in (r4.get("mode_badge") or "")
           and "Mode C" not in (r4.get("mode_badge") or ""),
           {"r4_mode": r4.get("mode"), "r4_badge": r4.get("mode_badge")})

        # Pass 131c M4: hand-picked model badge names the model that answered and says rules were not used.
        st5, r5 = c.post("/api/chat", {"message": "please debug this code", "model": "bubba-4b",
                                       "mode": "D", "tool": "none", "reasoning": "auto"})
        ck(checks, "hand_picked_model_not_overridden",
           st5 == 200 and r5.get("model") == "bubba-4b"
           and r5.get("mode", {}).get("model_handpicked") is True
           and r5.get("mode", {}).get("applied") is False
           and r5.get("mode", {}).get("answered_model") == "bubba-4b"
           and "bubba-4b" in (r5.get("mode_badge") or "")
           and "mode rules were not used" in (r5.get("mode_badge") or "")
           and "bubba-9b-long" not in (r5.get("mode_badge") or ""),
           {"model": r5.get("model"), "mode": r5.get("mode"), "badge": r5.get("mode_badge")})

        # Fallback chain through service: only bubba-4b is available.
        saved_models = list(svc.chat_models)
        svc.chat_models = ["bubba-4b"]
        st6, r6 = c.post("/api/chat", {"message": "think hard and analyze this database algorithm",
                                       "model": "auto", "mode": "D", "tool": "none", "reasoning": "auto"})
        ck(checks, "service_fallback_line_plain",
           st6 == 200 and r6.get("mode", {}).get("mode") == "A"
           and r6.get("mode", {}).get("requested_mode") == "D"
           and r6.get("mode_notice") ==
               "Mode D needs a model that is not installed here, so Mode A (Quick) ran this reply."
           and r6.get("model") == "bubba-4b"
           and r6.get("mode", {}).get("answered_model") == "bubba-4b"
           and (r6.get("mode_badge") or "").startswith("Mode A") and "bubba-4b" in (r6.get("mode_badge") or ""),
           {"mode": r6.get("mode"), "notice": r6.get("mode_notice"), "badge": r6.get("mode_badge"),
            "error": r6.get("error")})
        svc.chat_models = saved_models

        # Bad chat_id is still refused (pass 97 check kept).
        st_bad, bad_res = c.post("/api/chat", {"message": "hi", "model": "auto", "mode": "auto",
                                               "tool": "none", "chat_id": "../x"})
        ck(checks, "invalid_chat_id_refused", st_bad == 400, {"status": st_bad, "res": bad_res})

        # Mode settings: B uses 2 rounds max, low reasoning.
        st7, r7 = c.post("/api/chat", {"message": "please debug this python function?",
                                       "model": "auto", "mode": "B", "tool": "none", "reasoning": "auto"})
        ck(checks, "mode_settings_applied",
           st7 == 200 and r7.get("max_tool_rounds") == 2
           and r7.get("mode", {}).get("reasoning") == "low"
           and r7.get("model") == "bubba-9b",
           {"rounds": r7.get("max_tool_rounds"), "reasoning": r7.get("reasoning"), "model": r7.get("model")})

        # ---------- 4. Stop ends the server turn and keeps partial text ----------
        FakeSwap.calls = []
        FakeSwap.sent_parts = 0
        FakeSwap.finished = 0
        FakeSwap.aborted = False
        FakeSwap.stream_pieces = ["One", " two", " three", " four", " five", " six", " seven", " eight"]
        FakeSwap.stream_delay = 0.20
        events = []
        stop_result = {}
        got_first = threading.Event()
        turn_id = "turn-stop-test"

        def on_ev(ev):
            events.append(ev)
            if ev.get("type") == "delta" and not got_first.is_set():
                got_first.set()

        def run_stream():
            try:
                stream_request(site_port, {"message": "Stream a long answer please", "model": "auto",
                                           "mode": "A", "tool": "none", "reasoning": "auto",
                                           "turn_id": turn_id}, on_ev)
            except Exception as e:
                events.append({"type": "client_error", "error": str(e)})

        t = threading.Thread(target=run_stream, daemon=True)
        t.start()
        got_first.wait(5)
        time.sleep(0.25)
        st_s, stop_res = c.post("/api/chat/stop", {"turn_id": turn_id, "chat_id": ""})
        stop_result.update(stop_res or {})
        t.join(5)
        text_parts = "".join(e.get("text") or "" for e in events if e.get("type") == "delta")
        done_ev = next((e.get("result") for e in events if e.get("type") == "done"), None) or {}
        ck(checks, "stop_ends_server_turn_fake_stops_early",
           st_s == 200 and stop_result.get("stopped") is True
           and FakeSwap.sent_parts < len(FakeSwap.stream_pieces)
           and (FakeSwap.aborted or FakeSwap.finished == 0)
           and not t.is_alive(),
           {"stop": stop_result, "sent": FakeSwap.sent_parts, "total": len(FakeSwap.stream_pieces),
            "aborted": FakeSwap.aborted, "finished": FakeSwap.finished, "alive": t.is_alive()})
        ck(checks, "stop_keeps_partial_and_marks_stopped",
           done_ev.get("stopped") is True and done_ev.get("reply") == text_parts
           and text_parts != ""            and "Stopped by you" in (done_ev.get("stopped_marker") or "")
           and ("Stopped by you" not in (done_ev.get("reply") or "")),
           {"reply": done_ev.get("reply"), "text_parts": text_parts,
            "marker": done_ev.get("stopped_marker")})
        # Transcript marker in saved history.
        hist_cid = done_ev.get("chat_id")
        st_h, hist = c.req("GET", "/api/chat/history?chat_id=" + str(hist_cid))
        last_msg = next((m for m in reversed(hist.get("messages") or []) if m.get("role") == "assistant"), {})
        ck(checks, "stopped_transcript_marker_saved",
           st_h == 200 and last_msg.get("stopped") is True
           and last_msg.get("reply") == text_parts
           and "Stopped by you" in (last_msg.get("stopped_marker") or ""),
           {"last": {k: last_msg.get(k) for k in ("reply", "stopped", "stopped_marker")}})
        # Stop with no running turn says nothing changed.
        st_n, no_turn = c.post("/api/chat/stop", {"turn_id": "nope"})
        ck(checks, "stop_no_turn_plain",
           st_n == 200 and no_turn.get("stopped") is False
           and "No reply was running" in (no_turn.get("message") or ""),
           no_turn)

        # ---------- 5. Mid-reply model switch: yes path, prefix handoff, join marker ----------
        FakeSwap.calls = []
        FakeSwap.unload_calls = 0
        FakeSwap.sent_parts = 0
        FakeSwap.finished = 0
        FakeSwap.aborted = False
        FakeSwap.stream_pieces = ["Part one", " part two", " part three", " part four"]
        FakeSwap.stream_delay = 0.25
        FakeSwap.bad_models = []
        sw_events = []
        sw_first = threading.Event()
        sw_turn = "turn-switch-yes"

        def on_sw(ev):
            sw_events.append(ev)
            if ev.get("type") == "delta" and not sw_first.is_set():
                sw_first.set()

        def run_sw():
            try:
                stream_request(site_port, {"message": "Write a long story please", "model": "auto",
                                           "mode": "A", "tool": "none", "reasoning": "auto",
                                           "turn_id": sw_turn}, on_sw)
            except Exception as e:
                sw_events.append({"type": "client_error", "error": str(e)})

        ts = threading.Thread(target=run_sw, daemon=True)
        ts.start()
        sw_first.wait(5)
        time.sleep(0.20)
        partial = "".join(e.get("text") or "" for e in sw_events if e.get("type") == "delta")
        st_sw, sw_res = c.post("/api/chat/switch-model", {
            "turn_id": sw_turn, "old_model": "bubba-4b", "model": "bubba-9b",
            "mode": "auto", "message": "Write a long story please"})
        ts.join(5)
        ck(checks, "mid_reply_switch_stops_unloads_loads_new",
           st_sw == 200 and sw_res.get("ok") is True and sw_res.get("switched") is True
           and sw_res.get("model") == "bubba-9b" and sw_res.get("unloaded") is True
           and FakeSwap.unload_calls >= 1
           and any(call["model"] == "bubba-9b" for call in FakeSwap.calls),
           {"status": st_sw, "res": sw_res, "unloads": FakeSwap.unload_calls,
            "calls": [call["model"] for call in FakeSwap.calls]})
        # Continuation carries the same prompt, the same chat id and the partial reply as assistant prefix.
        sw_done = next((e.get("result") for e in sw_events if e.get("type") == "done"), None) or {}
        sw_chat_id = sw_res.get("chat_id") or sw_done.get("chat_id")
        ck(checks, "mid_reply_switch_first_message_keeps_chat_id",
           bool(sw_chat_id) and sw_done.get("chat_id") == sw_chat_id
           and sw_res.get("chat_id") == sw_chat_id,
           {"sw_res": sw_res.get("chat_id"), "done": sw_done.get("chat_id")})
        FakeSwap.calls = []
        FakeSwap.stream_pieces = [" continued", " to the end."]
        FakeSwap.stream_delay = 0.0
        cont_events = stream_request(site_port, {
            "message": "Write a long story please", "model": "bubba-9b", "mode": "auto",
            "tool": "none", "reasoning": "auto", "history": [], "chat_id": sw_chat_id,
            "assistant_prefix": partial, "continuation": True,
            "join_from_model": sw_res.get("old_model") or "bubba-4b", "turn_id": "turn-switch-cont"}, None)
        cont_done = next((e.get("result") for e in cont_events if e.get("type") == "done"), {}) or {}
        sent_messages = FakeSwap.calls[-1]["messages"] if FakeSwap.calls else []
        has_user = any(m.get("role") == "user" and m.get("content") == "Write a long story please"
                       for m in sent_messages)
        has_prefix = any(m.get("role") == "assistant" and m.get("content") == partial
                         for m in sent_messages)
        cont_cid = cont_done.get("chat_id")
        st_ch, hist2 = c.req("GET", "/api/chat/history?chat_id=" + str(cont_cid))
        join_rec = next((m for m in (hist2.get("messages") or []) if m.get("role") == "join"), None)
        ck(checks, "partial_prefix_handoff_and_join_marker",
           cont_done.get("reply") == partial + " continued to the end."
           and has_user and has_prefix and partial != ""
           and cont_done.get("joined_from") == "bubba-4b"
           and join_rec and "Model switched from bubba-4b to bubba-9b" in (join_rec.get("content") or ""),
           {"reply": cont_done.get("reply"), "partial": partial, "has_user": has_user,
            "has_prefix": has_prefix, "join": join_rec})
        # Pass 131c M1: the stopped old turn does not also save its partial, so history has one record.
        sw_asst = [m for m in (hist2.get("messages") or []) if m.get("role") == "assistant"]
        ck(checks, "mid_reply_switch_history_no_duplicate_partial",
           len(sw_asst) == 1 and sw_asst[0].get("reply") == partial + " continued to the end."
           and sw_asst[0].get("stopped") is False
           and not any(m.get("stopped") for m in (hist2.get("messages") or [])),
           {"assistants": [(m.get("reply"), m.get("stopped")) for m in sw_asst],
            "roles": [m.get("role") for m in (hist2.get("messages") or [])]})

        # Endpoint target: no unload step.
        ep_dir = site_data / "endpoints"
        ep_dir.mkdir(parents=True, exist_ok=True)
        ep_rec = {"id": "ep-modes", "name": "Fake Remote", "base_url": swap_base + "/v1",
                  "models": ["bubba-9b", "remote-z"], "model_id": "bubba-9b", "status": "reachable"}
        (ep_dir / "endpoints.json").write_text(json.dumps({"version": 1, "endpoints": [ep_rec]}, indent=2),
                                               encoding="utf-8")
        unload_before = FakeSwap.unload_calls
        st_ep, ep_res = c.post("/api/chat/switch-model", {
            "old_model": "bubba-4b", "model": "endpoint:ep-modes:bubba-9b", "message": "hi"})
        ck(checks, "mid_reply_switch_endpoint_no_unload",
           st_ep == 200 and ep_res.get("ok") is True
           and ep_res.get("model_source") == "endpoint"
           and FakeSwap.unload_calls == unload_before,
           {"status": st_ep, "res": ep_res, "unload_before": unload_before,
            "unload_after": FakeSwap.unload_calls})
        # Pass 131c M4: mode badge names the mapped endpoint model that really answered.
        svc.model_sources.save_map({"app_id": "bubba-9b-long", "kind": "endpoint",
                                    "endpoint_id": "ep-modes", "model": "remote-z"})
        st_mp, r_mp = c.post("/api/chat", {"message": "hello", "model": "auto", "mode": "C",
                                           "tool": "none", "reasoning": "auto"})
        svc.model_sources.clear_map("bubba-9b-long")
        ck(checks, "mode_badge_names_answered_model_mapped_endpoint",
           st_mp == 200 and r_mp.get("model") == "remote-z"
           and r_mp.get("mode", {}).get("mode") == "C"
           and r_mp.get("mode", {}).get("answered_model") == "remote-z"
           and "remote-z" in (r_mp.get("mode_badge") or "")
           and "bubba-9b-long" not in (r_mp.get("mode_badge") or "")
           and (r_mp.get("reply") or "").startswith("Fake reply from remote-z"),
           {"model": r_mp.get("model"), "mode": r_mp.get("mode"), "badge": r_mp.get("mode_badge"),
            "reply": r_mp.get("reply"), "error": r_mp.get("error")})

        # Load failure: keep old model, plain words, retry offered, raw only in details.
        FakeSwap.bad_models = ["bubba-4b-256k"]
        st_fail, fail_res = c.post("/api/chat/switch-model", {
            "old_model": "bubba-4b", "model": "bubba-4b-256k", "message": "hi"})
        ck(checks, "mid_reply_switch_load_failure_plain_and_retry",
           st_fail == 409 and fail_res.get("ok") is False
           and fail_res.get("kept_model") == "bubba-4b"
           and fail_res.get("can_retry") is True
           and "did not load" in (fail_res.get("error") or "")
           and "old model was kept" in (fail_res.get("error") or "")
           and "Retry" in (fail_res.get("next_step") or "")
           and "failed to load" in (fail_res.get("details") or ""),
           {"status": st_fail, "res": fail_res})
        FakeSwap.bad_models = []

        # Pass 131c M3: an unload failure (not HTTP 200) keeps the running reply and loads nothing.
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        FakeSwap.fail_call_numbers = []
        FakeSwap.unload_calls = 0
        FakeSwap.unload_status = 500
        FakeSwap.sent_parts = 0
        FakeSwap.finished = 0
        FakeSwap.aborted = False
        FakeSwap.stream_pieces = ["Keep", " me", " going", " please"]
        FakeSwap.stream_delay = 0.15
        m3_events = []
        m3_first = threading.Event()

        def on_m3(ev):
            m3_events.append(ev)
            if ev.get("type") == "delta" and not m3_first.is_set():
                m3_first.set()

        def run_m3():
            try:
                stream_request(site_port, {"message": "Write a long story please", "model": "auto",
                                           "mode": "A", "tool": "none", "reasoning": "auto",
                                           "turn_id": "turn-m3"}, on_m3)
            except Exception as e:
                m3_events.append({"type": "client_error", "error": str(e)})

        tm3 = threading.Thread(target=run_m3, daemon=True)
        tm3.start()
        m3_first.wait(5)
        st_m3, m3_res = c.post("/api/chat/switch-model", {
            "turn_id": "turn-m3", "old_model": "bubba-4b", "model": "bubba-9b",
            "message": "Write a long story please"})
        tm3.join(6)
        m3_done = next((e.get("result") for e in m3_events if e.get("type") == "done"), None) or {}
        FakeSwap.unload_status = 200
        ck(checks, "switch_unload_failure_keeps_reply_and_does_not_load",
           st_m3 == 409 and m3_res.get("ok") is False and m3_res.get("unload_failed") is True
           and "could not be unloaded" in (m3_res.get("error") or "")
           and "unload failed" in (m3_res.get("details") or "")
           and not any(call["model"] == "bubba-9b" for call in FakeSwap.calls)
           and m3_done.get("stopped") is False
           and "".join(e.get("text") or "" for e in m3_events if e.get("type") == "delta") == "Keep me going please"
           and FakeSwap.finished == 1,
           {"status": st_m3, "res": m3_res, "done_stopped": m3_done.get("stopped"),
            "finished": FakeSwap.finished, "aborted": FakeSwap.aborted,
            "calls": [call["model"] for call in FakeSwap.calls]})

        # Pass 131c M2: a stale target is refused before the running reply is stopped.
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        FakeSwap.sent_parts = 0
        FakeSwap.finished = 0
        FakeSwap.aborted = False
        FakeSwap.stream_pieces = ["Stale", " switch", " must", " not", " stop", " me."]
        FakeSwap.stream_delay = 0.18
        m2_events = []
        m2_first = threading.Event()

        def on_m2(ev):
            m2_events.append(ev)
            if ev.get("type") == "delta" and not m2_first.is_set():
                m2_first.set()

        def run_m2():
            try:
                stream_request(site_port, {"message": "Write a long story please", "model": "auto",
                                           "mode": "A", "tool": "none", "reasoning": "auto",
                                           "turn_id": "turn-m2"}, on_m2)
            except Exception as e:
                m2_events.append({"type": "client_error", "error": str(e)})

        tm2 = threading.Thread(target=run_m2, daemon=True)
        tm2.start()
        m2_first.wait(5)
        st_m2, m2_res = c.post("/api/chat/switch-model", {
            "turn_id": "turn-m2", "old_model": "bubba-4b", "model": "user-gone-00000000",
            "message": "Write a long story please"})
        tm2.join(8)
        m2_done = next((e.get("result") for e in m2_events if e.get("type") == "done"), None) or {}
        m2_text = "".join(e.get("text") or "" for e in m2_events if e.get("type") == "delta")
        ck(checks, "stale_switch_validated_before_stopping_reply",
           st_m2 == 409 and m2_res.get("ok") is False
           and "old model was kept" in (m2_res.get("error") or "")
           and m2_done.get("stopped") is False
           and m2_text == "Stale switch must not stop me."
           and FakeSwap.finished == 1
           and not any(call["model"] == "user-gone-00000000" for call in FakeSwap.calls),
           {"status": st_m2, "res": m2_res, "done_stopped": m2_done.get("stopped"),
            "finished": FakeSwap.finished, "text": m2_text})

        # Pass 131c M6/M7/M12: self check, retry, sequential sub-agent, plain errors, mode fallback.
        FakeSwap.stream_delay = 0.0
        FakeSwap.stream_pieces = ["Hello", " from", " the", " fake", " model."]
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        FakeSwap.fail_call_numbers = []
        st_mc, r_mc = c.post("/api/chat", {"message": "hello", "model": "auto", "mode": "C",
                                           "tool": "none", "reasoning": "auto"})
        mc_models = [call["model"] for call in FakeSwap.calls]
        ck(checks, "mode_c_self_check_single_call",
           st_mc == 200 and mc_models == ["bubba-9b-long", "bubba-9b-long"]
           and any("Self check" in str(call["messages"]) for call in FakeSwap.calls[1:])
           and (r_mc.get("self_check") or {}).get("ran") is True
           and (r_mc.get("self_check") or {}).get("attempt") == 1
           and r_mc.get("subagent") is None,
           {"models": mc_models, "self_check": r_mc.get("self_check"), "subagent": r_mc.get("subagent"),
            "error": r_mc.get("error")})
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        st_md, r_md = c.post("/api/chat", {"message": "think hard and analyze this database algorithm",
                                           "model": "auto", "mode": "D", "tool": "none", "reasoning": "auto"})
        md_models = [call["model"] for call in FakeSwap.calls]
        ck(checks, "mode_d_sequential_subagent_call",
           st_md == 200 and len(md_models) == 3 and all(m == "bubba-9b-long" for m in md_models)
           and "Self check" in str(FakeSwap.calls[1]["messages"])
           and "Sequential sub-agent" in str(FakeSwap.calls[2]["messages"])
           and (r_md.get("self_check") or {}).get("ran") is True
           and (r_md.get("self_check") or {}).get("attempt") == 1
           and (r_md.get("subagent") or {}).get("ran") is True
           and (r_md.get("subagent") or {}).get("used") is True
           and r_md.get("reply") == "Fake reply from bubba-9b-long",
           {"models": md_models, "self_check": r_md.get("self_check"), "subagent": r_md.get("subagent"),
            "reply": r_md.get("reply"), "error": r_md.get("error")})
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        FakeSwap.fail_call_numbers = [2]
        st_mr, r_mr = c.post("/api/chat", {"message": "think hard and analyze this database algorithm",
                                           "model": "auto", "mode": "D", "tool": "none", "reasoning": "auto"})
        FakeSwap.fail_call_numbers = []
        mr_models = [call["model"] for call in FakeSwap.calls]
        ck(checks, "mode_d_self_check_retry_once_then_subagent",
           st_mr == 200 and len(mr_models) == 4
           and (r_mr.get("self_check") or {}).get("ran") is True
           and (r_mr.get("self_check") or {}).get("attempt") == 2
           and (r_mr.get("self_check") or {}).get("retry") is True
           and (r_mr.get("subagent") or {}).get("ran") is True
           and any("Self check" in str(call["messages"]) for call in FakeSwap.calls[1:3])
           and "Sequential sub-agent" in str(FakeSwap.calls[3]["messages"]),
           {"models": mr_models, "self_check": r_mr.get("self_check"), "subagent": r_mr.get("subagent"),
            "error": r_mr.get("error")})
        FakeSwap.bad_models = ["bubba-4b"]
        st_mf, r_mf = c.post("/api/chat", {"message": "hi", "model": "bubba-4b", "tool": "none", "reasoning": "auto"})
        FakeSwap.bad_models = []
        ck(checks, "chat_model_failed_plain_error_with_details",
           st_mf == 502 and r_mf.get("ok") is False and r_mf.get("error_kind") == "model_failed"
           and "failed to load" in (r_mf.get("error") or "").lower() and bool(r_mf.get("next_step"))
           and "failed to load model bubba-4b" in (r_mf.get("details") or ""),
           {"status": st_mf, "res": r_mf})
        # M12: a mapping to a removed local model drops the mode to the next lower one.
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        map_file = svc.model_sources.map_file
        old_map = map_file.read_text(encoding="utf-8") if map_file.is_file() else None
        map_file.parent.mkdir(parents=True, exist_ok=True)
        map_file.write_text(json.dumps({"version": 1, "map": {
            "bubba-9b": {"kind": "local", "model": "user-gone-deadbeef"}}}), encoding="utf-8")
        st_gm, r_gm = c.post("/api/chat", {"message": "please debug this python function?",
                                           "model": "auto", "mode": "B", "tool": "none", "reasoning": "auto"})
        if old_map is None:
            map_file.unlink(missing_ok=True)
        else:
            map_file.write_text(old_map, encoding="utf-8")
        ck(checks, "mode_mapping_removed_falls_back_lower",
           st_gm == 200 and r_gm.get("mode", {}).get("mode") == "A"
           and r_gm.get("mode", {}).get("requested_mode") == "B"
           and r_gm.get("mode_notice") ==
               "Mode B needs a model that is not installed here, so Mode A (Quick) ran this reply."
           and r_gm.get("model") == "bubba-4b"
           and [call["model"] for call in FakeSwap.calls] == ["bubba-4b"],
           {"mode": r_gm.get("mode"), "notice": r_gm.get("mode_notice"),
            "models": [call["model"] for call in FakeSwap.calls], "error": r_gm.get("error")})
        # M12: a 5xx load failure in round 1 switches to the next lower mode and retries.
        FakeSwap.calls = []
        FakeSwap.call_count = 0
        FakeSwap.bad_models = ["bubba-9b"]
        st_lf, r_lf = c.post("/api/chat", {"message": "please debug this python function?",
                                           "model": "auto", "mode": "B", "tool": "none", "reasoning": "auto"})
        FakeSwap.bad_models = []
        ck(checks, "mode_load_failure_falls_back_lower_and_retries",
           st_lf == 200 and r_lf.get("mode", {}).get("mode") == "A"
           and r_lf.get("mode", {}).get("requested_mode") == "B"
           and r_lf.get("mode_notice") ==
               "Mode B needs a model that failed to load, so Mode A (Quick) ran this reply."
           and r_lf.get("model") == "bubba-4b"
           and r_lf.get("mode", {}).get("answered_model") == "bubba-4b"
           and (r_lf.get("mode_badge") or "").startswith("Mode A")
           and [call["model"] for call in FakeSwap.calls] == ["bubba-9b", "bubba-4b"],
           {"mode": r_lf.get("mode"), "notice": r_lf.get("mode_notice"),
            "models": [call["model"] for call in FakeSwap.calls], "error": r_lf.get("error")})

        # ---------- 6. Page markers and plain-word confirm yes/no paths ----------
        st_p, html = c.req("GET", "/")
        st_a, app_js = c.req("GET", "/app.js")
        ck(checks, "page_mode_rows_above_model_both_pickers",
           st_p == 200 and st_a == 200
           and all(x in html for x in ('id="chat-mode"', 'id="cw-chat-mode"',
                                       'Mode A · Quick', 'Mode B · Standard (default)',
                                       'Mode C · Deep', 'Mode D · Max',
                                       'id="chat-stop"', 'id="cw-chat-stop"'))
           and html.index('id="chat-mode"') < html.index('id="chat-model"')
           and html.index('id="cw-chat-mode"') < html.index('id="cw-chat-model"'),
           {"has_chat_mode": 'id="chat-mode"' in html})
        ck(checks, "page_mid_reply_confirm_and_mode_badge_markers",
           "Stop the current reply and let" in app_js
           and "carry on from the same prompt and the text so far?" in app_js
           and "window.confirm(ask)" in app_js
           and "sel.value = s.model" in app_js  # no path reverts the picker, nothing changes
           and "/api/chat/switch-model" in app_js
           and "assistant_prefix" in app_js and "continuation: true" in app_js
           and "Model switched from" in app_js
           and "msg-mode-line" in app_js and "msg-mode-notice" in app_js
           and "msg-stopped" in app_js and "msg-join" in app_js
           and "Retry loading" in app_js
           and "ev.key === 'Escape'" in app_js and "stopChatTurn" in app_js
           and "Streaming... Press Stop or Esc to stop." in app_js,
           {"has_confirm": "window.confirm(ask)" in app_js})
        ck(checks, "page_details_foldout_only_for_raw_text",
           "msg-mode-details" in app_js and "'Details'" in app_js
           and "JSON.stringify({" in app_js,
           {})

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
        log(f"checks passed {res['passed']}/{res['total']}")
        log(f"MODES RESULT: {res['result']}")
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["no_error"] = False
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    res["checks"] = checks
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
