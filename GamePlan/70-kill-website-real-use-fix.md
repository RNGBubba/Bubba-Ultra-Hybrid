# 70 — Kill website real-use fix: fast port probes, kill log, answer before stop

Date: 2026-12-25. Owner request: on the real site the owner pressed the new **Kill website** button and it did not work. His words: "also i had to stop the website via cmd, the kill website doesnt work." He then stopped the site by hand in its cmd window. He started the stack from `Start-Bubba.cmd`. This pass finds the cause from the code and a real test, makes the next real press write exactly where it stops, fixes every real cause, and adds real-process checks.

Scope: `scripts\website_service.py`, `scripts\stop_bubba.py`, `scripts\finetune_bench_test.py`, `website\index.html`, `website\styles.css`, `website\app.js`, this report, `GamePlan\README.md`, two stale line refs in older reports, and vault notes ([[Trainer Website]], [[Server and Ports]], [[Start Here]], [[Index]]). Not edited: `scripts\start_bubba.py`, `scripts\service_guard.py`, `config\`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `backups\main`. No model was loaded, no training run and no GPU test were run. A real website process was started on a temp port with a copy of `config\website.json` and stopped again; the PC was left as found (site down, no llama-swap, ports 8080 and 8089 free). Pre-edit backup: `logs\pass70-pre-edit-backup.txt` PASS (slot3 rotated, date 2027-01-02, 246 files, 7,297,459 bytes; `backups\main` untouched).

## 1. What the owner's press left behind

- `logs\phase8-website-requests.jsonl` has no `site/kill` line from 20:43 to 20:46 on 2026-12-24. That file is written only after the JSON answer is sent (`session_log(entry)` in `scripts\website_service.py`), so a request that was still running or was abandoned by the page writes no line. The line proves no answer reached the page, not that the press was never sent.
- `logs\phase8-website-service.log` and `logs\bubba-pids.json` show the site was stopped at 20:46:21 by a manual `POST /admin/shutdown`, after the services stopped in `SiteCloser` order (J-Space 20:46:10, memory 20:46:13, graph 20:46:15). Only the website and llama-swap entries were left in the PID file.
- Before this pass the kill path wrote no progress at all to any log. A slow or stuck kill was silent on disk and on the page until the answer was ready.
- Reproduced on a real website process on a temp port with a copy of the config: `POST /api/site/kill` gave no answer within 30 s after the first steps; the services step took 4.53 s, the llama-server step 4.52 s, llama-swap 0.60 s, then the request stalled in the final port check; the process stayed alive and the temp port stayed open. Direct timing of `stop_bubba.port_open` on a closed loopback port: 1.507 s each call.

## 2. The real cause

On Windows a connect to a **closed** loopback port waits for the full timeout instead of failing at once. `stop_bubba.port_open(port)` wraps `service_guard.port_open(port, host, timeout=1.5)`, so every closed port cost 1.5 s. `SiteCloser` and `FrontDoor` called it many times: three services with several probes each, the model ports, the front door, `FrontDoor.stop` waiting on its ports, and the final sweep over every kill and model port on each loop. The full kill took about 40 to 55 s. During that time the page showed only "Closing..." and no log line appeared. The owner waited about 12 s, saw nothing, and stopped the site by hand.

List of real-world ways the press can fail on this PC, and which the code allowed:

| Way it can fail | In the code? |
| --- | --- |
| A fetch that never returns because the work takes far too long while the server stays busy | **Yes — the real cause.** Closed-port probes with a 1.5 s timeout made the kill take 40 to 55 s; the page waited up to 60 s and showed no progress; the owner gave up first. |
| The server dying before the JSON answer is flushed | No. The answer is written and flushed first (`_send_json`), then a shutdown thread waits 0.5 s. Real test: HTTP 200 in 4.3 s, process exit 0.6 s later, port closed. Flush is now explicit. |
| The PID file missing, or owned by the launcher's shell rather than the server | No. `Start-Bubba.cmd` runs `scripts\start_bubba.py`, which records the real server PIDs; the old PID file held the website and llama-swap PIDs. Missing entries only add clear refusal notes and never block the close. |
| The route refusing because the site thinks it did not start llama-swap | No. The kill route does not check who started llama-swap; `FrontDoor.stop` uses the recorded PID and port owner and reports a refusal by name. |
| The 0.5 s shutdown timer cut short | No. It starts only after the answer is sent; the real process still exits cleanly after the answer. |
| The confirm dialog state (button still blocked from an earlier try) | No. The dialog opened and the button is re-enabled on every failed path; the page catch now also checks `/health` and says plainly when the site is still running. Also not the cause of silence: the new log writes at the start of the attempt. |
| The site served from a different port than the PID file says | No. The PID file is not used for the website port; the website stops through its own shutdown thread in the same process. |
| Windows refusing to end a process that holds the console | No. The website ends itself through `service.shutdown` in its own process; no external kill of the console process is needed. |
| A real service refuses to stop | Allowed by design, and named. The step times out, ownership rules refuse a force stop it did not start, and the refusal names the service, its PID and the open port. |

## 3. What changed

- **Fast closed-port probes, Stop-Bubba default kept:** `stop_bubba.wait_ports_closed(ports, seconds=8.0, timeout=None)` now takes an optional timeout. `timeout=None` keeps the old `port_open` default for `Stop-Bubba`; `FrontDoor` and `SiteCloser` pass `timeout=0.25`. `SiteCloser._port_open` and `FrontDoor._port_open` use `sg.port_open(..., timeout=0.25)`. The final sweep collects the open ports once per loop and probes again only while something is still open. A closed temp port now costs 0.25 s instead of 1.5 s.
- **Kill log:** every attempt writes to the kill log, by default the `site-kill.log` file in the PID file's folder (production: `logs\site-kill.log`; a test with a temp PID file writes a temp log). Lines carry the time and name: attempt start (paths, ports, swap port), every step start and done with duration, closed list, refused list, notes, each service checked with recorded PID and port, llama-server model ports, `FrontDoor.stop` result, the final summary with open ports and total seconds, the website step, and the shutdown thread start. A step that throws is caught, logged as an error refusal, and the remaining steps still run. A failed log write never raises.
- **Always a JSON body:** `kill_site()` wraps `SiteCloser.run()` in try/except and returns a JSON dict with `site_closing: false` and a message ending "Details are in logs/site-kill.log." (HTTP 500) on an unexpected error. The handler wraps the kill, forces a dict, writes the JSON and flushes it, starts the shutdown thread in `finally`, and logs the shutdown thread start. `kill_site()` also returns the log path as `kill_log`.
- **Page tells the truth:** `website\index.html` adds a fixed line "Details are in logs/site-kill.log" in the result panel (`#kill-log-note`), shown with the result; `website\styles.css` styles it. In `website\app.js`, if the kill fetch fails with no JSON, the page asks `/health` (2 s): if the site is still alive it resets the closing state, re-enables the button and shows "Kill website did not finish: the site gave no answer (<error>). The site is still running. Details are in logs/site-kill.log"; only a failed health check marks the site closed.
- **Test seams only:** `WebsiteService` and the CLI accept `--pid-file`, `--children-file`, `--site-kill-log`, `--site-kill-ports` (JSON map), `--front-door-port`, `--site-kill-service-timeout`, `--site-kill-kill-timeout` (and matching constructor arguments). Production defaults are unchanged.
- **Small extra fix:** `ck_skip()` in `scripts\finetune_bench_test.py` (pass 65 helper) returned `bool(cond)` with no `cond` name; it crashed the whole bench when the resources check took its "system busy" skip path during this pass. It now returns True; the skip record is unchanged.
- **Old line refs:** three refs in reports 13 and 15 pointed to lines moved by earlier passes in `website_service.py` and `stop_bubba.py`; re-pointed to the current lines with the same symbols beside them.

## 4. Real-process and browser proof

- Real website process on a temp port (copy of `config\website.json`, temp data folder under the project, all kill ports temp free ports): a real HTTP `POST /api/site/kill` with a browser-style `Origin` and JSON body answered HTTP 200 in 4.32 s with 7 steps and "The site is closed. You can start it again with Start-Bubba.cmd."; the process exited with code 0 about 0.6 s later; the temp port was closed; the kill log held attempt started, all 7 steps, attempt finished ok=True total=4.18 s, the website step and the shutdown thread line.
- Browser check, done: headless Chromium from the local Playwright cache, driven over the DevTools protocol with Node, against the real temp-port site. The **Kill website** button opened the confirm dialog ("Kill website? This closes the website, the front door and every local service. Continue?"); **Kill website** in the dialog sent the request; the result panel showed title "Website closed", each step with its note, "The site is closed. You can start it again with Start-Bubba.cmd.", the line "Details are in logs/site-kill.log", the button text "Site closed" and the status pill "SITE CLOSED". The site process exited and the kill log showed the attempt finished in 4.19 s. The browser check used temp ports and no model load.
- Real website process plus a real stub service that refuses to close: a real Python HTTP stub on a temp port, recorded in the temp PID file under J-Space with a different script path, answered the shutdown POST but kept running. The kill returned HTTP 200 with `site_closing: true`, `ok: false`, and the refusal "J-Space service (pid X): was not started by this launcher (command line does not contain script ...); not stopped." plus the open-port line; the kill log carried the same named refusal; the stub stayed alive; the website process exited and its port closed. The test killed the stub itself after the check.
- Not checked: the kill with a real full stack and loaded models (no model load or GPU test allowed in this pass). That is the one real press that waits for the owner.

## 5. Tests added at the end of `scripts\finetune_bench_test.py` (Pass 70)

Four checks `kw70_*`; the pass 68 fake-stub checks stay:

1. `kw70_closed_port_probe_fast_and_kill_log`: in-process `SiteCloser` on temp closed ports runs in under 7 s (was about 35 s with the old probes), is `site_closing: true` and `ok: true`, writes the attempt start and finish lines, default kill log name is `site-kill.log`, and the page files hold the note line and the alive-check text.
2. `kw70_real_site_process_kill_stops_and_logs`: the real website process on a temp port from a copy of `config\website.json`; real HTTP POST; HTTP 200 in under 15 s, 7 steps, closed message, `kill_log` path, exit code 0, port closed, and every required kill log line (attempt start, each step, website step, shutdown thread start, attempt finished ok=True).
3. `kw70_real_stub_refusal_named_and_left_alive`: the real website process plus the real stubborn stub; the stub is named in the JSON refusal and the kill log with its PID and "not stopped", stays alive, while the website process exits and its port closes.
4. `kw70_real_press_fail_copy`: a temp proof script runs the real-press check; the good run passes and a bad run (kill log path is a folder) fails, writing `logs\pass70-kill-real-fail-proof.fail-20261224-213816-10936.json` with `kw70_real_site_kill_logs_and_stops: FAILED`.

## 6. Checks and results

- Pre-edit backup: PASS (`logs\pass70-pre-edit-backup.txt`).
- `python -B -m py_compile scripts\website_service.py scripts\stop_bubba.py scripts\finetune_bench_test.py`: pass. `node --check website\app.js`: pass.
- `python -B scripts\finetune_bench_test.py` with the stack down: **PASS 229/229** (`logs\pass70-bench-test.txt`); all four `kw70_*` checks true.
- `python -B scripts\phase9_service_guard_test.py`: **PASS 118/118** (`logs\pass70-service-guard.txt`).
- `python -B scripts\phase9_stop_ownership_test.py`: **PASS 33/33** (`logs\pass70-stop-ownership.txt`).
- `python -B scripts\launcher_check.py`: **PASS 25/25** (`logs\pass70-launcher.txt`).
- `python -B scripts\phase2_vault_check.py`: **PASS** (`logs\pass70-vault.txt`; root README 70 lines / 6 sections, `GamePlan\README.md` 80 lines / 6 sections, 0 control characters, 0 forbidden name hits).

## 7. Commits and concurrent work

- Commit (1) as MrBubba (no push): code, site files, tests, this report, `GamePlan\README.md`, the two old report ref fixes and vault notes — COMMIT_PLACEHOLDER_1. Commit (2) records that hash here and in the README pass 70 row — COMMIT_PLACEHOLDER_2. Only files from this pass were staged; other chat work was not touched.

## 8. What waits for the owner

- Start the stack with `Start-Bubba.cmd`, open the site, press **Kill website** once, and press **Kill website** in the confirm dialog. The page should show "Closing..." briefly, then "Website closed" with the step list and "Details are in logs/site-kill.log". If anything stops short, the kill log in `logs\` names the step, what closed and what refused.
