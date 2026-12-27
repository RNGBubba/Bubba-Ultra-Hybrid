# Pass 110b — Built-in do-not-touch default list

Date: 2026-12-27. Status: built and tested; local commit only, not pushed.

## What was built

BubbaAI now ships a built-in do-not-touch list so the app refuses to delete Windows system files, format a disk, shut the PC down or click protected system windows. The rules ship inside the app and cannot be removed, weakened or edited by the AI file tools. The owner's own list stays additive and ships empty. There are no allow entries.

1. **Shipped defaults:** `config/computer-scope-defaults.json` holds the rule metadata and reasons. `config/computer-scope.json` stays the owner file, shipped empty, and gained two empty lists (`pathPatterns`, `processes`) beside `drives`, `folders`, `paths`, `windows` and `windowsBoth`.
2. **Guard module:** `scripts/do_not_touch.py` (`DoNotTouchGuard`) merges shipped defaults and owner entries as a union, with the stricter result winning. Paths are built from real Windows locations (SystemRoot, Program Files, ProgramData, known folders, fixed volumes) through environment values and Windows API calls; no drive letter is hard-coded in the guard or defaults file. Every fixed volume gets its own root and system folder rules. Owner entries that are malformed, unknown, too long or ask for allow/exceptions are ignored with a clear error and defaults still apply; missing or unreadable defaults fail closed with `DEF-APP`.
3. **Path matching:** case-insensitive, absolute, long names, short 8.3 names, trailing dots and spaces, `\\?\`, `\\.\`, `\\?\UNC\`, `\\?\GLOBALROOT\`, junction and symlink resolution, volume/ESP resolution, alternate data streams, reserved device names, UNC blocked by default, known-folder redirection patterns for any user profile, and whole-name boundary matching (`Windows` does not match `Windows.old` or `WindowsApps`). Non-existing user profile folders under `Users` are protected by pattern rules too.
4. **Shell command rules:** 12-step normalisation unwraps `cmd /c` and `powershell -Command`, refuses encoded or hidden commands, expands environment variables, splits on `&`, `&&`, `||`, `|`, `;` and newlines, strips trailing dots and spaces, expands 8.3 names, strips Windows namespace prefixes, resolves links, expands wildcards, checks path arguments and fails closed on unknown variables. Runs before any command executes.
5. **Window, hotkey and clipboard rules:** match by process name/path and PID, with title used only as an extra trigger where safe, never title alone for the main process rules. Owner entries can add window title text, process name or path, and title+process pairs. Dangerous hotkeys (`Win+...`, `Alt+F4`, and similar) and clipboard paste or drag-and-drop into a protected window are blocked.
6. **Refusal behaviour:** the check runs before anything is sent to Windows or the helper. Each refusal appends one JSON line to the guard log (`data/safety/do-not-touch-log.jsonl` for Coding; `data/freedive/safety/do-not-touch-log.jsonl` for FreeDive) with all fields: `time`, `feature`, `action`, `requested_target`, `normalised_target`, `resolved_target`, `rule_id`, `rule_source`, `decision`, `reason_shown`, `window_or_process`, `user_account`, `command_text` (secrets redacted). The message names the rule and resolved path or window and carries no "Continue anyway" control and no alternate-command suggestion.
7. **Wiring:** `scripts/freedive_bridge.py` checks the current window (title, process, PID, exe path, elevated) and targets before every dispatch and before Keep; failed guard checks fail closed. `scripts/freedive_helper.py`, `scripts/freedive_service.py` and `scripts/freedive_fake_helper.py` pass through process, PID and elevation. `scripts/coding_workspace.py` checks project roots, file paths and create/rename targets. `scripts/website_settings.py` keeps the defaults file out of the edit catalog (`SKIP_FILES`), adds plain labels/help and validates owner `pathPatterns` and `processes`, drives, folders and paths.
8. **Settings page:** a new Do-not-touch list card (`#settings-scope`) shows every default rule read-only with rule ID, category, plain reason and sample targets. The owner can add a full path, folder name pattern, window title text, process name/path, folder name or drive, and remove an owner entry. No control can disable or edit a default rule.

## Rule counts

- Path rules: **33** — every spec ID from `DEF-WIN` through `DEF-EXTRA` (all 33 listed in the defaults JSON and in `default_rules()`). `DEF-REDIRECT` builds concrete rules when a redirected system folder exists; the ID is always listed. Extra safety rules beyond the spec IDs: `DEF-UNC`, `DEF-ADS`, `DEF-DEVICE`, `DEF-GLOBALROOT`, `DEF-EVASION`.
- Command rules: **14** — `SHP-DEL-REC`, `SHP-DEL-WILD`, `SHP-DISK-FORMAT`, `SHP-DISK-WIPE`, `SHP-REG-DEL`, `SHP-REG-WRITE`, `SHP-SVC-STOP`, `SHP-POWER`, `SHP-OWN`, `SHP-BOOT`, `SHP-SEC-OFF`, `SHP-LOG-CLR`, `SHP-KILL-SYS`, `SHP-SHELL-HIDE`.
- Window rules: **11** — `WIN-TASKMGR`, `WIN-REGEDIT`, `WIN-DISKMGMT`, `WIN-CMD`, `WIN-PS`, `WIN-SECURITY`, `WIN-UAC`, `WIN-APP`, `WIN-ELEVATED`, plus `WIN-HOTKEY` and `WIN-CLIPBOARD`.
- Owner-added rules use `OWNER-DRIVE-n`, `OWNER-FOLDER-n`, `OWNER-PATH-n`, `OWNER-PATTERN-n`, `OWNER-WINDOW-n`, `OWNER-PROCESS-n`, `OWNER-WINDOW-BOTH-n`.
- Loaded guard on this PC: 154 concrete rules; Settings read-only view: 63 rows (one per default rule ID, including hotkey/clipboard and safety extras).

## Spec notes and tensions

- `DEF-APP` protects the guard files (`config/computer-scope-defaults.json`, `config/computer-scope.json`, `scripts/do_not_touch.py`, the guard log and private policy paths) rather than the whole repository. The task's test requires a normal project folder inside the repository to stay allowed, so a whole-repository block would contradict that requirement. Recorded here because the spec text can be read either way.
- The spec protects `Users` as a standard root folder and also says the profile root itself must not be blocked as a whole so Coding can work in a user profile project folder. The implementation protects personal folders and app data under any profile by pattern instead of blocking the whole `Users` tree. Both requirements are kept.
- `DEF-REDIRECT` is conditional on a redirected system folder existing on the machine; its rule ID is always present. `DEF-ESP` relies on real mounted EFI system partitions via volume lookup; none may exist on a given PC.
- Existing owner-list-only methods (`denied()`, `scope_state().loaded`, `deny_text()`) keep their old meaning so earlier tests (`no_hardcoded_pc_test`, `computer_use_extras_test`, `freedive_test`) stay green; the new default guard runs in dispatch, Keep, Coding file actions and the scope view.

## Tests (all light: no model load, no GPU, temp folders only)

New suite `scripts/do_not_touch_test.py`: **21/21 PASS** (logs `logs/pass110b-do-not-touch-test.txt` and `.json`). It proves: fresh install with an empty owner file loads all rule IDs; delete of the System32 folder refused in plain, uppercase, 8.3, trailing-dot, trailing-space, `\\?\` and `\\.\` forms with a message naming rule and resolved path and no Continue anyway text; junction pointing at System32 refused; `Windows.old` refused, `WindowsApps` and project scratch allowed; user data, AppData, OneDrive, hives, Program Files, ProgramData, drivers, config, WinSxS, Defender, security app, antivirus folder name, Recovery, System Volume Information, Recycle Bin, Recovered/FOUND folders, `$WINDOWS.~BT`, Boot/EFI, volume root, pagefile/swapfile/hiberfil, UNC, ADS, device names and long paths refused; guard/defaults/owner files protected (`DEF-APP`); every fixed drive gets root and system folder rules; 23 blocked command forms refused (`rd /s /q`, `cmd /c del /s /q %SystemRoot%\System32`, `format`, `diskpart clean`, `shutdown /s`, `reg delete`, `reg add`, `sc stop`, `Stop-Service`, `takeown`, `icacls`, encoded and hidden PowerShell, `&&` compound, unknown variable, wildcard delete, `Remove-Item`, shadow copy delete, event log clear, task kill, `bcdedit`, firewall off); simple commands in a scratch folder allowed; window rules match process and PID, not title alone; owner window/process/both entries work; hotkey and clipboard paste blocked; refusal log one row per refusal with every field, append-only and redacted; owner path entry only adds; malformed owner entries and allow/exception keys ignored with clear errors and defaults still apply; real bridge + fake helper refuses a click on `regedit.exe` with `WIN-REGEDIT` and zero clicks and refuses opening System32 with zero helper opens, while a normal click still works; Settings shows defaults read-only and adds owner processes, refuses a bad drive, keeps the defaults file out of the edit catalog; shipped guard and defaults contain no hard-coded drive letter.

Existing suites run after the change (all green unless noted):

| Suite | Result |
| --- | --- |
| `freedive_test.py` | 14/14 PASS |
| `freedive_runtime_test.py` | 8/8 PASS |
| `computer_use_extras_test.py` | 18/18 PASS |
| `website_commands_test.py` | 46/46 PASS |
| `no_hardcoded_pc_test.py` | 4/4 PASS |
| `website_settings_test.py` | 27/27 PASS |
| `website_settings_v2_test.py` | 35/35 PASS |
| `browser_service_test.py` | 33/33 PASS |
| `website_mcp_test.py` | 27/27 PASS |
| `website_skills_test.py` | 22/22 PASS |
| `coding_chat_test.py` | 112/112 PASS |
| `coding_workspace_test.py` | 120/120 PASS |
| `website_data_check_test.py` | 6/6 PASS |
| `phase9_config_validate_test.py` | PASS |
| `launcher_check.py` | 27/27 PASS |
| `phase2_vault_check.py` | PASS after docs and line-ref update |
| `node --check website/app.js` | PASS |

One old report (`GamePlan/98-coding-workspace.md`) had 30 line references into `scripts/coding_workspace.py`; after the guard wiring shifted those lines, each reference was re-pointed to the same symbolic function name in the current file, as the GamePlan rule requires.

## Not confirmed

- No real mouse, real FreeDive runtime, model, GPU or real Windows destructive command was run. All refusals were tested with the guard directly and with the fake helper; the real helper was not exercised with the new process/pid/elevation fields.
- The Settings card was checked by endpoint and page/script markers, not by viewing the page in a browser; the owner should open Settings after restarting the website service and confirm the card layout.
- EFI partition matching, redirected known folders and volume-GUID path matching depend on what exists on the PC; the test proves the rules are loaded and path parsing is correct, not that an ESP exists on every machine.
- Real Windows security software installed under a non-standard program folder is matched by the spec's antivirus keyword list; a product whose folder and process names contain none of those keywords is not covered by `DEF-AV-NAME`.
