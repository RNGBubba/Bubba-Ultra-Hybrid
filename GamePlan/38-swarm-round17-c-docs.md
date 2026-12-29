# Round 17 docs and vault verification audit: fix pass 16

Date: 2026-12-23. Scope: read-only audit of HEAD `62b02ac` in `the project root` (branch `main`, no remote, nothing pushed; pass commit `dd96067`, record commit `62b02ac`). Inputs: `GamePlan\37-fix-pass16.md`, the three round-16 reports `GamePlan\36-swarm-round16-a-code.md`, `36-swarm-round16-b-tests.md`, `36-swarm-round16-c-docs.md`, `GamePlan\35-fix-pass15.md`, `34-swarm-round15-b-tests.md`, `34-swarm-round15-c-docs.md`, the live tree and the stored logs. No model loaded, no GPU work, no suite or live vault check run; module functions were called read-only and stored logs inspected. Only written by this audit: this report and its logs `logs\round17-scan.py`/`.txt`, `logs\round17-refs.py`/`.txt`, `logs\round17-removals.py`/`.txt`, `logs\round17-strict.py`/`.txt`, `logs\round17-claims.txt` (other `logs\round17-*` files come from the parallel round-17 code and tests audits). No project file, past report or vault note was edited.

**Verdict: FAIL 2 / WARN 4 / NOTE 11.**

The control-scan fix, the 12 LICENSES / 261 public-file number, the pass-15 number corrections, the removal-note count, the `seq` definitions, the README shape proof, the lock proof, the interrupt bound and the backup numbers all hold against the live tree and logs. Two items do not: five line refs that pass 16 says were re-pointed still point at the wrong line, and the new checker cannot see them.

## 1. Short list

- **FAIL 1 - `sg.run_guarded` shorthand refs still cite `:757` (real line `:777`) in three reports.** `GamePlan\25-fix-pass10.md:18`, `GamePlan\31-fix-pass13.md:9` and `GamePlan\33-fix-pass14.md:8` say `:757` (`sg.run_guarded` call) for `scripts\phase2_vault_check.py`; line 757 is `try:` and the call is at `scripts\phase2_vault_check.py:777`. This contradicts `GamePlan\37-fix-pass16.md:11` and `:23` (item 2), `GamePlan\35-fix-pass15.md:12` ("they are re-pointed now"), and the same claim in `vault\Start Here.md:49`, `vault\Index.md:106`, `vault\80 Work on the project\Logs\Phase 9 - Log.md:1553`, `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:199` and `GamePlan\README.md:78`.
- **FAIL 2 - `GamePlan\27-fix-pass11.md:11` still has two stale guard-check refs.** `scripts\phase9_service_guard_test.py:1046` is claimed for `chunked_oversize_header_fast_413` (real line `:1782`) and `:1050` for `chunked_malformed_body_400_close` (real line `:1807`); lines 1046 and 1050 hold other code. Pass 16 changed only `_read_chunked_json` on that line and still says the line's refs were re-pointed (`GamePlan\37-fix-pass16.md:23`, `GamePlan\35-fix-pass15.md:12`, `Decision - Paths and Setup.md:191`).
- **WARN 1 - A third stale vault summary line remains.** `vault\Start Here.md:66` still says "fix passes 1 to 15 done (2026-12-22)"; the two lines named by pass 16 (`vault\Start Here.md:3`, `vault\Index.md:106`) are fixed, and `vault_current_pass_statements` passes because other lines carry pass 16.
- **WARN 2 - `report_line_refs` has blind spots that hide both FAILs.** `scripts\phase2_vault_check.py:620` only pairs plain backticked identifiers (no dot), so `sg.run_guarded` is never checked; `:621-624` and `:703` skip every line that contains a history word, so the whole of `27-fix-pass11.md:11` (it contains "moved") is skipped; `:690` checks only the latest three fix reports (`33`, `35`, `37`) plus vault notes, so `25-fix-pass10.md`, `27-fix-pass11.md` and `31-fix-pass13.md` are never read. The live "60 refs / 0 misses" result is true only for that scope.
- **WARN 3 - Three small false details in `GamePlan\37-fix-pass16.md` itself.** Line 72 says `logs\fixpass16-proofs\` has "8 files"; it has 10. Line 37 cites `GamePlan\35-fix-pass15.md` "line 8 (README target wording)"; line 8 is item 1 (seq counter save failure) and the README target wording is at `GamePlan\35-fix-pass15.md:15`. Line 21 says the four corrected places "all state ... live count 261"; `GamePlan\35-fix-pass15.md:18` and `GamePlan\34-swarm-round15-b-tests.md:103` state the 12-file coverage but do not print 261 (line 18 points to `logs\phase2-vault-check.json`, which holds 261).
- **WARN 4 - `Start Here` pointers in the pass-14 report are stale.** `GamePlan\33-fix-pass14.md:8` calls `Start Here.md:63` the "current-counts line" and `Start Here.md:51` the "linger and `seq` definitions". At HEAD line 63 is the "Tools included pass" bullet (current-counts Phase 9 bullet is line 66) and line 51 is the "Fix pass 14" bullet (`seq_counter` only, no standalone `seq` or "linger"). The sentence is pass-14 history with a pass-13 parenthetical, but pass 16's "Current pass-16 lines" block does not update it.

## 2. Corrected numbers in `35-fix-pass15.md` and `34-swarm-round15-b-tests.md` (task 1)

| Value | Report says | Live check | Result |
| --- | --- | --- | --- |
| LICENSES scan | 35:18, 34-b:103: all 12 since pass 16; 5 direct + 7 under `models` | `iter_public_files()` returns 261 files and 12 LICENSES files (5 + 7) | TRUE |
| Public-file count | 37:10, :21, :56: 261 at pass 16 (260 baseline, 250 at pass 15, 7 short) | 261 at HEAD; baseline log 260; 250 + 3 round-16 reports + 7 licence files + 1 pass-16 report = 261 | TRUE |
| Cleanup paths | 35:9: 154 paths in `logs\fix-pass14-cleanup.txt`; 142 is the logs-only subtotal | File has 154 path lines, 0 exist; `logs\fix-pass15-restore-attempt.json` has `removed_in_pass14: 142` | TRUE |
| Removal notes | 35:9, 37:29: 60 lines in 20 reports at pass 15; 61 in 21 now | `git grep` at `9c9d29c`: 60 lines / 20 reports; HEAD: 61 five-clause note lines / 21 reports (32-b:84 added); raw substring scan gives 62 / 22 because 36-a:53 quotes the wording | TRUE (see NOTE 1) |
| Backup log total | 37:25, :92: 33,442,835 bytes | `logs\fix-pass16-backup.txt`: `backups total after: 33442835 bytes` | TRUE |
| Live backups walk | 37:25, :92: 3,935 files / 33,442,981 bytes | Own walk: 3,935 files / 33,442,981 bytes; difference 146 bytes (README append) | TRUE |
| Backup slot | 37:92: `backups\slot5\2026-12-22`, 195 files / 4,154,625 bytes; old slot5 rotated; main untouched | Own walk 195 / 4,154,625; `slot5` holds only `2026-12-22`; `main` holds `2026-12-18` | TRUE |
| Pass-15 backup live walk | 35:9, 35:77: 3,910 files / 31,977,553 bytes, 140 more | Matches round-16 count; not re-walked at that commit | TRUE (stored log/round-16) |
| README length | 35:15: 78 lines at pass 16 (77 at pass 15), 8 over | `wc -l` 78 at HEAD; `git show 9c9d29c:GamePlan/README.md` 77 | TRUE |
| Proof count | 35:17, 34-b:102: ten check-only proofs + crash-type `seqproc` | 11 `.fail.json` files in `logs\fixpass15-proofs\`: 10 check-only + `seqproc` | TRUE |
| Lock proof | 35:19, 37:27: pass-15 log does not show the check failing; new proof does | `logs\fix-pass15-broken-lock.out:37-38` has lock-failure False, two-process True; `logs\fix-pass16-lock-broken1.json`/`2` false only on both checks, exit 1 | TRUE |
| `seqproc` row | 35:54, :62: crash at phase9 test `:940`, record `uncaught_exception` only | `scripts\phase9_service_guard_test.py:940` reads `.seq_counter` before `:941`; row and correction text match | TRUE |
| `seq` definition claim | 35:14 correction: Index:106, Log:1461, J-Space:284 now define it | All three verified (NOTE 3) | TRUE |

## 3. Line-reference walk (task 2)

| Report line | Refs checked at HEAD | Result |
| --- | --- | --- |
| `GamePlan\25-fix-pass10.md:18` | 23-fix-pass9 `:15`, `:58`, `:20` hit those rows; test `:509`, `:1285`, `:1288`, `:1509-1511`, `:1484`, `:1486`; guard `:879-1113`, `:879`, `:890`, `:904`, `:921`, `:1052`; vault `:441,448` | Correct except vault `:757` for `sg.run_guarded` (real `scripts\phase2_vault_check.py:777`) - **FAIL 1** |
| `GamePlan\27-fix-pass11.md:11` | `drain_body` `:408`, `_read_chunked_json` `:1116` (was `:1084`), `install_deadline_reader` `:397`; old pass-11 refs are history-marked | Those three correct; `chunked_oversize_header_fast_413` `:1046` (real `:1782`) and `chunked_malformed_body_400_close` `:1050` (real `:1807`) wrong - **FAIL 2** |
| `GamePlan\31-fix-pass13.md:9` | rows 23-fix-pass9 `:14,:15,:20`; guard `:879-1113` + symbols; `:714`, `:622`, `:787`; test `:509`, `:1484`, `:1509-1511`, `:1486`, `:296`; vault `:154`, `:335`, `:441,:448`; jspace `:382`, `:444`; smoke/paths/graph/memory lines exist | Correct except vault `:757` (real `:777`) - **FAIL 1** |
| `GamePlan\31-fix-pass13.md:12` | `drain_body` `:408`, `_read_chunked_json` `:1116`, `install_deadline_reader` `:397` | Correct |
| `GamePlan\33-fix-pass14.md:8` | scan block `:233-246`, assignment `:335`, `:154`, `:441,448`; test `:509`, `:1484`, `:1509-1511`, `:1486`, `:296`; guard symbols `:879`, `:890`, `:904`, `:921`, `:1052`, `:714`, `:622`, `:787`; jspace `:382`, `:444`; `Start Here.md:63`, `:51` | Code refs correct except vault `:757` (real `:777`) - **FAIL 1**; Start Here pointers stale - **WARN 4** |
| `GamePlan\35-fix-pass15.md:12` | `_finish_guarded_fail` `:921`, `run_guarded` `:1052`, `_read_chunked_json` `:1116`, `drain_body` `:408`, `_DeadlineRfile` `:329`, `_next_seq` `:261`, `guarded_unit_checks` `:509`, `main` `:1484`, `report_line_refs_check` `:667` | All correct; the claim that the older reports are all re-pointed is not (FAIL 1, FAIL 2) |

No other wrong shorthand ref was found on the re-pointed lines; the strict variant of the checker with dotted names allowed reports 1 miss (`33:8 :757`) in the latest-three scope (`logs\round17-strict.txt`). `25:18` and `31:9` are outside that scope; `27:11` is skipped by its history word.

## 4. "All 12 LICENSES files" and "261 public files" everywhere (task 3)

- Code: `scripts\phase2_vault_check.py:109` adds `LICENSES` to `PUBLIC_DIRS`, `:137` keeps `models` skipped except inside `LICENSES`, `:145` waives the suffix filter inside `LICENSES`. Both the control scan (`:235`) and the name/drive scan (`:272`) walk `iter_public_files()`.
- Live count: `iter_public_files()` returns **261** files, of which **12** are LICENSES files (5 in `LICENSES\`, 7 in `LICENSES\models\`). Final vault run: `logs\fix-pass16-vault.json` 261 public files, 0 control hits, 0 scan errors, 0 forbidden-name hits, 0 drive hits, 12/12 pass. Proof `logs\fix-pass16-vault-control-models.json`: exit 1, only `vault_no_control_characters` false, 1 hit under `LICENSES\models\`.
- Places: `vault\Start Here.md:49` (12 + 261), `vault\Index.md:106` (12 + 261), `vault\80 Work on the project\Logs\Phase 9 - Log.md:1542` and `:1552` (12 + 261), `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:188` and `:198` (12 + 261), `GamePlan\37-fix-pass16.md:10`, `:21`, `:56` (12 + 261), `GamePlan\README.md:78` (12). `GamePlan\35-fix-pass15.md:18` and `GamePlan\34-swarm-round15-b-tests.md:103` say all 12 are covered since pass 16 but do not print 261; 35:18 points to `logs\phase2-vault-check.json`, which holds 261. `GamePlan\35-fix-pass15.md:40` still says 250 public files, correctly labelled as the pass-15 run.
- One number everywhere and true? Yes: 12 licence files and 261 public files at HEAD. After this report is added the live count will be 262 (one new report file); 260 was correct before the pass-16 report.

## 5. README (task 4)

- Public root `README.md`: **70 lines exactly** (0 from 70); six `##` sections at lines 7, 14, 20, 26, 31, 39. It meets the owner's "about 70 lines" target exactly.
- `GamePlan\README.md` (the file `readme_shape` guards): **78 lines**, six `##` sections; **8 lines over 70**, inside the written 50 to 80 band. `GamePlan\37-fix-pass16.md:33` and `:85` state this honestly ("8 lines over ... no rule was bent"); at pass 15 it was 77 (7 over).
- One idea per line: mostly true for the root README; three lines pack several clauses: `README.md:22` (move folder + set `root` + run generator + folder rule), `:23` (148 tool files + Git LFS + two tools + versions), `:40` (benchmark source notes). Detail is in the vault through links on `README.md:5`, `:16`, `:50`, `:67-70`.
- `readme_shape` code (`scripts\phase2_vault_check.py:537-585`) checks 50-80 lines, six headings in order, non-empty bodies, the line-ref rule in "## Rules for this folder" (`:578-579`) and Loop log rows for the latest three fix passes (`:570-577`). Proof: `logs\fix-pass16-vault-readme-row15.json` exit 1, only `readme_shape` false, `loop_rows_missing: [15]`; live run requires `[14, 15, 16]` and passes.

## 6. Vault check (task 5)

- `seq` definitions at first use: `vault\Index.md:106` (only standalone use in that note), `vault\80 Work on the project\Logs\Phase 9 - Log.md:1461` (first prose use; the token also sits inside the log filename `phase9-mem-seq-cpu` at `:285` and `:411`, which is not a use of the term), `vault\40 J-Space\J-Space.md:284` (heading defines it; earlier "seq" hits are "sequential"). `Start Here.md:49`, `:50`, `:52`, `:53` also define it.
- 4 round-15 removal-note lines: `GamePlan\34-swarm-round15-b-tests.md:57` and `GamePlan\34-swarm-round15-c-docs.md:22-24` carry the note; both `Phase 9 - Log.md:1543` and `Decision - Paths and Setup.md:189` count 60 = 56 + 1 + 3 at pass 15 and 61 / 21 at pass 16.
- Stale summary lines: the two named lines are fixed (`vault\Start Here.md:3` says pass 1 to 16 and sections 12 and 35; `vault\Index.md:106` says pass 1 to 16 and section 35; `Phase 9 - Log.md:3` header says pass 16 / section 35). **One stale summary remains: `vault\Start Here.md:66` says "fix passes 1 to 15 done (2026-12-22)"** - WARN 1.
- Mental vault check: 42 notes; 0 unresolved WikiLinks (the 5 regex hits in `Vault Rules - HARD.md`, `Words List.md` and `Phase 1 - Log.md` are literal `[[...]]` examples inside backticks, documented at `Phase 1 - Log.md:45`; the vault run records `unresolved_wikilinks: []`); 0 orphans; 42/42 notes present in `Index.md`; root has only `Start Here.md` and `Index.md` (plus local `.obsidian/`); numbered folders `00 Start here` through `90 Reference`; the vault record is in the same commit as the code (`dd96067`). The final vault log `logs\fix-pass16-vault.json` is 12/12 pass with 0 missing log refs; `logs\phase2-vault-check.json` (21:46) is 12/12 with 261 public files.

## 7. Whole-package doc scan (task 6)

Statements the code or live tree now contradicts:

- `GamePlan\25-fix-pass10.md:18`, `31-fix-pass13.md:9`, `33-fix-pass14.md:8`: `:757` for `sg.run_guarded` (real `:777`) - FAIL 1.
- `GamePlan\27-fix-pass11.md:11`: `:1046` and `:1050` for the two chunked checks (real `:1782`, `:1807`) - FAIL 2.
- `GamePlan\35-fix-pass15.md:12`: "they are re-pointed now" - not fully true (FAIL 1, FAIL 2).
- `GamePlan\37-fix-pass16.md:4` "Every FAIL and WARN is closed" and `:88` "no open FAIL or WARN remains from round 16" - not true for round-16 FAIL 2 (stale shorthand refs) until FAIL 1 and FAIL 2 are fixed.
- `vault\Start Here.md:49`, `vault\Index.md:106`, `Phase 9 - Log.md:1553`, `Decision - Paths and Setup.md:199`, `GamePlan\README.md:78`: the same "stale refs re-pointed" claim is overstated for the same reason.
- `vault\Start Here.md:66`: pass count stops at 15 - WARN 1.
- `GamePlan\33-fix-pass14.md:8` Start Here pointers (`Start Here.md:63`/`:51`) - WARN 4.
- `GamePlan\37-fix-pass16.md:21`, `:37`, `:72` self-details - WARN 3.

No contradicted statement found in `START.md`, `README.md`, `NOTICE`, `MODEL-LICENCES.md`, `GamePlan\00-END-GOAL.md`, `01-gameplan.md`, `GamePlan\34-swarm-round15-b-tests.md` (lines 101-103), `34-swarm-round15-c-docs.md:74`, `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md` or the round-16 audit reports (kept as history). The 154 cleanup paths remain absent; `34-b:101` "zero uncited-without-note references" holds (the 6 raw hits that lack the note name files that exist: `31-fix-pass13.md:60-63`, `32-b:79`, and a basename collision on `22-swarm-round9-b-tests.md:42` with `logs\round9-neg-guard-exc.json`).

## 8. Identity scan (task 7)

- Current public tree (excluding `private/`, `BaseResearch/`, `.git`, caches): 0 hits of the forbidden first name; `logs\` scan: 0 hits (only this audit's own helper had a masked pattern, now character-built).
- Git history: 40 commits, all authored and committed by `MrBubba <mrbubba@localhost>`; no commit message contains the name; `git log --all -i -G <name>` finds no diff that introduces it; `git ls-files private` is empty.
- `git grep -i <name> HEAD` matches only the binary `tools\llama.cpp\b13435\llama-connect.exe`, which embeds a third-party MIT notice: "Copyright (c) 2016" plus a different person's name (not the owner; name masked here to keep this report clean). NOTE 4.

## 9. Owner decisions and open points (task 8)

1. **README target wording.** The public root `README.md` is 70 lines exactly; `GamePlan\README.md` is 78 (8 over "about 70", inside the written 50-80 band). Decide: keep 78 under the band, trim rows, or restate the target (root 70 / `GamePlan` 50-80).
2. **Licence wording (`MODEL-LICENCES.md`).** Two owner confirmations are still open: with Qwen on separate copyright/attribution wording for Embed/Rerank (`MODEL-LICENCES.md:34`) and with the Ornith publisher on which Qwen3.5 / Gemma 4 notices apply (`:36`); read the NVIDIA CUDA EULA redistribution terms before publishing (`:50`).
3. **Revenue cap.** None is set; the owner must decide terms before publishing (`README.md:69`, `MODEL-LICENCES.md:39-44`, `:48`).
4. **Publish target.** Phase 10 is not started (`vault\Index.md:104`, `GamePlan\README.md:6`); the repo has no remote and nothing is pushed. The owner must pick the publish target and the release content.
5. **Line-ref checker scope.** Decide whether to extend `report_line_refs` (allow dotted names such as `sg.run_guarded`, do not skip whole history-marked lines, include older fix reports) or keep the documented scope; the five wrong refs in FAIL 1 and FAIL 2 should be fixed first either way.
6. **Interrupt bound.** Accept 64 as documented, or widen the loop as optional future work.

## 10. Pass-16 claim table

| Claim in `GamePlan\37-fix-pass16.md` | Status | Evidence |
| --- | --- | --- |
| 1. Control scan covers all 12 LICENSES files; 261 public files, up from 250 (37:10, :21, :56) | **CLOSED** | `iter_public_files()` 261 files, 12 LICENSES (5+7); final vault 261 / 0 hits / 0 errors; control-models proof exit 1, 1 hit; 250 was 7 short |
| 2. Shorthand line refs checked and re-pointed in the older fix reports (37:11, :23; 35:12) | **PARTLY** | Checker and proof work for simple backticked names; `:757` wrong in 3 reports (FAIL 1), `27:11` guard refs wrong (FAIL 2), blind spots (WARN 2) |
| 3. Pass-15 report wrong numbers corrected in 35 and 34-b (37:12, :25) | **CLOSED** | Every listed value matches the logs/tree (section 2); 35:12's own refs correct; "re-pointed now" caveat under claim 2 |
| 4. Removal notes 60 lines in 20 reports at pass 15; 61 / 21 live (37:14, :29) | **CLOSED** | `git grep` at 9c9d29c 60 / 20; HEAD five-clause notes 61 / 21 after 32-b:84; raw scan 62 / 22 only because 36-a:53 quotes the wording (NOTE 1) |
| 5. `seq` defined at first use in Index:106, Phase 9 - Log:1461, J-Space:284 (37:15, :31) | **CLOSED** | Verified; filename-only occurrence at Log:285/:411 is not the term (NOTE 3) |
| 6. Vault log and Decision note carry the 4 round-15 removal-note lines (37:31) | **CLOSED** | `Phase 9 - Log.md:1543`, `Decision - Paths and Setup.md:189`: 60 = 56 + 1 + 3; lines exist |
| 7. Two stale vault summary lines now name pass 16 (37:31) | **CLOSED** | `Start Here.md:3` and `Index.md:106` verified; a third stale line remains (WARN 1) |
| 8. `readme_shape` rejects a missing pass-15 Loop row (37:16, :33) | **CLOSED** | Code :537-585; proof log exit 1, only `readme_shape` false, `loop_rows_missing: [15]` |
| 9. Lock proof both directions (37:27, :68-69) | **CLOSED** | good1/good2 114/114 exit 0; broken1/2 exit 1, false only the two checks; `.fail` JSONs `exit_code: 1` + `failure_summary` |
| 10. Interrupt bound 64 stated honestly; 64/65 probe (37:35, :70) | **CLOSED** | `scripts\service_guard.py:1009-1013`; probe 64 -> 64 and 65 -> 64, 65 write calls, 1 copy, exit 130; docs state the bound |
| 11. Backup numbers and scratch baseline (37:56-57, :92) | **CLOSED** | Recomputed 3,935 / 33,442,981; slot5 195 / 4,154,625; log total 33,442,835; baseline 260 / final 261 |
| 12. Proof details "8 files" and item 9 line 8 (37:37, :72) | **OPEN** | 10 files in `logs\fixpass16-proofs\`; README target text is `35-fix-pass15.md:15`, not line 8 (WARN 3) |

## 11. Logs and what could not be checked

- Logs: `logs\round17-scan.txt` (public files, backups, cleanup, removal notes, stale lines, links), `logs\round17-refs.txt` (every ref on the re-pointed lines), `logs\round17-removals.txt`, `logs\round17-strict.txt`, `logs\round17-claims.txt`.
- Could not run the live suites or `scripts\phase2_vault_check.py` in the tree (read-only audit; the script writes `logs\phase2-vault-check.json`); fresh-count proof comes from the stored pass-16 JSON logs and read-only module calls. Could not re-walk historical commits' backups; the two historical values were checked against the stored logs and round-16 evidence. No model, GPU, browser or service checks.
