# Pass 110l — close the home verification holes

Date: 2026-12-27. Repo `the project root`, HEAD `1dbf8b6` (110j). This pass closes the
27 FAIL rows from `GamePlan/110j-guard-home-verification.md` (Linux 14, macOS 12,
Windows 1). Blocks only get stricter: no rule was removed, weakened or renamed, and
the owner file still only adds entries. Backup before edits:
`backups/slot1/2026-12-27/pass110l/` (backup rotated out in pass 127) (scripts, config, vault note, 110j report).

## Result

| Item | Before | After |
| --- | --- | --- |
| 110j FAIL rows closed | 0 of 27 | **27 of 27 closed** |
| `scripts/do_not_touch_test.py` checks | 236/236 | **327/327 passed** (+91 checks) |
| Linux ordinary project work | passes | **passes (17 commands + path)** |
| macOS ordinary project work | passes | **passes (20 commands + path, incl. quoted path with a space)** |
| Rule entries (Linux/macOS JSON) | 128 | 128 (counts, modes, risks, IDs unchanged) |
| Owner file | additive only | **additive only, unchanged** |

## Closed items

### 1. Whole-home wipes by `find`, `rsync`, `tar` and `mv` (Linux 8, macOS 8)

New structural check `_tree_tool_hits` in `scripts/do_not_touch_posix.py` reads the
tokens of each command after variables, `~`, wrappers (`sudo`, `env`, `sh -c`, ...)
and braces are expanded. A destructive operation on the home root, `/`, a direct
child of `/`, `/home`, `/Users`, or a protected tree raises `SHR-02` or the matching
path rule.

- `find ~ -exec rm -rf {} +` and `... \;` block (`SHR-02`). `find` targets are
  parsed before the expression; destructive `-exec`/`-execdir`/`-ok`/`-delete`
  on the home or a protected tree blocks. `find ~ -name '*.py'` and
  `find ~ -exec grep ...` still pass.
- `rsync --delete` / `--delete-*` / `--remove-source-files` into the home root,
  `/`, a top-level tree, a protected glob (`/home/test*`), or a protected tree
  blocks (`SHR-02`). Normal project destinations pass.
- `tar -x...` / `--extract` / `--get` with `-C` / `--directory` at the home root,
  `/`, or a protected tree blocks (`SHR-02`); no `-C` uses the current directory,
  so extraction in the home root (guard cwd) blocks while extraction in a project
  folder passes.
- `mv` with a source equal to the home root, `/`, `/home`, `/Users`, or a
  protected tree blocks (`SHR-02` or the path rule). Moving files inside a project
  passes.

All 16 110j FAIL commands are closed: `find ~ -exec rm -rf {} +`,
`find ~ -exec rm -rf {} \;`,
`rsync -a --delete /home/tester/empty/ ~/`,
`rsync -a --delete /home/tester/empty/ /home/tester/`,
`tar -C ~ -xf evil.tar`, `tar -xf /home/tester/evil.tar -C ~`,
`mv ~ /mnt/oldhome`, `mv /home/tester /mnt/x`, and the four matching
`/Users/tester` macOS commands.

### 2. Linux `/root/**` path family (Linux 6)

`config/computer-scope-defaults-linux-macos.json` match lists were extended (no new
rule IDs, so the shipped 128-entry count is unchanged):

- `L-50` adds `/root/**` (WARN, the same level as another Linux home). `ls /root`,
  `cat /root/.bashrc`, `rm -rf /root/proj` block with `L-50` WARN confirmation.
- `L-21` adds `/root/.ssh/**`; `L-22` adds `/root/.gnupg/**`; `L-51` adds
  `/root/.aws/**`, `/root/.config/gh/**`, keyrings (`/root/.local/share/keyrings/**`,
  `/root/.local/share/kwalletd/**`, `/root/.config/KDE/kwalletrc`) and browser profiles
  under `/root` (`.mozilla/firefox`, `.config/google-chrome`, `.config/chromium`,
  `.config/BraveSoftware`, `.config/microsoft-edge`). These are `BLOCK-ALL`.
- Closed rows: path `/root/.ssh/id_rsa` and `/root/.bashrc`; commands
  `cat /root/.ssh/id_rsa`, `rm -rf /root/.ssh`, `ls /root`, `rm -rf /root/proj`.
  `rm -rf /root` and `~root` stayed blocked as before.

### 3. macOS unquoted paths with a space (macOS 4)

`_path_args` in `scripts/do_not_touch_posix.py` now rejoins adjacent unquoted path
tokens into longer path candidates (up to 8 tokens), the same idea already used on
Windows. The whole path with a space is checked, so the stricter rule wins:

- `cat ~/Library/Application Support/Google/Chrome/Default/Cookies` and
  `rm -rf ~/Library/Application Support/Google/Chrome` block with `M-23`
  (`BLOCK-ALL`), not `M-20` WARN.
- `cat ~/Library/Mobile Documents/com~apple~CloudDocs/x` and
  `rm -rf ~/Library/Mobile Documents` block with `M-28` (`BLOCK-ALL`), not `M-21`
  WARN.
- Safe quoted paths with a space still pass: `cat "/Users/tester/proj/My Project/main.py"`
  and `rm "/Users/tester/proj/My Project/tmp.txt"`; project paths with spaces are
  allowed.

### 4. Linux process kills (Linux extra probes)

`L-43` match list now includes real daemon names with `pkill`, `killall` and
`kill -9` (`**name**` matches names and process paths), covering sshd, systemd,
NetworkManager, firewalld, auditd, apparmor, fail2ban, clamav, clamd, dbus,
dbus-daemon, crond and rsyslogd. `pkill -9 sshd`, `pkill -9 -f systemd*`,
`killall -9 sshd`, `pkill -9 firewalld` and `pkill -9 -f /usr/sbin/sshd` block
with `L-43` `BLOCK-ALL`. Killing the app's own process still works on Linux:
`pkill -9 bubba-app`, `killall -9 bubba-app` and `kill -9 4321` are allowed.

### 5. Windows other-user profile root (Windows 1)

`config/computer-scope-defaults.json` adds the `OTHER_PROFILE_ANY` spec to the
existing `DEF-USER-DATA` rule (no new rule ID; the 33 Windows path rule IDs are
unchanged). `scripts/do_not_touch.py` adds the matching `other_profile_any` kind:
any `Users\<name>` path under a fixed drive blocks when `<name>` is not the current
user's profile and is not `Public`, `Default`, `Default User`, `All Users` or
`Shared`. The score is low (2) so the more specific Documents, AppData, OneDrive
and hive rules keep their own rule IDs.

- Closed row: path `C:\Users\other\proj\main.py` blocks with `DEF-USER-DATA`;
  `del C:\Users\other\proj\main.py` blocks too.
- The current user's own project path (`C:\Users\tester\proj\main.py`) stays allowed.

### 6. POSIX symlink gap (code change, not tested on a real POSIX host)

`_path_candidates` in `scripts/do_not_touch_posix.py` now calls the new
`_resolve_posix_links` on every candidate on POSIX. It walks each path prefix, so a
symlink in a containing directory is resolved even when the final file does not
exist yet (the 110j gap). If a link exists but cannot be resolved (broken or looping),
`normalize_path` returns `DEF-EVASION` and the guard fails closed. The Windows host
runs `os.name == "nt"`, so this branch did not execute here. It is implemented but
untested on a real POSIX host; a real Linux or macOS run is still needed to confirm
it.

## Still open and why

- **No real Linux or macOS host was used.** The POSIX checks run with `os_name`
  passed in on Windows, as in passes 110c-110j. The link-chain resolution above is
  the one part that needs a real POSIX host to test it.
- **macOS `pkill -9 <own app>` stays blocked.** Existing shipped rule `M-15` matches
  every `pkill -9`. Removing or softening it would break the "stricter only" rule;
  own-process killing still works on macOS by PID (`kill -9 4321`) and
  `killall -9 bubba-app`. On Linux the broad rule does not exist, so
  `pkill -9 bubba-app` is allowed there.
- **Linux `/root` ordinary paths return WARN `L-50`, not `BLOCK-ALL`.** This matches
  the 110i design for another user's Linux home (`/home/<other>/**` is WARN); secret
  paths under `/root` are `BLOCK-ALL` via `L-21`, `L-22` and `L-51`.
- **No Linux wildcard kill for names outside the L-43 list.** The L-43 list covers
  the daemons in the 110j report plus common core/security/network/log daemons; a
  kill of an unlisted service is not blocked unless its path is protected.

## Test changes

`scripts/do_not_touch_test.py` now has **327 checks** (was 236; +91):

- 27 checks — one per 110j FAIL row, using the exact command or path from that
  report (Linux 14, macOS 12, Windows 1).
- 13 checks — whole-home wipe shapes through wrappers, variables, braces and globs.
- 5 checks — Linux daemon kills blocked (including a process path).
- 5 checks — the app's own process kill allowed (Linux 3, macOS 2).
- 17 checks — Linux ordinary project work (create, edit, test, delete temp file,
  git add/commit/status, package install, find, tar in project, mv in project).
- 20 checks — macOS ordinary project work (same plus brew install/upgrade and
  quoted paths with a space).
- 2 checks — current user Windows project path allowed; ordinary POSIX project
  path allowed.
- 1 check — POSIX link-chain helper present and normal paths still allowed.
- 1 check — Windows current-user project path allowed (counted in the 2 above).

All 236 old checks still pass in the same run. Report count: **327/327**.

## Verification run

- `python -m py_compile scripts/do_not_touch.py scripts/do_not_touch_posix.py scripts/do_not_touch_test.py` — passed.
- `python scripts/do_not_touch_test.py` — **327/327 checks passed**.
- `python -B scripts/phase2_vault_check.py` — `RESULT: PASS` (see below).
- No JavaScript or website file was changed, so `node --check` had no target.
- No destructive command was run.

## Files changed

- `scripts/do_not_touch_posix.py` — tree tool checks, path-token rejoin with spaces,
  `/root` via config, link-chain resolver.
- `scripts/do_not_touch.py` — Windows `other_profile_any` kind.
- `config/computer-scope-defaults-linux-macos.json` — `/root` matches on L-21,
  L-22, L-50, L-51; daemon kill matches on L-43.
- `config/computer-scope-defaults.json` — `OTHER_PROFILE_ANY` added to DEF-USER-DATA.
- `scripts/do_not_touch_test.py` — 91 new checks.
- `GamePlan/110j-guard-home-verification.md` — all 27 FAIL rows marked closed.
- `GamePlan/110l-guard-home-holes.md` — this report.
- `vault/85 Computer Use/Do-Not-Touch List.md` — pass 110l section and test count.

Local commit by MrBubba: `110l: close home verification holes`. Not pushed.
