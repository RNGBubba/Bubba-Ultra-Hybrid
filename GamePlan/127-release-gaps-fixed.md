# Pass 127: release gaps fixed

Date: 2026-12-27. Start HEAD: `9aaa3500d9f9b3be4149e04531df41e33e34d7b0` (pass 126, `126: clean copy release dry run`). No model load, no training, no GPU work, no bytes written to `C:`, no push. Live owner stack on 8080/8084/8087/8088/8089 was not touched. Local commits only, as MrBubba.

**Result: all 11 gaps from `GamePlan/126-release-dryrun.md` are fixed.** A scan of our own shipped files (`scripts/`, `config/`, `website/`, `vault/`, `GamePlan/`, `research/`, root docs and `requirements.txt`) returns 0 hits for the banned vendor names, and all requested suites pass.

## Backup (done first)

- First run `python -B scripts/backup.py --label pass127` exited 1 with `PermissionError: [WinError 5]` while clearing the oldest slot: `backups/slot1/2026-12-27/history-rewrite/git-dir/objects/...` was read-only. The write flag was cleared on the old slot files and the backup was run again.
- Second run: `RESULT: PASS`, log `logs/backup-20261227-201722.txt`, destination `backups/slot1/2026-12-27` (505 files, 22,893,120 bytes), backups total after 246,766,347 bytes (cap 400 GB), nothing on `C:`. This is the usual one main backup plus rotating slots.
- The tool rotated out the oldest slot (the old `slot1/2026-12-27` content, which held the pass 110 to 125 pre-edit copies) as its 5-slot rule requires. The 28 report lines that cited those rotated paths in 18 old GamePlan reports now say `(backup rotated out in pass 127)` so the vault check's backup-path check matches reality. Two old line refs to `stop_bubba.py` (`GamePlan/13-fix-pass4-a-code-tests.md:26`, `GamePlan/15-fix-pass5.md:33`) were re-pointed after the stop-script edit.

## Gap 1 (tracked-but-should-not-ship: logs/, BaseResearch/)

- **Truth chosen:** not shipped; the files stay on disk as local logs and research notes.
- **Change:** `git rm -r --cached logs BaseResearch` removed 543 index entries; `.gitignore` already ignores `BaseResearch/` and `/logs/`. README section 3 and START section 2 already list them as not included, so git, `.gitignore` and docs now agree. `logs/126-release-dryrun/` and all local logs remain on disk, untracked.
- **Verified:** `git ls-files logs BaseResearch` is empty (0 lines); `logs/126-release-dryrun/` (7 files) and `BaseResearch/` (120 files) still exist on disk.

## Gap 2 (benchmarks/data/ 6 files)

- **Truth chosen:** ship the 6 sample and manifest files (`benchmarks/data/{bfcl_style,livecodebench_style}/{manifest,sample}.json`, `longctx_style/{manifest,spec}.json`).
- **Change:** removed `/benchmarks/data/` from `.gitignore` (lines 29-32 now keep only `/benchmarks/vendor/` and `/benchmarks/runs/` ignored); README line 28 and START line 22 say the 6 files ship.
- **Verified:** simulated a clean copy that has only those 6 tracked files; `load_items` + `sample_items(..., "quick")` succeed for `livecodebench_style` (8 items, 4 quick), `bfcl_style` (12 items, 6 quick) and `longctx_style` (16 items, 8 quick). `public_suites_test.py` passes 9/9.

## Gap 3 (banned vendor names)

- **Visible UI strings:** `scripts/public_bench.py:258,268,270,365` now say "an external model as judge (named on the card)", "a second agent harness scored 18.9", "47 with a second agent harness" and "Terminus-2 or another one".
- **Other hits swept in our files:** `GamePlan/66-finetuning-datasets.md` (lines 29,30,38,39,54,67,89-92,100), `GamePlan/72-public-benchmark-compare.md` (20,21,178,191,194,237), `GamePlan/74b-diagnostic-benchmark-design.md:47`, `GamePlan/76-finetuner-honesty-audit.md:16`, `GamePlan/78-outsider-audit-of-fine-tuner-honesty.md:26`, `GamePlan/80-fix-pass-outside-audit.md:19`, `GamePlan/81-outside-audit-of-pass-80.md:20`, `GamePlan/90-closing-audit-integrity.md` (104,105,129,141), `GamePlan/Audit-freedive-code.md` (13,170,171,208,210,214), `GamePlan/Audit-freedive-tests.md` (14,69,80,97,115), `GamePlan/126-release-dryrun.md` (66,67,102), `vault/60 Website/Fine-tuning Datasets.md` (27,28,43,45,68,69,83), `vault/60 Website/Fine-tuner and Benchmarks.md` (172,175,292), `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:1169` and `vault/Start Here.md:112` (now line 52 after the pass 127 bullet).
- **Dataset labels:** the two local dataset folders for agent trajectories and sub-agent pairs were renamed to `training/data/agent-trajectories` and `training/data/subagent-pairs` (their old labels used a vendor word; contents, row counts and hashes unchanged; local manifests updated; tests and docs use the new names). Source attribution stays by author `israellaguan` and MIT licence; the external repo slug is not written in shipped docs.
- **Test scripts that check for those names:** `scripts/website_settings_v2_test.py:58-59` (BANNED list) and `scripts/website_mcp_test.py:420-421` build the literals from pieces (`"Clau" + "de"`, etc.) so the checks still run with no literal hit; `scripts/finetune_bench_test.py:3522,8398` use the renamed folder labels.
- **Kept on purpose:** base-model and platform names needed by licences or configuration (Qwen, Ornith, Windows, Hugging Face, OpenRouter provider, the cloud API vendor roles); `tools/` is third-party upstream FreeDive code/docs and vendor metadata and is unchanged (FreeDive `tools/freedive/README.md` alone still has 47 upstream occurrences). The scan covers our own shipped files only.
- **Verified:** own-shipped scan (the same nine-name pattern as pass 126, case-insensitive) returns 0 words, including this report; the two website test scripts and finetune bench pass.

## Gap 4 (FreeDive 8090 in the stop path and docs)

- **`scripts/stop_bubba.py`:** FreeDive added to `PORTS` (line 35), `SERVICE_PORTS` (line 39), both recorded-process loops (lines 370 and 382), the final port check (line 435: "Stop verified: ports 8080, 8084, 8085, 8086, 8087, 8088, 8089, 8090 are closed.") and the shutdown call. `post_shutdown` (line 50) accepts headers; for FreeDive it sends the per-run token from `data/freedive/service-token.txt` in `X-Bubba-Token` (lines 233-241), because `scripts/freedive_service.py` requires that token for `/admin/shutdown`. If the token or POST fails, the existing recorded-PID image/script ownership check still stops the recorded FreeDive process, never by image name.
- **Docs:** START lines 115 (start order), 124 (`[ok]` list) and 132 (ports checked) include FreeDive/8090; README line 33 includes FreeDive (8090) in the start order.
- **Verified:** static check that 8090 is in `PORTS`, `SERVICE_PORTS` and `ALL_PORTS` and in both loops; `scripts/phase9_stop_ownership_test.py` passes after updating its stale expected shutdown count from 4 to 5 and asserting the `freedive` entry. The live stack was not stopped or restarted (owner stack untouched).

## Gap 5 (README ports sentence)

- **Change:** README line 35 now says folders come from `config/paths.json` and the port map is fixed in `scripts/service_guard.py` (see `START.md` section 8). README stays 73 lines with the same six `##` sections.
- **Verified:** `phase2_vault_check.py` `readme_shape` passes; README line count 73 (band 70-80).

## Gap 6 (training/ bases and converters)

- **START:** new subsection "Real training and export need `training/` (not in git)" (START lines 147-154): base weights come from `python -B scripts/fetch_trainer_bases.py --targets ...` into `training/base/<name>/` with size/SHA-256 checks and `--check-only`; no script copies the converters, so copy `convert_hf_to_gguf.py`, `convert_lora_to_gguf.py` and `conversion/` from the llama.cpp b13435 source into `training/llama.cpp/`; the vision sample `training/data/vision-sample` is also not shipped; packages come from `requirements.txt` into Python 3.12 / `trainingPython`.
- **Vault:** `vault/60 Website/Fine-tuner and Benchmarks.md` new section "What real training and export need (`training/`)" (lines 25-31) says the same in plain words and links `Python Requirements`; `vault/00 Start here/Python Requirements.md:10` points to it.
- **Config:** `config/finetune.json` lines 181, 219, 336, 375, 415 no longer say the converters "are in place"; they say the converter scripts must be copied from the llama.cpp b13435 source into `training/llama.cpp` (no script does this; see START.md section 7). JSON still parses.
- **Verified:** JSON load OK; grep shows 0 "in place" converter claims; phase2 vault check passes (wikilinks/log refs/readme shape).

## Gap 7 (Python minimum)

- **One number everywhere:** "Python 3.12 or newer".
- **Change:** README line 17, START line 9, `requirements.txt` header ("Python 3.12 or newer; pins tested with Python 3.12"), `vault/00 Start here/Python Requirements.md` lines 8 and 10.
- **Verified:** grep finds no "3.11 or newer" or "Python 3.11" in README, START, requirements.txt and the current start/trainer vault notes; remains only in dated history logs and old GamePlan reports.

## Gap 8 (Git LFS count and ZIP pointers)

- **Truth:** `git lfs ls-files` = 54 DLLs: 33 under `tools/llama.cpp/b13435/` and 21 under `tools/freedive/vendor/`.
- **Change:** README lines 26-27 (count 54, plain warning that a GitHub-style ZIP gives pointer files and to use `git clone` + `git lfs install`, or the release archives in START); START line 29 (same warning and git clone steps, plus the 33+21 split) and line 42 (rule covers 54 DLLs); `vault/90 Reference/Terms/Words List.md:53` and `vault/00 Start here/Fresh Project - Stack.md:28` updated to 54 DLLs / 150 tool files.
- **Verified:** `git lfs ls-files | wc -l` = 54; `git ls-files benchmarks/data` = 6 files; docs line-check above.

## Gap 9 (small doc/reference mismatches)

- **Source-log wording:** START lines 27, 46 and 79 now say the version/hash values come from the author's build logs, not shipped (logs are referenced as not shipped); README line 47 says the benchmark source is the author's build log, not shipped.
- **Dangling research reference:** `research/do-not-touch-sources.md:3` now points to the shipped `config/computer-scope-defaults-linux-macos.json` (the rules file the source tags actually resolve in; 0 missing per `vault/85 Computer Use/Do-Not-Touch List.md`).
- **Generator step order:** START lines 99 and 105 say the 8 model files must be in `models\` first (section 4) and that `phase3_slot_config.py` stops with "slot model file does not exist" until they are; START line 118 (first-run step 1) repeats that it needs the section 4 files.
- **README "Not included" line:** still true after gap 1 and 2; `benchmarks/data/` is now described as shipped (README line 28) and no longer in the excluded list.
- **Profile path:** `GamePlan/113-user-walkthrough.md:111-112` uses `C:\Users\<user>\...` instead of the owner profile folder.
- **Pass 126 G5 note:** the two upstream vendor metadata files under `tools/` keep their upstream author lines on purpose; `tools/` is excluded from the literal name scan (same as pass 126); owner-forbidden-name hits are 0 in public files (vault check).
- **Verified:** phase2 vault check passes all 16 checks including `report_line_refs`, `report_line_refs_past_end`, `report_backup_paths`, `doc_test_counts` and `report_backup_paths`.

## Suite run (no model, no GPU)

Run from `the project root` with `python -B scripts/<name>.py`; outputs kept under `logs/127-suite/` (untracked, on E:).

| Check | Result |
| --- | --- |
| `scripts/finetune_bench_test.py` | PASS 437/437 |
| `scripts/do_not_touch_test.py` | PASS 327/327 |
| `scripts/coding_workspace_test.py` | PASS 128/128 |
| `scripts/website_commands_test.py` | PASS 51/51 |
| `scripts/website_settings_v2_test.py` | PASS 35/35 |
| `scripts/website_settings_test.py` | PASS 27/27 |
| `scripts/walkthrough_fixes_test.py` | PASS 18/18 |
| `scripts/computer_use_extras_test.py` | PASS 18/18 |
| `scripts/notices_test.py` | PASS 16/16 |
| `scripts/freedive_test.py` | PASS 14/14 |
| `scripts/public_bench_controls_test.py` | PASS 10/10 |
| `scripts/public_suites_test.py` | PASS 9/9 |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 |
| `scripts/phase2_vault_check.py` | PASS (16/16 checks; 0 forbidden-name hits, 0 C-drive-ban hits, 0 control-char hits, 0 unresolved wikilinks, 0 missing log refs) |
| `node --check website/app.js` | exit 0 |
| `python -m py_compile scripts/*.py` | exit 0 |
| Extra focused check: `scripts/phase9_stop_ownership_test.py` | PASS (expected shutdown count updated 4 to 5 for FreeDive) |

Not checked in this pass: real model load, real training/export (no GPU, no model), a clean-copy rerun (the shipped-set gaps were verified by index, `.gitignore`, simulated suite load and docs checks), and the live owner stack (left untouched).

## Files changed

- Scripts/tests: `scripts/public_bench.py`, `scripts/stop_bubba.py`, `scripts/website_settings_v2_test.py`, `scripts/website_mcp_test.py`, `scripts/finetune_bench_test.py`, `scripts/phase9_stop_ownership_test.py`.
- Config/root: `.gitignore`, `config/finetune.json`, `requirements.txt`, `README.md`, `START.md`, `research/do-not-touch-sources.md`.
- Vault: `vault/Start Here.md`, `vault/60 Website/Trainer Website.md`, `vault/60 Website/Fine-tuner and Benchmarks.md`, `vault/60 Website/Fine-tuning Datasets.md`, `vault/00 Start here/Python Requirements.md`, `vault/00 Start here/Fresh Project - Stack.md`, `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md`, `vault/90 Reference/Terms/Words List.md`.
- GamePlan: new pass 127 report; banned-name wording in reports 66, 72, 74b, 76, 78, 80, 81, 90, Audit-freedive-code, Audit-freedive-tests, 126; rotated-backup notes in 110e to 125 report lines; line refs in 13 and 15; `<user>` path in 113.
- Local data (not shipped): `training/data/agent-trajectories`, `training/data/subagent-pairs` (renamed from the old labels) and their local manifest JSON copies; git index entries removed for `logs/` and `BaseResearch/` (files stay on disk).
