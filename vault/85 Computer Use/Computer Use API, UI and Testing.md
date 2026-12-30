# Computer Use API, UI and Testing

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `85 Computer Use\`.

This note lists the website routes and page controls for computer use, then shows how the feature is tested without a real screen or a real mouse. **Computer use** means the optional FreeDive tools that look at the screen and act on this PC. The **Computer Use panel** is the small panel in Chat and Coding that shows state, the action log and the stop controls. Terms: [[Words - Website, Chat and Coding]].

Feature view: [[FreeDive Computer Use]]. Parts: [[FreeDive Architecture and Setup]]. Safety: [[Computer Use Safety, Consent and Emergency Stop]].

## Page controls

| Control | Element id | What it does |
| --- | --- | --- |
| FreeDive toggle | `chat-freedive-toggle` in Chat, `cw-freedive-toggle` in Coding | Turns FreeDive on after consent, or off at once. Shows `FreeDive: OFF` or `FreeDive: ON` with `aria-pressed`. |
| Remember line | `chat-freedive-remember`, `cw-freedive-remember` | Says "Stays on across restarts until you turn it off." |
| Reminder banner | `freedive-banner`, `cw-freedive-banner` | Shown while FreeDive is on. Has **Stop now** and a close button. |
| Orchestrate why line | `chat-orchestrate-why`, `cw-orchestrate-why` | Explains what Orchestrate can do in the current mode; offers **Turn on FreeDive…** when off. |
| Computer Use button | `chat-computer-btn`, `cw-computer-btn` | Opens or closes the Computer Use panel. |
| Panel | `chat-computer-panel` and `cw-side-panel-computer` (Coding side tab "Computer") | Status, **Emergency stop**, current window, read-only checkbox, action count, **Carry on**, action log and **Save log**. |

The page checks the FreeDive state on load. Esc twice within one second calls the emergency stop.

## API routes

All routes are on the website server `127.0.0.1:8089` and use the normal website guard. The full route list is in [[API and Route Reference]].

| Method and path | Purpose |
| --- | --- |
| `GET /api/freedive/state` | Toggle, consent, whole-screen consent, model, installed flag, service port, read-only flag, limits, tool names and `stopped_by_user`. |
| `POST /api/freedive/toggle` | Body `{"on": true, "consent": true, "whole_screen_consent": false}` turns on. `{"on": false}` stops and clears consent. |
| `POST /api/freedive/stop` | Runs the release-first stop. |
| `GET /api/freedive/shot?id=<id>` | Returns one saved screenshot as `image/jpeg`. Bad id gives 400; missing shot gives 404. |
| `POST /api/freedive/keep` | Runs the pending action the user approved. |
| `POST /api/freedive/undo` | Drops the pending action. |
| `GET /api/freedive/orchestrator` | Returns the orchestrator mode state. |
| `POST /api/freedive/orchestrate` | Body with `goal` splits and runs the goal. See [[FreeDive Orchestrator and Modes]]. |
| `GET /api/computer/scope` | The user-visible owner deny list. |
| `GET /api/computer/state?chat_id=&tab=` | Panel state: window, step count, need-continue flag, action log and screenshot count. |
| `POST /api/computer/readonly` | Turns read-only mode on or off. |
| `POST /api/computer/continue` | Allows more actions after the step limit. |
| `POST /api/computer/log/save` | Writes the chat action log as a text file. |
| `POST /api/computer/emergency-stop` | Stops every action, releases input and records a user stop. |

## Worked example: read-only session then stop

1. `GET /api/computer/state` returns `on: false`, `consent: false`, `read_only: false`.
2. Turn on with consent: `POST /api/freedive/toggle` body `{"on": true, "consent": true, "whole_screen_consent": true}`. Reply has `on: true`, `consent: true`.
3. Turn on read-only: `POST /api/computer/readonly` body `{"on": true}`. Reply has `read_only: true`.
4. A model call to `freedive_click` is refused with "read-only mode is on: BubbaAI may look and read the screen but cannot click or type." A `freedive_screenshot` call still returns a shot id and the URL `/api/freedive/shot?id=...`.
5. `POST /api/computer/emergency-stop` releases any held input, stops the helper, sets the toggle off and reports a user stop. The model gets the stop message and must not continue.

## Tests with a fake helper

The tests use `scripts/freedive_fake_helper.py` and a temp data folder on a free loopback port outside 8080 to 8089. No real screen, mouse or keyboard is used.

| Script | What it proves | Result file |
| --- | --- | --- |
| `scripts/freedive_test.py` | Toggle off blocks every call; consent is required; offline error is plain; screenshot returns id and bytes; click and type reach the helper with exact coordinates and text; approval modes `ask`, `ask_once` and `auto`; deny list in bridge, service and helper; stop releases held input; saved on and consent survive restart, crash and the model stop tool; only the user off clears consent | `logs/pass104-freedive-test.json` |
| `scripts/freedive_runtime_test.py` | Vendored Python and wheels exist; offline install works; `/health` reports `runtime_ready`; helper self-check imports modules and lists a browser; data paths stay inside `data/freedive` | `logs/pass104b-freedive-runtime-test.json` |
| `scripts/computer_use_extras_test.py` | Emergency stop user report; blocked window and path refusal; read-only refusal with screenshot allowed; action log save; screenshot cap, interval, chat delete and shutdown cleanup; step limit with Carry on; usage kind `computer_use`; panel, Settings and CSP routes | `logs/pass110-computer-use-extras-test.json` |
| `scripts/pass142o_safety_polish_test.py` | Shot ids cannot escape the shots folder; test configs use temp data and never touch live files | `logs/pass142o-safety-polish-test.json` |

The CSP check in `computer_use_extras_test.py` expects the site content security policy unchanged. Panel tests check that the page markers and settings rows exist for the new keys.

```mermaid
flowchart LR
    A[Page panel] -->|/api/computer and /api/freedive| B[website_service]
    B --> C[freedive_bridge state and approval]
    C -->|token and JSON| D[freedive_service]
    D -->|JSON lines| E[fake helper in tests, real helper in use]
```

What is not proven by these tests: real screen capture, a real click or type, and a real FreeDive window. Those need the owner's hands on the real PC; see `GamePlan/104-manual-checklist.md`.

## Links

- Hub: [[Computer Use Scope and Stop]]
- Siblings: [[FreeDive Architecture and Setup]], [[FreeDive Orchestrator and Modes]], [[Computer Use Safety, Consent and Emergency Stop]], [[POSIX Do-Not-Touch Rules]]
- Related: [[FreeDive Computer Use]], [[Built-in Browser]], [[Trainer Website]], [[API and Route Reference]], [[Script Catalog - Tests, QA and Proofs]], [[Words - Website, Chat and Coding]], [[Index]]
