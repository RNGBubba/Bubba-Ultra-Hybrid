# Pass 128: clean copy release dry run 2

Date: 2026-12-28. HEAD: `c041aa75e96490cfd49c85dc4b50d60a213b3efd`. Copy folder: `<local clone folder>` (outside the repo, on one local drive only; deleted at the end). No byte was written to `C:`. No model was loaded, no training ran and no GPU work was done. The owner's live stack on 8080/8084/8087/8088/8089 was left running and was not changed. No push.

Evidence kept: `logs/128-release-dryrun/` (`static-gaps.out`, `docs-static.out`, `generator.out`, `runtime-checks.out`, `runtime-checks.json`, `start-bubba.out`, `stop-bubba-direct-freedive.out`, `freedive-before-direct-stop.out`, `stop-verify-direct-freedive.out`, `stop-bubba-live-freedive.out`, `stop-bubba-first-run-idle-freedive.out`, `drive-rules.out`, `lfs-check.out`, `g5-g7-g8.out`, `vault-check-copy.out`, `vault-check-copy-summary.out`, `named-files-targeted.out`, `download-bubba-cmd-dryrun.out`, `download-bubba-sh-dryrun.out`, `suite-copy/summary.txt` and the per-test outputs).

**Verdict: NOT ready for the Hugging Face step.** A clean clone starts and runs correctly on free ports, and 9 of the 11 pass 126 gaps are fixed on the clone itself. Four items block a clean release: (1) G11 fails on a clean clone: the vault check exits 1 with 1,836 missing log refs, 5 line-ref misses and 29 missing backup-folder paths; (2) G4 fails a literal every-file scan: our own files have 0 banned vendor words, but the third-party FreeDive files under `tools/` have 851 words in 52 files; (3) new high finding N1: on a clean clone the Fine-tuner refuses every dataset because its public-benchmark leakage guard needs official benchmark data that does not ship, and the start docs never mention `scripts/fetch_public_benchmarks.py`; (4) new high finding N2: a Windows clone with `core.autocrlf=true` checks out `tools/llama.cpp/b13435/LICENSE` with CRLF line endings, so `notices_test` fails 15/16.

## 1. Shipped set tested

Built with `git clone -q the project root <local clone folder>` (with `TMP` and `TEMP` set under `tmp`), not a hand-picked copy. Git LFS was installed, so the clone got the real LFS files.

- Tracked files: **2,804**; present after clone: **2,804**; missing: **0**.
- `git ls-files logs` = 0 and `git ls-files BaseResearch` = 0; neither folder exists in the fresh clone.
- `git ls-files benchmarks/data` = 6 files (`bfcl_style`, `livecodebench_style`, `longctx_style`).
- LFS: **54 files, 0 pointer files, 0 missing**, 861,661,792 bytes; `cublasLt64_13.dll` is 499,102,832 bytes and `ggml-cuda.dll` is 218,644,480 bytes.
- Clone-only test changes (never in the repo): port numbers shifted +10000 in `scripts/service_guard.py` and `config/*.json` (copy used 18080–18090); 8 tiny placeholder files named like the 8 model GGUF files; `idleStopS` raised to 600 in the copy's FreeDive config for the stop test. No real model was loaded.
- Run order: `python -B scripts/phase3_slot_config.py` → `python -B scripts/start_bubba.py --no-browser` → page/API/settings/chat/benchmark/Fine-tuner/FreeDive checks → `python -B scripts/stop_bubba.py`.

The clone was made with this PC's normal Git for Windows setting `core.autocrlf=true`; that is what exposed N2 below.

## 2. The 11 gaps from pass 126

| Gap | Result | Proof on the clone |
| --- | --- | --- |
| G1 `logs/` not in the public set | **PASS** | `git ls-files logs` empty; `logs/` absent in the fresh clone; `README.md` line 30 and `START.md` line 21 still list it as not included. |
| G2 `BaseResearch/` not in the public set | **PASS** | `git ls-files BaseResearch` empty; folder absent in the fresh clone; `README.md` line 30 and `START.md` line 21 still list it as not included. |
| G3 `benchmarks/data/` ships and Quick samples load | **PASS** | All 6 tracked files present; `load_items` + `sample_items(..., "quick")` gave `livecodebench_style` 8 items / 4 quick, `bfcl_style` 12 / 6, `longctx_style` 16 / 8; the running copy's `/api/benchmarks/public` listed all 3 suites with quick counts 4, 6, 8. |
| G4 banned vendor names in shipped text | **FAIL (strict every-file scan); PASS for our own files** | Scanner: the same nine-name case-insensitive regex as pass 126 G4, run inside the clone over 2,547 tracked text files (UTF-8 with replacement). Own shipped files (`scripts/`, `config/`, `website/`, `vault/`, `GamePlan/`, `research/`, root docs, `requirements.txt`): **0 words**. All shipped files including third-party `tools/`: **851 words in 52 files** (FreeDive upstream source, tests, README with 47, and vendored packages; largest single file has 130). Pass 127 excluded `tools/` as unchanged upstream, so this is a scope decision, not a regression, but it does not meet a literal "zero in every shipped file" requirement. |
| G5 author paths, profile name and drive choice | **PASS** | Clone vault check: forbidden personal name hits 0; `GamePlan/113-user-walkthrough.md` lines 111-112 use `<user>`; `config/computer-scope.json` ships empty. Drive rules on the clone: `resolve_root({})` resolves the copy folder; `C:/Bubba`, `D:/Apps/Bubba`, `c:/Bubba` and `F:/` are accepted; both UNC forms are refused; `no_hardcoded_pc_test` 4/4. The drive-rule wording check in the clone vault check also passed (0 hits). |
| G6 FreeDive on 8090 in the stop path and docs | **PASS** | Docs: `README.md` line 33 and `START.md` lines 115, 124, 132 and 171 include FreeDive/8090. Runtime: `stop_bubba.py` exited 0 and closed all six copy services. First normal run: FreeDive had already self-stopped on its 120 s idle timer; second run with idle raised: website shutdown cascaded and stopped FreeDive before the direct FreeDive step (no freedive line printed); direct-branch run (website process force-stopped first, FreeDive still live on 18090): log shows `[ok] freedive shutdown HTTP 200`, recorded FreeDive PID gone, port 18090 closed, 0 copy processes left. |
| G7 README port wording matches the code | **PASS** | `README.md` line 35 now says folders come from `config/paths.json` and the port map is fixed in `scripts/service_guard.py`; `config/paths.json` holds folders only; `service_guard.py` `PORTS` holds 8080–8090. |
| G8 START explains what the Fine-tuner needs and where it comes from | **PASS** | `START.md` lines 147-154 name `scripts/fetch_trainer_bases.py --targets ...`, the base folder under `training\base\`, the manual copy of `convert_hf_to_gguf.py`, `convert_lora_to_gguf.py` and `conversion\` into `training\llama.cpp\`, the missing vision sample and `requirements.txt` / `trainingPython`. Running `/api/finetune/options` returned 2 engines and 8 targets, every one `base_status: "folder missing"`, with `base_hf` under `training\base\` and a Hugging Face `base_url`; converter notes mention both converters. New finding N1 shows one more prerequisite the start docs still do not name. |
| G9 one Python minimum, true everywhere | **PASS** | `README.md` line 17, `START.md` lines 9 and 154, `requirements.txt` line 1 and `vault/00 Start here/Python Requirements.md` lines 8, 10 and 14 all say Python 3.12 or newer / Python 3.12. No current doc says 3.11; only dated history logs and old GamePlan reports do. |
| G10 LFS count real and ZIP pointer warning present | **PASS** | Clone `git lfs ls-files` = 54 real files, 0 pointers, 0 missing; `README.md` lines 26-27 and `START.md` lines 29 and 42 state 54 DLLs, the 33 + 21 split and the ZIP pointer-file warning with `git clone` + `git lfs install` steps. |
| G11 no stale doc reference in the clone | **FAIL** | `scripts/phase2_vault_check.py` on the clean clone exits 1 with `RESULT: FAIL`. Failed checks: `vault_log_refs_exist` (1,836 log refs checked, 1,836 missing), `report_line_refs` (5 misses in 1,650 refs: two in `GamePlan/15-fix-pass5.md` to the backup README line 1; three in `GamePlan/81-outside-audit-of-pass-80.md` to the pass-81 bench, guard and launcher log files at lines 594, 169 and 29) and `report_backup_paths` (29 missing entries under the backup folder from old reports). The other 13 checks pass: 0 unresolved wikilinks, forbidden personal name hits 0, control characters 0, README shape ok, doc test counts ok, line refs past end ok. The same check passes in the repo because `logs/` and the backup folders still exist on disk there. |

## 3. Copy runtime result

- Generator: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Start: exit 0; `[ok]` for memory 18084, J-Space 18087, graph 18088, website 18089, FreeDive 18090 and llama-swap 18080. No model was loaded.
- Runtime checks: **53/53 PASS** (`logs/128-release-dryrun/runtime-checks.out`). `/` 200 (147,568 B) with chat, Benchmarks, Fine-tuner and Settings markers; `/styles.css`, `/app.js`, `/theme-boot.js`, `/favicon.svg`, `/vendor/codemirror.bundle.js` all 200.
- Page APIs: `/api/status`, `/api/models`, `/api/services`, `/api/settings`, `/api/paths`, `/api/chat/list`, `/api/benchmarks/options`, `/api/benchmarks/public`, `/api/benchmarks/diagnostic`, `/api/finetune/options`, `/api/finetune/models`, `/api/freedive/state`, `/api/freedive/orchestrator`, `/api/computer/scope`, `/api/computer/state`, `/api/commands`, `/api/skills`, `/api/mcp`, `/api/themes` and `/api/agents` all 200.
- Settings: `/api/settings` 200; saved `website.json::service.status_cache_s` 2.0 → 2.5 (200), read back 2.5, restored 2.0 (200), and `config/website.json` read 2.0 on disk.
- Chat: a local fake chat-completions compatible server on port 18095 was added as an endpoint through `/api/endpoints`; `POST /api/chat` returned 200 with `reply: "OK from fake backend on the copy."` and saved a chat; endpoint deleted after the check.
- Benchmarks: `/api/benchmarks/public` returned the 3 public-style suites with quick counts 4, 6, 8; options and diagnostic endpoints returned 200.
- FreeDive: `/api/freedive/state` 200 `service_online: true`, `service_port: 18090`; FreeDive `/health` 200 `runtime_ready: true`.
- Stop: `stop_bubba.py` exit 0; direct-branch log has `[ok]` shutdown for graph, J-Space, memory and FreeDive plus llama-swap tree stopped; all copy ports 18080–18092 closed; 0 recorded copy PIDs alive; live owner ports 8080/8084/8087/8088/8089 stayed open.
- Download scripts: `bash download-bubba.sh --dry-run` exit 0 and `download-bubba.cmd --dry-run` exit 0; both reported 12,707,151,680 bytes needed, 8 files PENDING and `RESULT: PASS`.
- Drive rules: default root is the copy folder; `C:/Bubba`, `D:/Apps/Bubba`, lowercase `c:/Bubba`, `F:/` accepted; forward-slash and backslash UNC roots refused. No drive is refused as a root.
- Syntax: `node --check website/app.js` exit 0; all 168 `scripts/*.py` compile with 0 errors.

## 4. New findings a stranger would hit

**N1. HIGH — a clean clone's Fine-tuner cannot start any dataset run: the leakage guard needs official benchmark data that does not ship.**
`benchmarks/data/` in the clone has only the 6 public-style sample/manifest files. `scripts/trainer_data.py` `_load_benchmark_entries` requires files for the seven official public benchmarks (`gpqa_diamond`, `mmlu_pro`, `mmlu_redux`, `supergpqa`, `ifeval`, `hmmt_feb_2025`, `hmmt_nov_2025`); when they are absent it raises `ValueError: benchmark leakage guard cannot start: no public benchmark files found under ...\benchmarks\data ... Rows were not let through. The run was not started.` Every `finetune_service.start_run` dataset check therefore fails on a clean clone, including dry runs, although START/README say dry run needs no model or GPU and the Fine-tuner needs section mentions only `training/`. The repo has these official files locally under `benchmarks/data/` (ignored by the `data/` rule in `.gitignore`, so they were never tracked). `scripts/fetch_public_benchmarks.py` exists and downloads them, and `website/app.js` shows a fetch-script hint on the Benchmarks page, but `START.md` and `README.md` never mention the fetch script or this prerequisite for the Fine-tuner. Fix: add the fetch step to the Fine-tuner needs text in START/README/vault (and make the Fine-tuner error name the fetch command), or ship/auto-fetch minimal guard data.

**N2. HIGH — a normal Windows clone can fail the notices check because `tools/llama.cpp/b13435/LICENSE` gets CRLF line endings.**
The repo file is LF, 1,078 bytes, SHA-256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d` (matching the copy in `LICENSES/`). The clone on this PC (`core.autocrlf=true`) checked it out as CRLF, 1,099 bytes, SHA-256 `bcd8ec749126d45cb06737d0690295d73df4b6e7e194205bcf91190368f27285`, and `notices_test` failed check 16 (`llama.cpp folder carries its MIT licence copy`) 15/16. `.gitattributes` marks `LICENSES/** -text` but does not protect the `tools/` licence copy. Fix: add `-text` for the tool licence files (or a `tools/**/LICENSE* -text` rule) and re-check a fresh clone on Windows.

**N3. MEDIUM — the release test suite is not clean-copy safe.**
On the clone, the fine-tune bench test stopped early at **25/28** because N1 raised during the first dataset run; that exception also masked the context-bounds check. A second check, `ft_target_mtp_ready_vision_blocked`, failed because the test assumes the owner's local `training/` and vision Pillow state, which a clean clone documents as not shipped. Until the tests use their own fake benchmark data and tolerate a clean `training/` folder, the pass 127 suite counts cannot be reproduced on a clean copy.

**N4. LOW — `stop_bubba.py` prints a hardcoded port list on success.**
The final success line always prints 8080, 8084, 8085, 8086, 8087, 8088, 8089 and 8090 even when `PORTS` is shifted (the copy checked 18080–18090 correctly). This is cosmetic in the documented default install but is wrong if the port map ever changes. Also, when website shutdown cascades to FreeDive (normal case) or FreeDive has already stopped on its 120 s idle timer, the direct FreeDive step returns without logging; the direct branch itself works and logs HTTP 200 when reached, as proven above.

**N5. LOW — small doc/wording items.**
`README.md` line 29 names `install-offline.cmd` without its folder; the file is at `tools/freedive/vendor/install-offline.cmd` (a `.sh` twin is beside it). README/START say "150 tool files" in `tools/`, which matches llama.cpp plus llama-swap but not the 2,306 tracked files under `tools/` once FreeDive's vendored runtime is counted. `vault/60 Website/Trainer Sidecars Design.md` line 101 names a proposed `scripts/eval_trainer_target.py` that is not in the tree (design note only).

**Checked and not gaps:** every top-level licence/notice file and the tool and model licence texts referenced by `LICENSES/README.md`, `NOTICE`, `MODEL-LICENCES.md` and `THIRD-PARTY-NOTICES.md` are present in the clone (including the 228,819-byte NVIDIA CUDA EULA PDF); the clone has no empty tracked folders that git failed to carry, and the services/launcher create `logs/`, `data/`, `memory/`, `jspace/`, `graph/` and `website/data/` on demand (`scripts/start_bubba.py` line 34 creates the logs folder before writing); `download-bubba.sh` needs bash and curl, which `START.md` line 50 names; the `.cmd` needs no extra installs; Node is not needed to run the app.

## 5. Suite run on the clean copy (no model, no GPU)

Outputs are in `logs/128-release-dryrun/suite-copy/`; the summary is `suite-copy/summary.txt`.

| Check | Result |
| --- | --- |
| `finetune_bench_test` | FAIL 25/28 (stopped early; N1 and N3) |
| `do_not_touch_test` | PASS 327/327 |
| `coding_workspace_test` | PASS 128/128 |
| `website_commands_test` | PASS 51/51 |
| `website_settings_v2_test` | PASS 35/35 |
| `website_settings_test` | PASS 27/27 |
| `walkthrough_fixes_test` | PASS 18/18 |
| `computer_use_extras_test` | PASS 18/18 |
| `notices_test` | FAIL 15/16 (N2: CRLF licence copy) |
| `freedive_test` | PASS 14/14 |
| `public_bench_controls_test` | PASS 10/10 |
| `public_suites_test` | PASS 9/9 |
| `no_hardcoded_pc_test` | PASS 4/4 |
| `phase9_stop_ownership_test` | PASS (89 s) |
| `node --check` on the site script | exit 0 |
| compile all 168 scripts | 0 errors, exit 0 |
| `phase2_vault_check` on the clone | FAIL (G11: 1,836 log refs, 5 line refs, 29 backup-folder paths) |

Pass 127 repo baseline for comparison: all 13 main tests passed there, including the fine-tune bench at 437/437 and notices at 16/16. The copy shows the two clean-clone differences above. The copy folder was deleted after the run; no model was loaded and no training or GPU work ran.
