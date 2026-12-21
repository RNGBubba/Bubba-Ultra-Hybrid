#!/usr/bin/env python3
r"""Phase 3 router: drafter slot model (non-thinking) + fixed server rules.
Phase 5 added the memory service fields; Phase 6 added the J-Space service
fields; Phase 7 adds the graph service fields.

Reads config/drafter.json for the slot model, port and drafting mode,
and reads config/memory.json, config/jspace.json and config/graph.json for the
tool service descriptions. Calls the slot llama-server on the slot port from
service_guard.PORTS (the selected slot model) with thinking off to classify the request, then applies plan §4.4 server
rules. When the slot model and a server rule disagree, the server rule wins.
Every decision is appended to logs/router-decisions.jsonl under the root from config/paths.json.

CLI:
  python -B scripts/router.py --tag r01 --text "..." --ctx-tokens 40 [--flags image,memory_tool,jspace_tool,graph_tool]
  python -B scripts/router.py --prompt-file config/router-fixed-prompts.json --tag r01
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
import service_guard as sg
ROOT = bp.ROOT
DRAFTER_JSON = bp.CONFIG / "drafter.json"
MEMORY_JSON = bp.CONFIG / "memory.json"
JSPACE_JSON = bp.CONFIG / "jspace.json"
GRAPH_JSON = bp.CONFIG / "graph.json"
DECISIONS_LOG = bp.LOGS / "router-decisions.jsonl"
FIXED_PROMPTS = bp.CONFIG / "router-fixed-prompts.json"


def load_memory_service(path=MEMORY_JSON):
    """Read the Phase 5 memory service address and availability from config/memory.json.

    available is True only when the config file can be read and passes the basic
    loopback check; it does not probe the live service over HTTP.
    """
    available = False
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        svc = data.get("service", {})
        if not isinstance(svc, dict):
            raise ValueError("service must be an object")
        host = svc.get("host", "127.0.0.1")
        port = int(svc.get("port", sg.PORTS["memory"]))
        name = svc.get("name", sg.SERVICE_NAMES["memory"])
        if host != "127.0.0.1" or port <= 0:
            raise ValueError("bad memory service host or port")
        available = True
    except Exception:
        host, port, name = "127.0.0.1", sg.PORTS["memory"], sg.SERVICE_NAMES["memory"]
    address = f"http://{host}:{port}"
    return {"name": name, "address": address, "health": address + "/health",
            "available": available,
            "tools": ["memory_save", "memory_search", "memory_get", "memory_update", "memory_delete", "graph_lookup"]}


def load_jspace_service(path=JSPACE_JSON):
    """Read the Phase 6 J-Space service address, data dir and availability.

    available is True only when the config file can be read and passes the basic
    loopback/tool-list checks; it does not probe the live service over HTTP.
    """
    tools = ["jspace_open", "jspace_write_step", "jspace_read", "jspace_list"]
    host, port, name, data_dir = "127.0.0.1", sg.PORTS["jspace"], sg.SERVICE_NAMES["jspace"], str(bp.JSPACE)
    available = False
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        svc = data.get("service", {})
        if not isinstance(svc, dict):
            raise ValueError("service must be an object")
        h = svc.get("host", host)
        p = int(svc.get("port", port))
        n = svc.get("name", name)
        d = svc.get("data_dir", data_dir)
        t = list(data["tools"]) if isinstance(data.get("tools"), list) and data["tools"] else tools
        if h != "127.0.0.1" or p <= 0 or not all(isinstance(x, str) and x.strip() for x in t):
            raise ValueError("bad J-Space service host, port or tools")
        host, port, name, data_dir, tools = h, p, n, d, t
        available = True
    except Exception:
        pass
    address = f"http://{host}:{port}"
    return {"name": name, "address": address, "health": address + "/health",
            "available": available, "tools": tools, "data_dir": data_dir}


def load_graph_service(path=GRAPH_JSON):
    """Read the Phase 7 graph service address, data dir and availability.

    available is True only when the config file can be read and passes the basic
    loopback/tool-list checks; it does not probe the live service over HTTP.
    """
    tools = ["graph_add_note", "graph_add_link", "graph_search", "graph_get",
             "graph_update_note", "graph_update_link", "graph_delete_note", "graph_delete_link"]
    host, port, name, data_dir = "127.0.0.1", sg.PORTS["graph"], sg.SERVICE_NAMES["graph"], str(bp.GRAPH)
    available = False
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        svc = data.get("service", {})
        if not isinstance(svc, dict):
            raise ValueError("service must be an object")
        h = svc.get("host", host)
        p = int(svc.get("port", port))
        n = svc.get("name", name)
        d = svc.get("data_dir", data_dir)
        t = list(data["tools"]) if isinstance(data.get("tools"), list) and data["tools"] else tools
        if h != "127.0.0.1" or p <= 0 or not all(isinstance(x, str) and x.strip() for x in t):
            raise ValueError("bad graph service host, port or tools")
        host, port, name, data_dir, tools = h, p, n, d, t
        available = True
    except Exception:
        pass
    address = f"http://{host}:{port}"
    return {"name": name, "address": address, "health": address + "/health",
            "available": available, "tools": tools, "data_dir": data_dir}


def select_tool_service(flags):
    """Pick one tool service for rule 3 when flags overlap.

    Precedence stays deterministic: memory > J-Space > graph.
    Returns (service object, service label, note).
    """
    if flags.get("memory_tool"):
        note = ""
        if flags.get("jspace_tool") or flags.get("graph_tool"):
            note = " (multiple tool flags set; memory wins)"
        return MEMORY_SERVICE, "memory service", note
    if flags.get("jspace_tool"):
        note = ""
        if flags.get("graph_tool"):
            note = " (both tool flags set; J-Space wins)"
        return JSPACE_SERVICE, "J-Space service", note
    if flags.get("graph_tool"):
        return GRAPH_SERVICE, "graph service", ""
    return None, None, ""


MEMORY_SERVICE = load_memory_service()
JSPACE_SERVICE = load_jspace_service()
GRAPH_SERVICE = load_graph_service()

LABELS = ["heavy_coding", "long_output", "long_reading", "light_code",
          "translation", "hard_reasoning", "chat"]

SYSTEM_PROMPT = (
    "You are a text classifier. You never answer, solve or translate the request. "
    "You read the request and output exactly one label word from this list:\n"
    "chat\nlong_output\nlight_code\nheavy_coding\ntranslation\nhard_reasoning\nlong_reading\n"
    "Rules:\n"
    "- Output only the label word. No other words. No punctuation. Do not answer the request.\n"
    "- chat: a normal question, explanation, summary, planning, or a memory save or search.\n"
    "- long_output: asks for a long article, report, or story.\n"
    "- light_code: a small code fix or a short code snippet in one file.\n"
    "- heavy_coding: a multi-file repository change, a terminal agent loop, or fixing code after a failed try.\n"
    "- translation: asks to translate text into another language.\n"
    "- hard_reasoning: a hard math or science puzzle.\n"
    "- long_reading: asks to read a long document and answer questions about it.\n"
    "Examples:\n"
    "Request: What is the capital of France? -> chat\n"
    "Request: Translate good morning into French. -> translation\n"
    "Request: Rewrite these 12 files and run the tests until they pass. -> heavy_coding\n"
    "Output one label now."
)

# Plan §4.4 route labels -> mode, group, targets, rule, availability.
MODES = {
    "A": {"mode": "A", "name": "Mode A: Bubba 4B + drafter slot", "group": "main-4k",
          "targets": ["bubba-4b", "bubba-slot"], "available": True},
    "B": {"mode": "B", "name": "Mode B: Bubba 4B + Bubba 9B (Ornith), short context",
          "group": "coding-short", "targets": ["bubba-4b-coding", "bubba-9b"],
          "available": True},
    "C": {"mode": "C", "name": "Mode C: Bubba 9B (Ornith) alone, long context",
          "group": "ornith-long", "targets": ["bubba-9b-long"],
          "available": True},
    "D": {"mode": "D", "name": "Mode D: Bubba 4B at 256k + slot model (router only)",
          "group": "main-256k", "targets": ["bubba-4b-256k", "bubba-slot-256k"],
          "available": True},
    "translator": {"mode": "translator", "name": "Bubba Translator 7B tool (rule 8)",
                   "group": None, "targets": ["bubba-translator-7b"],
                   "available": False, "note": "optional sidecar not downloaded/installed"},
    "audio-sidecar": {"mode": "audio-sidecar", "name": "Bubba 4.5B audio sidecar (rule 7)",
                      "group": None, "targets": ["bubba-4.5b"],
                      "available": False, "note": "optional sidecar not downloaded/installed"},
    "over-limit": {"mode": "over-limit", "name": "Over 262144 tokens: busy reply (server rule)",
                   "group": None, "targets": [], "available": False,
                   "note": "no model in the roster holds more than 262144 tokens"},
    "E": {"mode": "E", "name": "Mode E: Bubba 4B alone at 256k (fallback when the card is tight)",
          "group": "main-256k", "targets": ["bubba-4b-256k"], "available": True},
}


def load_drafter(path=DRAFTER_JSON):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    key = data["drafter"]["model"]
    slot = data["models"][key]
    drafting = data.get("drafting", {})
    return data, key, slot, drafting


def http_json(method, url, body=None, timeout=60):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read()
        status = e.code
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return status, parsed


def slot_loaded_model(slot, timeout=10):
    """Read the loaded model id from the slot server's /v1/models."""
    url = f"http://{slot.get('host', '127.0.0.1') if isinstance(slot.get('host'), str) else '127.0.0.1'}:{slot['port']}/v1/models"
    if "host" in slot:
        url = f"http://{slot['host']}:{slot['port']}/v1/models"
    st, body = http_json("GET", url, timeout=timeout)
    if st != 200 or not isinstance(body, dict) or not body.get("data"):
        raise RuntimeError(f"slot server /v1/models failed HTTP {st}: {str(body)[:300]}")
    item = body["data"][0]
    return item.get("id"), item.get("meta") or item.get("name")


def parse_label(reply):
    """Pick one label from the slot model's short reply."""
    if not isinstance(reply, str):
        return "unknown"
    t = reply.strip().lower()
    t = re.sub(r"<think>.*?</think>", " ", t, flags=re.S).strip()
    t = t.replace("_", " ")
    # Drop a leading "label:" style prefix if present.
    t = re.sub(r"^(label|answer|route)\s*:\s*", "", t)
    patterns = [
        ("heavy_coding", r"\bheavy\s+coding\b|\bheavy\s+code\b"),
        ("long_output", r"\blong\s+output\b|\blong\s+writing\b"),
        ("long_reading", r"\blong\s+reading\b|\blong\s+read\b"),
        ("light_code", r"\blight\s+code\b|\blight\s+coding\b|\blight\s+code\s+fix\b"),
        ("translation", r"\btranslation\b|\btranslate\b"),
        ("hard_reasoning", r"\bhard\s+reasoning\b|\bhard\s+math\b|\breasoning\b"),
        ("chat", r"\bchat\b"),
    ]
    hits = []
    for name, pat in patterns:
        m = re.search(pat, t)
        if m:
            hits.append((m.start(), name))
    if hits:
        hits.sort()
        return hits[0][1]
    # A bare "code" or "coding" reply is treated as light_code (single small fix).
    if re.fullmatch(r"(code|coding|python|programming)[.!]*", t):
        return "light_code"
    return "unknown"


def classify(text, context_tokens, slot, loaded_id=None, timeout=60):
    host = slot.get("host", "127.0.0.1")
    base = f"http://{host}:{slot['port']}"
    t0 = time.perf_counter()
    model_id = loaded_id or slot_loaded_model(slot)[0]
    body = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Request: {text}\nContext tokens: {context_tokens}\nLabel:"},
        ],
        "temperature": 0,
        "max_tokens": 6,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    st, resp = http_json("POST", base + "/v1/chat/completions", body, timeout=timeout)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    if st != 200 or not isinstance(resp, dict):
        raise RuntimeError(f"slot model call failed HTTP {st}: {str(resp)[:400]}")
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message", {})
    reply = (msg.get("content") or "").strip()
    return {
        "model_id": model_id,
        "reply": reply[:120],
        "label": parse_label(reply),
        "reasoning_chars": len(msg.get("reasoning_content") or ""),
        "model_ms": ms,
        "http_status": st,
        "usage": resp.get("usage"),
        "timings": resp.get("timings"),
    }


def decide(prompt, ask_model=True, drafter_cfg=None, log=True):
    """Apply the §4.4 router rules to one request.

    prompt keys: tag, text, context_tokens, flags (dict: image, video, audio,
    memory_tool, translation), optional expected_* keys are ignored here.
    """
    if drafter_cfg is None:
        data, key, slot, drafting = load_drafter()
    else:
        data = drafter_cfg
        key = data["drafter"]["model"]
        slot = data["models"][key]
        drafting = data.get("drafting", {})
    tag = prompt.get("tag", "req")
    text = prompt.get("text", "")
    ctx = int(prompt.get("context_tokens", 0))
    flags = dict(prompt.get("flags") or {})
    ts = time.strftime("%Y-%m-%d %H:%M:%S")

    slot_info = {"model_key": key, "name": slot["name"], "port": slot["port"]}
    label = "not_called"
    if ask_model:
        try:
            c = classify(text, ctx, slot)
            slot_info.update(c)
            label = c["label"]
        except Exception as e:
            slot_info["error"] = f"{type(e).__name__}: {e}"
            label = "unknown"
    draft_default = drafting.get("mode", "off")

    def out(mode_key, rule, reason, drafting_choice="off", extra=None):
        m = dict(MODES[mode_key])
        res = {
            "tag": tag, "time": ts, "request_text": text[:300],
            "context_tokens": ctx, "flags": flags,
            "slot": slot_info, "slot_label": label,
            "mode": m["mode"], "mode_name": m["name"], "group": m["group"],
            "targets": m["targets"], "available": m["available"],
            "drafting": drafting_choice, "rule": rule, "reason": reason,
        }
        res["memory_service"] = dict(MEMORY_SERVICE)
        res["jspace_service"] = dict(JSPACE_SERVICE)
        res["graph_service"] = dict(GRAPH_SERVICE)
        if rule == "3":
            # Several tool flags set -> memory, then J-Space, then graph.
            selected, _sel_name, _sel_note = select_tool_service(flags)
            res["address"] = selected["address"]
            res["available"] = selected["available"]
        if "note" in m:
            res["note"] = m["note"]
        if extra:
            res.update(extra)
        if log:
            DECISIONS_LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(DECISIONS_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
        return res

    # Server rules first: deterministic limits that always win.
    if ctx > 262144:
        return out("over-limit", "server-max-262144",
                   f"server rule: context {ctx} > 262144 max of every roster model")
    if flags.get("audio"):
        return out("audio-sidecar", "7",
                   "rule 7: audio input needs Bubba 4.5B sidecar (Bubba 4B has vision, no audio)")
    if label == "translation" or flags.get("translation"):
        if ctx > 8192:
            # Translator tool only holds 8,192 tokens; server rule wins over rule 8.
            if ctx > 32768:
                return out("D", "11",
                           f"server rule: translation needs {ctx} tokens > 8192 translator limit; "
                           "rule 11 long context on main brain (Mode D)",
                           "off")
            return out("A", "8",
                       f"server rule: translation needs {ctx} tokens > 8192 translator limit; "
                       "default brain Mode A handles it instead",
                       draft_default)
        return out("translator", "8",
                   "rule 8: translation request -> Bubba Translator 7B tool (up to 8192 tokens)")
    if label == "heavy_coding":
        if ctx > 32768:
            return out("C", "5",
                       f"rule 5: heavy coding with context {ctx} > 32768 -> Ornith alone (Mode C)")
        return out("B", "4",
                   f"rule 4: heavy coding with context {ctx} <= 32768 -> Bubba 9B (Ornith) with 4B (Mode B)")
    if ctx > 32768:
        override = "" if label == "long_reading" else f"; server rule wins over slot pick {label!r}"
        return out("D", "11",
                   f"rule 11: context {ctx} > 32768 up to 256k -> Mode D (4B at 256k + slot model as router only{override})")
    # Short context (<= 32768): slot model label picks the path, default Mode A.
    if flags.get("memory_tool") or flags.get("jspace_tool") or flags.get("graph_tool"):
        svc_sel, svc_name, svc_note = select_tool_service(flags)
        target = f"{svc_name} {svc_sel['address']} available: {str(svc_sel['available']).lower()}{svc_note}"
        return out("A", "3",
                   "rule 3: memory/J-Space/graph tool request -> Bubba 4B calls the tool through the server; "
                   + target,
                   draft_default)
    if flags.get("image") or flags.get("video"):
        return out("A", "1",
                   "rule 1: default chat/vision request -> Bubba 4B + slot (Mode A)",
                   draft_default)
    if label == "long_output":
        gain = "on" if draft_default != "off" else "off"
        return out("A", "2",
                   f"rule 2: long output at short context -> Mode A with drafting {gain}",
                   draft_default)
    if label == "light_code":
        return out("A", "10",
                   "rule 10: light code repair <= 32k -> optional Coder 7B not installed; default Mode A",
                   draft_default)
    if label == "hard_reasoning":
        return out("A", "6",
                   "rule 6: hard reasoning -> default stays 4B (optional Reasoner 7B not installed; "
                   f"memory service available: {str(MEMORY_SERVICE['available']).lower()})",
                   draft_default)
    if label == "long_reading":
        return out("A", "1",
                   "rule 1: long reading up to 32k -> Mode A",
                   draft_default)
    if ask_model and label == "unknown":
        return out("A", "1",
                   f"rule 1: default -> Mode A (slot reply not understood: {slot_info.get('reply')!r})",
                   draft_default)
    return out("A", "1", "rule 1: default chat/planning -> Bubba 4B + slot (Mode A)", draft_default)


def main():
    ap = argparse.ArgumentParser(description="Bubba router decision (slot model + server rules)")
    ap.add_argument("--tag", default="cli")
    ap.add_argument("--text", default=None)
    ap.add_argument("--ctx-tokens", type=int, default=0)
    ap.add_argument("--flags", default="", help="comma list: image,video,audio,memory_tool,jspace_tool,graph_tool,translation")
    ap.add_argument("--prompt-file", default=None)
    ap.add_argument("--no-model", action="store_true")
    args = ap.parse_args()
    if args.prompt_file:
        data = json.loads(Path(args.prompt_file).read_text(encoding="utf-8"))
        entries = data.get("prompts", []) + data.get("extra_checks", [])
        hits = [e for e in entries if e.get("tag") == args.tag]
        if not hits:
            raise SystemExit(f"tag {args.tag!r} not in {args.prompt_file}")
        prompt = hits[0]
    else:
        prompt = {"tag": args.tag, "text": args.text or "", "context_tokens": args.ctx_tokens,
                  "flags": {k.strip(): True for k in args.flags.split(",") if k.strip()}}
    res = decide(prompt, ask_model=not args.no_model)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
