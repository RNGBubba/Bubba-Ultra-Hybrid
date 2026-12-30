# Fix pass 17 (2026-12-23, no GPU)

No model loaded, no stack started, no GPU work, no training run, no push. Inputs: `GamePlan\37-fix-pass16.md` and the three round-17 audit reports `GamePlan\38-swarm-round17-a-code.md`, `GamePlan\38-swarm-round17-b-tests.md` and `GamePlan\38-swarm-round17-c-docs.md`. Round-17 totals: 5 FAIL / 9 WARN / 25 NOTE. Every FAIL is a documentation or test-harness item; the real code checked out (all 12 licence files scanned, 261 public files at audit start, 64-interrupt bound, lock-broken proof, 422/422 on a solo fresh run, `llama-swap -validate` exit 0, HEAD `62b02ac` clean). Vault record: [[Phase 9 - Log]] section 36 and [[Decision - Paths and Setup]] fix pass 17 section. Pass commit: `c889ef3471720626b3dff9669d5d622dc70092e1`.

## 1. Fixes A to I

### A. Line-reference checker is the root cause and is fixed (permanent scope)

`scripts\phase2_vault_check.py:929` (`report_line_refs_check`) now:

1. Scans every non-swarm `GamePlan\*.md` file (all committed fix reports, old and new, not only the latest three) and every vault note permanently. The live scan covered 65 docs before this report and 66 after it; swarm audit snapshots quote old refs as findings and stay out of scope (fix pass 18 note: the scope then held 68 docs after report 40 and report 42 were added).
2. Sees dotted names as symbols. `sg.run_guarded` and any dotted token count as the claimed symbol beside a line ref; the token regex still rejects file suffixes, short names and hash strings. (Fix pass 18 correction: at pass 17 the checker missed a dotted symbol in a table row, a symbol and ref in one code span, a ref closed by a parenthesis, and small shorthand numbers `:12` because it skipped all shorthand numbers of 24 or less and in 8000 to 8999 by number alone. The checker now catches those shapes and skips a shorthand only when nearby words show a real port or ratio context.)
3. Checks refs that have no directly adjacent symbol. An unpaired ref must still resolve to an existing file and an existing line or range; it is no longer skipped. (It does not verify that an unpaired ref's line holds any particular symbol; only a paired symbol is checked. Swarm audit reports are not checked by design.)
4. Never skips a whole line for a history word. Only an old value directly after the word "was " is skipped; a line that says "moved" is checked like any other line.

Zero false positives: URL spans are removed before ref matching; after fix pass 18 a shorthand number or range is skipped only when nearby words show a real port context (8000 to 8999 beside port or listener words) or a ratio context (24 or less beside ratio or aspect words), not by its number alone; file paths resolve exactly from the project root (or from the vault for a vault-relative note path); bare names must match one file, and a bare `README.md` is the root README; drive prefixes and Windows backslashes resolve; times, ratios, ports, URLs and Windows paths do not count as refs. Proof both ways is in section 2 and section 8: clean copies pass 12/12 with 0 misses, and broken copies fail with the right miss records (dotted symbol, unpaired out-of-range ref, "moved" line, pass-4A old report, wrong-directory path, README row and vault statement checks).

### B. Stale refs re-pointed and every report ref swept

- `GamePlan\25-fix-pass10.md:18`: the `sg.run_guarded` call is at `scripts\phase2_vault_check.py:1138` (`sg.run_guarded`); 757 is a `try:` line. The same line now says `guarded_unit_checks` starts at `scripts\phase9_service_guard_test.py:510` (`guarded_unit_checks`), runs to `:1406`, and the next function starts at `:1409` (`post_reject_connection`).
- `GamePlan\31-fix-pass13.md:9` and `GamePlan\33-fix-pass14.md:8`: the `sg.run_guarded` call is at `scripts\phase2_vault_check.py:1138` (`sg.run_guarded`), not 757.
- `GamePlan\27-fix-pass11.md:11`: the two chunked guard checks are at `scripts\phase9_service_guard_test.py:1943` (`chunked_oversize_header_fast_413`) and `:1968` (`chunked_malformed_body_400_close`), not 1046 and 1050.
- Sweep: every other report ref in the committed GamePlan reports and the vault Phase 9 log was checked and re-pointed (11 reports and notes, about 94 asserted replacements across `13-fix-pass4-a-code-tests.md`, `15-fix-pass5.md`, `23-fix-pass9.md`, `25-fix-pass10.md`, `27-fix-pass11.md`, `29-fix-pass12.md`, `31-fix-pass13.md`, `33-fix-pass14.md`, `35-fix-pass15.md`, `37-fix-pass16.md` and the Phase 9 log). The live scan has 0 misses.

### C. Seed test is independent of live claims and open ports

`scripts\phase9_service_guard_test.py:1350-1397` (`test_port_base_seed_in_range`) now uses an isolated claim folder under its own test folder (`sg._TEST_CLAIM_DIR = TEST_DIR / "seed_iso"`; a claim file is the small exclusive lock file that reserves a test-port block), stubs the port check (`sg.port_open` returns false for the check; a closed-port stub always says no listener is open), releases its bases, and restores the real claim folder and port check plus removes the isolated folder in `finally`. The exact seed mapping, the fallback-after-20-failed-binds check, and the 114 guard checks are unchanged; no check is dropped or weakened. Evidence: the fresh solo live guard suite is 114/114; two full copies run at the same time in the live tree both pass 114/114 (`logs\fix-pass17-guard-par-a.out`, `logs\fix-pass17-guard-par-b.out`, shared result `logs\fix-pass17-guard-par.json`); a broken copy with the seed mapping shifted by 40 fails only `test_port_base_seed_in_range`, exit 1, with a `.fail` JSON (`logs\fix-pass17-guard-seed-broken.json`, `logs\fixpass17-proofs\guard-seed-broken.fail.json`).

### D. Small corrections named by the audits

- `GamePlan\37-fix-pass16.md` proof details now say `logs\fixpass16-proofs\` holds 10 files (6 final + 4 preserved intermediate runs), and the proof row cites the 10-file check.
- `GamePlan\37-fix-pass16.md` item 9 now puts the README target-wording correction at `GamePlan\35-fix-pass15.md:15` (line 8 is the unchanged seq-save item).
- `scripts\phase2_vault_check.py:244-246` comment now names the control-scan assignment at line 335 (`scripts\phase2_vault_check.py:335`, `vault_no_control_characters`), not 331.
- The pass-16 report ref to the old 78-line `GamePlan\README.md` was also updated after the trim (the README was 78 lines at pass 16 and is 72 after pass 17).

### E. Vault summary line current, all vault summaries checked

`vault\Start Here.md` Phase 9 summary line (line 66 before the pass-17 bullet, line 67 at pass 17, line 68 after the pass-18 bullet) now says "fix passes 1 to 17 done (2026-12-23)" at pass 17 (fix pass 18 updates it to passes 1 to 18). The other summary lines were checked: Start Here header line and fix-pass paragraph, `vault\Index.md` summary sentence and pass list, `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md` status and count pointers, `vault\80 Work on the project\Logs\Phase 9 - Log.md` status header, and `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md` notes. The vault current-pass check at pass 17 required the words fix pass 17 and fix passes 1 to 17 in Start Here, and fix passes 1 to 17 and section 36 in the Decision note, the Phase 9 log and Index; it checked only that those words appeared somewhere in each file, not on the summary line itself. Fix pass 18 adds the statement-level check `vault_current_statement_lines` and brings `vault\Index.md:23` current.

### F. README shape

Root `README.md` stays 70 lines. `GamePlan\README.md` was 72 lines at pass 17 with the same six `##` sections in order, a fix pass 17 Loop log row, and the technical detail left to vault links; the tables carry several facts per row, so "one idea per line" is not literal (fix pass 18 correction: the README is 73 lines after its pass-18 row). `readme_shape` passes on the live tree (latest pass 18 requires Loop rows 16, 17 and 18) and rejects a copy with the latest Loop row removed.

### G. Removal-note and cleanup convention kept

The removal-note convention and cleanup rules are unchanged. No evidence log or `.fail` copy was deleted; the new evidence is kept under `logs\fix-pass17-*` and `logs\fixpass17-proofs\*`. Only scratch files under `tmp\fixpass17_scratch` and `tmp\_fix17*` were removed after the proofs; the test claim folder is empty.

### H. Obsidian vault updated in the same pass

Only `Start Here.md` and `Index.md` sit at the vault root; the numbered folders stay unchanged. Updated in VaultTeaching style (zero-knowledge reader, every new term defined at first use, WikiLinks): `vault\Start Here.md`, `vault\Index.md`, `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md`, `vault\80 Work on the project\Logs\Phase 9 - Log.md` (new section 36), `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, and `vault\90 Reference\Terms\Words List.md` (new terms: line reference, dotted symbol, unpaired reference, closed-port stub). The note records the owner decisions A to I and the round-17 result.

### I. State proof

Nine suites ran fresh and solo (section 3): guard 114/114, graph 20/20, memory tools 68/68, config 79/79, paths web 40/40, stop ownership 33/33, logic 20/20, smoke 36/36, vault check 12/12; total 422 true checks. Live vault check: pass, 12/12, 0 misses (section 4). `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)` (`logs\fix-pass17-llama-swap-validate.out`). Live DB hashes unchanged: `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. Clean stop: ports 8080 to 8089 closed, no Python or llama process left, test claim folder empty (`logs\fix-pass17-end-state.json`). Writes stayed on E: and F: only; no file was written on the system drive.

## 2. Proof matrix (new or changed checks can fail)

| Proof | Broken copy or input | Result | Log and fail record |
| --- | --- | --- | --- |
| Clean line-ref copy | scratch tree with probe lines for 12:30, 16:9, `:2`, `:8080`, `http://127.0.0.1:8080/x`, `https://example.com:8443/path`, Windows path with `main` | exit 0, 12/12 pass, 1073 refs checked, 631 unpaired, 0 misses | `logs\fix-pass17-vault-clean.out`/`.json`; probe text `logs\fix-pass17-probe-note.md` |
| Dotted symbol stale ref | scratch copy, `GamePlan\31-fix-pass13.md` line 86 added with `sg.run_guarded` beside a ref to line 757 | exit 1; only `report_line_refs` false; 1 miss: claimed text not at line, claimed `sg.run_guarded` | `logs\fix-pass17-vault-dotted-stale.out`/`.json`; `logs\fixpass17-proofs\vault-dotted-stale.fail.json` |
| Unpaired ref out of range | scratch copy, `GamePlan\33-fix-pass14.md` line 72 added with no adjacent symbol and a ref to the 25-fix-pass10 report at line 9999 | exit 1; only `report_line_refs` false; 1 miss: line out of range (file has 63 lines); unpaired count +1 | `logs\fix-pass17-vault-unpaired-out-of-range.out`/`.json`; `logs\fixpass17-proofs\vault-unpaired-out-of-range.fail.json` |
| History word "moved" | scratch copy, `GamePlan\27-fix-pass11.md` line 81 added with the word "moved" and a stale ref to line 757 | exit 1; only `report_line_refs` false; 1 miss: claimed text not at line | `logs\fix-pass17-vault-history-moved.out`/`.json`; `logs\fixpass17-proofs\vault-history-moved.fail.json` |
| Old report in permanent scope | scratch copy, `GamePlan\13-fix-pass4-a-code-tests.md` line 82 added with a stale ref | exit 1; only `report_line_refs` false; 1 miss; docs_checked includes the pass-4A report | `logs\fix-pass17-vault-old-report.out`/`.json`; `logs\fixpass17-proofs\vault-old-report.fail.json` |
| Missing pass-17 README Loop row | scratch copy with pass-17 report present; `GamePlan\README.md` pass-17 row removed | exit 1; only `readme_shape` false; line count 71; latest_pass 17; loop_rows_required [15, 16, 17]; loop_rows_missing [17] | `logs\fix-pass17-vault-readme-missing-pass17-row.out`/`.json`; `logs\fixpass17-proofs\vault-readme-missing-pass17-row.fail.json` |
| Stale vault pass statements | scratch copy, Start Here pass-17 wording replaced | exit 1; only `vault_current_pass_statements` false; missing `fix passes 1 to 17` in Start Here | `logs\fix-pass17-vault-vault-missing-pass17-statements.out`/`.json`; `logs\fixpass17-proofs\vault-vault-missing-pass17-statements.fail.json` |
| Seed check broken copy | full-tree scratch copy, seed mapping shifted by 40 | exit 1; 114 checks; false only `test_port_base_seed_in_range`; failure summary names it; no traceback (a traceback is the printed Python error stack) | `logs\fix-pass17-guard-seed-broken.json`; `logs\fixpass17-proofs\guard-seed-broken.fail.json` |
| Two-copy parallel guard | two live-tree copies run at the same time sharing claims and ports | both exit 0, 114/114, all 114 check lines true, 0 false, RESULT: PASS | `logs\fix-pass17-guard-par-a.out`, `logs\fix-pass17-guard-par-b.out`, `logs\fix-pass17-guard-par.json`, `logs\fix-pass17-guard-proofs.json` |
| Proof details | script check of every fail copy (`logs\fix-pass17-fail-copy-check.json`) | all 13 fail JSON files have `exit_code` 1 and `failure_summary`, no traceback | `logs\fixpass17-proofs\` (13 files: 12 vault proofs + 1 guard proof) |

All vault proof runs exit 1, leave a `.fail` JSON with `exit_code: 1`, the right failed check and a `failure_summary` with no traceback; the clean copy exits 0. Scratch notes and trees were removed after the proofs; the logs are kept.

## 3. Suite counts (fresh, solo, no GPU)

| Suite | Checks | True | Exit | Log |
| --- | --- | --- | --- | --- |
| guard (`phase9_service_guard_test.py`) | 114 | 114 | 0 | `logs\fix-pass17-guard.json`/`.out` |
| graph tools | 20 | 20 | 0 | `logs\fix-pass17-graph.json`/`.out` |
| memory tools | 68 | 68 | 0 | `logs\fix-pass17-memory.json`/`.out` |
| config validate | 79 | 79 | 0 | `logs\fix-pass17-config.json`/`.out` |
| paths web | 40 | 40 | 0 | `logs\fix-pass17-paths.json`/`.out` |
| stop ownership | 33 | 33 | 0 | `logs\fix-pass17-stop.json`/`.out` |
| logic | 20 | 20 | 0 | `logs\fix-pass17-logic.json`/`.out` |
| smoke | 36 | 36 | 0 | `logs\fix-pass17-smoke.json`/`.out` |
| vault check | 12 | 12 | 0 | `logs\fix-pass17-vault.json`/`.out` |
| **Total** | **422** | **422** | **0** | `logs\fix-pass17-suites-summary.json` |

## 4. Live vault check

Final live run at pass 17: `logs\fix-pass17-vault.json` and `.out`, exit 0, 12/12 checks true; public files scanned 265 at pass 17 (266 after report 40, 268 after both round-18 audit reports, and 269 after report 42), vault notes 42, vault log refs checked 1639 missing 0, control-character hits 0, forbidden-name hits 0, drive-letter-rule hits 0, unresolved wikilinks 0; `report_line_refs` checked 1091 refs (640 with no adjacent symbol) across 66 docs at pass 17 with 0 misses; `readme_shape` 72 lines, 6 sections, latest pass 17, required [15, 16, 17], missing []; `vault_current_pass_statements` pass. Fix pass 18 adds check 13 (`vault_current_statement_lines`) and moves the live vault total to 13/13 (425 true checks; final counts and refs are in `GamePlan\42-fix-pass18.md`). `llama-swap -validate` exit 0 (`logs\fix-pass17-llama-swap-validate.out`); DB hashes unchanged; ports 8080 to 8089 closed; no Python or llama process; empty test claim folder (`logs\fix-pass17-end-state.json`).

## 5. Changed files

Code: `scripts\phase2_vault_check.py` (checker scope, dotted and unpaired refs, history handling, exact path resolution, port-like and ratio-like range and list skipping, comment line 335; new `vault_current_pass_check` spec for pass 17) and `scripts\phase9_service_guard_test.py` (seed check isolated from live claims and open ports; same line count and anchors). `scripts\service_guard.py` was not changed.
GamePlan: `13-fix-pass4-a-code-tests.md`, `13-fix-pass4-b-docs.md`, `15-fix-pass5.md`, `17-fix-pass6.md`, `23-fix-pass9.md`, `25-fix-pass10.md`, `27-fix-pass11.md`, `29-fix-pass12.md`, `31-fix-pass13.md`, `33-fix-pass14.md`, `35-fix-pass15.md`, `37-fix-pass16.md`, `README.md`, new `39-fix-pass17.md`; the three round-17 audit reports `38-swarm-round17-a-code.md`, `38-swarm-round17-b-tests.md`, `38-swarm-round17-c-docs.md` were untracked at start and are committed with this pass.
Vault: `vault\Start Here.md`, `vault\Index.md`, `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md`, `vault\80 Work on the project\Logs\Phase 9 - Log.md`, `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, `vault\90 Reference\Terms\Words List.md`.
Evidence kept under `logs\`: `logs\fix-pass17-*` (backup, state check, suite logs and JSON, vault proofs, guard proofs, llama-swap validate) ; `logs\fix-pass17-vault-audit-proofs.json`, `logs\fix-pass17-vault-audit-*` and `logs\fix-pass17-fail-copy-check.json`; and `logs\fixpass17-proofs\` (13 fail copies); `logs\fixpass16-proofs\` is untouched. Scratch `tmp\fixpass17_scratch` and `tmp\_fix17*` were removed after the proofs.

## 6. Backup, state and commit

- Backup before edits: `logs\fix-pass17-backup.txt` PASS; slot `backups\slot1\2026-12-23` (old slot1 2026-12-22 rotated), 195 files / 4,191,765 bytes; backups total 33,621,643 bytes after backup (cap 429,496,729,600 bytes, under the 400 GB cap by 429,463,107,957 bytes); main backup untouched.
- Live DB hashes before and after: `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`.
- No model was loaded, no llama-server or llama-swap process was started, no training run, no speed or benchmark run; `llama-swap -validate` only checks the config.
- Branch `main`, no remote, nothing pushed. Pass commit: `c889ef3471720626b3dff9669d5d622dc70092e1` (author MrBubba <mrbubba@localhost>, branch main, no push). Record commit: `dd0e7f9799bd96c7836c9c50bad05968e47f0974` writes this hash into the report and vault. Audit follow-up commit: `9210196fbee1ba80118e0bba2c303d7c7586648d`.

## 7. Not verified without the GPU or a model load

No model was loaded and no GPU run was made in this pass. Model load time, VRAM use, token speed, GPU inference, a live llama-swap launch and a real chat were not tested; only the config validation (`llama-swap -validate`) ran. Everything else above was run on this machine without the GPU.

## 8. Auditor follow-up (2026-12-23)

One read-only auditor pass ran after the record commit and found stale refs left by the README trim and the Start Here pass bullets, a path-resolution fallback, and a port-range shorthand edge. The audit follow-up commit `9210196fbee1ba80118e0bba2c303d7c7586648d` fixes them:

- Stale refs: old `GamePlan\README.md` line 21/71 refs in `13-fix-pass4-b-docs.md`, `15-fix-pass5.md`, `17-fix-pass6.md`, `19-fix-pass7.md`, `23-fix-pass9.md`, `27-fix-pass11.md`, `25-fix-pass10.md` and `33-fix-pass14.md` now point at `GamePlan\README.md:18` (audits row) and `GamePlan\README.md:65` (build row), with notes that the file was trimmed to 72 lines. `Start Here.md` refs in `31-fix-pass13.md` and `33-fix-pass14.md` now point at `vault\Start Here.md:68` (current-counts line after the pass-18 bullet) and `vault\Start Here.md:54-55` (definition bullets). Short helper names in `15-fix-pass5.md` and `19-fix-pass7.md` now use the full `scripts\phase9_clean_stop_*.py` names and current lines; the `40 J-Space\J-Space.md:284` ref in the Phase 9 log is now `vault\40 J-Space\J-Space.md:284`.
- Checker: `_resolve_ref_path` has no suffix or basename fallback for paths with a directory; such a path must exist exactly from the project root (or from the vault for a vault-relative note path). Bare names must match one file; bare `README.md` resolves to the root README. Port-like (8000 to 8999) and ratio-like (24 or less) shorthand numbers, lists and ranges are skipped, so `:8080-8089` and `:12-13` are not line refs. Line numbers of the checker and its anchors did not change.
- Proofs: `logs\fix-pass17-vault-audit-proofs.json` records fresh scratch-copy runs against the hardened checker. Dotted-stale, unpaired-out-of-range, history-moved and wrong-path copies exit 1 with only `report_line_refs` false and a `.fail` JSON (`logs\fixpass17-proofs\vault-audit-*.fail.json`); the missing README row copy fails only `readme_shape`; the stale vault statement copy fails only `vault_current_pass_statements`; the clean range copy passes 12/12 with 0 misses. `logs\fix-pass17-fail-copy-check.json` confirms all 13 fail copies have `exit_code: 1`, a `failure_summary` and no traceback.
