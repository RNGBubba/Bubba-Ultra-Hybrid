# Audit of FreeDive: tests and run (SWARM audit, part TESTS and RUN)

Date: 2026-12-27. Read-only audit of the FreeDive source at `the FreeDive source folder` (GitHub `lucaslessapacheco/freedive`, version 0.6.2 in pyproject.toml). The copy is a zip snapshot: it has no `.git` folder. Nothing in the FreeDive folder was edited. Nothing in `the project root` was edited except this one report. No install, no model load, no GPU work, no admin, no GUI automation, no real mouse or keyboard input. Temp files went only to `logs/tmp-audit/` and were deleted at the end. Chat 1 audits code; Chat 2 audits docs, licence and safety; Chat 10 is writing in `the project root` now. This report covers tests, what runs on this PC, speed claims, failure modes and how to test FreeDive inside our site.

Short answer: FreeDive is MIT, well tested on paper (1,397 Python test functions, 183 Rust tests, 59 Swift test files), but I could not run any of its test suites on this PC. This PC has no pytest, none of the pinned Python packages, no Rust, no Swift and no `make`. On top of that, Microsoft Edge is not installed on this PC and the FreeDive Windows app needs Edge to open its window. The Windows installer also downloads the core Python runtime and libraries at install time. These two points block "works out of the box on this PC" today.

## 1. Inventory: every test, script and example

### 1.1 What is in the repo

| Area | Files | Count | Safe without real input? | Needs a desktop or admin? |
| --- | --- | --- | --- | --- |
| `tests/` (brain, pytest) | 150 `test_*.py` + helpers | 1,303 test functions | Yes, by rule: offline, fake providers, synthetic frames (CONTRIBUTING.md rule 1) | No real input. A few use loopback sockets, ctypes or mss; 36 tests are skipped on Windows by name in `tests/conftest.py` (issue #63) |
| `tests/` helpers | `conftest.py`, `brain_host.py`, `coarse_clock.py`, a stub-CLI helper, `fake_github.py`, `ws_test_server.py`, `fixtures/voice/`, `fixtures/voice-bench/` | 6 files + WAV fixtures | Yes | No |
| `freedive/tests/` (app, pytest) | 8 `test_*.py` | 94 test functions | 7 files yes; `test_bar_windows.py` (4 tests) uses ctypes and tkinter | `test_bar_windows.py` needs a Windows desktop session (CI runs it on a Windows runner) |
| Rust workspace `clients/` | `core/tests/session_fake.rs` (24 tests), `core/tests/brain_e2e.rs` (6), `protocol/tests/spec.rs` (5), `brain/gate/tests/parity.rs` (8), `windows/tests/brain_platform.rs`, `com_threads.rs`, `e2e_windows.rs` (5), `linux/tests/xvfb_e2e.rs`, plus inline `#[cfg(test)]` in `src/` (keys.rs 14, frame.rs 10, uia.rs 9, ...) | 183 `#[test]`, 1 `#[ignore]` (`launch.rs`: opens Calculator for real) | Most yes: fakes for capture, input and accessibility (`core/src/fakes.rs`) | `e2e_windows.rs` needs a real Windows desktop, `FREEDIVE_WINDOWS_E2E=1` and `FREEDIVE_PYTHON`: it captures the screen, sends `SendInput`, starts Edge and needs Edge at the standard path (line 442). `xvfb_e2e.rs` needs Linux + Xvfb. `#[ignore]` test opens a real app |
| Swift app `app/Tests/` | 59 `.swift` files | about 450 `@Test` / `func test` lines (grep count) | n/a here | macOS + Xcode or Command Line Tools only |
| `scripts/` | `bench_speed.py`, `bench_report.py`, `brain-lock.txt`, `build_dmg.sh`, `check_dmg.sh`, `dmg_brain.py`, `install.sh`, `ci/gate.py`, `ci/release_files.py`, `ci/fill_cask.py`, `ci/tools.sh`, `ci/test_tools.sh`, `ci/requirements-tools.*` | 1 + 1 + 1 + 5 sh + 3 py + 2 txt | `ci/gate.py` (`pins`, `workflows`) and `ci/release_files.py`: yes, stdlib only. `bench_speed.py`: offline but needs the pinned deps (httpx, PIL). `test_tools.sh`: needs `make` | `build_dmg.sh`, `check_dmg.sh`, `dmg_brain.py`: macOS. `ci/tools.sh`: downloads pinned tools (network) |
| `tools/bench/` | `run_bench.py`, `check_pages.py`, `tasks.json`, 27 `tasks/*.html` | 34 tasks (27 pages + Windows apps and safety tasks) | No | `run_bench.py`: real app, real model, real clicks, fresh Edge profile, desktop only. `check_pages.py`: headless Edge through Playwright with real mouse and keyboard events; needs `playwright` (not installed here) |
| `tools/demo/` | `record_demo.py`, `page.html` | 1 script | No | Clean Edge window, Guia request, screen capture, "away from the computer" about 30 s |
| `clients/scripts/` | `fake_brain.py` | 1 | Yes: real brain with scripted fake model on loopback | No |
| `clients/windows/src/bin/` | `fixture.rs` | 1 fixture app | No | A real Win32 window with a Name field, a Password field and a button; used by `e2e_windows.rs` |
| `protocol/` | `freedive-protocol.v1.json`, `README.md` | 41 `$defs`, 43 examples | JSON parse: yes. Full JSON Schema validation: needs `jsonschema` (not installed here) | No |
| `.env.example`, `benchmarks/*.json`, `benchmarks/windows-tasks-2026-12-17.md` | 8 speed/endpoint JSON + 1 report | 8 JSON | Read-only data | No |
| GitHub workflows | 4 files (`bench-pages`, `linux-package`, `linux`, `windows-installer`) | 4 | Read-only | `windows-installer` runs on `windows-2022` and installs the real setup silently |

### 1.2 What I ran (real numbers)

All commands ran from `the FreeDive source folder` with `python -B` and `PYTHONDONTWRITEBYTECODE=1`, so no byte-code or cache files were written. Python was 3.15.2 (`C:\Python315`, the default `python`). No `__pycache__`, `.pytest_cache` or `.pyc` file existed in the FreeDive folder after the runs.

| Check | Command (exact) | Exit | Real result |
| --- | --- | --- | --- |
| Test runner present? | `python -B -m pytest --version` | 1 | `C:\Python315\python.exe: No module named pytest` (3.12 also has only pip) |
| Syntax, all Python | inline `ast.parse` over every `.py` with 3.15.2 | 0 | 296 files parsed, 0 syntax errors |
| Syntax, all Python | same inline `ast.parse` with Python 3.12 | 0 | 296 files parsed, 0 syntax errors |
| Test inventory | `python -B logs/tmp-audit/scan.py` (AST count of `test_*` functions) | 0 | 158 files: `tests/` 150 files / 1,303 functions; `freedive/tests/` 8 files / 94 functions; total 1,397 |
| Brain imports | inline `pkgutil.walk_packages` + `importlib.import_module` with `PYTHONPATH=src` | 0 | 71 modules: 48 import OK, 23 fail: `httpx` (14), `PIL` (4), `certifi` (2), `websocket`/`websockets` (1), `mcp` (1), plus `freedive.__main__` exits 2 with no arguments |
| App imports | `PYTHONPATH=freedive/app python -B -c "import freedive_core, instant, routines, numbered, i18n, bar"` | 0 | all six import OK with the standard library only |
| CLI help | `PYTHONPATH=src python -B -m freedive.cli --help` | 0 | lists run, doctor, models, replay, bench, serve, speech-model, mcp, update, notes |
| CLI run help | `PYTHONPATH=src python -B -m freedive.cli run --help` | 0 | 25 options, `--dry-run`/`--live`, `--live` needs `--yes-live` |
| CLI bench help | `PYTHONPATH=src python -B -m freedive.cli bench --help` | 0 | `bench capture` and `bench live` |
| Pins gate | `python -B scripts/ci/gate.py pins` | 0 | `pins: ok` |
| Workflow gate | `python -B scripts/ci/gate.py workflows` | 1 | 19 problems: 18 actions not pinned by full commit SHA (`actions/checkout@v4` etc.), job `release` has no `timeout-minutes` |
| Leaks / conflicts gates | `python -B scripts/ci/gate.py leaks`, `... conflicts` | 1 | `CalledProcessError: Command ['git', 'ls-files', '-z'] returned non-zero exit status 128` (no `.git` in this copy) |
| Release file gate | `python -B scripts/ci/release_files.py <tmp>/rel` | 0 | `release files: ok`; with an extra `build.log`: `::error::not a release file: build.log`, exit 1 |
| Protocol JSON | inline `json.loads` | 0 | 41 `$defs`, 43 examples; `jsonschema` not installed so examples were not validated |
| PowerShell parse | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File logs/tmp-audit/parse.ps1` (parser only, no run) | 0 | `install.ps1`, `uninstall.ps1`, `setup.ps1`, `stop.ps1`, `build-msi.ps1`: 0 parse errors each |
| CI tools graph | `sh scripts/ci/test_tools.sh` | 127 | `make: command not found` |
| Bench page checker | `python -B tools/bench/check_pages.py` | 1 | `ModuleNotFoundError: No module named 'playwright'` |

Not run, and why: all 1,397 Python tests (no pytest, no pins: httpx, pillow, mss, pydantic, uvicorn, websockets, mcp, onnxruntime, winrt-*), all 183 Rust tests (no rustc/cargo, no MSVC), all Swift tests (macOS only), `scripts/bench_speed.py` (needs httpx and PIL), `tools/bench/run_bench.py` and `tools/demo/record_demo.py` (real app, real clicks), `e2e_windows.rs` (real desktop). Nothing ran that could touch the real mouse, keyboard or screen. No admin was needed for anything I ran.

## 2. Environment fit

### 2.1 What is on this PC now (read-only checks)

| Item | Found |
| --- | --- |
| OS | Microsoft Windows 10 Home, version 10.0.19045.6466 |
| CPU / RAM / GPU | Intel i5-6600K, 32 GB (given), NVIDIA GeForce RTX 3060 plus a GT 710 display adapter, 1.6 TB free on E |
| Python | 3.15.2 (`C:\Python315`, default `python`), 3.12 also installed; both have only `pip` (26.2.2 / 25.0.1). No pytest, no httpx, no pillow, no mss, no pydantic, no uvicorn, no jsonschema |
| Node / npm | Node v26.13.1, npm 11.20.0 |
| Rust / cargo / uv | none (`rustc`, `cargo`, `uv` not found) |
| Visual Studio C++ Build Tools | `C:\Program Files (x86)\Microsoft Visual Studio` folder exists; not checked further; not needed for the shipped installer |
| `make` / shellcheck / git | `make` not found; git 2.56.0.windows.2 present |
| PowerShell | 5.1.19041.6456 |
| Browsers | Microsoft Edge NOT found: `where msedge` fails, the Edge folder holds only `Edge.dat*` files, no `Application\msedge.exe`. No Chrome, no Firefox. Brave is installed (`C:\Program Files\BraveSoftware\Brave-Browser`) |
| OCR / Tesseract | Tesseract not installed. On Windows FreeDive uses Windows' own text recognition through `winrt-Windows.Media.Ocr` (pyproject `shield` extra), not Tesseract |
| Agent CLIs / local model | vendor CLIs and `ollama`: none on PATH |
| FreeDive install | none found (`%USERPROFILE%\.freedive-dev` and a project `.venv` do not exist) |

### 2.2 What a user must have for FreeDive on Windows 10 Home 19045 + RTX 3060 + 32 GB

For the shipped installer (`FreeDive-Setup.exe`, README.md lines 42-48): no admin, no git, no Rust, no terminal. What it really needs is:

1. Windows 10 (1809 or later class, Windows.Graphics.Capture + UI Automation) or Windows 11. This PC is 19045, so the Windows APIs exist.
2. Microsoft Edge. The Windows app opens its window as an Edge app window (`--app=`), and `winapi.py` line 362 finds `msedge.exe` through the registry App Paths key or the usual install folders. If Edge is missing, `freedive_app.pyw` lines 1043-1050 show a message box ("O FreeDive usa o Microsoft Edge para a janela, e ele não foi encontrado.") and exit. README.md line 416 says every Windows 11 PC has Edge; this is a Windows 10 PC and Edge is absent here. This is the first blocker.
3. Internet for the first install. `FreeDive-Setup.exe` bundles the app, the native client (`freedive-windows.exe`), the brain wheel and `uv.exe`, but not Python and not the brain's libraries. At install time `setup.ps1` uses `uv` to download Python 3.12 into `<install>\python` (lines 69-80) and the pinned libraries including `freedive[local-stt,shield]` into `<install>\runtime` (lines 83-91). No internet at install = fail with "não consegui baixar o Python (sem internet?)" (line 80).
4. Optional, for the voice: the on-device speech model, about 670 MB, downloaded once and checked with SHA-256 (README.md line 46, setup.ps1 lines 95-100); or Whisper small, about 250 MB.
5. A model source: a signed-in vendor CLI (vendor plan), an API key (the cloud API vendor, the model vendor, Google, OpenRouter), Ollama with a vision model, or Demo (offline, scripted, no key). With none of them, FreeDive starts on Demo (README.md lines 122-125).
6. A display the user is signed in to, not locked. No admin is needed for normal use. Windows will warn that the installer is unsigned (README.md line 48).
7. Disk: 14 MB installer (README.md line 144) plus Python runtime and libraries (roughly a few hundred MB), 670 MB voice model if ticked, and `data/` for history (latest 20 before/after pictures), runs and logs.

The RTX 3060 is not used for screen capture or for the planner (the work is done by the cloud model or the CLI). It could only matter if the user runs a local vision model in Ollama. 32 GB RAM is far above the need. No GPU work was done in this audit.

### 2.3 What the installer bundles and what it must still fix for our public package rule

Rule: include everything needed, tools included; extras may download with `.cmd`/`.sh` downloaders; the user may pick any drive.

| Item | Now | Rule status |
| --- | --- | --- |
| App files, `freedive-windows.exe`, brain wheel, `uv.exe` | Bundled in `FreeDive-Setup.exe` (FreeDive.iss lines 4-8, workflow `windows-installer.yml` lines 72-90) | OK |
| Python 3.12 runtime | Downloaded at install time by bundled `uv` (setup.ps1 lines 77-80) | NOT OK for the core: a download, not a bundled tool |
| Brain libraries (pydantic, httpx, pillow, onnxruntime, pywinrt OCR, ...) | Downloaded at install time (setup.ps1 lines 88-91) | NOT OK for the core |
| Speech model (670 MB) | Optional download at install or later | OK as an extra |
| Microsoft Edge | Assumed to exist; not bundled, not detected at install, not offered as a download | NOT OK: needed for the app window, and missing on this PC |
| Vendor CLIs, Ollama, API keys | User's choice, not bundled | OK (model source is the user's plan or key; Demo works offline) |
| Tesseract | Not needed on Windows (Windows OCR) | OK |

What FreeDive must bundle or download with a visible downloader so an average person needs nothing extra: (1) an Edge check in the installer that says so, downloads the Edge installer, or ships a bundled WebView2/Chromium window instead of Edge; (2) put the Python 3.12 runtime and the pinned wheels into the installer, or make the install-time download a clear optional step that works offline with a bundled copy; (3) keep the voice model as an optional download.

## 3. Speed claims (computer use)

There is no claim of screenshots per second in the repo. The claims are about latency and task time, and most come from macOS or from simulated tests.

| # | Claim | File and line | What stands behind it | Fair test on this PC later (not run now) |
| --- | --- | --- | --- | --- |
| 1 | Privacy shield OCR takes "about 20 ms a frame" | README.md line 134 | Windows OCR through pywinrt; no timing test in the repo | Time `shield` on 20 real 1280x720 frames on this PC (a small script with the installed runtime); report median and p95 |
| 2 | Instant commands run "in half a second with no model" | README.md lines 137-138; site/src/i18n.py line 93 | `tests/test_instant.py` checks behavior and one test name says under 50 ms without network (skipped on Windows by conftest) | Send 10 instant requests ("scroll down", "new tab") through the real app on this PC; measure from POST `/api/run` to the client result line; report median |
| 3 | Speech acts "about half a second after you stop talking" | README.md line 240 | Local speech model; no latency test | With the 670 MB model installed, speak 10 short requests, time from last voiced frame to first action, using the app's Tempos panel |
| 4 | Push-to-talk sentence takes "about half a second" | README.md line 337 | Same | Same as 3 |
| 5 | Whole screen click waits "0.14 to 0.3 s at the default speed" for the companion, then puts the pointer back | README.md lines 281-283 | `ACTION_SPEEDS` in freedive_core.py line 824 gives 65/100/160 percent for deliberate/balanced/fast; "instant" is the default (line 527) | Run 20 single clicks in Tela toda with a fixed target and action speed "instant"; read the `cursor` event's `ms` field and the click time |
| 6 | "each click now waits 0.55 to 1.2 s for it to land" | README.md lines 375-376 | Text only; contradicts claim 5 and the "Instant" default | Same as 5; state which number holds for each action speed |
| 7 | Review wait is "4 seconds" and also "2 seconds" | README.md line 190 (4 s) vs line 302 (2 s); site/src/i18n.py lines 74, 255 (4 s) | `confirm.request` carries `countdown_s`; app `ask()` uses `countdown_s or 60` (freedive_app.pyw line 404) | Read the actual `countdown_s` from a real run, once with the default settings, and fix the docs to one number |
| 8 | Six requests take 5 to 15 s each on a Windows 11 laptop, a frontier model | README.md lines 361-376 ("Measured on a real PC") | Single runs, not a benchmark; model-dependent | Repeat the 6 requests once each with the same model; report each time and the model name; do not call it a benchmark |
| 9 | 21 tasks median 8.4 s done, 1.8 s first action; 32 tasks 56/60 and 57/64 | benchmarks/windows-tasks-2026-12-17.md lines 54-59, 70-73 | Real clicks and a real model on the author's Windows machine; the file names no OS build | Run `tools/bench/run_bench.py --modes drive,background --runs 1` on this PC with the same model; compare medians; keep the result file |
| 10 | Offline pipeline speed (endpoint, feedback, pointer, action, answer, done) | `scripts/bench_speed.py` docstring lines 1-36; benchmarks/speed-*.json | 30 runs on Apple M1 Pro with simulated STT 300 ms, planner 1200 ms, decider 400 ms, jitter 0.15; not a real screen, not a real model | Not a test of this PC's screen or model. Run it only to check the pipeline regresses; do not quote as computer-use speed |

Fair method for a later Windows test: one harness that (a) runs the same 8 tasks from tools/bench on this PC with a fixed model and 3 runs each, (b) logs from Enter to first action, first click, task done, and (c) reports median and spread, plus the capture frame count per second measured in `freedive-windows.exe` itself (the captures per task divided by the capture time, not wall time). Do not compare simulated numbers with real numbers.

## 4. Inside-our-site test with a fake FreeDive stand-in

FreeDive's app is controllable through its local window server: `app_window.py` binds `127.0.0.1` with a saved port (`data/window-port.txt`), a new random token each run, checks the `Host` header and `Origin`, and with the `FREEDIVE_DEV=1` environment variable writes the full URL with token to `data/dev-url.txt` (app_window.py lines 218-247, 255-262; README "Testing"). Routes: GET `/api/state`, `/api/shot`, `/api/apps`; POST `/api/run`, `/api/consent`, `/api/stop`, `/api/settings`, `/api/mode`, `/api/confirm`, `/api/memory`, `/api/live/*`, `/api/voice*`, `/api/dev/bar` (dev only) (app_window.py lines 91-200). The client talks to the brain on `ws://127.0.0.1:<port>/v1/session` (protocol/freedive-protocol.v1.json). The Windows client binary is CLI-only: `freedive-windows --brain URL --text TEXT --mode dry-run|background|guide` and refuses `drive` today (clients/windows/README.md lines 59-61).

So our wrapper (the server code that the site's Coding chat would call) can be tested against a fake FreeDive stand-in with these parts, all on loopback and no real input:

1. **Fake FreeDive server** (a small Python HTTP server on a free loopback port, in `scripts/freedive_fake.py` or inside our test): same routes as `app_window.py`, same Host and `X-FD` token check, a token generated per start, a port file, and a JSON state shaped like `/api/state` (mode, running, run id, runs, steps, asks, settings). It records every request it gets and never touches the real mouse, keyboard or screen. It can be told to fail: 403 on a wrong token or Host, 500 on start, a slow start, a run that hangs, a crash after N requests.
2. **Fake screenshot**: `/api/shot` returns a tiny fixed JPEG (or 404 when the run has no shot). The wrapper stores or streams it inside the project and never reads arbitrary paths.
3. **Fake click round trip**: our wrapper sends a task through `/api/run` with a test mode; the fake server replies with a `run` record whose steps include a planned click at (x, y), then records the click in its own log as "executed by fake client". A fake client log proves the round trip: task in, click plan out, result in, without OS input.
4. **Fake approval gate**: the fake server emits an `ask` with an id, summary and countdown (like the real `ask` line in freedive_app.pyw lines 517-580). The wrapper must show the question in our UI and must not call `/api/confirm` until the user says yes. Tests: yes -> one confirm with `approved: true`; no -> `approved: false`; timeout -> wrapper cancels and never approves; a second answer for the same id is refused; nothing runs while waiting.
5. **Fake kill switch**: our wrapper's Stop must call `/api/stop`, then wait for the fake run to end, then (in the real wrapper) kill the app process tree. The test asserts: Stop is sent once, run state goes to `stopped`, no `/api/run` is accepted afterwards until a new start, and the fake's "child process" (a dummy `sleep` process started by the test) is dead after Stop. Also test Stop during an approval wait and Stop when the server is unresponsive (wrapper must kill the process after a timeout and report "stopped by force").

Checks the fake test must prove (in the style of `scripts/coding_chat_test.py`):

1. Toggle off: chat does nothing FreeDive-related, 0 requests reach the fake server, no process is started, no token or port file is created.
2. Toggle on: the wrapper starts the fake (or adopts a running one), reads the URL/token, checks `/api/state` once, and shows "on" with the mode.
3. Start: a task creates a run; the wrapper returns the run id; a second start while one runs is refused or stops the first, by design, and the test pins that choice.
4. Screenshot round trip: `/api/shot` bytes reach the page unchanged (correct content type, bounded size); a 404 gives a plain message.
5. Click round trip: the fake client log shows exactly one click at the planned point; our test process makes zero `SendInput`/`mouse_event` calls (can be proven by checking the fake module has no ctypes import and by running with no desktop).
6. Approval gate: pending ask blocks the run; only an explicit yes sends `approved: true`; no or timeout sends `approved: false` or stops; a forged or replayed ask id cannot approve.
7. Kill switch: stop always ends in state off, fake process tree dead within N seconds, held-keys line ("released: ...") shown to the user, and a stale token is rejected afterwards.
8. Security guards: wrong `Host` or `Origin` or missing `X-FD` token gets 403 from the real handler (a second real-handler test if the app handler can be imported without Edge/Tk; otherwise the fake proves our client sends the right headers and never logs the token), and the token is never written to our logs or HTML.
9. Crash cases: fake dies mid-run -> wrapper marks the run failed with a plain sentence and turns the toggle off; port taken -> wrapper picks another port or reports it.

One real manual check list for MrBubba (only after FreeDive is installed on a PC with Edge, hands off the mouse):

1. Start FreeDive from the Start menu. The window opens on the left side; no console flashes.
2. Press Ctrl+Space. The bar appears at the top; press again, it hides.
3. In Dry run, type "Capital of France?" and press Enter. It answers "Paris", and the mouse does not move.
4. Switch the toggle in our site to on. The site shows state "on" with the mode; the FreeDive window is the one from step 1 (no second instance).
5. From our chat, ask for a Dry run task. The bar shows it; the Tempos panel appears at the end.
6. From our chat, ask for a screenshot. The image in the site matches the FreeDive window's before/after picture.
7. In In app mode, ask FreeDive to click the search box on a test page. The click lands, and your own pointer never moves.
8. In Whole screen mode (after accepting the terms once), ask for one click on a test page. FreeDive's pointer dives, clicks and your pointer comes back; touch the mouse during a step to confirm takeover stops it.
9. Trigger a send/delete step. The amber countdown shows; do nothing and it goes on; touch the mouse and it cancels. Trigger a payment or password step: it waits for Yes in the window.
10. Press Esc twice during a run. It stops at once, held keys are released, the run shows stopped.
11. Press Stop in our site during a run. The run stops, the app stays open, no `freedive-windows.exe` stays in Task Manager.
12. Close the FreeDive window. Check Task Manager: no `freedive-windows.exe`, no leftover `python.exe` from FreeDive (the brain is tied to the app by a job object, `winapi.py` lines 293-302).
13. Lock the screen during a run and unlock. Record what the app shows (expected today: a capture error or a timeout, see section 5).
14. Kill `freedive-windows.exe` with Task Manager while it holds the left mouse button (drag step). Check whether the button stays down; this is the open risk in blocker 3.

## 5. How it fails

| Failure | What the code does now | Evidence | What our wrapper must do for a clean stop |
| --- | --- | --- | --- |
| Missing Python or broken brain | App starts the brain on a free loopback port and waits up to 45 s for the port; if the brain process exits, it raises `RuntimeError` with the last lines of `data/logs/brain.log` | `freedive/app/app_brain.py` lines 54-91 | Start the app only with the shipped runtime; on start failure show the last brain log lines, turn the toggle off, kill the app process |
| Missing client exe | `RequestError` "Não achei o cliente do FreeDive. Rode o instalador de novo." | `freedive_app.pyw` lines 337-338 | Check the exe exists before enabling the toggle; disable with that message |
| Missing Edge (this PC) | Message box "O FreeDive usa o Microsoft Edge para a janela..." then `fd.shutdown()` and exit | `freedive_app.pyw` lines 1043-1050; `winapi.py` lines 362-378 | Detect before start (registry App Paths or `msedge.exe`); the installer must provide Edge; our wrapper must not start FreeDive when Edge is missing |
| Install without internet | `setup.ps1` fails at step 1 or 2 with "não consegui baixar o Python (sem internet?)" / "a instalação do cérebro falhou (sem internet?)"; exit 1; setup log in `<install>\data\logs\setup.log` | `setup.ps1` lines 80, 88-90 | Installer must bundle the core or fail before copying; wrapper must not enable a half install |
| Port in use (window server) | Tries the port saved in `data/window-port.txt` with `SO_EXCLUSIVEADDRUSE`; if busy, binds any free port and rewrites the file | `app_window.py` lines 218-247 | Never hard-code a port; read `data/window-port.txt` after the app starts (or `data/dev-url.txt` with `FREEDIVE_DEV=1`) |
| Port in use (brain) | Brain always binds a fresh free port from `free_port()` | `app_brain.py` lines 54-57 | Nothing to do; do not assume 8765 (8765 is the standalone CLI/brain default, not the app's) |
| Second instance | Named mutex `Local\FreeDive.SingleInstance`; the second start forwards its arguments to the first window or focuses it, then exits 0 | `winapi.py` lines 316-321; `freedive_app.pyw` lines 1017-1023 | Hold our own lock too; if FreeDive is already running, adopt it by reading the port file; never start two |
| Screen locked or secure desktop | No explicit "locked" check on Windows. Capture waits for a frame from Windows.Graphics.Capture and fails with "capture: Windows.Graphics.Capture sent no frame"; the run errors or hits the task timeout | `clients/windows/src/win/capture.rs` line 201; `clients/core/src/runner.rs` lines 134-145, 296-300 | Check the run error text; show "screen is locked or not visible"; do not retry in a loop; stop the run |
| Brain stopped or client crash mid-task | Client `Drop` releases held keys and mouse buttons; a stop or error path calls `release_input`; the CI log line is `released: ...` | `clients/core/src/runner.rs` lines 302-310; tests `session_fake.rs` ("a_stop_mid_drag_lets_go_where_the_button_went_down", "a_failed_post_releases...") | Read the `released:` line from the client log and show it; if the client died with no such line, tell the user that input may be stuck and how to clear it (press and release the mouse button) |
| Stop from the app (our kill switch) | `stop_run()` calls `run_proc.terminate()` (hard kill on Windows) without first asking the client to release held input | `freedive_app.pyw` lines 844-848 | Prefer Esc-twice or a graceful stop first, then hard kill; verify the client process is gone and that the job object took the brain with it; fail the kill switch test if a held input is possible (open risk) |
| Hooks / listener thread | Low-level keyboard and mouse hooks live only in the `freedive-windows.exe` process on their own thread; they are removed when that thread gets WM_QUIT or when the process exits. If the message loop fails, the session stops as if Esc was pressed twice (fail-safe) | `clients/windows/src/hooks.rs` lines 46-53; `clients/windows/src/win/monitor.rs` lines 73-143 | No global hook or service stays after the client exits. Wrapper must still confirm the process tree is gone; the job object kills children when the app's handle closes |
| App process killed hard | Job object `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` kills brain and client children when the app handle closes | `winapi.py` lines 293-302, 570-571 | After any forced kill of the app, wait for child pids to vanish (Task Manager or WMI query in the wrapper); do not assume `taskkill /T` is enough for grandchildren |
| Uninstall / upgrade while running | `FreeDive.iss` runs `stop.ps1` before copying: it stops every `pythonw.exe`, `python.exe` and `freedive-windows.exe` whose command line contains the install folder | `freedive/packaging/windows/stop.ps1` lines 1-6 | Wrapper must drop its toggle to off if the app process disappears on its own |

Clean-stop contract our wrapper must implement: (1) send `/api/stop`; (2) wait up to ~5 s for state "stopped" and the client process to exit; (3) if not gone, kill the app process tree; (4) wait until no process with the install folder in its command line remains; (5) clear the token and port; (6) set the toggle off only after steps 1-4 succeed; (7) always show the `released:` line when the client printed one.

## 6. Missing tests worth adding, in order of risk

1. **Stop/kill releases held input first.** Repo test: start a drive-mode client with a fake input backend that holds the left mouse button, call the app's `stop_run()` path, and assert `mouse_up left` and `key_up` were posted before exit. Wrapper test: kill switch during a drag step; assert `released: mouse_left` in the log. Today the app calls `terminate()` directly (`freedive_app.pyw` line 846), so this test would fail: that is the blocker 3 risk.
2. **Drive mode through the Windows binary on a real desktop.** The headless binary refuses `--mode drive` (clients/windows/README.md lines 59-61); the only real tests drive the backend directly. Add an e2e that starts the app, accepts terms, types a request, and checks one click on the fixture with the real `freedive-windows.exe --drive-consent`, including Esc-twice release. Also run it on Windows 10 Home, not only Windows 11 Pro.
3. **App start failure paths.** Missing Edge (message box, exit, no brain left), brain that exits at once (last log lines shown), brain that never opens the port (45 s timeout), client exe missing, port file stale or busy, second instance forwards and exits.
4. **Screen locked / secure desktop behavior.** Lock (or simulate a capture error) during a run: assert the client reports a clear error, the run ends as error (not done), no keys are held, and the app shows a plain message.
5. **Crash mid-action.** Kill `freedive-windows.exe` during a held key, a drag and a typed word; assert the OS state is clean (or the app reports the `released:` line), the brain child dies, and a new run works without restarting Windows.
6. **Approval gate and timeout.** Real handler tests: `POST /api/confirm` with a wrong id, after the countdown (must be "no"), twice for one id (second refused), and with `approved` missing or not a boolean (must be false); a run must not continue while an ask is pending.
7. **Local API security.** Wrong `Host`, wrong `Origin`, missing or wrong `X-FD` token: 403 on every route except `/` and static files; token changes every start; token never appears in logs; `/api/dev/bar` works only with `FREEDIVE_DEV=1`.
8. **Installer on Windows 10 Home without Edge and offline.** Run the real `FreeDive-Setup.exe` silently on a clean Windows 10 image: offline (must fail with the clear message and leave no half install), online without Edge (must detect or install Edge), and check the installed app reaches `data/dev-url.txt` and the window opens. Also uninstall removes every child and shortcut.
9. **Our wrapper contract tests.** `scripts/freedive_service_test.py` with the fake stand-in from section 4: toggle, start, screenshot, click, approval, kill switch, crash, port busy, one instance.
10. **Python 3.15 and dependency matrix.** The package says `>=3.11`; `local-stt` and `shield` pins only cover 3.12-3.13; this PC's default is 3.15.2. Add a CI job on 3.15 (or state 3.12/3.13 only and make the installer refuse others).
11. **Move `freedive/tests` into `testpaths`** (pyproject.toml) so `make ci-python` runs the 94 app tests, not only the Windows workflow.
12. **Fix the workflow gate:** the 18 unpinned actions and the missing `timeout-minutes` on job `release` make `scripts/ci/gate.py workflows` exit 1, which contradicts CONTRIBUTING ("Nothing merges unless make ci passes").

## 7. Findings by rank

### Blocker

- **B1. Edge is missing on this PC and the Windows app needs it.** `where msedge` fails; the Edge folder has only `Edge.dat` files; Brave is installed. `winapi.py` lines 362-378 only look for `msedge.exe`; `freedive_app.pyw` lines 1043-1050 show a message box and exit when it is absent. FreeDive cannot open its window on this Windows 10 Home 19045 PC today. Fix: installer detects/downloads Edge, or the app accepts another Chromium browser, or the window moves to a bundled WebView.
- **B2. The installer downloads the core at install time.** Python 3.12 and all pinned brain libraries come from the internet during setup (`setup.ps1` lines 77-91). Our public package rule says the core and its tools must be included; only extras may download. Fix: bundle Python and wheels in the setup, or ship an offline package next to the online one.
- **B3. The app's Stop is a hard kill that can leave input held.** `stop_run()` calls `terminate()` (`freedive_app.pyw` lines 844-848). The client releases held keys and mouse buttons on `release_input`/`Drop` (`runner.rs` lines 302-310), which does not run on a hard kill. A held mouse button from a drag step can stay down. Fix: ask the client to stop and release first (stdin frame or window message), wait, then kill. Our wrapper must not treat Stop as a guaranteed clean release until this is fixed.

### Major

- **M1. Real mouse/keyboard mode has never run through the Windows binary.** `freedive-windows` refuses `--mode drive` (`clients/windows/README.md` lines 59-61). Real-desktop evidence is one Windows 11 Pro run of `e2e_windows.rs` (lines 95-105) and a backend-level holds test; background mode against real apps, multi-monitor, non-100% scaling and a real model are listed as not run (lines 111-113). Windows 10 Home is untested.
- **M2. The test suites could not run on this PC.** No pytest, no pinned packages (23 of 71 brain modules fail to import), no Rust, no Swift, no `make`. Only syntax, import, JSON, CLI help, gate pins, release_files and PowerShell parse ran. Proof of behavior rests on the repo's CI definitions, not on a run here.
- **M3. Speed claims are not backed by tests on Windows.** README claims 20 ms OCR frames, half-second instant commands and speech, 0.14-0.3 s click wait, and 0.55-1.2 s click wait, plus 2 s and 4 s review wait in different places (README lines 190 and 302; site i18n lines 74 and 255); `benchmarks/speed-*.json` are from an Apple M1 Pro with simulated latencies. There is no claim or measurement of screenshots per second.
- **M4. Screen locked has no handling and no test.** The client only reports "capture: Windows.Graphics.Capture sent no frame" (`capture.rs` line 201); the run then errors or times out. `tools/bench/README.md` says a locked screen stops the benchmark; that check is in the benchmark script, not in the client.
- **M5. App failure paths have no automated test.** The Windows CI job only starts the app, waits for `data/dev-url.txt`, then kills it (`windows-installer.yml` lines 121-130). Missing Edge, slow brain, missing client, port busy, second instance and `/api/stop` are not covered.
- **M6. Cleanup after a real run or kill is untested on Windows.** The job object (`winapi.py` lines 293-302), mutex (lines 316-321) and hook-thread exit (`monitor.rs` lines 136-143) are code and fakes; no test checks process trees or OS input state after the app or client is killed.

### Minor

- **m1. `scripts/ci/gate.py workflows` fails with 19 problems** (18 actions on tags like `actions/checkout@v4`, job `release` without `timeout-minutes`), and `leaks`/`conflicts` cannot run because this copy has no `.git`.
- **m2. Stale metadata:** `pyproject.toml` line 4 still describes "for macOS, with an experimental Windows CLI", while the README and the installer target Windows 10/11.
- **m3. Python 3.15 is untested.** Default `python` here is 3.15.2; `local-stt` and `shield` pins are limited to 3.12-3.13; the installer uses 3.12, so the shipped path is fine but a source install on 3.15 is not covered.
- **m4. `freedive/tests` is not in `testpaths`** (`pyproject.toml` `[tool.pytest.ini_options]`), so `make ci-python` skips the 94 app tests; only `windows-installer.yml` lines 61-66 runs them.
- **m5. Install tests cover only the shell installer** (`tests/test_install_script.py`: macOS DMG and Linux AppImage, 12 tests, skipped where `sh` or `hdiutil` is missing). Nothing tests `install.ps1`, `setup.ps1` or `FreeDive.iss` except the CI runner workflow.

### Note

- **n1. Speed data provenance:** all 8 `benchmarks/speed-*.json` name "Apple M1 Pro, Darwin 25.6.0, Python 3.11.11" and simulated latencies; `benchmarks/windows-tasks-2026-12-17.md` gives medians but no OS build and no run files next to it.
- **n2. Protocol schema parses cleanly:** 41 `$defs`, 43 examples, `$id urn:freedive:protocol:v1`; examples were not validated because `jsonschema` is absent.
- **n3. Syntax checks clean:** 296 Python files parse with 3.12 and 3.15; 5 PowerShell scripts parse with 0 errors.
- **n4. Snapshot, not a clone:** no `.git`, so commit history, gitleaks and the leak/conflict scans were not available; `make` is absent so `ci/test_tools.sh` could not run.
- **n5. Counts by kind:** 1,303 Python test functions in `tests/` (150 files) + 94 in `freedive/tests/` (8 files) = 1,397; 183 Rust `#[test]` (1 ignored); about 450 Swift test declarations in 59 files (grep); 34 benchmark tasks (27 HTML pages); 43 protocol examples.

## 8. Count by rank, commands that ran clean, what an embedded test must prove

### Count by rank

| Rank | Count |
| --- | --- |
| Blocker | 3 |
| Major | 6 |
| Minor | 5 |
| Note | 5 |
| Total | 19 |

### Exact commands that ran clean (exit 0)

```
cd the FreeDive source folder   (all with PYTHONDONTWRITEBYTECODE=1, python = 3.15.2 unless noted)
python -B - <<'EOF'   # ast.parse over all 296 .py files (3.15.2 and 3.12) -> 0 errors
python -B /e/Bubba/logs/tmp-audit/scan.py   # inventory -> 158 files, 1397 test functions
PYTHONPATH=src python -B -c "<pkgutil import scan>"   # 71 modules, 48 OK, 23 missing-dep
PYTHONPATH=freedive/app python -B -c "import freedive_core, instant, routines, numbered, i18n, bar"   # all OK
PYTHONPATH=src python -B -m freedive.cli --help
PYTHONPATH=src python -B -m freedive.cli run --help
PYTHONPATH=src python -B -m freedive.cli bench --help
python -B scripts/ci/gate.py pins          # pins: ok
python -B scripts/ci/release_files.py <tmp>/rel   # release files: ok
python -B - <<'EOF'   # json.loads protocol/freedive-protocol.v1.json -> 41 defs, 43 examples
powershell.exe -NoProfile -ExecutionPolicy Bypass -File logs/tmp-audit/parse.ps1   # 5 ps1, 0 parse errors
```

Commands that ran and reported a failure (kept for the record): `python -B -m pytest --version` (no module pytest), `python -B scripts/ci/gate.py workflows` (19 problems, exit 1), `gate.py leaks` and `gate.py conflicts` (no `.git`, exit 1), `sh scripts/ci/test_tools.sh` (`make` not found, exit 127), `python -B tools/bench/check_pages.py` (no module playwright, exit 1).

### What an embedded test must prove

1. With the toggle off, our chat sends nothing to FreeDive and starts no process.
2. With the toggle on, our wrapper finds the running app through its port file and dev URL, keeps the token out of logs and pages, and never starts a second instance.
3. Start sends a task, gets a run id, and stops accepting a second start until the first ends.
4. Screenshot: the bytes from `/api/shot` reach the page unchanged, and a missing picture gives a plain message.
5. Click: one planned click in the fake client log, one result back, and zero real input calls in our test process.
6. Approval: an ask blocks the run; only an explicit yes approves; no, timeout or a forged id does not; the run never goes on while waiting.
7. Kill switch: Stop ends the run, the process tree is gone, the `released:` line is shown, the token is cleared, and the toggle goes off only after the stop is confirmed.
8. Failure: missing Edge, slow or dead brain, busy port, dropped connection and crash mid-run each turn the toggle off with a plain sentence and leave no process behind.
