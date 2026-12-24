#!/usr/bin/env python3
"""Shared helpers for the Bubba sidecar trainers (embedder, reranker).

No torch import here: every trainer imports torch inside main() after its
argument and dataset checks, so a dry check or --check run never touches CUDA.
Same contract as scripts/bubba_trainer.py:
  - {run_dir}/progress.json written on every step (atomic replace)
  - {run_dir}/control.json read between micro-batches; pause/stop saves and exits 0
  - checkpoints checkpoint_s<session>_<step>.pt under {checkpoint_dir}, pruned to N
  - --resume restores adapter weights, optimizer state, RNG and data position
  - prints step=N loss=X lines for the worker log scan
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
"""
import json
import os
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE = ROOT / "training" / "cache"
for _var, _sub in (("HF_HOME", "hf"), ("HF_HUB_CACHE", "hf/hub"), ("PIP_CACHE_DIR", "pip"),
                   ("TORCH_HOME", "torch"), ("TRITON_CACHE_DIR", "triton"), ("XDG_CACHE_HOME", "xdg")):
    os.environ.setdefault(_var, str(DEFAULT_CACHE / _sub))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

PAUSE_GRACE_SECONDS = 30.0


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def session_of(run_dir):
    run = read_json(Path(run_dir) / "run.json", {}) or {}
    try:
        sessions = run.get("sessions") or []
        if sessions:
            return int(sessions[-1].get("session") or len(sessions))
        return int(run.get("current_session") or 1)
    except Exception:
        return 1


def control_action(run_dir):
    ctrl = read_json(Path(run_dir) / "control.json", {}) or {}
    action = str(ctrl.get("action") or "").strip().lower()
    return action if action in ("pause", "stop") else None


class Progress:
    """Writes progress.json with the same shape the website worker reads."""

    def __init__(self, run_dir, target_steps, session, started=None):
        self.run_dir = Path(run_dir)
        self.target_steps = int(target_steps)
        self.session = int(session)
        prior = read_json(self.run_dir / "progress.json", {}) or {}
        self.elapsed0 = float(prior.get("elapsed_s") or 0.0)
        self.last_checkpoint = prior.get("last_checkpoint")
        self.t0 = started or time.perf_counter()
        self.path = self.run_dir / "progress.json"

    def elapsed(self):
        return round(self.elapsed0 + (time.perf_counter() - self.t0), 2)

    def write(self, state, step, loss, message, vram=None, percent=None):
        prog = {
            "state": state, "step": int(step), "target_steps": self.target_steps,
            "percent": round(100.0 * step / max(1, self.target_steps), 1) if percent is None else percent,
            "loss": loss, "elapsed_s": self.elapsed(), "session": self.session,
            "updated": now_iso(), "message": message, "last_checkpoint": self.last_checkpoint,
        }
        if vram:
            prog.update(vram)
        atomic_json(self.path, prog)

    def fail(self, message, step=0, extra=None):
        prog = {"state": "failed", "step": int(step), "target_steps": self.target_steps,
                "percent": round(100.0 * step / max(1, self.target_steps), 1), "loss": None,
                "elapsed_s": self.elapsed(), "session": self.session, "updated": now_iso(),
                "message": message, "last_checkpoint": self.last_checkpoint}
        if extra:
            prog.update(extra)
        atomic_json(self.path, prog)
        print("TRAINER_FAILED: " + message, file=os.sys.stderr, flush=True)
        return 1


def load_triples(path):
    """Validate triples JSONL: query, positive (str or list), negatives list."""
    rows = []
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"dataset file not found: {p}")
    for i, line in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception as e:
            raise ValueError(f"dataset line {i} is not valid JSON: {e}")
        if not isinstance(item, dict):
            raise ValueError(f"dataset line {i} must be a JSON object")
        query = item.get("query")
        positive = item.get("positive")
        negatives = item.get("negatives")
        if negatives is None and "negative" in item:
            negatives = [item["negative"]]
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"dataset line {i} has no query")
        if isinstance(positive, str):
            positives = [positive]
        elif isinstance(positive, list):
            positives = [x for x in positive if isinstance(x, str)]
        else:
            positives = []
        positives = [x.strip() for x in positives if x.strip()]
        if not positives:
            raise ValueError(f"dataset line {i} has no positive text")
        if not isinstance(negatives, list) or not negatives:
            raise ValueError(f"dataset line {i} needs at least one negative text")
        negs = [x.strip() for x in negatives if isinstance(x, str) and x.strip()]
        if not negs:
            raise ValueError(f"dataset line {i} needs at least one non-empty negative text")
        rows.append({"query": query.strip(), "positives": positives, "negatives": negs})
    if not rows:
        raise ValueError("dataset has no usable triples")
    return rows


def describe_triples(rows):
    pairs = sum(len(r["positives"]) for r in rows)
    negatives = sum(len(r["negatives"]) for r in rows)
    return {"query_groups": len(rows), "positive_pairs": pairs, "negatives": negatives}


def load_text_examples(path):
    """Text or chat examples (strings) from txt/md, jsonl or json. Stdlib only."""
    import re
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"dataset file not found: {p}")
    try:
        text = p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"dataset is not UTF-8 text: {p}")
    suffix = p.suffix.lower()
    examples = []
    if suffix == ".jsonl":
        for i, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception as e:
                raise ValueError(f"dataset line {i} is not valid JSON: {e}")
            if isinstance(item, str):
                examples.append(item)
            elif isinstance(item, dict):
                for key in ("text", "prompt", "content"):
                    if isinstance(item.get(key), str) and item[key].strip():
                        examples.append(item[key])
                        break
                else:
                    raise ValueError(f"dataset line {i} has no text")
            else:
                raise ValueError(f"dataset line {i} must be a JSON object or string")
    elif suffix == ".json":
        try:
            data = json.loads(text)
        except Exception as e:
            raise ValueError(f"dataset is not valid JSON: {e}")
        items = data if isinstance(data, list) else (data.get("examples") or data.get("data") or [data] if isinstance(data, dict) else [data])
        for i, item in enumerate(items, 1):
            if isinstance(item, str):
                examples.append(item)
            elif isinstance(item, dict):
                for key in ("text", "prompt", "content"):
                    if isinstance(item.get(key), str) and item[key].strip():
                        examples.append(item[key])
                        break
                else:
                    raise ValueError(f"dataset item {i} has no text")
    else:
        blocks = re.split(r"\n\s*\n", text)
        if len(blocks) <= 1:
            blocks = text.splitlines()
        examples = [b.strip() for b in blocks if b and b.strip()]
    examples = [e.strip() for e in examples if isinstance(e, str) and e.strip()]
    if not examples:
        raise ValueError("dataset has no text examples")
    return examples


def build_token_chunks(examples, tokenizer, seq):
    """Pack tokenized text into fixed-length token chunks (same as bubba_trainer.py)."""
    eos = tokenizer.eos_token_id
    if eos is None:
        eos = tokenizer.convert_tokens_to_ids("<|im_end|>")
    buf, chunks = [], []
    for text in examples:
        try:
            ids = tokenizer(text, add_special_tokens=False, return_attention_mask=False)["input_ids"]
        except Exception:
            ids = []
        if not ids:
            continue
        buf.extend(int(x) for x in ids)
        if eos is not None:
            buf.append(int(eos))
        while len(buf) >= seq:
            chunks.append(buf[:seq])
            buf = buf[seq:]
    if len(buf) >= 32:
        chunks.append(buf)
    return chunks


def format_seconds(seconds):
    return f"{seconds:.1f} s"
