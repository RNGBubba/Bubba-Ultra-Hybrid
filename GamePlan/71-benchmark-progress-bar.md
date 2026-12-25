# 71 — Benchmark progress bar: live checks, now line, estimate, mode steps, stall and finish state

Date: 2026-12-25. Owner request: "i just noticed a problem, there is no progress bar on benchmarking so i have no clue what progress or when it is done". A benchmark run on the 08 Benchmarks tab (per-part tests, full system for one mode, or full system for all four modes) showed nothing while it was running: the card stayed as it was until the whole run finished and the POST answer came back.

Scope: `scripts\benchmark_service.py`, `scripts\website_service.py`, `scripts\finetune_bench_test.py`, `website\index.html`, `website\app.js`, `website\styles.css`, this report, `GamePlan\README.md` and vault notes ([[Benchmarks]], [[Trainer Website]], [[Fine-tuner and Benchmarks]], [[Start Here]], [[Index]]). Not edited: `config\`, launcher files, root `README.md` (the tab steps did not change). No model was loaded, no training run and no GPU test were run. All proof used fake local servers on temp ports and dry runs. Pre-edit backup: `logs\pass71-pre-edit-backup.txt` PASS (slot1 rotated, date 2026-12-24, 249 files, 7,615,148 bytes, finished 21:55:26).

One real full-system run folder already sits in the live website data folder: `website\data\benchmarks\runs\bm-20261224-214300-7e23ef`, created 21:43:00 and last saved 21:46:24, before this pass started. It is an all-four-modes real run, stopped from the **Kill website** button after 21 test groups (Modes A, B and C complete; Mode D not started; partial average 92.86). It has no `progress.json` because this pass did not exist when it ran. It was left untouched. It also explains why `launcher_check.py` now reports 24/25: its `live_website_data_untouched` check expects the live website data folder to be empty, and this real run is in it.

## 1. What already existed before this pass

- **The run lives inside one POST request.** `POST /api/benchmarks/run` calls `start_run` (per-part) or `start_full_run` (full system) and does not answer until the whole run ends, stops or fails. The page got its first signal about the run only when that answer arrived.
- **What the runner saved while running.** Per-part real runs saved `run.json` and `run.md` at the start, after each whole test (2 checks), and at the end, and appended one line per check to `responses.jsonl` as each check finished. Full-system runs saved `run.json` and `run.md` at the start, after each test group in a mode and at the end, and appended one line per scored check to `responses.jsonl`. Nothing was written per check to `run.json`, and no route served live runner state: `/api/benchmarks/runs` and `/api/benchmarks/runs/<id>` read only saved runs from disk.
- **What the page polled.** The status strip every 5 s, the graph every 30 s, the fine-tuner runs every 1.4 s while on the 07 Fine-tuner tab, and the benchmark options every 5 s only while the Benchmarks tab was on the Full system kind. Nothing polled a running benchmark. While a real run was active the form buttons were disabled, the run buttons showed a short "in progress" text, and the saved runs list stayed stale until the POST returned.
- **Modes one at a time.** A full-system run does modes in order (`_run_full_mode`). Each mode is a group in `config\llama-swap.yaml` with `exclusive: true`, so llama-swap unloads the old mode's models and loads the next mode's models on the first warm-up call. That swap can take a minute and there was no line saying so.
- **True check totals already existed in the runner.** Per-part: the catalog's 8 tests with 2 checks each = 16 checks. Full system: 7 test groups per mode; `_mode_checks_total` gives Mode A 39, Mode B 32, Mode C 32, Mode D 39, and all four 142 (router picks are scored per mode: 14 in A and D, 7 in B and C). The options endpoint already published those totals; nothing copied them to a live view.

## 2. What was added

### 2.1 A small status file written by the runner

`RunProgress` in `scripts\benchmark_service.py` writes `progress.json` in the run folder (next to `run.json`). It is about 1 KB, plain JSON, written atomically with a small retry (Windows can refuse a rename while a reader has the file open). A failed write is swallowed so it can never break a run. It is written at the start, when a test begins, as each check or test group finishes, when a mode starts loading or finishes, and once at the end with the final state.

Fields: `run_id`, `kind` (`per_part` or `full_system`), `mode`, `dry_run`, `model`, `label`, `state` (`running`, `complete`, `stopped`, `failed`), `error`, started/updated times, `checks_done`, `checks_total`, `checks_passed`, `tests_done`, `tests_total`, `timed_checks`, `timed_seconds`, `current` (mode, test number and title, check number and total, phase), `modes` (id, state, checks done and total for each selected mode), `run_file` and `markdown_file`.

Writes are wired into the real runner paths, not into the page:

- Per-part real: after every check with the request's `elapsed_ms` as the measured time, and after each test. Per-part dry: every test group at once with the sample passed count (no measured times).
- Full-system real: mode loading, test begin, per scored check for the router and catalog tests (router checks carry their measured `elapsed_ms`; catalog checks carry no time), whole-test wall time for the memory, J-Space and graph tests, the speed-probe phase, and mode done. Full-system dry: every test group and mode at once.
- At the end, `finish` records `complete`, `stopped` or `failed` with the reason, and turns any running mode into `done` or `stopped`. A finished run therefore never leaves the file at `running`.

### 2.2 The view helpers and the route

Pure helpers in `scripts\benchmark_service.py` build the page payload: `progress_percent`, `progress_eta_seconds`, `progress_eta_text`, `progress_span_text`, `progress_now_text` and `build_progress_view`. `BenchmarkService.progress_state(run_id=None)` reads the active run's file, else the newest run folder that has one, and returns `{ok, active, progress}`. POST responses for `/api/benchmarks/run` now include the same `progress` view, also for stopped and failed runs.

- **ETA rule:** `progress_eta_seconds` returns a number only after at least 2 checks have measured times and the measured time is above zero; it is `(total - done) x (timed_seconds / timed_checks)`. Before that the page says "estimating...". The words are "about 45 s left", "about 4 min left", "about 2 h 5 min left".
- **Stall rule:** while `running`, if `updated_epoch` is 60 s old or more, the view sets `stall.stalled` and the text "no update for 1 min. Last reported: <the now line>" (2 min, 3 min ...). Terminal states never show a stall.
- **Finish text:** complete gives "Done: X of Y checks passed" (percent forced to 100); stopped gives "Stopped" or the stop reason; failed gives "Failed: <reason>". The view also carries `results_dir` and the saved file names.
- **Restart truth:** `progress_state` checks the active set. If the file says `running` but the run is not active (site restarted mid-run), it reads `run.json`: a saved terminal state is used as is (a complete run's running mode becomes `done`), otherwise the run is reported `stopped` with "Stopped: the website closed before this benchmark run finished. Partial results kept." The file is rewritten in both cases, so the bar never stays at `running`. `_mark_stale_running` on service start does the same for `progress.json`.
- **Route:** `GET /api/benchmarks/progress` returns the active or newest run's view; `?run=<id>` asks for one run and an invalid id is 400. The route sits behind the site's existing Host guard and is listed in `/docs` and the service docstring.

### 2.3 The page block

`#bm-progress` sits at the top of card A (Run a benchmark), above the form, and is hidden when no run has a status file. It holds the title, a state pill, a real progress bar (`role="progressbar"`, `aria-valuenow`), the now line, the checks line, the elapsed/ETA line, the mode steps for a full-system run, the between-modes note, the stall line, the finish line and the results place. `renderBmProgress`, `loadBmProgress` and `bmProgressFromResponse` in `website\app.js` draw it from the server view; the POST answer draws the final state at once and the poll fills in live updates.

- **One light poll:** one `GET /api/benchmarks/progress` every 1500 ms, only while the Benchmarks tab is active, the page is visible and the site is not closing; a busy guard stops overlaps. The poll reads one small JSON view (the site reads one small file) and does no GPU or CPU work. The old 5 s options poll is unchanged.
- **Plain words, guard rails:** the new UI text has no em dash and no external URL. The footnote now says the block reads the run's own status file with one small poll every 1.5 s.
- **Dry runs** are marked: title adds "(dry run, sample data)" and the meta line adds "sample data only, no model was loaded".

## 3. What each state shows (real totals)

| State | What the block shows |
| --- | --- |
| Per-part running (browser proof) | Title "Per-part benchmark · bubba-4b", pill "running", bar 0 of 16, "Test 1 of 8: Long-read check (4k), check 1 of 2", "0 of 16 checks done", "elapsed 2 s · estimating..." |
| Full-system running, after two timed checks (browser proof) | Title "Full system · All four modes (A, B, C, D)", "Mode A, test 2 of 7: J-Space multi-step task, check 1 of 10", "2 of 142 checks done", "elapsed 14 s · about 4 min left"; steps: A running (2 of 39), B/C/D waiting; note "Between modes: llama-swap unloads the last mode's models and loads the next mode's, so the bar can pause for a minute." |
| Switching to Mode B (browser proof) | "Switching to Mode B: llama-swap unloads Mode A's models and loads Mode B's parts (warm-up call per part).", "39 of 142 checks done", "elapsed 44 s · about 1 min left"; steps: A done (39 of 39), B running (0 of 32), C waiting (0 of 32), D waiting (0 of 39), with "unload + load" between the steps |
| Done (browser proof real fake-swap run) | Bar full, pill "done", "Done: 2 of 2 checks passed", "Results saved in <run folder> (run.json and run.md)." Dry runs add the sample note and use the run's true total, e.g. "Done: X of 142 checks passed" for all four |
| Stopped | Bar in mustard at the checks done so far, "Stopped: <reason>" (for example "Stopped for browser review"), count line "X of Y checks done, Z passed", eta line empty, no stall |
| Failed | Bar in vermilion at the checks done so far, "Failed: <reason>" (for example "Failed: RuntimeError: llama-swap returned HTTP 500 for instruction_format check 1: ..."), count line "2 of 4 checks done, 2 passed" |
| Stalled while running | Dashed line "no update for 1 min. Last reported: <the now line>" (2 min after two minutes); disappears when a new update arrives; never shown after the run ends |
| Site restarted mid-run | The page polls again on load; the new view comes from the status file. A file still saying running becomes "Stopped: the website closed before this benchmark run finished. Partial results kept." (or the saved terminal state from `run.json`, for example "Done: 120 of 142 checks passed" if the run had finished). The file on disk is rewritten to match |
| Dry run | Title "(dry run, sample data)", meta "sample data only, no model was loaded", final "Done: X of Y checks passed", percent 100; no measured times are claimed (ETA stays "estimating..." during the brief run, then empty) |

Totals come from the runner: per-part sum of the catalog test checks (16), and `_mode_checks_total` for each chosen mode (A 39, B 32, C 32, D 39, all 142). The UI and view hold no second copy.

## 4. Browser review (headless Chromium, temp port, slow fake runner)

Method: a temp script started the real `WebsiteService` on a temp port with a copy of `config\website.json` (temp data and logs under the project temp folder, removed afterwards), the fake llama-swap and fake memory/J-Space/graph servers from `scripts\finetune_bench_test.py`, GPU-ready and router-decide stubs, and a slow fake chat (2.5 s per chat for the per-part run; 1.8 s per chat and 2.5 s per warm-up for all four). Headless Chromium from the local Playwright cache was driven over the DevTools protocol by Node. The page was used through its own buttons: per-part Run on GPU, full-system Start, and the temp harness cancelled the slow runs the same way the Kill website path does. Page JS exceptions: none.

Screenshots are in `logs\browser-review-screens\progress\` (1280 px and 375 px each):

| File | What it shows |
| --- | --- |
| `done-1280.png`, `done-375.png` | Real fake-swap per-part run done: "Done: 2 of 2 checks passed" and the results line |
| `running-estimating-1280.png`, `running-estimating-375.png` | Slow per-part run: "Test 1 of 8: Long-read check (4k), check 1 of 2", "0 of 16 checks done", "elapsed 2 s · estimating..." (the 375 shot was taken a second later and shows check 2 of 2, 1 of 16 done, still "estimating..." after one timed check) |
| `estimate-1280.png`, `estimate-375.png` | Slow all-four run after two timed checks: 2 of 142 done, "about 4 min left", Mode A step running, B/C/D waiting |
| `all-four-steps-1280.png`, `all-four-steps-375.png` | Switching to Mode B: 39 of 142 done, A done (39 of 39), B running (0 of 32), C and D waiting, "unload + load" markers and the between-modes note |

Two small fixes came from looking at the screenshots: the done state no longer repeats "X of Y checks passed" above the "Done: ..." line, and the mode steps stack in one column on narrow screens. On phones the block fits inside card A at 375 px with no sideways scroll.

## 5. Tests added at the end of `scripts\finetune_bench_test.py` (Pass 71)

`FakeSwapHandler.pause_chat_s` (default 0.0) was added so a test can slow every fake chat. 17 checks, prefix `bp71_`:

1. `bp71_helpers_percent_eta_span`: percent rounding, ETA rule (needs 2 timed checks), "estimating...", "about 4 min left", "about 45 s left", "about 2 h 5 min left", span words.
2. `bp71_per_part_progress_shape_true_total`: real per-part dry run: kind, state complete, 16 from the catalog, passed count, percent 100, "Done: N of 16 checks passed", results path, `progress.json` state and size under 4000 bytes.
3. `bp71_full_single_modes_true_totals`: real dry runs for A, B, C, D: view total equals `_mode_checks_total` (39, 32, 32, 39), one mode step done, finish text with the true total.
4. `bp71_full_all_four_progress_shape`: real dry run for all four: 142, four steps done, [39, 32, 32, 39], modes note with the unload wording.
5. `bp71_estimating_then_eta_after_two_checks`: a real `RunProgress` state machine shows "estimating..." after one timed check, then 280 s / "about 5 min left" from measured 1.5 s + 2.5 s over 2 checks; a 10-check view with 60 s timed gives 240 s / "about 4 min left".
6. `bp71_mode_steps_done_running_waiting_and_unload`: A running with B/C/D waiting and the loading line; after A finishes and B starts loading: A done, B running, C/D waiting, "Switching to Mode B: llama-swap unloads Mode A's models and loads Mode B's parts (warm-up call per part).", then "Mode B, test 1 of 7: ...".
7. `bp71_stall_line_after_60s_names_last_report`: no stall at 59 s, "no update for 1 min. Last reported: <now line>" at 60 s, "2 min" at 125 s.
8. `bp71_finish_states_done_stopped_failed`: done view ("Done: 7 of 10 checks passed", 100, no ETA, no stall even one hour later), failed view ("Failed: RuntimeError: boom", 70), stopped views ("Stopped", and no double "Stopped:" prefix), and a second `finish` call keeps the first terminal state.
9. `bp71_real_per_part_done_progress`: fake-swap real run: 2 of 2, "Done: 2 of 2 checks passed", 2 timed checks, disk file complete.
10. `bp71_real_per_part_failed_progress`: fake HTTP 500 at check 3 of 4: state failed, 2 of 4 done, 2 passed, percent 50, "Failed: RuntimeError" with "HTTP 500", no stall.
11. `bp71_real_per_part_stopped_progress`: slow fake run stopped mid-check 2: state stopped, 1 of 2 done, percent under 100, "Stopped: the test stopped this run", disk file stopped.
12. `bp71_live_all_four_steps_eta_and_stopped`: slow fake all-four run polled through `progress_state()`: sees Mode A loading, Mode A tests, ETA after two timed checks (exact pace check), A done (39 of 39) with B running and "Switching to Mode B", then cancels: stopped, 39 or more of 142 done, file under 4000 bytes, no mode left running.
13. `bp71_progress_survives_reload_from_status_file`: a brand-new service on the same data folder reads the stopped live run from the status file (same run id, done count and finish line) with no in-memory state.
14. `bp71_bar_never_left_running_stale_files`: seeded `running` status files: with `run.json` still running the view becomes stopped (40 of 142, 28.2%, modes A done, B stopped, C/D waiting) and the file is rewritten; with `run.json` complete the view becomes complete ("Done: 120 of 142 checks passed", all modes done); a fresh service's `_mark_stale_running` rewrites a running file and `run.json` to stopped.
15. `bp71_website_progress_route_docs_and_reload`: real temp-port site: POST dry full (142, four steps done) and dry per-part (2 checks) answers include `progress`; GET with `?run=` for both, default GET, invalid id 400, `/docs` lists the route, and a fresh service on the site's data folder reads the saved status file.
16. `bp71_page_block_poll_and_plain_text`: all 12 element ids, progressbar role and aria value, one `fetchJson('/api/benchmarks/progress')`, the 1500 ms interval guarded by the Benchmarks tab, busy guard, no external URLs, no em dash in the new UI text, CSS classes present.
17. `bp71_progress_fail_copy`: the proof script passes in good mode and exits 1 in bad mode (a run still saying running with no finish text), writing `logs\pass71-progress-fail-proof.fail-20261224-222300-8504.json` with `bp71_progress_check: FAILED`.

## 6. Checks and results

- Pre-edit backup: PASS (`logs\pass71-pre-edit-backup.txt`).
- `python -B -m py_compile scripts\benchmark_service.py scripts\website_service.py scripts\finetune_bench_test.py` and `node --check website\app.js`: pass (`logs\pass71-syntax.txt`).
- `python -B scripts\finetune_bench_test.py` with the stack down: **PASS 246/246** (`logs\pass71-finetune-bench-test.txt`); all 17 `bp71_*` checks true (229 before this pass).
- `python -B scripts\phase9_service_guard_test.py`: **PASS 118/118** (`logs\pass71-service-guard-test.txt`).
- `python -B scripts\launcher_check.py`: **24/25** (`logs\pass71-launcher-check.txt`). The one false check is `live_website_data_untouched`: it expects the live `website\data` folder to be empty, and the owner's real run folder `benchmarks\runs\bm-20261224-214300-7e23ef` (saved 21:46:24, before this pass) is in it. No test of this pass wrote there; the folder was left untouched.
- `python -B scripts\phase2_vault_check.py`: **PASS** before the doc edits (0 unresolved links, 1744 log refs, 0 missing, 0 forbidden name hits, 0 control characters) and again after them (`logs\pass71-vault-check.txt`).

## 7. Commits and concurrent work

- Commit (1) as MrBubba (no push): runner, route, page files, tests, this report, `GamePlan\README.md` and the vault notes — COMMIT_PLACEHOLDER_1. Commit (2) records that hash here and in the README pass 71 row — COMMIT_PLACEHOLDER_2. Only files from this pass were staged; other chat work was not touched.

## 8. What waits for the owner

- Restart the stack with Stop-Bubba.cmd then Start-Bubba.cmd so the site loads the new code, open the 08 Benchmarks tab and start one real run, then watch the block: the bar should move as checks finish, the now line names the mode, test and check, the estimate appears after two timed checks, the mode steps and the unload step explain the pause between modes, a hung model shows the 1 min stall line, and the end shows "Done: X of Y checks passed" with the results folder, or "Stopped" / "Failed: <reason>".
- A real run with real models was not watched in this pass; the owner's run folder from 21:43 stays as saved history and has no progress file (it ran before this feature).

Links: [[Trainer Website]], [[Benchmarks]], [[Fine-tuner and Benchmarks]], [[Start Here]], [[Index]].
