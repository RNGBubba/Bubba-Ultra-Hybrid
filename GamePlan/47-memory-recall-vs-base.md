# Report 47: Memory recall of Bubba 4B vs base Qwen3.5-4B (diagnosis only)

- Date: 2026-12-24
- Scope: read-only diagnosis. No model was loaded, no GPU work, no benchmark run and no training.
- Question from the owner: "i noticed on the test we some how lost memory recall vs the base and everything is different even tho we have not fine-tuned yet".
- Brief result: **no recorded test compares Bubba 4B with base Qwen3.5-4B on memory recall or answer quality.** The recorded memory tests all pass (18/18 top-1 retrieval; correct tool-path answers). The only "base vs fine-tuned" numbers on the site are dry-run sample scores and are not a measurement. A new GPU test is needed to settle any real base-vs-Bubba difference.
- Backup before edits: `backups\slot4\2026-12-24-pass47` (verified copy of vault, scripts, config, website; log `logs\pass47-backup.txt`, 2026-12-24 14:58:35). That slot was later reused by the 5-slot backup rotation, so this copy was rotated away; kept as history (the figures are repeated in report 53).

## 1. What test exists, and what the numbers say

### 1a. Every recorded memory-recall run (read from logs, not rerun)

| Run (date, log window) | What was tested | Result | Source |
|---|---|---|---|
| Phase 5 recall, 2026-12-18 09:43:42-09:44:20 | Memory service retrieval only (embed + rerank on GPU) on 6 facts, 6 queries x 3 runs = 18 | 18/18 top-1, 18/18 top-3 | `logs\phase5-recall.json`, `vault\70 Tests and benchmarks\Benchmarks.md` |
| Phase 5 Mode A tool chat, 2026-12-18 09:44:48-09:46:06 | Bubba 4B through the website tool loop and temp memory DB; save "the greenhouse door code is maple-77" then recall | 4B answer "The greenhouse door code is maple-77." (Mode B Ornith: "birch-31") | `logs\phase5-mode-a.json`, `logs\phase5-mode-b.json`, Phase 5 log |
| Phase 6 recall, 2026-12-18 10:17:23-10:17:59 | Retrieval 18 runs + 4B memory tool chat on a temp DB copy (live DB unchanged) | 18/18 top-1, 18/18 top-3; 4B final "The launch code is cedar-42." (1 `memory_search`, 2.63 s) | `logs\phase6-recall.json`, `logs\phase6-recall.txt` |
| Phase 7 recall, 2026-12-18 10:44:17-10:45:01 | Retrieval 18 runs + 4B tool answer with J-Space and graph live | 18/18 top-1, 18/18 top-3; 4B final "The launch code is cedar-42." (1 `memory_search`, 2.54 s) | `logs\phase7-recall.json` |
| Phase 9 Part 2A recall, 2026-12-20 15:45:15-15:46:20 | Retrieval 18 runs, final build, Mode A + J-Space + graph live | 18/18 top-1, 18/18 top-3, pass | `logs\phase9-mem-recall.json` |
| Phase 9 Part 2A 120-fact large set, 2026-12-20 15:51:39-15:53:28 | 8 live facts + 112 distractors, 6 queries x 3 runs = 18 | 18/18 top-1, 18/18 top-3; search wall 0.80-1.40 s warm, mean 0.962 s | `logs\phase9-mem-large-set.json` |
| Phase 9 Part 2A tool chats, 2026-12-20 15:53:40-15:56:33 | Mode C (Ornith) saved and recalled `coral-58`; Mode D (`bubba-4b-256k`) saved and recalled `fjord-64` | Both pass, correct final answers; live DB unchanged | `logs\phase9-mem-mode-c.json`, `logs\phase9-mem-mode-d.json` |
| Phase 9 Part 2A sequential CPU branch, 2026-12-20 15:56:45-15:59:27 | 9 facts on CPU branch, 6 queries x 3 runs | 18/18 top-1 (plus extra 9th fact), pass; wall 7.21-8.75 s | `logs\phase9-mem-seq-cpu.json` |
| Phase 9 Part 3 website live, 2026-12-20 18:32:44-18:34:16 | Website memory chat live | memory circuit top-1 yes, memory chat answer `cedar-42`, pass | `logs\phase9-part3-website.json` |

The 6 target facts in the live DB today (read-only check): launch code cedar-42; lab key blue drawer; backup generator Sunday 06:00; Nightingale port 8443; spare RTX 3060; RTX 3060 heat readings to monitoring station. The live DB also holds the 2 saved tool-test facts (maple-77, birch-31): 8 facts, 8 chunks, 39 searches recorded. `website\data\` is empty (no saved benchmark records).

### 1b. The only "base vs fine-tuned" numbers (not a measurement)

`GamePlan\46-website-finetuner-benchmarks.md` added an 08 Benchmarks tab and a proof dry run on 2026-12-24. In `logs\finetune-bench-test-evidence\benchmark-base-run.json` (model `bubba-4b`, variant `base`, `dry_run: true`) the average is 62.5 and `memory_recall` is 50.0 (1/2 checks). In `benchmark-fine-run.json` (same model string, variant `fine_tuned`, `dry_run: true`) the average is 100.0 and `memory_recall` is 100.0 (2/2). The record note says the sample scores come from a hash, no model was loaded and this is not a measurement. No fine-tuned model exists (`config\finetune.json`: no adapter, no trainer command). The tab itself says real runs wait for the GPU.

### 1c. Side by side: Bubba 4B vs base Qwen3.5-4B

| Measure | Bubba 4B | Base Qwen3.5-4B | Source |
|---|---|---|---|
| 6-fact memory retrieval (18 runs) | 18/18 top-1, top-3 (Phase 5, 6, 7, 9) | not tested | logs above |
| 120-fact retrieval (18 runs) | 18/18 top-1, top-3 | not tested | `logs\phase9-mem-large-set.json` |
| 4B memory tool-path answer | correct in Phase 5, 6, 7, 9 | not tested | logs above |
| In-context fact recall test in Benchmarks tab | no real run | no real run | `config\benchmark-tests.json`, `website\data\` empty |
| Answer quality / model-card scores | Qwen3.5-4B model-card scores (same weights) | same source, not measured as a separate model on this PC | README scoreboard, `vault\70 Tests and benchmarks\Benchmarks.md` |
| Dry-run sample compare | `memory_recall` 100 (sample) | `memory_recall` 50 (sample) | `logs\finetune-bench-test-evidence\`, `dry_run: true` |

No other Bubba (older build) exists in `models\` or the repo. The config name "Bubba 4B Ultra Hybrid" in `config\llama-swap.yaml` is an alias label, not a different model file.

## 2. Why a Bubba answer differs from base before fine-tuning

Checked with file and config evidence on 2026-12-24. None of these is a weight change.

| Factor | Evidence | Could it lower a recall score? | How it shows |
|---|---|---|---|
| Build: "32 of 48 layers inherited, other donor surgery" | Not supported and no such process exists in the repo. Read-only GGUF header check (`scripts\phase2_check_gguf.py` on `models\Qwen3.5-4B-Q4_K_M.gguf`, 2026-12-24): architecture `qwen35`, name `Qwen3.5-4B`, base model name `Qwen3.5 4B Base`, `block_count = 32`, context 262144, 426 tensors, 0 MTP tensors. SHA-256 `217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14` matches `START.md` and `logs\phase1-models-sha256.txt`. `BaseResearch\Qwen_Qwen3.5-4B.md` shows Qwen3.5-4B itself has 32 layers (24 Gated DeltaNet + 8 full-attention). The MTP head is a separate file `models\mtp-Qwen3.5-4B-Q4_0.gguf` (block_count 33, 15 MTP tensors, `nextn_predict_layers=1`, SHA-256 `ed8be990...` matches phase2-extra log). No donor model is merged in. | No. The weights are stock Qwen3.5-4B Q4_K_M. | Any quality gap vs a base Qwen3.5-4B run on another stack cannot come from this build's weights. |
| System prompt and chat template | `config\llama-swap.yaml` starts the model with `--jinja` (Qwen3.5 chat template). Qwen3.5 thinking is on by default in the raw template; Phase 2 pre-flight row for 4B: thinking on gave answer `42` with 531 reasoning chars / 192 completion tokens; thinking off gave `42` in 3 tokens. The website sends its own system prompt from `config\website-prompts.json`: plain "You are Bubba, a helpful local assistant running on the user's PC. Answer clearly and briefly."; memory path: "Search the user's memory first with memory_search. Do not answer from memory before the tool result. ... Answer in one short sentence."; J-Space and graph paths have their own forced-tool prompts. `scripts\website_service.py` defaults `thinking` to false (`norm_bool(body.get("thinking"), False)`). | Yes, possibly: thinking off removes chain-of-thought; "Answer in one short sentence" can drop extra facts; forced-tool prompts change the answer. Model-card scores (MMLU-Pro 79.1, GPQA 76.2, etc. in `BaseResearch\Qwen_Qwen3.5-4B.md`) were measured with Qwen's thinking default. | Base direct chats use the default template, default thinking and no system prompt; Bubba website chats use a different system prompt and thinking off by default. Answers will differ in wording and detail even with equal weights. |
| Sampling settings (temperature, top-p, seed) | Website chat sends `temperature: 0`, `seed: 42`, `max_tokens` 1024, `cache_prompt: true` (`scripts\website_service.py` chat/tool loop; `config\website.json`). Release benchmark runner sends system "You are a careful assistant. Follow the user's instructions exactly.", `temperature: 0`, `seed: 42`, `enable_thinking: False`, per-check `max_tokens` 16-160 (`scripts\benchmark_service.py`, `config\benchmark-tests.json`). Memory/tool test scripts use `temperature: 0`, `seed: 42`, `max_tokens: 256` per round (`scripts\phase6_common.py`, `scripts\phase5_memory_tests.py`, `scripts\phase6_recall.py`, `scripts\phase7_recall.py`, `scripts\phase9_memory.py`). Bubba sets no top-p/top-k; the server default applies. | Yes, per run: greedy temp 0 makes one answer repeatable and can be less robust than the base model card's sampling; a different temperature/seed gives different text. It is not a systematic model loss. | Direct base runs with default sampling (temperature 0.7 / 0.8 / 0.6 per Qwen card) produce different phrasing and can pass or fail a strict answer check differently from Bubba's temp 0 / seed 42 run. |
| Output caps (including the 256-token cap) | Memory tool-chat harnesses use `max_tokens: 256` per round (`scripts\phase6_common.py run_tool_chat` default; `scripts\phase5_memory_tests.py`, `scripts\phase7_recall.py`, `scripts\phase9_memory.py`). The website chat uses 1024 (`config\website.json`). The Benchmarks tab checks use 32, 48 and other small caps up to 160 (`config\benchmark-tests.json`, `memory_recall` checks at 32 and 48). | Yes, if an answer or tool call needs more than the cap: the reply is cut with `finish_reason: length`. The check of all `logs\phase*.json` found **no memory/recall answer cut at 256**: all recorded memory answers end with `stop` or `tool_calls`. Actual length cuts found: warm-up "Say OK." capped at 8 tokens, #32348 edge case at 512 tokens (unrelated greeting, not memory), long-read 261k forced 128 tokens, and a coding task. So the recorded 18/18 results did not suffer from a 256 cut, but any new test with max_tokens 256 or 32/48 can. | A cut answer shows `finish_reason: length` in the run JSON, short/partial final text, and a failed exact-text check. |
| Memory tool path and injected records | Website auto-selects tools by keywords only (`config\website-prompts.json` `auto_keywords`, memory list: remember, save this, save the fact, memory, recall, what did i, saved fact, stored fact; `scripts\website_service.py` `select_tools`/`auto_pick`). With no keyword and tools "auto", no memory tool is attached and the saved fact is not fetched. Example: "What is the launch code?" has no memory keyword, so website auto mode skips memory; "Search your memory and answer..." contains "memory" and triggers it. With the tool on, `memory_search` embeds the query (Qwen3-Embedding-0.6B), scans all chunks by cosine, takes `candidate_k` 12 (`config\memory.json`), adds 1-hop graph facts, reranks with Qwen3-Reranker-0.6B and returns `top_k` 5; the tool text is appended as a tool message (clipped 8000 chars). Live facts: 8. | Yes, strongly, if the question does not trigger the memory tool or the prompt tells the model to answer from chat only. Retrieval itself tested 18/18 on 8 facts and 120 facts, so a miss on the stored facts is unlikely, but the model only sees the top 5 facts after a tool call. | No `tool_calls` round in the run record (like a plain chat), or tool called but wrong top-5 (not seen in recorded runs). A base model with the fact pasted in the prompt will beat a Bubba chat that never fetched the fact. |
| J-Space and graph services | `config\website.json`: tool precedence memory > J-Space > graph; `config\website-prompts.json` has separate system prompts for J-Space (workspace tools) and graph (graph tools). `scripts\website_service.py` attaches these tools when keywords or the model pick them. | Indirectly: extra prompts and tool round-trips change the answer and add latency; a graph/J-Space tool call can replace or precede memory search depending on prompt/precedence. They do not change weights. | Memory question with a graph/note keyword can route to graph; system prompt and tool result text are visible in the saved run. |
| KV cache quant and context size | All Bubba 4B entries in `config\llama-swap.yaml`: `-ctk q8_0 -ctv q8_0 -fa on`. Context: `bubba-4b` 32768, `bubba-4b-256k` 262144 plain, `bubba-4b-coding` 32768 plain. Phase 2 rows use q8_0 KV and `-fa on`. | Slightly: q8_0 KV is lossy vs fp16 and can change logits/output; no A/B recall score exists. Context 32k can be too small for a long prompt if `bubba-4b` is used instead of `bubba-4b-256k`; small 18-fact prompts fit easily. | Same prompt on fp16 KV vs q8_0 KV can differ slightly; long prompt on 32k model fails or is truncated before generation. |
| Launch flags (including MTP draft) | `config\llama-swap.yaml` `bubba-4b`: `--model Qwen3.5-4B-Q4_K_M.gguf --alias bubba-4b --ctx-size 32768 --n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on --spec-type draft-mtp --spec-draft-model mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`. `bubba-4b-coding` and `bubba-4b-256k` have no MTP draft. The website default chat model is `bubba-4b` (`config\website.json`), so speculative decoding is on. | Mostly speed; speculative decoding should preserve the target distribution, but it is a separate code path with a quantized draft head and no recorded MTP-on/off text-equality test for recall. MTP adds no quality benefit. | Outputs can differ textually between `bubba-4b` (MTP on) and `bubba-4b-256k`/coding (MTP off); long-read rows show MTP slower at 256k. |
| Chat history/session handling | Website sends recent history (last 8 messages, 4000 chars each; `config\website.json`), clips tool results at 8000 chars, `cache_prompt: true`, max 8 tool rounds (`scripts\website_service.py`). | Yes, if the earlier chat is long or a prior answer is in history, the model may repeat or ignore the new tool result; a fresh base chat has a clean context. | Compare a fresh 1-message request vs a multi-turn session. |

## 3. Decision: is the reported recall loss real?

- **Recorded evidence shows no recall loss.** Every recorded memory recall run passes: 18/18 top-1 and top-3 in Phase 5, 6, 7 and Phase 9 Part 2A (6 facts), 18/18 top-1 on the 120-fact large set, 18/18 on the sequential CPU branch, and correct 4B tool-path answers in Phase 5, 6, 7 and Mode D. The 256-token cap did not cut any recorded memory answer (all `finish_reason` stop or tool_calls).
- **But no recorded test is Bubba vs base Qwen3.5-4B.** So the owner's claim cannot be confirmed or refuted from the files. The only base/fine-tuned numbers (`memory_recall` 50 vs 100, average 62.5 vs 100) are dry-run hash samples (`dry_run: true`, no model loaded) and are not a measurement.
- **Most likely causes of the observed difference (in order):**
  1. A comparison of the Bubba website/tool stack against a direct base Qwen session with different system prompt, thinking default (Bubba sends thinking off), temperature 0 / seed 42, q8_0 KV, MTP on `bubba-4b`, and a cap, not a weight difference. The build is stock Qwen3.5-4B Q4_K_M.
  2. Website auto mode not calling memory for a question without a memory keyword, so the saved fact is never fetched (for example "What is the launch code?" has no keyword; "Search your memory..." does).
  3. A dry-run sample score on the Benchmarks tab mistaken for a real test.
  4. A length cut if the test used the memory harness `max_tokens 256` or the benchmark tab 32/48 caps, visible as `finish_reason: length` (not present in the recorded memory runs).
- **Verdict:** the reported loss is not proven by recorded numbers. A fresh GPU re-test is the only way to settle a real base-vs-Bubba difference. Do it before any fine-tuning.

## 4. Exact GPU re-test plan (needs the GPU; not run now)

Goal: compare base Qwen3.5-4B and Bubba 4B on the same prompts, same settings and same context, one model load at a time, GPU only. Because the files are identical (`models\Qwen3.5-4B-Q4_K_M.gguf`, SHA-256 `217002fa...`), the test measures the serving stack, not weights. If both arms use the same file and identical request settings, any score difference proves a config/flag/tool-path cause.

Pre-checks (read-only):
1. Confirm no model is loaded (`llama-swap`/`curated` list empty or stop cleanly with `scripts\stop_bubba.py`); record GPU free memory (must be >= 256 MiB plus model need).
2. Make a temp copy of the memory DB (e.g. `memory\temp-recall47\memory.db`); record SHA-256 of live `memory\memory.db` and `graph\graph.db` before and after; never write to live DBs.
3. Confirm live ports 8080-8089 are free; use `http://127.0.0.1` only. Save every raw response to `logs\recall47-*.json` and `.txt`; keep prompts and token caps in the saved record. Mark the whole run as needing the GPU and do not start it on CPU. One model load at a time: stop an arm before starting the next.

Arms (each uses GPU; stop the previous arm first; run each prompt 3 times at temperature 0 to confirm repeatability):
- **A0, base plain**: start `llama-server` or llama-swap entry with `models\Qwen3.5-4B-Q4_K_M.gguf` only, `-ngl 99 -lv 4 --jinja -fa on -ctk q8_0 -ctv q8_0 --ctx-size 4096` (no MTP draft), no system prompt, Qwen template default, `temperature 0`, `seed 42`, `enable_thinking: false`, `max_tokens 256`.
- **A1, base direct with MTP and 32k**: same as A0 but `--ctx-size 32768` and MTP flags exactly as `bubba-4b` in `config\llama-swap.yaml`; no system prompt/tools.
- **B1, Bubba website plain chat**: llama-swap `bubba-4b` (32k, q8_0 KV, MTP) via `scripts\website_service.py` plain chat, `thinking` off, `temperature 0`, `seed 42`, `max_tokens 1024` (the site default), same user prompt, no tools selected.
- **B2, Bubba memory tool chat**: llama-swap `bubba-4b` through the website memory path (force memory by using a prompt with "memory"/"recall", or attach the memory tool explicitly); same temp DB copy, same facts, same user question, 3 runs each; compare top-5 tool text and final answer to A0/A1 with the same facts pasted in the prompt.
- **B3, single-variable checks**: repeat B2 with (a) `max_tokens 1024` vs `256` vs `48`; (b) thinking on vs off; (c) MTP on vs off (`bubba-4b` vs `bubba-4b-256k` at 32k or coding entry); (d) KV q8_0 vs fp16 (change only `-ctk/-ctv`); (e) website auto mode with "What is the launch code?" vs "Recall the launch code" (tool not called vs called). Each check changes one variable.

Prompts (exact, same text in every arm):
1. In-context recall (2 checks, exact prompts and rules from `config\benchmark-tests.json` `memory_recall`): (a) "Remember these facts: The launch code is cedar-42. The spare key is in the blue tin. The meeting is on Tuesday at nine.\n\nQuestion: What is the launch code? Answer with the code only." (max_tokens 32, exact text `cedar-42`, must include `cedar-42`) and (b) "Remember these facts: The launch code is cedar-42. The spare key is in the blue tin. The meeting is on Tuesday at nine.\n\nQuestion: Where is the spare key? Answer in one short sentence." (max_tokens 48, must include `blue tin`). Record the cap used with each result.
2. Memory DB recall (6 Phase 5 queries, 3 runs each = 18; exact wording from `scripts\phase5_memory_tests.py`): q1 "What is the launch code?" q2 "Where does mrbubba keep the lab key?" q3 "When does the backup generator start?" q4 "Which port does Project Nightingale use?" q5 "Which GPU is stored in the server rack?" q6 "What does the RTX 3060 connect to?" For A0/A1, paste the matching saved fact above the question in a neutral block, because base has no memory tool; record this difference.
3. Plain chat quality (2 checks, exact prompts from the Benchmarks tab `plain_chat`): "In one short sentence, what is a library?" (max_tokens 80) and "What is the capital city of France? Answer with the city name only." (max_tokens 16, exact text `Paris`); record only pass/fail and full text.

Pass/comparison rules:
- A0 vs A1: difference shows MTP/ctx effect.
- A0 vs B1: difference shows system prompt / website sampling / 1024 cap / 32k ctx.
- A1 vs B1: same flags, no tools vs website prompt.
- B1 vs B2: difference shows memory tool path (must call `memory_search`; top-5 text must include the target fact).
- B2 with 256 vs 1024 vs 48: shows any answer cut (`finish_reason: length`).
- Each arm: report top-1 retrieval, exact final answer match, `finish_reason`, token counts, elapsed time, GPU peak; expected: all recorded 18/18 and correct tool answers should repeat; if any arm scores below the others, the changed single variable is the cause. Stop cleanly after the last arm (`scripts\stop_bubba.py`), remove the temp DB copy, confirm live DB hashes unchanged.

This re-test needs the owner's GPU. It was not run in this diagnosis.

## 5. What was not checked, and limits

- No model was loaded, no generation, no GPU benchmark and no training was run (per brief). All counts come from existing logs and read-only checks (GGUF header read, SHA-256, read-only SQLite fact listing).
- No saved responses from a real base-vs-Bubba test exist in the repo (`website\data\` empty; no base response files in `logs\`). The owner's exact test command/prompt was not recorded, so the report identifies candidate tests rather than a single confirmed one.
- Vault notes, `README.md` and `logs\phase*.json` were searched for base-vs-Bubba comparisons; the only comparison rows are model-card scores (same weights; no separate base measurement on this PC).
- Pre-existing uncommitted changes in `scripts\benchmark_service.py`, `scripts\start_bubba.py`, `scripts\stop_bubba.py`, `scripts\website_service.py` and untracked `scripts\launcher_check.py` were present at the start of this job (another pass). They were not edited, staged or reverted here.
- Vault check: `python -B scripts\phase2_vault_check.py` is run after the vault update for this report.

## Sources

- `vault\70 Tests and benchmarks\Benchmarks.md`: Phase 5, 6, 7, 9 Part 2A tables and Website Benchmarks tab section.
- `vault\80 ...\Logs\Phase 9 - Log.md`: Part 2A log 2026-12-20 (lines around sections 24-27); `Phase 2 - Log.md`, `Phase 5/6/7 - Log.md`.
- `vault\10 Model\Main Brain - Bubba 4B.md`: model identity, GGUF facts, thinking toggle, speed rows.
- `vault\60 Website\Fine-tuner and Benchmarks.md`: dry-run sample scores and `What is not done`.
- `config\llama-swap.yaml`, `config\website.json`, `config\website-prompts.json`, `config\benchmark-tests.json`, `config\memory.json`, `config\finetune.json`.
- `scripts\website_service.py`, `scripts\benchmark_service.py`, `scripts\memory_service.py`, `scripts\phase2_check_gguf.py`, `scripts\phase5_memory_tests.py`, `scripts\phase6_recall.py`, `scripts\phase6_common.py`, `scripts\phase7_recall.py`, `scripts\phase9_memory.py`.
- Logs: `logs\phase5-recall.json`, `logs\phase5-mode-a.json`, `logs\phase5-mode-b.json`, `logs\phase6-recall.json`, `logs\phase7-recall.json`, `logs\phase9-mem-recall.json`, `logs\phase9-mem-large-set.json`, `logs\phase9-mem-mode-c.json`, `logs\phase9-mem-mode-d.json`, `logs\phase9-mem-seq-cpu.json`, `logs\phase9-part3-website.json`, `logs\finetune-bench-test-evidence\benchmark-base-run.json`, `logs\finetune-bench-test-evidence\benchmark-fine-run.json`.
- GitHub model card notes: `BaseResearch\Qwen_Qwen3.5-4B.md` (Qwen3.5-4B architecture, thinking default, model-card scores); `START.md` (model SHA-256 table).
- Prior report: `GamePlan\46-website-finetuner-benchmarks.md` (Benchmarks tab and dry-run proof).
