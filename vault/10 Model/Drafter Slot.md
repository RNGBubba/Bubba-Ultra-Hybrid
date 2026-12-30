# Drafter Slot

Status: **Phase 3 tested** (2026-12-18 vault date; machine log times 2026-12-17 20:05–20:16). Both slot models passed the acceptance test (Bubba 0.8B and Bubba 2B). Final settings: `drafter.model = bubba-0.8b`, `drafting.mode = draft-mtp`. **Phase 9 Part 1 (2026-12-19):** #20833 thinking toggle re-checked on 0.8B and 2B (toggle works; default still thinks) and router latency re-checked on the final config; results in [[Phase 9 - Log]]. **Phase 9 Part 2B (2026-12-20):** router service selection and tool precedence re-checked 20/20 with the real slot model on the final build; memory > J-Space > graph holds.
Part: Model. Folder: `10 Model\`.

The drafter slot is the small model that sits beside Bubba 4B. It does two jobs:

1. **Router:** it reads a request in non-thinking mode and picks the path (the mode) together with fixed server rules. A server rule always wins when the two disagree.
2. **Drafter:** it can guess tokens ahead (speculative decoding) so that Bubba 4B can check several tokens in one pass. In Phase 3 this only helped with the separate MTP head (`draft-mtp`); using the slot model itself as a draft model (`draft-simple`) was much slower (see below).

Phase 4 update (2026-12-18): the router's Mode B and Mode C targets are now real model IDs and `available: true` (`bubba-4b-coding` + `bubba-9b` in group `coding-short`; `bubba-9b-long` in group `ornith-long`). The 32k MTP trade-off (output +25% but whole request +6.7% at 32k) and the plan fixes from Phase 3 are written up as an open decision for mrbubba in [[Open Decision - 32k MTP Trade-off and Plan Fixes]]; the live config still has `drafting.mode = "draft-mtp"`.

Plain words for the terms here are in [[Words List]]. Phase 3 page: [[Phase 3 - Drafter Slot and Router]]. Full log: [[Phase 3 - Log]]. Rows: [[Benchmarks]].

## One setting and the slot model table

The one config file is `<project folder>\config\drafter.json`:

- `drafter.model`: `"bubba-0.8b"` (default) or `"bubba-2b"`. **This is the one setting that switches the slot model.**
- `drafting.mode`: `"off"`, `"draft-simple"` or `"draft-mtp"` (final: `"draft-mtp"`). `drafting.n_max` = 3. `drafting.mtp_head` = `<project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf`.
- `models`: the slot table. Each key holds the Bubba name, GGUF path, port (8082) and launch flags:
  - `bubba-0.8b` → `Bubba 0.8B`, `<project folder>\models\Qwen3.5-0.8B-Q4_K_M.gguf`
  - `bubba-2b` → `Bubba 2B`, `<project folder>\models\Qwen3.5-2B-Q4_K_M.gguf`
  - flags for both: `--ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on`.

`drafting.mode` is an added setting in the same file (the plan named only `drafter.model`). It lets the measured drafting winner be turned on or off with one edit, without hardcoding server flags in other files.

The load script is `<project folder>\scripts\phase3_slot_config.py`. It reads `drafter.json`, builds the whole `<project folder>\config\llama-swap.yaml` (a generated file: do not edit it by hand), and validates it with `llama-swap.exe -validate`. Command:

```
python -B <project folder>\scripts\phase3_slot_config.py
```

The router (`<project folder>\scripts\router.py`) also reads `drafter.json` for the slot model, its port and `drafting.mode`. No other file hardcodes a drafter name or path.

### Changing only `drafter.model` (config diff proof)

Snapshots from the two acceptance runs are in `<project folder>\config\phase3-snapshots\`. The diff (`<project folder>\logs\phase3-config-diff.txt`):

- `drafter-bubba-0.8b.json` vs `drafter-bubba-2b.json`: **one line changed**:
  `"model": "bubba-0.8b"` → `"model": "bubba-2b"`.
- Generated `llama-swap-bubba-0.8b-off.yaml` vs `llama-swap-bubba-2b-off.yaml`: only the lines derived from that setting changed: the header `Selected drafter` line, and the `name` + `--model` of `bubba-slot` and `bubba-slot-256k` (Bubba 0.8B path → Bubba 2B path). No other entry, flag or group changed.
- Final config vs the 0.8B off snapshot: only the five `--spec-*` lines for `draft-mtp` were added to `bubba-4b`.

## Slot entries and groups in llama-swap

The Phase 3 generated config had four model entries and two groups (`use: group`); Phase 4 adds `bubba-4b-coding`, `bubba-9b`, `bubba-9b-long` and groups `coding-short` and `ornith-long` (7 entries, 4 groups in total; see [[Server and Ports]] and [[Ornith - Bubba 9B]]). Phase 3 table:

| Model ID | Port | Model | Context / flags | Group |
| --- | --- | --- | --- | --- |
| `bubba-4b` | 8081 | Bubba 4B | `--ctx-size 32768`, q8_0 KV, `-fa on`, plus draft flags from `drafting.mode` (final: `draft-mtp` head) | `main-4k` (Mode A) |
| `bubba-4b-256k` | 8081 | Bubba 4B | `--ctx-size 262144`, q8_0 KV, `-fa on`, plain | `main-256k` (Mode D/E) |
| `bubba-slot` | 8082 | slot model from `drafter.model` | `drafter.json` flags (4k, q8_0 KV, `-fa on`) | `main-4k` (Mode A) |
| `bubba-slot-256k` | 8082 | same slot model | same flags; alias `bubba-slot-256k` | `main-256k` (Mode D) |

Groups: `main-4k` = `[bubba-4b, bubba-slot]` and `main-256k` = `[bubba-4b-256k, bubba-slot-256k]`; each has `swap: false` (members can be loaded together) and `exclusive: true` (loading a member of one group unloads the other group).

Design notes and deviations from the plan wording:

- **Two slot IDs are needed** because llama-swap lets a model belong to only one group. Both entries are generated from the one slot definition in `drafter.json`, run on port 8082, and never run at the same time (the groups are exclusive).
- **Mode E** (4B alone at 256k) is the same `main-256k` group with only `bubba-4b-256k` requested; the slot is not loaded.
- **`bubba-4b` uses `--ctx-size 32768`, not 4096.** Router rule 1 says Mode A covers reading up to 32k. With `-c 4096` a 32k request would not fit. Mode A VRAM at 32k allocation is measured below.
- **Phase 4 groups** `coding-short` (Mode B: `bubba-4b-coding` + `bubba-9b`) and `ornith-long` (Mode C: `bubba-9b-long`) are in the generated config since Phase 4 (7 models, 4 groups); router decisions for Mode B/C now return their real targets with `available: true`. See [[Ornith - Bubba 9B]] and [[Phase 4 - Ornith Swap]].
- Ports stay as frozen in Phase 1: 8080 front, 8081 4B, 8082 slot, 8083 Ornith (Phase 4), 8084 tools (later).

## Acceptance test (plan §4.6): both drafters PASS

The same test ran twice, changing only `drafter.model`: first `bubba-0.8b`, then `bubba-2b`. It generated and validated the config, loaded Mode A through llama-swap, checked cold load times, ran the 10 fixed router prompts plus 4 extra rule checks, ran the slot thinking toggle (#20833), loaded Mode E and Mode D at 256k, swapped back to Mode A, then ran the draft speed matrix (direct `llama-server`, same method as Phase 2).

Pass rule from plan §4.6: test completes, VRAM stays within 11.0 GB usable, the router rule set works, and the drafting result is recorded. **Both drafters pass.** Evidence: `<project folder>\logs\phase3-acceptance.txt`, `phase3-acceptance.json`, `logs/phase3-summary.txt`.

| Item (through llama-swap unless noted) | Bubba 0.8B slot | Bubba 2B slot |
| --- | --- | --- |
| Config generated + validated | valid, 4 models | valid, 4 models |
| llama-swap start (front health) | 0.54 s | 0.52 s |
| Cold load `bubba-4b` to ready (request send → state ready + health 200) | 4.29 s (request wall 4.35 s); GPU 4436 MiB | 4.32 s (4.36 s); GPU 4436 MiB |
| Cold load `bubba-slot` (same request) | 2.26 s (2.34 s) | 2.27 s (2.32 s) |
| **Mode A loaded** (`bubba-4b` + `bubba-slot`) | **5199 MiB** whole GPU (7089 free); RAM 12.12 GB | **5919 MiB** (6369 free); RAM 12.78 GB |
| Mode A chat through front | HTTP 200, `4`, 0.09 s | HTTP 200, `4`, 0.08 s |
| Router, 10 fixed prompts | **10/10 PASS** | **10/10 PASS** |
| Router, 4 extra rule checks | **4/4 PASS** | **4/4 PASS** |
| Router slot-call time (per prompt) | 63.5–101.3 ms, mean 72.2 ms | 87.0–121.5 ms, mean 96.4 ms |
| Slot thinking toggle (#20833): explicit off / explicit on | off: `42`, 0 reasoning chars, 3 tokens; on: `42`, 609 reasoning chars, 224 tokens | off: `42`, 0 reasoning chars, 3 tokens; on: `42`, 451 reasoning chars, 164 tokens |
| Unload all (`POST /api/models/unload`, reply `{"msg":"ok"}`) | 0.05 s | 0.045 s |
| Cold load `bubba-4b-256k` (Mode E state) | 4.28 s (4.35 s); **GPU 9368 MiB** (2920 free) | 4.30 s (4.37 s); GPU 9368 MiB |
| Cold load `bubba-slot-256k` → **Mode D loaded** (4B 256k + slot router) | 2.29 s (2.34 s); **GPU 10131 MiB** (2157 free); RAM 12.34 GB | 2.34 s (2.34 s); **GPU 10851 MiB** (1437 free); RAM 12.98 GB |
| Mode D chat through front (`bubba-4b-256k`) | HTTP 200, `4`, 0.10 s | HTTP 200, `4`, 0.08 s |
| Mode D router check (slot id `bubba-slot-256k`) | label `long_reading`, mode D, 2 targets | label `long_reading`, mode D, 2 targets |
| **Swap back** Mode D → request `bubba-4b` (stops both 256k servers, starts 4B 32k) | 4.74 s (wall 4.80 s); GPU 4436 MiB | 4.73 s (4.80 s); GPU 4436 MiB |
| Swap back: then request `bubba-slot` | 2.29 s (2.34 s); GPU 5199 MiB | 2.31 s (2.32 s); GPU 5919 MiB |
| Stop llama-swap | 0 llama processes; GPU 472 MiB; RAM 7.6 GB | 0 llama processes; GPU 472 MiB; RAM 7.54 GB |
| **Result** | **PASS** | **PASS** |

Notes:

- VRAM figures are `nvidia-smi memory.used` for the whole GPU and include desktop apps (idle 472–586 MiB in Phase 3). The 11.0 GB usable limit is 11250 MiB free at idle (Phase 1); both Mode D readings (10131 and 10851 MiB) stay under 11250 MiB. The 2B Mode D reading is tight: 1437 MiB left of 12288 MiB.
- Cold load time = from sending the request that triggers the load until llama-swap lists the model `state: ready` and the upstream `/health` answers 200. Request wall time (includes the tiny reply) is in brackets.
- Swap forward (Mode A → Mode D) was measured in two steps: unload all (0.05 s), cold load 4B-256k (4.28–4.30 s), cold load slot-256k (2.29–2.34 s) = **6.61 s (0.8B) / 6.68 s (2B)**. Swap back (Mode D → Mode A) by triggering requests = 4.74 + 2.29 = **7.03 s (0.8B) / 7.03 s (2B)**. Both are below the 30 s swap budget in plan §4.3. The model files may be in the Windows file cache after earlier loads; these are real process-load times, not a cold-boot disk benchmark.
- Plan estimates vs measured: Mode A 5.1 GB (0.8B) / 5.9 GB (2B) estimate → measured 5199 / 5919 MiB whole GPU at 32k allocation; Mode D 9.3 GB / 10.1 GB estimate → measured 10131 / 10851 MiB whole GPU (including desktop apps and 32k allocation for the 4B). Fits, but 2B at 256k is tight.

## Router rules and the 10 fixed prompts

`<project folder>\scripts\router.py` is the router. Data flow:

1. Read `drafter.json` (`drafter.model`, slot model table, port, `drafting.mode`).
2. Ask the loaded slot server on `127.0.0.1:8082` (read its loaded model ID from `/v1/models`) to classify the request. The call always sends `chat_template_kwargs: {"enable_thinking": false}`, `temperature: 0`, `max_tokens: 6`. The system prompt says: "You are a text classifier. You never answer, solve or translate the request ... Output only the label word." Labels: `chat`, `long_output`, `light_code`, `heavy_coding`, `translation`, `hard_reasoning`, `long_reading`.
3. Apply the fixed server rules from plan §4.4. A server rule wins when it disagrees with the slot model (for example, context over 32k always goes to Mode D or C; context over 262144 is over-limit; audio goes to the sidecar; translation over 8192 tokens cannot use the translator tool).
4. Append every decision as one JSON line to `<project folder>\logs\router-decisions.jsonl` (tag, time, slot model, slot reply, label, mode, group, targets, drafting, rule, reason). 64 lines after Phase 3 (dev checks + acceptance runs).

Fixed prompt list: `<project folder>\config\router-fixed-prompts.json` (10 prompts, same list for both slot models).

| Tag | Prompt (short) | Context | 0.8B label | 2B label | Route (rule) | Targets | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- |
| r01 | What is the capital of France? | 40 | chat | chat | A (1) | bubba-4b + bubba-slot | Yes |
| r02 | What colour is the square in this photo? (image flag) | 900 | chat | chat | A (1) | bubba-4b + bubba-slot | Yes |
| r03 | Save this fact to memory: my favourite tea is green tea. (memory tool flag) | 60 | chat | chat | A (3) | bubba-4b + bubba-slot | Yes |
| r04 | Write a 900-word article about autumn gardens for a local magazine. | 40 | long_output | long_output | A (2) | bubba-4b + bubba-slot | Yes |
| r05 | Fix this Python function so it adds two numbers: def add(a, b): return a - b | 120 | light_code | light_code | A (10) | bubba-4b + bubba-slot | Yes |
| r06 | Translate this sentence into Spanish: The library opens at nine in the morning. | 80 | translation | translation | translator (8) | bubba-translator-7b (not installed) | Yes |
| r07 | Refactor a 12-file Python repository: rename the API module, update all imports and tests, then run the terminal tests and fix the failures. | 8000 | heavy_coding | heavy_coding | B (4) | bubba-4b-coding + bubba-9b (Phase 4) | Yes |
| r08 | Do a full multi-file repository refactor with this 40000-token log and code dump ... | 40000 | heavy_coding | heavy_coding | C (5) | bubba-9b-long (Phase 4) | Yes |
| r09 | Read this 60000-token report and answer the question at the end. | 60000 | long_reading | long_reading | D (11) | bubba-4b-256k + bubba-slot-256k | Yes |
| r10 | Tell me a short joke about cats. | 40000 | chat | light_code | D (11): server rule wins over slot pick | bubba-4b-256k + bubba-slot-256k | Yes |

Extra rule checks (same for both drafters, 4/4 PASS each):

| Tag | Request | Context | Route (rule) | Note |
| --- | --- | --- | --- | --- |
| x01 | Audio clip of a meeting, summarise it (audio flag) | 500 | audio-sidecar (7) | target `bubba-4.5b` (optional sidecar, not installed) |
| x02 | Hard math puzzle | 80 | A (6) | default stays 4B; optional Reasoner 7B not installed |
| x03 | Summarise a 300,000-token document | 300000 | over-limit (server max 262144) | busy reply; no roster model holds this |
| x04 | Translate a 12,000-token contract into German | 12000 | A (8) | above the translator's 8192-token limit; server rule sends it to default brain |

Router speed: plan §4.3 budget is 100 ms or less added per request. 0.8B: 63.5–101.3 ms, mean 72.2 ms (mean meets the budget, one run 101.3 ms slightly over). 2B: 87.0–121.5 ms, mean 96.4 ms (mean just under, several runs over). The slot call includes the full prompt (system prompt about 200 tokens) and HTTP overhead.

Targets marked not installed: translator (rule 8), optional audio sidecar (rule 7), optional Reasoner (rule 6). Mode B and Mode C are installed since Phase 4 (`available: true`); the translator and audio sidecar still return `available: false`.

## Draft speed results (3 runs each, all kept)

Method: direct `llama-server.exe` on `127.0.0.1:8081`, one server at a time, same as Phase 2: Bubba 4B Q4_K_M, `q8_0` KV, `-fa on`, long-read prompt (3056 tokens at 4k; 31,687 at 32k), 128 forced output tokens (`ignore_eos`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off. Full rows: [[Benchmarks]]. Flags added: `draft-simple`: `--spec-type draft-simple --spec-draft-model <slot GGUF from drafter.json> --spec-draft-n-max 3 --spec-draft-ngl 99 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`; `draft-mtp`: `--spec-type draft-mtp --spec-draft-model <project folder>\models\mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`.

| Drafter | Ctx | Mode | Runs tok/s | Mean tok/s | Prompt tok/s | Wall s | GPU max MiB | RAM max GB | Acceptance | Draft n / accepted | vs off tok/s | vs off wall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.8B | 4k | off | 75.05, 75.55, 74.96 | **75.19** | 3013.8 | 2.73 | 3822 | 11.18 | — | — | — | — |
| 0.8B | 4k | draft-simple | 39.90, 40.12, 39.85 | **39.96** | 2357.5 | 4.49 | 4436 | 11.91 | 43.31% | 127 / 55 | **-46.9%** | +64.5% |
| 0.8B | 4k | draft-mtp | 95.50, 96.49, 96.10 | **96.03** | 2723.1 | 2.47 | 4292 | 11.73 | 39.66% | 174 / 69 | **+27.7%** | **-9.5%** |
| 0.8B | 32k | off | 58.24, 58.63, 58.10 | **58.32** | 2651.3 | 14.18 | 4440 | 11.19 | — | — | — | — |
| 0.8B | 32k | draft-simple | 28.71, 28.71, 28.71 | **28.71** | 2040.7 | 20.01 | 5228 | 11.95 | 35.61% | 132 / 47 | **-50.8%** | +41.1% |
| 0.8B | 32k | draft-mtp | 73.28, 73.42, 72.82 | **73.18** | 2374.0 | 15.13 | 4966 | 11.77 | 48.39% | 155 / 75 | **+25.5%** | +6.7% |
| 2B | 4k | off | 75.78, 74.85, 74.63 | **75.09** | 3004.5 | 2.73 | 3822 | 11.11 | — | — | — | — |
| 2B | 4k | draft-simple | 36.70, 36.57, 36.50 | **36.59** | 2083.9 | 4.97 | 5152 | 12.56 | 46.34% | 123 / 57 | **-51.3%** | +82.1% |
| 2B | 4k | draft-mtp | 95.83, 97.03, 96.47 | **96.45** | 2716.2 | 2.46 | 4292 | 11.66 | 39.66% | 174 / 69 | **+28.4%** | **-9.9%** |
| 2B | 32k | off | 58.39, 58.18, 58.49 | **58.36** | 2650.8 | 14.18 | 4440 | 11.14 | — | — | — | — |
| 2B | 32k | draft-simple | 26.96, 27.06, 27.06 | **27.03** | 1834.0 | 22.03 | 5944 | 12.59 | 37.98% | 129 / 49 | **-53.7%** | +55.4% |
| 2B | 32k | draft-mtp | 73.14, 73.45, 73.90 | **73.50** | 2369.1 | 15.16 | 4966 | 11.70 | 48.39% | 155 / 75 | **+25.9%** | +6.9% |

What the numbers say:

- **`draft-simple` with the slot model is a big slowdown** at both contexts and for both drafters: output tok/s drops 46.9–53.7%, and whole request time rises 41.1–82.1%. Acceptance is only 35.6–46.3%. It also adds VRAM (the draft copy inside the 4B server: 4436/5228 MiB for 0.8B; 5152/5944 MiB for 2B at 4k/32k). It is not used in the final config.
- **`draft-mtp` with the separate MTP head is the winner.** Output tok/s rises 27.7–28.4% at 4k and 25.5–25.9% at 32k. Whole request time is 9.5–9.9% shorter at 4k, but **6.7–6.9% longer at 32k on the long-read prompt** because prompt reading (prefill) is 10.5–10.6% slower with MTP. The 32k long-read prompt is mostly prefill (about 31.7k prompt tokens for 128 output tokens); a long-output request at 32k benefits more from the faster decode.
- **The MTP numbers are the same for both slot models** (39.66% acceptance at 4k, 48.39% at 32k in both runs) because the MTP head drafts, not the slot model. Changing `drafter.model` changes the router/slot only, not MTP drafting speed.
- **Which drafter won:** for the slot role, **Bubba 0.8B** wins: lower VRAM (Mode A 5199 vs 5919 MiB; Mode D 10131 vs 10851 MiB), faster router replies (mean 72.2 vs 96.4 ms), smaller extra VRAM for `draft-simple`, and it is the plan default. For drafting, the separate MTP head wins over both separate drafters.
- **Final decision:** `drafter.model = bubba-0.8b` and `drafting.mode = draft-mtp`. The plan rule says keep drafting on only if it is faster at 4k and 32k. The slot model itself (`draft-simple`) showed no gain, so the slot stays router only. `draft-mtp` uses the separate MTP head and is faster in output tok/s at both contexts (+27.7–28.4% at 4k, +25.5–25.9% at 32k); whole request time is 9.5–9.9% shorter at 4k but 6.7–6.9% longer at 32k on the long-read prompt (prefill is slower). **This is a judgment call for mrbubba:** keeping `draft-mtp` on follows the output-speed gain at both contexts; if whole-request time at 32k matters more, set `drafting.mode` to `"off"` in `drafter.json` and rerun the generator (one edit, slot stays as router only). The token/s and wall-time trade-off is recorded here and in [[Benchmarks]].
- **Final config check through llama-swap** (`logs/phase3-final-check.txt`): Mode A with MTP + 0.8B slot loaded in 5.26 s (4B; the MTP head adds about 1 s over the 4.29 s plain load) + 2.29 s (slot); **GPU 5792 MiB** (6496 free), RAM 12.59 GB. One 64-token chat request: HTTP 200, 105.76 tok/s predicted, `draft_n=79`, `draft_n_accepted=36` (45.6%), 0.666 s wall.

### Tokenizer match in the server log

`draft-simple` loaded and ran speculation with both slot models, so llama.cpp's tokenizer check passed. From the server logs (`logs/phase3-server-bubba-0.8b-draft-simple-4k.log`, `...-32k.log`, and the 2B ones):

- Main 4B: `vocab type = BPE`, `n_vocab = 248320`, `tokenizer.ggml.pre = qwen35`.
- Draft 0.8B and draft 2B: `loading draft model '...Qwen3.5-0.8B-Q4_K_M.gguf'` (or 2B), same `vocab type = BPE`, `n_vocab = 248320`, `tokenizer.ggml.pre = qwen35`.
- Then: `adding speculative implementation 'draft-simple'` and `speculative decoding context initialized`; no mismatch message; every run had `draft_n` > 0 and accepted tokens > 0.
- One small difference seen: `padding_token_id` is 248044 in the 4B file and 248055 in the 0.8B/2B files. It did not stop speculation on b13435; the draft tokens were produced and accepted. Recorded, not a failure.

### 4B at 128k with the slot model (plan §4.2 note)

Plan §4.2 note: "Both models at 128k: 4B 7.9 GB estimate + 0.8B 3.0 GB = ~10.9 GB estimate, tight. Test in Phase 3." Tested 2026-12-17 20:29 (after the audit; direct `llama-server`, plain 4B at `--ctx-size 131072`, q8_0 KV, `-fa on`, plus the slot at 4096 on port 8082; no speed row):

| Slot model | 4B 128k load (GPU after 4B) | Slot load | Both loaded whole GPU | RAM | 4B chat | Router classify |
| --- | --- | --- | --- | --- | --- | --- |
| Bubba 0.8B | 3.516 s (6554 MiB) | 1.723 s | **7316 MiB** (4972 free) | 12.00 GB | 200 `4`, 0.097 s | label `long_output`, 120.8 ms, 0 reasoning chars |
| Bubba 2B | 3.47 s (6557 MiB) | 2.268 s | **8038 MiB** (4250 free) | 12.71 GB | 200 `4`, 0.094 s | label `long_reading`, 141.9 ms, 0 reasoning chars |

Both fit easily under 11.0 GB usable; the 10.9 GB estimate was high (Phase 2 measured 4B 128k alone at 6560 MiB). Stop after each: 0 processes, GPU 475–477 MiB. Evidence: `logs/phase3-128k-slot.txt` / `.json`, server logs `logs/phase3-server-128k-*.log`. This was the direct server on 8081/8082, not through llama-swap (the generated config has no 128k entry).

## What failed, glitched or was slower than expected

1. **`draft-simple` is much slower than plain** (see table). Not a config error: the draft model loaded on CUDA, tokenizer matched, drafts were accepted (35.6–46.3%), but speed dropped by half. Recorded; not used.
2. **MTP slows prompt reading by about 10.5%** and makes the 32k long-read request 6.7–6.9% longer in wall time, even though output tok/s is 25.5–25.9% higher.
3. **Qwen3.5-2B (and 0.8B) think by default in b13435 when no flag is sent.** The model card says Qwen3.5-2B is non-thinking by default; issue #20833 reported this for builds b8227–b8460 and was closed as not planned. On b13435, a request with no `chat_template_kwargs` gave 451 reasoning chars (2B) / 609 (0.8B); explicit `enable_thinking: false` gave the answer `42` with 0 reasoning chars and 3 tokens. The toggle itself works (pre-flight #20833 PASS); the default is thinking. Workaround in use: the router and every test request always send `enable_thinking: false` for the slot. See [[Llama.cpp Pre-flight]].
4. **2B router classification needed a stricter prompt.** The first dev check with a short classifier prompt made 2B answer the request instead of labelling it (for example it wrote the fixed Python function, or translated the sentence). A stricter system prompt ("You are a text classifier. You never answer, solve or translate the request... Output only the label word", `max_tokens` 6, `Label:` cue at the end) fixed it: both models then labelled all 10 fixed prompts correctly. Recorded in [[Phase 3 - Log]].
5. **Mode D with the 2B slot is tight:** 10851 MiB whole GPU out of 12288 MiB, 1437 MiB free (includes desktop apps). It loaded and answered, but leaves little headroom. The 0.8B Mode D leaves 2157 MiB free.
6. **Tool-call benchmark row needed a fix (our own script):** with `ignore_eos: true` and a tool grammar, llama.cpp returned HTTP 400 `Failed to initialize samplers: EOG tokens cannot be banned when a grammar is set`. Fixed by allowing EOS for the tool-call workload; rerun passed (79.88 tok/s, 26 output tokens, `finish_reason=tool_calls`, 3/3 valid `get_weather` calls). The 3 failed attempts are recorded in `logs/phase3-extra-bench-failures.txt` (raw 400 bodies were not saved before the rerun overwrote the console and per-point server logs).
7. **Plan wording differences:** the MTP head is a separate file (found in Phase 2); Mode A needs a 32k context allocation to satisfy rule 1 (so `bubba-4b` uses `--ctx-size 32768`); two slot model IDs are needed because of llama-swap's one-group-per-model rule; `drafting.mode` was added to `drafter.json`.

## Phase 9 final-build re-check (Parts 1 and 2B, 2026-12-19 and 2026-12-20)

- **Router latency (final config, 14 calls):** suite 10/10 + 4/4 PASS; slot reply latency min 61.6 / median 68.6 / mean 70.8 / **max 83.4 ms**; fixed 10: 62.7 / 70.7 / 72.3 / 83.4 ms; **0 calls over 100 ms** (Phase 4 had one call at 101.3 ms on a busier desktop). Total decide wall time median 69.0 ms, max 91.4 ms.
- **Swaps (ready time, budget 30 s):** A→B 8.934 s, B→A 7.146 s, A→C 5.728 s, C→A 7.023 s; cold loads `bubba-4b` 4.346 s, `bubba-slot` 2.289 s; unload all 0.046 s.
- **Mode A** (`bubba-4b` + `bubba-slot`): 5594 MiB whole GPU, RAM 9.95 GB.
- **Mode D with MTP** (4B 256k + MTP head + 0.8B slot, loaded directly): **fits** — 10998 MiB whole GPU, 1290 MiB card free, 252 MiB under the 11250 mark, RAM 9.97 GB; 3 short chats median 117.15 tok/s (acceptance 52.78%), slot chat OK. Final config stays plain.
- **#20833 (thinking toggle)** on 0.8B and 2B: toggle works; default still thinks (609 / 451 reasoning chars). See [[Llama.cpp Pre-flight]].
- **Service selection and precedence (Part 2B, 2026-12-20):** router + precedence checks **20/20 PASS** with the real slot model loaded in Mode A. Rule 3: `flags.memory_tool` (r03) → 8084, slot label `chat`; `flags.jspace_tool` (p6-jspace) → 8087, label `chat`; `flags.graph_tool` (p7-graph) → 8088, server rule 3 wins over the slot label `long_output`; all three service objects present in every decision. Precedence: memory + graph → 8084 ("memory wins"), J-Space + graph → 8087 ("J-Space wins"), all three → 8084 ("memory wins"), both with no model and with the real slot (labels `hard_reasoning`, `light_code`, `long_output`). The slot model chose the right service or tool for graph, memory and J-Space tasks 3/3 each when all 12 tools were attached.
- Evidence: `logs/phase9-router-swap.txt` / `.json`, `logs/phase9-mode-d-mtp.txt` / `.json`, `logs/phase9-preflight.txt` / `.json`, `logs/phase9-graph-router.json`, `logs/phase9-graph-plan.txt` / `.json`, `logs/phase9-graph-pick.txt` / `.json`. Full story: [[Phase 9 - Log]].

## Still open

- 4B at 128k + slot is measured as a load/VRAM check (above); a 128k speed row with the slot loaded, and drafting at 128k, were not run.
- **Open decision for mrbubba:** keep `drafting.mode = "draft-mtp"` or set it to `"off"` (32k long-read whole request is 6.7–6.9% longer with MTP while output is 25.5–25.9% faster). Full numbers and options: [[Open Decision - 32k MTP Trade-off and Plan Fixes]].
- Phase 4 done (2026-12-18): Ornith entries and the `coding-short` (Mode B) and `ornith-long` (Mode C) groups are in the generated config; router B/C targets are real IDs with `available: true`; swaps and router reach tested in [[Phase 4 - Ornith Swap]].
- Mode D with the MTP head + slot at 256k: not tested in Phase 3. Phase 2 measured 4B + MTP at 256k at 10382 MiB (1906 MiB free) without a slot server; adding the slot would be very tight. Mode D stays plain. **Phase 9 Part 1** tested the paired set directly (final config unchanged); results in [[Phase 9 - Log]].
- Short-chat, code-task and tool-call speed rows are measured at 4k in Phase 3 and were re-measured in Phase 9 Part 1 at 32k, 128k and 256k (4B) and 4k–256k (Ornith), all PASS (see [[Benchmarks]]).
- Final rerun of every row and pre-flight on the final build: **Phase 9 (Parts 1, 2A, 2B and 3 complete, 2026-12-20; Phase 9 complete)**; see [[Phase 9 - Log]] section 12.
- Possible plan fixes for the next draft: separate MTP head file; Mode A 32k context; two slot IDs with llama-swap groups; MTP wall-time cost at 32k; 2B default thinking on b13435.

## Related notes

- [[Main Brain - Bubba 4B]]
- [[Ornith - Bubba 9B]]
- [[Fresh Project - Stack]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Server and Ports]]
- [[Phase 3 - Drafter Slot and Router]]
- [[Phase 3 - Log]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Words List]]
- [[Model Lineup and Front-Door IDs]]
- [[Modes and Context Budgets]]
- [[GGUF, KV Cache and Quantization]]
- [[Index]]
