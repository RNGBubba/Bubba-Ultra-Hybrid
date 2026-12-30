# Pass 106a — No hard-coded PC rules or drive letters in shipped code

Date: 2026-12-27. Start HEAD: `a89627f` (pass 105b). Owner request: "nothing write to c is only my pc, dont hard code it". The rule "nothing may write to C:" is the owner's PC rule only. Any other user may install on C: and use C:, so the shipped product must carry no hard-coded drive block, no hard-coded install path and no private folder name. Light checks only: no GPU, no stack start, no model load, no real data touched.

## 1. Inventory of every hard-coded drive letter and path rule found at start

### 1a. Deny-list source and scope wording (case a)
- `config/freedive.json:14` — `denyListFile` pointed at `private/computer-scope.json`; `_comment` named the private list.
- `scripts/freedive_bridge.py:95` — fallback path `private/computer-scope.json`; `scripts/freedive_bridge.py:182` scope wording "FreeDive must never touch the system drive or the private folders listed for this PC".
- `scripts/freedive_service.py:134` — fallback path `private/computer-scope.json`.
- `scripts/freedive_helper.py:8` — docstring "never the system drive profile".
- `website/index.html:1419,1424,1429` (pass-104 wording) — scope rule text with "never touch the system drive".
- `website/app.js:8580` — label "Private places on this PC".
- `vault/60 Website/Tools, browser and computer/FreeDive Computer Use.md:19,53,62` — scope rule, system-drive wording and private file name.
- `vault/85 Computer Use/Computer Use Scope and Stop.md:27` — private file name.
- `vault/90 Reference/Terms/Words List.md:324` — scope rule row.
- `GamePlan/104-freedive-build.md:8,9,33` — private file name and old shipped scope wording.
- `GamePlan/Audit-freedive-docs.md:116,131,155,159,163,301,348` — audit text with system-drive rule and private file name.
- `scripts/freedive_test.py:430` — direct read of `private/computer-scope.json` (failed on a fresh install with no private folder).
- `private/computer-scope.json` and `private/machine-rules.md` — owner-only, private, unchanged, not tracked.

### 1b. Other hard-coded drive paths and drive assumptions (case b)
- `config/finetune.json:2,9,11,22,24,36,38,42,44,67,69,425,427,460,462,495,497,536,538,577,579,618,620,653,655` — `{python}` and `scripts/...` in every trainer, export, re-embed and recall command.
- `config/freedive.json:17-22` — `C:/Program Files...` browser candidates.
- `scripts/bubba_vision_trainer.py:147` — error text `{python}`.
- `scripts/export_finetune_model.py:10` — docstring `{python}`.
- `scripts/diagnostic_bench.py:5948` — benchmark prompt `open C:\Bubba\logs\run.txt`; `:4891` read `local_trainer_command[0]` as a drive path.
- `scripts/fetch_public_benchmarks.py:313,327` — "on E:" wording.
- `scripts/bubba_trainer.py:48` — comment "never the system drive".
- `scripts/freedive_test.py:148-150` — `C:/Program Files` fallback strings.
- `scripts/finetune_bench_test.py:671,1099,1212,1247` — read `local_trainer_command[0]` as the training Python path; `:1706-1713` required `venvs` in the first command token; `:2521,2524,2527,3843` are test fixtures that use C: paths to test parsing/refusal (kept as fixtures).
- `scripts/finetune_worker.py:209` — docstring example with a drive path.
- Other test fixtures that use C: on purpose to prove drive-relative path refusal: `scripts/coding_chat_test.py:608`, `scripts/coding_workspace_test.py:495`, `scripts/phase9_config_validate_test.py:138,154`, `scripts/phase9_service_guard_test.py:2149`, `scripts/phase9_stop_ownership_test.py:391`.
- `LICENSES/README.md:20` — provenance path `the FreeDive source folder\LICENSE`.
- `vault/60 Website/Fine-tuning/Own Trainer Design.md:44,60`, `vault/60 Website/Fine-tuning/Trainer Sidecars Design.md:90`, `GamePlan/49-trainer-sidecars-design.md:222,261`, `GamePlan/52-trainer-sidecars-build.md:86`, `GamePlan/66-finetuning-datasets.md:5`, `GamePlan/48-own-trainer-design.md:10,95` — historical design notes that assumed any local drive or a system-drive ban.
- Historical vault notes under `vault/00 Start here/`, `vault/20 Server and engine/`, `vault/Start Here.md` list `...` as the author's install folder; `vault/Start Here.md:7` already carries the reader note that these are the author's folder and readers use `config\paths.json`.
- Private folder names in public tree: `GamePlan/09-swarm-audit-c-docs.md:67` and `GamePlan/10-swarm-round2-c-docs.md:108` quoted the owner's private folder list. `GamePlan/04-research-1.md:46` has the vendor URL `lmstudio.ai` (not a path rule).
- Not public or not ours: `config/phase*-snapshots/` (ignored snapshots with old E: paths), `website/data/benchmarks/runs/...` (real historical run data with E: paths, untouched), `tools/freedive` upstream source and vendored wheels (external code; `C:\Windows` fallback in its own provider), `tmp/` (ignored).

## 2. What changed

### Deny list now comes only from the user's own file
- New `config/computer-scope.json`: ships empty (`drives: []`, `folders: []`, `paths: []`), editable by hand or in Settings. It is a normal `config/*.json` file, so it appears in Settings under Advanced with three editable lists: Blocked drives, Blocked folder names, Blocked full paths.
- `config/freedive.json`: `denyListFile` is now `config/computer-scope.json`; comment says the list is the user's own and empty blocks nothing.
- `scripts/freedive_bridge.py`, `scripts/freedive_service.py`, `scripts/freedive_helper.py`: load the user list from `denyListFile` (default `config/computer-scope.json`). An optional owner-private list (`private/computer-scope.json`) is read only when it exists on that PC and its rules are merged. No drive or folder is hard-coded in code or config. Fresh install with no private file has an empty deny list.
- `scripts/freedive_service.py` now accepts an install root (defaults to the repo root), so all FreeDive data, shots, token and deny-list paths resolve under the configured install folder, not an assumed E: folder. Browser candidates in `config/freedive.json` use `%ProgramFiles%` / `%ProgramFiles(x86)%` environment tokens and are expanded at run time.
- Scope wording is neutral everywhere: `website/index.html`, `website/app.js`, `scripts/freedive_bridge.py`, `vault/60 Website/Tools, browser and computer/FreeDive Computer Use.md`, `vault/85 Computer Use/Computer Use Scope and Stop.md`, `vault/90 Reference/Terms/Words List.md`. The text now says the rule is the user's deny list (empty by default; edit it in Settings), not a built-in system-drive ban.

### Finetune and trainer commands are relative to the install folder
- New `scripts/command_paths.py`: resolves `{python}` to `config/finetune.json` `trainingPython` (empty means a venv inside the install folder if present, else the Python running the site) and resolves relative script tokens such as `scripts/bubba_trainer.py` against the install root.
- `config/finetune.json`: new `trainingPython` setting (empty by default); all `fixed Python paths` changed to `{python}`; all `scripts/...` changed to `scripts/...`. Commands stay portable on any drive.
- `scripts/finetune_service.py`, `scripts/auto_merge.py`, `scripts/export_trainer_target.py`, `scripts/diagnostic_bench.py` resolve commands through `command_paths` before running. `scripts/finetune_bench_test.py` resolves the training Python the same way instead of reading a drive path from the command.
- Removed drive and system-drive wording from `scripts/bubba_vision_trainer.py`, `scripts/export_finetune_model.py`, `scripts/diagnostic_bench.py`, `scripts/fetch_public_benchmarks.py`, `scripts/bubba_trainer.py`, `LICENSES/README.md`.

### Guard test and docs
- New `scripts/no_hardcoded_pc_test.py` (4 checks): (1) shipped config has no drive paths and the deny list ships empty; (2) public tree has no drive-block rule and no owner-private folder name (names come from the private file if present, URLs stripped); (3) fresh install on a fake install root with no private file has an empty deny list, blocks nothing for C/E/F paths and redirects no FreeDive data/deny path to the repo or private folder; (4) when the owner-private list is present, its drive and folder rules still block in bridge and service (skipped cleanly on a fresh install).
- `scripts/freedive_test.py` no longer requires `private/computer-scope.json` to exist and checks `denyListFile` is `config/computer-scope.json`.
- Redacted private folder names from `GamePlan/09-swarm-audit-c-docs.md:67` and `GamePlan/10-swarm-round2-c-docs.md:108`; neutralised system-drive wording in `GamePlan/49-trainer-sidecars-design.md`, `GamePlan/66-finetuning-datasets.md`, `GamePlan/Audit-freedive-docs.md`, `vault/60 Website/Fine-tuning/Own Trainer Design.md`, `vault/60 Website/Fine-tuning/Trainer Sidecars Design.md`.
- Updated line refs in `GamePlan/78`, `GamePlan/81` and `GamePlan/89` that pointed at shifted lines in `scripts/finetune_service.py`, `scripts/auto_merge.py` and `scripts/diagnostic_bench.py`.

## 3. Checks run (light, real results)

| Check | Result | Log |
| --- | --- | --- |
| `python -B -m py_compile` on all changed scripts + `node --check website/app.js` | PASS | run output in this pass |
| `scripts/no_hardcoded_pc_test.py` (new) | **4/4 PASS** (fake root fresh install and owner private list both proved) | `logs/pass106a-no-hardcoded-pc-test.txt` / `.json` |
| `scripts/freedive_test.py` | **14/14 PASS** | `logs/pass104-freedive-test.txt` / `.json` |
| `scripts/freedive_runtime_test.py` | PASS (exit 0) | run output in this pass |
| `scripts/website_settings_test.py` | **27/27 PASS** | run output in this pass |
| `scripts/website_reasoning_test.py` | **13/13 PASS** | run output in this pass |
| `scripts/phase2_vault_check.py` | **PASS** (427 public files, 0 forbidden names, 0 drive-rule hits, 0 control chars) | `logs/phase2-vault-check.json` |
| `scripts/phase9_config_validate_test.py` | 1 pre-existing fail: `service_has_no_prompts_or_test_words` because unmodified `scripts/website_service.py` contains "You are Bubba"; not caused by this pass | run output in this pass |

Proven on the owner's PC: with `private/computer-scope.json` present, `no_hardcoded_pc_test` check 4 loaded 1 drive and 14 folder/path entries and both the bridge and the service blocked them. Proven for a fresh install: check 3 used a fake install root with only `config/freedive.json` and `config/computer-scope.json`, no private folder; deny list was empty, C/E/F paths were not blocked, and all data/shot/deny paths stayed under the fake root.

Not run: no model load, no GPU, no stack start, no real FreeDive runtime, no real training, no real website data change.

## 4. What the owner must do

1. Restart the website service (and the FreeDive service if it is running) to load the new code and config: `Stop-Bubba.cmd`, then `Start-Bubba.cmd`.
2. Nothing is needed for his own deny list: `private/computer-scope.json` stays in place and is still loaded at run time, so C: and his F: folders stay blocked on his PC. `config/computer-scope.json` stays empty and is now visible and editable in Settings > Advanced.
3. If he runs real local training, set `trainingPython` in `config/finetune.json` (via Settings or by hand) to his training Python path (for example the old `{python}` on his PC). It is no longer hard-coded in the shipped config; empty uses a venv in the install folder or the site Python.
4. Commit is local only with identity MrBubba (no push).
