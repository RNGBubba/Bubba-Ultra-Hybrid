# Pass 119 — documents tell the truth (2026-12-27)

Date: 2026-12-27. Backup before edits: `backups/slot1/2026-12-27/pass119/` (backup rotated out in pass 127). Read-only on code: only `scripts/phase2_vault_check.py` was extended, with the new checks in `scripts/doc_truth_checks.py`; no website page files were edited. Local commit subject: `119: documents match the code`. Nothing pushed.

## Result in one look

- **Claims checked:** about **13,254** checks in six groups: 5,290 GamePlan line references (past-end scan), 2,619 non-audit report/vault line references (1,628 paired + 991 unpaired), 217 endpoint routes, 1,617 test-count lines scanned, 1,687 path-like tokens, 1,824 config-key/value candidates. Some groups overlap and include false positives (for example `/jspace/...` ellipsis routes), so this is a count of checks run, not unique claims.
- **Wrong claims fixed:** **97** individual wrong claims, grouped in **35** table rows below.
- **Vault check now catches this class:** yes. `report_line_refs_past_end` fails a GamePlan line reference past the end of the named file, and `doc_test_counts` fails a current doc test count that does not match the named script. Both were proved with synthetic failures and the fixed repo passes (`RESULT: PASS`, exit 0).
- **Full suite:** all 10 standard suites pass; `node --check website/app.js` exit 0; `phase2_vault_check.py` PASS. `website_commands_test.py` is still 45 of 46 (pre-existing pass 118 behavior change, not in the standard suite; code read-only, so not fixed here).

## Claims checked

| Group | How checked | Result |
|---|---|---|
| GamePlan line references | Every `file:line` in all 181 GamePlan notes, including audit and swarm notes; target resolved and range compared with target line count | 5,290 checked, 0 misses after fixes (4 past-EOF found and fixed, plus 18 stale workspace refs fixed by pass 118 during this pass) |
| Non-audit report/vault line references | Existing `report_line_refs` symbol/line pairing check | 1,628 paired + 991 unpaired checked, 0 misses after fixes (10 stale benchmark_service refs replaced with symbols) |
| Endpoint routes | Extracted 217 backticked `/api`, `/tools`, `/health` and similar routes and searched the live service scripts | 217 checked, 0 real missing (2 false positives are `/jspace/...` ellipsis text) |
| Test counts | Scanned 1,617 test-count lines; re-measured 25 test scripts live; new current-state checker re-checks script/count pairs in current docs | 25 scripts measured; final run checked 48 current pairs in 61 docs, all match; old dated counts kept as history and skipped |
| Paths and names | 1,687 path-like tokens (files, folders, scripts, tools) checked for existence against the repo; versions b13435 and v284, model files, wheel count, DLL and byte totals checked | True except the fixes below |
| Config keys, defaults and counts | 1,824 config-key/value candidates checked against `config/*.json`, `config/llama-swap.yaml`, website HTML/JS and service code | True for tabs (5 top-bar), settings sections (13 config sections + Services, Graph, Folders, Fine-tuner, Benchmarks), rule counts (33/14/11/12/5 + POSIX 128), finetune targets 8 and presets 7, benchmark tests 8 × 2 checks, 5 chat models, services defaults |
| "Done / passes / fixed / blocked" statements | Read current claims in START, README, vault notes and GamePlan reports 116–118 against live files and test runs | Stale pass 116/117 vault-check FAIL and PDF path claims superseded at the top of those reports; current statements pass |

### Measurements confirmed true

- Top bar in `website/index.html` / `website/app.js`: 5 tabs — 01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings. Overview is the landing panel. Folders, Fine-tuner and Benchmarks are inside Settings.
- `config/computer-scope-defaults.json`: 33 path rules, 14 command rules, 11 window rules, 12 user folders, 5 AV keywords. POSIX defaults: 128 rules (65 Linux, 51 macOS, 12 both; 121 BLOCK-ALL, 7 WARN; risk 108 critical, 19 high, 1 medium).
- `config/coding.json`: caps mostly 0 (no limit), `maxBodyBytes` 2147483648, `writeRouteTimeoutS` 3600, code read window 400, thinking default medium, acceptance ask.
- `config/finetune.json`: 8 targets, 7 context presets, context 4096–262144, RAM default/max 60.
- `config/website.json`: 5 chat models; services and FreeDive keys present as documented.
- `config/benchmark-tests.json`: 8 tests × 2 checks each.
- Tools: llama.cpp b13435 has 58 files / 846,131,318 bytes; llama-swap v284 has 92 files / 47,892,632 bytes; total 150 files / 894,023,950 bytes. FreeDive vendor: 35 wheels. Models: 8 files / 12,707,151,680 bytes.
- Live test counts: `do_not_touch_test.py` 327/327, `no_hardcoded_pc_test.py` 4/4, `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `coding_workspace_test.py` 128/128, `website_settings_v2_test.py` 35/35, `website_settings_test.py` 27/27, `notices_test.py` 16/16, `public_suites_test.py` 9/9, `walkthrough_fixes_test.py` 3/3, `coding_chat_test.py` 112/112, `coding_mission_test.py` 46/46, `website_theme_test.py` 38/38, `website_history_test.py` 44/44, `website_usage_test.py` 28/28, `website_agents_test.py` 22/22, `website_skills_test.py` 22/22, `website_concurrency_test.py` 16/16, `website_limits_test.py` 14/14, `website_reasoning_test.py` 13/13, `website_data_check_test.py` 6/6, `browser_service_test.py` 33/33, `website_mcp_test.py` 27/27, `freedive_runtime_test.py` 8/8.
- `logs/phase8-smoke.json`: 36/36 (vault notes previously said 35/35).

## Wrong claims fixed

Line numbers are the current line after edits. Each row's Count is the number of individual wrong claims in that row; the counts sum to 97.

| # | File | Line(s) | What it said | What is true | How checked | Count |
|---|---|---|---|---|---|---|
| 1 | `GamePlan/98-coding-workspace.md` | 37–55 | 18 refs to `scripts/coding_workspace.py` pointed at old lines | Refs now point at live lines (fixed by pass 118 commit `c1367f8` during this pass) | Vault check misses at pass start; pass 118 diff; final check passes | 18 |
| 2 | `GamePlan/Audit-freedive-code.md` | 170, 197, 210 | `README.md` refs read as project root README and point past its end | They mean `the FreeDive source folder\README.md` (the FreeDive source archive); qualified with that archive path and plain line wording | New GamePlan past-EOF check; `GamePlan/Audit-freedive-code.md` line 3 names the archive | 4 |
| 3 | `GamePlan/41-swarm-round18-b-tests-docs.md` | 92 | Probe text used `GamePlan\25-fix-pass10.md` line 9999 as a line ref | Rewritten as "line 9999 (past the end) with no symbol" | New past-EOF check | 1 |
| 4 | `GamePlan/89-closing-audit-code.md` | 46, 52, 54, 55 | 5 refs to `scripts/benchmark_service.py` stale against the live uncommitted code shift | Replaced with symbol names: `_diag_make_failed_row`, `_judge_ask`, `judge_diagnostic_run`, `Progress.add_checks`, `prog.finish` | `report_line_refs` misses against live repo; rerun passes | 5 |
| 5 | `GamePlan/90-closing-audit-integrity.md` | 90 | Ref line 3982 stale | Replaced with symbol `diagnostic_bench_state` | `report_line_refs` miss; rerun passes | 1 |
| 6 | `GamePlan/92-code-fix-pass.md` | 11, 12, 15 | 3 `benchmark_service.py` refs stale | Replaced with symbols `self_test_s2_items` / `self_test_s3_items`, `_diag_scorer_result` / `_diag_make_failed_row`, `RunProgress.seed_prior` | `report_line_refs` misses; rerun passes | 3 |
| 7 | `GamePlan/93-code-fix-pass-2.md` | 14 | Ref line 4428 stale for `_active.discard` | Replaced with symbol `_active.discard` | `report_line_refs` miss; rerun passes | 1 |
| 8 | `START.md` | 94 | "use the **Folders** tab" | Folders is **Settings > Folders** | Read `website/index.html` / `website/app.js` 5-tab layout | 1 |
| 9 | `START.md` | 132, 134 | "Try the 03 Coding tab"; "click **03 Coding**" | Coding is **02 Coding** | Same | 2 |
| 10 | `START.md` | 137 | Pass 98 numbering presented as current: Models 04, last 09 Benchmarks | Pass 111 set five tabs: 01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings | Same | 1 |
| 11 | `START.md` | 139–142 | "08 Fine-tuner and 09 Benchmarks tabs"; click 08 Fine-tuner; click 09 Benchmarks | Both are inside Settings | Same | 3 |
| 12 | `vault/Start Here.md` | 3, 89 | "current smoke 35/35" | `logs/phase8-smoke.json` is 36/36 | Read JSON log; old log notes are history | 2 |
| 13 | `vault/Start Here.md` | 51 | CUDA EULA PDF at `LICENSES/NVIDIA-CUDA-13.5-EULA.pdf` | PDF is at `tools\llama.cpp\b13435\NVIDIA-CUDA-13.5-EULA.pdf` | File exists at new path; old path absent | 1 |
| 14 | `vault/60 Website/Coding Workspace.md` | 5 | "03 Coding tab" | 02 Coding tab | Website HTML/JS tabs | 1 |
| 15 | `vault/60 Website/Coding Workspace.md` | 7–9 | Old "tab numbers moved by one" section as current | Replaced with pass 111 five-tab layout; old pass 98 layout kept as history | Website HTML/JS; pass 111 report | 1 |
| 16 | `vault/60 Website/Coding Workspace.md` | 15, 18, 165, 167, 171 | 5 mentions of 03 Coding | 02 Coding | Website HTML/JS | 5 |
| 17 | `vault/60 Website/Coding Workspace.md` | 144 | Workspace test 119 checks, chat test 108 checks | 128/128 and 112/112 now | Ran `coding_workspace_test.py` and `coding_chat_test.py` | 2 |
| 18 | `vault/60 Website/Token Limits and Resume.md` | 15 (two rows), 32 | 03 Coding; Agents editor tab 10 | 02 Coding; 04 Agents (tab 10 before pass 111) | Website HTML/JS tabs | 3 |
| 19 | `vault/90 Reference/Terms/Words List.md` | 217, 220, 234, 280, 290, 308, 335, 341, 347, 375, 386 | Nine page tabs; "Tab 10 Agents"; ten mentions of 03 Coding | Five page tabs; 04 Agents; 02 Coding | Website HTML/JS tabs | 11 |
| 20 | `vault/60 Website/Agent Hub.md` | 24, 35 | Two mentions of 03 Coding | 02 Coding | Website HTML/JS | 2 |
| 21 | `vault/60 Website/Built-in Browser.md` | 14, 24 | Two mentions of 03 Coding | 02 Coding | Website HTML/JS | 2 |
| 22 | `vault/60 Website/Agent Concurrency and Resource Guard.md` | 35 | One mention of 03 Coding | 02 Coding | Website HTML/JS | 1 |
| 23 | `vault/60 Website/FreeDive Computer Use.md` | 15, 59 | Two mentions of 03 Coding | 02 Coding | Website HTML/JS | 2 |
| 24 | `vault/60 Website/MCP Tool Servers.md` | 24 | One mention of 03 Coding | 02 Coding | Website HTML/JS | 1 |
| 25 | `vault/60 Website/Model Reasoning Levels.md` | 3, 21 | Two mentions of 03 Coding | 02 Coding | Website HTML/JS | 2 |
| 26 | `vault/60 Website/Skills.md` | 16, 19 | Two mentions of 03 Coding | 02 Coding | Website HTML/JS | 2 |
| 27 | `vault/85 Computer Use/Computer Use Scope and Stop.md` | 12, 37, 46 | 03 Coding; do_not_touch test 21/21 and 32/32 as current | 02 Coding; current count 327/327; old counts kept as pass 110b/110c history | Website HTML/JS; ran `do_not_touch_test.py` | 3 |
| 28 | `vault/20 Server and engine/Server and Ports.md` | 3, 35 | Website "now has nine tabs"; "the site has nine tabs" | Pass 98–110 layout had nine tabs; pass 111 has five top-bar tabs and Settings sections | Website HTML/JS; pass 111 report | 2 |
| 29 | `vault/Index.md` | 25, 28 | "07 Fine-tuner and 08 Benchmarks tabs"; part picker in 07 Fine-tuner | Sections inside Settings (old 07/08 tabs as history) | Website HTML/JS | 2 |
| 30 | `vault/60 Website/Fine-tuner and Benchmarks.md` | 3, 27, 49, 329 | Tab 07/Tab 08 as current; pass 116 vault-check FAIL and old `LICENSES/...` PDF path | Fine-tuner and Benchmarks are Settings sections; pass 116 FAIL and old PDF path are dated history (superseded note added; PDF path fixed in pass 117) | Website HTML/JS; `phase2_vault_check.py` PASS; live PDF path | 3 |
| 31 | `vault/70 Tests and benchmarks/Benchmarks.md` | 3, 1232 | "08/09 Benchmarks tab" as current; pass 116 vault-check FAIL and old PDF path | Benchmarks is inside Settings; pass 116 FAIL is dated history; PDF path is `tools/llama.cpp/b13435/...` | Same | 1 |
| 32 | `vault/60 Website/Chat Model Choice Votes Panels.md` | 143 | Old counts 108/108 chat and 35/35 theme; website_commands 46/46 PASS | Current 112/112 chat, 38/38 theme; website_commands re-run at pass 119 is 45 of 46 FAIL | Ran `coding_chat_test.py`, `website_theme_test.py`, `website_commands_test.py`; pass 103a line marked dated | 3 |
| 33 | `GamePlan/116-public-benchmark-coverage.md` | 3 (note over line 70) | Vault check FAIL on new licence PDF and `GamePlan/98` refs; old PDF path | Now PASS; PDF at `tools\llama.cpp\b13435\...`; refs fixed | Current vault check PASS; file exists | 2 |
| 34 | `GamePlan/117-cuda-and-openssl-licences.md` | 3 (note over lines 84, 89) | Vault check FAIL statements as current | Now PASS; refs fixed | Current vault check PASS | 2 |
| 35 | `GamePlan/README.md` | 80 | Vault check "FAIL only on other chats' in-flight files (new licence PDF...; `GamePlan/98...` refs)" | History now: PASS after pass 117 moved PDF and pass 118/119 fixed refs; loop log also lists pass 117–119 | Current vault check PASS; git log | 1 |

## Contradictions and supersession notes

| Contradiction | Older / newer | Resolution |
|---|---|---|
| Layout: nine tabs with 03 Coding, 07 Fine-tuner, 08/09 Benchmarks vs five top-bar tabs with 02 Coding and Settings sections | Passes 98–110 vs pass 111 onward; pass 111 is current | Current teaching notes now say five tabs; dated history kept in old sections. One-line current-navigation notes added at the top of `vault/60 Website/Fine-tuner and Benchmarks.md` and `vault/70 Tests and benchmarks/Benchmarks.md`; a note was added at the top of the dated layout section in `vault/20 Server and engine/Server and Ports.md`. `vault/60 Website/Trainer Website.md` already carries the pass 111 note from pass 118; its old 9-tab/10-tab sections are dated history. |
| Workspace/chat/theme/guard test counts: 119/108/35/21/32 vs 128/112/38/327/327 | Older pass reports vs current live scripts | Current notes updated; dated lines carry their pass number and are exempt in the new count check. |
| Vault check FAIL in pass 116/117 reports vs PASS now | Pass 116/117 vs pass 119 | One-line supersession notes added at the top of `GamePlan/116-public-benchmark-coverage.md`, `GamePlan/117-cuda-and-openssl-licences.md`, and in `GamePlan/README.md`; old text kept. |
| `website_commands_test.py` 46/46 PASS in pass 103a notes vs live 45 of 46 FAIL | Pass 103a vs pass 119; pass 118 changed unknown slash commands to send as a plain message while the old Node harness check expects no run | Cannot fix code/test in this pass (read-only code). The current note in `vault/60 Website/Chat Model Choice Votes Panels.md` now records both; this report records the failure. Not part of the 10-suite standard run. |
| "33 DLLs use Git LFS" in `README.md` and `START.md` vs `git lfs ls-files` showing 54 DLLs | The 33 is the llama.cpp/llama-swap program DLL count (b13435 + v284); `.gitattributes` `tools/**/*.dll` also puts the 21 FreeDive vendor DLLs in LFS, total 54 | Wording is true for the 33 program DLLs but can be read as all DLLs. Listed here as a wording contradiction, not changed in this docs-truth pass. |
| FreeDive code audit refs named `README.md` vs project root `README.md` | Audit line 3 names source archive `the FreeDive source folder`; refs meant that archive's README | Refs qualified in `GamePlan/Audit-freedive-code.md`; now no false project-README hit. |

## Vault check extension

- New module `scripts/doc_truth_checks.py`:
  - `report_line_refs_past_end_check`: scans **every** `GamePlan/*.md` (including audit and swarm notes), resolves each `file:line` reference, parses its ranges, and fails if line is below 1 or past the target file's last line. Unresolvable short names are skipped (the existing `report_line_refs` handles non-audit file-not-found).
  - `doc_test_counts_check`: current-state docs are root docs, vault notes (excluding `80 Work on the project/Logs/` and the dated `70 Tests and benchmarks/Benchmarks.md`), and the latest two numbered GamePlan reports. A line that names a known test script and writes `N/M` within 80 characters must match the measured count in `DOC_TEST_COUNTS`. Dated lines naming an older pass number (below the latest report number minus one) are skipped as history, as are lines saying old/was/were/history.
- `scripts/phase2_vault_check.py` was changed only in two existing lines (no line numbers shifted, so its old GamePlan line references stay valid): it imports the module and adds checks `report_line_refs_past_end` and `doc_test_counts`, with details saved in `logs/phase2-vault-check.json`.
- Synthetic self-test (`logs/check_selftest119.py`): a temp doc with a `scripts/tiny.py` reference to line 999 on a 2-line file produced 1 past-end miss (check failed as intended); a temp doc naming `scripts/notices_test.py` with a false 999-check total produced 1 count issue (check failed as intended).
- Final real run: `python -B scripts/phase2_vault_check.py` → `RESULT: PASS`, exit 0. `report_line_refs`: 1,628 paired + 991 unpaired checked, 0 misses. `report_line_refs_past_end`: 5,290 refs in 181 GamePlan docs, 0 misses. `doc_test_counts`: 48 counts checked, 0 issues (latest numbered report in the working tree is 120 from the concurrent pass 120 chat). All forbidden-name, drive-letter-restriction, control-character, wikilink and log-ref checks pass.

## Checks run

| Check | Result |
|---|---|
| `do_not_touch_test.py` | PASS 327/327 |
| `no_hardcoded_pc_test.py` | PASS 4/4 |
| `freedive_test.py` | PASS 14/14 |
| `computer_use_extras_test.py` | PASS 18/18 |
| `coding_workspace_test.py` | PASS 128/128 |
| `website_settings_v2_test.py` | PASS 35/35 |
| `website_settings_test.py` | PASS 27/27 |
| `notices_test.py` | PASS 16/16 |
| `walkthrough_fixes_test.py` | PASS 3/3 |
| `public_suites_test.py` | PASS 9/9 |
| `phase2_vault_check.py` | PASS, exit 0 |
| `node --check website/app.js` | exit 0 |
| `website_commands_test.py` (extra, not in standard suite) | 45 of 46 FAIL (`no_match_enter_no_run` old expectation; pass 118 behavior change; code read-only) |

## Ten worst wrong claims

1. `GamePlan/98-coding-workspace.md`: 18 line references to `scripts/coding_workspace.py` already stale at pass start (fixed by pass 118 commit `c1367f8` during this pass).
2. `GamePlan/Audit-freedive-code.md`: three lines of `README.md:...` references pointed at the project README and went past its end; they meant the FreeDive archive README.
3. `GamePlan/41-swarm-round18-b-tests-docs.md`: probe used a `GamePlan\25-fix-pass10.md` line 9999 out-of-range reference.
4. `GamePlan/89-closing-audit-code.md`: five `benchmark_service.py` line references did not match the live file and its moved symbols.
5. `GamePlan/90`, `92`, `93` audit reports: five more `benchmark_service.py` line references stale against the live shift (`diagnostic_bench_state`, self-test calls, scorer helper, `seed_prior`, `_active.discard`).
6. `START.md`: seven wrong current-navigation claims (Folders tab, 03 Coding, pass 98 tab numbers as current, 08 Fine-tuner / 09 Benchmarks tabs).
7. `vault/60 Website/Coding Workspace.md`, `vault/90 Reference/Terms/Words List.md` and eight other vault notes: many current lines still said 03 Coding, nine tabs, or Tab 10 Agents after pass 111 moved to five tabs with 02 Coding and 04 Agents.
8. `vault/60 Website/Fine-tuner and Benchmarks.md`, `vault/70 Tests and benchmarks/Benchmarks.md`, `vault/20 Server and engine/Server and Ports.md`, `vault/Index.md`: Fine-tuner/Benchmarks still described as top-bar tabs and nine-tab layout; stale pass 116 vault-check FAIL/old PDF path in the notes.
9. Test counts: current notes claimed workspace 119, chat 108, theme 35, do_not_touch 21/32; live counts are 128, 112, 38, 327. Also `Start Here.md` smoke 35/35 vs live 36/36.
10. `website_commands_test.py` 46/46 PASS claims vs live 45 of 46 FAIL after pass 118; docs now record the failure, code/test untouched because this pass is read-only on code. Plus stale `LICENSES/NVIDIA-CUDA-13.5-EULA.pdf` path and vault-check FAIL statements in passes 116/117 superseded by top notes.

## Files changed (docs and the vault checker only)

- Root: `START.md`
- Vault: `Start Here.md`, `Index.md`, `20 Server and engine/Server and Ports.md`, `60 Website/` notes (Agent Concurrency and Resource Guard, Agent Hub, Built-in Browser, Chat Model Choice Votes Panels, Coding Workspace, Fine-tuner and Benchmarks, FreeDive Computer Use, MCP Tool Servers, Model Reasoning Levels, Skills, Token Limits and Resume), `70 Tests and benchmarks/Benchmarks.md`, `85 Computer Use/Computer Use Scope and Stop.md`, `90 Reference/Words List.md`
- GamePlan: `README.md`, `116-public-benchmark-coverage.md`, `117-cuda-and-openssl-licences.md`, `41-swarm-round18-b-tests-docs.md`, `89-closing-audit-code.md`, `90-closing-audit-integrity.md`, `92-code-fix-pass.md`, `93-code-fix-pass-2.md`, `Audit-freedive-code.md`, and this report `119-docs-truth-audit.md`
- Vault check: `scripts/phase2_vault_check.py` (two-line hook), new `scripts/doc_truth_checks.py`

No report was deleted or renamed. No website page file was edited by this pass.
