#!/usr/bin/env python3
"""Model sources (pass 131a): user GGUF models, endpoints, mapping, fit and errors.

Standard library only. No model is loaded and no GPU work is done.

What lives here:
  - user model llama-swap YAML fragments: one file per model in config/user-models,
    ids `user-<slug>-<short-hash>`, never reused for another model file;
  - llama-swap reload safety: ask GET /running first; never drop a running model
    without the caller passing unload_first=True;
  - GGUF fit estimate: weights + KV cache at the chosen context + 1 GB overhead,
    compared with free GPU memory when it can be read (else unknown);
  - endpoint records (name, base URL with or without /v1, model id, optional key)
    with keys kept in an owner-only local file, never returned in full, never
    logged; test connection saves reachable / key rejected / unreachable;
  - front-door mapping table app model id -> shipped | local llama-swap id |
    endpoint + model id, re-read on every resolve;
  - tool support flags and plain-word errors with raw text kept in details.
"""
import getpass
import hashlib
import json
import os
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import gguf_reader as gg

GIB = 1024 ** 3
OVERHEAD_BYTES = GIB  # about 1 GB
DEFAULT_CONTEXT_CAP = 8192
KV_BYTES_PER_VALUE = 1  # q8_0 cache (one byte per value)
USER_ID_PREFIX = "user-"
MAP_KIND_SHIPPED = "shipped"
MAP_KIND_LOCAL = "local"
MAP_KIND_ENDPOINT = "endpoint"
ENDPOINT_MODEL_PREFIX = "endpoint:"
OWNER_ONLY_MODE = 0o600


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def apply_owner_only(path):
    """Make one file readable and writable by the current user alone.

    POSIX: mode 0600. Windows: a real ACL through icacls (inheritance removed,
    one grant for the current user). Any failure raises; it is never swallowed.
    """
    path = Path(path)
    if os.name == "nt":
        user = os.environ.get("USERNAME") or ""
        if not user:
            try:
                user = getpass.getuser()
            except Exception:
                user = ""
        if not user:
            raise RuntimeError("could not find the current Windows user name for the key file ACL")
        # Pass 142w: remove inherited and explicit other-account ACEs, then grant only this user.
        # SIDs keep the command valid on non-English Windows installs.
        proc = subprocess.run(["icacls", str(path), "/inheritance:r",
                               "/remove:g", "*S-1-5-18", "*S-1-5-32-544", "*S-1-5-11",
                               "*S-1-5-32-545", "*S-1-1-0",
                               "/grant:r", f"{user}:F"],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"icacls could not set owner-only permissions on {path.name}: {msg}")
        return
    os.chmod(path, OWNER_ONLY_MODE)
    mode = os.stat(path).st_mode & 0o777
    if mode & 0o077:
        raise RuntimeError(f"{path.name} permissions are {oct(mode)}, not owner-only (0600)")


def owner_only_ok(path):
    """True only when the file exists and the current user alone can read it."""
    path = Path(path)
    if not path.is_file():
        return False
    if os.name == "nt":
        try:
            proc = subprocess.run(["icacls", str(path)], capture_output=True, text=True)
        except Exception:
            return False
        if proc.returncode != 0:
            return False
        out = (proc.stdout or "").lower()
        user = (os.environ.get("USERNAME") or "").lower()
        if not user:
            try:
                user = getpass.getuser().lower()
            except Exception:
                user = ""
        if not user or user not in out:
            return False
        # Any of these means another account (or inherited rights) can still read it.
        bad = ("everyone", "builtin\\users", "builtin\\administrators", "authenticated users",
               "nt authority\\", "(i)")
        if any(b in out for b in bad):
            return False
        return True
    return (os.stat(path).st_mode & 0o077) == 0


def atomic_write(path, text, owner_only=False):
    """Write text through a temp file, then swap it in.

    When owner_only is true the temp file gets owner-only permissions before the
    secret text is written, and the result is checked. Errors raise.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}-{secrets.token_hex(4)}")
    raw = text.encode("utf-8")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, OWNER_ONLY_MODE if owner_only else 0o666)
    try:
        if owner_only:
            apply_owner_only(tmp)
        with os.fdopen(fd, "wb") as fh:
            fd = None
            fh.write(raw)
        if owner_only and not owner_only_ok(tmp):
            raise RuntimeError(f"owner-only permissions could not be verified on the temp key file {tmp.name}")
        os.replace(str(tmp), str(path))
        if owner_only and not owner_only_ok(path):
            raise RuntimeError(f"owner-only permissions could not be verified on the key file {path.name}")
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except Exception:
                pass
        try:
            if tmp.exists():
                tmp.unlink()
        except Exception:
            pass
        raise


def read_json_file(path, default):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else default
    except Exception:
        return default


# ---------- plain-word errors ----------

PLAIN_ERRORS = {
    "stack_down": (
        "The local model service (llama-swap) is not running, so no model can answer.",
        "Start the stack with Start-Bubba.cmd, or open the 03 Models tab and press Start serving.",
    ),
    "model_missing": (
        "The model was not found on this PC or on its endpoint.",
        "Open the Model picker, choose Add Model at the bottom, and add the model file or endpoint.",
    ),
    "model_failed": (
        "The model failed to load.",
        "Check that the model file is in the models folder (run download-bubba.cmd), that the "
        "llama-swap slots are current (run python -B scripts/phase3_slot_config.py), and that "
        "it fits in GPU memory, then try again. Details has the raw message from the model server.",
    ),
    "port_in_use": (
        "The port on 127.0.0.1 is already in use by another program.",
        "Close the program that holds the port, or choose another port for that server, then try again.",
    ),
}


def source_presets():
    """Sources offered by the Add Model pop-up. Local servers try each URL in order."""
    return [
        {"id": "file", "label": "File on this PC (a GGUF)", "kind": "local", "base_url": "", "urls": []},
        {"id": "folder", "label": "Folder of GGUFs", "kind": "local", "base_url": "", "urls": []},
        {"id": "lm-studio", "label": "LM Studio (port 1234)", "kind": "endpoint",
         "base_url": "http://127.0.0.1:1234/v1", "urls": ["http://127.0.0.1:1234/v1"]},
        {"id": "ollama", "label": "Ollama (port 11434)", "kind": "endpoint",
         "base_url": "http://127.0.0.1:11434/v1", "urls": ["http://127.0.0.1:11434/v1"]},
        {"id": "llama-server", "label": "llama-server (try 9931 then 8080)", "kind": "endpoint",
         "base_url": "http://127.0.0.1:9931/v1",
         "urls": ["http://127.0.0.1:9931/v1", "http://127.0.0.1:8080/v1"]},
        {"id": "vllm", "label": "vLLM (port 8000)", "kind": "endpoint",
         "base_url": "http://127.0.0.1:8000/v1", "urls": ["http://127.0.0.1:8000/v1"]},
        {"id": "remote", "label": "Remote compatible API endpoint", "kind": "endpoint",
         "base_url": "", "urls": []},
    ]


def plain_error(kind, raw="", detail=""):
    """Return one plain-word error dict. raw is the unedited server text for Details."""
    cause, next_step = PLAIN_ERRORS.get(kind, PLAIN_ERRORS["model_failed"])
    raw_text = str(raw or detail or "").strip()
    msg = cause if not detail else f"{cause} {detail}"
    return {"ok": False, "error": msg, "error_kind": kind, "next_step": next_step,
            "details": raw_text}


def plain_error_text(kind, raw="", detail=""):
    d = plain_error(kind, raw, detail)
    return (d["error"] + " " + d["next_step"]).strip()


# ---------- fit estimate ----------

def kv_cache_bytes(header, context):
    """KV cache size for q8_0 K and V caches: 2 * layers * kv heads * head dim * ctx * 1 byte."""
    layers = header.get("block_count")
    heads = header.get("head_count_kv") or header.get("head_count")
    head_count = header.get("head_count")
    emb = header.get("embedding_length")
    if not layers or not heads:
        return 0
    if emb and head_count:
        head_dim = max(1, int(emb) // int(head_count))
    else:
        head_dim = 128
    return 2 * int(layers) * int(heads) * int(head_dim) * int(context) * KV_BYTES_PER_VALUE


def default_context(trained):
    """Default context is the smaller of the trained context and 8192."""
    if isinstance(trained, int) and trained > 0:
        return min(int(trained), DEFAULT_CONTEXT_CAP)
    return DEFAULT_CONTEXT_CAP


def fit_estimate(size_bytes, header, context, free_mib=None):
    """Return the fit pill: fits, may be slow, will not fit, or unknown.

    Warn only: nothing here blocks a model from being added.
    """
    context = int(context or default_context(header.get("context_length")))
    weights = int(size_bytes or header.get("size_bytes") or 0)
    kv = kv_cache_bytes(header, context)
    need = weights + kv + OVERHEAD_BYTES
    out = {
        "context": context, "weights_gb": round(weights / GIB, 2),
        "kv_gb": round(kv / GIB, 2), "overhead_gb": round(OVERHEAD_BYTES / GIB, 2),
        "need_gb": round(need / GIB, 2),
        "free_gpu_gb": round(float(free_mib) / 1024.0, 2) if free_mib is not None else None,
        "pill": "unknown", "text": "Memory size unknown on this PC.",
    }
    if free_mib is None:
        out["text"] = (f"Needs about {out['need_gb']} GB at {context} context. "
                       "Free GPU memory could not be read, so fit is unknown.")
        return out
    free_bytes = float(free_mib) * 1024 * 1024
    if need <= 0.85 * free_bytes:
        out["pill"] = "fits"
        out["text"] = f"Fits: needs about {out['need_gb']} GB of {out['free_gpu_gb']} GB free."
    elif need <= free_bytes:
        out["pill"] = "may-be-slow"
        out["text"] = (f"May be slow: needs about {out['need_gb']} GB of {out['free_gpu_gb']} GB free "
                       "and leaves little room.")
    else:
        out["pill"] = "will-not-fit"
        out["text"] = (f"Will not fit: needs about {out['need_gb']} GB but only "
                       f"{out['free_gpu_gb']} GB is free. It may run slowly with CPU offload.")
    return out


def read_free_gpu_mib(timeout=4):
    """Read free GPU memory in MiB from nvidia-smi, or None when it cannot be read."""
    try:
        import subprocess
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            text=True, stderr=subprocess.STDOUT, timeout=timeout).strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        used, total = int(float(parts[0])), int(float(parts[1]))
        return max(0, total - used)
    except Exception:
        return None


# ---------- ids and YAML fragments ----------

def slugify(name, max_len=24):
    s = str(name or "").lower()
    s = Path(s).stem if s.endswith(".gguf") else s
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"-+", "-", s)
    s = s[:max_len].strip("-")
    return s or "model"


def yaml_path(value):
    p = Path(str(value))
    if not p.is_absolute():
        p = p.resolve()
    return p.resolve().as_posix()


def check_yaml_text(kind, value):
    """Reject text that cannot sit safely in a one-line YAML/command value."""
    s = str(value)
    if any(ch in s for ch in ("\x00", "\n", "\r")):
        raise ValueError(f"{kind} must not contain a newline or null character")
    return s


def yaml_quote(value):
    """Emit one YAML double-quoted scalar with every special character escaped."""
    s = str(value)
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif o < 0x20 or o == 0x7f:
            out.append("\\x%02x" % o)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def yaml_name(value):
    """One-line model name: newlines become spaces, then YAML quoting handles the rest."""
    return " ".join(str(value).replace("\r", " ").replace("\n", " ").split())


def cmd_arg(value):
    """Quote one command-line argument for the llama-swap cmd block (no newlines)."""
    s = check_yaml_text("command argument", value)
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def fragment_text(entry, llama_server):
    """Build the llama-swap YAML fragment for one user model.

    Fixed command template from the research:
      llama-server --host 127.0.0.1 --port ${PORT} -m "<path>" -c <ctx> -ngl 99
        -fa on -ctk q8_0 -ctv q8_0 [--mmproj "<path>"] [--jinja]
    """
    mid = entry["id"]
    alias = cmd_arg(mid)
    lines = [
        "# BubbaAI user model fragment. One model per file. Written by the 03 Models page.",
        "# Not tracked in git; the key is never stored here.",
        "models:",
        f"  {yaml_quote(mid)}:",
        f"    name: {yaml_quote(yaml_name(entry.get('name') or mid))}",
        "    cmd: |",
        f"      {cmd_arg(yaml_path(llama_server))}",
        "      --host 127.0.0.1",
        "      --port ${PORT}",
        f"      --model {cmd_arg(yaml_path(entry['path']))}",
        f"      --alias {alias}",
        f"      --ctx-size {int(entry['context'])}",
        "      --n-gpu-layers 99",
        "      -fa on",
        "      -ctk q8_0",
        "      -ctv q8_0",
    ]
    if entry.get("tools", True):
        lines.append("      --jinja")
    if entry.get("mmproj"):
        lines.append(f"      --mmproj {cmd_arg(yaml_path(entry['mmproj']))}")
    lines.append("    proxy: http://127.0.0.1:${PORT}")
    return "\n".join(lines) + "\n"


# ---------- endpoints ----------

def normalize_base_url(base_url):
    """Accept base URL with or without /v1; return it with one trailing /v1."""
    raw = str(base_url or "").strip().rstrip("/")
    if not raw:
        return ""
    low = raw.lower()
    if not (low.startswith("http://") or low.startswith("https://")):
        raise ValueError("base URL must start with http:// or https://")
    if len(raw) > 500:
        raise ValueError("base URL is too long")
    parts = urlsplit(raw)
    if not parts.hostname:
        raise ValueError("base URL must name a host")
    path = parts.path.rstrip("/")
    if not path.lower().endswith("/v1"):
        path = path + "/v1"
    if parts.query or parts.fragment:
        raise ValueError("base URL must not have a query or fragment")
    out = f"{parts.scheme}://{parts.netloc}{path}"
    return out


def endpoint_models_url(base_url):
    return normalize_base_url(base_url) + "/models"


def endpoint_chat_url(base_url):
    return normalize_base_url(base_url) + "/chat/completions"


def keys_file_for(endpoints_dir):
    return Path(endpoints_dir) / "endpoint-keys.json"


def load_keys(endpoints_dir):
    data = read_json_file(keys_file_for(endpoints_dir), {})
    keys = data.get("keys")
    return keys if isinstance(keys, dict) else {}


def save_keys(endpoints_dir, keys):
    atomic_write(keys_file_for(endpoints_dir),
                 json.dumps({"version": 1, "keys": keys}, indent=2) + "\n",
                 owner_only=True)


def load_endpoints(endpoints_dir):
    """Load endpoint records and merge keys from the owner-only key file.

    endpoints.json never holds the key text. Its "key" field is always "".
    """
    path = Path(endpoints_dir) / "endpoints.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    rows = data.get("endpoints") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return []
    keys = load_keys(endpoints_dir)
    out = []
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not r["id"]:
            continue
        rec = dict(r)
        rec["key"] = str(keys.get(rec["id"]) or rec.get("key") or "")
        out.append(rec)
    return out


def save_endpoints(endpoints_dir, rows):
    """Save records with the key text moved to the owner-only key file."""
    endpoints_dir = Path(endpoints_dir)
    public_rows = []
    keys = {}
    for r in rows:
        rec = dict(r)
        key = str(rec.pop("key", "") or "")
        if key:
            keys[rec["id"]] = key
        rec["key"] = ""
        rec.pop("key_hint", None)
        public_rows.append(rec)
    save_keys(endpoints_dir, keys)
    atomic_write(endpoints_dir / "endpoints.json",
                 json.dumps({"version": 1, "endpoints": public_rows}, indent=2, ensure_ascii=False) + "\n")


def key_hint(key):
    key = str(key or "")
    if not key:
        return ""
    return ("..." + key[-4:]) if len(key) >= 4 else "set"


def public_endpoint(rec):
    key = str(rec.get("key") or "")
    models = list(rec.get("models") or [])
    model_id = str(rec.get("model_id") or (models[0] if models else "") or "")
    return {
        "id": rec.get("id"), "name": rec.get("name") or rec.get("id"),
        "base_url": rec.get("base_url") or "", "has_key": bool(key),
        "key_hint": key_hint(key), "models": models, "model_id": model_id,
        "status": rec.get("status") or "untested",
        "tools": rec.get("tools") or "unknown",
        "tools_manual": bool(rec.get("tools_manual")),
        "tools_probe": rec.get("tools_probe"),
        "status_text": rec.get("status_text") or "",
    }


HTTP_JSON_MAX_BYTES = 8 * 1024 * 1024


def _default_http(method, url, body=None, timeout=5, headers=None):
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(HTTP_JSON_MAX_BYTES + 1)
            if len(raw) > HTTP_JSON_MAX_BYTES:
                raise ValueError(f"reply is larger than the {HTTP_JSON_MAX_BYTES // (1024 * 1024)} MB limit")
            status = r.status
    except urllib.error.HTTPError as e:
        try:
            raw = e.read(HTTP_JSON_MAX_BYTES + 1)
            if len(raw) > HTTP_JSON_MAX_BYTES:
                raw = b""
        except Exception:
            raw = b""
        status = e.code
    except Exception as e:
        return {"status": None, "body": None, "error": f"{type(e).__name__}: {e}"}
    try:
        parsed = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        parsed = raw.decode("utf-8", errors="replace")
    return {"status": status, "body": parsed, "error": None}


def test_endpoint(base_url, key="", model_id="", http=None, timeout=5):
    """Call GET <base>/v1/models with a short timeout and classify the result.

    Status is reachable, key_rejected or unreachable. The key is never returned.
    """
    http = http or _default_http
    try:
        base = normalize_base_url(base_url)
    except ValueError as e:
        return {"ok": False, "status": "unreachable", "error": str(e),
                "status_text": "Unreachable: " + str(e), "models": []}
    headers = {"Authorization": "Bearer " + key} if key else {}
    res = http("GET", base + "/models", None, timeout, headers)
    status = res.get("status")
    if status == 200:
        ids = []
        body = res.get("body")
        if isinstance(body, dict):
            for m in (body.get("data") or body.get("models") or []):
                if isinstance(m, dict) and m.get("id"):
                    mid = str(m["id"]).strip()
                    if mid and mid not in ids:
                        ids.append(mid)
                elif isinstance(m, str) and m.strip() and m.strip() not in ids:
                    ids.append(m.strip())
        return {"ok": True, "status": "reachable", "models": ids,
                "status_text": f"Reachable. {len(ids)} model(s) listed.",
                "model_found": (not model_id) or (str(model_id) in ids) if ids else None}
    if status in (401, 403):
        return {"ok": False, "status": "key_rejected", "models": [],
                "status_text": "Key rejected: the server refused the API key (HTTP %s)." % status,
                "raw": _raw_body(res.get("body"))}
    if status is None:
        return {"ok": False, "status": "unreachable", "models": [],
                "status_text": "Unreachable: the server did not answer. Check that it is running "
                               "and that the address and port are right.",
                "raw": str(res.get("error") or "")}
    return {"ok": False, "status": "unreachable", "models": [],
            "status_text": f"Unreachable: the server answered HTTP {status}.",
            "raw": _raw_body(res.get("body"))}


def _raw_body(body):
    try:
        return json.dumps(body, ensure_ascii=False)[:2000]
    except Exception:
        return str(body)[:2000]


DUMMY_TOOL = {
    "type": "function",
    "function": {
        "name": "bubba_probe",
        "description": "Connection probe tool. Do not call it.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string", "description": "Ignored"}}},
    },
}


def probe_tools(base_url, model_id, key="", http=None, timeout=10):
    """One-time probe for tool support: send one dummy tool, read the answer.

    Returns yes, no or unknown. A 400 that mentions tools means no.
    """
    http = http or _default_http
    try:
        url = endpoint_chat_url(base_url)
    except ValueError:
        return "unknown"
    headers = {"Authorization": "Bearer " + key} if key else {}
    payload = {
        "model": str(model_id or ""),
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "tools": [DUMMY_TOOL], "tool_choice": "auto",
        "max_tokens": 8, "temperature": 0, "stream": False,
    }
    res = http("POST", url, payload, timeout, headers)
    status = res.get("status")
    if status == 200:
        return "yes"
    body_text = _raw_body(res.get("body")).lower() if res.get("body") is not None else ""
    if status == 400 and ("tool" in body_text or "function" in body_text):
        return "no"
    if status in (400, 422, 404, 405):
        return "unknown"
    return "unknown"


# ---------- model sources store ----------

class ReloadNeeded(Exception):
    """Raised when a model is loaded and the caller did not allow unloading it first."""

    def __init__(self, running):
        super().__init__("a model is loaded in llama-swap; a reload would stop it")
        self.running = list(running)


class ReloadUnsafe(Exception):
    """Raised when the site could not confirm the running state, so it will not write."""

    def __init__(self, reason):
        super().__init__("could not confirm whether a model is running: " + str(reason))
        self.reason = str(reason or "no answer")


class ModelSources:
    def __init__(self, root, config_dir, data_dir, llama_server=None,
                 swap_base="http://127.0.0.1:8080", http=None, free_gpu_mib=None,
                 swap_headers=None):
        self.root = Path(root)
        self.config_dir = Path(config_dir)
        self.data_dir = Path(data_dir)
        self.fragments_dir = self.config_dir / "user-models"
        self.store_dir = self.data_dir / "model-sources"
        self.registry_file = self.store_dir / "registry.json"
        self.map_file = self.store_dir / "model-map.json"
        self.endpoints_dir = self.data_dir / "endpoints"
        self.swap_base = str(swap_base).rstrip("/")
        self.llama_server = Path(llama_server) if llama_server else (
            self.root / "tools" / "llama.cpp" / "b13435" / "llama-server.exe")
        self.http = http or _default_http
        self._free_gpu_mib = free_gpu_mib
        self.swap_headers = swap_headers or (lambda: {})

    # ----- registry -----

    def _load_registry(self):
        data = read_json_file(self.registry_file, {})
        used = data.get("used_ids") if isinstance(data.get("used_ids"), dict) else {}
        models = data.get("models") if isinstance(data.get("models"), dict) else {}
        return {"version": 1, "used_ids": used, "models": models}

    def _save_registry(self, reg):
        atomic_write(self.registry_file, json.dumps(reg, indent=2, ensure_ascii=False) + "\n")

    def list_local(self):
        reg = self._load_registry()
        rows = []
        for mid, rec in sorted(reg["models"].items(), key=lambda kv: kv[1].get("created", "")):
            row = dict(rec)
            row["ok"] = True
            rows.append(row)
        return rows

    def get_local(self, model_id):
        return self._load_registry()["models"].get(model_id)

    def _unique_id(self, slug, path):
        """user-<slug>-<short-hash>, never reused for a different model file."""
        reg = self._load_registry()
        real = os.path.normcase(os.path.realpath(str(path)))
        used = reg["used_ids"]
        # Same resolved path keeps the id it already got (if it is still a valid id).
        for mid, src in used.items():
            if src == real and mid.startswith(USER_ID_PREFIX):
                return mid
        salt = 0
        while True:
            seed = real if salt == 0 else f"{real}|{salt}"
            h = hashlib.sha256(seed.encode("utf-8", errors="replace")).hexdigest()[:8]
            mid = f"{USER_ID_PREFIX}{slug}-{h}"
            if mid not in used:
                used[mid] = real
                self._save_registry(reg)
                return mid
            salt += 1

    # ----- llama-swap running state and reload -----

    def running_models(self):
        """Ask llama-swap GET /running. Returns {online, confirmed, running, error}.

        confirmed is True only for a 200 answer with a running list. Any error,
        timeout or odd shape gives confirmed False, so callers fail safe.
        """
        res = self.http("GET", self.swap_base + "/running", None, 1.5, self.swap_headers())
        status = res.get("status")
        body = res.get("body")
        if status == 200 and isinstance(body, dict) and isinstance(body.get("running"), list):
            ids = []
            for row in body["running"]:
                if isinstance(row, dict):
                    mid = row.get("model") or row.get("id") or row.get("name")
                    if mid:
                        ids.append(str(mid))
                elif isinstance(row, str):
                    ids.append(row)
            return {"online": True, "confirmed": True, "running": ids, "error": None}
        if status is None:
            err = str(res.get("error") or "no answer")
            return {"online": False, "confirmed": False, "running": [], "error": err}
        return {"online": False, "confirmed": False, "running": [],
                "error": f"unexpected /running answer (HTTP {status})"}

    def unload_all(self):
        hd = self.swap_headers()
        res = self.http("POST", self.swap_base + "/api/models/unload", None, 15, hd)
        status = res.get("status")
        if status != 200:
            return {"ok": False, "status": status, "error": str(res.get("error") or f"HTTP {status}")}
        return {"ok": True, "status": status, "body": res.get("body")}

    # ----- fit -----

    def free_gpu_mib(self):
        if callable(self._free_gpu_mib):
            try:
                return self._free_gpu_mib()
            except Exception:
                return None
        if self._free_gpu_mib is not None:
            return self._free_gpu_mib
        return read_free_gpu_mib()

    # ----- local model add/remove -----

    def add_local(self, body):
        """Add one GGUF chat model as a llama-swap YAML fragment.

        body: path, optional name, context, tools (bool), mmproj, unload_first (bool).
        Raises ReloadNeeded when a model is loaded and unload_first is not true.
        """
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        raw_path = str(body.get("path") or "").strip().strip('"')
        if not raw_path:
            raise ValueError("a model file path is required")
        check_yaml_text("the model file path", raw_path)
        path = Path(raw_path)
        if not path.is_file():
            err = plain_error("model_missing", f"file not found: {raw_path}")
            raise ValueError(err["error"] + " " + err["next_step"])
        if path.suffix.lower() != ".gguf":
            raise ValueError("the model file must end in .gguf")
        path = gg.first_shard_path(path.resolve())
        if gg.is_mmproj_name(path):
            raise ValueError("this file is a vision projector (mmproj). Add it with its chat model instead.")
        header = gg.read_header(path)
        if not header.get("ok"):
            raise ValueError("the GGUF header could not be read: " + str(header.get("error") or "bad file"))
        if header.get("architecture") in gg.VISION_ARCHS:
            raise ValueError("this GGUF file is a vision projector (clip/mtmd), not a chat model.")
        trained = header.get("context_length")
        ctx_in = body.get("context")
        if ctx_in in (None, ""):
            context = default_context(trained)
        else:
            if isinstance(ctx_in, bool):
                raise ValueError("context must be a whole number")
            try:
                context = int(ctx_in)
            except Exception:
                raise ValueError("context must be a whole number")
            if context < 256 or context > 1048576:
                raise ValueError("context must be between 256 and 1048576")
            if isinstance(trained, int) and trained > 0 and context > trained:
                raise ValueError(f"context {context} is above the trained context {trained} of this model")
        tools = body.get("tools", True)
        if not isinstance(tools, bool):
            raise ValueError("tools must be true or false")
        mmproj = None
        mm_raw = body.get("mmproj")
        if isinstance(mm_raw, str) and mm_raw.strip():
            check_yaml_text("the vision projector path", mm_raw.strip().strip('"'))
            mp = Path(mm_raw.strip().strip('"'))
            if not mp.is_file():
                raise ValueError(f"vision projector file not found: {mm_raw}")
            mmproj = str(mp.resolve())
        name = yaml_name(str(body.get("name") or "").strip() or path.stem)
        if "\x00" in name:
            raise ValueError("model name must not contain a null character")
        if len(name) > 120:
            raise ValueError("model name must be at most 120 characters")
        slug = slugify(body.get("slug") or path.stem)
        real = os.path.realpath(str(path))
        reg = self._load_registry()
        # Same model file already added: return the existing entry.
        for mid, rec in reg["models"].items():
            if os.path.normcase(os.path.realpath(str(rec.get("path") or ""))) == os.path.normcase(real) \
                    and int(rec.get("context") or 0) == context:
                row = dict(rec)
                row["ok"] = True
                row["already_added"] = True
                row["fit"] = fit_estimate(header.get("size_bytes"), header, context, self.free_gpu_mib())
                row["fit_pill"] = row["fit"]["pill"]
                return row
        # Reload safety: ask the running state first. Never drop a running model silently,
        # and fail safe (refuse to write) when the running state cannot be confirmed.
        state = self.running_models()
        if not state.get("confirmed"):
            raise ReloadUnsafe(state.get("error") or "no answer from llama-swap /running")
        if state["running"] and not bool(body.get("unload_first")):
            raise ReloadNeeded(state["running"])
        if state["running"] and bool(body.get("unload_first")):
            un = self.unload_all()
            if not un.get("ok"):
                raise ValueError("could not unload the running model first: " + str(un.get("error")))
        mid = self._unique_id(slug, path)
        entry = {
            "id": mid, "name": name, "path": str(path),
            "mmproj": mmproj, "context": context, "tools": tools,
            "architecture": header.get("architecture"), "quant": header.get("quant"),
            "size_bytes": header.get("size_bytes"), "params": header.get("params"),
            "block_count": header.get("block_count"), "head_count": header.get("head_count"),
            "head_count_kv": header.get("head_count_kv"),
            "embedding_length": header.get("embedding_length"),
            "trained_context": trained, "created": now_iso(),
        }
        text = fragment_text(entry, self.llama_server)
        frag = self.fragments_dir / f"{mid}.yaml"
        atomic_write(frag, text)
        entry["fragment"] = str(frag)
        reg = self._load_registry()
        reg["used_ids"][mid] = os.path.normcase(os.path.realpath(str(path)))
        reg["models"][mid] = entry
        self._save_registry(reg)
        fit = fit_estimate(header.get("size_bytes"), header, context, self.free_gpu_mib())
        row = dict(entry)
        row.update({"ok": True, "already_added": False, "fit": fit, "fit_pill": fit["pill"],
                    "unloaded_first": bool(state["running"])})
        return row

    def remove_local(self, model_id):
        mid = str(model_id or "").strip()
        if not mid.startswith(USER_ID_PREFIX):
            raise ValueError("only user models can be removed here")
        reg = self._load_registry()
        if mid not in reg["models"]:
            raise ValueError(f"user model {mid!r} was not found")
        frag = self.fragments_dir / f"{mid}.yaml"
        try:
            if frag.is_file():
                frag.unlink()
        except Exception:
            pass
        reg["models"].pop(mid, None)
        # used_ids keeps the id tied to its path forever, so the id is never reused.
        self._save_registry(reg)
        return {"ok": True, "removed": mid}

    # ----- endpoints -----

    def list_endpoints(self):
        rows = load_endpoints(self.endpoints_dir)
        return {"endpoints": [public_endpoint(r) for r in rows]}

    # ----- front-door mapping -----

    def read_map(self):
        data = read_json_file(self.map_file, {})
        m = data.get("map") if isinstance(data.get("map"), dict) else {}
        return {str(k): v for k, v in m.items() if isinstance(v, dict)}

    def save_map(self, body):
        """Save one mapping row: {app_id, kind, model, endpoint_id}."""
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        app_id = str(body.get("app_id") or body.get("app_model_id") or "").strip()
        if not app_id:
            raise ValueError("app_id is required")
        kind = str(body.get("kind") or "").strip().lower()
        if kind not in (MAP_KIND_SHIPPED, MAP_KIND_LOCAL, MAP_KIND_ENDPOINT):
            raise ValueError("kind must be shipped, local or endpoint")
        target = {"kind": kind}
        if kind == MAP_KIND_SHIPPED:
            target["model"] = app_id
        elif kind == MAP_KIND_LOCAL:
            mid = str(body.get("model") or body.get("local_id") or "").strip()
            if not mid:
                raise ValueError("a local model id is required")
            rec = self.get_local(mid)
            if rec is None:
                raise ValueError(f"local model {mid!r} was not found")
            rec_path = str(rec.get("path") or "")
            if not rec_path or not Path(rec_path).is_file():
                raise ValueError(
                    f"The model file for local model {mid!r} was not found on this PC. "
                    "Add the model again or pick another one.")
            target["model"] = mid
        else:
            eid = str(body.get("endpoint_id") or "").strip()
            mid = str(body.get("model") or body.get("model_id") or "").strip()
            rows = load_endpoints(self.endpoints_dir)
            rec = next((r for r in rows if r["id"] == eid), None)
            if rec is None:
                raise ValueError(f"endpoint {eid!r} was not found")
            if not mid:
                mid = str(rec.get("model_id") or (rec.get("models") or [""])[0] or "").strip()
            if not mid:
                raise ValueError("an endpoint model id is required")
            target["endpoint_id"] = eid
            target["model"] = mid
        with_map = self.read_map()
        with_map[app_id] = target
        atomic_write(self.map_file, json.dumps(
            {"version": 1, "map": with_map, "updated": now_iso()},
            indent=2, ensure_ascii=False) + "\n")
        return {"ok": True, "map": with_map, "row": {"app_id": app_id, **target}}

    def clear_map(self, app_id):
        app_id = str(app_id or "").strip()
        with_map = self.read_map()
        with_map.pop(app_id, None)
        atomic_write(self.map_file, json.dumps(
            {"version": 1, "map": with_map, "updated": now_iso()},
            indent=2, ensure_ascii=False) + "\n")
        return {"ok": True, "map": with_map}

    def resolve(self, app_model_id, shipped_ids=None):
        """One resolver: app model id -> shipped | local llama-swap id | endpoint + model id.

        Re-reads the mapping file on every call, so a change needs no restart.
        Raises ValueError with a plain message when the target is missing.
        """
        app_id = str(app_model_id or "").strip()
        mapping = self.read_map()
        row = mapping.get(app_id)
        if not row or row.get("kind") in (None, "", MAP_KIND_SHIPPED):
            if shipped_ids is not None and app_id not in shipped_ids:
                err = plain_error("model_missing", f"model {app_id!r} was not found")
                raise ValueError(err["error"] + " " + err["next_step"])
            return {"kind": "shipped", "model": app_id, "app_model_id": app_id}
        kind = str(row.get("kind") or "").lower()
        if kind == MAP_KIND_LOCAL:
            mid = str(row.get("model") or "").strip()
            if not mid:
                raise ValueError(plain_error_text("model_missing", f"mapping for {app_id!r} has no local model"))
            rec = self.get_local(mid)
            if rec is None:
                raise ValueError(plain_error_text(
                    "model_missing", f"local model {mid!r} for {app_id!r} is gone",
                    f"The model mapped to {app_id} is no longer added."))
            rec_path = str(rec.get("path") or "")
            if not rec_path or not Path(rec_path).is_file():
                raise ValueError(plain_error_text(
                    "model_missing", f"file for local model {mid!r} mapped to {app_id!r} is missing",
                    f"The model file mapped to {app_id} was not found on this PC. Add the model again or pick another one."))
            return {"kind": "local", "model": mid, "app_model_id": app_id, "mapped": True}
        if kind == MAP_KIND_ENDPOINT:
            eid = str(row.get("endpoint_id") or "").strip()
            mid = str(row.get("model") or "").strip()
            rows = load_endpoints(self.endpoints_dir)
            rec = next((r for r in rows if r["id"] == eid), None)
            if rec is None:
                raise ValueError(plain_error_text(
                    "model_missing", f"endpoint {eid!r} for {app_id!r} is gone",
                    f"The endpoint mapped to {app_id} is no longer saved."))
            if not mid:
                mid = str(rec.get("model_id") or (rec.get("models") or [""])[0] or "").strip()
            if not mid:
                raise ValueError(plain_error_text("model_missing", f"endpoint {eid!r} has no model id"))
            return {"kind": "endpoint", "model": mid, "endpoint": rec,
                    "endpoint_id": eid, "endpoint_name": rec.get("name") or eid,
                    "app_model_id": app_id, "mapped": True}
        raise ValueError(plain_error_text("model_failed", f"unknown mapping kind {kind!r}"))


def wrap_choice(choice, swap_url=None):
    """Turn a resolver result into the model_choice shape the website service uses."""
    kind = choice.get("kind")
    if kind == "endpoint":
        return {"kind": "endpoint", "model": choice["model"],
                "endpoint": choice["endpoint"],
                "endpoint_id": choice.get("endpoint_id"),
                "endpoint_name": choice.get("endpoint_name"),
                "app_model_id": choice.get("app_model_id")}
    return {"kind": "local", "model": choice.get("model"),
            "mapped": bool(choice.get("mapped")),
            "app_model_id": choice.get("app_model_id")}


# ---------- tool support ----------

def function_calling_flag(model_item):
    """Read the capability flag from a /v1/models entry (llama-swap / llama-server).

    Returns True, False or None when the server did not say.
    """
    if not isinstance(model_item, dict):
        return None
    caps = model_item.get("capabilities")
    if isinstance(caps, dict) and "function_calling" in caps:
        return bool(caps.get("function_calling"))
    for key in ("function_calling", "supports_tools", "tools"):
        if key in model_item and isinstance(model_item[key], bool):
            return bool(model_item[key])
    meta = model_item.get("meta")
    if isinstance(meta, dict) and isinstance(meta.get("capabilities"), dict):
        if "function_calling" in meta["capabilities"]:
            return bool(meta["capabilities"]["function_calling"])
    return None


def tool_support(choice, llama_models=None, local_flag=None):
    """Return {can_use_tools: True|False|None, source, note} for one resolved model.

    Our own models and llama-swap: read capabilities.function_calling from /v1/models.
    A local user GGUF also has its own Tools flag (local_flag), which is checked first.
    Endpoint: manual yes/no first, then the one-time probe result, else None (unknown).
    """
    kind = choice.get("kind")
    if kind == "endpoint":
        rec = choice.get("endpoint") or {}
        if rec.get("tools_manual") and str(rec.get("tools")) in ("yes", "no"):
            return {"can_use_tools": rec["tools"] == "yes", "source": "manual",
                    "note": "Tool support is set by you for this endpoint."}
        probe = rec.get("tools_probe") or rec.get("tools_supported")
        if probe in ("yes", True):
            return {"can_use_tools": True, "source": "probe", "note": ""}
        if probe in ("no", False):
            return {"can_use_tools": False, "source": "probe",
                    "note": "This model cannot call tools. Tool use was turned off for this reply."}
        return {"can_use_tools": None, "source": "unknown", "note": ""}
    if local_flag is False:
        return {"can_use_tools": False, "source": "model_flag",
                "note": "This model cannot call tools. Tool use was turned off for this reply."}
    mid = str(choice.get("model") or "")
    flag = None
    if isinstance(llama_models, dict):
        flag = function_calling_flag(llama_models.get(mid))
    elif isinstance(llama_models, list):
        for item in llama_models:
            if isinstance(item, dict) and str(item.get("id")) == mid:
                flag = function_calling_flag(item)
                break
    if flag is False:
        return {"can_use_tools": False, "source": "capabilities",
                "note": "This model cannot call tools. Tool use was turned off for this reply."}
    if flag is None and local_flag is True:
        return {"can_use_tools": True, "source": "model_flag",
                "note": "Tool support is set for this model."}
    return {"can_use_tools": flag, "source": "capabilities" if flag is not None else "unknown", "note": ""}


def is_tools_400(status, body):
    """True when a 400 answer is about tools, so one retry with tools off is right."""
    if status != 400:
        return False
    text = _raw_body(body).lower()
    return ("tool" in text) or ("function" in text and "call" in text) or ("jinja" in text)


def tools_unsupported_banner(choice):
    name = choice.get("model") or "this model"
    app = choice.get("app_model_id")
    if app and app != name:
        name = f"{app} ({name})"
    return (f"{name} cannot call tools. The reply was made with tools off. "
            "Pick a model that supports tools, or turn tools off yourself.")
