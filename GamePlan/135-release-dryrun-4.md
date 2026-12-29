# Pass 135: final clean-copy release dry run (round 4)

Date: 2026-12-28. Base HEAD: `c56fea2ece49d68fb4296fb270a84f41b7bf7cb7` (pass 134c, branch `main`, not pushed). Two fresh clones on one local drive only (`<local clone folder>` with Git LFS, `<local clone folder>` with `GIT_LFS_SKIP_SMUDGE=1`); both deleted at the end. No product model was loaded, no GPU work ran, no training ran, nothing was pushed. Evidence copy: `logs/135-release-dryrun/`.

**Verdict: NOT READY for publishing.** The clean clone works as a stranger can follow README and START, and pass 134's blocker holds. Three open gaps remain: **N7 (blocker)** the owner's first name is in git history (one own-file commit), **N8 (major)** `launcher_check` fails 3 of 35 checks in a clean clone without the official benchmark data, and **N11 (major)** `finetune_bench_test` fails in a clean clone when the tool services are not running (and talks to fixed ports when they are). Two small faults found and fixed in this pass: **N9** (stale tracked tools count in README and START) and **N10** (stale "Kill website" wording in one test).

## 1. Backup and HEAD

- HEAD: `c56fea2ece49d68fb4296fb270a84f41b7bf7cb7`; branch `main`; untracked round-2 audit reports left untouched.
- Backup `python -B scripts/backup.py --label "pre-135"`: **RESULT: PASS**; slot `backups/slot1/2026-12-28`; vault, scripts, config and website trees match `True`; backup size **536 files / 24,518,588 bytes**; backups total after **248,393,764 bytes** (cap 400 GB, 429,248,335,836 bytes left).

## 2. Clone A (normal clone with Git LFS)

- Command: `git clone the project root <local clone folder>`; HEAD `c56fea2...`.
- Tracked files **2,832**; present on disk **2,832**; missing **0**.
- Git LFS: **54 listed, 54 real files, 0 pointer text, 0 missing** (33 under `tools/llama.cpp/b13435/`, 21 under `tools/freedive/vendor/`). `cublasLt64_13.dll` = 499,102,832 bytes (starts `MZ`); `ggml-cuda.dll` = 218,644,480 bytes; `tools/freedive/vendor/python/python312.dll` = 6,945,272 bytes.
- Download launchers: `bash download-bubba.sh --dry-run` exit 0 and `download-bubba.cmd --dry-run` exit 0; both show all 8 files `PENDING`, `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 0`, `RESULT: PASS`; no network. `scripts/test_download_scripts.py` **SUMMARY: PASS** (both `.sh` and `.cmd` cases: free-space stop, full download, skip complete, resume `.part`, SHA-256 mismatch, HTTP 404).
- Start/Stop wrappers: `Start-Bubba.cmd` / `Stop-Bubba.cmd` checks in `launcher_check` pass (`start_cmd_calls_start_script`, `stop_cmd_calls_stop_script`, `install_docs_are_consistent`); both say Python 3.12 or newer. Two unexpected failures in that suite are N8 below.
- `python -V` = 3.15.2.

## 3. Clone B (clone without Git LFS)

- Command: `GIT_LFS_SKIP_SMUDGE=1 git clone the project root <local clone folder>`; HEAD `c56fea2...`.
- Git LFS: **54 listed, 0 real files, 54 pointer files** (for example `tools/llama.cpp/b13435/cublasLt64_13.dll` starts `version https://git-lfs.github.com/spec/v1`).
- `python -B scripts/start_bubba.py --no-browser` in clone B: **exit 1**, no service started, no port open in 18080–18090. Message:
  - `[FAIL] some required tool files are Git LFS pointer files, not the real files. Fetch Git LFS with \`git lfs install\` and clone again, or use the release download (the release archives listed in START.md).`
  - Then one line per affected file, each marked `(Git LFS pointer file, not the real file)` (54 tool-library lines).
- The site does not start and does not pretend to work. Pass 134's blocker is proved fixed.

## 4. Guide steps (README/START, dry-run ports 18080–18090)

Clone A was shifted copy-only by +10000 in `scripts/service_guard.py` and `config/*.json` (`PORTS` 18080–18090, FreeDive candidates 18090–18092), with `idleStopS` raised for the stop step. No model was loaded.

| Step | Result | Evidence |
| --- | --- | --- |
| Python check and tools step | PASS: Python 3.15.2; 54 real DLLs; sizes match START | `static_checks.out`, clone checks |
| Section 4 download scripts `--dry-run` (both) | PASS: 8 `PENDING`, 12,707,151,680 bytes, `RESULT: PASS` | `dl-sh.out`, `dl-cmd.out` |
| Section 5 one-time generator `python -B scripts/phase3_slot_config.py` | PASS: exit 0, `config is valid: 7 model(s), 0 peer(s); validate_exit 0` | `generator.out` (in transcript) |
| Section 6 start with **no model files** (`start_bubba.py --no-browser`) | PASS: exit 0; `[note] model files are missing. The site still starts...`; `[ok]` for memory 18084, J-Space 18087, graph 18088, website 18089, FreeDive 18090, llama-swap 18080 (in that order) | `start-bubba.out`, `start-bubba-2.out` |
| Empty state leads to Add Model | PASS: served `website/app.js` has `Add Model...` option and empty-state lines "No model is installed yet. Press Add Model in the Model list to add a GGUF file, or run download-bubba.cmd, then start again." and "No local GGUF models added yet. Use Add Model at the bottom of a Model picker." `/api/models` returns `ok: true`, llama-swap online with health `OK`; `/running` is `{"running":[]}` | live HTTP checks in transcript |
| llama-swap `/health`, `/v1/models` | PASS: `/health` plain `OK`; `/v1/models` lists the 5 chat IDs | live HTTP checks |
| Section 7 stop `python -B scripts/stop_bubba.py` | PASS: exit 0; shutdown for website, graph, J-Space, memory (`[ok]`), FreeDive `[skip] ... already stopped (process is gone)`, llama-swap tree stopped; `Stop verified: ports 18080, 18084, 18085, 18086, 18087, 18088, 18089, 18090 are closed.` Port scan 18080–18090: all closed. | `stop-bubba.out`, `stop-bubba-2.out` |
| No live-stack touch | PASS for the final runs: all stack start/stop and suite reruns used 18080–18090 only. (The first unshifted suite pass did probe fixed port 8084 before the shift; recorded under N11, live stack data untouched.) | `start-bubba.out`, `stop-bubba.out` |

Notes for a stranger with no models:

- `download-bubba.cmd --dry-run` from Git Bash needed its full path and closed stdin (its `pause` waits when stdin is open); from `cmd.exe` in the folder per START it behaves as written. `.sh` dry run works directly.
- Generator stops with `slot model file does not exist` until the 8 model files are in `models\` (not tested by deleting them; START says so). A clone with no models starts without running the generator because the shipped `config/llama-swap.yaml` uses relative paths.

## 5. Earlier gap IDs (pass 126/128/130 list) at this HEAD

| ID | Result | Evidence (clone) |
| --- | --- | --- |
| G1 `logs/` not in the public set | **PASS** | `git ls-files logs` = 0; no `logs/` in a fresh clone (`logs/` appears only at runtime because the launcher creates it: clone B got an empty one from the refusal import). README/START list it as left out. |
| G2 `BaseResearch/` not in the public set | **PASS** | `git ls-files BaseResearch` = 0; folder absent in both clones; docs list it. |
| G3 `benchmarks/data/` ships and Quick samples load | **PASS** | 6 tracked files under `benchmarks/data/`; clone `public_suites_test.py` **10/10 PASS** (includes the banned-name scan). |
| G4 banned vendor names in our own shipped files | **PASS** | Clone `banned_names_scan_test.py` **1/1 PASS**: 2,832 tracked files, 2,575 text files scanned, 2,832 path names checked; 0 hits outside 3 allowlisted licence lines in 2 files (`THIRD-PARTY-NOTICES.md` lines 51 and 252, and one vendor MCP LICENSE line); self-test PASS. |
| G5 author paths, profile name, drive rules | **PASS (current tree)** | Clone `phase2_vault_check.py` **PASS 17/17**: 67 vault notes, 517 public files scanned, forbidden-name hits 0, drive-letter restriction hits 0, control-character hits 0, unresolved wikilinks 0; `no_hardcoded_pc_test.py` **4/4**. History leak is N7. |
| G6 FreeDive on 8090 in stop path and docs | **PASS** | README and START name FreeDive/8090; `config/freedive.json` `portCandidates` = [8090, 8091, 8092]; stop log shows the FreeDive step and all copy ports closed. |
| G7 README port wording matches code | **PASS** | README says folders come from `config/paths.json` and the port map is fixed in `scripts/service_guard.py`; `config/paths.json` holds folders only; `service_guard.py` `PORTS` = 8080–8090; README/START name 8084, 8087, 8088, 8089, 8090. |
| G8 START explains what the Fine-tuner needs | **PASS** | START section 7 names `scripts/fetch_trainer_bases.py --targets ...`, `training\base\`, the two converters plus `conversion\` into `training\llama.cpp\`, the vision sample, `requirements.txt` and `trainingPython`. Live `/api/finetune/options` returned `ok: true`, `leak_guard.ready: false` with the fetch command, and `test_download_scripts`/fine-tune clone checks show the guard message. |
| G9 one Python minimum in docs | **PASS** | README, START, `Start-Bubba.cmd` and `Stop-Bubba.cmd` all contain "3.12" and no "3.11"; `requirements.txt` and the Python Requirements note say 3.12. |
| G10 LFS count real and ZIP pointer warning present | **PASS** | Clone A 54/54 real; Clone B 54/54 pointers and refusal (section 3); README and START state 54 DLLs, the 33 + 21 split and the ZIP pointer-file warning with `git lfs install` / `git clone`. |
| G11 no stale doc reference / vault check in a clone | **PASS** | Clone `phase2_vault_check.py` **RESULT: PASS (17/17)**: 1,845 log refs checked, 1,843 local-only, 0 missing; 0 unresolved wikilinks; report line refs and past-end checks pass; `report_backup_paths` pass. |
| N1 leak data wording and fetch step | **PASS** | START line 147 has `python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt`; live `/api/finetune/options` leak_guard: `ready: false`, 7 missing sources, `only_command` equals that command, plain message; dataset POST refused with the same command (repro of N8). |
| N2 licence line endings under `core.autocrlf=true` | **PASS** | Clone `core.autocrlf` = true; 30 own licence/notice files are byte-identical to HEAD blobs; `tools/llama.cpp/b13435/LICENSE` = 1,078 bytes, SHA-256 starts `94f29bbed6a22c35`; `notices_test.py` **16/16 PASS**. |
| N3 clone-safe fine-tune test | **FAIL** | Clean clone with no services running: `finetune_bench_test` **247/251 FAIL** (raises `UpstreamDown: memory service is not running` from the sa73 chat check). With the dry-run stack up: **402/405 FAIL** (two are my +10000 shift artifacts: `ft62_config_memory_service_commands` expects `memory_service_port` 8084 and `fd67_default_launcher_command` expects port 8080; the third, `kw68_header_button_and_confirm`, is the real stale-test gap N10). So the suite is not clean-clone safe without running services; see N11. |
| N4 stop port logging | **PASS** | `stop_bubba.py` logged `[ok]` for website, graph, J-Space, memory; `[skip]` with reason for FreeDive; `[stop] ... llama-swap pid ... and its child tree stopped`; prints the real sorted copy port list; `phase9_stop_ownership_test.py` **RESULT: PASS**; all copy ports closed. |
| N5 wording | **PASS** | README **76 lines**, 6 `##` sections; names `tools/freedive/vendor/install-offline.cmd`; says `tools/` holds 2,307 tracked files after N9 fix with 150 llama.cpp plus llama-swap files; design note has no missing script (`eval_trainer_target` count 0). |
| N6 `.cmd` wrappers Python minimum | **PASS** | `Start-Bubba.cmd` and `Stop-Bubba.cmd` both say "Python 3.12 or newer"; no "3.11" in either file. |

## 6. Required fresh-user and docs checks (clone)

| Check | Result | Evidence |
| --- | --- | --- |
| README 70–80 lines and six sections | **PASS** | 76 lines; sections: 1 What BubbaAI is, 2 What you need, 3 Install, 4 Run, 5 Check it works, 6 Results, licence and links. |
| README/START links resolve | **PASS** | 36 relative links checked across README and START; 0 broken. |
| START steps in order | **PASS** | START section 6 order: memory 8084, J-Space 8087, graph 8088, website 8089, FreeDive 8090, llama-swap 8080; observed start output matches. |
| Port map vs `scripts/service_guard.py` | **PASS** | PORTS: llama_swap 8080, model_4b 8081, slot 8082, ornith 8083, memory 8084, memory_embed 8085, memory_rerank 8086, jspace 8087, graph 8088, website 8089, freedive 8090; FreeDive candidates 8090–8092; `Server and Ports` has rows for 8084, 8087, 8088, 8089, 8090. |
| Download script dry run (no network) | **PASS** | Both scripts exit 0, 8 `PENDING`, total 12,707,151,680, `RESULT: PASS`; `.sh` rows/sizes/hashes match the START table (8 rows). |
| No hard-coded drive letters | **PASS** | `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `download-bubba.cmd`, `download-bubba.sh`: 0 drive-letter path hits; `no_hardcoded_pc_test.py` 4/4. |
| C: deny rule absent from shipped scripts | **PASS** | Clone vault check `c_ban_hit_count` = 0; own scripts/config scan finds only 2 fixture strings in `scripts/do_not_touch_test.py` (test commands using `C:\Program Files`, not a deny rule). |
| `llama-swap.yaml` path handling | **PASS** | Shipped `config/llama-swap.yaml` has relative `models/...` paths and no absolute drive paths; `phase3_slot_config.py` rewrote paths for the clone folder and validated with `llama-swap.exe -validate` (exit 0, 7 model(s), 0 peer(s)); launcher reads folders from `config/paths.json`. |
| Licence and notice files present | **PASS** | LICENSE, NOTICE, MODEL-LICENCES.md, THIRD-PARTY-NOTICES.md, `LICENSES/` README + models README + FreeDive + llama.cpp + llama-swap + CUDA note, tool LICENSE files, CUDA EULA PDF, `install-offline.cmd` all present; 30 own licence/notice files equal HEAD; `notices_test` 16/16. |
| Vault present in clone | **PASS** | 67 notes; wikilinks resolve; `phase2_vault_check.py` PASS. |
| `GamePlan/README.md` lists reports | **PASS** | In the tracked clone: 203 report files, 0 not named; 80 lines, 6 sections. After this pass: 135 report named in the new Loop log row, README kept inside 50–80 lines. |
| `Server and Ports` matches code | **PASS** | Rows for 8084, 8087, 8088, 8089, 8090 match PORTS and FreeDive candidates; vault check `server_ports_table` True. |
| Words List matches theme v2 schema and mode names | **PASS** | Code: `theme_store` VERSION 2, 80 roles, 11 groups, builtins system/light/dark/sepia/midnight/contrast; `modes` A Quick, B Standard (default), C Deep, D Max, fallback D-C-B-A. Words List states 80 roles in 11 groups, all six built-ins, all four mode names, fallback and default B. |
| No banned product name or owner first name in shipped tree | **PASS** | Clone `banned_names_scan_test.py` 1/1 PASS (0 hits, 3 allowlisted licence lines). History is N7. |
| Commit author in clone | **PASS** | Latest commit author/committer `MrBubba <mrbubba@localhost>`; all commit identities in history are only `MrBubba` / `mrbubba@localhost`. (Clone local git config inherits this PC's global `RNGBubba`; clone has no local user.name, so commits made there need `git config user.name MrBubba`.) |
| Whole history has no owner first name | **FAIL (N7)** | Full-history scan with the scanner's SHA-256 word hash: commit messages 0 hits, object paths 0 hits, but `git log --all -p` text has 6 added lines in 4 files: **own file** `GamePlan/110d-guard-security-review.md` in commit `542b0de` says "Reviewer: <owner first name> (independent, read-only)" (HEAD fixed it to "independent reviewer"; old commit still in history); plus upstream third-party files in history (the NVIDIA CUDA EULA PDF text and two `tools/freedive/vendor/` metadata files carry the name as upstream author lines, kept for licence integrity). |

## 7. Suite counts in the clean clone

Run inside clone A with `TMP/TEMP` on the project drive; evidence in `logs/135-release-dryrun/clone-suite/`. Stack was stopped during the first pass; fine-tune was rerun with the dry-run stack up (18080–18090) and stopped afterwards.

| Suite | Result |
| --- | --- |
| `public_suites_test.py` | **PASS 10/10** |
| `banned_names_scan_test.py` | **PASS 1/1** (2,832 tracked, 2,575 text, 3 allowlisted lines in 2 files) |
| `do_not_touch_test.py` | **PASS 327/327** |
| `phase2_vault_check.py` | **PASS 17/17** (67 notes, 517 public files, 1,845 log refs, 0 missing, 0 banned/owner/drive/control hits) |
| `launcher_check` | **FAIL 32/35** (clean clone; N8: `worker_started_before_stop`, `stop_stops_finetune_worker_cleanly`, `website_shutdown_log_names_finetune_stop`; all other 32 pass) |
| `no_hardcoded_pc_test.py` | **PASS 4/4** |
| `notices_test.py` | **PASS 16/16** |
| `walkthrough_fixes_test.py` | **PASS 18/18** |
| `website_commands_test.py` | **PASS 51/51** |
| `website_settings_v2_test.py` | **PASS 44/44** |
| `website_settings_test.py` | **PASS 25/25** |
| `coding_workspace_test.py` | **PASS 128/128** |
| `computer_use_extras_test.py` | **PASS 18/18** |
| `freedive_test.py` | **PASS 14/14** |
| `public_bench_controls_test.py` | **PASS 10/10** |
| `phase9_stop_ownership_test.py` | **PASS** |
| `finetune_bench_test` (no services running) | **FAIL 247/251** (sa73 chat raises UpstreamDown on missing tool services; N11) |
| `finetune_bench_test` (dry-run stack up, shifted ports) | **FAIL 402/405** (N10 stale wording now fixed; `ft62_config_memory_service_commands` and `fd67_default_launcher_command` are +10000 shift artifacts: config `memory_service_port` = 18084, argv port 18080) |
| `test_download_scripts.py` | **SUMMARY: PASS** |
| `node --check website/app.js` | exit 0 |
| `python -B -m py_compile scripts/*.py` | exit 0 |

Ports 18080–18090 were closed after every start/stop and after the final stack stop; no test stub was left running.

## 8. New gaps found

| ID | Severity | Status | Gap and evidence |
| --- | --- | --- | --- |
| **N7** | **blocker** | OPEN (needs history rewrite) | **Owner first name is in git history.** Current tree is clean (banned scan PASS; `GamePlan/110d-guard-security-review.md` at HEAD says "independent reviewer"), but commit `542b0de` added the file with the owner's first name in the reviewer line. Upstream third-party files in history (CUDA EULA PDF text, two FreeDive vendor metadata files) also contain the word as upstream author names and are kept for licence integrity. Git history must be rewritten again (or the release accepted with history) before publishing. No safe small fix. |
| **N8** | **major** | OPEN (test fix) | **`launcher_check` is not clean-clone safe: 32/35 FAIL.** `POST /api/finetune/datasets` is refused by the leak guard because official benchmark data is not shipped, so `POST /api/finetune/runs` returns no run and three checks fail (`worker_started_before_stop`, `stop_stops_finetune_worker_cleanly`, `website_shutdown_log_names_finetune_stop`). The product refusal is correct and names the fetch command; the test should stub the guard or skip those checks when the leak data is absent (same class as the earlier clone-safe test fixes). |
| **N9** | **minor** | **FIXED** | **Stale tracked tools count.** README and START said `tools/` holds 2,306 tracked files; actual HEAD count is **2,307** because pass 134b added `tools/freedive/src/freedive/_neutral.py`. Fixed `README.md` (line 29) and `START.md` (line 43, date updated to 2026-12-28). Docs tests do not assert the old number. |
| **N10** | **minor** | **FIXED** | **Stale UI wording in `finetune_bench_test` (`kw68_header_button_and_confirm`).** Pass 134 changed the header button to "Stop all services" and the confirm text to "This stops all services: the website, the front door and every local service. Continue?"; the test still expected "Kill website" and the old confirm sentence. Updated the three string expectations in `scripts/finetune_bench_test`; all conditions verified against `website/index.html`, `website/app.js` and `website/styles.css`. (The suite was not rerun end-to-end after this one-string-block edit; the condition check passes.) |
| **N11** | **major** | OPEN (test fix) | **`finetune_bench_test` sa73 chat check depends on running tool services.** The check builds `WebsiteService` with the clone's configured upstreams and calls `chat()`, which calls `tool_schemas()` on memory/J-Space/graph; on a clean clone with no services up this raises `UpstreamDown` (247/251). On an unshifted clone it probes fixed ports 8084/8087/8088 (it hit this PC's live 8084 in my first run; the live stack data was not changed). The test should start its own `FakeToolHandler` stubs or point those upstreams at a stub, so the suite never needs the live stack. |

## 9. What still needs his hands

- **Model files:** download the 8 GGUF files (about 12.71 GB) with `download-bubba.cmd` or `download-bubba.sh`, then run `python -B scripts/phase3_slot_config.py`. No model was loaded or tested in this pass.
- **Real reply and GPU:** start with real models, ask one chat question (`bubba-4b`), run one memory recall check (START section 7 steps 3–5), and confirm GPU load/VRAM behavior on his PC.
- **Benchmarks:** real per-part and full-system benchmark runs on the GPU; official public benchmark data is not shipped (`python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt` for the Fine-tuner leak check, or without `--only` for all public benchmarks).
- **Real training and export:** `training/` files (safetensors bases, llama.cpp converters and `conversion/`, vision sample, pinned Python packages from `requirements.txt`, `trainingPython` if needed).
- **Accounts / keys / publishing:** optional remote endpoint API keys, Hugging Face account for publishing, and the revenue cap decision before publishing (`MODEL-LICENCES.md`).
- **Before publishing:** fix N7 (history rewrite), N8 and N11 (test fixes), and rerun those suites.

## 10. Cleanup and verdict

- Both clones (`<local clone folder>`, `<local clone folder>`) and the local scratch folder `<local scratch folder>` were deleted after recording the results. Ports 18080–18090 and the stopped stack left no processes; the live stack was not started or stopped.
- **Verdict: NOT READY.** Fixed in this pass: README/START tools count (2,307) and the stale Stop-all-services test wording. Open: N7 (blocker, history owner-name leak), N8 (major, `launcher_check` clean-clone failure), N11 (major, `finetune_bench` depends on running tool services). All other earlier gaps G1–G11 and N1–N6 are PASS; N3 is FAIL because of N11.
