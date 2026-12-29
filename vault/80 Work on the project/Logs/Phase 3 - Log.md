# Phase 3 - Log

Plain words: [[Words List]].

Date: 2026-12-18 vault date. Machine log times: 2026-12-17 20:01–20:16.
Phase page: [[Phase 3 - Drafter Slot and Router]]. Results: [[Drafter Slot]], [[Benchmarks]]. Previous: [[Phase 2 - Log]].

## 1. Before edits: backup

- 20:01:04 — read `backups/README.md`, `VaultTeaching.md`, plan and notes.
- Backed up to **slot 3** (next free slot after slot 2): `<project folder>\backups\slot3\2026-12-18\` with 29 vault files, `backups-README.md` and the old `config\llama-swap.yaml`. Copied files were size/hash checked; old `llama-swap.yaml` sha256 `aeea427f…` matched the live file. Log: `logs/phase3-backup.txt`. No existing backup was deleted. All writes stayed inside the project folders.

## 2. What was built before the run

- `config/drafter.json` — one-setting slot config: `drafter.model` (`bubba-0.8b` / `bubba-2b`), `drafting.mode` (`off` / `draft-simple` / `draft-mtp`), `drafting.n_max` 3, `drafting.mtp_head`, `slot.host`, and the slot model table (name, path, port 8082, flags `--ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja -ctk q8_0 -ctv q8_0 -fa on`).
- `scripts/phase3_slot_config.py` — the load script: reads `drafter.json`, writes the whole generated `config/llama-swap.yaml` (4 models + 2 groups), runs `llama-swap.exe -config <out> -validate`. Supports `--draft-mode` and `--out` (used to write snapshots without touching the live file). Output has no timestamp so diffs stay clean. Validated: `config is valid: 4 model(s), 0 peer(s)`.
- Groups: `main-4k` = `[bubba-4b, bubba-slot]` (Mode A), `main-256k` = `[bubba-4b-256k, bubba-slot-256k]` (Mode D; request `bubba-4b-256k` alone = Mode E). `swap: false`, `exclusive: true`.
- Design choices made before testing (and why):
  - `bubba-4b` uses `--ctx-size 32768` (not 4096) so router rule 1 (Mode A reads up to 32k) works.
  - Two slot IDs (`bubba-slot`, `bubba-slot-256k`) because llama-swap lets a model belong to one group only; both generated from the one slot definition, same port 8082, never loaded together.
  - `bubba-4b-256k` stays plain (no draft flags), q8_0 KV, `-fa on`, `--ctx-size 262144`.
  - `coding-short` / `ornith-long` groups and Ornith entries were left for Phase 4.
- `config/router-fixed-prompts.json` — 10 fixed prompts (r01–r10) with expected mode, rule and targets, plus 4 extra rule checks (x01–x04: audio, hard reasoning, over-limit 300k, translation over 8192).
- `scripts/router.py` — reads `drafter.json`; calls the slot model on `127.0.0.1:8082` (model id from `/v1/models`) with `enable_thinking: false`, `temperature: 0`, `max_tokens: 6`; applies plan §4.4 rules (server rules win); checks audio, hard reasoning, over-limit 300k, translation over 8192; appends one JSON line per decision to `logs/router-decisions.jsonl`.
- `scripts/phase3_common.py`, `phase3_acceptance.py`, `phase3_summarize.py`, `phase3_extra_bench.py`, `phase3_final_check.py`.

### Router dev check failure and fix (before acceptance)

- First router prompt was a short classifier instruction. On the 2B test, 2B **answered** prompts instead of labelling them (wrote the fixed Python function for r05, translated the sentence for r06).
- Fix: stricter system prompt ("You are a text classifier. You never answer, solve or translate the request ... Output only the label word ..."), `max_tokens: 6`, and a `Label:` cue at the end of the user message.
- After the fix both slot models labelled all 10 fixed prompts correctly in dev checks. Decision lines from dev runs are still in `logs/router-decisions.jsonl` (tag `dev-...`), then the acceptance lines (tag `bubba-0.8b-r01` etc.).
- Dev config check with 2B: `config is valid`, logs kept (`logs/phase3-dev-config-2b.txt`, `phase3-dev-swap-2b.log`).

## 3. Acceptance run (20:05:11 → 20:14:18)

Script: `scripts/phase3_acceptance.py`. For each drafter (`bubba-0.8b`, then `bubba-2b`): edit **only** `drafter.model` in `drafter.json`, snapshot it, generate config to a snapshot, run the llama-swap system test, router suite, thinking toggle, then the 6 draft benchmark points (3 runs each) direct on `llama-server`.

| Machine time | Step | Result |
| --- | --- | --- |
| 20:05:11 | start; idle GPU 472 MiB, RAM 7.59 GB | — |
| 20:05:12 | set `drafter.model` = `bubba-0.8b`; snapshot `drafter-bubba-0.8b.json`, `llama-swap-bubba-0.8b-off.yaml`; validate | valid, 4 models |
| | llama-swap start 0.542 s; cold `bubba-4b` 4.293 s (wall 4.346 s), GPU 4436; cold `bubba-slot` 2.259 s (wall 2.34 s), GPU 5199; Mode A RAM 12.12 GB | PASS |
| | Mode A chat: 200, `4`, 0.092 s | PASS |
| | router: 10/10 + 4/4; slot ms 63.5–101.3 (mean 72.2) | PASS |
| | toggle: default thinks (609 reasoning chars, 224 tokens); explicit off `42`, 0 chars, 3 tokens; explicit on same as default | PASS with explicit flag |
| | unload all 0.05 s; cold `bubba-4b-256k` 4.276 s (wall 4.353 s), GPU 9368; cold `bubba-slot-256k` 2.287 s (wall 2.341 s), GPU 10131, RAM 12.34 | PASS |
| | Mode D chat: 200, `4`, 0.102 s; Mode D router check slot `bubba-slot-256k` → long_reading, mode D | PASS |
| | swap back: `bubba-4b` 4.741 s (wall 4.804 s), GPU 4436; `bubba-slot` 2.288 s (wall 2.338 s), GPU 5199 | PASS |
| | stop: 0 processes, GPU 472 MiB | PASS |
| | draft matrix 0.8B: 6 points × 3 runs (4k off/simple/mtp, 32k off/simple/mtp) | all 200, rows below |
| 20:09:38 | set `drafter.model` = `bubba-2b`; snapshot `drafter-bubba-2b.json`, `llama-swap-bubba-2b-off.yaml`; validate | valid |
| | llama-swap start 0.52 s; cold `bubba-4b` 4.32 s (wall 4.355 s), GPU 4436; cold `bubba-slot` 2.272 s (wall 2.316 s), GPU 5919; Mode A RAM 12.78 GB | PASS |
| | Mode A chat: 200, `4`, 0.08 s | PASS |
| | router: 10/10 + 4/4; slot ms 87.0–121.5 (mean 96.4) | PASS |
| | toggle: default thinks (451 chars, 164 tokens); explicit off `42`, 0 chars, 3 tokens; explicit on `42`, 451 chars, 164 tokens | PASS with explicit flag |
| | unload all 0.045 s; cold `bubba-4b-256k` 4.295 s (wall 4.371 s), GPU 9368; cold `bubba-slot-256k` 2.338 s (wall 2.342 s), GPU 10851, RAM 12.98 | PASS (tight) |
| | Mode D chat: 200, `4`, 0.08 s; Mode D router check works | PASS |
| | swap back: `bubba-4b` 4.726 s (wall 4.80 s), GPU 4436; `bubba-slot` 2.306 s (wall 2.316 s), GPU 5919 | PASS |
| | stop: 0 processes, GPU 472 MiB | PASS |
| | draft matrix 2B: 6 points × 3 runs | all 200, rows below |
| 20:14:18 | acceptance done; 0 processes, GPU 472 MiB | — |

Evidence: `logs/phase3-acceptance.txt`, `logs/phase3-acceptance.json` (raw runs, tokenizer lines, router replies), `logs/phase3-summary.txt`, swap logs `logs/phase3-swap-bubba-0.8b-system.log` and `logs/phase3-swap-bubba-2b-system.log`, server logs `logs/phase3-server-*.log`, responses `logs/bench-responses/phase3-*.json`.

### Draft matrix results (mean of 3 runs)

| Drafter | Ctx | Mode | tok/s (runs) | Mean | Prompt tok/s | Wall s | GPU MiB | Acceptance | vs off |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.8B | 4k | off | 75.05, 75.55, 74.96 | 75.19 | 3013.8 | 2.73 | 3822 | — | — |
| 0.8B | 4k | draft-simple | 39.90, 40.12, 39.85 | 39.96 | 2357.5 | 4.49 | 4436 | 43.31% (55/127) | -46.9% tok/s, +64.5% wall |
| 0.8B | 4k | draft-mtp | 95.50, 96.49, 96.10 | 96.03 | 2723.1 | 2.47 | 4292 | 39.66% (69/174) | +27.7% tok/s, -9.5% wall |
| 0.8B | 32k | off | 58.24, 58.63, 58.10 | 58.32 | 2651.3 | 14.18 | 4440 | — | — |
| 0.8B | 32k | draft-simple | 28.71, 28.71, 28.71 | 28.71 | 2040.7 | 20.01 | 5228 | 35.61% (47/132) | -50.8% tok/s, +41.1% wall |
| 0.8B | 32k | draft-mtp | 73.28, 73.42, 72.82 | 73.18 | 2374.0 | 15.13 | 4966 | 48.39% (75/155) | +25.5% tok/s, +6.7% wall |
| 2B | 4k | off | 75.78, 74.85, 74.63 | 75.09 | 3004.5 | 2.73 | 3822 | — | — |
| 2B | 4k | draft-simple | 36.70, 36.57, 36.50 | 36.59 | 2083.9 | 4.97 | 5152 | 46.34% (57/123) | -51.3% tok/s, +82.1% wall |
| 2B | 4k | draft-mtp | 95.83, 97.03, 96.47 | 96.45 | 2716.2 | 2.46 | 4292 | 39.66% (69/174) | +28.4% tok/s, -9.9% wall |
| 2B | 32k | off | 58.39, 58.18, 58.49 | 58.36 | 2650.8 | 14.18 | 4440 | — | — |
| 2B | 32k | draft-simple | 26.96, 27.06, 27.06 | 27.03 | 1834.0 | 22.03 | 5944 | 37.98% (49/129) | -53.7% tok/s, +55.4% wall |
| 2B | 32k | draft-mtp | 73.14, 73.45, 73.90 | 73.50 | 2369.1 | 15.16 | 4966 | 48.39% (75/155) | +25.9% tok/s, +6.9% wall |

- Tokenizer: main and draft logs both show `vocab type = BPE`, `n_vocab = 248320`, `tokenizer.ggml.pre = qwen35`; draft loaded; `adding speculative implementation 'draft-simple'`; `speculative decoding context initialized`; no mismatch; `draft_n` > 0 and accepted > 0 in every run. One small difference: `padding_token_id` 248044 (main) vs 248055 (slot files); it did not stop speculation.
- Lesson: `draft-simple` looked right in the logs (tokenizer match, drafts accepted 35.6–46.3%) but was about half speed. MTP with the separate head gave +25.5–28.4% tok/s; wall time better at 4k, worse at 32k long-read because prefill is 10.5–10.6% slower.

## 4. Final config and checks (20:14:18 → 20:16:21)

- Set final `config/drafter.json`: `drafter.model = "bubba-0.8b"`, `drafting.mode = "draft-mtp"`. Only those two values changed from the end of the acceptance run.
- 20:14:51 — regenerated live `config/llama-swap.yaml` (3161 bytes, valid: 4 models); saved snapshot `config/phase3-snapshots/llama-swap-final.yaml`; logs `logs/phase3-config-final.txt` and `logs/phase3-final-check.json`.
- `scripts/phase3_final_check.py` (`logs/phase3-final-check.txt`, `.json`): config has the five MTP spec lines on `bubba-4b`; cold `bubba-4b` 5.263 s (GPU 5028, about 1 s more than plain because of the MTP head), cold `bubba-slot` 2.286 s (GPU total **5792 MiB**, 6496 free, RAM 12.59 GB); 64-token chat through the front: HTTP 200, 105.76 tok/s predicted, `draft_n=79`, `draft_n_accepted=36` (45.6%), wall 0.666 s; stop: 0 processes, GPU 547 MiB.
- 20:15:05 — `scripts/phase3_extra_bench.py` started: 4B 4k short-chat, code-task, tool-call (direct server, 3 runs each):
  - short chat: ok — 79.80, 79.29, 77.40 → mean 78.828 tok/s, prompt 477.0 tok/s, wall 1.72 s, GPU max 4028 MiB, RAM 11.15 GB, 40 prompt / 128 completion tokens.
  - code task: ok — 79.25, 77.33, 78.33 → mean 78.304 tok/s, prompt 590.6 tok/s, wall 1.74 s, GPU max 3892 MiB, RAM 11.16 GB, 55 prompt / 128 completion tokens.
  - tool call: **FAIL HTTP 400** on all 3 runs: `Failed to initialize samplers: EOG tokens cannot be banned when a grammar is set`. Cause: the script sent `ignore_eos: true` together with a tool grammar. Fix: allow EOS for the tool-call row (`ignore_eos: false`); the model then stops at `finish_reason: tool_calls`. Failed attempts recorded in `logs/phase3-extra-bench-failures.txt` and `failed_attempts` in `logs/phase3-extra-bench.json` (raw 400 bodies were not saved before the rerun overwrote the console and per-point server log).
- 20:15:56–20:16:10 — reran only the tool-call row (`python -B scripts/phase3_extra_bench.py tool-call`, results merged into `logs/phase3-extra-bench.json`): ok — 79.38, 79.88, 80.38 → mean **79.88 tok/s**, prompt 1843.1 tok/s, wall 0.51 s, GPU max 3895 MiB, RAM 11.07 GB, 307 prompt / **26 completion tokens**, 3/3 valid `get_weather` calls. Note: the rerun console text is kept as `logs/phase3-extra-bench-toolcall-rerun.txt`; the readable all-row summary `logs/phase3-extra-bench.txt` was rebuilt from `logs/phase3-extra-bench.json` (plus the failure note).
- 20:16:21 — clean stop check (`logs/phase3-clean-stop.txt`): 0 `llama-swap.exe`, 0 `llama-server.exe`, no listener on 8080–8085, GPU 586 MiB idle, project drive 279.9 GB used / 1720.5 GB free, other drive untouched (196.1 GB free), models folder still 8 files / 12.71 GB. `logs/router-decisions.jsonl`: 64 lines.
- Config diffs saved to `logs/phase3-config-diff.txt`: `drafter.json` one line; generated yaml only slot-derived lines; final vs off adds 5 MTP lines.

## 4b. After-audit fixes (20:29–20:32)

One audit pass (`freebuff-auditor`, read-only) found: swap arithmetic off by 0.01 s, wrong #20833 prompt wording in Pre-flight, stale Phase 2 "not measured yet" lines, the failed tool-call attempts missing from logs, the plan's 128k note not tested, small script debris (wrong docstring path, dead branch) and temp files. Fixes:

- 20:29:36–20:29:56 — **128k + slot test added** (plan §4.2 note: "Both models at 128k: 4B 7.9 GB estimate + 0.8B 3.0 GB = ~10.9 GB estimate, tight. Test in Phase 3."), direct `llama-server`, plain 4B `--ctx-size 131072` on 8081 + slot on 8082, script `scripts/phase3_128k_check.py`:
  - 0.8B: 4B 128k load 3.516 s (GPU 6554), slot 1.723 s, both **7316 MiB** (4972 free), RAM 12.00 GB; chat `4` (0.097 s); router label `long_output`, 120.8 ms, 0 reasoning chars; stop GPU 477, 0 processes.
  - 2B: 4B 3.47 s (GPU 6557), slot 2.268 s, both **8038 MiB** (4250 free), RAM 12.71 GB; chat `4` (0.094 s); router label `long_reading`, 141.9 ms, 0 reasoning chars; stop GPU 475, 0 processes.
  - Evidence: `logs/phase3-128k-slot.txt` / `.json`, server logs `logs/phase3-server-128k-4b-*.log` and `logs/phase3-server-128k-slot-*.log`. Not through llama-swap; no speed row.
- Failed tool-call attempts: `logs/phase3-extra-bench-failures.txt` written; `failed_attempts` added to `logs/phase3-extra-bench.json`; rerun text kept as `logs/phase3-extra-bench-toolcall-rerun.txt`; all-row readable summary rebuilt from JSON as `logs/phase3-extra-bench.txt`.
- Arithmetic corrected in vault: forward 0.05 + 4.276 + 2.287 = 6.61 s (0.8B); 0.045 + 4.295 + 2.338 = 6.68 s (2B); swap back 4.726 + 2.306 = 7.03 s (2B). #20833 prompt corrected to `What is 17 + 25? Answer with just the number.`
- Stale "not measured yet/not benchmarked yet" lines in [[Main Brain - Bubba 4B]], [[Benchmarks]], [[Start Here]] and [[Phase 2 - Load Bubba 4B]] now point at the Phase 3 4k rows and the remaining 32k–256k gap.
- Scripts: `phase3_acceptance.py` docstring path fixed to `config/phase3-snapshots/`; `phase3_extra_bench.py` docstring notes the tool-call `ignore_eos` exception; `router.py` dead branch removed (translation over 32k returns `drafting: "off"` as before). No tested logic changed.
- `tmp/` dev files and `scripts/__pycache__/` removed.
- Known limits left: Mode D with MTP + slot at 256k not tested; 32k–256k rows for short-chat/code-task/tool-call not measured; 128k speed row not run; the acceptance script's `draft_extra_args` and the generator's `draft_flag_lines` are two hand-kept copies of the same draft flags; the router's mode/target table repeats the group and target IDs written by the generator (change both if an ID changes).
- Clean-stop check repeated after the 128k test (see `logs/phase3-clean-stop.txt`).

## 5. Failures, surprises, and fixes

| What | Detail | Action |
| --- | --- | --- |
| 2B answered instead of labelling (dev) | Short classifier prompt; 2B wrote the fixed code / translation | Stricter "text classifier, never answer" prompt + `max_tokens 6` + `Label:` cue; both models 10/10 + 4/4 |
| #20833 default thinking | On b13435 both 0.8B and 2B think by default when no flag is sent (451 / 609 reasoning chars); card says 2B non-thinking by default; issue closed as not planned | Toggle PASS with explicit flag; router and slot requests always send `enable_thinking:false` |
| `draft-simple` slow | -46.9% / -50.8% (0.8B), -51.3% / -53.7% (2B) tok/s; wall +41.1–82.1% | Recorded; not used. Final mode `draft-mtp` |
| MTP 32k wall time | +6.7% / +6.9% longer on long-read prompt (prefill -10.5%) while tok/s +25.5–25.9% | Recorded; kept MTP (tok/s winner at both contexts); `drafting.mode: "off"` is a one-edit switch |
| Mode D 2B tight | 10851 MiB whole GPU, 1437 MiB free (0.8B: 10131, 2157 free) | Passed; watch in Phase 4 |
| Tool-call row HTTP 400 | `ignore_eos` + grammar rejected: "EOG tokens cannot be banned when a grammar is set" | Allow EOS for tool-call; rerun PASS |
| Plan wording | MTP head separate file; Mode A needed 32k ctx; two IDs per shared port; `drafting.mode` added | Documented in [[Drafter Slot]] and Phase page for next plan draft |

## 6. Rules check

- Writes stayed inside the project folders from `config/paths.json`. The plan folder was read only, not edited. The old archive is not part of this build.
- Backup taken before edits into `backups/slot3/2026-12-18/`; `backups/README.md` updated to show slot 3 in use; main and slots 1–2 untouched.
- One model load / GPU job at a time; every speed number on GPU with CUDA. No training, no downloads.
- Every row has date, build b13435, quant Q4_K_M, KV q8_0, context, tok/s, prompt tok/s, VRAM, RAM, 3 runs kept, raw JSON and server logs. Estimates from the plan are labelled as estimates.
- Owner name: only "mrbubba" is used in the vault.

## 7. Left for next time

- Phase 4 (Ornith entries on 8083, groups `coding-short` and `ornith-long`, router B/C targets made real, Ornith swap and speed tests).
- Mode D + MTP head + slot not tested (VRAM risk; Mode D stays plain).
- Short-chat / code-task / tool-call rows at 32k, 128k, 256k still missing (4k done).
- Final full rerun in Phase 9.
