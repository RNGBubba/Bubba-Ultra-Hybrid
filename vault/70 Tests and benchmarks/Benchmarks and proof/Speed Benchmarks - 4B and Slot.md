# Speed Benchmarks - 4B and Slot

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3 and P4.
Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

A **speed benchmark** is a fixed test that measures how fast a model answers. It measures **tokens per second** (tok/s): how many small word pieces the model writes each second. **Output speed** is the speed of writing the answer. **Prompt reading** (prefill) is the time to read the question and context. **Wall time** is the total time of the whole request. **VRAM** is GPU memory. The **KV cache** is the stored attention state for the context. **MTP** (multi-token prediction) uses a small extra head to guess tokens ahead. **Draft acceptance** is the share of guessed tokens the main model accepts. The hub for all measured rows is [[Benchmarks]]. Plain meanings are in [[Words - Models and Engine]].

## How the rows were measured

All rows below use llama.cpp build 13435 (commit 0c93da0d7) on the RTX 3060 12 GB, with `q8_0` KV cache, flash attention on, temperature 0, seed 42, 128 forced output tokens, prompt cache off and thinking off. Each point ran 3 times and all runs are kept. The test prompt is a long reading document sized near the context limit, plus a question. Phase 2 and Phase 3 report the 3-run mean. Phase 9 on the final build reports the median and the mean. See [[Llama.cpp Pre-flight]] for the engine checks and [[Engine]] for the build facts.

## Bubba 4B long-read rows

| Point | n_ctx | Mean tok/s (Phase 2) | Median tok/s (Phase 9) | Prompt tok/s (Phase 9) | Wall median s (Phase 9) | GPU max MiB (Phase 9) | RAM max GB (Phase 9) | Floor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| plain 4k | 4096 | 74.73 | 77.680 | 3144.5 | 2.62 | 3771 | 8.60 | PASS |
| MTP 4k | 4096 | not run | 100.688 | 2863.1 | 2.36 | 4229 | 9.17 | PASS |
| plain 32k | 32768 | 57.90 | 59.937 | 2730.3 | 13.76 | 4377 | 8.65 | PASS |
| MTP 32k | 32768 | not run | 75.816 | 2444.8 | 14.68 | 4903 | 9.19 | PASS |
| plain 128k | 131072 | 32.18 | 31.449 | 1548.1 | 88.19 | 6535 | 9.67 | below 50, floor open |
| plain 256k | 262144 | 19.95 | 19.603 | 1006.7 | 266.17 | 9352 | 9.86 | below 50, floor open |
| MTP 256k | 262144 | 24.22 | 24.287 | 893.4 | 297.83 | 10251 | 9.37 | below 50, floor open |

The 50 tok/s floor in the plan applies at 4k and 32k only. Every measured Phase 9 4B point returned HTTP 200 three times. At 256k, MTP raises output speed by 23.9%, but it makes prompt reading 11.3% slower and the whole request 11.9% longer. That trade-off stays open in [[Open Decision - 32k MTP Trade-off and Plan Fixes]]. Phase 9 also measured 9 short-chat, code-task and tool-call rows for 4B at 32k to 256k. All passed, returned HTTP 200 three times, and had median output of 75.5 to 78.3 tok/s.

## Slot (drafter) rows, Phase 3

The **slot model** is the small model beside the 4B. It routes requests and can draft tokens. Phase 3 tested two drafting modes: **draft-simple** (the slot model itself drafts) and **draft-mtp** (the separate MTP head drafts). Both slot files ran at 4k and 32k.

| Drafter | Context | Mode | Mean tok/s | Wall mean s | GPU max MiB | Draft acceptance | Change vs off |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Bubba 0.8B | 4k | off | 75.19 | 2.73 | 3822 | - | - |
| Bubba 0.8B | 4k | draft-simple | 39.96 | 4.49 | 4436 | 43.31% | -46.9% |
| Bubba 0.8B | 4k | draft-mtp | 96.03 | 2.47 | 4292 | 39.66% | +27.7% |
| Bubba 0.8B | 32k | off | 58.32 | 14.18 | 4440 | - | - |
| Bubba 0.8B | 32k | draft-simple | 28.71 | 20.01 | 5228 | 35.61% | -50.8% |
| Bubba 0.8B | 32k | draft-mtp | 73.18 | 15.13 | 4966 | 48.39% | +25.5% |
| Bubba 2B | 4k | off | 75.09 | 2.73 | 3822 | - | - |
| Bubba 2B | 4k | draft-simple | 36.59 | 4.97 | 5152 | 46.34% | -51.3% |
| Bubba 2B | 4k | draft-mtp | 96.45 | 2.46 | 4292 | 39.66% | +28.4% |
| Bubba 2B | 32k | off | 58.36 | 14.18 | 4440 | - | - |
| Bubba 2B | 32k | draft-simple | 27.03 | 22.03 | 5944 | 37.98% | -53.7% |
| Bubba 2B | 32k | draft-mtp | 73.50 | 15.16 | 4966 | 48.39% | +25.9% |

Result: `draft-simple` is about half the speed of plain, so it is not used. `draft-mtp` wins. The final config sets `drafter.model` to `bubba-0.8b` and `drafting.mode` to `draft-mtp` in `config\drafter.json`; see [[Drafter Slot]].

## Worked example: read one row

Take the Phase 9 plain-32k row. The 4B read 31,689 prompt tokens and wrote 128 output tokens. It wrote at a median 59.937 tok/s and read the prompt at 2,730.3 tok/s. The whole request took 13.76 s. The card peaked at 4,377 MiB of VRAM and the PC used 8.65 GB of RAM. The row passes the 50 tok/s floor.

## Limits and what was not measured

- The 4B 128k and 256k rows are below 50 tok/s. The plan leaves the long-context floor open, so they are marked below 50 and not as a plan floor FAIL.
- No 4B MTP row exists at 128k; it was not a required row.
- Phase 2 and Phase 4 measured the long-read workload only. The prompt-type rows were added in Phase 9.
- Ornith rows are in [[Speed Benchmarks - Ornith 9B]].

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Speed Benchmarks - Ornith 9B]], [[Memory, J-Space and Graph Proofs]], [[Website and Launcher Proofs]], [[Benchmark and Test Pass History]], [[Llama.cpp Pre-flight]]
- Related: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Engine]], [[Benchmarks Guide]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Words - Models and Engine]], [[Index]]
