# 125 — Second walkthrough fixes

Date: 2026-12-27. Base: `c3af55e4f40c4068b7d54a1c53ad3e9a58ff9582`.
Source list: `GamePlan/124-second-walkthrough.md`.

## Result

**13 of 13 problems fixed. 0 skipped.** All four pass 118 caveats are also fixed.
The other chat's uncommitted files (`scripts/finetune_service.py`, `scripts/finetune_bench_test.py`, `scripts/website_service.py`) were not edited or staged. F6's backend change is in the clean `scripts/benchmark_service.py`.

| Item | Fixed | What changed |
|---|---|---|
| F1 major | Yes | The public benchmark run form saves the picked benchmark/suite and size, restores the suite and size of the active or resumable run card, and reloads the saved card's suite with its item count after a refresh. New tests prove a refresh keeps the picked suite and `6 of 12` item count. The 390 px walk also found the form and long run-note URLs overflowed sideways; grid tracks and hint wrapping now keep the page at viewport width. |
| F2 major | Yes | Graph, J-Space and Memory service URL help each say they are the base URL of that local service the website calls, in one short sentence. |
| F3 major | Yes | Deleting the open Coding file clears its tab and changes the chat context chip to "No file open"; renaming or moving the open file updates the chip path. Model file changes refresh the tab and chip too. |
| F4 minor | Yes | The Settings help catalog no longer appends generated `(...; it is ...)` suffixes or generic "X setting for ..." rows; all 607 rows have one plain help sentence, including `models_dir`. |
| F5 minor | Yes | Stale tab numbers removed from the Agents lede and the Skills, MCP and Add a local server cards. |
| F6 minor | Yes | Stop stays enabled while a public run is paused and ends it without running another item; the run writes `stopped` to `run.json` and `progress.json`. |
| F7 minor | Yes | Deleting a custom theme, a skill or an MCP tool server asks in the shared confirm dialog before deleting. |
| F8 minor | Yes | The Auto-merge hint is two short sentences; the full snapshot, HF folder, Rollback, rotation and dry-run detail moved to the vault note. |
| F9 minor | Yes | A bad theme file says "That file is not valid JSON. Check that you picked a JSON theme file." with no JSON parser detail. |
| F10 polish | Yes | The Folders root row explains the dot as ". = the install folder". |
| F11 polish | Yes | Preset scan and preset add show "Use 8093 instead" once as the button action, not again in the status text. |
| F12 polish | Yes | Empty Send in Chat, Coding and Agents shows "Type a message first." and focuses the box. |
| F13 polish | Yes | Clean stores raise sentence-case errors, the API error display capitalizes clean first letters, Benchmarks uses "1 run" / "2 runs", and the Agents badge `aria-label` matches its tooltip. |

### Pass 118 caveats fixed

1. Agents badge `aria-label` now says "Some agents are not customized yet", the same as its tooltip.
2. Fine-tuner Auto-merge hint cut to two short sentences; detail is in `vault/60 Website/Trainer Website.md`.
3. Bad theme file shows plain words, not raw parser detail.
4. 390 px header measured 110.7 px in the browser after the compact CSS change (target about 111 px, was 138 px).

## Tests

Changed files were checked and the required suites were run from the working tree:

| Suite | Result |
|---|---|
| `scripts/do_not_touch_test.py` | 327/327 |
| `scripts/coding_workspace_test.py` | 128/128 |
| `scripts/website_settings_v2_test.py` | 35/35 |
| `scripts/website_settings_test.py` | 27/27 |
| `scripts/website_commands_test.py` | 51/51 |
| `scripts/freedive_test.py` | 14/14 |
| `scripts/computer_use_extras_test.py` | 18/18 |
| `scripts/public_suites_test.py` | 9/9 |
| `scripts/walkthrough_fixes_test.py` | 18/18 |
| `scripts/notices_test.py` | 16/16 |
| `scripts/public_bench_controls_test.py` | 10/10 |
| `scripts/phase2_vault_check.py` | PASS |
| `node --check website/app.js` | PASS |

`scripts/walkthrough_fixes_test.py` grew from 3 to 18 checks: 15 new pass 125 checks (one or more for each fix) plus the 3 pass 118 checks. `scripts/doc_truth_checks.py` registry now records `walkthrough_fixes_test.py` as 18/18.

## Browser re-walk

Walked the affected pages at 1440, 1366, 768 and 390 px in light and dark themes (8 combinations) against a temporary copy of the site on port 8091. The six 1440/1366/768 combinations ran 21 checks each and the two 390 combinations ran 22 (the extra check is the compact header height); all 8 combinations passed (170/170 checks), with 0 page errors and no horizontal overflow.

Screenshots for every fix and caveat are in `logs/125-walkthrough-fixes/` (144 PNG files, 18 per viewport/theme combination) with the machine-readable detail in `logs/125-walkthrough-fixes/results.json`. Checks confirmed:

- F1: paused BFCL-style quick card, run form kept BFCL-style and `Quick sample: 6 of 12 items` after refresh.
- F2/F4: Graph/J-Space/Memory URL help says what each field is; search results have no generated suffix or generic row.
- F3: open file chip follows rename, then clears to "No file open" after delete.
- F5: no stale tab numbers; updated "Chat or Coding" copy is present.
- F6: paused Stop is enabled with the paused-run label; Pause is disabled and Resume is enabled (Stop was not clicked in the browser walk; its behavior is covered by `walkthrough_fixes_test.py`).
- F7: theme, skill and MCP Delete each open the confirm dialog (dialogs cancelled, nothing deleted).
- F8: Auto-merge hint is two short sentences.
- F9: invalid theme upload shows the plain message.
- F10: root row shows ". = the install folder".
- F11: scan result contains `Use 8093 instead` once on the llama.cpp busy row.
- F12: empty Send shows "Type a message first." in Chat, Coding and Agents.
- F13: Benchmarks summary has proper plural on disk and no `run(s)`; error text is sentence-case.
- Caveats: badge label matches tooltip; 390 px top bar height is 110.7 px; bad theme message plain; auto-merge hint short.
- Earlier walkthrough behavior held: coding chip, public form/card match, paused controls, confirmations, help, copy, header and no-overflow checks all passed in every combination, with the existing pass 118 checks in `walkthrough_fixes_test.py` also passing.

## Backup and state

- Backup: `backups/slot1/2026-12-27/pass125/` (backup rotated out in pass 127) (config and website data).
- Temp site, temp project, helper scripts and probe files were removed after the walk; real website data and benchmark runs were not changed by the walk.
- No model was loaded and nothing was pushed. The live site on 8089 was not restarted; the walk used the temporary site copy on 8091.
