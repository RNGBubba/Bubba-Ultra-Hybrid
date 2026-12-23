# GamePlan — Bubba 4B Ultra Hybrid

This folder holds the working plan to rebuild BubbaAI on the new base model.
The plan is a draft. It gets audited, researched and revised in a loop.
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
| `06-audit-2.md` | Audit 2 of draft 2: 1 FAIL item and 3 required fixes, all fixed in draft 3. |
| `07-audit-3.md` | Audit 3 of draft 3: CLEAN, 0 FAIL items. |
| `08-audit-4.md` | Audit 4 of draft 4: CLEAN, 0 FAIL items. |
| `09-swarm-audit-*.md`, `10-swarm-round2-*.md`, `11-swarm-round3-*.md`, `12-swarm-round4-*.md`, `14-swarm-round5-*.md`, `16-swarm-round6-*.md`, `18-swarm-round7-*.md`, `20-swarm-round8-*.md`, `22-swarm-round9-*.md`, `24-swarm-round10-*.md`, `26-swarm-round11-*.md`, `28-swarm-round12-*.md`, `30-swarm-round13-*.md`, `32-swarm-round14-*.md`, `34-swarm-round15-*.md`, `36-swarm-round16-*.md` | Swarm audits of code, tests and docs after fix passes 1 to 15 (rounds 1 to 16, three files each); `13-fix-pass4-a-code-tests.md` and `13-fix-pass4-b-docs.md` are the fix pass 4 reports; `15-fix-pass5.md` is the fix pass 5 report; `17-fix-pass6.md` is the fix pass 6 report; `19-fix-pass7.md` is the fix pass 7 report; `21-fix-pass8.md` is the fix pass 8 report; `23-fix-pass9.md` is the fix pass 9 report; `25-fix-pass10.md` is the fix pass 10 report; `27-fix-pass11.md` is the fix pass 11 report; `29-fix-pass12.md` is the fix pass 12 report; `31-fix-pass13.md` is the fix pass 13 report, `33-fix-pass14.md` is the fix pass 14 report, `35-fix-pass15.md` is the fix pass 15 report and `37-fix-pass16.md` is the fix pass 16 report. |
| [[Benchmarks]] | Real measured numbers only. Rows exist in the vault note `vault/70 Tests and benchmarks/Benchmarks.md` through Phase 9. |

## Read order for a new reader

1. [[00-END-GOAL]] — the target.
2. [[01-gameplan]] — the path to the target.
3. [[02-names]] — what to call it.
4. [[VaultTeaching]] — the writing rules for every doc.

## The system in one paragraph

The main brain is **Bubba 4B** (Qwen3.5-4B). It stays loaded on the RTX 3060.
The **drafter slot** model stays loaded beside it: **Bubba 0.8B** by default. The slot is interchangeable with **Bubba 2B** through one setting, `drafter.model`.
The slot model routes requests. It drafts tokens ahead when the Phase 3 test shows a gain; if not, it stays as router only.
At 4k the default loaded set is Bubba 4B + the slot model: 5.1 GB (estimate).
At 256k the slot model stays loaded as router only at short context: 9.3 GB (estimate). Drafting there uses the built-in MTP head (multi-token prediction: a head that guesses several tokens ahead) or runs plain.
**Bubba 9B** (Ornith-1.5-9B) swaps in for heavy coding.
Memory uses **Bubba Embed 0.6B** (Qwen3-Embedding-0.6B) + **Bubba Rerank 0.6B** (Qwen3-Reranker-0.6B): about 1.3 GB (estimate).
Memory, J-Space and the graph run as local tool services over the server. They add no large model weights.
All app folders come from `config\paths.json`; the default layout keeps everything inside the project folder. The build is new; the old archive is not used.

## Rules for this folder

- [[VaultTeaching]] is a HARD rule for every doc: teaching style for a reader with zero knowledge, accuracy, WikiLinks (Obsidian links like `[[Note name]]` that connect notes), keep history, update every pass.
- Plain English. Short sentences. Explain any word the reader may not know.
- Never invent a number, a test result or code. Use "no estimate" when a source has none.
- Mark estimates as estimates and name the source file (`04-research-1.md` or the source research reports). Numbers from mrbubba are marked "mrbubba machine fact".
- Save a dated backup copy in the backup folder from `config\paths.json` before you edit a plan file, config file or vault note.
- Keep this README 50–80 lines and six `##` sections. The owner's standing rule is "about 70 lines"; 50–80 is the accepted band around that target (final decision in fix passes 13 and 14), not a loosened rule.
- Re-check every line reference in a report after later code edits, and put the function name beside each line. The vault check `report_line_refs` checks claimed `file:line` and backticked shorthand `:NNN` refs (with a nearby backticked symbol name) in the latest three fix reports and all vault notes.
- Failure record rule: a check-only failure exits 1 with a `.fail` JSON holding `failure_summary` and `exit_code: 1`; a crash-type failure (unexpected exception) carries a real Python traceback. See [[Phase 9 - Tests and Benchmarks]].
- Write only inside this plan folder, the vault and the paths the plan names; keep research baselines read-only.
- Do not load models or use the GPU for planning work. No downloads, no training.

## Test PC (short form)

- Windows 10, Intel i5-6600K, 32 GB RAM (test limit 60% = 19.2 GB), RTX 3060 12 GB (28 SMs, the GPU's work units), CUDA 13.5 (NVIDIA software layer for the GPU). (Report headers and mrbubba machine facts.)
- Usable VRAM (GPU memory): 11.0 GB (estimate).
- All app folders, including backups and logs, come from `config\paths.json`; the project folder can be on any local drive.

## Loop log

| Pass | Date | What changed |
| --- | --- | --- |
| draft 1 | 2026-12-17 | First draft of [[00-END-GOAL]], [[01-gameplan]], [[02-names]], and this README. |
| audit 1 | 2026-12-17 | [[03-audit-1]]: NOT CLEAN, 8 FAIL items (1, 2, 4, 6, 7, 8, 9, 10). PASS: 3, 5. |
| research 1 | 2026-12-17 | [[04-research-1]]: memory models, drafter flags, swap tool, tool attach ways, 128k speed, llama.cpp bugs. |
| draft 2 | 2026-12-17 | Fixed all 8 FAIL items from audit 1; applied mrbubba decisions (system name, drafter slot, 256k load state) and research pass 1. |
| draft 3 + audit 3 | 2026-12-17 | [[06-audit-2]] fixes applied in draft 3; [[07-audit-3]]: CLEAN, 0 FAIL items. |
| draft 4 + audit 4 | 2026-12-17 | New-build decision; phases renumbered 0–10; all folders from `config\paths.json`. [[08-audit-4]]: CLEAN, 0 FAIL items. |
| build 0–9 + fixes | 2026-12-18 to 2026-12-21 | Phases 0–9 built and tested (Phase 9 complete 2026-12-20); fix passes 1 to 16 done. Phase 10 publishing next. |
| fix pass 11 | 2026-12-21 | `27-fix-pass11.md`: test-port claims, J-Space `seq` order, guarded formatting, chunked edges, vault fail-closed, docs and vault; guard 81/81, 378 true checks. |
| fix pass 12 | 2026-12-22 | `29-fix-pass12.md`: claim ownership, request deadline, bad Content-Length close, strict chunk hex, reset-log safety, seq persistence, second Ctrl+C copy, docs and vault. |
| fix pass 13 | 2026-12-22 | `31-fix-pass13.md`: header deadline, 1 s drain cap, OS seed mapping, J-Space seq lock, BaseException copy, exit_code in every .fail JSON, control-character vault check, docs and vault; guard 105/105, 409 true checks. |
| fix pass 14 | 2026-12-22 | `33-fix-pass14.md`: mandatory J-Space seq lock, reachable PID fallback, Ctrl+C count stable, live graph/memory/website header-deadline checks, strict public-file control scan, README shape and vault-current checks, doc and vault refs, log cleanup; guard 111/111, 418 true checks. |
| fix pass 15 | 2026-12-22 | `35-fix-pass15.md`: seq counter save fail-loud, 9-interrupt count, stale-lock and deterministic two-process lock checks, LICENSE/NOTICE/LICENSES control scan, report line-ref and README shape checks, failure-record rule, refs re-pointed, restore attempt and removal notes, real broken-copy proofs; guard 114/114, 422 true checks. |
| fix pass 16 | 2026-12-22 | `37-fix-pass16.md`: control scan covers all 12 LICENSES files (LICENSES\models included), shorthand and continuation line refs checked and stale refs re-pointed, README shape requires recent Loop log rows, pass-15 claims corrected, lock proof both directions, interrupt bound stated honestly; guard 114/114, 422 true checks. |
