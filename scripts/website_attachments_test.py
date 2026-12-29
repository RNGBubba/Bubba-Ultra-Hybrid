#!/usr/bin/env python3
"""Pass 142h attachments test (light; no GPU, no real model).

Starts the real website handler in-process on a free temp port with a temp copy
of config/ and a temp data folder, plus a fake chat-completions compatible
endpoint. Checks:
  - the attachments folder is created under the chosen data folder if missing;
  - text, code, Markdown, JSON, CSV, log and image files save with name, size and kind;
  - binary, unknown and bad image files are refused with a plain reason;
  - a file over 256 KB and a message over 1.5 MB in total are refused with the real limit;
  - attached text becomes marked context in the model prompt (Chat and Coding);
  - images save with the message and the prompt says the model cannot read them yet;
  - history returns attachment names and sizes for the chip row after refresh;
  - the file route serves only inside the data folder, with no path tricks;
  - delete removes an unsent file, and chat delete removes its attachment files.
"""
import base64
import hashlib
import http.client
import http.server
import json
import os
import shutil
import socket
import struct
import sys
import threading
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT, LOGS = bp.ROOT, bp.LOGS
OUT_TXT = LOGS / "pass142h-attachments-test.txt"
OUT_JSON = LOGS / "pass142h-attachments-test.json"
TEST_DIR = bp.TEMP / f"_website_attachments_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
REAL_DATA = ROOT / "website" / "data"
FAKE_MODEL = "qa-142h-model"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(60):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if port > 15000 and not (8080 <= port <= 8099):
            return port
    raise RuntimeError("no free test port")


def data_hash(base):
    h = hashlib.sha256()
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(base)).encode("utf-8"))
                h.update(p.read_bytes())
    return h.hexdigest()


def tiny_png():
    def chunk(tag, raw):
        c = struct.pack(">I", len(raw)) + tag + raw
        return c + struct.pack(">I", zlib.crc32(tag + raw) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class FakeModel(http.server.BaseHTTPRequestHandler):
    lock = threading.Lock()
    prompts = []

    def log_message(self, *args):
        return

    def _json(self, code, obj):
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
        path = self.path.split("?")[0]
        if path == "/health":
            raw = b"OK"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/running":
            self._json(200, {"running": []})
        elif path == "/v1/models":
            self._json(200, {"object": "list", "data": [{"id": FAKE_MODEL}]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path.split("?")[0] != "/v1/chat/completions":
            self._json(404, {"error": "not found"})
            return
        with FakeModel.lock:
            FakeModel.prompts.append(body.get("messages") or [])
        self._json(200, {
            "id": "fake-142h", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "Got the files."},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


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
        hdrs_out = dict(resp.getheaders())
        status = resp.status
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data
        return status, parsed, hdrs_out

    def post(self, path, body=None, timeout=60):
        return self.req("POST", path, body if body is not None else {}, timeout=timeout)[:2]

    def get(self, path, timeout=60):
        return self.req("GET", path, timeout=timeout)[:3]


def main():
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        log(line)

    log(f"=== Pass 142h attachments test started {res['started']} ===")
    servers, svc = [], None
    before_hash = data_hash(REAL_DATA)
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
        model_port = pick_port()
        srv = sg.LocalHTTPServer(("127.0.0.1", model_port), FakeModel)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv)
        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log", request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        srv_h = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        srv_h.daemon_threads = True
        threading.Thread(target=srv_h.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(srv_h)
        c = Client(port)
        log(f"temp site {port}, fake model {model_port}")

        attach_dir = TEST_DATA / "attachments"
        ck("attachments_folder_missing_before_first_upload", not attach_dir.exists())

        # 1. Upload text, code, markdown, json, csv, log
        def up(name, raw, text=None):
            if text is not None:
                raw = text.encode("utf-8")
            return c.post("/api/attachments/upload", {"name": name, "data": base64.b64encode(raw).decode("ascii")})

        st, r = up("notes.txt", None, "hello from notes\nline two\n")
        rec_txt = r.get("attachment") or {}
        ck("text_upload_creates_folder_and_file",
           st == 200 and r.get("ok") is True and attach_dir.is_dir()
           and rec_txt.get("name") == "notes.txt" and rec_txt.get("kind") == "text"
           and rec_txt.get("size") == len("hello from notes\nline two\n".encode("utf-8"))
           and (attach_dir / rec_txt["id"] / "file").is_file()
           and (attach_dir / rec_txt["id"] / "meta.json").is_file(), r)
        st, r = up("main.py", None, "def add(a, b):\n    return a + b\n")
        rec_py = r.get("attachment") or {}
        st2, r2 = up("data.json", None, '{"a": 1}')
        rec_json = r2.get("attachment") or {}
        st3, r3 = up("table.csv", None, "a,b\n1,2\n")
        st4, r4 = up("run.log", None, "started\n")
        st5, r5 = up("README.md", None, "# Title\n")
        ck("code_json_csv_log_markdown_accepted",
           all(x in (200,) for x in (st, st2, st3, st4, st5))
           and rec_py.get("kind") == "text"
           and (r2.get("attachment") or {}).get("kind") == "text"
           and (r3.get("attachment") or {}).get("kind") == "text"
           and (r4.get("attachment") or {}).get("kind") == "text"
           and (r5.get("attachment") or {}).get("kind") == "text")

        # 2. Refusals with plain reasons
        st, r = c.post("/api/attachments/upload",
                       {"name": "bad.txt", "data": base64.b64encode(b"abc\x00def").decode("ascii")})
        err = str(r.get("error") or "")
        ck("binary_text_refused_with_plain_reason",
           st == 400 and "binary file" in err and "Attach text" in err, r)
        st, r = c.post("/api/attachments/upload",
                       {"name": "run.exe", "data": base64.b64encode(b"MZ\x90\x00").decode("ascii")})
        err = str(r.get("error") or "")
        ck("unknown_type_refused_with_plain_reason",
           st == 400 and "not a file type" in err and "Attach text" in err, r)
        st, r = c.post("/api/attachments/upload",
                       {"name": "fake.png", "data": base64.b64encode(b"not a png at all").decode("ascii")})
        err = str(r.get("error") or "")
        ck("bad_image_magic_refused",
           st == 400 and "not a valid PNG image" in err, r)
        big = ("word " * 70000).encode("utf-8")  # about 350 KB
        st, r = c.post("/api/attachments/upload",
                       {"name": "big.txt", "data": base64.b64encode(big).decode("ascii")})
        err = str(r.get("error") or "")
        ck("oversize_text_refused_names_256_kb_limit",
           st == 400 and "too big" in err and "256 KB" in err, r)
        big_img = tiny_png() + b"\x00" * (1024 * 1024 + 10)
        st, r = c.post("/api/attachments/upload",
                       {"name": "big.png", "data": base64.b64encode(big_img).decode("ascii")})
        err = str(r.get("error") or "")
        ck("oversize_image_refused_names_1_mb_limit",
           st == 400 and "too big" in err and "1 MB" in err, r)

        # 3. Image upload and serve
        png = tiny_png()
        st, r = up("pixel.png", png)
        rec_img = r.get("attachment") or {}
        ck("image_upload_saved_as_image",
           st == 200 and rec_img.get("kind") == "image" and rec_img.get("name") == "pixel.png"
           and rec_img.get("size") == len(png), r)

        # 4. Serve route and path tricks
        st, raw, hdrs = c.get("/api/attachments/file?id=" + rec_txt["id"])
        ck("serve_text_returns_bytes_safely",
           st == 200 and raw == "hello from notes\nline two\n".encode("utf-8")
           and "text/plain" in hdrs.get("Content-Type", "")
           and hdrs.get("X-Content-Type-Options") == "nosniff"
           and hdrs.get("Content-Disposition") == "attachment", hdrs)
        st, raw, hdrs = c.get("/api/attachments/file?id=" + rec_img["id"])
        ck("serve_image_returns_png_inline",
           st == 200 and raw == png and hdrs.get("Content-Type") == "image/png"
           and hdrs.get("Content-Disposition") == "inline", hdrs)
        tricks = ["../chat", "../../config/website.json", rec_txt["id"] + "/../x",
                  "att-20260101-000000-zzzzzzzz", "..%2F..%2Fconfig", ""]
        bad_all = True
        for t in tricks:
            st, r, _h = c.get("/api/attachments/file?id=" + t)
            if st not in (400, 404):
                bad_all = False
        ck("serve_refuses_path_tricks_and_missing_ids", bad_all, tricks)
        st, r, _h = c.get("/data/attachments/" + rec_txt["id"] + "/file")
        ck("static_route_never_serves_data_folder", st == 404 or st == 400, {"status": st})

        # 5. Chat send with text and image: marker in prompt, saved metadata, note
        ep = c.post("/api/endpoints", {"name": "QA 142h fake", "base_url": f"http://127.0.0.1:{model_port}/v1",
                                       "models": [FAKE_MODEL], "model_id": FAKE_MODEL,
                                       "tools": "no", "tools_manual": True})[1]
        ev_id = (ep.get("endpoint") or {}).get("id")
        ep_value = f"endpoint:{ev_id}:{FAKE_MODEL}"
        FakeModel.prompts.clear()
        st, r = c.post("/api/chat", {"message": "Please review these files.",
                                     "model": ep_value, "mode": "off", "tool": "none",
                                     "thinking": "off", "reasoning": "auto",
                                     "attachments": [{"id": rec_txt["id"]}, {"id": rec_img["id"]}]})
        prompt = ""
        if FakeModel.prompts:
            for m in reversed(FakeModel.prompts[-1]):
                if m.get("role") == "user":
                    prompt = str(m.get("content") or "")
                    break
        ck("chat_send_ok_with_attachments", st == 200 and r.get("ok") is True, r if st != 200 else None)
        ck("chat_prompt_has_file_name_marker_and_content",
           "[Attached file 1: notes.txt (" in prompt
           and "--- begin notes.txt ---" in prompt
           and "hello from notes" in prompt
           and "--- end notes.txt ---" in prompt, prompt[:600])
        ck("chat_prompt_says_image_saved_not_read",
           "[Attached image 2: pixel.png" in prompt
           and "cannot read images yet" in prompt
           and base64.b64encode(png).decode("ascii")[:20] not in prompt, prompt[:600])
        cid = r.get("chat_id")
        st, h, _h = c.get("/api/chat/history?chat_id=" + str(cid))
        user_msg = next((m for m in (h.get("messages") or []) if m.get("role") == "user"), {})
        atts = user_msg.get("attachments") or []
        ck("chat_history_returns_attachment_names_and_sizes",
           len(atts) == 2 and atts[0].get("name") == "notes.txt"
           and atts[0].get("size") == rec_txt["size"] and atts[0].get("kind") == "text"
           and atts[1].get("name") == "pixel.png" and atts[1].get("kind") == "image", atts)

        # 6. Whole message total cap: 7 files of about 250 KB = about 1.75 MB
        big_ids = []
        chunk_text = ("x" * 250000)
        st_list = []
        for i in range(7):
            s_i, r_i = up(f"part{i}.txt", None, chunk_text)
            st_list.append(s_i)
            big_ids.append((r_i.get("attachment") or {}).get("id"))
        st, r = c.post("/api/chat", {"message": "All parts together.",
                                     "model": ep_value, "mode": "off", "tool": "none",
                                     "thinking": "off", "reasoning": "auto",
                                     "attachments": [{"id": x} for x in big_ids]})
        err = str(r.get("error") or "")
        ck("message_total_cap_refused_with_real_limit",
           all(x == 200 for x in st_list) and st == 400
           and "1.5 MB" in err and "in total" in err, r)

        # 7. Coding chat with an attachment
        parent = (TEST_DIR / "proj").resolve()
        parent.mkdir(parents=True, exist_ok=True)
        proj = c.post("/api/coding/projects/create", {"name": "attach-proj", "parent": str(parent)})[1]
        pid = (proj.get("project") or {}).get("id")
        FakeModel.prompts.clear()
        st, r = c.post("/api/coding/chat", {"project_id": pid, "message": "Use this code file.",
                                            "model": ep_value, "mode": "off", "tool": "none",
                                            "acceptance": "auto", "thinking": "low",
                                            "attachments": [{"id": rec_py["id"]}]})
        cprompt = ""
        if FakeModel.prompts:
            for m in reversed(FakeModel.prompts[-1]):
                if m.get("role") == "user":
                    cprompt = str(m.get("content") or "")
                    break
        ck("coding_send_ok_with_attachment", st == 200 and r.get("ok") is True, r if st != 200 else None)
        ck("coding_prompt_has_file_name_marker_and_content",
           "[Attached file 1: main.py (" in cprompt
           and "--- begin main.py ---" in cprompt
           and "def add(a, b):" in cprompt
           and "--- end main.py ---" in cprompt, cprompt[:600])
        st, ch, _h = c.get("/api/coding/chat/history?id=" + str(pid))
        cumsg = next((m for m in (ch.get("messages") or []) if m.get("role") == "user"), {})
        catts = cumsg.get("attachments") or []
        ck("coding_history_returns_attachment_names_and_sizes",
           len(catts) == 1 and catts[0].get("name") == "main.py"
           and catts[0].get("size") == rec_py["size"], catts)

        # 7b. Regenerate rebuilds attachment context from saved metadata
        reply_id = next((m.get("message_id") for m in (ch.get("messages") or [])
                         if m.get("role") == "assistant"), None)
        FakeModel.prompts.clear()
        st, r = c.post("/api/coding/chat", {"project_id": pid, "chat_id": ch.get("chat_id"),
                                            "message": "ignored",
                                            "regenerate_of": reply_id, "model": ep_value,
                                            "mode": "off", "tool": "none", "acceptance": "auto",
                                            "thinking": "low"})
        rprompt = ""
        if FakeModel.prompts:
            for m in reversed(FakeModel.prompts[-1]):
                if m.get("role") == "user":
                    rprompt = str(m.get("content") or "")
                    break
        ck("regenerate_keeps_attachment_context",
           st == 200 and "--- begin main.py ---" in rprompt and "def add(a, b):" in rprompt,
           {"status": st, "resp": r, "prompt": rprompt[:300], "reply_id": reply_id})

        # 8. Delete unsent attachment removes its folder
        st, r = up("unsent.txt", None, "remove me")
        uid = (r.get("attachment") or {}).get("id")
        st, r = c.post("/api/attachments/delete", {"id": uid})
        ck("delete_unsent_attachment_removes_folder",
           st == 200 and r.get("deleted") is True and not (attach_dir / uid).exists(), r)

        # 9. Delete chat removes its attachment files, with no stray copies
        st, r = up("chatfile.txt", None, "delete with chat")
        fid = (r.get("attachment") or {}).get("id")
        st, r = c.post("/api/chat", {"message": "Keep this file for now.",
                                     "model": ep_value, "mode": "off", "tool": "none",
                                     "thinking": "off", "reasoning": "auto",
                                     "attachments": [{"id": fid}]})
        cid2 = r.get("chat_id")
        st, r = c.post("/api/chat/delete", {"tab": "chat", "chat_id": cid2, "confirm": "DELETE"})
        ck("chat_delete_removes_attachment_files_without_stray_copies",
           st == 200 and (r.get("erased") or {}).get("attachments", 0) >= 1
           and not (attach_dir / fid).exists(), r)
        st, r = c.post("/api/coding/chat", {"project_id": pid, "message": "Keep this coding file.",
                                            "model": ep_value, "mode": "off", "tool": "none",
                                            "acceptance": "auto", "thinking": "low",
                                            "attachments": [{"id": rec_py["id"]}]})
        cid3 = r.get("chat_id")
        st, r = c.post("/api/coding/chat", {"project_id": pid, "message": "Second coding chat.",
                                            "model": ep_value, "mode": "off", "tool": "none",
                                            "acceptance": "auto", "thinking": "low"})
        cid4 = r.get("chat_id")
        # Delete the chat that uses main.py
        st, r = c.post("/api/chat/delete", {"tab": "coding", "project_id": pid,
                                            "chat_id": cid3, "confirm": "DELETE"})
        ck("coding_chat_delete_removes_its_attachment_files",
           st == 200 and (r.get("erased") or {}).get("attachments", 0) >= 1
           and not (attach_dir / rec_py["id"]).exists(), r)

        # 10. Page markers for the feature
        st, html, _h = c.get("/")
        st2, js, _h = c.get("/app.js")
        if isinstance(html, bytes): html = html.decode("utf-8", errors="replace")
        if isinstance(js, bytes): js = js.decode("utf-8", errors="replace")
        ck("page_markers_both_tabs",
           st == 200 and st2 == 200
           and all(x in html for x in ('id="chat-attach"', 'id="chat-file-input"', 'id="chat-attach-chips"',
                                       'id="cw-attach"', 'id="cw-file-input"', 'id="cw-attach-chips"'))
           and "Chat is text-only" not in html
           and "attachAddFiles" in js and "initAttachments" in js
           and "Image files are saved with the message, but the model does not read images yet." in js)

        ck("real_website_data_untouched", data_hash(REAL_DATA) == before_hash)
        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
    except Exception as e:
        import traceback
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        log(res["traceback"])
    finally:
        for s in servers:
            try:
                s.shutdown()
                s.server_close()
            except Exception:
                pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    log(f"website_attachments_test: {res.get('passed', 0)}/{len(checks)} checks, result {res.get('result')}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
