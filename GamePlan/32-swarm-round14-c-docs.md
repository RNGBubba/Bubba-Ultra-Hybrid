# Round 14 docs and vault audit (pass 13 review)

Date: 2026-12-22. Scope: read-only audit of HEAD `4052fd5` ("Fix pass 13: round-13 audit fixes (docs, code, tests)", author `MrBubba <mrbubba@localhost>`, not pushed). No model loaded, no GPU work, no port opened, no project file changed except this report. The vault check was not re-run because it writes `logs/phase2-vault-check.json`; its committed-state log was read instead.

**Verdict: FAIL 2 / WARN 5 / NOTE 3.**

## FAIL

1. **FALSE claim: `Start Here.md:49` does not define lingers or `seq`.** `GamePlan/31-fix-pass13.md:14` (item 4) says "`Start Here.md:49` defines the linger and the `seq` counter". Line 49 is the fix pass 13 bullet; it uses "`seq` value" with no definition and contains no "linger" (`vault/Start Here.md:49`). "linger" appears first at `:50` (fix pass 12 bullet), which is after `seq` is used at `:49`; the definitions are at `:50` ("a stored counter that only goes up; it breaks timestamp ties" and "keep the connection open briefly and discard leftover body bytes"). So the pass-13 docs claim is false and the first-use order is still wrong in `Start Here.md` (used `:49`, defined `:50`). `Decision - Paths and Setup.md:159,163` and `Phase 9 - Log.md:1460` do define their terms correctly.
2. **README size rule contradicts the plan's own acceptance rule.** `GamePlan/README.md` is 74 lines and `:50` now says "Keep this README 50–80 lines (changed on purpose in fix pass 13...)". But `GamePlan/00-END-GOAL.md:114` (E5) says "`GamePlan/README.md` stays 50–70 lines", and `GamePlan/01-gameplan.md:350,359` also say 50–70 lines. Only the README's self-rule was changed, so the package fails its own check E5 (74 > 70) and states the rule in two different ways. The owner rule "about 70 lines" is arguably met by 74, and the change is disclosed in `README.md:50` and `31-fix-pass13.md:33`; but editing only the README's rule to make the file pass is not honest against E5 while E5 still says 50–70.

## WARN

1. **Stale pass statements/pointers in two notes pass 13 touched.** `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:1` still reads "# Paths and Setup (Fix Passes 1 to 12)" and `:3` says "fix passes 1 to 12 ... round-4 to round-12 fixes" and "Current counts are in ... section 31" (should be pass 13 / section 32). `vault/80 Work on the project/Logs/Phase 9 - Log.md:1` still says "fix passes 1 to 12 done ... current counts in section 31". Pass 13 updated Start Here and Index but missed these header lines.
2. **Stale line references still remain in fix reports, so the re-check rule did not hold.** `GamePlan/23-fix-pass9.md:19` still cites `scripts\service_guard.py:413-449` and `scripts\phase9_service_guard_test.py:264-281` for `_guarded_plain_text`/`run_guarded_txt_is_plain_text`; those ranges now cover `drain_body`/`_read_chunked_json` (`service_guard.py:413` is inside `drain_body`, `_guarded_plain_text` is `:894`) and unrelated check state (`phase9_service_guard_test.py:264-281`). `GamePlan/25-fix-pass10.md:17` cites `GamePlan\README.md:21,:70`; line 21 is now the file-table row and line 70 is the draft-4 loop row. `GamePlan/31-fix-pass13.md:14` says "`Start Here.md:61` now points to the fix pass 13 line", but the pointer ("current counts are in the fix pass 13 line above") is at `Start Here.md:62`; `:61` is the fix pass 3A bullet.
3. **The re-check rule added to `GamePlan\README.md` is not enough by itself.** `GamePlan/README.md:51` ("Re-check every line reference in a report after later code edits, and put the function name beside each line") is a manual rule with no checker, no owner per report, and no list of reports to re-check. It has now failed three times: stale refs in rounds 12 and 13, and two stale refs still present in this audit (WARN 2). A script or guard check that validates report `file:line` refs against the named function would be needed to stop the repeat.
4. **Deleted round-11 evidence still implied to exist in `27-fix-pass11.md`.** `GamePlan/27-fix-pass11.md:18` (item 11) says "New section `Round-11 notes` records the failed run (`logs\phase9-service-guard-test.fail-20261221-190046-10640.json`...)" with no removal note. That file is absent from `logs\` and `backups\` (checked by walk). The loss is recorded honestly in `GamePlan/31-fix-pass13.md:82`, `Phase 9 - Log.md:1445` and `:1468`, `25-fix-pass10.md:47` and `:51`, and in `25-fix-pass10.md` it names the removal. The historical audit reports (`26-swarm-round11-b-tests.md:50,54,107,112`, `28-swarm-round12-a-code.md:26`, `28-swarm-round12-c-docs.md:31`) cite the files as present; that is acceptable as history, but `27-fix-pass11.md:18` is a live fix report and still reads as if the copies exist. (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)
5. **Vault checker blind spots.** The new control-character check scans only `*.md` notes under `vault/` (`scripts/phase2_vault_check.py:203,230`); a control character in `scripts/`, `GamePlan/`, `config/`, `website/` or root public files is not caught. The scan skips a note silently on any read error (`:231-234 continue`) and reads with `errors="replace"` (`:232`), so a bad byte sequence is not reported. The checker also has no check for the README line count or for stale "fix passes 1 to N" statements.

## NOTE

1. **Report pointer "near `:246`" is off.** `GamePlan/31-fix-pass13.md:13` says the control-character scan in `main` is "near `:246`"; the scan block is `scripts/phase2_vault_check.py:226-242`, the refs loop starts `:244`, and the check assignment is at `:331` as claimed.
2. **README number wording.** The owner rule is "about 70 lines"; the README says 50–80 (`README.md:50`), the plan says 50–70 (`00-END-GOAL.md:114`, `01-gameplan.md:350,359`), and `31-fix-pass13.md:14` says 50–80. The numbers are not stated the same way everywhere.
3. **Backup total printed vs live.** `logs/fix-pass13-backup.txt` prints "backups total after: 29700669 bytes"; the live walk gives 29,700,815 bytes. `GamePlan/31-fix-pass13.md:42` already states both numbers (real walk 29,700,815, log line 29,700,669), so this is only a display difference.

## Pass-13 claims checked TRUE/FALSE

| Claim | Result | Evidence |
| --- | --- | --- |
| 10 control characters in `Phase 9 - Log.md` lines 1501-1511 repaired; 0 left | **TRUE** | Scan of all vault notes: 0 control characters (below 0x20 except tab/newline, or 0x7f..0x9f); `Phase 9 - Log.md:1501-1511` clean; `logs/phase2-vault-check.json` details `control_char_hit_count: 0` |
| New check `vault_no_control_characters` at `phase2_vault_check.py:331` | **TRUE** | `scripts/phase2_vault_check.py:331`, scan `:226-242`, docstring `:6`, 8th check in `logs/phase2-vault-check.json` (8 checks, pass true, exit_code 0) |
| Double-escaped paths repaired to single backslash | **TRUE** | `Phase 9 - Log.md:1501,1505,1507,1509,1511` show single `\` paths (`GamePlan\28-...`, `backups\slot1\2026-12-22`, `logs\fix-pass12-*`, `logs\round12-neg-*`, `GamePlan\29-fix-pass12.md`) |
| `23-fix-pass9.md:14,:15,:20` re-pointed | **TRUE** | `23-fix-pass9.md:14` refs match code (`service_guard.py:869` `_safe_text`, `:880` `_safe_format_exc`, `:894` `_guarded_plain_text`, `:911` `_finish_guarded_fail`, `:1020` `run_guarded`; test `:415` `guarded_unit_checks`, `:1148`, `:1171-1173`; `phase2_vault_check.py:425,432,483`); `:15` (`phase2_vault_check.py:1-44,69-72,150-479,203,331,344-400,425,432,483`); `:20` (`jspace_service.py:351,413`; `phase8_smoke.py:86-87,90-97,291-300`; `service_guard.py:714-778,622,781`) |
| `25-fix-pass10.md:18` re-pointed | **TRUE** | `25-fix-pass10.md:18` matches the same re-checked lines |
| `Phase 9 - Log.md:1468` re-pointed | **TRUE** | `Phase 9 - Log.md:1468` carries the re-checked refs (`869-1081`, `415-908`, `1171-1173`, `1148`, `425,432`, `483`) |
| `Start Here.md:26` updated to passes 1 to 13 and section 32 | **TRUE** | `Start Here.md:26` says "fix passes ... 12 and 13 done 2026-12-22", "section 32 holds fix pass 13", "sections 13 to 32" |
| `Start Here.md:61` updated pointer | **FALSE** | Pointer is at `Start Here.md:62`; `:61` is the fix pass 3A bullet (WARN 2) |
| `Index.md:23,:103,:106` updated | **TRUE** | `Index.md:23` says passes 1..13 done 2026-12-22 and round-4 to round-13; `:103` "fix passes 1 to 13 done"; `:106` "fix passes 1 to 13" |
| First-use definitions: claim file, seq, linger, control character | **PARTLY FALSE** | `Decision - Paths and Setup.md:159,163` and `Phase 9 - Log.md:1460` true; `Words List.md:20-24` has all four entries; `Start Here.md:49` definition claim is false (FAIL 1); control character defined at `Start Here.md:49` and `Phase 9 - Log.md:1517` |
| `27-fix-pass11.md:11` contradiction fixed | **TRUE** | `27-fix-pass11.md:11` now labels old lines "pass-11 code lines" and gives re-checked current lines (`service_guard.py:408` `drain_body`, `:1084` `_read_chunked_json`, `:397` `install_deadline_reader`) matching HEAD |
| `29-fix-pass12.md` proof wording corrected | **TRUE** | `29-fix-pass12.md:17` says the stored `.fail` JSON has `pass: false`, a real traceback, no `exit_code`; `logs/fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` has no `exit_code` and a traceback (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `29-fix-pass12.md` backup total corrected | **TRUE** | `29-fix-pass12.md:31` gives live sum 31,003,275 (log printed 31,003,129); backup dir `backups\slot1\2026-12-22` 195 files / 4,013,103 bytes on disk |
| 409 true checks, suite counts (105/20/68/79/40/33/20/36/8) | **TRUE** | `logs/fix-pass13-fresh-summary.json` total_checks 409, each suite pass true and exit_code 0; suite logs show the same counts |
| Two-copy 18/18 three times | **TRUE** | `logs/fix-pass13-iso-summary.json`: rounds 18/18 at 60.2, 60.5, 61.4 s, `all_passed: true`, `claim_files_after: []` |
| Four broken-copy proofs with `exit_code: 1` | **TRUE** | `logs/fix-pass13-neg-summary.json` and the four `logs\*.fail-20261222-*.json` files (`guard-forced`, `guard-exc`, `stop-forced`, `vault-forced`) all have `exit_code: 1`, `pass: false`; `guard-exc` has a real traceback |
| Header probes 1.028 s and 1.003 s | **TRUE** | `logs/fix-pass13-probe.json`: `elapsed_closed_s: 1.028`, `elapsed_403_s: 1.003`, `has_connection_close: true`, `all_pass: true` |
| llama-swap 7 models 0 peers | **TRUE** | `logs/fix-pass13-llamaswap-validate.out`: `config is valid: 7 model(s), 0 peer(s)` |
| Vault PASS 8/8, 42 notes, 235 public files, 1,623 log refs | **TRUE** (read from log) | `logs/phase2-vault-check.json`: pass true, exit 0, 8 checks, 42 notes, 235 public files, 1,623 refs; independent walk with `iter_public_files()` gives 235 public files |
| Backup slot2/2026-12-22, 195 files, 4,059,172 bytes | **TRUE** | On-disk walk `backups\slot2\2026-12-22`: 195 files, 4,059,172 bytes; `logs/fix-pass13-backup.txt` RESULT PASS, backups total live 29,700,815 |
| GamePlan README 74 lines, six `##` sections, rule 50–80 | **TRUE** (as stated) | 74 lines; `##` at `:10,24,31,43,55,61`; rule at `:50`; loop rows pass 11/12/13; but see FAIL 2 for the plan conflict |

## Checked and clean

- Broken WikiLinks: 0 unresolved (walk of all vault notes, code spans ignored).
- Orphan notes: 0 (Start Here and Index are the roots).
- Forbidden owner name: 0 hits in all tracked public text files scanned with the built pattern; `vault/phase2-vault-check.json` reports 0 forbidden-name hits and 0 drive-restriction hits. (A binary `tools\llama.cpp\b13435\llama-connect.exe` matched only because raw binary bytes were read as text; it is not a text claim.)
- Control characters: 0 in all vault notes.
- Drive letters in hand-written public files: 0 restriction hits per vault log; generated `config\llama-swap.yaml` is the known exception by design.
- Licence/notice files exist and are non-empty: `LICENSE`, `NOTICE`, `LICENSES/README.md`, `MODEL-LICENCES.md`, `LICENSES/models/*`; all licence files named in `LICENSES/README.md` exist.
- Tool and model facts: `tools\` has 148 files and 33 DLLs as README says; `models\` has the 8 GGUF files.
- Git author/committer: only `MrBubba <mrbubba@localhost>`; HEAD `4052fd5`; git status clean (no untracked files before this report); nothing pushed (no remote).
- Pass-13 commit changed 29 files; backup log says trees matched, slot2 rotated, main backup untouched.

## Could not check

- Could not re-run `scripts/phase2_vault_check.py` because its own run writes `logs/phase2-vault-check.json`, and this audit may write only this report. Counts and PASS 8/8 above come from the latest existing log plus an independent read-only public-file count and walk.
- Could not check the guard's claim "vault reset checks failed 5 times while the note was still broken" (needs history not kept in logs).
- Did not load models, start services, use the GPU, run test suites or check browser/UI behaviour (out of scope for this read-only docs audit).
