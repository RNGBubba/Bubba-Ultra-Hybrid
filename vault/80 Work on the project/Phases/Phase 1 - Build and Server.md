# Phase 1 - Build and Server

Status: **done** (2026-12-18). Phase 1 of plan draft 4: build engine, download models, start server.
Part: Work on the project (phases). Folder: `80 Work on the project\Phases\`.
Pass log with tests and evidence: [[Phase 1 - Log]].

## What the plan asked (draft 4 §7, Phase 1)

- Local drive free-space check before downloads (another local drive only if used).
- llama.cpp built or installed with CUDA; exact build version and date recorded.
- Required GGUFs downloaded to the models folder (another local drive only if needed) from official GGUF repos: Bubba 4B, 0.8B, 2B, 9B, Bubba Embed 0.6B, Bubba Rerank 0.6B.
- llama-swap installed.
- Server starts on `127.0.0.1` with CUDA and the health check answers.
- Test: disk check before and after; start, health check reply, log line with address and build version, clean stop with VRAM back at baseline; engine check = run the `llama-server` start command and record the output (exit code, version, load line) as pass or fail.

## What was done

1. Checked free space on the local drive before any download: `project drive 1.9T size, 249G used, 1.6T free (14%)` (`logs/phase1-disk-before.txt`). Enough for the 11.9 GB of models; the other drive was not used.
2. Installed llama.cpp prebuilt CUDA 13.5 build **b13435** (version 1.2.0-dev, commit 0c93da0d7, Clang 22.1.8, release 2026-12-17T19:03:14Z) to `<project folder>\tools\llama.cpp\b13435\`. Details: [[Engine]].
3. Installed **llama-swap v284** (d243996) to `<project folder>\tools\llama-swap\v284\`; wrote the draft config `<project folder>\config\llama-swap.yaml` with the frozen port map. Details: [[Server and Ports]].
4. Downloaded the 6 GGUF files to `<project folder>\models\` (11,903,839,136 bytes = 11.90 GB). Every file checked by size and SHA-256. Table below.
5. Ran the engine check and the server test; all passed. Ran one-at-a-time load checks for all 6 GGUF files (pre-flight #24737, Phase 1 part); all loaded with CUDA and answered the health check. Stopped everything: no llama processes remain; GPU back to the idle level.

## Models downloaded (all on the local drive)

| Bubba name | Upstream | File in `<project folder>\models\` | Bytes | Size | Source repo | SHA-256 (first 12) |
| --- | --- | --- | --- | --- | --- | --- |
| Bubba 4B | Qwen3.5-4B | `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | 3.03 GB | `ggml-org/Qwen3.5-4B-GGUF` | 217002fa8008 |
| Bubba 0.8B | Qwen3.5-0.8B | `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | 0.533 GB | `unsloth/Qwen3.5-0.8B-GGUF` | bd258782e35f |
| Bubba 2B | Qwen3.5-2B | `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | 1.28 GB | `unsloth/Qwen3.5-2B-GGUF` | aaf42c8b7c3c |
| Bubba 9B | Ornith-1.5-9B | `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | 5.78 GB | `ornith-ai/Ornith-1.5-9B-GGUF` | 70c112196e0b |
| Bubba Embed 0.6B | Qwen3-Embedding-0.6B | `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | 0.64 GB | `Qwen/Qwen3-Embedding-0.6B-GGUF` | 06507c7b4268 |
| Bubba Rerank 0.6B | Qwen3-Reranker-0.6B | `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | 0.64 GB | `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF` | 22c9979ce4fb |

Sources are Hugging Face repos: `ggml-org` is the llama.cpp org (4B, Reranker), `ornith-ai` and `Qwen` are the model owners (Ornith, Embedding), and Unsloth is a third-party quantiser (0.8B, 2B; see the difference note below). Computed SHA-256 values: `logs/phase1-models-sha256.txt` (same values as `logs/phase1-sha256-actual.txt`); the expected values from the Hugging Face API are recorded in `logs/phase1-download.log` and `scripts/phase1-download.sh`.

**Differences from the plan's numbers:**

- Total 11.90 GB vs the plan's 11.6 GB estimate. The ggml-org 4B Q4_K_M file is 3.03 GB (3,032,091,584 bytes), not 2.74 GB. The other five files match the plan's sizes (0.533, 1.28, 5.78, 0.64, 0.64 GB).
- `ggml-org/Qwen3.5-4B-GGUF` has Q4_K_M. The ggml-org 0.8B repo has only BF16, Q4_0 and Q8_0, and no ggml-org 2B repo was found. To keep the plan's Q4_K_M files (0.533 GB and 1.28 GB), the 0.8B and 2B files came from `unsloth/Qwen3.5-*-GGUF` (the 0.8B file metadata says `general.quantized_by = Unsloth`). Both loaded on build 13435.

## Test results (plan Phase 1 test)

| Test | Result | Proof |
| --- | --- | --- |
| Disk check before downloads | Project drive 249G used, 1.6T free (14%) | `logs/phase1-disk-before.txt` |
| Disk check after | Project drive 260G used, 1.6T free (14%); models 11.90 GB + tools about 0.85 GB | `logs/phase1-disk-after.txt` |
| Engine version | exit 0; `version: 1.2.0-dev (build 13435, commit 0c93da0d7)` | `logs/phase1-engine-version.txt` |
| Engine CUDA device | exit 0; `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)` | `logs/phase1-engine-devices.txt` |
| Engine check: start + load line (4B, 4k, 8081) | PASS: `loading model …Qwen3.5-4B-Q4_K_M.gguf` → `model loaded` → `listening on http://localhost:8081`; `--version` and `--list-devices` exit code 0 | `logs/phase1-engine-check.txt`, `logs/phase1-llama-server-4b.log` |
| Health check (direct, 8081) | HTTP 200 `{"status":"ok"}` after about 1 s | `logs/phase1-engine-health.txt` |
| Log line with address and build version | `listening on http://localhost:8081` at verbosity 3; build line `build 13435 (0c93da0d7) with Clang 22.1.8 for Windows x86_64` with `-lv 4` and through llama-swap | `logs/phase1-llama-server-0.8b-lv4.log`, `logs/phase1-llama-swap.log` |
| Server front | llama-swap v284 listens on `127.0.0.1:8080`; `/health` → 200 `OK`; `/v1/models` lists `bubba-4b` | `logs/phase1-llama-swap.log` |
| Request through the front | HTTP 200 in 4.52 s (cold start); 16 tokens; 78.19 tok/s (smoke only) | `logs/phase1-swap-smoke-response.json` |
| Clean stop | unload reply `{"msg":"ok"}`; no llama processes; VRAM 520 MiB after unload; after all stops about 500–590 MiB with no llama process (desktop drift; 497 MiB right after the direct 4B and 0.8B stops) | `logs/phase1-clean-stop.txt`, `logs/phase1-engine-check.txt` |
| GGUF load checks (all 6, #24737) | all load with build 13435, CUDA0, health 200, 0 error lines | `logs/phase1-load-checks.txt`, `logs/phase1-load-*.log` |

"Done looks like" from the plan: engine version and date recorded (b13435, 2026-12-17); GGUFs on the local drive; llama-swap installed; server starts on 127.0.0.1 with CUDA; health check answers. **Met.**
Engine check verdict: **PASS** (details above; no fail needed a written reason).

## Not done in Phase 1 (moved to later phases)

- Phase 2: full Bubba 4B tests (chat, thinking on/off, one tool call, one image question), llama.cpp bug pre-flight except the GGUF load check, 256k with `q8_0` KV, 128k/256k speeds, MTP at 256k, first rows in [[Benchmarks]].
- Phase 3: `drafter.model` config file, slot entry in llama-swap, router rules, drafter tests.
- Phase 4: Ornith entry and swap; full Ornith checks.
- Phase 5: memory service and memory models with `--embedding`/`--rerank` and the recall test.

## Notes and small gaps

- The plan says "from official GGUF repos": the 0.8B and 2B Q4_K_M files came from Unsloth repos because ggml-org has no Q4_K_M for 0.8B and no 2B repo was found. If the owner wants a ggml-org file for 0.8B, the repo has Q4_0 (563 MB); the 2B has no ggml-org file.
- The plan's 2.74 GB for the 4B Q4_K_M is not the size of the ggml-org file (3.03 GB).
- At default verbosity 3 the server log has no build line; the config sets `-lv 4`.
- Backups: before this pass the vault and `backups\README.md` were copied to `backups\slot1\2026-12-18\`; the pre-pass vault is also in `backups\main\2026-12-18\vault\`. A restore test passed (SHA-256 equal). See `logs/phase1-backup.txt`.
- Fixed the stale pointer in `<project folder>\backups\README.md`: the vault rules now point to `<project folder>\vault\90 Reference\Vault Rules - HARD.md`.
- Disk: tools and models are inside the folders from `config/paths.json`.
- Dates: vault date 2026-12-18; log file timestamps come from the machine clock and read 2026-12-17 18:3x–18:4x.

## Links

- [[Phase 1 - Log]]
- [[Engine]]
- [[Server and Ports]]
- [[Llama.cpp Pre-flight]]
- [[Benchmarks]]
- [[Fresh Project - Stack]]
- [[Decision - New Build Only]]
- [[Words List]]
- [[Index]]
