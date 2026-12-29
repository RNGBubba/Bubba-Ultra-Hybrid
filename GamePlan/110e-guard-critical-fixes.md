# Pass 110e — close critical and high do-not-touch guard bypasses

Date: 2026-12-27. Repo `the project root`. Backup before edits:
`backups/slot1/2026-12-27/pass110e/` (backup rotated out in pass 127).

This pass fixes the critical and high FAILs from
`GamePlan/110d-guard-security-review.md` only. No rule ID, mode, risk or path was
removed or softened. Both defaults files are unchanged; the owner file stays
additive only. No new rules were needed: the engine now resolves effective targets
and fails closed on ambiguity.

## What changed

### `scripts/do_not_touch_posix.py`

- **Flag-order independent `rm` analysis.** A new `_rm_hits` step reads the delete
  verb flags in any order (`-fr`, `-r -f`, `--recursive --force`,
  `--no-preserve-root`, `--`), computes the final operand set, expands `~` and
  variables, resolves relative operands against the tracked working directory,
  normalises `..`, and refuses a recursive or forced delete of `/`, a direct
  child of `/`, a variable target that cannot be resolved (`DEF-EVASION`), or a
  path that matches a protected rule.
- **Glob resolution against protected paths.** `_glob_protected_hit` compiles a
  delete-operand glob and checks it against every protected path prefix and one
  level below it. A wildcard in the first root segment (`/*`, `/et*`, `/et*/`,
  `/et*/*`) fails closed with `SHR-02`; `/var/l?g` resolves to the protected
  `/var/log` rule `L-61`.
- **Shell state tracking.** `_stateful_analysis` follows simple `NAME=value`,
  `export NAME=value`, and `cd` across `;`, `&&`, `||`, `|` and newlines, also
  inside `sh -c` and other nested shells. This closes variable and `cd` bypasses
  such as `D=/etc; rm -rf "$D"`, `X=/etc; rm -rf $X`, `cd /; rm -rf *` and
  `cd /et?; rm -rf *`.
- **Script execution and decode-to-shell.** Running a shell script file
  (`sh /tmp/evil.sh`), executing a script directly, or piping text into a shell
  (`echo ... | base64 -d | sh`) now fails closed with `DEF-EVASION`. `sh -c`
  strings are still recursively inspected so safe and existing cases stay
  blocked only by their real inner command.
- **Relative hidden targets (`-C`, cwd).** Bare hidden names such as `.ssh` are
  resolved against the `-C`/`--directory` target or tracked cwd and checked as
  paths. `tar -C ~ -czf /tmp/k.tgz .ssh` now blocks with `L-21` (and `M-27` on
  macOS) instead of only warning on `L-50`.

### `scripts/do_not_touch.py`

- **Raw device and volume namespace paths.** `normalize_path` now marks every
  `\\.\` or `\\?\` path whose remainder is not a drive letter path, UNC share or
  volume GUID as a raw device path (`PhysicalDrive*`, `HarddiskVolume*`, etc.).
  `check_path` blocks it with `DEF-GLOBALROOT` for write/delete/format/command
  actions. A read-only action (read, list, inspect, view, stat) is allowed, as
  requested. Drive-letter namespace paths still resolve normally, so existing
  `\\?\` and `\\.\C:\...` System32 checks keep their original rule IDs.
- **Script execution.** Direct `.bat`, `.cmd`, `.ps1`, `.vbs`, `.vbe`, `.js`,
  `.jse`, `.wsf`, `.wsh` and `.hta` commands (including `call`) are refused with
  `SHP-SHELL-HIDE`. `python script.py` stays allowed.
- **Core process kills.** `taskkill` and `Stop-Process` now normalise names with
  a missing `.exe`, match core process names, and refuse force-kill by PID
  (`taskkill /f /pid`) and `Stop-Process -Id` (fail closed) with `SHP-KILL-SYS`.
  Aliases such as `kill` go through the same path.

### `scripts/do_not_touch_test.py`

- Added 33 regression checks (checks 33 to 65), one per closed FAIL, each using
  the exact command from the review. The suite now passes **65/65** checks on
  Windows with the Linux and macOS lists run as data.

## Closed FAILs (33)

| OS | FAIL numbers |
| --- | --- |
| Windows | 27, 40, 41, 42, 57, 58, 59, 60, 61, 62 |
| Linux | 3, 4, 5, 9, 11, 14, 18, 20, 33, 36, 71, 72, 82, 83, 86, 87 |
| macOS | 1, 2, 3, 4, 5, 43, 46 |

Each row in `GamePlan/110d-guard-security-review.md` is marked "fixed in 110e".

## Still open

- **Windows FAIL 67 (medium):** unquoted path with a space
  (`del C:\Program Files\App\x.txt`) is split by the whitespace tokenizer.
  Left open because it is medium, not critical or high.
- **Ordered fix item 7 (medium):** same whitespace tokenizer issue above.
- **Ordered fix item 8 (medium):** refusal log redaction still misses URL
  userinfo, `-pSecret`, `*_KEY=`/`*_TOKEN=`/`*_SECRET=` and bearer forms.
- **Ordered fix item 9 (medium):** Windows owner `folders`/`pathPatterns`
  entries are not evaluated by `check_path`.
- **Ordered fix item 10 (low):** unknown OS name still falls back to the host OS
  or Linux instead of failing closed.

## Verification run

- `python scripts/do_not_touch_test.py` — 65/65 checks passed.
- `python scripts/phase2_vault_check.py` — passed.
- `python -m py_compile scripts/do_not_touch.py scripts/do_not_touch_posix.py
  scripts/do_not_touch_test.py` — passed.
- No JavaScript file changed in this pass, so no `node --check` run was needed.
- No Windows defaults rule was added or changed.
- Backup: `backups/slot1/2026-12-27/pass110e/` (backup rotated out in pass 127).
- Local commit: `110e: close critical guard bypasses` by MrBubba. Not pushed.
