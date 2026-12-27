# Do-Not-Touch List

Part: Computer Use. Folder: `85 Computer Use\`.

This note explains the built-in do-not-touch list that ships inside BubbaAI (pass 110b for Windows, pass 110c for Linux and macOS): what it protects, how a refusal works, how the owner adds their own entries, and what the tests prove. Related: [[Computer Use Scope and Stop]], [[FreeDive Computer Use]], [[Settings]], [[Words List]].

## Words used here

- **Do-not-touch list:** a list of places, commands and windows that BubbaAI must refuse to touch. Here it has two parts: a built-in default list that ships with the app and the owner's own list.
- **Default rule:** one built-in entry with a fixed ID such as `DEF-SYS32` (a protected path), `SHP-POWER` (a blocked command) or `WIN-REGEDIT` (a blocked window). A default rule cannot be removed, weakened or turned off, in Settings or by the AI's file tools.
- **Owner entry:** one line the owner adds in Settings or by hand in their own file. It can only add protection; it can never allow something the default list blocks.
- **Rule ID:** the short code named in a refusal message, for example `DEF-SYS32`, so the owner can see why the action stopped.
- **Guard:** the code that checks every action before it is sent to Windows or the helper. The guard is `scripts/do_not_touch.py`.
- **Resolved path:** the real full path after expanding short 8.3 names, trailing dots and spaces, links, junctions and namespace prefixes such as `\\?\`. The refusal message shows this path.

## Where the two lists live

- **Built-in defaults (Windows):** `config/computer-scope-defaults.json`. It ships with the app and holds the rule IDs, targets, plain reasons and safety settings. It is protected by `DEF-APP` so the Coding tools cannot change or delete it.
- **Built-in defaults (Linux and macOS):** `config/computer-scope-defaults-linux-macos.json`. It ships beside the Windows file with 128 entries: 12 shared (`SHR-*`, `os: "both"`), 65 Linux (`L-*`) and 51 macOS (`M-*`). Each entry has `id`, `os`, `kind`, `match`, `risk`, `mode`, `why` and `sources`; modes are `BLOCK-ALL`, `BLOCK-CHANGE` or `WARN`, and risks are `critical`, `high` or `medium`. The guard picks the list by the running OS: Windows uses the Windows file, Linux uses the shared plus `L-*` rules, and macOS uses the shared plus `M-*` rules. It is also protected by `DEF-APP` and kept out of the Settings edit catalog.
- **Owner list:** `config/computer-scope.json`. It ships empty with these lists: `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes` and `windowsBoth`. It is also protected by `DEF-APP`.
- **Union, stricter wins:** the guard loads both files at run time and treats them as one list. If a path is blocked by either list, it is blocked. There are no allow entries.
- **Fresh install:** the defaults are always on. With an empty owner file, the app still refuses to delete system files, format a disk or shut the PC down.
- **Fail closed:** if the defaults file is missing, unreadable or invalid, the guard blocks with `DEF-APP` instead of letting actions through. A malformed owner entry is ignored with a clear error and the default rules still apply.

## What the defaults protect

### Paths (33 rule IDs)

Every rule ID from the research spec is present: `DEF-WIN`, `DEF-SYS32`, `DEF-SYSWOW64`, `DEF-WINSXS`, `DEF-WIN-ALL`, `DEF-DRIVERS`, `DEF-CONFIG`, `DEF-REDIRECT`, `DEF-PROGFILES`, `DEF-PROGFILES86`, `DEF-PROGDATA`, `DEF-APP`, `DEF-ROOT`, `DEF-BOOT`, `DEF-ESP`, `DEF-RECOVERY`, `DEF-WINOLD`, `DEF-SVI`, `DEF-RECYCLE`, `DEF-RECOVERED`, `DEF-HIVES`, `DEF-USER-HIVES`, `DEF-PROFILE`, `DEF-PAGEFILE`, `DEF-SWAPFILE`, `DEF-HIBERFIL`, `DEF-DEFENDER`, `DEF-SECURITY-APP`, `DEF-AV-NAME`, `DEF-USER-DATA`, `DEF-APPDATA`, `DEF-ONEDRIVE` and `DEF-EXTRA`.

The guard builds these paths from real Windows locations (SystemRoot, Program Files, ProgramData, known folders and fixed volumes), never from a fixed drive letter. Each fixed volume gets its own root and system folder rules. Extra safety rule IDs beyond the spec are `DEF-UNC`, `DEF-ADS`, `DEF-DEVICE`, `DEF-GLOBALROOT` and `DEF-EVASION`.

### Path matching (evasion protection)

- Case-insensitive matching (`SYSTEM32` is the same as `System32`).
- Long names, short 8.3 names, trailing dots and spaces, and long paths.
- Namespace prefixes `\\?\`, `\\.\`, `\\?\UNC\` and `\\?\GLOBALROOT\`.
- Junction and symlink resolution: a link that points at a protected folder is blocked by its real target.
- Volume and EFI system partition lookup; every fixed volume is covered. UNC paths are blocked by default.
- Alternate data streams (a name with a colon after the file name) and reserved device names are blocked.
- Whole-name path boundary: the Windows folder rule matches the Windows folder and its contents, not a sibling folder whose name starts with the same letters.
- Redirected known folders and personal folders are protected for any user profile, while the profile root itself stays usable for project folders.
- On doubt, the guard fails closed.

### Shell commands (14 rule IDs)

`SHP-DEL-REC`, `SHP-DEL-WILD`, `SHP-DISK-FORMAT`, `SHP-DISK-WIPE`, `SHP-REG-DEL`, `SHP-REG-WRITE`, `SHP-SVC-STOP`, `SHP-POWER`, `SHP-OWN`, `SHP-BOOT`, `SHP-SEC-OFF`, `SHP-LOG-CLR`, `SHP-KILL-SYS` and `SHP-SHELL-HIDE`.

Before checking, the guard runs a 12-step normalisation: it unwraps `cmd /c` and `powershell -Command`, refuses encoded or hidden commands, expands environment variables, splits compound commands on `&`, `&&`, `||`, `|`, `;` and newlines, strips trailing dots and spaces, expands 8.3 names, strips namespaces, resolves links, expands wildcards, checks path arguments and fails closed on an unknown variable. The check runs before the command executes.

### Windows, hotkeys and clipboard (11 rule IDs)

`WIN-TASKMGR`, `WIN-REGEDIT`, `WIN-DISKMGMT`, `WIN-CMD`, `WIN-PS`, `WIN-SECURITY`, `WIN-UAC`, `WIN-APP` and `WIN-ELEVATED` match by process name or path and process ID, with the window title used only as an extra trigger where safe, never alone for the main process rules. `WIN-HOTKEY` blocks dangerous hotkeys such as `Win` key combinations and `Alt+F4`; `WIN-CLIPBOARD` blocks clipboard paste or drag-and-drop into a protected window.

## Linux and macOS rules (pass 110c)

- **Counts:** 128 shipped entries: 12 shared, 65 Linux, 51 macOS. By kind: 80 command, 46 path, 2 process. By mode: 121 `BLOCK-ALL` and 7 `WARN`. By risk: 108 critical, 19 high, 1 medium. Loaded on Linux: 77 shipped rules plus 2 safety rules (`DEF-APP`, `DEF-EVASION`); loaded on macOS: 63 shipped rules plus 2 safety rules. Rules are used exactly as researched: no rule is dropped, renamed, re-moded or softened.
- **Precedence:** `BLOCK-ALL` over `BLOCK-CHANGE` over `WARN` over allow; within one mode the most specific match wins. Any protected part of a compound or recursive command blocks the whole command before it starts.
- **Paths:** relative paths, repeated slashes, `.` and `..` are resolved; `~` and `$HOME` expand only to the real current user's home. Both the raw path and the resolved link target are checked, and device and inode are compared when the paths exist. Linux `/bin`, `/sbin`, `/lib` and `/lib64` are checked as both the alias and `/usr/...`; macOS `/etc`, `/tmp` and `/var` are checked as both the alias and `/private/...`; `/System/Volumes/Data/...` is also checked without the Data prefix. macOS paths compare case-insensitively; Linux paths stay case-sensitive.
- **Commands:** parsed, not string-matched. Arguments are tokenised, variables expanded and wrappers unwrapped: `sudo`, `doas`, `su -c`, `env`, `nohup`, `timeout`, `xargs`, `sh -c`, `bash -c`, `eval`, `find -exec` and `find -delete`, `python -c`, `perl -e`, `osascript`, BusyBox, absolute paths and aliases. A blocked action behind any wrapper stays blocked. Wildcards and an empty variable are checked before a protected root can expand, for example `rm -rf $DIR/*`.
- **Secrets:** secret-bearing files are blocked for reading and copying too; the refusal log redacts password, token, secret, passphrase, bearer and `curl -u` values.
- **System binaries:** approved binaries such as `/usr/bin/python3`, `/usr/bin/git` and `/usr/bin/diskutil` still run through the command path, but they do not get direct file-tool access to a protected tree and cannot bypass a blocked command.
- **WARN rules:** report `warn` and `needs_confirmation`, show the exact path or command and wait for the owner's fresh yes to that exact action; a general yes does not count.
- **Owner entries on Linux and macOS:** `paths` accept full POSIX paths (`/folder/file`) or `~/file`; relative and malformed entries are ignored with a clear error; `pathPatterns`, `windows`, `processes` and `windowsBoth` also apply. There are still no allow entries.
- **Settings:** the Do-not-touch card shows the rules for the running OS with ID, plain reason, sample targets, mode and risk, plus a line that names the active list (for example `Active list: Linux rules from config/computer-scope-defaults-linux-macos.json (12 shared rules plus the Linux rules)`).
- **One rule tension kept as researched:** macOS `M-19` protects `/Users/**` with `BLOCK-ALL`, which also covers the current user's home, so the `WARN` home rules `M-20` and `M-21` are dominated by `M-19` under `/Users` because the strictest rule wins.
- **Tests:** `scripts/do_not_touch_test.py` 32/32 (21 Windows checks plus 11 Linux and macOS checks run as data with the OS name passed in; nothing skipped). Report: `GamePlan/110c-do-not-touch-linux-macos.md`.

## What a refusal looks like

1. The guard checks at the earliest point: before FreeDive dispatch, before Keep, before Coding opens or changes a file, and in the Settings scope view.
2. Nothing is sent to Windows or to the helper. A refused click sends no click; a refused command never starts.
3. The page shows a clear message naming the rule and the resolved path or window, for example `Blocked by Do-Not-Touch rule DEF-SYS32: ... Resolved path: ...`.
4. There is no "Continue anyway" button and no suggestion of another command that does the same thing.
5. The guard appends one JSON line to its refusal log with these fields: `time`, `feature`, `action`, `requested_target`, `normalised_target`, `resolved_target`, `rule_id`, `rule_source`, `decision`, `reason_shown`, `window_or_process`, `user_account` and `command_text`. Secrets in command text are redacted. The log is append-only; one refusal makes one row.

## Owner entries in Settings

The **05 Settings** page has a **Do-not-touch list** card. It shows every default rule read-only with its rule ID, category, plain reason and sample targets. There is no control to edit, remove or disable a default rule.

Below the list, the owner can add entries: a full path, a folder name on any fixed drive, a folder name pattern, window title text, a process name or path, a folder name or a drive. Owner entries appear in a separate list with a Remove button for owner rows only. A bad entry is refused with a plain sentence and never weakens a default.

By hand, the owner can also edit `config/computer-scope.json`; allowed keys are `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes` and `windowsBoth`. Keys such as `allow` or `exceptions` are rejected with a clear error; there are no allow entries.

## Tests and logs

- `scripts/do_not_touch_test.py` (32/32 checks, light: temp folders only, no model, no GPU, no real screen or input). Logs: `logs/pass110b-do-not-touch-test.txt` and `.json`.
- `GamePlan/110b-do-not-touch-defaults.md` is the Windows pass report: rule counts, every test result, spec tensions and what could not be confirmed.
- `GamePlan/110c-do-not-touch-linux-macos.md` is the Linux and macOS pass report: the 128 shipped rules, rule and test counts, the spec tension kept as researched, and the by-hand steps.
- All earlier light suites stay green; see the report table.

## Links

[[Computer Use Scope and Stop]] · [[FreeDive Computer Use]] · [[Settings]] · [[Words List]] · [[Index]] · [[Start Here]]
