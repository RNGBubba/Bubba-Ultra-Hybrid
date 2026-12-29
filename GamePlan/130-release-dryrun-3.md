# Pass 130: clean-copy release dry run 3

Date: 2026-12-28. Base HEAD: `519760b97dc43c4c6b01bb00549cdcf7af9be616` (pass 129). Clone: `<local clone folder>` (outside the repo, on one local drive only; deleted at the end). Pre-edit backup ran first: `logs/130-release-dryrun/backup.out`, `RESULT: PASS`, slot `backups/slot1/2026-12-27`, backups total 246,954,688 bytes (cap 400 GB). No product code was changed. No model was loaded, no training ran and no GPU work was done. Nothing was pushed. Evidence: `logs/130-release-dryrun/`.

**Verdict: NOT READY for the Hugging Face upload step — one LOW wording gap is open (N6).** Every pass 129 fix claim (G1-G11, N1-N5, G11 clone vault check) holds on a brand-new clone: 16 checks PASS and the full suite passes in the clone. The one open item is new: `Start-Bubba.cmd` and `Stop-Bubba.cmd` still tell the user to install "Python 3.11 or newer", while `START.md` and `README.md` say Python 3.12 or newer. The `.cmd` check in step 6 therefore fails. The fix is two text lines in two wrapper files; no logic change.

## 1. Clone as a user receives it

Command: `git clone -q -c core.autocrlf=true the project root <local clone folder>` (Git LFS installed).

- `core.autocrlf=true`; HEAD `519760b97dc43c4c6b01bb00549cdcf7af9be616`.
- Tracked files: **2,807**; present: **2,807**; missing: **0**.
- LFS: **54 real files**, 0 pointer files, 0 missing (33 under `tools/llama.cpp/b13435/`, 21 under `tools/freedive/vendor/`). `cublasLt64_13.dll` 499,102,832 bytes; `ggml-cuda.dll` 218,644,480 bytes.
- Absent as expected: `logs/`, `backups/`, `private/`, `data/`, `models/`, `training/`, `BaseResearch/`, `benchmarks/vendor/`, `website/data/`, `memory/`, `jspace/`, `graph/`. `logs` tracked 0, `BaseResearch` tracked 0.
- Shipped on purpose: 6 files under `benchmarks/data/` (`bfcl_style`, `livecodebench_style`, `longctx_style`).
- Evidence: `logs/130-release-dryrun/static-checks.out`, `static-checks.json`.

## 2. Guide steps (START.md line by line, zero-knowledge reader)

Run in the clone on free ports 18080–18090 (copy-only port shift +10000 in `scripts/service_guard.py` and `config/*.json`; 8 tiny placeholder model files; FreeDive idle timer raised for the stop step). Live ports 8080, 8084, 8087, 8088, 8089 and 8090–8092 were not touched.

| Step | Result | Evidence |
| --- | --- | --- |
| Section 1 checks: `python --version`, Git LFS | PASS (`python` and `git lfs version` responded) | `guide-steps.out` |
| Section 3 tools and LFS | PASS: 54 real DLLs, sizes match START | `static-checks.out` |
| Section 4 download scripts (`--dry-run`, both) | PASS: 8 files PENDING, 12,707,151,680 bytes, `RESULT: PASS` | `download-bubba-sh-dryrun.out`, `download-bubba-cmd-dryrun.out` |
| Section 5 one-time generator `python -B scripts/phase3_slot_config.py` | PASS: exit 0, `config is valid: 7 model(s), 0 peer(s)` | `generator.out` |
| Section 6 start `python -B scripts/start_bubba.py --no-browser` | PASS: `[ok]` for memory 18084, J-Space 18087, graph 18088, website 18089, FreeDive 18090, llama-swap 18080 | `start-bubba.out` |
| Section 7 runtime checks (pages, assets, 21 APIs, settings, benchmarks, Fine-tuner, FreeDive, fake-endpoint chat) | PASS: 59/60 live checks; the 1 fail was a wrong key in my own owner-empty check, corrected from the saved response (owner entries all empty, 63 built-in defaults) | `runtime-checks.out`, `runtime-checks.json` |
| Section 7 stop `python -B scripts/stop_bubba.py` | PASS: exit 0, real ports printed, all copy ports closed | `stop-bubba.out` |

Guide friction and things a new user must do or guess:

- **Ports are fixed** in `scripts/service_guard.py` (8080–8090). A user with a busy port cannot pick another one by editing config; README says the map is fixed and points to `START.md` section 8. This run needed a copy-only port shift because this PC's live stack holds those ports; a normal user needs no shift.
- **Model files are not included** (12.71 GB). START section 4 gives both scripts and links; the generator stops with `slot model file does not exist` until the 8 files are in `models\`. The dry run used 8 tiny placeholder files only, so no real model load, chat reply, or memory-recall step (START section 7 steps 3–5) was run.
- **Leak-check benchmark data is a second download.** START section 7 and the Fine-tuner page now give `python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt`. The clone's `/api/finetune/options` returns `leak_guard.ready: false`, lists the 7 missing sources and includes the command; the page shows the same note.
- **Real training and export need `training/`** (bases, converters, vision sample), as START section 7 now says. The dry run used no training and no GPU.
- **`.cmd` wrappers say Python 3.11 or newer**, while START and README say 3.12 or newer (N6 below).
- `download-bubba.cmd` was run through `cmd.exe /d /c` with its full path; a double-click or `cmd.exe` in the folder works as START says.

## 3. Suite counts in the clean clone

All tests were run inside `<local clone folder>` with `TMP`/`TEMP` on the same drive. Logs: `logs/130-release-dryrun/clone-suite/`; summary: `clone-suite/summary.txt`.

| Check | Clone result |
| --- | --- |
| fine-tune bench test (clean-clone run) | **PASS 405/405 active checks**; 18 local-only checks skipped with clear reasons (repo run: 437/437) |
| `scripts/do_not_touch_test.py` | **PASS 327/327** |
| `scripts/coding_workspace_test.py` | **PASS 128/128** |
| `scripts/website_commands_test.py` | **PASS 51/51** |
| `scripts/website_settings_v2_test.py` | **PASS 35/35** |
| `scripts/website_settings_test.py` | **PASS 27/27** |
| `scripts/walkthrough_fixes_test.py` | **PASS 18/18** |
| `scripts/computer_use_extras_test.py` | **PASS 18/18** |
| `scripts/notices_test.py` | **PASS 16/16** |
| `scripts/freedive_test.py` | **PASS 14/14** |
| `scripts/public_bench_controls_test.py` | **PASS 10/10** |
| `scripts/public_suites_test.py` | **PASS 9/9** |
| `scripts/no_hardcoded_pc_test.py` | **PASS 4/4** |
| `scripts/phase9_stop_ownership_test.py` | **PASS** |
| `scripts/phase2_vault_check.py` | **PASS** (16/16; 1,839 log refs 0 missing, 1,781 expected local-only; 5 expected local-only line refs; 29 expected local-only backup paths; 0 personal-name, drive-letter or control-character hits) |
| `node --check website/app.js` | exit 0 |
| `python -B -m py_compile scripts/*.py` | exit 0 |

Repo vault check (kept green): `logs/130-release-dryrun/vault-check-repo.out`, `RESULT: PASS` (1,839 log refs, 0 missing; 0 personal-name, drive-letter or control-character hits).

## 4. Pass 129 claims and earlier gaps, checked on the clone

| ID | Result | Evidence (clone) |
| --- | --- | --- |
| G1 `logs/` not in the public set | **PASS** | `git ls-files logs` = 0; `logs/` absent in the fresh clone; README/START still list it as left out (`static-checks.out`). |
| G2 `BaseResearch/` not in the public set | **PASS** | `git ls-files BaseResearch` = 0; folder absent; docs list it (`static-checks.out`). |
| G3 `benchmarks/data/` ships and Quick samples load | **PASS** | 6 tracked files present; clone tests `public_suites_test` 9/9; live `/api/benchmarks/public` lists 3 suites with quick counts 4, 6, 8 (`runtime-checks.out`). |
| G4 banned vendor names in our own shipped files (scope: our files; third-party FreeDive allowed) | **PASS (own files); third-party allowed** | Nine-name case-insensitive scan over 501 own tracked text files: 5 literal words in 4 files, none used as a product name: 2 required licence copyright lines in `THIRD-PARTY-NOTICES.md`, 1 allowed API-provider list line in `GamePlan/Audit-freedive-tests.md`, 1 forbidden-word literal in the test that builds that check (`scripts/website_settings_v2_test.py`), 1 substring in a DLL filename in `GamePlan/40-power-cut-check.md`. Third-party `tools/`: 847 words in 54 files, unchanged upstream. Files: `logs/130-release-dryrun/own-vendor-scan.out`, `own-vendor-scan.json`. Pass 129's exact regex was not saved; this is the same nine-name scope rerun. |
| G5 author paths, profile name, drive rules | **PASS** | Clone vault check: owner first-name hits 0 in own files (2 upstream vendor metadata files under `tools/freedive/vendor/` carry the name as upstream author lines, kept for licence integrity); `GamePlan/113-user-walkthrough.md` uses `<user>`; 0 private drive-prefix paths; drive-letter restriction hits 0; `no_hardcoded_pc_test` 4/4; config/computer-scope.json empty. |
| G6 FreeDive on 8090 in the stop path and docs | **PASS** | README and START name FreeDive/8090; stop log shows the FreeDive step (`[skip] freedive on 127.0.0.1:18090 already stopped (process is gone); skipped`) and `Stop verified: ports 18080, 18084, 18085, 18086, 18087, 18088, 18089, 18090 are closed.`; all copy ports closed after stop; live ports untouched. |
| G7 README port wording matches the code | **PASS** | README says folders come from `config/paths.json` and the port map is fixed in `scripts/service_guard.py`; `config/paths.json` holds folders only; `service_guard.py` `PORTS` holds 8080–8090. |
| G8 START explains what the Fine-tuner needs | **PASS** | START section 7 names `scripts/fetch_trainer_bases.py --targets ...`, the `training\base\` folder, the manual copy of the two converters and `conversion\` into `training\llama.cpp\`, the vision sample, `requirements.txt` and `trainingPython`; live `/api/finetune/options` shows 2 engines, 8 targets all `folder missing`, `base_hf` under `training\base\`, URLs, converter notes. |
| G9 one Python minimum in docs | **PASS (docs)** | README line 17, START lines 9 and 163, `requirements.txt` and the Python requirements vault note all say 3.12 / 3.12 or newer. The `.cmd` wrappers are the new N6 gap. |
| G10 LFS count real and ZIP pointer warning present | **PASS** | 54 real LFS files, 0 pointers; README and START state 54 DLLs, the 33 + 21 split and the ZIP pointer warning with `git clone` + `git lfs install`. |
| G11 no stale doc reference / vault check in a clone | **PASS** | Clone `phase2_vault_check.py` `RESULT: PASS` (see section 3); output `clone-suite/phase2_vault_check.py.out`. Repo vault check also PASS. |
| N1 leak data wording and fetch step | **PASS** | Live `/api/finetune/options` `leak_guard`: `ready: false`, 7 missing sources, `only_command: python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt`, plain `message`; page HTML has `ft-guard-note`; START and README name the fetch step; clone fine-tune test `pb80_website_start_run_refuses_leak_and_missing_guard_fails_closed` PASS and dataset tests reach normal assertions. Evidence: `runtime-checks.out`, `runtime-checks.json`. |
| N2 licence line endings under `core.autocrlf=true` | **PASS** | Clone with `core.autocrlf=true`; `.gitattributes` marks licence/notice files `-text`; all 32 own licence/notice files byte-identical to HEAD; `tools/llama.cpp/b13435/LICENSE` 1,078 bytes, SHA-256 `94f29bbed6a22c35…` equal in repo and clone; `notices_test` 16/16 PASS. Files: `personal-licence-check.out`, `static-checks.out`. Three third-party vendor metadata licence text files under `tools/freedive/vendor/` differ from the Linux-line-ending blob only by Windows checkout conversion and are not in the notice set. |
| N3 clone-safe fine-tune test | **PASS** | Clone fine-tune bench run PASS 405/405 active checks; 18 local-only checks skipped with clear reasons; no early stop. |
| N4 stop port logging | **PASS** | `stop_bubba.py` logged each shutdown (`[ok]` for website, graph, J-Space, memory; `[skip]` with reason for FreeDive) and printed the real sorted copy ports; `phase9_stop_ownership_test.py` PASS. |
| N5 wording | **PASS** | `README.md` 73 lines, 6 `##` sections; names `tools/freedive/vendor/install-offline.cmd`; README and START say `tools/` holds 2,306 tracked files with 150 llama.cpp plus llama-swap files; design note has no missing script name. |
| **N6 (new, LOW): `.cmd` wrappers disagree with START.md on the Python minimum** | **FAIL** | `Start-Bubba.cmd` line 6 and `Stop-Bubba.cmd` line 6: `Python 3.11 or newer`; `START.md` line 9 and `README.md` line 17: `Python 3.12 or newer`. Both `.cmd` files also match START on paths, arguments (`%*` passes `--no-browser`) and port wording otherwise. Fix: change "3.11" to "3.12" in both files. Evidence: `static-checks.out`; `logs/130-release-dryrun/cmd-python-min.out`. |

## 5. Fresh-user checks on the clone

| Check | Result | Evidence |
| --- | --- | --- |
| No write under the user profile | **PASS**: scan after the run for files modified since 23:30 shows 239 files, all under `<user profile>\.config\freebuff-desktop` (the agent tool's own state, not project output); **0 files** from the clone, tests, download scripts or stack. All test temp files went to `logs\130-release-dryrun\tmp`. | `profile-after-run.out` |
| No banned vendor names in our own shipped files | **PASS** (see G4): 0 product-name uses; 5 literal words in required licence/test/filename text; third-party `tools/` 847 words in 54 files, allowed and unchanged. | `own-vendor-scan.out` |
| README 70–80 lines and six sections | **PASS**: 73 lines, 6 `##` sections (What BubbaAI is; What you need; Install; Run; Check it works; Results, licence and links). | `static-checks.out` |
| Licence and notice files byte-for-byte | **PASS**: all 32 own licence/notice files equal to HEAD byte for byte in the clone; `notices_test` 16/16. | `personal-licence-check.out` |
| Do-not-touch defaults ship with empty owner list | **PASS**: `config/computer-scope.json` has empty `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes`; live `/api/computer/scope` shows `owner.entries` all empty and 63 built-in defaults. | `static-checks.out`, `runtime-checks.json` |
| No personal data (owner first name, six private folder names, GPU-unlock name) | **PASS**: owner first name 0 hits in own files (2 upstream vendor metadata files only); private folder names 0 as paths; 5 of the 6 folder-name strings 0 hits and the sixth appears only as the public local-server app name/vendor URL in research and third-party code; GPU-unlock name 0 hits. | `personal-licence-check.out`, `config/computer-scope.json` |
| Install/start scripts work from any drive and hard-code none | **PASS**: `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `download-bubba.cmd`, `download-bubba.sh` contain no drive letter and use `%~dp0` (scripts) or default folder next to the script; `no_hardcoded_pc_test` 4/4; drive-letter hits in own code are only in test fixtures for the drive rules. | `static-checks.out`, `no_hardcoded_pc_test.py.out` |
| `.cmd` and `.sh` consistent with START.md | **FAIL (N6)**: both `.cmd` wrappers say Python 3.11 or newer; START/README say 3.12 or newer. `.sh` scripts match START (bash + curl, default `models/`, same 8 files and hashes). | `static-checks.out`, `logs/130-release-dryrun/cmd-python-min.out` |

Observations (not counted in the pass 129 claims):

- A judge-model name is still in `scripts/public_bench.py` line 337 and two history notes (`GamePlan/113-user-walkthrough.md`, `vault/60 Website/Trainer Website.md`), outside the nine-name list. Decide before upload whether the public-text rule covers model names as well as tool names.
- The port map cannot be changed by config; README says so. A user with a busy 8080–8090 port gets a loud start failure.
- `website/vendor/LICENSES.txt` in the repo working copy has CRLF on disk while HEAD and the clone are LF; git content matches, the clone file equals HEAD byte for byte, and `notices_test` passes.

## 6. Cleanup and verdict

- Clone stopped: `stop_bubba.py` exit 0; ports 18080, 18084, 18085, 18086, 18087, 18088, 18089, 18090 closed; recorded PIDs gone (`stop-bubba.out`).
- Clone folder `<local clone folder>` deleted after the stop check.
- **Verdict: NOT READY for the Hugging Face upload step.** All pass 126/128 gaps and all pass 129 fixes are proved on a clean clone. One LOW gap remains: **N6**, the Python minimum in `Start-Bubba.cmd` and `Stop-Bubba.cmd` says 3.11 instead of 3.12. Fix those two lines and re-run the guide start check; no other blocker was found.
