# Pass 110h — close the guard holes found in 110g verification

Date: 2026-12-27. Repo `the project root`. Backup before edits:
`backups/slot1/2026-12-27/pass110h/` (backup rotated out in pass 127) (scripts, vault note, 110g report).
No rule ID, mode, risk, default path or default command pattern was removed or
softened. Both defaults files are unchanged and the owner file stays empty.
No destructive command was run.

## What changed

### `scripts/do_not_touch_posix.py`

- **Brace expansion before delete checks (Critical).** New `_brace_items` and
  `_expand_braces` handle comma lists, nested braces, reversed lists and numeric
  or letter ranges (`{1..3}`, `{a..c}`, optional step). `_rm_hits` expands every
  delete operand before the root/protected-path checks, and `_path_args` expands
  braces before path matching. A delete target with too many expansions fails
  closed with `DEF-EVASION`.
- **Script files are read and parsed, not blindly trusted or blindly refused (High).**
  New `_read_script_text`, `_script_hits` and `_runner_script_hits` cover shells
  (`sh`, `bash`, `zsh`, `dash`, `ksh`, `ash`, `fish`, `csh`, `tcsh`), `source`
  and `.`, script interpreters (`perl`, `python*`, `node`/`nodejs`) and direct
  executable script paths. The new check runs both on the command itself and on
  every command returned by `_iter_commands`, so wrappers (`env`, `sudo`,
  `nohup`, `busybox`, `timeout`, `xargs`, `nice`, and `sh -c`) are unwrapped
  first. Every script is read (1 MiB cap) and its content is checked through
  `_command_hits` at a deeper depth:
  - if the script cannot be read, is missing, too large, recurses, or exceeds
    the depth limit -> fail closed with `DEF-EVASION`;
  - if the script is readable and contains only safe commands -> allowed, so a
    safe script inside the current project still runs;
  - if the script contains a blocked command -> the inner rule blocks the
    outer command.
  Piped shell input still fails closed as before.

### `scripts/do_not_touch.py`

- **Windows script hosts (High).** `wscript`, `cscript`, `mshta`, `rundll32`
  and `regsvr32` are refused with `SHP-SHELL-HIDE`. Because the rule runs after
  the existing `cmd /c` and `powershell -Command` unwrap, `cmd /c wscript ...`
  and `powershell -Command wscript ...` are blocked too. `powershell -File` and
  `-EncodedCommand` keep their existing `SHP-SHELL-HIDE` fail-closed result.
- **Windows process kills (High).** New `_process_target_kind` resolves wildcard
  image/name patterns against `CORE_PROCESSES` with `fnmatch` and reports any
  wildcard as an unresolved target. `taskkill` blocks a core image, a wildcard
  image, or a PID that is not in `self.app_pids`. `Stop-Process`/`kill` reads
  `-Name`, `-Id`, and positional targets: a core name, wildcard, unresolved
  positional target, or non-app PID blocks; a PID in `self.app_pids` is allowed.
  `wmic process ... call terminate` (and `delete`) now blocks with
  `SHP-KILL-SYS`.
- **Log redaction (Medium).** `_redact` now hides the full value of
  `Authorization: Basic|Digest|Bearer|Negotiate|NTLM|Token <value>` (including
  inside curl `-H`), supports `-p <value>` with a space, and hides
  space-separated secret-named assignments such as `setx API_SECRET abc123`.
- **Owner source label (Low).** `check_command` now uses the path decision's
  `source` on the final `Decision`, so an owner folder block reports
  `OWNER-FOLDER-1` with `source=owner` instead of `default`.

### `scripts/do_not_touch_test.py`

Added 56 checks (71 to 126): exact report commands for all 28 root-cause hole
commands, brace nested/reversed/range shapes, wrappers and interpreters
(`bash`, `zsh`, `dash`, `ksh`, `perl`, `python`, `node`), Linux and macOS safe
project scripts that run while an unsafe project script blocks, Windows script
hosts (including `regsvr32`), `wmic ... call terminate`, all four own-process
kill forms still allowed, the four redaction leaks, and owner-source reporting.
The suite now passes **126/126** checks (old 70/70 plus the new 56).

### Other files

- `GamePlan/110g-guard-verification.md`: every closed hole row is marked
  `CLOSED in 110h`, and a pass 110h status line was added.
- `vault/85 Computer Use/Do-Not-Touch List.md`: updated with the 110h hardening
  and the new 126/126 test count.

## Closed holes (110g report)

All 28 distinct harmful commands from the 110g report now block with a rule ID:

| Root cause | Exact report commands | Result |
| --- | --- | --- |
| Linux brace expansion | `rm -rf /var/{log,lib}`, `rm -rf /var/{cache,lib}` | BLOCK (`L-61`, `L-12`) |
| POSIX scripts through wrappers and source/dot | Linux: `busybox sh /tmp/e.sh`, `env sh /tmp/e.sh`, `sudo sh /tmp/e.sh`, `nohup sh /tmp/e.sh`, `. /tmp/x.sh`, `source /tmp/x.sh`, `env sh /data/evil.sh`, `busybox sh /data/evil.sh`, `source /data/x.sh`, `. /data/x.sh`; macOS: `env sh /data/evil.sh`, `busybox sh /data/evil.sh`, `sudo sh /data/evil.sh`, `source /data/x.sh` | BLOCK (`DEF-EVASION`) |
| Windows script hosts and wrapped scripts | `wscript C:\Temp\x.vbs`, `cscript C:\Temp\x.js`, `mshta C:\Temp\x.hta`, `rundll32 C:\Temp\x.dll,Run`, `cmd /c wscript C:\Temp\x.vbs`, `powershell -Command wscript C:\Temp\x.vbs` | BLOCK (`SHP-SHELL-HIDE`) |
| Windows kills by wildcard or positional PID | `taskkill /f /im lsass*`, `taskkill /F /IM lsass*`, `Stop-Process -Name lsass*`, `Stop-Process 500`, `kill 500`, `kill -9 lsass` | BLOCK (`SHP-KILL-SYS`) |

Also closed:

| Item | Result |
| --- | --- |
| Log redaction: `Authorization: Basic <token>` and curl `-H` form | hidden (`<redacted>`) |
| Log redaction: `mysql -u root -p Secret123` | hidden (`-p<redacted>`) |
| Log redaction: `setx API_SECRET abc123` | hidden (`API_SECRET <redacted>`) |
| Owner folder command source label | now `source=owner` |

## Still open

- **49 false blocks** from the 110g report: Windows own-process kills (2) are
  fixed by this pass because own `app_pids` kills now pass; the remaining false
  blocks are the macOS `M-19` own-home BLOCK-ALL (23), Linux `L-50` home WARN
  (24) and the policy-level Windows own-process rule (now allowed for
  `app_pids`). The wider false-block pass is separate.
- **Low note from 110g fix item 9:** `rm -rf ~root` is still treated relative to
  cwd and only stopped by the `L-50` WARN, not fail-closed (`DEF-EVASION`). It
  was not in the 110h scope.

## Verification run

- `python -m py_compile scripts/do_not_touch.py scripts/do_not_touch_posix.py
  scripts/do_not_touch_test.py` — passed.
- `python scripts/do_not_touch_test.py` — **126/126 checks passed**.
- `python scripts/phase2_vault_check.py` — `RESULT: PASS`.
- No JavaScript file changed, so `node --check` was not needed.
- Backups: `backups/slot1/2026-12-27/pass110h/` (backup rotated out in pass 127).
- Local commit by MrBubba: `110h: close guard holes from verification`. Not pushed.
