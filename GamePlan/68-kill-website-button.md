# 68 — Kill website button: close the site stack from the header

Date: 2026-12-25. Owner request: "we should probably add a Kill website button that closes out everything at the top next to the local only box. This can be a way we can close it really easily when needed. It would need to close everything tho". The old stack running on the PC (llama-swap pid 5324 on 8080, website pid 7720 on 8089, memory 9156, J-Space 3840, graph 7488) was started before these edits and served old code; it was stopped at the end of this pass so the owner can start it again and see the new page.

Scope: `scripts\website_service.py`, `scripts\stop_bubba.py`, `scripts\finetune_bench_test.py`, `website\index.html`, `website\app.js`, `website\styles.css`, this report, `GamePlan\README.md`, and vault notes ([[Trainer Website]], [[Server and Ports]], [[Start Here]], [[Index]]). Also re-pointed one stale line reference in `GamePlan\15-fix-pass5.md` because the `scripts\stop_bubba.py` edit moved `_norm` down; the check `report_line_refs` found it and it now points at the new lines. Not edited: `scripts\start_bubba.py`, `scripts\service_guard.py`, `scripts\benchmark_service.py`, `scripts\finetune_service.py`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `config\llama-swap.yaml`, root `README.md`, `website\data\`.

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no compile except the requested `py_compile`/`node --check`, no real llama-swap or llama-server started by the tests. Every proof uses temp Python stubs on free temp ports outside 8080–8089 and temp PID/children files. Pre-edit backup: `logs\pass68-pre-edit-backup.txt` PASS (slot1 rotated, date 2026-12-31, 245 files, 7,057,508 bytes; `backups\main` untouched).

## 1. Where the button is and what the page shows

- **Header:** `website\index.html` now has `<button id="kill-website" class="kill-btn" type="button">Kill website</button>` in the top bar status group, right after the **LOCAL ONLY** badge and before the connection pill. It uses the same small mono header style as the pills, with the danger colour (`--danger`) and a filled hover (`.kill-btn` in `website\styles.css`).
- **Confirm step:** pressing the button opens a browser dialog (`<dialog id="kill-dialog">`, same header look). Its text is exact: "This closes the website, the front door and every local service. Continue?" with **Cancel** and **Kill website** buttons. If the browser has no `<dialog>` support, `window.confirm` asks the same question. Nothing closes until the owner confirms.
- **Work in flight:** while the close runs the button reads "Closing..." and is disabled. On a clean or partial close the status pill becomes `SITE CLOSED`, the button stays disabled and reads "Site closed".
- **What was closed:** a result panel (`#kill-result`) at the top of the page lists each step in order with "Closed: ..." lines and, for anything that refused, a "Not closed: <name> - <why>" line. It never reports a refusal as closed.
- **Closed line:** after the answer arrives, the panel shows: `The site is closed. You can start it again with Start-Bubba.cmd.` (or, with refusals: `The site is closed, but some items did not close (see the list above). You can start it again with Start-Bubba.cmd.`). All three page polls (status every 5 s, graph every 30 s, fine-tune every 1.4 s), the Refresh button, tab visibility refresh and the load helpers stop when the page is closing or closed (`state.siteClosing` / `state.siteClosed`), so it does not poll dead routes forever.
- **Refusal before anything closes:** the panel title reads "Kill website refused" and shows the plain instruction text; the button is enabled again and the page keeps working.

## 2. What closes, in order

The route is `POST /api/site/kill`. `SiteCloser` in `scripts\website_service.py` runs the steps in this fixed order (`SITE_KILL_STEPS`):

| Step | What it closes | Rule reused | Report line |
| --- | --- | --- | --- |
| 1 `training` | Any training run or export started from the site (fine-tune workers, auto-export thread, export lock, embedder switch) | `FinetuneService.shutdown()` (control stop, then verified kill of its own worker) plus export-lock wait; a run that cannot stop refuses everything | `fine-tune run <id> stopped` |
| 2 `memory_worker` | Memory worker: recorded embed/rerank `llama-server.exe` children (8085/8086) | `stop_bubba.stop_memory_children`: recorded PID, exact `tools\llama.cpp\b13435\llama-server.exe` image, recorded model in command line, port owner is that PID; never by image name | `memory worker (pid N, port P) closed` |
| 3 `benchmarks` | Active benchmark jobs | `BenchmarkService.cancel_active` + `wait_idle`; partial results kept | `benchmark run <id> stopped (partial results kept)` |
| 4 `services` | J-Space (8087), memory (8084), graph (8088) | `stop_bubba` recorded-PID rules: alive, image, script, port owner; POST `/admin/shutdown`, wait for port and process gone, force kill only after the same checks pass again | `J-Space service (pid N, port P) closed`, `memory service ...`, `graph service ...` |
| 5 `llama_server` | `llama-server` model processes under llama-swap (config `proxy:` ports 8081–8083) | Only when llama-swap is the recorded, owned process; POST `/api/models/unload` to that recorded port and wait for the model ports to close | `llama-server on port P stopped by llama-swap unload` |
| 6 `llama_swap` | llama-swap (8080) and its child tree | `FrontDoor.stop()` (exists from pass 67): recorded PID, image, config in command line, port owner; `taskkill /T`, then wait 8080 and model ports closed | `llama-swap (pid N) and its child tree closed` |
| 7 `website` | The website server (8089), last | Handler writes the JSON answer first, then a daemon thread calls `WebsiteService.shutdown(server, delay=0.5)`; the page gets its answer before the socket closes | `website server (this page closes last)` |

- After the six process steps, `SiteCloser.run()` waits up to 3 s and checks all stack ports except the website port: 8080, the model ports, 8084, 8085, 8086, 8087 and 8088. Each port still open is added to `open_ports` and (if no refusal already names it) reported as "port P is still open (pid N)".
- `logs\bubba-pids.json` entries are dropped only for processes confirmed closed, the same way `FrontDoor` drops `llama_swap` today. When every port is closed and nothing refused, the PID file is removed, the same end state as `Stop-Bubba.cmd`. A refusal keeps the file so the next `Stop-Bubba.cmd` or start sees the records.
- No second stop way: every kill and shutdown POST uses the `stop_bubba` helpers (`pid_alive`, `recorded_owned`, `matches_process`, `process_info`, `taskkill_pid`, `post_shutdown`, `port_open`, `port_owner`, `wait_ports_closed`), and llama-swap goes through the existing `FrontDoor.stop()`.
- `stop_bubba.stop_memory_children` now also returns a structured result (`stopped`, `refused`, `pruned`) and takes an optional `children_file` test seam; its log lines and ownership checks are unchanged, so `Stop-Bubba.cmd` behaves as before.

## 3. Refusal texts (exact)

The action refuses cleanly and tells the owner what to do. A refusal never kills a process it cannot confirm.

- **Training run did not stop** (HTTP 409, nothing else closed, page stays open): `Kill website refused: training run <run-id> (pid <pid>) did not stop. The other services were not closed. Run Stop-Bubba.cmd, or end that worker in Task Manager, then press Kill website again.`
- **Export or embedder switch still running** (HTTP 409, nothing else closed, after a 5 s grace wait): `Kill website refused: a model export or embedder switch is still running. The other services were not closed. Wait for it to finish, then press Kill website again, or run Stop-Bubba.cmd.`
- **Service entry not ours:** name `<label> (pid N)`, why `was not started by this launcher (<why>); not stopped.` (`<why>` is the `matches_process` text: image mismatch or command line does not contain script/config).
- **Port held by another program, no record:** name `<label> on 127.0.0.1:<port>`, why `port <port> is open (pid <pid>) but no <label> is recorded as started by this launcher; not stopped.`
- **Recorded PID gone, port still open:** name `<label> (pid N)`, why `recorded pid N is gone, but port P is still open (pid <owner>); not stopped.`
- **Port owned by a different PID:** name `<label> (pid N)`, why `port P is owned by pid <owner>, not the recorded pid N; not stopped.`
- **Owner unverified or process info unavailable:** named with `port P is open but its owner could not be verified; not stopped.` or `process info unavailable: <error>; not stopped.`
- **Process did not die after the verified force stop:** name `<label> (pid N)`, why `did not close; process is still alive, port P is still open (pid N).`
- **Memory worker refused:** name `memory worker (pid N, port P)`, why `not the recorded memory child (image path match=..., model match=..., port owner match=...); not killed`.
- **Benchmark did not stop in time:** name `benchmark run <id>`, why `did not stop in time; partial results may be missing`.
- **llama-server not stopped:** name `llama-server on port P (pid N)`, why `llama-swap is not recorded as started by this launcher (<why>); the model server on port P was not stopped.` or `did not stop after llama-swap unload (HTTP <code>); it should close with llama-swap below.`
- **llama-swap refused:** name `llama-swap (pid N)`, why the exact `FrontDoor.stop()` text (for example `llama-swap pid N was not started by this launcher (...); not stopped.`, `Port P is open (pid N) but no llama-swap is recorded as started by this launcher; stopped nothing.`, `Port P is owned by pid X, not the recorded llama-swap pid N; not stopped.`).
- **Port still open at the end:** name `port P is still open (pid N)`, why `something this launcher did not start, or a process that did not stop, still holds it.`
- **Already running:** a second Kill website while one is in flight gets HTTP 409 `Kill website is already running. Wait for it to finish.`

## 4. Routes, guards and status codes

- `POST /api/site/kill` → 200 with `ok`, `site_closing`, `steps`, `closed`, `refused`, `open_ports`, `message` when the site is closing (clean or partial; partial means `ok: false` and refusals listed, the page still shows the closed line); 409 with `ok: false`, `site_closing: false`, `error`, `message` for a training/export refusal or an in-flight call; 403 bad Host or Origin; 415 non-JSON Content-Type; 2 MB body cap; loopback only. `/docs` and `/api` list the route.
- Handler: after `_send_json`, a daemon thread runs `service.shutdown(server=self.server, delay=0.5)` so the answer is written before the server stops; the close path is the existing `WebsiteService.shutdown()` (cancels any leftover benchmark, stops any leftover worker, shuts the server down).
- `WebsiteService.__init__` builds `self.site_closer = SiteCloser(self.root, front_door=self.front_door, finetune=self.finetune, benchmarks=self.benchmarks, log=self.log)`.

## 5. Localhost URL check fix

`no_external_urls_in_site` in `scripts\finetune_bench_test.py` failed on site text that names `127.0.0.1:8080` with a scheme (the pass 67 box text once did). A local address is not an external URL. The new helper `site_external_urls(text)` removes `http://`, `https://` or scheme-less `//` URLs whose host is `127.0.0.1` or `localhost` (any port, with a host boundary so `127.0.0.1.example.com` is not treated as local) and then refuses any remaining `http://`, `https://`, `//cdn` or protocol-relative dotted host. The check now uses this helper and records any hits in its detail. Proof: the helper accepts a page with `http://127.0.0.1:8080/health`, `http://localhost:8089/`, `https://127.0.0.1:8080/v1/models` and plain `127.0.0.1:8080`; and a temp proof run of the same check on a page with `http://example.com/outside` exits 1 and writes a `.fail` JSON whose `failure_summary` names `no_external_urls_in_site: FAILED` (`logs\pass68-url-fail-proof.json`; the failed copy is kept in the logs folder with `.fail-` in its name).

## 6. Tests added at the end of `scripts\finetune_bench_test.py` (Pass 68)

12 checks with prefix `kw68_`, all true:

- `kw68_header_button_and_confirm`: served page has the button after `pill-local` and before the status pill, the dialog with the exact confirm sentence and Cancel/Kill buttons, the JS handlers and `/api/site/kill`, the closed line in both HTML and JS, `state.siteClosed`, and the `.kill-btn`/`.kill-dialog` CSS.
- `kw68_close_order_site_last`: `SITE_KILL_STEPS` is exactly training, memory_worker, benchmarks, services, llama_server, llama_swap, website.
- `kw68_docs_lists_route`: `/docs` lists `/api/site/kill`.
- `kw68_url_check_allows_localhost_rejects_outside`: local URLs pass; `http://example.com/outside` and `//cdn.example.com/x.js` fail.
- `kw68_url_outside_link_fails_with_fail_copy`: pass run exits 0 for local text; outside-link run exits 1 with a `.fail` JSON (`exit_code: 1`, `failure_summary` names the check).
- `kw68_routes_guard_style`: text/plain POST → 415; bad Origin → 403.
- `kw68_fake_stack_closes_in_order_and_reports`: real temp stub processes for the memory worker, J-Space, memory, graph, llama-swap and its llama-server child, a temp website server and fake trainer/benchmark objects. The route closes the stack; events prove the real order (training, memory-worker kill, benchmark cancel, J-Space shutdown, memory shutdown, graph shutdown, llama-swap unload with llama-server child kill, llama-swap kill); every stub is gone, every port is closed, the temp PID file is removed, the steps match the fixed order and every closed item is named in the report.
- `kw68_closed_line_shows`: the reply carries `site_closing: true` and the exact closed sentence, website is the last step, and the page text holds the same line; the website port closes after the reply.
- `kw68_stubborn_stub_reported_by_name`: a stub whose taskkill is forced to fail is reported as `graph service (pid N)` with a `did not close ... port ... still open` reason, stays alive, and the report is `ok: false` with `site_closing: true`.
- `kw68_stranger_process_never_killed`: a stranger stub on a temp J-Space port with no record gets no shutdown POST, stays alive, and is reported as `J-Space service on 127.0.0.1:<port>` with `port ... is open (pid N) but no J-Space service is recorded ...; not stopped.`
- `kw68_training_refusal_blocks_all`: a live worker whose run will not stop gives `http_status: 409`, one step only, the exact instruction text, no benchmark call, no stub event, worker still alive.
- `kw68_export_refusal_blocks_all`: a held export lock gives `http_status: 409`, one step only, the export refusal text, and `finetune.shutdown` is never called.

## 7. Checks and results

- Pre-edit backup: `logs\pass68-pre-edit-backup.txt` PASS (date 2026-12-31, slot1).
- `py_compile` on `scripts\stop_bubba.py`, `scripts\website_service.py`, `scripts\finetune_bench_test.py`: pass.
- `node --check website\app.js`: pass.
- `scripts\phase9_service_guard_test.py`: **PASS 118/118** (`logs\pass68-service-guard.txt`). The five vault reset checks first failed on a stale `report_line_refs` entry in report 15 caused by the `stop_bubba.py` edit; fixed, then 118/118.
- `scripts\phase9_stop_ownership_test.py`: **PASS 33/33** (`logs\pass68-stop-ownership.txt`).
- `scripts\launcher_check.py`: **PASS 25/25** (`logs\pass68-launcher.txt`) after the old stack was stopped and the empty `website\data\finetune` folder created by the old live site was removed. Before the stop it was 24/25 (only `live_website_data_untouched`, the known finding F3 from report 67).
- `scripts\finetune_bench_test.py` (`logs\pass68-bench-test.txt`): **PASS 215/215** with the stack stopped. All 12 `kw68_*` checks pass. With the old stack running the same suite gave 213/215 with all 12 new checks true; the two fails were the known report 67 finding F1 (`bm_full_api_options_stack_down` and `bm_full_api_stack_down_409`, because `scripts\benchmark_service.py` still requires JSON `/health` from live llama-swap v284 which answers plain `OK`).
- `scripts\phase2_vault_check.py`: **PASS** (`logs\pass68-vault-check.txt`); README 80 lines, 6 sections. The check first failed because `logs\bubba-pids.json` is removed when the stack stops; the three vault notes that backticked that runtime file now say `bubba-pids.json` (the launcher PID file in the logs folder) instead.

## 8. Live stack stopped at the end of this pass

The stack running before this work was stopped with the launcher's own stop path (`scripts\stop_bubba.py`, same rules as `Stop-Bubba.cmd`; output in `logs\pass68-stop-live-stack.txt`): website pid 7720 answered `/admin/shutdown` HTTP 200, graph 7488, J-Space 3840 and memory 9156 answered HTTP 200, llama-swap pid 5324 and its child tree were stopped, and the script printed `Stop verified: ports 8080, 8084, 8085, 8086, 8087, 8088, 8089 are closed.` A direct check after it confirmed all five PIDs are gone, ports 8080 and 8089 (and 8084–8088) are closed, and the old PID file is removed. Nothing else was touched (no model was loaded; llama-swap `/running` was empty before the stop). The site is down; the owner can double-click `Start-Bubba.cmd` to start the new code. The new site stack was not started by this pass.

## 9. Commits and concurrent work

- Commits as MrBubba (no push): (1) code, site, this report, `GamePlan\README.md` and the vault notes — commit `ccfb9bf` (14 files); (2) a small follow-up records the commit hash here and in the README pass 68 row.
- `GamePlan\README.md` stays 80 lines and 6 `##` sections: the pass 64/65 and 66/67 rows were combined into one row ("sweeps and controls 64 to 67") and the pass 68 row was added.
- Left for a later pass (outside this pass's scope): finding F1 in `scripts\benchmark_service.py` (plain `OK` health), finding F2 in root `README.md`, and moving `SiteCloser` to its own module beside `FrontDoor`.

## 10. What waits for the owner

- Start the stack fresh with `Start-Bubba.cmd` (or `python -B scripts\start_bubba.py`), open the site and look at the **Kill website** button and dialog at desktop and phone width.
- Press **Kill website** himself and confirm: the page lists each step, shows the closed line, and the site stays closed (ports 8080–8088 and 8089 closed) until he starts it again. This pass proved the flow with fake stubs only, not in a browser and not against the real stack.
- Press **Start llama-swap** on the 03 Models tab from pass 67 and check it runs the real llama-swap and lists the seven model IDs. Not done in this pass.
- Still unmeasured for real: Kill website with a real training run or export running (refusal), with real loaded llama-server models (unload step), and with a real foreign program on a stack port. All of these were proved with fakes only.
