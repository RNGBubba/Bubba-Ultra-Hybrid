#!/usr/bin/env python3
"""Build fine-tuner datasets from local data (read-only on live stores).

Kinds:
  memory             query -> positive -> hard-negative triples from memory/memory.db
                     (facts and chunks; read-only connection). Test facts can be
                     held out with --holdout-text.
  router             classification rows {"text", "label"} from logs/router-decisions.jsonl
                     and config/router-fixed-prompts.json (expected mode mapped to a label).
  format-classification
                     convert {"text", "label"} JSONL rows into text examples the
                     shared causal trainer can read (prompt + label).

Output: JSONL in the datasets folder (never overwrites: adds -2, -3, ...).
Light: stdlib only; no torch, no GPU, no model load.

CLI:
  python -B scripts/trainer_data.py --kind memory --out memory-triples.jsonl [--max-examples 2000]
  python -B scripts/trainer_data.py --kind router --out router-labels.jsonl
  python -B scripts/trainer_data.py --kind format-classification --in rows.jsonl --out fmt.jsonl
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTER_LABELS = ["chat", "long_output", "light_code", "heavy_coding",
                 "translation", "hard_reasoning", "long_reading"]
MODE_TO_LABEL = {
    "A": "chat", "B": "heavy_coding", "C": "heavy_coding", "D": "long_reading",
    "translator": "translation",
}
CLASSIFY_PROMPT = ("Classify the user request into exactly one label from this list: "
                   + ", ".join(ROUTER_LABELS) + ".\nRequest: ")


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_write(path, text):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{__import__('os').getpid()}")
    tmp.write_text(text, encoding="utf-8")
    __import__("os").replace(tmp, path)


def unique_path(folder, name):
    folder = Path(folder)
    target = folder / name
    stem, ext = target.stem, target.suffix
    n = 2
    while target.exists():
        target = folder / f"{stem}-{n}{ext}"
        n += 1
    return target


def format_classification_example(text, label):
    return CLASSIFY_PROMPT + str(text).strip() + "\nLabel: " + str(label).strip()


def load_classification_rows(path):
    """Read and validate classification rows; returns list of (text, label)."""
    rows = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception as e:
            raise ValueError(f"line {i} is not valid JSON: {e}")
        if not isinstance(item, dict):
            raise ValueError(f"line {i} must be a JSON object with text and label")
        text = item.get("text")
        label = item.get("label")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"line {i} has no text")
        if not isinstance(label, str) or label.strip() not in ROUTER_LABELS:
            raise ValueError(f"line {i} label must be one of: {', '.join(ROUTER_LABELS)}")
        rows.append((text.strip(), label.strip()))
    if not rows:
        raise ValueError("dataset has no classification rows")
    return rows


def build_memory_triples(db_path, max_examples=2000, holdout_texts=None):
    """Read-only query -> positive -> negatives triples from the memory database."""
    holdout = {t.strip().lower() for t in (holdout_texts or []) if t and t.strip()}
    db = Path(db_path)
    if not db.is_file():
        raise ValueError(f"memory database not found: {db}")
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        facts = [r[0] for r in conn.execute("SELECT text FROM facts ORDER BY id")
                 if isinstance(r[0], str) and r[0].strip()]
        chunks = [r[0] for r in conn.execute("SELECT text FROM chunks ORDER BY id")
                  if isinstance(r[0], str) and r[0].strip()]
        queries = [r[0] for r in conn.execute("SELECT query FROM searches ORDER BY id")
                   if isinstance(r[0], str) and r[0].strip()]
    except sqlite3.Error as e:
        raise ValueError(f"could not read memory database: {e}")
    finally:
        conn.close()
    docs = []
    for t in facts + chunks:
        if t.strip().lower() not in docs and t.strip().lower() not in holdout:
            docs.append(t.strip())
    if len(docs) < 2:
        raise ValueError(f"need at least 2 memory texts for triples, found {len(docs)}")
    rows = []
    seen = set()
    source_queries = list(queries)
    for fact in docs:
        source_queries.append("What do you remember about: " + fact[:80].rstrip(" .") + "?")
    for q in source_queries:
        key = q.strip().lower()
        if not key or key in seen or key in holdout:
            continue
        seen.add(key)
        # Positive: first document that shares the most words with the query;
        # fall back to the document the query came from.
        qwords = {w for w in key.replace("?", " ").split() if len(w) > 3}
        scored = sorted(docs, key=lambda d: -sum(1 for w in qwords if w in d.lower()))
        positive = scored[0]
        negatives = [d for d in scored[1:6] if d != positive]
        if not negatives:
            continue
        rows.append({"query": q.strip(), "positive": positive, "negatives": negatives})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no triples could be built from the memory database")
    return rows


def build_router_rows(decisions_log, fixed_prompts, max_examples=5000):
    rows = []
    seen = set()
    p = Path(decisions_log)
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception:
                continue
            text = item.get("request_text")
            label = None
            slot = item.get("slot")
            if isinstance(slot, dict):
                label = slot.get("label")
            if isinstance(text, str) and text.strip() and label in ROUTER_LABELS:
                key = (text.strip().lower(), label)
                if key not in seen:
                    seen.add(key)
                    rows.append({"text": text.strip(), "label": label})
    fp = Path(fixed_prompts)
    if fp.is_file():
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        for group in ("prompts", "extra_checks"):
            for item in (data.get(group) or []):
                text = item.get("text")
                label = MODE_TO_LABEL.get(str(item.get("expected_mode") or ""))
                if isinstance(text, str) and text.strip() and label:
                    key = (text.strip().lower(), label)
                    if key not in seen:
                        seen.add(key)
                        rows.append({"text": text.strip(), "label": label})
    return rows[:int(max_examples)]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build fine-tuner datasets from local BubbaAI data")
    ap.add_argument("--kind", required=True, choices=("memory", "router", "format-classification"))
    ap.add_argument("--out", required=True, help="output JSONL file or name inside the datasets folder")
    ap.add_argument("--in", dest="inp", default="", help="input JSONL for format-classification")
    ap.add_argument("--db", default=str(ROOT / "memory" / "memory.db"))
    ap.add_argument("--logs", default=str(ROOT / "logs" / "router-decisions.jsonl"))
    ap.add_argument("--fixed", default=str(ROOT / "config" / "router-fixed-prompts.json"))
    ap.add_argument("--max-examples", type=int, default=2000)
    ap.add_argument("--holdout-text", action="append", default=[], help="text to keep out of training")
    ap.add_argument("--datasets-dir", default=str(ROOT / "website" / "data" / "finetune" / "datasets"))
    args = ap.parse_args(argv)

    out = Path(args.out)
    if not out.is_absolute():
        out = Path(args.datasets_dir) / out.name
    out.parent.mkdir(parents=True, exist_ok=True)
    out = unique_path(out.parent, out.name)

    if args.kind == "memory":
        rows = build_memory_triples(args.db, args.max_examples, args.holdout_text)
        lines = [json.dumps(r, ensure_ascii=False) for r in rows]
        note = f"{len(rows)} triples from {args.db} (read-only); test texts held out: {len(args.holdout_text)}"
    elif args.kind == "router":
        rows = build_router_rows(args.logs, args.fixed, args.max_examples)
        if not rows:
            raise SystemExit("no router label rows found in the decisions log or fixed prompts")
        lines = [json.dumps(r, ensure_ascii=False) for r in rows]
        note = f"{len(rows)} classification rows from {args.logs} and {args.fixed}"
    else:
        if not args.inp:
            raise SystemExit("--in is required for format-classification")
        pairs = load_classification_rows(args.inp)
        lines = [json.dumps({"text": format_classification_example(t, l)}, ensure_ascii=False)
                 for t, l in pairs]
        note = f"{len(pairs)} classification rows formatted as prompt + label text"
    atomic_write(out, "\n".join(lines) + "\n")
    print(json.dumps({"ok": True, "out": str(out), "count": len(lines), "note": note}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
