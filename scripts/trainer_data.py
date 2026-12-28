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
  images             validate image + caption rows for the vision projector trainer
                     {"image": "local PNG/JPEG path", "prompt": "...", "answer": "..."};
                     checks every image file, resolves paths to absolute, writes a
                     clean copy for scripts/bubba_vision_trainer.py.
  vision             build vision projector rows from a folder of images plus a
                     captions file (one line per image: file name, then caption);
                     every image is opened with Pillow, and the output JSONL has
                     image, prompt and answer rows for scripts/bubba_vision_trainer.py.
  tool-chat          convert rows {"query", "tools", "answers"} (tools and answers
                     are JSON strings or lists; xLAM shape) into prompt text rows
                     with a TOOLS block, the user request and the assistant tool call.
  chat-messages      convert rows {"messages": [...]} (the cloud API vendor role list; optional
                     tool_calls and tool role) into plain chat transcript text.
  commit-edit        convert rows {"old_file", "new_file", "old_contents",
                     "new_contents", "subject", "message"} (CommitPackFT shape)
                     into a code-edit task text; duplicate edits and rows longer
                     than --max-chars are skipped.
  subagent-pair      convert rows {"brief", "report"} into a delegated task text
                     plus the sub-agent report.
  reasoning-cot      convert rows {"question", "solution", "deepseek_thinking_trajectory",
                     "deepseek_attempt"} (s1K shape) into question + reasoning +
                     final answer text.

Output: JSONL in the datasets folder (never overwrites: adds -2, -3, ...).
Light: stdlib only; no torch, no GPU, no model load.

CLI:
  python -B scripts/trainer_data.py --kind memory --out memory-triples.jsonl [--max-examples 2000]
  python -B scripts/trainer_data.py --kind router --out router-labels.jsonl
  python -B scripts/trainer_data.py --kind format-classification --in rows.jsonl --out fmt.jsonl
  python -B scripts/trainer_data.py --kind vision --images-dir training/data/vision-sample --captions training/data/vision-sample/captions.txt --out vision-sample.jsonl
  python -B scripts/trainer_data.py --kind tool-chat --in raw/xlam.json --out xlam.jsonl --max-examples 5000
  python -B scripts/trainer_data.py --kind chat-messages --in raw/train.jsonl --out memory-notes.jsonl --max-examples 3000
  python -B scripts/trainer_data.py --kind commit-edit --in raw/data-python.jsonl --out commit-edit.jsonl --max-examples 4000
  python -B scripts/trainer_data.py --kind subagent-pair --in raw/pairs.train.jsonl --out subagent-pairs.jsonl
  python -B scripts/trainer_data.py --kind reasoning-cot --in raw/rows.jsonl --out reasoning.jsonl
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md,
GamePlan/54-mtp-vision-lora-and-sharded-merge.md, GamePlan/66-finetuning-datasets.md.
"""
import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
ROUTER_LABELS = ["chat", "long_output", "light_code", "heavy_coding",
                 "translation", "hard_reasoning", "long_reading"]
MODE_TO_LABEL = {
    "A": "chat", "B": "heavy_coding", "C": "heavy_coding", "D": "long_reading",
    "translator": "translation",
}
CLASSIFY_PROMPT = ("Classify the user request into exactly one label from this list: "
                   + ", ".join(ROUTER_LABELS) + ".\nRequest: ")

# ---------- public benchmark leakage guard (pass 76, strengthened pass 80) ----------
# No row that matches a public benchmark prompt or answer (GPQA Diamond,
# MMLU-Pro, MMLU-Redux, SuperGPQA, IFEval, HMMT Feb/Nov) may enter a training
# set. The guard fails closed: a missing, empty or unreadable benchmark folder
# raises a plain ValueError instead of letting rows through unchecked.
_BENCH_GUARD_CACHE = {}
NO_BENCHMARK_GUARD = {"disabled": True, "prompts_total": 0, "source": "disabled", "items": []}
_GUARD_MIN_PROMPT_CHARS = 20
_GUARD_MIN_ANSWER_CHARS = 40
_GUARD_NEAR_JACCARD = 0.85
_GUARD_NEAR_COVERAGE = 0.75


def normalize_for_match(text):
    """Lowercase, NFKC, drop _ { } so P_0 and P_{0} match, then keep words only."""
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    s = s.replace("_", "").replace("{", "").replace("}", "")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _shingles(tokens, n=8):
    return {hashlib.sha256(" ".join(tokens[i:i + n]).encode("utf-8")).hexdigest()[:20]
            for i in range(max(0, len(tokens) - n + 1))}


def _read_jsonl_items(path, errors):
    """Read JSONL rows and repair a row split over lines by a raw newline inside a string."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        errors.append(f"{path.name}: {e}")
        return []
    lines = text.splitlines()
    items, buf, buf_start, i = [], [], 0, 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not buf:
            if not line.strip():
                continue
            buf, buf_start = [line], i
        else:
            buf.append(line)
        joined = "\n".join(buf)
        try:
            item = json.loads(joined)
        except Exception:
            if len(buf) == 1:
                continue
            try:
                item = json.loads("\\n".join(buf))
            except Exception:
                if len(buf) >= 6:
                    errors.append(f"{path.name} line {buf_start}: not valid JSON after {len(buf)} lines")
                    buf = []
                continue
        if isinstance(item, dict):
            items.append(item)
        else:
            errors.append(f"{path.name} line {buf_start}: JSON row is not an object")
        buf = []
    if buf:
        errors.append(f"{path.name} line {buf_start}: row did not parse (unfinished JSON)")
    return items


def _load_benchmark_entries(bench_dir):
    """Return (entries, sources); each entry is (benchmark, field, text) for prompts and answers."""
    d = Path(bench_dir)
    if not d.is_dir():
        raise ValueError(f"benchmark leakage guard cannot start: benchmark folder not found: {d}. "
                         + GUARD_NOT_DOWNLOADED_MESSAGE + " Rows were not let through. Point --benchmarks-dir at the benchmark data folder, "
                         "or use --no-benchmark-filter only in tests.")
    out, errors, sources = [], [], []

    def add(bench, field, q, min_chars):
        if isinstance(q, str) and q.strip() and len(normalize_for_match(q)) >= min_chars:
            out.append((bench, field, q))

    p = d / "gpqa_diamond" / "gpqa_diamond.csv"
    if p.is_file():
        sources.append(p)
        try:
            with open(p, "r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    add("gpqa_diamond", "prompt", row.get("Question") or row.get("Pre-Revision Question") or "",
                        _GUARD_MIN_PROMPT_CHARS)
                    add("gpqa_diamond", "answer", row.get("Correct Answer") or row.get("Pre-Revision Correct Answer") or "",
                        _GUARD_MIN_ANSWER_CHARS)
        except OSError as e:
            errors.append(f"gpqa_diamond.csv: {e}")
    for bench, rel, key, akey in (("mmlu_pro", "mmlu_pro/test.jsonl", "question", "answer"),
                                  ("mmlu_redux", "mmlu_redux/test.jsonl", "question", "answer"),
                                  ("supergpqa", "supergpqa/SuperGPQA-all.jsonl", "question", "answer"),
                                  ("ifeval", "ifeval/ifeval_input_data.jsonl", "prompt", None)):
        p = d / rel
        if p.is_file():
            sources.append(p)
            for item in _read_jsonl_items(p, errors):
                add(bench, "prompt", item.get(key), _GUARD_MIN_PROMPT_CHARS)
                if akey:
                    add(bench, "answer", item.get(akey), _GUARD_MIN_ANSWER_CHARS)
    for bench in ("hmmt_feb_2025", "hmmt_nov_2025"):
        p = d / bench / "problems.json"
        if p.is_file():
            sources.append(p)
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
            except Exception as e:
                errors.append(f"{bench}/problems.json: {type(e).__name__}: {e}")
                raw = []
            for item in raw if isinstance(raw, list) else []:
                if isinstance(item, dict):
                    add(bench, "prompt", item.get("problem"), _GUARD_MIN_PROMPT_CHARS)
                    add(bench, "answer", item.get("answer"), _GUARD_MIN_ANSWER_CHARS)
    if not sources:
        raise ValueError(f"benchmark leakage guard cannot start: no public benchmark files found under {d} "
                         "(gpqa_diamond, mmlu_pro, mmlu_redux, supergpqa, ifeval, hmmt_feb_2025, hmmt_nov_2025). "
                         + GUARD_NOT_DOWNLOADED_MESSAGE + " Rows were not let through.")
    if errors:
        raise ValueError("benchmark leakage guard cannot read the public benchmark files under "
                         f"{d}: " + "; ".join(errors[:3]) + ". Rows were not let through.")
    return out, sources


def build_benchmark_guard(bench_dir=None):
    """Normalized benchmark prompt and answer index for exact, near and containment checks."""
    base = Path(bench_dir) if bench_dir else benchmark_data_dir()
    key = str(base.resolve()) if base.exists() else str(base)
    if key in _BENCH_GUARD_CACHE:
        return _BENCH_GUARD_CACHE[key]
    entry_list, sources = _load_benchmark_entries(base)
    guard = {"exact": {}, "first8": {}, "items": [], "shingle_index": {},
             "prompts_total": 0, "answers_total": 0, "source": key, "version": 2,
             "sources": [str(s) for s in sources]}
    items = []
    for bench, field, q in entry_list:
        n = normalize_for_match(q)
        h = hashlib.sha256(n.encode("utf-8")).hexdigest()
        info = {"benchmark": bench, "field": field, "prompt": q.strip()[:160], "sha256": h}
        guard["exact"].setdefault(h, info)
        tokens = n.split()
        idx = len(items)
        sh = _shingles(tokens) if len(tokens) >= 10 else set()
        items.append({"info": info, "tokens": tokens, "shingles": sh})
        if len(tokens) >= 8:
            guard["first8"].setdefault(" ".join(tokens[:8]), []).append(idx)
        for shh in sh:
            guard["shingle_index"].setdefault(shh, set()).add(idx)
    guard["items"] = items
    guard["prompts_total"] = sum(1 for it in items if it["info"]["field"] == "prompt")
    guard["answers_total"] = sum(1 for it in items if it["info"]["field"] == "answer")
    if len(items) <= 0:
        raise ValueError(f"benchmark leakage guard cannot start: the benchmark folder {base} holds no usable "
                         "prompts or answers. Rows were not let through.")
    _BENCH_GUARD_CACHE[key] = guard
    return guard


def guard_text_for_row(row):
    """Plain text of one dataset row (text, triples, image or classification) for the guard scan."""
    if isinstance(row, str):
        return row
    if isinstance(row, dict):
        if isinstance(row.get("text"), str):
            return row["text"]
        if isinstance(row.get("query"), str):
            pos = row.get("positives") or row.get("positive") or ""
            if isinstance(pos, list):
                pos = " ".join(str(x) for x in pos)
            negs = row.get("negatives") or []
            return "\n".join([row.get("query") or "", str(pos)] + [str(x) for x in negs])
        if isinstance(row.get("prompt"), str) or isinstance(row.get("answer"), str):
            return "\n".join([str(row.get("prompt") or ""), str(row.get("answer") or "")])
    return json.dumps(row, ensure_ascii=False)


def scan_rows_for_benchmark_overlap(rows, guard=None, bench_dir=None):
    """Return one hit dict per row that matches a public benchmark prompt or answer."""
    g = guard if guard is not None else build_benchmark_guard(bench_dir)
    hits = []
    for i, row in enumerate(rows, 1):
        h = find_benchmark_overlap(guard_text_for_row(row), g)
        if h:
            hits.append({"row": i, "kind": h.get("kind"), "benchmark": h.get("benchmark"),
                         "field": h.get("field") or "prompt", "similarity": h.get("jaccard", h.get("coverage"))})
    return hits


def find_benchmark_overlap(text, guard):
    """Return a match dict when text matches a public benchmark prompt or answer, else None.

    Exact: normalized hash of the whole text or its question/user/task/answer part.
    Containment: the full normalized benchmark prompt or answer appears inside the text.
    Near: 8-token shingle Jaccard >= 0.85, or benchmark-shingle coverage >= 0.75
    (shared shingles divided by the benchmark's shingles) on the text or a part of it.
    """
    if guard is NO_BENCHMARK_GUARD or (isinstance(guard, dict) and guard.get("disabled")):
        return None
    if not guard or not (guard.get("prompts_total") or guard.get("answers_total")) or not isinstance(text, str):
        return None
    candidates = [text]
    for pat in (r"QUESTION:\s*\n?(.*?)\n\nREASONING:", r"USER:\s*(.*?)\n\n(?:ASSISTANT|TOOL)",
                r"TASK:\s*(.*?)\n", r"DELEGATED TASK:\s*\n?(.*?)\n\nSUB-AGENT REPORT:",
                r"FINAL ANSWER:\s*(.*)"):
        m = re.search(pat, text, re.S)
        if m and m.group(1).strip():
            candidates.append(m.group(1))
    for cand in candidates:
        nc = normalize_for_match(cand)
        if len(nc) < 20:
            continue
        hit = guard["exact"].get(hashlib.sha256(nc.encode("utf-8")).hexdigest())
        if hit:
            return {"kind": "exact", **hit}
    # containment of a full benchmark prompt or answer in the row text
    nt = normalize_for_match(text)
    tokens = nt.split()
    first8 = guard.get("first8") or {}
    items = guard.get("items") or []
    if len(tokens) >= 8:
        for j in range(len(tokens) - 7):
            idxs = first8.get(" ".join(tokens[j:j + 8]))
            if not idxs:
                continue
            for idx in idxs:
                bt = items[idx]["tokens"]
                if tokens[j:j + len(bt)] == bt:
                    return {"kind": "contains", **items[idx]["info"]}
    # near-match and coverage on the text and its parts
    shingle_index = guard.get("shingle_index") or {}
    seen = set()
    for cand in candidates:
        nc = normalize_for_match(cand)
        if len(nc) < 40 or nc in seen:
            continue
        seen.add(nc)
        ct = nc.split()
        if len(ct) < 10:
            continue
        cs = _shingles(ct)
        if not cs:
            continue
        votes = {}
        for shh in cs:
            for idx in shingle_index.get(shh, ()):
                votes[idx] = votes.get(idx, 0) + 1
        for idx, cnt in votes.items():
            if cnt < 3:
                continue
            bsh = items[idx]["shingles"]
            if not bsh:
                continue
            union = len(cs | bsh)
            jac = (cnt / union) if union else 0.0
            if jac >= _GUARD_NEAR_JACCARD:
                return {"kind": "near", "jaccard": round(jac, 3), **items[idx]["info"]}
            cov = cnt / len(bsh)
            if cov >= _GUARD_NEAR_COVERAGE:
                return {"kind": "near_coverage", "coverage": round(cov, 3), "jaccard": round(jac, 3),
                        **items[idx]["info"]}
    return None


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


def load_image_rows(path):
    """Read and validate image + caption rows for the vision projector trainer.

    One JSON object per line: {"image": local path, "prompt": text, "answer": text}.
    The image path is resolved against the dataset file's folder; the file must
    exist and end in PNG, JPEG, WEBP or BMP. Stdlib only, no image decode here.
    """
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"dataset file not found: {p}")
    rows = []
    for i, line in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception as e:
            raise ValueError(f"line {i} is not valid JSON: {e}")
        if not isinstance(item, dict):
            raise ValueError(f"line {i} must be a JSON object with image, prompt and answer")
        image = item.get("image")
        prompt = item.get("prompt")
        answer = item.get("answer", item.get("caption"))
        if not isinstance(image, str) or not image.strip():
            raise ValueError(f"line {i} has no image path")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"line {i} has no prompt")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(f"line {i} has no answer")
        img = Path(image.strip()).expanduser()
        if not img.is_absolute():
            img = (p.parent / img).resolve()
        else:
            img = img.resolve()
        if img.suffix.lower() not in IMAGE_SUFFIXES:
            raise ValueError(f"line {i} image must be one of {', '.join(IMAGE_SUFFIXES)}: {img.name}")
        if not img.is_file():
            raise ValueError(f"line {i} image file not found: {img}")
        rows.append({"image": str(img), "prompt": prompt.strip(), "answer": answer.strip()})
    if not rows:
        raise ValueError("dataset has no image rows")
    return rows


def parse_caption_line(line):
    """Split one captions line into (file name, caption): 'name.png, caption' or 'name.png caption'."""
    import re
    text = line.strip()
    m = re.match(r"^(\S.*?\.(?:png|jpe?g|webp|bmp))[\s,;]+(.+)$", text, re.I)
    if not m:
        raise ValueError(f"caption line must be 'file name, caption': {line[:80]!r}")
    name = m.group(1).strip().strip('"')
    caption = m.group(2).strip()
    if not caption:
        raise ValueError(f"caption line has no caption text: {line[:80]!r}")
    return name, caption


def build_vision_rows(images_dir, captions_path, prompt="Describe this image."):
    """Build image + caption rows from a folder of images and a captions file.

    Captions file: one line per image, file name then caption (for example
    'red-square.png, A red square on a light background.'). Every image must
    exist in the folder and open with Pillow (needs Pillow in the Python that
    runs this command). Returns (rows, info); rows have image (absolute path),
    prompt, answer and size.
    """
    try:
        from PIL import Image
    except Exception as e:
        raise ValueError("Pillow is not installed in this Python; --kind vision needs Pillow to check every "
                         f"image ({type(e).__name__}: {e})")
    folder = Path(images_dir).expanduser()
    caps = Path(captions_path).expanduser()
    if not folder.is_dir():
        raise ValueError(f"images folder not found: {folder}")
    if not caps.is_file():
        raise ValueError(f"captions file not found: {caps}")
    rows = []
    used = set()
    for i, line in enumerate(caps.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            name, caption = parse_caption_line(line)
        except ValueError as e:
            raise ValueError(f"captions line {i}: {e}")
        img = (folder / name).resolve()
        if img.suffix.lower() not in IMAGE_SUFFIXES:
            raise ValueError(f"captions line {i}: image must be one of {', '.join(IMAGE_SUFFIXES)}: {name}")
        if not img.is_file():
            raise ValueError(f"captions line {i}: image file not found: {img}")
        try:
            with Image.open(img) as im:
                im.verify()
            with Image.open(img) as im:
                size = list(im.size)
        except Exception as e:
            raise ValueError(f"captions line {i}: image does not open with Pillow ({type(e).__name__}: {e}): {img}")
        if size[0] <= 0 or size[1] <= 0:
            raise ValueError(f"captions line {i}: image has no size: {img}")
        rows.append({"image": str(img), "prompt": str(prompt or "Describe this image.").strip(),
                     "answer": caption, "size": size})
        used.add(img.name.lower())
    if not rows:
        raise ValueError("captions file has no caption rows")
    uncaptioned = sorted(p.name for p in folder.iterdir()
                         if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
                         and p.name.lower() not in used)
    return rows, {"rows": len(rows), "uncaptioned": uncaptioned}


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


def load_input_rows(path):
    """Read a JSONL file or a JSON array of row objects (stdlib only)."""
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"input file not found: {p}")
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except Exception as e:
            raise ValueError(f"input JSON is not valid: {e}")
        if isinstance(data, dict):
            data = data.get("rows") or data.get("data") or [data]
        if not isinstance(data, list):
            raise ValueError("input JSON must be an array of row objects")
        return [x for x in data if isinstance(x, dict)]
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception as e:
            raise ValueError(f"input line {i} is not valid JSON: {e}")
        if not isinstance(item, dict):
            raise ValueError(f"input line {i} must be a JSON object")
        rows.append(item)
    return rows


def _maybe_json(value, where, name):
    """Accept a list or a JSON string that holds a list."""
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return []
        try:
            value = json.loads(s)
        except Exception as e:
            raise ValueError(f"{where} {name} is not valid JSON: {e}")
    if not isinstance(value, list):
        raise ValueError(f"{where} {name} must be a list")
    return value


def build_tool_chat_rows(path, max_examples=2000, guard=None, benchmarks_dir=None):
    """xLAM-shape rows (query, tools, answers) -> prompt text rows."""
    guard = guard if guard is not None else build_benchmark_guard(benchmarks_dir)
    rows, skipped, skipped_dup, skipped_bench, seen = [], 0, 0, 0, set()
    for i, item in enumerate(load_input_rows(path), 1):
        where = f"row {i}"
        query = item.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"{where} has no query text")
        tools = _maybe_json(item.get("tools"), where, "tools")
        answers = _maybe_json(item.get("answers"), where, "answers")
        if not tools or not answers:
            skipped += 1
            continue
        if not all(isinstance(t, dict) for t in tools):
            raise ValueError(f"{where} tools entries must be JSON objects")
        if not all(isinstance(a, dict) for a in answers):
            raise ValueError(f"{where} answers entries must be JSON objects")
        text = ("TOOLS:\n" + json.dumps(tools, ensure_ascii=False) + "\n\nUSER: " + query.strip()
                + "\n\nASSISTANT TOOL CALLS: " + json.dumps(answers, ensure_ascii=False))
        if find_benchmark_overlap(text, guard):
            skipped_bench += 1
            continue
        key = __import__("hashlib").sha256(text.encode("utf-8")).hexdigest()
        if key in seen:
            skipped_dup += 1
            continue
        seen.add(key)
        rows.append({"text": text})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no usable tool-chat rows (need query, tools and answers)")
    return rows, {"skipped_empty": skipped, "skipped_duplicate": skipped_dup,
                  "skipped_benchmark": skipped_bench}


def _chat_content_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                t = block.get("text")
                if isinstance(t, str):
                    parts.append(t)
                else:
                    parts.append(json.dumps(block, ensure_ascii=False))
        return "\n".join(p for p in parts if p).strip()
    return json.dumps(content, ensure_ascii=False)


def build_chat_message_rows(path, max_examples=2000, guard=None, benchmarks_dir=None):
    """compatible-API-style role message rows -> plain chat transcript text rows."""
    guard = guard if guard is not None else build_benchmark_guard(benchmarks_dir)
    rows, skipped_bench = [], 0
    for i, item in enumerate(load_input_rows(path), 1):
        where = f"row {i}"
        raw_msgs = item.get("messages")
        if isinstance(raw_msgs, str):
            msgs = _maybe_json(raw_msgs, where, "messages")
        else:
            msgs = raw_msgs
        if not isinstance(msgs, list) or not msgs:
            raise ValueError(f"{where} has no messages list")
        lines, has_assistant = [], False
        for j, msg in enumerate(msgs, 1):
            if not isinstance(msg, dict):
                raise ValueError(f"{where} message {j} must be a JSON object")
            role = str(msg.get("role") or "").strip().lower()
            if role not in ("system", "user", "assistant", "tool"):
                raise ValueError(f"{where} message {j} has unknown role {role!r}")
            content = _chat_content_text(msg.get("content"))
            calls = msg.get("tool_calls")
            if calls:
                content = (content + "\n" if content else "") + "TOOL_CALLS: " + json.dumps(calls, ensure_ascii=False)
            if role == "assistant" and content:
                has_assistant = True
            if not content:
                continue
            head = role.upper()
            if role == "tool" and msg.get("name"):
                head += f" ({msg.get('name')})"
            lines.append(head + ": " + content)
        if not has_assistant or not lines:
            raise ValueError(f"{where} has no assistant text or tool call")
        text = "\n\n".join(lines)
        if find_benchmark_overlap(text, guard):
            skipped_bench += 1
            continue
        rows.append({"text": text})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no usable chat-messages rows")
    return rows, {"skipped_benchmark": skipped_bench}


def build_commit_edit_rows(path, max_examples=2000, max_chars=12000, guard=None, benchmarks_dir=None):
    """CommitPackFT rows -> code-edit task text rows; skip duplicates and long rows."""
    guard = guard if guard is not None else build_benchmark_guard(benchmarks_dir)
    rows, seen, skipped_dup, skipped_long, skipped_bad, skipped_bench = [], set(), 0, 0, 0, 0
    for item in load_input_rows(path):
        old = item.get("old_contents")
        new = item.get("new_contents")
        msg = item.get("message") or item.get("subject")
        old_file = item.get("old_file") or ""
        new_file = item.get("new_file") or old_file
        if not isinstance(old, str) or not isinstance(new, str) or not isinstance(msg, str) or not msg.strip():
            skipped_bad += 1
            continue
        if old == new:
            skipped_bad += 1
            continue
        key = __import__("hashlib").sha256((old + "\x00" + new + "\x00" + msg.strip()).encode("utf-8")).hexdigest()
        if key in seen:
            skipped_dup += 1
            continue
        seen.add(key)
        target = old_file if old_file == new_file else f"{old_file} -> {new_file}"
        text = ("TASK: " + msg.strip() + "\nFILE: " + target + "\n\nCURRENT CODE:\n" + old
                + "\n\nUPDATED CODE:\n" + new)
        if len(text) > int(max_chars):
            skipped_long += 1
            continue
        if find_benchmark_overlap(text, guard):
            skipped_bench += 1
            continue
        rows.append({"text": text})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no usable commit-edit rows")
    return rows, {"skipped_duplicate": skipped_dup, "skipped_long": skipped_long,
                  "skipped_bad": skipped_bad, "skipped_benchmark": skipped_bench}


def build_subagent_pair_rows(path, max_examples=2000, guard=None, benchmarks_dir=None):
    """Rows with brief and report -> delegated task text rows."""
    guard = guard if guard is not None else build_benchmark_guard(benchmarks_dir)
    rows, skipped_bench = [], 0
    for i, item in enumerate(load_input_rows(path), 1):
        brief = item.get("brief")
        report = item.get("report")
        if not isinstance(brief, str) or not brief.strip() or not isinstance(report, str) or not report.strip():
            raise ValueError(f"row {i} needs brief and report text")
        text = "DELEGATED TASK:\n" + brief.strip() + "\n\nSUB-AGENT REPORT:\n" + report.strip()
        if find_benchmark_overlap(text, guard):
            skipped_bench += 1
            continue
        rows.append({"text": text})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no usable subagent-pair rows")
    return rows, {"skipped_benchmark": skipped_bench}


def build_reasoning_rows(path, max_examples=2000, guard=None, benchmarks_dir=None):
    """s1K-shape rows -> question + reasoning + final answer text rows."""
    guard = guard if guard is not None else build_benchmark_guard(benchmarks_dir)
    rows, skipped_bench = [], 0
    for i, item in enumerate(load_input_rows(path), 1):
        q = item.get("question")
        ans = item.get("solution")
        if not isinstance(q, str) or not q.strip() or not isinstance(ans, str) or not ans.strip():
            raise ValueError(f"row {i} needs question and solution text")
        think = item.get("deepseek_thinking_trajectory") if isinstance(item.get("deepseek_thinking_trajectory"), str) else ""
        attempt = item.get("deepseek_attempt") if isinstance(item.get("deepseek_attempt"), str) else ""
        parts = ["QUESTION:\n" + q.strip()]
        if think.strip():
            parts.append("REASONING:\n" + think.strip())
        if attempt.strip():
            parts.append("RESPONSE:\n" + attempt.strip())
        parts.append("FINAL ANSWER: " + ans.strip())
        text = "\n\n".join(parts)
        if find_benchmark_overlap(text, guard):
            skipped_bench += 1
            continue
        rows.append({"text": text})
        if len(rows) >= int(max_examples):
            break
    if not rows:
        raise ValueError("no usable reasoning-cot rows")
    return rows, {"skipped_benchmark": skipped_bench}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build fine-tuner datasets from local BubbaAI data")
    ap.add_argument("--kind", required=True, choices=("memory", "router", "format-classification", "images", "vision",
                                                      "tool-chat", "chat-messages", "commit-edit", "subagent-pair",
                                                      "reasoning-cot"))
    ap.add_argument("--out", required=True, help="output JSONL file or name inside the datasets folder")
    ap.add_argument("--in", dest="inp", default="", help="input JSONL for format-classification or images")
    ap.add_argument("--images-dir", default="", help="folder of images for --kind vision")
    ap.add_argument("--captions", default="", help="captions file for --kind vision (one line per image: file name, caption)")
    ap.add_argument("--prompt", default="Describe this image.", help="prompt text for --kind vision rows")
    ap.add_argument("--db", default=str(ROOT / "memory" / "memory.db"))
    ap.add_argument("--logs", default=str(ROOT / "logs" / "router-decisions.jsonl"))
    ap.add_argument("--fixed", default=str(ROOT / "config" / "router-fixed-prompts.json"))
    ap.add_argument("--max-examples", type=int, default=2000)
    ap.add_argument("--max-chars", type=int, default=12000, help="skip commit-edit rows longer than this")
    ap.add_argument("--benchmarks-dir", default=None,
                    help="public benchmark data folder for the leakage guard")
    ap.add_argument("--no-benchmark-filter", action="store_true",
                    help="turn off the public benchmark leakage guard (tests only; the guard fails closed without it)")
    ap.add_argument("--holdout-text", action="append", default=[], help="text to keep out of training")
    ap.add_argument("--datasets-dir", default=str(ROOT / "website" / "data" / "finetune" / "datasets"))
    args = ap.parse_args(argv)
    if not args.benchmarks_dir:
        args.benchmarks_dir = str(benchmark_data_dir())

    out = Path(args.out)
    if not out.is_absolute():
        out = Path(args.datasets_dir) / out.name
    out.parent.mkdir(parents=True, exist_ok=True)
    out = unique_path(out.parent, out.name)

    # Build the guard once, fail closed with a plain CLI message; --no-benchmark-filter is the explicit off switch.
    if args.no_benchmark_filter:
        guard = NO_BENCHMARK_GUARD
    else:
        try:
            guard = build_benchmark_guard(args.benchmarks_dir)
        except ValueError as e:
            raise SystemExit(f"error: {e}")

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
    elif args.kind == "vision":
        if not args.images_dir or not args.captions:
            raise SystemExit("--images-dir and --captions are required for --kind vision")
        v_rows, v_info = build_vision_rows(args.images_dir, args.captions, prompt=args.prompt)
        lines = [json.dumps(r, ensure_ascii=False) for r in v_rows]
        note = (f"{v_info['rows']} vision rows from {args.images_dir} and {args.captions}; every image opened "
                f"with Pillow; uncaptioned images in folder: {len(v_info['uncaptioned'])}")
    elif args.kind == "images":
        if not args.inp:
            raise SystemExit("--in is required for images")
        img_rows = load_image_rows(args.inp)
        lines = [json.dumps(r, ensure_ascii=False) for r in img_rows]
        note = f"{len(img_rows)} image + caption rows validated; image paths resolved to absolute"
    elif args.kind == "tool-chat":
        if not args.inp:
            raise SystemExit("--in is required for tool-chat")
        tc_rows, tc_info = build_tool_chat_rows(args.inp, args.max_examples, guard=guard)
        lines = [json.dumps(r, ensure_ascii=False) for r in tc_rows]
        note = (f"{len(tc_rows)} tool-chat rows from {args.inp}; skipped {tc_info['skipped_empty']} rows with empty "
                f"tools or answers, {tc_info['skipped_duplicate']} duplicates, "
                f"{tc_info['skipped_benchmark']} benchmark-overlap")
    elif args.kind == "chat-messages":
        if not args.inp:
            raise SystemExit("--in is required for chat-messages")
        cm_rows = build_chat_message_rows(args.inp, args.max_examples, guard=guard)
        cm_info = {}
        # build_chat_message_rows returns (rows, info); keep the note plain
        if isinstance(cm_rows, tuple):
            cm_rows, cm_info = cm_rows
        lines = [json.dumps(r, ensure_ascii=False) for r in cm_rows]
        note = (f"{len(cm_rows)} chat-message rows from {args.inp} formatted as role transcript text; "
                f"skipped {cm_info.get('skipped_benchmark', 0)} benchmark-overlap")
    elif args.kind == "commit-edit":
        if not args.inp:
            raise SystemExit("--in is required for commit-edit")
        ce_rows, ce_info = build_commit_edit_rows(args.inp, args.max_examples, args.max_chars, guard=guard)
        lines = [json.dumps(r, ensure_ascii=False) for r in ce_rows]
        note = (f"{len(ce_rows)} commit-edit rows from {args.inp} (max chars {args.max_chars}); skipped "
                f"{ce_info['skipped_duplicate']} duplicates, {ce_info['skipped_long']} long, {ce_info['skipped_bad']} bad, "
                f"{ce_info['skipped_benchmark']} benchmark-overlap")
    elif args.kind == "subagent-pair":
        if not args.inp:
            raise SystemExit("--in is required for subagent-pair")
        sp_rows, sp_info = build_subagent_pair_rows(args.inp, args.max_examples, guard=guard)
        lines = [json.dumps(r, ensure_ascii=False) for r in sp_rows]
        note = f"{len(sp_rows)} subagent-pair rows from {args.inp}; skipped {sp_info['skipped_benchmark']} benchmark-overlap"
    elif args.kind == "reasoning-cot":
        if not args.inp:
            raise SystemExit("--in is required for reasoning-cot")
        rc_rows, rc_info = build_reasoning_rows(args.inp, args.max_examples, guard=guard)
        lines = [json.dumps(r, ensure_ascii=False) for r in rc_rows]
        note = f"{len(rc_rows)} reasoning-cot rows from {args.inp}; skipped {rc_info['skipped_benchmark']} benchmark-overlap"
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


# Pass 129 N1: plain leak-check data status and fetch command in one place.
import os

GUARD_DATA_SOURCES = (
    ("gpqa_diamond", "gpqa_diamond/gpqa_diamond.csv"),
    ("mmlu_pro", "mmlu_pro/test.jsonl"),
    ("mmlu_redux", "mmlu_redux/test.jsonl"),
    ("supergpqa", "supergpqa/SuperGPQA-all.jsonl"),
    ("ifeval", "ifeval/ifeval_input_data.jsonl"),
    ("hmmt_feb_2025", "hmmt_feb_2025/problems.json"),
    ("hmmt_nov_2025", "hmmt_nov_2025/problems.json"),
)
GUARD_ONLY_COMMAND = ("python -B scripts/fetch_public_benchmarks.py --only "
                      "gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt")
GUARD_NOT_DOWNLOADED_MESSAGE = (
    "The Fine-tuner leak-check data is not downloaded yet: the public benchmark "
    "prompts and answers used to check a dataset for leakage are not in this copy. "
    "Run this command in a terminal: " + GUARD_ONLY_COMMAND +
    " (or run python -B scripts/fetch_public_benchmarks.py with no --only to get all "
    "public benchmark data), then press Start run again. No dataset is saved and no "
    "run starts until that data is on disk."
)


def benchmark_data_dir(root=None):
    """Official public benchmark data folder.

    Tests may point BUBBA_BENCHMARK_DATA_DIR at a temp folder for the project
    root; a service with its own temp root keeps that root's benchmarks/data.
    """
    raw = os.environ.get("BUBBA_BENCHMARK_DATA_DIR", "").strip()
    base_root = Path(root) if root is not None else ROOT
    if raw and base_root.resolve() == ROOT.resolve():
        return Path(raw)
    return base_root / "benchmarks" / "data"


def benchmark_data_status(bench_dir=None):
    """Plain status for the Fine-tuner page: is the leak-check data on disk yet?"""
    base = Path(bench_dir) if bench_dir else benchmark_data_dir()
    present = [name for name, rel in GUARD_DATA_SOURCES if (base / rel).is_file()]
    missing = [name for name, _rel in GUARD_DATA_SOURCES if name not in present]
    ready = bool(present)
    return {
        "ready": ready,
        "data_dir": str(base),
        "present": present,
        "missing": missing,
        "command": "python -B scripts/fetch_public_benchmarks.py",
        "only_command": GUARD_ONLY_COMMAND,
        "message": ("Public benchmark leak-check data is on disk and ready for the Fine-tuner." if ready
                    else GUARD_NOT_DOWNLOADED_MESSAGE),
    }


if __name__ == "__main__":
    sys.exit(main())
