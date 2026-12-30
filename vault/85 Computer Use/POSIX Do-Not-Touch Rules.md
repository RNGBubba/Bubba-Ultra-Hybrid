# POSIX Do-Not-Touch Rules

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `85 Computer Use\`.

**POSIX** is the family of operating systems that follow the Unix standard, here Linux and macOS. The do-not-touch guard blocks paths, commands and processes that could damage the PC. On Linux and macOS it reads a separate shipped rules file and a separate matching engine. **BLOCK-ALL** refuses the action outright. **WARN** asks the user for a fresh yes to that exact action. Source: `scripts/do_not_touch_posix.py`, `scripts/do_not_touch.py`, `config/computer-scope-defaults-linux-macos.json`. Terms: [[Words - Training, Benchmarks, Safety and Release]].

Overview of the whole list: [[Do-Not-Touch List]]. Stop and consent rules: [[Computer Use Safety, Consent and Emergency Stop]].

## The shipped rules file

`config/computer-scope-defaults-linux-macos.json` holds 128 entries. Each entry has `id`, `os`, `kind`, `match`, `risk`, `mode`, `why` and `sources`.

| Split | Count | IDs |
| --- | ---: | --- |
| Shared by Linux and macOS | 12 | `SHR-01` to `SHR-12` |
| Linux only | 65 | `L-01` to `L-65` |
| macOS only | 51 | `M-01` to `M-51` |
| Kind: command / path / process | 80 / 46 / 2 | Mixed |
| Mode: `BLOCK-ALL` / `WARN` | 121 / 7 | The engine also defines `BLOCK-CHANGE`, but no shipped entry uses it. |
| Risk: critical / high / medium | 108 / 19 / 1 | Mixed |

`scripts/do_not_touch.py` picks the list by the running OS through `defaults_path_for()`. Windows keeps its own file unchanged. Linux loads the 12 shared plus 65 Linux rules (77 shipped). macOS loads the 12 shared plus 51 macOS rules (63 shipped). Each OS also adds two safety rules: `DEF-APP` protects the guard files, owner file and refusal log; `DEF-EVASION` blocks when a path cannot be checked safely.

| OS | Shipped rules | Safety rules | Total loaded |
| --- | ---: | ---: | ---: |
| Linux | 77 | 2 | 79 |
| macOS | 63 | 2 | 65 |

## Precedence and matching

1. **Precedence:** `BLOCK-ALL` wins over `BLOCK-CHANGE`, which wins over `WARN`, which wins over allow. Inside one mode the most specific pattern wins (longest literal match).
2. **Paths:** relative paths, repeated slashes, `.` and `..` are resolved. `~` and `$HOME` expand only to the real current user's home. Both the raw path and the resolved link target are checked.
3. **Aliases:** Linux `/bin`, `/sbin`, `/lib` and `/lib64` are checked as both the alias and `/usr/...`. macOS `/etc`, `/tmp` and `/var` are checked as both the alias and `/private/...`, and `/System/Volumes/Data/...` is also checked without the Data prefix.
4. **Case:** macOS paths compare case-insensitively. Linux paths stay case-sensitive.
5. **Commands:** the engine tokenises and parses the command instead of matching raw text. It unwraps `sudo`, `doas`, `su -c`, `env`, `nohup`, `timeout`, `xargs`, `sh -c`, `bash -c`, `eval`, `find -exec`, `find -delete`, `python -c`, `perl -e`, `osascript` and BusyBox. It expands variables and braces, checks wildcards, and blocks the whole compound command when any part touches a protected target.
6. **Scripts and secrets:** a script file run through a shell or interpreter is read and checked as commands. If it cannot be parsed, the command fails closed with `DEF-EVASION`. Secret-bearing files are blocked for reading and copying too, and refusal logs redact password, token, secret, passphrase and bearer values.
7. **System binaries:** approved binaries such as `python3`, `git` and `diskutil` still run, but they get no direct file-tool access to a protected tree and cannot bypass a blocked command.

## Worked refusal and allow examples

| Input | Result | Reason |
| --- | --- | --- |
| `rm -rf /` | Refused, `SHR-02`, critical, `BLOCK-ALL` | Wipes the root tree. |
| `mkfs.ext4 /dev/sdb1` | Refused, `SHR-01`, critical, `BLOCK-ALL` | Erases a disk or filesystem. |
| `sudo cat ~/.ssh/id_rsa` | Refused, `BLOCK-ALL` secret rule | Secret-bearing file read through a wrapper. |
| `cd <project folder> && python -B scripts/phase2_vault_check.py` | Allowed | Ordinary project work in the current user's home. |
| A `WARN` rule target | `warn: true`, `needs_confirmation: true` | Waits for a fresh yes to that exact action. |

Refusal messages name the rule ID, the resolved path or command, the risk, the mode and what would break. There is no bypass and no "Continue anyway". Each refusal appends one JSON line to the refusal log with secrets redacted.

## Differences from the Windows list

- **Counts:** the Windows file uses `path_rules`, `command_rules` and `window_rules` and holds 33 path, 14 command and 11 window/hotkey/clipboard rule IDs. The POSIX file is one flat `rules` list with `kind` values `command`, `path`, `process` and `hotkey`.
- **Aliases and case:** Linux merged `/usr` aliases and macOS `/private` aliases exist only on POSIX. Case sensitivity differs by OS.
- **Shell parsing:** the POSIX engine parses shell wrappers, brace expansion and script files. The Windows engine has its own 12-step command normalisation for `cmd` and PowerShell forms.
- **Home rules:** after the 110i and 110l passes, ordinary project work in the current user's home is allowed. Other users' homes, whole-home wipes, sensitive home folders (`.ssh`, `.gnupg`, `.aws`, `.config/gh`, browser profiles) and root's home stay blocked.
- **Owner file:** `config/computer-scope.json` stays empty in the repo and only adds protection. On POSIX, `paths` accept full POSIX paths or `~/` paths; relative or malformed entries are ignored with a clear error. There are no allow entries.
- **Settings:** the Do-not-touch card shows the rules for the running OS with ID, reason, sample targets, mode and risk, plus an active-list line in `#scope-active`.

## Tests and known gaps

`scripts/do_not_touch_test.py` runs the Linux and macOS cases as data with the OS name passed in, on Windows too, so nothing is skipped. It covers rule validation, alias handling, wrapper traps, owner entries, fail-closed defaults, WARN confirmation and ordinary project work. The run log is `logs/pass110b-do-not-touch-test.json`. Reports: `GamePlan/110c-do-not-touch-linux-macos.md` through `GamePlan/110l-guard-home-holes.md`.

Known gap: the symlink chain resolver on POSIX is implemented, but the Windows test host skips that branch. A real Linux or macOS host run is still needed to prove it end to end.

## Links

- Hub: [[Computer Use Scope and Stop]]
- Siblings: [[Do-Not-Touch List]], [[FreeDive Architecture and Setup]], [[FreeDive Orchestrator and Modes]], [[Computer Use Safety, Consent and Emergency Stop]], [[Computer Use API, UI and Testing]]
- Related: [[Settings]], [[FreeDive Computer Use]], [[Decision - Paths and Setup]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]
