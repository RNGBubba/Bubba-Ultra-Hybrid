# Pass 142v: startup audit fixes

Date: 2026-12-29. Repo: project root, branch `main`; start HEAD `db16f37d6a982e8fb69556486eb8ac3418beb03c`. No push. Local commit on `main` as MrBubba.

## Outcome

All 24 findings (2 BLOCKER, 8 HIGH, 14 MEDIUM) from `GamePlan/Audit-massive-startup-2026-12-29.md` are fixed. The 10 LOW and 3 NIT findings (25 to 37) are left for the next pass. No model server was started and no model inference, GPU work or training ran. The existing S7 benchmark check counts tokens and may read the local GGUF with `llama-tokenize.exe` for tokenization only; that is not inference. No live stack port 8080-8090 was touched, the live stack was not started or stopped, and no launcher was deleted or renamed.

## Backup

`python -B scripts/backup.py --label "pre-142v-startup-fixes"` printed `RESULT: PASS` (`logs/backup-20261229-125555.txt`, slot `backups/slot1/2026-12-29`, 635 files / 31,432,796 bytes).

## Findings fixed

### 1. BLOCKER: Windows first start with a space in the install path or models folder — FIXED

The restart after setup now uses `subprocess.call` with a list and `sys.exit` of its code, so a spaced script path and spaced arguments stay whole while the environment, arguments and working folder stay the same (`scripts/start_bubba.py:645`). The start lock is kept across the restart. Probe re-run in a spaced clone and a spaced models folder: the child reached the normal tool check with `[FAIL] required tool files are missing`, exit code 1; the unspaced control gave the same message, exit code 1. No segfault (139) and no `can't open file` error.

### 2. BLOCKER: Fine-tuner dry run cannot start on a clean install — FIXED

For every target, base weight presence now blocks only the local trainer; the dry run is ready without base weights (`scripts/finetune_service.py:516`). In `start_run`, the `.gguf` model check applies only to the local engine, so a main-target dry run needs no model file or weights (`scripts/finetune_service.py:1013`). The page enables Start from the selected engine and says plainly that a dry run needs no model file, no base weights and no GPU (`website/app.js:5784`); the target picker says dry run off with the blocker when `can_start_dry_run` is false, even if weights are also missing (`website/app.js:5709`). A main-target dry run with no model now starts and completes; a missing base still rejects the local engine and is listed as `weights not downloaded yet`.

### 3. HIGH: Linux/macOS start and stop claims — FIXED

`README.md` and `START.md` no longer claim Linux or macOS start or stop. `Start-BubbaAI.sh` and `Stop-Bubba.sh` keep the Windows rule and exit 1 with a plain Windows-only message when `uname -s` is not a Git Bash/MSYS/Cygwin value (`Start-BubbaAI.sh:9`, `Stop-Bubba.sh:8`). The vault history note is corrected too. The `.sh` twins were tested under Git Bash on this Windows PC only.

### 4. HIGH: First-start download call breaks when both paths have spaces — FIXED

`call_download_script` now passes one quoted command line to `cmd /c` and returns the real exit code (`scripts/first_start.py:441`). Spaced install path plus spaced target re-run: the dummy download script ran and returned exit code 7, with the marker in the target folder; the unspaced control also returned 7. No script-not-found error.

### 5. HIGH: Declining the download prints the wrong folder — FIXED

On decline, first start now prints the exact commands with the quoted chosen `<data_root>/models` target: `download-bubba.cmd "<target>"` and `bash download-bubba.sh "<posix target>"` (`scripts/first_start.py:895`, `scripts/first_start.py:896`). The pending generator and the printed commands use the same folder. Tests check both exact command strings and the spaced path.

### 6. HIGH: Hugging Face folder answer is not wired into `finetune.json` — FIXED

`update_configs` writes the chosen folder to `hf_base_root` and rewrites every target's `base_hf` under it, creating the per-target folders (`scripts/first_start.py:650`). `fetch_trainer_bases.py` uses `base_hf` from that config (`scripts/fetch_trainer_bases.py:159`). A temp setup run with a chosen folder produced a matching `hf_base_root`, per-target `base_hf` paths and folders on disk.

### 7. HIGH: Stopping a fine-tune run can orphan the trainer — FIXED

The fine-tune stop fallback tree-kills the worker and its child (`taskkill /T /F`) (`scripts/finetune_service.py:1673`, `scripts/finetune_service.py:1693`). Fine-tune shutdown waits 35 seconds for the worker to give the trainer its 30-second save and exit grace (`scripts/finetune_service.py:1811`), and Stop-Bubba waits 40 seconds for the website to finish that shutdown before any force kill (`scripts/stop_bubba.py:490`). A test with a worker that has a child process confirmed both are gone after the stop fallback, and a stop-summary test confirms the 40-second wait.

### 8. HIGH: `taskkill` failure is ignored and records are deleted — FIXED

Stop now checks the kill result and verifies the PID is gone before it logs stopped, removes a child record or deletes the PID file (`scripts/stop_bubba.py:254`). A failed kill keeps the record, is reported as a failure and exits 1 (`scripts/stop_bubba.py:557`). A failed memory-child kill goes into the stop failure list and makes Stop exit 1 and keep its PID file (`scripts/stop_bubba.py:520`, `scripts/stop_bubba.py:521`); the website Kill step shows it as a refusal. A refused saved fine-tune worker also goes into the stop failure list and makes Stop fail, because its run record still says running (`scripts/stop_bubba.py:518`). Focused tests cover a refused/failed kill with the record kept and both failure paths reaching the stop summary.

### 9. HIGH: Base fetcher fails on a clean clone — FIXED

The target base folder is created before checks (`scripts/fetch_trainer_bases.py:194`), and `--check-only` still fails cleanly when no manifest exists. A temp-root run with only `config/finetune.json` now reaches the download/check step instead of raising `base folder does not exist`.

### 10. HIGH: Leak-check fetch fails without `pyarrow` on a plain terminal — FIXED

The benchmark fetcher adds `benchmarks/vendor` and `<data_root>/python-packages` to its own path (`scripts/fetch_public_benchmarks.py:118`), and checks for `pyarrow` before any download with a plain pip message (`scripts/fetch_public_benchmarks.py:131`). A clean path test without `pyarrow` gets the plain message before creating `benchmarks/vendor`; with a fake package on the data path the check passes and reading works. The real 12.71 GB download was not run.

### 11. MEDIUM: Busy port or failed health check leaves a partial stack and opens the site — FIXED

On the first failure, start now stops every service started in this run, does not open the website, and returns 1 immediately (`scripts/start_bubba.py:477`). Tests cover a busy port, a foreign listener and an unhealthy start; no later service starts and no browser announce runs.

### 12. MEDIUM: No single-instance lock and non-atomic PID file — FIXED

Start takes one lock per chosen data folder (a second start prints `BubbaAI is already starting or running` and exits 1), recomputes the lock path after setup changes the data folder before the restart, and writes the PID file with a temp file plus atomic replace (`scripts/start_bubba.py:155`, `scripts/start_bubba.py:164`, `scripts/start_bubba.py:152`). Direct `scripts/first_start.py` takes the same lock. The lock is released at exit and kept across the post-setup restart. Tests cover a held lock, the chosen-folder lock path, direct first start and atomic PID writes.

### 13. MEDIUM: FreeDive vendor DLLs block start while FreeDive is off — FIXED

The tool check now requires the FreeDive vendor DLLs only while FreeDive is enabled; FreeDive is off by default, so its 21 vendor DLLs do not block start (`scripts/start_bubba.py:337`). The missing-tool message points at the release archives. Tests cover off and on.

### 14. MEDIUM: Export chain ignores the chosen `models_dir` — FIXED

`export_trainer_target.py` reads `models_dir` from `config/finetune.json` (resolved against the root), `export_finetune_model.py` uses the same configured folder as its default, and `auto_merge.py` passes `--models-dir` (`scripts/export_trainer_target.py:160`, `scripts/export_finetune_model.py:42`, `scripts/auto_merge.py:781`). Tests with a temp config and a chosen models folder show the exported file lands there and is listed by the Fine-tuner.

### 15. MEDIUM: `normalize_folder` accepts a drive root or system folder — FIXED

`normalize_folder` now refuses a drive root, the home folder itself, `C:\Windows` and its children, `Program Files`, `ProgramData` and `C:\Users`, while still allowing normal folders on any local drive including a user profile subfolder (`scripts/first_start.py:194`). Tests check each refusal and accepted folders.

### 16. MEDIUM: Python 3.15 gets a default-Yes requirements install prompt — FIXED

On Python newer than 3.14, when automatic packages are missing, the requirements install prompt is off: no prompt and no pip run, and the plain message names the supported range 3.12 to 3.14 and the manual command (`scripts/first_start.py:803`). If only manual rows are missing, the prompt still appears with a default of No and no pip runs (`scripts/first_start.py:810`). On Python 3.12 to 3.14 the prompt still works. Tests monkeypatch the support check and cover both paths.

### 17. MEDIUM: Direct first_start exits 1 after a successful setup — FIXED

`main` now returns 0 when setup finishes and returns `"start"`; other errors still exit nonzero (`scripts/first_start.py:1039`). A direct `main` run in a temp folder returned 0 with `first_start_done: true`.

### 18. MEDIUM: Personal drive paths in two tracked files — FIXED

`scripts/phase1-download.sh` was deleted with `git rm`; `tools/freedive/vendor/venv/runtime-ready.json` now has the relative target `tools/freedive/vendor/venv`. `scripts/no_hardcoded_pc_test.py` has a new check 2b: no `/e/Bubba` or `E:\Bubba` absolute work path in shipped files (outside `GamePlan/` history), and the runtime-ready target must be relative (`scripts/no_hardcoded_pc_test.py:239`). The suite passes 5/5.

### 19. MEDIUM: Fixed port map has no override — FIXED

An optional `BUBBA_PORT_BASE` environment variable (1024 to 65525) shifts all 11 ports; the shipped map is 8080-8090 and a base of 38080 gives 38080-38090 (`scripts/service_guard.py:67`). Start writes a gitignored runtime config for shifted ports before any service starts (`scripts/start_bubba.py:466`, `scripts/start_bubba.py:470`), so the website selects it on a first shifted run; when a base is active, the website and front door require that shifted file instead of falling back to the default config (`scripts/website_service.py:969`, `scripts/website_service.py:1998`). The rewrite maps all ports in one pass, so bases inside 8080-8090 (for example 8085) still give 11 distinct shifted ports (`scripts/start_bubba.py:355`). First start, the config generator, memory, FreeDive, the website and stop read the same map; the generator normalizes a shipped default port or an already shifted port to the one map before collision checks, so overlapping bases work end to end (`scripts/phase3_slot_config.py:129`, `scripts/phase3_slot_config.py:246`, `scripts/phase3_slot_config.py:270`). The generator keeps the shipped `config/llama-swap.yaml` on default ports even when `BUBBA_PORT_BASE` is set; only an explicit `--out` gets shifted ports (`scripts/phase3_slot_config.py:92`). Verification: with `BUBBA_PORT_BASE=38080`, the generator wrote a temp YAML on ports 38080-38089 with model ports 38081-38083 and memory child ports 38085-38086; the real generator also ran with base 8085 on ports 8085-8095, the default-out test kept the shipped config on 8080-8090, and tests cover the 8085 overlap rewrite and the shifted config being present before the first service starts; tests cover stop, website upstreams, memory and FreeDive offsets. The full stack was not started live on shifted ports.

### 20. MEDIUM: Same-size corrupt base file never recovers — FIXED

An existing same-size file is now hash-checked; a mismatch is removed and downloaded again. A downloaded `.part` is hash-checked before it replaces the destination, and a bad file is removed with a clear error (`scripts/fetch_trainer_bases.py:103`). Tests cover a same-size corrupt destination recovering by re-download and a bad download not landing as the destination.

### 21. MEDIUM: Cleanup depends on a healthy site and force kill is not a tree kill — FIXED

Stop scans saved fine-tune runs for a worker PID, checks the image and `--run-dir` command line, refuses a foreign process, and stops a matching worker with its tree (`scripts/stop_bubba.py:393`). Website and FreeDive fallback kills use a process tree kill (`scripts/stop_bubba.py:506`). A test with a saved run worker that has a child confirms both stop, and a foreign matching-PID case is refused.

### 22. MEDIUM: Final stop port check omits model ports 8081-8083 — FIXED

`ALL_PORTS` in stop now includes the model ports and the final check names any owner left on them (`scripts/stop_bubba.py:44`). Tests cover all 11 ports, including 8081 to 8083, and report kept owners.

### 23. MEDIUM: Vision package check misses first-start Pillow — FIXED

The package folders checked are now the training Python site-packages, the repo `python-packages` and `<data_root>/python-packages`, where first start installs Pillow (`scripts/finetune_service.py:424`). A temp root with Pillow only in `<data_root>/python-packages` no longer blocks the vision target, and a real missing Pillow still blocks even when no `python-packages` folder exists (`scripts/finetune_service.py:463`).

### 24. MEDIUM: Stale training website note and missing launcher — FIXED

There is no separate training-website launcher; the Fine-tuner lives in the main site. `vault/60 Website/Trainer Website.md` now says to start with `Start-BubbaAI.cmd` and stop with `Stop-Bubba.cmd` (`vault/60 Website/Trainer Website.md:56`), and its hub map points to the Fine-tuner notes (`vault/60 Website/Trainer Website.md:19`). The old direct `website_service.py` / `phase8_clean_stop.py` steps are gone. Tests check the note text.

### 25 to 37. LOW (10) and NIT (3) — NOT FIXED

Left for the next pass as the request allows.

## Tests and probes actually run

| Check | Result | Evidence |
| --- | --- | --- |
| `scripts/pass142v_test.py` (new focused suite for findings 1 to 24, both blocker probes and review fixes) | PASS 49/49, exit 0 | `logs/142v-pass-test.txt` |
| `scripts/first_start_test.py` | PASS 26/26, exit 0 | `logs/142v-first-start-test.txt` |
| `scripts/finetune_bench_test.py` | PASS 438/438, exit 0 (final rerun on the final code after Doc Auditor fixes) | `logs/142v-finetune-bench-test.txt` (first pass copy: `logs/142v-finetune-bench-test-pass1.txt`) |
| `scripts/launcher_check.py` | PASS 35/35, exit 0 | `logs/142v-launcher-check.txt` |
| `scripts/phase9_stop_ownership_test.py` | PASS, exit 0 | `logs/142v-stop-ownership-test.txt` |
| `scripts/test_download_scripts.py` (dry run and HTTP stub) | PASS, 55/55 assertions | `logs/phase9-download-test.txt` |
| `scripts/no_hardcoded_pc_test.py` | PASS 5/5, exit 0 | `logs/142v-no-hardcoded-pc-test.txt` |
| `scripts/banned_names_scan_test.py` | PASS 1/1, exit 0 | `logs/142v-banned-names.txt` |
| `scripts/notices_test.py` | PASS 16/16, exit 0 | `logs/142v-notices-test.txt` |
| `scripts/phase2_vault_check.py` | PASS, exit 0 | `logs/142v-vault-check-13.txt` |
| `scripts/phase9_config_validate_test.py` | PASS, exit 0 | `logs/142v-config-validate-test.txt` |
| `python -B -m py_compile` on every edited script; `node --check website/app.js` | PASS, exit 0 | command output |

Blocker probes re-run: spaced first start exit 1 (normal missing-tools message, no crash); spaced download call exit 7 with marker in target; unspaced download control exit 7.

## Vault updates

`vault/60 Website/Fine-tuner and Benchmarks.md` (dry run needs no model file, no base weights and no GPU; package check text), `vault/20 Server and engine/Server and Ports.md` (`BUBBA_PORT_BASE` and the 11-port stop check), `vault/00 Start here/Python Requirements.md` (Python 3.15 prompt off), `vault/10 Model/Get the Models With One Script.md` (Windows-only start/stop, exact later commands, spaced paths), `vault/00 Start here/Fresh Project - Stack.md` (Windows-only wrapper correction and pass 142v summary), and `vault/60 Website/Trainer Website.md` (finding 24). Old report line refs that moved after code edits were re-pointed to the current lines.

## Limits and what was not tested

- Doc Auditor design notes left for the next pass: port-base normalization has no single owner, worker-stop ownership checks are duplicated, and the fetcher joins a relative `base_hf` under `hf_base_root` while first start writes an absolute path under the chosen folder.

- Real model weights for training, the 12.71 GB download, real training, GPU work and model inference were not run. The existing S7 benchmark check counts tokens and may read the local GGUF with `llama-tokenize.exe` for tokenization only.
- The requirements install on Python 3.15 was not run; the prompt-suppression path was tested instead.
- The full live stack was not started on alternate ports; the shifted config generator, service offsets, stop and website upstream tests were run with temp ports only.
- The `.sh` wrappers ran under Git Bash on this Windows PC; a real Linux or macOS host was not tested because start and stop now refuse those systems.
- The owner live stack and ports 8080-8090 were not touched.

## Review fixes applied

- Finding 19 first shifted run: start writes the shifted runtime config before any service starts (`scripts/start_bubba.py:470`); the website and front door select it whenever a base is active and fail plainly if it is missing instead of using default ports (`scripts/website_service.py:969`, `scripts/website_service.py:1998`).
- Finding 19 overlap: the port rewrite is one pass, so a base such as 8081 or 8085 gives 11 distinct ports with no double rewrite (`scripts/start_bubba.py:355`). Doc Auditor then showed the generator still rejected base 8085 in its collision checks; `check_mapped_port` now normalizes before collision checks in every phase3 loader (`scripts/phase3_slot_config.py:129`), and `med19_overlapping_base_rewrites_ports_once` now runs the real generator with base 8085 through ports 8085-8095.
- Finding 7 stop grace: Stop-Bubba waits 40 seconds for the website's fine-tune shutdown, longer than the 35-second worker save grace (`scripts/stop_bubba.py:490`); focused test `high7_stop_waits_for_finetune_shutdown_grace` covers it.
- Finding 21 refusal status: a refused saved fine-tune worker is added to `failed`, so Stop exits 1 and keeps the PID file (`scripts/stop_bubba.py:518`); focused test `high8_refused_saved_finetune_worker_reaches_stop_failure` covers it.
- Doc Auditor gap: the target picker said dry run ready when weights were missing even if a package blocker also disabled the dry run; it now uses `can_start_dry_run` and names the blocker (`website/app.js:5709`), covered by `blocker2_missing_base_and_blocker_disables_dry_run_and_label` (`scripts/pass142v_test.py`).
- Doc Auditor note: three current-behaviour vault notes still said Stop-Bubba waits 15 s; they now say 40 s with the 35 s fine-tune save grace (`vault/60 Website/Trainer Website.md`, `vault/60 Website/Fine-tuner and Benchmarks.md`, `vault/20 Server and engine/Server and Ports.md`).
- Review wording fixes: benchmark path text, Python 3.15 prompt scope, S7 tokenizer wording, and the saved-worker/child stop failure wording are corrected above.

## Review and Doc Auditor

First review sub-agent found 1 HIGH and 3 MEDIUM plus 2 LOW before this pass; all six were fixed. A second review sub-agent checked the fixed diff and found no HIGH or MEDIUM (two LOW notes; docs updated). Doc Auditor found the overlap-generator failure, the dry-run picker label gap, three stale 15 s vault lines and stale report lines; all were fixed above. The final full bench rerun passed 438/438. The final Doc Auditor confirmation then verified the earlier gaps are fixed and found no HIGH or MEDIUM gap (scores: SPEC 8/10, DESIGN 5/10, CORRECTNESS 6/10, QUALITY 6/10). Its remaining LOW notes were this log name and the pending Doc Auditor line; both are updated here. Its design notes are left for the next pass: port-base normalization has several owners, fine-tune worker ownership checks are duplicated between stop and fine-tune shutdown, and relative HF `base_hf` paths follow a different rule in the benchmark fetcher than after first start.
