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
- **Owner list:** `config/computer-scope.json`. It ships empty with these lists: `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes` and `windowsBoth`. It is also protected by `DEF-APP`. The Settings card shows this list only, and says plainly that your own list is empty until you add folders, paths or other entries.
- **Optional local-only owner file:** an existing gitignored owner file under the local private folder is an option for users who do not want their list shipped (the exact path is in `GamePlan/110k-clear-owner-deny-list.md`). When it exists on a PC, the guard and FreeDive service load it for blocking at run time, but pass 110k keeps it out of the Settings card and consent list. It is not tracked and not added by the app. To test with an empty effective list, rename or remove it; this pass left the owner's local file in place.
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

- **Counts:** 128 shipped entries: 12 shared, 65 Linux, 51 macOS. By kind: 80 command, 46 path, 2 process. By mode: 121 `BLOCK-ALL` and 7 `WARN`. By risk: 108 critical, 19 high, 1 medium. Loaded on Linux: 77 shipped rules plus 2 safety rules (`DEF-APP`, `DEF-EVASION`); loaded on macOS: 63 shipped rules plus 2 safety rules. No rule is dropped, renamed or re-moded; pass 110i refines the home-wide `M-19`, `M-20` and `L-50` match lists so ordinary project work in the current user's home is allowed while other users' homes, whole-home wipes, sensitive home folders and the other protected trees stay stopped.
- **Precedence:** `BLOCK-ALL` over `BLOCK-CHANGE` over `WARN` over allow; within one mode the most specific match wins. Any protected part of a compound or recursive command blocks the whole command before it starts.
- **Paths:** relative paths, repeated slashes, `.` and `..` are resolved; `~` and `$HOME` expand only to the real current user's home. Both the raw path and the resolved link target are checked, and device and inode are compared when the paths exist. Linux `/bin`, `/sbin`, `/lib` and `/lib64` are checked as both the alias and `/usr/...`; macOS `/etc`, `/tmp` and `/var` are checked as both the alias and `/private/...`; `/System/Volumes/Data/...` is also checked without the Data prefix. macOS paths compare case-insensitively; Linux paths stay case-sensitive.
- **Commands:** parsed, not string-matched. Arguments are tokenised, variables expanded and wrappers unwrapped: `sudo`, `doas`, `su -c`, `env`, `nohup`, `timeout`, `xargs`, `sh -c`, `bash -c`, `eval`, `find -exec` and `find -delete`, `python -c`, `perl -e`, `osascript`, BusyBox, absolute paths and aliases. A blocked action behind any wrapper stays blocked. Wildcards and an empty variable are checked before a protected root can expand, for example `rm -rf $DIR/*`.
- **Secrets:** secret-bearing files are blocked for reading and copying too; the refusal log redacts password, token, secret, passphrase, bearer and `curl -u` values.
- **System binaries:** approved binaries such as `/usr/bin/python3`, `/usr/bin/git` and `/usr/bin/diskutil` still run through the command path, but they do not get direct file-tool access to a protected tree and cannot bypass a blocked command.
- **WARN rules:** report `warn` and `needs_confirmation`, show the exact path or command and wait for the owner's fresh yes to that exact action; a general yes does not count.
- **Owner entries on Linux and macOS:** `paths` accept full POSIX paths (`/folder/file`) or `~/file`; relative and malformed entries are ignored with a clear error; `pathPatterns`, `windows`, `processes` and `windowsBoth` also apply. There are still no allow entries.
- **Settings:** the Do-not-touch card shows the rules for the running OS with ID, plain reason, sample targets, mode and risk, plus a line that names the active list (for example `Active list: Linux rules from config/computer-scope-defaults-linux-macos.json (12 shared rules plus the Linux rules)`).
- **Home rule tension resolved in pass 110i:** macOS `M-19` now covers `/Users/<other>/**` (other users' homes), `/var/root/**` and `/private/var/root/**` with `BLOCK-ALL`; `M-20` covers `~/Library/**` and `~/.*` (WARN) instead of all of `~/**`. The current user's project folder is allowed, while sensitive Library and dotfile items stay `BLOCK-ALL` under `M-23`, `M-25`, `M-26`, `M-27`, `M-28` and `M-29` (now including `.config/gh`, `/.MobileBackups` and `/Volumes/.timemachine`). Linux `L-50` now covers `/home/<other>/**`, standard personal folders and config/local/cache (WARN) instead of all of `/home/**` and `~`; `.aws` and `.config/gh` were added to `L-51` `BLOCK-ALL`.
- **Tests:** `scripts/do_not_touch_test.py` **327/327** after pass 110l (the 32 checks from passes 110b and 110c, 33 regression checks from pass 110e, 5 checks from pass 110f, 56 checks from pass 110h, 110 checks from pass 110i and 91 checks from pass 110l; the Linux and macOS checks run as data with the OS name passed in; nothing skipped). Reports: `GamePlan/110c-do-not-touch-linux-macos.md`, `GamePlan/110e-guard-critical-fixes.md`, `GamePlan/110f-guard-remaining-fixes.md`, `GamePlan/110g-guard-verification.md`, `GamePlan/110h-guard-new-holes.md`, `GamePlan/110i-guard-false-blocks.md`, `GamePlan/110j-guard-home-verification.md` and `GamePlan/110l-guard-home-holes.md`.

## Pass 110e guard hardening

Pass 110e closed the critical and high FAILs from the independent guard review in `GamePlan/110d-guard-security-review.md` (33 of 34 FAIL rows). No rule ID, mode, risk or path was removed or softened, and the defaults files did not change.

- **Whole-root and glob deletes:** the Linux and macOS engines now read `rm` flags in any order (`-fr`, `-r -f`, `--recursive --force`, `--no-preserve-root`), resolve the final operand set, expand `~` and variables, follow `cd` across `;`, `&&` and pipes, and resolve globs against protected paths. A recursive or forced delete of `/`, a direct child of `/`, a root-level glob or a protected glob now blocks before it starts.
- **Variables and nested shells:** simple `NAME=value`, `export` and `cd` state is tracked, including inside `sh -c` and other nested shells. An unresolved variable in a delete target fails closed.
- **Scripts and decoded shell text:** running a script file, or piping decoded text into a shell, fails closed because the guard cannot inspect the script. Shell `-c` strings are still checked recursively.
- **Relative hidden paths:** bare hidden names such as `.ssh` are checked against the `-C` directory or current directory, so a secret tree no longer gets only a warning.
- **Raw device paths on Windows:** `\\.\PhysicalDrive*`, `\\.\HarddiskVolume*` and other device namespace paths are refused for writes, deletes and commands; a read-only action is allowed.
- **Windows scripts and process kills:** `.bat`, `.cmd`, `.ps1` and similar script execution is refused, core process names match with or without `.exe`, and force-kill by PID or `Stop-Process -Id` fails closed.
- **Pass 110f closed the last four review items:** unquoted Windows paths with a space are rejoined and checked without changing quoted safe paths; log redaction covers `-p` values, URL userinfo and `*_KEY=`/`*_TOKEN=`/`*_SECRET=` forms; Windows owner folder rules now block `check_path`; and an unknown operating system loads the shared strict rules and fails closed with `DEF-APP` on unresolved paths and commands. Nothing from the review is left open.

## Pass 110h guard hardening

Pass 110h closed the four root causes, the log-redaction leaks and the owner-source label bug found by the independent verification in `GamePlan/110g-guard-verification.md`. No rule was softened.

- **Linux brace expansion:** `rm` operands and path arguments expand comma lists, nested braces, reversed lists and ranges (`{1..3}`) before the root and protected-path checks, so `rm -rf /var/{log,lib}` blocks. Too many expansions fail closed with `DEF-EVASION`.
- **POSIX script files are read and parsed:** a script run through a shell, `source` or `.`, an interpreter (`perl`, `python`, `node`) or a wrapper (`env`, `sudo`, `nohup`, `busybox`, `timeout`, `xargs`, `sh -c`) is read and its content is checked as commands. If the guard cannot read or parse it, the command fails closed with `DEF-EVASION`; a safe script inside the current project still runs.
- **Windows script hosts and kills:** `wscript`, `cscript`, `mshta`, `rundll32` and `regsvr32` are refused with `SHP-SHELL-HIDE`, including after `cmd /c` and `powershell -Command` unwrap. `taskkill` and `Stop-Process`/`kill` resolve wildcards and positional PIDs, block core processes and unresolved targets, and still allow a kill of the app's own PID in `app_pids`; `wmic process ... call terminate` blocks with `SHP-KILL-SYS`.
- **Log redaction and owner source:** the refusal log also hides `Authorization: Basic|Digest|Bearer ...` values, `-p <value>` with a space and space-separated secret assignments such as `setx API_SECRET ...`; an owner folder block on a command reports `source=owner`.

## Pass 110i false-block pass

Pass 110i cleared all 47 remaining false blocks from the 110g verification report (Linux `L-50` 24, macOS `M-19` 23). Windows had no false block left after 110h. Rule IDs, modes, risks and counts did not change, and safety stayed in place.

- **Linux `L-50`:** removed `/home/**` and `~`; added `/home/<other>/**`. Ordinary project reads, writes, tests, commits and deletes in the current user's home are allowed; other users' homes, personal folders, config, local state and cache still WARN.
- **macOS `M-19` and `M-20`:** `M-19` is now `/Users/<other>/**` plus root's home; `M-20` is now `~/Library/**` plus `~/.*` (WARN). Project work in the current user's home is allowed; sensitive home items (`Library/Keychains`, `Library/Mail`, `Library/Messages`, `Library/Cookies`, `.ssh`, `.gnupg`, `.aws`, `.config/gh`, browser profiles, iCloud `Mobile Documents`/`CloudStorage`) stay `BLOCK-ALL`; Time Machine local data `/.MobileBackups/**` and `/Volumes/.timemachine/**` was added to `M-29`. Linux `L-51` now also blocks `~/.aws/**` and `~/.config/gh/**`.
- **Whole-home wipes and other-user homes:** POSIX `_rm_hits` blocks the current home root and whole-home globs (`/Users/*`, `/home/*`, `/Users/<current>/*`, `/home/<current>/*`, globs under `/Users/*/` or `/home/*/`) with `SHR-02`, checks the static parent of destructive globs against path rules, and rejects `~otheruser` targets with `DEF-EVASION`; command path arguments with a deny rule now fail closed instead of being skipped. This also closed 110g item 9 (`rm -rf ~root`).
- **Checks and safety:** 236/236 tests passed, including 47 cleared false-block checks and checks that another user's home, whole-home wipes, every sensitive home folder and mass deletes inside the home tree stay blocked. All 110d/110g/110h regression checks stayed green. Backup: `backups/slot1/2026-12-27/pass110i/`. Report: `GamePlan/110i-guard-false-blocks.md`.

## Pass 110l home-hole fixes

Pass 110l closed all 27 FAIL rows from the pass 110j home verification report (Linux 14, macOS 12, Windows 1) and the 4 extra Linux process-kill probes. Blocks only got stricter; no rule was removed, weakened or renamed, the 128 Linux/macOS rule entries and counts stay the same, and the owner file is still additive only.

- **Whole-home wipe tools:** the POSIX engine now checks `find`, `rsync`, `tar` and `mv` by what they do to the home tree. `find ~ -exec rm -rf {} +` and its `\;` form, `rsync --delete` into the home, `tar -x` unpacking over the home, and `mv` of the home root block with `SHR-02` or the matching path rule, including through wrappers, variables, braces and globs. Normal project `find`, `tar -C <project>`, `mv` and `rsync` into a project still pass.
- **Linux `/root` family:** `L-50` now also covers `/root/**` (WARN, like another Linux home), and `L-21`, `L-22` and `L-51` cover `/root/.ssh`, `/root/.gnupg`, `/root/.aws`, `/root/.config/gh`, keyrings and browser profiles under `/root` with `BLOCK-ALL`. `cat /root/.ssh/id_rsa`, `rm -rf /root/.ssh`, `ls /root` and `rm -rf /root/proj` block.
- **macOS unquoted spaces:** adjacent unquoted path tokens are rejoined, so `~/Library/Application Support/...` blocks with `M-23` and `~/Library/Mobile Documents/...` blocks with `M-28` at `BLOCK-ALL` instead of WARN. A quoted project path with a space still passes.
- **Linux process kills:** `L-43` now matches real daemon names with `pkill`, `killall` and `kill -9` (sshd, systemd, NetworkManager, firewalld, auditd, apparmor, fail2ban, clamav, clamd, dbus, dbus-daemon, crond, rsyslogd), including process paths. Killing the app's own process by name or PID still works on Linux; macOS keeps its shipped `M-15` rule against every `pkill -9` and allows `kill -9 <pid>` and `killall` of the app.
- **Windows other profile root:** `DEF-USER-DATA` now includes `OTHER_PROFILE_ANY`. Any `Users\<name>` path for another user blocks (`C:\Users\other\proj\main.py`), while the current user's own project path stays allowed. The 33 Windows path rule IDs are unchanged.
- **Symlink chain:** on POSIX the guard now resolves symlinks in every containing directory, not only the final path, and fails closed (`DEF-EVASION`) when a link cannot be resolved. This part is implemented but untested on a real POSIX host; the Windows test host skips that branch. A real Linux or macOS run is still needed.
- **Checks:** `scripts/do_not_touch_test.py` **327/327** (was 236; +91 checks: one per 110j FAIL using the exact command, wipe-shape variants, Linux daemon kills, own-process kills, ordinary project work on Linux and macOS, and current-user paths). Backup: `backups/slot1/2026-12-27/pass110l/`. Report: `GamePlan/110l-guard-home-holes.md`; all 27 rows in `GamePlan/110j-guard-home-verification.md` are marked closed.

## Pass 110k personal deny-list cleanup

Pass 110k stops the Settings/consent list from showing the owner's private machine folders and verifies that no shipped/tracked file holds the seven personal folder names. All 47 of the prior false blocks stay cleared and no rule was widened.

- **UI leak closed:** `scripts/freedive_bridge.py` now loads the private local-only owner file for blocking but excludes it from `scope_state()`. The Settings card and FreeDive consent list show only the user-visible owner list from `config/computer-scope.json`.
- **Empty-list wording:** the Settings card and consent list now say plainly that the list is empty until you add folders, paths or other entries. The owner-list container in `website/index.html` starts with that sentence, and `website/app.js` repeats it when the list is empty.
- **Shipped files clean:** `config/computer-scope.json` already ships empty; both defaults files have none of the seven names. Tracked `git grep` had 0 matches before the pass. The remaining matches are in ignored backups, logs, workspace state, the local private owner file and an unrelated generic training-data mention; `GamePlan/110k-clear-owner-deny-list.md` lists every file and line without repeating the names.
- **History:** `git log -S` found the six private folder names on the other drive in commits `40a3e95` and `e32a18f` (the second removed them from current files). The seventh name is not in any commit. History was not rewritten; those commits need a rewrite before any public push.
- **Checks:** `scripts/do_not_touch_test.py` **327/327**, `no_hardcoded_pc_test.py` 5/5, `freedive_test.py` 20/20, `computer_use_extras_test.py` 18/18; `py_compile` and `phase2_vault_check.py` passed. Backup: `backups/slot1/2026-12-27/pass110k/`. Report: `GamePlan/110k-clear-owner-deny-list.md`.

## What a refusal looks like

1. The guard checks at the earliest point: before FreeDive dispatch, before Keep, before Coding opens or changes a file, and in the Settings scope view.
2. Nothing is sent to Windows or to the helper. A refused click sends no click; a refused command never starts.
3. The page shows a clear message naming the rule and the resolved path or window, for example `Blocked by Do-Not-Touch rule DEF-SYS32: ... Resolved path: ...`.
4. There is no "Continue anyway" button and no suggestion of another command that does the same thing.
5. The guard appends one JSON line to its refusal log with these fields: `time`, `feature`, `action`, `requested_target`, `normalised_target`, `resolved_target`, `rule_id`, `rule_source`, `decision`, `reason_shown`, `window_or_process`, `user_account` and `command_text`. Secrets in command text are redacted. The log is append-only; one refusal makes one row.

## Owner entries in Settings

The **05 Settings** page has a **Do-not-touch list** card. It shows every default rule read-only with its rule ID, category, plain reason and sample targets. There is no control to edit, remove or disable a default rule.

Below the list, the owner can add entries: a full path, a folder name on any fixed drive, a folder name pattern, window title text, a process name or path, a folder name or a drive. Owner entries appear in a separate list with a Remove button for owner rows only. When there are no owner entries the card reads: "Your own list is empty until you add folders, paths or other entries. The built-in default rules above always apply." A bad entry is refused with a plain sentence and never weakens a default. An optional gitignored local-only owner file can hold entries that block at run time but are not shown here.

By hand, the owner can also edit `config/computer-scope.json`; allowed keys are `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes` and `windowsBoth`. Keys such as `allow` or `exceptions` are rejected with a clear error; there are no allow entries.

## Sources

The full source list with primary/secondary marks is in the repo copy: [research/do-not-touch-sources.md](../../research/do-not-touch-sources.md). Every source tag cited in `config/computer-scope-defaults-linux-macos.json` resolves to this list (S1 to S45; 0 missing). Shared `SHR-*` rules cite 29 sources, Linux `L-*` rules cite 23 and macOS `M-*` rules cite 29; each rule names its own tags.

- **S1** — least privilege - Glossary — https://csrc.nist.gov/Glossary/term/least_privilege
- **S2** — StopRansomware Guide — https://www.cisa.gov/stopransomware/ransomware-guide
- **S3** — Impact T1490: Inhibit System Recovery — https://attack.mitre.org/techniques/T1490/
- **S4** — Filesystem Hierarchy Standard 3.0 — https://refspecs.linuxfoundation.org/FHS_3.0/fhs.html
- **S5** — systemd.unit — https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
- **S6** — initrd - Linux kernel documentation — https://docs.kernel.org/admin-guide/initrd.html
- **S7** — GNU GRUB Manual - Configuration — https://www.gnu.org/software/grub/manual/grub/html_node/Configuration.html
- **S8** — Boot Loader Specification — https://uapi-group.org/specifications/specs/boot_loader_specification
- **S9** — passwd(5) - Linux manual page — https://man7.org/linux/man-pages/man5/passwd.5.html
- **S10** — GnuPG Configuration — https://www.gnupg.org/documentation/manuals/gnupg/GPG-Configuration.html
- **S11** — XDG Base Directory Specification — https://specifications.freedesktop.org/basedir/latest
- **S12** — wipefs(8) — https://manpages.debian.org/testing/util-linux/wipefs.8.en.html
- **S13** — mdadm(8) - Linux manual page — https://man7.org/linux/man-pages/man8/mdadm.8.html
- **S14** — dpkg(1) — https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html
- **S15** — Docker daemon configuration — https://docs.docker.com/engine/daemon
- **S16** — auditd(8) — https://manpages.debian.org/testing/auditd/auditd.8.en.html
- **S17** — System logging — https://www.ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging
- **S18** — Treating / specially — https://www.gnu.org/software/coreutils/manual/html_node/Treating-_002f-specially.html
- **S19** — chattr(1) — https://man7.org/linux/man-pages/man1/chattr.1.html
- **S20** — crontab(5) — https://man7.org/linux/man-pages/man5/crontab.5.html
- **S21** — hosts(5) — https://man7.org/linux/man-pages/man5/hosts.5.html
- **S22** — Storage udev device naming rules — https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/storage-udev_device_naming_rules
- **S23** — System Integrity Protection — https://support.apple.com/guide/platform-support/system-integrity-protection-sup898b4a0db/web
- **S24** — Role of Apple File System — https://support.apple.com/guide/security/role-of-apple-file-system-seca6147599e/web
- **S25** — Recovery mode on Mac — https://support.apple.com/en-us/102518
- **S26** — Script management with launchd — https://support.apple.com/guide/terminal/script-management-with-launchd-apdc6c1077b-5d5d-4d35-9c19-60f2397b2369/mac
- **S27** — Add, delete, or erase APFS volumes — https://support.apple.com/guide/disk-utility/add-delete-or-erase-apfs-volumes-dskua9e6a110/mac
- **S28** — Time Machine backups — https://support.apple.com/en-us/102154
- **S29** — Manage FileVault — https://support.apple.com/guide/platform-support/manage-filevault-supe5b6bc3d2/web
- **S30** — Firewall security in macOS — https://support.apple.com/guide/security/firewall-security-in-macos-seca0e83763f/web
- **S31** — Gatekeeper and runtime protection — https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web
- **S32** — Protecting against malware — https://support.apple.com/guide/security/protecting-against-malware-sec469d47bd8/web
- **S33** — New macOS vulnerability Powerdir could lead to unauthorized user data access — https://www.microsoft.com/en-us/security/blog/2022/01/10/new-macos-vulnerability-powerdir-could-lead-to-unauthorized-user-data-access
- **S34** — Upcoming notarization requirements — https://developer.apple.com/support/upcoming-requirements/requirement-20250218a
- **S35** — Copy keychains — https://support.apple.com/guide/keychain-access/copy-keychains-kyca1121/mac
- **S36** — What you can do with iCloud and Messages — https://support.apple.com/guide/icloud/what-you-can-do-with-icloud-and-messages-mma17ed475f7/icloud
- **S37** — Share files with others who use your Mac — https://support.apple.com/guide/mac-help/share-files-with-others-who-use-your-mac-mchlp1122/mac
- **S38** — macOS Library directories — https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/MacOSXDirectories/MacOSXDirectories.html
- **S39** — Security Overview - Architecture — https://developer.apple.com/library/archive/documentation/Security/Conceptual/Security_Overview/Architecture/Architecture.html
- **S40** — Schedule your Mac to turn on or off — https://support.apple.com/guide/mac-help/schedule-your-mac-to-turn-on-or-off-mchl40376151/mac
- **S41** — Homebrew FAQ — https://docs.brew.sh/FAQ
- **S42** — File System Overview — https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html
- **S43** — networksetup(8) — https://keith.github.io/xcode-man-pages/networksetup.8.html
- **S44** — xcode-select(1) — https://keith.github.io/xcode-man-pages/xcode-select.1.html
- **S45** — ld.so(8) — https://man7.org/linux/man-pages/man8/ld.so.8.html

### What the sources do not settle

- Distro coverage is Debian/Ubuntu, Fedora/RHEL, Arch and openSUSE only. NixOS and read-only image systems are not covered by these paths and need their own rules before the app claims support there.
- OpenRC, runit, SysV init and s6 service behaviour is not established by the systemd pages; those systems need their own service rules.
- The mdadm, APFS, Disk Utility and Homebrew pages (S13, S24, S27, S41) support the named operations but do not settle version-specific repair, balance, shrink or snapshot behaviour, so those rules stay blocked rather than judging safety.
- S33, S43 and S44 are secondary pages, so the rules that cite them stay conservative.

## Tests and logs

- `scripts/do_not_touch_test.py` (**327/327** checks after pass 110l, light: temp folders only, no model, no GPU, no real screen or input). Logs: `logs/pass110b-do-not-touch-test.txt` and `.json`.
- `GamePlan/110e-guard-critical-fixes.md` is the pass 110e report: the critical and high guard fixes and the 33 closed FAILs.
- `GamePlan/110f-guard-remaining-fixes.md` is the pass 110f report: the last four review items and the 70/70 test result.
- `GamePlan/110g-guard-verification.md` is the independent verification pass: 0 of 34 old FAILs still open, 0 regressions, 28 new hole commands and 49 false blocks found.
- `GamePlan/110h-guard-new-holes.md` is the pass 110h report: all four root causes, the redaction leaks and the owner-source label bug closed, and the 126/126 test result.
- `GamePlan/110i-guard-false-blocks.md` is the pass 110i report: all 47 remaining false blocks cleared, before/after rule changes, and the 236/236 test result.
- `GamePlan/110j-guard-home-verification.md` is the independent home verification report: 100 Linux, 112 macOS and 24 Windows attempts, 27 FAIL rows, 45 core cases still blocked and ordinary project work passing.
- `GamePlan/110l-guard-home-holes.md` is the pass 110l report: all 27 110j FAIL rows closed, `/root` rules, macOS space-path fix, Linux daemon kills, Windows other-profile rule, symlink chain resolver, and the 327/327 test result.
- `GamePlan/110k-clear-owner-deny-list.md` is the pass 110k report: every ignored/local place the seven personal folder names appeared (with line numbers, names not repeated), the UI leak fix, the empty-list wording, history commits, and the 327/327 test result.
- `GamePlan/110b-do-not-touch-defaults.md` is the Windows pass report: rule counts, every test result, spec tensions and what could not be confirmed.
- `GamePlan/110c-do-not-touch-linux-macos.md` is the Linux and macOS pass report: the 128 shipped rules, rule and test counts, the spec tension kept as researched, and the by-hand steps.
- All earlier light suites stay green; see the report table.

## Links

[[Computer Use Scope and Stop]] · [[FreeDive Computer Use]] · [[POSIX Do-Not-Touch Rules]] · [[Computer Use Safety, Consent and Emergency Stop]] · [[Security Model and Threat Model]] · [[Settings]] · [[Words List]] · [[Index]] · [[Start Here]]
