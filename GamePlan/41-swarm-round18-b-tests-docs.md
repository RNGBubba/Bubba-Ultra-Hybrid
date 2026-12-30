# Round 18 tests and documentation verification audit: fix pass 17

Date: 2026-12-23. Branch `main`. State found: HEAD `340cec9b3066e7c07b9936ddeca128f5ace37daa` ("Add power-cut damage check report"); the brief says HEAD is `a2fd0c2`, but `a2fd0c2` is its parent and the check-start HEAD named in `GamePlan\40-power-cut-check.md:7,24`. Tracked tree was clean at start. No model loaded, no GPU work, no stack started, no tracked file changed, no commit, no push. New outputs only: this report and `logs\round18-b-*`. Scratch copy `<local scratch folder>` was removed after the proofs. Parallel round-18 audits wrote their own `logs\round18-a-*`, `logs\round18-c-*` and reports (`GamePlan\41-swarm-round18-a-code.md` appeared during this audit); I did not touch them.

**Totals: FAIL 2 / WARN 3 / NOTE 4.**

The code and suite state is real: nine suites ran fresh and solo at 422/422; ten rounds of the two-copy parallel form (18 processes per round) were 180/180 PASS; the seed check `test_port_base_seed_in_range` was true in all 20 guard copies and the seed flake is closed in this sample. Every changed check was made to fail on a scratch copy with exit 1 and a `.fail` JSON (`exit_code: 1`, `failure_summary`, no traceback). Two claims do not hold fully: a stale vault Index summary line, and a coverage gap in `report_line_refs` that the pass-17 proof shapes do not show.

## 1. Findings

### FAIL

**F1. Stale vault Index reading-path summary at `vault/Index.md:23`.**
Item 14 of the reading path still says "fix passes 1, 2, 3A, 3B, 4A, 4B, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 and 16 done 2026-12-22 (paths and launcher, ... round-4 to round-16 code, test and doc fixes); the fix pass 16 record is section 35 of [[Phase 9 - Log]] (fix pass 15 is section 34, fix pass 14 is section 33)". It has no fix pass 17 and no section 36. It contradicts `vault/Index.md:103` ("fix passes 1 to 17 done (2026-12-23)"), `vault/Index.md:106`, `vault/Start Here.md:49` and the pass-17 claim at `GamePlan/39-fix-pass17.md:38` that the `vault\Index.md` summary sentence and pass list were checked. The live vault check cannot see it: `vault_current_pass_check` (`scripts/phase2_vault_check.py:592-604`) only looks for the required words somewhere in the file, and lines 103 and 106 already hold them. Fix: update `vault/Index.md:23` to say fix passes 1 to 17, section 36 holds fix pass 17, and list the newer sections.
Evidence: `vault/Index.md:23`; `scripts/phase2_vault_check.py:592-604`; `logs/round18-b-fresh-vault.json` (12/12 pass with the stale line present).

**F2. `report_line_refs` still misses stale refs next to a dotted symbol in a table row and skips small shorthand line numbers, so the coverage claim at `GamePlan/39-fix-pass17.md:12-13` is too broad.**
`GamePlan/39-fix-pass17.md:12` says the checker "Sees dotted names as symbols. `sg.run_guarded` and any dotted token count as the claimed symbol beside a line ref", and line 13 says an unpaired ref "must still resolve to an existing file and an existing line or range". My scratch probes (`logs\round18-b-checker-edge-probe.out`, `logs\round18-b-checker-edge-probe.py`) show two false negatives:
- Table row: `| probe | \`scripts\phase2_vault_check.py:757\` | \`sg.run_guarded\` |` passed with exit 0 and 0 misses, although line 757 is `try:` and `sg.run_guarded` is at line 777. The pairing gap regex (`scripts\phase2_vault_check.py:733`, `re.fullmatch(r"[`\s(,:\-]*", gap)`) does not allow a table bar `|` and the 14-character distance limit cuts the cell, so the symbol is dropped and the ref is treated as unpaired, which only checks that line 757 exists.
- Small shorthand: `see \`GamePlan\zz-probe-short.md\` \`:12\` and \`:25\`.` against a 3-line file failed only on `:25` (`line out of range (file has 3 lines)`); `:12` was skipped by `scripts\phase2_vault_check.py:714-715` (all numbers `<= 24`), so an out-of-range unpaired shorthand is not checked.
I did not find a live report in scope that relies on the table shape with a stale line (13 candidate rows were spot-checked; their refs resolve); the current live scan is 0 misses. The defect is the unsupported coverage claim plus a checker gap that future reports can hit. Fix: allow `|` and wider gaps in pairing (or check a table row cell-wise), and skip a shorthand only when its number is a real port/ratio context, not by number alone.

### WARN

**W1. Stale test-port claim files are left after heavy parallel runs (6 of 10 rounds).**
In my 10 rounds of the two-copy parallel form (18 suite processes per round, live tree, shared `tmp\_test_port_claims`), all 180 processes passed (`logs\round18-b-iso-summary.json`), but after rounds 2 to 7 the claim folder held 10, 8, 4, 6, 1 and 1 files; rounds 1, 8, 9 and 10 ended with 0. The folder was empty after round 10 and after the follow-up probes (`logs\round18-b-claim-probe.json`, `logs\round18-b-claim-probe2.json`: 2 guard copies and a full 18-process round both left 0). No test failed and no port was shared. Most likely cause: `_unlink_claim_if_mine` (`scripts\service_guard.py:695-699`) treats any unlink `OSError` as "not mine" and returns False with no retry or report, so a Windows sharing violation while another process reads the claim leaves the file. Dead-owner claims are reclaimed only when that exact block is picked again. Not a correctness failure; claim hygiene under load is weaker than the "claim folder empty" statement reads. Evidence: `logs\round18-b-iso-summary.json` `claim_files_after` per round; `scripts\service_guard.py:695-699`.

**W2. `GamePlan/40-power-cut-check.md:108` gives 10 control characters for the historical backup copy; the vault scanner finds 12.**
The vault check's own `scan_control_file` (`scripts\phase2_vault_check.py:498`) finds 12 hits in `backups\slot2\2026-12-22\vault\80 Work on the project\Logs\Phase 9 - Log.md`: line 1501 two `0x02`, line 1505 `0x82` and `0x0c`, line 1507 one `0x0d` and two `0x0c`, line 1509 five `0x0c`, line 1511 one `0x02` (my count excluding all CR gave 11; the file also has a lone CR at 1507). The copy is old backup data and still readable; only 40's number is off by 2. Also `GamePlan/40-power-cut-check.md:31` says "48 text files have CRLF line endings"; `.gitattributes` has mixed line endings (`git ls-files --eol`: `i/lf w/mixed`), although replacing CRLF with LF makes all 48 byte-equal to HEAD (verified, 48/48). Small accuracy slips in a read-only report.

**W3. `GamePlan/40-power-cut-check.md` breaks the VaultTeaching "every term defined at first use" rule for a zero-knowledge reader.**
`VaultTeaching.md` and `GamePlan\README.md:39` make VaultTeaching a HARD rule for every doc. 40 uses `CRLF` (line 31), `blob` / `dangling blob` (lines 16-22: "unreferenced old blobs", but "blob" is never defined), `Git LFS smudge` (line 32), `SHA-256` and `PRAGMA integrity_check` (lines 112-117) with no plain-word definition. 39 does better: it defines "claim file" and "closed-port stub" (`GamePlan\39-fix-pass17.md:27`) and the Words List has "Line reference", "Dotted symbol", "Unpaired reference" and "Closed-port stub" (`vault\90 Reference\Terms\Words List.md:140-143`), but it still uses "traceback" without a plain definition. Documentation style issue only; no number or rule is broken.

### NOTE

**N1. Loose description of the vault current-pass check at `GamePlan/39-fix-pass17.md:40`.**
The report says the check "now requires pass 17 and section 36 in Start Here, Decision, Phase 9 log and Index". The spec (`scripts\phase2_vault_check.py:592-604`) requires `fix pass 17` and `fix passes 1 to 17` in `Start Here.md`, and `fix passes 1 to 17` and `section 36` in the Decision note, the Phase 9 log and `Index.md`. The loose wording hides the gap that became F1.

**N2. "One idea per line" at `GamePlan/39-fix-pass17.md:42` is not literal.**
`GamePlan\README.md:15-18` (file table rows) and the Loop log rows (`GamePlan\README.md:62-72`) each carry many facts on one table row. The 72-line count, six sections in order, pass-17 Loop row and `readme_shape` results are true (verified by proof: `logs\round18-b-proofs\readme-missing-pass17-row.fail.json`).

**N3. State vs brief: HEAD is `340cec9`, not `a2fd0c2`.**
`git log`/`git rev-parse HEAD` at audit start gives `340cec9b3066e7c07b9936ddeca128f5ace37daa`; `a2fd0c2` is its parent (the "final record" commit). `GamePlan\40-power-cut-check.md:7,24` correctly names `a2fd0c2` as the HEAD at its own check start. No project fault; the brief's state line is one commit behind.

**N4. Pass-17 public-file count is right for its run and moves with new reports.**
`GamePlan/39-fix-pass17.md:90` says 265 public files and 66 docs; `logs\fix-pass17-vault.json` has exactly 265 public files, 66 docs, 1091 refs and 640 unpaired refs, 0 misses. With `40-power-cut-check.md` committed the live run now gives 266 public files and 67 docs, with the same 1091 refs and 640 unpaired (`logs\round18-b-fresh-vault.json`). Not an error; only time context.

## 2. Fresh solo suite run (nine suites, one at a time)

Run from `the project root` with `python -B` from `logs\round18-b-run-fresh.py`; consoles `logs\round18-b-fresh-<suite>.out`, JSON copies `logs\round18-b-fresh-<suite>.json`, summary `logs\round18-b-fresh-summary.json`.

| Suite | Checks | True | Exit | Note |
| --- | --- | --- | --- | --- |
| guard `scripts\phase9_service_guard_test.py` | 114 | 114 | 0 | `test_port_base_seed_in_range` true |
| graph `scripts\phase9_graph_tools_test.py` | 20 | 20 | 0 | |
| memory `scripts\phase9_memory_tools_test.py` | 68 | 68 | 0 | |
| config `scripts\phase9_config_validate_test.py` | 79 | 79 | 0 | |
| paths `scripts\phase9_paths_web_test.py` | 40 | 40 | 0 | |
| stop `scripts\phase9_stop_ownership_test.py` | 33 | 33 | 0 | |
| logic `scripts\phase8_logic_check.py` | 20 | 20 | 0 | |
| smoke `scripts\phase8_smoke.py` | 36 | 36 | 0 | |
| vault `scripts\phase2_vault_check.py` | 12 | 12 | 0 | 266 public files, 67 docs, 1091 refs, 640 unpaired, 0 misses |
| **Total** | **422** | **422** | **0** | matches the pass-17 claim |

## 3. Two-copy parallel form, 10 rounds (seed flake check)

Method: each round launched 18 processes (two copies of each of the nine suites) at the same time in the live tree, sharing `tmp\_test_port_claims` and the test ports, like the round-17 harness. Harness `logs\round18-b-iso.py`; per-round consoles `logs\round18-b-iso-r<NN>-<suite>-<tag>.out`; summary `logs\round18-b-iso-summary.json`.

| Round | Time (s) | Copies PASS | Guard copies | Seed check | Claim files after round |
| --- | --- | --- | --- | --- | --- |
| 1 | 90.8 | 18/18 | 114/114, 114/114 | true, true | 0 |
| 2 | 97.3 | 18/18 | 114/114, 114/114 | true, true | 10 |
| 3 | 110.2 | 18/18 | 114/114, 114/114 | true, true | 8 |
| 4 | 104.6 | 18/18 | 114/114, 114/114 | true, true | 4 |
| 5 | 100.4 | 18/18 | 114/114, 114/114 | true, true | 6 |
| 6 | 99.0 | 18/18 | 114/114, 114/114 | true, true | 1 |
| 7 | 92.2 | 18/18 | 114/114, 114/114 | true, true | 1 |
| 8 | 94.3 | 18/18 | 114/114, 114/114 | true, true | 0 |
| 9 | 93.6 | 18/18 | 114/114, 114/114 | true, true | 0 |
| 10 | 92.9 | 18/18 | 114/114, 114/114 | true, true | 0 |

Every copy of every suite reported full counts and PASS in every round: graph 20/20, memory 68/68, config 79/79, paths 40/40, stop 33/33, logic 20/20 and smoke PASS (its printed check map has 35 keys; the fresh JSON has 36 checks, 36 true); both vault copies PASS 12/12. Total 180/180 processes PASS. No guard copy ever failed `test_port_base_seed_in_range`; the seed flake is closed for this sample (20 concurrent guard copies over 10 rounds plus the two follow-up probes). The claim-file leftovers are W1.

## 4. Broken-copy proofs (scratch copy `<local scratch folder>`, outside the repo)

The scratch copy held all live files except `.git`, `backups` (only `backups\README.md` was added so a tracked ref in `GamePlan\15-fix-pass5.md` resolves), `models`, `tools`, `private`, `BaseResearch` and `tmp`. A clean run passed 12/12. Each break was applied to the scratch file, run with the real entry point, then restored. Proofs: `logs\round18-b-vault-proofs.json`, consoles `logs\round18-b-proof-*.out`, JSON copies `logs\round18-b-proof-*.json`, fail copies `logs\round18-b-proofs\*.fail.json`.

| Proof | Break in scratch copy | Result | Failed check |
| --- | --- | --- | --- |
| clean | none | exit 0, 12/12, 266 public files | none |
| dotted-stale | `GamePlan\31-fix-pass13.md` added line: `scripts\phase2_vault_check.py:757` beside `sg.run_guarded` | exit 1, 1 miss (757 lacks `sg.run_guarded`) | `report_line_refs` only |
| unpaired-out-of-range | `GamePlan\33-fix-pass14.md` added `GamePlan\25-fix-pass10.md` line 9999 (past the end) with no symbol | exit 1, 1 miss (line out of range, file has 63 lines) | `report_line_refs` only |
| history-moved | `GamePlan\27-fix-pass11.md` added a line with the word "moved" and a stale dotted ref to 757 | exit 1, 1 miss | `report_line_refs` only |
| old-report | `GamePlan\13-fix-pass4-a-code-tests.md` added stale ref `scripts\service_guard.py:757` beside `sg.run_guarded` | exit 1, 1 miss (permanent scope includes pass-4A report) | `report_line_refs` only |
| wrong-path | `GamePlan\31-fix-pass13.md` added `scripts\bogus\phase2_vault_check.py:777` and `GamePlan\bogus\25-fix-pass10.md:18` | exit 1, 2 misses (file not found) | `report_line_refs` only |
| readme-missing-pass17-row | pass-17 Loop row removed from `GamePlan\README.md` | exit 1, 71 lines, `loop_rows_missing: [17]` | `readme_shape` only |
| vault-missing-pass17-statements | "fix passes 1 to 17" replaced in `vault\Start Here.md` | exit 1, missing `fix passes 1 to 17` in Start Here | `vault_current_pass_statements` only |
| seed-broken | scratch `scripts\phase9_service_guard_test.py:1194` seed range shifted by 40 (`20000` to `20040`) | exit 1, 114 checks, 113 true, false only `test_port_base_seed_in_range` | `test_port_base_seed_in_range` only |

Each fail run wrote a `.fail` JSON with `exit_code: 1`, `pass: false`, `failure_summary` and no `traceback` key (`guard-seed-broken.fail.json` 114 checks; vault fail copies 12 checks). The `report_line_refs` edge probes in F2 are in `logs\round18-b-checker-edge-probe.out`.

## 5. Evidence trail: 13 fail JSONs and pass-17 claims

- `logs\fixpass17-proofs\` holds 13 `.fail.json` files (12 vault proofs + 1 guard proof). I read all 13: every one has `exit_code: 1`, `pass: false`, a `failure_summary`, no `traceback`, and only the expected check false (`report_line_refs` for 7, `readme_shape` for 2, `vault_current_pass_statements` for 2, `test_port_base_seed_in_range` for 1); matches `logs\fix-pass17-fail-copy-check.json` (`count: 13`, `all_ok: true`).
- Claims in `GamePlan\39-fix-pass17.md` that the evidence supports: pass commit `c889ef3`, record `dd0e7f9`, follow-up `9210196`, final record `a2fd0c2` (all read; authors MrBubba <mrbubba@localhost>). Section A: checker scope every non-audit `GamePlan` report + every vault note; 66 docs after the report (`logs\fix-pass17-vault.json` docs 66, refs 1091, unpaired 640, 0 misses); `scripts\phase2_vault_check.py:667` is `report_line_refs_check`. Section B: `sg.run_guarded` is at `scripts\phase2_vault_check.py:777` and line 757 is `try:`; `guarded_unit_checks` at `scripts\phase9_service_guard_test.py:509`, next function `post_reject_connection` at `:1248`; chunk checks at `:1782` and `:1807`; old-report sweep refs now resolve; the 11 reports + vault log in section 5 match `git show --stat c889ef3` and `9210196`. Section C: seed block at `scripts\phase9_service_guard_test.py:1189-1236`, isolated folder `seed_iso` (line 1197/1206), `port_open` stub, restore in `finally`; solo 114/114; broken seed proof matches. Section D: `scripts\phase2_vault_check.py:246` names line 335 and `checks["vault_no_control_characters"]` is at line 335; `37-fix-pass16.md` proof count 10 files and `35-fix-pass15.md:15` correction hold (`logs\fix-pass16-doc-checks.txt`). Section E/F: Start Here line 67 says fix passes 1 to 17; `GamePlan\README.md` 72 lines and root `README.md` 70; `readme_shape` 72/6/17/required [15,16,17]; pass-17 row removal proof matches. Section G: no pass-17 evidence log or fail copy missing; `tmp` has no `fixpass17_scratch`. Section H: vault root has only `Index.md` and `Start Here.md`; Words List has the 4 new terms at lines 140-143. Section I: `llama-swap -validate` exit 0 with 7 models; DB hashes match (see section 8). Section 6: backup log PASS, slot1 195 files / 4,191,765 bytes, total after 33,621,643 bytes, 429,463,107,957 bytes under cap (arithmetic correct).
- Claims the evidence does NOT support: `GamePlan\39-fix-pass17.md:38` ("vault\Index.md summary sentence and pass list" checked/current; see F1); `:12-13` coverage wording (see F2); `:40` wording (N1); `:42` "one idea per line" (N2).
- Numbers checked: 72-line GamePlan README and 70-line root README true (`wc -l`); 265 public files and 66 docs true in `logs\fix-pass17-vault.json`; 1091 refs and 640 unpaired true there and on the current tree (docs 67, public 266); 13 fail JSONs true.

## 6. Documentation review

- `GamePlan\39-fix-pass17.md`: clear structure (A to I, proof matrix, suite counts, live vault check, changed files, backup/state, limits, auditor follow-up). Dates, hashes, counts and refs match the logs except F2, N1 and N2. It keeps history and does not hide the earlier audit state.
- `GamePlan\40-power-cut-check.md`: the conclusion (CLEAN) matches my re-checks: HEAD clean; 399 tracked files now (398 at `a2fd0c2` plus this report); `git hash-object --path` equals HEAD for all 399; raw byte diff is exactly the 81 files in Appendix A (48 text + 33 DLLs), matching my `git hash-object --no-filters` walk; `git fsck --full` exit 0 with the same 4 dangling blobs; DB hashes and integrity match; backup table matches every folder size and file count (slot1 195 / 4,191,765; main 26 / 52,953; slots 2-5 and history and git snapshot match); 137 jspace JSON, 9 config JSON, 11 `.seq_counter` test files, 238 backup Markdown and 109 backup JSON match; two SQLite DBs only outside `.git/backups`. Slips: W2 (control count 10 vs 12; "48 CRLF" includes one mixed file) and W3 (undefined terms). Appendix A list is complete and matches the raw compare.
- Stale statements in GamePlan and vault: only `vault\Index.md:23` was found stale (F1). `vault\Start Here.md:49,50,67`, `vault\Index.md:103,106`, `vault\80 Work on the project\Logs\Phase 9 - Log.md:3` and `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:1,3` say fix passes 1 to 17 and section 36. `GamePlan\README.md:65` says fix passes 1 to 17. Historical reports that quote older pass counts (for example `GamePlan\31-fix-pass13.md:10`, `GamePlan\33-fix-pass14.md:10`) are history and are marked as such. The `report_line_refs` live scan is 0 misses over 67 docs.
- Vault root rule: only `Start Here.md` and `Index.md` at `vault\`; numbered folders `00` to `90` only. Wikilinks resolve, 0 unresolved.
- Identity: my own raw scan over all public files (root text files, `scripts`, `GamePlan`, `vault`, `config`, `website`, `LICENSES`, excluding private, BaseResearch, backups, logs, tmp, models, tools, memory, graph, jspace) finds 0 hits of the forbidden first name; the vault check also reports 0. All 6 recent commits use author MrBubba <mrbubba@localhost>; no forbidden name in commit messages.
- Removal-note convention holds: 154 cleanup paths are gone; after removing names that still exist as kept copies under `logs\` (for example `logs\guard-forced.fail-20261222-171635-9572.json` and `logs\round9-neg-guard-exc.json`), 70 citation lines in GamePlan and vault name a removed file and every one has a removal note on the same line (0 without a note). The two apparent misses (`GamePlan\22-swarm-round9-b-tests.md:42`, `GamePlan\38-swarm-round17-c-docs.md:83`) are substring hits of `guard-exc.json` inside the kept name `round9-neg-guard-exc.json`.

## 7. Git LFS DLLs and CRLF files (Appendix A judgement)

The explanation in `GamePlan\40-power-cut-check.md:30-35` and Appendix A is right.
- The 33 DLLs under `tools\llama.cpp\b13435\` are Git LFS files: `.gitattributes` has `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`; `git lfs version` is 3.8.0; `git lfs ls-files` lists 33; HEAD stores a pointer blob (`cublasLt64_13.dll` blob is 134 bytes, the LFS pointer text) while the working tree holds the full 499,102,832-byte binary; `git hash-object --path` equals the HEAD blob for all 33. `tools\` holds 148 files and 893,794,053 bytes, matching `START.md:41`.
- The 48 text files differ only by line endings: `git hash-object --no-filters` differs from the HEAD blob for exactly the 48 listed files, and replacing CRLF with LF makes every one byte-equal to the HEAD blob. One file (`.gitattributes`) has mixed line endings; the rest are all CRLF (W2 wording).
- Does anything depend on these files being real content? The tools do at runtime: `Start-Bubba.cmd`, `scripts\phase3_slot_config.py:56` and the llama-swap config point at `tools\llama.cpp\b13435\llama-server.exe` and `tools\llama-swap\v284\llama-swap.exe`, which load those DLLs. No script or suite hashes the DLL content or checks a tool file size; no test loads them. So a clone without Git LFS gets pointer files and the server will not start, but tests pass. `START.md:28` tells the reader to run `git lfs install` and gives the 499,102,832-byte check for `cublasLt64_13.dll` and the release archive fallback; `README.md:23` also says to install Git LFS. The explanation and the repo state agree.

## 8. Fresh state after all checks

From `logs\round18-b-final-state.json` (14:35 local) and a final vault run after this report (`logs\round18-b-final-vault.out`/`.json`: exit 0, 12/12 checks, 268 public files, 67 docs, 1091 refs, 640 unpaired, 0 misses, 0 control/forbidden/drive hits, 0 unresolved wikilinks):
- `llama-swap.exe -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Ports 8080 to 8089: all closed.
- No Python or llama process left except the check script itself; test claim folder empty; no new `_phase9_*` test folder left by this audit (only the old `tmp\_phase9_stop_ownership_test_5436` from 2026-12-22).
- Git: HEAD `340cec9b3066e7c07b9936ddeca128f5ace37daa`, tracked tree clean; at the end of the audit the only untracked files are the round-18 audit reports (`GamePlan\41-swarm-round18-a-code.md` from the parallel auditor and this report).
- DB hashes unchanged: `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`; no sidecar files; `PRAGMA integrity_check` ok in `GamePlan\40-power-cut-check.md` (hash match confirmed here).
- Backup slot1: only `2026-12-23`, 195 files, 4,191,765 bytes, 0 zero-byte files; matches the pass-17 backup log.

## 9. What I could not check

- No model was loaded, no GPU run, no live stack, no chat: model load time, VRAM, speed and live inference are untested by rule.
- `GamePlan\40-power-cut-check.md` exact scan totals for "10,031 files in the whole project tree", the 4.1/4.2/4.3 lists and the JSON/Markdown totals (1842/1829/13, 268/267/1): the scan script was not kept and the tree now holds new audit logs and test folders, so I could not reproduce the totals exactly. I did confirm the 13 malformed JSON files under `logs\` match the list and the single live Markdown control-character file is the round-14 scratch copy. I confirmed the 13 zero-byte files that existed before my audit (my own new empty stdout file made a 14th during the check).
- Disk health lines in section 8 of 40 were not re-run (read-only disk query, not needed for the code state).
- The "no file was written on the system drive" claim of pass 17 is historical and not verifiable from the tree.
- Commit hashes, clean tree and backup/DB state at the exact pass-17 times are taken from its logs; I verified the current end state, not the history of writes.
