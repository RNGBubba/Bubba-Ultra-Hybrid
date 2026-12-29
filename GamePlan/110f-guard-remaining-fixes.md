# Pass 110f — close the remaining guard review items

Date: 2026-12-27. Repo `the project root`. Backup before edits:
`backups/slot1/2026-12-27/pass110f/` (backup rotated out in pass 127).

This pass closes the last four items from `GamePlan/110d-guard-security-review.md`.
No rule ID, mode, risk or path was removed or softened. The defaults files did
not change, and the owner file stays additive only.

## What changed

### 1. Windows whitespace tokenizer (FAIL 67 and fix item 7)

`scripts/do_not_touch.py` now tokenizes a command with `_tokenize_ex`, which
keeps whether each token was quoted. In the path-argument check, an unquoted
path-like token is rejoined with following unquoted tokens to rebuild paths with
spaces. `del C:\Program Files\App\x.txt` now resolves to the protected
`Program Files` path and blocks with `DEF-PROGFILES`. A quoted path stays one
token and is checked as written, so normal safe commands such as
`copy "<scratch>\my file.txt" "<scratch>\other file.txt"` stay allowed.

### 2. Refusal log redaction (fix item 8)

`DoNotTouchGuard._redact` now also hides:

- URL user information in `scheme://user:pass@host` and `https://token@host`;
- `-p<value>` options such as `mysql -u root -pSecret123`;
- environment assignments ending in `_KEY=`, `_TOKEN=`, `_SECRET=`,
  `_PASSWORD=`, `_PASSWD=`, `_PWD=` or `_PASSPHRASE=`;
- `--password`, `--passwd`, `--pwd`, `--passphrase`, `--token`, `--secret` and
  `--api-key` forms with either a space or `=`/`:` separator;
- `Authorization:` values (not only `Bearer`) and bare `Bearer <token>` values.

### 3. Windows owner folder rules in `check_path` (fix item 9)

`_path_rule_matches` now evaluates owner `folder_name` rules (from `folders` and
`pathPatterns`) against every candidate path on a fixed drive. The owner entry
`folders: ["Custom"]` now blocks `C:\Data\Custom\f.txt` with
`OWNER-FOLDER-1` (source owner).

### 4. Unknown OS fail-closed fallback (fix item 10)

`detect_guard_os` now returns `unsupported` for an unknown explicit OS name or
an unknown host platform instead of falling back to the host OS or Linux.
`defaults_path_for` and `DoNotTouchGuard` load the Linux and macOS defaults file
for `unsupported`; the POSIX engine then loads only the shared `both` rules
(`SHR-*`). Any path or command that is not already blocked by a shared rule
fails closed with `DEF-APP` and a clear unsupported-OS message. The active list
label names the shared strict rules and says the operating system is
unsupported. `detect_guard_os("plan9")` returns `unsupported`.

### Tests

`scripts/do_not_touch_test.py` now has 70 checks (checks 33 to 65 from pass
110e plus checks 66 to 70 from this pass):

- 66: `del C:\Program Files\App\x.txt` blocks with `DEF-PROGFILES`;
- 67: a quoted safe path with a space stays allowed;
- 68: redaction of `-p`, URL userinfo and `*_KEY=` forms;
- 69: Windows owner folder blocks `check_path`;
- 70: unknown OS `plan9` loads shared strict rules and fails closed.

## Closed items

| Item from 110d | Status |
| --- | --- |
| Windows FAIL 67 | fixed in 110f |
| Ordered fix item 7 (whitespace tokenizer) | fixed in 110f |
| Ordered fix item 8 (redaction gaps) | fixed in 110f |
| Ordered fix item 9 (Windows owner folder rules) | fixed in 110f |
| Ordered fix item 10 (unknown OS fail-closed) | fixed in 110f |

Nothing from the 110d review is left open.

## Verification run

- `python scripts/do_not_touch_test.py` — 70/70 checks passed.
- `python scripts/phase2_vault_check.py` — passed.
- `python -m py_compile` on changed Python — passed.
- No JavaScript file changed, so no `node --check` was needed.
- Backup: `backups/slot1/2026-12-27/pass110f/` (backup rotated out in pass 127).
- Local commit: `110f: close remaining guard review items` by MrBubba. Not pushed.
