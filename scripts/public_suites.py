#!/usr/bin/env python3
"""Pass 116: three public-style benchmark suites.

These suites are built the way the official public benchmarks in
scripts/public_bench.py are built (catalog entry, pinned dataset folder with a
manifest, loader, prompt builder, code scorer and a saved run). They mirror
three public benchmark families, and they are NOT official leaderboard runs:

1. livecodebench_style  - LiveCodeBench-style coding suite (contest-style
   problems with hidden tests, contest date cut-off, pass@1 per problem).
   The official dataset is download-only (fair-use problem statements; code
   harness is MIT), so a small hand-made sample ships for offline runs and
   scripts/fetch_public_benchmarks.py --only livecodebench_style pulls the
   official release_v6 files at run time.

2. bfcl_style           - BFCL-style tool-calling suite (single-turn tool
   call, multiple-choice tool choice, and multi-turn chains). Scoring follows
   BFCL V4 where it applies: AST-style call check (name, required and allowed
   parameters), per-turn state and response checks for multi-turn, and V4's
   category weights (Non-Live 10, Live 10, Irrelevance 10, Multi-Turn 30,
   Agentic 40) renormalised over the segments this offline suite covers.

3. longctx_style        - Long-context suite: the same task family (a fact
   recall item and a 4-way accuracy item) at 8k, 32k, 128k and 256k windows.
   Accuracy and recall come from the code scorer; tokens per second comes from
   llama-server timings and is reported separately.

Sources (read 2026-12-27):
- LiveCodeBench repo: https://github.com/LiveCodeBench/LiveCodeBench
- LiveCodeBench scores: https://github.com/LiveCodeBench/LiveCodeBench/blob/main/lcb_runner/evaluation/compute_scores.py
- LiveCodeBench data: https://huggingface.co/datasets/livecodebench/code_generation_lite
- BFCL repo: https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard
- BFCL V4 weights: https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/CHANGELOG.md
- BFCL paper: https://raw.githubusercontent.com/mlresearch/v267/main/assets/patil25a/patil25a.pdf
- RULER: https://github.com/NVIDIA/RULER and https://arxiv.org/abs/2404.06654
- LongBench v2: https://github.com/THUDM/LongBench
"""
import ast
import base64
import hashlib
import json
import math
import os
import pickle
import random
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

VERSION = "ps116-1"
SOURCE_READ_DATE = "2026-12-27"

LIVE_CODE_URL = "https://github.com/LiveCodeBench/LiveCodeBench"
LIVE_CODE_SCORES_URL = ("https://github.com/LiveCodeBench/LiveCodeBench/blob/main/"
                        "lcb_runner/evaluation/compute_scores.py")
LIVE_CODE_DATA_URL = "https://huggingface.co/datasets/livecodebench/code_generation_lite"
BFCL_URL = "https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard"
BFCL_CHANGELOG_URL = ("https://github.com/ShishirPatil/gorilla/blob/main/"
                      "berkeley-function-call-leaderboard/CHANGELOG.md")
BFCL_PAPER_URL = "https://raw.githubusercontent.com/mlresearch/v267/main/assets/patil25a/patil25a.pdf"
RULER_URL = "https://github.com/NVIDIA/RULER"
RULER_PAPER_URL = "https://arxiv.org/abs/2404.06654"
LONGBENCH_URL = "https://github.com/THUDM/LongBench"

LIVE_CODE_RELEASE = "release_v6"
LIVE_CODE_START = "2023-05-01"
LIVE_CODE_CUTOFF = "2025-04-30"
LIVE_CODE_PIN = "0fe84c3912ea0c4d4a78037083943e8f0c4dd505"
LIVE_CODE_EXPECTED = 1055
LIVE_CODE_SAMPLE_N = 8

BFCL_SPEC = "BFCL V4 (2025-07-17 release, 22 scoring categories)"
BFCL_WEIGHTS = {"non_live": 0.10, "live": 0.10, "irrelevance": 0.10,
                "multi_turn": 0.30, "agentic": 0.40}
BFCL_SAMPLE_N = 12

LONGCTX_WINDOWS = [(8192, "8k"), (32768, "32k"), (131072, "128k"), (262144, "256k")]
LONGCTX_PER_WINDOW = 4
LONGCTX_QUICK_PER_WINDOW = 2
LONGCTX_FULL_N = len(LONGCTX_WINDOWS) * LONGCTX_PER_WINDOW
LONGCTX_QUICK_N = len(LONGCTX_WINDOWS) * LONGCTX_QUICK_PER_WINDOW

LETTERS = "ABCD"

SUITES = [
    {
        "id": "livecodebench_style",
        "title": "LiveCodeBench-style coding",
        "category": "Coding",
        "runnable": True,
        "quick_n": 4,
        "full_expected": LIVE_CODE_EXPECTED,
        "offline_sample_n": LIVE_CODE_SAMPLE_N,
        "licence": "MIT (LiveCodeBench harness); problem data download-only",
        "source_label": "LiveCodeBench (official repo and data)",
        "source_url": LIVE_CODE_URL,
        "source_urls": [LIVE_CODE_URL, LIVE_CODE_SCORES_URL, LIVE_CODE_DATA_URL],
        "spec_version": f"LiveCodeBench {LIVE_CODE_RELEASE} (2023-05-01 to 2025-04-30)",
        "scoring": (
            "Code generation with hidden tests. The reply is the extracted Python code; it is run "
            "against every stored test for that problem with a time limit in a separate Python "
            "process. A problem passes when all its tests pass. The score is pass@1 = mean over "
            "problems of the pass@1 of that problem (one sample per problem, so pass@1 is 1 or 0 "
            "per problem); the official formula from compute_scores.py is used for pass@k."
        ),
        "data_note": (
            f"Offline sample: {LIVE_CODE_SAMPLE_N} hand-made contest-style problems with hidden "
            f"tests, dated in the {LIVE_CODE_RELEASE} window. Official set: {LIVE_CODE_EXPECTED} "
            f"problems from livecodebench/code_generation_lite at commit {LIVE_CODE_PIN[:12]}, "
            "download-only through scripts/fetch_public_benchmarks.py --only livecodebench_style."
        ),
        "limits": (
            f"Sample size is small ({LIVE_CODE_SAMPLE_N} hand-made problems, not official problems). "
            f"Cut-off: default contest window {LIVE_CODE_START} to {LIVE_CODE_CUTOFF} "
            f"({LIVE_CODE_RELEASE}); problems dated after the cut-off are excluded. Our sample is "
            "easier than the real release (easy/medium problems, short tests) and our runner is less "
            "safe than the official Linux container sandbox: it runs code in a separate Python "
            "process with a time limit, not Docker. Official pass@1 uses 10 samples at temperature "
            "0.2; our run uses 1 sample at temperature 0, so our number is a guide, not comparable."
        ),
        "help": (
            "LiveCodeBench-style coding suite. Mirrors LiveCodeBench release_v6 (May 2023 to April "
            "2025) pass@1. Offline sample is hand-made and small; official data is download-only. "
            "Sources: " + LIVE_CODE_URL + " ; " + LIVE_CODE_SCORES_URL + " ; " + LIVE_CODE_DATA_URL
        ),
        "estimate_quick": "about 4 minutes (4 problems, offline sample)",
        "estimate_full": f"about 10 minutes on the {LIVE_CODE_SAMPLE_N}-problem offline sample; "
                         f"the official {LIVE_CODE_EXPECTED} problems take hours",
        "scorer_name": "LiveCodeBench-style hidden-test pass@1 (official pass@1 formula)",
        "max_tokens": 2048,
    },
    {
        "id": "bfcl_style",
        "title": "BFCL-style tool calling",
        "category": "Tool calling",
        "runnable": True,
        "quick_n": 6,
        "full_expected": BFCL_SAMPLE_N,
        "offline_sample_n": BFCL_SAMPLE_N,
        "licence": "Own sample (CC0-1.0); BFCL repo Apache-2.0",
        "source_label": "Berkeley Function Calling Leaderboard V4 (BFCL)",
        "source_url": BFCL_URL,
        "source_urls": [BFCL_URL, BFCL_CHANGELOG_URL, BFCL_PAPER_URL],
        "spec_version": BFCL_SPEC,
        "scoring": (
            "Three task kinds scored with BFCL V4 rules where they apply. Multiple-choice tool "
            "choice: the chosen option letter must equal the gold tool. Single-turn call: one tool "
            "call is parsed from the reply (JSON or Python call syntax); the function name must "
            "match, every required parameter must be present, no unexpected parameter may appear, "
            "and each value must be one of the allowed values or the declared type (BFCL AST "
            "checker rules). Multi-turn chain: model calls are replayed turn by turn on a small "
            "stateful backend; after every turn with ground truth the public state must equal the "
            "ground-truth state and every ground-truth call result must appear in the model's "
            "results so far (BFCL state and response checker rules). Entry passes only if every "
            "checked turn passes. Category scores are the percent correct; the reported covered "
            "overall applies BFCL V4 weights (Non-Live 10, Live 10, Irrelevance 10, Multi-Turn 30, "
            "Agentic 40) renormalised over the segments present here."
        ),
        "data_note": (
            f"Offline sample: {BFCL_SAMPLE_N} hand-made items (4 multiple-choice, 4 single-turn, "
            "4 multi-turn chains), deterministic and shipped. Official BFCL V4 data is in the "
            "BFCL repo under Apache-2.0 and is not shipped here."
        ),
        "limits": (
            f"Sample size is small ({BFCL_SAMPLE_N} hand-made items). Spec version: {BFCL_SPEC}. "
            "This suite does not cover BFCL's Live, Irrelevance, Agentic (Web Search, Memory) or "
            "parallel categories, and the multiple-choice tool-choice kind is our added form (BFCL's "
            "own 'multiple' category expects a call, not a letter). Multi-turn turns are replayed "
            "as separate chat calls with the earlier transcript in the prompt, not native tool-call "
            "messages. Our version is easier than full BFCL V4 and the covered overall is not an "
            "official BFCL V4 score."
        ),
        "help": (
            "BFCL-style tool-calling suite. Mirrors BFCL V4 scoring rules for single-turn calls, "
            "multiple-choice tool choice and multi-turn chains. Sources: " + BFCL_URL + " ; "
            + BFCL_CHANGELOG_URL + " ; " + BFCL_PAPER_URL
        ),
        "estimate_quick": "about 5 minutes (6 items, offline sample)",
        "estimate_full": f"about 10 minutes on the {BFCL_SAMPLE_N}-item offline sample; official "
                         "BFCL V4 has over 5,000 scoring entries and takes much longer",
        "scorer_name": "BFCL-style AST, state and response tool-call checker (BFCL V4 rules)",
        "max_tokens": 2048,
    },
    {
        "id": "longctx_style",
        "title": "Long-context recall and accuracy (8k to 256k)",
        "category": "Long context",
        "runnable": True,
        "quick_n": LONGCTX_QUICK_N,
        "full_expected": LONGCTX_FULL_N,
        "offline_sample_n": LONGCTX_FULL_N,
        "licence": "CC0-1.0 (this project's own synthetic generator)",
        "source_label": "RULER and LongBench v2 (protocol reference)",
        "source_url": RULER_URL,
        "source_urls": [RULER_URL, RULER_PAPER_URL, LONGBENCH_URL],
        "spec_version": "RULER-style configurable long-context recall (COLM 2024) with LongBench v2 style multiple choice",
        "scoring": (
            "Same task family at 8k, 32k, 128k and 256k windows: a free-form recall item (find a "
            "hidden code and answer with it) and a 4-way accuracy item (find a policy fact and pick "
            "the matching option). A recall item is correct when the answer code appears exactly "
            "in the reply; an accuracy item is correct when the chosen letter matches. The overall "
            "score is the percent of items correct from the code scorer. Output and prompt tokens "
            "per second come from llama-server timings and are reported separately per window; "
            "they never change the accuracy score."
        ),
        "data_note": (
            f"Synthetic, generated from a fixed seed: {LONGCTX_FULL_N} items = {LONGCTX_PER_WINDOW} "
            f"per window at 8k, 32k, 128k and 256k (Quick sample: {LONGCTX_QUICK_N} items, "
            f"{LONGCTX_QUICK_PER_WINDOW} per window). No external data needed."
        ),
        "limits": (
            f"Sample size is small ({LONGCTX_FULL_N} items; {LONGCTX_QUICK_N} quick). Windows are "
            "filled by an estimated token count (about 0.75 English words per token); the real "
            "prompt token count comes from llama-server and is saved with the run. This is not "
            "RULER's 13 tasks or LongBench v2's 503 questions: it is one recall family and one "
            "accuracy family per window, simpler than both public benchmarks. Speed is measured "
            "only for model-only calls; a full-stack run has no tok/s from llama-server timings."
        ),
        "help": (
            "Long-context suite: the same recall and 4-way accuracy tasks at 8k, 32k, 128k and "
            "256k. Accuracy and tokens per second are reported separately. Protocol references: "
            + RULER_URL + " ; " + RULER_PAPER_URL + " ; " + LONGBENCH_URL
        ),
        "estimate_quick": "about 25 to 45 minutes (8 items across 8k, 32k, 128k, 256k)",
        "estimate_full": "about 50 to 90 minutes (16 items across 8k, 32k, 128k, 256k)",
        "scorer_name": "long-context recall exact match and 4-way accuracy letter match",
        "max_tokens": 64,
        "windows": ["8k", "32k", "128k", "256k"],
    },
]
SUITE_BY_ID = {s["id"]: s for s in SUITES}
SUITE_IDS = [s["id"] for s in SUITES]


def is_suite(bench_id):
    return str(bench_id or "") in SUITE_BY_ID


def suite_by_id(bench_id):
    s = SUITE_BY_ID.get(str(bench_id or "").strip())
    if not s:
        raise ValueError(f"unknown public-style suite {bench_id!r}")
    return s


def source_urls(bench_id):
    return list(suite_by_id(bench_id).get("source_urls") or [])


def limits_text(bench_id):
    return suite_by_id(bench_id).get("limits") or ""


def help_text(bench_id):
    return suite_by_id(bench_id).get("help") or ""


# ---------------------------------------------------------------------------
# Manifest / status / payload
# ---------------------------------------------------------------------------

def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _file_entry(data):
    return {"sha256": _sha256_bytes(data), "bytes": len(data)}


def suite_status_one(data_dir, bench_id):
    """Presence and manifest facts for one suite (same shape as public_bench.dataset_status)."""
    d = Path(data_dir) / bench_id
    man_path = d / "manifest.json"
    try:
        man = json.loads(man_path.read_text(encoding="utf-8"))
    except Exception:
        man = None
    files = (man or {}).get("files") or {}
    present = bool(man) and all((d / name).is_file() for name in files)
    s = SUITE_BY_ID.get(bench_id) or {}
    return {
        "present": present, "runnable": True,
        "items": int(man.get("item_count") or 0) if man else None,
        "items_expected": s.get("full_expected"),
        "revision": (man or {}).get("revision") or "",
        "licence": (man or {}).get("licence") or s.get("licence") or "",
        "downloaded": (man or {}).get("downloaded") or "",
        "source_url": (man or {}).get("source_url") or s.get("source_url") or "",
        "files": sorted(files.keys()),
        "offline_sample": bool((man or {}).get("offline_sample")),
    }


def dataset_status(data_dir):
    return {sid: suite_status_one(data_dir, sid) for sid in SUITE_IDS}


def suite_payload(root, data_dir):
    """Catalog entries and data status for the three suites, for the page and API."""
    root = Path(root)
    st = dataset_status(data_dir)
    out = []
    for s in SUITES:
        sid = s["id"]
        status = st.get(sid) or {}
        out.append({
            "id": sid, "title": s["title"], "category": s["category"], "runnable": True,
            "quick_n": s.get("quick_n"), "full_expected": s.get("full_expected"),
            "offline_sample_n": s.get("offline_sample_n"),
            "licence": s.get("licence") or "", "scoring": s.get("scoring") or "",
            "data_note": s.get("data_note") or "", "limits": s.get("limits") or "",
            "help": s.get("help") or "", "spec_version": s.get("spec_version") or "",
            "source_label": s.get("source_label") or "", "source_url": s.get("source_url") or "",
            "source_urls": list(s.get("source_urls") or []),
            "estimate_quick": s.get("estimate_quick") or "",
            "estimate_full": s.get("estimate_full") or "",
            "windows": list(s.get("windows") or []),
            "scorer_name": s.get("scorer_name") or "",
            "data_present": bool(status.get("present")), "items": status.get("items"),
            "revision": status.get("revision") or "", "downloaded": status.get("downloaded") or "",
            "source_read": SOURCE_READ_DATE, "public_suite": True,
        })
    return out


# ---------------------------------------------------------------------------
# Sample loaders
# ---------------------------------------------------------------------------

def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _lcb_keep(item):
    """Enforce the release_v6 date window when a contest date is present."""
    d = str(item.get("contest_date") or "").strip()[:10]
    if not d:
        return True
    return LIVE_CODE_START <= d <= LIVE_CODE_CUTOFF


def _lcb_normalize(item):
    out = dict(item)
    if "tests" not in out:
        out["tests"] = []
    if "public_tests" not in out:
        out["public_tests"] = []
    if "difficulty" not in out:
        out["difficulty"] = "unknown"
    if "contest_date" not in out:
        out["contest_date"] = ""
    if "starter_code" not in out:
        out["starter_code"] = ""
    return out


def load_livecodebench_style(data_dir):
    d = Path(data_dir) / "livecodebench_style"
    official = d / "official.jsonl"
    if official.is_file():
        items = []
        with open(official, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if isinstance(row, dict):
                    items.append(_lcb_normalize(row))
        items = [it for it in items if _lcb_keep(it)]
        if items:
            return items
    # offline fallback: the shipped hand-made sample
    raw = _read_json(d / "sample.json")
    items = [_lcb_normalize(it) for it in raw]
    return [it for it in items if _lcb_keep(it)]


def load_bfcl_style(data_dir):
    d = Path(data_dir) / "bfcl_style"
    raw = _read_json(d / "sample.json")
    return [dict(it) for it in raw]


def longctx_spec(data_dir):
    d = Path(data_dir) / "longctx_style"
    try:
        spec = _read_json(d / "spec.json")
        if isinstance(spec, dict):
            return spec
    except Exception:
        pass
    return {"seed": 20261227, "windows": [w for w, _ in LONGCTX_WINDOWS],
            "per_window": LONGCTX_PER_WINDOW, "quick_per_window": LONGCTX_QUICK_PER_WINDOW,
            "generator": "longctx-gen-1"}


_VOCAB = (
    "river garden bridge archive library morning report ledger valley harbor market window "
    "letter paper stone path tree shadow season weather study note record chapter page table "
    "harbor gate keeper visitor survey measure stream bank bird box order date place story "
    "system method value question answer problem result number list field group level range "
    "count sum item unit code rule plan task mark score test check step turn time zone"
).split()


def longctx_window_label(window):
    for w, label in LONGCTX_WINDOWS:
        if w == window:
            return label
    return str(window)


def longctx_make_item(spec, window, kind, idx):
    """Generate one deterministic long-context item: haystack plus a hidden fact and a question."""
    label = longctx_window_label(int(window))
    seed = int(spec.get("seed") or 20261227)
    key_num = f"{seed}:{label}:{kind}:{idx}"
    h = int(hashlib.sha256(key_num.encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(h)
    code = f"{100000 + (h % 900000)}"
    vault = "vault-" + hashlib.sha256((key_num + ":key").encode("utf-8")).hexdigest()[:6]
    # About 0.75 English words per token, so words = target tokens * 0.75.
    target = int(window)
    n_words = max(64, int(target * 0.75))
    words = [rng.choice(_VOCAB) for _ in range(n_words)]
    depth = [0.10, 0.35, 0.60, 0.85][idx % 4]
    at = min(n_words - 1, max(1, int(n_words * depth)))
    if kind == "recall":
        fact = f" Important notice: the access code for {vault} is {code}. "
        words.insert(at, fact)
        haystack = " ".join(words).replace("  ", " ")
        question = (f"Read the document above. What is the access code for {vault}? "
                    "Reply with only the code.")
        choices = []
        answer_index = None
        answer = code
    else:
        fact = f" Important policy: the {vault} window uses reference code {code}. "
        words.insert(at, fact)
        haystack = " ".join(words).replace("  ", " ")
        wrong = []
        n = int(code)
        for delta in (17, 43, 91):
            wrong.append(str(n + delta))
        options = [code] + wrong
        rng.shuffle(options)
        answer_index = options.index(code)
        choices = options
        question = (f"Read the document above. According to the document, what is the reference "
                    f"code for {vault}?")
        answer = code
    prompt = (
        "You are given a long document and one question about it.\n\n"
        "Document:\n" + haystack + "\n\n"
        "Question: " + question
    )
    if kind == "accuracy":
        prompt += "\n\nChoices:\n" + "\n".join(
            f"{LETTERS[i]}. {c}" for i, c in enumerate(choices))
        prompt += '\n\nReply with JSON like {"answer": "A"} using only the choice letter.'
    item = {
        "id": f"longctx-{label}-{kind}-{idx + 1}",
        "window": int(window), "window_label": label, "kind": kind,
        "target_tokens_est": target, "prompt_tokens_est": target,
        "words": n_words, "vault": vault, "answer": answer,
        "choices": choices, "answer_index": answer_index,
        "question": question, "prompt": prompt,
        "depth": depth,
    }
    return item


def load_longctx_style(data_dir):
    spec = longctx_spec(data_dir)
    per = max(1, int(spec.get("per_window") or LONGCTX_PER_WINDOW))
    items = []
    for window, label in LONGCTX_WINDOWS:
        kinds = ["recall", "accuracy"]
        for idx in range(per):
            kind = kinds[idx % 2]
            items.append(longctx_make_item(spec, window, kind, idx))
    return items


def load_items(bench_id, data_dir):
    sid = str(bench_id or "")
    if sid == "livecodebench_style":
        return load_livecodebench_style(data_dir)
    if sid == "bfcl_style":
        return load_bfcl_style(data_dir)
    if sid == "longctx_style":
        return load_longctx_style(data_dir)
    raise ValueError(f"no public-style suite loader for {bench_id!r}")


def sample_items(bench_id, items, size, seed=20261225):
    s = suite_by_id(bench_id)
    if size not in ("quick", "full"):
        raise ValueError("size must be quick or full")
    if bench_id == "longctx_style":
        if size == "full":
            picked = list(items)
        else:
            spec_per = LONGCTX_QUICK_PER_WINDOW
            seen = {}
            picked = []
            for it in items:
                lb = it.get("window_label")
                seen[lb] = seen.get(lb, 0)
                if seen[lb] < spec_per:
                    picked.append(it)
                    seen[lb] += 1
    else:
        if size == "full":
            picked = list(items)
        else:
            n = min(int(s.get("quick_n") or 100), len(items))
            order = {it["id"]: i for i, it in enumerate(items)}
            ranked = sorted(items, key=lambda it: hashlib.sha256(
                f"{int(seed)}:{it['id']}".encode("utf-8")).hexdigest())
            picked = sorted(ranked[:n], key=lambda it: order[it["id"]])
    info = {"size": size, "is_sample": size == "quick", "n": len(picked), "of": len(items),
            "seed": int(seed) if size == "quick" else None,
            "label": ("Quick sample" if size == "quick" else "Full set")}
    if size == "quick" and len(picked) == len(items):
        info["note"] = ("The whole set is smaller than one Quick sample; this Quick run uses every "
                        "item and is still shown as a sample.")
    return picked, info


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def build_messages(bench_id, item):
    sid = str(bench_id or "")
    if sid == "livecodebench_style":
        text = (
            "You will be given a Python programming problem and will write a correct Python 3 "
            "program that matches the specification and passes all tests.\n\n"
            "Question:\n" + str(item.get("question") or "") + "\n\n"
            + (("Starter code:\n```python\n" + str(item.get("starter_code") or "") + "\n```\n\n")
               if item.get("starter_code") else "")
            + "Write the full Python 3 code in one ```python code block. Use the function name from "
              "the starter code and read inputs with the function arguments."
        )
        return [{"role": "user", "content": text}]
    if sid == "bfcl_style":
        cat = item.get("category") or "single_turn"
        tools = json.dumps(item.get("tools") or [], ensure_ascii=False)
        if cat == "multiple_choice":
            lines = [
                "You must choose one tool to call for the user request.",
                "Available tools (JSON): " + tools,
                "User request: " + str(item.get("request") or ""),
                "Choices:",
            ]
            for i, c in enumerate(item.get("choices") or []):
                lines.append(f"{LETTERS[i]}. {c}")
            lines.append('Reply with JSON like {"answer": "A"} using only the choice letter.')
            return [{"role": "user", "content": "\n".join(lines)}]
        if cat == "multi_turn_chain":
            return bfcl_turn_messages(item, 0, [])
        lines = [
            "You have tools available (JSON tool docs): " + tools,
            "User request: " + str(item.get("request") or ""),
            'Reply with exactly one JSON tool call: {"name": "tool_name", "arguments": {...}} '
            "using the tool name and parameter names from the tool docs. If no call is needed, "
            'reply {"name": "", "arguments": {}}.',
        ]
        return [{"role": "user", "content": "\n".join(lines)}]
    if sid == "longctx_style":
        return [{"role": "user", "content": str(item.get("prompt") or "")}]
    raise ValueError(f"no public-style suite prompt builder for {bench_id!r}")


def bfcl_turn_messages(item, turn_index, history):
    """Messages for one turn of a BFCL-style multi-turn chain (earlier transcript included)."""
    tools = json.dumps(item.get("tools") or [], ensure_ascii=False)
    turns = item.get("turns") or []
    turn = turns[turn_index] if 0 <= turn_index < len(turns) else {}
    parts = []
    if history:
        parts.append("Earlier conversation (turn, user, assistant reply, executed results):")
        for h in history:
            parts.append(json.dumps(h, ensure_ascii=False))
        parts.append("")
    parts += [
        f"Turn {turn_index + 1} of {len(turns)}.",
        "Available tools (JSON tool docs): " + tools,
        "User request: " + str(turn.get("user") or ""),
        'Reply with a JSON list of tool calls [{"name": "tool_name", "arguments": {...}}]. '
        "Use [] when no call is needed.",
    ]
    return [{"role": "user", "content": "\n".join(parts)}]


# ---------------------------------------------------------------------------
# LiveCodeBench-style scorer
# ---------------------------------------------------------------------------

_CODE_BLOCK_RE = re.compile(r"```(?:python|py)?\s*\n?(.*?)```", re.S | re.I)
_LIB_TIMEOUT_S = 10.0


def extract_python_code(text):
    if not isinstance(text, str):
        return ""
    blocks = _CODE_BLOCK_RE.findall(text)
    for b in reversed(blocks):
        if "def " in b or "import " in b or "print(" in b or "input(" in b:
            return b.strip()
    if blocks:
        return blocks[-1].strip()
    if "def " in text:
        return text.strip()
    return ""


def _values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))
    return a == b


def _stdout_equal(got, expected):
    g = "\n".join(x.strip() for x in str(got).replace("\r", "").strip().splitlines())
    e = "\n".join(x.strip() for x in str(expected).replace("\r", "").strip().splitlines())
    if g == e:
        return True
    gt, et = g.split(), e.split()
    if len(gt) != len(et):
        return False
    for a, b in zip(gt, et):
        try:
            if abs(float(a) - float(b)) > 1e-6 * max(1.0, abs(float(b))):
                return False
        except Exception:
            if a != b:
                return False
    return True


_FUNC_HARNESS = r'''
import json, sys, math
job = json.load(sys.stdin)
code = job["code"]
fn = job["function_name"]
tests = job["tests"]
ns = {"math": math}
try:
    exec(compile(code, "<model>", "exec"), ns)
except Exception as e:
    print(json.dumps({"ok": False, "passed": 0, "total": len(tests), "reason": "compile: " + type(e).__name__ + ": " + str(e)[:200]}))
    sys.exit(0)
if fn and fn not in ns:
    print(json.dumps({"ok": False, "passed": 0, "total": len(tests), "reason": "function not defined: " + str(fn)}))
    sys.exit(0)
passed = 0
reason = ""
for t in tests:
    try:
        got = ns[fn](*t["args"]) if fn else eval(compile(t["expr"], "<test>", "eval"), ns)
        exp = t["expected"]
        def eq(a, b):
            if isinstance(a, bool) or isinstance(b, bool):
                return type(a) is type(b) and a == b
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))
            return a == b
        if eq(got, exp):
            passed += 1
        else:
            reason = "wrong answer: got " + repr(got)[:80]
    except Exception as e:
        reason = "runtime: " + type(e).__name__ + ": " + str(e)[:120]
print(json.dumps({"ok": passed == len(tests), "passed": passed, "total": len(tests), "reason": reason}))
'''


def _run_function_tests(code, function_name, tests, timeout=_LIB_TIMEOUT_S):
    job = json.dumps({"code": code, "function_name": function_name or "", "tests": tests})
    try:
        r = subprocess.run([sys.executable, "-I", "-c", _FUNC_HARNESS], input=job.encode("utf-8"),
                           capture_output=True, timeout=timeout, cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        return {"ok": False, "passed": 0, "total": len(tests), "reason": "time limit exceeded"}
    except Exception as e:
        return {"ok": False, "passed": 0, "total": len(tests), "reason": f"runner error: {e}"}
    try:
        out = json.loads((r.stdout or b"{}").decode("utf-8", "replace").strip().splitlines()[-1])
        if isinstance(out, dict):
            return out
    except Exception:
        pass
    err = (r.stderr or b"").decode("utf-8", "replace")[:200]
    return {"ok": False, "passed": 0, "total": len(tests), "reason": "harness failed: " + err}


def _run_stdin_test(code, test_input, expected, timeout=5.0):
    try:
        r = subprocess.run([sys.executable, "-I", "-c", code], input=str(test_input).encode("utf-8"),
                           capture_output=True, timeout=timeout, cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        return False, "time limit exceeded"
    except Exception as e:
        return False, f"runner error: {e}"
    if r.returncode != 0:
        err = (r.stderr or b"").decode("utf-8", "replace")[:120]
        return False, "runtime: " + err
    out = (r.stdout or b"").decode("utf-8", "replace")
    return (_stdout_equal(out, expected), "" if _stdout_equal(out, expected) else "wrong answer")


def pass_at_k(n, c, k):
    """Official unbiased pass@k estimator (Chen et al. 2021) as used by compute_scores.py."""
    n, c, k = int(n), int(c), int(k)
    if n <= 0 or k <= 0:
        return 0.0
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def score_livecodebench_style(item, response):
    """Run the extracted code against the item's hidden tests; pass@1 is 1 or 0 per problem."""
    code = extract_python_code(response)
    tests = list(item.get("tests") or [])
    if not tests:
        return False, {"pass_at_1": 0.0, "tests_passed": 0, "tests_total": 0,
                       "code_extracted": bool(code), "reason": "no tests"}
    if not code:
        return False, {"pass_at_1": 0.0, "tests_passed": 0, "tests_total": len(tests),
                       "code_extracted": False, "reason": "no Python code block found"}
    tests = [t for t in tests if isinstance(t, dict)]
    if tests and all(t.get("kind") == "stdin" for t in tests):
        passed = 0
        reason = ""
        for t in tests:
            ok, why = _run_stdin_test(code, t.get("input", ""), t.get("expected", ""))
            if ok:
                passed += 1
            elif why:
                reason = why
        ok_all = passed == len(tests)
        return ok_all, {"pass_at_1": 1.0 if ok_all else 0.0, "tests_passed": passed,
                        "tests_total": len(tests), "code_extracted": True, "reason": reason}
    # Function-call tests: normalise each test to {"args": [...], "expected": ...}.
    norm = []
    for t in tests:
        if "args" in t:
            norm.append({"args": list(t.get("args") or []), "expected": t.get("expected")})
        elif t.get("kind") == "functional":
            args = t.get("args")
            try:
                vals = json.loads(args) if isinstance(args, str) else args
            except Exception:
                try:
                    vals = ast.literal_eval(args) if isinstance(args, str) else args
                except Exception:
                    vals = args
            if not isinstance(vals, list):
                vals = [vals]
            exp = t.get("expected")
            if isinstance(exp, str):
                try:
                    exp = json.loads(exp)
                except Exception:
                    pass
            norm.append({"args": vals, "expected": exp})
    res = _run_function_tests(code, item.get("function_name") or item.get("entry_point") or "",
                              norm)
    ok_all = bool(res.get("ok"))
    return ok_all, {"pass_at_1": 1.0 if ok_all else 0.0,
                    "tests_passed": int(res.get("passed") or 0),
                    "tests_total": int(res.get("total") or len(norm)),
                    "code_extracted": True, "reason": str(res.get("reason") or "")}


def decode_official_private_tests(encoded):
    """Decode LiveCodeBench private_test_cases (base64 + zlib + pickle), or return []."""
    try:
        if isinstance(encoded, list):
            return encoded
        if not isinstance(encoded, str) or not encoded:
            return []
        raw = base64.b64decode(encoded)
        raw = zlib.decompress(raw)
        obj = pickle.loads(raw)
        if isinstance(obj, str):
            obj = json.loads(obj)
        return list(obj) if isinstance(obj, list) else []
    except Exception:
        return []


def official_livecodebench_to_item(row, index=0):
    """Convert one official code_generation_lite row into our suite item shape."""
    tests = []
    qid = row.get("question_id") or f"official-{index}"
    fn_name = row.get("starter_code") or ""
    m = re.search(r"def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", fn_name)
    fn = m.group(1) if m else ""
    pub = row.get("public_test_cases")
    if isinstance(pub, str):
        try:
            pub = json.loads(pub)
        except Exception:
            pub = []
    for t in (pub or []):
        if not isinstance(t, dict):
            continue
        if str(t.get("testtype") or "") == "stdin" or not fn:
            tests.append({"kind": "stdin", "input": t.get("input", ""), "output": t.get("output", ""),
                          "expected": t.get("output", "")})
        else:
            tests.append({"kind": "functional", "input": t.get("input", ""),
                          "args": t.get("input", ""), "output": t.get("output", ""),
                          "expected": t.get("output", "")})
    priv = decode_official_private_tests(row.get("private_test_cases"))
    for t in priv:
        if not isinstance(t, dict):
            continue
        if str(t.get("testtype") or "") == "stdin" or not fn:
            tests.append({"kind": "stdin", "input": t.get("input", ""), "output": t.get("output", ""),
                          "expected": t.get("output", "")})
        else:
            tests.append({"kind": "functional", "input": t.get("input", ""),
                          "args": t.get("input", ""), "output": t.get("output", ""),
                          "expected": t.get("output", "")})
    return {
        "id": f"lcb-official-{qid}",
        "title": row.get("question_title") or "",
        "question": row.get("question_content") or "",
        "contest_date": str(row.get("contest_date") or "")[:10],
        "difficulty": row.get("difficulty") or "unknown",
        "platform": row.get("platform") or "",
        "starter_code": row.get("starter_code") or "",
        "function_name": fn,
        "public_tests": [],
        "tests": tests,
        "official": True,
    }


# ---------------------------------------------------------------------------
# BFCL-style scorer
# ---------------------------------------------------------------------------

def _strict_equal_value(a, b):
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a == b
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) <= 1e-6
        except Exception:
            return False
    return type(a) is type(b) and a == b


def extract_choice(text, n_choices):
    if not isinstance(text, str) or not text.strip():
        return None
    letters = LETTERS[:max(1, min(int(n_choices or 0), len(LETTERS)))]
    cls = "[" + letters + "]"
    t = text.strip()
    pats = [
        r'"answer"\s*:\s*["\']?\s*\(?\s*(' + cls + r')\s*\)?\s*["\']?',
        r'\\boxed\{\s*\(?\s*(' + cls + r')\s*\)?\s*\}',
        r'(?:final\s+)?(?:answer|choice|option)\s*(?:is|:)\s*\(?\s*(' + cls + r')\b',
        r'^\s*\(?\s*(' + cls + r')\s*\)?\s*[\.\)]?\s*$',
    ]
    for pat in pats:
        found = re.findall(pat, t, flags=re.IGNORECASE if pat.startswith(r'"answer"') else 0)
        if found:
            return LETTERS.find(found[-1].upper())
    found = re.findall(r"(?<![A-Za-z])(" + cls + r")(?![A-Za-z])", t)
    if found:
        return LETTERS.find(found[-1])
    return None


def _json_candidates(text):
    """Yield JSON values found in a reply (objects or arrays, scanning from each bracket)."""
    dec = json.JSONDecoder()
    s = str(text or "")
    out = []
    i = 0
    while i < len(s):
        if s[i] in "[{":
            try:
                val, end = dec.raw_decode(s, i)
                out.append(val)
                i = end
                continue
            except Exception:
                pass
        i += 1
    return out


def _calls_from_json_value(val):
    calls = []
    if isinstance(val, dict):
        if isinstance(val.get("tool_calls"), list):
            for x in val["tool_calls"]:
                calls.extend(_calls_from_json_value(x))
            return calls
        name = val.get("name") or val.get("tool_name") or val.get("function")
        args = val.get("arguments")
        if args is None:
            args = val.get("parameters")
        if args is None:
            args = val.get("args")
        if isinstance(name, dict) and "name" in name:
            # {"function": {"name": ..., "arguments": ...}}
            args2 = name.get("arguments")
            name = name.get("name")
            if args is None:
                args = args2
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        if isinstance(name, str) and isinstance(args, dict):
            if name:
                calls.append({"name": name, "arguments": args})
    elif isinstance(val, list):
        for x in val:
            calls.extend(_calls_from_json_value(x))
    return calls


def bfcl_parse_calls(text):
    """Parse tool calls from a reply: JSON objects/arrays first, then simple Python call syntax."""
    for val in _json_candidates(text):
        calls = _calls_from_json_value(val)
        if calls:
            return calls, "json"
    # Python call syntax, like the BFCL prompt-based parser (ast-based).
    s = str(text or "").strip()
    s = re.sub(r"^```(?:\w+)?\s*|\s*```$", "", s)
    try:
        tree = ast.parse(s, mode="eval")
        calls = []
        nodes = tree.body.elts if isinstance(tree.body, (ast.List, ast.Tuple)) else [tree.body]
        for node in nodes:
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                args = {}
                for kw in node.keywords:
                    if kw.arg is None:
                        raise ValueError("star kwargs")
                    args[kw.arg] = ast.literal_eval(kw.value)
                if node.args:
                    raise ValueError("positional args")
                calls.append({"name": node.func.id, "arguments": args})
        if calls:
            return calls, "python"
    except Exception:
        pass
    return [], "unparsed"


def _tool_schema(item, name):
    for t in item.get("tools") or []:
        if isinstance(t, dict) and t.get("name") == name:
            return t
    return None


def _tool_params(tool):
    params = (tool or {}).get("parameters") or {}
    if isinstance(params, dict) and "properties" in params:
        props = params.get("properties") or {}
        req = list(params.get("required") or [])
        return props, req
    if isinstance(params, dict):
        return params, list((tool or {}).get("required") or [])
    return {}, []


def _allowed_for(item, name):
    """Union of allowed argument values per parameter from the possible answer list."""
    out = {}
    for ans in item.get("possible_answer") or []:
        if not isinstance(ans, dict) or ans.get("name") != name:
            continue
        for k, v in (ans.get("arguments") or {}).items():
            vals = v if isinstance(v, list) else [v]
            out.setdefault(k, [])
            for x in vals:
                if not any(_strict_equal_value(x, y) for y in out[k]):
                    out[k].append(x)
    return out


def _bfcl_value_ok(value, allowed):
    if not allowed:
        return True
    for a in allowed:
        if isinstance(a, str) and a == "":
            return True
        if _strict_equal_value(value, a):
            return True
        # BFCL AST rule: an int is accepted for a float; a string for an int is not.
        if isinstance(a, float) and isinstance(value, int) and not isinstance(value, bool):
            return abs(float(value) - a) <= 1e-6
    return False


def bfcl_ast_check_single(item, calls):
    """BFCL AST-style check for one single-turn call: name, required, allowed params and values."""
    possible = [a for a in (item.get("possible_answer") or []) if isinstance(a, dict)]
    if len(calls) != 1:
        return False, {"reason": f"expected exactly 1 call, got {len(calls)}"}
    call = calls[0]
    name = call.get("name")
    args = call.get("arguments")
    if not isinstance(name, str) or not isinstance(args, dict):
        return False, {"reason": "call is not a name and an argument object"}
    allowed_names = [a.get("name") for a in possible if a.get("name")]
    expected_name = item.get("expected_name") or (allowed_names[0] if allowed_names else None)
    if expected_name and name != expected_name:
        return False, {"reason": f"function name mismatch: expected {expected_name}, got {name}"}
    tool = _tool_schema(item, name)
    if not tool:
        if not possible:
            return False, {"reason": f"function {name} is not advertised"}
    props, req = _tool_params(tool or {})
    allowed = _allowed_for(item, name)
    for p in req:
        if p not in args:
            return False, {"reason": f"missing required parameter: {p}"}
    known = set(props) | set(allowed)
    if known:
        for p in args:
            if p not in known:
                return False, {"reason": f"unexpected parameter: {p}"}
    for p, v in args.items():
        if not _bfcl_value_ok(v, allowed.get(p)):
            return False, {"reason": f"parameter {p} value {v!r} is not allowed"}
    for p in allowed:
        if p not in args and p not in req and "" not in allowed[p]:
            if not (tool and p not in (tool.get("parameters") or {}).get("required", [])):
                return False, {"reason": f"missing parameter: {p}"}
    return True, {}


def score_bfcl_multiple_choice(item, text):
    idx = extract_choice(text, len(item.get("choices") or []))
    ok = idx is not None and idx == int(item.get("answer_index", -1))
    return ok, {"reason": "" if ok else f"expected choice {item.get('answer_index')}, got {idx}"}


def score_bfcl_single_turn(item, text):
    calls, how = bfcl_parse_calls(text)
    ok, info = bfcl_ast_check_single(item, calls)
    info["parse"] = how
    info["calls"] = calls
    return ok, info


def _bfcl_backend_init(item):
    backend = item.get("backend") or {}
    initial = backend.get("initial") or {}
    return json.loads(json.dumps(initial)), (backend.get("functions") or {})


def _bfcl_execute_call(functions, state, call):
    """Execute one call on the item's tiny stateful backend. Returns (ok, result_value)."""
    name = call.get("name")
    args = call.get("arguments")
    if not isinstance(name, str) or not isinstance(args, dict):
        return False, {"error": "bad call"}
    spec = functions.get(name)
    if not isinstance(spec, dict):
        return False, {"error": f"unknown function {name}"}
    params = spec.get("params") or []
    for p in params:
        if p not in args:
            return False, {"error": f"missing parameter {p}"}
    for p in args:
        if p not in params:
            return False, {"error": f"unexpected parameter {p}"}
    key = spec.get("state") or "state"
    op = spec.get("op") or "set"
    arg_name = params[0] if params else ""
    value = args.get(arg_name)
    cur = state.get(key)
    if op == "append":
        if not isinstance(cur, list):
            cur = []
            state[key] = cur
        cur.append(value)
    elif op == "remove":
        if not isinstance(cur, list):
            cur = []
            state[key] = cur
        if value in cur:
            cur.remove(value)
            return True, f"{name}:removed:{value}"
        return True, f"{name}:missing:{value}"
    elif op == "set":
        state[key] = value
    else:
        return False, {"error": f"unknown op {op}"}
    return True, f"{name}:" + json.dumps(args, sort_keys=True, ensure_ascii=False)


def _bfcl_replay(functions, state, calls):
    results = []
    errors = []
    for c in calls or []:
        if not isinstance(c, dict):
            errors.append("bad call")
            continue
        ok, res = _bfcl_execute_call(functions, state, c)
        if ok:
            results.append(res)
        else:
            errors.append(res.get("error") if isinstance(res, dict) else str(res))
    return results, errors


def bfcl_replay_calls(item, calls):
    """Replay model calls on a fresh backend; returns the list of results (for the transcript)."""
    state, functions = _bfcl_backend_init(item)
    results, errors = _bfcl_replay(functions, state, calls or [])
    return {"results": results, "errors": errors, "state": state}


def score_bfcl_multi_turn(item, per_turn):
    """BFCL V4 multi-turn state and response checker over per-turn model calls.

    per_turn is a list of {"calls": [...]} (one entry per turn, same order as item turns).
    After every turn that has ground-truth calls: model state must equal GT state and every
    GT call result must appear in the model's results so far. Empty-GT turns are executed but
    not checked. An entry passes only if every checked turn passes.
    """
    turns = item.get("turns") or []
    functions = (item.get("backend") or {}).get("functions") or {}
    initial = (item.get("backend") or {}).get("initial") or {}
    gt_state = json.loads(json.dumps(initial))
    model_state = json.loads(json.dumps(initial))
    cum_model_results = []
    turn_results = []
    passed = True
    for ti, turn in enumerate(turns):
        gt_calls = list(turn.get("gt_calls") or [])
        raw_entry = per_turn[ti] if ti < len(per_turn) else {}
        if isinstance(raw_entry, dict):
            model_calls = list(raw_entry.get("calls") or [])
        elif isinstance(raw_entry, list):
            model_calls = list(raw_entry)
        else:
            model_calls = []
        gt_results, gt_errors = _bfcl_replay(functions, gt_state, gt_calls)
        model_results_this, model_errors = _bfcl_replay(functions, model_state, model_calls)
        cum_model_results.extend(model_results_this)
        detail = {"turn": ti + 1, "calls": len(model_calls), "gt_calls": len(gt_calls)}
        if not gt_calls:
            detail["checked"] = False
            detail["passed"] = True
            turn_results.append(detail)
            continue
        state_ok = model_state == gt_state
        missing = [r for r in gt_results if r not in cum_model_results]
        response_ok = not missing
        ok = bool(state_ok and response_ok)
        detail.update({"checked": True, "state_ok": state_ok, "response_ok": response_ok,
                       "missing_results": missing[:3], "model_errors": model_errors[:3],
                       "gt_errors": gt_errors[:3], "passed": ok})
        if not ok:
            passed = False
        turn_results.append(detail)
    return passed, {"per_turn": turn_results, "category": "multi_turn_chain"}


def bfcl_segment(category):
    if category in ("multiple_choice", "single_turn"):
        return "non_live"
    if category == "multi_turn_chain":
        return "multi_turn"
    return category or "unknown"


def bfcl_weighted_overall(segment_acc):
    """Apply BFCL V4 weights over the segments present, renormalised to 100."""
    used = {seg: w for seg, w in BFCL_WEIGHTS.items()
            if seg in segment_acc and isinstance(segment_acc[seg], (int, float))}
    if not used:
        return None
    tot = sum(used.values())
    return round(sum(float(segment_acc[s]) * w for s, w in used.items()) / tot, 2)


def score_bfcl_style(item, response):
    cat = item.get("category") or "single_turn"
    if cat == "multiple_choice":
        ok, info = score_bfcl_multiple_choice(item, response)
    elif cat == "multi_turn_chain":
        ok, info = score_bfcl_multi_turn(item, response if isinstance(response, list) else [])
    else:
        ok, info = score_bfcl_single_turn(item, response)
    info = dict(info or {})
    info["category"] = cat
    info["segment"] = bfcl_segment(cat)
    return ok, info


# ---------------------------------------------------------------------------
# Long-context scorer
# ---------------------------------------------------------------------------

def _norm_alnum(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def score_longctx_item(item, response):
    text = str(response or "")
    kind = item.get("kind") or "recall"
    if kind == "recall":
        ans = str(item.get("answer") or "")
        found = bool(ans) and (re.search(r"(?<![0-9])" + re.escape(ans) + r"(?![0-9])", text) is not None)
        if not found and ans:
            found = _norm_alnum(text) == _norm_alnum(ans)
        return found, {"metric": "recall", "window": item.get("window_label") or "",
                       "target_tokens_est": item.get("target_tokens_est"),
                       "recall": 1 if found else 0, "accuracy": None}
    idx = extract_choice(text, len(item.get("choices") or []))
    ok = idx is not None and idx == int(item.get("answer_index", -1))
    return ok, {"metric": "accuracy", "window": item.get("window_label") or "",
                "target_tokens_est": item.get("target_tokens_est"),
                "recall": None, "accuracy": 1 if ok else 0}


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

def max_tokens_for(bench_id):
    return int(suite_by_id(bench_id).get("max_tokens") or 2048)


def score_item(bench_id, item, response, root):
    sid = str(bench_id or "")
    if sid == "livecodebench_style":
        return score_livecodebench_style(item, response)
    if sid == "bfcl_style":
        return score_bfcl_style(item, response)
    if sid == "longctx_style":
        return score_longctx_item(item, response)
    raise ValueError(f"no public-style suite scorer for {bench_id!r}")


# ---------------------------------------------------------------------------
# Run summaries (call after the items finish)
# ---------------------------------------------------------------------------

def _mean(vals):
    vals = [float(v) for v in vals if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 3) if vals else None


def summarize_run(bench_id, picked, rows, record=None):
    """Per-suite summary from saved rows (the code score is always the score)."""
    rows = [r for r in (rows or []) if isinstance(r, dict)]
    by_id = {it.get("id"): it for it in (picked or []) if isinstance(it, dict)}
    sid = str(bench_id or "")
    if sid == "livecodebench_style":
        problems = []
        for r in rows:
            it = by_id.get(r.get("item_id")) or {}
            p1 = r.get("pass_at_1")
            if p1 is None:
                p1 = 1.0 if r.get("correct") else 0.0
            problems.append({"item_id": r.get("item_id"), "title": it.get("title") or "",
                             "difficulty": it.get("difficulty") or "",
                             "contest_date": it.get("contest_date") or "",
                             "pass_at_1": float(p1),
                             "tests_passed": r.get("tests_passed"),
                             "tests_total": r.get("tests_total"),
                             "reason": r.get("reason") or ""})
        p1_vals = [p["pass_at_1"] for p in problems if p["pass_at_1"] is not None]
        pass1 = round(100.0 * sum(p1_vals) / len(p1_vals), 2) if p1_vals else None
        return {"type": "livecodebench_style", "pass_at_1_per_problem": problems,
                "pass_at_1": (round(sum(p1_vals) / len(p1_vals), 4) if p1_vals else None),
                "pass_at_1_pct": pass1, "problems": len(problems),
                "spec_version": LIVE_CODE_RELEASE,
                "window": [LIVE_CODE_START, LIVE_CODE_CUTOFF],
                "official": False,
                "note": "Hand-made offline sample unless official data was downloaded. One sample per problem; not the official 10-sample pass@1."}
    if sid == "bfcl_style":
        cats = {}
        segments = {}
        for r in rows:
            cat = r.get("category") or (by_id.get(r.get("item_id")) or {}).get("category") or "single_turn"
            seg = r.get("segment") or bfcl_segment(cat)
            cats.setdefault(cat, []).append(1 if r.get("correct") else 0)
            segments.setdefault(seg, []).append(1 if r.get("correct") else 0)
        cat_pct = {k: round(100.0 * sum(v) / len(v), 2) for k, v in cats.items() if v}
        seg_pct = {k: round(100.0 * sum(v) / len(v), 2) for k, v in segments.items() if v}
        covered = bfcl_weighted_overall(seg_pct)
        return {"type": "bfcl_style", "category_accuracy": cat_pct,
                "segment_accuracy": seg_pct, "covered_overall": covered,
                "bfcl_weights": dict(BFCL_WEIGHTS), "spec_version": BFCL_SPEC,
                "official": False,
                "note": "BFCL V4 weights renormalised over the covered segments only (Non-Live and Multi-Turn here); not an official BFCL V4 overall score."}
    if sid == "longctx_style":
        windows = {}
        for r in rows:
            it = by_id.get(r.get("item_id")) or {}
            lb = r.get("window") or it.get("window_label") or ""
            if not lb:
                continue
            w = windows.setdefault(lb, {"items": 0, "correct": 0, "recall_done": 0,
                                        "recall_correct": 0, "accuracy_done": 0,
                                        "accuracy_correct": 0, "prompt_tps": [],
                                        "output_tps": [], "prompt_tokens": [],
                                        "target_tokens_est": it.get("target_tokens_est")})
            w["items"] += 1
            w["correct"] += 1 if r.get("correct") else 0
            if r.get("metric") == "recall":
                w["recall_done"] += 1
                w["recall_correct"] += 1 if r.get("correct") else 0
            else:
                w["accuracy_done"] += 1
                w["accuracy_correct"] += 1 if r.get("correct") else 0
            if isinstance(r.get("prompt_per_second"), (int, float)):
                w["prompt_tps"].append(r["prompt_per_second"])
            if isinstance(r.get("predicted_per_second"), (int, float)):
                w["output_tps"].append(r["predicted_per_second"])
            if isinstance(r.get("prompt_tokens"), (int, float)):
                w["prompt_tokens"].append(r["prompt_tokens"])
        out_w = {}
        for lb in [x[1] for x in LONGCTX_WINDOWS]:
            w = windows.get(lb)
            if not w:
                continue
            out_w[lb] = {
                "items": w["items"],
                "accuracy_pct": round(100.0 * w["correct"] / max(1, w["items"]), 2),
                "recall": (round(w["recall_correct"] / max(1, w["recall_done"]), 4)
                           if w["recall_done"] else None),
                "recall_pct": (round(100.0 * w["recall_correct"] / max(1, w["recall_done"]), 2)
                               if w["recall_done"] else None),
                "accuracy": (round(w["accuracy_correct"] / max(1, w["accuracy_done"]), 4)
                             if w["accuracy_done"] else None),
                "accuracy_choice_pct": (round(100.0 * w["accuracy_correct"] / max(1, w["accuracy_done"]), 2)
                                        if w["accuracy_done"] else None),
                "output_tokens_per_second": _mean(w["output_tps"]),
                "prompt_tokens_per_second": _mean(w["prompt_tps"]),
                "prompt_tokens_mean": _mean(w["prompt_tokens"]),
                "target_tokens_est": w.get("target_tokens_est"),
            }
        overall = round(100.0 * sum(1 for r in rows if r.get("correct")) / max(1, len(rows)), 2) if rows else None
        return {"type": "longctx_style", "windows": out_w,
                "overall_accuracy_pct": overall,
                "speed_separate_from_accuracy": True,
                "note": ("Accuracy and recall come from the code scorer. Output and prompt tokens per second come from llama-server timings and are shown separately; a full stack run has no llama-server timings.")}
    return {}


def render_suite_markdown(record):
    """Extra markdown lines for a public-style suite run."""
    s = suite_by_id(record.get("benchmark")) if is_suite(record.get("benchmark")) else None
    if not s:
        return []
    lines = [
        "## Public-style suite: what this run measured and its limits",
        "",
        f"- Mirrors: {s.get('spec_version')}",
        f"- Official leaderboard score: no. This is a public-style suite built by this project; it is not an official leaderboard run.",
        f"- Sample size: {record.get('items_total')} items ({'Quick sample' if (record.get('sample') or {}).get('is_sample') else 'Full set'}). {s.get('data_note')}",
        f"- Limits: {s.get('limits')}",
        f"- Help: {s.get('help')}",
    ]
    for u in s.get("source_urls") or []:
        lines.append(f"- Source: {u}")
    sm = record.get("suite_summary") or {}
    if sm.get("type") == "livecodebench_style":
        lines += ["", "### pass@1 per problem", "",
                  f"- pass@1: {sm.get('pass_at_1')} ({sm.get('pass_at_1_pct')}%) over {sm.get('problems')} problems",
                  "", "| Problem | Title | Date | Difficulty | pass@1 | Tests | Reason |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for p in sm.get("pass_at_1_per_problem") or []:
            lines.append(f"| {p.get('item_id')} | {p.get('title')} | {p.get('contest_date')} | "
                         f"{p.get('difficulty')} | {p.get('pass_at_1')} | "
                         f"{p.get('tests_passed')}/{p.get('tests_total')} | {p.get('reason')} |")
        lines.append("")
        lines.append("- Note: " + sm.get("note", ""))
    elif sm.get("type") == "bfcl_style":
        lines += ["", "### BFCL-style category scores", ""]
        for k, v in (sm.get("category_accuracy") or {}).items():
            lines.append(f"- {k}: {v}%")
        for k, v in (sm.get("segment_accuracy") or {}).items():
            lines.append(f"- segment {k}: {v}%")
        lines.append(f"- covered overall (V4 weights renormalised over covered segments): {sm.get('covered_overall')}%")
        lines.append("- Note: " + sm.get("note", ""))
    elif sm.get("type") == "longctx_style":
        lines += ["", "### Long-context accuracy and speed per window", "",
                  "| Window | Items | Accuracy | Recall | Accuracy (choice) | Output tokens/s | Prompt tokens/s | Prompt tokens (mean) |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for lb, w in (sm.get("windows") or {}).items():
            lines.append(f"| {lb} | {w.get('items')} | {w.get('accuracy_pct')}% | {w.get('recall_pct')}% | "
                         f"{w.get('accuracy_choice_pct')}% | {w.get('output_tokens_per_second')} | "
                         f"{w.get('prompt_tokens_per_second')} | {w.get('prompt_tokens_mean')} |")
        lines += ["", f"- Overall accuracy: {sm.get('overall_accuracy_pct')}%",
                  "- Note: " + sm.get("note", "")]
    lines.append("")
    return lines
