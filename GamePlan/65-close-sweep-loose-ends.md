# 65 — Close the four small loose ends from the full test sweep

Date: 2026-12-25. Follow-up to `GamePlan\64-full-test-sweep.md` (commit `48025dd`). Four small loose ends, no feature work. Scope: `scripts\phase7_smoke.py`, `scripts\finetune_bench_test.py`, `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, `vault\Start Here.md`, `vault\70 Tests and benchmarks\Benchmarks.md`, `GamePlan\README.md`, `GamePlan\64-full-test-sweep.md`. No `website\` file was edited.

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no install, no compile, no real server. Pre-edit backup: `logs\pass65-pre-edit-backup.txt` PASS (slot3/2026-12-30, oldest slot rotated; `backups\main` untouched).

## 1. `scripts\phase7_smoke.py` exits non-zero on a failed check

- `main()` now returns `0` when the saved result has `pass: true` and `1` otherwise; the `__main__` block calls `sys.exit(main())`. All output lines are unchanged.
- Pass proof: `python -B scripts\phase7_smoke.py` exits 0, `SMOKE RESULT: PASS` with 14/14 checks (`logs\pass65-phase7-smoke-pass.txt`).
- Forced-fail proof: a temp copy under `tmp\pass65_force_fail\` (made and deleted by the test; real script never edited for the fail) had its `shutdown` check forced to compare against `999` and its output paths pointed at the temp folder. It printed the same lines with `SMOKE RESULT: FAIL` and exited 1.

## 2. Self-audit prints no FAIL line

- `scripts\phase9_part3_selfaudit.py` checks the Phase 9 note status line by fixed position (line 9 of the note). The note had `Plain words: [[Words List]].` at line 9 and the `Status:` line at line 11 after the later style change, so the check read the wrong line. The note wording was already correct.
- Fix: in `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, the `Status:` line now sits right under the title (line 9) and the `Plain words` line is below it (line 11). No change to the self-audit script.
- Rerun: `python -B scripts\phase9_part3_selfaudit.py` exits 0 with 64 OK lines and 0 FAIL lines (`logs\pass65-selfaudit.txt`).

## 3. `GamePlan\README.md` loop log rows for reports 47 to 59

- Added 13 rows, in the same style and chronological order as the existing rows: reports 47 to 59, each with its one-line summary and the commit it landed in (`798cacb`, `816329b`, `27891a3`, `c3a1513`, `3662b7d`, `cdb45e9`, `4f9beae`, `1beb731`, `ddb7fae`, `a78e269`, `ea8c868`, `f30c54d`, `4ba56eb`; report 51 also names its code commits `135f2a1`, `3ffa804`, `1c01ec5`).
- Line budget: adding 13 rows would have taken the README to 92 lines, past its 50–80 line rule. Detail moved into the existing loop-log vault note [[Start Here]] (plus [[Phase 9 - Log]]): the early draft/audit rows, the build row and the fix pass 11–16 rows were combined into one row linked to [[Start Here]]; fix pass 17, 18 and 19 keep their own rows (the vault check `readme_shape` requires the last three fix-pass rows); the trainer audit 60 and auto-merge audit 61 rows were combined into one row. A short note at the top of the Start Here current-state list records where the moved detail lives.
- Result: `GamePlan\README.md` is 80 lines with 6 `##` sections (limit kept), with the pass 65 row added too.

## 4. Bench resources check says "system busy, not measured" instead of failing

- The check `bm_full_real_resources_and_swap` in `scripts\finetune_bench_test.py` now calls the new helper `_bm_full_resources_verdict(all_modes)`. It returns `pass`, `skip` or `fail`.
- A missing Mode A cold-load time is a **skip** with the reason `system busy, not measured (...)` only when Mode A started with something already loaded (`previous_running` is not empty or `already_loaded` is true). On a quiet PC (nothing loaded before Mode A) a missing cold-load time is still a **fail**, and any other resource or swap mismatch still fails.
- A skip is stored as text in the check list (`bm_full_real_resources_and_swap: SKIP: system busy, not measured (...)`) and in `skipped` in the bench JSON; it does not count as a pass or a failure.
- Proof: new check `bm65_resources_busy_skip_and_quiet_fail` builds temp mode states with no Mode A cold-load time: something loaded before A gives `skip` with the reason naming the loaded model; `already_loaded` also gives `skip`; a quiet PC with no cold-load time gives `fail`; a normal cold-load state gives `pass`. Bench run: PASS 176/176 (`logs\pass65-bench-test.txt`), including `bm_full_real_resources_and_swap: True` on this quiet run.

## Checks passed

- Pre-edit backup: `logs\pass65-pre-edit-backup.txt` PASS.
- `python -B -m py_compile scripts\phase7_smoke.py scripts\finetune_bench_test.py` — pass.
- `scripts\phase7_smoke.py` — exit 0, PASS 14/14 (pass run); temp forced-fail copy — exit 1, `SMOKE RESULT: FAIL`.
- `scripts\phase9_part3_selfaudit.py` — 64 OK, 0 FAIL lines.
- `scripts\finetune_bench_test.py` — PASS 176/176 (175 earlier checks plus `bm65_resources_busy_skip_and_quiet_fail`).
- `scripts\launcher_check.py` — PASS 25/25 (`logs\pass65-launcher.txt`).
- `scripts\phase2_vault_check.py` — PASS (`logs\pass65-vault-check.txt`); README 80 lines, 6 sections.

## Commit and what waits

- Commit `f5d0814` as MrBubba (no push): `scripts\phase7_smoke.py`, `scripts\finetune_bench_test.py`, `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, `vault\Start Here.md`, `vault\70 Tests and benchmarks\Benchmarks.md`, `GamePlan\65-close-sweep-loose-ends.md`, `GamePlan\README.md`; a small follow-up commit records the hash in `GamePlan\64-full-test-sweep.md` and the README pass 65 row. No `website\` file was edited.
- Still waits for the owner: the live runs only (first real training run and auto-merge, live embedder switch, full-system benchmark, recall check and the live plan/acceptance suites on llama-swap, real models and the GPU).
