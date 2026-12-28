# Fine-tuning Datasets

Status: **downloaded 2026-12-25** (pass 66). Six fine-tuning datasets for the six wanted specialties: coding, agentic workflow, sub-agents, memory, reasoning and tool usage. No general chat, no instruction-following, no creative writing, no roleplay, no identity or persona rows. No training run, GPU test, model load or server in this pass. Report: `GamePlan\66-finetuning-datasets.md`.

Part: Training data. Plain words for any word you do not know are in [[Words List]]. The note rules are in [[Vault Rules - HARD]].

## The idea in plain words

The main model already talks well. This pass adds training data for the six jobs we want it to do better. Every row teaches one of those jobs. Each set lives in its own folder under `training\data\<short-name>\`, so you can test them one at a time.

Each folder holds:

- `raw\` — the original downloaded files, unchanged;
- `train.jsonl` — clean rows, one JSON object per line with a `text` field;
- `manifest.json` — source repo, revision, licence, row counts, bytes, SHA-256 of each file, specialty, the `trainer_data.py` kind and flags, and the exact convert command;
- `README.md` — this same set explained for one folder;
- `sample.txt` — the first 3 rows in plain text.

## The six sets

| Folder | Specialty it trains | Source repo | Licence | Raw rows | Clean rows | Size (bytes) |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `commitpackft-python` | coding | `bigcode/commitpackft` (MIT) | MIT | 56,025 | 4,000 | 143,767,977 |
| `xlam-tool-calling` | tool usage | `lockon/xlam-function-calling-60k` (CC-BY-4.0, mirror of Salesforce) | CC-BY-4.0 | 60,000 | 5,000 | 104,231,899 |
| `memory-notes-sft` | memory (explicit facts recall) | `WhitehatD/ministral-cortex-memory-sft` | Apache-2.0 | 20,432 | 3,000 | 735,609,645 |
| `s1k-reasoning` | reasoning with verifiable answers | `simplescaling/s1K-1.1` | MIT | 1,000 | 958 in `train.jsonl` (1,000 before the guard) | 99,486,386 |
| `agent-trajectories` | agentic workflow (tool loops) | `israellaguan` tool-use trajectories dataset on Hugging Face | MIT | 403 | 403 | 81,876,089 |
| `subagent-pairs` | sub-agents (brief and report) | `israellaguan` tool-use trajectories dataset on Hugging Face | MIT | 284 | 284 | 2,633,947 |

Total download is about 939 MB of raw files and about 1.17 GB with the clean files, well under the 40 GB budget.

Caps: the first three sets are big on Hugging Face, so `train.jsonl` takes a capped slice (4,000 / 5,000 / 3,000 rows) and keeps the whole raw file on disk. The last three sets are small and use all their train rows. `s1k-reasoning` keeps the original parquet and a `raw\rows.jsonl` extracted from it with pyarrow in the training Python (no torch).

Pass 80 rebuilt `s1k-reasoning/train.jsonl` from raw to 958 rows (961 before; old rows 381, 472 and 677 removed as SuperGPQA prompt or answer overlaps; 42 benchmark-overlap rows skipped). Backup: `backups\pre-pass80-training-data\s1k-reasoning\train.jsonl`. The manifest, README and sample are updated. A scan with the stronger guard (prompts and answers, underscore-insensitive, near and coverage checks) finds 0 hits in all six sets (`logs\pass80-final-leakage-scan.txt`). The other five sets are unchanged in row count and scan clean.

## The new converters in `scripts\trainer_data.py`

The old kinds are unchanged: `memory`, `router`, `format-classification`, `images`, `vision`. Five new kinds were added for the downloaded shapes:

| Kind | Input row shape | What the text row holds | Used by |
| --- | --- | --- | --- |
| `tool-chat` | `query`, `tools`, `answers` | `TOOLS:` block, `USER:`, `ASSISTANT TOOL CALLS:` | `xlam-tool-calling` |
| `chat-messages` | `messages` (the cloud API vendor roles, optional `tool_calls`) | role transcript with `TOOL_CALLS:` lines | `memory-notes-sft`, `agent-trajectories` |
| `commit-edit` | `old_file`, `new_file`, `old_contents`, `new_contents`, `subject` / `message` | `TASK:`, `CURRENT CODE:`, `UPDATED CODE:` | `commitpackft-python` |
| `subagent-pair` | `brief`, `report` | `DELEGATED TASK:`, `SUB-AGENT REPORT:` | `subagent-pairs` |
| `reasoning-cot` | `question`, `solution`, thinking and attempt | `QUESTION:`, `REASONING:`, `RESPONSE:`, `FINAL ANSWER:` | `s1k-reasoning` |

`commit-edit` skips duplicate edits, rows over `--max-chars` (default 12,000) and rows where nothing changed, and reports the counts. `tool-chat` skips duplicate and empty rows and reports the counts. Every converter is stdlib only: no torch, no GPU, no model load.

## Which part each set fits

Every set is text rows (`{"text": "..."}`). They fit **Main model (Bubba 4B)**, the **MTP head** and the **Ornith 9B sidecar**. They do not fit the embedder or reranker (those need `query`, `positive`, `negatives` triples), the drafter slot (needs router label rows) or the vision projector (needs image + caption rows).

## How to use one set (owner)

1. Pick `<project folder>\training\data\<folder>\train.jsonl` in the 07 Fine-tuner dataset box and the part **Main model (Bubba 4B)**. The site fills the safe settings from `config\finetune.json`.
2. Run a 2-step smoke test first.
3. Then run the suggested steps for that set from the pick list below. Rebuild `train.jsonl` at any time with the command in the folder's `manifest.json` (kind and flags) or the folder `README.md`.

### Pick list

| Folder | Specialty | Clean rows | Suggestions for main 4B |
| --- | --- | ---: | --- |
| `s1k-reasoning` | reasoning | 958 | **First run: 60 steps** (about 480 examples, half an epoch). Smallest set, short verifiable answers. |
| `xlam-tool-calling` | tool usage | 5,000 | 60 steps (about 480 examples). Check tool call JSON shape. |
| `memory-notes-sft` | memory | 3,000 | 60 steps. Ask the 18-check recall set afterwards. |
| `commitpackft-python` | coding | 4,000 | 60 to 80 steps. Check one small code edit. |
| `agent-trajectories` | agentic workflow | 403 | 40 to 60 steps. Long chats are cut at 2,048 tokens. |
| `subagent-pairs` | sub-agents | 284 | 40 to 60 steps. Only 284 rows, so keep steps small. |

The direct main 4B command pattern is in `GamePlan\66-finetuning-datasets.md` section 6 and in each folder's `README.md`. Only the owner starts every real run.

## What was rejected and why (short list)

- `MemGPT/qa_data` — no licence field on the card; NQ retrieval evaluation data.
- `MemGPT/MSC-Self-Instruct`, `MemGPT/function-call-traces` — persona and general chat share, old self-instruct shape.
- `glaiveai/glaive-function-calling-v2` — old synthetic tool chat with many plain chat and refusal rows.
- `NousResearch/hermes-function-calling-v1` — synthetic and mixed with general chat and JSON-mode rows.
- `xiaowu0162/longmemeval`, `ai-hyz/MemoryAgentBench` — benchmarks, not training data.
- `eason-hk-barcelona/agentmemory-trajectories` — card says never train on it (benchmark questions inside).
- `WenyiWU0111/CoMEM-agent-memory-trajectories` — GUI VLM agent runs, mostly failures, not text memory recall.
- `rmems/agent-memory-compaction-trajectories`, `rmems/multi-agent-coordination-transcripts` — cards say research only and training blocked.
- `rmems/delegation-planning-trajectories` — synthetic scripted toy; real sub-agent pairs chosen instead.
- `cogito233/subagent-study-data` — benchmark task rollouts; large compressed archives.
- `semianalysisai/cc-traces-weka-with-subagents-060826` — request timing and hash stats, not usable text rows.
- `AlicanKiraz0/Agentic-Chain-of-Thought-Coding-SFT-Dataset`, `Nexlab/fable5-agentic-coding-sft` — synthetic distilled filler with unclear provenance.
- `open-r1/OpenR1-Math-220k`, `AI-MO/NuminaMath-CoT`, `nvidia/OpenCodeReasoning` — clean licences but 4 to 7 GB each; the small s1K set was picked instead.
- `thoughtworks/agentic-coding-trajectories` — licence `other`, unclear weight redistribution.
- `ethanker/agentic_coding_dataset` — mix of instruction-following and benchmark sets.
- `Salesforce/xlam-function-calling-60k` original page — gated login; used the public mirror with the same revision and licence.

## Checks run (no model, no GPU)

- Pre-edit backup PASS: `logs\pass66-pre-edit-backup.txt` (`backups\slot4\2026-12-31`; oldest slot rotated; `backups\main` untouched).
- `py_compile` on the touched scripts: pass.
- Real-file converter runs and duplicate/empty check: `logs\pass66-inspect.log`.
- `finetune_bench_test.py`: `logs\pass66-bench-test.txt` (4 new pass 66 checks; total in the log).
- Vault check: `logs\pass66-vault-check.txt` PASS.

## Links

- [[Fine-tuner and Benchmarks]]
- [[Trainer Sidecars Build]]
- [[Words List]]
- [[Vault Rules - HARD]]
- [[Index]]
- [[Start Here]]
