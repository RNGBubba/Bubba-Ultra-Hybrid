# Pass 142s-release-pack-refresh: release pack numbers, loop-log rows and overwrite guard

Date: 2026-12-29. Branch `main`, start HEAD `b5838e2` (pass 142r). Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142s closes both blockers and all four smaller items from `GamePlan/Audit-release-gate-8-2026-12-29.md` (read-only audit, gitignored, not edited and not committed), with one limit explained in section 2. The release pack now shows measured numbers from the tracked tree at the release commit. The two joined loop-log rows are split into one row per pass. The release notes name the skill upload button and the two-click trashcan delete. The checklist points at the real README section. Old test and QA scratch folders in `tmp/` are deleted. A skill overwrite now needs an explicit server-side confirmation value, and a test covers it. No product feature behaviour changed apart from that server-side overwrite guard. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142s-release-pack-refresh"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`: **617 files / 31,267,566 bytes** (started 2026-12-29 10:26:08, finished 10:26:10); backups total after = 255,148,065 bytes. The old same-day slot copy was rotated after the verified copy.

## 1. Release pack numbers (blocker 1)

Every number below is measured, not copied from an older report. Method: after all pass 142s edits were in place, I listed the files Git tracks (`git ls-files`; the new pass 142s report and loop-log archive are tracked too, and the release commit contains them), read each file's size on disk with `os.stat`, then added files and bytes per top-level folder. The same command was repeated after the final edit; the numbers in `GamePlan/HF-UPLOAD-2026-12-30.md`, `GamePlan/RELEASE-NOTES-2026-12-30.md`, this report and the vault note all match that final tree. Per-row detail:

- Tracked project tree: **2,914 files, 1,039,965,932 bytes**.
- Root files: 18 / 124,107.
- `GamePlan/`: 241 / 4,731,988.
- `LICENSES/`: 22 / 160,418.
- `benchmarks/`: 6 / 19,239.
- `config/`: 23 / 140,285.
- `research/`: 1 / 6,467.
- `scripts/`: 220 / 8,248,017.
- `tools/`: 2,307 / 1,022,436,117.
- `vault/`: 67 / 2,244,740.
- `website/`: 9 / 1,854,554.
- Optional HF mirror total (tracked tree plus the 8 GGUF files and the 11 model-card/licence files): **2,933 files, 13,747,205,557 bytes**.

The 8 GGUF files on disk still match the sizes in the upload list and total 12,707,151,680 bytes; the stray 9th GGUF (`qwen2.5-0.5b-instruct-q4_k_m.gguf`, 491,400,032 bytes) is not in the upload list. The 10 licence/notice files total 82,474 bytes and the model card is 5,471 bytes; the model repo total stays 12,707,239,625 bytes in 19 files. The HEAD hash lines in `GamePlan/HF-UPLOAD-2026-12-30.md`, `GamePlan/RELEASE-NOTES-2026-12-30.md` and `GamePlan/RELEASE-DAY-CHECKLIST.md` now state plainly that the hash is filled in at release time, because a commit cannot contain its own hash.

## 2. `GamePlan/README.md` joined rows (blocker 2)

The two joined rows were split into one row per pass in `GamePlan/Loop-log-archive-1-96.md`: 36 early rows (drafts 1 to 4, audits 1 to 4, the new-build decision, phases 0 to 10 and fix passes 1 to 16) and 51 build/report rows (every pass 47 to 96 plus 93b, including separate rows for 64, 65, 69, 70, 78, 81, 89, 94 and 95; the old joined row body had 47 mentions of 46 unique report files, so passes 69, 70, 78, 81 and 89 were added from their own reports). The original row summaries are kept in that file. `GamePlan/README.md` keeps its remaining rows unchanged, adds a new row for pass 142s and keeps the existing pass 142r row unchanged, with one prose note after the table that points to the archive. It is exactly 80 lines with the same six `##` sections.

**What was not fixed, and why:** the literal split cannot be kept inside `GamePlan/README.md` itself. The early history and the 51 build/report rows plus the existing recent rows would need more than 100 table rows, and `scripts/phase2_vault_check.py` `readme_shape_check` fails a README over 80 lines (the project rule is 50 to 80 lines). Moving the rows to the linked archive keeps one row per pass and keeps history, while `GamePlan/README.md` stays at 80 lines and six sections.

## 3. Release notes wording (smaller item 3)

`GamePlan/RELEASE-NOTES-2026-12-30.md` "Tools" bullet now names the **Upload skill** button (Markdown `.md` file, checked before saving, asks for Overwrite skill before replacing an own skill) and the two-click trashcan delete on skill boxes and MCP tool server boxes (first click turns it red and asks for a second click; built-ins cannot be deleted; a backup is written first). Plain wording, no banned product names.

## 4. Checklist section pointer (smaller item 4)

`GamePlan/RELEASE-DAY-CHECKLIST.md` step 2 now says `README.md` section 6, which is the real section ("6. Results, licence and links"), instead of section 9. The checklist intro also says the HEAD hash lines in the release notes and upload list are filled in at release time.

## 5. `tmp/` cleanup (smaller item 5)

Deleted only folders that a test or QA script creates as a temporary working folder and that no script or config needs. Measured method: summed file sizes on disk for each folder just before removal. Removed **67 folders / 22,307 files / 2,527,656,612 bytes** in total:

- 16 `_finetune_bench_test_<pid>` folders: 48,204,874 bytes (16 folders, 12,464 files).
- 8 `_front_door_swap_test_<pid>` folders: 1,128,527 bytes (8 folders, 604 files).
- 2 `_launcher_check_<pid>` folders: 18,537 bytes (2 folders, 20 files).
- 8 `_phase8_logic_<pid>` folders: 65,147 bytes (8 folders, 233 files).
- 2 `_phase8_smoke_<pid>` folders: 11,618 bytes (2 folders, 6 files).
- 6 `_phase9_guard_test_<pid>` folders: 1,967,852 bytes (6 folders, 615 files).
- 1 `_phase9_stop_ownership_test_<pid>` folder: 1,188 bytes (1 folder, 5 files).
- `_qa141_browser_408`: 11,043,815 bytes (124 files).
- `_qa141g_browser_10572`: 139,264 bytes (8 files).
- `_qa142a_work`: 1,358,260,154 bytes (4,413 files).
- `_qa142e_browser_7336` and `_qa142e_browser_7436`: 278,532 bytes (17 files).
- 4 `_qa142f_browser_<pid>` folders: 404,763,417 bytes (1,326 files).
- 5 `_qa142g_browser_<pid>` folders: 664,364,655 bytes (2,109 files).
- 4 `_qa142k_fresh_clone_<pid>` folders: 37,408,775 bytes (361 files).
- 2 `_website_theme_test_<pid>` folders: 257 bytes (2 files).
- 4 empty `pb120_data_<suffix>` folders: 0 bytes.

Full exact folder names are in the run log `logs/pass142s-tmp-cleanup.txt` and in the summary table below. **Left in place because I am not sure they are scratch or a script may need them:** `_test_port_claims` (used by `scripts/service_guard.py`), `node-compile-cache` and `npm-cache` (tool caches), `untracked-audits` (audit notes), `_qa142a_state_orig`, `qa142i`, `pass137-stack`, `snapshot-142g-data`, `pass139run`, `pass56-faketorch`, `pass56-plan-test`, `exp138work` to `exp138work6`, `_p140probe3`, `_p140probe4`, `_probe121_site`, `probe121_embedder_06b`, `probe121_reranker_06b`, `probe13_headers`, `probe13_sig`, `probe13b`, `probe_kw70`, `qa134_shot`, `qa142e-live`, `tmp7xo23wwd`, `tmp9yjbjks9`, plus the loose scratch files in `tmp/` root (old logs, probes and outputs). `tmp/` went from 2,936,879,554 bytes before cleanup to 409,222,942 bytes after cleanup (measured with the same file-size sum).

### Removed folders (exact names)

| Folder | Bytes |
| --- | ---: |
| `_finetune_bench_test_11464` | 2,301,987 |
| `_finetune_bench_test_128` | 2,970,842 |
| `_finetune_bench_test_13096` | 2,156,691 |
| `_finetune_bench_test_3648` | 3,518,287 |
| `_finetune_bench_test_3940` | 2,085,772 |
| `_finetune_bench_test_468` | 3,748,066 |
| `_finetune_bench_test_4684` | 2,971,420 |
| `_finetune_bench_test_5740` | 2,925,615 |
| `_finetune_bench_test_7260` | 2,809,952 |
| `_finetune_bench_test_7268` | 3,508,586 |
| `_finetune_bench_test_8172` | 3,328,351 |
| `_finetune_bench_test_8200` | 3,740,610 |
| `_finetune_bench_test_8368` | 3,223,748 |
| `_finetune_bench_test_8456` | 2,971,467 |
| `_finetune_bench_test_8596` | 2,970,414 |
| `_finetune_bench_test_9348` | 2,973,066 |
| `_front_door_swap_test_10988` | 142,000 |
| `_front_door_swap_test_11556` | 138,315 |
| `_front_door_swap_test_13136` | 141,976 |
| `_front_door_swap_test_1856` | 141,974 |
| `_front_door_swap_test_3056` | 141,983 |
| `_front_door_swap_test_3272` | 138,305 |
| `_front_door_swap_test_5372` | 141,988 |
| `_front_door_swap_test_9488` | 141,986 |
| `_launcher_check_11284` | 15,644 |
| `_launcher_check_212` | 2,893 |
| `_phase8_logic_10284` | 5,506 |
| `_phase8_logic_11700` | 9,735 |
| `_phase8_logic_5328` | 9,712 |
| `_phase8_logic_6284` | 5,506 |
| `_phase8_logic_6568` | 9,712 |
| `_phase8_logic_7380` | 5,506 |
| `_phase8_logic_8204` | 9,735 |
| `_phase8_logic_9512` | 9,735 |
| `_phase8_smoke_4820` | 5,809 |
| `_phase8_smoke_8180` | 5,809 |
| `_phase9_guard_test_11848` | 721,628 |
| `_phase9_guard_test_6368` | 21,028 |
| `_phase9_guard_test_7060` | 642,448 |
| `_phase9_guard_test_8064` | 21,028 |
| `_phase9_guard_test_9488` | 21,028 |
| `_phase9_guard_test_9932` | 540,692 |
| `_phase9_stop_ownership_test_5436` | 1,188 |
| `_qa141_browser_408` | 11,043,815 |
| `_qa141g_browser_10572` | 139,264 |
| `_qa142a_work` | 1,358,260,154 |
| `_qa142e_browser_7336` | 139,264 |
| `_qa142e_browser_7436` | 139,268 |
| `_qa142f_browser_208` | 134,873,194 |
| `_qa142f_browser_5380` | 134,879,388 |
| `_qa142f_browser_828` | 134,871,567 |
| `_qa142f_browser_9152` | 139,268 |
| `_qa142g_browser_11564` | 134,873,209 |
| `_qa142g_browser_13204` | 111,767,338 |
| `_qa142g_browser_828` | 139,035,588 |
| `_qa142g_browser_9064` | 139,068,674 |
| `_qa142g_browser_9844` | 139,619,846 |
| `_qa142k_fresh_clone_10784` | 8,728,813 |
| `_qa142k_fresh_clone_12728` | 8,382,902 |
| `_qa142k_fresh_clone_3572` | 10,077,995 |
| `_qa142k_fresh_clone_7840` | 10,219,065 |
| `_website_theme_test_10888` | 128 |
| `_website_theme_test_7328` | 129 |
| `pb120_data_9isqnmwm` | 0 |
| `pb120_data_btar7_aj` | 0 |
| `pb120_data_kdawgfv_` | 0 |
| `pb120_data_v92xmva9` | 0 |

## 6. Skill overwrite server-side guard (smaller item 6)

`scripts/skills_store.py` `upload_skill` still asks for Overwrite through the page (HTTP 409 `SkillExistsError` when `overwrite` is false or missing). When `overwrite` is true for an existing own skill, the request must now also carry the exact string `confirm: "OVERWRITE"`; a plain `overwrite: true`, a wrong string, or a missing value is refused with HTTP 400 and a plain sentence, and the old skill is not changed. `website/app.js` `skillsUploadSend` sends `confirm: 'OVERWRITE'` only on the second request after the user presses **Overwrite skill** in the ask dialog, so the current page flow works. Built-in skills are still refused before the overwrite check. New test check `upload_overwrite_needs_explicit_confirm` in `scripts/pass142r_test.py` proves both refusals leave the file unchanged; the existing overwrite test now sends the confirm value.

## 7. Vault update

`vault/10 Model/Get the Models With One Script.md` gets a new **Pass 142s: release pack refresh** section beside the pass 142p section. It gives the measured tracked tree total, repeats the 8-file and licence totals and the stray 9th GGUF warning, names the release-pack changes in plain words, and links [[Start Here]], [[Main Brain - Bubba 4B]] and [[Index]]. The old pass 142p numbers stay as history with a note that pass 142s refreshes them.

## 8. Checks and exact counts

Backup result: `RESULT: PASS`, 617 files / 31,267,566 bytes (see Backup).

| Check | Result |
| --- | --- |
| `scripts/pass142r_test.py` | PASS 36/36 (exit 0) |
| `scripts/website_skills_test.py` | PASS 22/22 (exit 0) |
| `scripts/website_mcp_test.py` | PASS 27/27 (exit 0) |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0) |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| `scripts/phase2_vault_check.py` | RESULT: PASS (exit 0) |
| `scripts/launcher_check.py` | RESULT: PASS 35/35 (exit 0) |
| Live ports 8080, 8084, 8087, 8088, 8089, 8090 `/health` | all six answered 200 (8080, 8084, 8087, 8088, 8089, 8090) |

`README.md` was not edited and stays 77 lines. No model was loaded and no GPU work ran.

## 9. Review and Doc Auditor

- Review sub-agent (run before the Doc Auditor, read-only): scores spec 7, design 8, correctness 7, quality 8. It confirmed the manifest numbers, GGUF and licence sizes, README 80 lines / six sections / pass 142r row intact, the overwrite guard and page flow. It found wrong per-prefix `tmp/` summary numbers (fixed), stale local sizes in the upload list (fixed), missing archive rows for passes 78, 81 and 89 (added), off row counts in section 2 (fixed), an overclaim in the release notes (fixed), the pre-staging banned-name run (rerun after staging) and the literal comparison wording in section 11 (reworded).
- Doc Auditor (run after the Review fixes, read-only): scores spec 8, design 8, correctness 8, quality 8. It confirmed the manifest numbers, all group rows, mirror total, GGUF and licence sizes, 54 LFS DLLs, 2,011 tracked vendor files, README shape, 87 archive rows, the overwrite guard, no banned names and the stray GGUF handling. It found one wrong `tmp/` prefix sum (fixed), report placeholders to fill (filled), a wording overclaim in section 2 (fixed), the stale `logs/` size (refreshed after the final checks), stale staging (restaged) and the need to rerun the banned-name scan and vault check after the final edits (done).

## 10. Items not fixed and why

1. **Literal one-row-per-pass split inside `GamePlan/README.md`** — not possible together with the fixed 80-line rule; done as one row per pass in the linked `GamePlan/Loop-log-archive-1-96.md` instead (section 2).
2. **Uncertain `tmp/` folders and loose files** — left in place on purpose because I cannot prove no script or audit needs them (section 5).
3. **Owner items** — left for the owner, not decided: the revenue cap; the two model-attribution confirmations (embedding/reranker attribution wording and Ornith upstream notices); the NVIDIA CUDA EULA read; the decision on whether tracked historical `GamePlan` reports ship, are scrubbed or are excluded; the stray 9th GGUF `models/qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes, stays local and is never in an upload list); Linux and macOS start/stop proof; real benchmark scores.

## 11. No forbidden names or private paths

No banned product names, no product-comparison phrases, no personal paths, no drive letters from the owner's machine and no machine name were added by pass 142s. The banned-name scan and vault check are in the table above. No upload and no push were done.
