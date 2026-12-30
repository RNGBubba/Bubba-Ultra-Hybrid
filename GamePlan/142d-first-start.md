# Pass 142d: first start setup questions

Note: the temporary `AI` start names were removed before release; this report uses the final `Start-Bubba.cmd` and `Start-Bubba.sh` names.

Date: 2026-12-29. Repo: `the project root`, branch `main`, start HEAD `1c1f30e`. No push. Local commit stays on `main` as MrBubba; pushed: no.

## Outcome

Pass 142d. The first run of `Start-Bubba.cmd` (Windows) and `Start-Bubba.sh` (Git Bash on Windows; other systems exit with a plain Windows-only message) now asks plain setup questions, creates every BubbaAI folder inside the chosen folder, writes the answers to config, and starts the stack. Later runs with setup done ask nothing. The live run passed 11/11 checks; the new unit test passed 25/25. The owner stack is left running and healthy on 8080, 8084, 8087, 8088, 8089 and 8090, with FreeDive off and consent cleared.

## Backup

`python -B scripts/backup.py --label "pre-142d-first-start"` printed `RESULT: PASS`. Log: `logs/backup-20261228-220901.txt`; backup `backups/slot1/2026-12-28`; size 590 files / 30,095,693 bytes; backups total after = 253,973,448 bytes.

## What changed

- New wizard: `scripts/first_start.py`. Entry `run_setup` (`scripts/first_start.py:756`) asks the questions in order; `run_if_needed` (`scripts/first_start.py:1065`) skips everything when `config\setup.json` has `first_start_done: true`; `parse_setup_flags` (`scripts/first_start.py:145`) handles `--first-start`/`--setup` and `--models-dir PATH`.
- Question 1, folder: `normalize_folder` (`scripts/first_start.py:194`) accepts any local folder on any drive and takes the default `model` folder beside the script on Enter. `existing_folder` (`scripts/first_start.py:177`) skips the question only when `config\paths.json` holds an explicit `data_root` that exists; the shipped relative `models` key is not treated as a chosen data folder. Pass an override flag to change it.
- Question 2, requirements: `check_requirements` (`scripts/first_start.py:307`) checks Python 3.12+, curl, bundled tools, NVIDIA GPU and the packages in `requirements.txt`. It asks install now or leave to me. Install now runs `install_requirements` (`scripts/first_start.py:377`) with pip `--target <chosen>\python-packages`, saves step progress, and resumes after the restart; leave to me prints the plain pip command.
- Question 3, models: `call_download_script` (`scripts/first_start.py:441`) calls `download-bubba.cmd` on Windows (or `download-bubba.sh`) with `<chosen>\models`. The wizard holds no model URLs or file list; the download scripts stay the one place for both.
- Question 4, extras: free space at the chosen folder is printed before the download question; busy ports come from `ports_in_use` (`scripts/first_start.py:432`). A busy port prints the port and pid: Enter retries, `q` pauses with answers saved and the next start resumes without re-asking. Optional fine-tuner answers ask whether training is used, then the Hugging Face base folder and datasets folder; folders are created and the datasets folder is written to `finetune.json` `datasets_subdir`.
- Config write and folder creation: `update_configs` (`scripts/first_start.py:506`) shows the config files to change and asks yes first, copies old configs to `<chosen>\backups\setup-config-<stamp>`, rewrites absolute folder paths in paths, drafter, ornith, memory, jspace, graph, website, freedive and finetune configs, creates every writable folder inside the chosen folder, and runs `phase3_slot_config.py` when model files are present. `_map_model_path` (`scripts/first_start.py:478`) also remaps absolute model paths from the old chosen folder when setup is rerun with a new folder. If the download was declined and model files were absent, `pending_generator` is saved; `_finish_pending_generator` (`scripts/first_start.py:1040`) runs the generator on a later start once the model files arrive, with no questions asked. Setup state is in gitignored `config/setup.json`.
- Paths support: `scripts/bubba_paths.py` adds optional `data_root` (`data_root_from_raw` `scripts/bubba_paths.py:35`, `resolve_data_root` `scripts/bubba_paths.py:52`). `read_paths` (`scripts/bubba_paths.py:64`), `load_paths` (`scripts/bubba_paths.py:124`) and `save_paths` (`scripts/bubba_paths.py:210`) accept folder keys inside the install root or inside `data_root`; UNC paths and `..` stay refused; `tools`, `website` and `vault` stay shipped in the install folder.
- Start wiring: `scripts/start_bubba.py` calls the wizard in `__main__` (`scripts/start_bubba.py:644`), adds `<data_root>\python-packages` to `PYTHONPATH` (`scripts/start_bubba.py:462`) and re-execs after setup so the new paths load. `_website_data_dir` (`scripts/start_bubba.py:41`) reads the website data folder from config.
- Launchers: `Start-Bubba.cmd` (Python 3.12 check) and `Start-Bubba.sh` (same check, sets `BUBBA_LAUNCHER=sh` so the wizard calls the `.sh` download script) both run the same `scripts/start_bubba.py`.
- Docs and vault: `README.md` stays 77 lines; `START.md` section 5 and 6 describe the first-start questions; `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md`, `vault\00 Start here\Fresh Project - Stack.md` and `vault\10 Model\Get the Models With One Script.md` have Pass 142d sections; `scripts/doc_truth_checks.py` lists `first_start_test.py` 25/25; `GamePlan\README.md` stays 80 lines and gets the 142d row.

## Live checks (11/11 PASS)

Evidence: `logs/qa/142d-first-start/live.json` and `logs/qa/142d-first-start/*.txt`. Fresh copies were made under `tmp\qa142d\` with real `scripts`, config, website, download scripts, launchers and linked tool/vault files; the owner config and data folders were not touched. This 11/11 live run was recorded before the review fixes that added explicit-`data_root` only skipping, old-folder model path remapping, and the pending generator after a declined download; those three paths are covered by the new unit checks (25/25), not by a second live run.

| Check | Result | What was observed |
| --- | --- | --- |
| fresh_cmd_default_run | PASS | `Start-Bubba.cmd --no-browser` on a fresh copy asked the folder with default `model` beside the script, accepted Enter, checked requirements, offered the download (declined), wrote config and started all six ports. |
| fresh_cmd_models_logs_data_inside_chosen | PASS | `paths.json`, `setup.json` and generated files held the default `fresh-cmd\model`; the `models`, `logs`, `data` and other folders were inside it; logs and data files appeared there after start. |
| real_download_scripts_accept_target_dry_run | PASS | Real `download-bubba.cmd` and `download-bubba.sh` copied into the fresh copy accepted a chosen target folder with `--dry-run`, showed `Space needed: 12707151680` and `RESULT: PASS`. |
| fresh_cmd_stop_clean | PASS | `Stop-Bubba.cmd` stopped the fresh stack and all standard ports closed. |
| fresh_cmd_second_run_asks_nothing | PASS | Second run of `Start-Bubba.cmd` asked none of the setup questions and started directly. |
| fresh_sh_custom_folder_download_generator | PASS | `bash Start-Bubba.sh` on a fresh copy took a non-default folder on another folder path, called the download script with `<chosen>\models` (a stub that wrote 8 tiny files), wrote setup answers including the two fine-tuner folders, created those folders, wrote `llama-swap.yaml` with the chosen models paths, and started all six ports. |
| fresh_sh_logs_data_inside_chosen | PASS | Chosen-folder logs, memory, jspace, graph and website data existed; the owner folder stayed untouched. |
| fresh_sh_second_run_asks_nothing | PASS | Second `.sh` run asked nothing and started the stack. |
| missing_requirement_install_now_live | PASS | A fresh copy with a local dummy wheel requirement answered install now: the wizard installed the wheel into `<chosen>\python-packages`, printed `Requirement install finished`, resumed without re-asking, and all six ports answered 200. |
| port_in_use_detected_and_quit_pauses | PASS | With a listener on 8089 the wizard printed `Port 8089 is already in use`, asked to close it or type `q`; `q` printed `Setup paused`, saved answers with `first_start_done: false`, and did not write config or start services. |
| port_retry_resumes_without_reasking | PASS | After the listener closed, the next run resumed from saved answers without asking the folder/download questions, printed `Port check OK`, wrote config and started all six ports 200. |

The "leave to me" answer is covered by the fresh cmd and fresh sh runs (requirements kept and plain pip command shown) and by the new unit test; the download declined path is covered by the fresh cmd and fresh port runs.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/first_start_test.py` | PASS 25/25 |
| `scripts/launcher_check.py` | PASS 35/35 |
| `scripts/test_download_scripts.py` | SUMMARY: PASS, 55 ASSERT PASS lines |
| `scripts/phase9_config_validate_test.py` | PASS 79/79 |
| `scripts/phase9_paths_web_test.py` | PASS 40/40 |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 |
| `scripts/banned_names_scan_test.py` | PASS 1/1 |
| Live harness (fresh copies, evidence `logs/qa/142d-first-start/live.json`) | PASS 11/11 |

`launcher_check.py` first failed `install_docs_are_consistent` because the START.md rewrite dropped the phrase `any fresh copy, clone or moved folder`; START.md got the phrase back and the suite passed 35/35.

## Review and Doc Auditor

- Review sub-agent pass 1 found 2 HIGH and 1 MEDIUM gaps: shipped relative `models` key was treated as a chosen data folder; a declined download left `llama-swap.yaml` stale after models arrived on a later start; rerunning setup did not remap absolute model paths from the old folder. All three are fixed, with three new unit checks (`first_start_test.py` 25/25): `shipped_models_folder_is_not_a_chosen_folder`, `pending_generator_updates_on_later_start` and `map_model_path_remaps_old_absolute_models`. LOW doc polish fixed too (`README.md` line 29 clarified, `GamePlan/README.md:78` duplicate filename removed).
- Review sub-agent pass 2: CLEAN on the fixes; it asked for the owner `config\setup.json` marker to exist, the report to say the live run predates the review fixes, and the review section to be updated. All three are done.
- Doc Auditor: PASS. First run failed `report_line_refs` because the new `doc_truth_checks.py` entry shifted an old report ref by one line and two `scripts/start_bubba.py` refs in this report were off; the entry was merged onto the existing launcher line and the two refs corrected to `scripts/start_bubba.py:489` and `scripts/start_bubba.py:345`. Final `python -B scripts/phase2_vault_check.py` printed `RESULT: PASS`.

## Limits and what was not tested

- The port set is fixed in `scripts/service_guard.py`; a busy port is reported and the user closes it or pauses, rather than renumbering ports.
- The `.sh` twin was run under Git Bash on this Windows PC, not on a real Linux or macOS machine.
- The download step was tested with real scripts in `--dry-run`, and with a stub download script writing small files; no full 12.71 GB network download was run.
- The automatic requirement install was tested with a local dummy wheel; the full `requirements.txt` packages (torch, transformers and the rest) were not downloaded live on this PC. The unit test covers the missing-package parsing and install/resume flow.
- No live test used a `C:` target folder; `data_root` accepts any local drive (the the project drive chosen folder and a non-default folder were tested) and the no-hardcoded test passes.
- The Windows launcher was run with `cmd /c` and stdin lines, not by a real Explorer double-click.
- Owner normal starts are marked complete with a local ignored `config\setup.json` (`first_start_done: true`, empty `data_root`), so the owner's existing stack skips the wizard; the marker is not committed.
- A declined download followed by a later download and Start is covered by unit check `pending_generator_updates_on_later_start`; it was not repeated live after the review fixes.

## Owner items

- Nothing needed to use the build. To see the first-start questions on the owner PC, run `Start-Bubba.cmd --first-start` or delete the ignored `config\setup.json` and start again.
