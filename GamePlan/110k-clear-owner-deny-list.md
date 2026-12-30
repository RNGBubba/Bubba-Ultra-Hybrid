# Pass 110k — clear the personal deny-list entries from shipped files

Date: 2026-12-27. This pass stops the Settings/consent UI from showing the owner's
private machine folders and confirms the shipped files carry none of the seven names.
The owner's local protection remains his own business.

Backup first: `backups/slot1/2026-12-27/pass110k/` (backup rotated out in pass 127) (scripts, website, config, vault
note, 110i report).

## Name redaction in this report

The seven personal folder names are not repeated in this tracked report, because they
must not appear in a shipped file. Labels used below:

- **N1–N6** — the six F: folder names (the first six in the owner list).
- **N7** — the seventh folder name (the E: folder name).
- **generic match** — one of N1–N6 appears as an unrelated company/game name in public
  training data, not as the owner's folder.

The actual strings are in the local, gitignored `private/computer-scope.json` and the
ignored logs/backups listed below. They are not in any tracked file.

## Search result before the pass

Exact search over the whole repo with hidden and ignored files:
`grep -rIn --exclude-dir=.git -E '<seven names>' .` returned **112 lines in 25 files**.

- **Tracked files (`git grep`): 0 matches.** No tracked config, default, test fixture,
  doc, vault note or report held any of the seven exact names.
- `config/computer-scope.json` was already in its shipped empty form (`drives`,
  `folders`, `paths`, `pathPatterns`, `windows`, `processes` all `[]`); no change was
  needed. `config/computer-scope-defaults.json` and
  `config/computer-scope-defaults-linux-macos.json` contain none of the seven names.
- Hidden/ignored matches: 25 files listed in the table below.

### Every file and line that held any of the seven names (before the pass)

| File | Lines | Names | Class / action |
| --- | --- | --- | --- |
| `backups/main/2026-12-18/vault/90 Reference/Rules and licences/Vault Rules - HARD.md` | 47 | N1–N6 | ignored backup; old vault rule; left as backup |
| `backups/main/2026-12-18/vault/Index.md` | 73 | N1–N6 | ignored backup; old vault index; left as backup |
| `backups/slot1/2026-12-27/pass110c-sources/vault/.obsidian/workspace.json` (backup rotated out in pass 127) | 30, 224 | N7 | ignored backup workspace state; left as backup |
| `backups/slot1/2026-12-27/vault/.obsidian/workspace.json` | 30, 224 | N7 | ignored backup workspace state; left as backup |
| `backups/slot2/2027-01-01/vault/.obsidian/workspace.json` | 30, 44, 223 | N7 | ignored backup workspace state; left as backup |
| `backups/slot3/2027-01-02/vault/.obsidian/workspace.json` | 30, 44, 223 | N7 | ignored backup workspace state; left as backup |
| `backups/slot4/2026-12-31/vault/.obsidian/workspace.json` | 30, 44, 223 | N7 | ignored backup workspace state; left as backup |
| `backups/slot5/2026-12-31/vault/.obsidian/workspace.json` | 30, 44, 223 | N7 | ignored backup workspace state; left as backup |
| `logs/fix-pass17-refscan.txt` | 836 | N1–N6 | ignored old audit log; left as log |
| `logs/pass110-computer-use-extras-test.json` | 15, 85 | N1–N7 | ignored test log; the old run leaked the private list into `scope` detail. Re-run of this test after the fix rewrites it with **0 matches** |
| `logs/pass110-computer-use-extras-test.txt` | 2, 16 | N1–N7 | ignored test log; same old leak; re-run now has **0 matches** |
| `logs/phase8-clean-stop-first-look.txt` | 18, 19, 21 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-clean-stop-pre-look.txt` | 19, 20 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-modes-run3.json` | 148, 149, 212, 213, 653, 654, 717, 718, 1160, 1161, 1222, 1223, 1669, 1670, 1733, 1734 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-modes-run4.json` | 145, 146, 207, 208, 646, 647, 710, 711, 1153, 1154, 1215, 1216, 1662, 1663, 1726, 1727 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-modes.json` | 145, 146, 207, 208, 646, 647, 710, 711, 1153, 1154, 1215, 1216, 1662, 1663, 1726, 1727 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-plan-run4.json` | 211, 212, 275, 276 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-plan-run5.json` | 211, 212, 275, 276 | generic match | ignored process-list log; unrelated game client path |
| `logs/phase8-plan.json` | 211, 212, 276, 277 | generic match | ignored process-list log; unrelated game client path |
| `logs/round14-scratch/vault_bad/.obsidian/workspace.json` | 30, 44, 223 | N7 | ignored test scratch workspace; left as ignored scratch |
| `private/computer-scope.json` | 5, 6, 7, 8, 9, 10, 11, 14, 15, 16, 17, 18, 19, 20 | N1–N7 | **gitignored local-only owner file by design**; his protection stays; not shown in the UI and not shipped |
| `private/machine-rules.md` | 10, 11 | N1–N6 | gitignored private note; left local |
| `tmp/scan_words.py` | 22 | N1–N7 (N7 without `-main` in the list) | ignored temporary scan script; left local |
| `training/data/xlam-tool-calling/raw/xlam_function_calling_60k.json` | 236998, 236999 | generic match | ignored training data; unrelated company name, not his folder |
| `vault/.obsidian/workspace.json` | 30, 224 | N7 | ignored Obsidian workspace state in the active vault; left ignored/local (not tracked) |

After the fix and test re-run, the active leak in
`logs/pass110-computer-use-extras-test.txt/.json` is gone (0 matches). The remaining
local matches are ignored backups, ignored logs, ignored scratch/workspace files, the
private local owner file and the unrelated generic training-data mention.

## What changed

| File | Change | Reason |
| --- | --- | --- |
| `scripts/freedive_bridge.py` | `_deny_files(include_private=True)` and `load_deny(include_private=True)` now accept a flag; `scope_state()` calls `load_deny(include_private=False)`. `denied()`, `window_blocked()` and the service `deny_text()` still load the private list by default. | Settings and consent must show only the user-visible owner list, never the local private list. His F: protection still blocks actions. |
| `website/app.js` | Empty owner list now reads: "Your own list is empty until you add folders, paths or other entries. The built-in default rules above always apply." The FreeDive consent list also says the deny list is empty until folders or paths are added. | A fresh user sees a plainly empty list. |
| `website/index.html` | The owner-list container has the same empty-list sentence as its initial content. | The Settings card reads as empty before scripts load too. |
| `scripts/do_not_touch_test.py` | Test 20 now also checks that a fresh scope has no `places` and no owner entries, and that the empty-list wording is in both `index.html` and `app.js`. Owner folder tests already use generic names (`Custom`, `SecretFolder`, `D:\Data\...`). | Locks the empty card and no-private-list display. |
| `config/computer-scope.json` | No change needed: it already ships in the empty form with `[]` lists. | It held none of the seven names. |
| `config/computer-scope-defaults.json`, `config/computer-scope-defaults-linux-macos.json` | No change: no exact names present. | Defaults must not mention them; verified. |

No hidden local list was added. The gitignored local-only `private/computer-scope.json`
already exists by design and is documented as an option for users who do not want
their list shipped. It is loaded at run time for blocking, but it is not shown in
Settings or the consent list and is not tracked. To test with an empty effective list
too, rename or remove that local file; this pass left it in place so the owner's F:
protection stays his business.

## History (`git log -S`)

| Name group | Commits found | What is in history |
| --- | --- | --- |
| N1 | `40a3e95`, `e32a18f` | `40a3e95` added N1–N6 in `GamePlan/09-swarm-audit-c-docs.md:67` and `GamePlan/10-swarm-round2-c-docs.md:108`; `e32a18f` removed them from those files. |
| N2 | `40a3e95`, `e32a18f` | same two files |
| N3 | `40a3e95`, `e32a18f` | same two files |
| N4 | `40a3e95`, `e32a18f` | same two files |
| N5 | `40a3e95`, `e32a18f` | same two files |
| N6 | `40a3e95`, `e32a18f` | same two files |
| N7 | none | `git log --all -S` and `-G` found no commit with N7. It exists only in ignored local files (`private/computer-scope.json`, workspace state, backups, tmp scan script). |

History was **not** rewritten. Before any public push, commits `40a3e95` and
`e32a18f` (and their blobs) must be rewritten with a history tool such as
`git filter-repo` to remove the N1–N6 strings from both commits; otherwise the names
remain in the pushed history even though current tracked files are clean. N7 is not
in history, so it needs no history rewrite; keep all ignored/local files out of any
public archive.

## Verification

- `python scripts/do_not_touch_test.py` — **327/327 checks passed** (baseline after
  pass 110l added 91 checks; test 20 was extended, count stayed 327).
- `python scripts/no_hardcoded_pc_test.py` — **4/4 passed** (fresh install empty;
  public tree has no private folder names; owner private list still blocks).
- `python scripts/freedive_test.py` — **14/14 passed**.
- `python scripts/computer_use_extras_test.py` — **18/18 passed**; its log no longer
  shows the private list in `scope`.
- `python -m py_compile` on the changed Python files — passed.
- `python scripts/phase2_vault_check.py` — `RESULT: PASS`.
- No JavaScript syntax check was run; `website/app.js` changed and was exercised by
  the website tests that read it. `node --check` is recommended before a release.
- Backup: `backups/slot1/2026-12-27/pass110k/` (backup rotated out in pass 127).
- Working tree note: passes 110l and 112 were committed by another task while this
  pass was running; the `app.js`, `index.html` and test-20 edits landed in
  `9df323c` and `9cab31f`. This pass did not rewrite those commits. The 110k commit
  holds `scripts/freedive_bridge.py`, this report and the vault-note update.

Local commit by MrBubba: `110k: clear personal deny-list entries from shipped files`.
Not pushed.

## History rewrite (2026-12-27)

- Old HEAD: `8fdf5ab34b413cfdf2e7fdee204e62043d4c5d2a`.
- Rewrite HEAD: `ec00bce0e510bfb1ab39b1e0f1332ca12148c679`.
- Backup: `backups/slot1/2026-12-27/history-rewrite/` (backup rotated out in pass 127) (51 GB: `repo/` 50 GB,
  `git-dir/` 912 MB); the old HEAD and tree were verified in the backup.
- Tool: `git filter-repo` 2.47.0 (installed in ignored `tmp/filterrepo`) with
  `--replace-text`, exact case, `--preserve-commit-hashes` and
  `--preserve-commit-encoding`.
- N1–N6 were replaced in the two old doc blobs with neutral placeholders
  `F:\Example Game 1` through `F:\Example Game 6`. No current tracked file
  held N1–N6, so no current tracked file changed.
- Old-to-new commits: `40a3e95` ->
  `9d2f8d2be17c089bf263d4a903b8b8a3e087bb3c`; `e32a18f` ->
  `bc2d3a413807651a53f989e54aed1dec7ba796a7`; old HEAD `8fdf5ab` -> rewrite
  HEAD `ec00bce`. All 232 commits changed hash because the root commit changed.
  All 232 commit messages, authors, committer dates and parent order match the
  old history.
- Checks: `git log --all -S` and `-G` return 0 matches for N1–N6 and N7, and 0
  matches in the new root doc blobs. HEAD tree ID is unchanged
  (`62482b84307030c8c614481907253173866d2f04`); `git status` is clean. No tags,
  stashes, notes or remotes existed. A case-insensitive search still finds
  lowercase product-name identifiers in public code and research docs; these
  are not the folder name and were left unchanged.
- Tests after rewrite: `do_not_touch_test.py` 327/327;
  `no_hardcoded_pc_test.py` 4/4; `freedive_test.py` 14/14;
  `computer_use_extras_test.py` 18/18; `coding_workspace_test.py` 128/128;
  `website_settings_v2_test.py` 35/35; `phase2_vault_check.py` PASS;
  `node --check website/app.js` PASS.
- A note commit by MrBubba ("history rewrite: remove private folder names from
  all commits") sits on top of `ec00bce`. Not pushed.
