# 50 — Launcher browser open and clean stop

Date: 2026-12-24. No model was loaded, no GPU work was done, no real training run was started, and no real stack start was made. Backup before edits: `scripts\backup.py --label "launcher browser open and clean stop before edits"` → slot3 `backups\slot3\2026-12-24` (205 files / 4,748,503 bytes; log `logs\launcher-before-backup.txt`; that slot was later reused by the 5-slot backup rotation, so this copy was rotated away and kept as history). Vault notes: `vault\60 Website\Fine-tuner and Benchmarks.md`, [[Trainer Website]], [[Server and Ports]], [[Phase 9 - Log]] section 44.

## Did the launcher already work?

Partly. `Start-Bubba.cmd` already called `scripts\start_bubba.py %*`, and that script already started memory (8084), J-Space (8087), graph (8088), the website (8089) and llama-swap (8080), so the 8-tab site with 07 Fine-tuner and 08 Benchmarks was already served and its APIs were already wired. It did **not** open a browser after start. `Stop-Bubba.cmd` already called `scripts\stop_bubba.py` and the website shutdown already stopped fine-tune workers, but it did **not** cancel or save a running benchmark run, and the stop helper used short force-kill waits (6 s / 8 s).

## What changed

- `scripts\start_bubba.py`: added `open_website`, `should_open_website`, `announce_website`, and the `--no-browser` option (also `BUBBA_NO_BROWSER=1`). After the website health check passes, `announce_website` (called by `main`) opens `http://127.0.0.1:8089` in the default browser with `webbrowser.open(url, new=2)`, prints `[ok]   opened the website in your default browser`, or prints a plain note and the address if opening fails. `Start-Bubba.cmd` is unchanged because it already passes `%*`.
- `scripts\stop_bubba.py`: waits up to 15 s for the website to close and 12 s for child processes before force stop.
- `scripts\benchmark_service.py`: added `BenchmarkCancelled`, `cancel_active`, `wait_idle`, one shutdown event with atomic register-or-reject in `start_run` (a start that lands during shutdown is refused before any run folder or request), per-request helper-thread cancel so a slow llama-swap reply can be abandoned promptly, and `_mark_stale_running`. A cancelled real run is saved as `state: "stopped"` with the tests finished so far, its `run.json`/`run.md` updated (plain Stopped line in `run.md`) and replies so far in `responses.jsonl`. A saved run left as `running` by a closed website is marked `stopped` when the service next starts. Stop-Bubba.cmd is unchanged.
- `scripts\website_service.py`: new `WebsiteService.shutdown()` cancels active benchmark runs and waits for their stopped records, stops fine-tune workers, then closes the HTTP server; `_do_shutdown` calls it and logs both results.
- `scripts\launcher_check.py`: new proof harness (25 checks, temp port and temp data, fake browser opener, fake local llama-swap server, slow dry-run worker, in-process `WebsiteService.shutdown()`; no GPU, no model, no real training).
- Docs: README stays 70 lines and six sections; `START.md` sections 6 and 7 now cover auto-open, `--no-browser`, clean stop and how to try tabs 07 and 08; vault notes and log section 44 updated.

## Proof

- `python -B scripts\launcher_check.py` → **PASS 25/25** (`logs\launcher-check.json`, `logs\launcher-check.txt`): launcher wiring; `announce_website` opens the URL after a passing health check, skips on `--no-browser`, and skips when health fails; real website service started with the exact launcher script/config shape on a temp port outside 8080–8089 with temp data; all 8 tabs, assets and both new options APIs served; slow dry-run fine-tune worker stopped cleanly through `stop_bubba.request_service_shutdown` (the same helper `Stop-Bubba.cmd` uses); direct benchmark cancel over a fake local llama-swap server with a ready stub saved a stopped partial run (1 test, 2 replies, Stopped in `run.md`); a start that lands during shutdown is rejected without creating a run; the real `WebsiteService.shutdown()` cancels a running benchmark run, waits for it, and leaves a stopped partial record; stale running run marked stopped on next service start; live `website\data\` untouched.
- `python -B scripts\finetune_bench_test.py` → **PASS 68/68** at 15:00, before concurrent uncommitted trainer edits (`config\finetune.json`, `scripts\finetune_worker.py`). After those edits the harness reported 62/68 at 15:13: all `bm_*` benchmark checks passed, and 6 fine-tune setup checks failed from the changed trainer config/worker (`logs\finetune-bench-test.txt`).
- `python -B scripts\phase8_logic_check.py` → **PASS 20/20** (`logs\phase8-logic-check.json`).
- `python -B scripts\phase8_smoke.py` → **PASS 36/36** (`logs\phase8-smoke.json`).
- `node --check website\app.js` → pass; no website static file changed (4 files / 157,493 bytes).
- `python -B scripts\phase2_vault_check.py` → PASS (`logs\phase2-vault-check.json`).
- Clean-state observation (`scripts\phase8_clean_stop.py` records state and does not assert pass/fail): ports 8080–8089 closed (`listening: {}`), 0 llama-swap and 0 llama-server processes, live `website\data\` empty (`logs\phase8-clean-stop.txt`). The log lists transient `python.exe` lines from the check's own Python process, not a project service; no project Python process remained after the checks.

## What was not done

- No real browser window was opened during the proof; the browser helper was tested with a fake opener. The real default browser call is Python's standard `webbrowser.open` after the health check.
- No real stack start, no model load, no GPU benchmark run, no real training run. Real training still needs a local trainer set in `config\finetune.json`; a real benchmark run waits for the GPU and llama-swap.

## Owner steps (double-click)

1. Double-click **`Start-Bubba.cmd`** in `the project root`. Wait for the `[ok]` lines for memory, J-Space, graph, website and llama-swap. When the website answers, your default browser opens **http://127.0.0.1:8089**; if it does not open, type that address yourself. To skip the browser, run `Start-Bubba.cmd --no-browser`.
2. **07 Fine-tuner:** click the **07 Fine-tuner** tab. Pick a base model (from the list or a local `.gguf` path), pick or paste a dataset, keep the engine on **Dry run** (default; no model load), and press **Start run**. Watch progress; try **Pause**, **Resume** and **Stop**. Files stay under `website\data\finetune\runs\`.
3. **08 Benchmarks:** click the **08 Benchmarks** tab. Pick a model ID, mark the run **base** or **fine-tuned**, tick tests and press **Dry run** to see sample scores (marked as sample only). A real run waits for the GPU and llama-swap and is refused with a plain message while waiting. Use **Compare** to put a base run and a fine-tuned run side by side.
4. When done, double-click **`Stop-Bubba.cmd`**. It stops the services, stops a running fine-tune worker, saves a running benchmark run as stopped with its partial results, and checks that the ports are closed.
