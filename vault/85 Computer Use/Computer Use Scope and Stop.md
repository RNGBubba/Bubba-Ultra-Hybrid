# Computer Use Scope and Stop

Part: Computer Use. Folder: `85 Computer Use\`.

This note covers the wrapper that lets the site call the optional FreeDive helper: the bridge, the stop contract, the deny list, approval and the manual checklist. Feature view: [[FreeDive Computer Use]].

## Shape of the wrapper

- `scripts/freedive_service.py` is a loopback-only HTTP service on a guarded port from `config/freedive.json` (`portCandidates` 8090, 8091, 8092; fixed stack ports 8080 and 8084 to 8089 are refused). Every route except `GET /health` needs the per-run token from `data/freedive/service-token.txt` in the `X-Bubba-Token` header. The token is never logged or shown in the page.
- `scripts/freedive_helper.py` runs under FreeDive's own runtime Python and speaks one JSON request per line on stdin. It uses FreeDive's `mss` capture, `Executor` and `live_backend`. No app window, no MCP, no Rust client.
- `scripts/freedive_bridge.py` is embedded in the website service. It owns the saved toggle and consent in `website\data\freedive\state.json` (`on`, `consent`, `whole_screen_consent`, `model`, `turned_on_at`), the private deny list, approval modes and the pending list. A fresh install starts off and consent needs a saved true from the user. Since pass 142c the saved on and consent stay across starts, stops, crashes and helper restarts; only the user's off action clears them. `orchestrator_hook` is reserved for a later pass; this pass does not call FreeDive's planner.
- Five acting/seeing tools are offered to the model while the toggle is on: `freedive_screenshot`, `freedive_click(x, y)`, `freedive_type(text)`, `freedive_key(name)` and `freedive_open(app or url)`, plus `freedive_stop`. The 02 Chat tab and 02 Coding tab both attach them when FreeDive is on. A pending action appears in the reply and, when a project is linked, in the project Change log as a `freedive` row with Keep and Undo.
- The model picker in each composer row picks which model runs the chat and the FreeDive tools: Auto, a local model or an endpoint. Tokens for model calls are counted in the same usage totals. The reply meta line lists `computer use: freedive_...` when a tool ran.

## Stop contract

1. The bridge asks the service to stop.
2. The service sends `{"op":"stop"}` to the helper.
3. The helper calls `executor.release_all()`, checks that no keys or mouse buttons remain held, and replies with the released list and `confirmed: true`.
4. Only after that reply does the service terminate the helper process.
5. The bridge sets the toggle off, clears consent because the user chose to turn FreeDive off, and returns `stopped`, `confirmed`, `released` and a plain message. If the release did not confirm, the stop reports the error instead of claiming success.

The raw app hard-killed its client without releasing input first. This wrapper owns the release-first stop. Esc twice on the page calls the same stop. Pass 142c: the model's `freedive_stop` tool releases held input but does not change `on` or clear consent. A clean service shutdown and a crash keep `state.json` unchanged; the next start restores `on` and `consent` only when both are saved true.

## Deny list

The list is your own file, `config/computer-scope.json` (empty by default, editable in Settings or by hand; `denyListFile` in `config/freedive.json` points to it). It holds `drives`, `folders`, `paths` and `windows` (window titles); the shipped list is empty and the owner's own folders are never named in a public file. Nothing is hardcoded: an empty list blocks nothing. An owner PC can also keep a private list that is read when it exists. The bridge, the service and the helper each read the list at run time. A request whose text names a listed drive, folder or path is refused with `blocked by the deny list: the request names a protected place.`; a blocked current window title is refused with `blocked by the deny list: the current window is on your do-not-touch list.` and no helper action runs. This is a text filter, not a lock. The page gets the listed names only from `GET /api/computer/scope` at run time.

## Pass 110b built-in do-not-touch defaults

A shipped default list now protects the PC even when the owner list is empty. Details: [[Do-Not-Touch List]].

- **Two files:** `config/computer-scope-defaults.json` ships with the app and cannot be changed by the AI file tools; `config/computer-scope.json` stays the owner file, shipped empty, and gained `pathPatterns`, `processes` and `windowsBoth` beside `drives`, `folders`, `paths` and `windows`. The guard loads both as a union; the stricter result wins; there are no allow entries.
- **Guard:** `scripts/do_not_touch.py` (`DoNotTouchGuard`) holds 33 path rule IDs, 14 shell command rule IDs and 11 window/hotkey/clipboard rule IDs built from real Windows locations, not from fixed drive letters. Every fixed volume gets its own root and system folder rules. Path matching covers case, 8.3 names, trailing dots and spaces, namespace prefixes, junctions, volumes, alternate data streams, reserved device names, whole-name boundaries, redirected known folders and any user profile. A malformed owner entry is ignored with a clear error and defaults still apply; a missing defaults file fails closed with `DEF-APP`.
- **Refusal:** the bridge checks the current window (title, process, PID, exe path, elevated) and targets before every dispatch and before Keep, and fails closed if the check raises. Coding checks project roots, file paths and create/rename targets. Nothing is sent to Windows or the helper; the message names the rule and resolved path or window; there is no Continue anyway control. One append-only JSON line is written per refusal to `data/freedive/safety/do-not-touch-log.jsonl` (or `data/safety/do-not-touch-log.jsonl` for Coding) with `time`, `feature`, `action`, `requested_target`, `normalised_target`, `resolved_target`, `rule_id`, `rule_source`, `decision`, `reason_shown`, `window_or_process`, `user_account` and `command_text` (secrets redacted).
- **Settings:** card `#settings-scope` shows every default rule read-only and lets the owner add or remove owner entries only.
- **Tests:** `scripts/do_not_touch_test.py` 21/21 at pass 110b (now 327/327) and all earlier light suites green; see `GamePlan/110b-do-not-touch-defaults.md`.

## Pass 110c Linux and macOS lists

- **Rules file:** `config/computer-scope-defaults-linux-macos.json` ships beside `config/computer-scope-defaults.json` and holds 128 entries: 12 shared (`SHR-*`), 65 Linux (`L-*`) and 51 macOS (`M-*`). The guard `scripts/do_not_touch.py` picks the list by the running OS through `defaults_path_for(root, os_name)`: Windows uses the pass 110b file unchanged, Linux uses the shared plus `L-*` rules, macOS uses the shared plus `M-*` rules. The new POSIX engine is `scripts/do_not_touch_posix.py`.
- **Matching:** strictest and most specific first (`BLOCK-ALL` over `BLOCK-CHANGE` over `WARN`); whole compound or recursive command blocked when any part touches a protected target; paths normalised with `~` only to the real current user's home and checked as both raw path and link target; merged `/usr` aliases on Linux and `/private` aliases plus `/System/Volumes/Data` on macOS checked both ways; macOS paths case-insensitive and Linux paths case-sensitive; commands parsed and wrappers unwrapped; wildcards and empty variables checked; secret-bearing files blocked for reads and copies. Approved system binaries still run but cannot bypass a blocked command or give direct file-tool access to a protected tree.
- **Refusal:** names rule ID, exact target or command, risk, mode and what would break; no bypass is offered. `WARN` rules set `warn` and `needs_confirmation` and ask for a fresh yes to that exact action. Log rows use the same fields and redaction as pass 110b.
- **Owner file:** `config/computer-scope.json` stays empty in the repo; on Linux and macOS `paths` take POSIX or `~/` paths and only add protection.
- **Settings:** the Do-not-touch card shows the rules for the running OS read-only, with mode and risk, plus an active-list line (`#scope-active`).
- **Tests:** `scripts/do_not_touch_test.py` 32/32 at pass 110c (now 327/327; the Linux and macOS cases run as data with the OS name passed in, on Windows too; nothing skipped). Report: `GamePlan/110c-do-not-touch-linux-macos.md`. Missing or unreadable Linux or macOS defaults fail closed with `DEF-APP`.

## Pass 110 extras

- **Emergency stop:** Esc twice within one second or the big Emergency stop button calls `POST /api/computer/emergency-stop` (the Stop now button also sends the user reason). It releases held keys and buttons, stops the helper and the orchestrator, sets the toggle off and marks the stop as coming from the user. The model receives `The user stopped computer use with the emergency stop; the stop came from the user. Do not continue acting.` The panel and banner state this in plain words.
- **Do-not-touch list enforced before every action:** `config/computer-scope.json` now also accepts `windows` (window titles) beside `drives`, `folders` and `paths`, shipped empty. The service `/window` route asks the helper for the focused window title (no picture, no input); the bridge checks the window and the action text before every action, including screenshot reads. A blocked window returns `blocked by the deny list: the current window is on your do-not-touch list.` and no action runs.
- **Read-only mode and step limit:** `readOnlyMode` refuses click, type, key and open while screenshot reads still work. `maxActionsInARow` stops an action and returns `need_continue: true` with a plain ask to carry on; `POST /api/computer/continue` lets the user allow more actions.
- **Action log and screenshots:** every action is logged per chat with time, action, detail, window, allowed and approval; `POST /api/computer/log/save` writes a text file under `data/freedive/action-logs/`. Screenshots are indexed per chat under `data/freedive/shots/`; `maxShotsPerChat` keeps only the newest, `minShotIntervalS` refuses a rapid second shot, chat delete removes that chat's shots and service stop clears every shot and the index. They never enter the vault, git or the release.
- **Usage:** every computer action writes a usage row under source Tools with kind `computer_use`; `TokenCounter.summary` adds `computer_actions` and the Usage card shows Computer actions.
- **Test:** `scripts/computer_use_extras_test.py` (18/18 checks, fake helper only, no real screen or input) proves the emergency stop user report, blocked window and path refusal, read-only refusal with screenshot allowed, action log and approval rows with save to text, screenshot limit, interval, chat delete and shutdown cleanup, step limit with Carry on, usage kind count, and the panel, settings, usage and CSP endpoints. All existing light suites stay green.

## What is not local-only

BubbaAI's own models and services stay on `127.0.0.1`. While FreeDive is on, screen pictures and requests go to the AI service chosen in FreeDive; a safety-check vendor or cloud voice may also receive data. The site says so in the consent box, the `LOCAL ONLY*` badge title and the footer.

## What is proven with the fake helper and what needs real hands

`scripts/freedive_test.py` (20/20 checks at pass 142c) proves with `scripts/freedive_fake_helper.py`, no screen and no real input: toggle off blocks every call and starts nothing; consent is required; offline returns a clear `FreeDive is off` error; a screenshot returns an id, URL and JPEG bytes; click and type reach the helper with exact coordinates and text; ask/ask_once/auto approval; deny list in bridge, service and helper; stop releases held keys and confirms; the real helper without the runtime fails plainly; nothing writes under the real user profile or outside the configured data folder; licence hash and config safety; guarded port and one session; site wording; and checks 12a to 12f: a fresh install with no file starts off; clean shutdown and restart keep on, consent and whole-screen consent; a crash (new bridge with no shutdown) and the model stop tool keep on and consent; user off at the toggle clears consent and the next start stays off; saved on without consent or a corrupt file never turns FreeDive on; the online model stop tool releases held input (`confirmed: true`) and keeps `on` and `consent`. `FreediveOrchestrator.stop()` also uses the release-only bridge path, so it cannot clear consent.

Pass 106a adds `scripts/no_hardcoded_pc_test.py`: on a fresh install with no private list the deny list is empty, nothing is blocked and nothing is redirected; with an owner private list its drive and folder rules still block; and the public tree carries no drive-block rule or private folder name.

Not proven here: the real FreeDive runtime and its pinned wheels are not installed in this repo or on the build PC, and no real mouse, click, screen capture or FreeDive window was used. That needs the owner's hands on the real PC. Checklist: `GamePlan/104-manual-checklist.md`.

## Links

[[FreeDive Computer Use]] · [[Trainer Website]] · [[Coding Workspace]] · [[Words List]] · [[Index]] · [[Start Here]]

## Pass 142o: safety polish

- `delete_chat_shots` now skips any shot id that is not `[A-Za-z0-9_-]+`, so a traversal id in the shot index deletes nothing outside `shots_dir`; the prune loop in `register_shot` uses the same guard.
- A website config that omits `data_dir` uses a temp folder under `tmp/`, never the real `website/data/freedive`. A non-shipped config with no `computer-scope.json` copy uses an empty temp scope file and never reads the real `config/computer-scope.json`; a non-shipped bridge config with no data paths stays in its own `data_dir`.
- Proof: `scripts/pass142o_safety_polish_test.py` 9/9 (temp configs, temp data folders, no live call); `freedive_test.py` 20/20 and `computer_use_extras_test.py` 18/18 stayed green; real files and the live 8090 service were unchanged. Report: `GamePlan/142o-safety-polish.md`.

## Vault batch 3 links

- [[FreeDive Architecture and Setup]]
- [[FreeDive Orchestrator and Modes]]
- [[Computer Use Safety, Consent and Emergency Stop]]
- [[Computer Use API, UI and Testing]]
- [[Index]]
