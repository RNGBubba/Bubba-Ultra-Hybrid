#!/usr/bin/env python3
"""Pass 138b: context limits per model and per Bubba Mode.

No model load, no GPU run. Limits are stored beside the model map under
website/data/model-sources/context-limits.json and mode-models.json, with
owner-only file permissions. Keys never go to logs.

Key forms:
  front:<app_id>                         one shipped front-door model
  local:<model_id>                       one user local GGUF in the registry
  endpoint:<base_url>/v1|<model_id>      one endpoint model

The maximum comes from a real scan:
  local GGUF  - trained context length in the GGUF metadata, clamped by what the
                bundled llama-server can load on this PC (--fit defaults read
                from `llama-server --help` build 13435: --fit-target 1024 MiB,
                --fit-ctx 4096);
  endpoint    - a real GET /v1/models, /props or /models/<id> probe;
  fallback    - a known spec only when the probe gives nothing (the name is
                stated in the source text), else None (unknown).
"""
import json
import re
import time
from pathlib import Path

import gguf_reader as gg
import model_sources as msrc

LIMITS_FILE = "context-limits.json"
MODES_FILE = "mode-models.json"
MIN_CONTEXT = 256
MAX_CONTEXT = 10_000_000
FIT_MARGIN_BYTES = 1024 * 1024 * 1024  # llama-server --fit-target default, 1024 MiB
FIT_MIN_CONTEXT = 4096                  # llama-server --fit-ctx default

# Known spec fallback, used only when an endpoint probe gives nothing.
# Source: real GGUF metadata read on this PC (qwen35.context_length = 262144 for
# Qwen3.5-0.8B/4B and Ornith-1.5-9B, read with scripts/gguf_reader.py).
KNOWN_SPEC = (
    ("qwen3.5", 262144, "known spec: Qwen3.5 GGUF metadata read on this PC"),
    ("ornith-1.5", 262144, "known spec: Ornith 1.5 GGUF metadata read on this PC"),
)

_CTX_KEYS = ("context_length", "max_model_len", "context_window", "max_context_length",
             "n_ctx_train", "n_ctx", "max_seq_len", "max_sequence_length")


def _dir(data_dir):
    return Path(data_dir) / "model-sources"


def _limits_path(data_dir):
    return _dir(data_dir) / LIMITS_FILE


def _modes_path(data_dir):
    return _dir(data_dir) / MODES_FILE


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def front_key(app_id):
    return "front:" + str(app_id or "").strip()


def local_key(model_id):
    return "local:" + str(model_id or "").strip()


def endpoint_key(base_url, model_id):
    try:
        base = msrc.normalize_base_url(base_url)
    except Exception:
        base = str(base_url or "").strip().rstrip("/").lower()
    return "endpoint:" + base + "|" + str(model_id or "").strip()


def valid_key(key):
    if not isinstance(key, str):
        return False
    k = key.strip()
    return 0 < len(k) <= 400 and (k.startswith("front:") or k.startswith("local:")
                                  or k.startswith("endpoint:"))


# ---------- limits store ----------

def load_limits(data_dir):
    """Return {key: {context, max, source, source_text, scanned}} (never raises)."""
    doc = msrc.read_json_file(_limits_path(data_dir), {})
    raw = doc.get("limits") if isinstance(doc, dict) else None
    out = {}
    if isinstance(raw, dict):
        for key, rec in raw.items():
            if not valid_key(key) or not isinstance(rec, dict):
                continue
            item = {}
            ctx = rec.get("context")
            if isinstance(ctx, int) and not isinstance(ctx, bool) and ctx > 0:
                item["context"] = ctx
            mx = rec.get("max")
            if isinstance(mx, int) and not isinstance(mx, bool) and mx > 0:
                item["max"] = mx
            for name in ("source", "source_text", "scanned"):
                if isinstance(rec.get(name), str):
                    item[name] = rec[name]
            if item:
                out[key] = item
    return out


def _write_limits(data_dir, limits):
    path = _limits_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"version": 1, "limits": limits}, indent=2, ensure_ascii=False) + "\n"
    msrc.atomic_write(path, text, owner_only=True)
    return path


def save_limit(data_dir, key, context, info=None):
    """Save one chosen context limit. context=None clears the saved limit."""
    if not valid_key(key):
        raise ValueError("key must start with front:, local: or endpoint:")
    key = key.strip()
    limits = load_limits(data_dir)
    rec = dict(limits.get(key) or {})
    if info:
        mx = info.get("max")
        if isinstance(mx, int) and not isinstance(mx, bool) and mx > 0:
            rec["max"] = mx
        for name in ("source", "source_text"):
            if isinstance(info.get(name), str) and info.get(name):
                rec[name] = info[name]
        rec["scanned"] = info.get("scanned") or _now()
    if context is None or context == "":
        rec.pop("context", None)
    else:
        if isinstance(context, bool) or not isinstance(context, int):
            raise ValueError("context must be a whole number")
        if context < MIN_CONTEXT or context > MAX_CONTEXT:
            raise ValueError(f"context must be between {MIN_CONTEXT} and {MAX_CONTEXT}")
        rec["context"] = int(context)
    if rec.get("context") is None and rec.get("max") is None:
        limits.pop(key, None)
    else:
        limits[key] = rec
    _write_limits(data_dir, limits)
    return rec


def get_limit(data_dir, key, default=None):
    rec = load_limits(data_dir).get(str(key or "").strip()) or {}
    ctx = rec.get("context")
    return ctx if isinstance(ctx, int) else default


def above_max_warning(context, max_value):
    """Plain warning when the user picks more than the scanned maximum."""
    if isinstance(context, int) and isinstance(max_value, int) and max_value > 0 and context > max_value:
        return (f"{context:,} is above the scanned maximum of {max_value:,}. "
                "It may fail or cut off on this machine; some setups can do more.")
    return ""


# ---------- scans ----------

def scan_gguf(path, free_mib=None, size_bytes=None):
    """Read the trained context from a real GGUF header and clamp to loadable memory.

    Returns {ok, max, trained, loadable, source, source_text, error?}.
    """
    try:
        hdr = gg.read_header(path)
    except Exception as e:
        return {"ok": False, "max": None, "source": "none",
                "source_text": "Could not read the GGUF metadata: " + str(e),
                "error": f"{type(e).__name__}: {e}"}
    trained = hdr.get("context_length")
    if not isinstance(trained, int) or trained <= 0:
        return {"ok": False, "max": None, "source": "none",
                "source_text": "The GGUF file does not state a context length.",
                "error": "context_length is missing in the GGUF metadata"}
    out = {"ok": True, "max": int(trained), "trained": int(trained), "loadable": None,
           "source": "gguf-metadata",
           "source_text": f"GGUF metadata: {trained:,} tokens trained"}
    if free_mib is None:
        return out
    try:
        weight_bytes = int(size_bytes or Path(path).stat().st_size)
    except Exception:
        weight_bytes = 0
    per_token = msrc.kv_cache_bytes(hdr, 1)
    if per_token <= 0:
        return out
    free_bytes = float(free_mib) * 1024 * 1024
    budget = free_bytes - weight_bytes - msrc.OVERHEAD_BYTES - FIT_MARGIN_BYTES
    if budget <= 0:
        fit_ctx = min(int(trained), FIT_MIN_CONTEXT)
    else:
        fit_ctx = min(int(trained), int(budget // per_token))
        fit_ctx = max(fit_ctx, min(int(trained), FIT_MIN_CONTEXT))
    out["loadable"] = int(fit_ctx)
    if fit_ctx < trained:
        out["max"] = int(fit_ctx)
        out["source"] = "gguf-metadata+vram"
        out["source_text"] = (f"GGUF metadata: {trained:,} tokens trained; about {fit_ctx:,} "
                              f"can load on this PC with {free_mib} MiB free")
    return out


def _as_positive_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, float) and value > 0 and value == int(value):
        return int(value)
    return None


def _ctx_from_object(obj):
    """Find a context number and field name in a model object from an endpoint."""
    if not isinstance(obj, dict):
        return None, ""
    for key in _CTX_KEYS:
        val = _as_positive_int(obj.get(key))
        if val:
            return val, key
    for sub in ("meta", "details", "model_info", "config"):
        child = obj.get(sub)
        if isinstance(child, dict):
            for key, raw in child.items():
                low = str(key).lower()
                if low in _CTX_KEYS or low.endswith(".context_length") or low.endswith(".n_ctx_train"):
                    val = _as_positive_int(raw)
                    if val:
                        return val, f"{sub}.{key}"
    return None, ""


def _ctx_from_models_body(body, model_id):
    items = []
    if isinstance(body, dict):
        for key in ("data", "models"):
            if isinstance(body.get(key), list):
                items = body[key]
                break
        if not items and isinstance(body.get("model"), dict):
            items = [body["model"]]
    elif isinstance(body, list):
        items = body
    match = None
    for it in items:
        if not isinstance(it, dict):
            continue
        mid = str(it.get("id") or it.get("model") or it.get("name") or "").strip()
        if model_id and mid == str(model_id).strip():
            match = it
            break
        if not model_id and not match:
            match = it
    if match is None and len(items) == 1 and isinstance(items[0], dict):
        match = items[0]
    if match is None:
        return None, ""
    return _ctx_from_object(match)


def known_spec_for(model_id):
    low = str(model_id or "").lower()
    for needle, ctx, text in KNOWN_SPEC:
        if needle in low:
            return ctx, text
    return None, ""


def probe_endpoint_context(base_url, model_id="", key="", http=None, timeout=5):
    """Ask an endpoint for its context maximum. Real requests, no guessing."""
    http = http or msrc._default_http
    try:
        base = msrc.normalize_base_url(base_url)
    except Exception as e:
        return {"ok": False, "max": None, "source": "none",
                "source_text": "The endpoint address could not be used: " + str(e), "error": str(e)}
    headers = {"Authorization": "Bearer " + key} if key else {}
    notes = []

    def _try(url, label):
        try:
            res = http("GET", url, None, timeout, headers)
        except Exception as e:
            notes.append(f"{label} failed: {type(e).__name__}")
            return None, ""
        if res.get("status") != 200 or res.get("body") is None:
            notes.append(f"{label} HTTP {res.get('status')}")
            return None, ""
        return res.get("body"), ""

    body = _try(base + "/models", "/models")[0]
    if body is not None:
        val, field = _ctx_from_models_body(body, model_id)
        if val:
            return {"ok": True, "max": val, "source": "endpoint-probe",
                    "source_text": f"Endpoint probe: GET /v1/models field {field}",
                    "probed": ["/models"]}
    root = base[:-3] if base.lower().endswith("/v1") else base
    body = _try(root + "/props", "/props")[0]
    if isinstance(body, dict):
        val, field = _ctx_from_object(body)
        if not val and isinstance(body.get("default_generation_settings"), dict):
            val, field = _ctx_from_object(body["default_generation_settings"])
        if val:
            return {"ok": True, "max": val, "source": "endpoint-probe",
                    "source_text": f"Endpoint probe: GET /props field {field}", "probed": ["/props"]}
    if model_id:
        from urllib.parse import quote
        body = _try(base + "/models/" + quote(str(model_id), safe=""), "/models/{id}")[0]
        if body is not None:
            val, field = _ctx_from_models_body(body, model_id)
            if not val:
                val, field = _ctx_from_object(body)
            if val:
                return {"ok": True, "max": val, "source": "endpoint-probe",
                        "source_text": f"Endpoint probe: GET /v1/models/{model_id} field {field}",
                        "probed": ["/models/{id}"]}
    known, ktext = known_spec_for(model_id)
    if known:
        return {"ok": True, "max": int(known), "source": "known-spec", "source_text": ktext,
                "probed": notes}
    return {"ok": False, "max": None, "source": "none",
            "source_text": "No maximum was found by the probe or the known list. "
                           "Enter your own value; it may fail or cut off.",
            "probed": notes}


def _shipped_entries(root):
    """Parse the tracked llama-swap config for shipped model ids, files and ctx sizes."""
    out = {}
    path = Path(root) / "config" / "llama-swap.yaml"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return out
    in_models = False
    cur = None
    for line in lines:
        if re.match(r"^models:\s*(#.*)?$", line):
            in_models = True
            continue
        if not in_models:
            continue
        if line and not line[0].isspace():
            break
        m = re.match(r"""^  (?:"([^"]+)"|'([^']+)'|([A-Za-z0-9_.\-]+)):\s*(?:#.*)?$""", line)
        if m:
            cur = m.group(1) or m.group(2) or m.group(3)
            out[cur] = {"id": cur, "file": "", "ctx": None}
            continue
        if cur:
            mm = re.search(r"--model\s+\"?([^\"\n]+)\"?", line)
            if mm:
                out[cur]["file"] = mm.group(1).strip().strip('"')
            mc = re.search(r"--ctx-size\s+(\d+)", line)
            if mc:
                out[cur]["ctx"] = int(mc.group(1))
    return out


def scan_shipped(root, app_id, free_mib=None):
    """Scan one shipped front-door model: GGUF metadata if the file is here, else shipped ctx."""
    entry = _shipped_entries(root).get(str(app_id or ""))
    if entry is None:
        return {"ok": False, "max": None, "source": "none",
                "source_text": f"{app_id} is not in config/llama-swap.yaml.", "error": "not in config"}
    file_rel = entry.get("file") or ""
    path = Path(root) / file_rel if file_rel and not Path(file_rel).is_absolute() else Path(file_rel)
    scanned = {"ok": False, "max": None, "source": "none", "source_text": ""}
    if file_rel and path.is_file():
        scanned = scan_gguf(path, free_mib=free_mib)
        if scanned.get("ok") and scanned.get("max"):
            shipped_ctx = entry.get("ctx")
            note = f"Shipped front-door value in config/llama-swap.yaml: {shipped_ctx}."
            scanned["source_text"] = scanned["source_text"] + ". " + note
            scanned["shipped_ctx"] = shipped_ctx
            return scanned
    if entry.get("ctx"):
        return {"ok": True, "max": int(entry["ctx"]), "source": "shipped-config",
                "source_text": (f"Shipped front-door value in config/llama-swap.yaml: {entry['ctx']}"
                                + ("" if not file_rel or path.is_file() else " (model file not on this PC)")),
                "shipped_ctx": int(entry["ctx"])}
    return {"ok": False, "max": None, "source": "none",
            "source_text": "The shipped config has no context value for this model."}


def scan_local(registry, model_id, free_mib=None):
    """Scan one user local GGUF model from the registry by model id."""
    rec = (registry or {}).get(str(model_id or ""))
    if not isinstance(rec, dict):
        return {"ok": False, "max": None, "source": "none",
                "source_text": f"Local model {model_id} is not in the registry.", "error": "missing"}
    path = rec.get("path")
    if not path or not Path(path).is_file():
        return {"ok": False, "max": None, "source": "none",
                "source_text": f"The model file for {model_id} was not found.", "error": "file missing"}
    return scan_gguf(path, free_mib=free_mib, size_bytes=rec.get("size_bytes"))


def registry_models(data_dir):
    doc = msrc.read_json_file(_dir(data_dir) / "registry.json", {})
    models = doc.get("models") if isinstance(doc, dict) else None
    return models if isinstance(models, dict) else {}


# ---------- Bubba Mode overrides ----------

def load_mode_overrides(data_dir):
    """Return {"A": {"model": str, "context": int}, ...} for saved mode rows only."""
    doc = msrc.read_json_file(_modes_path(data_dir), {})
    raw = doc.get("modes") if isinstance(doc, dict) else None
    out = {}
    if isinstance(raw, dict):
        for mid in ("A", "B", "C", "D"):
            rec = raw.get(mid)
            if not isinstance(rec, dict):
                continue
            item = {}
            if isinstance(rec.get("model"), str) and rec["model"].strip():
                item["model"] = rec["model"].strip()[:160]
            ctx = rec.get("context")
            if isinstance(ctx, int) and not isinstance(ctx, bool) and MIN_CONTEXT <= ctx <= MAX_CONTEXT:
                item["context"] = int(ctx)
            if item:
                out[mid] = item
    return out


def save_mode_overrides(data_dir, body):
    """Save model + context for modes A-D. body = {"modes": {"A": {model, context}, ...}}."""
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    rows = body.get("modes") if isinstance(body.get("modes"), dict) else body
    if not isinstance(rows, dict):
        raise ValueError("modes must be an object keyed by A, B, C or D")
    saved = load_mode_overrides(data_dir)
    for key, rec in rows.items():
        mid = str(key or "").strip().upper()
        if mid not in ("A", "B", "C", "D"):
            raise ValueError("mode must be A, B, C or D")
        if not isinstance(rec, dict):
            raise ValueError(f"mode {mid} must be an object with model and context")
        item = {}
        model = rec.get("model")
        if model not in (None, ""):
            if not isinstance(model, str) or not model.strip() or len(model.strip()) > 160:
                raise ValueError(f"mode {mid} model must be a short model id")
            item["model"] = model.strip()
        ctx = rec.get("context")
        if ctx not in (None, ""):
            if isinstance(ctx, bool) or not isinstance(ctx, int) or not (MIN_CONTEXT <= ctx <= MAX_CONTEXT):
                raise ValueError(f"mode {mid} context must be a whole number between {MIN_CONTEXT} and {MAX_CONTEXT}")
            item["context"] = int(ctx)
        if item:
            saved[mid] = item
        else:
            saved.pop(mid, None)
    path = _modes_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"version": 1, "modes": saved}, indent=2, ensure_ascii=False) + "\n"
    msrc.atomic_write(path, text, owner_only=True)
    return saved


# ---------- apply the window ----------

def window_budget(limit, max_tokens):
    """Return (prompt_chars, max_tokens) for an input+output window of `limit` tokens."""
    limit = int(limit)
    want_out = int(max_tokens or 0)
    reserve = min(want_out if want_out > 0 else max(64, limit // 4), max(64, limit // 4))
    reserve = max(64, reserve)
    prompt_tokens = max(1, limit - reserve)
    return prompt_tokens * 4, reserve


def apply_window(messages, limit, max_tokens):
    """Trim the message list to the chosen token window (chars / 4 estimate).

    System messages stay (clipped when needed), then the newest messages from the
    end. Memory, graph, J-Space and multi-pass tools are not changed here.
    Returns (messages, max_tokens, info).
    """
    msgs = list(messages or [])
    if not isinstance(limit, int) or limit <= 0:
        return msgs, max_tokens, {"applied": False}
    budget_chars, out_cap = window_budget(limit, max_tokens)
    new_max = int(min(int(max_tokens or out_cap), out_cap)) if max_tokens else out_cap
    new_max = max(64, new_max)
    system = [m for m in msgs if isinstance(m, dict) and m.get("role") == "system"]
    rest = [m for m in msgs if not (isinstance(m, dict) and m.get("role") == "system")]
    kept_system = []
    used = 0
    clipped = False
    for m in system:
        text = str(m.get("content") or "")
        room = max(0, budget_chars // 2 - used)
        if len(text) > room:
            if room > 0:
                item = dict(m)
                item["content"] = text[:room]
                clipped = True
                kept_system.append(item)
                used += room
            break
        kept_system.append(m)
        used += len(text)
    kept_rest = []
    for m in reversed(rest):
        text = str((m or {}).get("content") or "") if isinstance(m, dict) else ""
        if used + len(text) > budget_chars and kept_rest:
            break
        if used + len(text) > budget_chars and not kept_rest:
            item = dict(m)
            item["content"] = text[:max(0, budget_chars - used)]
            clipped = True
            kept_rest.insert(0, item)
            used += len(item["content"])
            break
        kept_rest.insert(0, m)
        used += len(text)
    out = kept_system + kept_rest
    trimmed = len(msgs) - len(out)
    return out, new_max, {"applied": True, "limit": int(limit), "trimmed": trimmed,
                          "clipped": clipped, "truncated_message": bool(trimmed or clipped),
                          "kept": len(out), "max_tokens": new_max}
