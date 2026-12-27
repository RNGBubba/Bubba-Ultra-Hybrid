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

## Sources

The source list is copied into the repo as `research/do-not-touch-sources.md` (from the attached `do-not-touch-sources.md`, links unchanged). Every `sources` tag cited in `config/computer-scope-defaults-linux-macos.json` resolves to an entry in this list: 45 cited tags, 45 entries, 0 missing.

Where each rule family points:

- Shared rules (`SHR-*`, `os: "both"`): 29 sources — `S1`, `S2`, `S3`, `S4`, `S5`, `S6`, `S7`, `S9`, `S10`, `S12`, `S13`, `S14`, `S16`, `S17`, `S18`, `S19`, `S20`, `S22`, `S23`, `S24`, `S26`, `S27`, `S30`, `S34`, `S35`, `S39`, `S40`, `S41`, `S42`.
- Linux rules (`L-*`): 23 sources — `S1`, `S2`, `S3`, `S4`, `S5`, `S6`, `S7`, `S8`, `S9`, `S10`, `S11`, `S12`, `S13`, `S14`, `S15`, `S16`, `S17`, `S18`, `S19`, `S20`, `S21`, `S22`, `S45`.
- macOS rules (`M-*`): 29 sources — `S1`, `S2`, `S3`, `S9`, `S10`, `S12`, `S18`, `S23`, `S24`, `S25`, `S26`, `S27`, `S28`, `S29`, `S30`, `S31`, `S32`, `S33`, `S34`, `S35`, `S36`, `S37`, `S38`, `S39`, `S40`, `S41`, `S42`, `S43`, `S44`.

Each individual rule in the JSON names the exact tags it uses in its `sources` field. The table lists all 45 entries by number, title, URL and type (primary or secondary):

| Tag | Title | URL | Type |
| --- | --- | --- | --- |
| S1 | least privilege - Glossary | https://csrc.nist.gov/Glossary/term/least_privilege | primary |
| S2 | StopRansomware Guide | https://www.cisa.gov/stopransomware/ransomware-guide | primary |
| S3 | Impact T1490: Inhibit System Recovery | https://attack.mitre.org/techniques/T1490/ | primary |
| S4 | Filesystem Hierarchy Standard 3.0 | https://refspecs.linuxfoundation.org/FHS_3.0/fhs.html | primary |
| S5 | systemd.unit | https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html | primary |
| S6 | initrd - Linux kernel documentation | https://docs.kernel.org/admin-guide/initrd.html | primary |
| S7 | GNU GRUB Manual - Configuration | https://www.gnu.org/software/grub/manual/grub/html_node/Configuration.html | primary |
| S8 | Boot Loader Specification | https://uapi-group.org/specifications/specs/boot_loader_specification | primary |
| S9 | passwd(5) - Linux manual page | https://man7.org/linux/man-pages/man5/passwd.5.html | primary |
| S10 | GnuPG Configuration | https://www.gnupg.org/documentation/manuals/gnupg/GPG-Configuration.html | primary |
| S11 | XDG Base Directory Specification | https://specifications.freedesktop.org/basedir/latest | primary |
| S12 | wipefs(8) | https://manpages.debian.org/testing/util-linux/wipefs.8.en.html | primary |
| S13 | mdadm(8) - Linux manual page | https://man7.org/linux/man-pages/man8/mdadm.8.html | primary |
| S14 | dpkg(1) | https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html | primary |
| S15 | Docker daemon configuration | https://docs.docker.com/engine/daemon | primary |
| S16 | auditd(8) | https://manpages.debian.org/testing/auditd/auditd.8.en.html | primary |
| S17 | System logging | https://www.ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging | primary |
| S18 | Treating / specially | https://www.gnu.org/software/coreutils/manual/html_node/Treating-_002f-specially.html | primary |
| S19 | chattr(1) | https://man7.org/linux/man-pages/man1/chattr.1.html | primary |
| S20 | crontab(5) | https://man7.org/linux/man-pages/man5/crontab.5.html | primary |
| S21 | hosts(5) | https://man7.org/linux/man-pages/man5/hosts.5.html | primary |
| S22 | Storage udev device naming rules | https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/storage-udev_device_naming_rules | primary |
| S23 | System Integrity Protection | https://support.apple.com/guide/platform-support/system-integrity-protection-sup898b4a0db/web | primary |
| S24 | Role of Apple File System | https://support.apple.com/guide/security/role-of-apple-file-system-seca6147599e/web | primary |
| S25 | Recovery mode on Mac | https://support.apple.com/en-us/102518 | primary |
| S26 | Script management with launchd | https://support.apple.com/guide/terminal/script-management-with-launchd-apdc6c1077b-5d5d-4d35-9c19-60f2397b2369/mac | primary |
| S27 | Add, delete, or erase APFS volumes | https://support.apple.com/guide/disk-utility/add-delete-or-erase-apfs-volumes-dskua9e6a110/mac | primary |
| S28 | Time Machine backups | https://support.apple.com/en-us/102154 | primary |
| S29 | Manage FileVault | https://support.apple.com/guide/platform-support/manage-filevault-supe5b6bc3d2/web | primary |
| S30 | Firewall security in macOS | https://support.apple.com/guide/security/firewall-security-in-macos-seca0e83763f/web | primary |
| S31 | Gatekeeper and runtime protection | https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web | primary |
| S32 | Protecting against malware | https://support.apple.com/guide/security/protecting-against-malware-sec469d47bd8/web | primary |
| S33 | New macOS vulnerability Powerdir could lead to unauthorized user data access | https://www.microsoft.com/en-us/security/blog/2022/01/10/new-macos-vulnerability-powerdir-could-lead-to-unauthorized-user-data-access | secondary |
| S34 | Upcoming notarization requirements | https://developer.apple.com/support/upcoming-requirements/requirement-20250218a | primary |
| S35 | Copy keychains | https://support.apple.com/guide/keychain-access/copy-keychains-kyca1121/mac | primary |
| S36 | What you can do with iCloud and Messages | https://support.apple.com/guide/icloud/what-you-can-do-with-icloud-and-messages-mma17ed475f7/icloud | primary |
| S37 | Share files with others who use your Mac | https://support.apple.com/guide/mac-help/share-files-with-others-who-use-your-mac-mchlp1122/mac | primary |
| S38 | macOS Library directories | https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/MacOSXDirectories/MacOSXDirectories.html | primary |
| S39 | Security Overview - Architecture | https://developer.apple.com/library/archive/documentation/Security/Conceptual/Security_Overview/Architecture/Architecture.html | primary |
| S40 | Schedule your Mac to turn on or off | https://support.apple.com/guide/mac-help/schedule-your-mac-to-turn-on-or-off-mchl40376151/mac | primary |
| S41 | Homebrew FAQ | https://docs.brew.sh/FAQ | primary |
| S42 | File System Overview | https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html | primary |
| S43 | networksetup(8) | https://keith.github.io/xcode-man-pages/networksetup.8.html | secondary |
| S44 | xcode-select(1) | https://keith.github.io/xcode-man-pages/xcode-select.1.html | secondary |
| S45 | ld.so(8) | https://man7.org/linux/man-pages/man8/ld.so.8.html | primary |

## What the sources do not settle

- Distro coverage is Debian/Ubuntu, Fedora/RHEL, Arch and openSUSE only. NixOS and read-only image systems are not covered by these paths and need their own rules before the app claims support there.
- OpenRC, runit, SysV init and s6 service behaviour is not established by the systemd pages; those systems need their own service rules.
- The mdadm, APFS, Disk Utility and Homebrew pages (S13, S24, S27, S41) support the named operations but do not settle version-specific repair, balance, shrink or snapshot behaviour, so those rules stay blocked rather than judging safety.
- S33, S43 and S44 are secondary pages, so the rules that cite them stay conservative.

## Known gaps

- The macOS rule tension is kept as researched: `M-19` protects `/Users/**` with `BLOCK-ALL`, which also covers the current user's home, so `M-20` and `M-21` (`WARN`) are dominated under `/Users` because the strictest rule wins.
- No real Linux or macOS machine was used, so symlink, inode and merged-`/usr` behaviour is untested on those systems.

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
