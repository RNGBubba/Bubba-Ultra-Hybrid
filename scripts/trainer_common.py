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
import hashlib
import json
import os
import re
import shlex
import time
import unicodedata
import zlib
from datetime import datetime, timedelta, timezone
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


def resolve_hf_base(root, cfg, base_hf=None):
    """Single Hugging Face base-path rule for starts, checks and fetchers.

    An absolute base_hf (what first start writes under the chosen folder) is used
    as-is. A relative base_hf goes under hf_base_root when that is set, else under
    the project root. Returns None when no base_hf is set.
    """
    raw = str(base_hf if base_hf is not None
              else ((cfg or {}).get("base_hf") if isinstance(cfg, dict) else "") or "").strip()
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute():
        return p.resolve()
    hf_root = str((cfg or {}).get("hf_base_root") or "").strip() if isinstance(cfg, dict) else ""
    base = Path(hf_root) if hf_root else Path(root)
    if not base.is_absolute():
        base = Path(root) / base
    return (base / p).resolve()


def _norm_path(value):
    return os.path.normcase(os.path.normpath(str(value))) if value else ""


def _contains_path(text, path):
    """True only when a whole command-line argument is the run folder path."""
    if not text or not path:
        return False
    target = _norm_path(path)
    try:
        tokens = shlex.split(str(text), posix=False)
    except Exception:
        tokens = str(text).split()
    for tok in tokens:
        t = tok.strip().strip('"').strip("'")
        if t.lower().startswith("--run-dir="):
            t = t.split("=", 1)[1].strip('"').strip("'")
        if _norm_path(t) == target:
            return True
    return False


def process_creation_time(pid):
    """Return a live PID's start time as UTC ISO text, or '' when unavailable."""
    import process_time as _process_time
    return _process_time.process_creation_time(pid)


def worker_owned_by_run(pid, run_dir, python_exe, info, created=None):
    """One ownership check for a fine-tune worker PID before Stop kills it.

    info is {'pid','name','exe','cmd','created'} from the process lookup, None
    when the PID is gone, or {'error': ...} when the lookup failed. Returns
    (ok, why). When created is given, the live start time must match it.
    """
    if info is None:
        return False, "process is not running"
    if info.get("error"):
        return False, str(info.get("error"))
    if not python_exe:
        return False, "no recorded Python image"
    if _norm_path(info.get("exe") or "") != _norm_path(python_exe):
        return False, f"image is {info.get('exe')!r}, recorded {python_exe!r}"
    cmd = info.get("cmd") or ""
    if "--run-dir" not in cmd.lower():
        return False, "command line has no --run-dir"
    if not _contains_path(cmd, run_dir):
        return False, f"--run-dir does not match {run_dir}"
    if created:
        got_created = str(info.get("created") or "")
        if not got_created:
            return False, "process creation time unavailable"
        if got_created != str(created):
            return False, f"process creation time is {got_created!r}, recorded {created!r}"
    return True, "ok"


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

    def write(self, state, step, loss, message, vram=None, percent=None, extra=None):
        prog = {
            "state": state, "step": int(step), "target_steps": self.target_steps,
            "percent": round(100.0 * step / max(1, self.target_steps), 1) if percent is None else percent,
            "loss": loss, "elapsed_s": self.elapsed(), "session": self.session,
            "updated": now_iso(), "message": message, "last_checkpoint": self.last_checkpoint,
        }
        if vram:
            prog.update(vram)
        if extra:
            prog.update(extra)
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


# ---------- held-out split and evaluation helpers (pass 76) ----------

def normalize_text(value):
    """Case, unicode and whitespace normalization used for content hashes and matching."""
    s = unicodedata.normalize("NFKC", str(value or "")).lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def row_content_text(row):
    """One canonical text per row for the content hash (text, triples and image rows)."""
    if isinstance(row, str):
        return row
    if isinstance(row, dict):
        if isinstance(row.get("text"), str):
            return row["text"]
        if isinstance(row.get("query"), str):
            pos = row.get("positives") or row.get("positive") or ""
            if isinstance(pos, list):
                pos = pos[0] if pos else ""
            negs = row.get("negatives") or []
            return json.dumps([row.get("query"), pos, negs], ensure_ascii=False, sort_keys=True)
        if isinstance(row.get("image"), str) or isinstance(row.get("prompt"), str):
            return json.dumps([row.get("image"), row.get("prompt"), row.get("answer")], ensure_ascii=False, sort_keys=True)
    return json.dumps(row, ensure_ascii=False, sort_keys=True)


def content_sha256(row):
    return hashlib.sha256(normalize_text(row_content_text(row)).encode("utf-8")).hexdigest()


# Near-duplicate check used by the held-out split (pass 80): 5-token shingles,
# Jaccard >= 0.85 or containment >= 0.90. A pair like this must never be split
# across train and held-out.
NEAR_DUP_SHINGLE_TOKENS = 5
NEAR_DUP_JACCARD = 0.85
NEAR_DUP_CONTAINMENT = 0.90
NEAR_DUP_MIN_SHARED = 3


def _near_shingles(row, n=NEAR_DUP_SHINGLE_TOKENS):
    tokens = normalize_text(row_content_text(row)).split()
    if len(tokens) < n + 2:
        return frozenset()
    out = set()
    for i in range(len(tokens) - n + 1):
        out.add(zlib.crc32(" ".join(tokens[i:i + n]).encode("utf-8")))
    return frozenset(out)


def _near_pair(sa, sb):
    """Return (is_near, jaccard, containment) for two shingle sets."""
    if not sa or not sb:
        return False, 0.0, 0.0
    inter = len(sa & sb)
    if inter < NEAR_DUP_MIN_SHARED:
        return False, 0.0, 0.0
    jac = inter / len(sa | sb)
    cont = inter / min(len(sa), len(sb))
    return (jac >= NEAR_DUP_JACCARD or cont >= NEAR_DUP_CONTAINMENT), round(jac, 4), round(cont, 4)


def make_heldout_split(rows, seed=42, holdout_fraction=0.1):
    """Deterministic held-out split by row id, content hash and near-duplicate clusters.

    Exact duplicates and near-duplicate rows (5-token shingle Jaccard >= 0.85 or
    containment >= 0.90) always stay on the same side. The split is made before
    training. Returns (train_rows, eval_rows, meta); meta lists the row ids and
    content hashes of both sides and the overlap counts (must be 0).
    """
    items = list(rows)
    n = len(items)
    if n < 2:
        raise ValueError("held-out split needs at least 2 rows")
    tagged = [{"row_id": f"r{i:05d}", "content_sha256": content_sha256(r), "row": r,
               "near": _near_shingles(r)} for i, r in enumerate(items, 1)]
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    by_hash = {}
    for i, t in enumerate(tagged):
        by_hash.setdefault(t["content_sha256"], []).append(i)
    for idxs in by_hash.values():
        for j in idxs[1:]:
            union(idxs[0], j)
    shingle_index = {}
    for i, t in enumerate(tagged):
        for sh in t["near"]:
            shingle_index.setdefault(sh, []).append(i)
    near_merged = 0
    for i, t in enumerate(tagged):
        votes = {}
        for sh in t["near"]:
            for j in shingle_index.get(sh, ()):
                if j > i:
                    votes[j] = votes.get(j, 0) + 1
        for j, cnt in votes.items():
            if cnt < NEAR_DUP_MIN_SHARED:
                continue
            sj = tagged[j]["near"]
            inter = cnt
            jac = inter / (len(t["near"]) + len(sj) - inter)
            cont = inter / min(len(t["near"]), len(sj))
            if jac >= NEAR_DUP_JACCARD or cont >= NEAR_DUP_CONTAINMENT:
                if find(i) != find(j):
                    union(i, j)
                    near_merged += 1
    clusters = {}
    for i, t in enumerate(tagged):
        clusters.setdefault(find(i), []).append(t)
    cluster_key = {root: min(m["content_sha256"] for m in members) for root, members in clusters.items()}
    order = sorted(clusters, key=lambda root: hashlib.sha256(f"{int(seed)}|{cluster_key[root]}".encode("utf-8")).hexdigest())
    want = max(1, int(round(n * float(holdout_fraction))))
    want = min(want, n - 1)
    eval_roots, taken = set(), 0
    for root in order:
        size = len(clusters[root])
        if taken >= want:
            break
        if taken + size >= n:
            continue
        eval_roots.add(root)
        taken += size
    if not eval_roots:
        # The first cluster may hold every row; a held-out split is then impossible.
        root0 = order[0]
        if len(clusters[root0]) >= n:
            raise ValueError("could not make a non-empty held-out split: all rows are exact or near duplicates of each other")
        eval_roots.add(root0)
    train = [t for i, t in enumerate(tagged) if find(i) not in eval_roots]
    evals = [t for i, t in enumerate(tagged) if find(i) in eval_roots]
    if not train or not evals:
        raise ValueError("could not make a non-empty held-out split")
    meta = {
        "format": "bubba-heldout-split-v1", "seed": int(seed), "holdout_fraction": float(holdout_fraction),
        "rows_total": n, "train_rows": len(train), "eval_rows": len(evals),
        "train_row_ids": [t["row_id"] for t in train], "eval_row_ids": [t["row_id"] for t in evals],
        "train_content_sha256": [t["content_sha256"] for t in train],
        "eval_content_sha256": [t["content_sha256"] for t in evals],
        "overlap_row_ids": 0, "overlap_content_sha256": 0,
        "near_duplicate_check": {"shingle_tokens": NEAR_DUP_SHINGLE_TOKENS, "jaccard_threshold": NEAR_DUP_JACCARD,
                                 "containment_threshold": NEAR_DUP_CONTAINMENT, "clusters_merged": near_merged,
                                 "cross_pairs": 0},
        "method": ("deterministic by sha256(seed|cluster key); all rows with the same content hash or a near-duplicate "
                   "match (5-token shingle Jaccard >= 0.85 or containment >= 0.90) stay on one side; row ids are the "
                   "original 1-based line ids r00001..."),
    }
    return [t["row"] for t in train], [t["row"] for t in evals], meta


def verify_split_no_overlap(train_rows, eval_rows, train_ids=None, eval_ids=None):
    """Check again that train and eval share no row id, content hash or near-duplicate pair.

    Raises ValueError on any overlap. Returns a small plain evidence dict.
    """
    train_rows, eval_rows = list(train_rows), list(eval_rows)
    tids = list(train_ids) if train_ids is not None else [f"r{i:05d}" for i in range(1, len(train_rows) + 1)]
    eids = list(eval_ids) if eval_ids is not None else [f"r{i:05d}" for i in range(len(train_rows) + 1, len(train_rows) + len(eval_rows) + 1)]
    hashes_t = {content_sha256(r) for r in train_rows}
    hashes_e = {content_sha256(r) for r in eval_rows}
    id_overlap = sorted(set(tids) & set(eids))
    hash_overlap = sorted(hashes_t & hashes_e)
    if id_overlap or hash_overlap:
        raise ValueError(f"held-out overlap: {len(id_overlap)} shared row id(s), {len(hash_overlap)} shared content hash(es)")
    train_sh = [_near_shingles(r) for r in train_rows]
    index = {}
    for i, sh in enumerate(train_sh):
        for s in sh:
            index.setdefault(s, []).append(i)
    near_cross = []
    for j, r in enumerate(eval_rows):
        sh = _near_shingles(r)
        if not sh:
            continue
        votes = {}
        for s in sh:
            for i in index.get(s, ()):
                votes[i] = votes.get(i, 0) + 1
        for i, cnt in votes.items():
            if cnt < NEAR_DUP_MIN_SHARED:
                continue
            tsh = train_sh[i]
            jac = cnt / (len(sh) + len(tsh) - cnt)
            cont = cnt / min(len(sh), len(tsh))
            if jac >= NEAR_DUP_JACCARD or cont >= NEAR_DUP_CONTAINMENT:
                near_cross.append({"train_id": tids[i], "eval_id": eids[j], "jaccard": round(jac, 3),
                                   "containment": round(cont, 3)})
    if near_cross:
        ex = near_cross[0]
        raise ValueError(f"held-out near-duplicate overlap: {len(near_cross)} near-duplicate row pair(s) cross train "
                         f"and held-out (for example {ex['train_id']} and {ex['eval_id']})")
    return {"ok": True, "train_rows": len(train_rows), "eval_rows": len(eval_rows),
            "overlap_row_ids": 0, "overlap_content_sha256": 0,
            "near_duplicate_cross_pairs": 0,
            "near_duplicate_check": {"shingle_tokens": NEAR_DUP_SHINGLE_TOKENS,
                                     "jaccard_threshold": NEAR_DUP_JACCARD,
                                     "containment_threshold": NEAR_DUP_CONTAINMENT,
                                     "cross_pairs": 0},
            "train_content_sha256": sorted(hashes_t), "eval_content_sha256": sorted(hashes_e)}


def verify_eval_disjoint(train_rows, eval_rows):
    """Eval-time disjointness check (called by the trainers right before measuring held-out loss)."""
    return verify_split_no_overlap(train_rows, eval_rows)


def heldout_labels(base_before_label, base_after_label, resume_path, start_step, after_resumed_label=None):
    """Honest labels for the held-out before/after losses.

    The four target trainers load the saved checkpoint before they measure the before loss,
    so on a resumed run that number is the resumed checkpoint, not the base model. The main
    trainer measures before loading the checkpoint, so it passes resume_path=None here.
    """
    if resume_path:
        before = (f"Resumed checkpoint at step {int(start_step or 0)} before this session "
                  "(held-out loss; not the base model)")
        after = after_resumed_label or ("After this session, merged weights (held-out loss; training started "
                                        "from the resumed checkpoint)")
        return {"before_kind": "resumed_checkpoint", "before_resumed": True, "before_step": int(start_step or 0),
                "before_label": before, "after_label": after}
    return {"before_kind": "base", "before_resumed": False, "before_step": 0,
            "before_label": base_before_label, "after_label": base_after_label}


def write_heldout_eval(run_dir, doc):
    doc = dict(doc)
    doc.setdefault("format", "bubba-heldout-eval-v1")
    doc.setdefault("updated", now_iso())
    atomic_json(Path(run_dir) / "heldout_eval.json", doc)
    return doc


def merge_lora_fixture(base_tensors, lora_deltas):
    """Pure-Python fixture check for merge arithmetic (no torch, no model).

    Adds each LoRA delta to its target tensor and leaves every other base tensor
    untouched. Returns (merged, untouched) where untouched is a copy of the base
    tensors that had no delta. This proves the fixture arithmetic only; the real
    merge runs in scripts/export_finetune_model.py / export_trainer_target.py
    on the owner's PC.
    """
    merged = {k: list(v) for k, v in base_tensors.items()}
    for k, delta in (lora_deltas or {}).items():
        if k not in base_tensors:
            raise KeyError(f"LoRA delta targets an unknown tensor: {k}")
        b = list(base_tensors[k])
        d = list(delta)
        if len(b) != len(d):
            raise ValueError(f"LoRA delta size mismatch for {k}: {len(d)} vs {len(b)}")
        merged[k] = [float(x) + float(y) for x, y in zip(b, d)]
    untouched = {k: list(v) for k, v in base_tensors.items() if k not in (lora_deltas or {})}
    return merged, untouched
