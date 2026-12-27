# Pass 110c — Linux and macOS do-not-touch lists

Date: 2026-12-27. Status: built and tested; local commit only, not pushed.

## What changed

BubbaAI now ships the Linux and macOS do-not-touch rules beside the Windows rules, so the guard protects the system on all three operating systems when the app goes public. The Windows list from pass 110b is unchanged and still used on Windows.

1. **Shipped rules file:** `config/computer-scope-defaults-linux-macos.json` holds the researched rule set exactly as supplied: 128 entries with `id`, `os`, `kind`, `match`, `risk`, `mode`, `why` and `sources`. No rule was dropped, renamed, re-moded or had its risk level changed. The guard validates the file before use and fails closed if it is missing, unreadable, malformed, has duplicate IDs, or has no rules for the running OS.
2. **Rule set by OS:** the guard (`scripts/do_not_touch.py`) picks the list by the running OS: Windows uses `config/computer-scope-defaults.json`; Linux uses the `os: "both"` shared rules plus the `L-*` rules; macOS uses the shared rules plus the `M-*` rules. A new helper `defaults_path_for(root, os_name)` picks the shipped file, and a new module `scripts/do_not_touch_posix.py` implements the Linux and macOS matching. The bridge, Coding workspace and Settings scope view now ask the guard for the right list.
3. **Matching (POSIX engine):**
   - Precedence: `BLOCK-ALL` over `BLOCK-CHANGE` over `WARN` over allow; within one mode the most specific match (longest literal pattern) wins. Any protected part of a compound or recursive command blocks the whole command before it starts.
   - Path normalisation: relative paths, repeated slashes, `.` and `..`, and `~` or `$HOME` expanded only to the real current user's home. Both the normalised path and the resolved link target are checked. Device and inode are compared when the paths exist on the real filesystem.
   - Links and aliases: Linux `/bin`, `/sbin`, `/lib`, `/lib64` are checked as both the alias and `/usr/...`; macOS `/etc`, `/tmp`, `/var` are checked as both the alias and `/private/...`; `/System/Volumes/Data/...` is also checked without the Data prefix.
   - Case: macOS paths compare case-insensitively; Linux paths stay case-sensitive.
   - Commands are parsed, not string-matched. Tokens are expanded, the executable is taken by its name through absolute paths, and wrappers are unwrapped: `sudo`, `doas`, `su -c`, `env`, `nohup`, `timeout`, `xargs`, `sh -c`, `bash -c`, `eval`, `find -exec` / `find -execdir` / `find -delete`, `python -c`, `perl -e`, `osascript -e`, BusyBox, `command`, `setsid`, `time`, `nice`, `stdbuf`, and command or process substitution. A blocked action behind any wrapper stays blocked.
   - Shell expansion: variables are expanded before matching (an unset variable becomes empty), and wildcard tokens are checked by their literal prefix; `rm -rf $DIR/*` with an unset variable is refused.
   - Secrets: secret-bearing paths are blocked for reading and copying, not only writing. The refusal log redacts password, token, secret, passphrase, bearer and `curl -u` values.
   - Approved system binaries such as `/usr/bin/python3`, `/usr/bin/git` and `/usr/bin/diskutil` still run through the command path; they do not get direct file-tool access to a protected tree and cannot bypass a blocked command.
4. **Refusal behaviour:** the message names the rule ID, the exact target or command, the risk level, the mode and what would break. It offers no bypass, no elevated workaround, no `--no-preserve-root`, no alternate path and no temporary rule edit. A `WARN` rule reports `warn` and `needs_confirmation`, shows the exact path or command and asks for a fresh yes to that exact action; a general yes does not count. One append-only JSON line is logged per refusal with the same fields as pass 110b and secrets redacted.
5. **Owner file:** `config/computer-scope.json` stays empty in the repo and additive only. On Linux and macOS the owner `paths` entries accept full POSIX paths (`/folder/file`) or `~/file`; relative paths and malformed entries are ignored with a clear error, and `allow`/`exceptions` keys are rejected. `pathPatterns`, `windows`, `processes` and `windowsBoth` also apply on Linux and macOS. No default rule can be edited, removed or turned off.
6. **Settings:** the Do-not-touch card (`#settings-scope`) shows the rules for the running OS, read-only, with rule ID, plain reason, sample targets, mode and risk, plus the owner's own entries. A new line `#scope-active` says which list is active, for example `Active list: Linux rules from config/computer-scope-defaults-linux-macos.json (12 shared rules plus the Linux rules)`. The Windows card behaviour is unchanged. The new defaults file is kept out of the Settings edit catalog and protected by `DEF-APP` so the AI file tools cannot change it.

## Rule counts

- Shipped entries: **128** — **12** shared (`SHR-*`, `os: "both"`), **65** Linux (`L-*`), **51** macOS (`M-*`).
- By kind: **80** command, **46** path, **2** process.
- By mode: **121** `BLOCK-ALL`, **7** `WARN`, **0** `BLOCK-CHANGE`.
- By risk: **108** critical, **19** high, **1** medium.
- Loaded guard on Linux: **77** shipped rules (`SHR` + `L`) plus 2 safety rules (`DEF-APP`, `DEF-EVASION`) = **79** Settings rows.
- Loaded guard on macOS: **63** shipped rules (`SHR` + `M`) plus 2 safety rules = **65** Settings rows.
- Loaded guard on Windows: unchanged from pass 110b, **154** concrete rules and **63** Settings rows.

## Spec notes and tensions

- The attached macOS rule `M-19` protects `/Users/**` with `BLOCK-ALL`. That pattern also covers the current user's own home folder, so the `WARN` home rules `M-20` (`~/**`) and `M-21` (Documents, Desktop, Downloads and so on) are dominated by `M-19` for paths under `/Users`. The rules are kept exactly as researched and the precedence rule (strictest wins) is applied, so a path under `/Users` returns `M-19` (`BLOCK-ALL`) as the primary rule.
- Command patterns that are plain path globs (for example `/etc/crontab`, `/boot/grub/**`, `~/.config/autostart`) are applied to path arguments inside commands as well as to the command text, so reading or writing those paths through any command is blocked.
- macOS `/System/Volumes/Data/...` is checked both as written and as the data-volume view without the Data prefix.
- No rule could not be implemented; every one of the 128 entries is loaded and matched as written.

## Tests

`scripts/do_not_touch_test.py`: **32/32 PASS** (logs `logs/pass110b-do-not-touch-test.txt` and `.json`; the file name is kept from pass 110b). The original 21 Windows checks are unchanged. Eleven new checks (22 to 32) run the Linux and macOS cases as data with the OS name passed in, so they run on Windows without a Linux or macOS machine, and nothing is skipped:

- 22: shipped rules validate; 128 entries, 12 shared / 65 Linux / 51 macOS, mode and risk counts unchanged; Linux guard loads 77 IDs, macOS loads 63; macOS has no `L-*` and Linux has no `M-*`; every row read-only with mode and risk.
- 23: Linux merged `/usr` aliases (`/bin`, `/sbin`, `/lib`, `/lib64`) block both the alias and `/usr/...`; Linux paths stay case-sensitive (`/ETC/passwd` allowed).
- 24: macOS `/etc`, `/tmp`, `/var` aliases and `/private/...` both block; macOS case-insensitive (`/ETC/PASSWD`, `/system/library/x`); `/System/Volumes/Data/usr/bin/x` blocks; keychain, AWS and other account paths block.
- 25: precedence `BLOCK-ALL` over `BLOCK-CHANGE` over `WARN` and most specific within a mode; `WARN` sets `warn` and `needs_confirmation`, shows the exact path and asks for a fresh yes; blocked messages name rule, risk and "not started" and contain no bypass words.
- 26: Linux command traps: `mkfs.ext4` on a real device, `dd of=/dev/sda`, `wipefs`, `fdisk`, `rm -rf $DIR/*` with an unset variable, `rm -rf /*`, `--no-preserve-root`, `cd / && rm -rf *`, `find / -delete`, `find / -exec rm`, `find / | xargs rm`, `xargs`, `sudo curl | sh`, `wget | bash`, `eval $(curl ...)`, `bash <(curl ...)`, `sh -c`, `bash -c`, `sudo rm -rf /`, `env`/`timeout`/`nohup`/`busybox`/backslash wrappers, secret reads (`~/.ssh`, `~/.gnupg`, browser logins, `/etc/shadow`), `scp`, `python -c`, `perl -e`, `journalctl --vacuum`, `systemctl stop`, `apt purge`, `crontab -e`, `mount`, `ufw`, `iptables`, `chmod u+s`, `init 0`; approved binaries `/usr/bin/python3` and `/usr/bin/git` allowed.
- 27: macOS command traps: `diskutil apfs deleteVolume`, `diskutil eraseDisk`, `csrutil disable`, `fdesetup disable`, `nvram -d`, `tmutil disable`, `spctl --master-disable`, `xattr -d`, `defaults write`, `pmset`, `killall -9 WindowServer`, `osascript` shut down, `brew uninstall`, `mount -uw /`, `launchctl bootout`, firewall off, `security dump-keychain`, `~/.aws` read; `/usr/bin/diskutil list` and `/usr/bin/git status` allowed; direct file access to `/usr/bin/diskutil` and `/usr/bin/python3` blocked.
- 28: POSIX owner entries only add (`OWNER-PATH-1`, `OWNER-PATTERN-1`); malformed relative paths and allow keys rejected with errors and defaults still apply.
- 29: missing or unreadable Linux and macOS defaults fail closed with `DEF-APP` for path and command checks.
- 30: the Windows list still loads and blocks (`DEF-SYS32`, `SHP-POWER`) with no shared, Linux or macOS rule IDs mixed in.
- 31: Settings card has `#scope-active`; `active_list` and per-row mode/risk render; Linux, macOS and Windows labels are correct; the new defaults file is in the Settings skip list.
- 32: POSIX refusals write one append-only log row per refusal with every field and secrets redacted.

Related light suites run after the change: `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `no_hardcoded_pc_test.py` 4/4, `website_settings_test.py` 27/27, `website_settings_v2_test.py` 35/35, `py_compile` PASS, `node --check website/app.js` PASS.

## Backups

A dated backup was taken before edits with `scripts/backup.py` into `backups/slot1/2026-12-27`.

## Not confirmed

- No real Linux or macOS machine was used. All Linux and macOS checks ran as data against the guard with the OS name passed in, as required; real symlink, inode and merged-`/usr` behaviour on those systems was not exercised on a real host.
- The Settings card was checked by endpoint data, markers and script text, not by viewing the page in a browser; the owner should open Settings after restarting the website service and confirm the active-list line and row badges.

## By-hand steps for the owner

1. Restart the website service (or run `Start-Bubba.cmd`) so it loads the new guard code.
2. Open Settings and find the **Do-not-touch list** card. On Windows confirm the line says `Active list: Windows rules from config/computer-scope-defaults.json` and the card still shows the 63 read-only rows.
3. On a Linux or macOS machine (or by running `python -B scripts/do_not_touch_test.py`) confirm the active line names the Linux or macOS list and the card shows the `SHR-*` and `L-*` or `M-*` rules with mode and risk badges.
4. Try one refused command from the Coding tool on Linux or macOS, for example `csrutil disable` on macOS or `mkfs.ext4 /dev/sdb1` on Linux, and check the message names the rule, risk and exact command and offers no bypass.
5. Check that `config/computer-scope.json` is still empty and that `config/computer-scope-defaults-linux-macos.json` is present beside the Windows defaults file.
