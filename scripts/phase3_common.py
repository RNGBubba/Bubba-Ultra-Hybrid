#!/usr/bin/env python3
"""Shared helpers for Phase 3 (drafter slot, router, llama-swap v284, build b13435, paths from config/paths.json)."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
import service_guard as sg
import serving_auth as sa
import front_door_config as fdc
import process_time as tc
ROOT = bp.ROOT
LOGS = bp.LOGS
TMP = bp.TEMP
CONFIGS = bp.CONFIG
SWAP_BIN = bp.TOOLS / "llama-swap/v284/llama-swap.exe"
SERVER_BIN = bp.TOOLS / "llama.cpp/b13435/llama-server.exe"
MODELS = bp.MODELS
MODEL_4B = MODELS / bp.MODEL_4B_FILENAME
MTP_4B = MODELS / "mtp-Qwen3.5-4B-Q4_0.gguf"
SWAP_CONFIG = CONFIGS / "llama-swap.yaml"
DRAFTER_JSON = CONFIGS / "drafter.json"
FIXED_PROMPTS = CONFIGS / "router-fixed-prompts.json"
HOST = "127.0.0.1"
FRONT = f"http://{HOST}:{sg.PORTS['llama_swap']}"
SWAP_PORT = int(sg.PORTS["llama_swap"])
SERVING_CONFIG_DIR = ROOT / "config"


def _swap_key_headers(url):
    """Bearer header for a llama-swap URL while the serving key switch is on."""
    if not sa.is_swap_url(url, SWAP_PORT):
        return {}
    return sa.auth_headers(SERVING_CONFIG_DIR)
DIRECT = f"http://{HOST}:{sg.PORTS['model_4b']}"

for d in (LOGS, TMP):
    d.mkdir(parents=True, exist_ok=True)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class Tee:
    def __init__(self, path, append=False):
        self.f = open(path, "a" if append else "w", encoding="utf-8")
        self.stdout = sys.stdout

    def log(self, s=""):
        line = str(s)
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def gpu_mem():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.STDOUT, timeout=15,
        ).strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        used = int(float(parts[0]))
        total = int(float(parts[1]))
        return {"used_mib": used, "total_mib": total, "free_mib": total - used,
                "util_pct": int(float(parts[2])) if len(parts) > 2 else None}
    except Exception as e:
        return {"error": str(e)}


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def ram_status():
    try:
        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        gb = 1024 ** 3
        return {"total_gb": round(ms.ullTotalPhys / gb, 2),
                "avail_gb": round(ms.ullAvailPhys / gb, 2),
                "used_gb": round((ms.ullTotalPhys - ms.ullAvailPhys) / gb, 2)}
    except Exception as e:
        return {"error": str(e)}


def _proc_count(image):
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"],
            text=True, stderr=subprocess.STDOUT, timeout=15,
        )
        return sum(1 for line in out.splitlines() if image.lower() in line.lower())
    except Exception:
        return -1


def llama_server_count():
    return _proc_count("llama-server.exe")


def swap_count():
    return _proc_count("llama-swap.exe")


def kill_all():
    """Stop only recorded Bubba processes through their recorded PIDs (never by image name).

    Delegates to stop_bubba.stop_recorded_processes, which checks the recorded
    image, script/config and port owner before any shutdown POST or kill.
    Returns the remaining llama process counts for reporting.
    """
    try:
        import stop_bubba as sb
        sb.stop_recorded_processes(log=lambda *_a, **_k: None)
    except Exception:
        pass
    for _ in range(40):
        if swap_count() <= 0 and llama_server_count() <= 0:
            break
        time.sleep(0.25)
    return {"llama_swap_processes": swap_count(), "llama_server_processes": llama_server_count()}


def http_request(method, url, body=None, timeout=600):
    """Return (status, parsed_or_text, elapsed_s). status None means connection error."""
    data = None
    headers = {}
    headers.update(_swap_key_headers(url))
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status = r.status
            raw = r.read()
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read()
    except Exception as e:
        return None, f"{type(e).__name__}: {e}", round(time.perf_counter() - t0, 3)
    elapsed = round(time.perf_counter() - t0, 3)
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return status, parsed, elapsed


def health_ok(port, timeout=1.0):
    """True only when the expected service answers with a real health reply.

    The llama-swap port must also answer /running with its list shape; any other
    port must answer /health with JSON status ok (use service_guard directly when
    the expected service name is known).
    """
    if int(port) == int(SWAP_PORT):
        return sg.swap_healthy(int(port), timeout=timeout, api_key=sa.current_key(SERVING_CONFIG_DIR))
    return sg.service_healthy(int(port), timeout=timeout)


def swap_running():
    st, body, _e = http_request("GET", FRONT + "/running", timeout=10)
    if st == 200 and isinstance(body, dict):
        return body.get("running", [])
    return None


def swap_model_statuses():
    st, body, _e = http_request("GET", FRONT + "/v1/models", timeout=10)
    if st == 200 and isinstance(body, dict):
        return {m.get("id"): (m.get("status") or {}).get("value") for m in body.get("data", [])}
    return None


def unload_all(timeout=30):
    st, body, el = http_request("POST", FRONT + "/api/models/unload", timeout=10)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        running = swap_running()
        if running is not None and len(running) == 0 and llama_server_count() == 0:
            return {"post_status": st, "body": body, "unload_s": round(time.perf_counter() - t0, 3),
                    "running": []}
        time.sleep(0.2)
    return {"post_status": st, "body": body, "unload_s": None, "running": swap_running()}


def tail(path, n=30):
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        return lines[-n:]
    except Exception as e:
        return [f"<tail error: {e}>"]


def _record_swap_pid(pid, config, log_path):
    """Record the llama-swap PID in logs/bubba-pids.json so stop helpers own it."""
    try:
        pid_file = LOGS / "bubba-pids.json"
        try:
            data = json.loads(pid_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        data["llama_swap"] = {"pid": int(pid), "port": sg.PORTS["llama_swap"], "log": str(log_path),
                              "image": str(SWAP_BIN.resolve()), "config": str(Path(config).resolve()),
                              "created": tc.process_creation_time(pid)}
        tmp = pid_file.with_name(pid_file.name + ".tmp-" + str(os.getpid()))
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, pid_file)
    except Exception:
        pass


class Swap:
    """Start/stop llama-swap on its loopback port from the one port map with config/llama-swap.yaml.

    stdout/stderr go to the given log file (llama-swap v284 has no file-log key).
    The PID is recorded so kill_all() and the clean-stop helpers stop it by
    recorded PID after ownership checks, never by image name.
    """

    def __init__(self, log_path, config=SWAP_CONFIG):
        self.log_path = Path(log_path)
        self.config = Path(config)
        self.proc = None
        self.logf = None

    def start(self, timeout=40):
        kill_all()
        time.sleep(1.0)
        if sg.port_open(sg.PORTS["llama_swap"]):
            owner = sg.port_owner(sg.PORTS["llama_swap"])
            raise RuntimeError(f"llama-swap port {sg.PORTS['llama_swap']} is already in use by "
                               f"pid {owner or 'another process'}; refusing to start")
        self.gpu_before = gpu_mem()
        self.ram_before = ram_status()
        website_data = ROOT / "website" / "data"
        try:
            prep = fdc.prepare_runtime_config_full(ROOT, self.config.parent, self.config, website_data)
            launch_cfg, start_key = prep["path"], prep["key"]
        except RuntimeError as e:
            raise RuntimeError(f"llama-swap config or serving key error: {e}")
        self.launch_config = Path(launch_cfg)
        self.logf = open(self.log_path, "w", encoding="utf-8", errors="replace")
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        user_models_dir = self.config.parent / "user-models"
        try:
            user_models_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self.proc = subprocess.Popen(
            [str(SWAP_BIN), "-config", str(self.launch_config),
             "-config-dir", str(user_models_dir.resolve()), "-watch-config",
             "-listen", f"127.0.0.1:{sg.PORTS['llama_swap']}"],
            cwd=str(ROOT), stdout=self.logf, stderr=subprocess.STDOUT, creationflags=creation,
            env=fdc.merged_env(ROOT, website_data),
        )
        _record_swap_pid(self.proc.pid, self.launch_config, self.log_path)
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-swap exited code={self.proc.returncode}: {tail(self.log_path, 12)}")
            if sg.swap_healthy(sg.PORTS["llama_swap"], 0.8, api_key=start_key):
                self.start_s = round(time.perf_counter() - t0, 3)
                return self
            time.sleep(0.05)
        raise RuntimeError(f"llama-swap health timeout: {tail(self.log_path, 12)}")

    def stop(self, wait=2.0):
        if self.proc is not None and self.proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        kill_all()
        if self.proc is not None:
            try:
                self.proc.wait(timeout=5)
            except Exception:
                pass
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass
            self.logf = None
        time.sleep(wait)
        return {"gpu_after_stop": gpu_mem(), "ram_after_stop": ram_status(),
                "llama_swap_processes": swap_count(), "llama_server_processes": llama_server_count()}


def timed_load(model_id, upstream_port, max_tokens=1, prompt="Reply with OK.",
               timeout=300, poll=0.05):
    """Cold request through the llama-swap front for model_id.

    Records: load_to_ready_s = time from sending the request until llama-swap lists the
    model as state=ready (and its upstream /health answers 200); request_wall_s = whole
    HTTP request. For a cold load the request triggers stop-of-other-group + start.
    """
    body = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": max_tokens,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    res = {}

    def worker():
        st, resp, el = http_request("POST", FRONT + "/v1/chat/completions", body, timeout=timeout)
        res["status"] = st
        res["resp"] = resp
        res["elapsed"] = el

    t0 = time.perf_counter()
    th = threading.Thread(target=worker, daemon=True)
    th.start()
    ready_s = None
    deadline = t0 + timeout
    while time.perf_counter() < deadline:
        if not th.is_alive():
            break
        running = swap_running()
        if running:
            for r in running:
                if r.get("model") == model_id and r.get("state") == "ready" and health_ok(upstream_port, 0.4):
                    ready_s = round(time.perf_counter() - t0, 3)
                    break
        if ready_s is not None:
            break
        time.sleep(poll)
    th.join(timeout=max(1.0, deadline - time.perf_counter()))
    out = {
        "model": model_id,
        "load_to_ready_s": ready_s,
        "request_wall_s": res.get("elapsed"),
        "status": res.get("status"),
        "gpu_after": gpu_mem(),
        "ram_after": ram_status(),
        "running": [r.get("model") for r in (swap_running() or [])],
    }
    resp = res.get("resp")
    if isinstance(resp, dict) and resp.get("choices"):
        ch = resp["choices"][0]
        msg = ch.get("message") or {}
        out["reply"] = (msg.get("content") or "")[:120]
        out["usage"] = resp.get("usage")
        out["finish_reason"] = ch.get("finish_reason")
    else:
        out["reply"] = str(resp)[:400]
    if out["status"] != 200:
        out["error"] = str(resp)[:400]
    return out


def front_chat(model_id, prompt, max_tokens=16, thinking=False, timeout=300, extra=None):
    body = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": max_tokens,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    if extra:
        body.update(extra)
    st, resp, el = http_request("POST", FRONT + "/v1/chat/completions", body, timeout=timeout)
    out = {"model": model_id, "status": st, "elapsed_s": el, "prompt": prompt}
    if isinstance(resp, dict) and resp.get("choices"):
        ch = resp["choices"][0]
        msg = ch.get("message") or {}
        out["content"] = (msg.get("content") or "")[:400]
        out["reasoning_chars"] = len(msg.get("reasoning_content") or "")
        out["finish_reason"] = ch.get("finish_reason")
        out["usage"] = resp.get("usage")
        out["timings"] = resp.get("timings")
    else:
        out["error"] = str(resp)[:500]
    return out


# ---- Long-read benchmark prompt (same text as Phase 2 for direct comparison) ----
PARAS = [
    "Paragraph {i}. The archive records observations about weather, rivers, libraries, bridges, and long journeys across the valley. A cafe\u0301 near the river serves tea while readers compare their notes carefully.",
    "Entry {i}. On a bright morning, the survey team measured the depth of the stream, counted birds along the bank, and wrote a short report for the next visitor. Every page keeps the date and place.",
    "Note {i}. The library keeps maps, letters, and ledgers in boxes on the upper floor. A researcher who opens box {i} should wear gloves, keep the papers in order, and return them before noon.",
    "Record {i}. Travelers crossing the old stone bridge often stop to watch the water. The keeper writes each arrival in a book and marks the weather with a small symbol in the margin.",
    "Section {i}. A careful summary should name the main subject, give two supporting facts, and stop. Long lists of details hide the point, so write one clear sentence in plain words.",
    "Journal {i}. The garden behind the house has apple trees, a low wall, and a bench under the shade. In autumn the leaves fall on the path and the gardener sweeps them into a pile.",
    "Memo {i}. When the wind rises, the boats stay near the harbor and the sailors check the ropes. The harbor master records the tide and posts a notice beside the wooden gate.",
    "Chapter {i}. A good reader asks who, what, where, and when. The answers sit in the text, not in the reader's memory. The next paragraph repeats the lesson with a new example.",
]
QUESTION = "Question: What is the main topic of this document? Answer in one short sentence."
SYSTEM_MSG = "You are a careful reading assistant. Read the document and answer the question at the end."


def build_doc(n_paras):
    return "\n\n".join(PARAS[i % len(PARAS)].format(i=i + 1) for i in range(n_paras))


def build_messages(n_paras):
    return [
        {"role": "system", "content": SYSTEM_MSG},
        {"role": "user", "content": build_doc(n_paras) + "\n\n" + QUESTION},
    ]


def count_prompt_tokens(messages, base=DIRECT):
    st, tpl, _ = http_request("POST", base + "/apply-template", {"messages": messages}, timeout=120)
    if st != 200 or not isinstance(tpl, dict) or "prompt" not in tpl:
        raise RuntimeError(f"apply-template failed HTTP {st}: {str(tpl)[:300]}")
    prompt = tpl["prompt"]
    st2, tok, _ = http_request("POST", base + "/tokenize", {
        "content": prompt, "add_special": True, "parse_special": True
    }, timeout=180)
    if st2 != 200 or not isinstance(tok, dict) or "tokens" not in tok:
        raise RuntimeError(f"tokenize failed HTTP {st2}: {str(tok)[:300]}")
    return len(tok["tokens"]), len(prompt), prompt


def build_prompt_for_ctx(ctx_size, log=None, base=DIRECT, max_tokens=128, margin=1024):
    target = ctx_size - margin
    sample_n = 40
    sample_tokens, sample_len, _ = count_prompt_tokens(build_messages(sample_n), base)
    empty_tokens, empty_len, _ = count_prompt_tokens(build_messages(0), base)
    sample_doc_tokens = max(1, sample_tokens - empty_tokens)
    tokens_per_para = sample_doc_tokens / sample_n
    n_paras = max(1, int((target - empty_tokens) / tokens_per_para))
    for attempt in range(1, 7):
        msgs = build_messages(n_paras)
        ntok, plen, prompt = count_prompt_tokens(msgs, base)
        if log:
            log.log(f"  prompt fit try {attempt}: paras={n_paras}, template_tokens={ntok}, chars={plen}, target={target}")
        if ntok > target:
            reduce = max(1, int((ntok - target) / tokens_per_para) + 1)
            n_paras = max(1, n_paras - reduce)
        elif ntok < target - 80:
            add = max(1, int((target - 20 - ntok) / tokens_per_para))
            n_paras += add
        else:
            break
    msgs = build_messages(n_paras)
    ntok, plen, prompt = count_prompt_tokens(msgs, base)
    return {
        "messages": msgs,
        "n_paras": n_paras,
        "template_tokens": ntok,
        "prompt_chars": plen,
        "target_tokens": target,
    }


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def read_drafter_text():
    return DRAFTER_JSON.read_text(encoding="utf-8")


def set_drafter_model(key):
    """Change only the drafter.model value in drafter.json text (keeps the file formatting)."""
    import re
    text = read_drafter_text()
    new_text, n = re.subn(r'("model"\s*:\s*")([^"]+)(")', lambda m: m.group(1) + key + m.group(3), text, count=1)
    if n != 1:
        raise RuntimeError("could not find drafter.model in drafter.json")
    if new_text != text:
        DRAFTER_JSON.write_text(new_text, encoding="utf-8", newline="\n")
    return json.loads(new_text)["drafter"]["model"]


def run_config_generator(draft_mode=None, out=None):
    args = [sys.executable, "-B", str(ROOT / "scripts/phase3_slot_config.py")]
    if draft_mode:
        args += ["--draft-mode", draft_mode]
    if out:
        args += ["--out", str(out)]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=90)
    out_text = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(f"config generator failed code={proc.returncode}: {out_text[:800]}")
    line = [ln for ln in (proc.stdout or "").splitlines() if ln.strip().startswith("{")]
    if not line:
        raise RuntimeError(f"config generator gave no JSON: {out_text[:800]}")
    return json.loads(line[-1])
