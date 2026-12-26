# 94 — Benchmarks page cleanup: compact 08 Benchmarks tab and shorter root README

Date: 2026-12-26. Pass 94. No GPU, no model load, no training and no real benchmark run. No browser page was viewed and the live site config was not restarted; the visual layout was checked in the source files and by syntax check only.

## 1. Backup first

- Standing rule: one main backup never deleted, 5 rotating slots, hard cap 400 GB.
- Command: `python -B scripts/backup.py --label pass94-pre-edit --log logs/pass94-pre-edit-backup.txt`.
- First attempt failed rotating slot1 because the old slot1 held the 50 GB `.git` history backup with Windows read-only object files. Fixed with `cmd //c "attrib -R E:\\Bubba\\backups\\slot1\\* /S /D"` and rerun.
- Result: PASS. Slot1 `2026-12-26`: 276 files, 14,488,334 bytes. Backups total after: 238,358,434 bytes (cap 429,496,729,600 bytes, 429,258,371,166 bytes left). Vault, scripts, config and website trees match the live copies by SHA-256. Log: `logs\\pass94-pre-edit-backup.txt`.

## 2. Layout: three blocks on the 08 Benchmarks tab

| Block heading | Cards and contents | Change |
| --- | --- | --- |
| System checks | A run a benchmark, B all benchmark tests, C saved runs, D base against fine-tuned | Four small cards in one row on desktop (`.bm-sys-grid`, 4 columns; 2 columns at 1100 px and below; 1 column at 560 px and below). Card A fields stack in one column; card D compare pickers stack. |
| Public benchmarks | E Compare to published models, F Run a public benchmark | Side by side (`.bm-pub-grid`, wider E beside F; 1 column at 860 px and below). |
| Diagnostic benchmarks | H Diagnostic benchmarks S1 to S8 | `.dg-layout` puts the suite list, result and saved runs in `.dg-main`, and the optional judge controls with the gap callout in an `aside.dg-side` panel beside the grid, not below it. The grid has 4 columns on desktop, 2 at 1100 px and below, 1 at 560 px and below. |

- The section lede is cut to one short list of the three blocks.
- Card H intro and setup are tighter: the form keeps Suite, Size, Runs through, Mode, Model id, Seed and the Run button; the optional Label is folded; the judge controls moved out of the form into the side panel.
- Each block has one short monospace heading line: "System checks", "Public benchmarks", "Diagnostic benchmarks".
- The hand-made ledger look stays: paper and sheet colours, ink borders, 4 px top border, offset shadow, serif titles, mono labels. New rules are appended under a Pass 94 comment in `website\\styles.css`; existing selectors stay.

## 3. Folded detail panels (closed by default, counts on the summary)

There are 13 static `<details class="bm-fold">` panels in `website\\index.html` and 2 dynamic result panels built in `website\\app.js` (15 total). Every summary states what the panel holds:

| Block | Panel summary | Count shown |
| --- | --- | --- |
| A | Label and linked fine-tune run | optional, 2 fields |
| A | Tests | picked of total (`#bm-test-pick-count`, for example "12 of 12 picked") |
| B | Test cards and sources | number of tests (`#bm-catalog-count`) |
| C | Saved system-check runs | number of runs (`#bm-runs-count` in the card head) |
| D | Per-part difference table | number of tests (`#bm-compare-count`) |
| D | Full-system difference table | number of tests (`#bm-full-compare-count`) |
| E | How to read this chart | prose only, no items |
| E | Score table and notes | number of rows (`#pb-table-count`) |
| F | How a public run works and what the progress bar shows | prose only, no items |
| F | Saved public benchmark runs | number on disk (`#pb-runs-count`) |
| H | Label | optional, 1 field |
| H | How the eight suites work | S1 to S8 and judge rules |
| H | Saved diagnostic runs | number on disk (`#dg-runs-count`) |
| H result | Per-job score bars | number of jobs |
| H result | Failure map with item ids | number of components and items |

- The visible result still shows the score, state, mode, pass rule, not-applicable line, honesty rates, plain failure line and run metadata. Only the per-job table and the per-item evidence list fold; both open on press.
- Saved runs, test catalog, test picker, compare tables, chart table/notes and how-to prose open on press; nothing is hidden behind an unopenable panel.
- All panels are native `<details>` elements, closed by default (no `open` attribute).

## 4. Wiring kept

- **Element ids:** before: 267 ids, all present after; 6 new ids added (`bm-test-pick-count`, `bm-catalog-count`, `bm-compare-count`, `bm-full-compare-count`, `pb-table-count`, `dg-judge-out`); 273 ids total, all unique, 0 duplicates, 0 missing.
- **Public sweep and progress:** `startPublicRun('')` still runs all public benchmarks across Modes A to D in sequence; the progress bar, mode steps, stall line, finish time and saved line stay in card F. The graph code is unchanged: one fixed colour and one label per bar, All benchmarks as the default, switchable to a single benchmark; `id="pb-compare"` sits after `id="bm-full-compare"`.
- **Suites in cells:** `renderDiagSuites` now builds `.dg-cell` articles. Each cell shows the suite title, Quick and Full counts (including S7's `full_long_extra` long-item note and the `not built yet` state), the last score from the newest saved run (`dgLastLine`), a Run button (`.dg-cell-run`) and a closed Details panel with the specialty and summary, job chips, latest mode chips, Use Quick and Use Full buttons. `startDiagSuiteRun` sets `#dg-suite`, calls `dgUpdateNote()` and then `startDiagRun('')`. Run buttons disable while a run is active and re-enable in the `finally` block.
- **Judge panel:** the judge checkbox, method, model, base URL, key and note fields moved to `.dg-judge-panel` beside the grid. `#dg-judge-out` shows the rendered judge output for the shown run: `W/O Judge`, `With Judge` with `(judged items only; N skipped)`, agreement, running way, skipped line, failed-pass line, the 10-point gap callout with up to 3 judge-passed/code-failed items from the service and the plain line that the code score is the score. `dgJudgeRender` renders the output; `dgJudgeBody` still builds the request body; `startDiagJudge`, `/api/benchmarks/diagnostic/judge` and the busy guard are unchanged. Old runs with no judge show W/O Judge only.
- **Counts:** `syncBmSelectAll` updates `#bm-test-pick-count`; `renderBmTests` updates `#bm-catalog-count`; `bmLoadCompare` and `renderBmCompare` update `#bm-compare-count` / `#bm-full-compare-count`; `pbUpdateTableCount` updates `#pb-table-count` from the rendered table rows.
- **Test-required text:** the card E/F/H strings checked by the page tests stay, including "All benchmarks", "each benchmark has one fixed colour", "hatched bars are Bubba 4B measured and solid bars are published", "Pick All four modes (A, B, C, D) to run the same benchmark", "GPU is clear", "estimating until 2 items finish", all S1 to S8 strings, "W/O Judge", "With Judge", "off by default" and "The code score is the score. The judge is a second opinion.".

## 5. Root README

- `README.md` is 70 lines (was 70) and keeps the same six `##` headings in order.
- Clutter cut: the long architecture paragraph is split into five short bullets; the ASCII bar chart is replaced by a 3-row published quality table (Qwen3.5-4B / Gemma 3 4B: MMLU-Pro 79.1 / 43.6, GPQA Diamond 76.2 / 30.8, LiveCodeBench 55.8 / 12.6); the long diagnostic suite paragraph is replaced by a short 08 Benchmarks tab paragraph with vault and report links.
- The measured speed table stays with the same 5 rows and values; the base-model sources and "not measured on this PC" wording stay.
- Licence, revenue cap and Vault lines are byte-for-byte unchanged.

## 6. Files changed

| File | Change |
| --- | --- |
| `website\\index.html` | Benchmarks section reshaped into three blocks; 13 closed details panels; judge controls moved to the side panel; card H grid and judge output target; no em dash and no external URL in the section; balanced tags (113 div opens and 113 closes). |
| `website\\app.js` | `renderDiagSuites` grid rewrite; `dgLastLine` and `startDiagSuiteRun` added; `dgJudgeRender` added and judge output routed to `#dg-judge-out`; per-job and failure-map details; run-button disable/enable; count updates; syntax check exit 0. |
| `website\\styles.css` | Pass 94 layout rules appended: block headings, 4/2/1 column grids, side layout, sticky judge panel, compact cards, fold styling and breakpoints at 1100, 860 and 560 px; existing selectors kept. |
| `README.md` | Cut to 70 lines with six sections, published quality table, short Benchmarks tab paragraph, unchanged licence wording. |
| `GamePlan\\README.md` | Pass 94 loop row added; 80 lines (one blank line removed to stay within 80). |
| `vault\\70 Tests and benchmarks\\Benchmarks.md` | Pass 94 section added. |
| `vault\\60 Website\\Fine-tuner and Benchmarks.md` | Benchmarks page cleanup (pass 94) section added. |
| `GamePlan\\94-benchmarks-page-cleanup.md` | This report. |

## 7. Checks

| Check | Command | Result | Log |
| --- | --- | --- | --- |
| Fine-tuner and benchmark tests | `python -B scripts/finetune_bench_test.py` | `RESULT: PASS (397/397)`, exit 0 | `logs\\pass94-finetune-bench-test-final.txt` (final tree), also `logs\\pass94-finetune-bench-test.txt` |
| Vault check | `python -B scripts/phase2_vault_check.py` | `RESULT: PASS`; unresolved wikilinks 0, missing log refs 0, forbidden personal name hits 0, drive-letter hits 0, control character hits 0; vault notes 47, public files 354, log refs checked 1782 | `logs\\pass94-vault-check.txt` |
| Launcher check | `python -B scripts/launcher_check.py` | `RESULT: FAIL (26/27)`; only `live_website_data_untouched` is False (long-standing known false); other 26 True | `logs\\pass94-launcher-check.txt` |
| Website script syntax | `node --check website/app.js` | exit 0 | `logs\\pass94-node-check.txt` |
| HTML static check | Python HTML parser and id count | 0 tag errors, 273 unique ids, 0 missing ids, 0 duplicate ids, no em dash or external URL in the Benchmarks section | run in this session (`logs\\pass94-html-check.txt`) |

## 8. Vault, GamePlan log and commits

- Vault notes updated: [[Benchmarks]] (Pass 94 section with layout, folds, kept behaviour and README) and [[Fine-tuner and Benchmarks]] (pass 94 page cleanup section).
- GamePlan README loop log got one row for pass 94 and stays 80 lines.
- Code commit: the website files (`website\\index.html`, `website\\app.js`, `website\\styles.css`) are committed first; the report, root README, GamePlan README and vault notes are committed next. Nothing is pushed.

## 9. Limits and what still needs the owner

- No browser was opened. The visible height reduction, the 4-column row at the real window width, the side judge panel at 1280 px and 375 px and the folded panels were not seen on screen; the owner should open the 08 Benchmarks tab, check the three blocks and the judge panel, open each closed panel once, and run one suite and one public benchmark to see the progress bar and results fill in.
- No GPU, model load, training or real benchmark run was done, so no new scores exist and no live site config was restarted.
- The launcher check keeps its long-standing `live_website_data_untouched` False line; the 26 other launcher checks pass.
