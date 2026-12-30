# Computer Use Safety, Consent and Emergency Stop

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `85 Computer Use\`.

This note explains the safety rules around computer use: the consent box, the saved state, the emergency stop, read-only mode and the limits. A **consent** here means the user's explicit agreement in the page before FreeDive may act. The **emergency stop** stops every running computer action at once and tells the model that the user stopped it. Source: `scripts/freedive_bridge.py`, `scripts/freedive_service.py`, `scripts/do_not_touch.py`, `scripts/website_service.py`. Terms: [[Words - Website, Chat and Coding]], [[Words - Training, Benchmarks, Safety and Release]].

Feature view: [[FreeDive Computer Use]]. Parts and config: [[FreeDive Architecture and Setup]].

## Off by default, consent first

- A fresh install starts **off**. The toggle reads `FreeDive: OFF` and `aria-pressed="false"`.
- Turning it on opens the consent box every time. The button stays disabled until the agree box is ticked. A second, separate checkbox for **whole-screen use** is needed before click, type, key or open can run.
- `POST /api/freedive/toggle` with `{"on": true}` requires `"consent": true` in the body. Missing consent returns HTTP 400 and changes nothing.
- After consent, the website saves `on`, `consent`, `whole_screen_consent`, `model` and `turned_on_at` in `website/data/freedive/state.json`. These survive a clean restart, a crash and an offline helper. Only the user's own off action clears consent.
- The model tool `freedive_stop` releases held keys and mouse buttons, but it does not turn FreeDive off and does not clear consent.

## Turn on, act, then stop

```mermaid
sequenceDiagram
    participant U as User
    participant P as Page on 8089
    participant B as Bridge
    participant S as FreeDive service
    participant H as Helper
    U->>P: Click toggle while OFF
    P->>U: Show consent box
    U->>P: Tick agree and confirm
    P->>B: POST /api/freedive/toggle {on, consent}
    B->>B: Save state.json
    U->>P: Ask a task
    P->>B: Tool call
    B->>S: POST /tools/freedive_click with token
    S->>H: JSON request
    H-->>S: result
    U->>P: Press Esc twice or Stop now
    P->>B: POST /api/computer/emergency-stop
    B->>S: Stop and release input
    S->>H: stop, release_all
    H-->>S: confirmed true
    S->>H: end process
    B->>B: Toggle off, mark stop by user
```

`Stop now` or the off toggle calls the normal stop. The bridge asks the service to stop, the service sends `{"op":"stop"}` to the helper, the helper releases all held keys and buttons and confirms, then the service ends the helper process. Only after that reply does the bridge clear the toggle and report `stopped` and `confirmed`. If the release does not confirm, the stop reports an error instead of claiming success.

## Emergency stop

- Press **Esc twice within one second**, or click **Emergency stop** in the Computer Use panel, or **Stop now** in the FreeDive banner. These call `POST /api/computer/emergency-stop`.
- The bridge releases held input, stops the helper and the orchestrator, sets the toggle off, records `by: "user"`, and returns a plain message.
- The model gets this text: "The user stopped computer use with the emergency stop; the stop came from the user. Do not continue acting."
- If an administrator window has focus, Esc twice may not reach FreeDive. Click Emergency stop or click a normal window first.

## Read-only, step limit and the deny list

- **Read-only mode.** The checkbox in the Computer Use panel calls `POST /api/computer/readonly`. The bridge refuses `freedive_click`, `freedive_type`, `freedive_key` and `freedive_open` with the message "read-only mode is on: BubbaAI may look and read the screen but cannot click or type." Screenshots still work.
- **Step limit.** After `maxActionsInARow` actions (shipped value 10), a tool call returns `need_continue: true` and asks the user to carry on. `POST /api/computer/continue` allows more.
- **Do-not-touch list.** The built-in defaults in `config/computer-scope-defaults.json` and `config/computer-scope-defaults-linux-macos.json` plus your own `config/computer-scope.json` are checked before every dispatch and before Keep. The guard fails closed if a defaults file is missing. A refusal names the rule ID and the resolved path or window, and offers no "Continue anyway". See [[Do-Not-Touch List]] and [[POSIX Do-Not-Touch Rules]].
- **Refusal log.** Each refusal appends one JSON line to `data/freedive/safety/do-not-touch-log.jsonl` (or `data/safety/do-not-touch-log.jsonl` for Coding) with secrets redacted.

## Screenshots, action log and what leaves the PC

- Screenshots are indexed per chat under `data/freedive/shots/`. `maxShotsPerChat` keeps only the newest, `minShotIntervalS` refuses a rapid second shot, deleting a chat removes that chat's shots, and service stop clears every shot. They never enter the vault, git or the release.
- Every action is logged per chat with time, action, detail, window, allowed and approval. **Save log** writes a text file under `data/freedive/action-logs/`.
- BubbaAI's own models stay on `127.0.0.1`. While FreeDive is on, screen images and requests go to the AI service chosen in FreeDive. An optional safety-check service or cloud voice may also get data. The consent box, the `LOCAL ONLY*` badge title and the footer say so.
- **Clean stop:** use Stop now or Esc twice, then Stop-Bubba. See [[Launchers and Start Stop Flow]].

Proof with the fake helper: `scripts/freedive_test.py`, `scripts/computer_use_extras_test.py` and `scripts/pass142o_safety_polish_test.py`; results in `logs/pass104-freedive-test.json`, `logs/pass110-computer-use-extras-test.json` and `logs/pass142o-safety-polish-test.json`. See [[Computer Use API, UI and Testing]] and [[Computer Use Scope and Stop]].

## Links

- Hub: [[Computer Use Scope and Stop]]
- Siblings: [[FreeDive Architecture and Setup]], [[FreeDive Orchestrator and Modes]], [[POSIX Do-Not-Touch Rules]], [[Computer Use API, UI and Testing]]
- Related: [[FreeDive Computer Use]], [[Do-Not-Touch List]], [[Settings]], [[Launchers and Start Stop Flow]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
