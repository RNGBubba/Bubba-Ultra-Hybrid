# 63 — Browser review of 07 Fine-tuner and 08 Benchmarks at 1280 px and 375 px (pass 63)

Date: 2026-12-25. Owner request after commit `deff4b3`: look at tabs 07 Fine-tuner and 08 Benchmarks in a real browser for the first time, including the controls added by pass 57 (auto-merge, snapshots, rollback) and pass 58 (memory embedder switch), at desktop 1280 px and phone 375 px width; fix small visual defects in `website\` only; write the docs. Pass 62 is in progress on another chat at the time of writing (memory service restart work in `config\finetune.json` and `scripts\auto_merge.py`), so this report uses number 63. Matching vault notes: [[Fine-tuner and Benchmarks]], [[Benchmarks]], [[Trainer Website]], [[Phase 9 - Log]].

Hard rules kept: no training run, no GPU test, no model load, no install, no build, no torch-heavy import, no real benchmark run. Only the website ran, on temp port **18091** with a temp config and temp data folder (both under `logs`, removed afterwards); the GPU was left alone and the temp server was stopped. Sample state: two sample fine-tune runs, one dataset, one mock snapshot folder under `backups\auto-merge\main_4b` (removed after the review; the empty `backups\auto-merge` folder that this pass created was removed too), and six benchmark dry runs seeded through the API. No live config key was changed from the page: the auto-merge switch, Start run, Rollback, Export, Switch memory embedder, Resume, and Compare-refusal requests were checked by reading or by the server refusal only. The two 400 responses in the request log are the intentional compare refusal and its repeat.

Backup before edits: slot5 `2026-12-26` (242 files / 6,583,557 bytes; log `logs\browser-review-before-backup.txt`, PASS). Earlier date labels collided with existing slots.

## Screens looked at

| Tab | Width | Views |
| --- | --- | --- |
| 07 Fine-tuner | 1280 px | Top and summary; Part to train picker (all 8 parts selected one by one); base weights/status/method/export card; dataset, engine and setting fields; auto-merge switch and note; saved runs; completed run detail with checkpoints, **Export plan** and **Export model files**; card D merged file, snapshot row and **Rollback**; embedder card warning, backup path and **Switch memory embedder**. |
| 07 Fine-tuner | 375 px | Top; part card and setup fields; checkpoint folder, auto-merge switch, Start run and saved run cards; card D with the main snapshot and Rollback; embedder warning and button. |
| 08 Benchmarks | 1280 px | Per-part form and 8-test list; Full system block for All four, A, B, C and D; stack line and Start button state for each; saved Full-system and Per-part dry runs; compare block with dry-run note. |
| 08 Benchmarks | 375 px | Top and summary; per-part kind choices and form; Full system block with Mode B; saved runs with sample marking; "not scored" Mode B and C boxes; per-part dry runs; compare refusal message. |
| Both | both | Tabs open one at a time (one visible panel); state kept across switching: Fine-tuner run detail stayed open, Benchmarks stayed on Full system with Mode D and the same compare picks. |

Evidence screenshots are kept in `logs\browser-review-screens\`. After fixes: `ft-1280-fixed-top.png`, `ft-1280-fixed-auto.png`, `ft-1280-fixed-models.png`, `ft-1280-fixed-embedder2.png`, `ft-375-fixed-top.png`, `ft-375-fixed-a.png`, `ft-375-fixed-b.png`, `ft-375-fixed-c.png`, `ft-375-fixed-d.png`, `bm-1280-part-top.png`, `bm-1280-full-fixed.png`, `bm-1280-runs-fixed.png`, `bm-375-fixed-top.png`, `bm-375-fixed-a.png`, `bm-375-fixed-full.png`, `bm-375-fixed-runs.png`, `bm-375-fixed-notscored.png`, `bm-375-fixed-partruns.png`. Before views kept for comparison: `ft-1280-embedder.png`, `ft-375-b.png`, `ft-375-d.png`, `bm-1280-full.png`, `bm-375-a.png`, `bm-375-full.png`, `bm-375-compare.png`. At 375 px the preview tool lays the page out in a 360 px wide column inside a 1280 x 720 capture, so the right side of each phone capture is blank; that is the capture window, not the page. The page itself has no horizontal overflow (Fine-tuner `scrollWidth` 360, Benchmarks 361, viewport 375).

Console: no script errors. The only failed responses are the two expected HTTP 400 refusals from the compare test.

## Defects found and fixed (in `website\` only)

| # | Defect seen in the browser | Fix |
| --- | --- | --- |
| 1 | The auto-merge checkbox looked detached: checkbox at the far left, uppercase label in the middle, "default on" at the far right, on both widths. | Rebuilt the control as the same boxed switch row used in Chat (`label.ft-toggle` + `.switch` in `website\index.html` and `website\styles.css`), with the checkbox and switch on the right. The existing `#ft-auto-merge` id and save call are unchanged. |
| 2 | "Auto-merge" and "snapshot" were not explained in plain words at the controls. | Rewrote the note under the switch: auto-merge means the trainer builds, converts and swaps the new file in as the one active file for that part after a real run; it first saves a copy of the old file and config lines (called a snapshot) so Rollback can put them back; dry, failed and stopped runs never do this. Added a plain-words intro line in card D, renamed "Auto does" to "Auto-merge does", renamed the card heading to "Current model files, snapshots and rollback", added a Rollback tooltip, and rewrote the footnote sentence in the same words. |
| 3 | The embedder card repeated its warning twice (a long "Where it stops" row and a near-identical paragraph) in small grey type, and the backup path rendered as `backupsauto-mergeembedder_06bdb-<stamp>memory.db`. The JS string literal had single backslashes (`\a`, `\e`, ...), so JavaScript dropped them. | The embedder card now shows one boxed warning (`.ft-warn`) before the **Switch memory embedder** button, using the pass 61 wording: stop llama-swap and any other GPU job, keep the site and memory service running, do not save new memories while the switch runs, restart the memory service after the embedder export; then the order and the rollback rule. The path now renders with forward slashes and the `<stamp>` placeholder, and reads correctly (the real stamp folder is made by the switch at run time, so no such folder exists on this PC yet). Other parts keep the "Where it stops" row. |
| 4 | On the phone width, the Fine-tuner target and model cards squeezed values into a 155 px column, making up to 16 lines per row; the two-column `.ft-grid-2` rows stayed side by side and squeezed the Context/Engine selects and hints, and the Benchmark Model/Model kind, Label/Linked fine-tune run fields. "PART TO TRAIN" broke into two lines. | At 560 px and below: `.ft-grid-2` becomes one column, `.ft-target-row` puts the label above the value, field labels wrap between label and hint instead of breaking the label, and checkpoint/snapshot rows wrap cleanly. Tags in card heads no longer shrink ("2.82 GB active" stays on one line). |
| 5 | `.ft-field select` asked for `font-family: var(--body)`, which is not defined on this site and fell back silently. | Changed it to `var(--sans)`. |
| 6 | With Full system picked, the "Model kind" select sat alone in the left half of a two-column row, leaving an empty right half at 1280 px. | `syncBmKind()` now adds `bm-grid-single` to that row in full mode; the field spans the full card width. |
| 7 | The full-system stack line repeated every missing service twice: once in the message and again after "Missing or busy:". | Only reasons not already in the message are appended, in both the live stack line and the start refusal path. |
| 8 | Dry-run scores looked like real percentages: only a small tag and the run name said dry run; the average chip read "62.5 / 100 avg" like a measured result. | Every dry-run card now shows a mustard **Sample avg X / 100** chip in the head, per-part dry runs get the explicit line "Dry run: every score here is sample data only. No model was loaded.", and the compare drop-downs say "dry run, sample scores" (per-part) or "dry run, sample data" (full). The existing dry-run tag and the compare table's dry-run note stay. |
| 9 | "Not scored" router rows existed in the saved data and `run.md` but not in the tab: a saved Mode B run only showed "Router picks 28.6 / 100 · 2/7 checks". | Saved full-system cards now add a dashed mustard box for each mode with not-scored prompts, read from `full_run.modes[].router.not_scored`: "Not scored in Mode B: r04, r05, r06, r07, r08, x02, x04 (need the slot model; this mode loads no slot model). Scored router checks: 2/7." An "All four modes" run shows one box for Mode B and one for Mode C. This works on dry runs and on the real-run shape recorded in `logs\finetune-bench-test-evidence\benchmark-full-real-all.md`. |

Files changed in this pass: `website\index.html`, `website\app.js`, `website\styles.css`. The same website files also carried the pass 61 text edits (embedder warning wording), which pass 61 left unstaged for this commit; they are committed here with the review fixes.

## Checked and working as intended

- **Part picker**: all 8 parts are in the picker: Main model (Bubba 4B), Embedder, Reranker, Drafter slot 0.8B, Drafter slot 2B, Ornith 9B sidecar, MTP head, Vision projector. Selecting each one showed base weights present on disk, status ready, a context list suited to the part, and Start run enabled. If weights are missing or a part is blocked, the card and Start note already print "weights not downloaded yet" and the blocker list (none are blocked on this PC now). The Ornith 9B sidecar card honestly shows "file missing" for its current merged LoRA file while its base weights are present.
- **Dataset and run controls**: the saved dataset `support-notes.txt` is listed; run name, base weights, engine note, settings, checkpoint folder, auto-merge switch and Start run note are readable.
- **Saved runs and Export**: the completed sample run opens a detail card with run id, target, engine, model, dataset, context, checkpoints folder, sessions, progress bar, checkpoints and both **Export plan** and **Export model files**; the stopped sample run offers Resume and Export plan only. Nothing was exported or resumed.
- **Card D (merged files, snapshots, Rollback)**: Main model shows `models/Qwen3.5-4B-Q4_K_M.gguf`, the snapshot row `snap-review-20261224 · run ft-20261224-120000-a1b2c3 · previous 2.82 GB`, and a **Rollback** button; other parts show "No snapshots yet. One is made before each auto-merge swap."
- **Embedder switch**: warning box, backup path and **Switch memory embedder** button are visible and reachable at both widths; the button was not pressed.
- **Benchmarks per-part**: the 8 tests, checkboxes, Select all, GPU notice, model select, model kind, label, linked fine-tune run, dry-run buttons, and saved per-part dry runs are readable at both widths.
- **Full system**: picking All four, A, B, C and D updates the mode note, stack line and Start button each time; with the stack offline every mode shows **Full system not ready — cannot start** (disabled) and names the four missing services once, while **Dry run full system (sample data)** stays enabled. Mode B and C notes say the 7 slot prompts are recorded and not scored.
- **Compare**: per-part base vs fine-tuned dry runs show the table with the dry-run "sample scores only" note; Full-system Mode B base vs All four modes fine-tuned shows the refusal `Could not compare runs: pick two full-system runs of the same mode: ... cannot be compared` in the full-system compare block, with no table.
- **Tabs**: one panel visible at a time; switching away and back keeps the other tab's selections and open run detail.

## Still off or open (not fixed here)

- **Compare refusal names**: when a full "All four modes" run is paired with a single-mode run, the refusal sentence names Mode A (the first mode of the all-mode run) rather than the all-four label: "Mode B ... and Mode A ... cannot be compared". The first part of the sentence is right, but the pair names can confuse. The text comes from `scripts\benchmark_service.py`, outside the `website\`-only scope of this pass; noted for a later server-side wording fix.
- **Dry-run resource line**: full-system dry cards say "Mode A: no resource reading" under the sample-data hint. That is true (dry runs save no resource numbers), but "no resource numbers (sample data)" would read better. Small follow-up, not changed.
- **Phone test list**: the per-part test checklist keeps its own 250 px scroll box on a phone inside the page scroll. Usable, not cut off, just a nested scroll.
- **Embedder procedure**: the pass 61 open items remain (the switch does not itself restart the memory service; row-safe rollback during a failed switch is a design gap). The warning text tells the owner to keep the site and memory service running, not save memories during the switch, and restart the memory service after the embedder export. Pass 62's concurrent work in the scripts is separate from this website pass.
- **No real runs**: no GPU benchmark, no training run, no model load, no real auto-merge, no live embedder switch. Real full-system numbers still wait for the owner.

## Checks passed

- `node --check website\app.js`: pass.
- `python -B scripts\finetune_bench_test.py`: **PASS 167/167** (output in `logs\browser-review-bench-test.out`). The shared test file also held in-progress checks from another chat while this ran; only the 167/167 result at this moment is recorded here.
- `python -B scripts\launcher_check.py`: **PASS 25/25** (output in `logs\browser-review-launcher.out`).
- `python -B scripts\phase2_vault_check.py`: PASS (14/14) with this report and the vault updates.
- Temp server stopped; mock snapshot and empty backup folder removed; temp data folder removed; screenshots kept.

## Commits

- Code commit: `db718b8` — website review fixes in `website\index.html`, `website\app.js`, `website\styles.css` (plus the pass 61 text edits in the same files). No push.
- Docs commit: this report, `GamePlan\README.md` row, [[Fine-tuner and Benchmarks]], [[Benchmarks]], [[Trainer Website]], [[Phase 9 - Log]].

## How to see it yourself

1. Double-click `Start-Bubba.cmd` on the PC (it starts the stack and opens the site at `http://127.0.0.1:8089`). The pages do not need the GPU or llama-swap to show layout.
2. Open `http://127.0.0.1:8089/#finetune` (07 Fine-tuner). Check the auto-merge switch and its plain note in Run setup; scroll to card D for the current merged files, snapshots and Rollback; look at the Embedder card for the boxed warning and Switch memory embedder button. The live site shows the real config; if no snapshots exist yet, the cards say "No snapshots yet".
3. Open `http://127.0.0.1:8089/#benchmarks` (08 Benchmarks). Pick **Full system — all parts together** and try All four / A / B / C / D to see the stack line and Start button state. For saved-run and sample-score views, press **Dry run** (per-part) or **Dry run full system (sample data)**; dry runs load no model. A Mode B or C full dry run shows the "Not scored in Mode B/C" box after the run is saved.
4. To check the phone layout, press F12, turn on device toolbar and pick 375 px width; repeat steps 2 and 3.
5. Stop with `Stop-Bubba.cmd` when done.

Links: [[Fine-tuner and Benchmarks]], [[Benchmarks]], [[Trainer Website]], [[Phase 9 - Log]], [[Words List]].
