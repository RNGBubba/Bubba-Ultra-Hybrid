---
aliases:
  - phase-3-drafter
  - phase-3
---

# Phase 3 - Drafter Slot and Router

Status: **done (2026-12-18)**. Machine log times 2026-12-17 20:01–20:16. Next: Phase 4, Ornith swap; see [[Ornith - Bubba 9B]].
Part: Work on the project. Folder: `80 Work on the project\Phases\`.
Full record: [[Phase 3 - Log]]. Slot details: [[Drafter Slot]]. Rows: [[Benchmarks]]. Router rule: [[Drafter Slot]]. Pre-flight: [[Llama.cpp Pre-flight]].

## 1. What this phase does (plain words)

Phase 2 tested Bubba 4B alone. Phase 3 adds the **drafter slot**: one small model beside Bubba 4B that reads each request and picks the path (the **router**) and can also guess tokens ahead to speed up the main model (the **drafter**). The slot model is chosen by one setting, `drafter.model`, in one file, `config/drafter.json`, so it is easy to swap Bubba 0.8B for Bubba 2B.

The test changes only that one setting and runs the same checks with both models: the generated server config, the groups that let 4B and the slot load together, cold load times, the router on 10 fixed prompts, the thinking toggle, Mode D at 256k, and the three drafting choices (`off`, `draft-simple` with the slot model as drafter, `draft-mtp` with the separate MTP head) at 4k and 32k.

## 2. What the plan asked for, and the result

| # | Plan requirement (Phase 3) | Done? | Result and evidence |
| --- | --- | --- | --- |
| 1 | One config file with `drafter.model`; load script reads it and generates the llama-swap slot entry | Yes | `config/drafter.json` holds `drafter.model` plus the model table (name, path, port 8082, flags). `scripts/phase3_slot_config.py` generates `config/llama-swap.yaml` and validates it (`config is valid: 4 model(s), 0 peer(s)`). |
| 2 | llama-swap groups | Yes | Groups `main-4k` = `[bubba-4b, bubba-slot]` (Mode A) and `main-256k` = `[bubba-4b-256k, bubba-slot-256k]` (Mode D/E), each `swap: false`, `exclusive: true`. Loading one group unloads the other; unload all takes 0.045–0.05 s. `coding-short`/`ornith-long` wait for Ornith in Phase 4. |
| 3 | Slot model loads beside 4B | Yes | Mode A loaded through llama-swap: `bubba-4b` + `bubba-slot` in `/running`; GPU 5199 MiB (0.8B) / 5919 MiB (2B); chat through the front answered `4`. |
| 4 | `draft-simple` works | Yes, but slower | It loads and runs with both slot models (tokenizer matched: `vocab type BPE`, `n_vocab 248320`, `pre qwen35` in main and draft logs; `adding speculative implementation 'draft-simple'`; `draft_n` > 0, accepted > 0). Speed is about half of plain: 39.96 vs 75.19 tok/s at 4k (0.8B), 36.59 vs 75.09 (2B); 28.71 vs 58.32 at 32k (0.8B), 27.03 vs 58.36 (2B). Not used. |
| 5 | `draft-mtp` tested (separate MTP head) | Yes | `mtp-Qwen3.5-4B-Q4_0.gguf` with `--spec-type draft-mtp`. Output tok/s +27.7% at 4k and +25.5% at 32k (0.8B); +28.4% / +25.9% (2B). Whole request: 9.5–9.9% shorter at 4k, 6.7–6.9% longer at 32k long-read (prompt reading 10.5–10.6% slower). Acceptance 39.66% (4k), 48.39% (32k). |
| 6 | Router rule set works; 10 fixed prompts routed as expected | Yes | `scripts/router.py` = slot model (non-thinking) + server rules; server rule wins on disagreement. 10/10 fixed prompts + 4/4 extra checks PASS with both slot models. Decisions logged to `logs/router-decisions.jsonl` (64 lines). Router time: 0.8B mean 72.2 ms (63.5–101.3), 2B mean 96.4 ms (87.0–121.5) per request; plan budget 100 ms. |
| 7 | Speed with draft off, `draft-simple`, `draft-mtp` at 4k and 32k, 3 runs each, all kept | Yes | 12 points × 3 runs = 36 runs, all HTTP 200. Full table in [[Benchmarks]] and [[Drafter Slot]]; raw data `logs/phase3-acceptance.json`, `logs/phase3-acceptance.txt`, responses `logs/bench-responses/phase3-*.json`, server logs `logs/phase3-server-*.log`. |
| 8 | Slot acceptance test with 0.8B and 2B; only `drafter.model` changed; config diff; both pass or the failing one recorded | Yes | Both **PASS**. `drafter.json` diff is one line (`"model": "bubba-0.8b"` → `"bubba-2b"`); generated config diff changes only the slot name/model path lines for the slot entries. Diff: `logs/phase3-config-diff.txt`. VRAM: Mode A 5199 / 5919 MiB; Mode D 10131 / 10851 MiB (all under 11250 MiB usable). |
| 9 | Swap load time from disk measured; cold load for 0.8B, 2B, 4B | Yes | Through llama-swap: `bubba-4b` 4.29–4.32 s, `bubba-slot` 2.26–2.27 s, `bubba-4b-256k` 4.28–4.30 s, `bubba-slot-256k` 2.29–2.34 s (request send → state ready + health 200). Swap back Mode D → Mode A: 4.74 s + 2.29–2.31 s. Forward (unload + two loads): 6.61–6.68 s. Under the 30 s budget. |
| 10 | Mode D at 256k with the slot model as router; watch VRAM | Yes | Mode D loaded: 4B 256k alone 9368 MiB (2920 free); with 0.8B slot **10131 MiB** (2157 free); with 2B slot **10851 MiB** (1437 free, tight). Chat answered `4`; router check with `bubba-slot-256k` worked (mode D). Mode D stays plain (no MTP). |
| 11 | Pre-flight #20833 on the 2B slot model | Yes | Toggle works: explicit `enable_thinking:false` → `42`, 0 reasoning chars, 3 tokens; explicit `true` → `42`, 451 reasoning chars, 164 tokens. **Default (no flag) still thinks** (same as true; issue closed as not planned, card says 2B is non-thinking by default). Every router/slot call sends `enable_thinking:false`. PASS with workaround. 0.8B shows the same pattern (609 reasoning chars by default). |
| 12 | Add missing short-chat, code-task and tool-call benchmark rows for 4B if time | Yes (4k only) | 4B 4k rows (3 runs each, long-read method): short chat 78.83 tok/s; code task 78.30; tool call 79.88 (26 tokens, `finish_reason=tool_calls`, 3/3 valid `get_weather` calls). All above 50 tok/s. 32k–256k for these prompt types are still missing. |
| 13 | Clean stop: unload, no llama process left | Yes | At 20:16:21: 0 `llama-swap` and 0 `llama-server` processes, no listener on 8080–8085, GPU 586 MiB idle, project drive 279.9 GB used / 1720.5 GB free. Log: `logs/phase3-clean-stop.txt`. Re-checked after the 128k test (20:30). |
| 14 | Plan §4.2 note: test both slot models with 4B at 128k (estimate 10.9 GB, tight) | Yes (added after audit) | Direct `llama-server`, plain 4B 128k on 8081 + slot 4k on 8082: 0.8B — 4B load 3.516 s + slot 1.723 s → **7316 MiB** whole GPU (4972 free), RAM 12.00 GB; 2B — 3.47 s + 2.268 s → **8038 MiB** (4250 free), RAM 12.71 GB. Chat `4` and router classify worked for both; 0 processes after stop. No speed row; not through llama-swap. Logs: `logs/phase3-128k-slot.txt` / `.json`. |

## 3. Numbers at a glance

**Drafting (mean of 3 runs, long-read prompt, 4B Q4_K_M, q8_0 KV, direct `llama-server`, all runs kept):**

| Context | Mode | 0.8B slot tok/s | 2B slot tok/s | Prompt tok/s (0.8B / 2B) | Wall s (0.8B / 2B) | 0.8B GPU max MiB | 2B GPU max MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4k | off | 75.19 | 75.09 | 3013.8 / 3004.5 | 2.73 / 2.73 | 3822 | 3822 |
| 4k | draft-simple | 39.96 (-46.9%) | 36.59 (-51.3%) | 2357.5 / 2083.9 | 4.49 / 4.97 | 4436 | 5152 |
| 4k | draft-mtp | 96.03 (+27.7%) | 96.45 (+28.4%) | 2723.1 / 2716.2 | 2.47 / 2.46 | 4292 | 4292 |
| 32k | off | 58.32 | 58.36 | 2651.3 / 2650.8 | 14.18 / 14.18 | 4440 | 4440 |
| 32k | draft-simple | 28.71 (-50.8%) | 27.03 (-53.7%) | 2040.7 / 1834.0 | 20.01 / 22.03 | 5228 | 5944 |
| 32k | draft-mtp | 73.18 (+25.5%) | 73.50 (+25.9%) | 2374.0 / 2369.1 | 15.13 / 15.16 | 4966 | 4966 |

**Winner:** MTP head for drafting (`drafting.mode = "draft-mtp"`); Bubba 0.8B for the slot (default stays). Final Mode A with MTP + 0.8B slot through llama-swap: 5792 MiB whole GPU, 64-token chat at 105.76 tok/s (`draft_n=79`, accepted 36).

**Mode A / Mode D / loads through llama-swap:**

| Item | 0.8B slot | 2B slot |
| --- | --- | --- |
| Mode A loaded (4B 32k + slot) | 5199 MiB, RAM 12.12 GB | 5919 MiB, RAM 12.78 GB |
| Mode E (4B 256k alone) | 9368 MiB (2920 free) | 9368 MiB |
| Mode D loaded (4B 256k + slot router) | 10131 MiB (2157 free), RAM 12.34 GB | 10851 MiB (1437 free), RAM 12.98 GB |
| Cold load 4B / slot / 4B-256k / slot-256k | 4.29 / 2.26 / 4.28 / 2.29 s | 4.32 / 2.27 / 4.30 / 2.34 s |
| Swap back to Mode A (4B, then slot) | 4.74 s + 2.29 s | 4.73 s + 2.31 s |

**Extra 4B 4k prompt-type rows (long-read method, 3 runs each):** short chat 78.83 tok/s (prompt 477.0, wall 1.72 s, GPU 4028 MiB), code task 78.30 (prompt 590.6, wall 1.74 s, GPU 3892), tool call 79.88 (prompt 1843.1, wall 0.51 s, GPU 3895; 26 completion tokens, 3/3 valid calls; EOS allowed because a grammar rejects `ignore_eos`). All PASS the 50 tok/s floor. The 3 failed first tool-call attempts are recorded in `logs/phase3-extra-bench-failures.txt`.

**4B at 128k + slot (plan §4.2 note, added after audit, direct server, no speed row):** 0.8B slot — 7316 MiB whole GPU (RAM 12.00 GB), 4B 128k load 3.516 s, slot 1.723 s, router 120.8 ms; 2B slot — 8038 MiB (RAM 12.71 GB), 4B 3.47 s, slot 2.268 s, router 141.9 ms. Chat `4` both. The 10.9 GB estimate was high; both fit easily.

## 4. What went differently from the plan

- **Draft-simple does not pay off on this PC.** Both slot models as separate drafters cut speed by about half (-46.9% to -53.7%). MTP is the only drafting mode that helps. Recorded; final config uses MTP.
- **MTP has a prefill cost.** At 32k the long-read whole request takes 6.7–6.9% longer with MTP (15.13–15.16 s vs 14.18 s) because prompt reading is 10.5–10.6% slower, even though output tok/s is +25.5–25.9%. At 4k the whole request is 9.5–9.9% faster. The slot model as drafter (`draft-simple`) showed no gain, so the slot itself stays router only (plan rule). `draft-mtp` (separate MTP head) is left on in the final config because output speed is higher at both contexts. **This is a judgment call for mrbubba:** if whole-request time at 32k matters more, change `drafting.mode` to `"off"` in `drafter.json` and rerun the generator.
- **`drafting.mode` was added to `drafter.json`** (the plan named only `drafter.model`). It keeps all drafting flags in the one config file and the generator reads it.
- **`bubba-4b` uses `--ctx-size 32768`** instead of 4096 so router rule 1 (reading up to 32k on Mode A) fits. Mode A VRAM at 32k allocation is 5199/5919 MiB whole GPU; estimated 5.1/5.9 GB, so the estimate holds.
- **Two slot model IDs** (`bubba-slot`, `bubba-slot-256k`) and two 4B IDs (`bubba-4b`, `bubba-4b-256k`) share ports 8081/8082, because llama-swap allows one group per model ID. Exclusive groups make sure only one set runs at a time.
- **Phase 4 groups not added yet:** `coding-short` (Mode B) and `ornith-long` (Mode C) need Ornith entries (port 8083), which belong to Phase 4. The router already returns B/C targets (`available: false`).
- **2B thinks by default on b13435 without the flag.** The toggle works, and every router call sends `enable_thinking: false`. Recorded in [[Llama.cpp Pre-flight]].
- **Mode D is plain (no MTP).** MTP + slot at 256k was not tested; Phase 2 measured MTP + 4B alone at 10382 MiB with 1906 MiB free, so adding a slot server is a tight risk.
- **Tool-call benchmark row:** llama.cpp refuses `ignore_eos: true` together with a tool grammar (HTTP 400 `EOG tokens cannot be banned when a grammar is set`); the row allows EOS, so it produced 26 tokens and `finish_reason=tool_calls` per run. The 3 failed attempts are kept in `logs/phase3-extra-bench-failures.txt`.
- **128k + slot was missed at first:** the acceptance test did not include the plan §4.2 note (4B at 128k with the slot model). Added after the audit (20:29, direct server): both slot models load and fit (7316 MiB / 8038 MiB whole GPU), far below the 10.9 GB estimate. No speed row at 128k.
- **Router prompt tuning:** the first short classifier prompt made 2B answer some requests instead of labelling them; the stricter "text classifier, never answer" prompt fixed it before the acceptance runs. Both models then scored 10/10 + 4/4.

## 5. What Phase 4 needs from here

1. Add Ornith (`bubba-9b`, `bubba-9b-long`) entries on port 8083 and groups `coding-short` = 4B + Ornith and `ornith-long` = Ornith alone; set the router's Mode B/C targets to the real IDs and mark them `available: true`. Decide whether Mode B's 4B is a separate "plain 4B" entry (the slot/draft is unloaded in Mode B) and keep one group per model ID in mind.
2. Phase 4 tests: swap Mode A → Mode B (4k, tight 10.36 GB estimate) and Mode A → Mode C (128k), swap back; cold load from disk; Ornith tok/s at 4k, 32k, 128k, 256k with `q8_0` KV; MTP on/off for Ornith; one hard coding task; Ornith bug check (#32348, #20837, #20861, #24737) on the 9B model.
3. Mode D at 256k: confirm plain is kept; optionally test whether MTP + slot fits (tight: Phase 2 MTP alone 10382 MiB).
4. Price the 32k MTP prefill cost in the plan: make sure rule 2 (long output) is the intended use, or set `drafting.mode: "off"` if whole-request time at 32k matters more.
5. Optional: add short-chat, code-task and tool-call rows at 32k (4k rows are done) or agree with mrbubba that 4k plus the long-read rows cover the prompt types.
6. Plan corrections for the next draft: separate MTP head file; Mode A 32k context; two IDs per shared-port model with llama-swap groups; 2B default thinking on b13435; draft-simple slowdown; MTP 32k wall cost; 4B at 128k + slot estimate (10.9 GB) was high (measured 7316 / 8038 MiB whole GPU).
7. Not run yet: 128k speed rows; Mode D with MTP + slot at 256k; 32k–256k rows for short chat, code task and tool call.

## Links

- [[Phase 3 - Log]]
- [[Drafter Slot]]
- [[Main Brain - Bubba 4B]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Server and Ports]]
- [[Engine]]
- [[Ornith - Bubba 9B]]
- [[Phase 2 - Load Bubba 4B]]
- [[Words List]]
- [[Index]]
