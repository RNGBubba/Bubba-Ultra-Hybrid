# Pass 129: release gaps 2 fixed

Date: 2026-12-28. Base HEAD: `5009ead87e06e977528d0f23681c69ca07d2a82c`. Pass edits are local only; nothing was pushed. Work used the project drive only; no file was written outside the project and its the project drive clone/temp folders. No model was loaded, no training ran and no GPU work was done. The pass pre-edit backup ran first and returned PASS (`logs/pass129-backup*`).

**Verdict: all pass 128 gaps are closed.** N1 to N5 and G11 are fixed and proved. G4 needed no code change: our own files have 0 vendor words, and the 52 unchanged third-party files under `tools/` keep 851 words because their licence requires keeping those files intact; the report and vault now say plainly that the scan covers our files and never claim zero everywhere.

## 1. Gaps, changes and proof

| Item | Status | What changed | Proof |
| --- | --- | --- | --- |
| N1 HIGH: Fine-tuner guard blocked in a clean clone | **FIXED** | The guard and page name the missing official leak-check data and give the fetch command; START and the Fine-tuner note give the same step. | Guard status/message and clone Fine-tuner checks; docs match. |
| N2 HIGH: licence CRLF in a clone | **FIXED** | `.gitattributes` marks every licence and notice file `-text`, including the `tools/` copies. | Fresh clone with `core.autocrlf=true`: notices 16/16 and licence bytes match. |
| N3 MEDIUM: fine-tune test not clean-copy safe | **FIXED** | Temp fixtures for guard data, converters and the Ornith model; local-only checks skip with clear reasons; real assertions stay. | Repo 437/437 PASS; clone 405/405 active checks PASS with 18 local-only checks skipped. |
| N4 LOW: stop ports and silent FreeDive step | **FIXED** | `stop_bubba.py` logs `[ok]`, `[skip <reason>]` or `[fail]` for every shutdown request and prints the real ports it verified. | `phase9_stop_ownership_test.py` PASS; code lines cited below. |
| N5 LOW: wording | **FIXED** | `install-offline.cmd` folder named; 2,306 tracked files under `tools/` with 150 tool program files; design-note missing script name removed. | README 73 lines with six sections; grep checks below. |
| G11: vault check fails in a clone | **FIXED** | `phase2_vault_check.py` uses a local-only list matching the docs; missing local-only refs are counted with a printed note; missing shipped files still fail. | Repo vault check PASS; clone vault check PASS. |
| G4 note: vendor words in third-party files | **NO CODE CHANGE** | Scope wording only: own files 0, third-party `tools/` 851 words in 52 files, unchanged for licence. | Scanner run on tracked text files; README/vault wording check. |

### N1: leak-check data in plain words

- `scripts/trainer_data.py` lines 112-150 and 185-195 add the plain missing-data message and fetch command to the guard errors; lines 847-855 make the trainer CLI default to the same data folder; lines 949-999 add `GUARD_DATA_SOURCES`, `GUARD_ONLY_COMMAND`, `GUARD_NOT_DOWNLOADED_MESSAGE`, `benchmark_data_dir()` and `benchmark_data_status()`.
- `scripts/finetune_service.py` line 555 returns `leak_guard` status in the Fine-tuner options; line 680 resolves the data folder through the shared helper.
- `website/index.html` line 1006 adds the `ft-guard-note` status line; `website/app.js` lines 2945-2965 show/hide the plain message and command in the Fine-tuner tab; `website/styles.css` lines 1541-1542 style it.
- `START.md` line 23 (section 2) and lines 143-150 (section 7) name the missing official data and the command `python -B scripts/fetch_public_benchmarks.py --only gpqa_diamond,mmlu_pro,mmlu_redux,supergpqa,ifeval,hmmt`. `README.md` line 30 names the missing data and the fetch script. The Fine-tuner vault note has a new section at line 34 with the same step.
- Proof: the guard status returns `ready: false` with that command when the data folder is empty, and the clone Fine-tuner tests show the page note and the command in the refusal text. In a clean clone the later tool-chat and vision row tests reach their normal assertions instead of stopping at the guard.

### N2: licence and notice line endings

- `.gitattributes` lines 3-14 mark `**/LICENSE*`, `**/LICENCE*`, `**/COPYING*`, `**/NOTICE*`, the root variants, `MODEL-LICENCES.md` and `THIRD-PARTY-NOTICES.md` as `-text`; `tools/llama.cpp/b13435/LICENSE`, `LICENSE-LLVM-OpenMP`, `tools/llama-swap/v284/LICENSE.md` and `website/vendor/LICENSES.txt` all report text attribute `unset` from `git check-attr text`.
- Proof: fresh `git clone` with `core.autocrlf=true`; SHA-256 and bytes of `tools/llama.cpp/b13435/LICENSE` equal the repo; `notices_test.py` passes 16/16 (log `logs/pass129-clone-notices.out`). In pass 128 this check failed 15/16 on the same clone setting.

### N3: clean-copy-safe fine-tune test

- `scripts/finetune_bench_test.py` lines 55-93 add `GUARD_FIXTURE_RELS` and `make_guard_fixture()` creating tiny valid files for the seven official sources in the temp folder; lines 621-640 detect missing local-only data, create the guard and converter fixtures and set test env seams; lines 1071-1076 use a tiny fake model for the Ornith config check.
- Local-only skips with clear reasons are at lines 746, 1033, 1139, 1157, 1171, 1257-1260, 1363, 3639, 6082-6097, 6130, 6248-6265, 6489-6491, 8527, 8980, 9004, 11441-11444, 12708-12710 and 13034-13036. They cover absent training bases, six-set downloads, the official IFEval scorer, official benchmark data and the S7 tokenizer. Repo checks keep their real assertions and counts.
- `scripts/export_trainer_target.py` lines 45-48 add the root-scoped `BUBBA_TRAINING_DIR` test seam; `scripts/trainer_data.py` lines 847-855 add the matching `BUBBA_BENCHMARK_DATA_DIR` default path in the CLI.
- Dry-run wait limits were raised at lines 1557, 1574, 1584, 1597 and 1619 to 120/60/180/30/60 s. The first clean-clone run let the dry run reach only step 19 of 40 inside the old 30 s limit, which failed 4 cascading checks; no assertion changed, and the clean-clone retry then passed 405/405 active checks with 18 local-only checks skipped.
- Proof: repo `scripts/finetune_bench_test.py` PASS 437/437. Clean clone: PASS (405/405 active checks; 18 local-only checks skipped with reasons).

### N4: real stop ports and FreeDive log

- `scripts/stop_bubba.py` lines 216-240: `request_service_shutdown()` logs `[skip]` with the reason when a service is already stopped, has no recorded pid, or closes before the POST, logs `[ok]` on HTTP 200 and `[fail]` otherwise. This runs for FreeDive on 8090 like every other service.
- `scripts/stop_bubba.py` lines 435-436 build `ports_used` from `ALL_PORTS` and print `Stop verified: ports <real sorted ports> are closed.` instead of a fixed 8080-8090 list.
- Proof: `scripts/phase9_stop_ownership_test.py` PASS, including `stop_closed_port_skip_logged`; full repo suite log `logs/pass129-suite-repo/phase9_stop_ownership_test.out`. Clone suite runs the same test and gets PASS (`logs/pass129-suite-clone/phase9_stop_ownership_test.out`).

### N5: wording

- `README.md` line 26 says `tools/` holds 2,306 tracked files, with 150 llama.cpp plus llama-swap program files and the rest FreeDive's vendored runtime. `START.md` line 43 says the same.
- `README.md` line 29 gives the full path `tools/freedive/vendor/install-offline.cmd`.
- `README.md` line 30 and `START.md` line 23 add the missing official benchmark data and fetch command.
- `vault/60 Website/Trainer Sidecars Design.md` line 101 no longer names `scripts/eval_trainer_target.py`; it says a target evaluation helper is planned and not in the tree.
- Proof: `wc -l README.md` = 73; `grep -c '^## ' README.md` = 6; `git ls-files tools | wc -l` = 2,306; `git ls-files tools/llama.cpp tools/llama-swap | wc -l` = 150; the design note has no `eval_trainer_target` string.

### G11: vault check knows local-only artifacts

- New `scripts/vault_local_only.py` lines 1-48 hold the declared local-only paths: `logs/`, `backups/`, `tmp/`, `private/`, `BaseResearch/`, `models/`, `training/`, the seven official benchmark folders under `benchmarks/data/` and `benchmarks/vendor/`. The six public-style sample/manifest files under `benchmarks/data/` are not covered, so a missing shipped file still fails.
- `scripts/phase2_vault_check.py` line 56 imports the helper without shifting cited line numbers; line 256 counts a missing local-only log ref and prints the note at lines 479-480; line 951 counts local-only line-ref misses; line 1130 counts local-only backup paths; line 1090 reports `local_only_refs` and line 1133 reports `local_only_backups`.
- No evidence was deleted and the shipped-file checks still run. Proof: repo run PASS 16/16 (`logs/pass129-phase2-final.out`); clone run PASS 16/16 (`logs/pass129-clone-phase2.out`): 1,839 log refs checked with 0 missing and 1,781 expected local-only; 5 expected local-only line refs; 29 expected local-only backup paths; shipped-file misses would still fail.

### G4: vendor-word scan scope

- No code change was needed: the pass 128 scan correctly found 0 words in our own files and 851 words in 52 unchanged third-party FreeDive files under `tools/`, whose licence requires keeping them intact.
- Pass 129 reran the same nine-name case-insensitive scan on tracked text files: own shipped files 499 files, 0 words; `tools/` 2,049 text files, 851 words in 52 files (`logs/pass129-g4-scan.out`). This report and the vault notes say plainly that the scan covers our files, and no shipped doc claims zero everywhere.

## 2. Full repo suite counts

| Check | Repo result |
| --- | --- |
| `scripts/finetune_bench_test.py` | 437/437 PASS |
| `scripts/do_not_touch_test.py` | 327/327 PASS |
| `scripts/coding_workspace_test.py` | 128/128 PASS |
| `scripts/website_commands_test.py` | 51/51 PASS |
| `scripts/website_settings_v2_test.py` | 35/35 PASS |
| `scripts/website_settings_test.py` | 27/27 PASS |
| `scripts/walkthrough_fixes_test.py` | 18/18 PASS |
| `scripts/computer_use_extras_test.py` | 18/18 PASS |
| `scripts/notices_test.py` | 16/16 PASS |
| `scripts/freedive_test.py` | 14/14 PASS |
| `scripts/public_bench_controls_test.py` | 10/10 PASS |
| `scripts/public_suites_test.py` | 9/9 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/phase9_stop_ownership_test.py` | PASS |
| `scripts/phase2_vault_check.py` | PASS (16/16) |
| `node --check website/app.js` | exit 0 |
| `python -B -m py_compile scripts/*.py` | exit 0 |

Full repo logs are in `logs/pass129-suite-repo/` and `logs/pass129-suite-repo/summary.txt`.

## 3. Clean clone proof and counts

Clone: `git clone -c core.autocrlf=true the project root <local clone folder>` with `TMP` and `TEMP` under `tmp`; the clone was deleted at the end. It contains no `logs/`, `backups/`, `training/`, `models/`, official benchmark data or `benchmarks/vendor`.

| Suite (clone) | Clone result |
| --- | --- |
| finetune_bench | 405/405 active checks PASS; 18 local-only checks skipped with reasons |
| do_not_touch | 327/327 PASS |
| coding_workspace | 128/128 PASS |
| website_commands | 51/51 PASS |
| website_settings_v2 | 35/35 PASS |
| website_settings | 27/27 PASS |
| walkthrough_fixes | 18/18 PASS |
| computer_use_extras | 18/18 PASS |
| notices | 16/16 PASS |
| freedive | 14/14 PASS |
| public_bench_controls | 10/10 PASS |
| public_suites | 9/9 PASS |
| no_hardcoded_pc | 4/4 PASS |
| phase9_stop_ownership | PASS |
| phase2_vault_check | PASS (16/16) |
| node --check on website/app.js | exit 0 |
| py_compile on scripts/*.py | exit 0 |

Clone logs are in `logs/pass129-suite-clone/` and `logs/pass129-suite-clone/summary.txt`; the vault check clone output is `logs/pass129-clone-phase2.out`.

## 4. Gaps left

None. G4 remains a scope statement, not a code gap: the 851 third-party words under `tools/` stay because those files are unchanged upstream and their licence requires keeping them intact.
