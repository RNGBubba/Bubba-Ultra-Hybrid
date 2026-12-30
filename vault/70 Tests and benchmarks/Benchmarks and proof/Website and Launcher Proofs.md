# Website and Launcher Proofs

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

This note collects the checks for the local website, the launcher files and the first-start flow. A **smoke test** is a short set of checks that proves the main parts start and answer. An **offline check** runs with no model server loaded. A **live check** runs with the real stack and a loaded model. **Headless** means a browser with no visible window, driven by a script. The hub is [[Benchmarks]]. Plain meanings are in [[Words - Website, Chat and Coding]].

## Checks at a glance

| Check | Result | Live or offline | Evidence |
| --- | --- | --- | --- |
| Phase 8 logic check | 20 of 20 | offline | template, route and guard checks on the website files |
| Phase 8 offline smoke (look pass) | 31 of 31 (history) | offline | kept as dated history |
| Phase 8 offline smoke (current log) | 35 of 35 | offline | current smoke log |
| Phase 8 live plan test | 19 of 19 | live, Mode A plus three tool services | graph, memory, J-Space and plain chats; unload all |
| Phase 8 browser live test | PASS | live, headless Chromium 1280x720 | zero console errors; four quick prompts; two-click Unload |
| Phase 9 Part 3 website | 25 of 25 | live, final build | tabs, chats in Modes A-D, unload, peak 11636 MiB |
| Launcher check | 35 of 35 | offline and temp website | browser open, clean stop, port claim, fake model stub |
| Front-door control checks (pass 67) | 23 checks | offline, fake llama-swap stub | start, stop, refusals, no model load request |
| First start live walk (pass 142d) | 11 of 11 | live, no model load | wizard asks once, writes config, second run silent |
| Fresh clone first start (pass 142k) | 25 of 25 first start checks; 11 of 11 browser | live, no model load | clean clone; all six ports 200; browser at 1366x768 |

## What the website checks cover

The Phase 8 offline smoke runs the website service on a temporary port with a temporary data folder. It checks that the static page and assets answer 200, that the page has no external links, that the graph snapshot is read only, that chat and unload answer 503 when no model server is up, and that bad requests are refused: bad message or model 400, bad Host or Origin 403, wrong Content-Type 415, a request to the data folder 404, and a clean shutdown exit 0. The logic check covers the page template, tools, mode picks, route guards and the config generator.

The Phase 9 Part 3 live check uses the final build. It checks the page and assets, `/api/status`, `/api/models`, `/api/services`, `/api/graph`, and the tool-loop chats in Mode A: graph 1.841 s, memory 4.725 s, J-Space 3.089 s and plain 0.137 s. It also checks two chats sent at the same time (both answered), a 10-turn session (0.065 to 0.136 s per turn), the unload-all control, and website chats in Modes B, C and D. The peak during the check was 11636 MiB GPU and 16.17 GB RAM. Two earlier attempts failed on a test-check bug, not a service fault; both are kept as history.

The browser checks on the five-tab field-ledger version ran on a live stack at 1280x720. The page showed all seven model cards and the panels, the graph trail rendered, all four quick prompts worked, and the two-click Unload flow cleared all models. The logs show zero console errors.

## Launcher and front door

The launcher is the start file the user runs, for example `Start-Bubba.cmd` on Windows. In `scripts\start_bubba.py`, `open_website` and `should_open_website` decide whether to open the site, and `announce_website` opens `http://127.0.0.1:8089` after the website health check passes. `--no-browser` or `BUBBA_NO_BROWSER` skips the open. `scripts\stop_bubba.py` waits 40 s for the service ports to close and 12 s for the memory children before a forced stop. The launcher check proves the open, skip and failed-health paths with a fake opener. It also starts a temporary website and stops it cleanly.

The pass 67 front-door checks added `FrontDoor` to `scripts\website_service.py` and the routes `GET /api/llama-swap/status`, `POST /api/llama-swap/start` and `POST /api/llama-swap/stop`. With a fake llama-swap stub they prove start, stop, refusals while a training or export is busy, refusal when the port is owned by another program, and that a start sends no model load request. See [[Serving Front Door and API Key]].

## Fresh clone proof

Pass 142k cloned the repo into a new folder with no models, logs, data or local config. `Start-BubbaAI.cmd --first-start` asked the questions, created every writable folder inside the clone, wrote the config files and started all six services on the default ports. `Stop-Bubba.cmd` closed every port, and the second start asked nothing. A headless browser check opened the Home overview, the `01 Chat` tab, a theme switch and all seven Settings pages with zero page, script or console errors. The report is `GamePlan\142k-fresh-clone.md`. See [[First Start Walkthrough]].

## What is offline and what is live

- Offline checks use a temporary port, a temporary config and a temporary data folder. They never call live services and never load a model.
- Live checks use the real stack on default ports. The Phase 8 and Phase 9 runs loaded real models and measured real GPU and RAM numbers.
- The launcher, first start and fresh clone checks deliberately load no model and do no GPU work.
- Browser QA checks need a Chromium-based browser. They are described in [[Browser QA and Headless Checks]].

## Limits

- The evidence files live under the logs folder, which is not part of a public clone. The results above are copied from the checked records.
- A docs-only pass does not start the stack. Real-chat checks wait for a pass that has the owner's go.
- The fresh clone check ran on Windows. Linux and macOS start were not tested live.

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Speed Benchmarks - 4B and Slot]], [[Speed Benchmarks - Ornith 9B]], [[Memory, J-Space and Graph Proofs]], [[Benchmark and Test Pass History]]
- Related: [[Trainer Website]], [[Launchers and Start Stop Flow]], [[Server and Ports]], [[Serving Front Door and API Key]], [[First Start Walkthrough]], [[Website QA and Browser Testing]], [[Release Process and Gate]], [[Release Notes, HF Upload and Public Set]], [[Index]]
