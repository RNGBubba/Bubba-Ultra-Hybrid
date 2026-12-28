# 72 — Public benchmarks: official published scores, local runners and the Compare to published models graph

Date: 2026-12-25. Owner request: "I want a FULL HUGE benchmark and to be able to see our current vs other LLMs in a graph manner. I want you to put ornith, qwen, and a few other that already have benchmarks online that are near to ours next to ours on the graph." And: "USE THE SAME benchmarks the other LLM use, not a custom made one".

Scope: `scripts\public_bench.py` (reference table, benchmark catalog, dataset loaders, prompts, official scoring rules, public run listing), `scripts\fetch_public_benchmarks.py` (pinned dataset download), `scripts\benchmark_service.py` (public run engine and progress), `scripts\website_service.py` (two new routes), `website\index.html`, `website\app.js`, `website\styles.css`, `scripts\finetune_bench_test.py`, `.gitignore`, this report, `GamePlan\README.md` and vault notes ([[Benchmarks]], [[Trainer Website]], [[Start Here]], [[Index]]). Not edited: `config\`, launcher files, root `README.md` (the tab steps did not change), the per-part tests and the full-system run. No model was loaded, no training run, no GPU test and no torch import were done. No real benchmark run was started. All proof used fake local servers and small local fixtures. Backup taken before the docs and vault edits: `logs\pass72-pre-edit-backup.txt` PASS (slot1 rotated, date 2026-12-25, started 09:35:25, finished 09:35:27). The three code commits were made before that backup.

No hand-written or project-made test set is in this feature. Every benchmark, dataset, prompt format and scorer comes from the public benchmark's own official source. The existing per-part tests and the full-system run are unchanged and now carry the label "system checks" on the page.

## 1. Research: where the numbers come from

- **Sources read on 2026-12-25:** the Hugging Face model cards `Qwen/Qwen3.5-4B`, `Qwen/Qwen3.5-9B`, `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-0.8B`, `Qwen/Qwen3-4B-Thinking-2507` (and the `Qwen3-4B-Instruct-2507` card for non-thinking numbers mentioned in the notes), and `ornith-ai/Ornith-1.5-9B` (a Hugging Face repo exists), checked against the ornith.ai Ornith 1.5 blog page. The Qwen3-4B-2507 thinking scores also appear in the "Qwen3-4B-2507" column of the Qwen3.5-2B card; that column and the Thinking-2507 card agree on every shared cell.
- **Extraction rule:** each cell stores the exact score string printed on the card. No number is estimated, rounded or filled. A cell with no published number is stored as missing and shown as "not published" in the table and as no bar in the chart. Both numbers are shown where two official pages disagree or use a different aggregation.
- **Size of the table:** 18 benchmarks from the cards, 6 published models, 108 cells: 76 hold a published number and 32 are "not published".
- **Mode column:** the Qwen3.5-4B, 9B, 2B and 0.8B cards publish thinking scores, and the 4B and 9B card tables do not print a mode label, so the mode is recorded as "thinking (default; card table does not label the mode)". The Ornith-1.5-9B card does not state the mode; it is recorded as "not stated on the card". Qwen3-4B-2507 scores are the Thinking-2507 rows.
- **Disagreements and different settings, all shown in full in the notes section:**
  - GPQA Diamond, Qwen3.5-2B: the card table row prints 51.6 and is labelled "GPQA (Thinking)", not "GPQA Diamond"; the Hugging Face evaluation-results box on the same card page shows 44.95 (a linked community result). Both are shown.
  - HMMT February and November 2025, Qwen3-4B-2507: the Qwen3.5-2B card column shows 57.5 (February) and 69.6 (November); the Qwen3-4B-Thinking-2507 card reports "HMMT25" 55.5 as one overall figure (a different aggregation). Both are shown.
  - BFCL-V4, Qwen3-4B-2507: 39.9 on the Qwen3.5-2B card (V4); the Thinking-2507 card lists BFCL-v3 71.2 instead (a different version). TAU2-Bench, Qwen3-4B-2507: 43.2 on the Qwen3.5-2B card; the Thinking-2507 card splits TAU2 into retail 53.5, airline 58.0 and telecom 27.2.
  - GPQA Diamond, Qwen3.5-9B: the Ornith-1.5-9B card's comparison column also shows 81.7 (agrees). GPQA Diamond, Ornith-1.5-9B: the model card and the ornith.ai blog agree on 86.4.
  - HLE: only the Ornith-1.5-9B card publishes HLE numbers. It gives no-tools scores (Qwen3.5-9B 14.7, Ornith 20.2) and with-tools scores (24.5 and 30.5); the card used an external frontier model as the judge (named on the card). The no-tools row is in the table; the with-tools numbers are noted.
  - SWE-bench Verified and Terminal-Bench 2.1: only the Ornith-1.5-9B card publishes them (Qwen3.5-9B 53.2 and Ornith 70.6 on SWE-bench Verified with the OpenHands harness; Qwen3.5-9B 21.3 and Ornith 46.2 on Terminal-Bench 2.1 with the Terminus-2 harness; the card also gives Ornith 47 with a second agent harness).
  - Non-thinking Qwen3-4B-Instruct-2507 numbers (MMLU-Pro 69.6, MMLU-Redux 84.2, SuperGPQA 42.8, IFEval 83.4, LiveCodeBench v6 35.1) are noted beside the thinking cells but are not used as the comparison bar, because this feature runs with thinking on.

## 2. Published scores and sources

Every row is one benchmark from the cards. A cell holds the exact published score string. "not published" means the official cards show no score for that model on that benchmark, and the cell stays blank in the site data and shows no bar.

### Published scores (official model cards, fetched 2026-12-25)

| Benchmark | Qwen3.5-4B | Qwen3.5-9B | Qwen3.5-2B | Qwen3.5-0.8B | Ornith-1.5-9B | Qwen3-4B-2507 |
| --- | --- | --- | --- | --- | --- | --- |
| GPQA Diamond | 76.2 | 81.7 | 51.6 | 11.9 | 86.4 | 65.8 |
| MMLU-Pro | 79.1 | 82.5 | 66.5 | 42.3 | not published | 74.0 |
| MMLU-Redux 2.0 | 88.8 | 91.1 | 79.6 | 59.5 | not published | 86.1 |
| SuperGPQA | 52.9 | 58.2 | 37.5 | 21.3 | not published | 47.8 |
| IFEval | 89.8 | 91.5 | 78.6 | 44.0 | not published | 87.4 |
| HMMT February 2025 | 74.0 | 83.2 | 22.9 | not published | not published | 57.5 |
| HMMT November 2025 | 76.8 | 82.9 | 19.6 | not published | not published | 69.6 |
| AA-LCR | 57.0 | 63.0 | 25.6 | 4.7 | not published | 32.0 |
| LongBench v2 | 50.0 | 55.2 | 38.7 | 26.1 | not published | 42.8 |
| IFBench | 59.2 | 64.5 | 41.3 | 21.0 | not published | 50.4 |
| MultiChallenge | 49.0 | 54.5 | 33.7 | 18.9 | not published | 41.7 |
| LiveCodeBench v6 | 55.8 | 65.6 | not published | not published | not published | 55.2 |
| OJBench | 24.1 | 29.2 | not published | not published | not published | 17.9 |
| BFCL-V4 | 50.3 | 66.1 | 43.6 | 25.3 | not published | 39.9 |
| TAU2-Bench | 79.9 | 79.1 | 48.8 | 11.6 | not published | 43.2 |
| HLE (no tools) | not published | 14.7 | not published | not published | 20.2 | not published |
| SWE-bench Verified | not published | 53.2 | not published | not published | 70.6 | not published |
| Terminal-Bench 2.1 | not published | 21.3 | not published | not published | 46.2 | not published |

### Notes per benchmark (mode, source, disagreements)

**GPQA Diamond**
- Qwen3.5-4B (base): 76.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 81.7 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B; The Ornith-1.5-9B card's Qwen3.5-9B column agrees (81.7).
- Qwen3.5-2B: 51.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; The card row is labelled GPQA (Thinking), not GPQA Diamond; the HF evaluation-results box on the same card page shows GPQA Diamond 44.95 (linked community result). Both are shown.
- Qwen3.5-0.8B: 11.9 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: 86.4 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; The model card and the ornith.ai blog agree (86.4).
- Qwen3-4B-2507 (thinking): 65.8 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Qwen3-4B-2507 column, Thinking row; the Qwen3-4B-Thinking-2507 card agrees (65.8).

**MMLU-Pro**
- Qwen3.5-4B (base): 79.1 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 82.5 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 66.5 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 42.3 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 74.0 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row; the Qwen3-4B-Thinking-2507 card agrees (74.0). The Qwen3-4B-Instruct-2507 card (non-thinking) shows 69.6.

**MMLU-Redux 2.0**
- Qwen3.5-4B (base): 88.8 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 91.1 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 79.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 59.5 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 86.1 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 84.2.

**SuperGPQA**
- Qwen3.5-4B (base): 52.9 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 58.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 37.5 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 21.3 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 47.8 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 42.8.

**IFEval**
- Qwen3.5-4B (base): 89.8 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 91.5 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 78.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 44.0 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 87.4 (thinking); source: https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507; Thinking-2507 card; the Qwen3-4B-Instruct-2507 card (non-thinking) shows 83.4.

**HMMT February 2025**
- Qwen3.5-4B (base): 74.0 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 83.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 22.9 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 57.5 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row, HMMT Feb 25. The Qwen3-4B-Thinking-2507 card reports HMMT25 55.5 overall (a different aggregation). Both are shown.

**HMMT November 2025**
- Qwen3.5-4B (base): 76.8 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 82.9 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 19.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 69.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row, HMMT Nov 25. The Qwen3-4B-Thinking-2507 card reports HMMT25 55.5 overall (a different aggregation). Both are shown.

**AA-LCR**
- Qwen3.5-4B (base): 57.0 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 63.0 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 25.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 4.7 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 32.0 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column).

**LongBench v2**
- Qwen3.5-4B (base): 50.0 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 55.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 38.7 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 26.1 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 42.8 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column).

**IFBench**
- Qwen3.5-4B (base): 59.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 64.5 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 41.3 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 21.0 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 50.4 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column).

**MultiChallenge**
- Qwen3.5-4B (base): 49.0 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 54.5 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 33.7 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 18.9 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 41.7 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column).

**LiveCodeBench v6**
- Qwen3.5-4B (base): 55.8 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 65.6 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: not published on the card.
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 55.2 (thinking); source: https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507; Thinking-2507 card, labelled LiveCodeBench v6 (25.02-25.05). The Qwen3-4B-Instruct-2507 card (non-thinking) shows 35.1.

**OJBench**
- Qwen3.5-4B (base): 24.1 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 29.2 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: not published on the card.
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 17.9 (thinking); source: https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507; Thinking-2507 card.

**BFCL-V4**
- Qwen3.5-4B (base): 50.3 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 66.1 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 43.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 25.3 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 39.9 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column). The Qwen3-4B-Thinking-2507 card lists BFCL-v3 71.2 instead (a different version).

**TAU2-Bench**
- Qwen3.5-4B (base): 79.9 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-4B
- Qwen3.5-9B: 79.1 (thinking (default; card table does not label the mode)); source: https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.5-2B: 48.8 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B
- Qwen3.5-0.8B: 11.6 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-0.8B
- Ornith-1.5-9B: not published on the card.
- Qwen3-4B-2507 (thinking): 43.2 (thinking); source: https://huggingface.co/Qwen/Qwen3.5-2B; Thinking row on the Qwen3.5-2B card (Qwen3-4B-2507 column). The Qwen3-4B-Thinking-2507 card splits TAU2 into retail 53.5, airline 58.0 and telecom 27.2.

**HLE (no tools)**
- Qwen3.5-4B (base): not published on the card.
- Qwen3.5-9B: 14.7 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; Qwen3.5-9B column of the Ornith-1.5-9B model card (HLE no tools; with tools 24.5).
- Qwen3.5-2B: not published on the card.
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: 20.2 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; HLE (no tools); the card also reports HLE with tools 30.5. HLE was scored with an external model as judge (named on the card).
- Qwen3-4B-2507 (thinking): not published on the card.

**SWE-bench Verified**
- Qwen3.5-4B (base): not published on the card.
- Qwen3.5-9B: 53.2 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; Qwen3.5-9B column of the Ornith-1.5-9B model card.
- Qwen3.5-2B: not published on the card.
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: 70.6 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; Evaluated with the OpenHands harness (temperature 1.0, top_p 0.95, 256k context).
- Qwen3-4B-2507 (thinking): not published on the card.

**Terminal-Bench 2.1**
- Qwen3.5-4B (base): not published on the card.
- Qwen3.5-9B: 21.3 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; Qwen3.5-9B column of the Ornith-1.5-9B model card, Terminus-2 harness (a second agent harness scored 18.9).
- Qwen3.5-2B: not published on the card.
- Qwen3.5-0.8B: not published on the card.
- Ornith-1.5-9B: 46.2 (not stated on the card); source: https://huggingface.co/ornith-ai/Ornith-1.5-9B; Terminus-2 harness; the card also reports 47 with a second agent harness.
- Qwen3-4B-2507 (thinking): not published on the card.

### Sources

- huggingface.co/Qwen/Qwen3.5-4B (Qwen3.5-4B model card): https://huggingface.co/Qwen/Qwen3.5-4B (fetched 2026-12-25)
- huggingface.co/Qwen/Qwen3.5-9B (Qwen3.5-9B model card): https://huggingface.co/Qwen/Qwen3.5-9B (fetched 2026-12-25)
- huggingface.co/Qwen/Qwen3.5-2B (Qwen3.5-2B model card): https://huggingface.co/Qwen/Qwen3.5-2B (fetched 2026-12-25)
- huggingface.co/Qwen/Qwen3.5-0.8B (Qwen3.5-0.8B model card): https://huggingface.co/Qwen/Qwen3.5-0.8B (fetched 2026-12-25)
- huggingface.co/Qwen/Qwen3.5-2B (Qwen3-4B-2507 column) (Qwen3.5-2B model card, Qwen3-4B-2507 column (Thinking rows)): https://huggingface.co/Qwen/Qwen3.5-2B (fetched 2026-12-25)
- huggingface.co/Qwen/Qwen3-4B-Thinking-2507 (Qwen3-4B-Thinking-2507 model card): https://huggingface.co/Qwen/Qwen3-4B-Thinking-2507 (fetched 2026-12-25)
- huggingface.co/ornith-ai/Ornith-1.5-9B (Ornith-1.5-9B model card): https://huggingface.co/ornith-ai/Ornith-1.5-9B (fetched 2026-12-25)

## 3. Which benchmarks can run on this PC and which cannot

A benchmark runs here only if its official dataset can be downloaded, its official scorer runs offline on Windows without Docker and no paid API is needed, and it needs no user simulator and no LLM judge. The other 11 stay listed with their reason; they are never replaced by a homemade version.

### Can run locally (7)

| Benchmark | Category | Quick items | Full items | Licence | Official dataset | Official scorer |
| --- | --- | --- | --- | --- | --- | --- |
| GPQA Diamond | Science questions | 50 | 198 | CC BY 4.0 | https://github.com/idavidrein/gpqa | 4-way multiple choice. The answer letter must match the gold option. The gold answer sits at a fixed position per question (a hash of the question text), the same mix as the paper's randomized order. |
| MMLU-Pro | Knowledge and reasoning | 100 | 12032 | MIT | https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro | Multiple choice with up to 10 options. The answer letter must match the gold option. |
| MMLU-Redux 2.0 | Knowledge | 100 | 5700 | CC BY 4.0 | https://huggingface.co/datasets/edinburgh-dawg/mmlu-redux-2.0 | 4-way multiple choice. The answer letter must match the gold option. |
| SuperGPQA | Graduate knowledge | 100 | 26529 | ODC-BY | https://huggingface.co/datasets/m-a-p/SuperGPQA | 10-way multiple choice. The answer letter must match the gold option. |
| IFEval | Instruction following | 100 | 541 | Apache-2.0 | https://huggingface.co/datasets/google/IFEval | Official google-research IFEval scorer (vendored at a pinned commit): strict prompt-level accuracy, so every verifiable instruction in the prompt must pass. The prompt is sent verbatim. |
| HMMT February 2025 | Competition math | 10 | 30 | CC BY-NC-SA 4.0 | https://huggingface.co/datasets/MathArena/hmmt_feb_2025 | Final answer in \boxed{} must equal the gold answer (integer or exact text after simple cleanup). |
| HMMT November 2025 | Competition math | 10 | 30 | CC BY-NC-SA 4.0 | https://huggingface.co/datasets/MathArena/hmmt_nov_2025 | Final answer in \boxed{} must equal the gold answer (integer or exact text after simple cleanup). |

### Cannot run locally (11)

| Benchmark | Reason |
| --- | --- |
| AA-LCR | Each task carries about 100k tokens of documents. That does not fit beside a 4B Q4 model on a 12 GB card, so it cannot run at the published setting. |
| LongBench v2 | Questions carry very long documents (average over 100k tokens, up to about 2M words). That does not fit beside the model on a 12 GB card, so it cannot run at the published setting. |
| IFBench | The official IFBench checker package (AllenAI) is not installed here and its extra instruction checkers need more setup; it was not run in this pass. |
| MultiChallenge | Official scoring uses an LLM judge (GPT-4). There is no paid API and no local judge model is used, so it cannot run locally. |
| LiveCodeBench v6 | Needs sandboxed code execution against the official test cases with time and memory limits. The official harness is built for Linux and containers (no Docker here), so it cannot run locally. |
| OJBench | Needs sandboxed execution of competitive-programming solutions against official test cases (a Linux judge, no Docker here), so it cannot run locally. |
| BFCL-V4 | BFCL V4 runs multi-turn tool calling against live tool environments and stateful APIs, and its agentic parts need web search. It cannot run offline here. |
| TAU2-Bench | Needs a user-simulator model (a second LLM that plays the customer) and domain tool servers. One local model cannot play both sides, so it cannot run locally. |
| HLE (no tools) | The official dataset (cais/hle) is gated on Hugging Face (login and access approval) and the card's own run used an LLM judge; it cannot run locally. |
| SWE-bench Verified | Needs Docker, a repository image per task and an agent harness with many GB of images and long runs. There is no Docker here, so it cannot run locally. |
| Terminal-Bench 2.1 | Needs Docker, a 4-hour agent run per task and a harness (Terminus-2 or another agent harness). There is no Docker here, so it cannot run locally. |

## 4. Datasets on disk

All 7 runnable datasets are downloaded into `E:\Bubba\benchmarks\data\<benchmark>\` (official source only, pinned to an exact commit or revision), each with a `manifest.json` holding the source URL, the pinned revision, the licence, the item count, the download date and the sha256 and byte size of each file. Download date for all: 2026-12-25. The fetch script checks free space on E: before it writes. The same script stores the vendored official parts under `E:\Bubba\benchmarks\vendor\` with `VENDOR.json` (source URL, commit, download date, sha256 and bytes per file).

| Benchmark folder | Pinned revision | Licence | Items | Files in manifest |
| --- | --- | --- | --- | --- |
| `gpqa_diamond` | `56686c06f5e19865c153de0fdb11be3890014df7` | CC BY 4.0 | 198 | 2 |
| `mmlu_pro` | `b189ec765aa7ed75c8acfea42df31fdae71f97be` | MIT | 12032 | 2 |
| `mmlu_redux` | `372ea425445d51e1ba1188c56e5e893f8138621f` | CC BY 4.0 | 5700 | 1 |
| `supergpqa` | `4430d4458112c7d4497fdcf94d7cc223313d6acf` | ODC-BY | 26529 | 1 |
| `ifeval` | `966cd89545d6b6acfd7638bc708b98261ca58e84` | Apache-2.0 | 541 | 1 |
| `hmmt_feb_2025` | `6fdc4277120810ff75aa22d2d5489b91f7a262a1` | CC BY-NC-SA 4.0 | 30 | 2 |
| `hmmt_nov_2025` | `118dbfb45c4c9467c672268ed55166642897aa46` | CC BY-NC-SA 4.0 | 30 | 2 |

Vendored official parts: the official IFEval scorer from `google-research` at commit `e6890f85757dd84e27ca6df2dd30651dafad28e0` (4 files) and the `punkt_tab` tokenizer data that the IFEval scorer needs. The IFEval scorer needs `nltk` and `langdetect`; these and the other small helper packages sit in `E:\Bubba\benchmarks\vendor\`, not in a global install. `.gitignore` now ignores `/benchmarks/data/`, `/benchmarks/vendor/` and `/benchmarks/runs/`, so datasets, vendored packages and run folders stay on disk and are not committed.

## 5. Runners and scorers

- **One catalog, per-benchmark rules.** `scripts\public_bench.py` holds `BENCHMARKS` (all 18, with `runnable` true only for the 7), the official dataset loader, the official prompt builder and the official scoring rule for each runnable benchmark:
  - GPQA Diamond, MMLU-Pro, MMLU-Redux 2.0, SuperGPQA: the options are put in the benchmark's own format, the model answers with a letter, and the letter must match the gold option. GPQA places the gold answer at a fixed position per question (a hash of the question text), the same mix as the paper's randomized order.
  - IFEval: the prompt is sent verbatim and scored by the vendored official `instruction_following_eval` scorer (strict prompt-level accuracy: every verifiable instruction in the prompt must pass).
  - HMMT February 2025 and November 2025: the final answer must be in `\boxed{}` and must equal the gold answer after exact cleanup (integer or exact text).
- **Run engine.** `BenchmarkService.start_public_run` in `scripts\benchmark_service.py` drives each run through the real stack's the cloud API vendor endpoint (the llama-swap front door), one chat call per item. Every run calls the front door only; it never loads a model itself. The run record `run.json` (format `bubba-public-benchmark-run-v2`, kind `public_bench`) stores: benchmark id and title, size, sample info (`is_sample`, seed), model, variant, quant and a note that the runner does not inspect the quant file, thinking on, sampling (`temperature: 0`, `seed: 42`, `pass_at: 1`, `max_tokens` 8192, or 4096 for IFEval, `chat_template_kwargs: {"enable_thinking": true}`, `cache_prompt: false`), prompt style ("zero-shot with the answer-format line recommended on the Qwen model card"), context (no override is sent; llama-swap applies the context configured for its model group), scorer name, official flag and `SCORER_VERSION` `pb72-1`, the project git commit, the dataset revision and manifest sha256, and the score.
- **Two sizes.** Full runs all items (198, 12032, 5700, 26529, 541, 30, 30). Quick runs a fixed-seed sample (`QUICK_SEED` 20261225): GPQA Diamond 50, MMLU-Pro 100, MMLU-Redux 100, SuperGPQA 100, IFEval 100, HMMT February 10, HMMT November 10. A Quick run is marked in the record (`score_note`: "Quick sample: not comparable with the leaderboard."), on the page and in the saved runs list.
- **Resume.** A stopped or failed run can be resumed from the page when the benchmark, size and model match the saved record. The runner reads `responses.jsonl`, skips the item ids already answered, appends the rest and updates the same run folder. A complete run cannot be resumed. A fresh run always gets a new folder, so an old run is never overwritten.
- **Run folder.** `E:\Bubba\benchmarks\runs\pb-YYYYMMDD-HHMMSS-xxxxxx\` holds `run.json`, `run.md`, `responses.jsonl` (one line per item: item id, answer, correct flag, time) and `progress.json`. Live public runs and system-check runs mark stale `running` records as stopped on service start, in both run folders.
- **Progress.** Public runs write the same `progress.json` and go through the pass-71 progress view with kind `public_bench`, true item counts (`items_done` of `items_total`, bar `Item X of Y: <test title>`), elapsed time and estimate. The page reloads the public data when a public run reaches a finish state.
- **One at a time, guard rails.** A public run takes the same single-run lock as the system checks. A second start is refused (HTTP 409 `busy`); when llama-swap or the stack is not healthy the start is refused with HTTP 409 `stack_not_ready` and the existing plain reasons. Other answers: 200 ok, 400 invalid input, 502 when the front door fails mid-run (the run is saved as failed and can be resumed).
- **Routes.** `GET /api/benchmarks/public` returns the reference table, the catalog, the saved public runs and the measured scores per benchmark. `POST /api/benchmarks/public/run` starts or resumes a run. Both sit behind the existing Host guard and are listed in `/docs`.

## 6. The Compare to published models area

- **Card E, "Compare to published models"** (`#pb-compare`): a benchmark picker (`#pb-pick`) for all 18 benchmarks, with the 7 runnable ones marked. The chart (`#pb-chart`) is a grouped bar chart drawn with plain inline HTML and CSS bars; there is no chart library and no external URL. Each benchmark shows up to seven bars: Bubba 4B measured, Qwen3.5-4B (its base), Qwen3.5-9B, Qwen3.5-2B, Qwen3.5-0.8B, Ornith-1.5-9B and Qwen3-4B-2507. Before Bubba has a score for the benchmark the Bubba bar is the text "not run yet" and the published bars still show. A measured Quick score carries a "Quick sample, not leaderboard comparable" mark; a Full score is marked full.
- **Table view** (`#pb-table`): the plain score table beside the chart, one row per model, published numbers exactly as published, "not published" for missing cells, "not run yet" for Bubba before a run, with mode and source per row.
- **Notes** (`#pb-notes`): plain-words notes under the table for the chosen benchmark, including: the published numbers come from the official model cards in thinking mode at full precision; our number is a Q4_K_M file on a 12 GB card with its own context limit; the bars are a guide, not an official leaderboard result; the source URL for that benchmark; and the disagreement or harness notes where they exist.
- **Card F, "Run a public benchmark"** (`#pb-run`): benchmark picker (runnable benchmarks only), size picker (Quick with its item count or Full with its item count), model picker, start button, live progress block and the saved public runs list (`#pb-runs`). The list is separate from the system-check saved runs in card C. Each entry shows the benchmark, size, model, score (or partial score), date, state, whether it is a sample, and a "Resume this run" button for a stopped or failed run.
- **System checks stay separate.** Cards A to D are retitled "System checks: ..." and their radio labels say "(system checks)"; the footnote says cards A to D are system checks and cards E and F are public benchmarks.
- **Look:** inline CSS append only, no external URLs, no em dash in the new UI text. At 375 px the chart stacks its bars inside the card and the table rows turn into stacked cards; no sideways scroll.

## 7. Tests added at the end of `scripts\finetune_bench_test.py` (Pass 72)

`FakeSwapHandler` gained `reply_hook` and `requests` so a test can answer chats by prompt content and read every request sent. 12 checks, prefix `pb72_`:

1. `pb72_reference_table_shape_and_exact_values`: 18 benchmarks, 6 published models plus Bubba, 76 numbers and 32 blanks, exact strings for sampled cells, sources present.
2. `pb72_reference_no_invented_numbers`: every stored number appears in its source text fixture; blanks stay missing and are never filled.
3. `pb72_official_scorer_known_answers`: the official IFEval scorer on known-answer answers, GPQA/MMLU-Pro letter scoring, HMMT `\boxed{}` scoring.
4. `pb72_quick_vs_full_counts_and_determinism`: Quick counts 50/100/100/100/100/10/10, Full counts equal the manifest counts, the same seed picks the same items, a sample is marked as a sample.
5. `pb72_offline_datasets_pinned_on_disk`: real manifests under `E:\Bubba\benchmarks\data\` with revisions, licences, item counts and file hashes; row counts match.
6. `pb72_state_empty_before_runs`: the public state starts with "not run yet" for Bubba, no saved runs, and the live run folder untouched.
7. `pb72_runner_failure_resume_folder_shape`: a failing front door saves a failed run with the full folder shape; resume skips answered items and finishes in the same folder.
8. `pb72_quick_math_ifeval_runs_and_measured`: fake-swap Quick HMMT, IFEval and GPQA runs end measured with the right scores, the Quick note, and the graph state now shows the Bubba score.
9. `pb72_refusals_busy_stack_and_invalid`: busy run refusal, not-ready stack refusal, invalid benchmark or size refusal, no run folder left behind.
10. `pb72_progress_public_kind_items_and_stale_and_newest`: public progress view with true item counts and the "Item X of Y" line, newest across both run folders, stale running public run marked stopped.
11. `pb72_page_graph_table_notes_and_plain_text`: all new element ids, no chart library, no external URL, no em dash, "not run yet" text, table and notes, system-check labels, resume button text.
12. `pb72_website_public_routes`: real temp-port site: GET `/api/benchmarks/public` returns 18 benchmarks and gpqa `data_present` 198 items, POST start refusal shapes, `/docs` lists both routes.

## 8. Browser look (headless Chromium, temp port, fake data)

Method: a temp harness started the real `WebsiteService` on a temp port with a copy of the site config, temp folders under the project temp folder, the fake llama-swap server from the test file, fake tool servers and a prepared fake public run set. Headless Chromium from the local Playwright cache was driven over the DevTools protocol by Node. The page was used through its own controls (benchmark picker, chips, tab). All screenshots are 1280 px and 375 px wide, viewed, no JS errors, no sideways scroll. The data is fake fixture data; the layout is real. Screenshots are in `logs\browser-review-screens\fullbench\`:

| File | What it shows |
| --- | --- |
| `ref-graph-1280.png`, `ref-graph-375.png` | GPQA Diamond with no Bubba run: "not run yet" for Bubba and the six published bars, notes with the source |
| `measured-graph-1280.png`, `measured-graph-375.png` | GPQA Diamond after a measured fake run: Bubba 76.8% bar beside the published bars, Quick or Full note logic present |
| `table-1280.png`, `table-375.png` | Score table with every model row, published values, "not run yet" and benchmark notes; stacked cards at 375 px |
| `results-1280.png`, `results-375.png` | Saved public runs list: stopped HMMT run with "Resume this run", IFEval Quick 78.0%, GPQA Diamond Full 76.8% |

## 9. Checks and results

- Backup: `logs\pass72-pre-edit-backup.txt` PASS (slot1 rotated, date 2026-12-25, finished 09:35:27).
- Dataset fetch: `logs\pass72-fetch.txt` (7 manifests written, `DONE 2026-12-25`).
- `python -B -m py_compile scripts\public_bench.py scripts\fetch_public_benchmarks.py scripts\benchmark_service.py scripts\website_service.py scripts\finetune_bench_test.py` and `node --check website\app.js`: pass.
- `python -B scripts\finetune_bench_test.py` with the stack down: **PASS 258/258** (`logs\pass72-test-run.txt`); 12 new `pb72_*` checks all true (246 before this pass).
- `python -B scripts\phase9_service_guard_test.py`: **PASS 118/118** (`logs\pass72-guard.txt`).
- `python -B scripts\launcher_check.py`: **24/25** (`logs\pass72-launcher.txt`). The one false check is `live_website_data_untouched`: it expects the live `website\data` folder to be empty, and the owner's real partial run `bm-20261224-214300-7e23ef` (saved before this pass) is in it. No test of this pass wrote there; the folder was left untouched.
- `python -B scripts\phase2_vault_check.py`: **PASS** before the doc edits and again after them (`logs\pass72-vault.txt`).
- No real benchmark run, model load, GPU test, training run or torch import was done.

## 10. Commits

Code commits as MrBubba (no push), each made after its checks passed:

1. `ba46561` — public benchmark reference table, catalog, dataset loaders, official scoring rules, fetch script and `.gitignore` entries.
2. `3cfa91f` — public run engine in `BenchmarkService` and the two website routes.
3. `adc081c` — "Compare to published models" card, run card, CSS chart and table, public page JS, and the 12 Pass 72 checks.

4. `b2d26a8` — docs: this report, the `GamePlan\README.md` row and the four vault notes.

Only files from this pass were staged.

## 11. What waits for the owner

- Restart the stack with Stop-Bubba.cmd then Start-Bubba.cmd so the site loads the new code, then open the 08 Benchmarks tab.
- A real benchmark run was not started in this pass. Real runs need llama-swap up, the stack healthy and the GPU free; the site refuses otherwise.
- Suggested first real runs, in this order:
  1. GPQA Diamond, Quick (50 items): fastest way to see the full flow: item progress, a saved run folder, and a Bubba bar beside the published models on the graph.
  2. GPQA Diamond, Full (198 items): the first full, leaderboard-comparable measured bar against base Qwen3.5-4B (76.2) and the other cards.
  3. IFEval, Full (541 items): official scorer, fast non-thinking checks, compares with Qwen3.5-4B 89.8.
  4. HMMT February 2025, Quick 10 then Full 30 (and November 2025 the same way): short runs, simple `\boxed{}` scoring.
  5. MMLU-Pro, Quick 100 first, then Full (12,032 items) is the long run. MMLU-Redux (5,700 items) and SuperGPQA (26,529 items) are also long in Full; start with their Quick 100.
- The 11 benchmarks that cannot run locally stay in the graph and table as published reference only.

Links: [[Trainer Website]], [[Benchmarks]], [[Start Here]], [[Index]].
