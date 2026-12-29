# Pass 141d: final clean-copy release dry run and suggestion triage

Date: 2026-12-28. Base HEAD: `60da6c8036ac372f2d59c097f268e8343ed615ef` (`main`, not pushed). Two fresh clones on one local drive only (`<local clone folder>` with Git LFS, `<local clone folder>` with `GIT_LFS_SKIP_SMUDGE=1`); both deleted at the end. Work evidence was kept in a temp folder on E: and deleted. No product model was loaded, no GPU work ran, no training ran, nothing was pushed. The owner's live stack on ports 8080–8090 was not stopped, started or restarted.

**Verdict: NOT READY for publishing (open test gaps only, no product blocker found).** The clean clone starts with no models, serves the site on the dry-run ports, and stops clean. Earlier gaps G1–G11 and N1–N11 are closed, including history (N7), `launcher_check` in a clean clone (N8) and the `finetune_bench_test` port/service fix (N11). Three test gaps remain at this HEAD: **N12 (major)** `finetune_bench_test` fails 22 of 408 checks in a clean clone (2 stale external-URL checks after the required mcpHQ credit link was added in pass 138c; full-system readiness checks that need the author model files; some checks not diagnosed), **N13 (minor)** the pass 139/139b/140/141 test suites depend on local `logs/` browser evidence that is not shipped, and **N14 (minor)** `pass138b_test` fails 2 checks that read the real GGUF model files. Three small doc fixes were made in this pass (missing report lines in `GamePlan/README.md`, START feature summary, this report).

## 1. Backup and HEAD

- HEAD: `60da6c8036ac372f2d59c097f268e8343ed615ef`; branch `main`; 281 commits; untracked audit reports left untouched.
- Backup `python -B scripts/backup.py --label "pre-141d"`: **RESULT: PASS**; slot `backups/slot1/2026-12-28`; vault 71 files / 2,188,932 bytes, scripts 396 / 21,123,198, config 41 / 194,522, website 68 / 6,175,315, all trees match `True`; backup size **577 files / 29,700,674 bytes**; backups total after **253,577,464 bytes** (cap 400 GB).

## 2. Clone A (normal clone with Git LFS)

- Command: `git clone the project root <local clone folder>`; HEAD `60da6c8...`; `python -V` = 3.15.2.
- Tracked files **2,860**; present **2,860**; missing **0**.
- Git LFS: **54 listed, 54 real files, 0 pointer, 0 missing**. `cublasLt64_13.dll` = 499,102,832 bytes (`MZ`); `ggml-cuda.dll` = 218,644,480 bytes (`MZ`); `tools/freedive/vendor/python/python312.dll` = 6,945,272 bytes (`MZ`).
- Download dry runs (no network): `bash download-bubba.sh --dry-run` exit 0 and `download-bubba.cmd --dry-run` exit 0; both show `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 0`, `RESULT: PASS`. `scripts/test_download_scripts.py` **SUMMARY: PASS**.
- `git ls-files logs` = 0; `git ls-files BaseResearch` = 0; `benchmarks/data/` = 6 tracked files.
- Notice and licence files: `notices_test.py` **16 of 16 passed**; `tools/llama.cpp/b13435/LICENSE` SHA-256 starts `94f29bbed6a22c35`.

## 3. Clone B (clone without Git LFS)

- Command: `GIT_LFS_SKIP_SMUDGE=1 git clone the project root <local clone folder>`; HEAD `60da6c8...`.
- Git LFS: **54 listed, 0 real, 54 pointer files** (`cublasLt64_13.dll` starts `version https://git-lfs.github.com/spec/`).
- `python -B scripts/start_bubba.py --no-browser`: **exit 1**, no service started. Message: `[FAIL] some required tool files are Git LFS pointer files, not the real files. Fetch Git LFS with \`git lfs install\` and clone again, or use the release download (the release archives listed in START.md).`, then one line per affected file marked `(Git LFS pointer file, not the real file)`.

## 4. Guide steps (README/START, dry-run ports 18080–18090)

Clone A was shifted copy-only by +10000 in `scripts/service_guard.py` and `config/*.json` (`PORTS` 18080–18090, FreeDive candidates 18090–18092). No model was loaded.

| Step | Result |
| --- | --- |
| One-time generator `python -B scripts/phase3_slot_config.py` on a clone with no model files | **exit 1**: `Ornith model file does not exist: ...\models\Ornith-1.5-9B-Q4_K_M.gguf`, as START section 5 says; the site starts without running it because the shipped `config/llama-swap.yaml` uses relative paths. |
| Start with no model files `start_bubba.py --no-browser` | **exit 0**; `[note] model files are missing. The site still starts so you can open Add Model or Settings. Run download-bubba.cmd, or add your own GGUF in the Model list.`; `[ok]` memory 18084, J-Space 18087, graph 18088, website 18089, FreeDive 18090, llama-swap 18080. |
| Live HTTP checks | `/health` 200 `OK`; `/v1/models` 200 with the 7 chat ids; `/running` 200 `{"running":[]}`; site `/` 200; `/api/models` 200 `ok: true`; `/api/finetune/options` 200 with leak-guard status; `/api/llama-swap/status` 200 front door running; FreeDive `/health` 200 `runtime_ready: true`. |
| Stop `python -B scripts/stop_bubba.py` | **exit 0**; `[ok]` website, graph, J-Space, memory; `[skip]` FreeDive already stopped; llama-swap tree stopped; `Stop verified: ports 18080, 18084, 18085, 18086, 18087, 18088, 18089, 18090 are closed.` Port scan 18080–18092: all closed. |
| Live stack untouched | **PASS**: live ports 8080, 8084, 8087, 8088, 8089, 8090 stayed open throughout; no live-stack start, stop or restart was run. |

After the stack was stopped, the clone's port shift was reverted (`git checkout -- config scripts/service_guard.py`) solely to rerun `launcher_check.py` on the unshifted clean tree: **35 of 35 passed**.

## 5. Earlier gap IDs at this HEAD

| ID | Result | Evidence |
| --- | --- | --- |
| G1 `logs/` not in public set | **PASS** | `git ls-files logs` = 0; fresh clones have no `logs/` (created at runtime). |
| G2 `BaseResearch/` not in public set | **PASS** | `git ls-files BaseResearch` = 0; absent in clones. |
| G3 `benchmarks/data/` ships | **PASS** | 6 tracked files; clone `public_suites_test.py` 10 of 10 PASS. |
| G4 banned vendor names in shipped files | **PASS** | Clone `banned_names_scan_test.py` **1 of 1 PASS**: 2,860 tracked files, 2,603 text files scanned, 2,860 path names; 0 hits outside 3 allowlisted licence lines in 2 files; self-test PASS. |
| G5 author paths, profile name, drive rules (current tree) | **PASS** | Clone `phase2_vault_check.py` PASS: 67 notes, 547 public files, forbidden-name hits 0, drive-letter hits 0, control-character hits 0, unresolved wikilinks 0; `no_hardcoded_pc_test.py` **4 of 4**. |
| G6 FreeDive on 8090 in stop path and docs | **PASS** | README/START name FreeDive and 8090; `config/freedive.json` `portCandidates` = [8090, 8091, 8092]; stop log names FreeDive. |
| G7 README port wording matches code | **PASS** | Port map in `scripts/service_guard.py` 8080–8090; `config/paths.json` holds folders only; README/START name 8084, 8087, 8088, 8089, 8090. |
| G8 START explains Fine-tuner needs | **PASS** | START section 7 names `fetch_trainer_bases.py --targets ...`, `training\base\`, converters, `conversion\`, vision sample, `requirements.txt`, `trainingPython`; live `/api/finetune/options` answers. |
| G9 one Python minimum in docs | **PASS** | README, START, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `requirements.txt` all say 3.12 or newer; no 3.11. |
| G10 LFS count real and pointer warning | **PASS** | Clone A 54/54 real; Clone B 54/54 pointers and start refusal; README/START state 54 DLLs, 33 + 21 split, ZIP warning. |
| G11 no stale doc reference / clone vault check | **PASS** | Clone `phase2_vault_check.py` **RESULT: PASS**: vault notes 67, public files 547, log refs checked 1,868 missing 0, unresolved wikilinks 0. |
| N1 leak data wording and fetch step | **PASS** | START names `python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt`; live options answered. |
| N2 licence line endings under autocrlf | **PASS** | `notices_test.py` 16 of 16; llama.cpp LICENSE SHA-256 starts `94f29bbed6a22c35`. |
| N3 clone-safe fine-tune test | **FAIL (changed cause, N12)** | Clean clone, no services and no model files: `finetune_bench_test` 386 of 408 checks passed (22 failed; see N12). The old `UpstreamDown` service failure (N11) is gone: the suite completed with its own fake stubs on 18080–18090. |
| N4 stop port logging | **PASS** | Stop log prints `[ok]`/`[skip]` reasons, stops llama-swap tree, prints the real sorted port list, all copy ports closed. |
| N5 wording | **PASS** | README 77 lines, six `##` sections; `tools/` tracked count 2,307 in README and START matches `git ls-files tools` = 2,307 (150 llama.cpp plus llama-swap files). |
| N6 `.cmd` wrappers Python minimum | **PASS** | Both `.cmd` files check `sys.version_info >= (3, 12)` and print the plain 3.12 message. |
| N7 history owner-name leak | **PASS** | Clone `history_name_check.py`: HEAD 281 commits; raw objects 0 hits, paths 0, refs 0, pickaxe/textconv 0; **RESULT: PASS (5/5)**. |
| N8 `launcher_check` clean-clone failure | **PASS** | Unshifted clone `launcher_check.py` **35 of 35 passed**. |
| N9 stale tracked tools count | **PASS** | README line 30 and START line 43 both say 2,307; matches the tree. |
| N10 stale Stop wording in test | **PASS** | `kw68_header_button_and_confirm` passes. |
| N11 `finetune_bench_test` service/port dependency | **PASS (service part)** | Suite ran with no live services and its own fake stubs on 18080–18090; the old `UpstreamDown` abort is gone. Remaining failures are N12. |

## 6. Docs, README, vault and clean-clone suite results

| Check | Result |
| --- | --- |
| README 70–80 lines and six sections | **PASS**: 77 lines; sections 1 What BubbaAI is, 2 What you need, 3 Install, 4 Run, 5 Check it works, 6 Results, licence and links. |
| README/START links resolve | **PASS**: README 36 links, START 3 links, 0 missing. |
| README/START/vault describe passes 138–141c features | **PASS after START fix**: README lines 10–16 and vault notes (`Models and Endpoints`, `Bubba Modes and Stop`, `Agent Hub`, `Chat Model Choice Votes Panels`, `Coding Workspace`, `MCP Tool Servers`, `Skills`, `Settings`) cover serving fold, per-model context, Modes A–D as ids, Add/Delete agents, compact chat, MCP and Skills marketplaces; START got a plain feature summary in this pass. |
| `GamePlan/README.md` lists every report file | **PASS after fix**: 220 other `.md` report files, all named, including 138, 139, 139b, 140, 141, `Audit-LOOP2-recheck.md`, `Audit-LOOP2-recheck3.md` and this report; 80 lines, six `##` sections (pass 141b and 141c are doc-fix commits with no separate report). |
| `doc_truth_checks.py` (`doc_test_counts_check` and port table) | **PASS**: 63 docs, 33 counts checked, 0 issues, latest report 141; 8089/8090 rows match. Note: its `finetune_bench_test.py` map value is 437/437 while the clean clone run reports 408 checks (see N12). |
| `no_hardcoded_pc_test.py` | **PASS 4 of 4**. |
| `banned_names_scan_test.py` | **PASS 1 of 1**. |
| `phase2_vault_check.py` | **PASS**. |
| `public_suites_test.py` | **PASS 10 of 10**. |
| `test_download_scripts.py` | **SUMMARY: PASS**. |
| `notices_test.py` | **16 of 16**. |
| `website_settings_test.py` | **27 of 27**. |
| `website_settings_v2_test.py` | **44 of 44**. |
| `website_commands_test.py` | **51 of 51**. |
| `walkthrough_fixes_test.py` | **18 of 18**. |
| `coding_workspace_test.py` | **128 of 128**. |
| `website_agents_test.py` | **28 of 28**. |
| `website_theme_v2_test.py` | **44 of 44**. |
| `modes_test.py` | **37 of 37**. |
| `model_sources_test.py` | **63 of 63**. |
| `front_door_swap_test.py` | **41 of 41**. |
| `website_usage_test.py` | **28 of 28**. |
| `website_mcp_test.py` | **27 of 27**. |
| `website_skills_test.py` | **22 of 22**. |
| `coding_mission_test.py` | **46 of 46**. |
| `freedive_test.py` | **14 of 14**. |
| `computer_use_extras_test.py` | **18 of 18**. |
| `stop_tool_cancel_test.py` | **6 of 6**. |
| `website_concurrency_test.py` | **17 of 17**. |
| `website_history_test.py` | **44 of 44**. |
| `launcher_check.py` (unshifted clone) | **35 of 35**. |
| `pass138b_test.py` | **49 of 51** in clean clone; 2 failures need real GGUF model files (N14). |
| `pass138c_test.py` | **52 of 52**. |
| `pass139_test.py` | **27 of 44** before QA evidence; **44 of 44** after running `qa_139_coding_browser.py --tag after --extras` (N13). |
| `pass139b_test.py` | **3 of 7** before QA evidence; **7 of 7** after `qa_139b_mcp_market.py` (N13). |
| `pass140_test.py` | **21 of 25** before QA evidence; **25 of 25** after `qa_140_browser.py` (N13). |
| `pass141_test.py` | **27 of 33** before QA evidence; **33 of 33** after `qa_141_browser.py` (N13). |
| `finetune_bench_test.py` | **386 of 408** in clean clone (22 failed; N12). |
| `node --check website/app.js` and `python -m py_compile` | Not rerun in this pass (no code file changed); pass 141 and 141c runs recorded them PASS. |

## 7. Fixes made in this pass

No code file changed. Only doc text and report lines:

- `GamePlan/README.md` line 11: added the missing report names `138-front-door-swap.md`, `139-qol-fixes.md`, `139b-mcp-market-fix.md`, `140-model-ids-and-modes.md`, `141-agents-and-compact-chat.md`, `Audit-LOOP2-recheck.md`, `Audit-LOOP2-recheck3.md`, and `141d-final-dryrun.md`.
- `GamePlan/README.md` loop log: added one row each for reports 138, 139, 139b, 140, 141 and 141d; merged older grouped loop-log rows (passes 48–52; 53–55; 56–61; 71–74; 75–77) without losing a report name, and kept rows for fix passes 17, 18 and 19, so the file stays at 80 lines and six sections.
- `START.md`: added the subsection "What the site now has (passes 138 to 141c)" under the Coding tab steps, with plain bullets for the compact Chat/Coding composer, serving fold, per-model context and swap ids, Modes A–D as model ids, Add/Delete agents, and the MCP and Skills marketplaces.
- `GamePlan/141d-final-dryrun.md`: this report.

## 8. New gaps found (not fixed: test code changes)

| ID | Severity | Gap and evidence |
| --- | --- | --- |
| **N12** | **major (test)** | **`finetune_bench_test` is not green at this HEAD.** Clean clone with no services and no model files: **386 of 408** checks passed, 22 failed. Two failures are stale assertions: `no_external_urls_in_site` and `p97_js_and_css_wire_votes_panels_and_history` call `site_external_urls` on the site files and fail because pass 138c added the required mcpHQ credit link `https://github.com/mcpHQ/awesome-mcp-servers` in `website/index.html` (the mcpHQ licence requires the link and credit). The full-system checks (`bm_full_options_modes_and_stack`, `bm_full_dry_saved_and_sample_data`, `bm_full_dry_single_mode_own_folder`, `bm_full_router_real_rules_and_no_slot_modes`, `bm_full_options_per_mode_readiness`, `bm_full_real_fake_stack_all_modes`, `bm_full_real_single_mode_record`, `bm_full_api_dry_run_saved_own_folder`, and five `bp71_*` checks) expect per-mode readiness with the author model files present, which a clean clone has not. `ft62_config_memory_service_commands` and `fd67_default_launcher_command` failed only because of the dry-run port shift in this clone. `sa73_page_serving_box_markup_and_js`, `pb86_no_exception`, `pb92_no_exception` and `pb93_no_exception` also failed; their exact cause was not isolated in this pass. Its `doc_truth_checks` count in the code map is 437, but this run reports 408 checks. Fix: allow the one mcpHQ credit URL (or ignore links the licence requires), mark model-file-dependent checks as skipped on a clone without models (as S7 already does for the tokenizer), and re-check the four undiagnosed checks. |
| **N13** | **minor (test)** | **Browser QA tests depend on local `logs/` evidence.** `pass139_test`, `pass139b_test`, `pass140_test` and `pass141_test` read saved browser JSON and screenshots under `logs/`, which is not shipped. In a clean clone they fail (27 of 44, 3 of 7, 21 of 25, 27 of 33) until the retained QA scripts are run; after running the scripts they pass (44 of 44 with `--extras`, 7 of 7, 25 of 25, 33 of 33). Fix: let each test run its QA script when the evidence is absent, or skip those checks with a plain reason in a clone. |
| **N14** | **minor (test)** | **`pass138b_test` needs real model files for 2 checks.** Clean clone without the author GGUFs: 49 of 51 passed; `gguf_metadata_real_model_context` and `shipped_front_model_scan_reads_config_and_gguf` fail (the second falls back to the shipped config value 32768). Fix: skip those 2 checks with a plain reason when the model files are absent. |

## 9. Suggestion triage (read-only; no suggestion implemented)

Sources: the 15 suggestions in `GamePlan/Audit-SWARM-1-code.md`, the 3 in `GamePlan/Audit-132-themes.md`, the suggestions in the LOOP2 audits (`Audit-LOOP2-code.md` 2, `Audit-LOOP2-userwalk.md` 3, `Audit-LOOP2-recheck3.md` 2; `Audit-LOOP2-docstruth.md` and `Audit-LOOP2-recheck.md` list none).

| Source / # | Suggestion | Decision | Reason |
| --- | --- | --- | --- |
| SWARM-1 1 | Make `agents.md` text reach the model (B1) | **Drop (done)** | Pass 133 closed B1; the LOOP2 code audit confirms the agent prompt text is prepended in chat and coding. |
| SWARM-1 2 | Agent Hub chat persistence and history isolation, Stop (M1, M7) | **Drop (done)** | Pass 133 added a stable `agent-<id>` chat id, hides agent chats from Chat history/defaults, and added Stop. |
| SWARM-1 3 | Stream Chat replies and add real Stop (M3, M4) | **Drop (done)** | Chat now has a streaming route and a server-side Stop with partial-text keep (passes 131b/132; LOOP2 code claims verified). |
| SWARM-1 4 | Surface project file approvals in Chat (M2) | **Drop (done)** | Pass 133 added the Chat approval picker and Keep/Undo footer for project changes. |
| SWARM-1 5 | Server-side cancel for Coding chat (M6) | **Drop (done)** | Coding Stop now posts the server stop route, waits for the turn to end and file writes check the cancel token before, between chunks and before swap. |
| SWARM-1 6 | Clean up FreeDive Settings rows (M5) | **Drop (done)** | Pass 133 removed `enabledDefault` and `orchestratorHook`; `maxTurns` is read by the FreeDive helpers, and FreeDive still starts off. |
| SWARM-1 7 | Retry on the last reply (m2) | **Defer** | Useful small Chat/Coding button, not a release blocker; needs a client handler and test. |
| SWARM-1 8 | Optional temperature/seed per chat (m1) | **Defer** | Reasonable control for local models; changes request payload and prefs, so do it as its own small pass. |
| SWARM-1 9 | Chat attachments or a text-only note (m4) | **Drop (done)** | The offered alternative is in place: the composer states "Chat is text-only; use Coding for file context." |
| SWARM-1 10 | Diagnostics Refresh button (m3) | **Drop (done)** | `#dg-refresh` exists and is wired (pass 133; LOOP2 code mark). |
| SWARM-1 11 | Turn string-only UI checks into behavior tests (m5) | **Defer** | Broad harness work; the specific agents.md prompt assertion exists, the rest is a larger test refactor. |
| SWARM-1 12 | Add chat export (JSON/Markdown) | **Defer** | Nice local-data feature; no release need and no current test contract. |
| SWARM-1 13 | Pending-changes hint for a linked project in Chat | **Defer** | Project changes now show inline Keep/Undo in Chat, so the hint is only extra polish. |
| SWARM-1 14 | Normalize Agent Hub chat history limits | **Defer** | Minor consistency between tabs; server `max_history` is read by the site, worth checking in one small pass. |
| SWARM-1 15 | "Stop running turns" hint in Chat after a reload | **Defer** | Edge case after page reload; not needed for release. |
| 132-themes 1 | Remove dead code (`COLLOR_CHOICES`, empty `if: pass`, `include_errors`) | **Defer** | Cosmetic cleanup; no behavior risk and low value now. The three quoted leftovers were not present in the current `theme_store.py` grep. |
| 132-themes 2 | Bounded content-addressed CSS cache with reference check | **Defer** | Cache pruning exists after pass 132c; quota counting of cache files is only an edge case (see LOOP2 code 13). |
| 132-themes 3 | One rule and wording for asset uploads | **Drop (done)** | Pass 132c made the editor state that uploads save at once and Revert keeps the uploaded asset; docs agree. |
| LOOP2-code 12 | Top bar System/Light/Dark updates saved active mode | **Drop (done)** | Pass 134 made the top bar call `themeApplyActive` and POST `/api/themes/active`; LOOP2 recheck U4 is closed. |
| LOOP2-code 13 | Upload quota ignores manifest growth; cache CSS counted in quota | **Defer** | Marginal bytes at the quota edge; only worth fixing with the cache change (132-themes 2). |
| LOOP2-userwalk 17 | First-run checklist on the landing page | **Defer** | Helpful onboarding but not needed for release; README/START already give the order. |
| LOOP2-userwalk 18 | Show generator command in Settings for generated config values | **Drop (done)** | Pass 134 runs the rebuild command after save and shows the restart/rebuild hint and badge on rows. |
| LOOP2-userwalk 19 | One wording for mode/theme terms across overview and pickers | **Defer** | Copy polish; pass 140 changed mode ids and names, so check all screens together in one later pass. |
| LOOP2-recheck3 S1 | Match full allowlisted line text, not a single invariant word | **Drop (done)** | Pass 134c changed the banned-name allowlist to full-line hash matching. |
| LOOP2-recheck3 S2 | Add inline correction pointer in `134-loop2-fixes.md` item 5 | **Drop (done)** | Pass 134c added the inline correction pointer. |
| LOOP2-userwalk minor 16 / SWARM-2 16 (same area) | Chat linked-project change visibility | **Drop (done)** | Covered by pass 133 M2 Keep/Undo in Chat. |

## 10. Cleanup and verdict

- Both clones and the local scratch folder were deleted after recording results; copy ports 18080–18092 stayed closed; the live stack ports stayed as found (untouched).
- **Verdict: NOT READY** for publishing on test gaps alone: N12 (major, `finetune_bench_test` 386 of 408 in a clean clone, including 2 stale external-URL checks caused by the required mcpHQ credit link), N13 (minor, four browser QA suites need local `logs/` evidence) and N14 (minor, two GGUF checks need real model files). All gap IDs G1–G11 and N1–N11 are PASS. No code change is needed for the site itself; the next pass should fix those test checks.
