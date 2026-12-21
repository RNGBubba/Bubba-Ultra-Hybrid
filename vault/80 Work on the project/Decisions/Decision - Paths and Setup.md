# Paths and Setup (Fix Passes 1 and 2)

Status: **done 2026-12-21** (fix pass 2 of 3: evidence, code faults, public set, start guide; pass 1: code, paths and launcher). No model was loaded and no llama-swap or model server was started. The audit FAIL items, the listed code faults, the public-set cleanup and the start guide fixes are covered by no-model logs. Details: [[Phase 9 - Log]], [[Trainer Website]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Words List]].

## Pass 1 (2026-12-21): code, paths and launcher

| Item | What was built | Where |
| --- | --- | --- |
| One paths file | `config/paths.json` holds `root` and the folder keys `models`, `tools`, `data`, `memory`, `jspace`, `graph`, `logs`, `backups`, `vault`, `website`, `temp`. `scripts/bubba_paths.py` reads it (env `BUBBA_ROOT` can override for tests; `BUBBA_PATHS` selects another paths file). Source files and hand-written configs hold no drive; the generated `config/llama-swap.yaml` holds absolute paths resolved from `config/paths.json`, and the user's `config/paths.json` keeps his root on `E:`. | `config/paths.json`, `scripts/bubba_paths.py` |
| Shared request guard | `scripts/service_guard.py`: memory (8084), J-Space (8087), graph (8088) and the website (8089) check Host against `127.0.0.1` or `localhost` on the service's own port (403), POST requires `Content-Type: application/json` (415), and a present Origin must be an allowed local port (only website 8089 for tool services). Bodies are capped at 2,000,000 bytes and must be a JSON object. | `scripts/service_guard.py`; handlers in the four services |
| Memory host and paths | `MemoryManager` refuses any host other than `127.0.0.1` and checks database, data folder, model paths and service log are inside the root; the generator checks the same. | `scripts/memory_service.py`, `scripts/phase3_slot_config.py` |
| Validate before write | The generator renders YAML to a temp file, runs `llama-swap.exe -config <temp> -validate`, removes the temp file on failure, backs up the old file under `backups/config-history`, and only then replaces `config/llama-swap.yaml`. | `scripts/phase3_slot_config.py` |
| Folders tab | Website tab **06 Folders**: each folder with status, editable path, Browse, and Save. API: `GET /api/paths`, `GET /api/paths/browse`, `POST /api/paths` (folder exists, is a folder, is writable, no `..`, inside the main folder, atomic save). | `website/`, `scripts/website_service.py`, `scripts/bubba_paths.py` |
| Start guide and launcher | `START.md`, `Start-Bubba.cmd` + `scripts/start_bubba.py` (memory → J-Space → graph → website → llama-swap), `Stop-Bubba.cmd` + `scripts/stop_bubba.py`. | `START.md`, launchers, `scripts/start_bubba.py`, `scripts/stop_bubba.py` |
| Graph edit/delete | `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link` with HTTP endpoints and aliases; a deleted note removes its links; missing note/link gives 404. | `scripts/graph_service.py`, `config/graph.json`, `scripts/router.py` |
| Memory edit/delete | `memory_update` (re-embeds text, updates fact, chunks and graph node labels) and `memory_delete` (removes fact, chunks and graph nodes/edges); missing fact gives 400; recall/search logic unchanged. | `scripts/memory_service.py`, `scripts/router.py` |
| Audit B no-model faults | `xml_tool_call_in_text()` flags `<tool_call`, `</tool_call`, `<function_calls` and `</function_calls`; the Ornith #32348 edge wording now says **0 structured tool calls; thinking off wrote an XML `function_calls` block in text**. | `scripts/phase9_preflight.py`, docs |

## Pass 2 (2026-12-21): evidence, code faults, public set, start guide

Backup before edits: `backups/slot3/2026-12-21` (slot3 was rotated as the oldest slot) holds 168 files / 2,623,012 bytes: vault 45 files / 1,159,118 bytes, scripts 93 files / 1,294,433 bytes, config 25 files / 65,624 bytes, website 4 files / 94,022 bytes, and `backups-README.md` 9,815 bytes, trees matched live. Backups total after: 11,976,720 bytes (cap 400 GB, using `scripts/backup.py`). Record: `logs/phase9-fixpass2-backup.txt`. Live DB hashes stayed unchanged (memory `6356f90e…`, graph `03143c71…`).

| Area | What was done | Where |
| --- | --- | --- |
| Evidence counts | Current counts from the 2026-12-21 logs (pass-2 counts in brackets): guard 39 (38; reported 28 in pass 1), memory tools 52 (32; reported 21), Phase 8 smoke 34 on the current log (33 at pass 2; earlier log had 31), config validate 61 (48; reported 17, vault said 16; 47 before the audit test), paths web 30 (24; reported 12), stop ownership 16 (11; new). Every count comes from its log; see [[Phase 9 - Log]] section 19. | this note, [[Phase 9 - Log]] sections 14–15 and 19 |
| Paths web evidence | `get_paths_has_root_and_labels` is now strict: compares root with the temp value and checks every label against a hardcoded expected map (not the service constant); all checks are real booleans. Browse also refuses a UNC path with a plain message (400); `GET /api/paths` checks folders without writing. | `scripts/phase9_paths_web_test.py`, `logs/phase9-paths-web-test.json` |
| Vault check log | `phase2_vault_check.py` always writes `logs/phase2-vault-check.json` with checks and details; it scans repo public files, `GamePlan/` and `scripts/` for the forbidden personal name and the drive-restriction wording, while skipping `private/` and `BaseResearch/`. | `logs/phase2-vault-check.json` **PASS 7/7** |
| Exact guards | The guard test requires exact 403 where the code refuses (website origin on a tool service, bad Host, bad Origin), on GET as well as POST; allowed website origin returns status 200 on GET and POST with JSON body checks; one shared port map in `scripts/service_guard.py` is read by every service, launcher, stop script and generator; memory refuses a port conflict (port 8084 already in use). | `logs/phase9-service-guard-test.json` 39/39 (2026-12-21) |
| DB unchanged | DB-unchanged checks hash the database plus `-wal` and `-shm` files (memory and graph; live and temp copies). | guard, memory, graph tests |
| Memory edit/delete route | The HTTP test starts the real service handler on a temp DB copy with the embed step stubbed and calls `/memory/update` and `/memory/delete`; checks row/chunk/graph changes, missing fact 400, tool list entries, HTTP 400 for bad `k`/`candidate_k`/`entities`/`triples` and over-cap saves with no side effect, `memory_save` size caps, and the `graph_lookup` hops clamp; live DB unchanged. | `logs/phase9-memory-tools-test.json` 52/52 (2026-12-21) |
| Stop ownership | `Stop-Bubba.cmd` runs `scripts\stop_bubba.py`, the one recorded-PID stop path: it stops only processes recorded by `start_bubba.py` in `bubba-pids.json` (in the logs folder), after checking exact PID, process image, script/config and port owner before any kill or `/admin/shutdown` POST. It refuses to stop or post to a process it did not start, stops memory child ports 8085 and 8086 only when recorded and owned, never kills by image name (`kill_all()` leaves a foreign listener alive), and reports any port still open. `start_bubba.py` records image, script, config, port and log as services start and verifies a running service before skipping it. | `scripts/stop_bubba.py`, `scripts/start_bubba.py`; `logs/phase9-stop-ownership-test.json` **PASS** 16/16 (2026-12-21) |
| Prompts out of service | System prompts, auto keywords and test words moved to `config/website-prompts.json`; `WebsiteService` loads them at start. Router rule 6 uses real memory state (`available` from `MEMORY_SERVICE`) and no longer hardcodes an address or availability. | `config/website-prompts.json`, `scripts/website_service.py`, `scripts/router.py` |
| Backup rule | `scripts/backup.py`: requires the main backup (never deleted), uses five rotating slots, stages and verifies the new copy outside `backups/` before deleting the oldest slot, and stops before the total passes 400 GB. A copy failure keeps the old slot backup. Old backup scripts are thin wrappers around it. | `scripts/backup.py`, `scripts/phase9_*backup*.py`; temporary-folder simulation **PASS** (missing main rejected, five slots, rotation keeps main, simulated copy failure keeps old slot and removes stage) |
| Memory bounds | `memory_search` clamps `k` and `candidate_k` to 1–50, rejects wrong types (string, bool, float), rejects wrong types for `entities`/`triples` with a clear 400 error; recall ordering unchanged. | `scripts/memory_service.py`, memory test |
| Memory children | Memory startup only stops a recorded PID from its child state file whose image is `llama-server.exe`; it refuses to kill an unrecorded or non-matching listener on 8085/8086. | `scripts/memory_service.py` |
| Folders rules | UNC paths refused in browse, save and paths-file loading with a plain message; a paths-file value outside the root, and a stale absolute key after a root change, are refused; relative folder values work; `GET /api/paths` and `check_dir` are read-only (no temp writes); browse has a timeout helper; `root` must exist, be writable and contain `scripts/bubba_paths.py` and `config/paths.json`; any drive is allowed. | `scripts/bubba_paths.py`, `scripts/website_service.py`, paths test 30/30 (2026-12-21) |
| Generator checks | Reads the one shared port map in `scripts/service_guard.py`; service ports are fixed (memory 8084, embed 8085, rerank 8086, J-Space 8087, graph 8088, website 8089) and non-standard ones are rejected; `load_drafter` checks slot host is loopback and slot port is an integer in range and not used by any service; `load_ornith` checks host and port, and main rechecks the Ornith port against the loaded memory, J-Space, graph and website ports. Hand-written configs use paths relative to the root in `config/paths.json`; the generator writes absolute quoted paths for llama-server, models, draft model and MTP head into the generated `config/llama-swap.yaml` so the config starts from any folder. `--no-validate` is rejected; the generated config carries a comment about the llama-swap stdout log (in the logs folder). Live config regenerated: `config/llama-swap.yaml`, 5,923 bytes (2026-12-21; was 5,730 before the log-note comment), validate output `config is valid: 7 model(s), 0 peer(s)`. `scripts/phase3_slot_config.py` is 34,556 bytes. | `scripts/phase3_slot_config.py`, config test 61/61 (2026-12-21) |
| Public set | Forbidden personal name removed from all public files (docs, GamePlan audits, scripts, configs, snapshots); the drive restriction removed from public docs, vault, GamePlan, config and scripts. Owner rules live only in `private/machine-rules.md`; `private/` and `BaseResearch/` are in root `.gitignore`; `BaseResearch/` not edited and not in the repo. | repo scan, vault check |
| Start guide | `START.md` now says the root is the project folder holding `scripts/bubba_paths.py` and `config/paths.json` and may move only with `root` updated; adds Windows 10/11 64-bit (tested Windows 10 Home), Python 3.11+ (tested 3.15.2), NVIDIA driver 621.40 / CUDA 13.5 (tested RTX 3060 12 GB), 32 GB RAM, about 15 GB free disk, model files not included with exact names and how to get them, and one line about the Folders tab. | `START.md` |

## Test results (all no-model, logs kept)

| Test | Result | Log |
| --- | --- | --- |
| Service guard: wrong Host 403, evil Origin 403, own-port Origin 403, allowed website Origin GET 200 / POST 200 with JSON, `text/plain` 415, GET and POST on memory/J-Space/graph; memory refuses `--host 0.0.0.0`, a path outside root and a port conflict; shared port map read by every part; live DB, `-wal`, `-shm` hashes unchanged | **PASS** (39/39 checks, 2026-12-21) | `logs/phase9-service-guard-test.json` |
| Graph edit/delete on temp `graph.db` copy: add, update, read back, missing 404, delete link/note, link removed with note, live DB + `-wal`/`-shm` unchanged | **PASS** (16/16) | `logs/phase9-graph-tools-test.json` |
| Memory tools on temp `memory.db` copy with embed/rerank stubbed: real HTTP `/memory/update` and `/memory/delete`, chunk and graph updates, missing fact 400, guard checks on port 18084, bounds on `k` and `candidate_k` (1–50), HTTP 400 for wrong-type input and over-cap saves with no side effect, save caps (text 8000; facts 50 × 2000; entities 100 × 200; triples 100 × 1000 chars), `graph_lookup` hops clamp 1–4 (default 2, wrong type rejected), live DB + `-wal`/`-shm` unchanged | **PASS** (52/52, 2026-12-21) | `logs/phase9-memory-tools-test.json` |
| Config generator: simulated validation failure keeps old file and removes temp; first-run invalid leaves no temp; valid run writes valid config; absolute quoted server/model/draft paths in generated config; hand-written configs root-relative; YAML quote escaping; `--no-validate` rejected; swap log note in generated config; rejects bad memory host and paths; rejects non-standard service ports (memory, embed, rerank, slot, Ornith, J-Space, graph, website) and accepts the real configs; rejects bad slot host/port (collisions, zero, out of range, wrong type); rejects bad Ornith host/port including a port reserved by another loaded service; prompts file valid and loaded; service has no prompts or test words; router rules 3 and 6 use real state; paths keys and save rules; XML detector | **PASS** (61/61, 2026-12-21) | `logs/phase9-config-validate-test.json` |
| Website folders API on temp paths file: read-only `check_dir`, no write calls in `bubba_paths.py`, `GET /api/paths` root/labels/temp match, no writes in listed folders, bad Origin/Host 403, browse drives and UNC 400, paths-file loading refuses UNC and values outside the root, stale absolute key after a root change refused, relative folder value accepted, browse timeout helper, valid save writes temp file, UNC/missing/bad key/root missing config or script 400, valid root 200, live `config/paths.json` unchanged | **PASS** (30/30, 2026-12-21) | `logs/phase9-paths-web-test.json` |
| Stop ownership and memory child refusal on a temporary foreign listener: no recorded PID, wrong image, wrong script and memory-child entry with a non-llama-server image all refuse with no shutdown POST and no kill; memory startup cleanup refuses the unrecorded listener and the foreign image; the port owner is the foreign PID; `kill_all()` leaves the foreign listener alive; no stop helper kills by image name; only the matching recorded entry gets the shutdown POST, and a recorded own PID is stopped after the verified POST | **PASS** (16/16, 2026-12-21) | `logs/phase9-stop-ownership-test.json` |
| Phase 8 logic check (generic auto prompts, precedence, guards, generator checks, XML detector) | **PASS** (20/20) | `logs/phase8-logic-check.txt` / `.json` |
| Phase 8 website smoke (real config on 8089, offline stack, includes GET origin 403/200; six-tab site, 4 files / 94,022 bytes) | **PASS** (34/34, 2026-12-21; pass-2 log had 33, earlier log 31) | `logs/phase8-smoke.txt` / `.json` |
| `phase2_vault_check.py`: 0 unresolved wikilinks; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals (vault notes, public files, log refs, bytes) are in the JSON log | **PASS** (7/7) | `logs/phase2-vault-check.json` |

## Audit of pass 1 and pass 2 and fixes

Pass 1 self-audit (SPEC 7, DESIGN 6, CORRECTNESS 6, QUALITY 6) found six gaps; all were fixed and the no-model tests rerun: Folders Save rejected folders outside the main folder; `stop_bubba.py` rewritten to verify ownership; `start_bubba.py` checks missing tool and model files; generator cleans its temp file and uses PID in backup names; old drive wording in the website removed; unused `checkFolderPath` removed.

Pass 2 self-audit (read-only; SPEC 7, DESIGN 5, CORRECTNESS 6, QUALITY 6) found and this pass fixed:

1. The vault notes quoted stale vault-check numbers. They now point to `logs/phase2-vault-check.json` for mutable totals and quote only the stable pass result and zero-error counts.
2. `stop_bubba.py` sent `/admin/shutdown` to fixed ports before checking ownership. It now checks the recorded PID, image, script/config and port owner before any POST or kill, and the new `phase9_stop_ownership_test.py` proves refusal against a foreign listener for stop and memory startup cleanup (16/16, 2026-12-21).
3. `backup.py` only printed a note when `backups/main` was missing and deleted the oldest slot before copying. It now requires a dated main backup, stages and verifies the copy outside `backups/`, then deletes the oldest slot and moves the copy in; a copy failure keeps the old backup.
4. The generator checked the Ornith port before loading services with custom ports. Main now rechecks the Ornith port against the loaded memory, J-Space, graph and website ports, with a new custom-port rejection check; the generator now reads the one shared port map from `scripts/service_guard.py` and rejects non-standard service ports (config test 61/61, 2026-12-21).
5. The paths test compared labels to the service's own constant. It now uses a hardcoded expected label map.
6. Memory startup child refusal was only described in text. The stop ownership test now calls `MemoryManager._cleanup_stale_children()` against the temporary foreign listener, once unrecorded and once recorded with a non-llama-server image; both refuse and the listener stays alive (stop ownership test 16/16, 2026-12-21).
7. The two self-audit placeholders were circular. This section and [[Phase 9 - Log]] section 15 now record the findings and fixes.

Design notes left for a future refactor (not faults): `website_service.py` and `memory_service.py` are large; some process/hash helpers repeat across test scripts; the real stack launchers and a real `llama-server.exe` memory child stop were not run in this no-GPU pass.

## What is still open (GPU functional pass)

- Live test of memory edit/delete (and recall) with the real embed model on a temp DB copy; the memory child refusal is tested with a foreign listener for the stop helper and memory startup cleanup, but stopping a real recorded `llama-server.exe` child was not run in this no-GPU pass.
- Model-driven calls for the new graph and memory edit/delete tools and the full website chat matrix in Modes B/C/D with real models.
- Browser click-through of the Folders tab and the six-tab small-screen layout (API is tested; no browser work in this pass).
- Launchers were not run end to end in this pass because `start_bubba.py` starts llama-swap; start/stop on the real stack belongs to the GPU functional pass. The stop ownership check is tested with a foreign listener.
- Memory recall behaviour was not changed and was not rerun here (no model); rerun recall and memory tool chats with the real embed/rerank models.

## Pass 3A (2026-12-21): vault count sync after the code fixes

No GPU work, no model loaded, no stack started. The other chat fixed the code and tests; this pass brings the vault notes to the true counts from the logs (machine log times 2026-12-20 21:40–21:41; vault date 2026-12-21). Backup: `backups/slot1/2026-12-20` (oldest slot rotated; log `logs/backup-20261220-214951.txt`).

| Suite | True count | Log |
| --- | --- | --- |
| Service guard | **39/39** (was 38) | `logs/phase9-service-guard-test.json` |
| Memory tools | **52/52** (was 32) | `logs/phase9-memory-tools-test.json` |
| Phase 8 smoke | **34/34** on the current log (33 at pass 2; 31 in older Phase 8 pages) | `logs/phase8-smoke.json` |
| Config generator | **61/61** (was 48) | `logs/phase9-config-validate-test.json` |
| Paths web | **30/30** (was 24) | `logs/phase9-paths-web-test.json` |
| Stop ownership | **16/16** (was 11) | `logs/phase9-stop-ownership-test.json` |
| Graph tools | **16/16** (unchanged) | `logs/phase9-graph-tools-test.json` |
| Phase 8 logic | **20/20** (unchanged) | `logs/phase8-logic-check.json` |
| Vault check | **7/7** | `logs/phase2-vault-check.json` |

**Words that may be new**

| Word | Plain meaning |
| --- | --- |
| Port map | One list of the ports every part uses, kept in `scripts/service_guard.py`: llama-swap 8080, Bubba 4B 8081, drafter slot 8082, Ornith 8083, memory 8084, memory embed 8085, memory rerank 8086, J-Space 8087, graph 8088, website 8089. Every service, launcher, stop script and the config generator read it. |
| Port owner | The process ID (PID: the number Windows gives a running program) of the program listening on a port, read from `netstat`. |
| Recorded PID stop | Stopping only a process that `start_bubba.py` recorded in `bubba-pids.json` (in the logs folder), after checking its PID, image path, script/config and port ownership. `Stop-Bubba.cmd` → `scripts/stop_bubba.py` is the one stop path; nothing kills by image name. |

**What changed in the code (as the docs now say)**

- Shared guard and port map: one `scripts/service_guard.py` port map for every service, launcher, stop script and generator; the generator rejects non-standard service ports; memory refuses a port conflict; the guard test checks JSON bodies of allowed GET and POST replies (39/39).
- Paths: hand-written configs use paths relative to the root in `config/paths.json` (inside the root); the generator writes absolute quoted paths into the generated `config/llama-swap.yaml` (5,923 bytes measured on disk 2026-12-21, was 5,730 before the swap log note; `scripts/phase3_slot_config.py` 34,556 bytes).
- Memory save caps: text ≤ 8000 chars, facts ≤ 50 items each ≤ 2000 chars, entities ≤ 100 items each ≤ 200 chars, triples ≤ 100 items each item ≤ 1000 chars; over-cap or wrong-type input gives HTTP 400 with no side effect. `graph_lookup` clamps `hops` to 1–4, default 2, and rejects string/bool; the graph service clamps hops to its `max_hops` (default 2, max 3) and rejects hops under 1 or wrong types.
- Full stop: `Stop-Bubba.cmd` → `scripts/stop_bubba.py`, one recorded-PID stop path; `scripts/phase8_clean_stop.py` uses the same path and then checks ports, processes, data and backups.

**Vault notes updated (9):** [[Decision - Paths and Setup]], [[Phase 9 - Log]] (section 19), [[Start Here]], [[Index]], [[Phase 8 - Website]], [[Phase 8 - Log]], [[Server and Ports]], [[Memory Overview]], [[Graph and Graph RAG]]. The past audit reports in `GamePlan\11-swarm-round3-*.md` stay unchanged as a record of what was true then.

**Vault check:** `python -B scripts/phase2_vault_check.py` PASS 7/7. **Commit:** `cc01007` (recorded in [[Phase 9 - Log]] section 19).

## Pass 3B (2026-12-21): docs, start guide, licence files, vault, git repo

No GPU work, no model loaded, no stack started. Files: root `README.md` (new, 70 lines), `START.md` (6-step check, not-included list, tool links and hashes, 8 model hashes, licence lines), `LICENSE` (MIT), `NOTICE`, `MODEL-LICENCES.md`, `.gitignore` (`logs/` → `/logs/`), `GamePlan\README.md` (70 lines), `GamePlan\00-END-GOAL.md` (neutral wording), `GamePlan\11-swarm-round3-c-docs.md` (wording), vault notes (Phase 9 Part 3 closed; website six tabs / 94,022 bytes; Benchmarks comparison table; Words List links; evidence wording); git repo rebuilt from the fresh `.gitignore` for the public set only. Record: [[Phase 9 - Log]] section 16. Backup: `backups/slot5/2026-12-21`; old `.git` copy: `backups/git-before-rebuild-2026-12-21/.git`.

## Package pass (2026-12-21): tools included

Owner decision changed: the package includes everything needed to run it, tools included, because hosting is private on his own PC. `.gitignore` no longer excludes `tools/`. Measured before any commit: `tools\` = 148 files / 893,794,053 bytes (`tools\llama.cpp\b13435\` 56 files / 845,901,421 bytes; `tools\llama-swap\v284\` 92 files / 47,892,632 bytes). Files over 50 MB: `cublasLt64_13.dll` 499,102,832; `ggml-cuda.dll` 218,644,480; `cublas64_13.dll` 55,212,656 bytes. Two files are over 100 MB, so the tools were not staged or committed (GitHub refuses files over 100 MB). Licence texts: `LICENSES\llama-swap-v284-LICENSE.md` (MIT, copied from `tools\llama-swap\v284\LICENSE.md`), `LICENSES\llama.cpp-b13435-LICENSE-LLVM-OpenMP` (copied from `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP`), `LICENSES\README.md` (sources, hashes, missing files: main llama.cpp licence and NVIDIA CUDA DLL licence text). `START.md`, `NOTICE`, `README.md` updated. Record: [[Phase 9 - Log]] section 17. Backup: `backups/slot1/2026-12-20` (log `logs/backup-20261220-214235.txt`).

## LFS pass (2026-12-21): tools committed with Git LFS

git-lfs 3.8.0 was already installed (`/ucrt64/bin/git-lfs`). `git lfs install --local` set the local filters and hooks; `git lfs track "tools/**/*.dll"` wrote `.gitattributes` (`tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`; 33 DLLs). All 148 tool files (893,794,053 bytes) were committed with LFS in commit `f62b68b`; `git ls-files tools` lists `cublasLt64_13.dll` and `ggml-cuda.dll`, and the staged versions are LFS pointers (for example `cublasLt64_13.dll` size 499,102,832). Local `.git/lfs` store: 33 objects, 792 MB. No remote, nothing pushed. Licence files: `LICENSES\llama.cpp-b13435-LICENSE` fetched from https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (1078 bytes, MIT, Copyright (c) 2023-2026 The ggml authors, SHA-256 `94f29bb…`); `LICENSES\NVIDIA-CUDA-EULA-NOTE.md` points to https://docs.nvidia.com/cuda/eula/index.html and copies no NVIDIA text. `START.md`, `NOTICE`, `README.md` and vault notes updated. Record: [[Phase 9 - Log]] section 18. Backup: `backups/slot1/2026-12-21` (log `logs/backup-20261220-214553.txt`).

## Vault check limit

`scripts/phase2_vault_check.py` inspects files on disk only (names, drive words, links, log references); it does not inspect `.gitignore` or git tracking. Fix pass 3B proved the public set separately with `git check-ignore -v` and `git ls-files` (see [[Phase 9 - Log]] section 16).

## Links

- [[Phase 9 - Log]]
- [[Index]]
- [[Trainer Website]]
- [[Memory Overview]]
- [[J-Space]]
- [[Graph and Graph RAG]]
- [[Ornith - Bubba 9B]]
- [[Fresh Project - Stack]]
- [[Words List]]
