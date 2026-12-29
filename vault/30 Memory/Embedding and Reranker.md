# Embedding and Reranker

Status: **written in Phase 5 (2026-12-18); service timings rerun in Phase 9 Part 2A (2026-12-20)**. Both models were loaded alone and together on GPU and on CPU; the pair gate passed for Mode A. Full evidence: `logs\phase5-pair-bench.txt` / `.json`, `logs\phase5-server-pair-*.log`; Phase 9 Part 2A timings below and in [[Phase 9 - Log]] section 11.
Part: Memory. Folder: `30 Memory\`.

## What the two models are

- **Bubba Embed 0.6B** = `Qwen3-Embedding-0.6B-Q8_0.gguf` (`<project folder>\models\`, 639,150,592 bytes). An **embedding model** turns text into a list of numbers (here 1024 numbers) so similar text can be found by cosine similarity.
- **Bubba Rerank 0.6B** = `qwen3-reranker-0.6b-q8_0.gguf` (`<project folder>\models\`, 639,153,184 bytes). A **reranker** reads the query with each found text and gives a relevance score, so the best text goes first.
- Both run as llama.cpp build 13435 `llama-server.exe` child processes started by `scripts/memory_service.py`:
  - embed: `--embedding` on `127.0.0.1:8085`, endpoint `POST /v1/embeddings`, alias `bubba-embed`.
  - rerank: `--rerank` on `127.0.0.1:8086`, endpoint `POST /v1/rerank`, alias `bubba-rerank`.
  - common flags from `config\memory.json`: `--ctx-size 4096`, `-lv 4`, `-ctk q8_0`, `-ctv q8_0`, `-fa on`; GPU flags `--n-gpu-layers 99`; CPU flags `--device none --n-gpu-layers 0`.
- **Licence:** Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B are listed as Apache-2.0 on their model cards (read 2026-12-17; see `GamePlan/01-gameplan.md` §3); renamed to Bubba Embed 0.6B and Bubba Rerank 0.6B, weights unchanged; the upstream licence text is not on disk — see `MODEL-LICENCES.md` and `NOTICE`.
- The models are NOT in the llama-swap config groups. The memory service starts them on demand and stops them (see [[Memory Overview]] for the policy).

## Pair gate (run first, before any service code) — PASS for Mode A

Run: 2026-12-17 21:27:36–21:28:42 machine clock (vault date 2026-12-18), script `scripts\phase5_pair_bench.py`. Context 4096, `q8_0` KV, `-fa on`, one model load at a time per point, 3 runs each, all kept. Embed input: 128 tokens, output 1024 numbers. Rerank input: 6 documents, 568 total tokens per request. Whole-GPU VRAM = `nvidia-smi memory.used` (includes desktop apps); RAM = Windows used RAM (limit 19.2 GB).

| Point (3 runs, all kept) | Load to health (s) | Whole GPU after load (MiB) | RAM after load (GB) | Whole-GPU max (MiB) | RAM max (GB) | Run 1 / 2 / 3 tok/s | Mean tok/s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GPU embed alone | 1.361 | 1522 (before 525) | 9.52 (before 8.46) | 1627 | 9.55 | 2169.49 / 3047.62 / 7529.41 | 4248.84 |
| GPU rerank alone | 1.320 | 1521 (before 626) | 9.52 (before 8.45) | 1646 | 9.56 | 8352.94 / 10518.52 / 7573.33 | 8814.93 |
| GPU pair (embed then rerank) | 1.411 + 1.389 | 2623 (before 673) | 10.55 (before 8.49) | 2626 | 10.56 | embed 2370.37 / 2844.44 / 3121.95; rerank 6454.55 / 7780.82 / 7573.33 | embed 2778.92; rerank 7269.57 |
| CPU embed alone | 1.051 | 643 (before 549) | 9.54 (before 8.48) | 643 | 9.56 | 234.0 / 231.05 / 147.3 | 204.12 |
| CPU rerank alone | 1.055 | 643 (before 549) | 9.55 (before 8.48) | 641 | 9.60 | 189.78 / 193.79 / 228.2 | 203.92 |
| CPU pair (embed then rerank) | 1.031 + 1.071 | 738 (before 552) | 10.53 (before 8.50) | 738 | 10.57 | embed 234.0 / 233.15 / 154.78; rerank 223.18 / 229.77 / 223.01 | embed 207.31; rerank 225.32 |

- **GPU pair delta:** +1950 MiB whole GPU (2623 vs 673 before) and +2.06 GB RAM (10.55 vs 8.49). Embed and rerank alone each add about 950 MiB GPU and about 1.05 GB RAM.
- **CPU pair delta:** +2.03 GB RAM after pair load (10.53 vs 8.50; peak 10.57 = +2.07) and 186 MiB GPU total from the CUDA runtime (738 vs 552; about 93 MiB per child). No model layers on the GPU.
- **Rerank correctness:** the right document (index 2) came first in all 3 runs at every GPU/CPU point.
- **Stop:** after every point the child servers stopped and the GPU returned to 549–674 MiB; 0 `llama-server` processes after the bench (final GPU 638 MiB, RAM 8.53 GB).
- **Caveat (same as earlier phases):** the model files sat in the Windows file cache (loaded in Phase 1), so load times are not cold-boot disk times.
- **Variance:** GPU embed runs rose from 0.059 s to 0.017 s across the 3 runs (warm-up); CPU embed run 3 slowed to 0.869 s (207→155 tok/s). All runs are kept above.
- **Why Mode B/C cannot keep the pair on the GPU:** Mode B final whole GPU is 10733 MiB (1555 free) and Mode C is 11339 MiB (949 free) — less than the ~1950 MiB the pair needs. Mode A (5810 MiB in Phase 4; 5688 MiB baseline in the Phase 5 Mode A test) has room: measured together 7690 MiB whole GPU, 4598 MiB free.

## Speeds in the running service (GPU)

Measured in the Phase 5 tests (9-document candidate list; `logs\phase5-recall.txt`, `logs\phase5-mode-a.txt`):

| Step | In-service time (GPU) | Notes |
| --- | --- | --- |
| Embed one short query | 9–71 ms (usually 22–31 ms) | `/v1/embeddings` call time recorded by the service |
| Rerank 9 facts | 60–77 ms (one 247 ms outlier) | `/v1/rerank` call time |
| DB read + cosine over chunks + graph expansion | 4.3–5.1 ms | SQLite on the local drive |
| Whole search request, warm | **0.38–0.45 s wall** (0.26–0.32 s inside the service) | Mode A + GPU pair |
| First search after start | 3.32 s wall | includes loading the reranker (1.3 s) and the embedder on first save |
| First save | 2.49 s | includes loading the embedder (1.3 s) |
| Later saves | 1.03–1.08 s | mostly policy check overhead |

The extra ~0.1–0.9 s per request outside the three timings is the live policy check (GPU/RAM read plus a `/running` probe to llama-swap; the probe timed out after 0.8 s when llama-swap was off during the recall test; the timeout was shortened to 0.3 s after that).

## Speeds in the running service (CPU/RAM)

| Mode | Device policy | Embed query | Rerank 9 facts | Whole search wall | Peak RAM |
| --- | --- | --- | --- | --- | --- |
| Mode B (Ornith), CPU resident/sequential | CPU | 0.14 s | 4.0–4.3 s | 7.5 s | 18.00 GB |
| Mode D (256k), CPU resident | CPU | 45–67 ms | 3.6–4.4 s | 4.0–7.1 s | 13.32 GB in searches; 13.40 GB after all |
| Mode C (Ornith long), CPU then unloaded | CPU | 50–64 ms | 4.0–4.3 s | 7.5–8.5 s | 14.30 GB |

**Slowdown recorded:** CPU rerank took 2.5 s in the gate (6 docs) vs 79 ms on GPU (about 32×), and 3.6–4.4 s in the service (9 facts) vs 60–77 ms on GPU (about 47–73×). A CPU memory search takes 4–8.5 s; on GPU it takes 0.4 s. This is the main cost of keeping the pair off the GPU in Modes B, C and D.

Sequential CPU branch (one child at a time; forced with a temporary low RAM limit, `logs\phase5-seq-cpu.txt`): the save loaded embed alone (57 ms embed, unloaded after); each of 3 searches loaded embed (48–84 ms), stopped it, loaded rerank (416–433 ms for 1 candidate fact), stopped it; 3/3 top-1; wall 4.17–4.56 s (about 1 s load per child plus the swap probe).

## Phase 9 Part 2A service timings (2026-12-20, final build)

Measured in the six Part 2A sections on a quiet desktop, one model job at a time, temp DB copy each time. Child startup = `load_s` from the memory service `/stats` load history. Whole search wall includes the policy check and the HTTP round trip.

| Case (facts / candidates) | Device | Child startup | Embed | Rerank | Whole search wall |
| --- | --- | --- | --- | --- | --- |
| Recall warm, 8 facts / 8 candidates (18 runs) | GPU | first search 4.295 s embed + 4.610 s rerank (slow cold start; likely cold file cache, cause not isolated); warm runs no reload | 8–52 ms | 65–163 ms | 0.381–0.680 s (mean 0.458; first 9.881 s) |
| Large set, 120 facts / 12–22 candidates (18 runs) | GPU | 1.292 s embed (first save), 1.294 s rerank (first search) | 7–95 ms | 90–299 ms | 0.800–1.396 s (mean 0.962; first 3.257 s); DB+graph 91.13–97.63 ms |
| Mode C tool chat, 9 facts (save + search) | CPU ephemeral | 1.075 s save embed; 1.085 s embed + 1.083 s rerank on search | 67.65 ms save; 62 ms search | 3945 ms | save tool 1.832 s; search tool 8.498 s; session 4.53 s / 11.86 s |
| Mode D tool chat, 9 facts (save + search) | CPU resident (`keep_both`) | 1.033 s embed; 1.098 s rerank | 79.84 ms save; 41 ms search | 4639 ms | save tool 1.653 s; search tool 6.338 s; session 3.23 s / 8.19 s |
| 261k prompt in Mode D, 8 facts (pair on CPU) | CPU resident | 1.123 s embed + 1.051 s rerank; after the 120 s idle unload, reload 1.035 s / 1.048 s | 77 ms pre; 49 ms post | 3956 ms pre; 4223 ms post | 7.002 s pre; 7.038 s post (both top-1) |
| Sequential CPU, 9 facts / 9 candidates (18 runs) | CPU one at a time | each search embed 0.963–1.073 s; rerank 0.948–1.049 s | 43–125 ms | 3767–4907 ms | 7.207–8.754 s (mean 7.833) |

- **GPU vs CPU rerank:** 65–163 ms on GPU at 8 candidates vs 3.8–4.9 s on CPU at 9 candidates (roughly 25–75×: 3767–4907 ms vs 65–163 ms), same order as Phase 5.
- **Brute-force DB+graph cost grows with facts:** 5.50–6.58 ms at 8 facts, 91.13–97.63 ms at 120 facts (about 16× for 15× the facts). Still small beside CPU rerank.
- **Slow loads today (likely cold file cache, cause not isolated):** the model loads through llama-swap were slow on 2026-12-20 (4B ready 24.085 s, slot 4.282 s, `bubba-9b-long` 30.603 s); service child loads were 1.0–1.3 s except the recall first search (4.3 / 4.6 s). Part 1 loads with a warm cache were 4.3–5.7 s, so do not compare today's load times with Part 1 load times.

## Optional upgrade pair

The plan names an optional upgrade: Bubba Embed 4B + Bubba Rerank 0.6B (about 3.1 GB estimate). Not downloaded, not tested (no need: the 0.6B pair passed the gate and recall).

## Links

- [[Memory Overview]]
- [[Six Linked Tiers]]
- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Benchmarks]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]
