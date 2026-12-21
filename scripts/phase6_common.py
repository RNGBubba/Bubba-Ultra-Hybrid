#!/usr/bin/env python3
"""Shared helpers for Phase 6 (J-Space service, build b13435, paths from config/paths.json)."""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p5  # noqa: E402
import phase3_common as c  # noqa: E402

ROOT = c.ROOT
LOGS = c.LOGS
CONFIGS = c.CONFIGS
JSPACE_DIR = ROOT / "jspace"
JSPACE_JSON = CONFIGS / "jspace.json"
MEMORY_JSON = CONFIGS / "memory.json"
SERVICE_HOST = "127.0.0.1"
SERVICE_PORT = 8087
SERVICE_URL = f"http://{SERVICE_HOST}:{SERVICE_PORT}"
MEMORY_URL = "http://127.0.0.1:8084"
JSPACE_TOOL_PATHS = {
    "jspace_open": "/tools/jspace_open",
    "jspace_write_step": "/tools/jspace_write_step",
    "jspace_read": "/tools/jspace_read",
    "jspace_list": "/tools/jspace_list",
}
MEMORY_TOOL_PATHS = {
    "memory_save": "/tools/memory_save",
    "memory_search": "/tools/memory_search",
    "memory_get": "/tools/memory_get",
    "graph_lookup": "/tools/graph_lookup",
}

HOST = c.HOST
SERVER_BIN = c.SERVER_BIN
FRONT = c.FRONT
gpu_mem = c.gpu_mem
ram_status = c.ram_status
http_request = c.http_request
write_json = c.write_json
now = c.now


class Service:
    """Start/stop scripts/jspace_service.py and wait for /health."""

    def __init__(self, log_name="phase6-service.stdout.log", config=None, url=SERVICE_URL):
        self.log_name = log_name
        self.config = config
        self.url = url
        self.proc = None
        self.logf = None

    def start(self, timeout=30):
        self.logf = open(LOGS / self.log_name, "w", encoding="utf-8")
        cmd = [sys.executable, "-B", str(ROOT / "scripts/jspace_service.py")]
        if self.config:
            cmd += ["--config", str(self.config)]
        self.proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=self.logf, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            st, body, _e = http_request("GET", self.url + "/health", timeout=1.5)
            if st == 200:
                return {"start_s": round(time.perf_counter() - t0, 3), "health": body,
                        "gpu": gpu_mem(), "ram": ram_status()}
            if self.proc.poll() is not None:
                raise RuntimeError(f"J-Space service exited code={self.proc.returncode}: "
                                   + "\n".join(c.tail(LOGS / self.log_name, 15)))
            time.sleep(0.05)
        raise RuntimeError("J-Space service health timeout: "
                           + "\n".join(c.tail(LOGS / self.log_name, 15)))

    def stop(self):
        st, body, _e = http_request("POST", self.url + "/admin/shutdown", {}, timeout=10)
        try:
            self.proc.wait(timeout=15)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
            self.logf = None
        time.sleep(0.4)
        return {"shutdown_status": st, "exit_code": self.proc.returncode if self.proc else None,
                "body": body, "gpu": gpu_mem(), "ram": ram_status()}


class Sampler(threading.Thread):
    def __init__(self, interval=0.3):
        super().__init__(daemon=True)
        self.interval = interval
        self.stop_event = threading.Event()
        self.samples = []
        self.t0 = time.perf_counter()

    def run(self):
        while not self.stop_event.is_set():
            g = gpu_mem() or {}
            r = ram_status() or {}
            self.samples.append({"t": round(time.perf_counter() - self.t0, 2),
                                 "gpu_used_mib": g.get("used_mib"),
                                 "gpu_free_mib": g.get("free_mib"),
                                 "ram_used_gb": r.get("used_gb")})
            self.stop_event.wait(self.interval)

    def stop(self):
        self.stop_event.set()
        self.join(timeout=5)

    def summary(self):
        gv = [s["gpu_used_mib"] for s in self.samples if s["gpu_used_mib"] is not None]
        rv = [s["ram_used_gb"] for s in self.samples if s["ram_used_gb"] is not None]
        return {"samples": len(self.samples),
                "gpu_max_mib": max(gv) if gv else None,
                "gpu_min_mib": min(gv) if gv else None,
                "ram_max_gb": max(rv) if rv else None,
                "ram_min_gb": min(rv) if rv else None}


def svc_call(url, path, body=None, timeout=60, method="POST", sample=True, interval=0.2):
    smp = Sampler(interval=interval) if sample else None
    if smp:
        smp.start()
    st, resp, el = http_request(method, url + path, body, timeout=timeout)
    if smp:
        smp.stop()
    out = {"status": st, "elapsed_s": el, "response": resp}
    if smp:
        out["peak"] = smp.summary()
    return out


def get_tools(base=SERVICE_URL, timeout=10):
    st, body, _e = http_request("GET", base + "/tools", timeout=timeout)
    if st != 200 or not isinstance(body, dict):
        raise RuntimeError(f"GET {base}/tools failed {st}: {str(body)[:300]}")
    return body.get("tools") or []


def run_tool_chat(model, messages, tools, tool_paths, service_url,
                  thinking=False, cache_prompt=False, max_rounds=10,
                  max_tokens=1024, timeout=600, session="", tag="",
                  sample=True):
    """Client-side tool loop over /v1/chat/completions through llama-swap.

    Records every model round (including timings.cache_n), every tool call,
    the full transcript and GPU/RAM peak samples.
    """
    transcript = [dict(m) for m in messages]
    res = {
        "model": model, "tag": tag, "session": session, "thinking": bool(thinking),
        "cache_prompt": bool(cache_prompt), "max_tokens": max_tokens, "max_rounds": max_rounds,
        "rounds": [], "events": [], "started": now(),
    }
    smp = Sampler() if sample else None
    if smp:
        smp.start()
    t0 = time.perf_counter()
    final = None
    try:
        for r in range(max_rounds):
            body = {
                "model": model, "messages": transcript, "tools": tools,
                "tool_choice": "auto", "temperature": 0, "seed": 42,
                "max_tokens": max_tokens, "cache_prompt": bool(cache_prompt),
                "chat_template_kwargs": {"enable_thinking": bool(thinking)},
            }
            st, resp, el = http_request("POST", FRONT + "/v1/chat/completions", body, timeout=timeout)
            rd = {"round": r + 1, "status": st, "elapsed_s": el, "cache_prompt": bool(cache_prompt),
                  "thinking": bool(thinking)}
            if st != 200 or not isinstance(resp, dict):
                rd["error"] = str(resp)[:800]
                res["rounds"].append(rd)
                res["error"] = f"model HTTP {st}: {str(resp)[:400]}"
                break
            choice = (resp.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            content = msg.get("content") or ""
            reasoning = msg.get("reasoning_content") or ""
            tcs = msg.get("tool_calls") or []
            timings = resp.get("timings") or {}
            rd.update({
                "content": content, "reasoning_chars": len(reasoning),
                "finish_reason": choice.get("finish_reason"),
                "usage": resp.get("usage"),
                "timings": timings,
                "cache_n": timings.get("cache_n"),
                "prompt_n": timings.get("prompt_n"),
                "predicted_n": timings.get("predicted_n"),
                "tool_calls": [],
            })
            if not tcs:
                transcript.append({"role": "assistant", "content": content})
                final = content
                res["rounds"].append(rd)
                break
            transcript.append({"role": "assistant", "content": content, "tool_calls": tcs})
            for tc in tcs:
                fn = tc.get("function") or {}
                name = fn.get("name")
                args_raw = fn.get("arguments")
                try:
                    args = json.loads(args_raw) if isinstance(args_raw, str) else (args_raw or {})
                except Exception:
                    args = {"_raw": args_raw}
                if not isinstance(args, dict):
                    args = {"_raw": args}
                if session and name in ("memory_save", "memory_search") and not args.get("session"):
                    args["session"] = session
                path = tool_paths.get(name)
                if path:
                    st2, r2, el2 = http_request("POST", service_url + path, args, timeout=180)
                else:
                    st2, r2, el2 = 400, {"ok": False, "error": f"unknown tool {name}"}, 0.0
                ev = {
                    "round": r + 1, "tool": name, "arguments": args,
                    "http_status": st2, "elapsed_s": el2,
                    "ok": r2.get("ok") if isinstance(r2, dict) else None,
                    "response": r2,
                }
                if name == "jspace_open" and isinstance(r2, dict) and r2.get("workspace"):
                    ev["workspace"] = r2["workspace"]
                rd["tool_calls"].append({"name": name, "arguments": args})
                res["events"].append(ev)
                tool_content = json.dumps(r2, ensure_ascii=False)
                if len(tool_content) > 8000:
                    tool_content = tool_content[:7990] + "...}"
                transcript.append({"role": "tool", "tool_call_id": tc.get("id"),
                                   "content": tool_content})
            res["rounds"].append(rd)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    if smp:
        smp.stop()
        res["peak"] = smp.summary()
    res["elapsed_s"] = round(time.perf_counter() - t0, 2)
    res["round_count"] = len(res["rounds"])
    res["tool_call_count"] = len(res["events"])
    res["cache_n_values"] = [rd.get("cache_n") for rd in res["rounds"] if rd.get("cache_n") is not None]
    res["max_cache_n"] = max(res["cache_n_values"]) if res["cache_n_values"] else None
    res["cache_reused"] = any((v or 0) > 0 for v in res["cache_n_values"][1:])
    res["reasoning_chars_total"] = sum(rd.get("reasoning_chars", 0) for rd in res["rounds"])
    res["final_content"] = final
    res["transcript"] = transcript
    res["finished"] = now()
    return res


def llm_turn(model, messages, tools=None, thinking=False, cache_prompt=False, max_tokens=512,
             timeout=600):
    body = {
        "model": model, "messages": messages, "temperature": 0, "seed": 42,
        "max_tokens": max_tokens, "cache_prompt": bool(cache_prompt),
        "chat_template_kwargs": {"enable_thinking": bool(thinking)},
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    st, resp, el = http_request("POST", FRONT + "/v1/chat/completions", body, timeout=timeout)
    out = {"status": st, "elapsed_s": el, "request": {"thinking": bool(thinking),
                                                       "cache_prompt": bool(cache_prompt),
                                                       "max_tokens": max_tokens}}
    if st == 200 and isinstance(resp, dict):
        ch = (resp.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        out["content"] = msg.get("content") or ""
        out["reasoning_chars"] = len(msg.get("reasoning_content") or "")
        out["finish_reason"] = ch.get("finish_reason")
        out["tool_calls"] = msg.get("tool_calls") or []
        out["usage"] = resp.get("usage")
        out["timings"] = resp.get("timings") or {}
    else:
        out["error"] = str(resp)[:800]
    return out


def stop_everything(jspace=None, memory_shutdown=True):
    out = {}
    if jspace is not None:
        try:
            out["jspace_stop"] = jspace.stop()
        except Exception as e:
            out["jspace_stop_error"] = f"{type(e).__name__}: {e}"
    if memory_shutdown:
        try:
            st, body, _e = http_request("POST", MEMORY_URL + "/admin/shutdown", {}, timeout=10)
            if st == 200:
                time.sleep(0.5)
            out["memory_shutdown"] = {"status": st, "body": body}
        except Exception as e:
            out["memory_shutdown_error"] = f"{type(e).__name__}: {e}"
    try:
        out["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
    except Exception as e:
        out["swap_unload_error"] = f"{type(e).__name__}: {e}"
    c.kill_all()
    time.sleep(1.0)
    out["final"] = {"gpu": gpu_mem(), "ram": ram_status(),
                    "llama_server": c.llama_server_count(), "llama_swap": c.swap_count()}
    return out
