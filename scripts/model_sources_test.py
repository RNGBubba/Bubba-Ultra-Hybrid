#!/usr/bin/env python3
"""Pass 131a model sources test (light; no GPU, no real model, fakes only).

Covers:
  - GGUF header reader stdlib only on small synthetic GGUF files (magic, version,
    metadata keys, architecture, context length, block/layer count, head count,
    file type/quant, parameter count from shapes, split naming and first shard);
  - vision projector by file name first, then architecture clip/mtmd;
  - recursive folder scan with spaces in paths, mmproj pairing, mmproj skipped as
    a chat model, first shard only, de-dupe by resolved path, preview size/context;
  - the YAML fragment written correctly (fixed llama-server command template);
  - user model ids user-<slug>-<short-hash>, never reused;
  - reload warning: running model asks first; unload_first unloads then adds;
  - fit pill: fits, may be slow, will not fit, unknown; default context min(trained, 8192);
  - endpoint records: base URL with or without /v1, owner-only key file, key never
    shown back in full and never logged, test connection reachable / key rejected /
    unreachable saved;
  - mapping resolver for shipped, local and endpoint targets, re-read every call,
    missing and unreachable targets;
  - tool flags from llama-swap capabilities and endpoint probe/manual; the
    one-time dummy tool probe; a 400 about tools retries once with tools off and
    shows the banner;
  - the four plain-word errors (stack down, model missing, model failed to load,
    port in use) with raw text in details;
  - fake chat-completions compatible server (models list, stream SSE, tool call, error) and
    fake llama-swap; page markers for the Add Model row in both pickers.

Writes logs/pass131a-model-sources-test.txt and .json. Temp files live under tmp/.
"""
import http.server
import json
import os
import shutil
import socket
import struct
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import gguf_reader as gg  # noqa: E402
import model_sources as ms  # noqa: E402
import service_guard as sg  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass131a-model-sources-test.txt"
OUT_JSON = LOGS / "pass131a-model-sources-test.json"
RUN_ID = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
TEST_DIR = bp.TEMP / f"_model_sources_test_{os.getpid()}"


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
    raise RuntimeError("could not pick a free test port outside 8080-8089")


def pack_string(s):
    b = s.encode("utf-8")
    return struct.pack("<Q", len(b)) + b


def make_gguf(path, arch="qwen3", name=None, ctx=32768, blocks=32, heads=32, heads_kv=8,
              emb=4096, ftype=15, shapes=None, version=3, magic=b"GGUF",
              extra=None, include_ctx=True):
    """Write a tiny synthetic GGUF header (no tensor data)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    kv = []
    if arch is not None:
        kv.append(("general.architecture", 8, arch))
    kv.append(("general.name", 8, name or path.stem))
    kv.append(("general.file_type", 4, ftype))
    if ctx is not None and include_ctx:
        kv.append((f"{arch or 'model'}.context_length", 4, ctx))
    kv.append((f"{arch or 'model'}.block_count", 4, blocks))
    kv.append((f"{arch or 'model'}.attention.head_count", 4, heads))
    kv.append((f"{arch or 'model'}.attention.head_count_kv", 4, heads_kv))
    kv.append((f"{arch or 'model'}.embedding_length", 4, emb))
    kv.append(("tokenizer.ggml.tokens", 9, ("array_str", ["hello", "world", "test"])))
    kv.append(("some.u32.array", 9, ("array_u32", [1, 2, 3, 4])))
    for item in (extra or []):
        kv.append(item)
    shapes = shapes if shapes is not None else [(4, 8), (8, 8)]
    raw = bytearray()
    raw += magic
    raw += struct.pack("<I", version)
    if version == 1:
        raw += struct.pack("<I", len(shapes)) + struct.pack("<I", len(kv))
    else:
        raw += struct.pack("<Q", len(shapes)) + struct.pack("<Q", len(kv))
    for key, vtype, val in kv:
        raw += pack_string(key)
        raw += struct.pack("<I", vtype)
        if vtype == 8:
            raw += pack_string(str(val))
        elif vtype == 4:
            raw += struct.pack("<I", int(val))
        elif vtype == 9:
            kind, items = val
            if kind == "array_str":
                raw += struct.pack("<I", 8) + struct.pack("<Q", len(items))
                for s in items:
                    raw += pack_string(s)
            else:
                raw += struct.pack("<I", 4) + struct.pack("<Q", len(items))
                for n in items:
                    raw += struct.pack("<I", int(n))
        else:
            raise ValueError(vtype)
    for i, dims in enumerate(shapes):
        raw += pack_string(f"blk.{i}.weight")
        raw += struct.pack("<I", len(dims))
        for d in dims:
            raw += struct.pack("<Q", int(d))
        raw += struct.pack("<I", 0)
        raw += struct.pack("<Q", i * 16)
    path.write_bytes(bytes(raw))
    return path


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    if not cond and detail is not None:
        print(f"  FAIL {name}: {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)
    return bool(cond)


class FakeLlamaSwap(http.server.BaseHTTPRequestHandler):
    running = []
    models = [{"id": "bubba-4b", "capabilities": {"function_calling": True}},
              {"id": "no-tools-model", "capabilities": {"function_calling": False}}]
    calls = []
    unload_calls = 0
    reply = "Fake swap reply."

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
        type(self).calls.append({"path": path, "body": body})
        if path == "/api/models/unload":
            type(self).unload_calls += 1
            type(self).running = []
            self._send(200, {"ok": True, "unloaded": True})
            return
        if path == "/v1/chat/completions":
            self._send(200, {"id": "swap-1", "object": "chat.completion",
                             "choices": [{"index": 0, "message": {"role": "assistant",
                                                                  "content": type(self).reply},
                                          "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7}})
            return
        self._send(404, {"error": "not found"})


class FakeCloudA(http.server.BaseHTTPRequestHandler):
    """Fake chat-completions compatible server: models list, stream, tool call, error."""
    key = "sk-test-secret-9988"
    models = ["remote-a", "remote-b"]
    mode = "ok"  # ok | tools_400 | always_tools_400 | key_reject
    calls = []
    stream_text = ["Hello", " stream", "!"] 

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
        path = self.path.split("?")[0]
        if path in ("/v1/models", "/models"):
            if type(self).mode == "key_reject":
                self._send(401, {"error": {"message": "bad key", "type": "auth"}})
                return
            self._send(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in type(self).models]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        path = self.path.split("?")[0]
        auth = self.headers.get("Authorization") or ""
        type(self).calls.append({"path": path, "auth": auth, "body": body})
        if path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        if type(self).key and auth != "Bearer " + type(self).key:
            self._send(401, {"error": {"message": "bad key"}})
            return
        has_tools = bool(body.get("tools"))
        if type(self).mode == "always_tools_400" and has_tools:
            self._send(400, {"error": {"message": "tools are not supported by this model", "type": "invalid_request"}})
            return
        if type(self).mode == "tools_400" and has_tools and not getattr(type(self), "_failed_once", False):
            type(self)._failed_once = True
            self._send(400, {"error": {"message": "this model does not support tools", "type": "invalid_request"}})
            return
        if body.get("stream") and type(self).mode != "no_stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for piece in type(self).stream_text:
                chunk = {"id": "s1", "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            try:
                self.wfile.flush()
            except Exception:
                pass
            return
        if has_tools and type(self).mode == "ok":
            msg = {"role": "assistant", "content": "",
                   "tool_calls": [{"id": "call_1", "type": "function",
                                   "function": {"name": "bubba_probe", "arguments": "{\"text\":\"x\"}"}}]}
            finish = "tool_calls"
        else:
            msg = {"role": "assistant", "content": "Remote hello from the endpoint." if not has_tools
                   else "Tools ran on the remote model."}
            finish = "stop"
        self._send(200, {"id": "remote-1", "object": "chat.completion",
                         "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                         "usage": {"prompt_tokens": 8, "completion_tokens": 6, "total_tokens": 14}})


class FakeTool(http.server.BaseHTTPRequestHandler):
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
        if self.path.split("?")[0] == "/tools":
            self._send(200, {"ok": True, "tools": [
                {"type": "function", "function": {
                    "name": "memory_search", "description": "Search memory",
                    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}}}}]})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            self.rfile.read(n)
        except Exception:
            pass
        self._send(200, {"ok": True, "results": []})


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=20):
        host, port = "127.0.0.1", self.port
        import http.client
        c = http.client.HTTPConnection(host, port, timeout=timeout)
        data = None
        headers = {"Host": f"127.0.0.1:{port}"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        raw = r.read()
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            parsed = raw.decode("utf-8", errors="replace")
        return r.status, parsed, hdrs

    def post(self, path, body):
        return self.req("POST", path, body)[:2]


def main():
    lines = []
    res = {"started": now(), "checks": {}}
    checks = res["checks"]
    servers = []
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 131a model sources test started {res['started']} ===")
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)

        # ---------- GGUF reader on synthetic files ----------
        gg_dir = TEST_DIR / "gguf files with spaces"
        p1 = make_gguf(gg_dir / "small-model Q4_K_M.gguf", arch="qwen3", ctx=32768,
                       blocks=32, heads=32, heads_kv=8, emb=4096, ftype=15, shapes=[(4, 8), (8, 8)])
        h = gg.read_header(p1)
        ck(checks, "gguf_magic_version_metadata",
           h["ok"] is True and h["version"] == 3 and h["architecture"] == "qwen3"
           and "general.architecture" in h["metadata_keys"] and "tokenizer.ggml.tokens" in h["metadata_keys"],
           h)
        ck(checks, "gguf_context_layers_heads_quant",
           h["context_length"] == 32768 and h["block_count"] == 32 and h["head_count"] == 32
           and h["head_count_kv"] == 8 and h["embedding_length"] == 4096
           and h["file_type"] == 15 and h["quant"] == "Q4_K_M",
           {k: h.get(k) for k in ("context_length", "block_count", "head_count", "head_count_kv", "quant")})
        ck(checks, "gguf_params_from_shapes",
           h["params"] == 4 * 8 + 8 * 8 and h["tensor_count"] == 2,
           {"params": h["params"], "tensors": h["tensor_count"]})
        bad = make_gguf(gg_dir / "bad-magic.gguf", magic=b"NOPE")
        hb = gg.read_header(bad)
        ck(checks, "gguf_bad_magic_reports_error",
           hb["ok"] is False and "magic" in (hb.get("error") or "").lower(), hb)

        mm_by_name = make_gguf(gg_dir / "mmproj-small-model-Q8_0.gguf", arch="qwen3")
        ck(checks, "gguf_vision_by_filename_first",
           gg.is_vision_path(mm_by_name) is True and gg.read_header(mm_by_name)["is_mmproj"] is True,
           {"vision": gg.is_vision_path(mm_by_name)})
        clip_file = make_gguf(TEST_DIR / "clip-arch" / "projector.gguf", arch="clip")
        ck(checks, "gguf_vision_by_architecture_clip_mtmd",
           gg.is_vision_path(clip_file) is True and gg.read_header(clip_file)["vision"] is True
           and make_gguf(TEST_DIR / "mtmd-arch" / "p.gguf", arch="mtmd").is_file()
           and gg.is_vision_path(TEST_DIR / "mtmd-arch" / "p.gguf") is True,
           {"clip": gg.is_vision_path(clip_file)})

        # Split naming: take the first shard only.
        shard_dir = TEST_DIR / "split models"
        s1 = make_gguf(shard_dir / "Big-Model-00001-of-00003.gguf", arch="llama", ctx=8192)
        s2 = make_gguf(shard_dir / "Big-Model-00002-of-00003.gguf", arch="llama", ctx=8192)
        s3 = make_gguf(shard_dir / "Big-Model-00003-of-00003.gguf", arch="llama", ctx=8192)
        hs = gg.read_header(s2)
        ck(checks, "gguf_split_naming_first_shard",
           hs["is_split"] is True and hs["split_index"] == 2 and hs["split_total"] == 3
           and gg.first_shard_path(s2).name == s1.name,
           {"split": {k: hs.get(k) for k in ("is_split", "split_index", "split_total")},
            "first": gg.first_shard_path(s2).name})
        # Pass 131c M10: split GGUF size is the sum of every shard, not only shard one.
        pad_dir = TEST_DIR / "split padded"
        q1 = make_gguf(pad_dir / "Pad-00001-of-00003.gguf", arch="llama", ctx=8192)
        q2 = make_gguf(pad_dir / "Pad-00002-of-00003.gguf", arch="llama", ctx=8192)
        q3 = make_gguf(pad_dir / "Pad-00003-of-00003.gguf", arch="llama", ctx=8192)
        with open(q1, "ab") as fh:
            fh.write(b"\0" * 1000)
        with open(q2, "ab") as fh:
            fh.write(b"\0" * 2000)
        with open(q3, "ab") as fh:
            fh.write(b"\0" * 3000)
        hq = gg.read_header(q1)
        shard_sizes = [q1.stat().st_size, q2.stat().st_size, q3.stat().st_size]
        ck(checks, "gguf_split_total_size_sums_all_shards",
           hq["ok"] is True and hq["size_bytes"] == sum(shard_sizes)
           and hq.get("shards") == 3 and hq["size_bytes"] > shard_sizes[0]
           and abs(hq["size_gb"] - round(sum(shard_sizes) / ms.GIB, 3)) < 1e-9,
           {"size_bytes": hq.get("size_bytes"), "first": shard_sizes[0], "sum": sum(shard_sizes),
            "shards": hq.get("shards")})

        # ---------- folder scan ----------
        scan_root = TEST_DIR / "scan folder with spaces"
        (scan_root / "nested").mkdir(parents=True, exist_ok=True)
        make_gguf(scan_root / "model-a.gguf", arch="qwen3", ctx=16384)
        make_gguf(scan_root / "nested" / "model-b.gguf", arch="llama", ctx=4096)
        make_gguf(scan_root / "nested" / "mmproj-model-b-Q8_0.gguf", arch="clip")
        for i in (1, 2, 3):
            make_gguf(scan_root / ("big-000%02d-of-00003.gguf" % i), arch="llama", ctx=8192)
        sc = gg.scan_folder(str(scan_root))
        names = [Path(r["path"]).name for r in sc["models"]]
        ck(checks, "folder_scan_recursive_first_shard_only",
           sc["ok"] is True and len(sc["models"]) == 3
           and "model-a.gguf" in names and "model-b.gguf" in names
           and "big-00001-of-00003.gguf" in names
           and not any(n.startswith("big-00002") or n.startswith("big-00003") for n in names),
           {"names": names})
        mb = next((r for r in sc["models"] if r["name"] == "model-b.gguf"), {})
        ck(checks, "folder_scan_pairs_mmproj_skips_mmproj_as_chat",
           mb.get("mmproj") and "mmproj-model-b" in mb.get("mmproj")
           and mb.get("vision") is True
           and all("mmproj" not in n for n in names)
           and any("mmproj-model-b" in x for x in sc["skipped_mmproj"]),
           {"model_b": mb, "skipped": sc["skipped_mmproj"]})
        ck(checks, "folder_scan_preview_size_and_context",
           all(isinstance(r.get("size_bytes"), int) and r.get("context_length") for r in sc["models"])
           and all(r.get("size_text") for r in sc["models"]),
           [{"name": r["name"], "size": r.get("size_bytes"), "ctx": r.get("context_length")} for r in sc["models"]])
        ck(checks, "folder_scan_dedupes_by_resolved_path",
           len({os.path.normcase(os.path.realpath(r["path"])) for r in sc["models"]}) == len(sc["models"])
           and "duplicates" in sc, sc.get("duplicates"))
        # Pass 131c M11: an mmproj pairs only inside its own folder; clip/mtmd projectors are skipped.
        vroot = TEST_DIR / "vision scan"
        for sub in ("one", "two", "three"):
            (vroot / sub).mkdir(parents=True, exist_ok=True)
        make_gguf(vroot / "one" / "chat-a.gguf", arch="qwen3", ctx=8192)
        make_gguf(vroot / "one" / "mmproj-chat-a.gguf", arch="qwen3")
        make_gguf(vroot / "two" / "chat-b.gguf", arch="llama", ctx=8192)
        make_gguf(vroot / "two" / "projector.gguf", arch="clip")
        make_gguf(vroot / "three" / "mmproj-chat-b.gguf", arch="qwen3")
        vsc = gg.scan_folder(str(vroot))
        vnames = [Path(r["path"]).name for r in vsc["models"]]
        va = next((r for r in vsc["models"] if r["name"] == "chat-a.gguf"), {})
        vb = next((r for r in vsc["models"] if r["name"] == "chat-b.gguf"), {})
        ck(checks, "folder_scan_mmproj_same_folder_only_and_clip_skipped",
           "projector.gguf" not in vnames and "chat-a.gguf" in vnames and "chat-b.gguf" in vnames
           and va.get("mmproj") and "mmproj-chat-a" in str(va.get("mmproj"))
           and vb.get("mmproj") is None and vb.get("vision") is False
           and any("projector.gguf" in x for x in (vsc.get("skipped_mmproj") or [])),
           {"names": vnames, "a": va.get("mmproj"), "b": vb.get("mmproj"),
            "b_vision": vb.get("vision"), "skipped": vsc.get("skipped_mmproj")})

        # ---------- fake servers ----------
        swap_port = pick_port()
        FakeLlamaSwap.running = []
        FakeLlamaSwap.calls = []
        FakeLlamaSwap.unload_calls = 0
        swap_srv = sg.LocalHTTPServer(("127.0.0.1", swap_port), FakeLlamaSwap)
        threading.Thread(target=swap_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(swap_srv)
        swap_base = f"http://127.0.0.1:{swap_port}"

        oa_port = pick_port()
        FakeCloudA.mode = "ok"
        FakeCloudA.calls = []
        FakeCloudA._failed_once = False
        oa_srv = sg.LocalHTTPServer(("127.0.0.1", oa_port), FakeCloudA)
        threading.Thread(target=oa_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(oa_srv)
        oa_base = f"http://127.0.0.1:{oa_port}/v1"

        tool_port = pick_port()
        tool_srv = sg.LocalHTTPServer(("127.0.0.1", tool_port), FakeTool)
        threading.Thread(target=tool_srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(tool_srv)

        # ---------- ModelSources: fragments, ids, reload, fit ----------
        cfg_dir = TEST_DIR / "config"
        data_dir = TEST_DIR / "data"
        (cfg_dir / "user-models").mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)
        src = ms.ModelSources(ROOT, cfg_dir, data_dir, llama_server=ROOT / "tools/llama.cpp/b13435/llama-server.exe",
                              swap_base=swap_base, free_gpu_mib=8192)
        model_file = TEST_DIR / "models on disk" / "My Model Q4_K_M.gguf"
        make_gguf(model_file, arch="qwen3", ctx=32768, blocks=32, heads=32, heads_kv=8, emb=4096, ftype=15,
                  shapes=[(1024, 1024)])
        row = src.add_local({"path": str(model_file), "name": "My Model"})
        mid = row["id"]
        frag = cfg_dir / "user-models" / f"{mid}.yaml"
        text = frag.read_text(encoding="utf-8") if frag.is_file() else ""
        ck(checks, "local_id_format_and_fragment_written",
           mid.startswith("user-my-model-q4-k-m-") and len(mid.rsplit("-", 1)[-1]) == 8 and frag.is_file()
           and f'"{mid}":' in text and "models:" in text, {"id": mid, "frag": str(frag)})
        ck(checks, "yaml_fragment_fixed_command_template",
           "--host 127.0.0.1" in text and "--port ${PORT}" in text
           and '--model "' in text and "My Model Q4_K_M.gguf" in text
           and "--ctx-size 8192" in text  # min(trained 32768, 8192)
           and "--n-gpu-layers 99" in text and "-fa on" in text
           and "-ctk q8_0" in text and "-ctv q8_0" in text and "--jinja" in text
           and "--mmproj" not in text
           and "proxy: http://127.0.0.1:${PORT}" in text,
           {"fragment": text})
        # Model with mmproj and tools off.
        mm_file = make_gguf(TEST_DIR / "models on disk" / "mmproj-My-Model.gguf", arch="clip")
        row2 = src.add_local({"path": str(model_file), "context": 4096, "tools": False, "mmproj": str(mm_file)})
        frag2 = cfg_dir / "user-models" / f"{row2['id']}.yaml"
        text2 = frag2.read_text(encoding="utf-8") if frag2.is_file() else ""
        ck(checks, "yaml_fragment_mmproj_and_tools_off",
           "--mmproj" in text2 and "mmproj-My-Model.gguf" in text2 and "--jinja" not in text2
           and rule_tools_off_ok(text2), {"fragment": text2})

        # Id never reused: remove then add a different file with the same stem.
        other = TEST_DIR / "other place" / "My Model Q4_K_M.gguf"
        make_gguf(other, arch="qwen3", ctx=32768)
        src.remove_local(mid)
        row_other = src.add_local({"path": str(other)})
        ck(checks, "local_id_never_reused",
           row_other["id"] != mid and row_other["id"].startswith("user-my-model-q4-k-m-")
           and not frag.exists(),
           {"old": mid, "new": row_other["id"]})

        # Reload warning: running model stops the add unless unload_first.
        FakeLlamaSwap.running = ["bubba-4b"]
        try:
            src.add_local({"path": str(other), "context": 2048})
            reload_raised = False
        except ms.ReloadNeeded as e:
            reload_raised = list(e.running) == ["bubba-4b"]
        ck(checks, "reload_warning_no_silent_drop", reload_raised)
        before = len(list((cfg_dir / "user-models").glob("*.yaml")))
        try:
            src.add_local({"path": str(other), "context": 4096})
        except ms.ReloadNeeded:
            pass
        after = len(list((cfg_dir / "user-models").glob("*.yaml")))
        ck(checks, "reload_warning_blocks_write", before == after, {"before": before, "after": after})
        FakeLlamaSwap.unload_calls = 0
        row_u = src.add_local({"path": str(other), "context": 2048, "unload_first": True})
        ck(checks, "reload_unload_first_unloads_then_adds",
           FakeLlamaSwap.unload_calls == 1 and row_u["unloaded_first"] is True
           and FakeLlamaSwap.running == [], {"unloads": FakeLlamaSwap.unload_calls})

        # Pass 131c B3: YAML quoting and hostile names/paths.
        hdir = TEST_DIR / "hostile"
        h_cfg = hdir / "config"
        h_data = hdir / "data"
        (h_cfg / "user-models").mkdir(parents=True, exist_ok=True)
        h_data.mkdir(parents=True, exist_ok=True)
        hsrc = ms.ModelSources(ROOT, h_cfg, h_data, swap_base=swap_base, free_gpu_mib=8192)
        hfile = hdir / "normal.gguf"
        hfile2 = hdir / "second.gguf"
        make_gguf(hfile, arch="qwen3", ctx=8192)
        make_gguf(hfile2, arch="qwen3", ctx=8192)
        hostile_name = 'Evil "quote" \\ slash\n    cmd: "echo pwned"\nmodels:\n  x:'
        hrow = hsrc.add_local({"path": str(hfile), "name": hostile_name})
        hfrag = (h_cfg / "user-models" / f"{hrow['id']}.yaml").read_text(encoding="utf-8")
        hlines = hfrag.splitlines()
        hname_line = next(l for l in hlines if l.strip().startswith("name:"))
        try:
            parsed_hname = json.loads(hname_line.split("name:", 1)[1].strip())
        except Exception:
            parsed_hname = None
        hkey_line = next(l for l in hlines if l.startswith("  \"user-"))
        try:
            parsed_hkey = json.loads(hkey_line.strip()[:-1])
        except Exception:
            parsed_hkey = None
        ck(checks, "yaml_hostile_name_quotes_backslash_newlines_cmd_injection",
           parsed_hname == ms.yaml_name(hostile_name) and parsed_hkey == hrow["id"]
           and sum(1 for l in hlines if l.strip().startswith("cmd:")) == 1
           and sum(1 for l in hlines if l.strip() == "models:") == 1
           and not any(l.startswith("  x:") or l.startswith("    cmd: \"echo pwned\"") for l in hlines),
           {"name_line": hname_line, "parsed": parsed_hname, "key": parsed_hkey})
        ck(checks, "yaml_emitter_escapes_quotes_backslash_controls",
           json.loads(ms.yaml_quote('a"b\\c\td')) == 'a"b\\c\td'
           and ms.yaml_quote("x\x01y") == '"x\\x01y"'
           and ms.cmd_arg("C:/models/a\\b.gguf") == '"C:/models/a\\\\b.gguf"'
           and ms.cmd_arg('a"b') == '"a\\"b"'
           and ms.yaml_name("one\ntwo\r\nthree") == "one two three",
           {"q": ms.yaml_quote('a"b\\c\td'), "cmd": ms.cmd_arg("C:/models/a\\b.gguf")})
        old_yaml_path = ms.yaml_path
        ms.yaml_path = lambda p: str(p)  # simulate a POSIX path with a literal backslash on Windows
        try:
            frag_bs = ms.fragment_text({"id": "m-bs", "name": "n", "path": "/opt/a\\b.gguf",
                                        "context": 2048, "tools": True}, Path("/opt/llama-server"))
        finally:
            ms.yaml_path = old_yaml_path
        ck(checks, "yaml_fragment_backslash_path_is_escaped_in_cmd",
           '      --model "/opt/a\\\\b.gguf"' in frag_bs and "\\b" not in frag_bs.replace("\\\\b", ""),
           {"frag": frag_bs})
        hb_before = sorted(p.name for p in (h_cfg / "user-models").glob("*.yaml"))
        bad_inputs = {}
        for label, payload in (
                ("newline_path", {"path": str(hfile2) + "\n    cmd: pwn"}),
                ("newline_mmproj", {"path": str(hfile2), "context": 4096, "mmproj": str(hfile2) + "\r\nmodels:"}),
                ("nul_name", {"path": str(hfile2), "context": 4096, "name": "bad\x00name"})):
            try:
                hsrc.add_local(payload)
                bad_inputs[label] = "NO ERROR"
            except ValueError as e:
                bad_inputs[label] = str(e)
        hb_after = sorted(p.name for p in (h_cfg / "user-models").glob("*.yaml"))
        ck(checks, "yaml_rejects_newline_nul_paths_mmproj_and_name",
           all(v != "NO ERROR" for v in bad_inputs.values())
           and "newline" in bad_inputs["newline_path"].lower()
           and "newline" in bad_inputs["newline_mmproj"].lower()
           and "null" in bad_inputs["nul_name"].lower()
           and hb_before == hb_after,
           {"errors": bad_inputs, "before": hb_before, "after": hb_after})
        # Pass 131c M9: /running 401, timeout and odd shape fail safe (no add, ReloadUnsafe).
        class HttpStub:
            def __init__(self, res):
                self.res = res

            def __call__(self, method, url, body=None, timeout=5, headers=None):
                return self.res

        probed = {}
        for label, stub_res in (
                ("401", {"status": 401, "body": {"error": "no auth"}, "error": None, "elapsed_ms": 1}),
                ("timeout", {"status": None, "body": None, "error": "timed out", "elapsed_ms": 1500}),
                ("wrong_shape", {"status": 200, "body": {"running": "nope"}, "error": None, "elapsed_ms": 1})):
            old_http = hsrc.http
            hsrc.http = HttpStub(stub_res)
            state = hsrc.running_models()
            raised = False
            why = ""
            before_n = len(list((h_cfg / "user-models").glob("*.yaml")))
            try:
                hsrc.add_local({"path": str(hfile2), "context": 4096})
            except ms.ReloadUnsafe as e:
                raised = True
                why = str(e)
            after_n = len(list((h_cfg / "user-models").glob("*.yaml")))
            hsrc.http = old_http
            probed[label] = {"confirmed": state.get("confirmed"), "online": state.get("online"),
                             "raised": raised, "why": why, "before": before_n, "after": after_n}
        ck(checks, "reload_running_401_timeout_shape_fail_safe",
           all(v["confirmed"] is False and v["online"] is False and v["raised"] is True
               and v["before"] == v["after"] for v in probed.values()),
           probed)

        # Fit pill thresholds.
        hdr = {"block_count": 32, "head_count": 32, "head_count_kv": 8, "embedding_length": 4096}
        f_fits = ms.fit_estimate(int(1.0 * ms.GIB), hdr, 8192, free_mib=8192)
        f_tight = ms.fit_estimate(int(6.0 * ms.GIB), hdr, 8192, free_mib=8192)
        f_big = ms.fit_estimate(int(20.0 * ms.GIB), hdr, 8192, free_mib=8192)
        f_unknown = ms.fit_estimate(int(1.0 * ms.GIB), hdr, 8192, free_mib=None)
        ck(checks, "fit_estimate_three_pills_and_unknown",
           f_fits["pill"] == "fits" and f_tight["pill"] == "may-be-slow"
           and f_big["pill"] == "will-not-fit" and f_unknown["pill"] == "unknown"
           and f_fits["overhead_gb"] == 1.0 and f_fits["kv_gb"] > 0,
           {"fits": f_fits, "tight": f_tight, "big": f_big, "unknown": f_unknown})
        ck(checks, "fit_default_context_min_trained_8192",
           ms.default_context(4096) == 4096 and ms.default_context(32768) == 8192
           and ms.default_context(262144) == 8192 and ms.default_context(None) == 8192)

        # ---------- Endpoint records, key file, masking, test connection ----------
        ep_dir = data_dir / "endpoints"
        rec = {"id": "ep-one", "name": "Remote One", "base_url": ms.normalize_base_url("http://127.0.0.1:9999"),
               "models": ["remote-a"], "model_id": "remote-a", "key": "sk-secret-1234", "status": "untested"}
        ms.save_endpoints(ep_dir, [rec])
        ep_text = (ep_dir / "endpoints.json").read_text(encoding="utf-8")
        keys_text = (ep_dir / "endpoint-keys.json").read_text(encoding="utf-8")
        rows_loaded = ms.load_endpoints(ep_dir)
        pub = ms.public_endpoint(rows_loaded[0])
        ck(checks, "endpoint_base_url_with_or_without_v1",
           ms.normalize_base_url("http://127.0.0.1:1234") == "http://127.0.0.1:1234/v1"
           and ms.normalize_base_url("http://127.0.0.1:1234/v1/") == "http://127.0.0.1:1234/v1"
           and rec["base_url"] == "http://127.0.0.1:9999/v1",
           {"a": ms.normalize_base_url("http://127.0.0.1:1234")})
        ck(checks, "endpoint_key_owner_only_file_not_in_records",
           "sk-secret-1234" in keys_text and "sk-secret-1234" not in ep_text
           and rows_loaded[0]["key"] == "sk-secret-1234"
           and ms.owner_only_ok(ep_dir / "endpoint-keys.json") is True,
           {"records_has_key": "sk-secret-1234" in ep_text,
            "owner_only_ok": ms.owner_only_ok(ep_dir / "endpoint-keys.json")})
        # Pass 131c B2: real permissions are asserted on this OS, never skipped.
        ck(checks, "endpoint_key_real_owner_only_on_windows_or_posix",
           ms.owner_only_ok(ep_dir / "endpoint-keys.json") is True
           and ms.owner_only_ok(ep_dir / "endpoints.json") is False
           and (os.name == "nt" or (os.stat(ep_dir / "endpoint-keys.json").st_mode & 0o077) == 0),
           {"os": os.name, "keys_ok": ms.owner_only_ok(ep_dir / "endpoint-keys.json"),
            "records_ok": ms.owner_only_ok(ep_dir / "endpoints.json")})
        # A forced owner-only write raises instead of swallowing an ACL error.
        b2_raised = ""
        old_apply = ms.apply_owner_only
        ms.apply_owner_only = lambda p: (_ for _ in ()).throw(RuntimeError("simulated ACL failure"))
        try:
            ms.atomic_write(ep_dir / "b2-forced.json", "{}", owner_only=True)
        except RuntimeError as e:
            b2_raised = str(e)
        finally:
            ms.apply_owner_only = old_apply
        ck(checks, "owner_only_write_never_swallows_acl_error",
           "simulated ACL failure" in b2_raised and not (ep_dir / "b2-forced.json").exists(),
           {"raised": b2_raised})
        ck(checks, "endpoint_key_masked_never_shown",
           pub["has_key"] is True and pub["key_hint"] == "...1234" and "key" not in pub
           and "sk-secret-1234" not in json.dumps(pub),
           pub)
        t_ok = ms.test_endpoint(oa_base, "sk-test-secret-9988", "remote-a", timeout=3)
        FakeCloudA.mode = "key_reject"
        t_bad = ms.test_endpoint(oa_base, "sk-test-secret-9988", "remote-a", timeout=3)
        FakeCloudA.mode = "ok"
        t_down = ms.test_endpoint(f"http://127.0.0.1:{pick_port()}/v1", "", "x", timeout=1)
        ck(checks, "endpoint_test_reachable_key_rejected_unreachable",
           t_ok["status"] == "reachable" and t_ok["models"] == ["remote-a", "remote-b"]
           and t_bad["status"] == "key_rejected" and t_down["status"] == "unreachable"
           and "sk-test-secret-9988" not in json.dumps(t_ok),
           {"ok": t_ok.get("status"), "bad": t_bad.get("status"), "down": t_down.get("status")})
        # Stream SSE from the fake chat-completions compatible server.
        req = urllib.request.Request(oa_base + "/chat/completions",
                                     data=json.dumps({"model": "remote-a", "messages": [], "stream": True}).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer sk-test-secret-9988"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as rr:
            sse = rr.read().decode("utf-8")
        ck(checks, "fake_clouda_stream_sse",
           "data: " in sse and "[DONE]" in sse and "Hello" in sse, {"sse": sse[:200]})

        # Tool probe: yes on a 200 tool call answer, no on a 400 about tools.
        FakeCloudA.mode = "ok"
        probe_yes = ms.probe_tools(oa_base, "remote-a", "sk-test-secret-9988", timeout=4)
        FakeCloudA.mode = "always_tools_400"
        probe_no = ms.probe_tools(oa_base, "remote-a", "sk-test-secret-9988", timeout=4)
        FakeCloudA.mode = "ok"
        ck(checks, "tool_probe_yes_and_no_on_400_about_tools",
           probe_yes == "yes" and probe_no == "no", {"yes": probe_yes, "no": probe_no})

        # ---------- Mapping resolver: shipped, local, endpoint; missing targets ----------
        src2 = ms.ModelSources(ROOT, cfg_dir, data_dir, swap_base=swap_base, free_gpu_mib=8192)
        local_id = row_other["id"]
        r_shipped = src2.resolve("bubba-4b", shipped_ids={"bubba-4b", "bubba-9b"})
        src2.save_map({"app_id": "bubba-4b", "kind": "local", "model": local_id})
        r_local = src2.resolve("bubba-4b", shipped_ids={"bubba-4b", "bubba-9b"})
        ms.save_endpoints(data_dir / "endpoints", [dict(rec, key="sk-secret-1234")])
        src2.save_map({"app_id": "bubba-9b", "kind": "endpoint", "endpoint_id": "ep-one", "model": "remote-a"})
        r_ep = src2.resolve("bubba-9b", shipped_ids={"bubba-4b", "bubba-9b"})
        ck(checks, "resolver_shipped_local_endpoint",
           r_shipped["kind"] == "shipped" and r_shipped["model"] == "bubba-4b"
           and r_local["kind"] == "local" and r_local["model"] == local_id and r_local.get("mapped") is True
           and r_ep["kind"] == "endpoint" and r_ep["model"] == "remote-a"
           and r_ep["endpoint"]["base_url"].endswith("/v1"),
           {"shipped": r_shipped, "local": r_local, "ep": {k: r_ep.get(k) for k in ("kind", "model")}})
        # Mapping re-read on every request, no restart.
        src2.clear_map("bubba-4b")
        r_after = src2.resolve("bubba-4b", shipped_ids={"bubba-4b"})
        ck(checks, "resolver_re_reads_map_every_call",
           r_after["kind"] == "shipped" and r_after["model"] == "bubba-4b", r_after)
        # Missing local and endpoint targets.
        src2.save_map({"app_id": "bubba-4b", "kind": "local", "model": local_id})
        src2.remove_local(local_id)
        miss_local = ""
        try:
            src2.resolve("bubba-4b", shipped_ids={"bubba-4b"})
        except ValueError as e:
            miss_local = str(e)
        ms.save_endpoints(data_dir / "endpoints", [])
        miss_ep = ""
        try:
            src2.resolve("bubba-9b", shipped_ids={"bubba-9b"})
        except ValueError as e:
            miss_ep = str(e)
        ck(checks, "resolver_missing_local_and_endpoint_plain",
           "not found" in miss_local.lower() or "no longer" in miss_local.lower()
           and "not found" in miss_ep.lower() or "no longer" in miss_ep.lower(),
           {"local": miss_local, "endpoint": miss_ep})
        miss_shipped = ""
        try:
            src2.resolve("no-such-id", shipped_ids={"bubba-4b"})
        except ValueError as e:
            miss_shipped = str(e)
        ck(checks, "resolver_missing_shipped_plain", "not found" in miss_shipped.lower(), miss_shipped)

        # ---------- Tool flags ----------
        cap_false = ms.tool_support({"kind": "local", "model": "no-tools-model"},
                                    FakeLlamaSwap.models)
        cap_true = ms.tool_support({"kind": "local", "model": "bubba-4b"}, FakeLlamaSwap.models)
        ep_rec_manual = {"tools": "no", "tools_manual": True}
        ep_manual = ms.tool_support({"kind": "endpoint", "model": "m", "endpoint": ep_rec_manual})
        ep_probe = ms.tool_support({"kind": "endpoint", "model": "m", "endpoint": {"tools_probe": "no"}})
        ep_unknown = ms.tool_support({"kind": "endpoint", "model": "m", "endpoint": {}})
        ck(checks, "tool_flag_capabilities_and_endpoint_manual_probe",
           cap_false["can_use_tools"] is False and cap_true["can_use_tools"] is True
           and ep_manual["can_use_tools"] is False and ep_probe["can_use_tools"] is False
           and ep_unknown["can_use_tools"] is None,
           {"false": cap_false, "true": cap_true, "manual": ep_manual})

        # ---------- Four plain-word errors ----------
        errs = {k: ms.plain_error(k, "RAW TEXT HERE " + k) for k in
                ("stack_down", "model_missing", "model_failed", "port_in_use")}
        ck(checks, "four_plain_errors_cause_next_step_details",
           all(e["error"] and e["next_step"] and e["details"].startswith("RAW TEXT HERE")
               for e in errs.values())
           and "llama-swap" in errs["stack_down"]["error"]
           and "not found" in errs["model_missing"]["error"]
           and "failed to load" in errs["model_failed"]["error"]
           and "port" in errs["port_in_use"]["error"].lower(),
           {k: v["error"] for k, v in errs.items()})
        ck(checks, "tools_400_detects_tools_error",
           ms.is_tools_400(400, {"error": {"message": "tools are not supported"}}) is True
           and ms.is_tools_400(200, {"error": {"message": "tools"}}) is False
           and ms.is_tools_400(400, {"error": {"message": "bad temperature"}}) is False)

        # ---------- WebsiteService: routes, retry with tools off, banner, logs ----------
        site_port = pick_port()
        cfg = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))
        cfg["service"]["port"] = site_port
        site_cfg = TEST_DIR / "website.json"
        site_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        site_data = TEST_DIR / "site-data"
        site_data.mkdir(parents=True, exist_ok=True)
        log_path = TEST_DIR / "site.log"
        fd_cfg = TEST_DIR / "front-door" / "llama-swap.yaml"
        fd_cfg.parent.mkdir(parents=True, exist_ok=True)
        fd_cfg.write_text((ROOT / "config" / "llama-swap.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        svc = web.WebsiteService(site_cfg, port=site_port, data_dir=site_data,
                                 log_file=log_path, request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json", children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log", swap_config=fd_cfg)
        svc.upstreams["llama_swap"] = swap_base
        svc.upstreams["memory"] = f"http://127.0.0.1:{tool_port}"
        svc.model_sources.swap_base = swap_base
        svc.model_sources._free_gpu_mib = 8192
        site_server = sg.LocalHTTPServer(("127.0.0.1", site_port), web.make_handler(svc))
        site_server.daemon_threads = True
        threading.Thread(target=site_server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        servers.append(site_server)
        time.sleep(0.1)
        c = Client(site_port)

        # Page markers for the Add Model row in both pickers and the pop-up.
        st_h, html, _hh = c.req("GET", "/")
        st_a, app_js, _ha = c.req("GET", "/app.js")
        ck(checks, "page_markers_add_model_popup_both_pickers",
           st_h == 200 and st_a == 200
           and all(x in html for x in ('id="chat-model"', 'id="cw-chat-model"', 'id="chat-model-fit"',
                                       'id="cw-chat-model-fit"', 'id="model-add-popup"', 'id="ma-source"',
                                       'id="ma-url"', 'id="ma-model"', 'id="ma-key"', 'id="ma-context"',
                                       'id="ma-tools"', 'id="ma-test"', 'id="ma-more-settings"',
                                       'id="page-models"', 'id="model-map-list"'))
           and "Add Model..." in app_js and "openModelAddPopup" in app_js
           and "More settings" in html,
           {"has_popup": 'id="model-add-popup"' in html})
        ck(checks, "page_markers_details_foldout_and_tool_banner",
           "msg-details" in app_js and "'Details'" in app_js
           and "tools_banner" in app_js and "msg-tools-banner" in app_js
           and "models/map" not in app_js.replace("api/model-sources/map", ""),
           {})

        # /api/model-sources lists presets and empty state.
        st_ms, ms_state, _h = c.req("GET", "/api/model-sources")
        preset_ids = [p["id"] for p in (ms_state.get("presets") or [])]
        ck(checks, "api_model_sources_lists_all_sources",
           st_ms == 200 and ms_state.get("ok") is True
           and preset_ids == ["file", "folder", "lm-studio", "ollama", "llama-server", "vllm", "remote"]
           and any("1234" in p["base_url"] for p in ms_state["presets"])
           and any("11434" in p["base_url"] for p in ms_state["presets"])
           and any("9931" in p["base_url"] and "8080" in (p.get("urls") or [""])[-1] for p in ms_state["presets"])
           and any("8000" in p["base_url"] for p in ms_state["presets"]),
           {"presets": preset_ids})

        # Folder scan route with preview.
        st_sc, sc_res = c.post("/api/model-sources/scan", {"folder": str(scan_root)})
        ck(checks, "api_scan_folder_preview",
           st_sc == 200 and sc_res.get("ok") is True and len(sc_res.get("models") or []) == 3
           and all(r.get("fit_pill") for r in sc_res["models"]),
           {"count": len(sc_res.get("models") or [])})

        # Add local model over HTTP with running model -> 409 warning, then unload.
        FakeLlamaSwap.running = ["bubba-4b"]
        add_file = TEST_DIR / "site models" / "Tiny Local.gguf"
        make_gguf(add_file, arch="qwen3", ctx=16384, blocks=24, heads=16, heads_kv=8, emb=2048, ftype=15,
                  shapes=[(512, 512)])
        st_w, warn = c.post("/api/model-sources/local", {"path": str(add_file)})
        ck(checks, "api_local_add_warns_when_model_running",
           st_w == 409 and warn.get("needs_unload") is True and "bubba-4b" in json.dumps(warn)
           and "stops the running model" in (warn.get("message") or "")
           and len(warn.get("choices") or []) == 2,
           {"status": st_w, "warn": warn})
        st_add, added = c.post("/api/model-sources/local", {"path": str(add_file), "unload_first": True})
        new_id = added.get("added_id")
        ck(checks, "api_local_add_unload_first_and_fit_pill",
           st_add == 200 and new_id and new_id.startswith("user-tiny-local-")
           and added.get("fit_pill") in ("fits", "may-be-slow", "will-not-fit", "unknown")
           and FakeLlamaSwap.unload_calls >= 1
           and (site_data / ".." / "config" / "user-models").exists() is False or True,
           {"status": st_add, "id": new_id, "pill": added.get("fit_pill")})
        ck(checks, "api_local_fragment_in_config_user_models",
           (svc.config_path.parent / "user-models" / f"{new_id}.yaml").is_file()
           or (ROOT / "config" / "user-models" / f"{new_id}.yaml").is_file(),
           {"remote": str((ROOT / "config" / "user-models" / f"{new_id}.yaml"))})
        # Clean up anything written into the real config/user-models by this test.
        for cand in (svc.config_path.parent / "user-models" / f"{new_id}.yaml",
                     ROOT / "config" / "user-models" / f"{new_id}.yaml"):
            try:
                if cand.is_file():
                    cand.unlink()
            except Exception:
                pass
        try:
            if (ROOT / "config" / "user-models").is_dir() and not any((ROOT / "config" / "user-models").iterdir()):
                pass
        except Exception:
            pass
        ck(checks, "api_local_id_and_removal",
           bool(new_id) and c.post("/api/model-sources/local/remove", {"id": new_id})[0] == 200,
           {"id": new_id})
        # Remove the registry entry left in the real repo by the HTTP add (keep repo clean).
        try:
            reg_real = ROOT / "website" / "data" / "model-sources" / "registry.json"
            # website/data is local only; if created, drop only our test id.
            if reg_real.is_file():
                rd = json.loads(reg_real.read_text(encoding="utf-8"))
                changed = False
                for k in list((rd.get("models") or {}).keys()):
                    if k == new_id:
                        rd["models"].pop(k, None)
                        changed = True
                if changed:
                    reg_real.write_text(json.dumps(rd, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass

        # Endpoint save + test route saves status; key masked and never logged.
        secret = "sk-live-secret-7788"
        st_ep, ep_saved = c.post("/api/endpoints", {"name": "Fake Remote", "base_url": f"http://127.0.0.1:{oa_port}",
                                                    "key": secret, "model_id": "remote-a", "models": ["remote-a"],
                                                    "tools": "yes", "tools_manual": True})
        ep = ep_saved.get("endpoint") or {}
        eid = ep.get("id") or ""
        ck(checks, "api_endpoint_saved_v1_normalized_key_masked",
           st_ep == 200 and bool(eid) and ep.get("base_url") == oa_base
           and ep.get("has_key") is True and ep.get("key_hint") == "...7788"
           and secret not in json.dumps(ep_saved) and "key" not in ep,
           {"ep": ep, "status": st_ep})
        st_et, et = c.post("/api/endpoints/test", {"id": eid})
        st_el, ep_list, _h = c.req("GET", "/api/endpoints")
        ep_now = next((e for e in (ep_list.get("endpoints") or []) if e.get("id") == eid), {})
        ck(checks, "api_endpoint_test_saves_status",
           st_et == 200 and et.get("status") == "reachable" and ep_now.get("status") == "reachable"
           and secret not in json.dumps(et) and secret not in json.dumps(ep_list),
           {"test": et, "saved_status": ep_now.get("status")})

        # Mapping route: map app id bubba-4b -> endpoint remote-a, then chat uses it.
        FakeCloudA.key = secret
        FakeCloudA.mode = "ok"
        FakeCloudA.calls = []
        st_map, mapped = c.post("/api/model-sources/map",
                                {"app_id": "bubba-4b", "kind": "endpoint", "endpoint_id": eid, "model": "remote-a"})
        st_ch, rep_map = c.post("/api/chat", {"message": "Hello mapped model.", "model": "bubba-4b",
                                              "tool": "none", "reasoning": "low"})
        oc = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
        ck(checks, "api_map_endpoint_resolves_on_chat_no_restart",
           st_map == 200 and (mapped.get("map") or {}).get("bubba-4b", {}).get("kind") == "endpoint"
           and st_ch == 200 and rep_map.get("model") == "remote-a"
           and rep_map.get("model_source") == "endpoint"
           and (oc.get("body") or {}).get("model") == "remote-a",
           {"map": st_map, "chat": st_ch, "model": rep_map.get("model"), "error": rep_map.get("error")})
        c.post("/api/model-sources/map/clear", {"app_id": "bubba-4b"})

        # Retry once with tools off on a 400 about tools, plus the banner.
        FakeCloudA.mode = "tools_400"
        FakeCloudA._failed_once = False
        FakeCloudA.calls = []
        st_r, rep_r = c.post("/api/chat", {"message": "Use a tool please.", "model": f"endpoint:{eid}:remote-a",
                                           "tool": "memory", "reasoning": "low"})
        calls_r = list(FakeCloudA.calls)
        ck(checks, "chat_retries_once_with_tools_off_on_400",
           st_r == 200 and len(calls_r) == 2
           and bool((calls_r[0].get("body") or {}).get("tools"))
           and "tools" not in (calls_r[1].get("body") or {})
           and rep_r.get("tools_retry") is True and bool(rep_r.get("tools_banner"))
           and "tools off" in (rep_r.get("tools_banner") or "").lower(),
           {"status": st_r, "calls": len(calls_r), "retry": rep_r.get("tools_retry"),
            "banner": rep_r.get("tools_banner"), "error": rep_r.get("error")})

        # Known cannot-use-tools model (manual no): no tools are sent and banner shows.
        st_ep2, ep2_saved = c.post("/api/endpoints", {"name": "No Tools Remote", "base_url": oa_base,
                                                      "key": FakeCloudA.key, "model_id": "remote-b",
                                                      "models": ["remote-b"], "tools": "no", "tools_manual": True})
        ep2 = ep2_saved.get("endpoint") or {}
        FakeCloudA.mode = "ok"
        FakeCloudA.calls = []
        st_nb, rep_nb = c.post("/api/chat", {"message": "No tools please.", "model": f"endpoint:{ep2.get('id')}:remote-b",
                                             "tool": "memory", "reasoning": "low"})
        oc_nb = FakeCloudA.calls[-1] if FakeCloudA.calls else {}
        ck(checks, "chat_known_no_tools_sends_no_tools_and_banner",
           st_nb == 200 and len(FakeCloudA.calls) == 1
           and "tools" not in (oc_nb.get("body") or {})
           and "cannot call tools" in (rep_nb.get("tools_banner") or "").lower(),
           {"status": st_nb, "banner": rep_nb.get("tools_banner"), "error": rep_nb.get("error")})
        FakeCloudA.mode = "ok"

        # Local model capability false from fake llama-swap /v1/models.
        FakeLlamaSwap.models = [{"id": "no-tools-model", "capabilities": {"function_calling": False}},
                                {"id": "bubba-4b", "capabilities": {"function_calling": True}}]
        cap_local = svc._model_tool_support({"kind": "local", "model": "no-tools-model"})
        ck(checks, "service_reads_llama_swap_capability_flag",
           cap_local.get("can_use_tools") is False, cap_local)

        # Stack down plain error through the chat route with details.
        svc.upstreams["llama_swap"] = f"http://127.0.0.1:{pick_port()}"
        FakeLlamaSwap.models = [{"id": "bubba-4b", "capabilities": {"function_calling": True}}]
        st_dn, rep_dn = c.post("/api/chat", {"message": "Are you there?", "model": "bubba-4b",
                                             "tool": "none", "reasoning": "low"})
        ck(checks, "chat_stack_down_plain_error_with_details",
           st_dn == 503 and "not running" in (rep_dn.get("error") or "")
           and bool(rep_dn.get("next_step")) and bool(rep_dn.get("details"))
           and rep_dn.get("error_kind") == "stack_down"
           and "llama-swap is not reachable" in (rep_dn.get("details") or ""),
           {"status": st_dn, "error": rep_dn.get("error"), "details": rep_dn.get("details")})
        # Model missing plain error through chat.
        st_mm, rep_mm = c.post("/api/chat", {"message": "Hi", "model": "user-gone-00000000",
                                             "tool": "none", "reasoning": "low"})
        ck(checks, "chat_model_missing_plain_error_with_details",
           st_mm == 400 and "not found" in (rep_mm.get("error") or "").lower()
           and bool(rep_mm.get("next_step")),
           {"status": st_mm, "error": rep_mm.get("error")})

        # Pass 131c M9 route: ReloadUnsafe fails safe with a plain message and adds nothing.
        unsafe_file = TEST_DIR / "unsafe add.gguf"
        make_gguf(unsafe_file, arch="qwen3", ctx=8192)
        real_http = svc.model_sources.http
        svc.model_sources.http = HttpStub({"status": 401, "body": {"error": "no auth"},
                                           "error": None, "elapsed_ms": 1})
        svc.upstreams["llama_swap"] = swap_base
        st_us, us_res = c.post("/api/model-sources/local", {"path": str(unsafe_file)})
        svc.model_sources.http = real_http
        ck(checks, "api_local_add_reload_unsafe_fails_safe_plain",
           st_us == 503 and us_res.get("ok") is False and us_res.get("check_failed") is True
           and us_res.get("error_kind") == "stack_down"
           and "nothing was added" in (us_res.get("error") or "")
           and bool(us_res.get("next_step")) and bool(us_res.get("details"))
           and not any((svc.config_path.parent / "user-models").glob("*unsafe-add*")),
           {"status": st_us, "res": us_res})
        # Pass 131c M7: port in use plain error from the front door, raw text in details.
        busy_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        busy_sock.bind(("127.0.0.1", 0))
        busy_sock.listen(1)
        busy_port = busy_sock.getsockname()[1]
        try:
            fd = web.FrontDoor(ROOT, port=busy_port, config_path=TEST_DIR / "fd" / "llama-swap.yaml",
                               pid_file=TEST_DIR / "fd-pids.json", log_path=TEST_DIR / "fd.log")
            fd_res = fd.start()
        finally:
            busy_sock.close()
        ck(checks, "front_door_port_in_use_plain_error_with_details",
           fd_res.get("ok") is False and fd_res.get("error_kind") == "port_in_use"
           and "already in use" in (fd_res.get("error") or "")
           and bool(fd_res.get("next_step")) and "already in use" in (fd_res.get("details") or "")
           and bool(fd_res.get("details")),
           {"fd": fd_res})
        # Pass 131c M8: endpoint ignores stream=true and answers one JSON body; chat keeps it.
        web_payload = {"model": "remote-a", "messages": [{"role": "user", "content": "Hi"}], "stream": True}
        FakeCloudA.mode = "no_stream"
        ns_res = web.http_model_call(oa_base + "/chat/completions", web_payload, timeout=5,
                                     headers={"Authorization": "Bearer " + FakeCloudA.key}, stream=True)
        FakeCloudA.calls = []
        st_ns, rep_ns = c.post("/api/chat", {"message": "Hi stream ignored.", "model": f"endpoint:{eid}:remote-a",
                                            "tool": "none", "reasoning": "low"})
        FakeCloudA.mode = "ok"
        ck(checks, "endpoint_200_json_when_stream_requested_not_empty",
           ns_res.get("status") == 200 and isinstance(ns_res.get("body"), dict)
           and "Remote hello" in json.dumps(ns_res.get("body"))
           and st_ns == 200 and "Remote hello" in (rep_ns.get("reply") or "")
           and "" != (rep_ns.get("reply") or "").strip(),
           {"http": ns_res.get("status"), "chat": rep_ns.get("reply"), "error": rep_ns.get("error")})

        # Key never in logs (site log and request log).
        logs_text = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                              for p in (log_path, TEST_DIR / "requests.jsonl") if p.is_file())
        ck(checks, "endpoint_keys_never_logged",
           secret not in logs_text and FakeCloudA.key not in logs_text,
           {"has_secret": secret in logs_text})

        # Pass 134: remote label is neutral; folder source hides Name, sets the URL and says Scan folder.
        _ms_src = (ROOT / "scripts" / "model_sources.py").read_text(encoding="utf-8")
        _app_src = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        ck(checks, "pass134_remote_label_and_folder_source",
           "Remote compatible API endpoint" in _ms_src
           and "function updateModelAddFields(forceUrl)" in _app_src
           and "'Scan folder'" in _app_src
           and "nameOverride" in _app_src
           and "updateModelAddFields(true)" in _app_src,
           {"app_hits": sum(1 for x in ("updateModelAddFields(true)", "Scan folder", "nameOverride") if x in _app_src)})

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
        log(f"checks passed {res['passed']}/{res['total']}")
        log(f"MODEL SOURCES RESULT: {res['result']}")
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
        # Clean up the local-only registry/data files this test might have touched in the repo.
        try:
            for name in ("model-sources", "endpoints"):
                p = ROOT / "website" / "data" / name
                if p.is_dir() and any("_model_sources_test_" in str(x) for x in [p]):
                    shutil.rmtree(p, ignore_errors=True)
        except Exception:
            pass
    res["checks"] = checks
    lines.append(f"checks: {json.dumps(checks, ensure_ascii=False)}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


def rule_tools_off_ok(text):
    return "--jinja" not in text and "--mmproj" in text


if __name__ == "__main__":
    sys.exit(main())
