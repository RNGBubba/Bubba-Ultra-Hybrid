#!/usr/bin/env python3
"""Pass 105b reasoning level test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port outside 8080-8089
with a temp copy of config/ and a temp data folder. Two fake model servers answer:
one local llama-swap shape with /v1/models reasoning metadata and one
chat-completions compatible endpoint. Checks:
  - levels shown are only the model's real ones (config/coding.json, model card
    and llama-swap /v1/models metadata), never invented;
  - an endpoint that reports reasoning metadata shows its real levels; one that
    does not say falls back to a plain list with a plain note;
  - each level has a plain hint; Bubba is the top option only when the model's
    true highest level can be pushed further;
  - Bubba runs at the model's true top level with our extras on top and the meta
    line names the true top level and the extras;
  - a source that cannot take extras falls back to the highest real level and
    says so plainly;
  - a refused level is rejected with a reason (chat and agent picker);
  - real website data is never touched by this suite.
"""
import hashlib
import http.client
import http.server
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT, LOGS = bp.ROOT, bp.LOGS
OUT_TXT = LOGS / "pass105b-website-reasoning-test.txt"
OUT_JSON = LOGS / "pass105b-website-reasoning-test.json"
TEST_DIR = bp.TEMP / f"_website_reasoning_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
REAL_DATA = ROOT / "website" / "data"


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
    raise RuntimeError("could not pick a free test port")


def data_hash(base):
    h = hashlib.sha256()
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(base)).encode("utf-8"))
                h.update(p.read_bytes())
    return h.hexdigest()


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs, raw = {}, None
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

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)


class FakeLocal(http.server.BaseHTTPRequestHandler):
    calls = []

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
                {"id": "bubba-4b",
                 "reasoning": {"levels": ["low", "medium", "high", "ultra"], "top": "ultra",
                               "supports_extra": True}},
                {"id": "bubba-4b-coding",
                 "reasoning": {"levels": ["low", "medium"], "top": "medium",
                               "supports_extra": False}},
                {"id": "bubba-9b"},
            ]})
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
        if body.get("tools"):
            msg = {"role": "assistant", "content": "Checked reply."}
        else:
            msg = {"role": "assistant", "content": "Reasoning reply."}
        self._send(200, {"id": "fake-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


class FakeEndpoint(http.server.BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        return

    def _send(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        if self.path.split("?")[0].endswith("/models"):
            self._send(200, {"object": "list", "data": [
                {"id": "remote-rich",
                 "reasoning": {"levels": ["low", "high", "max"], "top": "max", "supports_extra": True}},
                {"id": "remote-plain"},
            ]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if not self.path.split("?")[0].endswith("/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        type(self).calls.append(body)
        self._send(200, {"id": "ep-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "Endpoint reply."},
                                      "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 8, "completion_tokens": 4, "total_tokens": 12}})


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:800]}", flush=True)


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    servers = []
    before_hash = data_hash(REAL_DATA)
    log(f"=== Pass 105b website reasoning test started {res['started']} ===")
    try:
        for stale in (TEST_DIR,):
            if stale.exists():
                shutil.rmtree(stale, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted((bp.CONFIG).glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CONFIG / p.name)

        local_port, ep_port = pick_port(), pick_port()
        srv_local = sg.LocalHTTPServer(("127.0.0.1", local_port), FakeLocal)
        threading.Thread(target=srv_local.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_local)
        srv_ep = sg.LocalHTTPServer(("127.0.0.1", ep_port), FakeEndpoint)
        threading.Thread(target=srv_ep.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_ep)

        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{local_port}"
        svc._resource_probe = lambda: {"gpu_vram_pct": 0, "gpu_util_pct": 0, "ram_pct": 0}
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, fake local {local_port}, fake endpoint {ep_port}")

        # ---------- page markers ----------
        st_h, html = c.req("GET", "/")
        st_a, app_js = c.req("GET", "/app.js")
        chat_at = html.find('<section id="chat"')
        chat_end = html.find("</section>", chat_at)
        chat_html = html[chat_at:chat_end] if chat_at >= 0 else ""
        ck(checks, "page_reasoning_dynamic_markers",
           st_h == 200 and st_a == 200 and all(x in chat_html for x in (
               'id="chat-reasoning"', 'id="chat-token-limit"', 'id="chat-orchestrate"',
               'id="chat-agent-run"', 'id="chat-limit-pause"'))
           and '<option value="bubba">' not in chat_html
           and '<option value="ultra">' not in chat_html
           and all(x in app_js for x in ("/api/reasoning", "refreshReasoning", "fillReasoningSelect",
                                         "reasoning_true_top", "reasoning_extras")),
           {"status": st_h})

        # ---------- local model with metadata: only real levels plus Bubba ----------
        st_l, loc = c.req("GET", "/api/reasoning?model=bubba-4b")
        loc_ids = [x["id"] for x in (loc.get("choices") or [])]
        ck(checks, "local_levels_only_real_plus_bubba",
           st_l == 200 and loc.get("declared") is True and loc.get("top") == "ultra"
           and loc_ids == ["auto", "low", "medium", "high", "ultra", "bubba"]
           and all(x.get("hint") for x in (loc.get("choices") or []))
           and len(loc.get("levels") or []) == 4,
           {"ids": loc_ids, "levels": loc.get("levels")})
        st_c, cod = c.req("GET", "/api/reasoning?model=bubba-4b-coding")
        cod_ids = [x["id"] for x in (cod.get("choices") or [])]
        ck(checks, "limited_local_has_no_invented_levels_and_no_bubba",
           st_c == 200 and cod.get("top") == "medium"
           and cod_ids == ["auto", "low", "medium"]
           and "ultra" not in cod_ids and "high" not in cod_ids and "bubba" not in cod_ids,
           {"ids": cod_ids, "top": cod.get("top")})

        # ---------- chat-completions compatible endpoint: real metadata or plain fallback ----------
        st_ep, ep = c.post("/api/endpoints", {"name": "Rich API", "base_url": f"http://127.0.0.1:{ep_port}/v1",
                                              "key": "", "models": ["remote-rich", "remote-plain"]})
        eid = (ep.get("endpoint") or {}).get("id") or ""
        st_r, rich = c.req("GET", f"/api/reasoning?model=endpoint:{eid}:remote-rich")
        rich_ids = [x["id"] for x in (rich.get("choices") or [])]
        ck(checks, "endpoint_reports_real_levels",
           st_ep == 200 and st_r == 200 and rich.get("declared") is True
           and rich.get("top") == "max"
           and rich_ids == ["auto", "low", "high", "max", "bubba"]
           and "medium" not in rich_ids and "ultra" not in rich_ids,
           {"ids": rich_ids, "top": rich.get("top")})
        st_p, plain = c.req("GET", f"/api/reasoning?model=endpoint:{eid}:remote-plain")
        plain_ids = [x["id"] for x in (plain.get("choices") or [])]
        ck(checks, "endpoint_without_metadata_plain_list",
           st_p == 200 and plain.get("declared") is False and plain.get("bubba") is False
           and plain_ids == ["auto", "low", "medium", "high", "ultra"]
           and "plain list" in (plain.get("note") or ""),
           {"ids": plain_ids, "note": plain.get("note")})

        # ---------- Bubba on local top model: true top level plus extras ----------
        FakeLocal.calls = []
        st_b, rep_b = c.post("/api/chat", {"message": "Think hard.", "model": "bubba-4b",
                                           "reasoning": "bubba", "tool": "none", "token_limit": ""})
        body_b = FakeLocal.calls[-1] if FakeLocal.calls else {}
        ck(checks, "bubba_runs_true_top_with_extras",
           st_b == 200 and rep_b.get("reasoning") == "ultra"
           and rep_b.get("reasoning_true_top") == "ultra"
           and rep_b.get("reasoning_requested") == "bubba"
           and len(rep_b.get("reasoning_extras") or []) >= 5
           and "Model true top reasoning level: ultra" in (rep_b.get("reasoning_note") or "")
           and "Bubba extras ran on top" in (rep_b.get("reasoning_note") or "")
           and (body_b.get("chat_template_kwargs") or {}).get("enable_thinking") is True
           and rep_b.get("max_tokens") == 4096,
           {"reasoning": rep_b.get("reasoning"), "note": rep_b.get("reasoning_note"),
            "extras": rep_b.get("reasoning_extras")})

        # ---------- Bubba on source without extras: falls back to highest real level ----------
        st_b2, rep_b2 = c.post("/api/chat", {"message": "Think hard.", "model": "bubba-4b-coding",
                                             "reasoning": "bubba", "tool": "none", "token_limit": ""})
        ck(checks, "bubba_without_extras_falls_back_and_says_so",
           st_b2 == 200 and rep_b2.get("reasoning") == "medium"
           and rep_b2.get("reasoning_true_top") == "medium"
           and not (rep_b2.get("reasoning_extras") or [])
           and "Bubba extras cannot run on this source" in (rep_b2.get("reasoning_note") or "")
           and "highest real level (medium)" in (rep_b2.get("reasoning_note") or ""),
           {"reasoning": rep_b2.get("reasoning"), "note": rep_b2.get("reasoning_note")})

        # ---------- endpoint with extras: Bubba runs at its true top level 'max' ----------
        st_eb, rep_eb = c.post("/api/chat", {"message": "Endpoint deep.", "model": f"endpoint:{eid}:remote-rich",
                                             "reasoning": "bubba", "tool": "none", "token_limit": ""})
        ck(checks, "endpoint_bubba_uses_true_top_level",
           st_eb == 200 and rep_eb.get("reasoning") == "max"
           and rep_eb.get("reasoning_true_top") == "max"
           and "Model true top reasoning level: max" in (rep_eb.get("reasoning_note") or ""),
           {"reasoning": rep_eb.get("reasoning"), "note": rep_eb.get("reasoning_note")})

        # ---------- refused levels are rejected with a reason ----------
        st_rf, rf = c.post("/api/chat", {"message": "x", "model": "bubba-4b-coding",
                                         "reasoning": "ultra", "tool": "none"})
        err = rf.get("error") or ""
        ck(checks, "refused_level_rejected_with_reason",
           st_rf == 400 and "refused" in err and "bubba-4b-coding" in err
           and "offers: low, medium" in err,
           {"status": st_rf, "error": err})
        st_rf2, rf2 = c.post("/api/chat", {"message": "x", "model": f"endpoint:{eid}:remote-rich",
                                           "reasoning": "medium", "tool": "none"})
        ck(checks, "endpoint_refused_level_rejected",
           st_rf2 == 400 and "refused" in (rf2.get("error") or "")
           and "offers: low, high, max" in (rf2.get("error") or ""),
           {"status": st_rf2, "error": rf2.get("error")})

        # ---------- agent picker uses the agent's model real levels ----------
        st_a1, ag1 = c.post("/api/agents/save", {"id": "code", "model": "bubba-4b-coding",
                                                 "reasoning": "medium"})
        st_a2, ag2 = c.post("/api/agents/save", {"id": "code", "model": "bubba-4b-coding",
                                                 "reasoning": "ultra"})
        ck(checks, "agent_picker_refuses_unreal_level",
           st_a1 == 200 and (ag1.get("agent") or {}).get("reasoning") == "medium"
           and st_a2 == 400 and "does not offer" in (ag2.get("error") or "")
           and "ultra" in (ag2.get("error") or ""),
           {"ok": st_a1, "bad": st_a2, "error": ag2.get("error")})
        st_ag, agents = c.req("GET", "/api/agents")
        ck(checks, "agent_list_reports_models_for_picker",
           st_ag == 200 and "local" in (agents.get("models") or {})
           and (agents.get("agents") or []), {"status": st_ag})

        # ---------- real data untouched check (guard source scan) ----------
        import website_data_check as wdc
        bad_refs = wdc.scan_test_sources(ROOT)
        for p in sorted((ROOT / "scripts").glob("*test*.py")):
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r"rmtree\s*\(([^\n]{0,160})", text):
                seg = m.group(1)
                if "website" in seg and "data" in seg and "TEST_DATA" not in seg and "tmp" not in seg.lower():
                    if p.name not in bad_refs:
                        bad_refs.append(p.name)
        ck(checks, "no_suite_deletes_real_website_data",
           data_hash(REAL_DATA) == before_hash and not bad_refs,
           {"hash_same": data_hash(REAL_DATA) == before_hash, "files": bad_refs})

        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks),
                    "result": "PASS" if passed == len(checks) else "FAIL", "finished": now()})
    except Exception as e:
        res.update({"result": "FAIL", "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()})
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
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    lines.append(f"WEBSITE REASONING RESULT: {res.get('result')}")
    lines.append(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
