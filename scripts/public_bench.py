#!/usr/bin/env python3
"""Public benchmarks: official datasets, official scorers, published-model reference table.

This module holds no model, loads no torch and starts no GPU work. It provides:
  - the catalog of public benchmarks the published models report on, with the
    exact published score, mode, source URL and fetch date for each model
    (blank where the official card publishes no number);
  - dataset loaders for the benchmarks that can run offline on this PC;
  - prompt builders and scorers (official IFEval scorer from google-research is
    vendored under benchmarks/vendor; multiple-choice and integer-answer rules
    follow the benchmark's own published answer format);
  - helpers for Quick samples, measured-score lookup and the compare payload.

The per-part tests and the Full system run on the site are separate: they are
the project's own system checks and stay as they are.
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import public_suites as ps  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCORER_VERSION = "pb72-1"
REFERENCE_FETCHED = "2026-12-25"
QUICK_SEED = 20261225
PB_RUN_ID_RE = re.compile(r"^pb-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
LETTERS = "ABCDEFGHIJ"

# Pass 74: what a public benchmark run goes through. full_stack is the whole
# BubbaAI system (the site chat path with a serving mode, system prompt, tools
# and memory recall); model_only is the bare model through llama-swap, the fair
# base line that matches how the published numbers were measured.
CONFIGURATIONS = [
    {"id": "full_stack", "label": "Full BubbaAI stack",
     "note": "Full stack: the real system a chat uses: the site chat path with a serving mode (A, B, C or D), its system prompt, tools and memory recall."},
    {"id": "model_only", "label": "Model only",
     "note": "The bare model through llama-swap, with no tools, no memory and no extra system prompt. This is the fair base line and matches how the published numbers were measured."},
]
CONFIG_LABELS = {"full_stack": "Full BubbaAI stack", "model_only": "Model only"}

# Pass 75: one fixed, muted colour per benchmark. The same benchmark has the
# same colour on every chart on the page (single benchmark view, All view,
# legend and saved run list). Published bars are solid; Bubba bars are hatched
# in the same colour so the two are always told apart without neon or a library.
# Pass 102: each entry is a CSS variable name; light and dark values live in
# website/styles.css so the bars stay readable in both themes.
BENCH_COLORS = {
    "gpqa_diamond": "var(--bench-gpqa-diamond)", "mmlu_pro": "var(--bench-mmlu-pro)",
    "mmlu_redux": "var(--bench-mmlu-redux)", "supergpqa": "var(--bench-supergpqa)",
    "ifeval": "var(--bench-ifeval)", "hmmt_feb_2025": "var(--bench-hmmt-feb-2025)",
    "hmmt_nov_2025": "var(--bench-hmmt-nov-2025)", "aa_lcr": "var(--bench-aa-lcr)",
    "longbench_v2": "var(--bench-longbench-v2)", "ifbench": "var(--bench-ifbench)",
    "multichallenge": "var(--bench-multichallenge)",
    "livecodebench_v6": "var(--bench-livecodebench-v6)",
    "ojbench": "var(--bench-ojbench)", "bfcl_v4": "var(--bench-bfcl-v4)",
    "tau2_bench": "var(--bench-tau2-bench)", "hle": "var(--bench-hle)",
    "swe_bench_verified": "var(--bench-swe-bench-verified)",
    "terminal_bench_2_1": "var(--bench-terminal-bench-2-1)",
}
DEFAULT_BENCH_COLOR = "var(--bench-default)"


def bench_color(bench_id):
    """The one fixed colour for a benchmark id (never per run, never random)."""
    return BENCH_COLORS.get(str(bench_id or ""), DEFAULT_BENCH_COLOR)

# ---------------------------------------------------------------------------
# Models on the graph. Order follows the owner's request: our model first,
# then the base model and its neighbours, then the previous generation.
# ---------------------------------------------------------------------------
MODELS = [
    {"id": "bubba", "label": "Bubba 4B (this PC)", "ours": True},
    {"id": "qwen3.5-4b", "label": "Qwen3.5-4B (base)", "ours": False},
    {"id": "qwen3.5-9b", "label": "Qwen3.5-9B", "ours": False},
    {"id": "qwen3.5-2b", "label": "Qwen3.5-2B", "ours": False},
    {"id": "qwen3.5-0.8b", "label": "Qwen3.5-0.8B", "ours": False},
    {"id": "ornith-1.5-9b", "label": "Ornith-1.5-9B", "ours": False},
    {"id": "qwen3-4b-2507", "label": "Qwen3-4B-2507 (thinking)", "ours": False},
]
MODEL_IDS = [m["id"] for m in MODELS]

# Official model cards and launch pages the numbers were read from (fetched 2026-12-25).
SOURCES = {
    "qwen3.5-4b": {"label": "huggingface.co/Qwen/Qwen3.5-4B", "url": "https://huggingface.co/Qwen/Qwen3.5-4B",
                   "what": "Qwen3.5-4B model card"},
    "qwen3.5-9b": {"label": "huggingface.co/Qwen/Qwen3.5-9B", "url": "https://huggingface.co/Qwen/Qwen3.5-9B",
                   "what": "Qwen3.5-9B model card"},
    "qwen3.5-2b": {"label": "huggingface.co/Qwen/Qwen3.5-2B", "url": "https://huggingface.co/Qwen/Qwen3.5-2B",
                   "what": "Qwen3.5-2B model card"},
    "qwen3.5-0.8b": {"label": "huggingface.co/Qwen/Qwen3.5-0.8B", "url": "https://huggingface.co/Qwen/Qwen3.5-0.8B",
                     "what": "Qwen3.5-0.8B model card"},
    "qwen3.5-2b-qwen3-4b": {"label": "huggingface.co/Qwen/Qwen3.5-2B (Qwen3-4B-2507 column)",
                            "url": "https://huggingface.co/Qwen/Qwen3.5-2B",
                            "what": "Qwen3.5-2B model card, Qwen3-4B-2507 column (Thinking rows)"},
    "qwen3-4b-thinking": {"label": "huggingface.co/Qwen/Qwen3-4B-Thinking-2507",
                          "url": "https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507",
                          "what": "Qwen3-4B-Thinking-2507 model card"},
    "ornith-card": {"label": "huggingface.co/ornith-ai/Ornith-1.5-9B",
                    "url": "https://huggingface.co/ornith-ai/Ornith-1.5-9B",
                    "what": "Ornith-1.5-9B model card"},
}

MODE_THINKING = "thinking"
MODE_THINKING_UNLABELLED = "thinking (default; card table does not label the mode)"
MODE_NOT_STATED = "not stated on the card"

MODE_NOTE_QWEN35 = ("The Qwen3.5-4B and Qwen3.5-9B cards do not label the mode of their language table. "
                    "The cards say Qwen3.5 thinks by default, so their rows are shown as thinking.")
MODE_NOTE_ORNITH = ("The Ornith-1.5-9B card gives harness settings (for example OpenHands with temperature 1.0 for coding rows) "
                    "and averages five runs; it does not state a thinking mode.")


def _score(text, mode, source, note=""):
    """One published score. text is the exact string printed on the card; never rounded or estimated."""
    return {"score": float(text), "display": str(text), "mode": mode, "source": source, "note": note}


# ---------------------------------------------------------------------------
# Published scores. Every non-empty entry is copied from the official card, with
# the card's exact number string. Benchmarks the card does not publish stay out
# of the dict and render as blank ("not published").
# ---------------------------------------------------------------------------
REFERENCE = {
    "gpqa_diamond": {
        "qwen3.5-4b": _score("76.2", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("81.7", MODE_THINKING_UNLABELLED, "qwen3.5-9b",
                              "The Ornith-1.5-9B card's Qwen3.5-9B column agrees (81.7)."),
        "qwen3.5-2b": _score("51.6", MODE_THINKING, "qwen3.5-2b",
                              "The card row is labelled GPQA (Thinking), not GPQA Diamond; the HF evaluation-results "
                              "box on the same card page shows GPQA Diamond 44.95 (linked community result). Both are shown."),
        "qwen3.5-0.8b": _score("11.9", MODE_THINKING, "qwen3.5-0.8b"),
        "ornith-1.5-9b": _score("86.4", MODE_NOT_STATED, "ornith-card",
                                 "The model card and the ornith.ai blog agree (86.4)."),
        "qwen3-4b-2507": _score("65.8", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Qwen3-4B-2507 column, Thinking row; the Qwen3-4B-Thinking-2507 card agrees (65.8)."),
    },
    "mmlu_pro": {
        "qwen3.5-4b": _score("79.1", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("82.5", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("66.5", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("42.3", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("74.0", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row; the Qwen3-4B-Thinking-2507 card agrees (74.0). The Qwen3-4B-Instruct-2507 "
                                 "card (non-thinking) shows 69.6."),
    },
    "mmlu_redux": {
        "qwen3.5-4b": _score("88.8", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("91.1", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("79.6", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("59.5", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("86.1", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 84.2."),
    },
    "supergpqa": {
        "qwen3.5-4b": _score("52.9", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("58.2", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("37.5", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("21.3", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("47.8", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 42.8."),
    },
    "ifeval": {
        "qwen3.5-4b": _score("89.8", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("91.5", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("78.6", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("44.0", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("87.4", MODE_THINKING, "qwen3-4b-thinking",
                                 "Thinking-2507 card; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 83.4."),
    },
    "hmmt_feb_2025": {
        "qwen3.5-4b": _score("74.0", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("83.2", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("22.9", MODE_THINKING, "qwen3.5-2b"),
        "qwen3-4b-2507": _score("57.5", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row, HMMT Feb 25. The Qwen3-4B-Thinking-2507 card reports HMMT25 55.5 overall "
                                 "(a different aggregation). Both are shown."),
    },
    "hmmt_nov_2025": {
        "qwen3.5-4b": _score("76.8", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("82.9", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("19.6", MODE_THINKING, "qwen3.5-2b"),
        "qwen3-4b-2507": _score("69.6", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row, HMMT Nov 25. The Qwen3-4B-Thinking-2507 card reports HMMT25 55.5 overall "
                                 "(a different aggregation). Both are shown."),
    },
    "aa_lcr": {
        "qwen3.5-4b": _score("57.0", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("63.0", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("25.6", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("4.7", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("32.0", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column)."),
    },
    "longbench_v2": {
        "qwen3.5-4b": _score("50.0", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("55.2", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("38.7", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("26.1", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("42.8", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column)."),
    },
    "ifbench": {
        "qwen3.5-4b": _score("59.2", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("64.5", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("41.3", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("21.0", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("50.4", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column)."),
    },
    "multichallenge": {
        "qwen3.5-4b": _score("49.0", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("54.5", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("33.7", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("18.9", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("41.7", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column)."),
    },
    "livecodebench_v6": {
        "qwen3.5-4b": _score("55.8", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("65.6", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3-4b-2507": _score("55.2", MODE_THINKING, "qwen3-4b-thinking",
                                 "Thinking-2507 card, labelled LiveCodeBench v6 (25.02-25.05). The Qwen3-4B-Instruct-2507 "
                                 "card (non-thinking) shows 35.1."),
    },
    "ojbench": {
        "qwen3.5-4b": _score("24.1", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("29.2", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3-4b-2507": _score("17.9", MODE_THINKING, "qwen3-4b-thinking",
                                 "Thinking-2507 card."),
    },
    "bfcl_v4": {
        "qwen3.5-4b": _score("50.3", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("66.1", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("43.6", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("25.3", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("39.9", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column). The Qwen3-4B-Thinking-2507 "
                                 "card lists BFCL-v3 71.2 instead (a different version)."),
    },
    "tau2_bench": {
        "qwen3.5-4b": _score("79.9", MODE_THINKING_UNLABELLED, "qwen3.5-4b"),
        "qwen3.5-9b": _score("79.1", MODE_THINKING_UNLABELLED, "qwen3.5-9b"),
        "qwen3.5-2b": _score("48.8", MODE_THINKING, "qwen3.5-2b"),
        "qwen3.5-0.8b": _score("11.6", MODE_THINKING, "qwen3.5-0.8b"),
        "qwen3-4b-2507": _score("43.2", MODE_THINKING, "qwen3.5-2b-qwen3-4b",
                                 "Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column). The Qwen3-4B-Thinking-2507 "
                                 "card splits TAU2 into retail 53.5, airline 58.0 and telecom 27.2."),
    },
    "hle": {
        "qwen3.5-9b": _score("14.7", MODE_NOT_STATED, "ornith-card",
                              "Qwen3.5-9B column of the Ornith-1.5-9B model card (HLE no tools; with tools 24.5)."),
        "ornith-1.5-9b": _score("20.2", MODE_NOT_STATED, "ornith-card",
                                 "HLE (no tools); the card also reports HLE with tools 30.5. HLE was scored with an external model as judge (named on the card)."),
    },
    "swe_bench_verified": {
        "qwen3.5-9b": _score("53.2", MODE_NOT_STATED, "ornith-card",
                              "Qwen3.5-9B column of the Ornith-1.5-9B model card."),
        "ornith-1.5-9b": _score("70.6", MODE_NOT_STATED, "ornith-card",
                                 "Evaluated with the OpenHands harness (temperature 1.0, top_p 0.95, 256k context)."),
    },
    "terminal_bench_2_1": {
        "qwen3.5-9b": _score("21.3", MODE_NOT_STATED, "ornith-card",
                              "Qwen3.5-9B column of the Ornith-1.5-9B model card, Terminus-2 harness (a second agent harness scored 18.9)."),
        "ornith-1.5-9b": _score("46.2", MODE_NOT_STATED, "ornith-card",
                                 "Terminus-2 harness; the card also reports 47 with a second agent harness."),
    },
}

# ---------------------------------------------------------------------------
# Benchmark catalog. Runnable benchmarks have an official public dataset and a
# scorer that works offline here. The rest say in plain words why not.
# ---------------------------------------------------------------------------
BENCHMARKS = [
    {"id": "gpqa_diamond", "title": "GPQA Diamond", "category": "Science questions", "runnable": True,
     "quick_n": 50, "full_expected": 198, "licence": "CC BY 4.0",
     "source_label": "github.com/idavidrein/gpqa", "source_url": "https://github.com/idavidrein/gpqa",
     "scoring": "4-way multiple choice. The answer letter must match the gold option. The gold answer sits at a fixed "
                "position per question (a hash of the question text), the same mix as the paper's randomized order.",
     "data_note": "Official dataset.zip (gpqa_diamond.csv, 198 rows) from the pinned commit."},
    {"id": "mmlu_pro", "title": "MMLU-Pro", "category": "Knowledge and reasoning", "runnable": True,
     "quick_n": 100, "full_expected": 12032, "licence": "MIT",
     "source_label": "huggingface.co/datasets/TIGER-Lab/MMLU-Pro",
     "source_url": "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro",
     "scoring": "Multiple choice with up to 10 options. The answer letter must match the gold option.",
     "data_note": "Official test split parquet, 12,032 questions."},
    {"id": "mmlu_redux", "title": "MMLU-Redux 2.0", "category": "Knowledge", "runnable": True,
     "quick_n": 100, "full_expected": 5700, "licence": "CC BY 4.0",
     "source_label": "huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0",
     "source_url": "https://huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0",
     "scoring": "4-way multiple choice. The answer letter must match the gold option.",
     "data_note": "Official corrected MMLU-Redux 2.0 release, 57 subjects, 5,700 questions."},
    {"id": "supergpqa", "title": "SuperGPQA", "category": "Graduate knowledge", "runnable": True,
     "quick_n": 100, "full_expected": 26529, "licence": "ODC-BY",
     "source_label": "huggingface.co/datasets/m-a-p/SuperGPQA",
     "source_url": "https://huggingface.co/datasets/m-a-p/SuperGPQA",
     "scoring": "10-way multiple choice. The answer letter must match the gold option.",
     "data_note": "Official SuperGPQA-all.jsonl, 26,529 questions across 285 disciplines."},
    {"id": "ifeval", "title": "IFEval", "category": "Instruction following", "runnable": True,
     "quick_n": 100, "full_expected": 541, "licence": "Apache-2.0",
     "source_label": "huggingface.co/datasets/google/IFEval",
     "source_url": "https://huggingface.co/datasets/google/IFEval",
     "scoring": "Official google-research IFEval scorer (vendored at a pinned commit): strict prompt-level accuracy, "
                "so every verifiable instruction in the prompt must pass. The prompt is sent verbatim.",
     "data_note": "Official 541 prompts; 25 instruction types checked by the official scorer."},
    {"id": "hmmt_feb_2025", "title": "HMMT February 2025", "category": "Competition math", "runnable": True,
     "quick_n": 10, "full_expected": 30, "licence": "CC BY-NC-SA 4.0",
     "source_label": "huggingface.co/datasets/MathArena/hmmt_feb_2025",
     "source_url": "https://huggingface.co/datasets/MathArena/hmmt_feb_2025",
     "scoring": "Final answer in \\boxed{} must equal the gold answer (integer or exact text after simple cleanup).",
     "data_note": "MathArena public set: the 30 HMMT February 2025 problems with gold answers."},
    {"id": "hmmt_nov_2025", "title": "HMMT November 2025", "category": "Competition math", "runnable": True,
     "quick_n": 10, "full_expected": 30, "licence": "CC BY-NC-SA 4.0",
     "source_label": "huggingface.co/datasets/MathArena/hmmt_nov_2025",
     "source_url": "https://huggingface.co/datasets/MathArena/hmmt_nov_2025",
     "scoring": "Final answer in \\boxed{} must equal the gold answer (integer or exact text after simple cleanup).",
     "data_note": "MathArena public set: the 30 HMMT November 2025 problems with gold answers."},
    {"id": "aa_lcr", "title": "AA-LCR", "category": "Long context", "runnable": False,
     "source_label": "Artificial Analysis AA-LCR", "source_url": "",
     "reason": "Each task carries about 100k tokens of documents. That does not fit beside a 4B Q4 model on a 12 GB "
               "card, so it cannot run at the published setting."},
    {"id": "longbench_v2", "title": "LongBench v2", "category": "Long context", "runnable": False,
     "source_label": "LongBench v2 (THUDM)", "source_url": "",
     "reason": "Questions carry very long documents (average over 100k tokens, up to about 2M words). That does not "
               "fit beside the model on a 12 GB card, so it cannot run at the published setting."},
    {"id": "ifbench", "title": "IFBench", "category": "Instruction following", "runnable": False,
     "source_label": "IFBench (AllenAI)", "source_url": "",
     "reason": "The official IFBench checker package (AllenAI) is not installed here and its extra instruction "
               "checkers need more setup; it was not run in this pass."},
    {"id": "multichallenge", "title": "MultiChallenge",
     "category": "Conversation", "runnable": False,
     "source_label": "MultiChallenge", "source_url": "",
     "reason": "Official scoring uses an LLM judge (GPT-4). There is no paid API and no local judge model is used, "
               "so it cannot run locally."},
    {"id": "livecodebench_v6", "title": "LiveCodeBench v6", "category": "Coding", "runnable": False,
     "source_label": "LiveCodeBench v6", "source_url": "",
     "reason": "Needs sandboxed code execution against the official test cases with time and memory limits. The "
               "official harness is built for Linux and containers (no Docker here), so it cannot run locally."},
    {"id": "ojbench", "title": "OJBench", "category": "Coding", "runnable": False,
     "source_label": "OJBench", "source_url": "",
     "reason": "Needs sandboxed execution of competitive-programming solutions against official test cases (a Linux "
               "judge, no Docker here), so it cannot run locally."},
    {"id": "bfcl_v4", "title": "BFCL-V4", "category": "Tool calling", "runnable": False,
     "source_label": "Berkeley Function Calling Leaderboard V4", "source_url": "",
     "reason": "BFCL V4 runs multi-turn tool calling against live tool environments and stateful APIs, and its "
               "agentic parts need web search. It cannot run offline here."},
    {"id": "tau2_bench", "title": "TAU2-Bench", "category": "Agents", "runnable": False,
     "source_label": "TAU2-Bench", "source_url": "",
     "reason": "Needs a user-simulator model (a second LLM that plays the customer) and domain tool servers. One "
               "local model cannot play both sides, so it cannot run locally."},
    {"id": "hle", "title": "HLE (no tools)", "category": "Expert questions", "runnable": False,
     "source_label": "Humanity's Last Exam", "source_url": "",
     "reason": "The official dataset (cais/hle) is gated on Hugging Face (login and access approval) and the card's "
               "own run used an LLM judge; it cannot run locally."},
    {"id": "swe_bench_verified", "title": "SWE-bench Verified", "category": "Coding agent", "runnable": False,
     "source_label": "SWE-bench Verified", "source_url": "",
     "reason": "Needs Docker, a repository image per task and an agent harness with many GB of images and long "
               "runs. There is no Docker here, so it cannot run locally."},
    {"id": "terminal_bench_2_1", "title": "Terminal-Bench 2.1", "category": "Coding agent", "runnable": False,
     "source_label": "Terminal-Bench 2.1", "source_url": "",
     "reason": "Needs Docker, a 4-hour agent run per task and an agent harness (Terminus-2 or another one). There is no "
               "Docker here, so it cannot run locally."},
]
BENCH_BY_ID = {b["id"]: b for b in BENCHMARKS}
RUNNABLE = [b["id"] for b in BENCHMARKS if b.get("runnable")]

CHART_NOTES = [
    "Published numbers come from the official model cards in thinking mode at full precision.",
    "Published scores are for the bare model on its own: the model answers the benchmark prompt directly, with no tools, "
    "no memory and no extra system message. The two Bubba 4B bars use the same official prompts, scorer and sampling: "
    "model only is the bare model through llama-swap, like the published numbers; full stack is the whole BubbaAI system "
    "(the site chat path with its serving mode, system prompt, tools and memory recall). The gap between the two bars is "
    "what the full stack adds.",
    "Our number is a Bubba 4B Q4_K_M file on a 12 GB RTX 3060 with its own context limit, so the bars are a guide, not an official leaderboard result.",
    "A Quick run is a fixed-seed sample: its score is shown as a sample and is not leaderboard comparable.",
    "Blank means the official card publishes no score for that model and benchmark. Nothing is estimated or filled in.",
]


def benchmark_by_id(bench_id):
    key = str(bench_id or "").strip()
    b = BENCH_BY_ID.get(key)
    if not b and ps.is_suite(key):
        b = ps.suite_by_id(key)
    if not b:
        raise ValueError(f"unknown public benchmark {bench_id!r}")
    return b


def size_label(size):
    return "Quick sample" if size == "quick" else "Full set"


def reference_rows(bench_id):
    """One row per model in MODELS order. Missing published scores are None (blank, never zero)."""
    ref = REFERENCE.get(bench_id) or {}
    rows = []
    for m in MODELS:
        if m["ours"]:
            rows.append({"model": m["id"], "label": m["label"], "ours": True, "published": False,
                         "score": None, "display": "", "mode": "", "note": "",
                         "source_label": "", "source_url": ""})
            continue
        e = ref.get(m["id"])
        if isinstance(e, dict):
            src = SOURCES.get(e["source"], {})
            rows.append({"model": m["id"], "label": m["label"], "ours": False, "published": True,
                         "score": e["score"], "display": e["display"], "mode": e["mode"],
                         "note": e.get("note") or "", "source_label": src.get("label", ""),
                         "source_url": src.get("url", ""),
                         "source_what": src.get("what", "")})
        else:
            rows.append({"model": m["id"], "label": m["label"], "ours": False, "published": False,
                         "score": None, "display": "", "mode": "", "note": "",
                         "source_label": "", "source_url": ""})
    return rows


def dataset_status(data_dir):
    """Presence and manifest facts for each runnable dataset (reads manifest.json only)."""
    data_dir = Path(data_dir)
    out = {}
    for b in BENCHMARKS:
        bid = b["id"]
        if not b.get("runnable"):
            out[bid] = {"present": False, "runnable": False, "items": None}
            continue
        d = data_dir / bid
        man_path = d / "manifest.json"
        try:
            man = json.loads(man_path.read_text(encoding="utf-8"))
        except Exception:
            man = None
        files = (man or {}).get("files") or {}
        present = bool(man) and all((d / name).is_file() for name in files)
        out[bid] = {
            "present": present, "runnable": True,
            "items": int(man.get("item_count") or 0) if man else None,
            "items_expected": b.get("full_expected"),
            "revision": (man or {}).get("revision") or "",
            "licence": (man or {}).get("licence") or b.get("licence") or "",
            "downloaded": (man or {}).get("downloaded") or "",
            "source_url": (man or {}).get("source_url") or "",
            "files": sorted(files.keys()),
        }
    # Pass 116: the three public-style suites have their own catalog and status shape.
    out.update(ps.dataset_status(data_dir))
    return out


def reference_payload(root, data_dir):
    """Everything the page needs for the compare chart and table (no measured scores here)."""
    root = Path(root)
    status = dataset_status(data_dir)
    benches = []
    for b in BENCHMARKS:
        bid = b["id"]
        st = status.get(bid) or {}
        benches.append({
            "id": bid, "title": b["title"], "category": b["category"], "runnable": bool(b.get("runnable")),
            "reason": b.get("reason") or "", "quick_n": b.get("quick_n"), "full_expected": b.get("full_expected"),
            "licence": b.get("licence") or "", "scoring": b.get("scoring") or "", "data_note": b.get("data_note") or "",
            "source_label": b.get("source_label") or "", "source_url": b.get("source_url") or "",
            "data_present": bool(st.get("present")), "items": st.get("items"),
            "revision": st.get("revision") or "", "downloaded": st.get("downloaded") or "",
            "rows": reference_rows(bid),
        })
    return {"fetched": REFERENCE_FETCHED, "scorer_version": SCORER_VERSION,
            "models": MODELS, "sources": SOURCES, "benchmarks": benches,
            "suites": ps.suite_payload(root, data_dir),
            "suite_note": ("Three public-style suites are our own builds of public formats (LiveCodeBench-style coding, "
                           "BFCL-style tool calling, long-context 8k to 256k). They use the code scorer, are not official "
                           "leaderboard runs, and state their sample size, cut-off dates, spec version and limits."),
            "notes": list(CHART_NOTES), "mode_notes": {"qwen": MODE_NOTE_QWEN35, "ornith": MODE_NOTE_ORNITH}}


# ---------------------------------------------------------------------------
# Dataset loaders (offline; files in benchmarks/data/<benchmark>/)
# ---------------------------------------------------------------------------

def _read_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_items(bench_id, data_dir):
    """Load the official items into one common shape: id, question/prompt, choices, gold answer."""
    bench = benchmark_by_id(bench_id)
    if not bench.get("runnable"):
        raise ValueError(f"{bench['title']} cannot run on this PC: {bench.get('reason')}")
    if ps.is_suite(bench_id):
        return ps.load_items(bench_id, data_dir)
    d = Path(data_dir) / bench_id
    if bench_id == "gpqa_diamond":
        path = d / "gpqa_diamond.csv"
        items = []
        with open(path, "r", encoding="utf-8", newline="") as f:
            for i, r in enumerate(csv.DictReader(f), 1):
                q = (r.get("Question") or "").strip()
                correct = (r.get("Correct Answer") or "").strip()
                wrong = [(r.get("Incorrect Answer 1") or "").strip(), (r.get("Incorrect Answer 2") or "").strip(),
                         (r.get("Incorrect Answer 3") or "").strip()]
                pos = int(hashlib.sha256(q.encode("utf-8")).hexdigest()[:8], 16) % 4
                choices = []
                wi = 0
                for k in range(4):
                    if k == pos:
                        choices.append(correct)
                    else:
                        choices.append(wrong[wi])
                        wi += 1
                items.append({"id": f"gpqa-{i:03d}", "question": q, "choices": choices, "answer_index": pos,
                              "category": (r.get("Subdomain") or "").strip()})
        return items
    if bench_id == "mmlu_pro":
        items = []
        for r in _read_jsonl(d / "test.jsonl"):
            items.append({"id": f"mmlu-pro-{r.get('question_id')}", "question": r.get("question"),
                          "choices": list(r.get("options") or []), "answer_index": int(r.get("answer_index")),
                          "category": r.get("category") or ""})
        return items
    if bench_id == "mmlu_redux":
        items = []
        for r in _read_jsonl(d / "test.jsonl"):
            items.append({"id": f"mmlu-redux-{r.get('subject')}-{int(r.get('no') or 0):03d}",
                          "question": r.get("question"), "choices": list(r.get("choices") or []),
                          "answer_index": int(r.get("answer")), "category": r.get("subject") or ""})
        return items
    if bench_id == "supergpqa":
        items = []
        for r in _read_jsonl(d / "SuperGPQA-all.jsonl"):
            letter = str(r.get("answer_letter") or "").strip().upper()
            ans = LETTERS.find(letter[:1]) if letter else -1
            if ans < 0:
                ans = int(r.get("answer_index", -1))
            items.append({"id": f"supergpqa-{r.get('uuid')}", "question": r.get("question"),
                          "choices": list(r.get("options") or []), "answer_index": ans,
                          "category": r.get("discipline") or ""})
        return items
    if bench_id == "ifeval":
        items = []
        for r in _read_jsonl(d / "ifeval_input_data.jsonl"):
            items.append({"id": f"ifeval-{r.get('key')}", "key": r.get("key"), "prompt": r.get("prompt"),
                          "instruction_id_list": list(r.get("instruction_id_list") or []),
                          "kwargs": list(r.get("kwargs") or [])})
        return items
    if bench_id in ("hmmt_feb_2025", "hmmt_nov_2025"):
        raw = json.loads((d / "problems.json").read_text(encoding="utf-8"))
        items = []
        for r in raw:
            items.append({"id": f"{bench_id}-{int(r.get('problem_idx')):02d}", "problem": r.get("problem"),
                          "answer": str(r.get("answer") if r.get("answer") is not None else "").strip(),
                          "category": ", ".join(r.get("problem_type") or []) if isinstance(r.get("problem_type"), list)
                          else str(r.get("problem_type") or "")})
        return items
    raise ValueError(f"no loader for benchmark {bench_id}")


def sample_items(bench_id, items, size, seed=QUICK_SEED):
    """Full keeps every item. Quick takes a fixed-seed sample of quick_n items and marks it as a sample."""
    if ps.is_suite(bench_id):
        return ps.sample_items(bench_id, items, size, seed=seed)
    bench = benchmark_by_id(bench_id)
    if size not in ("quick", "full"):
        raise ValueError("size must be quick or full")
    if size == "full":
        expected = bench.get("full_expected")
        if expected and len(items) != int(expected):
            raise ValueError(f"{bench['title']} has {len(items)} items but a full set needs {expected}; re-fetch the dataset before a full-set run.")
        picked = list(items)
    else:
        n = min(int(bench.get("quick_n") or 100), len(items))
        order = {it["id"]: i for i, it in enumerate(items)}
        ranked = sorted(items, key=lambda it: hashlib.sha256(f"{int(seed)}:{it['id']}".encode("utf-8")).hexdigest())
        picked = sorted(ranked[:n], key=lambda it: order[it["id"]])
    info = {"size": size, "is_sample": size == "quick", "n": len(picked), "of": len(items),
            "seed": int(seed) if size == "quick" else None,
            "label": ("Quick sample" if size == "quick" else "Full set")}
    if size == "quick" and len(picked) == len(items):
        info["note"] = "The whole set is smaller than one Quick sample; this Quick run uses every item and is still shown as a sample."
    return picked, info


# ---------------------------------------------------------------------------
# Prompts and scorers
# ---------------------------------------------------------------------------

def max_tokens_for(bench_id):
    if ps.is_suite(bench_id):
        return ps.max_tokens_for(bench_id)
    return 4096 if bench_id == "ifeval" else 8192


def build_messages(bench_id, item):
    """Prompt for one item. Multiple choice and math use the answer-format line from the Qwen model card."""
    if ps.is_suite(bench_id):
        return ps.build_messages(bench_id, item)
    bench = benchmark_by_id(bench_id)
    if bench_id == "ifeval":
        return [{"role": "user", "content": item["prompt"]}]
    if bench_id in ("hmmt_feb_2025", "hmmt_nov_2025"):
        text = (str(item.get("problem") or "") + "\n\nPlease reason step by step, and put your final answer within \\boxed{}.")
        return [{"role": "user", "content": text}]
    lines = ["Answer the following multiple-choice question.", "", f"Question: {item.get('question')}", ""]
    for i, c in enumerate(item.get("choices") or []):
        lines.append(f"{LETTERS[i]}. {c}")
    lines.append("")
    lines.append('Please show your choice in the `answer` field with only the choice letter, e.g., `"answer": "C"`.')
    return [{"role": "user", "content": "\n".join(lines)}]


def extract_choice(text, n_choices):
    """Pull the answer letter out of a reply. Returns a 0-based index or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    letters = LETTERS[:max(1, min(int(n_choices or 0), len(LETTERS)))]
    cls = "[" + letters + "]"
    t = text.strip()
    patterns = [
        r'"answer"\s*:\s*["\']?\s*\(?\s*(' + cls + r')\s*\)?\s*["\']?',
        r"\\boxed\{\s*\(?\s*(" + cls + r")\s*\)?\s*\}",
        r"\*\*answer\*\*\s*[:\-]?\s*\(?\s*(" + cls + r")\b",
        r"(?:final\s+)?(?:answer|choice|option)\s*(?:is|:)\s*\(?\s*(" + cls + r")\b",
        r"^\s*\(?\s*(" + cls + r")\s*\)?\s*[\.\)]?\s*$",
    ]
    for pat in patterns:
        found = re.findall(pat, t, flags=re.IGNORECASE if pat.startswith(r'"answer"') else 0)
        if found:
            return LETTERS.find(found[-1].upper())
    # Last resort: the last standalone option letter in the text.
    found = re.findall(r"(?<![A-Za-z])(" + cls + r")(?![A-Za-z])", t)
    if found:
        return LETTERS.find(found[-1])
    return None


def score_mcq(item, text):
    idx = extract_choice(text, len(item.get("choices") or []))
    return idx is not None and idx == int(item.get("answer_index"))


def extract_boxed(text):
    """Return the inside of the last \\boxed{...} (balanced braces), or None."""
    if not isinstance(text, str):
        return None
    pos = text.rfind("\\boxed")
    while pos >= 0:
        i = pos + len("\\boxed")
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text) and text[i] == "{":
            depth = 0
            j = i
            while j < len(text):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[i + 1:j].strip()
                j += 1
            return None
        pos = text.rfind("\\boxed", 0, pos)
    return None


def normalize_math(text):
    s = str(text or "").strip()
    s = s.replace("$", "").replace("\\,", "").replace("\\!", "").replace("\\ ", " ")
    s = s.replace("\\left", "").replace("\\right", "")
    s = re.sub(r"\\text\{([^{}]*)\}", r"\1", s)
    s = s.replace(",", "")
    s = re.sub(r"\s+", "", s)
    s = s.rstrip(".")
    if s.startswith("+"):
        s = s[1:]
    return s


def _as_int(s):
    if re.fullmatch(r"[+-]?\d+", s):
        return int(s)
    m = re.fullmatch(r"([+-]?\d+)/(\d+)", s)
    if m and int(m.group(2)) != 0 and int(m.group(1)) % int(m.group(2)) == 0:
        return int(m.group(1)) // int(m.group(2))
    m = re.fullmatch(r"([+-]?\d+)\.0+", s)
    if m:
        return int(m.group(1))
    return None


def score_math(item, text):
    """Compare the final boxed answer with the gold answer (integers, or cleaned text)."""
    boxed = extract_boxed(text)
    if boxed is None:
        return False
    gold = normalize_math(item.get("answer"))
    got = normalize_math(boxed)
    gi = _as_int(gold)
    xi = _as_int(got)
    if gi is not None:
        return xi is not None and xi == gi
    return got.lower() == gold.lower() and bool(gold)


_IFE_CACHE = {}


def _ifeval_lib(root):
    root = Path(root)
    key = str(root.resolve())
    if key in _IFE_CACHE:
        return _IFE_CACHE[key]
    vendor = root / "benchmarks" / "vendor"
    if not (vendor / "instruction_following_eval" / "evaluation_lib.py").is_file():
        raise RuntimeError("official IFEval scorer is not vendored under benchmarks/vendor; "
                           "run python -B scripts/fetch_public_benchmarks.py --only ifeval")
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    import nltk
    nd = str(vendor / "nltk_data")
    if nd not in nltk.data.path:
        nltk.data.path.insert(0, nd)
    from langdetect import DetectorFactory
    DetectorFactory.seed = 0
    from instruction_following_eval import evaluation_lib
    _IFE_CACHE[key] = evaluation_lib
    return evaluation_lib


def score_ifeval_item(item, response, root):
    """Official IFEval strict check for one prompt: every instruction in the prompt must pass."""
    lib = _ifeval_lib(root)
    inp = lib.InputExample(key=item.get("key"), instruction_id_list=list(item.get("instruction_id_list") or []),
                           prompt=item.get("prompt") or "", kwargs=list(item.get("kwargs") or []))
    out = lib.test_instruction_following_strict(inp, {inp.prompt: str(response or "")})
    return bool(out.follow_all_instructions), [bool(x) for x in out.follow_instruction_list]


def score_item(bench_id, item, response, root):
    """Score one reply. Returns (correct, detail) where detail is optional extra data."""
    if ps.is_suite(bench_id):
        return ps.score_item(bench_id, item, response, root)
    if bench_id == "ifeval":
        ok, per = score_ifeval_item(item, response, root)
        return ok, {"instruction_checks": per}
    if bench_id in ("hmmt_feb_2025", "hmmt_nov_2025"):
        return score_math(item, response), {}
    return score_mcq(item, response), {}


# ---------------------------------------------------------------------------
# Public benchmark run folder helpers
# ---------------------------------------------------------------------------

def list_public_runs(runs_dir):
    runs_dir = Path(runs_dir)
    runs = []
    if runs_dir.is_dir():
        for d in sorted(runs_dir.iterdir(), key=lambda x: x.name, reverse=True):
            if not d.is_dir() or not PB_RUN_ID_RE.match(d.name):
                continue
            try:
                rec = json.loads((d / "run.json").read_text(encoding="utf-8"))
            except Exception:
                rec = None
            if isinstance(rec, dict):
                runs.append(rec)
    return runs


def normalize_configuration(raw):
    """Map a requested configuration name to full_stack or model_only; empty string when unknown."""
    c = str(raw or "").strip().lower().replace("-", "_")
    if c in ("full_stack", "full", "stack"):
        return "full_stack"
    if c in ("model_only", "model", "modelonly", "bare"):
        return "model_only"
    return ""


def run_configuration(rec):
    """What a saved run went through. Runs saved before pass 74 always went through the bare model."""
    c = str((rec or {}).get("configuration") or "").strip().lower()
    return c if c in CONFIG_LABELS else "model_only"


def run_label(rec):
    """The plain bar and list label that says what the run went through: full stack + mode, or model only."""
    rec = rec if isinstance(rec, dict) else {}
    if rec.get("run_label"):
        return str(rec["run_label"])
    if run_configuration(rec) == "full_stack":
        m = str(rec.get("mode") or "").strip()
        return "Bubba 4B, full stack" + (f", Mode {m}" if m else "")
    model = str(rec.get("model") or "").strip()
    if not model or model.lower().startswith("bubba"):
        return "Bubba 4B, model only"
    return f"{model}, model only"


def pick_measured(runs, bench_id, configuration="model_only"):
    """Best saved measure for one benchmark and one configuration: newest complete full run, else newest complete quick run."""
    cfg = normalize_configuration(configuration) or "model_only"
    complete = [r for r in runs if isinstance(r, dict) and r.get("benchmark") == bench_id
                and r.get("state") == "complete" and isinstance(r.get("score"), (int, float))
                and run_configuration(r) == cfg]
    full = [r for r in complete if r.get("size") == "full"]
    pool = full or complete
    if not pool:
        return None
    r = sorted(pool, key=lambda x: (x.get("created") or "", x.get("run_id") or ""), reverse=True)[0]
    return {"run_id": r.get("run_id"), "score": r.get("score"), "correct": r.get("correct"),
            "items_total": r.get("items_total"), "size": r.get("size"), "is_sample": bool(r.get("sample", {}).get("is_sample")),
            "seed": (r.get("sample") or {}).get("seed"),
            "model": r.get("model"), "mode": r.get("mode") or "", "configuration": cfg,
            "configuration_label": CONFIG_LABELS[cfg], "mode_name": r.get("mode_name") or "",
            "mode_model": r.get("mode_model") or r.get("model") or "", "run_label": run_label(r),
            "date": r.get("date") or r.get("created"), "label": r.get("label") or ""}


def measured_by_benchmark(runs):
    """Best saved measure for each runnable benchmark, kept apart for full stack and model only.

    A full-stack best also counts the complete modes saved inside an all-four-modes run (pass 75).
    """
    pool = []
    for r in runs or []:
        if not isinstance(r, dict):
            continue
        pool.append(r)
        if run_configuration(r) == "full_stack" and sweep_results(r):
            pool.extend(sweep_bars(r))
    return {b["id"]: {"full_stack": pick_measured(pool, b["id"], "full_stack"),
                      "model_only": pick_measured(pool, b["id"], "model_only")}
            for b in BENCHMARKS if b.get("runnable")}


def sweep_results(rec):
    """Per-mode results saved in one all-four-modes run. Empty list for every other run."""
    rec = rec if isinstance(rec, dict) else {}
    out = []
    sw = rec.get("sweep") if isinstance(rec.get("sweep"), dict) else {}
    modes = sw.get("modes") if isinstance(sw.get("modes"), list) else []
    for m in modes:
        if not isinstance(m, dict):
            continue
        letter = str(m.get("mode") or "").strip()
        if letter not in ("A", "B", "C", "D"):
            continue
        res = m.get("result") if isinstance(m.get("result"), dict) else {}
        out.append({
            "mode": letter, "mode_name": m.get("mode_name") or "",
            "mode_model": m.get("mode_model") or "", "mode_parts": list(m.get("mode_parts") or []),
            "mode_group": m.get("mode_group") or "",
            "state": res.get("state") or m.get("state") or "waiting",
            "score": res.get("score"), "correct": res.get("correct") or 0,
            "items_done": res.get("items_done") or 0, "items_total": res.get("items_total") or 0,
            "error": res.get("error") or m.get("error"),
            "run_label": f"Bubba 4B, full stack, Mode {letter}",
            "label": rec.get("label") or "", "date": rec.get("date") or rec.get("created"),
            "run_id": rec.get("run_id"), "benchmark": rec.get("benchmark"),
            "size": rec.get("size"), "sample": dict(rec.get("sample") or {}),
        })
    return out


def sweep_bars(rec):
    """Virtual full-stack run records for the complete modes of an all-four-modes run (for per-mode bars)."""
    out = []
    if not isinstance(rec, dict):
        return out
    for r in sweep_results(rec):
        if r.get("state") != "complete" or not isinstance(r.get("score"), (int, float)):
            continue
        out.append({
            "run_id": rec.get("run_id"), "benchmark": rec.get("benchmark"), "state": "complete",
            "size": rec.get("size"), "score": r.get("score"), "correct": r.get("correct"),
            "items_total": r.get("items_total"), "model": r.get("mode_model"),
            "mode": r.get("mode"), "mode_name": r.get("mode_name"), "mode_model": r.get("mode_model"),
            "configuration": "full_stack", "run_label": r.get("run_label"),
            "sample": r.get("sample") or {}, "created": rec.get("created"),
            "date": rec.get("date") or rec.get("created"), "label": rec.get("label") or "",
        })
    return out


def pick_measured_by_mode(runs, bench_id):
    """Best complete full-stack score for each mode (A to D) plus model only, from single-mode and sweep runs.

    One entry per full-stack mode that has a result, in A, B, C, D order, then model only.
    """
    pool = []
    for r in runs:
        if not isinstance(r, dict) or r.get("benchmark") != bench_id:
            continue
        if run_configuration(r) == "full_stack" and sweep_results(r):
            pool.extend(sweep_bars(r))
        else:
            pool.append(r)
    out = []
    for letter in ("A", "B", "C", "D"):
        cands = [r for r in pool if r.get("state") == "complete" and isinstance(r.get("score"), (int, float))
                 and run_configuration(r) == "full_stack" and str(r.get("mode") or "") == letter]
        if not cands:
            continue
        full = [r for r in cands if r.get("size") == "full"]
        picked = sorted(full or cands, key=lambda x: (x.get("created") or "", x.get("run_id") or ""), reverse=True)[0]
        m = pick_measured([picked], bench_id, "full_stack")
        if m:
            m["run_label"] = f"Bubba 4B, full stack, Mode {letter}"
            m["mode"] = letter
            out.append(m)
    mo = pick_measured(pool, bench_id, "model_only")
    if mo:
        out.append(mo)
    return out


def all_chart(reference_benches):
    """Data for the All view of the compare card: one group per benchmark that has at least one Bubba run.

    Every bar carries its benchmark name, model (or run label with configuration and mode) and score.
    Published bars are only made for published numbers; a blank cell stays blank and is listed in
    not_published. Bubba bars exist only for complete runs that exist. One fixed colour per benchmark.
    """
    groups = []
    for b in reference_benches or []:
        bid = b.get("id")
        title = b.get("title") or bid
        color = bench_color(bid)
        ours = []
        for m in b.get("measured_modes") or []:
            if not m or not isinstance(m.get("score"), (int, float)):
                continue
            cfg = m.get("configuration") or "model_only"
            mode = str(m.get("mode") or "")
            run_label = m.get("run_label") or run_label_from(m)
            display = f"{round(float(m['score']), 2):g}%"
            ours.append({
                "kind": "ours", "benchmark": bid, "benchmark_title": title, "color": color,
                "model": m.get("mode_model") or m.get("model") or "", "model_label": run_label,
                "configuration": cfg, "configuration_label": CONFIG_LABELS.get(cfg, cfg),
                "mode": mode, "label": f"{run_label} \u00b7 {title}",
                "score": float(m["score"]), "display": display,
                "is_sample": bool(m.get("is_sample")), "size": m.get("size") or "",
                "correct": m.get("correct"), "items_total": m.get("items_total"),
                "run_id": m.get("run_id") or "", "date": m.get("date") or "",
            })
        if not ours:
            continue
        bars = list(ours)
        not_published = []
        for row in b.get("rows") or []:
            if row.get("ours"):
                continue
            model_label = row.get("label") or row.get("model") or ""
            if row.get("published") and isinstance(row.get("score"), (int, float)):
                disp = str(row.get("display") or row["score"]) + "%"
                bars.append({
                    "kind": "published", "benchmark": bid, "benchmark_title": title, "color": color,
                    "model": row.get("model") or "", "model_label": model_label,
                    "configuration": "published", "configuration_label": "published on the official card",
                    "mode": row.get("mode") or "", "label": f"{model_label} \u00b7 {title}",
                    "score": float(row["score"]), "display": disp, "is_sample": False,
                    "size": "", "correct": None, "items_total": None, "run_id": "", "date": "",
                })
            else:
                not_published.append(model_label)
        groups.append({"id": bid, "title": title, "color": color, "bars": bars,
                       "ours_count": len(ours), "not_published": not_published,
                       "published_count": len(bars) - len(ours)})
    return {"groups": groups, "colors": {b["id"]: bench_color(b["id"]) for b in BENCHMARKS},
            "count": len(groups)}


def run_label_from(m):
    """Fallback plain run label when a measured entry has no saved run_label."""
    m = m if isinstance(m, dict) else {}
    if m.get("configuration") == "full_stack":
        return "Bubba 4B, full stack" + (f", Mode {m.get('mode')}" if m.get("mode") else "")
    return "Bubba 4B, model only"


def render_public_markdown(rec):
    if rec.get("benchmark") == "all":
        b = {"title": "All benchmarks"}
    else:
        b = benchmark_by_id(rec.get("benchmark")) if rec.get("benchmark") in BENCH_BY_ID else {"title": rec.get("benchmark")}
    sample = rec.get("sample") or {}
    cfg = run_configuration(rec)
    bt = rec.get("batch_total") if isinstance(rec.get("batch_total"), dict) else {}
    if rec.get("benchmark") == "all":
        if isinstance(bt.get("score"), (int, float)):
            score_line = (f"- Batch total: {bt.get('score')}% (batch total from {bt.get('suites_scored', 0)} of "
                          f"{bt.get('suites_total', 0)} suite results, {bt.get('correct', 0)} of {bt.get('items_total', 0)} "
                          f"items correct" + ("; partial" if bt.get("partial") else "") + "). This is a batch total, not one "
                          "suite's score; no single score is combined across benchmarks: each benchmark keeps its own score")
        else:
            score_line = ("- Batch total: not scored yet (the batch total is made from the completed suite results; "
                          "no single score is combined across benchmarks: each benchmark keeps its own score)")
    elif rec.get("score") is not None:
        score_line = f"- Score: {rec.get('score')} (W/O Judge: code scorer only)"
    else:
        score_line = "- Score: not finished"
    lines = [
        f"# Public benchmark run: {b.get('title')}",
        "",
        f"- Run id: {rec.get('run_id')}",
        f"- Date: {rec.get('date')}",
        f"- Benchmark: {b.get('title')} ({rec.get('benchmark')})",
        f"- Size: {sample.get('label') or rec.get('size')} ({rec.get('items_total')} items, quick seed {sample.get('seed')})",
        f"- Model: {rec.get('model')} ({rec.get('variant')})",
        f"- Runs through: {run_label(rec)} ({CONFIG_LABELS[cfg]})",
        f"- State: {rec.get('state')}" + (f" ({rec.get('error')})" if rec.get("error") else ""),
        f"- Items done: {rec.get('items_done')} of {rec.get('items_total')}",
        f"- Correct: {rec.get('correct')}",
        score_line,
        "- Judge: off (W/O Judge only). The judge pass is optional and off for public runs; "
        "the code scorer runs on every suite and the code score is the score. With Judge and the gap callout are only on diagnostic runs.",
        f"- Thinking: {rec.get('thinking')}; sampling: temperature {rec.get('sampling', {}).get('temperature')}, "
        f"seed {rec.get('sampling', {}).get('seed')}, pass@1, max_tokens {rec.get('sampling', {}).get('max_tokens')}",
        f"- Context: {rec.get('context', {}).get('note')}",
        f"- Quant: {rec.get('quant_note')}",
        f"- Scorer: {rec.get('scorer', {}).get('name')} (version {rec.get('scorer', {}).get('version')})",
        f"- Dataset revision: {rec.get('dataset', {}).get('revision')} (manifest sha256 {rec.get('dataset', {}).get('manifest_sha256')})",
        f"- Project commit: {rec.get('project_commit')}",
        "",
        "Per-item replies are in responses.jsonl. Every run has its own folder and old runs are never overwritten.",
        "",
    ]
    tail = lines.index("Per-item replies are in responses.jsonl. Every run has its own folder and old runs are never overwritten.") - 1
    extra = []
    if cfg == "full_stack":
        parts = ", ".join(str(x) for x in rec.get("mode_parts") or [])
        extra.append(f"- Mode: Mode {rec.get('mode')} ({rec.get('mode_name')}); model {rec.get('mode_model')}; "
                     f"parts {parts or 'none'}; group {rec.get('mode_group')}")
        load = rec.get("stack_load")
        if isinstance(load, dict) and load.get("loaded"):
            done_parts = ", ".join(str(x.get("model")) for x in load.get("loaded") or [] if isinstance(x, dict))
            after_run = ", ".join(str(x) for x in load.get("running_after") or []) or "not readable"
            extra.append(f"- Parts loaded: {done_parts} (one warm-up chat per part through llama-swap; "
                         f"/running after load: {after_run})")
    settings = rec.get("settings")
    if isinstance(settings, dict) and settings:
        extra.append("- Settings: " + json.dumps(settings, ensure_ascii=False, sort_keys=True))
    use = rec.get("tool_use")
    if isinstance(use, dict) and use:
        extra.append(f"- Tool use: {use.get('items_attached', 0)} of {use.get('items', 0)} items had tools attached, "
                     f"{use.get('items_called', 0)} items made tool calls, {use.get('calls', 0)} tool calls in total")
    if isinstance(rec.get("sweep"), dict) and (rec.get("sweep") or {}).get("modes"):
        extra.append(f"- All four modes: {', '.join(str(x) for x in (rec.get('sweep') or {}).get('order') or [])}; "
                     "each mode ran in order with an unload and a GPU-clear check between modes.")
    if extra:
        lines[tail:tail] = extra
    if ps.is_suite(rec.get("benchmark")):
        lines = lines[:tail] + ps.render_suite_markdown(rec) + lines[tail:]
    results = rec.get("results") or sweep_results(rec)
    if results:
        lines += ["## Results per mode", "",
                  "| Mode | Run label | State | Score | Correct | Items done | Error |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in results:
            if not isinstance(r, dict):
                continue
            lines.append(f"| {r.get('mode') or ''} | {r.get('run_label') or run_label_from(r)} | {r.get('state') or ''} | "
                         f"{r.get('score') if r.get('score') is not None else 'not scored'} | {r.get('correct') or 0} | "
                         f"{r.get('items_done') or 0} of {r.get('items_total') or 0} | {r.get('error') or ''} |")
        lines.append("")
    if rec.get("benchmark") == "all" and isinstance(rec.get("children"), list):
        lines += ["## Child runs (each benchmark is its own run id)", "",
                  "| Benchmark | Run id | State | Score | Correct | Items done | Error |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for ch in rec.get("children") or []:
            if not isinstance(ch, dict):
                continue
            lines.append(f"| {ch.get('benchmark_title') or ch.get('benchmark') or ''} | {ch.get('run_id') or ''} | "
                         f"{ch.get('state') or ''} | {ch.get('score') if ch.get('score') is not None else 'not scored'} | "
                         f"{ch.get('correct') or 0} | {ch.get('items_done') or 0} of {ch.get('items_total') or 0} | "
                         f"{ch.get('error') or ''} |")
        bt_line = ""
        if isinstance(bt.get("score"), (int, float)):
            bt_line = (f" Batch total: {bt.get('score')}% (batch total, not one suite's score; "
                       f"{bt.get('correct', 0)} of {bt.get('items_total', 0)} items correct across "
                       f"{bt.get('suites_scored', 0)} of {bt.get('suites_total', 0)} suites).")
        lines += ["", "Order: " + (", ".join(str(t) for t in rec.get("order_titles") or []) or "none") + ". "
                      "The sweep links its child runs by run id: each child run.json has sweep_run_id set to this sweep "
                      "run id, and this sweep lists them under children. Each suite keeps its own score: "
                      "no single score is combined across benchmarks." + bt_line, ""]
    return "\n".join(lines)
