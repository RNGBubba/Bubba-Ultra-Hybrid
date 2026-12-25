# GamePlan — Bubba 4B Ultra Hybrid

This folder holds the working plan to rebuild BubbaAI on the new base model; it is a draft that gets audited, researched and revised in a loop.
Word meanings (glossary): [[01-gameplan]] §1 "Words used in this plan".

**Loop state: draft 4 audited (audit 4 CLEAN, `08-audit-4.md`).**
Phases 0–9 are complete (Phase 9 complete 2026-12-20); Phase 10 publishing is next.

## Files in this folder
| File | What it is |
| --- | --- |
| [[00-END-GOAL]] | What "finished" looks like. A checkable list of results. Draft 4. |
| [[01-gameplan]] | The working plan: what we build, the GPU budget, the models, the drafter slot, how swap-in works, how memory / J-Space / graph attach, phases, tests, risks, open decisions. Draft 4. |
| [[02-names]] | The naming rule, the helper names, and mrbubba's chosen system name: **Bubba 4B Ultra Hybrid**. Draft 4. |
| [[03-audit-1]] | Independent audit of draft 1. Verdict NOT CLEAN, 8 FAIL items. |
| [[04-research-1]] | Research pass 1: memory models, drafter flags, swap tool, tool attach ways, long-context speed, llama.cpp bugs. |
| `06-audit-2.md`, `07-audit-3.md`, `08-audit-4.md` | Audits 2 to 4: draft 2 had 1 FAIL item, all fixed in draft 3; drafts 3 and 4 are CLEAN. |
| `09-swarm-audit-*.md`, `10-swarm-round2-*.md`, `11-swarm-round3-*.md`, `12-swarm-round4-*.md`, `14-swarm-round5-*.md`, `16-swarm-round6-*.md`, `18-swarm-round7-*.md`, `20-swarm-round8-*.md`, `22-swarm-round9-*.md`, `24-swarm-round10-*.md`, `26-swarm-round11-*.md`, `28-swarm-round12-*.md`, `30-swarm-round13-*.md`, `32-swarm-round14-*.md`, `34-swarm-round15-*.md`, `36-swarm-round16-*.md`, `38-swarm-round17-*.md` | Swarm audits of code, tests and docs after fix passes 1 to 16 (rounds 1 to 17, three files each); `13-fix-pass4-a-code-tests.md` and `13-fix-pass4-b-docs.md` are the fix pass 4 reports; `15-fix-pass5.md` is the fix pass 5 report; `17-fix-pass6.md` is the fix pass 6 report; `19-fix-pass7.md` is the fix pass 7 report; `21-fix-pass8.md` is the fix pass 8 report; `23-fix-pass9.md` is the fix pass 9 report; `25-fix-pass10.md` is the fix pass 10 report; `27-fix-pass11.md` is the fix pass 11 report; `29-fix-pass12.md` is the fix pass 12 report; `31-fix-pass13.md` is the fix pass 13 report, `33-fix-pass14.md` is the fix pass 14 report, `35-fix-pass15.md` is the fix pass 15 report, `37-fix-pass16.md` is the fix pass 16 report `39-fix-pass17.md` is the fix pass 17 report, `41-swarm-round18-a-code.md` and `41-swarm-round18-b-tests-docs.md` are the round-18 audit reports, and `42-fix-pass18.md` is the fix pass 18 report, `43-swarm-round19-a-code.md` and `43-swarm-round19-b-tests-docs.md` are the round-19 audit reports, and `44-fix-pass19.md` is the fix pass 19 report. |
| [[Benchmarks]] | Real measured numbers only. Rows exist in the vault note `vault/70 Tests and benchmarks/Benchmarks.md` through Phase 9. |

## Read order for a new reader

1. [[00-END-GOAL]] — the target.
2. [[01-gameplan]] — the path to the target.
3. [[02-names]] — what to call it.
4. [[VaultTeaching]] — the writing rules for every doc.

## The system in one paragraph

The main brain is **Bubba 4B** (Qwen3.5-4B). It stays loaded on the RTX 3060.
The **drafter slot** model stays loaded beside it: **Bubba 0.8B** by default, switchable to **Bubba 2B** through `drafter.model`.
The slot model routes requests and drafts tokens ahead; **Bubba 9B** (Ornith-1.5-9B) swaps in for heavy coding.
Memory, J-Space and the graph run as local tool services over the server with no large model weights.
For load sizes, estimates, ports and terms see [[Benchmarks]], [[Server and Ports]], [[Memory Overview]], [[J-Space]] and [[Graph and Graph RAG]].
All app folders come from `config\paths.json`; the default layout keeps everything inside the project folder, and the old archive is not used.

## Rules for this folder

- [[VaultTeaching]] is a HARD rule for every doc: teaching style for a reader with zero knowledge, accuracy, WikiLinks (Obsidian links like `[[Note name]]` that connect notes), keep history, update every pass.
- Plain English. Short sentences. Explain any word the reader may not know.
- Never invent a number, a test result or code. Use "no estimate" when a source has none.
- Mark estimates as estimates and name the source file (`04-research-1.md` or the source research reports). Numbers from mrbubba are marked "mrbubba machine fact".
- Save a dated backup copy in the backup folder from `config\paths.json` before you edit a plan file, config file or vault note.
- Keep this README 50–80 lines and six `##` sections. The owner's standing rule is "about 70 lines"; 50–80 is the accepted band around that target (final decision in fix passes 13 and 14), not a loosened rule.
- Re-check every line reference in a report after later code edits, and put the function name beside each line. The vault check `report_line_refs` checks every non-audit GamePlan report and every vault note, including dotted symbols, table-row symbols, mixed code spans, parenthesized refs, small shorthand line numbers and refs with no adjacent symbol; a shorthand is skipped only in real port or ratio context. A plain lowercase backticked word is prose, not a symbol; names with an uppercase letter, dot, underscore, digit or call parenthesis still pair.
- Failure record rule: a check-only failure exits 1 with a `.fail` JSON holding `failure_summary` and `exit_code: 1`; a crash-type failure (unexpected exception) carries a real Python traceback. See [[Phase 9 - Tests and Benchmarks]].
- Write only inside this plan folder, the vault and the paths the plan names; keep research baselines read-only.
- Do not load models or use the GPU for planning work. No downloads, no training.

## Test PC (short form)

- Windows 10, Intel i5-6600K, 32 GB RAM (test limit 60% = 19.2 GB), RTX 3060 12 GB (28 SMs, the GPU's work units), CUDA 13.5 (NVIDIA software layer for the GPU); usable VRAM (GPU memory): 11.0 GB (estimate). (Report headers and mrbubba machine facts.)
- All app folders, including backups and logs, come from `config\paths.json`; the project folder can be on any local drive.

## Loop log
| Pass | Date | What changed |
| --- | --- | --- |
| draft 1 to fix pass 16 | 2026-12-17 to 2026-12-22 | Detail moved to [[Start Here]] and [[Phase 9 - Log]]: drafts 1–4 and audits 1–4 ([[03-audit-1]] NOT CLEAN 8 FAIL, [[06-audit-2]], [[07-audit-3]] CLEAN, [[08-audit-4]] CLEAN, new-build decision, phases 0–10), Phases 0–9 built, fix passes 11–16 (test ports, request deadlines, vault and line-ref checks, failure records, README shape). |
| fix pass 17 | 2026-12-23 | `39-fix-pass17.md`: line-ref checker covers every report and vault note; stale refs re-pointed; README trimmed to 72 lines; guard 114/114, 422 true checks. |
| fix pass 18 | 2026-12-23 | `42-fix-pass18.md`: checker catches table-row, mixed code-span and shorthand refs; statement-level vault check; README 73 lines; guard 116/116, vault 13/13, 425 true checks. |
| fix pass 19 | 2026-12-23 | `44-fix-pass19.md`: statement check catches pass wording and reads current-counts pointers; report 40 backup citation fixed; README 74 lines; guard 118/118, vault 14/14, 428 true checks. |
| memory recall 47 | 2026-12-24 | `47-memory-recall-vs-base.md`: read-only diagnosis: no recorded test compares Bubba 4B with base Qwen3.5-4B on memory recall or answer quality; the recorded memory tests pass 18/18; commit `798cacb`. |
| own trainer 48, sidecars 49 and launcher 50 | 2026-12-24 | `48-own-trainer-design.md`: design of our own trainer for the Fine-tuner (QLoRA on 12 GB, safetensors base, GGUF export); design only, nothing installed or run; commit `816329b`. `49-trainer-sidecars-design.md`: design to train every sidecar (embedder, reranker, drafter, MTP, vision, 9B) from the Fine-tuner; design only; commit `27891a3`. `50-launcher-browser-clean-stop.md`: launcher opens the browser and stops cleanly; report renamed to 50 to avoid a number overlap; commit `c3a1513`. |
| own trainer 51 and sidecars 52 | 2026-12-24 | `51-own-trainer-build.md`: own trainer build (weights, packages, trainer, export, memory fix) and what waits for the GPU; code commits `135f2a1`, `3ffa804`, `1c01ec5`; report commit `3662b7d`. `52-trainer-sidecars-build.md`: trainer sidecars build: target picker, config, embed/rerank trainers, export plans; commit `cdb45e9`. |
| bases 53 | 2026-12-24 | `53-trainer-bases-and-export-routes.md`: embedder 0.6B, reranker 0.6B and drafter 0.8B bases on disk; embed/rerank export path and 9B `--lora`/sharded-merge routes; tests 94/94; commit `4f9beae`. |
| mtp vision 54 | 2026-12-24 | `54-mtp-vision-lora-and-sharded-merge.md`: MTP head trainer, vision projector trainer, 9B `--lora` config option and sharded merge plan; commit `1beb731`. |
| all bases 55 | 2026-12-24 | `55-all-bases-pillow-vision-data.md`: drafter 2B and Ornith 9B bases, Pillow installed, vision image + caption data path, all eight parts startable; commit `ddb7fae`. |
| export commands 56 | 2026-12-24 | `56-real-export-commands.md`: real export commands with no build (llama.cpp b13435 scripts, `gguf` package, quantizer); commit `a78e269`. |
| auto-merge 57 | 2026-12-24 | `57-auto-merge-snapshots-rollback.md`: auto-merge after a completed run, one active model per part, snapshots and rollback; commit `ea8c868`. |
| reembed 58 | 2026-12-24 | `58-reembed-recall-commands.md`: real re-embed and recall check commands for the embedder switch; commit `f30c54d`. |
| full-system 59 | 2026-12-24 | `59-full-system-benchmark.md`: full-system benchmark for serving Modes A to D (whole stack together); commit `4ba56eb`. |
| trainer audit 60 and auto-merge audit 61 | 2026-12-24 | `60-trainer-stack-audit.md`: trainer and export stack audit (9 defects fixed, 4 WARN, 5 NOTE); `61-auto-merge-and-embedder-switch-audit.md`: audit of passes 57 and 58 (11 defects fixed with 10 new checks, 2 open FAIL gaps, 5 WARN, 5 NOTE). |
| switch safety 62 and browser review 63 | 2026-12-25 | `62-auto-merge-switch-row-safe-and-rotation.md`: row-safe switch rollback, memory service stop/start with port wait, rotation for both snapshot families, text+vector backup gate; 8 new checks, bench 175/175. `63-browser-review-fine-tuner-benchmarks.md`: first 1280 px and 375 px browser look at 07 Fine-tuner and 08 Benchmarks; 9 small website defects fixed, sample and not-scored markings added, phone layout stacked; audit follow-ups fixed the pending-switch warning; code commits `db718b8`, `a1a70f1`, `4b16fa5`. |
| readiness 69 and kill fix 70 | 2026-12-25 | `69-benchmark-readiness-fix.md`: benchmark readiness uses the shared `service_guard.swap_probe` (real llama-swap v284 plain text `OK` plus `/running` and `/v1/models` shapes; JSON still works) and every "not ready now" cause has plain words and a next step; root README `/health` wording fixed; 10 `kw69_*` checks with a `.fail` copy; bench 225/225; commit `7b5bf98`. `70-kill-website-real-use-fix.md`: fast 0.25 s closed-port probes, every kill attempt logged to `logs\site-kill.log`, JSON answer sent and flushed before the site stops, page note line and alive check; real-process and stubborn-stub tests, browser click check; 4 `kw70_*` checks; commit `3eaa886`. |
| sweeps, controls 64 to 67, kill button 68 | 2026-12-25 | `64-full-test-sweep.md`, `65-close-sweep-loose-ends.md`: no-model suite 16 PASS, phase7_smoke 14/14, README rows 47 to 59, bench resources skip (commit `f5d0814`); `66-finetuning-datasets.md`: six datasets, five `trainer_data.py` kinds; `67-front-door-start-stop-control.md`: Start/Stop llama-swap in the 03 Models tab, 23 fake-stub checks; `68-kill-website-button.md`: Kill website button next to LOCAL ONLY with confirm dialog, closes the stack in Stop-Bubba order with the website last, names refusals, 12 `kw68_*` checks; commit `ccfb9bf`. |
| benchmark progress 71 | 2026-12-25 | `71-benchmark-progress-bar.md`: live progress block and bar on the 08 Benchmarks tab for every run kind (per-part, full-system single mode, all four): checks done out of the runner's true totals (16; A 39, B 32, C 32, D 39; all 142), now line, elapsed time, estimate after two timed checks, mode steps with the unload step named, stall line after 60 s, finish states Done / Stopped / Failed, reload truth from the status file; `progress.json` and `GET /api/benchmarks/progress`; 17 `bp71_*` checks with a `.fail` copy; bench 246/246; screenshots in `logs\browser-review-screens\progress`; commit `2c2489a`. |
| public benchmarks 72 | 2026-12-25 | `72-public-benchmark-compare.md`: public benchmark compare on the 08 Benchmarks tab: official reference table (18 benchmarks, 6 published models, 76 published numbers, 32 "not published"), pinned datasets for 7 runnable benchmarks, llama-swap runners with official scorers (Quick sample and Full, resumable, one at a time), "Compare to published models" CSS bar chart, table, notes and saved public runs; 12 `pb72_*` checks; bench 258/258; screenshots in `logs\browser-review-screens\fullbench`; code commits `ba46561`, `3cfa91f`, `adc081c`, doc commit `b2d26a8`. |
| serving 73 and full stack 74 | 2026-12-25 | `73-serving-api-key.md`: Serving box on the 03 Models tab (Start/Stop serving, base URL, model IDs, API key switch with key store and runtime config gitignored, key-aware probes and chat; 18 checks; code commit `af0dbd1`). `74-full-stack-public-benchmarks.md`: public benchmark runs choose Full BubbaAI stack (real site chat path, modes A to D, every part warmed and checked, no fallback) or Model only; labels, records and both bars; 10 `pb74_*` checks; code commit `fba1f67`, audit follow-up `4545588`. |
| compare All chart, progress, sweep 75; honesty audit 76 | 2026-12-25 | `75-benchmark-chart-progress-mode-sweep.md`: card E All chart (one fixed colour per benchmark, hatched Bubba bars, solid published bars, labeled bars), card F progress bar and All four modes sweep with unload + GPU-clear check; 11 `pb75_*` + 6 guard checks; commit `73e0c8a`. `76-finetuner-honesty-audit.md`: fine-tuner honesty audit and fix: held-out split and before/after loss for finished runs, old-run no-invention note, benchmark leakage guard in all five converters (39 s1k + 1 xlam rows removed; six sets now 0 overlap), merged HF base used by the next run, pre-merge snapshot and byte-for-byte rollback, measured step time only, plan 3,510 steps labeled plan only, unmarked estimates and dry-run sample loss fixed, 20 `ft76_*` checks, bench 311/311, guard 128/128, launcher 26/27 (one known false), vault 14/14; see `logs\pass76-test-run7.txt`, `logs\pass76-guard-test.txt`, `logs\pass76-launcher-check.txt`, `logs\pass76-vault-check.txt`. |
| diagnostic suites S3 77 | 2026-12-25 | `77-diagnostic-suite-s3.md`: diagnostic suite registry S1 to S8 (only S3 built, others "not built yet"), S3 tools and agent loop Quick 10 / Full 40 items generated per seed, parsed-JSON tool-call scorer with saved transcripts, failed or refused or timed-out item = score 0, resume by item id, one run at a time, run record with configuration, mode, settings and scorer id, card H on 08 Benchmarks with progress bar and plain failure line, failure map naming component and evidence item ids; 6 `pb77_*` + 13 `pb77_guard_*` checks; special files untouched. |
