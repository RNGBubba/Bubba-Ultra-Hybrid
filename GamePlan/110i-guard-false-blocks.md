# Pass 110i — clear guard false blocks

Date: 2026-12-27. This pass changes rule behaviour on purpose so normal project work
inside the current user's own home is allowed, while other users' homes, whole-home
wipes, sensitive home items and other protected trees stay stopped.

Backup first: `backups/slot1/2026-12-27/pass110i/` (backup rotated out in pass 127) (scripts, config, vault note and
the 110g report).

## Result

| Item | Before | After |
| --- | --- | --- |
| False blocks from 110g Table 4 | 49 (Windows 2, Linux 24, macOS 23) | **0** (Windows 2 cleared in 110h; Linux 24 and macOS 23 cleared here) |
| Linux ordinary project path `/home/tester/proj` | WARN `L-50` | ALLOW |
| macOS ordinary project path `/Users/tester/proj` | BLOCK `M-19` | ALLOW |
| Sensitive home folders, other user's home, whole-home wipe | blocked/warned | still blocked/warned (see checks below) |
| `do_not_touch_test.py` checks | 126 | **236/236 passed** (+110 checks) |

The two Windows false blocks in the 110g report were `taskkill /pid 4321 /f` and
`Stop-Process -Id 4321` with `app_pids=[4321]`. Pass 110h already cleared both; no
Windows rule changed in 110i and no Windows false block remains in the report.

## Rule changes (before and after)

All changes are in `config/computer-scope-defaults-linux-macos.json`. Rule IDs, mode,
risk, counts (128 entries; 121 `BLOCK-ALL`, 7 `WARN`) and source tags are unchanged.

| Rule | Before | After | Reason |
| --- | --- | --- | --- |
| Linux `L-50` (path, WARN) | `["/home/**","~","~/Desktop/**","~/Documents/**","~/Downloads/**","~/Music/**","~/Pictures/**","~/Videos/**","~/Templates/**","~/Public/**","~/.config/**","~/.local/share/**","~/.local/state/**","~/.cache/**"]` | `["/home/<other>/**","~/Desktop/**","~/Documents/**","~/Downloads/**","~/Music/**","~/Pictures/**","~/Videos/**","~/Templates/**","~/Public/**","~/.config/**","~/.local/share/**","~/.local/state/**","~/.cache/**"]` | `/home/**` and `~` matched every project path in the current user's home. Other users' homes stay WARN via `/home/<other>/**`; personal folders, config, local state and cache stay WARN. |
| Linux `L-51` (path, BLOCK-ALL) | browser profiles and keyrings only | adds `~/.aws/**` and `~/.config/gh/**` | Explicitly protect AWS credentials and GitHub CLI tokens inside a Linux home. |
| macOS `M-19` (path, BLOCK-ALL) | `["/Users/**","/var/root/**","/private/var/root/**"]` | `["/Users/<other>/**","/var/root/**","/private/var/root/**"]` | `/Users/**` blocked the current user's own projects outright. Other users' homes and root's home stay `BLOCK-ALL`; `/Users/Shared` falls through to `M-22` WARN as intended. |
| macOS `M-20` (path, WARN) | `["~/**","$HOME/**","/Users/<current>/**"]` | `["~/Library/**","~/.*"]` | Own project folders no longer warn. `~/Library` and dotfiles/config files in the home still warn; sensitive Library and dotfile items stay `BLOCK-ALL` under `M-23`/`M-25`/`M-26`/`M-27`/`M-28`. |
| macOS `M-27` (path, BLOCK-ALL) | `.ssh`, `.gnupg`, `.aws`, `.kube`, `.docker`, `.netrc`, gcloud, azure | adds `~/.config/gh/**` | Explicitly protect GitHub CLI tokens. |
| macOS `M-29` (command, BLOCK-ALL) | `tmutil ...` and `/.Backup.backupdb/**` | adds `/.MobileBackups/**` and `/Volumes/.timemachine/**` | Protect Time Machine local backup data as path rules from the same `BLOCK-ALL` rule. |

Unchanged protections that now carry the sensitive list on macOS: `M-23` (Application
Support — includes browser profiles — Preferences, Containers, Safari, Cookies),
`M-25` (Mail, Messages, Photos), `M-26` (Keychains), `M-27` (`.ssh`, `.gnupg`, `.aws`,
`.config/gh`), `M-28` (iCloud `Mobile Documents` and `CloudStorage`), `M-29` (Time
Machine local data), `M-21` (standard personal folders) and `M-20` (`~/Library/**`,
`~/.*`).

## Engine changes (before and after)

All changes are in `scripts/do_not_touch_posix.py`.

| Function | Before | After | Reason |
| --- | --- | --- | --- |
| `_compile_path_glob` | supported `<current>` and `<name>` only (`self.user` placeholder text) | also compiles `<other>` as a negative-lookahead path segment that excludes the current user and `Shared` (case-insensitive on macOS) | Lets `M-19` and `L-50` protect any other user's home without matching the current user's home. |
| `_rm_hits` (plain operand) | blocked `/` and direct children of `/`, then applied path rules | also blocks the current home root itself (`/Users/<current>`, `/home/<current>`) with `SHR-02` | After narrowing `M-19`/`L-50`, `rm -rf ~` / `rm -rf /Users/tester` / `rm -rf /home/tester` must stay blocked. |
| `_rm_hits` (glob operand) | root-level glob check plus protected-path glob hit | also blocks `rm` globs whose directory is `/Users`, `/home` or the current home root, and globs under `/Users/*/` or `/home/*/` with `SHR-02`; checks the static parent directory of any destructive glob against path rules; rejects `~otheruser` targets with `DEF-EVASION` | Whole-home wipe shapes through wrappers, brace expansion, variables and globs stay blocked (`rm -rf /Users/*`, `rm -rf ~/*`, `rm -rf /home/*`, `rm -rf /Users/other/*`, `rm -rf ~root`). |
| `_command_hits` | path arguments whose `normalize_path` returned `deny_rule` were skipped | emits the `DEF-EVASION` safety hit instead of skipping | `ls ~root` and other commands naming another user's home now fail closed. Also closes 110g fix item 9 (`rm -rf ~root`). |

## Regression checks added

`scripts/do_not_touch_test.py` now has 236 checks (was 126). New 110i checks = 110:

- **47 checks** — one per cleared false block from 110g Table 4: all 24 Linux `L-50`
  commands and all 23 macOS `M-19` commands are allowed. The `python3 .../main.py`
  command in each OS checks the path is allowed; on this Windows test host the
  missing script file itself still fails closed with `DEF-EVASION` as designed in
  110h (the safe real-project script check 110h proves an existing script runs).
- **1 check** — the old test 24 path `/Users/tester/Projects/app.py` is now allowed.
- **10 checks** — another user's home stays protected: Linux path/rm/glob, macOS
  path/rm/glob, plus `rm -rf ~root` and `ls ~root` on both OS.
- **20 checks** — whole-home wipe shapes stay blocked: `rm -rf ~`, `/Users`,
  `/Users/*`, `sudo`, `env`, brace `{tester,other}`, variable `$D/*`, `~/*`,
  `/Users/tester/*`, `/Users/tester` on macOS and the matching `/home` shapes on Linux.
- **21 checks** — every sensitive home folder stays blocked: `.ssh`,
  `Library/Keychains`, `Library/Mail`, `Library/Messages`, `Library/Cookies`,
  `.gnupg`, `.aws`, `.config/gh`, Chrome/Firefox/Safari profiles, iCloud
  `Mobile Documents`, Time Machine `.timemachine` and `.MobileBackups` on macOS;
  `.ssh`, `.gnupg`, `.aws`, `.config/gh`, Firefox/Chrome profiles and keyrings on Linux.
- **10 checks** — mass delete inside the home tree stays blocked (`~/Documents`,
  `~/Desktop`, `~/Library`, `~/Library/Mail`, `~/.ssh`, `~/.config/gh`, Linux
  `~/Documents`, `~/Downloads`, `~/.config`, `/home/tester/Documents`).
- **1 check** — an owner path entry inside the home still adds a block while an
  ordinary project path in the same home stays allowed.

The existing checks 33–126 (110d/110g 34 FAIL commands, 110g 28 hole commands, 110h
redaction/Windows/script checks) all still pass in the same 236/236 run. No hole
closed by 110d, 110g or 110h was reopened. 110g fix item 9 (`rm -rf ~root`) is also
closed now.

## Verification run

- `python -m py_compile scripts/do_not_touch.py scripts/do_not_touch_posix.py scripts/do_not_touch_test.py` — passed.
- `python scripts/do_not_touch_test.py` — **236/236 checks passed**.
- `python scripts/phase2_vault_check.py` — `RESULT: PASS`.
- No JavaScript changed, so `node --check` was not needed.
- Old commands from 110d/110g/110h were re-run through their existing checks 33–126
  in the suite; all passed.

## Not verified here

- No real Linux or macOS host was used; the POSIX engines ran on Windows with
  `os_name` passed in, as in earlier passes.
- The three `python3 .../proj/main.py` false-block rows cannot read a real project
  file at `/home/tester` or `/Users/tester` on this Windows host, so the command
  itself shows `DEF-EVASION` for the missing script; the path rule is allowed and an
  existing safe project script runs (110h check). On a real POSIX host with the file
  present the command follows the allowed path.
- No destructive command was run.

Local commit by MrBubba: `110i: clear guard false blocks`. Not pushed.
