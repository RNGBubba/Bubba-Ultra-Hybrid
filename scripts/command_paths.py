#!/usr/bin/env python3
"""Resolve trainer commands relative to the install folder.

Config files keep no drive letter. A command can use "{python}" for the
training Python (config/finetune.json "trainingPython", else a venv inside the
install folder, else the Python running the site) and a script path relative to
the install folder such as "scripts/bubba_trainer.py".
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_finetune_config(root):
    try:
        data = json.loads((Path(root) / "config" / "finetune.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def resolve_training_python(root, cfg=None):
    root = Path(root)
    cfg = cfg if isinstance(cfg, dict) else load_finetune_config(root)
    val = str(cfg.get("trainingPython") or "").strip()
    if val:
        p = Path(val)
        if not p.is_absolute():
            p = root / p
        return str(p)
    for cand in (root / "venv" / "Scripts" / "python.exe",
                 root / ".venv" / "Scripts" / "python.exe",
                 root / "venv" / "bin" / "python"):
        if cand.is_file():
            return str(cand)
    return sys.executable


def _split_text(text):
    parts, cur, quote = [], [], None
    for ch in str(text):
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote = ch
        elif ch.isspace():
            if cur:
                parts.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return parts


def resolve_command(root, template, cfg=None):
    """Return a copy of a command with {python} and relative script paths resolved."""
    root = Path(root)
    cfg = cfg if isinstance(cfg, dict) else load_finetune_config(root)
    if isinstance(template, list):
        parts = [str(x) for x in template]
    elif isinstance(template, str) and template.strip():
        parts = _split_text(template)
    else:
        return []
    py = resolve_training_python(root, cfg)
    out = []
    for part in parts:
        if part == "{python}":
            out.append(py)
            continue
        if part.startswith("{") and part.endswith("}"):
            out.append(part)
            continue
        cand = Path(part)
        if not cand.is_absolute() and ("/" in part or "\\" in part) and (root / cand).is_file():
            out.append(str(root / cand))
            continue
        out.append(part)
    return out
