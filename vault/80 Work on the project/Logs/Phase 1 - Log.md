# Phase 1 - Log

Date: 2026-12-18 (vault date; timestamps inside the machine logs read 2026-12-17 18:3x–18:4x). Pass: Phase 1 (build engine, download models, start server). Status: done.
Plan: `<project folder>\GamePlan\01-gameplan.md` §7 Phase 1 (draft 4). Rules: [[Vault Rules - HARD]].

This note records the work, the tests, the real results and the failures of the Phase 1 pass, in teaching style and plain words. The full phase record is [[Phase 1 - Build and Server]].

## Owner rules checked before work

- All downloads, tools, logs, config and scripts are inside the folders from `config/paths.json`. The second drive was not used because the local data drive had 1.6 TB free.
- Work stayed inside the project folders from `config/paths.json`; the owner's copy used the project drive only.
- Old project not used: the rebuild is new and the old archive is not part of this build. The plan folder was read only for the plan and not edited.
- One model load at a time. Every load ran on the GPU with CUDA; no CPU speed numbers. No training.
- Project drive free space checked and written down before any download: `1.9T size, 249G used, 1.6T free (14%)`.
- Backups made before editing: `vault\` and `backups\README.md` copied to `<project folder>\backups\slot1\2026-12-18\`; baseline vault copy in `<project folder>\backups\main\2026-12-18\vault\`. Restore test passed (`logs/phase1-backup.txt`).

## What I did

1. Read the plan (draft 4, Phase 1 and rules), the vault rules, and the vault notes for server, engine, model, pre-flight and Phase 1.
2. Backed up the vault and `backups\README.md` (slot1) and kept the baseline vault copy (main). Restore test from slot1: PASS (SHA-256 equal).
3. Fixed the stale pointer in `<project folder>\backups\README.md`: from `vault\Vault Rules - HARD.md` to `vault\90 Reference\Vault Rules - HARD.md`. Updated its "Current state" section with the backups made.
4. Checked project drive free space and wrote `logs/phase1-disk-before.txt`.
5. Downloaded and installed the engine: llama.cpp release **b13435** (Windows CUDA 13.5 x64 build + cudart ZIP) to `<project folder>\tools\llama.cpp\b13435\`. Checked sizes and SHA-256. Version: `1.2.0-dev (build 13435, commit 0c93da0d7)`, Clang 22.1.8, release published 2026-12-17T19:03:14Z.
6. Downloaded and installed **llama-swap v284** (d243996) to `<project folder>\tools\llama-swap\v284\`. Checked size and SHA-256 against the release checksums file.
7. Wrote `<project folder>\config\llama-swap.yaml` (draft): port map 8080/8081/8082/8083/8084 frozen; one model entry `bubba-4b` (llama-server on 127.0.0.1:8081, `--ctx-size 4096 --n-gpu-layers 99 -lv 4 --jinja`). Config check passed.
8. Downloaded the 6 GGUF files to `<project folder>\models\` (11.90 GB) and checked size + SHA-256 for each. Deleted the 3 ZIP files after extraction (their hashes stay in the logs).
9. Ran the tests (below): engine check direct (a second full run saved all steps in `logs/phase1-engine-check.txt`); llama-swap front; one small chat request through the front; unload and clean stop; one-at-a-time load checks for all 6 GGUFs; VRAM readings; disk check after.
10. Updated the vault notes in the same pass ([[Engine]], [[Server and Ports]], [[Phase 1 - Build and Server]], [[Llama.cpp Pre-flight]], [[Benchmarks]], [[Fresh Project - Stack]], [[Start Here]], [[Index]], [[Words List]]; this log is new).

## Tests and results

| Test | Result | Proof |
| --- | --- | --- |
| Free space on the local drive before download | 1.9T size, 249G used, 1.6T free (14%) — enough for 11.9 GB | `<project folder>\logs\phase1-disk-before.txt` |
| Downloads complete, size + SHA-256 | 9 of 9 files pass (3 ZIPs + 6 GGUFs) | `logs/phase1-download.log`, `logs/phase1-sha256-actual.txt` |
| Engine version + device | exit_code=0 for both; `1.2.0-dev (build 13435, commit 0c93da0d7)`; `CUDA0: NVIDIA GeForce RTX 3060 (12287 MiB, 11250 MiB free)` | `logs/phase1-engine-version.txt`, `logs/phase1-engine-devices.txt` |
| Engine check: start 4B at 4k on 127.0.0.1:8081 | PASS: log lines `loading model`, `model loaded`, `listening on http://localhost:8081`; `netstat` 127.0.0.1:8081 LISTENING; health 200 `{"status":"ok"}`; VRAM 3896 MiB (3914 MiB on rerun); stop → no process, port closed, VRAM 514 MiB | `logs/phase1-engine-check.txt`, `logs/phase1-llama-server-4b.log`, `logs/phase1-engine-health.txt`, `logs/phase1-vram-idle-before.txt` |
| Build line in server log | shown with `-lv 4` (not at the default verbosity 3): `build 13435 (0c93da0d7) with Clang 22.1.8 for Windows x86_64` | `logs/phase1-llama-server-0.8b-lv4.log`, `logs/phase1-llama-swap.log` |
| llama-swap front on 127.0.0.1:8080 | version `v284 (d243996)` exit_code=0; config valid, 1 model, exit_code=0; `/health` → 200 `OK`; `/v1/models` lists `bubba-4b` (unloaded) | `logs/phase1-llama-swap-version.txt`, `logs/phase1-llama-swap.log` |
| One chat request through the front (bubba-4b) | HTTP 200 in 4.52 s (cold load included); 16 tokens (stopped by `max_tokens` inside thinking); 78.19 tok/s predicted; `system_fingerprint` `b13435-0c93da0d7` | `logs/phase1-swap-smoke.txt`, `logs/phase1-swap-smoke-response.json` |
| Unload + clean stop | unload reply `{"msg":"ok"}`; no llama processes; VRAM 520 MiB after unload; after all stops about 500–590 MiB with no llama process (desktop drift; 497 MiB right after the direct 4B and 0.8B stops) | `logs/phase1-clean-stop.txt`, `logs/phase1-engine-check.txt` |
| GGUF load checks (all 6, one at a time, port 8085) | all 6: health 200, build 13435 in log, CUDA0, model loaded, 0 error lines (Ornith log also has harmless `unused tensor blk.32.* -- ignoring` warnings); VRAM used: 1280 (0.8B), 2032 (2B), 3896/3930 (4B), 5877 (Ornith), 1701 (Embed), 1707 (Rerank) MiB | `logs/phase1-load-checks.txt`, `logs/phase1-load-*.log` |
| Disk after | Project drive 260G used, 1.6T free (14%) (models 11.90 GB + tools about 0.85 GB) | `logs/phase1-disk-after.txt` |
| Files stay in the project folders by this pass | all new project files are under the root from `config/paths.json` (`tools`, `models`, `config`, `logs`, `scripts`, `backups`, `vault`) | paths in this note |
| Vault links | checked with a small script: 0 real missing links; the only unmatched `[[...]]` text is the example links inside Vault Rules - HARD and Words List | output of this pass |

## Failures and things that differed from the plan

- **No test failed. No blocker.**
- **Model file sizes:** the 4B Q4_K_M file on ggml-org is 3.03 GB (3,032,091,584 bytes), not 2.74 GB as in the plan's file-size table. Total is 11.90 GB, not 11.6 GB. The other five files match the plan sizes.
- **GGUF repos:** `ggml-org/Qwen3.5-4B-GGUF` has Q4_K_M. The ggml-org 0.8B repo has only BF16, Q4_0 and Q8_0, and a ggml-org 2B repo did not answer (Hugging Face API HTTP 401). So the 0.8B and 2B Q4_K_M files came from `unsloth/Qwen3.5-0.8B-GGUF` and `unsloth/Qwen3.5-2B-GGUF`. Both loaded on build 13435.
- **Default log verbosity:** at the default verbosity 3 the server log does not show the build line. `-lv 4` adds it (with the CUDA device lines). The config uses `-lv 4`.
- **VRAM readings:** idle GPU memory moved between 497 and 590 MiB because desktop apps use the GPU. The VRAM numbers are `nvidia-smi memory.used` while a model was loaded, so they include that desktop use.
- **No API key warning:** llama.cpp logs that no API key is set and CORS allows all origins. The server binds to 127.0.0.1 only.
- **Ornith load-log warnings (harmless):** `W model has unused tensor blk.32.<name>.weight … -- ignoring`; the load and health check passed.
- **Fix made during the pass:** the first config lacked `-lv 4`; added it and re-validated before the server test, so the log now contains the build line.

## Backups and pointer fix

- Backed up before edits: `<project folder>\backups\slot1\2026-12-18\vault\` (whole vault) and `<project folder>\backups\slot1\2026-12-18\backups-README.md`.
- Baseline copy kept: `<project folder>\backups\main\2026-12-18\vault\`.
- Restore test: copied `slot1\2026-12-18\backups-README.md` to a test folder and compared SHA-256 with the original: equal (both `783c0707…a3b`) → PASS. Hashes are in `logs/phase1-backup.txt`.
- Total backup size after this pass: about 226 KB.
- `<project folder>\backups\README.md`: fixed the vault rules pointer to `<project folder>\vault\90 Reference\Vault Rules - HARD.md`; updated the current-state section.

## What was not tested

- No chat, tool, image or thinking tests of Bubba 4B beyond the 16-token smoke request (Phase 2).
- No 128k or 256k load or speed test (Phase 2).
- No drafter slot or Ornith swap (Phases 3–4).
- No memory service or recall test (Phase 5). The Embed and Rerank files were only loaded and health-checked.
- No llama.cpp bug pre-flight besides the GGUF load check (#24737) (Phase 2).

## Plan status note

- `<project folder>\GamePlan\README.md` still says draft 4 done and "Awaiting audit 4". A file `<project folder>\GamePlan\08-audit-4.md` exists with verdict CLEAN (0 FAIL items), dated 2026-12-17. The GamePlan folder is not edited from this vault.

## Next step

Phase 2: load Bubba 4B and run its tests (chat, thinking on/off, tool call, image, bug pre-flight, 256k with `q8_0` KV, 128k and 256k speeds, MTP at 256k), and write the first rows in [[Benchmarks]].

## Links

- [[Phase 1 - Build and Server]]
- [[Engine]]
- [[Server and Ports]]
- [[Llama.cpp Pre-flight]]
- [[Benchmarks]]
- [[Fresh Project - Stack]]
- [[Phase 0 - Log]]
- [[Vault Rules - HARD]]
- [[Decision - New Build Only]]
- [[Words List]]
- [[Index]]
