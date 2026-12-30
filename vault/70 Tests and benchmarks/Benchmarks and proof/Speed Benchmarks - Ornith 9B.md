# Speed Benchmarks - Ornith 9B

Status: written 2026-12-30 for vault batch 3. Level: Builder. Path: P3 and P4.
Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

Ornith (Bubba 9B) is the larger model for heavy coding and long context. This note collects its speed rows. A **speed benchmark** measures how fast a model answers. **tok/s** (tokens per second) is the output writing speed. **Prefill** is the prompt reading speed. **MTP** (multi-token prediction) uses the MTP layer inside the Ornith GGUF to guess tokens ahead; there is no separate draft file for Ornith. **Draft acceptance** is the share of guessed tokens the main model keeps. **VRAM** is GPU memory and the **KV cache** is the context state kept in memory. The hub is [[Benchmarks]]. Plain meanings are in [[Words - Models and Engine]] and model facts are in [[Ornith - Bubba 9B]].

## How the rows were measured

The method matches [[Speed Benchmarks - 4B and Slot]]. Rows use llama.cpp build 13435 (commit 0c93da0d7) on the RTX 3060 12 GB, `q8_0` KV cache, flash attention on, the long-read prompt near the context limit, 128 forced output tokens, prompt cache off and thinking off. Each point ran 3 times and all runs are kept. Phase 4 reports the 3-run mean. Phase 9 on the final build reports the median and mean. MTP adds `--spec-type draft-mtp --spec-draft-n-max 2`.

## Phase 4 rows (mean)

| Mode | Context | Mean tok/s | Prompt tok/s | Wall mean s | GPU max MiB | RAM max GB | Draft acceptance | Floor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Plain | 4k | 51.44 | 1808.4 | 4.18 | 5808 | 13.10 | - | PASS |
| MTP | 4k | 61.73 | 1654.9 | 3.93 | 6027 | 13.32 | 48.82% | PASS |
| Plain | 32k | 43.31 | 1691.4 | 21.72 | 6457 | 13.19 | - | FAIL (below 50) |
| MTP | 32k | 51.56 | 1538.4 | 23.11 | 6806 | 13.38 | 56.30% | PASS |
| Plain | 128k | 26.74 | 1168.6 | 116.17 | 8611 | 13.30 | - | below 50, floor open |
| MTP | 128k | 29.93 | 1045.5 | 128.77 | 9300 | 13.52 | 60.00% | below 50, floor open |
| Plain | 256k | 18.11 | 844.1 | 316.77 | 11537 | 14.35 | - | below 50, floor open |

## Phase 9 rows (final build, median)

| Mode | Context | Median tok/s | Mean tok/s | Prompt tok/s | Wall median s | GPU max MiB | RAM max GB | Draft acceptance | Floor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Plain | 4k | 51.097 | 51.068 | 1762.2 | 4.25 | 5787 | 11.25 | - | PASS |
| MTP | 4k | 60.978 | 60.966 | 1625.5 | 3.98 | 5993 | 11.49 | 48.82% | PASS |
| Plain | 32k | 42.320 | 42.281 | 1645.1 | 22.31 | 6382 | 11.50 | - | FAIL (below 50) |
| MTP | 32k | 50.792 | 50.681 | 1500.3 | 23.70 | 6704 | 11.55 | 56.30% | PASS |
| Plain | 128k | 27.110 | 27.122 | 1188.8 | 114.21 | 8376 | 10.55 | - | below 50, floor open |
| MTP | 128k | 30.318 | 30.333 | 1055.3 | 127.54 | 9088 | 10.79 | 60.00% | below 50, floor open |
| Plain | 256k | 17.998 | 17.983 | 846.5 | 315.79 | 11194 | 10.70 | - | below 50, floor open |
| MTP | 256k | 7.993 | 8.076 | 353.6 | 754.57 | 11787 | 12.68 | 63.96% | below 50, floor open |

All eight Phase 9 Ornith points returned HTTP 200 three times and the server stayed alive.

## Why the settings are MTP on for `bubba-9b` and off for `bubba-9b-long`

The draft KV buffer grows with context: 16 MiB at 4k, 128 MiB at 32k, 512 MiB at 128k and 1024 MiB at 256k. At 256k it also needs 144 MiB for the draft model buffer, 32 MiB for `h_nextn` and 16 MiB for recurrent state. Mode C plain already loads 11339 MiB of the 12288 MiB card.

- Mode B (32768 context): plain is 42.32 tok/s and FAILS the 50 tok/s floor; MTP is 50.79 and passes. So `config\ornith.json` sets MTP **on** for `bubba-9b`.
- Mode C (262144 context): MTP fits tightly (whole-GPU max 11787 MiB, 501 MiB card free) but runs at 7.99 tok/s against 18.00 plain. So `bubba-9b-long` keeps MTP **off**.

## Worked example: 32k MTP compared with plain

On the final build at 32k, MTP raised output from 42.320 to 50.792 tok/s (+20.0%). Prompt reading fell from 1645.1 to 1500.3 tok/s (-8.8%), so the whole request took 23.70 s against 22.31 s (+6.2%). VRAM rose from 6382 to 6704 MiB (+322 MiB). The gain in output speed is worth the small extra wall time because plain misses the floor.

## What was not measured

- Phase 4 measured only the long-read workload for Ornith. Phase 9 added short-chat, code-task and tool-call rows at 4k to 256k. All passed, with output flat at 53.1 to 54.0 tok/s.
- The Phase 4 hard coding task failed the 16-test check (10 passed) with thinking off. It is a correctness result, not a speed row.
- The 256k MTP row is not used in the shipped config.

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Speed Benchmarks - 4B and Slot]], [[Memory, J-Space and Graph Proofs]], [[Website and Launcher Proofs]], [[Benchmark and Test Pass History]], [[Llama.cpp Pre-flight]]
- Related: [[Ornith - Bubba 9B]], [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Engine]], [[Open Decision - 32k MTP Trade-off and Plan Fixes]], [[Words - Models and Engine]], [[Index]]
