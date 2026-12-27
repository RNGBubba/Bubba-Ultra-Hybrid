# Pass 104b: FreeDive runtime ready to run offline

Date: 2026-12-27. HEAD at start: `f18d4da` (Pass 105). Feature stays optional and OFF by default. No model load, no GPU work, no real screenshot, no mouse move, no FreeDive window. Internet was used only for the download step. Backup taken first: `backups/slot1/2026-12-27`, 19741773 bytes, 393 files, RESULT: PASS (`logs/backup-*.txt`).

## 1. What was added

- **Wheels:** `tools/freedive/vendor/wheels/` holds 35 wheels for Python 3.12 / win_amd64 (cp312 or `abi3` or pure Python): the 34 pins from `tools/freedive/vendor/requirements-freedive.txt` plus `pywin32-312-cp312-cp312-win_amd64.whl`, which pip pulls as a dependency of `mcp==1.30.0` on Windows. Downloaded with `pip download --only-binary=:all: --python-version 3.12 --platform win_amd64 --implementation cp`. No source archives. No pin is missing.
- **Pin fix, recorded plainly:** the vendored `requirements-freedive.txt` had `pyjwt==15.1.1`, which does not exist on PyPI (PyJWT versions go up to 2.15.1). FreeDive's own `pyproject.toml` pins `pyjwt==2.15.1`, so the vendored requirement was corrected to `2.15.1` (same as upstream). That is the only pin changed.
- **Python:** `tools/freedive/vendor/python/` holds the official embeddable Python 3.12.10 for Windows x86_64 from `https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip` (SHA-256 `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3`). Its `LICENSE.txt` is copied to `LICENSES/Python-3.12.10-LICENSE.txt` (702 lines, SHA-256 `e502c6b880ff58d614901495a9009c136539cd0b1e2a2abb8fc00b934c203419`).
- **Working environment:** `tools/freedive/vendor/venv/` is the embeddable Python plus the pinned wheels installed into `venv/Lib/site-packages` with `--no-index --find-links wheels --only-binary=:all: --python-version 3.12 --platform win_amd64`. `venv/python312._pth` adds `Lib\site-packages` and `..\..\src`. `venv/runtime-ready.json` records the ready state. `config/freedive.json` `pythonExe` now points at `tools/freedive/vendor/venv/python.exe`.
- **Offline install scripts:** `tools/freedive/vendor/install-offline.cmd` and `install-offline.sh` rebuild `vendor/venv` (or a target folder given as the first argument) with no internet (`PIP_NO_INDEX=1`, `--no-index`), keeping `TMP`, `TEMP` and `PIP_CACHE_DIR` inside `vendor/` and writing `runtime-ready.json`.
- **`/health` runtime gate:** `scripts/freedive_service.py` `runtime_ready` (line 172) is true only when the venv Python and helper and source exist, the browser setting resolves (`browser_path`, line 160: `browserPath` first, then `browserCandidates`), and a subprocess under that venv imports FreeDive's 7 modules. `/health` now also reports `browser_path`; version string `pass104b`. Cached 3 s.
- **Helper self-check:** new op `"selfcheck"` in `scripts/freedive_helper.py` (`Runtime.selfcheck`, line 173): imports the 7 modules, detects the browser from `FREEDIVE_BROWSER_PATH` / `FREEDIVE_BROWSER_CANDIDATES`, checks all data paths are inside `FREEDIVE_DATA_DIR`, returns a clear note that it takes no screenshot, no input and no window. The helper also adds `FREEDIVE_SRC_DIR` to `sys.path` when set, because an embeddable Python with a `._pth` file ignores `PYTHONPATH`; the service sets that variable in `_env`.
- **Bridge:** `scripts/freedive_bridge.py` also checks the resolved browser path in `runtime_ready` (`_resolve_browser`).
- **Test:** `scripts/freedive_runtime_test.py` (8 checks, log `logs/pass104b-freedive-runtime-test.txt` / `.json`).
- **Docs and licences:** `NOTICE` gains "FreeDive vendored runtime (Python and pinned libraries)" with the Python PSF licence copy and the wheel licence list from wheel metadata; `LICENSES/README.md` gains the Python row; `MODEL-LICENCES.md` notes the runtime is libraries, not models; `README.md` gains one line (72 lines); `tools/freedive/vendor/README.md` rewritten for the new layout; vault note updated.

## 2. No writes to the system-drive user profile

`TMP`, `TEMP`, `PIP_CACHE_DIR` and the pip download target for the download step were set under `E:\Bubba\tools\freedive\vendor`. Proof after download and unzip: `find /c/Users -iname "*freedive*"` showed only one old shortcut `AppData/Roaming/Microsoft/Windows/Recent/freedive-main.zip.lnk` (from the source archive before this pass); `~/.cache/pip` did not exist. One early `pip index versions pyjwt` check ran before the environment block was set and created `AppData/Local/pip/cache/selfcheck` at 03:18; that folder was removed and the cache now holds only the old pre-pass entries (last changed Dec 6). Nothing else was written under the user profile. `freedive_runtime_test` check 7 also compares the known profile paths and top-level FreeDive names before and after: unchanged (`profile_same=True`), and the helper env vars all point inside `data/freedive` (`env_inside=True`).

## 3. Checks and real numbers

All light suites run 2026-12-27 with no model load and no GPU work. `finetune_bench_test.py` and `phase8_smoke.py` stay deferred (live stack up).

| Suite | Result |
| --- | --- |
| `coding_chat_test` | 112/112 PASS |
| `coding_workspace_test` | 119/119 PASS |
| `coding_mission_test` | 46/46 PASS |
| `website_theme_test` | 35/35 PASS |
| `website_commands_test` | 46/46 PASS |
| `website_history_test` | 44/44 PASS |
| `website_agents_test` | 22/22 PASS |
| `website_usage_test` | 28/28 PASS |
| `website_settings_test` | 27/27 PASS |
| `freedive_test` | 14/14 PASS, 1.64 s |
| `freedive_runtime_test` | 8/8 PASS, 11.46 s |
| `phase8_logic_check` | PASS |
| `phase9_service_guard_test` | PASS, 190/190 checks true |
| `phase2_vault_check` | PASS (vault notes 53, public files scanned 410, log refs 1809, 0 missing, 0 forbidden name hits, 0 drive-rule hits, 0 control-character hits) |
| `launcher_check` | 27/27 PASS |
| `py_compile scripts/*.py` | exit 0 |
| `node --check website/app.js` and `website/theme-boot.js` | exit 0 |

`freedive_runtime_test` checks: wheels present and pinned (pins 34, wheels 35, missing none); embeddable Python 3.12.10 and venv; offline install works in a temp folder under `data/freedive/tmp` with a dead index URL; `/health` false for missing runtime, false for missing browser path, true when both work, and true on the real config (browser resolved on this PC: the installed Brave browser found from `browserCandidates`); helper self-check imports 7 modules, lists the browser, 0 shots written; data paths inside `data/freedive`; nothing left under the user profile. A first run of the guard suite failed because `scripts/freedive_runtime_test.py` had the literal system-drive path text in its docstring, which the vault drive-rule check forbids in public files; the wording was changed to "system-drive user profile" and both suites passed.

## 4. Size of the vendored set

Measured after removing pip cache and download temp files (empty `vendor/tmp` and `vendor/pip-cache` stay for future offline rebuilds):

| Folder | Bytes | Files |
| --- | --- | --- |
| `vendor/python` (embeddable 3.12.10) | 22501299 | 35 |
| `vendor/wheels` (35 wheels) | 23296636 | 35 |
| `vendor/venv` (Python + installed packages) | 99824415 | 3303 |
| **Total `vendor/`** | **145628874** (~139 MiB) | 3373 |

Largest wheels: Pillow 7272166, pywin32 6914841, cryptography 3968981, pydantic-core 2269672. Possible later trims (not done now; the shipped set must stay working): `venv` duplicates the embeddable Python files; the helper imports only FreeDive's capture/act/commands/clock modules, so wheels used only by the MCP server, HTTP client, WebSocket server or Windows COM (for example `mcp`, `uvicorn`, `starlette`, `httpx`, `websockets`, `cryptography`, `pywin32`) could be dropped if a later pass confirms the helper still imports and the service still runs; the 23 MB `wheels/` folder is only needed for offline rebuilds. Optional `shield` (winrt OCR), `local-stt` (onnxruntime/onnx-asr) and `voice` extras were not vendored.

## 5. What is still missing by name

- Real mouse, keyboard, screenshot and FreeDive window test: the 14 manual steps in `GamePlan/104-manual-checklist.md` (now steps 2 to 14 need a person; step 1 is done here). No real screenshot was taken and no input was sent in this pass.
- Optional FreeDive extras are not vendored: `winrt-*` packages for the privacy shield (`FREEDIVE_SHIELD=1` reports shield unavailable without them), `onnxruntime` / `onnx-asr` and the speech model files for local voice, and `sounddevice` for the microphone. The helper does not need them for capture and input.
- FreeDive's own planner/provider (`freedive_task`) and the orchestrator hook remain reserved for a later pass.
- Full `finetune_bench_test.py` and `phase8_smoke.py` remain deferred while the stack is live.

## 6. Exact remaining steps for MrBubba with the real mouse

From `GamePlan/104-manual-checklist.md`, steps 2 to 14. In short: start `Start-Bubba.cmd`; confirm `http://127.0.0.1:8090/health` shows `runtime_ready: true`; open `http://127.0.0.1:8089`; check the toggle starts `FreeDive: OFF` and a screenshot request refuses; turn on with the consent box (every time) and check the banner and `Stop now`; ask for a real screenshot and compare with the screen; test click refusal without whole-screen consent; test one real click with whole-screen consent and a deny-list refusal; test approval `ask` Keep/Undo and the Change log row; test `Stop now`, Esc twice (one Esc does nothing), mouse-move stop in Whole screen, and Esc twice over an administrator window; search the system-drive user folder for any `freedive` folder and confirm `data/freedive` holds helper files and shots.
