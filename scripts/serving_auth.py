#!/usr/bin/env python3
"""Serving API key store and runtime llama-swap config (pass 73).

The owner can require an API key on the chat-completions compatible front door
(llama-swap). llama-swap enforces a top-level `apiKeys:` list in its config:
an empty or missing list lets every local request in; a non-empty list makes
every request send one of the keys as `Authorization: Bearer <key>`,
`x-api-key: <key>` or HTTP Basic.

The tracked config (config/llama-swap.yaml) never holds a key. Two files sit
next to it and both are gitignored:

  serving-auth.json          the switch and the key: format, enabled, key, updated
  llama-swap.runtime.yaml    a copy of the tracked config with `apiKeys: ["<key>"]`
                             added at the top; written when the key is on and
                             removed when it is off.

llama-swap is started with the runtime file while the key is on and with the
tracked file while it is off. No environment variable is needed. A fresh key
is `sk-` plus 32 random hex characters from `secrets`; never a fixed value.
"""
import json
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import urlsplit

AUTH_FILENAME = "serving-auth.json"
RUNTIME_FILENAME = "llama-swap.runtime.yaml"
FORMAT = "bubba-serving-auth-v1"
KEY_RE = re.compile(r"^sk-[0-9a-f]{32}$")
KEY_NEXT_STEP = ("Open the 04 Models tab and turn the API key switch off and on again "
                 "(or press Stop serving then Start serving), so the site and serving use the same key.")


def new_key():
    """Return a fresh random serving key: sk- and 32 hex characters."""
    return "sk-" + secrets.token_hex(16)


def auth_path(config_dir):
    return Path(config_dir) / AUTH_FILENAME


def runtime_path(config_dir):
    return Path(config_dir) / RUNTIME_FILENAME


def valid_key(key):
    return isinstance(key, str) and bool(KEY_RE.match(key))


def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}-{secrets.token_hex(4)}")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def read_auth(config_dir):
    """Read the key store without writing.

    A missing file means the switch is off and no key is stored yet.
    A damaged file returns error text and no key; ensure_auth repairs it.
    """
    p = auth_path(config_dir)
    out = {"enabled": False, "key": "", "exists": p.is_file(), "error": None, "path": str(p)}
    if not out["exists"]:
        return out
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("the file is not a JSON object")
        key = data.get("key")
        if not valid_key(key):
            raise ValueError("the saved key is not in the expected sk- format")
        out["key"] = key
        out["enabled"] = data.get("enabled") is True
        return out
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out


def _write_auth(config_dir, enabled, key):
    data = {"format": FORMAT, "enabled": bool(enabled), "key": key, "updated": _now_iso()}
    _atomic_write(auth_path(config_dir), json.dumps(data, indent=2) + "\n")


def ensure_auth(config_dir):
    """Read the key store; make one on first use or repair a damaged one.

    First use: new key, switch off. Damaged file: new key and the switch is
    set to on (fail closed, so a damaged file never opens the front door).
    """
    a = read_auth(config_dir)
    if a["error"] is None and a["exists"]:
        a["repaired"] = False
        return a
    repaired = bool(a["exists"])
    enabled = True if repaired else False
    key = new_key()
    _write_auth(config_dir, enabled, key)
    a = read_auth(config_dir)
    a["repaired"] = repaired
    return a


def save_auth(config_dir, enabled, key):
    if not valid_key(key):
        key = new_key()
    _write_auth(config_dir, enabled, key)
    return read_auth(config_dir)


def runtime_config_text(base_text, key):
    """Return the tracked llama-swap config text with top-level apiKeys added."""
    if not valid_key(key):
        raise ValueError("the API key is not in the expected sk- format")
    text = base_text.replace("\r\n", "\n")
    if re.search(r"(?m)^apiKeys\s*:", text):
        raise ValueError("the base llama-swap config already holds a top-level apiKeys list")
    if re.search(r"(?m)^auth\s*:", text):
        raise ValueError("the base llama-swap config already holds a top-level auth list")
    lines = text.split("\n")
    idx = 0
    while idx < len(lines) and (lines[idx].strip() == "" or lines[idx].lstrip().startswith("#")):
        idx += 1
    if idx >= len(lines):
        raise ValueError("the base llama-swap config is empty")
    head = "\n".join(lines[:idx])
    body = "\n".join(lines[idx:])
    parts = []
    if head.strip():
        parts.append(head + "\n")
    parts.append("# RUNTIME FILE from config/llama-swap.yaml: adds the serving API key. Not tracked in git; do not commit.\n")
    parts.append("apiKeys:\n")
    parts.append(f'  - "{key}"\n')
    parts.append(body if body.endswith("\n") else body + "\n")
    return "".join(parts)


def prepare_runtime_config(config_dir, base_config_path):
    """Make the key store and the runtime config match the switch.

    Returns (launch_config_path, key_or_None). While the switch is on the
    runtime config holds the key and is used to start llama-swap; while it is
    off the tracked base config is used and any old runtime file is removed.
    Raises RuntimeError with plain words when the base config cannot be read
    or already holds its own apiKeys or auth list.
    """
    config_dir = Path(config_dir)
    base = Path(base_config_path)
    a = ensure_auth(config_dir)
    rt = runtime_path(config_dir)
    if a["enabled"] and valid_key(a["key"]):
        try:
            base_text = base.read_text(encoding="utf-8")
        except Exception as e:
            raise RuntimeError(f"the llama-swap config could not be read: {base} ({type(e).__name__}: {e})")
        try:
            text = runtime_config_text(base_text, a["key"])
        except ValueError as e:
            raise RuntimeError(str(e))
        _atomic_write(rt, text)
        return rt, a["key"]
    try:
        if rt.exists():
            rt.unlink()
    except Exception:
        pass
    return base, None


def launch_config_path(config_dir, base_config_path):
    """Pick the config path for the current key setting without writing anything."""
    a = read_auth(config_dir)
    if a["enabled"] and valid_key(a["key"]):
        return runtime_path(config_dir)
    return Path(base_config_path)


def is_swap_url(url, swap_port=8080):
    """True when url targets the local llama-swap front door port (the only URL that gets the key)."""
    try:
        u = urlsplit(str(url or ""))
        if u.scheme not in ("http", "https") or u.hostname not in ("127.0.0.1", "localhost"):
            return False
        port = u.port or (443 if u.scheme == "https" else 80)
        return int(port) == int(swap_port)
    except Exception:
        return False


def auth_headers(config_dir):
    """Headers the site sends to llama-swap. Empty dict while the key switch is off."""
    a = read_auth(config_dir)
    if a["enabled"] and valid_key(a["key"]):
        return {"Authorization": "Bearer " + a["key"]}
    return {}


def current_key(config_dir):
    """The key the site sends while the switch is on, else None."""
    a = read_auth(config_dir)
    return a["key"] if a["enabled"] and valid_key(a["key"]) else None


JUDGE_AUTH_FILENAME = "judge-auth.json"


def judge_auth_path(config_dir):
    return Path(config_dir) / JUDGE_AUTH_FILENAME


def read_judge_key(config_dir):
    """Read the optional judge endpoint API key (pass 88). Empty string when none is stored."""
    p = judge_auth_path(config_dir)
    if not p.is_file():
        return ""
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        key = data.get("key") if isinstance(data, dict) else ""
        return str(key or "").strip()
    except Exception:
        return ""


def save_judge_key(config_dir, key):
    """Save the optional judge endpoint API key in config/judge-auth.json (gitignored, same store style)."""
    key = str(key or "").strip()
    if not key:
        raise ValueError("the judge endpoint key is empty")
    data = {"format": "bubba-judge-auth-v1", "key": key, "updated": _now_iso()}
    _atomic_write(judge_auth_path(config_dir), json.dumps(data, indent=2) + "\n")
    return read_judge_key(config_dir)


def model_ids_from_config(config_path):
    """Read model IDs from the top level `models:` block of a llama-swap config (plain text parse)."""
    try:
        text = Path(config_path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    except Exception:
        return []
    ids = []
    in_models = False
    for line in text.split("\n"):
        if not in_models:
            if re.match(r"^models:\s*(#.*)?$", line):
                in_models = True
            continue
        if line.strip() == "" or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            break
        m = re.match(r"^  (\"([^\"]+)\"|'([^']+)'|([A-Za-z0-9_.\-]+)):\s*(#.*)?$", line)
        if m:
            mid = m.group(2) or m.group(3) or m.group(4)
            if mid and mid not in ids:
                ids.append(mid)
    return ids
