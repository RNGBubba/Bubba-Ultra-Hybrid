# 12 — Swarm Audit Round 4 A of 3: Code Re-audit After Fix Pass 3 (2026-12-21)

Status: read-only code re-audit of the current tree (HEAD `45f5489`). No code, config or data was changed by me. No model was loaded, no GPU work ran, no stack was started. The only new project file written is this one. The nine no-GPU test scripts were run with `python -B` from `the project root`; they rewrote their own evidence logs under `logs/` and used temp folders under `tmp/` (all removed on a normal run). No stack or test port was open before or after.
Related: [[09-swarm-audit-a-code]], [[10-swarm-round2-a-code]], [[11-swarm-round3-a-code]], [[Decision - Paths and Setup]], [[Server and Ports]], [[Memory Overview]], [[J-Space]], [[Graph and Graph RAG]], [[Trainer Website]].

Plain words used here:
- **Guard:** `scripts/service_guard.py`, the shared port map, Host/Origin/Content-Type/body check and health helpers.
- **Root:** the main folder from `config/paths.json` key `root`.
- **Tool service:** memory (8084), J-Space (8087), graph (8088), website (8089).
- **PID:** the number Windows gives one running process.
- **UNC path:** a network folder path that starts with two backslashes or two forward slashes.
- **WAL:** SQLite write-ahead log mode; it adds `-wal` and `-shm` side files.
- **Image name:** the program file name Windows shows in `tasklist` (for example `llama-server.exe`).
- **Running tree:** one process plus every child process it started.

Severity scale (same as rounds 1–3):
- **FAIL:** fix before publishing.
- **WARN:** real risk or gap; fix before publishing if time allows.
- **NOTE:** small issue, stale text or observation.

Files read for this audit: `GamePlan/11-swarm-round3-a-code.md`, `GamePlan/11-swarm-round3-b-tests.md`; `scripts/service_guard.py`, `stop_bubba.py`, `start_bubba.py`, `bubba_paths.py`, `memory_service.py`, `jspace_service.py`, `graph_service.py`, `website_service.py`, `phase3_slot_config.py`, `phase3_common.py`, `phase5_common.py`, `phase7_common.py`, `phase8_common.py`, `router.py`, `backup.py`, `phase2_common.py`, `phase2_vault_check.py`, `phase8_clean_stop.py`, `phase8_logic_check.py`, `phase8_smoke.py`, and the six `phase9_*_test.py` suites; `website/app.js` (chat, unload and fetch code); `config/paths.json`, `config/llama-swap.yaml` log note; `.gitignore`; `GamePlan/README.md`, `backups/README.md`; `vault/20 Server and engine/Server and Ports.md`, `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md`, `vault/80 Work on the project/Logs/Phase 9 - Log.md`, `vault/Start Here.md` (spot checks).

Checks run:
- Read-only `code_search`, `read_files`, `grep`, `git log`, `git show`, `git status`.
- Port check through `service_guard.port_open` for 8080–8089 and 18084/18087/18088/18089: open before `[]`, open after `[]`.
- The nine no-GPU suites, run with `python -B`; all exited 0. Details in Part 4.
- The vault check was run again after this file was written; see Part 4.

---

## Part 1 — Round 3 findings: recheck

### Code audit (`11-swarm-round3-a-code.md`): 0 FAIL / 10 WARN / 13 NOTE

| Round 3 item | State | Proof in current code and logs |
| --- | --- | --- |
| W1 No port-conflict check; launcher and child health accept any 200 | **CLOSED** | `service_guard.py:31-45` one `PORTS` map; `:56-68` `LocalHTTPServer` with `allow_reuse_address = False` and `SO_EXCLUSIVEADDRUSE` on Windows; `:108-114` `require_port_free`; `:130-146` `service_healthy` requires `status=ok`, matching `port` and matching `service`; `:148-160` `model_healthy` requires `/health` ok and the alias in `/v1/models`; `:162-180` `swap_healthy` checks `/health` and the `/running` shape. Four services call `require_port_free` then `LocalHTTPServer`: `memory_service.py:1337-1338`, `jspace_service.py:507-508`, `graph_service.py:1038-1039`, `website_service.py:1176-1177`. Launcher: `start_bubba.py:66-68,84-103,150-176,183-220` requires the expected service and sets `failed = True` for a foreign listener; `memory_service.py:441-447,466` checks the child port before start and requires the alias. Guard test 39/39 includes `memory_port_conflict_refused`; stop test 16/16. Residual: website status panel accepts any 200 (new W3); old helper `phase3_common.health_ok` (`phase3_common.py:170-172`) still accepts any 200. |
| W2 Ports hardcoded; generator accepts nonstandard service ports | **PARTLY** | Generator now enforces the fixed map: `phase3_slot_config.py:90-98` `check_port`; `:112-114,141-143,175-177,196-201,230-232,272-274,316-318,580`; config test 61/61 includes `rejects_memory_port_nonstandard`, `rejects_memory_embed_port_nonstandard`, `rejects_memory_rerank_port_nonstandard`, `rejects_slot_port_nonstandard`, `rejects_ornith_port_nonstandard`, `rejects_jspace_port_nonstandard`, `rejects_graph_port_nonstandard`, `rejects_website_port_nonstandard`. Runtime uses `sg.PORTS` (`start_bubba.py:35-65`, `stop_bubba.py:34-38`, `website_service.py:61-62,280-289`). Residual: literal copies of the map remain in helper modules and generator reserved sets (new W1). |
| W3 Website graph snapshot unbounded and linear title scan | **CLOSED** | `website_service.py:618-668`: `MAX_PATH_EXPANSIONS = 50_000`, one `titles` map, one best candidate compared in place, no path list and no sort; walk stops when the budget reaches 0. Logic check 20/20 (`graph_longest_is_two_hop`) and smoke 34/34 (`graph_snapshot`) pass. |
| W4 `--no-validate` writes live config unchecked | **CLOSED** | Flag removed: `phase3_slot_config.py:551-585` has no `--no-validate` option and always calls `validate()`; test check `no_validate_flag_rejected` is in the 61/61 pass. |
| W5 Folder changes: root recheck, browse limit, hand-edited paths | **PARTLY** | Root change revalidates every unchanged folder key: `bubba_paths.py:181-190`. UNC refused in `read_paths` (`:34-54`), `load_paths` (`:66-87`) and browse/save (`website_service.py:375-377`, `bubba_paths.py:131-133,143-150`). Outside-root refused in `load_paths` (`:77-78`) and save (`:118-152`). Browse uses a 2 s timeout (`website_service.py:193-210,404,418`). Paths test 30/30 includes `read_paths_refuses_unc`, `load_paths_refuses_unc_root`, `read_paths_refuses_outside_root`, `browse_unc_400`, `browse_timeout_helper`, `post_root_rejects_stale_absolute_key_400`. Residual: `read_paths` alone still returns an outside-root absolute value (caught at `load_paths`), and the check named `read_paths_refuses_outside_root` calls `load_paths` (new N15); `writable` is still `os.access` (documented best effort, `:95-101`). |
| W6 Memory `save` size limits and `graph_lookup` hops | **CLOSED** | `memory_service.py:679-695` text max 8000, facts max 50, fact item max 2000; `:699-714` triples max 100, item max 1000; `:717-730` entities max 100, item max 200; `:233-240` `bounded_int`; `:1045` hops clamp 1–4. Memory test 52/52 includes HTTP 400 for every cap and `http_bad_requests_no_side_effect`. Residual: long single-fact text and uncapped `session`/`source`/`tags` (new N11). |
| W7 Shared helpers ignore folder keys | **CLOSED** (cited files) | `phase3_common.py:15-29` uses `bp.LOGS`, `bp.TEMP`, `bp.CONFIG`, `bp.TOOLS`, `bp.MODELS`; `phase5_common.py:14,18` uses `bp.MEMORY`; `router.py:35` uses `bp.LOGS`; `memory_service.py:60-62` uses `p.SERVER_BIN` (from `bp.TOOLS`). Old phase scripts still use `ROOT / "<name>"` (new N18). |
| W8 Old image-name kill; old clean-stop script and doc | **PARTLY** | `phase3_common.py:114-131` `kill_all()` delegates to `stop_bubba.stop_recorded_processes`; stop test 16/16 proves `kill_all()` leaves a foreign server alive (`kill_all_leaves_foreign_server_alive_no_post`) and that the eight stop sources hold no image-name kill (`stop_code_has_no_image_name_kill`). `phase8_clean_stop.py:57-79,112,136,147` uses recorded stop, guard ports, read-only opens and `shutil.disk_usage`; no drive-letter check, `df` or `du`. All five `phase9_clean_stop_*` helpers call `sb.stop_recorded_processes` (`part2a:74`, `part2b:79`, `mem_end:73`, `jspace_fix:84`, `part3:71`). Vault stop note now names `Stop-Bubba.cmd` (`Server and Ports.md:62-64`). Residual: `phase2_common.py:113-116` still kills by image name (new W2); old clean-stop helpers still open the live memory DB read-write and call `du` (new N9), and still match the English word `LISTENING` (new N12/N16). |
| W9 llama-swap file log; manual start command has no redirect | **PARTLY** | Generated config now carries a comment that llama-swap v284 has no log-file key and names the stdout redirect (`config/llama-swap.yaml:23-24`; `phase3_slot_config.py:479-481`); `start_bubba.py:193-206` redirects stdout/stderr. Still open: the manual start command at `Server and Ports.md:41` has no redirect (new N10). |
| W10 Public-set check blind spots | **PARTLY** | `phase2_vault_check.py:9-12,43,47-60,62-72,79-105,164-178`: scans itself (no self-exclusion), scans `.gitignore`, no file-size skip, colon-free drive phrases, no private-file existence requirement; current run 7/7 with 193 files and 0 hits. Residual: still skips suffixes outside `TEXT_EXT` except `.gitignore` (`:65-67,82,102`), scans line by line (`:172-177`), and strips quoted spans for the drive rule (`:75-76,175`) (new N14). |
| N1 Router availability is config-only | **OPEN** | `router.py:39-63` docstring says no live HTTP probe; `:147-149` built once at import. Config test checks this config-based behavior (`router_rule6_real_state_*`). |
| N2 Generator input weaknesses | **PARTLY** | Port types/ranges now checked (`phase3_slot_config.py:90-98`); flags checked as non-empty strings (slot `:115-116`, ornith `:144-145`, memory `:203-204`) but not for newlines/quotes; Ornith entries still only field presence (`:146-149`), no type/key check; alias written unquoted (`:405-408,540`). New N2. |
| N3 `backup.py` edge cases | **OPEN** | `--date` still any string (`backup.py:104,127-128,216`); stage folder name per PID not pruned at start (`:158-160`); README copied only, not updated (`:177-179`). New N3. |
| N4 `.gitignore` lacks Python cache rules | **OPEN** | `.gitignore:1-24` has no `__pycache__/` or `*.pyc`. New N4. |
| N5 Chat error leaves bubble; no client timeout | **OPEN** | `website/app.js:756-759` pops the history on error while the bubble stays; no `AbortController` in the file (grep). New N5. |
| N6 "Unload all models" leaves memory pair | **OPEN** | `website_service.py:909-943` calls llama-swap only; label "Unload all models" at `website/app.js:387,794`. New N6. |
| N7 Memory delete leaves orphan rows; update does not refresh summaries | **OPEN** | `memory_service.py:1082-1128` updates facts, chunks and graph labels only; `:1129-1152` deletes facts, chunks, graph nodes and edges only. Raw, episodes, summaries, entities and searches rows stay. New N7. |
| N8 Memory search reads all chunks; no retention | **OPEN** | `memory_service.py:841-860` selects every chunk joined to facts/raw and scores in Python; no prune path exists. New N8. |
| N9 Website graph read uses `mode=ro` on WAL | **OPEN** | `website_service.py:586` still opens `mode=ro`; graph service uses WAL. Also old clean-stop helpers open the live memory DB read-write (`part2a:143`, `part2b:168`, `mem_end:161`, `jspace_fix:182`, `part3:165`). New N9. |
| N10 Stale text in plan README, backup README, Server and Ports | **PARTLY** | `GamePlan/README.md:7-8,17-19` now shows the loop state and lists 09/10/11; `vault/Start Here.md:26,52` and `Decision - Paths and Setup.md:25` match the current logs. Still open: `backups/README.md:3` says "on E:" and `:17` still repeats the slot1 rotate paragraph with older copy names; manual llama-swap start command has no redirect (new N10). |
| N11 4B model file name literal in two places | **CLOSED** (cited files) | `bubba_paths.py:218` one constant `MODEL_4B_FILENAME`; used by `start_bubba.py:30`, `phase3_slot_config.py:54`, `phase3_common.py:27`. Old phase scripts keep the literal (`phase2_common.py:24`, `phase3_extra_bench.py:190`) (new N18). |
| N12 Memory HTTP handler has no request timeout | **CLOSED** | `memory_service.py:1203` sets `timeout = float(manager.svc.get("request_timeout_s", 180))`. |
| N13 Memory stale-child cleanup model path; dead entries | **PARTLY** | `stop_bubba.py:210-236` now checks the model path in the child command line; `memory_service.py:403-431` still checks image name and recorded port only (no model path), matches the English word `LISTENING` (`:411`) and does not prune dead entries. New N12. |

### Tests audit (`11-swarm-round3-b-tests.md`): 4 FAIL / 3 WARN / 5 NOTE

| Round 3 B item | State | Proof |
| --- | --- | --- |
| F1 Docs say stop ownership 9 | **CLOSED** | Docs now carry the new count: `Decision - Paths and Setup.md:25,31` and `Start Here.md:26,52` say 16/16; current log 16/16. |
| F2 Phase 8 notes quote 31/31 and old site size | **CLOSED** (spot check) | `Start Here.md:3` states current smoke 34/34 (2026-12-21); current log 34/34 and asset bytes 16,696 + 40,164 + 36,657 + 505 = 94,022. Other Phase 8 notes are docs-audit scope. |
| F3 Docs say no active config hardcodes a drive | **CLOSED** (spot check) | `Decision - Paths and Setup.md:9` now says the generated `config/llama-swap.yaml` holds absolute paths resolved from `paths.json`; the file has 15 such lines. |
| F4 Vault check FAIL on drive-ban hits | **CLOSED** | Current `logs/phase2-vault-check.json` (my run, 22:37): PASS, 7/7, 193 public files, 0 forbidden-name hits, 0 drive-restriction hits. |
| W1 Logic and smoke exit 0 on FAIL; empty check map | **CLOSED** | `phase8_logic_check.py:127-141` uses `bool(checks) and all(...)` and `sys.exit(main())`; `phase8_smoke.py:230,248-258` same. Every other suite also uses `bool(checks)` before `all(...)` (lines in Part 4 table context; pass lines: guard `:212`, graph `:155`, memory `:348`, config `:298`, paths `:269`, stop `:192`, vault `:205`). |
| W2 Vault check skips itself | **CLOSED** | `phase2_vault_check.py:9-12` states no self-exclusion; `iter_public_files()` (`:79-105`) has no self skip; run scans 193 public files. |
| W3 Phase 9 log pass-1 correction marks | **CLOSED** (spot check) | `Phase 9 - Log.md:814,928` now use the current counts and note the smoke-count history; full wording check is docs-audit scope. |
| N1 Memory HTTP bad-input 400 not tested | **CLOSED** | `phase9_memory_tools_test.py:179-205` sends 11 bad HTTP requests and checks 400 plus unchanged table counts (`http_bad_requests_no_side_effect`); memory log 52/52. |
| N2 Five suites leave `tmp/` folders | **CLOSED** (normal run) | Each suite removes its folder: guard `:210`, graph `:154`, memory `:346`, config `:296`, paths `:265`, stop `:204`. No `tmp/_phase*` folder remained after my run. Exception path gap: new N16. |
| N3 Dead variable `foreign_bad` | **CLOSED** | No occurrence in `phase9_stop_ownership_test.py` (grep). |
| N4 Vault check needs `private/machine-rules.md` | **CLOSED** | `phase2_vault_check.py:193-197` only checks that no scanned or hit file starts with `private/` or `BaseResearch/`; no file-existence requirement. Run PASS 7/7. |
| N5 Smoke calls `kill_all()` and can stop a live stack | **CLOSED** | `phase8_smoke.py:35-42` checks seven stack ports first and raises if any is open; `phase3_common.py:114-131` `kill_all()` now stops only recorded PIDs; stop test proves a foreign server survives. |

### Round 1 and Round 2 carried items (short)

- Round 1: FAIL 1–3 CLOSED; FAIL 4 PARTLY (runtime stack uses `bubba_paths.py`, `config/llama-swap.yaml` holds root-derived absolute paths; old phase scripts still, new N18). WARN 5 CLOSED for the stack stop path (`stop_bubba.py`); old phase 2 helper is new W2. WARN 6, 7, 8, 9, 10, 11, 12 CLOSED (proof above). WARN 13 PARTLY (new N3). WARN 14 PARTLY (new N10). NOTE 15 OPEN (new N9). NOTE 16 CLOSED for `phase8_clean_stop.py`; old `phase9_clean_stop_*` helpers keep English `LISTENING`, `du` and read-write opens (new N9/N16). NOTE 17 OPEN (new N5). NOTE 18 CLOSED (request logs use `_log_lock`). NOTE 19 OPEN (new N8). NOTE 20 OPEN (new N6). NOTE 21 PARTLY (new N10).
- Round 2: WARN 1 PARTLY/CLOSED (recorded-PID stop verified; old phase 2 helper new W2); WARN 2, 3, 5, 6, 7 CLOSED; WARN 4 CLOSED for the launcher/child, residual website panel (new W3); WARN 8 PARTLY (new N3); WARN 9 PARTLY (new N10); WARN 10 PARTLY (root recheck/UNC/browse timeout done; new N15/N18); WARN 11 CLOSED (`--no-validate` removed); WARN 12 PARTLY (generator fixed; literal duplicates new W1); NOTE 13 OPEN (new N9); NOTE 14 CLOSED for `phase8_clean_stop.py`, old helper scripts new N9/N16; NOTE 15 OPEN (new N5); NOTE 16 CLOSED; NOTE 17 OPEN (new N7); NOTE 18 CLOSED; NOTE 19 CLOSED for cited files (new N18 old scripts); NOTE 20 PARTLY (new N10).

---

## Part 2 — Fix pass claims and commit check

`git show --stat 6e257d4` lists only 8 files: `config/llama-swap.yaml` (+2 comment lines), `scripts/phase9_config_validate_test.py` (+39), `scripts/phase9_memory_tools_test.py` (+54), `scripts/phase9_paths_web_test.py` (+33), `scripts/phase9_service_guard_test.py` (10 lines changed), `scripts/phase9_stop_ownership_test.py` (+41), `scripts/website_service.py` (+4/-2: fixes the `browse_path` indentation and the drive scan line), `vault/80 Work on the project/Logs/Phase 9 - Log.md` (+53). The code fixes named in the task brief are present in the working tree and in HEAD, but they are not in `6e257d4`: `git log --oneline -- scripts/service_guard.py scripts/stop_bubba.py scripts/memory_service.py scripts/bubba_paths.py scripts/phase3_slot_config.py` shows one commit only, the rebuilt root commit `40a3e95`. `git status --short` is clean. Recorded as N17.

| Fix pass claim | Present in code? | Proof |
| --- | --- | --- |
| One shared port map | Yes | `service_guard.py:31-45`; used by guard, start, stop, website upstreams, generator checks. Duplicate literals remain (W1). |
| Port owner and free-port checks | Yes | `service_guard.py:86-114`; called in all four service `main()` functions (`memory_service.py:1337`, `jspace_service.py:507`, `graph_service.py:1038`, `website_service.py:1176`) and before a memory child start (`memory_service.py:441-447`). |
| Health checks require expected service and alias | Yes for launcher and child | `service_guard.py:130-180`; `start_bubba.py:66-68,84-103,150-176,183-220`; `memory_service.py:466`. Website status panel residual (W3). |
| Recorded-PID stop | Yes | `stop_bubba.py:118-181,210-301`; test 16/16; old phase 2 helper residual (W2). |
| Busy-port refusal | Yes | Four service `main()` functions above; guard test 39/39 (`memory_port_conflict_refused`); same shared helper for the other three. |
| Memory save caps and hop clamp | Yes | `memory_service.py:233-240,679-730,1045`; memory test 52/52. Residual N11. |
| One budgeted best path in website graph snapshot | Yes | `website_service.py:618-668`; logic 20/20, smoke 34/34. |
| Browse timeout | Yes | `website_service.py:193-210,404,418`; paths test 30/30 (`browse_timeout_helper`). |
| UNC and outside-root refusal | Yes | `bubba_paths.py:34-87,104-107,131-133,143-150`; paths test 30/30. Residual N15. |
| `sys.exit(1)` in logic and smoke | Yes | `phase8_logic_check.py:137-141`; `phase8_smoke.py:230-258`. |
| Guard body checks | Yes | `service_guard.py:219-239` (`MAX_BODY_BYTES = 2_000_000` at `:29`); guard test 39/39 checks JSON object and 400 on an empty body. |

---

## Part 3 — New and remaining findings

### Must fix before publishing (FAIL)

None.

### WARN

#### W1. WARN — The one port map is still copied as literals in helper modules and the generator

- **What and where:** `phase3_slot_config.py:86-87` `SLOT_RESERVED_PORTS` and `ORNITH_RESERVED_PORTS`; `:196` `{8080, 8081, 8082, 8083}`; `:222` and `:259` `{8080..8086}`; `:302` `{8080..8088}`. `phase5_common.py:22-24` (`8084`, `8085`, `8086`); `phase7_common.py:23,25-26` (`8088`, `8084`, `8087`); `phase8_common.py:20` (`8089`); `router.py:52,58,72,103` fallback ports `8084/8087/8088`; `memory_service.py:517` hardcodes `8080` for `/running`.
- **Why it matters:** the generator now enforces the values from `service_guard.PORTS`, so the runtime stack is consistent today. A future change to the map in `service_guard.py` would leave these copies stale: the generator reserved sets, helper URLs and old test scripts would disagree with the services.
- **Smallest fix:** define the reserved sets from `sg.FIXED_PORTS` (for example `sg.FIXED_PORTS - {sg.PORTS["slot"]}`), set `phase5_common`/`phase7_common`/`phase8_common` ports and URLs from `sg.PORTS`, set the `router.py` defaults from `sg.PORTS`, and use `sg.PORTS["llama_swap"]` in `memory_service._swap_running`.

#### W2. WARN — Old phase 2 helper still kills every `llama-server.exe` by image name

- **What and where:** `phase2_common.py:113-116` `stop_all_llama()` runs `taskkill /F /IM llama-server.exe`. It is called from `phase2_common.py:205,285`, `phase2_benchmarks.py:252,276,312`, `phase2_functional.py:411`, `phase2_retest_required.py:160`, `phase3_acceptance.py:370`, `phase3_extra_bench.py:171,197`.
- **Why it matters:** running an old Phase 2/3 benchmark or acceptance script stops any llama.cpp server on the PC, including a model the user started outside Bubba. The Round 3 stop test checks eight stop sources but does not include `phase2_common.py`.
- **Smallest fix:** make `stop_all_llama()` delegate to `phase3_common.kill_all()` (recorded PIDs only) or mark it test-only and guard it behind an explicit flag; add `phase2_common.py` to the `stop_sources` list in `phase9_stop_ownership_test.py`.

#### W3. WARN — Website status and unload accept any HTTP 200 as the expected service

- **What and where:** `website_service.py:468-485` `get_llama_swap_state()` sets `online = True` on any 200 from `/health`; `:510-529` `get_service_state()` sets `online = True` on any 200 from `/health` and only copies `service` when present, without requiring `bubba-memory`, `bubba-jspace`, `bubba-graph` or the configured port; `:909-917` `unload_models()` treats any 200 on `/health` as llama-swap.
- **Why it matters:** a foreign listener on a service port that returns 200 shows "online" in the UI, receives `/stats` and `/tools` calls, and is used for unload. The launcher refuses a foreign listener, so this needs a foreign process started after the stack. This is the residual of the Round 3 W1 health-check claim for the UI path.
- **Smallest fix:** in all three places require `isinstance(body, dict)`, `body.get("status") == "ok"` and the configured service name (and port for tool services) before setting online; for llama-swap also keep the `/running` shape check.

### NOTE

#### N1. NOTE — Router availability is config-file state, not live service health

- `router.py:39-63,147-149`; docstring says it does not probe HTTP. Fix: rename to `configured` or probe `/health` with a short timeout for the rule reason.

#### N2. NOTE — Ornith entry types unchecked; alias unquoted

- `phase3_slot_config.py:146-149` checks only that `name` and `ctx` keys exist; `:540` passes the entry key as the alias; `:405-408` writes `--alias {alias}` without quotes; flags are not checked for newlines/quotes. Fix: check entry key shape, `name` string, `ctx` positive int, `mtp` bool, quote the alias, reject newline/quote in flags.

#### N3. NOTE — `backup.py` `--date` shape, stale stage and README

- `backup.py:104,127-128,216`: any `--date` string is accepted and used as a path component; `:158-160` left-over stage folders are not cleaned at start; `:177-179` copies `backups/README.md` but never records the new backup in it. Also an older date can still rotate the oldest slot.

#### N4. NOTE — `.gitignore` lacks Python cache rules

- `.gitignore:1-24` does not ignore `__pycache__/` or `*.pyc`.

#### N5. NOTE — Chat error removes history but leaves the bubble; no client timeout

- `website/app.js:756-759` pops the history entry on error and keeps the bubble; no `AbortController` exists in the file.

#### N6. NOTE — "Unload all models" leaves the memory pair loaded

- `website_service.py:909-943` only calls llama-swap; `website/app.js:387,794` still says "Unload all models". Call memory `/admin/unload` or rename the button.

#### N7. NOTE — Memory delete leaves orphan rows; update does not refresh summaries

- `memory_service.py:1082-1128,1129-1152`: raw, episodes, summaries, entity mentions and searches rows stay after delete; session summary text is not rebuilt after update.

#### N8. NOTE — Memory search reads all chunks and embeddings; no retention

- `memory_service.py:841-860`; no prune for `searches`, `episodes`, `raw`, `facts` or `chunks`.

#### N9. NOTE — `mode=ro` on a WAL database; old clean-stop helpers read-write open and call `du`

- `website_service.py:586` opens graph DB `mode=ro` while the graph service uses WAL. Old helpers open the live memory DB read-write (`phase9_clean_stop_part2a.py:143`, `part2b.py:168`, `mem_end.py:161`, `jspace_fix.py:182`, `part3.py:165`) and run `du -sk` (`part2a:158`, `part2b:240`, `mem_end:192`, `jspace_fix:331`, `part3:233`), which is not a native Windows tool. `phase8_clean_stop.py:112,136,147` is already fixed.

#### N10. NOTE — Stale backup README text and manual start command

- `backups/README.md:3` says "on E:"; `:17` repeats the slot1 rotate paragraph with older copy names. `vault/20 Server and engine/Server and Ports.md:41` starts llama-swap by hand with no stdout redirect (the generated config comment now explains this at `config/llama-swap.yaml:23-24`). Docs-audit scope.

#### N11. NOTE — Memory `save` caps: long single fact fails; `session`/`source`/`tags` uncapped

- `memory_service.py:675-695` and `split_facts` at `:218-224`: a text of 2001–8000 chars with no sentence break becomes one fact and then fails the 2000-char fact-item cap. `session` and `source` (`:694-695`) and `tags` (`:772`) have no length cap beyond the 2 MB body cap. Fix: clip or reject long split facts with a clear message, and cap the three strings.

#### N12. NOTE — Memory child stop/cleanup ownership details

- `stop_bubba.py:210-236` checks tasklist name `llama-server.exe` and the model path in the command line, but not the exact image path or that the listener on the recorded port is that PID (compare `matches_process` at `:118-132`). `memory_service.py:403-431` checks image name and recorded port but not the model path, uses the English word `LISTENING` in the regex (`:411`), and does not prune dead entries from `memory-children.json`. Narrow PID-reuse case. Fix: reuse the exact image-path/model checks in both paths, use `sg.port_owner` instead of the regex, prune dead entries.

#### N13. NOTE — Corrupt PID file crashes stop instead of refusing

- `stop_bubba.py:266-269` (`info = pids.get(name) or {}`) and `:288-291` (`swap = pids.get("llama_swap") or {}`) call `.get` without checking that the value is a dict; a hand-edited or corrupt `bubba-pids.json` raises `AttributeError`. Fix: `if not isinstance(info, dict): info = {}`.

#### N14. NOTE — Public-set check still skips unknown suffixes and line-wrapped matches

- `phase2_vault_check.py:65-67,82,102` scans only `TEXT_EXT` suffixes plus `.gitignore`; `:172-177` scans line by line. A name split across two lines or placed in an extensionless/unknown-suffix public file would pass. Quoted spans are removed for the drive rule by design (`:75-76,175`).

#### N15. NOTE — `read_paths` does not reject outside-root values itself; test name overstates it

- `bubba_paths.py:34-54` refuses UNC and `..` but returns an absolute outside-root folder value unchanged; `load_paths` (`:66-87`) is what refuses it. `phase9_paths_web_test.py:129-142` defines `path_file_refused` with `bp.load_paths(bad)` but names the check `read_paths_refuses_outside_root`. Every service calls `load_paths()`, so the risk is low. Fix: add the inside-root check to `read_paths` or rename the check and test both functions.

#### N16. NOTE — Guard and config tests clean temp only at the end of `main`

- `phase9_service_guard_test.py:210` and `phase9_config_validate_test.py:296` call `shutil.rmtree(TEST_DIR, ignore_errors=True)` at the end, outside a `finally`; an exception earlier leaves the temp folder. The other suites clean in `finally`.

#### N17. NOTE — Commit attribution mismatch

- The task brief and pass log tie the code fixes to `6e257d4`, but `git show --stat 6e257d4` contains no service or path script changes; those files have a single commit in history, root commit `40a3e95` (the rebuilt public repo). The code is present in HEAD; only the hash record is wrong.

#### N18. NOTE — Old phase scripts still ignore folder keys and keep the model literal

- `phase2_common.py:23-28` (`ROOT / "models"`, `"logs"`, `"tmp"`), `phase6_common.py:17` (`ROOT / "jspace"`), `phase9_clean_stop_jspace_fix.py:27-35` (`ROOT / "logs"`, `"memory"`, `"graph"`, `"jspace"`), and others; old scripts still echo drive-letter checks and the 4B model literal (`phase2_common.py:24`, `phase3_extra_bench.py:190`). Not in the runtime start/stop path.

---

## Part 4 — No-GPU suites: what the logs really say

All nine scripts were run with `python -B` from `the project root`. No listener was open on 8080–8089 or 18084/18087/18088/18089 before or after (checked with `service_guard.port_open`). No model load, no GPU work, no stack start. Log times are the machine clock in the logs; the console output matched the JSON log for every suite.

| Script | Log | Started–finished (log) | Checks true | Pass | Exit | What the log says |
| --- | --- | --- | --- | --- | --- | --- |
| `phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` | 22:36:37–22:36:44 | **39/39** | true | 0 | Host/Origin/Content-Type on graph, memory and J-Space; allowed website-origin GET and POST return the right JSON body (`ok`, `status`, `service`, `port`); memory refuses a `0.0.0.0` host, an outside-root path and a busy port (`memory_port_conflict_refused`); live memory and graph DB plus `-wal`/`-shm` hashes unchanged. |
| `phase9_graph_tools_test.py` | `logs/phase9-graph-tools-test.json` | 22:36:44–22:36:45 | **16/16** | true | 0 | Add/update/delete note and link on a temp graph DB copy; update missing note/link 404; link removed with note; live graph DB hash unchanged. |
| `phase9_memory_tools_test.py` | `logs/phase9-memory-tools-test.json` | 22:36:46–22:36:48 | **52/52** | true | 0 | Real HTTP handler on temp DB with stubbed models; `/memory/update` and `/memory/delete` 200 and DB/chunk/graph checks; 11 bad HTTP requests (bad `k`, `candidate_k`, entities, triples, text/facts/entities/triples caps) return 400 with no table change; search clamps 1–50 and rejects wrong types; `graph_lookup` hops clamp 1–4 and reject string/bool; live memory DB hashes unchanged. |
| `phase9_config_validate_test.py` | `logs/phase9-config-validate-test.json` | 22:36:48–22:36:48 | **61/61** | true | 0 | Failed validation keeps the old file and removes the temp; first-run failure exits non-zero cleanly; `--no-validate` rejected; real `-validate` run writes valid output with quoted absolute server/model paths; swap log note present; rejects bad hosts and nonstandard service/model/slot/Ornith ports; prompts file valid and free of test fixtures; router rules 3/6 true and false cases; paths save rejects missing/`..`/outside; XML detector checks. |
| `phase9_paths_web_test.py` | `logs/phase9-paths-web-test.json` | 22:36:49–22:36:50 | **30/30** (`non_bool_checks: []`) | true | 0 | Website on 18089 with temp paths file; read-only `check_dir`; `GET /api/paths` all 12 keys, labels and boolean flags, no writes in folders; browse lists folders and drives; UNC browse 400; paths load refuses UNC root/key and outside-root value; stale absolute key after root change 400; relative folder accepted; root must hold `scripts/bubba_paths.py` and `config/paths.json`; bad Host/Origin/Content-Type refused; live `paths.json` hash unchanged. |
| `phase9_stop_ownership_test.py` | `logs/phase9-stop-ownership-test.json` | 22:36:50–22:37:08 | **16/16** | true | 0 | Foreign listener gets no shutdown POST and no kill for no PID, wrong image, wrong script; memory startup cleanup refuses the unrecorded listener and the foreign image; port owner matches the foreign PID; `kill_all()` leaves it alive; no image-name kill in the eight stop sources; only the matching recorded entry gets the POST; a recorded own PID receives the POST and is then stopped. |
| `phase8_logic_check.py` | `logs/phase8-logic-check.json` + `.txt` | 22:37:08–22:37:08 | **20/20** | true | 0 | Tool precedence, auto keyword match, unknown tool/list/type/empty 400, strict host/origin guards, two-hop graph path `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`, generator accepts the real config and rejects a wrong upstream port and an unknown chat model. |
| `phase8_smoke.py` | `logs/phase8-smoke.json` + `.txt` | 22:37:08–22:37:28 | **34/34** | true | 0 | Stack ports free check; website on 8089 with no models or tool services; static files served (16,696 / 40,164 / 36,657 / 505 bytes, total 94,022; markers true); offline status/models/services panels; graph snapshot with two-hop path; Host/Origin/Content-Type/path guards; chat and unload 503 when llama-swap is offline; bad inputs 400; clean shutdown exit 0 and health gone after. |
| `phase2_vault_check.py` | `logs/phase2-vault-check.json` | 22:37:28–22:37:29 | **7/7** | true | 0 | 42 vault notes (1,228,168 bytes); 193 public files scanned; 572 log references, 0 missing; 0 unresolved wikilinks; 0 forbidden-name hits; 0 drive-restriction hits. |

Post-write vault check: after this file was written, `phase2_vault_check.py` was run again (`logs/phase2-vault-check.json`, started 22:46:41, finished 22:46:42): **PASS, 7/7**, 42 vault notes (1,228,168 bytes), **194 public files scanned** (193 plus this file), 572 log references with 0 missing, 0 unresolved wikilinks, 0 forbidden-name hits, 0 drive-restriction hits, exit 0. This file itself has 0 hits.

---

## What I could not check

- I did not run `Start-Bubba.cmd`, `Stop-Bubba.cmd` or `start_bubba.py`/`stop_bubba.py` `main()` against a real stack. The stop test covers the ownership helpers with a temporary Python server and one recorded fake website PID; it does not prove a real memory child stop or a real service shutdown path.
- I did not load a model, run the GPU, test memory embed/rerank with real vectors, GPU/CPU placement, idle unload, llama-swap swap/unload, chat tool loops, or VRAM/RAM limits.
- I did not run `backup.py` (it would write a backup); its edge cases are from code reading.
- I did not open the website in a browser or test the Folders tab UI.
- I did not test a real UNC path, a dead mapped drive, a Windows ACL read-only folder, or a symlink/junction.
- I did not re-audit every old phase benchmark/test script beyond targeted searches (`/IM`, `ROOT /`, model literal, drive-letter checks, `du`, `mode=ro`).
- Docs wording items (backup README, manual start command, Phase 8 notes) belong to the docs audit; I only spot-checked the lines named in the Round 3 B report.

---

## Summary

- **FAIL: 0.** No FAIL item. The security guard, one port map, port-conflict refusal, recorded-PID stop, memory caps, graph path budget, path checks and the nine tests hold in code and in the run logs.
- **WARN: 3.** W1 duplicate port literals in helpers/generator; W2 old `phase2_common.stop_all_llama()` still kills by image name; W3 website status/unload accept any 200 as the expected service.
- **NOTE: 18.** N1–N18 in Part 3 (open round-3 notes plus new small items).
- Round 3 code status: W1, W3, W4, W6, W7 CLOSED; W2, W5, W8, W9, W10 PARTLY; no WARN fully OPEN. N11, N12 CLOSED; N2, N10, N13 PARTLY; N1, N3–N9 OPEN.
- Round 3 tests status: F1–F4, W1–W3, N1–N5 CLOSED (docs items spot-checked; docs audit is the full check).
- Verdict: **CLEAN — 0 FAIL, 3 WARN, 18 NOTE** (the code has no blocking fault; fix the three WARN items before publishing if time allows).

File written: `GamePlan\12-swarm-round4-a-code.md` (only new file).

Top fixes for the next pass:
1. `scripts/phase3_slot_config.py`, `scripts/phase5_common.py`, `scripts/phase7_common.py`, `scripts/phase8_common.py`, `scripts/router.py`, `scripts/memory_service.py` — build every port/URL and reserved set from `service_guard.PORTS`/`FIXED_PORTS` (W1).
2. `scripts/phase2_common.py` and `scripts/phase9_stop_ownership_test.py` — delegate `stop_all_llama()` to recorded-PID stop, and add `phase2_common.py` to the no-image-kill source check (W2).
3. `scripts/website_service.py` — require `status=ok`, the expected `service` name and port in `get_llama_swap_state`, `get_service_state` and `unload_models` (W3).
4. `scripts/memory_service.py`, `scripts/stop_bubba.py`, `scripts/bubba_paths.py` — small hardening: split-fact long text and string caps (N11), stricter child ownership and dead-entry prune with `sg.port_owner` (N12), dict check on PID file values (N13), `read_paths` inside-root check (N15).
5. `scripts/backup.py`, `scripts/phase2_vault_check.py`, `.gitignore`, `website/app.js`, `scripts/phase3_slot_config.py` — the remaining open notes (N2, N3, N4, N5, N14).

Still needs a GPU or the owner:
- Run `Start-Bubba.cmd` and `Stop-Bubba.cmd` on the real stack with no model, then with a model; prove port 8085/8086 child start and stop with real `llama-server.exe`.
- GPU functional pass: model load, memory embed/rerank edit/delete/search with real vectors, GPU/CPU policy, idle unload, llama-swap swap/unload, chat tool loops, Mode B memory mark, crash/restart persistence.
- Confirm the commit hash record for the code fix pass (N17) and update the stale `backups/README.md` lines (N10).
