# Do-Not-Touch List

Part: Computer Use. Folder: `85 Computer Use\`.

This note explains the built-in do-not-touch list that ships inside BubbaAI (pass 110b): what it protects, how a refusal works, how the owner adds their own entries, and what the tests prove. Related: [[Computer Use Scope and Stop]], [[FreeDive Computer Use]], [[Settings]], [[Words List]].

## Words used here

- **Do-not-touch list:** a list of places, commands and windows that BubbaAI must refuse to touch. Here it has two parts: a built-in default list that ships with the app and the owner's own list.
- **Default rule:** one built-in entry with a fixed ID such as `DEF-SYS32` (a protected path), `SHP-POWER` (a blocked command) or `WIN-REGEDIT` (a blocked window). A default rule cannot be removed, weakened or turned off, in Settings or by the AI's file tools.
- **Owner entry:** one line the owner adds in Settings or by hand in their own file. It can only add protection; it can never allow something the default list blocks.
- **Rule ID:** the short code named in a refusal message, for example `DEF-SYS32`, so the owner can see why the action stopped.
- **Guard:** the code that checks every action before it is sent to Windows or the helper. The guard is `scripts/do_not_touch.py`.
- **Resolved path:** the real full path after expanding short 8.3 names, trailing dots and spaces, links, junctions and namespace prefixes such as `\\?\`. The refusal message shows this path.

## Where the two lists live

- **Built-in defaults:** `config/computer-scope-defaults.json`. It ships with the app and holds the rule IDs, targets, plain reasons and safety settings. It is protected by `DEF-APP` so the Coding tools cannot change or delete it.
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

- `scripts/do_not_touch_test.py` (21/21 checks, light: temp folders only, no model, no GPU, no real screen or input). Logs: `logs/pass110b-do-not-touch-test.txt` and `.json`.
- `GamePlan/110b-do-not-touch-defaults.md` is the full pass report: rule counts, every test result, spec tensions and what could not be confirmed.
- All earlier light suites stay green; see the report table.

## Links

[[Computer Use Scope and Stop]] · [[FreeDive Computer Use]] · [[Settings]] · [[Words List]] · [[Index]] · [[Start Here]]
