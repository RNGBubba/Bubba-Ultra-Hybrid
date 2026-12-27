# Report 49: Training every sidecar of BubbaAI from the website Fine-tuner (design only)

Date: 2026-12-24. Owner request: "can the trainer/fine-tuner also work on the sidecars, Extra models, drafter, etc? This way we can do all. You can download any and all weights needed."

This is research and design only. Nothing was installed, downloaded, loaded, trained, or run on the GPU. No live model file, database or config was changed. The 4B base was downloaded and verified by the other chat; this pass did not download it. `GamePlan\48-own-trainer-design.md`, `scripts\bubba_trainer.py` and `scripts\export_finetune_model.py` were read but not edited. Pre-edit backup: `backups\slot5\2026-12-24-pass49` (verified copy of vault, scripts, config and website; log `logs\pass49-backup.txt`, 2026-12-24 15:10:59, 208 files / 4,826,845 bytes; that slot was later reused by the 5-slot backup rotation in pass 54, so this copy was rotated away and kept as history). Matching vault note: `vault\60 Website\Trainer Sidecars Design.md`.

## Answer in one page

**Yes, the Fine-tuner can cover the whole system, but not every part has weights.** The parts fall into two groups:

- **Trainable model parts (weights):** main Bubba 4B, MTP head (4B and Ornith), drafter slot models (0.8B and 2B), Ornith 9B sidecar, embedder (0.6B), reranker (0.6B), and the optional vision projector (`mmproj`). Each needs the Hugging Face safetensors base, a target-specific training method, and an export step back to GGUF.
- **Code-only parts (no weights):** memory service, J-Space, graph service, router rules, website, llama-swap config. "Training" for these means data, settings, tool descriptions, prompts and tests. Running a gradient trainer on them does not apply. One exception: the router's classifier is the drafter slot model, so improving router choices means training the 0.8B/2B weights or editing the fixed rules.

| Part | Trainable? | Base weights to download | Size | Method on 12 GB | Recommended order |
| --- | --- | --- | --- | --- | --- |
| Main Bubba 4B | Yes | `Qwen/Qwen3.5-4B` | 9.32 GB | QLoRA (4-bit NF4, LoRA rank 16) | 1 (already designed in 48) |
| Embedder 0.6B | Yes | `Qwen/Qwen3-Embedding-0.6B` | 1.19 GB | contrastive InfoNCE with hard negatives; LoRA or full fine-tune | 2 |
| Reranker 0.6B | Yes | `Qwen/Qwen3-Reranker-0.6B` | 1.19 GB | yes/no cross-encoder loss (pointwise BCE or listwise); LoRA | 3 |
| Drafter slot 0.8B | Yes | `Qwen/Qwen3.5-0.8B` | 1.75 GB | bf16 LoRA (fits comfortably) or QLoRA | 4 |
| Ornith 9B sidecar | Yes, tight | `ornith-ai/Ornith-1.5-9B` | 19.31 GB | QLoRA only at short context (512 to 1024) | 5 |
| Drafter slot 2B | Yes, optional | `Qwen/Qwen3.5-2B` | 4.55 GB | bf16 LoRA or QLoRA | 6 (only if 0.8B is not enough) |
| MTP head (4B / Ornith) | Yes, research path | included in the base safetensors | 0 GB extra | fine-tune only the MTP head with the base frozen | 7 |
| Vision projector (`mmproj`) | Yes, optional | included in the base safetensors | 0 GB extra | multimodal SFT, freeze the LLM, train the projector | 8 (needs image data) |
| Memory, J-Space, Graph, Router rules, Website, llama-swap | No weights | none | 0 GB | settings, data, tool text and tests only | n/a |

Total safetensors download if every model part is trained once: **37.31 GB** (9.32 + 1.19 + 1.19 + 1.75 + 19.31 + 4.55), plus about 45 MB of Python packages from report 48. Temporary export space is extra (about 22 GB for 4B merge and GGUF, more for 9B if merged). All caches must stay on E: or F: (the project uses `E:\Bubba\training\cache\`; the system drive must not be used). The 4B base is now present at `E:\Bubba\training\base\Qwen3.5-4B` (safetensors, 9.34 GB folder, verified, both shard SHA-256 match; the two shards alone are 9.32 GB); this design does not touch it.

**One biggest risk:** the 12 GB card and 32 GB system RAM limit the 9B sidecar. bf16 LoRA needs 22 to 24 GB (does not fit); QLoRA at 4,096 tokens is likely out of memory, so it must train at 512 to 1,024 tokens; and a normal CPU merge of 9B needs about 38.6 GB RAM for base plus merged copy, which is more than this PC has. The 9B target needs the LoRA-GGUF route (`llama-server --lora`) or a sharded merge script before it is safe to offer. The next risk is the embedder: a new embedding space makes every stored vector in `memory\memory.db` stale until a full re-embed, so a backup and a re-embed step are mandatory.

## 1. Inventory: every part beside or with the main model

Sources: `models\` listing, `config\llama-swap.yaml`, `config\drafter.json`, `config\ornith.json`, `config\memory.json`, `config\website.json`, `config\jspace.json`, `config\graph.json`, `config\paths.json`, `scripts\phase1-download.sh`, `vault\10 Model\Main Brain - Bubba 4B.md`, `vault\10 Model\Drafter Slot.md`, `vault\10 Model\Sidecars\Ornith - Bubba 9B.md`, `vault\30 Memory\Embedding and Reranker.md`, `vault\20 Server and engine\Server and Ports.md`, `vault\10 Model\Get the Models With One Script.md`. Checked 2026-12-24.

### 1a. Model files and model-backed parts

| Part | Type | Current file and size | Where it runs | What it does |
| --- | --- | --- | --- | --- |
| Main Bubba 4B | weights (causal chat) | `Qwen3.5-4B-Q4_K_M.gguf`, 3,032,091,584 B (stock Qwen3.5-4B, 32 layers) | llama-swap IDs `bubba-4b` (Mode A, 32k + MTP), `bubba-4b-256k` (Mode D/E, 256k plain), `bubba-4b-coding` (Mode B, 32k plain) on port 8081 | answers chat, plans, calls tools, image input (with mmproj) |
| MTP head (4B) | weights (draft head) | `mtp-Qwen3.5-4B-Q4_0.gguf`, 436,417,984 B; GGUF header earlier read: 17 tensors, block_count 33, `nextn_predict_layers=1`, 15 MTP tensors | loaded beside `bubba-4b` by flags from `config\drafter.json` (`drafting.mtp_head`), port 8081 | drafts up to 3 tokens ahead for `draft-mtp`; 39.66% acceptance at 4k, 48.39% at 32k (Phase 3) |
| Drafter slot 0.8B | weights (small chat model) | `Qwen3.5-0.8B-Q4_K_M.gguf`, 532,517,120 B | llama-swap IDs `bubba-slot` and `bubba-slot-256k`, port 8082; active `drafter.model` in `config\drafter.json` | router: classifies requests with thinking off, `max_tokens 6`; fixed server rules win over its label |
| Drafter slot 2B | weights (small chat model) | `Qwen3.5-2B-Q4_K_M.gguf`, 1,280,835,840 B | listed in `config\drafter.json`; not the active slot model | other choice for the router role; same flags and port |
| Ornith 9B sidecar (Bubba 9B) | weights (causal coding model) | `Ornith-1.5-9B-Q4_K_M.gguf`, 5,780,090,816 B; Qwen3.5 architecture, 33 blocks including built-in MTP layer (15 `blk.32.*` tensors) | llama-swap IDs `bubba-9b` (Mode B, 32k, MTP on via built-in MTP layer) and `bubba-9b-long` (Mode C, 256k, MTP off), port 8083 | heavy coding and long-code sidecar; swaps in for Mode B/C |
| Embedder (Bubba Embed 0.6B) | weights (embedding model) | `Qwen3-Embedding-0.6B-Q8_0.gguf`, 639,150,592 B | llama-server child started on demand by `scripts\memory_service.py` on port 8085 (`--embedding`, alias `bubba-embed`) | turns text into 1024-number vectors; used by `memory_save`, `memory_search`, `memory_update`; GPU when free, CPU when tight |
| Reranker (Bubba Rerank 0.6B) | weights (cross-encoder) | `qwen3-reranker-0.6b-q8_0.gguf`, 639,153,184 B | llama-server child started on demand by `scripts\memory_service.py` on port 8086 (`--rerank`, alias `bubba-rerank`) | reads query + each candidate fact and scores relevance; reranks `candidate_k` 12 down to `top_k` 5 |
| Vision projector (mmproj) | weights (projector) | `mmproj-Qwen3.5-4B-Q8_0.gguf`, 366,894,560 B | loaded with `--mmproj` when an image question is tested (Phase 2 and Phase 9 pre-flight); the final llama-swap model entries do not pass `--mmproj` now | turns image encoder output into tokens the 4B model can read; 0.367 GB |

### 1b. Pure code and data parts (no model weights)

| Part | Type | Files / data | What it does |
| --- | --- | --- | --- |
| Memory service | Python code + SQLite data + 2 model children | `scripts\memory_service.py`, `config\memory.json`, `memory\memory.db` (8 facts, 8 chunks, 39 searches at last read; six tiers plus internal graph) | stores facts/raw/episodes/chunks/entities/summaries; brute-force cosine search, 1-hop graph expansion, rerank; tools `memory_save`, `memory_search`, `memory_get`, `memory_update`, `memory_delete`, `graph_lookup` |
| J-Space service | Python code + JSON files | `scripts\jspace_service.py`, `config\jspace.json`, `jspace\` (133 JSON workspaces, 89,008 bytes at Phase 9 fix2) | scratch workspace for multi-step tasks; tools `jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list`; 0 MiB VRAM, +0.01–0.03 GB RAM |
| Graph service | Python code + SQLite data | `scripts\graph_service.py`, `config\graph.json`, `graph\graph.db` | user-facing linked notes; lexical seed search + link walk up to 3 hops; Graph RAG context; tools add/update/delete note and link, search, get; 0 MiB VRAM, +0.01–0.03 GB RAM |
| Router rules | Python code + config/test prompts | `scripts\router.py`, `config\router-fixed-prompts.json`, `config\drafter.json` | calls the slot model for a label, then applies fixed rules; precedence memory > J-Space > graph; appends `logs\router-decisions.jsonl` |
| Website service and static site | Python code + 4 static files | `scripts\website_service.py`, `config\website.json`, `config\website-prompts.json`, `website\{index.html,styles.css,app.js,favicon.svg}` | loopback UI on 8089, chat tool loop, model/service panels, Folders, 07 Fine-tuner, 08 Benchmarks; no weights |
| llama-swap config generation | Python code + generated YAML | `scripts\phase3_slot_config.py`, `config\llama-swap.yaml`, `config\ornith.json` | turns configs into validated llama-swap model entries/groups; current fleet is 7 model IDs, 4 groups |
| Benchmarks tab | Python code + catalog | `scripts\benchmark_service.py`, `config\benchmark-tests.json`, `website\data\` (empty) | 8 chat tests (2 checks each) with GPU wait; no real run yet; dry-run sample scores only |

### 1c. Named in router/config but not installed (future targets)

`config\router-fixed-prompts.json` and the router notes name three planned parts with no files or config entries in this repo: `bubba-translator-7b` (rule 8, translation over 8192 tokens goes to the 4B default), an audio sidecar `bubba-4.5b` (rule 7), and an optional Reasoner 7B (rule 6). They are not current parts. Add them later only after the owner chooses an open base model and data; the same target design can accept them.

## 2. What can be trained, how, and what changes when it finishes

### 2a. Trainable model parts

#### Main Bubba 4B (reference: report 48)

- Base weights: `Qwen/Qwen3.5-4B`, two safetensors shards 5,329,398,688 + 3,990,429,408 = **9,319,828,096 B (9.32 GB)**, Apache-2.0; text-only head `Qwen3_5ForCausalLM`. Verified from the Hugging Face API metadata 2026-12-24; also in report 48. Present locally at `E:\Bubba\training\base\Qwen3.5-4B` (safetensors, 9.34 GB folder, verified; not touched in this pass).
- Method on 12 GB: QLoRA (4-bit NF4 base, double quant, bf16 compute; LoRA rank 16, alpha 32, 12 target modules; gradient checkpointing; batch 1 x gradient accumulation 8; AdamW fp32; sequence 2048 first, then 4096). Report 48 measured 6.70 GB and 3.0 s/step at 512 tokens on an RTX 3080 Ti 12 GB; the 3060 estimates are 8 to 10 GB at 4096 and 20 to 30 s/step at 2048 (not measured). Unsloth warns QLoRA loses more quality on Qwen3.5 than other families, while bf16 LoRA needs about 10 GB minimum and did not fit 4k on 12 GB.
- Data: the Fine-tuner's text datasets (`scripts\finetune_service.py` `load_dataset_text`: `.txt`, `.md`, `.jsonl`, `.json`); chat/instruction blocks formatted with the Qwen template; future sources are memory facts/raw episodes, website chat logs, code tasks and owner documents.
- Time: about 1.2 to 1.7 hours for 120 steps at 4k on the 3060 (estimate from 48); export merge/convert/quantize is 10 to 30 minutes CPU.
- What changes when it finishes: new files in `models\` (for example `Bubba-4B-FT-<tag>-Q4_K_M.gguf`, plus MTP and mmproj Q4_0/Q8_0 files); new entry in `scripts\phase3_slot_config.py` and its ID in `config\website.json` `chat_models`; regenerate `config\llama-swap.yaml`. Switch back by choosing the old model ID (`bubba-4b`/`bubba-4b-256k`/`bubba-4b-coding`) in the website Chat model list, or by removing the new entry. The base files are never overwritten.

#### MTP head (4B and Ornith)

- Base weights: **none extra**. The native MTP layer is included in the base model safetensors; the 4B converter extracts it with `--mtp` (`convert_hf_to_gguf.py ... --mtp`, report 48), and the Ornith checkpoint also has an MTP layer (the Ornith GGUF has block_count 33 and 15 `blk.32.*` tensors, per `vault\10 Model\Sidecars\Ornith - Bubba 9B.md`). Only the existing 9.32 GB / 19.31 GB base downloads are needed.
- Method on 12 GB: fine-tune only the MTP head and freeze the rest. The method is the standard next-token recipe with the native MTP auxiliary loss enabled; freeze every module except `*mtp*`. This is documented for Qwen3.5 (dense) by NVIDIA NeMo AutoModel ("Fine-Tune a Model's Native MTP Head for Speculative Decoding") and by vLLM Speculators (`MTPConverter`: extract native MTP weights, fine-tune, stitch back). Our own PyTorch loop from 48 does not implement the MTP auxiliary loss yet, so this needs `scripts\bubba_mtp_trainer.py` or calling the NeMo/Speculators recipe; it is the hardest target to build in-house.
- Data: the same domain text/chat data as the main model (or Ornith sidecar), formatted the same way; no labels beyond the text.
- Time: not measured. Estimate 1 to 2 hours for 100 steps at 2048 tokens on the 3060 (estimate only; needs a smoke test).
- What changes: retrain only affects draft acceptance and speed, not answer quality. Export with `convert_hf_to_gguf.py --mtp` in bf16, then quantize the MTP head to Q4_0 (current file is 0.436 GB) and either replace `mtp-Qwen3.5-4B-Q4_0.gguf` with a new named file or point `config\drafter.json` `drafting.mtp_head` at the new file; for Ornith the MTP layer is inside the 9B GGUF, so the whole Ornith model is reconverted. Switch back by restoring the old path in `drafter.json` (or old Ornith entry) and regenerating `llama-swap.yaml`. Check acceptance and tok/s with the Phase 3/4 method (`llama-server` log `draft acceptance rate`) before keeping it.

#### Drafter slot 0.8B and 2B (router; draft-simple not used)

- Base weights: `Qwen/Qwen3.5-0.8B` 1,746,942,600 B (**1.75 GB**); `Qwen/Qwen3.5-2B` 4,548,221,488 B (**4.55 GB**), both Apache-2.0 (HF API, 2026-12-24). Use the text-only head as in report 48.
- Method on 12 GB: bf16 LoRA fits comfortably: Unsloth lists Qwen3.5 bf16 LoRA VRAM as 0.8B 3 GB and 2B 5 GB; QLoRA is the fallback. LoRA rank 16, lr 2e-4, batch 1 x accum 8, context 2048 to 4096. These models are also the router; train on classification, not chat.
- Data: routing labels from `logs\router-decisions.jsonl` and the 10 fixed prompts in `config\router-fixed-prompts.json`; label set is `chat`, `long_output`, `light_code`, `heavy_coding`, `translation`, `hard_reasoning`, `long_reading`. Build a JSONL with `{"text": "<user request>", "label": "<one of the 7>"}`; add synthetic paraphrases and examples from real website chats so each label has at least 50 to 200 examples. The classification prompt and the fixed rules stay in code (`scripts\router.py`); the slot model only learns the label. General chat/tool-data SFT is optional.
- Time (estimates, not measured): 0.8B 5 to 10 minutes for 200 steps at 2048; 2B 10 to 20 minutes. Export takes a few minutes.
- What changes: new GGUF (for example `Qwen3.5-0.8B-FT-<tag>-Q4_K_M.gguf`), added to the `models` table in `config\drafter.json` with a new key or path; regenerate `llama-swap.yaml`. Switch back by setting `drafter.model` to `bubba-0.8b`/`bubba-2b` (the one setting named in the Drafter Slot note) or the old path. Evaluate with the 10 fixed prompts (must stay 10/10) and slot latency (budget 100 ms; measured mean 72 ms for 0.8B and 96 ms for 2B) before keeping it. Do not expect this target to help `draft-simple`: Phase 3 measured `draft-simple` with both slots at 46.9 to 53.7% lower output tok/s and only 35.6 to 46.3% acceptance; the separate MTP head is the drafting winner.

#### Ornith 9B sidecar (Bubba 9B)

- Base weights: `ornith-ai/Ornith-1.5-9B`, four safetensors shards 4,911,674,496 + 4,954,211,152 + 4,988,356,912 + 4,452,061,304 = **19,306,303,864 B (19.31 GB)**, MIT licence, Qwen3.5 architecture (32 layers, hybrid attention, 256k context, MTP head in the checkpoint); config/README checked 2026-12-24. Upstream also publishes `ornith-ai/Ornith-1.5-9B-GGUF` (our Q4_K_M is 5.78 GB).
- Method on 12 GB: QLoRA only. Unsloth's QLoRA table lists 9B at about 6.5 GB minimum; bf16 LoRA is 22 to 24 GB and does not fit this card. The measured Qwen3.5-9B QLoRA run on a 16 GB RTX 5070 Ti (1,000 samples, sequence 1024, batch 2 x accum 4) peaked at 13.9 GB and took 211 s for 125 steps; on a 12 GB 3060 the safe start is sequence 512 with batch 1, then test 1024; 4096 is likely out of memory. Report 48's warnings apply: QLoRA quality loss is higher on Qwen3.5, and bitsandbytes on Windows 10 is not in the official support table (Windows 11 is listed).
- Data: coding and agent data. The project has the Phase 4 coding task checks and code-task prompts, Benchmarks `code_fix`, and owner datasets; the sidecar's job is heavy coding (Mode B/C), so SFT pairs should be repo edits, tool-call JSON and terminal-style tasks. Existing website text datasets can be used, but code-heavy JSONL is better.
- Time (estimates, not measured): at sequence 512 to 1024, plan 10 to 25 s/step and 30 to 90 minutes for 120 steps; a smoke test must measure VRAM and speed first.
- Export and install: normal CPU merge of 9B bf16 needs roughly 2 x 19.3 GB = 38.6 GB RAM, above this PC's 31.94 GB. Preferred safe route: convert the LoRA adapter to a GGUF adapter (`convert_lora_to_gguf.py --base <base> --outtype f16`) and serve it with `llama-server --lora`; the adapter is about 50 to 100 MB. That needs a new `--lora` option in `scripts\phase3_slot_config.py` and `config\ornith.json` (the generator has none now). Alternative: add a memory-safe sharded merge script (not built; risk). Then quantize to Q4_K_M (5.78 GB current size) and quantize the built-in MTP/vision parts as needed. Add a new Ornith entry or path in `config\ornith.json`, regenerate `llama-swap.yaml`. Switch back by restoring the old path/entry. Evaluate on the coding task, code benchmark checks and Mode B/C budgets (VRAM already tight: Mode C 11,339 MiB whole GPU, 949 MiB free; Mode B MTP on 10,733 MiB).

#### Embedder 0.6B (Bubba Embed 0.6B)

- Base weights: `Qwen/Qwen3-Embedding-0.6B`, `model.safetensors` 1,191,586,416 B (**1.19 GB**; about 1.21 GB with tokenizer files), Apache-2.0, fine-tuned from `Qwen/Qwen3-0.6B-Base`, 28 layers, 1024-number output, MRL support (HF API and Qwen blog, 2026-12-24).
- Method on 12 GB: contrastive training with InfoNCE (Qwen3 Embedding paper and Qwen's SWIFT embedding docs): each query pairs with a positive document and hard negatives; in-batch negatives help. Use bf16 LoRA (rank 16) or full fine-tune with gradient checkpointing; a 0.6B bf16 base is 1.2 GB, so 12 GB is comfortable at short sequences with batch 16 to 32 and `CachedMultipleNegativesRankingLoss`-style gradient caching if using sentence-transformers. Keep the output dimension at **1024**: `memory\memory.db` stores 1024-number JSON vectors in the `chunks` table; changing the dimension breaks all existing rows unless a migration is built.
- Data (from this project): the memory database is the source: `facts`, `chunks`, `raw`/`episodes` and the `searches` table (query + top texts). Build query->positive triples against saved facts, add hard negatives from other live facts and the 112-distractor generator pattern used in Phase 9 (`scripts\phase9_memory.py`); use real recall/chat questions as queries and hold out the 6 recall test queries (q1 to q6) for evaluation. Suggested minimum: 500 to 2,000 triples; more if available. Dataset JSONL format: `{"query": "...", "positive": "...", "negatives": ["...", "..."]}` (the SWIFT docs use `messages`/`positive_messages`/`negative_messages` and `infonce` loss; sentence-transformers uses `(anchor, positive, negative)` triplets). Do not mix test facts into training.
- Time (estimate, not measured): 1,000 to 5,000 triples for 3 epochs at batch 32 to 64 and 128 to 256 tokens is about 5 to 20 minutes on the 3060; evaluation adds 1 to 2 minutes.
- What changes: merge the adapter to bf16 safetensors, convert with the matching llama.cpp `convert_hf_to_gguf.py` (Qwen3-Embedding conversion is supported by llama.cpp, merged in PR #15023 and rerank/embedding support in PR #14029), quantize to Q8_0 (current file 639 MB), place a new file in `models\` (never overwrite the base), point `config\memory.json` `models.embed.path` at it, restart the memory service. **Then re-embed every chunk in `memory\memory.db`** with the new embedder (back up the DB first with SHA-256; run in one transaction; verify row count and dimensions). Switch back by restoring the old path and the old DB backup. Evaluate: recall top-1/top-3 on the held-out queries against the current 18/18 baseline, plus one memory tool chat answer (`cedar-42`).

#### Reranker 0.6B (Bubba Rerank 0.6B)

- Base weights: `Qwen/Qwen3-Reranker-0.6B`, `model.safetensors` 1,191,588,280 B (**1.19 GB**, about 1.21 GB with tokenizer), Apache-2.0, also from `Qwen/Qwen3-0.6B-Base`; 28 layers, 32k sequence, instruction-aware (HF API and Qwen blog, 2026-12-24).
- Method on 12 GB: Qwen's reranker is a generative cross-encoder that scores a query and a document with the tokens `yes` / `no`. Qwen's paper defines the loss as `-log p(l | query, document)` where `l` is `yes` for relevant and `no` for irrelevant; Qwen's SWIFT docs support pointwise loss (binary cross-entropy on `yes`/`no`) and listwise loss (multi-class cross-entropy over candidate documents). Train with LoRA (rank 16) or full fine-tune at 256 to 512 tokens; base is 1.2 GB so 12 GB fits with batch 8 to 16 and gradient accumulation.
- Data: query->relevant document->hard-negative triples from the same memory sources and from retrieval failures: positive = saved fact that answers the query; negatives = other saved facts plus Phase 9 distractors; include hard negatives that the embedder ranked high but the reranker should push down. Hold out the 6 recall queries and the 120-fact set for evaluation. JSONL: `{"query": "...", "positive": ["..."], "negatives": ["...", "..."]}` (SWIFT's `messages`, `positive_messages`, `negative_messages` shape); keep one positive and 3 to 7 negatives per query.
- Time (estimate, not measured): 5 to 20 minutes for 1,000 to 5,000 query-document groups at 256 to 512 tokens; evaluation a few minutes.
- What changes: merge adapter, convert to GGUF with the matching llama.cpp converter (it must write the reranker classifier head: `cls.output.weight`, `pooling_type` rank, `yes`/`no` labels and the rerank template). This is a known trap: community GGUFs missing the classifier head load but return near-zero scores (llama.cpp issues #16407 and #25447; PR #14029 added Qwen3 rerank and embedding support; PR #15824 added Qwen3 reranker conversion). Check the GGUF with `gguf_dump.py` for `cls.output` and test `/v1/rerank` scores on a relevant and an irrelevant document before use. Quantize to Q8_0 (current 639 MB), add a new file, update `config\memory.json` `models.rerank.path`, restart the memory service; no stored vectors need re-embedding. Switch back by restoring the old path and restarting. Evaluate top-1/top-3 recall and the Phase 9 pair timings (GPU 65–163 ms for 8–22 candidates; CPU 3.8–4.9 s).

#### Vision projector (`mmproj`, optional)

- Base weights: no extra download; the vision tower and projector are inside `Qwen/Qwen3.5-4B` (9.32 GB) or `ornith-ai/Ornith-1.5-9B` (19.31 GB), both `Qwen3_5ForConditionalGeneration`. The Q8_0 `mmproj-Qwen3.5-4B-Q8_0.gguf` (0.367 GB) is extracted/converted from the 4B base.
- Method on 12 GB: multimodal SFT with the language model frozen and the projector (and optionally a LoRA on attention) trained on image-instruction-answer pairs; small batch and image resolution to fit 12 GB. The Fine-tuner's current dataset loader is text-only, so this needs an image-aware dataset builder and a vision-capable trainer loop; not planned for v1.
- Data: none in the repo today (all datasets are text); the owner must supply images plus prompts/answers (local only). Phase 2 and Phase 9 test only used a generated red-square image.
- Time: hours for a useful image set; not estimated.
- What changes: new `mmproj-...-Q8_0.gguf` via `convert_hf_to_gguf.py --mmproj`, and the model entry must pass `--mmproj <file>` (the current llama-swap entries do not pass it; only the Phase 2/9 test runs did). Switch back by removing the flag/using the old file. Export risk: a wrong conversion can break image input; always keep the old mmproj.

### 2b. Code-only parts: what "training" means there

These parts have **no weights to fine-tune**. They are improved by data, settings, tool descriptions and tests; the Fine-tuner must not offer a fake "train" button for them.

| Part | Why it is code-only | What "training" actually means | What changes (and how to switch back) |
| --- | --- | --- | --- |
| Memory service | Python HTTP/SQLite service; the only weights are the embedder and reranker (above) | Re-index/re-embed facts, add clean facts, tune `candidate_k` 12, `top_k` 5, `graph_hops` 1, tool descriptions and prompts; validate with recall tests and a temp DB copy | `memory\memory.db` and `config\memory.json`; back up DB and hash before/after; restore DB backup + old config to switch back |
| J-Space | Python HTTP service with JSON workspaces; 0 MiB VRAM, no model files | Improve tool schemas/descriptions, step limits, workspace caps and prompts; test multi-step tasks with fresh workspaces | `scripts\jspace_service.py`, `config\jspace.json`; revert file/config; old workspaces stay |
| Graph service | Python HTTP/SQLite service; lexical search and link walk, no model calls | Add/clean notes and links, tune `max_hops`, `max_paths`, seed count; test two-hop path and Graph RAG answers | `graph\graph.db`, `scripts\graph_service.py`, `config\graph.json`; back up DB and revert |
| Router rules | Python rules; the labeler is the drafter slot weights (trainable above) | Train the 0.8B/2B slot on routing labels, or edit fixed rules in `scripts\router.py` and test prompts; the fixed rule still wins | Drafter weights + config above, or router code; run the 10 fixed prompts and 4 extra checks |
| Website / Benchmarks / llama-swap | Python and static files; no weights | Change UI/service code, prompts, benchmark catalog and tests; use dry runs before GPU runs | source files + configs; revert commit or config; model fleet unchanged |

## 3. Designing the 07 Fine-tuner to cover all targets

The existing 07 tab (`website\index.html`, `website\app.js`, `scripts\finetune_service.py`, `scripts\finetune_worker.py`, `config\finetune.json`) is built around one shape: a `.gguf` base model, a text dataset, a dry or local trainer command, pause/stop/resume and text/adaptor checkpoints. The sidecar design keeps that flow and adds one **target** choice that changes only the base, data format, defaults, trainer script and export/switch-back plan.

### 3a. Targets to offer

| Target ID | Label in tab | Base (safetensors) | Default method | Context range | Data format | Eval after training |
| --- | --- | --- | --- | --- | --- | --- |
| `main_4b` | Main model (Bubba 4B) | `training\base\Qwen3.5-4B` (present, verified; 9.34 GB folder) | QLoRA | 512 to 4096 (UI can keep 4k to 256k for compatibility, trainer cap 4096) | text/chat | Benchmarks tab chat tests |
| `embedder_06b` | Embedder (Bubba Embed 0.6B) | `training\base\Qwen3-Embedding-0.6B` (1.19 GB) | LoRA / full fine-tune, InfoNCE | 128 to 512 | query/positive/negatives JSONL | held-out recall top-1/top-3 on temp DB copy |
| `reranker_06b` | Reranker (Bubba Rerank 0.6B) | `training\base\Qwen3-Reranker-0.6B` (1.19 GB) | LoRA, yes/no loss | 256 to 512 | query/positive/negatives JSONL | recall top-1/top-3 + rerank scores |
| `drafter_08b` | Drafter slot (0.8B, router) | `training\base\Qwen3.5-0.8B` (1.75 GB) | bf16 LoRA | 512 to 2048 | classification JSONL + general text | router 10 fixed prompts + latency |
| `drafter_2b` | Drafter slot (2B, router) | `training\base\Qwen3.5-2B` (4.55 GB) | bf16 LoRA or QLoRA | 512 to 2048 | classification JSONL + general text | router 10 fixed prompts + latency |
| `sidecar_9b` | Ornith 9B sidecar (Bubba 9B) | `training\base\Ornith-1.5-9B` (19.31 GB) | QLoRA only | 512 to 1024 (2048 test) | text/chat (code-heavy) | coding task + code benchmark checks |
| `mtp_4b` | MTP head (4B, speed only) | `training\base\Qwen3.5-4B` (shared, 0 extra) | MTP-head-only fine-tune | 512 to 2048 | text/chat | draft acceptance rate and tok/s |
| `vision_4b` | Vision projector (optional) | `training\base\Qwen3.5-4B` (shared, 0 extra) | projector SFT | image size based | image + prompt + answer JSONL | image question (red square, plus owner images) |

Target labels are plain and say what each one changes. The code-only services are shown in a separate "No weights to train" card with links to their config/data settings, not as trainable targets.

### 3b. Changes in `config\finetune.json`

Keep the existing keys for compatibility, and add target data:

```json
"default_target": "main_4b",
"targets": {
  "main_4b": {
    "title": "Main model (Bubba 4B)",
    "kind": "causal_lm",
    "base_hf": "training/base/Qwen3.5-4B",
    "base_download_bytes": 9319828096,
    "base_url": "https://huggingface.co/Qwen/Qwen3.5-4B",
    "method": "qlora",
    "context_min": 512, "context_max": 4096,
    "dataset_format": "text",
    "trainer": "bubba_trainer",
    "export": {"type": "chat_gguf", "quant": "Q4_K_M", "mtp": true, "mmproj": false}
  },
  "embedder_06b": {
    "title": "Embedder (Bubba Embed 0.6B)",
    "kind": "embedder",
    "base_hf": "training/base/Qwen3-Embedding-0.6B",
    "base_download_bytes": 1191586416,
    "method": "lora",
    "context_min": 128, "context_max": 512,
    "dataset_format": "triples",
    "trainer": "embed_trainer",
    "export": {"type": "embedding_gguf", "quant": "Q8_0", "requires_reembed": true}
  },
  "reranker_06b": { "...": "same pattern, kind reranker, trainer rerank_trainer, export reranking_gguf, requires_reembed false" },
  "drafter_08b": { "...": "kind causal_lm, base Qwen3.5-0.8B, dataset_format classification, trainer bubba_trainer, export chat_gguf with update drafter.json" },
  "drafter_2b": { "...": "same as 0.8B" },
  "sidecar_9b": { "...": "kind causal_lm, base Ornith-1.5-9B, method qlora, context 512 to 1024, dataset_format text, export lora_gguf_or_gguf, update ornith.json" }
},
"target_trainer_commands": {
  "main_4b": ["E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_trainer.py", "--base", "E:/Bubba/training/base/Qwen3.5-4B", "--site-model", "{model}", "--dataset", "{dataset}", "...": "the exact arguments from report 48"],
  "embedder_06b": ["E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_embed_trainer.py", "--base", "E:/Bubba/training/base/Qwen3-Embedding-0.6B", "--dataset", "{dataset}", "--output-dir", "{run_dir}", "...": "same progress/control/checkpoint flags"],
  "reranker_06b": ["E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_rerank_trainer.py", "...": "same contract"],
  "drafter_08b": ["E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_trainer.py", "--base", "E:/Bubba/training/base/Qwen3.5-0.8B", "...": "same contract"],
  "sidecar_9b": ["E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_trainer.py", "--base", "E:/Bubba/training/base/Ornith-1.5-9B", "...": "same contract"]
}
```

Notes: `scripts\bubba_trainer.py` and `scripts\export_finetune_model.py` now exist from the other chat (read, not edited in this pass). `bubba_trainer.py` takes `--base`, `--dataset`, `--method qlora|lora` and the progress/control/checkpoint flags; it does not yet take `--target` or classification data, so the map keeps `local_trainer_command` for `main_4b` and adds target commands after the build pass merges. `base_hf` is a safetensors folder, not the `.gguf` `model` field (the current service still requires `{model}` to be a `.gguf`, so the design keeps `{model}` as the site model label and adds `--base` from the target, exactly as report 48 does for the main model). Add `base_present` detection: `options()` reports for each target whether the base folder has the expected files and bytes; if missing, the tab shows the exact download command and size and does not start a local run. Downloads are allowed on E: or F:, subject to the owner's no-system-drive rule; the tab should ask before downloading.

### 3c. Changes in `scripts\finetune_service.py`

1. Load `targets`, `default_target` and `target_trainer_commands` in `__init__` (keep existing keys and old runs valid: a run without `target` is read as `main_4b`).
2. `list_targets()` / `options()`: return each target's title, kind, method, base path, base bytes, whether the base is present (check expected files/bytes under the project root), dataset format, context bounds/presets, suggested settings and export/switch-back summary. Keep `models` for backward compatibility; for non-GGUF targets the UI hides the GGUF model picker.
3. `resolve_model` / `start_run`: accept `target` (default `main_4b`). For `main_4b` keep the `.gguf` rule; for a target with `base_hf`, resolve the base folder and verify it is present and local (no UNC). Store in `run.json`: `target`, `target_title`, `base_hf`, `base_bytes`, `method`, `dataset_format`, `export_plan`, and the chosen trainer command. `model` stays as a label for display/backward compatibility (for non-GGUF targets use the base folder name or the `.gguf` being improved).
4. `resolve_dataset`: validate by target format. `text` keeps the current loader. `triples` requires JSONL rows with non-empty `query`, `positive` (string or list) and at least 1 `negative`/`negatives`; `classification` requires JSONL rows with `text` and one of the 7 router labels; `image` requires JSONL with a local image path, prompt and answer. Keep the 50 MB cap and size errors.
5. `_validate_settings`: apply per-target bounds: context range from the target; for embedder/reranker hide/ignore LoRA rank if full fine-tune, still accept it; steps/checkpoint every/seed/learning rate/batch/grad accum remain. Default steps: 80 for 0.6B/0.8B, 60 for 2B, 40 for 9B (estimates; the tab says these are starting points).
6. `start_run`: choose the trainer command from `target_trainer_commands[target]` (or `local_trainer_command` for `main_4b` when the map is absent), build `values` with the old placeholders plus `{target}`, `{base}`, `{method}`, `{dataset}`, `{run_dir}`, `{checkpoint_dir}`, `{resume_checkpoint}`. Save `dataset_plan.json` with target-specific counts (examples, pairs, groups). Also save an `export_plan.json` (target, files to create, config keys to change, backup/switch-back notes) so the result is readable even before export.
7. Add an explicit `export` endpoint (`POST /api/finetune/runs/<run_id>/export`, only after `completed`/`paused`/`stopped` with an adapter): it runs `scripts\export_trainer_target.py --run-dir ...` and saves a record; never overwrites a live model. For embedder, require an explicit "Re-embed memory DB now" button after export and DB backup. Keep pause/stop/resume unchanged in API shape; they now work for every target because every trainer uses the same `control.json` and `.pt` contract.
8. `_checkpoint_list`: accept `.pt` and `.safetensors`; target-specific adapter files are still files, so the existing regex `_(\d{5})` rule works with names such as `checkpoint_s01_00020.pt`.

### 3d. Changes in `scripts\finetune_worker.py`

1. Add target placeholders and run with the per-target command; log `target` in `events.jsonl`.
2. Add the pause/stop save hook from report 48: when `control.json` says pause/stop, wait up to `pause_grace_s` (default 30 s) for the trainer to save its checkpoint and exit; only then terminate/kill. On exit 0, keep the trainer's final step from `progress.json` instead of forcing `step = max(step, target)` (otherwise an early stop is recorded as completed).
3. Keep live progress from the trainer's `progress.json`; the worker already reads the log at the end for `step=`/`loss=`. Extend the log scan to optional `eval=` lines for embed/rerank/router metrics, but do not require them.
4. `list_checkpoints` already lists `.pt`/`.safetensors`; ensure checkpoint names from different targets do not collide (one run folder per target).
5. Do not run export automatically. The website calls it on request after the run ends; export logs go to `export-session.log` in the run folder.

### 3e. Changes in the 07 tab (`website\index.html`, `website\app.js`, `website\styles.css`)

- Add a **Target** picker at the top of the form (`#ft-target`), as a native select or cards with plain names: Main model (4B), Embedder (0.6B), Reranker (0.6B), Drafter slot (0.8B), Drafter slot (2B), Ornith 9B sidecar, MTP head (4B, speed only), Vision projector (optional).
- A target info card under it shows: what the target does, base weights and size (for example "Qwen3-Embedding-0.6B, 1.19 GB, present: yes/no"), method for the 12 GB card, dataset format, context range, export files, and the switch-back setting. If the base is missing, show the download size and a "Download base" button that asks for confirmation and runs a download script into `training\base\...` (inside the project folder or another chosen folder).
- Make the existing "Base model" field a label "Base weights": for `main_4b` keep the `.gguf` picker; for other targets show the safetensors folder (read-only path from config). Keep dataset list/upload/paste; change the placeholder and validation message by format (telephone-free examples: "One JSON object per line: query, positive, negatives" for triples; "One JSON object per line: text, label" for classification). Add a "Build dataset from memory DB / router logs" helper button that calls `scripts\trainer_data.py` and saves a JSONL in the datasets folder (with preview and example count).
- Show/hide fields by target: LoRA rank/learning rate for causal/embed/rerank; context presets from the target; for embedder show "1024 output numbers must stay the same" warning; for MTP/vision mark "advanced / not in first build".
- Runs list and run detail: show a target badge and target name; show adapter/eval metrics (for example `top-1 18/18`, `router 10/10`, `draft acceptance 45%`); add **Export** button and result panel with files and config changes; for embedder show the **Re-embed memory DB** step with backup hash before/after. Keep the same Pause, Stop, Resume and checkpoint rules for every target.
- Benchmarks link: after a chat/slot/sidecar run completes, offer "Save as benchmark candidate" or a link to 08 Benchmarks; embed/rerank use their own eval record in the run folder.

### 3f. New trainer scripts beside `scripts\bubba_trainer.py`

Do not edit `scripts\bubba_trainer.py` while the other chat is building it. Add these scripts and call them from the target map:

| Script | Purpose | Contract |
| --- | --- | --- |
| `scripts\trainer_common.py` | Shared helpers: cache env vars (`HF_HOME`, `HF_HUB_CACHE`, `PIP_CACHE_DIR`, `TORCH_HOME`, `TRITON_CACHE_DIR`, `XDG_CACHE_HOME` under `E:\Bubba\training\cache`), local dataset loader (reuse `load_dataset_text` or a copy for JSONL triples/classification), chat formatting, VRAM guard, atomic `progress.json`, `control.json` pause/stop hook, `.pt` checkpoint save/resume, `step=N loss=X` logging. | Imported by every trainer, no CLI of its own. |
| `scripts\bubba_trainer.py` (existing from other chat, not edited here) | Causal LM QLoRA/LoRA SFT for `main_4b`, `drafter_08b`, `drafter_2b`, `sidecar_9b`. Existing flags: `--base --site-model --dataset --context --max-seq --rank --lr --batch --grad-accum --steps --step --checkpoint-every --checkpoint-dir --resume --run-dir --ram-pct --method qlora|lora --keep-checkpoints --seed --loss-chunk --min-free-mb`. | Works for `main_4b` now (`--method` already exists). Needs classification data handling for `drafter_*` (prompt "label only"; train on the label), per-target defaults and `--target` when the passes merge. |
| `scripts\bubba_embed_trainer.py` | Embedder contrastive InfoNCE training on Qwen3-Embedding-0.6B: load safetensors, tokenize query/positive/negatives, encode with last-token pooling + normalization, in-batch + hard negatives, temperature 0.01–0.05 (Qwen SWIFT default 0.01; sentence-transformers scale 20 = temperature 0.05), save adapter and merged safetensors, eval top-1/top-3. | Same CLI/progress/control/checkpoint contract; `--output-dir` adapter folder; does not touch `memory\memory.db` (export/eval use a temp copy). |
| `scripts\bubba_rerank_trainer.py` | Reranker pointwise BCE (yes/no logits) or listwise cross-entropy on Qwen3-Reranker-0.6B; saves adapter/merged; eval NDCG/MRR/top-1 on held-out triples. | Same CLI contract; `--loss pointwise|listwise`, `--output-dir`. |
| `scripts\bubba_mtp_trainer.py` (later) | Native MTP-head-only fine-tune with base frozen; compute MTP auxiliary loss; save only MTP weights in a checkpoint/state dict; export with `--mtp`. Start by following NeMo AutoModel / vLLM Speculators MTPConverter for Qwen3.5, or write the own loop only after the main trainer works. | Same progress/control contract; marked advanced; no guarantee on first release. |
| `scripts\trainer_data.py` | Build datasets: (a) memory triples from `memory\memory.db` facts/chunks and `searches`, hold out test queries; (b) router classification from `logs\router-decisions.jsonl`, fixed prompts and synthetic paraphrases; (c) optional chat/code JSONL from owner files. Writes to the Fine-tuner datasets folder with preview and counts. | CLI with `--kind memory|router`, `--out`, `--max-examples`; read-only on live DB; refuses if test query text is in the training split. |
| `scripts\export_trainer_target.py` | Merge adapter into bf16 base on CPU, convert to GGUF with the matching llama.cpp converter (`--mtp`, `--mmproj` as needed), quantize with `llama-quantize.exe` (Q4_K_M for chat, Q8_0 for embedder/reranker), verify reranker `cls.output` and embedding dimension, copy to `models\` with a new name, write `export_plan.json` with config edits and switch-back. | Never overwrites a live model file; copies the old file if a rename is chosen; prints exact config changes; for 9B prefer `convert_lora_to_gguf.py` adapter (about 50–100 MB) while merge does not fit RAM. `scripts\export_finetune_model.py` already exists from the other chat and does merge, convert with `--no-mtp`, quantize (default Q4_K_M) and copy under a new name for chat targets; reuse or wrap it, and extend it for MTP/mmproj/embed/rerank output. |
| `scripts\eval_trainer_target.py` | Run target-appropriate checks after training on a temp port/temp DB copy: chat tests for main/slots/sidecar (or reuse 08 Benchmarks), router 10 fixed prompts for slots, recall 18 runs top-1/top-3 on 8 and 120 facts for embed/rerank, draft acceptance for MTP, image check for mmproj. Save JSON and compare to base. | One model load at a time, GPU only for real eval, live DB untouched, same answer/pass rules as existing tests. |

All trainers keep the same contract: exit 0 on completed, paused or stopped; exit 1 on error with a plain message; write `progress.json` each step; save a checkpoint every `{checkpoint_every}` steps and on pause/stop; accept `--resume`; check free VRAM before loading; never write `run.json`.

## 4. Download sizes, disk and times

### 4a. Downloads (safetensors bases; metadata checked 2026-12-24; do not download in this job)

| Target | Hugging Face repository | Files / total size | Licence | Extra packages |
| --- | --- | --- | --- | --- |
| Main 4B | `Qwen/Qwen3.5-4B` | 2 shards, 9.32 GB | Apache-2.0 | `peft` 0.22.0 + `bitsandbytes` 0.51.0 (about 45 MB) from report 48 |
| Embedder 0.6B | `Qwen/Qwen3-Embedding-0.6B` | 1 shard, 1.19 GB (+~0.03 GB files) | Apache-2.0 | existing transformers/torch; no sentence-transformers needed if own loop |
| Reranker 0.6B | `Qwen/Qwen3-Reranker-0.6B` | 1 shard, 1.19 GB (+~0.03 GB files) | Apache-2.0 | same venv |
| Drafter 0.8B | `Qwen/Qwen3.5-0.8B` | 1 shard, 1.75 GB | Apache-2.0 | same venv |
| Drafter 2B | `Qwen/Qwen3.5-2B` | 1 shard, 4.55 GB | Apache-2.0 | same venv |
| Ornith 9B | `ornith-ai/Ornith-1.5-9B` | 4 shards, 19.31 GB | MIT | same venv; 9B QLoRA uses bitsandbytes |
| MTP head 4B | included in `Qwen/Qwen3.5-4B` | 0 GB extra | Apache-2.0 | converter scripts + `gguf` package (small) |
| Vision/mmproj | included in 4B / Ornith base | 0 GB extra | Apache-2.0 / MIT | same |
| Converter | llama.cpp tag b13435 scripts copied from the llama.cpp repo into `E:\Bubba\training\llama.cpp` | small (few MB) | MIT | `gguf` Python package |

**Total bases if all are trained once: 37.31 GB.** Separate temporary disk: 4B export about 22 GB (merged 9.3 + bf16 GGUF 9.4 + quant 3.0), Ornith export about 40 GB if merged (use LoRA GGUF route), embedder/reranker merge/GGUF a few GB each. E: has about 1.6 TB free and F: about 182 GB (from report 48); all caches and training folders stay inside the project folder or another chosen folder.

### 4b. Time estimates (all estimates; only report 48's 3080 Ti QLoRA and the 16 GB 9B QLoRA run are measured, and neither is this 3060)

| Target | Work | Estimate on RTX 3060 12 GB |
| --- | --- | --- |
| Main 4B | 120 steps QLoRA at 4k | 1.2 to 1.7 hours (from 48) |
| Embedder 0.6B | 1k–5k triples, 3 epochs, batch 32–64, 128–256 tokens | 5 to 20 minutes |
| Reranker 0.6B | 1k–5k query-doc groups, 256–512 tokens | 5 to 20 minutes |
| Drafter 0.8B | 200 steps at 2048 | 5 to 10 minutes |
| Drafter 2B | 200 steps at 2048 | 10 to 20 minutes |
| Ornith 9B | 120 steps QLoRA at 512–1024 | 30 to 90 minutes; smoke test first |
| MTP head 4B | 100 steps at 2048 | 1 to 2 hours prototype; not measured |
| Export (chat model) | merge + BF16 GGUF + Q4_K_M | 10 to 30 minutes CPU per model (from 48) |
| Export (embed/rerank) | merge + GGUF + Q8_0 | a few minutes CPU each |
| Memory re-embed | 8 live facts now | seconds; grows with DB size; always back up DB first |

### 4c. Recommended build order

1. **Main 4B** — already designed in report 48; finish the peft/bitsandbytes Windows 10 gate and the smoke run first; do not duplicate that work.
2. **Embedder 0.6B** then **Reranker 0.6B** — small downloads (1.19 GB each), fast training, direct effect on memory recall. Prove the target picker, the triples data builder, the embed/rerank trainers, the temp-DB recall eval and the embedder re-embed step on these two before touching bigger models.
3. **Drafter 0.8B** — 1.75 GB, bf16 LoRA fits easily; improves router classification; reuse `bubba_trainer.py` and the classification data builder.
4. **Ornith 9B sidecar** — 19.31 GB download; QLoRA at 512–1024; needs the LoRA-GGUF route or a sharded merge before it is safe; test Mode B/C budgets after export.
5. **Drafter 2B** — only if 0.8B is not good enough for routing; 4.55 GB; not a drafting win over MTP.
6. **MTP head 4B** — no extra download, but new training code and only a speed benefit; do it after the trainer contract is proven and measure acceptance/tok/s.
7. **Vision projector** — optional; needs an image dataset that does not exist yet; also requires adding `--mmproj` to the live model entry (currently only test runs pass it).

## 5. Biggest risks and what to check first

1. **Biggest risk: 12 GB VRAM + 32 GB RAM for the 9B sidecar.** bf16 LoRA does not fit (22–24 GB); QLoRA works only at short context; the normal CPU merge needs about 38.6 GB RAM. Until the LoRA-GGUF route (`llama-server --lora`) or a sharded merge is built and tested, the 9B target can train an adapter but cannot safely produce a deployable GGUF. The tab must say this and not claim a finished model.
2. **Embedder swap corrupts memory recall silently.** A new embedder outputs vectors in a different space (and must keep 1024 dimensions); old rows in `memory\memory.db` remain and search returns wrong facts. Required guard: hash and back up the DB before export, run re-embed in one transaction, verify row count/dimension and run the 18-run recall check; keep the old embedder file and DB backup for switch-back.
3. **Reranker GGUF conversion.** A converter that drops the classifier head or rank pooling gives near-zero scores for every document; check `cls.output.weight`, pooling type, labels and rerank template with `gguf_dump.py` and a known relevant/irrelevant pair before installing (llama.cpp issues #16407, #25447).
4. **Windows 10 + bitsandbytes.** Official support starts at Windows 11; it is the first gate for main 4B and Ornith 9B. Fallback: bf16 LoRA at short context for 0.8B/2B/0.6B, and no 9B QLoRA until tested.
5. **Fleet tests pin the 7-model count and IDs.** Adding new model IDs to `config\website.json` or changing `config\drafter.json`/`config\ornith.json`/`config\memory.json` changes the config, paths, smoke and guard expectations. Keep new output files with new names and prefer switching an existing path or a new ID in one tested pass; run `python -B scripts\phase2_vault_check.py` and the relevant logic/config suites after the build pass.
6. **Do not edit `scripts\bubba_trainer.py` or `scripts\export_finetune_model.py` from this pass.** Both exist now from the other chat. This design expects the report 48 contract and adds sidecar scripts/options beside them; merge the work only after both passes settle.

## Sources

- Local inventory and numbers: `models\` listing; `config\llama-swap.yaml`; `config\drafter.json`; `config\ornith.json`; `config\memory.json`; `config\website.json`; `config\jspace.json`; `config\graph.json`; `scripts\finetune_service.py`; `scripts\finetune_worker.py`; `vault\10 Model\Main Brain - Bubba 4B.md`; `vault\10 Model\Drafter Slot.md`; `vault\10 Model\Sidecars\Ornith - Bubba 9B.md`; `vault\30 Memory\Embedding and Reranker.md`; `vault\30 Memory\Memory Overview.md`; `vault\20 Server and engine\Server and Ports.md`; `vault\60 Website\Fine-tuner and Benchmarks.md`; `vault\60 Website\Trainer Website.md`; `GamePlan\46-website-finetuner-benchmarks.md`; `GamePlan\48-own-trainer-design.md`.
- Model metadata and licenses, read 2026-12-24: https://huggingface.co/api/models/Qwen/Qwen3.5-4B?blobs=true , https://huggingface.co/api/models/Qwen/Qwen3.5-0.8B?blobs=true , https://huggingface.co/api/models/Qwen/Qwen3.5-2B?blobs=true , https://huggingface.co/api/models/Qwen/Qwen3-Embedding-0.6B?blobs=true , https://huggingface.co/api/models/Qwen/Qwen3-Reranker-0.6B?blobs=true , https://huggingface.co/api/models/ornith-ai/Ornith-1.5-9B?blobs=true , https://github.com/ornith-ai/Ornith-1 , https://ornith.ai/ornith_1_5.html , https://huggingface.co/ornith-ai/Ornith-1.5-9B/blob/main/config.json .
- Qwen3 Embedding paper and training: https://arxiv.org/html/2506.05176 , https://qwenlm.github.io/blog/qwen3-embedding , https://github.com/QwenLM/Qwen3-Embedding , https://github.com/QwenLM/Qwen3-Embedding/blob/main/docs/training/SWIFT.md .
- Sentence Transformers training and losses: https://www.sbert.net/docs/cross_encoder/training_overview.html , https://www.sbert.net/examples/cross_encoder/training/rerankers/README.html , https://github.com/huggingface/sentence-transformers/blob/main/skills/train-sentence-transformers/references/hardware_guide.md , https://github.com/huggingface/sentence-transformers/blob/main/sentence_transformers/sentence_transformer/losses/multiple_negatives_ranking.py .
- llama.cpp: speculative decoding docs and MTP: https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md , https://github.com/ggml-org/llama.cpp/blob/master/common/speculative.cpp , https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen35.cpp , https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md ; embedding/rerank conversion: https://github.com/ggml-org/llama.cpp/pull/15023 , https://github.com/ggml-org/llama.cpp/pull/14029 , https://github.com/ggml-org/llama.cpp/commit/e5819d67b7adab835e043853767ac362f4ee86b6 ; reranker GGUF traps: https://github.com/ggml-org/llama.cpp/issues/16407 , https://github.com/ggml-org/llama.cpp/issues/25447 ; conversion and quantization: https://github.com/ggml-org/llama.cpp/blob/master/docs/models.md , https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md .
- MTP head fine-tuning: https://docs.nvidia.com/nemo/automodel/recipes-e2e-examples/mtp-speculative-decoding , https://docs.vllm.ai/projects/speculators/en/latest/user_guide/algorithms/mtp , https://developers.redhat.com/articles/2026/09/08/optimize-vllm-speculative-decoding-fastmtp-heads .
- Qwen3.5 12 GB training and VRAM: https://unsloth.ai/docs/models/qwen3.5/fine-tune , https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements , https://aiml.training/docs/tutorials/lora-fine-tuning-qwen3.5-4b , https://github.com/avrymi-asraf/qwen3.5-2b-finetuning .
- Report 48 sources for GGUF/merge/convert, cache folders and Python 3.12 venv: `GamePlan\48-own-trainer-design.md` and `vault\60 Website\Own Trainer Design.md`.

## Not done and limits

- Nothing was installed, downloaded, loaded, trained, benchmarked or run on the GPU. All 3060 VRAM/time numbers for sidecars are estimates unless marked measured on another card; each target needs a smoke run before its tab defaults are fixed.
- Only local code/config/vault plus web documentation and Hugging Face metadata were read. The other chat's `scripts\bubba_trainer.py` and `scripts\export_finetune_model.py` (now committed) were read at header and argument level only, and were not edited or reviewed line by line. The verified base at `training\base\Qwen3.5-4B` was not touched.
- No image dataset exists for the vision projector; no translation/audio/reasoner base was chosen for the planned router targets.
- Code changes described in section 3 are a design, not implemented in this pass. The only files changed here are this report and its vault note/link edits.
