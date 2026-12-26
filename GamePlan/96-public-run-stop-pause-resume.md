# 96 — Stop, Pause and Resume on public benchmark runs

Date: 2026-12-26. Pass 96. No GPU, no model load, no training and no real benchmark run. No browser page was viewed; the page changes were checked in the source files and with `node --check website/app.js` only. The evidence is code, fake models and fixtures.

## 1. Backup first

- Standing rule: one main backup never deleted, 5 rotating slots, hard cap 400 GB.
- Command: `python -B scripts/backup.py --label pass96-pre-edit --log logs\pass96-pre-edit-backup.txt`.
- Result: PASS. Slot1 `2026-12-26`: 278 files, 14,776,247 bytes. Backups total after: 238,646,631 bytes (cap 429,496,729,600 bytes, 429,258,082,969 bytes left). Vault (51 files), scripts (186), config (29) and website (11) trees match the live copies by SHA-256. Log: `logs\pass96-pre-edit-backup.txt`.

## 2. What changed on card F (08 Benchmarks)

- **Three buttons beside the progress area:** card F "Run a public benchmark" now has a control row `#pb-run-controls` between the `#pb-progress` block and the form. It holds **Stop** (`#pb-run-stop`), **Pause** (`#pb-run-pause`), **Resume** (`#pb-run-resume`) and a status line `#pb-run-control-status`. They act on the run that is going now, whether it is one benchmark or the `all` sweep.
- **Honest states:** Stop and Pause are disabled when no public run is going now. Pause is also disabled once Pause or Stop was pressed for this run. Resume is disabled when there is nothing to resume (no paused, stopped or failed public run or sweep) or while another request is going. Every state is refreshed by `pbSyncRunControls` from the live progress and the saved runs list.
- **Plain refusals and double press:** a second Pause or Stop, a Pause after Stop, a Run while another run or resume goes, a Resume with nothing to resume, and a Pause or Stop while nothing runs all return plain words and never start a second run or resume. The page guards the buttons with a busy flag, and the service guards the active run under its lock, so two fast presses cannot start two runs.
- **How-to text:** the folded "How a public run works and what the progress bar shows" panel now explains Stop, Pause, Resume, the GPU-clear rule for Stop and the saved-runs resume by item id. All old element ids, the pass 94 compact layout, real tabs, no login gate and the hand-made look stay.
- **Paused look:** the new CSS classes `.pb-run-controls`, `.bm-progress.is-paused`, `.bm-progress-pill.is-paused`, `.bm-progress-bar.is-paused span` and `.bm-progress-step.is-paused` show the paused state in the pill, bar and finish line. The progress bar stays at the same count and percent when a run pauses.

## 3. Pause

- **When:** the runner checks the control flag at safe points: before the plan, before each mode or benchmark step, and at the start of each item. A Pause pressed during item N lets item N finish, save its answer and update the bar, then stops before item N+1. No new item is sent.
- **Saved as paused:** the run record is saved with `state: "paused"`, `error: null`, `score: null`; `progress.json` is saved with `state: "paused"` and `pause_requested: true`. Every saved answer and item id in `responses.jsonl` stays. The bar stays at its real count and percent (for example 1 of 3, 33.3) and the finish line reads "Paused: X of Y items done. Press Resume to continue from the next unsaved item; saved answers are kept." (for a sweep: "Paused: B of T benchmarks, X of Y items done. ...").
- **Sweep:** on the `all` sweep, Pause stops the whole sweep at a safe point inside the current benchmark; later benchmarks and modes stay `waiting`. The child run that was going is saved as `paused` with its own answers kept. Resume carries the sweep on from the next unsaved item.

## 4. Stop and the GPU-clear rule

- **Clean stop:** Stop stops at the next safe point and saves the run as `stopped`, not `failed`, with `score: null` and the saved answers kept. The stop path calls llama-swap `/api/models/unload` and polls `/running` until it is readable and empty (GPU clear). Only then does the run record, `run.md` and the card say stopped. The unload record is stored in `stop_unload` with `from_mode: "the run"`, `next_mode: "stop"`, `post_status`, `running_after` and `confirmed_clear`.
- **Never stopped while the model is loaded:** if `/running` is not empty (or the unload fails) when the wait ends, the run is marked `failed`, not stopped, with `unload_unconfirmed: true` and the plain error: "Stop could not be finished: the models were not confirmed unloaded (...). The run is marked failed, not stopped, because the GPU may still hold the model. Saved answers are kept; press Resume to finish later." The saved answers remain and Resume can finish the run later.
- **Single run and sweep:** the same handler covers a single benchmark (model only or full stack) and the `all` sweep. On the sweep, Stop ends the whole sweep at a safe point between items, marks the current child stopped and the remaining children `waiting`, unloads, and confirms `/running` is empty before the sweep is reported stopped.

## 5. Resume

- **Same run:** Resume (and the saved runs list buttons "Resume this run" / "Resume this sweep") calls the existing `POST /api/benchmarks/public/run` with `resume_run_id`. The resume rule now accepts a run or sweep saved as `paused`, `stopped` or `failed`; a completed one is refused with "only a paused, stopped or failed public benchmark run can be resumed" (or "... all-benchmarks sweep ...").
- **What stays:** the same run id, the same sweep run id and child run ids, the same settings (size, configuration, mode, model, label). Items already saved are skipped by item id, so only the missing items are sent. Rows, counts, scores and the progress bar continue from the saved place. For a full-stack all-modes run, completed modes stay complete and only the unfinished modes run.
- **Control route:** new `POST /api/benchmarks/public/control` with body `{action: "pause"|"stop", run_id?}` returns 200 with `state: "pausing"` or `"stopping"` when accepted, 409 with a plain refusal when refused, and 400 on bad input ("action must be pause or stop", "run_id is not valid", "request body must be a JSON object"). It is listed in `/docs`.

## 6. Card H finding

- Card H has **no Stop or Pause controls**. Saved diagnostic runs show "Show result", a **Resume** button only when `run.resumable`, and the judge buttons. A diagnostic run only stops when the website closes (`cancel_active`). There are no `dg-run-stop`, `dg-run-pause` or `dg-run-resume` ids and no Stop or Pause button in the card H progress and run area.
- Because card H has none to copy, the new row uses the fine-tuner (card FT) button words **Pause**, **Stop**, **Resume** and the same plain refusal style. The check `pb96_page_buttons_states_wording_and_card_h_finding` records this finding.

## 7. Refusal and status wording

- Pause, nothing running: "No public benchmark run is going now, so there is nothing to pause." Pause when the only saved run is already paused: "This run is already paused. Press Resume to continue it."
- Pause twice: "Pause was already pressed for this run. It will pause after the current item finishes."
- Stop, nothing running: "No public benchmark run is going now, so there is nothing to stop."
- Stop twice, or Pause after Stop: "Stop was already pressed for this run. It will stop after the current item, unload the model and report stopped when the GPU is clear."
- A second request while one goes: "A public benchmark request is already going. Wait for it to finish, pause or stop it first; no second copy was started." Run while a run goes still returns the busy-GPU refusal that says another run is already using the GPU and to wait for it to finish.
- Resume with nothing saved: "No paused, stopped or failed public benchmark run is saved, so there is nothing to resume."

## 8. Files changed

| File | Change |
| --- | --- |
| `scripts\benchmark_service.py` | New `PublicBenchPaused` and `PublicBenchStopped` exceptions, `PUBLIC_PAUSE_MESSAGE`, `PUBLIC_STOP_MESSAGE`, `public_stop_unload_error`; per-run control registry and `_public_control_begin/_end/_attach/_point`, `_public_paused_run_id`, `public_control`, `_public_stop_unload`; `RunProgress` pause and stop flags, `mark_control`, pause finish; `build_progress_view` paused and stopped text and flags; pause and stop handlers in the single run and the full-stack mode sweep; resume accepts paused, stopped or failed. |
| `scripts\public_all_sweep.py` | Control registry begin, attach, end and safe-point checks in the sweep plan, step and item loops; inner and outer pause and stop handlers; stop unload and GPU-clear check; paused and stopped saved states; resume carries the same sweep and child ids. |
| `scripts\website_service.py` | New `POST /api/benchmarks/public/control` route (200, 409 or 400), `/docs` endpoint list entry and module docstring line. |
| `website\index.html` | New `#pb-run-controls` row with Stop, Pause, Resume and `#pb-run-control-status`; how-to text for the three controls. |
| `website\styles.css` | Control row and paused pill, bar and mode step styles. |
| `website\app.js` | New `pbRunResumeTarget`, `pbSyncRunControls`, `pbControlRun`, `pbResumeRun`; paused state in `renderPublicProgress` and saved runs list; resume buttons on paused, stopped and failed runs; busy guards, plain refusals, button bindings, paused toasts. |
| `scripts\finetune_bench_test.py` | 8 new `pb96_*` checks with the pass 95 fake llama-swap, fake stack chat and fixtures; resume message expectations in two older checks updated to "paused, stopped or failed". |
| `GamePlan\README.md` | Pass 96 loop row added; stays 80 lines with six sections. |
| `vault\70 Tests and benchmarks\Benchmarks.md` | Pass 96 section added. |
| `vault\60 Website\Fine-tuner and Benchmarks.md` | Stop, Pause and Resume on public benchmark runs (pass 96) section added. |
| `GamePlan\96-public-run-stop-pause-resume.md` | This report. |

## 9. Checks

| Check | Command | Result | Log |
| --- | --- | --- | --- |
| Fine-tuner and benchmark tests | `python -B scripts/finetune_bench_test.py` | `RESULT: PASS (412/412)`, exit 0; the 404 earlier checks stay true and 8 new `pb96_*` checks pass | `logs\pass96-finetune-bench-test.txt` |
| Vault check | `python -B scripts/phase2_vault_check.py` | `RESULT: PASS` | `logs\pass96-vault-check.txt` |
| Launcher check | `python -B scripts/launcher_check.py` | `RESULT: FAIL (26/27)`; only `live_website_data_untouched` is False (long-standing known false); the other 26 are True | `logs\pass96-launcher-check.txt` |
| Website script syntax | `node --check website/app.js` | exit 0 | `logs\pass96-node-check.txt` |

The 8 new `pb96_*` checks:

1. `pb96_pause_single_run_bar_kept_and_resume_same_run`: a model-only single run pauses after item 1; the bar stays at 1 of 3 and 33.3, the pause state and `pause_requested` are on disk, the finish line is the paused text, a second Pause, a Pause while idle, a stop while idle and a fresh Run are refused plainly, bad control input raises the plain errors, and Resume finishes the same run id, skips item 1 by item id, and a second Resume is refused.
2. `pb96_stop_single_run_unload_confirmed_then_resume`: Stop after item 1 calls llama-swap unload, confirms `/running` is empty, records `stop_unload` with `confirmed_clear`, marks the run `stopped` (not failed), keeps item 1's answer and the bar at 1 of 3, writes stopped in `run.md`, refuses a second Stop and a Pause after Stop, refuses Stop when idle, and Resume finishes the same run with the saved answer kept and no second unload.
3. `pb96_stop_unload_unconfirmed_is_failed_not_stopped`: when llama-swap unload fails and `/running` still lists the model, the run is marked `failed`, not `stopped`, with `unload_unconfirmed: true`, the plain "Stop could not be finished ... not confirmed unloaded ... marked failed, not stopped" error, the model still listed, `run.md` saying failed and not stopped, and Resume still finishes the run later.
4. `pb96_pause_all_sweep_and_resume_same_children`: the `all` sweep pauses after item 1 of benchmark 1; the whole sweep pauses, the current child is paused with 1 saved row, later children are waiting, the bar stays at 1 of 9 and the finish line is the sweep-paused text; Resume keeps the same sweep run id and child ids, skips saved items, completes all 3 children with their own scores, unloads between steps and ends with the overall finish line.
5. `pb96_stop_all_sweep_unload_confirmed_then_resume`: Stop after item 2 of benchmark 1 stops the whole sweep, unloads and confirms the GPU is clear before marking the sweep and current child stopped, keeps 2 saved rows and the bar at 2 of 9, refuses nothing with an upstream error, and Resume keeps the same sweep and child ids, completes all 3 children, keeps 9 unique item ids and makes the 3 remaining unloads.
6. `pb96_full_stack_all_modes_pause_keeps_bar_and_resume`: full-stack all-modes run pauses after Mode A item 1; Mode A is paused, Modes B to D wait, the bar stays at 1 of 12 (8.3), the modes note and paused finish line are right, no unload happened yet; Resume keeps the run id, runs only the missing 11 items (2 in Mode A, then 3 each in B, C and D), reaches 12 of 12 and 66.67, finishes with "Done: 8 of 12 checks passed", and confirms GPU clear before Modes B, C and D.
7. `pb96_full_stack_all_modes_stop_unload_confirmed_and_resume`: full-stack all-modes run stops after Mode A item 1; the stop unloads the loaded Mode A parts, confirms `/running` is empty, marks the run and Mode A stopped (not failed) with the bar at 1 of 12, and Resume completes the same run and all four modes, reaching 12 of 12 and 66.67 with the expected unloads.
8. `pb96_page_buttons_states_wording_and_card_h_finding`: the page has `#pb-run-controls`, `#pb-run-stop`, `#pb-run-pause`, `#pb-run-resume` and `#pb-run-control-status` once each, in the order Stop, Pause, Resume, between `#pb-progress` and `#pb-form`; the buttons start disabled; the how-to text, enabled rules, disabled assignments and all plain refusals are in the script and HTML; no em dash or external URL in the card F slice and public script slices; the CSS paused classes exist; the bindings exist; paused, stopped and failed runs can resume; card H has no Stop or Pause control and only `Resume` when `run.resumable`; the live control route returns 409 with plain refusals for Pause and Stop when idle, 400 for a bad action and a bad run id, and `/docs` lists the route.

## 10. Vault, GamePlan log and commits

- Vault notes updated: [[Benchmarks]] (Pass 96 section: controls, Pause, Stop and GPU clear, Resume, sweep, card H finding, checks) and [[Fine-tuner and Benchmarks]] (Stop, Pause and Resume on public benchmark runs, pass 96).
- `GamePlan\README.md` got the pass 96 loop row and stays 80 lines.
- Code commit: `1b4a3b9` (scripts and website files). One docs commit follows this report, the GamePlan README row and the vault notes. Nothing is pushed.

## 11. Limits and what still needs the owner

- No browser was opened. The Stop, Pause and Resume buttons, their disabled states, the paused look and the status line were not seen on screen; the owner should open the 08 Benchmarks tab, start a small run, press Pause, then Resume, then Stop, and check the card and the GPU clear state.
- No GPU, model load, training or real benchmark run was done. Pause, Resume, Stop, the unload and GPU-clear check, and the unconfirmed-unload failed state were proved only with the fake llama-swap, fake stack chat and fixtures; the first real run is the owner's step.
- The launcher check keeps its long-standing `live_website_data_untouched` False line; the other 26 launcher checks pass.
