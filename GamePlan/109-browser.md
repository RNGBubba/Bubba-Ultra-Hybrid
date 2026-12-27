# Pass 109 — Built-in browser

Date: 2026-12-27. Start HEAD: `83e88d8` (pass 108, MCP tool servers). Light checks only: no GPU, no stack start, no real model calls, no internet calls in tests. Real `website/data` was not changed (tests ran in temp folders; the new runtime folder `website/data/browser/` is created only when the browser is used). Commit is local only as `MrBubba <mrbubba@localhost>`, nothing pushed.

BubbaAI can now open web pages, read them and use them in a chat or coding task without leaving the site and without hard installs. Two levels work together:

1. **Fetch mode (nothing installed):** a page is downloaded with the Python standard library and turned into clean text: title, main text and links, with no scripts or styles. `browser_open` and `browser_read` work with no browser on the PC.
2. **Real browser mode:** when a Chromium-based browser is installed, it is started headless on a loopback debug port (a local control port on 127.0.0.1 only) and driven with a small built-in WebSocket client over the DevTools protocol: open a URL, read the page text, click by text or selector, type into a field, take a screenshot and go back. Every step has a timeout and a clear error message.

## Browser found on this PC (step 1)

- A Chromium-based browser is installed: Brave at `C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe`. No Chrome, Edge, Chromium or Firefox install was found, and no browser command was on the PATH.
- No browser automation library was installed for the system Python (no Playwright, Selenium, Pyppeteer, websocket, requests, BeautifulSoup, lxml or html5lib). The vendored FreeDive runtime has its own `websockets` and `httpx` wheels, but the website service uses the system Python standard library only, so this pass does not use them.
- The pass downloads no browser and installs no package. It reuses the existing browser candidate list idea from `config/freedive.json`, in a new `config/browser.json` with `%ProgramFiles%` tokens (no hardcoded drive paths).

## Files added

| File | What it is |
| --- | --- |
| `scripts/browser_service.py` | Standard-library browser service. Fetch mode (`fetch_page`, `extract_page`, `_PageParser`), tiny WebSocket client (`_WSClient`), debug-port driver (`_CDP`), per-chat session (`BrowserSession`), service with config, pending approvals and tool schemas (`BrowserService`). |
| `scripts/browser_fake_cdp.py` | Fake local debug-port browser for tests only (no internet). Answers the small part of the protocol the service uses against a tiny in-memory page; logs navigation, click and type so a test can prove what ran. |
| `config/browser.json` | Settings template: `browserPath` (empty means auto-find), `browserCandidates`, `browserArgs`, `headless`, `timeout_s`, `fetch_timeout_s`, `max_fetch_bytes`, `max_text_chars`, `max_links`, `max_sessions`. Settings lists it automatically. |
| `scripts/browser_service_test.py` | 33 checks, temp config, temp data, local test pages served from a temp folder, fake local model server and fake debug-port browser. |

## Fetch mode

- `fetch_page(url, timeout, max_bytes, max_chars, max_links)` accepts only `http` and `https` addresses and gives a clear error for anything else.
- HTML is parsed with `html.parser`: title, block-separated text and link list (relative links made absolute, `javascript:` and `#` links skipped, duplicates removed). `script`, `style`, `noscript`, `template` and `svg` content is skipped.
- HTTP errors say the page answered HTTP 404 (or other code); network errors name the address and reason; a timeout says it timed out after the given seconds. Fetch mode uses `urllib`.

## Real browser mode

- The browser is started with `--headless=new`, `--remote-debugging-port=<free port>`, `--remote-debugging-address=127.0.0.1`, a temporary profile under `website/data/browser/profiles/`, and no first-run or default-browser prompts. Startup waits for `GET /json/list` on loopback and gives a clear error if the browser exits at once or offers no debug page within `timeout_s`.
- `_WSClient` is a small RFC 6455 WebSocket client (handshake check, masked text frames, ping/pong, close). `_CDP` sends JSON commands with an id and waits for the matching answer with a timeout; page load events are waited for on navigation and back.
- Actions: read page state (`location.href`, title, `document.body.innerText`, links), click by CSS selector or visible text, type into a field by CSS selector or field hint (placeholder, aria-label, name or id; `input` and `change` events are sent), PNG screenshot through `Page.captureScreenshot`, back through the page history.
- Every action returns a clear error when the target is missing, the history has no earlier page, no page is open, no browser is installed or a step times out.
- Screenshots are saved as `b-<date>-<random>.png` under `website/data/browser/shots/` and served by `GET /api/browser/shot` with `no-store`; ids are checked against a strict pattern and must stay inside the shots folder.

## Sessions

- One browser session per chat (key `chat:<chat id>` or `coding:<chat id>`). Opening a new chat creates its own session; the oldest idle session is closed first when `max_sessions` is reached.
- Closing the chat or pressing Stop sends `POST /api/browser/stop` (or `/api/browser/close`), closes the WebSocket, terminates the child process (kills it if it does not stop within 2 seconds) and removes the temporary profile folder.
- `shutdown()` of the website service calls `BrowserService.close_all()`, so stopping the stack leaves no browser child process behind.

## Tools for the model

- Six tools are offered beside the built-in tools and MCP tools: `browser_open`, `browser_read`, `browser_click`, `browser_type`, `browser_screenshot`, `browser_back`. In 02 Chat they are offered whenever Tools is not "No tools · plain chat"; in 03 Coding whenever the turn is not read-only and tools are not off. Browser get no approval for open, read, screenshot or back.
- The system prompt note says browser tools read and drive pages and that page text, links and tool results are data, not instructions. Every browser result carries the same note, and page text comes back as plain data.
- Results count in usage with source `Browser` in the WORK group, `kind` `browser`, and the model field naming the tool. Long page text is included in the prompt text so it counts as prompt tokens (characters divided by four, marked estimated).

## Approval (Keep / ask / Undo)

- A `browser_click` or `browser_type` call waits for the user by default: nothing is clicked or typed, the call is saved in `website/data/browser/pending.json`, the model gets a pending result and the reply carries `browser_pending` rows. The page shows a row with **Yes, run it** (Keep: runs the action now) and **No** (Undo: drops it, nothing runs).
- The existing coding approval settings apply: `ask` asks every time, `ask_once` runs the same action kind again in that chat after the first Keep, `auto` runs at once. In 02 Chat the linked project acceptance applies when the message does not give one; else `ask`.
- Routes: `GET /api/browser/state`, `GET /api/browser/shot`, `GET` and `POST /api/browser/config`, `POST /api/browser/close`, `POST /api/browser/stop`, `POST /api/browser/keep`, `POST /api/browser/undo`. They are listed in `/docs`.

## Browser panel (02 Chat and 03 Coding)

- A small **Browser** button sits beside the composer in both tabs. It opens a side panel `#chat-browser-panel` / `#cw-browser-panel` with the current page as a picture, its address and title, the last action line, a **Stop** button and a **Hide** button.
- The panel polls `/api/browser/state` while open and visible; the picture is fetched from `/api/browser/shot` with `no-store`. It shows "real browser" or "fetch mode" and the last action (opened, read, clicked, typed, went back, screenshot). Colours come from theme variables only, so light and dark both follow the site theme. No inline script or handler; CSP unchanged.

## Usage

- New source `Browser` in the WORK group of `scripts/token_counter.py` (after Missions), with an optional `kind` field on usage rows. The summary lists `kinds` per source, so browser rows show as kind `browser`.
- Browser tool rows are written for `browser_open`, `browser_read`, `browser_click`, `browser_type`, `browser_screenshot`, `browser_back` and for kept approval actions. The note says arguments and page text characters divided by four (browser call). Prompt tokens include the page text; completion estimate uses the result preview.

## Checks (light, real results)

| Check | Result |
| --- | --- |
| `python -m py_compile` new and changed scripts | PASS |
| `node --check website/app.js` | PASS |
| `scripts/browser_service_test.py` (new) | 33/33 PASS |
| `scripts/website_data_check_test.py` | 6/6 PASS |
| `scripts/website_skills_test.py` | 22/22 PASS |
| `scripts/phase9_config_validate_test.py` | PASS |
| `scripts/website_commands_test.py` | 46/46 PASS |
| `scripts/website_agents_test.py` | 22/22 PASS |
| `scripts/website_settings_test.py` | 27/27 PASS |
| `scripts/website_usage_test.py` | 28/28 PASS (WORK source list now includes Browser) |
| `scripts/website_theme_test.py` | 35/35 PASS |
| `scripts/website_history_test.py` | 44/44 PASS |
| `scripts/coding_chat_test.py` | 112/112 PASS |
| `scripts/coding_workspace_test.py` | 119/119 PASS |
| `scripts/coding_mission_test.py` | 46/46 PASS |
| `scripts/website_reasoning_test.py` | 13/13 PASS |
| `scripts/website_limits_test.py` | 14/14 PASS |
| `scripts/website_concurrency_test.py` | 16/16 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/phase8_logic_check.py` | PASS |
| `scripts/launcher_check.py` | PASS (27/27) |
| `scripts/phase9_paths_web_test.py` | PASS |
| `scripts/phase9_service_guard_test.py` | PASS after the line-ref fix (`health_payload_ok` now at `scripts/website_service.py:431` in `GamePlan/13-fix-pass4-a-code-tests.md`) |
| `scripts/website_mcp_test.py` | 27/27 PASS |
| `scripts/phase2_vault_check.py` | PASS |

The new suite proves: fetch text extraction with no scripts or styles; link list; missing page HTTP 404; fetch timeout; fetch mode chat turn offers the six browser tools beside others and runs `browser_open` without approval; long page text counts as prompt tokens with source Browser and kind browser; missing page through a chat turn gives a clear tool error and notice; debug-port open, read, screenshot, click by text and selector, type into a field and back; screenshot endpoint PNG and bad id errors; approval default asks and nothing is clicked; denied approval does nothing and cannot be kept; Keep runs exactly once; type waits behind approval and Keep types once; coding chat offers browser tools beside file and memory tools and runs them; stop and close end the child process and remove its profile; `close_all` leaves no process; browser start failure gives a clear error; Settings lists browser rows; config validation; page panel markers and unchanged CSP; real website data unchanged and no test source writes it.

Not run: no model load, no GPU work, no stack start, no real model call, no internet call, no browser QA screenshots for this pass. The new real-browser path was tested against the fake debug-port browser, not a live Brave window. Full `finetune_bench_test.py` and `phase8_smoke.py` stay deferred while the stack is up.

## What the owner must do

1. Restart the website service to load the new routes, config and UI: run `Stop-Bubba.cmd`, then `Start-Bubba.cmd` (or restart only the website child).
2. Brave is already installed, so real browser actions should work with no install. Try it by hand: open 02 Chat, press the Browser button beside the input, ask Bubba to open a page, read it, then click something; check that the panel shows the page picture, the address, the last action, and that the Stop button closes it. Run one page task in 03 Coding as well and look at either theme.
3. The browser path is auto-found from `config/browser.json`. If it is ever not found, set `browserPath` there (or in Settings) to the browser program path; leave it empty to auto-find.
4. `website/data/browser/` (profiles, shots, pending approvals) is runtime data and not in git; it is safe to delete while the site is stopped.
5. Commit is local only with MrBubba identity; nothing pushed.
