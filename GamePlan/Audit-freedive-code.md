# Code audit of FreeDive for the Bubba site (CODE part)

Date: 2026-12-27. Read-only audit. Source read: `the FreeDive source folder` (source archive, no `.git` folder, package version 0.6.2 in `pyproject.toml`, code version 0.2.0 in `src/freedive/__init__.py`). Target host read: `the project root` at HEAD 7d8578c (Pass 102 landed, tree clean).

I changed nothing in `the FreeDive source folder`. In `the project root` I wrote only this report. No installs, no GUI automation, no model load, no GPU work, no tests run, no FreeDive process started, no temp files. I did not look at the user profile or check whether FreeDive is installed on this PC; all statements come from the source. I did not read or touch any of the blocked folders.

Line numbers are from the files as they are in `the FreeDive source folder` and `the project root` today.

---

## 1. What it is and does, and the exact stack

FreeDive is a computer-use agent for Windows 10/11 (and Linux beta, and a macOS Swift app in `app/`). You press Ctrl+Space, speak or type a request, and it looks at the screen, plans one command per line, checks each line against a safety gate, and acts on the apps. It can run through a signed-in vendor CLI or plan, on a cloud API key, on Ollama, or on a scripted Demo model.

It is built from three parts:

| Part | Where | Language | What it does |
|---|---|---|---|
| Brain | `src/freedive` | Python 3.11+ | Planner, line grammar, safety gate, screen capture, voice, MCP server, WebSocket server |
| Native client | `clients/windows` (`freedive-windows.exe`), `clients/core`, `clients/protocol`, `clients/linux` | Rust | Windows.Graphics.Capture screen frames, UI Automation, SendInput drive input, background input, low-level input hooks, app launch |
| Desktop app | `freedive/app/*.py`, `ui.html` | Python 3 + Tk + Pillow + Edge | Window (Edge `--app` window), top bar, companion, tray of settings, starts the brain on a random loopback port and runs the client per request |

Entry points:

- `python -m freedive.cli run | doctor | replay | bench | serve | mcp | speech-model | notes | update` (`src/freedive/cli.py:1240-1350`).
- `freedive-windows.exe --brain ws://127.0.0.1:PORT/v1/session [--text TEXT] [--mode dry-run|background|guide|drive] [--private APP] [--seconds N] [--drive-consent] [--ask-confirm] [--live PROVIDER] [--fake]` (`clients/core/src/runner.rs:70-128`). Default `--seconds 30`.
- `freedive_app.pyw` (`freedive/app/freedive_app.pyw:1030-1072`).

Modes: `dry-run` (default, plans only), `background` (only the one app bound with `--private APP`, through its own controls, pointer never moves), `guide` (points and explains, never acts), `drive` (real keyboard and mouse on the whole screen, needs `--drive-consent`). The app names them Simulacao, No app, Tela toda, Guia (`freedive/app/freedive_core.py:85`).

The line grammar (`src/freedive/commands.py:1-80`): `move X Y`, `click X Y`, `double X Y`, `drag`, `scroll`, `type "text"`, `press KEY[+KEY]`, `hold`/`release`, `wait`, `open "App"`, `copy X Y W H`, `press #N`/`type #N` (UI Automation element), `say`, `done`, `task`, `note`, `point`, drawings. Coordinates are screenshot pixels.

What it needs on Windows 10 Home 19045:

- The release installer `FreeDive-Setup.exe` (Inno Setup, `PrivilegesRequired=lowest`, `freedive/packaging/windows/FreeDive.iss:40`): no administrator. It installs to `%USERPROFILE%\FreeDive`: prebuilt Rust client in `bin\`, the app in `app\`, and runs `setup.ps1` which downloads a uv-managed Python 3.12 into the install folder and installs the brain wheel with the `local-stt,shield` extras from the internet (`freedive/packaging/windows/setup.ps1:1-112`). The installer is not signed, so SmartScreen warns.
- A source install (`freedive/install.ps1:1-162`) needs Rust (rustup, msvc toolchain), Visual Studio Build Tools with C++, uv (or Python 3.11+) and internet; it compiles the client with Cargo. Reading the archive at `the FreeDive source folder` does not give a runnable FreeDive by itself.
- The brain needs a large Python stack, pinned exactly in `pyproject.toml:24-110`: mcp 1.30.0, uvicorn, starlette, pydantic, websockets, httpx, cryptography, Pillow 13, mss, msgpack, python-socks, jsonschema, plus optional `local-stt` (onnx-asr, onnxruntime, numpy) and `shield` (winrt-* packages). This is not stdlib and is much bigger than the Bubba site server.
- The Rust client uses the `windows` crate 0.62.2 with WinRT Graphics.Capture, D3D11, WIC, UI Automation, SendInput and low-level hooks (`clients/windows/Cargo.toml`). Capture refuses to start before Windows 10 1903 (`clients/windows/src/win/capture.rs:257-262`); per-monitor DPI v2 needs Windows 10 1703 (`clients/windows/src/win/mod.rs:21-33`; Python side fallback in `src/freedive/_win32.py:22-47`). Windows 10 19045 meets all of these.
- The desktop app needs Microsoft Edge (`freedive/app/winapi.py:362-375`; if missing it shows a message box and exits, `freedive_app.pyw:1043-1049`), Tkinter for the bar and companion (`freedive/app/overlay.py:205,315`, `bar.py:103`, `companion.py:409`), and PowerShell for the Start-menu app list (`clients/windows/src/win/launch.rs:43-56`).
- A model provider for anything that acts: see F7. The Demo model is dry-run only.

What leaves the PC: screen frames and the request go to the chosen provider (README "What leaves your computer"). The privacy shield (Windows OCR via winrt) covers some private data only when enabled; in the app it is on by default (`freedive/app/freedive_core.py:536, 686`), in the brain's local CLI run it is off unless `FREEDIVE_SHIELD=1` (`src/freedive/brain/loop.py:142`, `src/freedive/cli.py:766-805` passes no `shield=`).

---

## 2. How a host can embed it

There is no library call a stdlib host can import, and no single public HTTP command API. There are four interfaces:

**(a) Brain CLI, task level, no client.** `python -m freedive.cli run --live --yes-live --text "..."` (`src/freedive/cli.py:1248-1266`, `1033-1072`). The brain itself captures the screen with `mss`, plans with its configured provider, checks the gate, and injects input with `WindowsBackend` SendInput (`src/freedive/act/backend.py:10-21`, `executor.py:32-146`, `act/windows.py`), because `_run_async` builds `Executor(make_input_backend(live), live=True)` (`cli.py:766`). Low-level hooks give Esc twice and user-input takeover; it refuses `--live` if the hooks fail (`cli.py:836-857`). It prints commands and a timing table to stdout. It is whole-screen only, has no screenshot output, no `--mode` and no `--private`, `open` and `copy` lines fail ("open needs the FreeDive app client", `src/freedive/act/executor.py:50-58`), and risky lines ask on stdin through `terminal_confirm` (`src/freedive/safety/gate.py:832-838`).

**(b) Brain server.** `python -m freedive.cli serve --host 127.0.0.1 --port 8765` (`cli.py:1319-1326`, `1546-1595`). It starts two listeners (`src/freedive/server/__init__.py:180-189`):

- A WebSocket for native clients at `ws://127.0.0.1:PORT/v1/session`, JSON envelope `{type,id,session,ts,data}` plus binary media frames (`protocol/README.md`, `protocol/freedive-protocol.v1.json`). Browser origins are refused: `origins=[None]` (`server/__init__.py:183`). The Rust client also refuses any non-loopback URL (`clients/core/src/transport.rs:33-60`). There is no auth on this socket.
- An owner-only control channel. On Windows it is a loopback TCP port with a random per-run token written to `~/.freedive/control-<port>.json` (`server/__init__.py:10-41`, `128-145`). One request per connection, newline-delimited JSON. The ops a host can call are `observe`, `tasks`, `task_status`, `set_mode`, `stop`, `run_task`, `act`, `decide` (`server/session.py:1381-1460`). `observe` returns base64 JPEG, frame seq, label, mode and tasks. But the control channel only works when exactly one client session is connected; with none it answers `{"offline": true}` and with two it errors ("connect only one app for MCP control", `server/__init__.py:103-107`).

**(c) MCP.** `freedive mcp` on stdio, or `freedive mcp --http 127.0.0.1:8766` (streamable HTTP, Bearer token from `FREEDIVE_MCP_TOKEN`, 32+ printable ASCII chars, `src/freedive/mcp/__init__.py:24-45`, `200-209`; bind host must be exactly `127.0.0.1`). Tools: `freedive_observe` (JPEG + state), `freedive_run_task`, `freedive_task_status`, `freedive_tasks`, `freedive_act(lines)`, `freedive_point(instruction)` (needs the Dexter pointer lane), `freedive_decide(questions)`, `freedive_stop`, `freedive_set_mode` (`mcp/__init__.py:113-198`). The bridge tries the control file for `FREEDIVE_PORT` (default 8765); if that is missing or `offline`, it falls back to an in-process `Session(load_config())` (`mcp/__init__.py:79-110`). That local session allows only `dry-run` (`server/session.py:259-267`, `400-403`) and uses a dry-run executor (`server/dispatch.py:211-228`), so it plans and "acts" nothing. The README does not mention MCP at all.

**(d) The desktop app.** `freedive_app.pyw` is its own process: brain on a random free port (`freedive/app/app_brain.py:53-59, 75`), one Edge app window with its own profile, a Tk bar and companion, a global hotkey, keys in Windows Credential Manager. Each request starts `freedive-windows.exe --brain ws://127.0.0.1:<port>/v1/session --text ... --mode ... --seconds 180` (`freedive_core.py:882-912`, `freedive_app.pyw:335-340`); the client session exists only while that request runs (default 180 s, `freedive_core.py:20`). Its window HTTP server (`freedive/app/app_window.py`) is token-protected per run (`X-FD` header, Host and Origin check, `app_window.py:69-75`), serves its own `ui.html` with CSP `script-src 'unsafe-inline'; frame-ancestors 'none'` (`app_window.py:46-47`), and has no CORS headers. It is not an API for other apps.

Can it run hidden inside another process? Not in practice. The brain needs FreeDive's own Python environment and packages; the native client is a separate exe; the app is a separate process with a window. A host must start FreeDive's interpreter (`<home>\runtime\Scripts\python.exe -B -m freedive.cli ...`) as a child process. The window is optional: only the app opens one. The only shipped live granular backend is the Rust client in a session; the brain alone, without a client, only acts in the `run --live` CLI path (task level).

---

## 3. Integration risks for the Bubba site

Our site is a stdlib Python server on 127.0.0.1:8089 with CSP `script-src 'self'`, no inline script, loopback only, tool services as separate loopback HTTP services (`memory` 8084, `jspace` 8087, `graph` 8088, `scripts/service_guard.py:51-66`), and a coding chat that sends the cloud API vendor function schemas from `GET /tools` and dispatches `POST /tools/<name>` (`scripts/website_service.py:2160-2171`, `3181-3200`).

What this means:

- **The app UI cannot go inside our page.** Its CSP forbids framing (`frame-ancestors 'none'`), its page uses inline script, it is another origin, and every call needs its per-run token. "Fully working inside our site" means our page draws its own control and our server drives FreeDive in the background, or the user runs FreeDive's own window beside the browser. There is no iframe or script-tag path.
- **Our server cannot import FreeDive.** Our Python is stdlib; the brain needs pydantic, websockets, Pillow, mss, httpx, uvicorn and more. Run FreeDive's installed interpreter as a child process.
- **Ports.** Brain default 8765, MCP HTTP default 8766, the app's brain picks a random port, the app window reuses its last port from `<home>\data\window-port.txt` or any free port (`app_window.py:215-250`), control files live in `~/.freedive/control-<port>.json`. An installed FreeDive app or a second brain can hold 8765/8766. Our wrapper must pick a free loopback port and its own token or use the control file of the port it started.
- **CORS / browser.** Nothing in FreeDive sets CORS headers; the brain WebSocket refuses any browser origin. Our page must call only our own 8089 routes, and our server talks to FreeDive over loopback. That fits our CSP.
- **Auth.** Brain WebSocket: none (loopback only, no browser origin). Control channel: per-run token in a file under the user profile. MCP HTTP: Bearer token, 32+ chars, 127.0.0.1 only. App window: per-run token plus Host/Origin check. Our wrapper must keep every listener on 127.0.0.1, never log the token, and never expose the control token to the page.
- **How the site sends commands and gets results and screenshots.** In the one-pass plan below our page posts to `/api/coding/freedive/*` on 8089 and our server talks to a small helper/service. The chat model calls service tools (`freedive_*`) that our server offers only while the toggle is on. Tool results are JSON text. Note: our coding chat passes tool results to the model as text only (`website_service.py:3209-3211`); an image tool result is not attached as an image today, so `freedive_screenshot` should save a JPEG under `website/data/coding/freedive/` (never served raw; add a guarded `GET /api/coding/freedive/shot?id=...` route) and return path, width, height and byte size as text, and the page can show the picture. The model sees no pixels unless we later add image input to the chat.
- **The toggle.** Off: no `freedive_*` tool schemas offered, helper and any brain process stopped, pending Freedive actions dropped. On: our server starts the helper (lazily on first call), offers the tools, and the page shows an on banner and a Stop button. State is a small record under `website/data/coding/` plus a route; it must default to off after a site restart and never be saved "on" by accident.
- **Model picker.** FreeDive's own planner uses its own configured provider, not our chat model picker. In the helper plan the picked chat model issues each `freedive_click`, `freedive_type` and so on; in the `freedive_task` plan FreeDive plans with its own provider. If the owner wants one model for both, point FreeDive's config at our llama-swap through the compatible-API provider (`src/freedive/config.py:44-50`; the old provider module path `providers/` line 23-29 sends `image_url` parts, so a vision model on llama-swap can work) and set the key in env.
- **Tool schema for the chat model** (proposed, maps to FreeDive's line grammar, see `commands.py`):
  - `freedive_screenshot {}` -> capture, save JPEG, return path/size.
  - `freedive_click {x: int, y: int, button: "left"|"right"|"middle", count: 1|2}` -> `click X Y`, `double X Y`.
  - `freedive_type {text: string}` -> `type "..."`.
  - `freedive_key {keys: string}` -> `press KEY[+KEY]` (for example `ctrl+s`, `enter`, `escape`).
  - `freedive_open {name: string}` -> `open "App or folder"` (needs the Rust client; not available brain-only, see F11; leave it out of pass 1 or add it with the client).
  - `freedive_task {text: string, dry_run: bool}` -> run the FreeDive planner on one request (brain `run --live`, whole screen) with FreeDive's own model; optional in pass 1.
  - `freedive_stop {}` -> stop now (release held keys).
  Every acting call must pass through our approval modes first (see section 4).
- **Read-only turns.** Since Pass 102, read-only model turns (planning, mission checks) get only the five read file tools (`website_service.py:3012-3020`). Freedive tools must never be offered or dispatched when `read_only` is true; they are not file tools, so they must be excluded explicitly in `select_tools`/`service_keys` when `read_only`.

---

## 4. Safety

What it can touch as written:

- Dry run: nothing, screens may still be captured and sent to the model.
- Guide: drawings and speech only; the client refuses every acting line itself (`clients/core/src/safety.rs:162-182`).
- Background: only the bound app, only through UI Automation patterns and messages to that app's windows; the pointer never moves (`clients/windows/README.md`, `clients/windows/src/uia.rs`, `background.rs`). Still can send, delete or change data inside that app.
- Drive: real `SendInput` on the whole virtual screen, any window the user's session can reach; can open Start-menu apps and folders, open links, copy pictures to the clipboard, type and press keys. Refuses while the user holds Shift, Ctrl, Alt or Win, keeps every point on the target in Private mode, tags its own events, releases held keys on stop, takeover, failed input or exit (`clients/windows/src/keys.rs`, `hooks.rs`).
- Brain-only `run --live`: whole screen, clicks/keys/typing/drag/scroll only; no `open`, no `copy`, no UI Automation element lines (`executor.py:50-58`, `dispatch.py`); no app binding.
- What the gate refuses as written: hard deny rules for dangerous shell text and Windows shell commands (`del`, `rd`, `diskpart`, `shutdown`, `taskkill`, `bcdedit`, `format`, `remove-item` and similar, `src/freedive/safety/gate.py:120-147`, Rust twin `clients/brain/gate/src/rules.rs`), always-confirm combos (`src/freedive/safety/gate.py:1-46`), a risk decider for sends, deletes, payments and credentials, and a floor on target names like Delete/Send/Pay. `--no-confirm` turns confirmations off (deny rules stay). A headless Rust client denies every confirmation by default (`ConfirmPolicy::Deny`, `clients/core/src/safety.rs:131-158`).

Limit to one window or region:

- One app: yes, with the Rust client and the app: `--private APP` binds a pid plus start time and fails closed; capture is that app's windows only; background acts only there; drive refuses off-target points (`clients/windows/src/winlist.rs`, `clients/windows/README.md`). `--private` also limits capture to one monitor (the one showing the app) and keeps it for the session.
- One screen region: no. There is no region mask for acting. `cfg.display` picks a monitor (`src/freedive/capture/displays.py:69-81`); `--exclude-app` is macOS only and refused on Windows (`src/freedive/capture/backends.py:125-128`); `pointer_guard_box`/privacy guard is for benches and the pointer lane, not a general limit.

Stop it fast:

- Esc twice within 1 s, in every mode (hooks in the brain CLI process, or in the Rust client; `src/freedive/act/interrupt.py`, `interrupt_win.py`, `safety/killswitch.py`). It may not reach a non-elevated FreeDive while an elevated window has focus (Rust README).
- App Stop button terminates the client (`freedive_app.pyw:843-847`); `stop.ps1` kills python, pythonw and freedive-windows processes started from the install folder (`freedive/packaging/windows/stop.ps1`).
- Host side: `stop` op on the control channel or MCP `freedive_stop`; for a brain-only child process, terminate the process tree and close stdin. Held keys are released by the Executor's `release_all` (`executor.py:135-146`) and by the client on exit.

Risks of leaving it on while the model runs tools:

- The model can click, type and press keys anywhere, repeatedly, without a person reading every step. FreeDive's confirmation is either a stdin prompt or a client policy, not our approval UI. A prompt injection on the screen (a page or email saying "ignore previous instructions") is in the frames the planner sees.
- Whole-screen frames leave the PC to the provider unless shield is on (and shield covers only its patterns). In brain-only `run --live`, shield is off unless `FREEDIVE_SHIELD=1`.
- No deny-folder list exists. The gate judges command text and risk, not file paths. Our rule that keeps the file tools off the system drive does not protect against typing into a terminal or an editor.

Guards our side must add:

1. Off by default; on only from the 02 Chat toggle; never saved on across a restart; one toggle per project or one global toggle (pick one and say so on the page).
2. Approval: route every Freedive tool call through our existing `ask` / `ask_once` / `auto` modes. The natural fit is a new pending change kind `freedive` in the Change log with no file snapshots: in `ask` the model's `freedive_click` becomes a pending action, Keep sends it and Undo drops it; `ask_once` keeps one approval per action kind per chat; `auto` only after the owner turns on a separate "allow whole-screen input" consent, and never as the default. `freedive_screenshot` and `freedive_stop` are read/safe and do not need Keep.
3. Deny list on our side: blocked app names and window titles for `open`, blocked key combos (for example anything with Win+L, Ctrl+Alt+Del, Alt+F4 on our own browser), block `freedive_type` when the foreground window title is a terminal, password manager or our own site unless the owner allows it. Do not use FreeDive's `--no-confirm`; keep stdin closed (EOF makes `terminal_confirm` answer no, `gate.py:832-838`).
4. Visible banner: a red on-screen strip inside the 02 Chat page while FreeDive is on ("FreeDive is on. The model can move the mouse and type on this screen. Press Esc twice or Stop.") with a Stop button, plus a short event line per action. In helper mode there is no FreeDive companion on screen, so our banner is the only on-screen signal.
5. One action at a time, server-side hard timeout per call, a turn cap per chat turn, and the child process killed on toggle off, on 120 s of idle, and on site shutdown; the service must refuse to start if another process holds its port.
6. Never log tokens, key material, typed text or screen content outside the already protected data folder; keep screenshots under the data folder that the site never serves; keep every listener on 127.0.0.1; do not write any absolute system-drive path of our own; locate FreeDive only through the configured install folder.

---

## 5. Findings: bugs, hardcoded values, Windows 10, licence, unfinished

Rank order. Each finding gives file, line, what breaks, and the smallest fix.

### Blocker

**F1. There is no live granular host interface as shipped, so a chat model cannot call `freedive_screenshot`, `freedive_click`, `freedive_type` or `freedive_key` today.**
Files: `src/freedive/mcp/__init__.py:79-110`; `src/freedive/server/__init__.py:103-107`; `src/freedive/server/session.py:257-267`, `1381-1460`; `src/freedive/server/dispatch.py:211-228`; `clients/core/src/runner.rs:263-300`; `freedive/app/freedive_core.py:882-912`; `freedive/app/freedive_app.pyw:335-340`.
What breaks: the MCP tools exist, but `freedive_observe` and `freedive_act` only act on a connected client session through the control channel. The only live client is the Rust exe, and it connects only for the length of one `--text` task or a `--live` voice session; the app starts it per request (`freedive_app.pyw:335-340`) and closes it when the task ends. With no session the control channel answers `{"offline": true}`, and the MCP bridge then falls back to an in-process `Session` that allows only `dry-run` (`session.py:267`, `400-403`) and a `DryRunBackend` executor (`dispatch.py:211`), so `freedive_act` plans events and posts nothing. The brain-only CLI `run --live` acts, but only whole-screen, task-level, with no screenshot output. The task asked for a schema like `freedive_screenshot, freedive_click, freedive_type, freedive_key, freedive_open`: none of those names exists, and the closest real pair cannot act headless.
Smallest fix (outside FreeDive): do not build on MCP for pass 1. Add a small helper under our site that runs in FreeDive's own runtime Python and uses FreeDive's executor and capture directly (plan in section 6), or write a long-lived client. Inside FreeDive this would be a real feature: a local `serve` mode that keeps the Python executor live without a client or exposes a `--local-live` session.

### Major

**F2. The MCP bridge hides a dry-run fallback, so a host cannot tell "done" from "did nothing".**
Files: `src/freedive/mcp/__init__.py:79-110`; `src/freedive/server/__init__.py:103-104`; `src/freedive/server/session.py:259, 267, 400-403, 1381-1399`.
What breaks: when the control file is missing, the token is stale, the brain is offline or another brain on the port answers `offline`, `Bridge.call` silently creates `Session(load_config())` and returns that result. `freedive_act` then returns command results as if the work was planned, but nothing was injected; `freedive_run_task(mode="background")` or `drive` raises "mode unavailable on this client"; `freedive_observe` captures the real screen locally with `mss` and returns a JPEG. A host that shows the result to a user would be misled.
Smallest fix: in `Bridge.call`, treat `{"offline": True}` and a missing control file as a plain error (`raise ValueError("no FreeDive client session is connected")`) instead of falling through, and give the dry-run local session a distinct response field the caller must read.

**F3. MCP cannot find the desktop app's brain, and MCP is undocumented.**
Files: `src/freedive/mcp/__init__.py:80` (`socket_path(int(os.getenv("FREEDIVE_PORT", "8765")))`); `freedive/app/app_brain.py:53-59, 75` (random free port); `freedive/app/app_window.py:215-250` (publishes only the window port); `README.md` (no MCP section anywhere).
What breaks: the app starts its brain on a random port and publishes only `<home>\data\window-port.txt` for its window. The control file is `~/.freedive/control-<brain port>.json`. `freedive mcp` looks only at port 8765 unless the user sets `FREEDIVE_PORT`, and the app never exports that variable or writes the port anywhere a host can find. With the app open, MCP falls into F2.
Smallest fix: have the app write `data/brain-port.txt` (or a small `brain.json` with port) next to `window-port.txt`, and have `Bridge.call` read that file when `FREEDIVE_PORT` is unset.

**F4. The control channel refuses when two sessions exist; the app's own "chat while a task runs" creates that second session.**
Files: `src/freedive/server/__init__.py:103-107`; `freedive/app/freedive_app.pyw:789-795`.
What breaks: `Hub.control` raises "connect only one app for MCP control" when `len(self.sessions) > 1`. While a request runs, the app's chat feature starts a second dry-run client (`freedive_app.pyw:793-794`), so every MCP or control call in that window fails. Any connection-check client (`freedive-windows` with no `--text`, which connects, captures once and exits, `runner.rs:299-302`) also trips it.
Smallest fix: let `Hub.control` pick the session that is not a dry-run chat/check session, or have the app's chat reuse the existing session, and give a plain error that names the two sessions.

**F5. The brain-only live path cannot be limited to one app or one region, and runs with the privacy shield off.**
Files: `src/freedive/cli.py:766` (real `WindowsBackend`), `cli.py:766-805` (no `shield=` passed; default `False` in `src/freedive/brain/loop.py:142`); `src/freedive/capture/backends.py:124-133` (`--exclude-app` refused on Windows, `mss` whole display); `src/freedive/act/windows.py` (virtual-screen SendInput); `src/freedive/server/session.py:859` (shield only when `FREEDIVE_SHIELD=1`).
What breaks: a host that avoids the Rust client gets whole-screen control with no app binding, no region limit and no shield. Anyone typing on the PC at the same time is exposed to the agent's clicks; frames go to the model as captured. (The Rust client with `--private` does better, but see F1 and F7.)
Smallest fix: our wrapper always starts the helper with `FREEDIVE_SHIELD=1` where the winrt OCR packages are present, on a dedicated desktop session the user is told about, and never runs it unless the whole-screen consent is on. In FreeDive, pass `shield` from the environment in `_run_async` as `Session` does.

**F6. The desktop app window cannot be embedded in our page or used as a host API.**
Files: `freedive/app/app_window.py:46-47` (CSP `script-src 'unsafe-inline'; frame-ancestors 'none'`), `69-75` (Host and Origin check plus `X-FD` token), `79-195` (routes); `freedive/app/freedive_app.pyw:98` (random per-run token held in memory); `app_window.py:255-281` (`?t=<token>` URL).
What breaks: the task says "fully working inside our site" and "on/off toggle that highlights when on and greys when off". The shipped UI cannot be iframed or scripted by our page (another origin, no CORS, per-run token, inline-script CSP, framing banned). The window server's routes (`/api/run`, `/api/stop`, `/api/state`, `/api/shot`, `/api/consent`) are for its own page only.
Smallest fix: our own toggle and banner on the 02 Chat page; drive FreeDive from our server; treat the FreeDive app as an optional separate window the user can open themselves.

**F7. Acting needs a separate vision model provider; the defaults need API keys and the Demo model only does dry run.**
Files: `src/freedive/config.py:173-174` (default provider `openrouter` with a Google model, decider a cloud-provider model spec); `src/freedive/cli.py:1041-1047` (`--live` refuses `fake:` providers); `freedive/app/freedive_core.py:503` (`provider = "demo"` default in the app settings), `618-627`; `freedive/app/freedive_core.py:30-56` (provider table; vendor CLIs need signed-in plans, others need keys, ollama needs a local Ollama); `<freedive source folder>\\README.md` lines 318-334.
What breaks: on a fresh machine with no key and no signed-in vendor CLI, `freedive run --live` cannot plan (the default OpenRouter provider has no key) and the app starts on Demo, which is dry-run only. Our site's chat model picker would not change that unless FreeDive is configured to use our llama-swap (`compatible-API provider`, which sends `image_url` parts, the old provider module path `providers/` line 23-29) or the owner saves a key in the app's Credential Manager entries (used only by the app; `freedive/app/app_brain.py:31-41`).
Smallest fix: our wrapper writes its own FreeDive config file (or sets `FREEDIVE_PROVIDER`/`FREEDIVE_DECIDER` and `base_urls` in the child environment) pointing at a vision model, and shows a plain message when no provider is available. Do not reuse the user's app keys unless the owner says so.

### Minor

**F8. Docs and code disagree about drive mode in the headless client, and the package description is stale.**
Files: `clients/windows/README.md:60-64` ("freedive-windows refuses --mode drive today", "none has run on a real desktop yet"); `clients/core/src/runner.rs:96-100, 224-236` (accepts `--mode drive --drive-consent`); `freedive/app/freedive_core.py:894-902` (the app launches it that way); `clients/windows/README.md:97-112` (later says the Windows e2e ran on a real Windows 11 desktop); `pyproject.toml:5` (description says "for macOS, with an experimental Windows CLI").
What breaks: a reviewer or host author cannot tell whether whole-screen drive works in `freedive-windows.exe`; the code says yes with `--drive-consent`, the README says no, and the feature has only been verified on Windows 11. Smallest fix: update the README paragraph and the package description.

**F9. Drive consent is only a command-line flag; any local process can pass it.**
Files: `clients/core/src/runner.rs:96-100`; `freedive/app/freedive_core.py:894-902`; `src/freedive/server/safety` boundary in `clients/core/src/safety.rs:179` (`Drive if !drive_consent => Err`, otherwise ok).
What breaks: the terms dialog lives in the app, not in the client. Any program can start `freedive-windows.exe --mode drive --drive-consent --text ...` and the client will drive the real screen. For our host this is fine (our toggle and approval are the gate), but it is not a system guard. Smallest fix: none needed for us; note it in our pass note and never launch with `--drive-consent` until our whole-screen consent is on.

**F10. Version strings disagree.**
Files: `pyproject.toml:5` (version 0.6.2), `src/freedive/__init__.py:3` (`__version__ = "0.2.0"`), `src/freedive/server/session.py:452-460` (emits `brain="freedive/0.2"`).
What breaks: nothing at runtime, but our wrapper would pin "0.6.2" while logs and protocol announce 0.2. Smallest fix: one version source; our side should check both and accept the pair we tested.

**F11. `open`, `copy` and element lines do not work in the brain-only live path.**
Files: `src/freedive/act/executor.py:50-58` (open and copy refused when live and no app client); `src/freedive/server/dispatch.py:61-66`; `clients/core/src/runner.rs:255-260` (`--foreground-elements` exists only for the client).
What breaks: a `freedive_open` tool cannot be built on `freedive run --live`; it needs the Rust client (or launching the app through our own approved shell). Element lines need the Rust client's UI Automation table. Smallest fix: omit `freedive_open` from pass 1 or have our wrapper open a Start-menu app itself with a separate, approved call.

**F12. `serve --host` accepts a non-loopback address with no guard, and the WebSocket has no auth.**
Files: `src/freedive/cli.py:1319-1320` (`--host` default 127.0.0.1, any value accepted); `src/freedive/server/__init__.py:180-189` (`origins=[None]` only blocks browser origins); `protocol/README.md` ("loopback only unless the user opts into a remote brain").
What breaks: nothing while bound to 127.0.0.1; a typo or a config value could expose an unauthenticated input-control endpoint on the LAN. Smallest fix: our wrapper always passes `127.0.0.1` and checks the bind address; FreeDive could refuse a non-loopback host unless an explicit flag is set.

**F13. The app hard-requires Edge and Tkinter; the README's Edge claim is written for Windows 11.**
Files: `freedive/app/winapi.py:362-375` (`msedge.exe` lookup only); `freedive/app/freedive_app.pyw:1043-1049` (exits with a message box when Edge is missing); `freedive/app/overlay.py:205,315`, `bar.py:103`, `companion.py:409` (Tkinter); `<freedive source folder>\\README.md` line 417 ("every Windows 11 PC has Edge") versus `<freedive source folder>\\README.md` lines 34 and 42 (claims Windows 10 support).
What breaks: on a Windows 10 Home 19045 PC with Edge removed, or a Python venv without Tk, the FreeDive window cannot open (the Tk bar/companion is caught and skipped, `freedive_app.pyw:1059-1064`, but the window is not optional). Smallest fix: update the README; our wrapper does not need the app window or Tk at all.

**F14. Dev mode writes the window token URL to a file on disk.**
Files: `freedive/app/app_window.py:258-263` (`FREEDIVE_DEV=1` writes `data/dev-url.txt` with `?t=<token>`); `freedive_app.pyw:98` (token generated per run).
What breaks: if a host discovered the app's window token through `dev-url.txt`, the token would sit in a plain file and the app's page session could be driven by any local process that reads it. Only under `FREEDIVE_DEV=1`. Smallest fix: our integration never launches the app with dev mode; if token discovery is ever needed, ask the app for a proper route instead.

### Notes

**N1. Windows 10 Home 19045.** I found nothing in the code that needs Windows 11. Capture needs 1903 or later (`clients/windows/src/win/capture.rs:257-262`); DPI v2 needs 1703 or later with an older fallback (`src/freedive/_win32.py:22-47`); OCR shield needs the WinRT OCR packages; PowerShell `Get-StartApps`, `SHGetKnownFolderPath`, `SendInput`, low-level hooks and UI Automation all exist on 19045. What can still go wrong on 19045: no Edge (F13), no Tk (F13), unsigned installer warning, no admin (fine), an elevated window in front blocks SendInput and hooks, a source build needs Rust plus MSVC Build Tools plus uv plus internet.

**N2. Hardcoded paths and machine values.** Code has no user paths and no drive letters of ours. The only absolute paths are Windows system defaults: the SystemRoot fallback string in `clients/windows/src/win/launch.rs:36-38` and the vendor-CLI provider module in `src/freedive/providers/` (line 136), and the PowerShell path built from SystemRoot (`win/launch.rs:43-56`). Sample drive paths appear only in Rust tests (`clients/windows/src/winlist.rs:250-340`, `clients/windows/src/launch.rs:175-202`). The installer hint text contains a sample destination path; `install.ps1:36` fails when the destination is longer than 60 characters. No API keys, tokens or names are hardcoded.

**N3. Licence.** `LICENSE` is MIT for FreeDive contributors, plus an MIT notice for portions derived from Freefall. Embedding in another application is allowed if both copyright and permission notices stay with the copies. There is no trademark grant for the name or the logo assets (`assets/`, `freedive/app/logo.svg`, `icon.png`); do not present FreeDive as part of our product's brand. The README warns that using a vendor plan through its CLI is the user's responsibility under that plan's terms (`<freedive source folder>\\README.md` lines 318-334); our integration should prefer an API key or our local model. If our helper imports `freedive.capture`, `freedive.act`, `freedive.commands` and `freedive.act.executor`, we rely on internal modules; pin the tested version (0.6.2) and fail plainly on another version.

**N4. Data and credentials left on the machine.** `~/.freedive` (config, `tasks.sqlite`, control token files, models) and `<home>\data` (runs, logs, last 20 before/after pictures, Edge profile, `window-port.txt`, `settings.json`). The app stores keys in Windows Credential Manager under `FreeDive/...` (`freedive/app/app_brain.py:31-41`, `winapi.py:72-...`), and `.env.example` states keys are read from the environment at call time. Uninstall keeps data unless flags say otherwise. Our wrapper must keep keys only in env or in our own gitignored config, and must not log them.

**N5. Ports and local artifacts.** Brain WebSocket 8765 default (`cli.py:1320`), MCP HTTP 8766 default (`cli.py:1337`), app brain a random port (`app_brain.py:53-59,75`), app window the saved port from `<home>\data\window-port.txt` or a random one (`app_window.py:215-250`), control token file `~/.freedive/control-<port>.json` per brain port. Outbound traffic only to the chosen model provider and (for vendor CLI paths) to those services. Our site on 8089 does not collide, but an installed FreeDive may hold 8765/8766; use a dedicated port for our brain.

**N6. Tests and CI.** The tree has 157 test files under `tests/`, 9 under `freedive/tests/`, Rust workspace tests in `clients/core/tests`, `clients/windows/tests`, `clients/protocol/tests`, `clients/brain/gate/tests`, and `protocol/freedive-protocol.v1.json` with a parity test across implementations. The Windows README says the Windows end-to-end run was done on Windows 11 Pro only, and that the MSI packaging has not been run. I ran no tests (read-only, no installs). The test audit is Chat 3's part.

**N7. What is in the archive.** `app/` is the macOS Swift app (`Package.swift`), `clients/linux` is the Linux client, `site/` is the freedive.run website, `clients/windows/packaging/build-msi.ps1` is an unrun MSI build, `clients/scripts/fake_brain.py` is a test stub. None of these are needed for Windows 10 embedding. The copy has no `.git`, so there is no tag or commit hash to pin; the only version marks are the two strings in F10.

---

## 6. Plain build plan for one pass (nothing written yet)

Goal for the pass: a FreeDive toggle in the 02 Chat page that is off by default, highlights when on and greys when off, and lets the picked chat model call FreeDive for a screenshot, a click, typed text and keys on this PC, with our approval modes, our banner and a fast Stop. It builds on Pass 102 (HEAD 7d8578c), which already limited read-only tool turns and added service-side dispatch for tool services.

Chosen shape: our server starts one helper process under FreeDive's installed runtime Python. The helper uses FreeDive's own capture (`mss`) and input (`WindowsBackend`, `Executor`) with our own line building. This avoids the MCP and session gaps (F1 to F4) and does not need the Rust client, the app window or a FreeDive provider key. Whole-screen only, so it needs the extra consent in step 4. Alternative if the owner prefers FreeDive's planner and safety gate: `freedive_task` runs `runtime\python.exe -B -m freedive.cli run --live --yes-live --config <our toml> --text ...` with stdin closed, killed on Stop; it needs a FreeDive provider (F7) and adds no granular tools.

Order:

1. **`config/freedive.json`** (new, same style as `config/coding.json` with a `_comment`): `enabledDefault: false`; `installHome` (default `%USERPROFILE%\FreeDive`, or a key in `config/paths.json`); `pythonExe` (`<home>\runtime\Scripts\python.exe`); `provider`, `model`, `decider` for the optional task mode; `maxTurns`, `callTimeoutS`, `idleStopS`; `screenshotMaxEdge`; `maxActionsPerTurn`; `requireWholeScreenConsent: true`; `deniedApps: []`; `deniedTitleWords: []`; `maxShotBytes`.
2. **`scripts/freedive_helper.py`** (new, runs under FreeDive's runtime Python, no network): reads one JSON request per line on stdin, writes one JSON reply per line on stdout.
   - `{"op":"shot"}`: `freedive.capture.backends.make_backend("mss")`, `freedive.capture.displays.pick_display(0)`, save JPEG to a path given by the service, return width, height, bytes. No frame leaves the PC.
   - `{"op":"lines","lines":["click 100 200","type \"hi\""]}`: build commands with `freedive.commands.parse_line` against the last shot size (or a current shot), run one by one through `freedive.act.executor.Executor(freedive.act.backend.live_backend(), clock, killswitch, live=True)`, return per-line ok/error, and always `release_all()` in a `finally`. Refuse `open`, `copy`, element lines and drawings here.
   - `{"op":"stop"}`: trigger the kill switch, release held keys.
   - Exit when stdin closes, so an orphan cannot linger. Fail with a plain message when `freedive` cannot be imported (FreeDive not installed).
3. **`scripts/freedive_service.py`** (new, stdlib loopback HTTP on a new fixed port, for example 8090): register it in `scripts/service_guard.py` (`PORTS`, `SERVICE_PORTS`, `SERVICE_NAMES`, allowed caller website 8089) and in `scripts/start_bubba.py` `SERVICES` (lines 84-93). Routes: `GET /health`, `GET /tools` (schemas for `freedive_screenshot`, `freedive_click`, `freedive_type`, `freedive_key`, `freedive_stop`), `POST /tools/<name>`, `POST /admin/shutdown`. It starts the helper lazily, one call at a time with a lock and a timeout, kills it after `idleStopS` and on shutdown, checks the install paths, and answers plain errors ("FreeDive is not installed at ...", "FreeDive is busy"). It never logs keys, typed text or image bytes. `freedive_screenshot` saves under `website/data/coding/freedive/shots/<id>.jpg` and returns `{ok, shot_id, width, height, bytes, note}`.
4. **`scripts/website_service.py`**: add `"freedive"` to `TOOL_KEYS` (`:110`) and `UPSTREAM_PORTS` (`:112-113`), `SERVICE_LABEL` (`:111`), and to `select_tools` (`:2108-2140`) as a selectable service. Offer it only when the toggle record is on and `read_only` is false (the service block at `:3005-3030`). Routes on 8089: `GET /api/coding/freedive/state`, `POST /api/coding/freedive/toggle` `{on: bool, whole_screen_consent: bool}`, `POST /api/coding/freedive/stop`, `GET /api/coding/freedive/shot?id=...` (guarded, under data). State record in `website/data/coding/freedive.json` (never served). Approval: before dispatching `freedive_click`, `freedive_type`, `freedive_key`, record a pending change of kind `freedive` (action name, args, chat id, message id, state pending, applied false, snapshots false) in the coding change log, the same way `_tool_write_file` records pending file changes today, and return it to the model as "waiting for Keep". Extend `keep_change` for action kind `freedive` to POST the action to the service; `undo_change` drops it. `freedive_screenshot` and `freedive_stop` run directly. Add `maxActionsPerTurn` and the call timeout; kill the service/helper on site shutdown.
5. **`website/index.html`**: inside the 02 Chat controls (next to Approval and Thinking, around lines 431-445) add a switch row using the existing pattern (`switch-row` with `input type="checkbox" role="switch"`, lines 609-612 show the key-switch markup) with the label "FreeDive screen control" and a short state line ("Off", "Not installed", "On, dry run", "On, acts on this screen"). Add the red banner element inside the chat panel, hidden by default, with a Stop button. No inline script and no inline handler.
6. **`website/app.js`**: `CW.freediveOn`, `CW.freediveInstalled`, load state on project open; toggle handler posts `/api/coding/freedive/toggle` and sets a class `is-on` or `is-off` on the row plus the text; include `"freedive"` in the `tool` payload only when on (the tool selector list gains "FreeDive" next to memory, J-Space and graph); show the banner and the Stop button when on; render the saved screenshot inline from `/api/coding/freedive/shot?id=...`; add `CW.freediveShots` entries in the chat message log. Greying uses a CSS class, not colours in JS.
7. **`website/styles.css`**: `.cw-fd-toggle`, `.cw-fd-toggle.is-on`, `.cw-fd-toggle.is-off` (dimmed), `.cw-fd-banner` using only existing variables (`--vermilion`, `--paper`, `--ink`, `--on-accent`, `--dim`), no hex, and both themes must still pass the parity test in `scripts/website_theme_test.py`.
8. **Tests to add** (`scripts/freedive_service_test.py`, plus small checks in `scripts/website_theme_test.py` if new classes use only variables): service with a fake helper script, no real screen or input. Cover: toggle off gives no schemas and `unknown tool service`; toggle on gives the schemas; `freedive_click` in `ask` mode becomes pending with no helper call; Keep sends exactly one `lines` request; Undo sends none; `ask_once` keeps one approval per chat and kind; read-only turns never offer Freedive; denied app/title word refused; helper killed on Stop, on idle timeout and on shutdown; port guard and loopback bind; `website/data` path not served; no key or typed text in the service log. Add one container-free `freedive_helper` syntax test that checks the import error message when FreeDive is absent.
9. **`GamePlan/` pass note** with the fixed test and button labels, the consent text, and what is out of scope in this pass (`freedive_open`, FreeDive's own planner, voice, In app mode).

Fresh-machine behaviour: if FreeDive is not installed at `installHome`, the toggle shows "FreeDive not installed" and the service is not started; the page and site work as before. If it is installed, nothing else is needed beyond FreeDive's runtime Python and the winrt OCR packages for the shield.

---

## Count by rank

- Blocker: 1
- Major: 6
- Minor: 7
- Note: 7

## Go or no-go

**No-go on embedding FreeDive as is**: its usable host interfaces do not give a host a live per-action tool (F1), the MCP bridge hides a dry-run fallback and cannot find the app's brain (F2, F3), its control channel breaks when a second session exists (F4), and its app window cannot live inside our page (F6). Nothing in it needs Windows 11, and its MIT licence allows embedding with the notices kept.

**Go for a wrapper pass** as planned in section 6: brain helper under FreeDive's own runtime Python, our own toggle, banner, approval and Stop, whole-screen consent required, FreeDive off by default. That pass gives real value in one step and leaves the MCP and app-window routes out until FreeDive fixes F1 to F4.

Chat 2 (docs, licence, safety) and Chat 3 (tests, run) may add to section 1, 4 and 5; I wrote nothing outside this file.
