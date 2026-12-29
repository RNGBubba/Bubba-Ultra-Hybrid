# 67 — Front door control: start and stop llama-swap from the 03 Models tab

Date: 2026-12-25. Owner request: the owner opened the site, read "llama-swap / Front door not running / Start llama-swap with config/llama-swap.yaml to see all seven model IDs and their live status", and wrote: "no was to turn it on via website". Until now only `Start-Bubba.cmd` started llama-swap. This pass adds a **Front door** box to the 03 Models tab with **Start llama-swap** and **Stop llama-swap**, the front door state with version and model count when it is up, and the seven model IDs as the old message promised.

Scope: `scripts\website_service.py`, `website\index.html`, `website\app.js`, `website\styles.css`, `scripts\finetune_bench_test.py` (Pass 67 section at the end), this report, `GamePlan\README.md`, and vault notes. Not edited: `scripts\start_bubba.py`, `scripts\stop_bubba.py`, `scripts\service_guard.py`, `scripts\benchmark_service.py`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `config\llama-swap.yaml`, root `README.md`.

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no compile (only the requested `py_compile`), no llama-swap or llama-server started for real on this PC. Proof uses a fake llama-swap stub (a temp Python script) and a foreign stub server on free temp ports. Pre-edit backup: `logs\pass67-pre-edit-backup.txt` PASS (slot5 rotated to `backups\slot5\2026-12-25`, 244 files, 6,885,256 bytes; `backups\main` untouched).

## 1. What the launcher does and what the site reuses

- `scripts\start_bubba.py` starts llama-swap with `<bin> -config <config\llama-swap.yaml> -listen 127.0.0.1:8080` (binary `tools\llama-swap\v284\llama-swap.exe`), writes output to `logs\bubba-llama-swap.stdout.log`, records `{"pid", "port", "log", "image", "config"}` under `llama_swap` in `logs\bubba-pids.json`, and waits for `/health` plus `/running`.
- `scripts\stop_bubba.py` stops only recorded processes: the recorded PID must be alive, the live image path must equal the recorded image path (`matches_process`), the command line must contain the recorded script or config path, and a listener on the port must be that recorded PID (`recorded_owned`). It kills the recorded PID tree only, never by image name, and waits for ports to close.
- The site's new `FrontDoor` class in `scripts\website_service.py` reuses all of this. `argv()` returns the launcher command exactly: `[tools\llama-swap\v284\llama-swap.exe, -config, config\llama-swap.yaml, -listen, 127.0.0.1:8080]`. Start spawns that command with the project folder as working folder, writes the same `llama_swap` entry to `logs\bubba-pids.json`, and polls `sg.swap_healthy` until port 8080 answers healthy or `start_timeout_s` (40 s) runs out. Stop uses `sb.process_info`, `sb.matches_process`, `sb.taskkill_pid(..., tree=True)` and `sb.wait_ports_closed` on port 8080 plus the config's `proxy:` child ports (8081–8083 in the real config; up to 12 s). It uses the `service_guard` helpers `swap_healthy`, `port_open` and `port_owner`. `build_command` is a test seam only; production uses `argv()`.
- Starting loads no model. llama-swap loads a model on the first request that asks for it, and the start path only calls `GET /health`, `/running` and `/v1/models`. The stub request log in the tests proves no inference path is called.
- **Health reply fix:** real llama-swap v284 answers `GET /health` with plain text `OK`, not JSON (seen live on this PC: 200, `text/plain`, body `OK`; `/running` is `{"running":[]}`; `/v1/models` lists 7 entries with `status: {"value":"unloaded"}`). Before this pass `swap_health_ok` accepted only JSON `{"status":"ok"}`, so real llama-swap would have looked offline to the site and to the 40 s wait. It now accepts plain `OK` or JSON status ok; `/running` must still be a JSON object with a `running` list before the site calls llama-swap online. Fixed in `scripts\website_service.py` only; `scripts\benchmark_service.py` still has the old check (finding F1).

## 2. Where the button is and what each state shows

The box (`#front-door`) sits on the **03 Models** tab between the section header and the model summary strip, so it shows wherever the old "Front door not running" message showed. There is no separate server page. Its plain line says: "The front door is the one address the site and apps talk to: 127.0.0.1:8080. llama-swap sends each request to the right local model and loads a model only when a request asks for one." (The `http://` scheme is left out of the page text because the site check `no_external_urls_in_site` forbids `http://` in site files.)

| State | Pill | What the box shows | Buttons |
| --- | --- | --- | --- |
| `stopped` | not running | "Not running. Press Start llama-swap to open port 8080. No model is loaded by this step; a model loads on the first request that asks for it." | Start llama-swap |
| `starting` | starting | "llama-swap (pid N) is running on port 8080 but does not answer healthy yet. Wait a moment and press Refresh, or press Stop llama-swap to stop it." | Stop llama-swap |
| `running` | running | "Running · llama-swap version v284 · 7 models · 0 loaded. 7 model IDs listed below with live status." (version from the binary folder name `v284`; count, loaded count and IDs from the live `/v1/models` and `/running` replies; the seven model cards below are loaded and listed) | Stop llama-swap |
| `foreign` | not ours | "Port 8080 already answers as a llama-swap that this launcher did not start (pid N). This site will not stop it." (error line) | none |
| `port_taken` | port in use | "Port 8080 on 127.0.0.1 is already in use by pid N (not llama-swap). This site will not start or stop that program." (error line) | none |
| status unreadable | unknown | "Front door state could not be read. Press Refresh." (error line) | none |

- While a Start is in flight the pill shows starting and the line reads "Starting llama-swap... waiting for 127.0.0.1:8080 to answer healthy (up to 40 s)."; the fetch allows 90 s. While a Stop is in flight the pill shows stopping and the line reads "Stopping llama-swap..."; the fetch allows 30 s. Buttons are hidden during work.
- After a successful Start: toast "llama-swap started." or "llama-swap is already running." (the box adds "llama-swap was already running."). After a successful Stop: toast "llama-swap stopped." or "llama-swap was already stopped." (the box adds "llama-swap was already stopped."). A refusal or error from the server is shown in the box as an error line and as a toast.
- The box refreshes with the existing status poll (5 s) and the Refresh button; Refresh also clears the last Start/Stop message. After Start or Stop the page calls `loadStatus(true)` so the model cards and the rest of the tab update.
- The offline model card now says: "Press Start llama-swap in the Front door box above to see all seven model IDs and their live status here." The old "Start llama-swap with config/llama-swap.yaml to see all seven..." text is gone.
- Phone layout: below 560 px the two buttons go full width (`.front-door` rules in `website\styles.css`).

## 3. Routes, guards and status codes

- `GET /api/llama-swap/status` → 200 `{"ok": true, "time": ..., "front_door": {...}}`. The `front_door` object holds `state`, `online`, `answering`, `port_open`, `owner_pid`, `recorded_pid`, `owned`, `owned_check`, `version`, `port`, `url`, `start_timeout_s`, `swap_bin`, `config_path`, `log_path`, `message`; when llama-swap answers it adds `swap_online`, `model_count`, `model_ids`, `running_ids`, `running_count`.
- `POST /api/llama-swap/start` → 200 with `ok: true` and `started: true` (or `already_running: true`), `pid`, `front_door`; 409 refusal (`busy: true` for GPU-busy refusals); 502 process exited early; 504 timeout; 500 could not spawn or could not record the PID.
- `POST /api/llama-swap/stop` → 200 with `ok: true` and `stopped: true` (or `already_stopped: true`), `pid`, `port`, `front_door`; 409 refusal; 504 ports still open after the stop.
- Same guard style as the model routes: Host must be `127.0.0.1` or `localhost` on the site port (403); an `Origin` header must match the site ("cross-origin GET blocked" / "cross-origin POST blocked", 403); POST needs `Content-Type: application/json` (415, body drained); the shared body reader keeps the 2 MB cap; every error is JSON `{"ok": false, "error": "..."}`. No error is swallowed: `FrontDoor` methods return a plain error string, `front_door_start` and `front_door_stop` log it and keep the HTTP status in `http_status`, and the handler pops it before sending. Loopback only: the site stays on `127.0.0.1:8089`, llama-swap listens on `127.0.0.1:8080`, nothing new listens anywhere. `/docs` and `/api` list the three routes. `WebsiteService.__init__` builds `FrontDoor(self.root, finetune=self.finetune, benchmarks=self.benchmarks)`.

## 4. Refusal and error texts (exact)

Start refusals (HTTP 409 unless noted):

- `Cannot start llama-swap while a model export or embedder switch is running. Wait for it to finish or stop it, then press Start llama-swap again.` (`busy: true`; the fine-tune export lock is held)
- `Cannot start llama-swap while fine-tune run <run-id> is exporting a model. Wait for it to finish or stop it, then press Start llama-swap again.` (`busy: true`; `auto_export.status == "running"` or run state `exporting`)
- `Cannot start llama-swap while fine-tune run <run-id> is training. Wait for it to finish or stop it, then press Start llama-swap again.` (`busy: true`; run state `running` or `queued`, engine not `dry_run`; dry runs do not block)
- `Cannot start llama-swap while the trainer state could not be read (<Error>: <message>). Wait for it to finish or stop it, then press Start llama-swap again.` (`busy: true`)
- `Port <port> on 127.0.0.1 is already in use by pid <pid> (not llama-swap). Stop that program first; llama-swap was not started.` (one line; the port belongs to another program)
- `Port <port> already answers as a llama-swap that this launcher did not start (pid <pid>). This site will not control it.` (a llama-swap on the port is not the recorded one)
- `llama-swap (pid <pid>) is already starting on 127.0.0.1:<port> and does not answer healthy yet. Wait a moment, then press Refresh.` (our recorded process owns the port but is not healthy yet)
- `llama-swap (pid <pid>) is already running but port <port> is not open yet. Wait a moment, then press Refresh, or press Stop llama-swap to stop it.` (our recorded process is alive, port closed)
- `llama-swap is already being started or stopped; wait for that to finish and try again.` (another Start or Stop holds the operation lock)
- `llama-swap not found: <path>` and `llama-swap config not found: <path>. Run: python -B scripts/phase3_slot_config.py`
- Already running and ours: HTTP 200, `ok: true`, `started: false`, `already_running: true`.
- HTTP 500: `Could not start llama-swap: <Error>: <message>`; `llama-swap started (pid <pid>) but its PID could not be recorded in <pid file>: <Error>: <message>. The process was stopped again.`
- HTTP 502: `llama-swap exited before it answered healthy on 127.0.0.1:<port> (exit code <n>). See <log>.`
- HTTP 504: `llama-swap started (pid <pid>) but did not answer healthy on 127.0.0.1:<port> within <N> s. See <log>. Press Stop llama-swap to stop it, or Refresh to check again.` (the process stays recorded and alive; the box then shows `starting`; Stop stops it)

Stop refusals:

- `Port <port> is open (pid <pid>) but no llama-swap is recorded as started by this launcher; stopped nothing.` (409; nothing recorded and something else holds the port)
- `llama-swap pid <pid> was not started by this launcher (<why>); not stopped.` (409; `<why>` comes from the Stop-Bubba `matches_process` check: `image is '<live exe>', recorded '<recorded image>'`, `command line does not contain config <config path>`, or `no recorded image path`)
- `Port <port> is owned by pid <pid>, not the recorded llama-swap pid <pid>; not stopped.` (409)
- `llama-swap pid <pid> was stopped but these ports are still open: <ports>. Another program may hold them; check before you start again.` (504)
- `Recorded llama-swap pid <pid> is gone, but port <port> is still open (pid <pid>); stopped nothing.` (409)
- `llama-swap is already being started or stopped; wait for that to finish and try again.` (409)
- Nothing recorded and the port is closed, or the recorded process is already gone and the port is closed: HTTP 200, `ok: true`, `stopped: false`, `already_stopped: true`.

Status lines (`front_door_message`): `stopped` → "Front door not running."; `running` → "llama-swap <version> is running on 127.0.0.1:<port>."; `starting` → "llama-swap (pid <pid>) is running but does not answer healthy on 127.0.0.1:<port> yet. Wait a moment, then press Refresh, or press Stop llama-swap to stop it."; `foreign` → "Port <port> already answers as a llama-swap that this launcher did not start (pid <pid>). This site will not stop it."; `port_taken` → "Port <port> on 127.0.0.1 is already in use by pid <pid> (not llama-swap). This site will not start or stop that program." (or the owned-record variant when our recorded PID is alive but another PID owns the port).

## 5. Tests added to `scripts\finetune_bench_test.py`

New Pass 67 section at the end of `main()`, 23 checks with the prefix `fd67_`. No real llama-swap runs: a temp Python stub (`fake_swap.py`) answers `GET /health` with plain `OK`, `/running` with `{"running": []}` and `/v1/models` with seven IDs read from a temp fake config; a placeholder `tools\llama-swap\v284\llama-swap.exe` gives the version `v284`; the `FrontDoor` `build_command` seam runs the stub with `-config <temp cfg> -listen 127.0.0.1:<temp port> --mode ok|silent --log <req log>`; ports are free temp ports outside 8080–8089; PID files and the website data dir are temp copies. A second in-process website service serves the routes with `front_door` re-pointed and `upstreams["llama_swap"]` pointed at the stub.

- Wiring and UI: `fd67_default_launcher_command` (port 8080, real binary and config exist, PID file `logs\bubba-pids.json`, version `v284`, exact launcher argv); `fd67_tab_markup_and_js` (box ids, button labels, plain line, route names and handlers in `app.js`, old offline text gone, `.front-door` CSS); `fd67_docs_lists_routes`.
- Guards and states: `fd67_routes_guard_style` (415 on `text/plain`, 403 on a bad Origin for status, start and stop); `fd67_status_stopped`.
- Refusals: `fd67_start_refused_while_training_run` (fake run `ft-20261225-120000-abc123`, engine `local`, live dummy worker, state running → 409 naming the run; no process started); `fd67_start_refused_while_export_running` (export lock held in a thread → 409 naming export; no process started).
- Start on the stub: `fd67_start_fake_swap_and_record_pid` (200, pid alive, `logs\bubba-pids.json` entry with pid, port, image, config and log; state `running`, version `v284`, owner and recorded pid equal); `fd67_start_loads_no_model` (the stub logs the method and path of every request, including `POST`, `PUT` and `DELETE`; every logged line must be a `GET` to `/health`, `/running` or `/v1/models`, and the log must be non-empty); `fd67_running_seven_model_ids`; `fd67_site_state_online_with_seven_models` (`/api/status?fresh=1` shows `llama_swap.online` true and the seven IDs unloaded); `fd67_status_route_running` (state running, model count 7, message names `v284`); `fd67_start_again_reports_already_running`.
- Stop on the stub: `fd67_stop_owned_stub_closes_port` (200 stopped, process gone, port closed, PID entry removed, state stopped); `fd67_stop_again_reports_already_stopped`.
- Foreign port: `fd67_port_taken_refusal` (409 with "Port <port> on 127.0.0.1 is already in use by pid <pid> (not llama-swap)"; the foreign server stays alive; nothing recorded); `fd67_status_port_taken` (state `port_taken`, owner pid is the foreign pid); `fd67_stop_refuses_unrecorded_foreign` (409 "no llama-swap is recorded ... stopped nothing"; foreign alive); `fd67_stop_refuses_foreign_with_wrong_config` (record points at the foreign python PID with the right image but a config not in its command line → 409 "was not started by this launcher (command line does not contain config ...)"; foreign alive); `fd67_stop_refuses_foreign_with_wrong_image` (409 "was not started by this launcher (image is ...)"; foreign alive).
- Timeout: `fd67_start_timeout_clear_message` (silent stub never answers; `start_timeout_s=1.2` → 504, "did not answer healthy ... within 1.2 s ... Press Stop llama-swap", pid alive and recorded); `fd67_status_after_timeout_is_starting` (state `starting`, owned); `fd67_stop_after_timeout_stops_started_process` (Stop stops the recorded silent stub and clears the entry).

## 6. Checks and results

- Pre-edit backup: `logs\pass67-pre-edit-backup.txt` PASS.
- `python -B -m py_compile scripts\website_service.py scripts\finetune_bench_test.py`: pass (`logs\pass67-py-compile.txt`).
- `node --check website\app.js`: pass (`logs\pass67-node-check.txt`).
- `python -B scripts\launcher_check.py`: 24/25 (`logs\pass67-launcher-check.txt`). Only `live_website_data_untouched` fails: the live website on 8089 (started 19:13:46, not by this pass) answered `/api/status` and created the empty `website\data\finetune` folder at 19:25:03; the check expects `website\data` to stay empty, which only holds while the live stack is not running. (The folder is gitignored and was left in place as runtime data of the live stack.)
- `python -B scripts\phase9_service_guard_test.py`: PASS 118/118 (`logs\pass67-service-guard.txt`).
- `python -B scripts\phase9_stop_ownership_test.py`: PASS 33/33 (`logs\pass67-stop-ownership.txt`).
- `python -B scripts\finetune_bench_test.py`: 201/203 (`logs\pass67-bench-test.txt`); all 23 new `fd67_*` checks pass; a rerun after the audit fixes (section 8) gave the same 201/203 with all 23 true. The two fails, `bm_full_api_options_stack_down` and `bm_full_api_stack_down_409`, need a stack-down state (all four reasons) but the live llama-swap v284 on 8080 is reported by `scripts\benchmark_service.py` as "llama-swap is not running at http://127.0.0.1:8080" because that file still requires JSON `/health`; the other three services are live, so the expected four reasons cannot appear. Earlier runs: the first run was 200/203 with `no_external_urls_in_site` also failing (the box text had `http://127.0.0.1:8080`; fixed by removing the scheme, giving 201/203), and one run had `ft_worker_exited` False (worker PID still alive at the instant of the check and gone seconds later; the check passed in the other two runs — a timing flake in an older check). Pass 66's report recorded the same three environment failures on its run.
- `python -B scripts\phase2_vault_check.py`: PASS (`logs\pass67-vault-check.txt`); README 80 lines, 6 sections.
- Live stack during the checks (not started by this pass): at 19:13:46 the full stack was started on this PC; `logs\bubba-pids.json` holds memory 9156, jspace 3840, graph 7488, website 7720 and `llama_swap` 5324 (`tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -listen 127.0.0.1:8080`). It stayed up through the checks and `/running` was `{"running":[]}` before and after (no model loaded). Traffic to 8080 from these checks was read-only (`GET /health`, `/running`, `/v1/models`); the llama-swap log (`logs\bubba-llama-swap.stdout.log`) has no POST, completion or unload line. The live website process (pid 7720) started before these edits, so it still serves the old code (`GET /api/llama-swap/status` on 8089 returned 404 while the static `app.js` read from disk already holds the new box). It was left running and was not restarted.

## 7. Concurrent work, commits and findings

- Commits as MrBubba (no push): (1) code and docs — `scripts\website_service.py`, `website\index.html`, `website\app.js`, `website\styles.css`, this report, `GamePlan\README.md`, and the vault notes (commit `30baf33`, 11 files); (2) a small follow-up commit records the hash in this report.
- The Pass 67 test section was already in `scripts\finetune_bench_test.py` when Chat 1's pass 66 code commit `f20f072` (19:34:35) took the whole file (571 added lines: this pass's 450-line section plus 121 lines of pass 66 checks). The tests are therefore in `f20f072`; the audit follow-up in section 8 later changed the stub logging, and that test-file change is in commit `1cafd2c`.
- Finding F1 (out of scope): `scripts\benchmark_service.py` `gpu_wait_state` still requires JSON `/health` with `status == "ok"`. Real llama-swap v284 returns plain `OK`, so the 08 Benchmarks tab and full-system readiness report "llama-swap is not running at ..." whenever llama-swap is live. It needs the same plain-`OK` acceptance that `swap_health_ok` got in `scripts\website_service.py`.
- Finding F2 (out of scope): root `README.md` section 5 step 2 says `http://127.0.0.1:8080/health` returns `{"status":"ok"}`; real llama-swap v284 returns HTTP 200 with plain `OK`. Root README was not edited because the tab steps did not change.
- Finding F3: `scripts\launcher_check.py` `live_website_data_untouched` fails while the live website runs (first `/api/status` call creates `website\data\finetune`).
- Finding F4: the older check `ft_worker_exited` is timing-sensitive (reads the worker PID right as the dry-run worker exits).

## 8. Read-only audit and follow-up fixes

One read-only audit ran after the first two commits and scored Spec 9/10, Design 5/10, Correctness 6/10, Quality 6/10. It confirmed the routes, guards, fake-stub start and stop, refusals and the 23 checks by reading the code and by running its own temp-port probes, and named these gaps; the in-scope ones were fixed in commit `1cafd2c`:

- **Stale message in the box:** a refusal or result line stayed in the box across the 5 s polls. `loadStatus` in `website\app.js` now clears the box message on a normal poll and keeps it only for the refresh right after a Start or Stop action (`keepFdMessage`), so a training-busy line does not outlive the run.
- **No-model-load check could miss a POST:** the fake stub logged only `do_GET`. It now logs the method and path of every request, and `POST`, `PUT` and `DELETE` answer 501 and are logged; `fd67_start_loads_no_model` now requires every logged line to be a `GET` to `/health`, `/running` or `/v1/models`.
- **Dead code and doubled work:** the unused `benchmarks` and `version` parameters were removed from `FrontDoor`; Start no longer builds the status object twice (a 200 reply gets `front_door` once from `front_door_status`, so it carries the model count).
- **One wording source:** the box now takes the starting, stopped, foreign and port-taken lines from the server's `message` and adds only the "Press Start" guidance, instead of keeping its own copy (which already differed for the foreign state).
- **Checks after the fixes:** `py_compile` pass, `node --check` pass, `scripts\finetune_bench_test.py` 201/203 with all 23 `fd67_*` checks true (only the two live-stack `bm_full_api_*_stack_down` checks fail), `scripts\launcher_check.py` 24/25 (only `live_website_data_untouched`), `scripts\phase9_service_guard_test.py` PASS 118/118, `scripts\phase9_stop_ownership_test.py` PASS 33/33, `scripts\phase2_vault_check.py` PASS.
- **Left for a later pass (files outside this pass's scope):** `FrontDoor` lives inside `scripts\website_service.py` instead of its own `scripts\front_door.py`; `_gpu_busy_reason` reads `FinetuneService._export_lock` through `getattr` and needs a public busy helper in `scripts\finetune_service.py`; the PID-file read/write in `FrontDoor` is a third copy beside `scripts\start_bubba.py` and `scripts\auto_merge.py`; findings F1 and F2 stand.
- **Not viewed:** the box was not opened in a browser in this pass (markup, CSS and JS were checked by reading, `node --check` and substring checks only). The owner should check its look at desktop and phone width on the first real Start press.

## 9. What waits for the owner

- Restart the stack once (`Stop-Bubba.cmd`, then `Start-Bubba.cmd`) so the website service loads the new routes; the stack running now started at 19:13:46, before these edits, and its `/api/llama-swap/status` answers 404.
- Open 03 Models with the front door stopped and press **Start llama-swap**; check the wait line, then "Running · llama-swap version v284 · 7 models · 0 loaded", the seven model IDs below, and that llama-swap `/running` is still empty (no model loaded until a chat request).
- Press **Stop llama-swap** and confirm port 8080 closes (and 8081–8083 if any model had been loaded).
- Still unmeasured for real: the healthy wait against real llama-swap v284 (40 s limit), Start refused during a real training run or export, Stop with a real foreign program on 8080. All of these were proved with fakes only.
