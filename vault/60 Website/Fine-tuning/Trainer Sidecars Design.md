# Trainer Sidecars Design

Status: **design only, 2026-12-24** (research and planning; nothing installed, downloaded, loaded, trained or run on the GPU). Design record: `GamePlan\49-trainer-sidecars-design.md`. Pre-edit backup: `backups\slot5\2026-12-24-pass49` (verified copy of vault, scripts, config and website; log `logs\pass49-backup.txt`, 208 files / 4,826,845 bytes, 2026-12-24 15:10:59). Later build: the target picker, config, embed/rerank trainers and export plans are built; see [[Trainer Sidecars Build]] and `GamePlan\52-trainer-sidecars-build.md`.

Part: Website. Folder: `60 Website\Fine-tuning\`. The 4B base is present at `<project folder>\training\base\Qwen3.5-4B` (safetensors, 9.34 GB folder, verified). `scripts\bubba_trainer.py` and `scripts\export_finetune_model.py` exist from the other chat; they were read, not edited.

This note explains, in plain words, how the website's 07 Fine-tuner can train every other part of BubbaAI beside the main model. Read [[Own Trainer Design]] first for the main 4B trainer (report 48), and [[Fine-tuner and Benchmarks]] for the tab itself. The hard rules for notes are in [[Vault Rules - HARD]]. Plain words for other terms are in [[Words List]].

## Words used here

- **Sidecar**: a part that runs beside the main model, such as a drafter slot, a coding model, an embedder or a reranker.
- **Weights**: the learned numbers inside a model. Training changes weights or adds a small adapter beside them.
- **Base weights (HF base)**: the original safetensors files from Hugging Face that a trainer starts from. A GGUF file cannot be trained in place; see [[Own Trainer Design]].
- **Safetensors**: the standard Hugging Face file format for weights. **GGUF** is the llama.cpp inference file format.
- **Drafter slot**: the small model (Bubba 0.8B or 2B) that classifies requests for the router and can draft tokens. See [[Drafter Slot]].
- **MTP head**: "Multi-Token Prediction" head. A small extra layer in the model that guesses future tokens for speculative decoding. On the 4B model it is a separate file; on Ornith it is inside the model file.
- **Embedder**: the model that turns text into a list of numbers (vectors) so similar text can be found. Here Bubba Embed 0.6B (1024 numbers). See [[Embedding and Reranker]].
- **Reranker**: the model that reads a query with each found text and gives a relevance score. Here Bubba Rerank 0.6B.
- **LoRA (Low-Rank Adaptation)**: training method that freezes the base model and trains a small set of extra numbers (the **adapter**) beside it.
- **QLoRA**: LoRA on a base model stored in 4 bits (NF4) to save graphics memory. The 4-bit base stays frozen; the adapter trains in 16-bit bfloat16 (bf16).
- **Hard negative**: a wrong document that looks close to the right answer; used in training to teach the model to separate near misses.
- **InfoNCE / contrastive loss**: a training loss that pulls a query's vector close to its correct document and pushes it away from wrong documents. See the Qwen3 Embedding paper.
- **Cross-encoder**: a model that reads a query and a document together and outputs one score. The Qwen3 reranker is a generative cross-encoder that scores with the words "yes" and "no".
- **Router**: the Python rules plus the slot model that pick the mode (A, B, C, D) for a request. See [[Server and Ports]].
- **J-Space**: the Python workspace tool service. No model weights. See [[J-Space]].
- **Graph RAG**: search that finds notes and follows links to gather context. Here the graph service on 8088. No model weights. See [[Graph and Graph RAG]].
- **Re-embed**: turn every saved fact in the memory database into new vectors after changing the embedder. Old vectors do not match a new embedder.
- **Target**: one choice in the Fine-tuner that sets the base weights, data format, trainer, settings, evaluation and export plan (for example `embedder_06b`).
- **Checkpoint / resume**: a saved training state that lets a stopped run continue later. See [[Own Trainer Design]].
- **Merge, convert, quantize**: add the adapter into the bf16 base (merge), turn it into GGUF with a llama.cpp converter, then lower precision with `llama-quantize.exe`. See [[Own Trainer Design]].

## What is beside the main model (inventory, 2026-12-24)

From `models\`, `config\llama-swap.yaml`, `config\drafter.json`, `config\ornith.json`, `config\memory.json`, `config\website.json`, `config\jspace.json`, `config\graph.json` and the vault notes [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Ornith - Bubba 9B]], [[Embedding and Reranker]], [[Server and Ports]].

| Part | Weights or code | Current files | Role |
| --- | --- | --- | --- |
| Main Bubba 4B | weights | `Qwen3.5-4B-Q4_K_M.gguf`, 3,032,091,584 B (stock Qwen3.5-4B) | answers chat, plans and tools; llama-swap port 8081 |
| MTP head (4B) | weights | `mtp-Qwen3.5-4B-Q4_0.gguf`, 436,417,984 B; 15 MTP tensors, block_count 33 | drafts ahead for `bubba-4b`; 39.66% acceptance at 4k, 48.39% at 32k (Phase 3) |
| Drafter slot 0.8B | weights | `Qwen3.5-0.8B-Q4_K_M.gguf`, 532,517,120 B | router classifier (thinking off, `max_tokens 6`); active slot; port 8082 |
| Drafter slot 2B | weights | `Qwen3.5-2B-Q4_K_M.gguf`, 1,280,835,840 B | other slot choice in `config\drafter.json` |
| Ornith 9B sidecar (Bubba 9B) | weights | `Ornith-1.5-9B-Q4_K_M.gguf`, 5,780,090,816 B; built-in MTP layer (block_count 33) | heavy coding sidecar; `bubba-9b` (Mode B, 32k, MTP on) and `bubba-9b-long` (Mode C, 256k, MTP off); port 8083 |
| Embedder (Bubba Embed 0.6B) | weights | `Qwen3-Embedding-0.6B-Q8_0.gguf`, 639,150,592 B | text to 1024-number vectors; memory child on port 8085 |
| Reranker (Bubba Rerank 0.6B) | weights | `qwen3-reranker-0.6b-q8_0.gguf`, 639,153,184 B | relevance scores; memory child on port 8086 |
| Vision projector (`mmproj`) | weights | `mmproj-Qwen3.5-4B-Q8_0.gguf`, 366,894,560 B | image input for 4B; used in tests with `--mmproj`; the live llama-swap entries do not pass it now |
| Memory service | code + SQLite data | `scripts\memory_service.py`, `memory\memory.db` (8 facts, 8 chunks, 39 searches at last read) | saves and searches facts; owns the embed/rerank children |
| J-Space service | code + JSON files | `scripts\jspace_service.py`, `jspace\` (133 JSON workspaces, 89,008 bytes at Phase 9 fix2) | scratch workspace for multi-step tasks |
| Graph service | code + SQLite data | `scripts\graph_service.py`, `graph\graph.db` | linked notes and two-hop Graph RAG |
| Router rules | code | `scripts\router.py`, `config\router-fixed-prompts.json` | fixed rules plus the slot label; precedence memory > J-Space > graph |
| Website, Benchmarks, llama-swap config | code | `scripts\website_service.py`, `scripts\benchmark_service.py`, `scripts\phase3_slot_config.py`, `website\` | UI, tests, generated model config; no weights |

The router names three planned parts with no files in this repo: `bubba-translator-7b` (rule 8), audio sidecar `bubba-4.5b` (rule 7), and optional Reasoner 7B (rule 6). They are not current targets.

## Trainable parts and code-only parts

**Trainable (weights):** main 4B, MTP head (4B and Ornith), drafter slot 0.8B and 2B, Ornith 9B sidecar, embedder 0.6B, reranker 0.6B, and the optional vision projector.

**Code-only (no weights):** memory service, J-Space, graph service, router rules, website, Benchmarks, llama-swap config. "Training" these means data, settings, tool descriptions, prompts and tests, not gradient training. The router's labeler is the slot model; improving it means training the slot weights or editing the fixed rules. See the table in the report for each code-only part's real control (database backup/re-embed, config limits, tool schemas, tests).

## Method, data, time and switch-back per trainable part

Numbers and full source links are in `GamePlan\49-trainer-sidecars-design.md`. Time and 3060 memory figures not copied from a measured run are estimates.

| Target | Base weights and download | Method for 12 GB | Data (project source) | What changes / switch back |
| --- | --- | --- | --- | --- |
| Main 4B (`main_4b`) | `Qwen/Qwen3.5-4B`, 9.32 GB shards / 9.34 GB folder, Apache-2.0; present at `training\base\Qwen3.5-4B`, verified | QLoRA, rank 16, 2048 then 4096; 6.70 GB measured at 512 on a 3080 Ti; 3060 estimates 8–10 GB at 4k and 20–30 s/step at 2048 | website text/chat datasets (`load_dataset_text`); memory facts/episodes, chat logs, owner data | new `Bubba-4B-FT-<tag>` GGUFs; new ID in `phase3_slot_config.py` and `config\website.json` `chat_models`; regenerate `llama-swap.yaml`; switch back by choosing `bubba-4b` |
| MTP head 4B (`mtp_4b`) | included in the 4B base, 0 GB extra | fine-tune only the MTP head, base frozen (native MTP loss; NeMo AutoModel / vLLM Speculators); own loop needs new code | same text/chat data as the base model | new `mtp-...-Q4_0.gguf` (0.436 GB) or new path in `config\drafter.json`; regenerate; affects draft speed only (not answers); switch back old file/path |
| Drafter 0.8B (`drafter_08b`) | `Qwen/Qwen3.5-0.8B`, 1.75 GB, Apache-2.0 | bf16 LoRA (Unsloth lists 3 GB; fits), or QLoRA | router labels (`logs\router-decisions.jsonl`, 10 fixed prompts, 7 labels) plus paraphrases; optional chat data | new GGUF in `models\`, new/changed path in `config\drafter.json`; switch back `drafter.model`; `draft-simple` is a measured loss (about -47% tok/s), so use it for routing, not drafting |
| Drafter 2B (`drafter_2b`) | `Qwen/Qwen3.5-2B`, 4.55 GB, Apache-2.0 | bf16 LoRA (5 GB listed) or QLoRA | same as 0.8B | same as 0.8B, other config entry |
| Ornith 9B (`sidecar_9b`) | `ornith-ai/Ornith-1.5-9B`, 19.31 GB (4 shards), MIT, Qwen3.5 architecture, MTP layer inside | **QLoRA only**, 512–1024 tokens (bf16 LoRA needs 22–24 GB; QLoRA 9B minimum listed 6.5 GB) | code/agent SFT data (coding task, code fixes, repo edits, tool JSON) | new Ornith GGUF or LoRA adapter. CPU merge needs about 38.6 GB RAM (> 31.94 GB on this PC), so use a LoRA GGUF adapter (`llama-server --lora`, needs new generator option) or a sharded merge; update `config\ornith.json`; switch back old path |
| Embedder 0.6B (`embedder_06b`) | `Qwen/Qwen3-Embedding-0.6B`, 1.19 GB, Apache-2.0 | bf16 LoRA or full fine-tune, InfoNCE with in-batch + hard negatives; keep **1024 output numbers** | memory DB facts/chunks and `searches`; query->positive->hard-negative JSONL; hold out the 6 recall queries; distractors as in Phase 9 | merge, convert GGUF, quantize Q8_0 (639 MB current), update `config\memory.json` embed path, restart memory service, **back up and re-embed every chunk** in `memory\memory.db`; switch back old path + old DB backup |
| Reranker 0.6B (`reranker_06b`) | `Qwen/Qwen3-Reranker-0.6B`, 1.19 GB, Apache-2.0 | LoRA, pointwise yes/no BCE or listwise cross-entropy (Qwen3 paper / SWIFT docs), 256–512 tokens | query->relevant fact->hard negatives JSONL from memory DB and Phase 9 distractors; hold out recall queries | merge, convert GGUF (must include classifier head `cls.output.weight`, rank pooling, yes/no labels; else scores are near zero), quantize Q8_0, update `config\memory.json` rerank path, restart; no re-embed needed; switch back old path |
| Vision projector (`vision_4b`, optional) | included in 4B / Ornith base, 0 GB extra | multimodal SFT, freeze LLM, train projector on image + prompt + answer pairs | none in the repo today; owner must supply images (local only) | new mmproj GGUF (`--mmproj`), add `--mmproj` to the model entry; image question check (red square plus owner images); keep old file to switch back |

Key sources: Qwen3 Embedding paper and Qwen training docs for InfoNCE and yes/no reranker loss; Sentence Transformers docs for contrastive/rerank losses and hardware; llama.cpp speculative docs and `qwen35.cpp` for MTP; NeMo AutoModel and vLLM Speculators for MTP head fine-tuning; llama.cpp PRs #15023/#14029/#15824 and issues #16407/#25447 for embed/rerank GGUF conversion and classifier-head traps; Unsloth Qwen3.5 and requirements pages for VRAM; HF API metadata for file sizes and licenses (all read 2026-12-24; links in report 49).

## Recommended order and total downloads

| Order | Target | Download | Why this order |
| --- | --- | --- | --- |
| 1 | Main 4B | 9.32 GB | already designed in report 48; finish the Windows 10 peft/bitsandbytes gate and smoke run |
| 2 | Embedder 0.6B | 1.19 GB | small, fast, direct recall benefit; proves target picker, triple data, export and re-embed safely |
| 3 | Reranker 0.6B | 1.19 GB | same data as embedder; proves the classifier-head GGUF check |
| 4 | Drafter 0.8B | 1.75 GB | easy bf16 LoRA; improves router labels |
| 5 | Ornith 9B sidecar | 19.31 GB | largest download; QLoRA only at 512–1024; needs LoRA-GGUF/sharded merge route |
| 6 | Drafter 2B | 4.55 GB | optional, only if 0.8B is not enough |
| 7 | MTP head 4B | 0 GB extra | speed only; needs new MTP-loss training code |
| 8 | Vision projector | 0 GB extra | needs an image dataset and `--mmproj` wiring |

**Total bases if all are trained once: 37.31 GB** (9.32 + 1.19 + 1.19 + 1.75 + 19.31 + 4.55), plus about 45 MB packages from report 48. All caches and bases go in the project folder or another chosen folder (`training\cache\`; `training\base\`). Temporary export disk is extra (about 22 GB for 4B, much more for a merged 9B). No download was made in this design pass.

## How the 07 Fine-tuner changes (design)

- **Target picker** at the top of the form: Main model (4B), Embedder (0.6B), Reranker (0.6B), Drafter slot (0.8B), Drafter slot (2B), Ornith 9B sidecar, MTP head (4B, speed only), Vision projector (optional). The target card shows base folder/presence/size, method, dataset format, context range, export files and switch-back setting. Missing base shows the download size; download asks first.
- **Data by target**: text/chat (main, slots, sidecar, MTP); JSONL triples `query`, `positive`, `negatives` (embedder, reranker); JSONL classification `text`, `label` (drafter slots; 7 labels); image + prompt + answer (vision, later). A helper builds memory triples and router-label data from the live DB/logs and holds out test queries.
- **Config `config\finetune.json`**: add `default_target`, a `targets` map (base folder, bytes, method, context bounds, dataset format, export plan) and `target_trainer_commands`; keep `local_trainer_command` as the main fallback while `scripts\bubba_trainer.py` is being built in the other chat.
- **`scripts\finetune_service.py`**: list targets and base status; accept `target`; relax the `.gguf` base rule for safetensors targets; validate dataset shape per format; per-target context/settings; store target/base/export plan in `run.json`; add an explicit export route and a re-embed action for the embedder; keep the same run folder, pause, stop and resume API.
- **`scripts\finetune_worker.py`**: pass target placeholders; add the 30 s grace wait on pause/stop so the trainer saves before termination; keep the trainer's final step instead of forcing the target on exit 0; scan logs for step/loss plus optional eval; no automatic export on completion.
- **Tab (`website\index.html`, `website\app.js`, `website\styles.css`)**: target selector, target info card, format-aware dataset placeholders, target-specific fields shown or hidden, target badge on runs, export result and switch-back note, embedder re-embed step, eval summary. Same Pause, Stop, Resume and checkpoint rules for all targets.
- **Existing scripts from the other chat**: `scripts\bubba_trainer.py` (QLoRA/LoRA SFT, `--method qlora|lora`, pause/stop/checkpoint contract; no target or classification handling yet) and `scripts\export_finetune_model.py` (merge, convert with `--no-mtp`, quantize, copy). Both are read-only for this design; merge the target options after the build pass.
- **New scripts beside `scripts\bubba_trainer.py`**: `scripts\trainer_common.py` (cache env, data loader, progress/control/checkpoint/resume, VRAM guard), `scripts\bubba_embed_trainer.py`, `scripts\bubba_rerank_trainer.py`, `scripts\bubba_mtp_trainer.py` (later), `scripts\trainer_data.py` (memory triples, router labels), `scripts\export_trainer_target.py` (merge, convert, quantize, verify, copy with new name, write install plan). A target-specific evaluation helper (tests on a temp DB/ports, one load at a time, GPU only for real eval) is still planned and is not in the tree yet. `scripts\bubba_trainer.py` itself is being built in the other chat and is not edited here; it gets `--target`/`--method` support and per-target base paths when merged.

## Risks

- **Biggest risk:** 12 GB VRAM and 32 GB RAM for the 9B sidecar. bf16 LoRA does not fit; QLoRA works only at 512–1024 tokens; the normal CPU merge needs about 38.6 GB RAM. The 9B target must use a LoRA GGUF adapter (`--lora` support needed) or a sharded merge; until then it can train an adapter but cannot safely produce a deployable GGUF.
- **Embedder re-embed:** a new embedder gives a new vector space. Old chunks in `memory\memory.db` must be re-embedded in one transaction after a backup and hash check, and the 1024 dimension must stay the same; otherwise recall silently drops.
- **Reranker classifier head:** a GGUF without `cls.output.weight`, rank pooling and yes/no labels loads but returns near-zero scores; check with `gguf_dump.py` and a known relevant/irrelevant pair.
- **Windows 10 + bitsandbytes:** official support starts at Windows 11; it is the first gate for 4B QLoRA and 9B QLoRA. Fallback is bf16 LoRA at short context for 0.8B/2B/0.6B.
- **Fleet pinning:** the 7-model fleet and IDs are pinned by config/paths/smoke suites; adding model IDs or changing paths needs the expected counts updated in the same build pass.

## Links

- [[Trainer Sidecars Build]]
- [[Own Trainer Design]]
- [[Fine-tuner and Benchmarks]]
- [[Trainer Website]]
- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Embedding and Reranker]]
- [[Memory Overview]]
- [[J-Space]]
- [[Graph and Graph RAG]]
- [[Server and Ports]]
- [[Benchmarks]]
- [[Words List]]
- [[Index]]
- [[Start Here]]
